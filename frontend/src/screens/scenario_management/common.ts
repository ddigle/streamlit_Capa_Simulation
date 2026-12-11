// Purpose: 시나리오 관리 화면 공통 — 덩이 꺼내기 · 동작 결과 알림 · 화면 이동 · 표 칸 맞추기 · 리비전 불러오기.
import type { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../../api/client.ts'
import { noticeAlert, type Notice, type TableData } from '../../api/scenarioMgmt.ts'
import { activateLoaded, confirmLoad, discardScenarioEdits } from '../../api/scenarioEdits.ts'
import type { Blocks, TableBlock } from '../../api/types.ts'
import { mayOpen, openAddress, targetOf } from '../../shell/navigate.ts'
import { alertsStore } from '../../state/alerts.ts'
import { writeScreenValue } from '../../state/screenValues.ts'

export const SCREEN = 'scenario_management'
export const TITLE = '시나리오 관리'

export function block<T>(blocks: Blocks | undefined, name: string): T | undefined {
  return blocks?.[`${SCREEN}/${name}`] as T | undefined
}

/** 동작 결과 — 알림창(사건 알림)으로. 곁 자리(`place: beside`) 글은 부르는 쪽이 그 자리에도 그린다. */
export function announce(notices: readonly Notice[] | undefined): void {
  if (!notices?.length) return
  alertsStore.getState().ingest(notices.map(noticeAlert), { title: TITLE, href: SCREEN })
}

export function errorText(error: unknown, fallback = '요청이 실패했습니다.'): string {
  if (error instanceof ApiError) return error.detail ?? fallback
  return fallback
}

/** 「:material/database: Capa 시나리오」 → 아이콘 · 글. */
export function splitIcon(text: string): { icon: string | null; label: string } {
  const found = /^:material\/([a-z0-9_]+):\s*(.*)$/.exec(text)
  return found ? { icon: found[1] ?? null, label: found[2] ?? text } : { icon: null, label: text }
}

/** 서버 표 자료 → 공용 읽기 표 꼴(칸 갈래 · 정렬은 글 · 왼쪽이 기본). */
export function asTable(data: TableData & { height?: TableBlock['height'] }, height: TableBlock['height'] = 'content'): TableBlock {
  return {
    columns: data.columns.map((column) => {
      const numeric = data.rows.length > 0 && data.rows.every((row) => typeof row[data.columns.indexOf(column)]?.value === 'number')
      return {
        name: column.name,
        label: column.label,
        kind: numeric ? 'number' : 'text',
        align: numeric ? 'right' : 'left',
        width: 'medium',
        ...(column.px ? { px: column.px } : {}),
        ...(column.help ? { help: column.help } : {}),
      }
    }),
    rows: data.rows,
    height: data.height ?? height,
    // 표 도구 막대 CSV 자리(서버가 원본 프레임을 건넨 표 — getJson 이 바꾼 것)는 그대로 넘긴다.
    ...(data.csv !== undefined ? { csv: data.csv } : {}),
  }
}

/** 다른 화면의 그 탭으로 — 껍데기 탭 길(주소를 바꾸고 popstate)로 열고, 그 화면이 고를 탭 · 종류 단추는 그
 *  화면 값 칸(`open_tab` · `<key>`)에 적어 둔다(그 화면이 옮겨지면 읽는다 — 지금은 자리 상자). */
export function goToScreen(path: string, href: string, pick?: { key: string; value: string | null; tab: boolean }): void {
  const screen = path.replace(/^app_pages\//, '').replace(/\.py$/, '')
  if (!mayOpen(targetOf(`/${href}`))) return
  if (pick?.value) writeScreenValue(screen, pick.tab ? 'open_tab' : pick.key, pick.value)
  openAddress(`/${href}`)
}

/** 미저장 편집이 있는데 확인 없이 누른 불러오기(지금 `_load_picked_revision` 의 거부 글). */
export const DISCARD_REFUSAL = '저장하지 않은 편집이 있습니다 — 「변경을 버리고 불러오기」를 체크해야 불러옵니다.'

/** 리비전 불러오기 — 서버가 막힘 · 소속을 보고(쓰기 없음) 통과하면 이 탭의 리비전 · 조회기간을 바꾼다. `discard` 면
 *  (「변경을 버리고 불러오기」 를 체크한 누름) 서버 편집본을 먼저 버린다. 실패 글을 돌려준다(그 자리 곁 거부). 보내는 중인 칸 고침을
 *  기다리는 동안 누른 자리가 걷혔으면(`wanted` 가 거짓) 아무것도 하지 않고 null 이다. */
export async function loadRevision(
  queryClient: QueryClient,
  scenario: string | null,
  revision: string,
  discard = false,
  wanted?: () => boolean,
): Promise<string | null> {
  try {
    const done = await confirmLoad(queryClient, scenario, revision, discard, wanted)
    if (!done) return null
    if (discard) await discardScenarioEdits(queryClient)
    activateLoaded(queryClient, done)
    announce(done.notices)
    await queryClient.invalidateQueries({ queryKey: [SCREEN] })
    return null
  } catch (error) {
    return errorText(error, '불러오지 못했습니다.')
  }
}

// Purpose: 가용설비 현황 창구 — 화면 값 묶음(보는 탭 몫) · Cut-off 팝업 재료 · 저장 · 입력 비가동 서버 편집본 · 저장.
// 질의 키는 [화면, 무엇, 인자](frontend 5-2). 화면 값 묶음은 보는 탭 몫만 묻고(질의 tab — 지금 화면처럼 설비 마스터 회차에 Summary
// 셈 없음, AE15 (가)) 키에는 그 탭 몫이 쓴 조건(리비전 · 조회기간, Summary 는 더해 조회일 · 거름 · 테마)을 싣는다 — 그림 색이 테마마다
// 구워져 오므로 테마도 키에 든다(8-3). 저장 뒤에는 이 화면 키 앞머리를 비운다(남의 화면 공용 값도 이 키다). 숨은 탭 몫은 다시 보일 때 늘
// 한 번 다시 묻는다(avail-split (가) — 30초 문턱 없이, useStaleWhenHidden).
import { useQuery, useQueryClient, type QueryKey } from '@tanstack/react-query'
import { useEffect } from 'react'
import { API_PREFIX, ApiError, capaHeaders, equipmentPairParam, type Envelope, getJson } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { Blocks, Meta } from '../../api/types.ts'
import { sourceText } from '../../state/draftSource.ts'
import { notePairMove } from '../../state/pairMove.ts'
import type { SummaryTabId, TabId } from './text.ts'

export const SCREEN = 'available_equipment_status'
export const RECHECK_MS = 30_000

export type ExploreQuery = {
  start: string | null
  end: string | null
  /** 공정소분류 — 화면은 공용 공정 값을 그대로 싣고 서버가 이 화면 선택지에 있는 것만 건다(지금 shared_process.applied). */
  processes: readonly string[]
  filters: Readonly<Record<string, readonly string[]>>
  /** 공용 공정 값을 보낸 화면의 출처 이름(조회 조건 공정 줄 「… 에서」 표지 몫 — 화면 값 묶음만 싣는다). */
  origin?: string
  /** 기준일(지금 AS_OF_KEY) — 비우면 서버 업무 오늘. */
  asOf?: string | null
  /** 단계 전환 거름(지금 카드 칸 셋 — 전환단계 · 일정상태 · Qual상태) — Main 따로 창구만 싣는다. */
  stages?: readonly string[]
  schedule?: string
  confirmations?: readonly string[]
}

export type ViewData = { blocks: Blocks; meta: Meta & { equipment?: Record<string, unknown> } }

/** 화면 값 묶음 몫 — 보는 탭(지금 화면은 그 회차에 보이는 탭 본문만 셈한다 · 사양 R23). summary 는 Summary › Main(가용대수 — 볼
 * 내용 넷은 Main 따로 창구), gap 은 Summary › 「Static 대비 일정」 회차의 머리 덩이만(그 탭 값 · 알림은 따로 창구 useGapView).
 * 머리 덩이(제목 · 「가용설비 설정」 재료 · 글 · 등급)는 모든 몫에 든다. */
export type BundleTab = 'master' | 'summary' | 'gap' | 'preference'

export const BUNDLE_TABS: readonly BundleTab[] = ['master', 'summary', 'gap', 'preference']

/** 고른 바깥 탭 · Summary 안쪽 탭 → 물을 묶음 몫. */
export function bundleTab(tab: TabId, summaryTab: SummaryTabId): BundleTab {
  if (tab !== 'summary') return tab
  return summaryTab === 'gap' ? 'gap' : 'summary'
}

/** 화면 값 묶음이 쓰는 조건만(조회일 · 공정 · 거름) — 기준일 · 단계 전환 거름은 Main 따로 창구 몫이라 키에서 뺀다(바꿔도 묶음을
 * 다시 부르지 않음). Summary 몫만 싣는다. */
function bundleExplore(explore: ExploreQuery): ExploreQuery {
  const out: ExploreQuery = { start: explore.start, end: explore.end, processes: explore.processes, filters: explore.filters }
  return explore.processes.length && explore.origin ? { ...out, origin: explore.origin } : out
}

export function viewSearch(tab: BundleTab, source: Source, explore: ExploreQuery, theme: string): string {
  const params = new URLSearchParams({ tab })
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (tab === 'summary') {
    if (explore.start) params.set('start', explore.start)
    if (explore.end) params.set('end', explore.end)
    if (explore.processes.length) params.set('processes', JSON.stringify(explore.processes))
    if (explore.processes.length && explore.origin) params.set('porigin', explore.origin)
    for (const [column, values] of Object.entries(explore.filters)) {
      if (values.length) params.set(`f.${column}`, JSON.stringify(values))
    }
    params.set('theme', theme)
  }
  return `?${params.toString()}`
}

export function viewKey(tab: BundleTab, source: Source, explore: ExploreQuery, theme: string) {
  const base = { tab, revision: source.revision, period: source.period }
  return [SCREEN, 'view', tab === 'summary' ? { ...base, explore: bundleExplore(explore), theme } : base] as const
}

/** 숨은 탭 몫은 다시 보일 때 늘 한 번 다시 묻는다(avail-split (가) — 지금 앱은 탭 왕복이 한 회차라 두 탭이 늘 같은 저장본을 본다).
 * 숨는 때(visible 이 거짓) 그 몫 질의(앞머리 `prefix` 에 걸리는 것 모두)에 낡힘 표지만 하고 묻지 않는다 — 숨은 동안은 enabled 가 꺼져
 * 묻지 않고, 다시 보이면 질의가 켜지며 낡은 답을 한 번 다시 받는다(앞 답은 placeholderData 로 든 채 — 받는 동안 흐림). 보이는 동안
 * 조건(「볼 내용」 · 고른 값)을 바꾸는 거동은 그대로다(staleTime 30초 — 숨지 않았으니 표지가 없다). */
export function useStaleWhenHidden(prefix: QueryKey, visible: boolean): void {
  const client = useQueryClient()
  const keyText = JSON.stringify(prefix)
  useEffect(() => {
    if (visible) return
    void client.invalidateQueries({ queryKey: JSON.parse(keyText) as QueryKey, refetchType: 'none' })
  }, [client, keyText, visible])
}

/** 보는 탭 몫 하나 — 그 탭이 보이는 동안만 묻는다(enabled). 숨은 탭은 마지막 답을 그대로 들고(살려 둔 탭이 그 값으로 남음), 다시
 * 보일 때 늘 한 번 다시 묻는다(useStaleWhenHidden — 저장 뒤 비움도 같은 길). */
export function useEquipmentView(tab: BundleTab, source: Source, explore: ExploreQuery, theme: string, enabled: boolean) {
  useStaleWhenHidden([SCREEN, 'view', { tab }], enabled)
  return useQuery({
    queryKey: viewKey(tab, source, explore, theme),
    queryFn: () => getJson<ViewData>(`/views/available-equipment${viewSearch(tab, source, explore, theme)}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

export type CutoffRow = { 공정: string; Cutoff일수: number | null; 비고: string }

export type CutoffPayload = {
  title: string
  help: string
  heading: string
  save_help: string
  fill_help: string
  rows: CutoffRow[]
  /** 표 머리 풍선(열 이름 → 글) — 지금 편집 표 칸 설정의 help(「Cutoff일수」). */
  column_help?: Record<string, string>
  fingerprint: string
  missing: string[]
  processes: string[]
  locked: string | null
  can_save: boolean
  labels: Record<string, string>
  /** 「표 보기」 공정 거름 선택지 글자(원본 → 보이는 글자 — 겹친 표시명은 「표시명 (원본)」). 표시명이 없으면 빈 사전. */
  filter_labels?: Record<string, string>
  missing_text: string | null
  /** missing_text 에서 굵게 그릴 말(지금 「**빠집니다**」 — 이름은 평문). */
  missing_strong?: string | null
  /** 폼 오른쪽 위 왕복 양식 CSV 단추(지금 _render_roundtrip_csv — 내려받기 등급 밖이면 null). */
  csv?: { label: string; href: string } | null
}

export function useCutoff(open: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'cutoff'],
    queryFn: () => getJson<CutoffPayload>('/equipment/cutoff'),
    staleTime: 0,
    enabled: open,
  })
}

// 같은 탭의 다른 요청(Space 화면 · 확인한 불러오기)이나 남의 저장 뒤 쌍 옮김이 설비 편집본을 새 저장본에서 다시 세워, 옛 번호의
// 요청을 서버가 쓰지 않았다 — 거절 아닌 답(200 `{draftMoved: true}`)이다. 설비 마스터가 편집본을 다시 열고(불러온 목록은 다시 선 표가
// 잇는다) 부른 자리는 알리지 않는다(작은 편집표 · 상세 · 가져오기 창구의 같은 답도 이 한 줄로 모은다). 지금 앱은 그 회차 편집을 버린
// 알림(쌍 옮김 SB-14 · 다시 세운 알림) 하나로 끝내고 오류 줄 · 콘솔 409 가 없다(ES6 (가)).
export const DRAFT_MOVED_EVENT = 'capa-equipment-draft-moved'

/** 옛 번호 요청의 답 — 부른 자리는 이 오류를 받으면 알리지 않고 그친다(`isDraftMoved`). 다시 열기는 DRAFT_MOVED_EVENT 가 맡는다. */
export class DraftMovedError extends ApiError {
  constructor() {
    super(200, 'http', 'draft_moved', null)
  }
}

export function isDraftMoved(error: unknown): error is DraftMovedError {
  return error instanceof DraftMovedError
}

// 남의 저장(같은 설비 쌍의 저장본이 옮음) 뒤 이 탭의 첫 조작(설비 마스터 칸 고침 · 불러오기 · 작은 편집표 「편집본에 적용」)의 답 —
// 서버는 그 누름을 얹지 않고 최신 저장본으로 다시 연 편집본 전체를 싣는다(200 `{draftReopened: 편집본}` — others-save (나), 지금 앱은
// 다음 조작 때 다시 세움). 설비 마스터가 그 편집본을 들이고 알린다(event detail — 다시 묻지 않음). 부른 자리는 옛 번호 답처럼 그치고,
// 작은 편집표는 거절 글(`refusal` — 지금 「…이번 제출은 반영하지 않았습니다…」)을 제 자리에 알린다.
export const DRAFT_REOPENED_EVENT = 'capa-equipment-draft-reopened'

/** 남의 저장 뒤 다시 연 편집본 답 — 옛 번호 답의 한 갈래(`isDraftMoved` 도 참)라 부른 자리는 알리지 않고 그친다. */
export class DraftReopenedError extends DraftMovedError {
  readonly refusal: string | null
  constructor(refusal: string | null) {
    super()
    this.refusal = refusal
  }
}

/** 작은 편집표가 제 자리에 알릴 거절 글(남의 저장 뒤 다시 연 편집본 답에 실린 것) — 없으면 null. */
export function reopenedRefusal(error: unknown): string | null {
  return error instanceof DraftReopenedError ? error.refusal : null
}

function movedAnswer(data: unknown): boolean {
  return typeof data === 'object' && data !== null && (data as { draftMoved?: unknown }).draftMoved === true
}

function reopenedAnswer(data: unknown): data is { draftReopened: unknown; refusal?: unknown } {
  return typeof data === 'object' && data !== null && typeof (data as { draftReopened?: unknown }).draftReopened === 'object' && (data as { draftReopened?: unknown }).draftReopened !== null
}

/** 쓰기 창구 — 봉투를 풀고, 거절이면 서버가 지은 글을 실은 ApiError, 옛 번호 요청의 답이면 DraftMovedError(다시 열라는 신호를 낸 뒤). */
export async function send<T>(method: string, path: string, body?: unknown, query = '', extra: Record<string, string> = {}): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}${query}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders(), ...extra },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  notePairMove(response)
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', payload.error ?? null, payload.message ?? null)
  if (movedAnswer(payload.data)) {
    window.dispatchEvent(new Event(DRAFT_MOVED_EVENT))
    throw new DraftMovedError()
  }
  if (reopenedAnswer(payload.data)) {
    const refusal = typeof payload.data.refusal === 'string' ? payload.data.refusal : null
    window.dispatchEvent(new CustomEvent(DRAFT_REOPENED_EVENT, { detail: payload.data.draftReopened }))
    throw new DraftReopenedError(refusal)
  }
  return payload.data
}

export type SaveAnswer = { saved: boolean; message: string }
/** 입력 비가동 저장 답 — 새 일정 리비전을 썼으면 이 탭이 옮길 쌍(follow, 옮길 것이 없으면 null). */
export type ManualSaveAnswer = SaveAnswer & { follow?: { scenario_id: string; schedule_revision_id: string } | null }

export function saveCutoff(rows: CutoffRow[], fingerprint: string): Promise<SaveAnswer> {
  return send<SaveAnswer>('PUT', '/equipment/cutoff', { rows, fingerprint })
}

export function periodQuery(source: Source): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** `official` 은 누른 화면이 본 역할(공식 설비 시나리오인가)이다 — 그 사이 바뀌었으면 서버가 쓰지 않는다. */
export function saveManual(source: Source, body: { draft_id: string; expected_rev: number; saved_by: string; note: string; official: boolean }) {
  return send<ManualSaveAnswer>('PUT', '/equipment/manual-downtime', body, periodQuery(source))
}

export function block<T>(data: ViewData | undefined, name: string): T | undefined {
  return data?.blocks[name] as T | undefined
}

/** 「Static 대비 일정」 고른 값(지금 패널 세션 칸 — 공정 · 조회 결과 · 표시 · 호기 필터 · 분류 · 고른 칸). 화면 값 칸에 둔다. */
export type GapPicks = {
  process: string | null
  result: string
  detail: string
  ucols: readonly string[]
  uvals: Readonly<Record<string, readonly string[]>>
  cats: readonly string[]
  /** 고른 칸 — (범위 지문, 달, 행 id). 지문이 지금 범위와 다르면 서버가 버린다(지금 open_sheet_cell). */
  cell: readonly [string, number, string] | null
}

export const GAP_EMPTY: GapPicks = {
  process: null,
  result: '가용대수 비교',
  detail: '시트',
  ucols: [],
  uvals: {},
  cats: [],
  cell: null,
}

export function gapSearch(source: Source, explore: ExploreQuery, picks: GapPicks, theme: string): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (explore.start) params.set('start', explore.start)
  if (explore.end) params.set('end', explore.end)
  if (picks.process) params.set('process', picks.process)
  params.set('result', picks.result)
  params.set('detail', picks.detail)
  if (picks.ucols.length) {
    params.set('ucols', JSON.stringify(picks.ucols))
    for (const column of picks.ucols) {
      const values = picks.uvals[column] ?? []
      if (values.length) params.set(`u.${column}`, JSON.stringify(values))
    }
  }
  if (picks.cats.length) params.set('cats', JSON.stringify(picks.cats))
  if (picks.cell) params.set('cell', picks.cell.join('|'))
  params.set('theme', theme)
  return `?${params.toString()}`
}

/** 「Static 대비 일정」 덩이 — 이 탭을 볼 때만 부른다(시뮬레이션 DB 를 읽는 탭). 조건을 바꾸는 동안 앞 결과를 둔다. 탭이 다시 보일
 * 때는 늘 한 번 다시 묻는다(useStaleWhenHidden — 고른 값마다의 답 모두). */
export function useGapView(query: string, enabled: boolean) {
  useStaleWhenHidden([SCREEN, 'gap'], enabled)
  return useQuery({
    queryKey: [SCREEN, 'gap', query],
    queryFn: () => getJson<ViewData>(`/views/available-equipment/gap${query}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

/** 시트 · 호기 목록 내려받기 주소 — 그림 테마는 빼고 고른 설비 쌍을 싣는다(내려받기는 머리를 못 실음). */
export function gapFileHref(name: 'sheet.csv' | 'sheet.xlsx' | 'units.csv' | 'units.xlsx', query: string): string {
  const params = new URLSearchParams(query)
  params.delete('theme')
  params.delete('cell')
  const pair = equipmentPairParam()
  if (pair) params.set('eq_pair', pair)
  return `${API_PREFIX}/views/available-equipment/gap/${name}?${params.toString()}`
}

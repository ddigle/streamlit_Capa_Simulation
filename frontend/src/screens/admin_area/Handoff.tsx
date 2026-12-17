// Purpose: Admin 「전달 묶음」 면(보드 답 D4-C) — 업데이트 때 사내 에이전트에게 건넬 칸 열둘을 서버가 지은 한 덩이 글로 보이고 「다시 짓기」 · 「.txt」 · 「묶음 복사」 한 번으로 건넨다.
// 글은 창구 POST /admin/handoff(api/handoff_bundle — 허용 꼴 거름 · 상한 · 끝 줄 셈)가 짓는다. 이 화면은 Alarm(이 탭)의 열린 상태 알림 줄
// (코드 · 단계 · 처음 · 마지막 · 횟수 · 화면 이름만 — 짧은 글 · 전문은 보내지 않음)을 본문으로 보낸다. 「묶음 복사」 는 누르는 순간 지금 값으로
// 다시 지어 복사하고(다시 짓기가 실패하면 복사하지 않는다), 「.txt」 는 보이는 같은 글을 파일로 내린다. 클립보드가 막히면 글 칸을 고른 채 Ctrl+C 를 청한다(지금 「복사」 와 같은 물러섬).
// 왼쪽 칸 목록(칸마다 줄 수 · 없으면 「없음」)을 누르면 글 칸이 그 칸으로 간다. 칸마다 있는 「복사」 는 그대로다(D4-C 줄 4).
// 「운영 탐침」 면이 서는 사람이면 이 탭이 잰 탐침 낱말 넷(끊김 · 머리 · 유예 · 겹침 — 탐침 모듈 handoffTokens)도 보낸다 — 서버가 정한 꼴만
// 받아 압축 줄에 「한 줄 복사」 와 같은 꼴로 다시 짓는다(MB-ADMIN ①). 탐침 면 값이 아직 없으면 그 읽기를 기다린 뒤 짓는다.
import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { alertsStore, type AlarmRow } from '../../state/alerts.ts'
import { writeClipboard } from '../../ui/clipboard.ts'
import { SCREEN, send } from './api.ts'
import { probeTokens, readProbe, type OpsProbe } from './OpsProbe.tsx'
import { Button, COPIED_MESSAGE, MANUAL_MESSAGE } from './parts.tsx'

/** 목록 줄 이름 — 배포 · 업데이트 무리 끝(새 이름 — 보드 답 D4-A · D4-C). */
export const HANDOFF = '전달 묶음'
export const HANDOFF_BLOCK = `${SCREEN}/handoff`
export const HANDOFF_KEY = [SCREEN, 'handoff'] as const
const REBUILD_LABEL = '다시 짓기'
const FILE_LABEL = '.txt'
const COPY_LABEL = '묶음 복사'
const COPIED_MS = 1800

export type HandoffSection = { name: string; present: boolean; lines: number; left: number }
export type Handoff = {
  text: string
  sections: HandoffSection[]
  present: number
  total: number
  /** 끝 줄과 같은 셈 — 끝 줄 위 글의 줄 · 글자(붙여넣은 글과 견주는 수). */
  lines: number
  chars: number
  hidden: number
  built: string
  file: string
}

/** 보내는 알림 줄 — 열린 상태 알림(확인 · 조치 · 오류)만, 글 없이(서버가 같은 거름을 다시 건다). */
export function openAlarms(rows: readonly AlarmRow[]): Record<string, unknown>[] {
  return rows
    .filter((row) => row.kind === 'state' && row.resolvedAt === null && (row.level === 'check' || row.level === 'action' || row.level === 'error'))
    .map((row) => ({ code: row.code, kind: row.kind, level: row.level, first: row.first, last: row.at, n: row.n, page: row.page, resolved: false }))
}

async function build(client: QueryClient, probe: OpsProbe | undefined): Promise<Handoff> {
  // 면 값 없이 지으면 서버가 탐침 칸을 「안 잼」 으로 세운다 — 면 쿼리가 걷혔거나 아직 읽는 중이면 그 값을 기다린다.
  const tokens = await probeTokens(probe ?? (await readProbe(client)))
  const body: Record<string, unknown> = { alarms: openAlarms(alertsStore.getState().rows) }
  if (tokens) body['probe'] = tokens
  const answer = await send('POST', '/admin/handoff', body)
  const blocks = (answer.data?.blocks ?? {}) as Record<string, Handoff | undefined>
  const bundle = answer.ok ? blocks[HANDOFF_BLOCK] : undefined
  if (!bundle) throw new Error(answer.message || '전달 묶음을 짓지 못했습니다')
  return bundle
}

/** 묶음 — 고를 때 · 「다시 짓기」 · 「묶음 복사」 마다 지금 값으로 다시 짓는다(메모리 · 진단 줄은 그 pod 메모리에만 있다). */
export function useHandoff(enabled: boolean, probe?: OpsProbe) {
  const client = useQueryClient()
  // 창으로 돌아올 때 다시 짓지 않는다 — 붙여넣고 돌아온 사이 글이 바뀌지 않게(다시 짓기는 고름 · 단추로만).
  return useQuery({ queryKey: HANDOFF_KEY, queryFn: () => build(client, probe), enabled, staleTime: 0, retry: false, refetchOnWindowFocus: false })
}

function download(text: string, name: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 0)
}

/** 글 칸을 그 칸 머리(`[이름]`)로 — 고르고 그 줄이 위에 오게 굴린다. */
function reveal(area: HTMLTextAreaElement | null, text: string, name: string): void {
  if (!area) return
  const head = `[${name}]`
  const at = text.indexOf(head)
  if (at < 0) return
  area.focus({ preventScroll: true })
  area.setSelectionRange(at, at + head.length)
  const line = text.slice(0, at).split('\n').length - 1
  const height = Number.parseFloat(getComputedStyle(area).lineHeight) || 20
  area.scrollTop = line * height
}

export function HandoffPane(props: { enabled: boolean; probe?: OpsProbe | undefined }) {
  const query = useHandoff(props.enabled, props.probe)
  const bundle = query.data ?? null
  const [state, setState] = useState('')
  const area = useRef<HTMLTextAreaElement>(null)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  const busy = query.isFetching
  const problem = query.error instanceof Error ? query.error.message : ''

  const copied = () => {
    setState(COPIED_MESSAGE)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setState((now) => (now === COPIED_MESSAGE ? '' : now)), COPIED_MS)
  }
  const manual = () => {
    setState(MANUAL_MESSAGE)
    area.current?.focus({ preventScroll: true })
    area.current?.select()
  }
  // 누르는 순간 지금 값으로 다시 지은 글만 복사한다 — 다시 짓기가 실패하면(앞 pod 의 묶음 · 낡은 글) 복사하지 않고 오류 글만 둔다.
  const copy = async () => {
    const fresh = await query.refetch()
    if (fresh.isError || !fresh.data) {
      setState('')
      return
    }
    writeClipboard(fresh.data.text, copied, manual)
  }
  const caption = bundle
    ? [`칸 ${bundle.present}/${bundle.total}`, `${bundle.lines.toLocaleString('en-US')}줄`, `${bundle.chars.toLocaleString('en-US')}자`, `가림 ${bundle.hidden}`, bundle.built].join(' · ')
    : ''
  return (
    <div className="adm-pane-diag adm-handoff" data-key="admin_area_handoff">
      <div className="adm-heading-row adm-pane-head">
        <div className="adm-heading-box">
          <h2 className="adm-pane-title">{HANDOFF}</h2>
          {caption ? (
            <span className="adm-caption adm-version" title={caption}>
              {caption}
            </span>
          ) : null}
        </div>
        <div className="adm-heading-tools adm-heading-tools-end">
          {state ? <output className="adm-diag-copy-state">{state}</output> : null}
          <Button label={REBUILD_LABEL} icon="refresh" disabled={busy} onClick={() => void query.refetch()} name="admin_area_handoff_rebuild" />
          <Button label={FILE_LABEL} icon="download" disabled={!bundle} onClick={() => bundle && download(bundle.text, bundle.file)} name="admin_area_handoff_file" />
          <Button label={COPY_LABEL} icon="content_copy" kind="primary" disabled={busy && !bundle} onClick={() => void copy()} name="admin_area_handoff_copy" />
        </div>
      </div>
      {problem ? <p className="adm-caption">{problem}</p> : null}
      {bundle ? (
        <div className="adm-handoff-body">
          <ul className="adm-handoff-cells" aria-label="칸">
            {bundle.sections.map((section) => (
              <li key={section.name}>
                <button type="button" className="adm-handoff-cell" data-present={section.present || undefined} onClick={() => reveal(area.current, bundle.text, section.name)}>
                  <span className="adm-dot" data-tone={section.present ? 'ok' : 'off'} aria-hidden="true" />
                  <span className="adm-handoff-cell-name">{section.name}</span>
                  <span className="adm-handoff-cell-count">{section.present ? section.lines.toLocaleString('en-US') : '없음'}</span>
                  {section.left ? <span className="adm-handoff-cell-left">남김 {section.left.toLocaleString('en-US')}</span> : null}
                </button>
              </li>
            ))}
          </ul>
          <textarea ref={area} className="adm-handoff-text" readOnly aria-label={HANDOFF} value={bundle.text} spellCheck={false} />
        </div>
      ) : null}
    </div>
  )
}

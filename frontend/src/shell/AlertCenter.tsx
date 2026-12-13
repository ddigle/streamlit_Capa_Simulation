// Purpose: 알림 칸 — 오른쪽 아래 알림창(맨 앞에 단계 글자 — 색만으로 가르지 않음 · 같은 알림은 「×n」 · 상태 열쇠 하나에 한 칸) · 머리 Alarm 패널(지금 alert_center 판 꼴 — 줄 · 안 읽음 띠 · 로그 펼침과 복사 · 딸린 표와 CSV · 단계 · 화면 · 공정 거르기 · 닫힌 것 숨김 · 모두 읽음 · 「정본 아님」 표지의 줄 찾기).
// 글은 서버가 지은 그대로(alerts 표지)이고 칸 글은 지금 알림 칸 글 표다.
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import type { AlertTable } from '../api/types.ts'
import {
  NO_FILTER,
  TOAST_MS,
  alarmPages,
  alarmProcesses,
  alertsStore,
  processRows,
  useAlerts,
  visibleRows,
  type AlarmFilter,
  type AlarmRow,
} from '../state/alerts.ts'
import { fill } from './PageTabs.tsx'

/** 알림에 딸린 표의 CSV — 머리 줄 + 행(원본 값). 쉼표 · 따옴표 · 줄바꿈이 든 칸은 따옴표로 감싼다(지금 alert_center `tableCsv` — BOM 은
 *  내려받을 때 붙인다). */
export function tableCsv(table: AlertTable): string {
  const cell = (value: unknown) => {
    if (value === null || value === undefined) return ''
    const text = String(value)
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  return [table.columns, ...table.rows].map((row) => row.map(cell).join(',')).join('\r\n')
}

/** 표 칸에 보일 글 — 화면 표시명(`shown`)이 있으면 그것, 수는 끝자리를 넷까지만(지금 `tableCell`). */
export function tableCell(table: AlertTable, column: string, value: string | number | null | undefined): string {
  if (value === null || value === undefined) return ''
  const shown = table.shown?.[column]
  if (shown && Object.prototype.hasOwnProperty.call(shown, String(value))) return String(shown[String(value)])
  if (typeof value === 'number' && !Number.isInteger(value)) return String(Number(value.toFixed(4)))
  return String(value)
}

/** 앞부분만 실은 표인가(`alert_table(clip=True)`) — CSV 는 그 화면 단추 몫이고 표 머리는 「앞 n건 · 전체 m건」 이다. */
function tableClipped(table: AlertTable): boolean {
  return Number(table.total || 0) > table.rows.length
}

function downloadTable(table: AlertTable): void {
  const blob = new Blob([`\ufeff${tableCsv(table)}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = String(table.file || 'table.csv')
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 0)
}

function two(value: number): string {
  return String(value).padStart(2, '0')
}

function time(at: number): string {
  const date = new Date(at)
  return `${two(date.getHours())}:${two(date.getMinutes())}`
}

function seconds(at: number): string {
  return `${time(at)}:${two(new Date(at).getSeconds())}`
}

/** 복사 글의 시각 — 다른 곳에 붙여 넣으므로 날짜까지 적는다(지금 `stamp`). */
function stamp(at: number): string {
  const date = new Date(at)
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())} ${seconds(at)}`
}

/** 「정본 아님」 표지가 연 줄이 빛나는 시간(지금 openAlarmAt 1600). */
const FLASH_MS = 1600

/** 「복사했습니다」 가 서 있는 시간(지금 COPIED_MS). */
const COPIED_MS = 1800

/** 상태 알림 줄의 표지(지금 `stateMark`) — open · scope · changed · resolved, 사건 알림 줄은 null(풀린 것으로 걷은 사건 줄 — 알림 칸
 *  `settle` — 만 resolved). */
function stateMark(row: AlarmRow): 'open' | 'scope' | 'changed' | 'resolved' | null {
  if (row.kind !== 'state') return row.resolvedAt !== null ? 'resolved' : null
  if (row.resolvedAt === null) return 'open'
  if (row.resolvedWhy === 'scope') return 'scope'
  return row.resolvedWhy === 'changed' ? 'changed' : 'resolved'
}

/** 로그 칸 짝(지금 `logPairs`) — 코드 · 처음 · 마지막 · 화면 · 계기 · 범위 · 닫힘 · 원본 오류. 복사(`forCopy`)는 시각에 날짜를 붙이고 끝에
 *  전문 · 딸린 표(이름 · 행 수만)를 더한다. */
export function logPairs(row: AlarmRow, levels: Record<string, string>, t: Record<string, string>, forCopy: boolean): [string, string][] {
  const at = forCopy ? stamp : seconds
  const closedAt = forCopy ? stamp : time
  const page = row.page && row.tab ? `${row.page} › ${row.tab}` : row.page
  const fallback = row.kind === 'state' ? (row.opened === 'change' ? t.cause_change : t.cause_new) : t.cause_event
  const pairs: [string, string][] = [
    [t.log_code ?? '', `${row.code} · ${levels[row.level] ?? row.level} · ${row.kind === 'state' ? t.kind_state : t.kind_event}`],
    [t.log_first ?? '', at(row.first)],
    [t.log_last ?? '', at(row.at) + (row.n > 1 ? ` (${fill(t.log_times ?? '', { n: row.n })})` : '')],
    [t.log_page ?? '', page || '—'],
    [t.log_cause ?? '', row.cause || fallback || '—'],
  ]
  if (row.scopeLabel) pairs.push([t.log_scope ?? '', row.scopeLabel])
  const mark = stateMark(row)
  if (mark === 'scope' && row.resolvedAt !== null) pairs.push([t.log_scope_moved ?? '', closedAt(row.resolvedAt)])
  else if (mark === 'changed' && row.resolvedAt !== null) pairs.push([t.log_content_moved ?? '', closedAt(row.resolvedAt)])
  else if (mark) {
    const why = row.resolvedWhy === 'gone' ? (t.resolved_gone ?? '') : ''
    pairs.push([t.log_resolved ?? '', mark === 'resolved' && row.resolvedAt !== null ? `${closedAt(row.resolvedAt)} — ${why}` : (t.not_yet ?? '')])
  }
  if (row.detail) pairs.push([t.log_detail ?? '', row.detail])
  if (forCopy) {
    pairs.push([t.log_full ?? '', row.full])
    for (const table of row.tables.filter((item) => item && Array.isArray(item.rows))) {
      const count = Number(table.total || table.rows.length)
      const value = tableClipped(table)
        ? fill(t.log_table_value_clipped ?? '', { title: table.title || '', n: table.rows.length.toLocaleString(), total: count.toLocaleString() })
        : fill(t.log_table_value ?? '', { title: table.title || '', n: count.toLocaleString() })
      pairs.push([t.log_table ?? '', value])
    }
  }
  return pairs
}

/** 로그 복사 글(지금 `copyText`) — (이름, 값) 짝을 「이름: 값」 줄로. 빈 값은 빼고, 여러 줄 값은 다음 줄부터 두 칸 들여 잇는다. */
export function copyText(pairs: readonly [string, string][]): string {
  const lines: string[] = []
  for (const [name, raw] of pairs) {
    const value = String(raw ?? '').replace(/\r\n?/g, '\n').trim()
    if (!name || !value) continue
    lines.push(value.includes('\n') ? `${name}:\n  ${value.split('\n').join('\n  ')}` : `${name}: ${value}`)
  }
  return lines.join('\n')
}

/** 줄의 로그 상자(지금 `logRows`) — 짝 목록과 「복사」(클립보드에 넣으면 「복사했습니다」 를 잠깐, 막히면 고른 글을 든 읽기 전용 칸을
 *  세우고 Ctrl+C 를 청한다 — 지금 `copyLog` · `showManualCopy`). 손 복사 칸은 판을 다시 그려도 그 줄에 남는다(지금 C.manualCopy). */
function LogBox(props: {
  row: AlarmRow
  levels: Record<string, string>
  texts: Record<string, string>
  manual: boolean
  onManual: (on: boolean) => void
}) {
  const { row, levels, texts } = props
  const [status, setStatus] = useState(props.manual ? (texts.log_copy_manual ?? '') : '')
  const area = useRef<HTMLTextAreaElement>(null)
  const timer = useRef<number | null>(null)
  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current)
  }, [])
  const content = () => copyText(logPairs(row, levels, texts, true))
  const manual = () => {
    props.onManual(true)
    setStatus(texts.log_copy_manual ?? '')
    window.requestAnimationFrame(() => {
      area.current?.focus({ preventScroll: true })
      area.current?.select()
    })
  }
  const copy = () => {
    let clip: Clipboard | null = null
    try {
      clip = window.isSecureContext && typeof navigator.clipboard?.writeText === 'function' ? navigator.clipboard : null
    } catch {
      clip = null
    }
    if (!clip) {
      manual()
      return
    }
    try {
      clip.writeText(content()).then(() => {
        props.onManual(false)
        setStatus(texts.log_copied ?? '')
        if (timer.current !== null) window.clearTimeout(timer.current)
        timer.current = window.setTimeout(() => setStatus((held) => (held === (texts.log_copied ?? '') ? '' : held)), COPIED_MS)
      }, manual)
    } catch {
      manual()
    }
  }
  return (
    <div className="capa-alarm-logbox">
      <dl>
        {logPairs(row, levels, texts, false).map(([name, value], index) => (
          <Fragment key={index}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </Fragment>
        ))}
      </dl>
      <div className="capa-alarm-logacts">
        <button type="button" className="capa-alarm-link" title={texts.log_copy_title} onClick={copy}>
          {texts.log_copy}
        </button>
        {/* 결과 글 칸(지금 span role status · aria-live polite). */}
        <output className="capa-alarm-copystate" aria-live="polite">
          {status}
        </output>
      </div>
      {props.manual ? (
        <textarea ref={area} className="capa-alarm-copyarea" readOnly rows={6} aria-label={texts.log_copy_title} value={content()} />
      ) : null}
    </div>
  )
}

/** 딸린 표 상자(지금 `tableBox`) — 머리(이름 · 행 수 · 빈 칸 · 「CSV 내려받기」 글 단추)와 판 폭 안에서 굴리는 표. 앞부분만 실은 표 ·
 *  CSV 를 막은 표(`csv: false`)는 내려받기를 세우지 않는다. 풀이가 있는 열 머리는 점선 밑줄 · 풍선. */
function TableBox(props: { table: AlertTable; texts: Record<string, string> }) {
  const { table, texts } = props
  const total = Number(table.total || table.rows.length).toLocaleString()
  const clipped = tableClipped(table)
  const helps = table.help && typeof table.help === 'object' ? table.help : {}
  return (
    <div className="capa-alarm-tablebox">
      <div className="capa-alarm-thead">
        <b>{table.title}</b>
        <span className="capa-alarm-count">
          {clipped ? fill(texts.table_rows_clipped ?? '', { n: table.rows.length.toLocaleString(), total }) : fill(texts.table_rows ?? '', { n: total })}
        </span>
        <span className="capa-alarm-grow" />
        {!clipped && table.csv !== false ? (
          <button type="button" className="capa-alarm-link" onClick={() => downloadTable(table)}>
            {texts.table_csv}
          </button>
        ) : null}
      </div>
      {/* 표 칸 굴림 상자는 키보드로도 굴린다(지금 tscroll tabIndex 0). */}
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex */}
      <div className="capa-alarm-tscroll" tabIndex={0}>
        <table>
          <thead>
            <tr>
              {table.columns.map((column) => {
                const help = Object.prototype.hasOwnProperty.call(helps, column) ? String(helps[column]) : ''
                return (
                  <th key={column} className={help ? 'is-hint' : undefined} title={help || undefined}>
                    {column}
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((values, index) => (
              <tr key={index}>
                {table.columns.map((column, cellIndex) => {
                  const value = Array.isArray(values) ? values[cellIndex] : null
                  return (
                    <td key={column} className={typeof value === 'number' ? 'is-num' : undefined}>
                      {tableCell(table, column, value)}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

/** 닫힌 줄의 글 — 범위 바뀜 · 내용 바뀜 · 해소(지금 alert_center 패널 `scope_moved` · `content_moved` · `resolved`). */
function closedText(row: AlarmRow, texts: Record<string, string>): string {
  if (row.resolvedWhy === 'scope') return texts.scope_moved ?? texts.resolved ?? ''
  if (row.resolvedWhy === 'changed') return texts.content_moved ?? texts.resolved ?? ''
  return texts.resolved ?? ''
}

/** 줄에 「그 화면으로」 를 세우는가(지금 `showsGo`) — 지금 화면을 가리키는 줄은 열 탭이 있을 때만 할 일이 있다. */
export function showsGo(href: string, tab: string, here: string): boolean {
  return typeof href === 'string' && (href !== here || Boolean(tab))
}

/** Alarm 줄 하나(지금 paintList 의 li.item) — 윗줄: 단계 글자 · 전문(두 줄에서 자름, 풍선에 전문). 아랫줄(흐린 작은 글): 화면 · 시각
 *  (「· ×n」) · 상태 줄 표지 · 오른쪽 끝 글 단추(「그 화면으로」 · 「<표> 보기」 · 「로그」). 펼친 로그 · 표는 줄 아래. */
function Row(props: {
  row: AlarmRow
  levels: Record<string, string>
  texts: Record<string, string>
  here: string
  /** 판을 그린 때 안 읽던 줄인가 — 왼쪽 단계 색 띠(지금 .item.unread). */
  unread: boolean
  openTables: ReadonlySet<string>
  onTable: (key: string) => void
  logOpen: boolean
  onLog: () => void
  manual: boolean
  onManual: (on: boolean) => void
  onGo: (href: string, row?: AlarmRow) => void
  /** 공정 거르기 동안 그 공정이 이 줄의 딸린 표에 든 줄 수(개편 views-14 — 「(n)」). 거르지 않으면 null. */
  processRows?: number | null
}) {
  const { row, texts } = props
  // 안내 줄은 로그가 없다(지금 row.level !== 'info'). 펼치면 윗줄 전문을 끝까지 보인다(자리에 마크만 남은 오류는 여기가 글을 읽는 자리).
  const hasLog = row.level !== 'info'
  // 줄의 화면 칸 — 화면 안 탭이 있으면 「화면 › 탭」(지금 pageLabel).
  const page = row.page && row.tab ? `${row.page} › ${row.tab}` : row.page
  const tables = row.tables.filter((table) => table && Array.isArray(table.rows))
  return (
    // 줄은 F8 이 초점을 두는 자리(tabIndex -1 — Tab 차례에는 들지 않음). 줄 자체에 초점이 있을 때 Enter 면 「그 화면으로」(판이 문서에서
    // 잡음 — 개편 shell-15).
    <li
      className="capa-alarm-row"
      data-level={row.level}
      data-code={row.code}
      data-row={row.id}
      data-unread={props.unread || undefined}
      data-logopen={(hasLog && props.logOpen) || undefined}
      tabIndex={-1}
    >
      <div className="capa-alarm-line">
        <span className="capa-level" data-level={row.level}>
          {props.levels[row.level] ?? row.level}
        </span>
        <span className="capa-alarm-tx" title={row.full}>
          {row.full}
        </span>
        {props.processRows !== null && props.processRows !== undefined ? (
          <span className="capa-alarm-proc" data-testid="capa-alarm-proc">{`(${props.processRows})`}</span>
        ) : null}
      </div>
      <div className="capa-alarm-meta">
        {page ? <span>{page}</span> : null}
        <span className="capa-alarm-time">{`${time(row.at)}${row.n > 1 ? ` · ×${row.n}` : ''}`}</span>
        {stateMark(row) !== null ? (
          <span className="capa-alarm-state" data-open={row.resolvedAt === null || undefined}>
            {row.resolvedAt === null ? texts.open : fill(closedText(row, texts), { time: time(row.resolvedAt) })}
          </span>
        ) : null}
        <span className="capa-alarm-acts">
          {showsGo(row.href, row.tab, props.here) ? (
            <button type="button" className="capa-alarm-link" data-key="alert_center_go" onClick={() => props.onGo(row.href, row)}>
              {texts.go}
            </button>
          ) : null}
          {tables.map((table, index) => {
            const key = `${row.id}:${index}`
            return (
              <button
                key={key}
                type="button"
                className="capa-alarm-link"
                aria-expanded={props.openTables.has(key)}
                onClick={() => props.onTable(key)}
              >
                {fill(texts.table_open ?? '', { title: table.title || '' })}
              </button>
            )
          })}
          {hasLog ? (
            <button type="button" className="capa-alarm-link" aria-expanded={props.logOpen} onClick={props.onLog}>
              {texts.log}
            </button>
          ) : null}
        </span>
      </div>
      {hasLog && props.logOpen ? (
        <LogBox row={row} levels={props.levels} texts={texts} manual={props.manual} onManual={props.onManual} />
      ) : null}
      {tables.map((table, index) =>
        props.openTables.has(`${row.id}:${index}`) ? <TableBox key={`${row.id}:${index}`} table={table} texts={texts} /> : null,
      )}
    </li>
  )
}

/** 시선 끌기 값(지금 alerts.attention_payload — 알림 칸 data `limits` 와 같은 열쇠, 모두 ms). */
export type Attention = { attention_ms: number; easing: string; hit_ms: number; fade_ms: number; still_ms: number }

export type PopupRules = {
  ms: Readonly<Record<string, number>>
  limit: number
  /** 반복 창(ms — 지금 alerts.REPEAT_WINDOW_SECONDS). */
  repeat_ms?: number | undefined
  attention?: Attention | undefined
}

let frameNode: HTMLElement | null = null

/** 같은 알림 시선 끌기(지금 alert_center `attract` — D4 A 한 겹) — 창 가장자리(4px 안쪽, 둥글기 14px) 테두리가 알림창 둘레(5px 밖,
 *  둥글기 9px)로 모이고, 닿으면 걷히며 칸 테두리가 단계 색 + 빛 고리로 잠깐 선다. 움직임 줄이기 · 움직임을 못 그리는 곳에서는 움직이지
 *  않는 윤곽만 선다. 시간 · 곡선은 서버 값이다(여기에 수를 두지 않는다). 돌던 중 또 나면 처음부터. */
function attract(node: HTMLElement, level: string, look: Attention): void {
  if (!node.isConnected) return
  const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  if (calm || typeof node.animate !== 'function') {
    node.classList.add('is-still')
    window.setTimeout(() => node.classList.remove('is-still'), look.still_ms)
    return
  }
  frameNode?.remove()
  const box = node.getBoundingClientRect()
  const pad = 5
  const edge = 4
  const frame = document.createElement('div')
  frame.className = 'capa-toast-frame'
  frame.dataset.level = level
  frame.setAttribute('aria-hidden', 'true')
  document.body.append(frame)
  frameNode = frame
  const width = window.innerWidth
  const height = window.innerHeight
  const motion = frame.animate(
    [
      { left: `${edge}px`, top: `${edge}px`, width: `${width - 2 * edge}px`, height: `${height - 2 * edge}px`, borderRadius: '14px', opacity: 0, offset: 0 },
      { opacity: 1, offset: 0.12 },
      { left: `${box.left - pad}px`, top: `${box.top - pad}px`, width: `${box.width + 2 * pad}px`, height: `${box.height + 2 * pad}px`, borderRadius: '9px', opacity: 1, offset: 1 },
    ],
    { duration: look.attention_ms, easing: look.easing, fill: 'both' },
  )
  motion.finished
    .then(() => {
      node.classList.add('is-hit')
      window.setTimeout(() => node.classList.remove('is-hit'), look.hit_ms)
      return frame.animate([{ opacity: 1 }, { opacity: 0 }], { duration: look.fade_ms, fill: 'forwards' }).finished
    })
    .then(() => {
      frame.remove()
      if (frameNode === frame) frameNode = null
    })
    .catch(() => frame.remove())
}

/** 칸 하나의 시계 — 건 차례(serial) · 걷힐 때(due) · 걸린 setTimeout(멈춘 동안 null) · 멈춘 동안 남은 시간(left — 멈춤이 아니면
 *  null). */
type ToastClock = { timer: number | null; serial: number; due: number; left: number | null }

/** 이 자리(문서 좌표)가 든 알림창 칸 — 칸은 누름을 받지 않으므로(pointer-events:none) 마우스 자리를 칸 사각형과 견준다. 넓이가 없는
 *  칸(그리기 전 · 숨은 칸)은 잡지 않는다. */
export function toastAt(nodes: ReadonlyMap<string, HTMLElement>, x: number, y: number): string | null {
  for (const [id, node] of nodes) {
    const box = node.getBoundingClientRect()
    if (box.width > 0 && box.height > 0 && x >= box.left && x < box.right && y >= box.top && y < box.bottom) return id
  }
  return null
}

/** 알림창 — 지금 alert_center 규칙: 칸마다 제 단계 시간(안내 8초 · 그 밖 15초) 뒤 걷히고, 새 칸이 와도 앞 칸의 시계를 다시
 *  세우지 않는다. 한꺼번에 서는 칸은 상한(3)까지 — 넘치면 단계가 가장 낮은 칸, 같은 단계면 먼저 선 칸부터 걷고(UI-NTF-01), 방금
 *  누른 동작의 결과 칸은 제 시간 동안 넷째 칸으로 남는다(좁은 창에서도 같은 상한). 같은 사건 알림이 반복 창 안에 다시 나면 앞 칸이
 *  구석으로 옮아 「×n」 을 달고 그 칸의 시계만 다시 서며 시선을 한 번 끈다(UI-NTF-07).
 *  마우스가 칸 위에 있는 동안은 그 칸 시계를 멈추고(남은 시간을 듦) 떠나면 남은 만큼 더 선다 — 칸은 누름을 받지 않은 채(문서
 *  pointermove 를 칸 사각형과 견줌), 칸 자리를 누르면 밑의 것이 눌리고 그 칸은 곧바로 걷힌다(개편 shell-07 — toast-timer (가)). */
export function AlertToasts(props: { levels: Record<string, string>; popups?: PopupRules | undefined }) {
  const rows = useAlerts((state) => state.rows)
  const toasts = useAlerts((state) => state.toasts)
  const live = useAlerts((state) => state.live)
  const limit = props.popups?.limit
  const rules = props.popups?.ms
  const repeatMs = props.popups?.repeat_ms
  const look = props.popups?.attention
  // 칸마다 걸어 둔 시계와 그 시계를 건 차례(serial) — 칸이 다시 서면(차례가 오르면) 시계를 다시 건다.
  const [timers] = useState(() => new Map<string, ToastClock>())
  const nodes = useRef(new Map<string, HTMLElement>())
  const attracted = useRef(new Map<string, number>())
  // 마우스가 든 칸 · 마지막 마우스 자리(창 밖으로 나가면 null) — 칸이 걷히거나 자리를 옮기면 이 자리로 다시 잰다.
  const hovered = useRef<string | null>(null)
  const pointer = useRef<{ x: number; y: number } | null>(null)
  const [clock] = useState(() => {
    const arm = (id: string, ms: number) =>
      window.setTimeout(() => {
        timers.delete(id)
        alertsStore.getState().dismiss(id)
      }, Math.max(0, ms))
    const pause = (id: string) => {
      const held = timers.get(id)
      if (!held || held.left !== null) return
      if (held.timer !== null) window.clearTimeout(held.timer)
      timers.set(id, { ...held, timer: null, left: Math.max(0, held.due - Date.now()) })
    }
    const resume = (id: string) => {
      const held = timers.get(id)
      if (!held || held.left === null) return
      timers.set(id, { ...held, due: Date.now() + held.left, timer: arm(id, held.left), left: null })
    }
    const hover = (next: string | null) => {
      const before = hovered.current
      if (next === before) return
      if (before !== null) resume(before)
      hovered.current = next
      if (next !== null) pause(next)
    }
    const recheck = () => {
      const at = pointer.current
      hover(at ? toastAt(nodes.current, at.x, at.y) : null)
    }
    return { arm, hover, recheck }
  })
  // 상한 · 반복 창은 서버 값 — 넘침은 칸을 세울 때마다 저장소가 걷는다(지금 showPopup 의 overflowVictim).
  useEffect(() => {
    alertsStore.getState().configure(repeatMs, limit)
  }, [repeatMs, limit])
  useEffect(() => {
    for (const id of toasts) {
      const serial = live[id]?.serial ?? 0
      const held = timers.get(id)
      if (held && held.serial === serial) continue
      if (held?.timer != null) window.clearTimeout(held.timer)
      const level = rows.find((row) => row.id === id)?.level ?? 'info'
      // 칸마다 제 시계 — 같은 상태 열쇠의 앞 칸을 갈아 선 칸도 제 단계 시간(8 · 15초)을 새로 센다(개편 toast-timer (가)).
      const left = rules?.[level] ?? TOAST_MS
      const due = Date.now() + left
      // 마우스가 든 채 다시 선 칸은 멈춘 채로 시계를 건다 — 구석으로 옮아 마우스를 떠났으면 아래 다시 재기가 풀어 준다.
      timers.set(
        id,
        hovered.current === id ? { serial, due, timer: null, left } : { serial, due, timer: clock.arm(id, left), left: null },
      )
    }
    for (const [id, held] of timers) {
      if (toasts.includes(id)) continue
      if (held.timer !== null) window.clearTimeout(held.timer)
      timers.delete(id)
    }
    // 칸이 걷히거나 · 서거나 · 구석으로 옮으면 쌓인 자리가 바뀐다 — 그린 뒤 마지막 마우스 자리로 다시 잰다.
    const frame = window.requestAnimationFrame(clock.recheck)
    return () => window.cancelAnimationFrame(frame)
  }, [toasts, rows, rules, timers, live, clock])
  // 마우스 자리 · 칸 자리 누름은 문서에서 잡는다(칸은 누름을 받지 않음). 누름은 막지 않아 밑의 것이 그대로 눌린다.
  useEffect(() => {
    const onMove = (event: PointerEvent) => {
      pointer.current = { x: event.clientX, y: event.clientY }
      clock.recheck()
    }
    const onDown = (event: PointerEvent) => {
      pointer.current = { x: event.clientX, y: event.clientY }
      const id = toastAt(nodes.current, event.clientX, event.clientY)
      if (id === null) return
      const held = timers.get(id)
      if (held?.timer != null) window.clearTimeout(held.timer)
      timers.delete(id)
      if (hovered.current === id) hovered.current = null
      alertsStore.getState().dismiss(id)
    }
    // 마우스가 창 밖으로 나가면 어느 칸에도 없다(구석 칸이 멈춘 채 남지 않게).
    const onOut = (event: PointerEvent) => {
      if (event.relatedTarget !== null) return
      pointer.current = null
      clock.hover(null)
    }
    document.addEventListener('pointermove', onMove, { passive: true })
    document.addEventListener('pointerdown', onDown, true)
    document.addEventListener('pointerout', onOut)
    return () => {
      document.removeEventListener('pointermove', onMove)
      document.removeEventListener('pointerdown', onDown, true)
      document.removeEventListener('pointerout', onOut)
    }
  }, [timers, clock])
  // 반복으로 다시 선 칸만 시선을 끈다 — 칸이 구석으로 옮아 자리를 잡은 뒤(두 그림 뒤).
  useEffect(() => {
    if (!look) return
    for (const id of toasts) {
      const state = live[id]
      if (!state || attracted.current.get(id) === state.serial) continue
      attracted.current.set(id, state.serial)
      if (!state.repeat) continue
      const level = rows.find((row) => row.id === id)?.level ?? 'info'
      window.requestAnimationFrame(() =>
        window.requestAnimationFrame(() => {
          const node = nodes.current.get(id)
          if (node) attract(node, level, look)
        }),
      )
    }
    for (const id of attracted.current.keys()) if (!live[id]) attracted.current.delete(id)
  }, [toasts, live, rows, look])
  useEffect(
    () => () => {
      for (const held of timers.values()) if (held.timer !== null) window.clearTimeout(held.timer)
      timers.clear()
    },
    [timers],
  )
  const shown = toasts.map((id) => rows.find((row) => row.id === id)).filter((row): row is AlarmRow => !!row)
  // 읽기 구역에 실을 글 — 칸이 다시 설 때마다(차례가 오름) 새 줄로 넣어 다시 읽힌다.
  const spoken = (row: AlarmRow) => {
    const burst = live[row.id]?.burst ?? 1
    return (
      <span key={`${row.id}:${live[row.id]?.serial ?? 0}`} className="capa-alert-said">
        {`${props.levels[row.level] ?? row.level} ${row.short}${burst > 1 ? ` ×${burst}` : ''}`}
      </span>
    )
  }
  return (
    <>
      {/* 화면 읽기는 아래 두 구역이 맡는다 — 보이는 쌓임은 읽기에서 빼 같은 글이 두 번 읽히지 않게 한다(개편 shell-08). */}
      {/* 글자 언어는 문서(index.html — 지금 앱 Streamlit 문서와 같은 en)를 따른다. */}
      <div className="capa-toasts" aria-hidden="true" data-testid="capa-toasts">
        {shown.map((row) => {
          const burst = live[row.id]?.burst ?? 1
          return (
            <div
              key={row.id}
              ref={(node) => {
                if (node) nodes.current.set(row.id, node)
                else nodes.current.delete(row.id)
              }}
              className="capa-toast"
              data-level={row.level}
              data-code={row.code}
            >
              <span className="capa-level" data-level={row.level}>
                {props.levels[row.level] ?? row.level}
              </span>
              <span className="capa-toast-text">{row.short}</span>
              <span className="capa-toast-times">{burst > 1 ? `×${burst}` : ''}</span>
            </div>
          )
        })}
      </div>
      {/* 읽기 구역 둘(늘 서 있음 — 처음부터 있어야 더한 글이 읽힌다): 안내는 차례(<output> = role status · polite), 확인 필요 · 조치
          필요 · 오류는 곧바로(role=alert). 보이는 쌓임 · 차례 · 꼴은 위 한 줄 그대로다. */}
      {/* aria-atomic="false" — 새 칸이 들 때 구역 글 전체를 다시 읽지 않고 더한 줄만 읽는다(role=alert 의 암묵 참을 끔 — L17 shell-08). */}
      <output className="capa-sr-only" aria-live="polite" aria-atomic="false" data-testid="capa-toasts-status">
        {shown.filter((row) => row.level === 'info').map(spoken)}
      </output>
      <div className="capa-sr-only" role="alert" aria-atomic="false" data-testid="capa-toasts-alert">
        {shown.filter((row) => row.level !== 'info').map(spoken)}
      </div>
    </>
  )
}

/** 공정 거르기 칸 글(개편 views-14) — 서버 알림 칸 글 표(texts)에 아직 없어 여기 둔다(있으면 서버 글). */
const PROCESS_TEXTS = { process_filter: '공정 거르기', all_processes: '모든 공정' } as const

/** 판 안 탭 자리(지금 alert_center PANEL_TABBABLE). */
const PANEL_TABBABLE = 'button:enabled, input:enabled, textarea:enabled, a[href], [tabindex="0"], select:enabled'

/** 판 안 Tab 이 판 끝을 넘는가(지금 `panelTabExit`) — `count` 는 판 안 탭 자리 수, `at` 은 초점 칸 차례(-1 = 판 자체). 'next' = 마지막
 *  칸 다음 Tab(판을 닫고 연 단추 다음 차례로), 'back' = 첫 칸 · 판 자체 앞 Shift+Tab(판을 닫고 연 단추로), null = 판 안에서 옮긴다. */
export function panelTabExit(count: number, at: number, shift: boolean): 'next' | 'back' | null {
  if (shift) return at <= 0 ? 'back' : null
  if (count === 0) return 'next'
  return at === count - 1 ? 'next' : null
}

/** Alarm 단추 — 판 밖 누름에서 빼고(누름이 판을 닫았다 다시 열지 않게) 닫을 때 초점을 돌릴 자리. */
export const ALARM_BUTTON = '[data-key="alert_center_alarm"]'

/** Alarm 판 — 지금 alert_center 판(.panel.alarms — 모달이 아닌 떠 있는 판, role dialog): 머리(제목 · 안 읽음 수 · 「모두 읽음」 글 단추 ·
 *  「×」), 거르기 줄(단계 · 화면 · 「닫힌 것 숨김」), 줄 목록. 열면 판에 초점이 가고, 「×」 · Esc · 판 끝을 넘는 Tab 은 닫고 Alarm 단추로
 *  초점을 돌리며, 판 밖 누름은 닫기만 한다(지금 closePanel(C, refocus)).
 *  거르기는 이 문서 동안 남는다(판을 닫았다 열어도). 판을 열 때와 열린 동안 줄이 들어올 때 거르기에 보이는 줄만 읽음으로 바꾸고
 *  (`markRead` — 거르기만 바꾼 때는 바꾸지 않는다), 머리 안 읽음 수는 판을 그린 때의 수다(지금 paintList 뒤 markRead). */
export function AlarmPanel(props: {
  open: boolean
  /** 닫기 — `refocus` 면 초점을 돌린다(「×」 · Esc · Tab), 판 밖 누름은 거짓. `escape` 는 Esc 로 닫은 때만 참 — F8 로 연 판은 Esc 면 F8
   *  앞 자리로 돌아간다(바깥 틀 shell/alarmKey). */
  onClose: (refocus: boolean, escape?: boolean) => void
  onGo: (href: string, row?: AlarmRow) => void
  levels: Record<string, string>
  texts: Record<string, string>
  /** 지금 보는 화면 주소(지금 data `here` — HOME 은 빈 글) — 그 화면을 가리키는 줄은 탭이 있을 때만 「그 화면으로」. */
  here?: string
  /** 찾을 줄(「정본 아님」 표지 — 지금 openAlarmAt): 차례가 바뀌면 거르기를 풀고 그 코드의 가장 새 줄로 굴려 1.6초 빛낸다. */
  focus?: { code: string; serial: number } | null
  /** 가장 새 줄 초점 차례(F8 — 개편 shell-15): 오르면 판 초점 뒤 지금 보이는 줄 가운데 맨 위(가장 새 줄)에 초점을 둔다. 줄이 없으면
   *  판 자체 그대로. */
  rowFocus?: number
}) {
  const rows = useAlerts((state) => state.rows)
  const rev = useAlerts((state) => state.rev)
  const [filter, setFilter] = useState<AlarmFilter>(NO_FILTER)
  // 펼친 딸린 표(줄 id:차례) — 판을 닫았다 열어도 이 문서 동안 남는다(지금 C.openTables).
  const [openTables, setOpenTables] = useState<ReadonlySet<string>>(() => new Set())
  const toggleTable = (key: string) =>
    setOpenTables((held) => {
      const next = new Set(held)
      if (!next.delete(key)) next.add(key)
      return next
    })
  // 펼친 로그(줄 id) · 손 복사 칸이 선 줄 — 이 문서 동안 남는다(지금 C.openLogs · C.manualCopy).
  const [openLogs, setOpenLogs] = useState<ReadonlySet<string>>(() => new Set())
  const [manualCopy, setManualCopy] = useState<string | null>(null)
  const toggleLog = (id: string) =>
    setOpenLogs((held) => {
      const next = new Set(held)
      if (!next.delete(id)) next.add(id)
      return next
    })
  const [readTick, setReadTick] = useState(0)
  const pages = useMemo(() => alarmPages(rows), [rows])
  // 고른 화면의 줄이 모두 보관에서 걷히면 「모든 화면」 으로 돌아간다(지금 paintList).
  if (filter.page && !pages.includes(filter.page)) setFilter({ ...filter, page: '' })
  // 공정 거르기(개편 views-14) — 고를 거리는 줄에 걸린 공정마다 줄 수. 고른 공정의 줄이 모두 걷히면 「모든 공정」 으로 돌아간다.
  const processes = useMemo(() => alarmProcesses(rows), [rows])
  if (filter.process && !processes.some((hit) => hit.name === filter.process)) setFilter({ ...filter, process: '' })
  const shown = useMemo(() => visibleRows(rows, filter), [rows, filter])
  const paintKey = props.open ? `${rev}|${filter.level}|${filter.page}|${filter.hideResolved}|${filter.process ?? ''}|${readTick}` : ''
  // 판을 그린 때의 안 읽은 줄 — 머리 수와 줄 왼쪽 안 읽음 띠가 이 값이다(지금 paintList 가 markRead 앞에 그림). 띠는 다음에 그릴
  // 때까지(줄이 들어옴 · 거르기 · 모두 읽음 · 다시 열기) 남고 판을 닫으면 걷힌다(지금 closePanel).
  const [painted, setPainted] = useState<{ key: string; unread: ReadonlySet<string> }>({ key: '', unread: new Set() })
  if (painted.key !== paintKey) setPainted({ key: paintKey, unread: new Set(rows.filter((row) => !row.read).map((row) => row.id)) })
  const shownRef = useRef(shown)
  useEffect(() => {
    shownRef.current = shown
  })
  // 「정본 아님」 표지가 연 판 — 거르기를 풀고(그린 뒤) 그 코드의 가장 새 줄로 굴려 빛낸다(지금 openAlarmAt · .item.flash).
  const focusSerial = props.focus?.serial ?? 0
  const [focusing, setFocusing] = useState<{ code: string; serial: number } | null>(null)
  const [focusSeen, setFocusSeen] = useState(0)
  if (props.open && props.focus && focusSerial !== focusSeen) {
    setFocusSeen(focusSerial)
    setFilter(NO_FILTER)
    setFocusing(props.focus)
  }
  // 판을 연 때 · 열린 동안 줄이 들어온 때(rev) · 「정본 아님」 표지가 거르기를 푼 때(지금 openAlarmAt 의 paintList 뒤 markRead)만 —
  // 손으로 거르기만 바꾼 때는 읽음으로 바꾸지 않는다.
  const readKey = props.open ? `open|${rev}|${focusSeen}` : ''
  useEffect(() => {
    if (readKey) alertsStore.getState().markRead(shownRef.current.map((row) => row.id))
  }, [readKey])
  const panel = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!focusing) return
    const item = panel.current?.querySelector<HTMLElement>(`.capa-alarm-row[data-code="${CSS.escape(focusing.code)}"]`)
    if (!item) return
    item.scrollIntoView?.({ block: 'nearest' })
    item.classList.add('is-flash')
    window.setTimeout(() => item.classList.remove('is-flash'), FLASH_MS)
  }, [focusing])
  const closeRef = useRef(props.onClose)
  const goRef = useRef(props.onGo)
  const hereRef = useRef(props.here ?? '')
  useEffect(() => {
    closeRef.current = props.onClose
    goRef.current = props.onGo
    hereRef.current = props.here ?? ''
  })
  const { open } = props
  // 판 밖 누름(Alarm 단추 빼고) · Esc · 판 끝을 넘는 Tab 으로 닫는다 — 문서에 잡는다(모달이 아니다). 열면 판에 초점.
  useEffect(() => {
    if (!open) return
    const onClose = (refocus: boolean, escape = false) => closeRef.current(refocus, escape)
    const onDown = (event: PointerEvent) => {
      const target = event.target as Element | null
      if (!target || panel.current?.contains(target) || target.closest?.(ALARM_BUTTON)) return
      onClose(false)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        onClose(true, true)
        return
      }
      // 줄 자체에 초점(F8)이 있을 때 Enter 면 그 줄 「그 화면으로」 — 줄 안 글 단추의 Enter 는 그 단추 몫이다.
      if (event.key === 'Enter') {
        const active = document.activeElement
        if (!(active instanceof HTMLElement) || !active.matches('.capa-alarm-row') || !panel.current?.contains(active)) return
        const row = shownRef.current.find((item) => item.id === active.dataset.row)
        if (!row || !showsGo(row.href, row.tab, hereRef.current)) return
        event.preventDefault()
        goRef.current(row.href, row)
        return
      }
      if (event.key !== 'Tab' || event.altKey || event.ctrlKey || event.metaKey) return
      const node = panel.current
      if (!node || !node.contains(document.activeElement)) return
      const stops = [...node.querySelectorAll<HTMLElement>(PANEL_TABBABLE)].filter((stop) => stop.getClientRects().length > 0)
      const exit = panelTabExit(stops.length, stops.indexOf(document.activeElement as HTMLElement), event.shiftKey)
      if (!exit) return
      onClose(true)
      // 'next' 는 막지 않아 브라우저 기본 Tab 이 Alarm 단추 다음 차례로 넘긴다.
      if (exit === 'back') event.preventDefault()
    }
    document.addEventListener('pointerdown', onDown, true)
    document.addEventListener('keydown', onKey, true)
    panel.current?.focus({ preventScroll: true })
    return () => {
      document.removeEventListener('pointerdown', onDown, true)
      document.removeEventListener('keydown', onKey, true)
    }
  }, [open])
  // F8 — 판을 연 초점(위 효과) 뒤에 가장 새 줄로 옮긴다(같은 그림의 효과는 적은 차례로 돈다).
  const rowFocus = props.rowFocus ?? 0
  const rowSeen = useRef(rowFocus)
  useEffect(() => {
    if (!open || rowFocus === rowSeen.current) return
    rowSeen.current = rowFocus
    const row = panel.current?.querySelector<HTMLElement>('.capa-alarm-row')
    if (!row) return
    row.focus({ preventScroll: true })
    row.scrollIntoView?.({ block: 'nearest' })
  }, [open, rowFocus])
  if (!props.open) return null
  const levels = ['all', ...Object.keys(props.levels)]
  return (
    // 모달이 아닌 대화상자(지금 .panel.alarms role dialog) — <dialog open> 은 가두지 않는다.
    <dialog
      open
      ref={panel}
      className="capa-alarm-panel"
      tabIndex={-1}
      aria-label={props.texts.panel}
      data-testid="capa-alarm-panel"
    >
      <div className="capa-alarm-head">
        <h2>{props.texts.panel}</h2>
        <span className="capa-alarm-sum">{fill(props.texts.summary ?? '', { unread: painted.unread.size, total: rows.length })}</span>
        <span className="capa-alarm-grow" />
        <button
          type="button"
          className="capa-alarm-link capa-alarm-readall"
          onClick={() => {
            alertsStore.getState().readAll()
            setReadTick((tick) => tick + 1)
          }}
        >
          {props.texts.read_all}
        </button>
        <button type="button" className="capa-alarm-x" aria-label={props.texts.close} onClick={() => props.onClose(true)}>
          ×
        </button>
      </div>
      <div className="capa-alarm-filters">
        <fieldset className="capa-alarm-seg" aria-label={props.texts.level_filter}>
          {levels.map((level) => (
            <button
              key={level}
              type="button"
              data-value={level}
              aria-pressed={filter.level === level}
              onClick={() => setFilter({ ...filter, level })}
            >
              {level === 'all' ? props.texts.all : (props.levels[level] ?? level)}
            </button>
          ))}
        </fieldset>
        <select aria-label={props.texts.page_filter} value={filter.page} onChange={(event) => setFilter({ ...filter, page: event.target.value })}>
          <option value="">{props.texts.all_pages}</option>
          {pages.map((page) => (
            <option key={page} value={page}>
              {page}
            </option>
          ))}
        </select>
        <select
          aria-label={props.texts.process_filter ?? PROCESS_TEXTS.process_filter}
          data-testid="capa-alarm-process"
          value={filter.process ?? ''}
          disabled={!processes.length && !filter.process}
          onChange={(event) => setFilter({ ...filter, process: event.target.value })}
        >
          <option value="">{props.texts.all_processes ?? PROCESS_TEXTS.all_processes}</option>
          {processes.map((hit) => (
            <option key={hit.name} value={hit.name}>
              {`${hit.label} (${hit.count})`}
            </option>
          ))}
        </select>
        <label>
          <input type="checkbox" checked={filter.hideResolved} onChange={(event) => setFilter({ ...filter, hideResolved: event.target.checked })} />
          {` ${props.texts.hide_resolved ?? ''}`}
        </label>
      </div>
      <ul className="capa-alarm-list">
        {shown.length ? (
          shown.map((row) => (
            <Row
              key={row.id}
              row={row}
              levels={props.levels}
              texts={props.texts}
              here={props.here ?? ''}
              unread={painted.unread.has(row.id)}
              openTables={openTables}
              onTable={toggleTable}
              logOpen={openLogs.has(row.id)}
              onLog={() => toggleLog(row.id)}
              manual={manualCopy === row.id}
              onManual={(on) => setManualCopy((held) => (on ? row.id : held === row.id ? null : held))}
              onGo={props.onGo}
              processRows={processRows(row, filter.process)}
            />
          ))
        ) : (
          <li className="capa-alarm-empty">{rows.length ? props.texts.empty : props.texts.none}</li>
        )}
      </ul>
    </dialog>
  )
}

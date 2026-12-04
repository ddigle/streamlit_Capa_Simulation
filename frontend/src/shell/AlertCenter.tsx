// Purpose: 알림 칸 — 오른쪽 아래 알림창(맨 앞에 단계 글자 — 색만으로 가르지 않음 · 같은 알림은 「×n」) · 머리 Alarm 패널(쌓인 줄 · 해소 표지 · 딸린 표와 CSV · 단계 · 화면 거르기 · 닫힌 것 숨김 · 모두 읽음).
// 글은 서버가 지은 그대로(alerts 표지)이고 칸 글은 지금 알림 칸 글 표다.
import { useEffect, useMemo, useRef, useState } from 'react'
import type { AlertTable } from '../api/types.ts'
import {
  NO_FILTER,
  TOAST_MS,
  alarmPages,
  alertsStore,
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
 *  (「· ×n」) · 상태 줄 표지 · 오른쪽 끝 글 단추(「그 화면으로」 · 「<표> 보기」). 펼친 표는 줄 아래. */
function Row(props: {
  row: AlarmRow
  levels: Record<string, string>
  texts: Record<string, string>
  here: string
  openTables: ReadonlySet<string>
  onTable: (key: string) => void
  onGo: (href: string, row?: AlarmRow) => void
}) {
  const { row, texts } = props
  // 줄의 화면 칸 — 화면 안 탭이 있으면 「화면 › 탭」(지금 pageLabel).
  const page = row.page && row.tab ? `${row.page} › ${row.tab}` : row.page
  const tables = row.tables.filter((table) => table && Array.isArray(table.rows))
  return (
    <li className="capa-alarm-row" data-level={row.level} data-code={row.code}>
      <div className="capa-alarm-line">
        <span className="capa-level" data-level={row.level}>
          {props.levels[row.level] ?? row.level}
        </span>
        <span className="capa-alarm-tx" title={row.full}>
          {row.full}
        </span>
      </div>
      <div className="capa-alarm-meta">
        {page ? <span>{page}</span> : null}
        <span className="capa-alarm-time">{`${time(row.at)}${row.n > 1 ? ` · ×${row.n}` : ''}`}</span>
        {row.kind === 'state' ? (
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
        </span>
      </div>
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

/** 알림창 — 지금 alert_center 규칙: 칸마다 제 단계 시간(안내 8초 · 그 밖 15초) 뒤 걷히고, 새 칸이 와도 앞 칸의 시계를 다시
 *  세우지 않는다. 한꺼번에 서는 칸은 상한(3)까지 — 넘치면 단계가 가장 낮은 칸, 같은 단계면 먼저 선 칸부터 걷고(UI-NTF-01), 방금
 *  누른 동작의 결과 칸은 제 시간 동안 넷째 칸으로 남는다(좁은 창에서도 같은 상한). 같은 사건 알림이 반복 창 안에 다시 나면 앞 칸이
 *  구석으로 옮아 「×n」 을 달고 그 칸의 시계만 다시 서며 시선을 한 번 끈다(UI-NTF-07). */
export function AlertToasts(props: { levels: Record<string, string>; popups?: PopupRules | undefined }) {
  const rows = useAlerts((state) => state.rows)
  const toasts = useAlerts((state) => state.toasts)
  const live = useAlerts((state) => state.live)
  const limit = props.popups?.limit
  const rules = props.popups?.ms
  const repeatMs = props.popups?.repeat_ms
  const look = props.popups?.attention
  // 칸마다 걸어 둔 시계와 그 시계를 건 차례(serial) — 칸이 다시 서면(차례가 오르면) 시계를 다시 건다.
  const [timers] = useState(() => new Map<string, { timer: number; serial: number }>())
  const nodes = useRef(new Map<string, HTMLElement>())
  const attracted = useRef(new Map<string, number>())
  // 상한 · 반복 창은 서버 값 — 넘침은 칸을 세울 때마다 저장소가 걷는다(지금 showPopup 의 overflowVictim).
  useEffect(() => {
    alertsStore.getState().configure(repeatMs, limit)
  }, [repeatMs, limit])
  useEffect(() => {
    for (const id of toasts) {
      const serial = live[id]?.serial ?? 0
      const held = timers.get(id)
      if (held && held.serial === serial) continue
      if (held) window.clearTimeout(held.timer)
      const level = rows.find((row) => row.id === id)?.level ?? 'info'
      const ms = rules?.[level] ?? TOAST_MS
      timers.set(id, {
        serial,
        timer: window.setTimeout(() => {
          timers.delete(id)
          alertsStore.getState().dismiss(id)
        }, ms),
      })
    }
    for (const [id, held] of timers) {
      if (toasts.includes(id)) continue
      window.clearTimeout(held.timer)
      timers.delete(id)
    }
  }, [toasts, rows, rules, timers, live])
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
      for (const held of timers.values()) window.clearTimeout(held.timer)
      timers.clear()
    },
    [timers],
  )
  const shown = toasts.map((id) => rows.find((row) => row.id === id)).filter((row): row is AlarmRow => !!row)
  return (
    <div className="capa-toasts" aria-live="polite" data-testid="capa-toasts">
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
  )
}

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
  /** 닫기 — `refocus` 면 Alarm 단추로 초점을 돌린다(「×」 · Esc · Tab), 판 밖 누름은 거짓. */
  onClose: (refocus: boolean) => void
  onGo: (href: string, row?: AlarmRow) => void
  levels: Record<string, string>
  texts: Record<string, string>
  /** 지금 보는 화면 주소(지금 data `here` — HOME 은 빈 글) — 그 화면을 가리키는 줄은 탭이 있을 때만 「그 화면으로」. */
  here?: string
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
  const [readTick, setReadTick] = useState(0)
  const pages = useMemo(() => alarmPages(rows), [rows])
  // 고른 화면의 줄이 모두 보관에서 걷히면 「모든 화면」 으로 돌아간다(지금 paintList).
  if (filter.page && !pages.includes(filter.page)) setFilter({ ...filter, page: '' })
  const shown = useMemo(() => visibleRows(rows, filter), [rows, filter])
  const paintKey = props.open ? `${rev}|${filter.level}|${filter.page}|${filter.hideResolved}|${readTick}` : ''
  const [painted, setPainted] = useState({ key: '', unread: 0 })
  if (painted.key !== paintKey) setPainted({ key: paintKey, unread: rows.filter((row) => !row.read).length })
  const shownRef = useRef(shown)
  useEffect(() => {
    shownRef.current = shown
  })
  // 판을 연 때 · 열린 동안 줄이 들어온 때(rev)만 — 거르기만 바꾼 때는 읽음으로 바꾸지 않는다.
  const readKey = props.open ? `open|${rev}` : ''
  useEffect(() => {
    if (readKey) alertsStore.getState().markRead(shownRef.current.map((row) => row.id))
  }, [readKey])
  const panel = useRef<HTMLDialogElement>(null)
  const closeRef = useRef(props.onClose)
  useEffect(() => {
    closeRef.current = props.onClose
  })
  const { open } = props
  // 판 밖 누름(Alarm 단추 빼고) · Esc · 판 끝을 넘는 Tab 으로 닫는다 — 문서에 잡는다(모달이 아니다). 열면 판에 초점.
  useEffect(() => {
    if (!open) return
    const onClose = (refocus: boolean) => closeRef.current(refocus)
    const onDown = (event: PointerEvent) => {
      const target = event.target as Element | null
      if (!target || panel.current?.contains(target) || target.closest?.(ALARM_BUTTON)) return
      onClose(false)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        onClose(true)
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
        <span className="capa-alarm-sum">{fill(props.texts.summary ?? '', { unread: painted.unread, total: rows.length })}</span>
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
              openTables={openTables}
              onTable={toggleTable}
              onGo={props.onGo}
            />
          ))
        ) : (
          <li className="capa-alarm-empty">{rows.length ? props.texts.empty : props.texts.none}</li>
        )}
      </ul>
    </dialog>
  )
}

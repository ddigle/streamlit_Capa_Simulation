// Purpose: 알림 칸 — 오른쪽 아래 알림창(맨 앞에 단계 글자 — 색만으로 가르지 않음 · 같은 알림은 「×n」) · 머리 Alarm 패널(쌓인 줄 · 해소 표지 · 딸린 표와 CSV · 단계 · 화면 거르기 · 닫힌 것 숨김 · 모두 읽음).
// 글은 서버가 지은 그대로(alerts 표지)이고 칸 글은 지금 알림 칸 글 표다.
import { useEffect, useMemo, useRef, useState } from 'react'
import type { AlertTable } from '../api/types.ts'
import {
  NO_FILTER,
  TOAST_MS,
  alarmPages,
  alertsStore,
  keptToasts,
  useAlerts,
  visibleRows,
  type AlarmFilter,
  type AlarmRow,
} from '../state/alerts.ts'
import { fill } from './PageTabs.tsx'

function csvOf(table: AlertTable): string {
  const quote = (value: unknown) => {
    const text = value === null || value === undefined ? '' : String(value)
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  return `﻿${[table.columns, ...table.rows].map((row) => row.map(quote).join(',')).join('\n')}\n`
}

function time(at: number): string {
  const date = new Date(at)
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function Table(props: { table: AlertTable; texts: Record<string, string> }) {
  const { table } = props
  const href = `data:text/csv;charset=utf-8,${encodeURIComponent(csvOf(table))}`
  return (
    <details className="capa-alarm-table">
      <summary>{fill(props.texts.table_open ?? '', { title: table.title })}</summary>
      <div className="capa-alarm-table-scroll">
        <table>
          <thead>
            <tr>
              {table.columns.map((column) => (
                <th key={column} scope="col">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, cellIndex) => {
                  const column = table.columns[cellIndex] ?? ''
                  const shown = table.shown[column]?.[String(cell)]
                  return <td key={cellIndex}>{shown ?? (cell === null ? '' : String(cell))}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.csv === false ? null : (
        <a className="capa-button" href={href} download={table.file}>
          {props.texts.table_csv}
        </a>
      )}
    </details>
  )
}

/** 닫힌 줄의 글 — 범위 바뀜 · 내용 바뀜 · 해소(지금 alert_center 패널 `scope_moved` · `content_moved` · `resolved`). */
function closedText(row: AlarmRow, texts: Record<string, string>): string {
  if (row.resolvedWhy === 'scope') return texts.scope_moved ?? texts.resolved ?? ''
  if (row.resolvedWhy === 'changed') return texts.content_moved ?? texts.resolved ?? ''
  return texts.resolved ?? ''
}

function Row(props: {
  row: AlarmRow
  levels: Record<string, string>
  texts: Record<string, string>
  onGo: (href: string, row?: AlarmRow) => void
}) {
  const { row } = props
  // 줄의 화면 칸 — 화면 안 탭이 있으면 「화면 › 탭」(지금 pageLabel).
  const page = row.page && row.tab ? `${row.page} › ${row.tab}` : row.page
  return (
    <li className="capa-alarm-row" data-level={row.level} data-code={row.code} data-resolved={row.resolvedAt !== null || undefined}>
      <div className="capa-alarm-row-head">
        <span className="capa-level" data-level={row.level}>
          {props.levels[row.level] ?? row.level}
        </span>
        <span className="capa-alarm-short">{row.short}</span>
        <span className="capa-alarm-time">
          {time(row.at)}
          {row.n > 1 ? ` · ×${row.n}` : ''}
        </span>
      </div>
      <div className="capa-alarm-meta">
        {page ? <span>{page}</span> : null}
        {row.scopeLabel ? <span>{row.scopeLabel}</span> : null}
        {row.kind === 'state' ? (
          <span>
            {row.resolvedAt === null ? props.texts.open : fill(closedText(row, props.texts), { time: time(row.resolvedAt) })}
          </span>
        ) : null}
      </div>
      {row.full !== row.short ? <p className="capa-alarm-full">{row.full}</p> : null}
      {row.href ? (
        <button type="button" className="capa-button capa-alarm-go" data-key="alert_center_go" onClick={() => props.onGo(row.href, row)}>
          {props.texts.go}
        </button>
      ) : null}
      {row.tables.map((table) => (
        <Table key={table.title} table={table} texts={props.texts} />
      ))}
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
  const result = useAlerts((state) => state.result)
  const live = useAlerts((state) => state.live)
  const limit = props.popups?.limit ?? 3
  const rules = props.popups?.ms
  const repeatMs = props.popups?.repeat_ms
  const look = props.popups?.attention
  // 칸마다 걸어 둔 시계와 그 시계를 건 차례(serial) — 칸이 다시 서면(차례가 오르면) 시계를 다시 건다.
  const [timers] = useState(() => new Map<string, { timer: number; serial: number }>())
  const nodes = useRef(new Map<string, HTMLElement>())
  const attracted = useRef(new Map<string, number>())
  useEffect(() => {
    alertsStore.getState().configure(repeatMs)
  }, [repeatMs])
  const kept = useMemo(
    () => keptToasts(toasts, (id) => rows.find((row) => row.id === id)?.level ?? 'info', limit, result),
    [toasts, rows, limit, result],
  )
  useEffect(() => {
    const store = alertsStore.getState()
    // 넘친 칸 — 지금 showPopup 의 상한(overflowVictim). 방금 세운 칸이 곧바로 걷히면 보인 적이 없다(반복 창을 열지 않음).
    if (kept.length < toasts.length) {
      for (const id of toasts) if (!kept.includes(id)) store.dismiss(id, id !== store.placed)
      return
    }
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
  }, [toasts, kept, rows, rules, timers, live])
  // 반복으로 다시 선 칸만 시선을 끈다 — 칸이 구석으로 옮아 자리를 잡은 뒤(두 그림 뒤).
  useEffect(() => {
    if (!look) return
    for (const id of kept) {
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
  }, [kept, live, rows, look])
  useEffect(
    () => () => {
      for (const held of timers.values()) window.clearTimeout(held.timer)
      timers.clear()
    },
    [timers],
  )
  const shown = kept.map((id) => rows.find((row) => row.id === id)).filter((row): row is AlarmRow => !!row)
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

/** Alarm 판 — 지금 alert_center 판: 머리(제목 · 안 읽음 수 · 「모두 읽음」 · 닫기), 거르기 줄(단계 · 화면 · 「닫힌 것 숨김」), 줄 목록.
 *  거르기는 이 문서 동안 남는다(판을 닫았다 열어도). 판을 열 때와 열린 동안 줄이 들어올 때 거르기에 보이는 줄만 읽음으로 바꾸고
 *  (`markRead` — 거르기만 바꾼 때는 바꾸지 않는다), 머리 안 읽음 수는 판을 그린 때의 수다(지금 paintList 뒤 markRead). */
export function AlarmPanel(props: {
  open: boolean
  onClose: () => void
  onGo: (href: string, row?: AlarmRow) => void
  levels: Record<string, string>
  texts: Record<string, string>
}) {
  const rows = useAlerts((state) => state.rows)
  const rev = useAlerts((state) => state.rev)
  const [filter, setFilter] = useState<AlarmFilter>(NO_FILTER)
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
  if (!props.open) return null
  const levels = ['all', ...Object.keys(props.levels)]
  return (
    <aside className="capa-alarm-panel" aria-label={props.texts.alarm_title} data-testid="capa-alarm-panel">
      <header className="capa-alarm-head">
        <strong>{props.texts.panel}</strong>
        <span>{fill(props.texts.summary ?? '', { unread: painted.unread, total: rows.length })}</span>
        <button
          type="button"
          className="capa-alarm-readall"
          onClick={() => {
            alertsStore.getState().readAll()
            setReadTick((tick) => tick + 1)
          }}
        >
          {props.texts.read_all}
        </button>
        <button type="button" className="capa-button" onClick={props.onClose}>
          {props.texts.close}
        </button>
      </header>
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
      {shown.length ? (
        <ol className="capa-alarm-list">
          {shown.map((row) => (
            <Row key={row.id} row={row} levels={props.levels} texts={props.texts} onGo={props.onGo} />
          ))}
        </ol>
      ) : (
        <p className="capa-alarm-empty">{rows.length ? props.texts.empty : props.texts.none}</p>
      )}
    </aside>
  )
}

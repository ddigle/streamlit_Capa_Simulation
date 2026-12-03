// Purpose: 알림 칸 — 오른쪽 아래 알림창(맨 앞에 단계 글자 — 색만으로 가르지 않음) · 머리 Alarm 패널(쌓인 줄 · 해소 표지 · 딸린 표와 CSV).
// 글은 서버가 지은 그대로(alerts 표지)이고 칸 글은 지금 알림 칸 글 표다.
import { useEffect, useMemo, useState } from 'react'
import type { AlertTable } from '../api/types.ts'
import { TOAST_MS, keptToasts, useAlerts, alertsStore, type AlarmRow } from '../state/alerts.ts'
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
        <span className="capa-alarm-time">{time(row.at)}</span>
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

export type PopupRules = { ms: Readonly<Record<string, number>>; limit: number }

/** 알림창 — 지금 alert_center 규칙: 칸마다 제 단계 시간(안내 8초 · 그 밖 15초) 뒤 걷히고, 새 칸이 와도 앞 칸의 시계를 다시
 *  세우지 않는다. 한꺼번에 서는 칸은 상한(3)까지 — 넘치면 단계가 가장 낮은 칸, 같은 단계면 먼저 선 칸부터 걷고(UI-NTF-01), 방금
 *  누른 동작의 결과 칸은 제 시간 동안 넷째 칸으로 남는다(좁은 창에서도 같은 상한). */
export function AlertToasts(props: { levels: Record<string, string>; popups?: PopupRules | undefined }) {
  const rows = useAlerts((state) => state.rows)
  const toasts = useAlerts((state) => state.toasts)
  const result = useAlerts((state) => state.result)
  const limit = props.popups?.limit ?? 3
  const rules = props.popups?.ms
  const [timers] = useState(() => new Map<string, number>())
  const kept = useMemo(
    () => keptToasts(toasts, (id) => rows.find((row) => row.id === id)?.level ?? 'info', limit, result),
    [toasts, rows, limit, result],
  )
  useEffect(() => {
    const store = alertsStore.getState()
    // 넘친 칸 — 지금 showPopup 의 상한(overflowVictim).
    if (kept.length < toasts.length) {
      for (const id of toasts) if (!kept.includes(id)) store.dismiss(id)
      return
    }
    for (const id of toasts) {
      if (timers.has(id)) continue
      const level = rows.find((row) => row.id === id)?.level ?? 'info'
      const ms = rules?.[level] ?? TOAST_MS
      timers.set(
        id,
        window.setTimeout(() => {
          timers.delete(id)
          alertsStore.getState().dismiss(id)
        }, ms),
      )
    }
    for (const [id, timer] of timers) {
      if (toasts.includes(id)) continue
      window.clearTimeout(timer)
      timers.delete(id)
    }
  }, [toasts, kept, rows, rules, timers])
  useEffect(
    () => () => {
      for (const timer of timers.values()) window.clearTimeout(timer)
      timers.clear()
    },
    [timers],
  )
  const shown = kept.map((id) => rows.find((row) => row.id === id)).filter((row): row is AlarmRow => !!row)
  return (
    <div className="capa-toasts" aria-live="polite" data-testid="capa-toasts">
      {shown.map((row) => (
        <div key={row.id} className="capa-toast" data-level={row.level} data-code={row.code}>
          <span className="capa-level" data-level={row.level}>
            {props.levels[row.level] ?? row.level}
          </span>
          <span className="capa-toast-text">{row.short}</span>
        </div>
      ))}
    </div>
  )
}

export function AlarmPanel(props: {
  open: boolean
  onClose: () => void
  onGo: (href: string, row?: AlarmRow) => void
  levels: Record<string, string>
  texts: Record<string, string>
}) {
  const rows = useAlerts((state) => state.rows)
  const hasUnread = rows.some((row) => !row.read)
  useEffect(() => {
    if (props.open && hasUnread) alertsStore.getState().readAll()
  }, [props.open, hasUnread])
  if (!props.open) return null
  const unread = rows.filter((row) => !row.read).length
  return (
    <aside className="capa-alarm-panel" aria-label={props.texts.alarm_title} data-testid="capa-alarm-panel">
      <header className="capa-alarm-head">
        <strong>{props.texts.panel}</strong>
        <span>{fill(props.texts.summary ?? '', { unread, total: rows.length })}</span>
        <button type="button" className="capa-button" onClick={props.onClose}>
          {props.texts.close}
        </button>
      </header>
      {rows.length ? (
        <ol className="capa-alarm-list">
          {[...rows].reverse().map((row) => (
            <Row key={row.id} row={row} levels={props.levels} texts={props.texts} onGo={props.onGo} />
          ))}
        </ol>
      ) : (
        <p className="capa-alarm-empty">{props.texts.none}</p>
      )}
    </aside>
  )
}

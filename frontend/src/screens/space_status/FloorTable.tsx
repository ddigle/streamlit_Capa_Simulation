// Purpose: Space 층 목록 읽기 표(사용 층 · 비활성 층) — 줄을 누르면 그 층을 열고, 표에 올리면 오른쪽 위에 표 도구 막대(지금 st.dataframe 막대와 같은 차례:
// 칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면)가 선다. CSV 는 서버가 지은 줄(`/tables/csv` — 지금 st.dataframe 에 넘기는 프레임)이다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import type { Cell, TableCsv } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { Icon } from '../../ui/Icon.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { resultLabel, searchHits, stepHit } from '../../ui/table.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import type { FloorTable, TableColumn } from './api.ts'

// 막대 단추 이름 — 공용 읽기 표(ui/DataTable)와 같은 글.
const SEARCH_LABEL = '찾기'
const PREV_LABEL = '앞 찾은 칸'
const NEXT_LABEL = '다음 찾은 칸'
const CSV_LABEL = 'CSV 내려받기'
const FULL_LABEL = '전체 화면'
const FULL_EXIT_LABEL = '전체 화면 닫기'
const COLUMNS_LABEL = '칸 보이기 · 숨기기'
const ALL_COLUMNS_LABEL = '모두 고르기'
const PAGE = { title: 'Space 현황', href: 'space_status' }

/** 표 칸 글 — 지금 화면 꼴(대수 localized · % 소수 둘째 자리 고정 · 체크 칸은 표지). */
export function cellText(column: TableColumn, value: unknown): string {
  if (value === null || value === undefined) return ''
  if (column.kind === 'percent' && typeof value === 'number') return `${(value * 100).toFixed(2)}%`
  if (column.kind === 'number' && typeof value === 'number') return value.toLocaleString('en-US', { maximumFractionDigits: 4 })
  return String(value)
}

/** 표 머리 칸(지금 st.dataframe · st.data_editor 칸 help — 머리에 마우스를 올리면 그 칸 가운데 위에 Streamlit 풍선). 브라우저 title 이
 *  아니라 공용 풍선이고(두 앱 장면 w10-space probe-d 「배치대수」), 풍선 글은 뜬 동안만 칸 안에 선다. */
export function HeadCell(props: { help: string | null | undefined; kind?: string | undefined; children: ReactNode }) {
  const tip = useTip('center')
  return (
    <th data-kind={props.kind} aria-describedby={props.help && tip.open ? tip.id : undefined} {...(props.help ? tip.handlers : {})}>
      {props.children}
      {props.help && tip.open ? <TipBubble tip={tip} text={props.help} /> : null}
    </th>
  )
}

type CsvLines = { name: string; head: string; rows: string[] }

/** 서버가 지은 CSV 를 파일로 — 막대에서 숨긴 칸은 빼고, 그 사이 표가 바뀌었으면(409 table_moved) 알림(FL-03)을 띄우고 화면 묶음을 다시
 *  받는다(공용 읽기 표와 같은 길). */
async function saveCsv(csv: TableCsv, hide: readonly string[], refresh: () => void): Promise<void> {
  const params = new URLSearchParams({ src: csv.src, ptr: csv.ptr, ...(csv.sum ? { sum: csv.sum } : {}) })
  for (const column of hide) params.append('hide', column)
  let lines: CsvLines
  try {
    lines = await getJson<CsvLines>(`/tables/csv?${params.toString()}`)
  } catch (error) {
    if (error instanceof ApiError && error.status === 409 && error.code === 'table_moved') {
      const text = error.detail ?? ''
      alertsStore.getState().ingest([{ id: `csv-moved-${Date.now()}`, code: 'FL-03', kind: 'event', level: 'check', short: text, full: text }], PAGE)
      refresh()
    }
    return
  }
  const url = URL.createObjectURL(new Blob([lines.head + lines.rows.join('')], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.download = lines.name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function FloorTableView(props: { table: FloorTable; onOpen: (floor: string) => void; testId: string }) {
  const { table } = props
  const queries = useQueryClient()
  // 막대 상태(숨긴 칸 · 찾기)는 표가 쥔다 — 지금 st.dataframe 막대 상태처럼 표가 걷히면(층을 엶 · 사용 편집) 처음으로.
  const [hidden, setHidden] = useState<readonly string[]>([])
  const [picking, setPicking] = useState(false)
  const [searching, setSearching] = useState(false)
  const [query, setQuery] = useState('')
  const [hit, setHit] = useState(-1)
  const [full, setFull] = useState(false)
  const pickBox = useRef<HTMLSpanElement>(null)
  const pickToggle = useRef<HTMLButtonElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const closePick = useMemo(() => () => setPicking(false), [])
  usePopoverDismiss(picking, closePick, pickBox, pickToggle)
  const csv = table.csv && typeof table.csv === 'object' ? table.csv : null
  const shown = table.columns.flatMap((column, index) => (hidden.includes(column.name) ? [] : [index]))
  // 찾기 칸 — 보일 글과 원래 값(체크 칸은 글이 없다). 숨긴 칸은 찾지 않는다.
  const cells: Cell[][] = useMemo(
    () =>
      table.rows.map((row) =>
        table.columns.map((column, at) => {
          if (column.kind === 'checkbox' || hidden.includes(column.name)) return { value: null, text: '' }
          const raw = row[at]
          return { value: typeof raw === 'number' || typeof raw === 'string' ? raw : null, text: cellText(column, raw) }
        }),
      ),
    [table, hidden],
  )
  const order = useMemo(() => table.rows.map((_row, index) => index), [table.rows])
  const hits = useMemo(() => searchHits(cells, order, query), [cells, order, query])
  const current = hits[hit] ?? hits[0]

  // 전체 화면 — 표를 싼 <dialog> 를 showModal()(공용 읽기 표와 같은 길 — 바깥은 inert, Esc 로 닫힘).
  const fullBefore = useRef(full)
  useLayoutEffect(() => {
    const node = dialog.current
    if (!node || fullBefore.current === full) return
    fullBefore.current = full
    if (full && !node.open && typeof node.showModal === 'function') {
      try {
        node.showModal()
      } catch {
        // 흉내 환경 — 열지 못하면 제자리 그대로.
      }
    } else if (!full && node.open && typeof node.close === 'function') node.close()
    const active = document.activeElement
    if (active instanceof HTMLElement && active !== document.body && node.contains(active)) active.blur()
  }, [full])
  useEffect(() => {
    if (!full) return
    const before = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = before
    }
  }, [full])

  const open = (index: number) => {
    const floor = table.floors[index]
    if (floor) props.onOpen(floor)
  }
  const onKey = (event: KeyboardEvent<HTMLTableRowElement>, index: number) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      open(index)
    }
  }
  const go = (step: 1 | -1) => {
    const next = stepHit(hit < 0 && hits.length ? 0 : hit, hits.length, step)
    setHit(next)
    const target = hits[next]
    const row = target ? scroller.current?.querySelectorAll('tbody tr')[target.position] : null
    if (row instanceof HTMLElement && typeof row.scrollIntoView === 'function') row.scrollIntoView({ block: 'nearest' })
  }
  const pickEscape = (event: KeyboardEvent) => {
    if (event.key !== 'Escape' || !picking) return
    event.preventDefault()
    setPicking(false)
    pickToggle.current?.focus()
  }
  const empty = table.rows.length === 0

  return (
    <dialog
      ref={dialog}
      className="capa-table-dialog capa-space-table-dialog"
      aria-label={full ? `층 목록 ${FULL_LABEL}` : undefined}
      onCancel={(event) => {
        event.preventDefault()
        setFull(false)
      }}
      onClose={() => {
        if (full) setFull(false)
      }}
    >
      <div className="capa-space-tablebox" data-full={full || undefined}>
        <div className="capa-table-tools" data-open={searching || full || picking || undefined}>
          {searching ? (
            <input
              className="capa-table-search"
              type="search"
              aria-label={SEARCH_LABEL}
              placeholder={SEARCH_LABEL}
              value={query}
              // 찾기 칸은 열자마자 글을 받는다(지금 표 도구 막대 찾기와 같다).
              // oxlint-disable-next-line jsx-a11y/no-autofocus
              autoFocus
              onChange={(event) => {
                setQuery(event.target.value)
                setHit(-1)
              }}
              onBlur={() => {
                if (!query) setSearching(false)
              }}
              onKeyDown={(event) => {
                if (event.key === 'Escape') {
                  event.preventDefault()
                  setQuery('')
                  setSearching(false)
                } else if (event.key === 'Enter') {
                  event.preventDefault()
                  go(event.shiftKey ? -1 : 1)
                }
              }}
            />
          ) : null}
          {searching && query.trim() ? (
            <>
              <output className="capa-table-results">{resultLabel(hits.length)}</output>
              <button type="button" className="capa-tool" aria-label={PREV_LABEL} title={PREV_LABEL} disabled={!hits.length} onClick={() => go(-1)}>
                <Icon name="arrow_upward" />
              </button>
              <button type="button" className="capa-tool" aria-label={NEXT_LABEL} title={NEXT_LABEL} disabled={!hits.length} onClick={() => go(1)}>
                <Icon name="arrow_downward" />
              </button>
            </>
          ) : null}
          {empty ? null : (
            <span className="capa-table-pick" ref={pickBox}>
              <button
                ref={pickToggle}
                type="button"
                className="capa-tool"
                aria-label={COLUMNS_LABEL}
                title={COLUMNS_LABEL}
                aria-expanded={picking}
                onClick={() => setPicking((on) => !on)}
                onKeyDown={pickEscape}
              >
                <Icon name="visibility" />
              </button>
              {picking ? (
                <fieldset className="capa-table-pick-menu" aria-label={COLUMNS_LABEL}>
                  <label className="capa-table-pick-row">
                    <input
                      type="checkbox"
                      checked={hidden.length === 0}
                      ref={(box) => {
                        if (box) box.indeterminate = hidden.length > 0 && hidden.length < table.columns.length
                      }}
                      onChange={(event) => setHidden(event.target.checked ? [] : table.columns.map((column) => column.name))}
                      onKeyDown={pickEscape}
                    />
                    <span>{ALL_COLUMNS_LABEL}</span>
                  </label>
                  <hr className="capa-table-pick-rule" />
                  {table.columns.map((column) => (
                    <label key={column.name} className="capa-table-pick-row">
                      <input
                        type="checkbox"
                        checked={!hidden.includes(column.name)}
                        onChange={(event) =>
                          setHidden(event.target.checked ? hidden.filter((name) => name !== column.name) : [...hidden, column.name])
                        }
                        onKeyDown={pickEscape}
                      />
                      <span>{column.name}</span>
                    </label>
                  ))}
                </fieldset>
              ) : null}
            </span>
          )}
          {!empty && csv ? (
            <button
              type="button"
              className="capa-tool"
              aria-label={CSV_LABEL}
              title={CSV_LABEL}
              onClick={() => void saveCsv(csv, hidden, () => void queries.invalidateQueries({ queryKey: ['space'], refetchType: 'active' }))}
            >
              <Icon name="download" />
            </button>
          ) : null}
          {empty ? null : (
            <button type="button" className="capa-tool" aria-label={SEARCH_LABEL} title={SEARCH_LABEL} onClick={() => setSearching(true)}>
              <Icon name="search" />
            </button>
          )}
          <button
            type="button"
            className="capa-tool"
            aria-label={full ? FULL_EXIT_LABEL : FULL_LABEL}
            title={full ? FULL_EXIT_LABEL : FULL_LABEL}
            onClick={() => setFull((on) => !on)}
          >
            <Icon name={full ? 'fullscreen_exit' : 'fullscreen'} />
          </button>
        </div>
        <div className="st-dataframe" data-testid={props.testId} ref={scroller}>
          <table>
            <thead>
              <tr>
                <th className="st-df-select" aria-hidden="true" />
                {shown.map((index) => {
                  const column = table.columns[index] as TableColumn
                  return (
                    <HeadCell key={column.name} kind={column.kind} help={column.help}>
                      {column.name}
                    </HeadCell>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, position) => (
                <tr
                  key={table.floors[position] ?? position}
                  tabIndex={0}
                  data-floor={table.floors[position]}
                  onClick={() => open(position)}
                  onKeyDown={(event) => onKey(event, position)}
                >
                  <td className="st-df-select" aria-hidden="true">
                    <span className="st-df-select-box" />
                  </td>
                  {shown.map((at) => {
                    const column = table.columns[at] as TableColumn
                    const found = hits.some((item) => item.position === position && item.column === at)
                    const mark = found
                      ? { 'data-match': true, 'data-current': (current?.position === position && current.column === at) || undefined }
                      : {}
                    return (
                      <td key={column.name} data-kind={column.kind} {...mark}>
                        {column.kind === 'checkbox' ? (
                          <Icon name={row[at] ? 'check_box' : 'check_box_outline_blank'} className="st-df-check" />
                        ) : (
                          cellText(column, row[at])
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </dialog>
  )
}

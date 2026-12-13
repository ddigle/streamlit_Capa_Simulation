// Purpose: Space 읽기 표(층 목록 사용 층 · 비활성 층, 저장 안 한 배치 「바뀐 호기」 · 「이름 바꿈」, 필요 단축 칸 표 셋) — 표에 올리면 오른쪽 위에 표 도구
// 막대(지금 st.dataframe 막대와 같은 차례: 칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면)가 서고, 층 목록 줄을 누르면 그 층을 연다(고르는 표는
// 줄 차례를 넘긴다). CSV 는 서버가 지은 줄(`/tables/csv` — 지금 st.dataframe 에 넘기는 프레임)이다.
// 머리를 누르면 공용 읽기 표처럼 오름 → 내림 → 처음 차례로 정렬하고, 칸 폭은 glide 자동 폭(머리 · 칸 글 폭)에서 남는 폭을 칸마다 같게
// 더한다(좁은 창은 표 안에서 가로로 민다). 칸 판 「(index)」 를 켜면 앞에 색인 칸이 선다(공용 읽기 표와 같은 길 — ui/table.ts).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import type { Cell, TableCsv } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { PickRow, ToolButton, usePickMenu } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { closeInPlace, openInPlace, usePopoverDismiss } from '../../ui/modal.ts'
import {
  columnShares,
  glideAutoPx,
  glideSampleRows,
  INDEX_COLUMN,
  indexCells,
  nextSort,
  resultLabel,
  searchHits,
  stepHit,
  visibleOrder,
  type Sort,
} from '../../ui/table.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import type { ReadTable, TableColumn } from './api.ts'

// 막대 단추 이름 — 공용 읽기 표(ui/DataTable)와 같은 글. 막대 단추 · 칸 판 줄 · 판 자리 셈도 공용 읽기 표 것을 쓴다.
const SEARCH_LABEL = '찾기'
const PREV_LABEL = '앞 찾은 칸'
const NEXT_LABEL = '다음 찾은 칸'
const CSV_LABEL = 'CSV 내려받기'
const FULL_LABEL = '전체 화면'
const FULL_EXIT_LABEL = '전체 화면 닫기'
const COLUMNS_LABEL = '칸 보이기 · 숨기기'
const ALL_COLUMNS_LABEL = '모두 고르기'
/** 지금 칸 판의 색인 줄 글(Streamlit 「(index)」 — 공용 읽기 표와 같음). 층 목록 표는 색인을 감춘 채(hide_index) 서서 처음은 꺼져 있다. */
const INDEX_LABEL = '(index)'
// 지금 st.dataframe 선택 칸(selection_mode="single-row" — 줄 앞 체크 칸) 폭과 체크 칸(CheckboxColumn — glide 불 칸 잰 폭) 최소 폭(두 앱 잼
// w12-space geo-after: 넓은 창 칸 경계 · 390 창 표 안 폭 415).
const SELECT_PX = 33
const CHECK_MIN_PX = 50
const PAGE = { title: 'Space 현황', href: 'space_status' }
let measureContext: CanvasRenderingContext2D | null | undefined

/** 그려진 표 글꼴로 칸마다 glide 자동 폭(머리 글 · 칸 글 표본 — 공용 읽기 표 measureAutoWidths 와 같은 길)과 색인 칸 폭을 잰다. 캔버스를
 *  쓸 수 없으면(시험 판) 빈 값 — 칸은 최소 폭으로 선다. */
function measureWidths(columns: readonly TableColumn[], cells: readonly (readonly Cell[])[], index: readonly Cell[], element: HTMLTableElement | null): { columns: number[]; index: number } {
  if (measureContext === undefined) {
    try {
      measureContext = document.createElement('canvas').getContext('2d')
    } catch {
      measureContext = null
    }
  }
  const context = measureContext
  if (!context || !element)
    return { columns: columns.map((column) => (column.kind === 'checkbox' ? Math.max(glideAutoPx(0, []), CHECK_MIN_PX) : glideAutoPx(0, []))), index: glideAutoPx(0, []) }
  const style = getComputedStyle(element)
  context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`
  const sample = glideSampleRows(cells)
  return {
    columns: columns.map((column, at) => {
      const auto = glideAutoPx(context.measureText(column.name).width, sample.map((row) => context.measureText(row[at]?.text ?? '').width))
      return column.kind === 'checkbox' ? Math.max(auto, CHECK_MIN_PX) : auto
    }),
    index: glideAutoPx(0, glideSampleRows(index).map((cell) => context.measureText(cell.text).width)),
  }
}

/** 표 칸 글 — 지금 화면 꼴(대수 localized · % 소수 둘째 자리 고정 · 체크 칸은 표지). */
/** 읽기 표 불 칸 — 지금 glide booleanCell(읽기 전용 st.dataframe) 꼴: 14px 둥근(4) 네모, 켜짐은 채운 상자에 칸 바탕색 체크(glide drawCheckbox 의
 *  세 점 · 선 1.9 · 둥근 끝), 꺼짐은 같은 색 1px 테. 색은 space_status.css .st-df-bool(두 앱 잰 화소 — 글자색 32%). */
export function BoolMark(props: { on: boolean }) {
  return (
    <svg className="st-df-bool" viewBox="0 0 14 14" width="14" height="14" role="img" aria-label={props.on ? 'true' : 'false'} data-on={props.on || undefined}>
      {props.on ? (
        <>
          <rect width="14" height="14" rx="4" />
          <polyline points="3.31 7.11 5.79 9.72 10.85 4.31" />
        </>
      ) : (
        <rect x="0.5" y="0.5" width="13" height="13" rx="4" />
      )}
    </svg>
  )
}

export function cellText(column: TableColumn, value: unknown): string {
  if (value === null || value === undefined) return ''
  if (column.kind === 'percent' && typeof value === 'number') return `${(value * 100).toFixed(2)}%`
  if (column.kind === 'number' && typeof value === 'number') return value.toLocaleString('en-US', { maximumFractionDigits: 4 })
  // 칸 설정 없는 수 칸(지금 glide 기본 — 소수 넷째 자리까지 · 끝 0 뗌 · 자릿점 없음).
  if (column.kind === 'figure' && typeof value === 'number') return value.toLocaleString('en-US', { maximumFractionDigits: 4, useGrouping: false })
  return String(value)
}

/** 표 머리 칸(지금 st.dataframe · st.data_editor 칸 help — 머리에 마우스를 올리면 그 칸 가운데 위에 Streamlit 풍선). 브라우저 title 이
 *  아니라 공용 풍선이고(두 앱 장면 w10-space probe-d 「배치대수」), 풍선 글은 뜬 동안만 칸 안에 선다. `onSort` 를 주면 머리 누름이 정렬
 *  (공용 읽기 표 꼴 — 오름 · 내림 화살표), 아니면 맨 머리(편집 표). */
export function HeadCell(props: {
  help: string | null | undefined
  kind?: string | undefined
  children: ReactNode
  sort?: 'asc' | 'desc' | null | undefined
  onSort?: (() => void) | undefined
  label?: string | undefined
  index?: boolean | undefined
}) {
  const tip = useTip('center')
  const sorting = props.onSort !== undefined
  return (
    <th
      data-kind={props.kind}
      data-index={props.index ? '' : undefined}
      data-sortable={sorting || undefined}
      aria-label={props.label}
      aria-sort={sorting ? (props.sort === 'asc' ? 'ascending' : props.sort === 'desc' ? 'descending' : 'none') : undefined}
      aria-describedby={props.help && tip.open ? tip.id : undefined}
      {...(props.help ? tip.handlers : {})}
    >
      {sorting ? (
        <button type="button" className="st-df-th" onClick={props.onSort}>
          <span>{props.children}</span>
          {props.sort ? <Icon name={props.sort === 'asc' ? 'arrow_upward' : 'arrow_downward'} /> : null}
        </button>
      ) : (
        props.children
      )}
      {props.help && tip.open ? <TipBubble tip={tip} text={props.help} /> : null}
    </th>
  )
}

type CsvLines = { name: string; head: string; rows: string[] }

/** 서버가 지은 CSV 를 파일로 — 막대에서 숨긴 칸은 빼고 지금 정렬 차례로 잇고(켠 색인 칸은 앞 칸), 그 사이 표가 바뀌었으면(409 table_moved)
 *  알림(FL-03)을 띄우고 화면 묶음을 다시 받는다(공용 읽기 표와 같은 길). */
async function saveCsv(csv: TableCsv, hide: readonly string[], order: readonly number[], withIndex: boolean, refresh: () => void): Promise<void> {
  const params = new URLSearchParams({ src: csv.src, ptr: csv.ptr, ...(csv.sum ? { sum: csv.sum } : {}) })
  for (const column of hide) params.append('hide', column)
  if (withIndex) params.set('index', '1')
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
  const picked = lines.rows.length === order.length ? order.map((index) => lines.rows[index] ?? '') : lines.rows
  const url = URL.createObjectURL(new Blob([lines.head + picked.join('')], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.download = lines.name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** 읽기 표 하나. `onOpen` 이면 줄이 그 층을 열고(층 목록), `onPick` 이면 줄 차례를 넘긴다(필요 단축 「이 층에서 단축할 호기」) — 둘 다
 *  지금 selection_mode="single-row" 라 줄 앞 선택 칸이 선다. `fullscreen` 이 거짓이면 전체 화면 단추가 없다(팝오버 안 표 — 지금 Streamlit 이
 *  그 자리에서 끈다). */
export function FloorTableView(props: {
  table: ReadTable
  onOpen?: ((floor: string) => void) | undefined
  onPick?: ((index: number) => void) | undefined
  testId?: string | undefined
  label?: string | undefined
  className?: string | undefined
  fullscreen?: boolean | undefined
}) {
  const { table } = props
  const floors = table.floors ?? []
  const selectable = props.onOpen !== undefined || props.onPick !== undefined
  const fullscreenOn = props.fullscreen !== false
  const queries = useQueryClient()
  // 막대 상태(숨긴 칸 · 찾기)는 표가 쥔다 — 지금 st.dataframe 막대 상태처럼 표가 걷히면(층을 엶 · 사용 편집) 처음으로.
  const [hidden, setHidden] = useState<readonly string[]>([])
  const [sort, setSort] = useState<Sort>(null)
  const [indexShown, setIndexShown] = useState(false)
  const [picking, setPicking] = useState(false)
  const [searching, setSearching] = useState(false)
  const [query, setQuery] = useState('')
  const [hit, setHit] = useState(-1)
  const [full, setFull] = useState(false)
  const pickBox = useRef<HTMLSpanElement>(null)
  const { pickToggle, pickMenu } = usePickMenu(picking, true)
  const dialog = useRef<HTMLDialogElement>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const closePick = useMemo(() => () => setPicking(false), [])
  // 열면 초점이 판 자체에 서고, 판 끝 Tab 은 돈다(지금 st.dataframe 칸 보이기 · 숨기기 판 — 두 앱 장면 pop-build).
  usePopoverDismiss(picking, closePick, pickBox, pickToggle, 'cycle')
  const csv = table.csv && typeof table.csv === 'object' ? table.csv : null
  const shown = table.columns.flatMap((column, index) => (hidden.includes(column.name) ? [] : [index]))
  // 칸 값 · 보일 글 — 정렬은 원래 값(체크 칸은 참 1 · 거짓 0), 찾기는 보일 글(체크 칸 · 숨긴 칸은 찾지 않는다).
  const values: Cell[][] = useMemo(
    () =>
      table.rows.map((row) =>
        table.columns.map((column, at) => {
          const raw = row[at]
          if (column.kind === 'checkbox') return { value: raw === null || raw === undefined ? null : raw ? 1 : 0, text: '' }
          return { value: typeof raw === 'number' || typeof raw === 'string' ? raw : null, text: cellText(column, raw) }
        }),
      ),
    [table],
  )
  const cells: Cell[][] = useMemo(
    () => values.map((row) => row.map((cell, at) => (hidden.includes(table.columns[at]?.name ?? '') ? { value: null, text: '' } : cell))),
    [values, hidden, table.columns],
  )
  const indexValues = useMemo(() => indexCells(table.rows.length), [table.rows.length])
  const order = useMemo(() => visibleOrder(values, sort, indexValues), [values, sort, indexValues])
  const hits = useMemo(() => searchHits(cells, order, query), [cells, order, query])
  const current = hits[hit] ?? hits[0]
  const allShown = hidden.length === 0 && indexShown
  const noneShown = hidden.length === table.columns.length && !indexShown

  // 칸 폭 — 그린 뒤 표 글꼴로 glide 자동 폭을 재고(웹글꼴이 늦게 실리면 실린 뒤 한 번 더), 표 상자 폭을 따라 남는 폭을 칸마다 같게 더한다.
  const tableRef = useRef<HTMLTableElement>(null)
  const [widths, setWidths] = useState<{ columns: number[]; index: number } | null>(null)
  const [boxWidth, setBoxWidth] = useState(0)
  useLayoutEffect(() => {
    let live = true
    const apply = () => {
      if (!live) return
      const next = measureWidths(table.columns, values, indexValues, tableRef.current)
      setWidths((held) => (JSON.stringify(held) === JSON.stringify(next) ? held : next))
    }
    apply()
    void document.fonts?.ready.then(apply)
    return () => {
      live = false
    }
  }, [table.columns, values, indexValues])
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const read = () => setBoxWidth(element.clientWidth)
    read()
    if (typeof ResizeObserver !== 'function') return
    const watch = new ResizeObserver(read)
    watch.observe(element)
    return () => watch.disconnect()
  }, [])
  const basePx = [...(indexShown ? [widths?.index ?? 0] : []), ...shown.map((at) => widths?.columns[at] ?? 0)]
  const lead = selectable ? [SELECT_PX] : []
  const minWidth = lead.reduce((sum, width) => sum + width, 0) + basePx.reduce((sum, width) => sum + width, 0)
  const shares = columnShares([...lead, ...basePx], boxWidth, [...lead.map(() => false), ...basePx.map(() => true)])

  // 전체 화면 — 표를 싼 <dialog> 를 showModal()(공용 읽기 표와 같은 길 — 바깥은 inert, Esc 로 닫힘).
  // 초점은 열면 팝업 칸, 닫으면 「전체 화면」 단추로(shell-17 fullscreen-trap (나) — 공용 읽기 표와 같은 길).
  const fullBefore = useRef(full)
  const fullToggle = useRef<HTMLButtonElement>(null)
  useLayoutEffect(() => {
    const node = dialog.current
    if (!node || fullBefore.current === full) return
    fullBefore.current = full
    if (full && !node.open && typeof node.showModal === 'function') {
      try {
        openInPlace(node)
      } catch {
        // 흉내 환경 — 열지 못하면 제자리 그대로.
      }
    } else if (!full) closeInPlace(node, fullToggle.current)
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
    if (props.onPick) {
      props.onPick(index)
      return
    }
    const floor = floors[index]
    if (floor) props.onOpen?.(floor)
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
      aria-label={full ? `${props.label ?? '층 목록'} ${FULL_LABEL}` : undefined}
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
              {/* 위아래 단추에는 풍선이 없다(공용 읽기 표 · 지금 찾기 상자 Previous · Next Result 와 같음). */}
              <button type="button" className="capa-tool" aria-label={PREV_LABEL} disabled={!hits.length} onClick={() => go(-1)}>
                <Icon name="arrow_upward" />
              </button>
              <button type="button" className="capa-tool" aria-label={NEXT_LABEL} disabled={!hits.length} onClick={() => go(1)}>
                <Icon name="arrow_downward" />
              </button>
            </>
          ) : null}
          {empty ? null : (
            <span className="capa-table-pick" ref={pickBox}>
              {/* 숨긴 칸 수(색인 칸 뺌 — 공용 읽기 표 off.size 와 같은 셈, 숨긴 것이 없으면 수 없음 — grid-21). */}
              <ToolButton ref={pickToggle} label={COLUMNS_LABEL} icon="visibility" count={hidden.length} expanded={picking} onClick={() => setPicking((on) => !on)} onKeyDown={pickEscape} />
              {picking ? (
                // 판 자체는 열 때 초점이 서는 자리(tabIndex -1 — 지금 st.dataframe 칸 판)라 그 Esc 도 판만 닫는다(칸 줄 Esc 는 줄이 받음).
                // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
                <fieldset
                  ref={pickMenu}
                  className="capa-table-pick-menu"
                  tabIndex={-1}
                  aria-label={COLUMNS_LABEL}
                  onKeyDown={(event) => event.target === event.currentTarget && pickEscape(event)}
                >
                  <div className="capa-table-pick-list">
                    <PickRow
                      label={ALL_COLUMNS_LABEL}
                      checked={allShown}
                      mixed={!allShown && !noneShown}
                      onChange={(checked) => {
                        setHidden(checked ? [] : table.columns.map((column) => column.name))
                        setIndexShown(checked)
                      }}
                      onKeyDown={pickEscape}
                    />
                    <hr className="capa-table-pick-rule" />
                    <PickRow label={INDEX_LABEL} checked={indexShown} onChange={setIndexShown} onKeyDown={pickEscape} />
                    {table.columns.map((column) => (
                      <PickRow
                        key={column.name}
                        label={column.name}
                        checked={!hidden.includes(column.name)}
                        onChange={(checked) => setHidden(checked ? hidden.filter((name) => name !== column.name) : [...hidden, column.name])}
                        onKeyDown={pickEscape}
                      />
                    ))}
                  </div>
                </fieldset>
              ) : null}
            </span>
          )}
          {!empty && csv ? (
            <ToolButton
              label={CSV_LABEL}
              icon="download"
              onClick={() =>
                void saveCsv(csv, hidden, order, indexShown, () => void queries.invalidateQueries({ queryKey: ['space'], refetchType: 'active' }))
              }
            />
          ) : null}
          {empty ? null : (
            <ToolButton label={SEARCH_LABEL} icon="search" onClick={() => setSearching(true)} />
          )}
          {fullscreenOn ? (
            <ToolButton ref={fullToggle} label={full ? FULL_EXIT_LABEL : FULL_LABEL} icon={full ? 'fullscreen_exit' : 'fullscreen'} onClick={() => setFull((on) => !on)} />
          ) : null}
        </div>
        <div className={`st-dataframe${props.className ? ` ${props.className}` : ''}`} data-testid={props.testId} aria-label={props.label} ref={scroller}>
          <table ref={tableRef} style={{ minWidth }}>
            <colgroup>
              {shares.map((share, at) => (
                <col key={at} style={{ width: `${share.toFixed(3)}%` }} />
              ))}
            </colgroup>
            <thead>
              <tr>
                {selectable ? <th className="st-df-select" aria-hidden="true" /> : null}
                {indexShown ? (
                  <HeadCell kind="number" help={null} sort={sort?.column === INDEX_COLUMN ? sort.dir : null} label={INDEX_LABEL} onSort={() => setSort(nextSort(sort, INDEX_COLUMN))} index>
                    {''}
                  </HeadCell>
                ) : null}
                {shown.map((index) => {
                  const column = table.columns[index] as TableColumn
                  return (
                    <HeadCell
                      key={column.name}
                      kind={column.kind}
                      help={column.help}
                      sort={sort?.column === index ? sort.dir : null}
                      onSort={() => setSort(nextSort(sort, index))}
                    >
                      {column.name}
                    </HeadCell>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {order.map((rowIndex, position) => {
                const row = table.rows[rowIndex] ?? []
                return (
                <tr
                  key={floors[rowIndex] ?? rowIndex}
                  tabIndex={selectable ? 0 : undefined}
                  data-floor={floors[rowIndex]}
                  data-pick={props.onPick ? '' : undefined}
                  onClick={selectable ? () => open(rowIndex) : undefined}
                  onKeyDown={selectable ? (event) => onKey(event, rowIndex) : undefined}
                >
                  {selectable ? (
                    <td className="st-df-select" aria-hidden="true">
                      <span className="st-df-select-box" />
                    </td>
                  ) : null}
                  {indexShown ? (
                    <td data-kind="number" data-index="">
                      {indexValues[rowIndex]?.text ?? String(rowIndex)}
                    </td>
                  ) : null}
                  {shown.map((at) => {
                    const column = table.columns[at] as TableColumn
                    const found = hits.some((item) => item.position === position && item.column === at)
                    const mark = found
                      ? { 'data-match': true, 'data-current': (current?.position === position && current.column === at) || undefined }
                      : {}
                    return (
                      <td key={column.name} data-kind={column.kind} {...mark}>
                        {column.kind === 'checkbox' ? (
                          <BoolMark on={Boolean(row[at])} />
                        ) : (
                          cellText(column, row[at])
                        )}
                      </td>
                    )
                  })}
                </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </dialog>
  )
}

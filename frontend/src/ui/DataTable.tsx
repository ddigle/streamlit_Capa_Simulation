// Purpose: 읽기 표 부품 — 머리 고정 · 머리 눌러 정렬 · 찾기 · CSV 내려받기(표 도구 막대 한 곳, 지금 앱처럼 표에 올리면 오른쪽 위에 선다).
// 찾기는 줄을 거르지 않고 맞는 칸을 밝히며 건수(「1 result」)와 위아래 이동을 준다
// (지금 표 도구 막대 찾기 — glide). 찾기 · 정렬 · 표 안 스크롤은 화면 값 칸에 두어 탭을 다녀와도 남는다.
// 줄이 많으면(VIRTUAL_FROM 넘음) 보이는 줄만 그린다 — 다 그리면 탭 바꿈이 느려진다(spike 3-6).
// 칸 설정 없는 칸(auto)은 지금 glide 처럼 그려진 표 글꼴로 머리 · 칸 글 폭을 재어 폭을 잡는다(웹글꼴이 실린 뒤 다시 잰다).
import { useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import type { TableBlock } from '../api/types.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../state/screenValues.ts'
import { Icon } from './Icon.tsx'
import { autoColumnPx, barFill, columnShares, nextSort, resultLabel, rowWindow, searchHits, stepHit, visibleOrder, type Sort } from './table.ts'

export const VIRTUAL_FROM = 200
const ROW_PX = 31 // 지금 Streamlit 표 줄 높이(샘플 관측 약 31px — static_capa 표 높이 시험)
const HEADER_PX = 35
// Streamlit 칸 폭 기준(small 75 · medium 200 · large 400px) — 남는 표 폭은 칸마다 같은 몫으로 더한다(glide grow — columnShares).
const WIDTH_PX = { small: 75, medium: 200, large: 400 } as const
/** 칸 기준 폭 — 잰 자동 폭이 있으면 그것, 다음은 수 폭(px), 없으면 Streamlit 칸 갈래 폭. */
const columnPx = (column: TableBlock['columns'][number], measured?: number): number =>
  measured ?? column.px ?? WIDTH_PX[column.width ?? 'small']
// 자동 폭은 첫 줄들만 잰다(긴 표에서 탭을 열 때 무겁지 않게 — 글 길이가 비슷한 표 칸이라 넉넉하다).
const MEASURE_ROWS = 2000
let measureContext: CanvasRenderingContext2D | null | undefined

/** 그려진 표 글꼴로 자동 칸(auto) 폭을 잰다 — 캔버스를 쓸 수 없으면(시험 판 등) 빈 값(서버 어림 px 를 쓴다). */
function measureAutoWidths(table: TableBlock, element: HTMLTableElement): Record<number, number> {
  if (!table.columns.some((column) => column.auto)) return {}
  if (measureContext === undefined) {
    try {
      measureContext = document.createElement('canvas').getContext('2d')
    } catch {
      measureContext = null
    }
  }
  const context = measureContext
  if (!context) return {}
  const style = getComputedStyle(element)
  context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`
  const out: Record<number, number> = {}
  table.columns.forEach((column, index) => {
    if (!column.auto) return
    const widths = [context.measureText(column.label).width]
    for (const row of table.rows.slice(0, MEASURE_ROWS)) widths.push(context.measureText(row[index]?.text ?? '').width)
    out[index] = autoColumnPx(widths)
  })
  return out
}
const SEARCH_LABEL = '찾기'
const PREV_LABEL = '앞 찾은 칸'
const NEXT_LABEL = '다음 찾은 칸'
const CSV_LABEL = 'CSV 내려받기'

export function DataTable(props: {
  screen: string
  name: string
  table: TableBlock
  csvHref?: string
  label?: string
}) {
  const { screen, name, table } = props
  const [query, setQuery] = useScreenValue(screen, `${name}.query`, '')
  const [sort, setSort] = useScreenValue<Sort>(screen, `${name}.sort`, null)
  const [searching, setSearching] = useState(query !== '')
  const scroller = useRef<HTMLDivElement>(null)
  const tableRef = useRef<HTMLTableElement>(null)
  const [measured, setMeasured] = useState<Record<number, number>>({})
  const [boxWidth, setBoxWidth] = useState(0)
  const [scrollTop, setScrollTop] = useState(() => readScreenValue(screen, `${name}.scroll`, 0))
  const order = useMemo(() => visibleOrder(table.rows, sort), [table.rows, sort])
  const hits = useMemo(() => searchHits(table.rows, order, query), [table.rows, order, query])
  const [hit, setHit] = useState(-1)
  const current = hits[hit] ?? hits[0]
  const virtual = order.length > VIRTUAL_FROM
  const maxHeight = table.height === 'content' ? undefined : table.height
  const slice = virtual
    ? rowWindow(order.length, scrollTop, (maxHeight ?? 560) - HEADER_PX, ROW_PX)
    : { start: 0, end: order.length }

  // 보일 때마다(처음 · <Activity> 로 다시 보일 때) 적어 둔 표 안 스크롤로 되돌린다.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const held = readScreenValue(screen, `${name}.scroll`, 0)
    if (element.scrollTop !== held) element.scrollTop = held
  }, [screen, name])

  // 자동 칸 폭 — 그린 뒤 표 글꼴로 재고, 웹글꼴이 늦게 실리면 실린 뒤 한 번 더 잰다.
  useLayoutEffect(() => {
    const element = tableRef.current
    if (!element) return
    let live = true
    const apply = () => {
      if (!live || !tableRef.current) return
      const next = measureAutoWidths(table, tableRef.current)
      setMeasured((held) => (JSON.stringify(held) === JSON.stringify(next) ? held : next))
    }
    apply()
    document.fonts?.ready.then(apply, () => undefined)
    return () => {
      live = false
    }
  }, [table])

  // 표 칸 폭(세로 막대를 뺀 안 폭) — 남는 폭을 칸마다 같은 몫으로 나누는 데 쓴다. 숨은 탭(0)에서 다시 보이면 다시 잰다.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const read = () => setBoxWidth(element.clientWidth)
    read()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(read)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // 찾은 칸으로 옮긴다 — 표 안 세로 위치만(줄 높이 고정) 맞춰 그 줄이 보이게 한다.
  const go = (step: 1 | -1) => {
    // 아직 옮기지 않았으면 첫 찾은 칸이 지금 칸이다(밝혀 보인다) — 거기서 한 칸 옮긴다.
    const next = stepHit(hit < 0 && hits.length ? 0 : hit, hits.length, step)
    setHit(next)
    const target = hits[next]
    const element = scroller.current
    if (!target || !element) return
    const top = target.position * ROW_PX
    const room = element.clientHeight - HEADER_PX
    if (top < element.scrollTop) element.scrollTop = top
    else if (top + ROW_PX > element.scrollTop + room) element.scrollTop = top + ROW_PX - room
  }

  // 표 최소 폭 = Streamlit 칸 기준 폭의 합 — 좁은 창에서는 표 안에서 가로로 민다(지금 표와 같다).
  const basePx = table.columns.map((item, index) => columnPx(item, measured[index]))
  const minWidth = basePx.reduce((sum, width) => sum + width, 0)
  const shares = columnShares(basePx, boxWidth)
  const barIndex = table.bar ? table.columns.findIndex((column) => column.name === table.bar?.column) : -1
  // 막대 칸 글 자리 — glide range-cell 처럼 칸에서 가장 긴 글 폭을 모든 줄이 같이 비워 막대 길이가 줄마다 같다.
  const barMeasure = useMemo(
    () => (barIndex < 0 ? '' : table.rows.reduce((long, row) => ((row[barIndex]?.text ?? '').length > long.length ? (row[barIndex]?.text ?? '') : long), '')),
    [table.rows, barIndex],
  )
  const style: CSSProperties = maxHeight ? { maxHeight } : {}

  return (
    <div className="capa-table" data-key={`${screen}_${name}`} data-testid={`table-${name}`}>
      <div className="capa-table-tools" data-open={searching || undefined}>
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
            <output className="capa-table-results" data-key={`${screen}_${name}_results`}>
              {resultLabel(hits.length)}
            </output>
            <button type="button" className="capa-tool" aria-label={PREV_LABEL} title={PREV_LABEL} disabled={!hits.length} onClick={() => go(-1)}>
              <Icon name="arrow_upward" />
            </button>
            <button type="button" className="capa-tool" aria-label={NEXT_LABEL} title={NEXT_LABEL} disabled={!hits.length} onClick={() => go(1)}>
              <Icon name="arrow_downward" />
            </button>
          </>
        ) : null}
        <button type="button" className="capa-tool" aria-label={SEARCH_LABEL} title={SEARCH_LABEL} onClick={() => setSearching(true)}>
          <Icon name="search" />
        </button>
        {props.csvHref ? (
          <a className="capa-tool" href={props.csvHref} download aria-label={CSV_LABEL} title={CSV_LABEL}>
            <Icon name="download" />
          </a>
        ) : null}
      </div>
      <div
        className="capa-table-scroll"
        ref={scroller}
        style={style}
        onScroll={(event) => {
          const top = event.currentTarget.scrollTop
          writeScreenValue(screen, `${name}.scroll`, top)
          if (virtual) setScrollTop(top)
        }}
      >
        <table ref={tableRef} aria-label={props.label} style={{ minWidth }}>
          <colgroup>
            {table.columns.map((column, index) => (
              <col
                key={column.name}
                style={{ width: `${(shares[index] ?? 0).toFixed(3)}%` }}
              />
            ))}
          </colgroup>
          <thead>
            <tr>
              {table.columns.map((column, index) => {
                const active = sort?.column === index ? sort.dir : undefined
                return (
                  <th
                    key={column.name}
                    scope="col"
                    data-align={column.align}
                    aria-sort={active === 'asc' ? 'ascending' : active === 'desc' ? 'descending' : 'none'}
                  >
                    <button type="button" className="capa-th" onClick={() => setSort(nextSort(sort, index))}>
                      <span>{column.label}</span>
                      {column.help ? (
                        <span className="capa-th-help" title={column.help} data-help={column.help}>
                          <Icon name="help" />
                        </span>
                      ) : null}
                      {active ? <Icon name={active === 'asc' ? 'arrow_upward' : 'arrow_downward'} /> : null}
                    </button>
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody>
            {virtual && slice.start > 0 ? (
              <tr aria-hidden="true" style={{ height: slice.start * ROW_PX }} />
            ) : null}
            {order.slice(slice.start, slice.end).map((rowIndex, offset) => {
              const row = table.rows[rowIndex] ?? []
              const position = slice.start + offset
              return (
                <tr key={rowIndex}>
                  {row.map((cell, index) => {
                    const column = table.columns[index]
                    const found = hits.some((item) => item.position === position && item.column === index)
                    const mark = found
                      ? { 'data-match': true, 'data-current': (current?.position === position && current.column === index) || undefined }
                      : {}
                    if (index === barIndex && table.bar) {
                      const fill = barFill(cell.value, table.bar.min, table.bar.max)
                      return (
                        <td key={column?.name ?? index} className="capa-bar-cell" data-tone={table.bar.tone} {...mark}>
                          <span className="capa-bar-line">
                            <span className="capa-bar" aria-hidden="true">
                              <span className="capa-bar-fill" style={{ width: `${(fill * 100).toFixed(2)}%` }} />
                            </span>
                            <span className="capa-bar-text" data-measure={barMeasure}>
                              {cell.text}
                            </span>
                          </span>
                        </td>
                      )
                    }
                    return (
                      <td key={column?.name ?? index} data-align={column?.align} {...mark}>
                        {cell.text}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
            {virtual && slice.end < order.length ? (
              <tr aria-hidden="true" style={{ height: (order.length - slice.end) * ROW_PX }} />
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}

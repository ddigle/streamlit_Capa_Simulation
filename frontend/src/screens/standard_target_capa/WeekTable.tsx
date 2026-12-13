// Purpose: 주차 표 — 지금 Plotly 표 쌍(분류 칸 붙박음 + 주차 칸 가로 스크롤)을 HTML 표 하나로(11-19 D3 방향 「단순 월 표는 HTML 표」).
// 글 · 칸 폭 · 묶음 줄무늬 · 묶음 경계는 서버가 지은 그대로 그린다(결정 4) — 분류 칸 폭은 지금 셈(px), 주차 칸은
// 100px, 머리 = 줄 27px(줄 높이 촘촘 단계 — views-01), 묶음 경계선은 바뀐 분류 칸부터 굵기를 줄여 긋는다(지금 `_add_table_grid`).
// 가로 스크롤 자리는 화면 값 칸에 두어 탭을 다녀와도 남는다. 주차 칸 위에는 지금 표와 같은 손수 가로 막대(horizontal_scrollbar —
// 높이 SCROLLBAR_HEIGHT_PX 10px)를 얹고 상자 자체 막대는 숨긴다 — 표가 길어도 막대가 표 끝에 떨어지지 않는다. 표준 목표는 보는 화면이라
// 페이지째 구르되, 손잡이와 주차 머리 줄은 탭 줄 밑에 붙는다(ui/pageHead — UI-DAT-13 가칭 · 보드 답 D3-FIT 줄 1 · D3-BULK 줄 3).
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { useApp } from '../../state/app.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { newMonthColumns, newRangeColumns, newWeekColumns, useScreenFetching, type DayRange } from '../../ui/newColumns.ts'
import { usePageHead } from '../../ui/pageHead.ts'
import type { WeekTable as WeekTablePayload } from './api.ts'

const WEEK_PX = 100
const OUTER_PX = 1.8
/** 지금 tokens.SCROLLBAR_HEIGHT_PX — 손수 가로 막대 높이. */
const SCROLLBAR_PX = 10
/** 키보드 화살표 한 번에 옮기는 폭 — 주차 칸 하나. */
const STEP_PX = WEEK_PX

/** 주차 칸 위 손수 가로 막대와 그 상자 — 상자 scrollLeft 를 잡는 얇은 손잡이(지금 horizontal_scrollbar 와 같은 동작: 손잡이 끌기 ·
 *  길 누르기 · 상자를 옮기면 손잡이가 따라감). 키보드는 ← → · Home · End. 상자 자리(scrollLeft)는 화면 값 칸에 둔다. */
function ScrollRegion(props: {
  screen: string
  holdKey: string
  offset: number
  label: string
  children: ReactNode
}) {
  const box = useRef<HTMLDivElement>(null)
  const track = useRef<HTMLDivElement>(null)
  const id = useId()
  const [thumb, setThumb] = useState({ left: 0, width: 0, ratio: 0 })
  usePageHead(box, ':scope > table > thead')
  const measure = useCallback(() => {
    const element = box.current
    const rail = track.current
    if (!element || !rail) return
    const visible = element.clientWidth
    const total = element.scrollWidth
    const railWidth = rail.clientWidth
    if (total <= visible || railWidth <= 0) {
      setThumb((before) => (before.width === 0 ? before : { left: 0, width: 0, ratio: 0 }))
      return
    }
    const width = Math.max(40, (visible / total) * railWidth)
    const ratio = element.scrollLeft / (total - visible)
    const left = ratio * (railWidth - width)
    setThumb((before) => (before.left === left && before.width === width ? before : { left, width, ratio }))
  }, [])
  // 탭을 다녀오면 옮겨 둔 자리 그대로.
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const held = readScreenValue(props.screen, props.holdKey, 0)
    if (element.scrollLeft !== held) element.scrollLeft = held
    measure()
  }, [props.screen, props.holdKey, measure])
  useEffect(() => {
    const element = box.current
    const rail = track.current
    if (!element || !rail) return
    // 상자 · 길 · 표(주차 수가 바뀌면 표 폭이 바뀐다)의 크기가 바뀌면 손잡이를 다시 잰다.
    const observer = new ResizeObserver(() => measure())
    observer.observe(element)
    observer.observe(rail)
    if (element.firstElementChild) observer.observe(element.firstElementChild)
    return () => observer.disconnect()
  }, [measure])
  const moveTo = (clientX: number, grab: number) => {
    const element = box.current
    const rail = track.current
    if (!element || !rail) return
    const room = rail.clientWidth - thumb.width
    if (room <= 0) return
    const ratio = Math.min(1, Math.max(0, (clientX - rail.getBoundingClientRect().left - grab) / room))
    element.scrollLeft = ratio * (element.scrollWidth - element.clientWidth)
  }
  const nudge = (to: number | 'start' | 'end') => {
    const element = box.current
    if (!element) return
    if (to === 'start') element.scrollLeft = 0
    else if (to === 'end') element.scrollLeft = element.scrollWidth
    else element.scrollLeft += to
  }
  return (
    <div className="stc-week-region">
      <div className="stc-week-scrollbar-row capa-pagehead-bar" style={{ paddingLeft: props.offset }}>
        <div
          ref={track}
          className="stc-week-scrollbar"
          data-testid="stc-week-scrollbar"
          role="scrollbar"
          aria-controls={id}
          aria-label={props.label}
          aria-orientation="horizontal"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(thumb.ratio * 100)}
          tabIndex={thumb.width > 0 ? 0 : -1}
          style={{ height: SCROLLBAR_PX }}
          data-idle={thumb.width === 0 || undefined}
          onKeyDown={(event) => {
            const moves: Record<string, number | 'start' | 'end'> = { ArrowLeft: -STEP_PX, ArrowRight: STEP_PX, Home: 'start', End: 'end' }
            const to = moves[event.key]
            if (to === undefined) return
            event.preventDefault()
            nudge(to)
          }}
          onPointerDown={(event) => {
            if (event.target !== event.currentTarget) return
            moveTo(event.clientX, thumb.width / 2)
          }}
        >
          {thumb.width > 0 ? (
            <div
              className="stc-week-scrollbar-thumb"
              style={{ width: thumb.width, transform: `translateX(${thumb.left}px)` }}
              onPointerDown={(event) => {
                const grab = event.clientX - event.currentTarget.getBoundingClientRect().left
                event.currentTarget.setPointerCapture(event.pointerId)
                const move = (next: PointerEvent) => moveTo(next.clientX, grab)
                const up = () => {
                  window.removeEventListener('pointermove', move)
                  window.removeEventListener('pointerup', up)
                }
                window.addEventListener('pointermove', move)
                window.addEventListener('pointerup', up)
              }}
            />
          ) : null}
        </div>
      </div>
      <div
        id={id}
        className="stc-week capa-pagehead-box"
        ref={box}
        style={{ ['--capa-pagehead-inset' as string]: `${SCROLLBAR_PX}px` }}
        data-testid="stc-week-table"
        onScroll={(event) => {
          writeScreenValue(props.screen, props.holdKey, event.currentTarget.scrollLeft)
          measure()
        }}
      >
        {props.children}
      </div>
    </div>
  )
}

function boundaryWidth(column: number): number {
  return Math.max(1, OUTER_PX - column * 0.16)
}

function boundary(column: number): CSSProperties {
  return {
    borderTopWidth: `${Number(boundaryWidth(column).toFixed(2))}px`,
    borderTopStyle: 'solid',
    borderTopColor: 'var(--capa-border-strong)',
  }
}

/** 뼈대 머리 칸 — 글 없이 막대, 접근성 이름은 그 열 이름. */
function skeletonHead(name: string): ReactNode {
  return (
    <th key={`s${name}`} scope="col" className="capa-skeleton-cell" data-skeleton="" aria-label={name}>
      <span className="capa-skeleton-bar" />
    </th>
  )
}

/** 뼈대 값 칸 — 그 줄 묶음 경계선은 값 칸과 같게. */
function skeletonCell(name: string, line: number | null): ReactNode {
  return (
    <td key={`s${name}`} className="capa-skeleton-cell" data-skeleton="" aria-hidden="true" style={line !== null ? boundary(line) : undefined}>
      <span className="capa-skeleton-bar" />
    </td>
  )
}

export function WeekTable(props: {
  screen: string
  name: string
  table: WeekTablePayload
  label: string
  /** 화면 조회일(stc-dates) — 고른 조회일(asked) · 지금 표가 그린 답의 조회일(shown). 주면 새 열 뼈대를 앱 조회기간이 아니라 이 범위로
   *  판정한다(리드 L21 D9 — 앞쪽 뼈대는 분류 칸 뒤 · 주차 앞, 고른 조회일 밖 뒤쪽 뼈대는 서지 않음). bounds(답의 조회일 범위 끝)를 주면 귀속
   *  달이 그 밖인 주는 세우지 않는다. 주지 않으면 지금 꼴(앱 조회기간 · 끝 뒤만). */
  dates?: { asked: DayRange | null; shown: DayRange | null; bounds?: DayRange | null } | undefined
}) {
  const { table } = props
  const key = `${props.name}.scrollLeft`

  const lefts = table.widths.reduce<number[]>((acc, _width, index) => {
    acc.push(index === 0 ? 0 : (acc[index - 1] ?? 0) + (table.widths[index - 1] ?? 0))
    return acc
  }, [])
  const frozen = table.widths.reduce((sum, width) => sum + width, 0)
  // 다시 받는 동안(조회일 · 조회기간을 늘림) 새로 생길 주차 · 달 열 — 회색 뼈대로 먼저 세운다(있던 칸은 흐림 그대로 · 받으면 서버 열로).
  // 화면 조회일을 주면 그 범위로 판정해 앞쪽 새 열은 분류 칸 뒤 · 주차 앞, 뒤쪽은 끝에(리드 L21 D9).
  const fetching = useScreenFetching(props.screen)
  const period = useApp((state) => state.period)
  const names = table.weeks.map((week) => week.name)
  const ranged = props.dates ? newRangeColumns(names, props.dates.asked, props.dates.shown, fetching, props.dates.bounds) : null
  const before = ranged ? ranged.before : []
  const skeleton = ranged
    ? ranged.after
    : [...newWeekColumns(names, period, fetching), ...newMonthColumns(names, period, fetching)].filter((name) => name > (names[names.length - 1] ?? ''))
  const total = frozen + (table.weeks.length + before.length + skeleton.length) * WEEK_PX
  const last = table.columns.length - 1

  return (
    <ScrollRegion screen={props.screen} holdKey={key} offset={frozen} label="주차별 데이터 가로 스크롤">
      <table aria-label={props.label} style={{ width: total, minWidth: total }}>
        <colgroup>
          {table.widths.map((width, index) => (
            <col key={table.columns[index]?.name ?? index} style={{ width }} />
          ))}
          {before.map((name) => (
            <col key={`s${name}`} style={{ width: WEEK_PX }} />
          ))}
          {table.weeks.map((week) => (
            <col key={week.name} style={{ width: WEEK_PX }} />
          ))}
          {skeleton.map((name) => (
            <col key={`s${name}`} style={{ width: WEEK_PX }} />
          ))}
        </colgroup>
        <thead className="capa-pagehead-row">
          <tr>
            {table.columns.map((column, index) => (
              <th
                key={column.name}
                scope="col"
                className="stc-week-frozen"
                data-last={index === last || undefined}
                style={{ left: lefts[index] }}
              >
                {column.label}
              </th>
            ))}
            {before.map(skeletonHead)}
            {table.weeks.map((week) => (
              <th key={week.name} scope="col">
                {week.label}
              </th>
            ))}
            {skeleton.map(skeletonHead)}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, rowIndex) => {
            const odd = row.group % 2 === 1
            const line = row.boundary
            return (
              <tr key={rowIndex} data-group={odd ? 'odd' : 'even'}>
                {row.cells.map((cell, index) => {
                  const style: CSSProperties =
                    line !== null && index >= line ? { left: lefts[index], ...boundary(line) } : { left: lefts[index] }
                  return (
                    <th
                      key={table.columns[index]?.name ?? index}
                      scope="row"
                      className="stc-week-frozen"
                      data-last={index === last || undefined}
                      style={style}
                    >
                      {cell}
                    </th>
                  )
                })}
                {before.map((name) => skeletonCell(name, line))}
                {row.values.map((value, index) => (
                  <td
                    key={table.weeks[index]?.name ?? index}
                    style={line !== null ? boundary(line) : undefined}
                  >
                    {value}
                  </td>
                ))}
                {skeleton.map((name) => skeletonCell(name, line))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </ScrollRegion>
  )
}

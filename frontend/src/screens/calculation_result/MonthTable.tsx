// Purpose: 계층 월 표 — 서버가 지은 보이는 표(api/month_table.py)를 HTML 표 둘(분류 칸 · 달 칸)로 그린다(나중 결정 D3 「단순 월 표는 HTML 표」 권장안).
// 지금 render_split_scroll_table(Plotly 표 쌍)과 같은 꼴: 분류 칸(서버가 준 px 폭)과 달 칸(100px · 가로 스크롤)이 나란한 두 칸이고, 칸마다
// 위에 손수 가로 막대(ui/HScrollbar — 지금 horizontal_scrollbar, 높이 10px · 넘치지 않으면 길만 숨고 칸 높이는 남아 두 표 첫 행이 맞음)를
// 얹고 상자 자체 막대는 숨긴다. 분류 칸 폭은 px 로 못박되, 본문이 분류 폭 + 달 두 칸(200px)보다 좁으면 같은 비율로 주고(바닥 = 가장 넓은
// 칸이 좌우 여백을 다 내준 폭), 달 칸이 80px 만 남으면 분류 칸이 더 좁아지며 제 칸 안에서 바닥 폭을 지킨 채 제 막대로 스크롤한다
// (지금 split_scroll_columns_style · min_width_scroll_rules). 머리 = 줄 27px(줄 높이 촘촘 단계 — views-01), 맨 앞 분류가 바뀔 때마다 줄무늬, 묶음 경계는 바뀐
// 분류 칸부터 깊을수록 가는 선, 분기가 바뀌는 달 경계는 굵은 선. 칸 글은 서버 글 그대로다(결정 4). 달 칸 가로 자리는 화면 값 칸에 두어
// 탭을 다녀와도 남는다. 보는 화면이라 페이지째 구르되, 두 칸의 손잡이와 머리 줄은 탭 줄 밑에 붙는다(ui/pageHead — UI-DAT-13 가칭 · 보드 답
// D3-FIT 줄 3).
import { useLayoutEffect, useRef, type CSSProperties, type UIEvent } from 'react'
import { hrefFor } from '../../router/router.ts'
import { mayOpen } from '../../shell/navigate.ts'
import { useApp } from '../../state/app.ts'
import { noteLeft } from '../../state/returnFocus.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { HScrollbar, SCROLLBAR_PX } from '../../ui/HScrollbar.tsx'
import { usePageHead } from '../../ui/pageHead.ts'
import { monthText, newMonthColumns, useScreenFetching } from '../../ui/newColumns.ts'

// 머리 줄은 손잡이(10px) 밑에 붙는다 — 굴림 연동 기준선을 손잡이 높이만큼 안쪽으로.
const PAGEHEAD_INSET = { ['--capa-pagehead-inset' as string]: `${SCROLLBAR_PX}px` } as CSSProperties

export type MonthCell = { value: string | number | null; text: string }

/** 분류 칸 표 끝 붙박이 칸(개편 views-07 — 확보율 표 「미달 첫 달」, kind first_short) — 줄은 표 줄 차례, 글은 서버 판정 그대로.
 *  `links` 는 그 칸 글의 갈 곳(원본 공정 · 그 달, 빈칸은 null — views-08). */
export type MonthTableTail = { label: string; kind: 'first_short'; px: number; cells: MonthCell[]; links?: ({ process: string; month: number } | null)[] }

/** 「미달 첫 달」 칸 글을 누르면 공정 Capa 상세를 그 공정 · 그 달로 연다(개편 views-08 — 갈 곳 하나라 메뉴 없이 곧바로, 주소 `from=calc`
 *  가 출처 띠 · 「← 산출 결과」 를 세운다). 탭 상한이면 TAB-01 만 — 이 화면은 살아 있어 돌아오면 가로 스크롤 · 접힘 그대로. */
function openDetail(link: { process: string; month: number }): void {
  if (!mayOpen('process_capa_detail')) return
  window.history.pushState(null, '', hrefFor('process_capa_detail', { process: link.process, month: String(link.month), from: 'calc' }))
  window.dispatchEvent(new PopStateEvent('popstate'))
}

export type MonthTableBlock = {
  columns: { name: string; label: string; kind: 'class' | 'month' }[]
  rows: MonthCell[][]
  classes: number
  widths: number[]
  groups: number[]
  bounds: [number, number][]
  format: { decimals: number; kind: 'number' | 'percent' }
  page: { size: number; index: number; total: number; options: string[] } | null
  tail?: MonthTableTail
}

export const MONTH_COLUMN_PX = 100
// 본문이 좁아도 달 칸에 남기는 폭(지금 monthly_table_base.MONTH_FLOOR_PX).
export const MONTH_FLOOR_PX = 80
// 본문이 분류 폭 + 이 몫보다 좁으면 분류 · 달 칸이 같은 비율로 준다(지금 MONTH_ROOM_COLUMNS × MONTH_COLUMN_WIDTH_PX).
export const MONTH_ROOM_PX = 2 * MONTH_COLUMN_PX
/** 분류 칸 막대 이름(지금 render_split_scroll_table 의 aria_label — 달 쪽은 기본 「월별 데이터 가로 스크롤」). */
export const LABEL_SCROLL_LABEL = '분류 칸 가로 스크롤'
const OUTER_BORDER_PX = 1.8

/** 분기 열쇠(연 2자리, 0-기준 분기) — 지금 monthly_table_base.quarter_key. YYYYMM 이 아니면 null. */
export function quarterKey(name: string): string | null {
  const text = name.trim()
  if (text.length !== 6 || !/^\d{6}$/.test(text)) return null
  return `${text.slice(2, 4)}:${Math.floor((Number(text.slice(4, 6)) - 1) / 3)}`
}

/** 묶음 경계 선 굵기 — 지금 _add_table_grid: max(1, 바깥 테두리 − 바뀐 칸 × 0.16). */
export function boundaryWidth(changedColumn: number): number {
  return Math.max(1, OUTER_BORDER_PX - changedColumn * 0.16)
}

/** 분류 칸이 글을 자르지 않고 줄 수 있는 가장 좁은 합계 폭 — 지금 classification_floor_px. */
export function classificationFloorPx(widths: readonly number[]): number {
  if (!widths.length) return 0
  const widest = Math.max(...widths)
  const share = (widest - TOKENS.constants.CLASSIFICATION_HORIZONTAL_PADDING_PX) / widest
  return Math.ceil(widths.reduce((sum, width) => sum + width, 0) * share)
}

/** 분류 칸 폭 CSS — 지금 split_scroll_columns_style(month_room_px · label_floor_px · month_floor_px 를 준 갈래). */
export function labelColumnCss(widths: readonly number[]): string {
  const label = widths.reduce((sum, width) => sum + width, 0)
  const share = (label / (label + MONTH_ROOM_PX)) * 100
  const kept = `clamp(${classificationFloorPx(widths)}px, ${share.toFixed(3)}%, ${label}px)`
  return `min(${kept}, calc(100% - ${MONTH_FLOOR_PX}px))`
}

export function MonthTable(props: { screen: string; name: string; table: MonthTableBlock }) {
  const { screen, name, table } = props
  const months = useRef<HTMLDivElement>(null)
  const labels = useRef<HTMLDivElement>(null)
  const tail = table.tail
  // 붙박이 끝 칸(개편 views-07)은 분류 칸 표 안 마지막 칸 — 그 폭만큼 분류 칸 자리가 넓어지고 달 칸 표가 좁아진다.
  const widths = tail ? [...table.widths, tail.px] : table.widths
  const classWidth = widths.reduce((sum, width) => sum + width, 0)
  const monthColumns = table.columns.slice(table.classes)
  // 다시 받는 동안(조회기간을 늘림) 새로 생길 달 열 — 회색 뼈대로 앞뒤에 먼저 세우고, 받으면 서버 열로 갈아 낀다(있던 칸은 흐림 그대로).
  const fetching = useScreenFetching(screen)
  const period = useApp((state) => state.period)
  const skeleton = newMonthColumns(
    monthColumns.map((column) => column.name),
    period,
    fetching,
  )
  const before = skeleton.filter((month) => month < (monthColumns[0]?.name ?? ''))
  const after = skeleton.filter((month) => !before.includes(month))
  const monthWidth = (monthColumns.length + skeleton.length) * MONTH_COLUMN_PX
  const bounds = new Map(table.bounds.map(([row, column]) => [row, column]))
  const quarters = monthColumns.map((column) => quarterKey(column.name))

  // 기억한 달 칸 가로 자리로 되돌린다(탭을 다녀오면 보던 자리).
  useLayoutEffect(() => {
    const element = months.current
    if (!element) return
    const held = readScreenValue(screen, `${name}.scrollLeft`, 0)
    if (held && element.scrollLeft !== held) element.scrollLeft = held
  }, [screen, name])

  usePageHead(labels, ':scope > table > thead')
  usePageHead(months, ':scope > table > thead')
  const onMonths = (event: UIEvent<HTMLDivElement>) => writeScreenValue(screen, `${name}.scrollLeft`, event.currentTarget.scrollLeft)
  const rowStyle = (rowIndex: number): CSSProperties | undefined => {
    const changed = bounds.get(rowIndex)
    return changed === undefined ? undefined : ({ '--calc-bw': `${boundaryWidth(changed)}px` } as CSSProperties)
  }

  return (
    <div className="calc-mt" data-testid={`month-table-${name}`} data-key={name} style={{ ['--calc-mt-label' as string]: labelColumnCss(widths) }}>
      <div className="calc-mt-labels" data-key={`${name}_label_canvas`}>
        <HScrollbar target={labels} label={LABEL_SCROLL_LABEL} dataKey={`${name}_label_scrollbar`} className="capa-pagehead-bar" />
        <div className="calc-mt-lscroll capa-hscroll-target capa-pagehead-box" ref={labels} data-key={`${name}_label_scroll`} style={PAGEHEAD_INSET}>
          <table className="calc-mt-ltable" style={{ minWidth: classificationFloorPx(widths) }}>
            <colgroup>
              {widths.map((width, index) => (
                <col key={`c${index}`} style={{ width: `${(width / Math.max(classWidth, 1)) * 100}%` }} />
              ))}
            </colgroup>
            <thead className="capa-pagehead-row">
              <tr>
                {table.columns.slice(0, table.classes).map((column, index) => (
                  <th key={column.name} scope="col" className="calc-mt-c" data-last={(!tail && index === table.classes - 1) || undefined}>
                    {column.label}
                  </th>
                ))}
                {tail ? (
                  <th scope="col" className="calc-mt-c calc-mt-tail" data-kind={tail.kind} data-last="">
                    {tail.label}
                  </th>
                ) : null}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, rowIndex) => {
                const changed = bounds.get(rowIndex)
                return (
                  <tr key={rowIndex} data-odd={(table.groups[rowIndex] ?? 0) % 2 === 1 || undefined} style={rowStyle(rowIndex)}>
                    {row.slice(0, table.classes).map((cell, index) => (
                      <td
                        key={index}
                        className="calc-mt-c"
                        data-last={(!tail && index === table.classes - 1) || undefined}
                        data-bound={changed !== undefined && index >= changed ? '' : undefined}
                        title={cell.text || undefined}
                      >
                        {cell.text}
                      </td>
                    ))}
                    {tail ? (
                      <td className="calc-mt-c calc-mt-tail" data-kind={tail.kind} data-last="" data-bound={changed !== undefined ? '' : undefined}>
                        <TailText text={tail.cells[rowIndex]?.text ?? ''} link={tail.links?.[rowIndex] ?? null} label={row[table.classes - 1]?.text ?? ''} screen={screen} returnKey={`${name}:${rowIndex}`} />
                      </td>
                    ) : null}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
      <div className="calc-mt-months" data-key={`${name}_month_region`}>
        <HScrollbar target={months} dataKey={`${name}_scrollbar`} className="capa-pagehead-bar" />
        <div className="calc-mt-scroll capa-hscroll-target capa-pagehead-box" ref={months} onScroll={onMonths} data-key={`${name}_month_scroll`} style={PAGEHEAD_INSET}>
          <table className="calc-mt-mtable" style={{ width: monthWidth }}>
            <colgroup>
              {before.map((month) => (
                <col key={`s${month}`} style={{ width: MONTH_COLUMN_PX }} />
              ))}
              {monthColumns.map((column) => (
                <col key={column.name} style={{ width: MONTH_COLUMN_PX }} />
              ))}
              {after.map((month) => (
                <col key={`s${month}`} style={{ width: MONTH_COLUMN_PX }} />
              ))}
            </colgroup>
            <thead className="capa-pagehead-row">
              <tr>
                {before.map((month) => (
                  <SkeletonHead key={`s${month}`} month={month} />
                ))}
                {monthColumns.map((column, index) => (
                  <th key={column.name} scope="col" className="calc-mt-m" data-quarter={quarterEdge(quarters, index) || undefined}>
                    {column.label}
                  </th>
                ))}
                {after.map((month) => (
                  <SkeletonHead key={`s${month}`} month={month} />
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, rowIndex) => (
                <tr key={rowIndex} data-odd={(table.groups[rowIndex] ?? 0) % 2 === 1 || undefined} style={rowStyle(rowIndex)}>
                  {before.map((month) => (
                    <SkeletonCell key={`s${month}`} />
                  ))}
                  {row.slice(table.classes).map((cell, index) => (
                    <td key={index} className="calc-mt-m" data-quarter={quarterEdge(quarters, index) || undefined} data-bound={bounds.has(rowIndex) ? '' : undefined}>
                      {cell.text}
                    </td>
                  ))}
                  {after.map((month) => (
                    <SkeletonCell key={`s${month}`} />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

/** 「미달 첫 달」 칸 글 — 갈 곳이 있으면 링크 단추(Tab 이 닿고 Enter · Space 는 단추 기본), 빈칸 · 갈 곳 없음은 글만. 누르면 그 화면 · 칸 열쇠와
 *  갈 곳(`data-return-to` — 줄 정체 = 공정. 이 표는 한 줄이 공정 하나이고 달은 그 칸 값일 뿐이라 달은 넣지 않는다)을 적어 두어 상세의 「← 산출
 *  결과」 로 돌아오면 이 단추에 초점이 돌아온다 — 그 사이 표가 새 답으로 바뀌어 이 차례에 다른 공정이 서면 그 단추에는 주지 않고, 같은 공정 줄은
 *  미달 첫 달만 바뀌어도(조회기간 · 리비전) 그 줄 단추에 준다(state/returnFocus — 개편 views-23 · F38). */
function TailText(props: { text: string; link: { process: string; month: number } | null; label: string; screen: string; returnKey: string }) {
  const { link } = props
  if (!link || !props.text) return <>{props.text}</>
  return (
    <button
      type="button"
      className="calc-mt-tail-link"
      data-key="calc_first_short_link"
      data-return-key={props.returnKey}
      data-return-to={link.process}
      aria-label={`${props.label} ${props.text} 공정 Capa 상세 열기`}
      onClick={() => {
        noteLeft(props.screen, props.returnKey, link.process)
        openDetail(link)
      }}
    >
      {props.text}
    </button>
  )
}

/** 새로 생길 달 열 머리 — 글 없이 옅은 막대(접근성 이름은 그 달). */
function SkeletonHead(props: { month: string }) {
  return (
    <th scope="col" className="calc-mt-m capa-skeleton-cell" data-skeleton="" aria-label={monthText(props.month)}>
      <span className="capa-skeleton-bar" />
    </th>
  )
}

function SkeletonCell() {
  return (
    <td className="calc-mt-m capa-skeleton-cell" data-skeleton="" aria-hidden="true">
      <span className="capa-skeleton-bar" />
    </td>
  )
}

function quarterEdge(quarters: (string | null)[], index: number): boolean {
  if (index <= 0) return false
  const here = quarters[index]
  const before = quarters[index - 1]
  return here !== null && here !== undefined && before !== null && before !== undefined && here !== before
}

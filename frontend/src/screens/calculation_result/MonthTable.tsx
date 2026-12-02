// Purpose: 계층 월 표 — 서버가 지은 보이는 표(api/month_table.py)를 HTML 표로 그린다(나중 결정 D3 「단순 월 표는 HTML 표」 권장안).
// 지금 Plotly 표 쌍과 같은 꼴: 분류 칸 붙박음(서버가 준 px 폭) + 달 칸 100px 가로 스크롤, 머리 36px 띠 · 줄 27px, 맨 앞 분류가
// 바뀔 때마다 줄무늬, 묶음 경계는 바뀐 분류 칸부터 깊을수록 가는 선, 분기가 바뀌는 달 경계는 굵은 선, 위쪽 가로 막대(지금 손으로
// 만든 가로 스크롤 막대 자리). 칸 글은 서버 글 그대로다(결정 4). 가로 스크롤 자리는 화면 값 칸에 두어 탭을 다녀와도 남는다.
import { useLayoutEffect, useRef, useState, type CSSProperties, type UIEvent } from 'react'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'

export type MonthCell = { value: string | number | null; text: string }

export type MonthTableBlock = {
  columns: { name: string; label: string; kind: 'class' | 'month' }[]
  rows: MonthCell[][]
  classes: number
  widths: number[]
  groups: number[]
  bounds: [number, number][]
  format: { decimals: number; kind: 'number' | 'percent' }
  page: { size: number; index: number; total: number; options: string[] } | null
}

export const MONTH_COLUMN_PX = 100
// 본문이 좁아도 달 칸에 남기는 폭(지금 monthly_table_base.MONTH_FLOOR_PX). 그보다 좁으면 분류 칸도 붙박지 않고 함께
// 가로로 흐른다(지금 표는 분류 칸이 제 칸 안에서 스크롤한다 — 붙박은 분류 칸이 창을 다 덮어 달에 닿지 못하는 일을 막는다).
export const MONTH_FLOOR_PX = 80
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

export function MonthTable(props: { screen: string; name: string; table: MonthTableBlock }) {
  const { screen, name, table } = props
  const body = useRef<HTMLDivElement>(null)
  const top = useRef<HTMLDivElement>(null)
  const [overflow, setOverflow] = useState(false)
  const [stick, setStick] = useState(true)
  const classWidth = table.widths.reduce((sum, width) => sum + width, 0)
  const months = table.columns.slice(table.classes)
  const monthWidth = months.length * MONTH_COLUMN_PX
  const offsets = table.widths.map((_, index) => table.widths.slice(0, index).reduce((sum, width) => sum + width, 0))
  const bounds = new Map(table.bounds.map(([row, column]) => [row, column]))
  const quarters = months.map((column) => quarterKey(column.name))

  // 넘치는지 재고(창 폭이 바뀌면 다시) · 기억한 가로 자리로 되돌린다.
  useLayoutEffect(() => {
    const element = body.current
    if (!element) return
    const measure = () => {
      setOverflow(element.scrollWidth > element.clientWidth + 1)
      const classes = element.querySelectorAll('thead th.calc-mt-c')
      let width = 0
      classes.forEach((cell) => {
        width += (cell as HTMLElement).offsetWidth
      })
      setStick(element.clientWidth === 0 || element.clientWidth >= width + MONTH_FLOOR_PX)
    }
    measure()
    const held = readScreenValue(screen, `${name}.scrollLeft`, 0)
    if (held && element.scrollLeft !== held) element.scrollLeft = held
    if (top.current) top.current.scrollLeft = element.scrollLeft
    // 상자 폭(창 · 사이드바)과 표 폭(달 수 · 분류 칸 폭 — 새 덩이) 둘 다 재본다.
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure)
    observer?.observe(element)
    if (element.firstElementChild) observer?.observe(element.firstElementChild)
    return () => observer?.disconnect()
  }, [screen, name])

  const onBody = (event: UIEvent<HTMLDivElement>) => {
    const left = event.currentTarget.scrollLeft
    if (top.current && top.current.scrollLeft !== left) top.current.scrollLeft = left
    writeScreenValue(screen, `${name}.scrollLeft`, left)
  }
  const onTop = (event: UIEvent<HTMLDivElement>) => {
    const left = event.currentTarget.scrollLeft
    if (body.current && body.current.scrollLeft !== left) body.current.scrollLeft = left
  }

  return (
    <div className="calc-mt" data-testid={`month-table-${name}`} data-key={name} data-unstick={stick ? undefined : ''}>
      <div
        className="calc-mt-top"
        ref={top}
        onScroll={onTop}
        hidden={!overflow}
        style={{ marginLeft: stick ? classWidth : 0 }}
        aria-hidden="true"
      >
        <div style={{ width: stick ? monthWidth : classWidth + monthWidth, height: 1 }} />
      </div>
      <div className="calc-mt-scroll" ref={body} onScroll={onBody}>
        <table style={{ minWidth: classWidth + monthWidth }}>
          <colgroup>
            {table.widths.map((width, index) => (
              <col key={`c${index}`} style={{ width }} />
            ))}
            {months.map((column) => (
              <col key={column.name} style={{ width: MONTH_COLUMN_PX }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              {table.columns.map((column, index) =>
                index < table.classes ? (
                  <th
                    key={column.name}
                    scope="col"
                    className="calc-mt-c"
                    data-last={index === table.classes - 1 || undefined}
                    style={{ left: offsets[index] }}
                  >
                    {column.label}
                  </th>
                ) : (
                  <th
                    key={column.name}
                    scope="col"
                    className="calc-mt-m"
                    data-quarter={quarterEdge(quarters, index - table.classes) || undefined}
                  >
                    {column.label}
                  </th>
                ),
              )}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, rowIndex) => {
              const changed = bounds.get(rowIndex)
              const style =
                changed === undefined ? undefined : ({ '--calc-bw': `${boundaryWidth(changed)}px` } as CSSProperties)
              return (
                <tr key={rowIndex} data-odd={(table.groups[rowIndex] ?? 0) % 2 === 1 || undefined} style={style}>
                  {row.map((cell, index) =>
                    index < table.classes ? (
                      <td
                        key={index}
                        className="calc-mt-c"
                        data-last={index === table.classes - 1 || undefined}
                        data-bound={changed !== undefined && index >= changed ? '' : undefined}
                        style={{ left: offsets[index] }}
                        title={cell.text || undefined}
                      >
                        {cell.text}
                      </td>
                    ) : (
                      <td
                        key={index}
                        className="calc-mt-m"
                        data-quarter={quarterEdge(quarters, index - table.classes) || undefined}
                        data-bound={changed !== undefined ? '' : undefined}
                      >
                        {cell.text}
                      </td>
                    ),
                  )}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function quarterEdge(quarters: (string | null)[], index: number): boolean {
  if (index <= 0) return false
  const here = quarters[index]
  const before = quarters[index - 1]
  return here !== null && here !== undefined && before !== null && before !== undefined && here !== before
}

// 주차 표 — 지금 Plotly 표 쌍(분류 칸 붙박음 + 주차 칸 가로 스크롤)을 HTML 표 하나로(11-19 D3 방향 「단순 월 표는 HTML
// 표」). 글 · 칸 폭 · 묶음 줄무늬 · 묶음 경계는 서버가 지은 그대로 그린다(결정 4) — 분류 칸 폭은 지금 셈(px), 주차 칸은
// 100px, 머리 36px · 줄 27px, 묶음 경계선은 바뀐 분류 칸부터 굵기를 줄여 긋는다(지금 `_add_table_grid`).
// 가로 스크롤 자리는 화면 값 칸에 두어 탭을 다녀와도 남는다.
import { useLayoutEffect, useRef, type CSSProperties } from 'react'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import type { WeekTable as WeekTablePayload } from './api.ts'

const WEEK_PX = 100
const OUTER_PX = 1.8

function boundaryWidth(column: number): number {
  return Math.max(1, OUTER_PX - column * 0.16)
}

export function WeekTable(props: { screen: string; name: string; table: WeekTablePayload; label: string }) {
  const { table } = props
  const scroller = useRef<HTMLDivElement>(null)
  const key = `${props.name}.scrollLeft`

  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const held = readScreenValue(props.screen, key, 0)
    if (element.scrollLeft !== held) element.scrollLeft = held
  }, [props.screen, key])

  const lefts = table.widths.reduce<number[]>((acc, _width, index) => {
    acc.push(index === 0 ? 0 : (acc[index - 1] ?? 0) + (table.widths[index - 1] ?? 0))
    return acc
  }, [])
  const frozen = table.widths.reduce((sum, width) => sum + width, 0)
  const total = frozen + table.weeks.length * WEEK_PX
  const last = table.columns.length - 1

  return (
    <div
      className="stc-week"
      ref={scroller}
      data-testid="stc-week-table"
      onScroll={(event) => writeScreenValue(props.screen, key, event.currentTarget.scrollLeft)}
    >
      <table aria-label={props.label} style={{ width: total, minWidth: total }}>
        <colgroup>
          {table.widths.map((width, index) => (
            <col key={table.columns[index]?.name ?? index} style={{ width }} />
          ))}
          {table.weeks.map((week) => (
            <col key={week.name} style={{ width: WEEK_PX }} />
          ))}
        </colgroup>
        <thead>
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
            {table.weeks.map((week) => (
              <th key={week.name} scope="col">
                {week.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, rowIndex) => {
            const odd = row.group % 2 === 1
            const line = row.boundary
            return (
              <tr key={rowIndex} data-group={odd ? 'odd' : 'even'}>
                {row.cells.map((cell, index) => {
                  const style: CSSProperties = { left: lefts[index] }
                  if (line !== null && index >= line) {
                    style.borderTop = `${boundaryWidth(line)}px solid var(--capa-border-strong)`
                  }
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
                {row.values.map((value, index) => (
                  <td
                    key={table.weeks[index]?.name ?? index}
                    style={
                      line !== null
                        ? { borderTop: `${boundaryWidth(line)}px solid var(--capa-border-strong)` }
                        : undefined
                    }
                  >
                    {value}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

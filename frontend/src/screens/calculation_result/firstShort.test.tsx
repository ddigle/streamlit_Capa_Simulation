// Purpose: 시험 — 산출 결과 확보율 표 「미달 첫 달」 칸(개편 views-07 · shortfall-name (가)): 분류 칸 표 끝에 붙박여 달 칸 가로 스크롤에도 남고, 서버 글(「27.01」 · 빈칸)을 줄마다 그대로, 칸이 없는 표는 지금 꼴.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { labelColumnCss } from '../../ui/kit/periodWidths.ts'
import { MonthTable, type MonthTableBlock } from './MonthTable.tsx'

afterEach(cleanup)

// 합성 확보율 표 — DEMO-공정 B 는 27.01 에 처음 확보 기준 아래, DEMO-공정 A 는 그런 달 없음(빈칸).
const TABLE: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202612', label: '26.12', kind: 'month' },
    { name: '202701', label: '27.01', kind: 'month' },
  ],
  rows: [
    [
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
      { value: 1.2, text: '120.00%' },
      { value: 1.15, text: '115.00%' },
    ],
    [
      { value: 'DEMO-공정 B', text: 'DEMO-공정 B' },
      { value: 1.12, text: '112.00%' },
      { value: 0.98, text: '98.00%' },
    ],
  ],
  classes: 1,
  widths: [120],
  groups: [0, 1],
  bounds: [[1, 0]],
  format: { decimals: 2, kind: 'percent' },
  page: null,
  tail: {
    label: '미달 첫 달',
    kind: 'first_short',
    px: 84,
    cells: [
      { value: null, text: '' },
      { value: 202701, text: '27.01' },
    ],
  },
}

describe('「미달 첫 달」 칸', () => {
  it('분류 칸 표 끝에 붙박인 칸 — 이름 「미달 첫 달」, 줄마다 서버 글(없으면 빈칸)', () => {
    const view = render(<MonthTable screen="calculation_result" name="확보율_monthly_table" table={TABLE} />)
    const labelHeads = [...view.container.querySelectorAll('.calc-mt-ltable thead th')].map((cell) => cell.textContent)
    expect(labelHeads).toEqual(['공정', '미달 첫 달'])
    const tails = [...view.container.querySelectorAll('.calc-mt-ltable tbody td.calc-mt-tail')].map((cell) => cell.textContent)
    expect(tails).toEqual(['', '27.01'])
    // 달 칸 표(가로 스크롤 쪽)에는 서지 않는다 — 가로로 밀어도 분류 칸 쪽에 남음.
    expect(view.container.querySelector('.calc-mt-mtable .calc-mt-tail')).toBeNull()
    expect(view.container.querySelectorAll('.calc-mt-mtable thead th')).toHaveLength(2)
  })

  it('붙박인 칸이 분류 칸 표의 마지막 칸(굵은 경계) — 그 폭만큼 분류 칸 자리가 넓어진다', () => {
    const view = render(<MonthTable screen="calculation_result" name="확보율_monthly_table" table={TABLE} />)
    const heads = [...view.container.querySelectorAll('.calc-mt-ltable thead th')]
    expect(heads.map((cell) => cell.hasAttribute('data-last'))).toEqual([false, true])
    const root = view.container.querySelector('.calc-mt') as HTMLElement
    expect(root.style.getPropertyValue('--calc-mt-label')).toBe(labelColumnCss([120, 84]))
    expect(view.container.querySelectorAll('.calc-mt-ltable col')).toHaveLength(2)
  })

  it('칸이 없는 표(다른 탭)는 지금 꼴 그대로', () => {
    const { tail: _tail, ...plain } = TABLE
    const view = render(<MonthTable screen="calculation_result" name="소요_monthly_table" table={plain} />)
    expect(view.container.querySelector('.calc-mt-tail')).toBeNull()
    const heads = [...view.container.querySelectorAll('.calc-mt-ltable thead th')]
    expect(heads.map((cell) => cell.hasAttribute('data-last'))).toEqual([true])
    expect((view.container.querySelector('.calc-mt') as HTMLElement).style.getPropertyValue('--calc-mt-label')).toBe(labelColumnCss([120]))
  })
})

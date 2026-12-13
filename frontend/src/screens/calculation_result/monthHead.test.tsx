// Purpose: 시험 — 산출 결과 월 표(보는 화면 — 페이지째 굴림)의 두 칸 손잡이 · 머리 줄이 탭 줄 밑에 붙는 표지를 다는지(보드 답 D3-FIT 줄 3 · UI-DAT-13 가칭).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PAGEHEAD_TRAVEL } from '../../ui/pageHead.ts'
import { MonthTable, type MonthTableBlock } from './MonthTable.tsx'

afterEach(() => cleanup())

const TABLE: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202612', label: '26.12', kind: 'month' },
  ],
  rows: [[{ value: 'DEMO-공정 A', text: 'DEMO-공정 A' }, { value: 1.2, text: '120.00%' }]],
  classes: 1,
  widths: [120],
  groups: [0],
  bounds: [],
  format: { decimals: 2, kind: 'percent' },
  page: null,
} as unknown as MonthTableBlock

describe('산출 결과 월 표 머리 줄 붙임', () => {
  it('분류 칸 · 달 칸 모두 손잡이는 붙박이 줄, 표 상자는 굴림 거리를 적는 그릇(손잡이 높이만큼 안쪽), 머리 줄은 내려 붙는 줄이다', () => {
    const view = render(<MonthTable screen="calculation_result" name="demo_monthly_table" table={TABLE} />)
    const boxes = ['demo_monthly_table_label_scroll', 'demo_monthly_table_month_scroll'].map((key) => view.container.querySelector(`[data-key=${key}]`) as HTMLElement)
    for (const box of boxes) {
      expect(box.classList.contains('capa-pagehead-box')).toBe(true)
      expect(box.style.getPropertyValue('--capa-pagehead-inset')).toBe('10px')
      expect(box.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
      expect(box.querySelector('thead')?.classList.contains('capa-pagehead-row')).toBe(true)
      expect(box.previousElementSibling?.classList.contains('capa-pagehead-bar')).toBe(true)
    }
  })
})

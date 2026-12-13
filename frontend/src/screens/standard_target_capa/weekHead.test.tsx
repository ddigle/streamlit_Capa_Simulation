// Purpose: 표준 목표 주차 표(보는 화면 — 페이지째 굴림)의 손잡이 줄 · 주차 머리 줄이 위에 붙는 표지를 다는지 본다(보드 답 D3-FIT 줄 1 · D3-BULK 줄 3 · UI-DAT-13 가칭).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PAGEHEAD_TRAVEL } from '../../ui/pageHead.ts'
import { WeekTable } from './WeekTable.tsx'
import type { WeekTable as WeekTablePayload } from './api.ts'

afterEach(() => cleanup())

const TABLE = {
  columns: [
    { name: 'process', label: '공정' },
    { name: 'product', label: '제품' },
  ],
  widths: [120, 110],
  weeks: [
    { name: '2026-W45', label: '26-W45' },
    { name: '2026-W46', label: '26-W46' },
  ],
  rows: [
    { cells: ['DEMO 공정 A', 'DEMO-H8A'], values: ['360', '371'], group: 0, boundary: null },
    { cells: ['', 'DEMO-H8B'], values: ['362', '370'], group: 0, boundary: null },
  ],
} as unknown as WeekTablePayload

describe('주차 표 머리 줄 붙임', () => {
  it('손잡이 줄은 붙박이 줄, 표 상자는 굴림 거리를 적는 그릇(손잡이 높이만큼 안쪽), 주차 머리 줄은 내려 붙는 줄이다', () => {
    const view = render(<WeekTable screen="standard_target_capa" name="daily" table={TABLE} label="주차별 일 표준 가능량" />)
    const bar = view.container.querySelector('.stc-week-scrollbar-row') as HTMLElement
    expect(bar.classList.contains('capa-pagehead-bar')).toBe(true)
    const box = view.getByTestId('stc-week-table')
    expect(box.classList.contains('capa-pagehead-box')).toBe(true)
    expect(box.style.getPropertyValue('--capa-pagehead-inset')).toBe('10px')
    expect(box.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
    expect(box.querySelector('thead')?.classList.contains('capa-pagehead-row')).toBe(true)
  })
})

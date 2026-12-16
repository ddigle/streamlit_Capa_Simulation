// Purpose: 시험 — 공용 달 · 주차 표(규격 K3 month)의 규격 겉: 이름 칸은 왼쪽에 붙고 달 칸은 100px, 묶음 줄무늬 · 경계 선 · 분기 앞 굵은 선 · 새 열 뼈대, 가로 자리는 화면 값 칸에 남고 손잡이와 머리 줄은 탭 줄 밑에 붙는다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { screenValues } from '../../state/screenValues.ts'
import { PeriodTable, type PeriodTableProps } from './PeriodTable.tsx'

afterEach(() => {
  cleanup()
  screenValues.setState({ values: {} })
})

const PROPS: PeriodTableProps = {
  screen: 'demo',
  name: 'months',
  label: 'DEMO 달 표',
  labels: [
    { name: '공정', label: '공정', width: 120 },
    { name: '제품', label: '제품', width: 80 },
  ],
  periods: [
    { name: '202612', label: '26.12' },
    { name: '202701', label: '27.01', strong: true },
  ],
  rows: [
    { names: [{ text: 'DEMO-P01', title: 'DEMO-P01' }, { text: 'DEMO-A' }], values: ['101.2', ''], group: 0, bound: null },
    { names: [{ text: 'DEMO-P01' }, { text: 'DEMO-B' }], values: ['98', '97'], group: 0, bound: 1 },
    { names: [{ text: 'DEMO-P02' }, { text: 'DEMO-A' }], values: ['120', '121'], group: 1, bound: 0 },
  ],
}

describe('공용 달 · 주차 표 — 규격 겉', () => {
  it('표 하나에 이름 칸이 앞 칸 폭만큼 들여 붙고, 글은 준 글 그대로다', () => {
    const view = render(<PeriodTable {...PROPS} />)
    const table = view.getByRole('table', { name: 'DEMO 달 표' }) as HTMLTableElement
    expect([...table.rows].map((row) => [...row.cells].map((cell) => cell.textContent))).toEqual([
      ['공정', '제품', '26.12', '27.01'],
      ['DEMO-P01', 'DEMO-A', '101.2', ''],
      ['DEMO-P01', 'DEMO-B', '98', '97'],
      ['DEMO-P02', 'DEMO-A', '120', '121'],
    ])
    expect([...table.querySelectorAll('col')].map((col) => col.style.width)).toEqual(['120px', '80px', '100px', '100px'])
    expect([table.style.width, table.style.minWidth]).toEqual(['400px', '400px'])
    expect([...table.querySelectorAll<HTMLElement>('.kit-period-name')].map((cell) => cell.style.left)).toEqual(['0px', '120px', '0px', '120px', '0px', '120px', '0px', '120px'])
    expect(view.getAllByRole('rowheader').map((cell) => cell.title)).toEqual(['DEMO-P01', '', '', '', '', ''])
  })

  it('묶음마다 줄무늬, 갈린 칸부터 경계 선(깊을수록 가늘게), 분기가 바뀌는 달 앞 굵은 선', () => {
    const view = render(<PeriodTable {...PROPS} />)
    const rows = [...view.container.querySelectorAll<HTMLTableRowElement>('tbody tr')]
    expect(rows.map((row) => [row.dataset.odd, row.style.getPropertyValue('--c-period-line')])).toEqual([
      [undefined, ''],
      [undefined, '1.64px'],
      ['true', '1.8px'],
    ])
    expect(rows.map((row) => [...row.cells].map((cell) => cell.hasAttribute('data-bound')))).toEqual([
      [false, false, false, false],
      [false, true, true, true],
      [true, true, true, true],
    ])
    expect([...view.container.querySelectorAll('[data-quarter]')].map((cell) => cell.textContent)).toEqual(['27.01', '', '97', '121'])
  })

  it('새로 생길 열은 앞 · 뒤에 회색 뼈대로 서고 머리 이름만 읽는다', () => {
    const view = render(<PeriodTable {...PROPS} skeleton={{ before: ['202611'], after: ['202702'], label: (name) => `${name.slice(2, 4)}.${name.slice(4)}` }} />)
    expect(view.getAllByRole('columnheader').map((cell) => cell.getAttribute('aria-label') ?? cell.textContent)).toEqual(['공정', '제품', '26.11', '26.12', '27.01', '27.02'])
    expect(view.container.querySelectorAll('tbody [data-skeleton]')).toHaveLength(6)
    expect((view.getByRole('table') as HTMLTableElement).style.width).toBe('600px')
  })

  it('가로 자리는 탭을 다녀와도 남고, 손잡이와 머리 줄은 탭 줄 밑에 붙는 자리다', () => {
    const view = render(<PeriodTable {...PROPS} />)
    const box = view.container.querySelector('.kit-period-box') as HTMLElement
    box.scrollLeft = 70
    fireEvent.scroll(box)
    view.unmount()
    const again = render(<PeriodTable {...PROPS} />)
    const held = again.container.querySelector('.kit-period-box') as HTMLElement
    expect(held.scrollLeft).toBe(70)
    expect(held.classList.contains('capa-pagehead-box')).toBe(true)
    expect(again.container.querySelector('.capa-hscroll')?.classList.contains('capa-pagehead-bar')).toBe(true)
    expect(again.container.querySelector('thead')?.className).toBe('capa-pagehead-row')
    expect((again.container.querySelector('.capa-hscroll') as HTMLElement).style.paddingLeft).toBe('200px')
  })
})

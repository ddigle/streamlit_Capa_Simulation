// Purpose: 시험 — 산출 결과 「미달 첫 달」 칸 글 링크(개편 views-08): 갈 곳이 있는 칸 글은 링크 단추(Tab 이 닿음)이고 누르면 공정 Capa 상세를 그 공정 · 그 달 · from=calc 로 열며, 빈칸은 링크가 아니고 메뉴가 서지 않는다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { MonthTable, type MonthTableBlock } from './MonthTable.tsx'

let pops = 0
const onPop = () => {
  pops += 1
}

beforeEach(() => {
  pops = 0
  window.history.replaceState(null, '', '/calculation_result')
  window.addEventListener('popstate', onPop)
})

afterEach(() => {
  window.removeEventListener('popstate', onPop)
  cleanup()
})

// 합성 확보율 표 — DEMO-공정 B 는 27.01 이 첫 미달(링크), DEMO-공정 A 는 빈칸.
const TABLE: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202701', label: '27.01', kind: 'month' },
  ],
  rows: [
    [
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
      { value: 1.15, text: '115.00%' },
    ],
    [
      { value: 'DEMO-공정 B', text: '표시 B' },
      { value: 0.98, text: '98.00%' },
    ],
  ],
  classes: 1,
  widths: [120],
  groups: [0, 1],
  bounds: [],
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
    links: [null, { process: 'DEMO-공정 B', month: 202701 }],
  },
}

describe('「미달 첫 달」 칸 글 링크', () => {
  it('갈 곳이 있는 칸 글은 링크 단추 — 누르면 그 공정 · 그 달 상세 주소(from=calc)로 곧바로', () => {
    const view = render(<MonthTable screen="calculation_result" name="확보율_monthly_table" table={TABLE} />)
    const links = [...view.container.querySelectorAll<HTMLButtonElement>('button[data-key=calc_first_short_link]')]
    expect(links.map((link) => link.textContent)).toEqual(['27.01'])
    const link = links[0] as HTMLButtonElement
    expect(link.type).toBe('button')
    expect(link.tabIndex).toBe(0)
    expect(link.getAttribute('aria-label')).toBe('표시 B 27.01 공정 Capa 상세 열기')
    fireEvent.click(link)
    const url = new URL(window.location.href)
    expect(url.pathname).toBe('/process_capa_detail')
    expect(Object.fromEntries(url.searchParams)).toEqual({ process: 'DEMO-공정 B', month: '202701', from: 'calc' })
    expect(pops).toBe(1)
    // 갈 곳 하나 — 메뉴 없음.
    expect(document.querySelector('[role=menu]')).toBeNull()
  })

  it('빈칸 · 갈 곳 없는 칸은 링크가 아니다', () => {
    const view = render(<MonthTable screen="calculation_result" name="확보율_monthly_table" table={TABLE} />)
    const first = view.container.querySelectorAll('td.calc-mt-tail')[0] as HTMLElement
    expect(first.querySelector('button')).toBeNull()
    const { links: _links, ...unlinked } = TABLE.tail as NonNullable<MonthTableBlock['tail']>
    const noLinks: MonthTableBlock = { ...TABLE, tail: unlinked }
    cleanup()
    const plain = render(<MonthTable screen="calculation_result" name="확보율_monthly_table" table={noLinks} />)
    expect(plain.container.querySelector('button[data-key=calc_first_short_link]')).toBeNull()
    expect(plain.container.querySelectorAll('td.calc-mt-tail')[1]?.textContent).toBe('27.01')
  })
})

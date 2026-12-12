// Purpose: 시험 — 읽기 표가 4px 이하로만 넘치면 헛 막대 대신 맞춘다: 칸 기준 폭 합이 칸 안 폭보다 4px 이하로 넓으면 표를 칸 안 폭에, 높이 상한 표가 상한보다 4px 이하로 길면 상한을 늘리고, 더 넘치면 그대로 민다 · 굴린다(D3 — UI-PRF-03).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

// 75px(small) 칸 넷 — 기준 폭 합 300px(저장 이력 오른쪽 칸 첫 표 꼴).
const TABLE: TableBlock = {
  columns: ['가', '나', '다', '라'].map((name) => ({ name, label: name, kind: 'text' as const, align: 'left' as const, width: 'small' as const })),
  rows: [['1', '2', '3', '4'].map((text) => ({ value: text, text }))],
  height: 'content',
}

function tableMinWidth(inner: number, screen: string): string {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('capa-table-scroll') ? inner : 0
  })
  const view = render(<DataTable screen={screen} name="t" table={TABLE} csv={null} />)
  return view.container.querySelector<HTMLTableElement>('table')?.style.minWidth ?? ''
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('읽기 표 — 헛 가로 막대', () => {
  it('칸 안 폭 298px(테두리 몫 2px 모자람)이면 표를 298px 에 맞춘다', () => {
    expect(tableMinWidth(298, 'squeeze_a')).toBe('298px')
  })

  it('4px 모자람까지는 맞추고, 5px 넘게 모자라면 기준 폭 그대로 가로로 민다', () => {
    expect(tableMinWidth(296, 'squeeze_b')).toBe('296px')
    cleanup()
    vi.restoreAllMocks()
    expect(tableMinWidth(295, 'squeeze_c')).toBe('300px')
  })

  it('칸 안 폭이 넉넉하거나 아직 재지 않았으면(0) 기준 폭 그대로다', () => {
    expect(tableMinWidth(600, 'squeeze_d')).toBe('300px')
    cleanup()
    vi.restoreAllMocks()
    expect(tableMinWidth(0, 'squeeze_e')).toBe('300px')
  })
})

describe('읽기 표 — 헛 세로 막대(높이 상한 표)', () => {
  function capped(over: number, screen: string): string {
    const rows = Array.from({ length: 17 }, (_, index) => ['1', '2', '3', '4'].map((text) => ({ value: `${text}${index}`, text: `${text}${index}` })))
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-table-scroll') ? 558 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
      if (!this.classList.contains('capa-table-scroll')) return 0
      // 상한을 늘린 만큼 안 높이가 자란다(줄 높이 그대로).
      const cap = Number.parseFloat(this.style.maxHeight || '560')
      return 558 + over - (cap - 560)
    })
    const view = render(<DataTable screen={screen} name="t" table={{ ...TABLE, rows, height: 560 }} csv={null} />)
    return view.container.querySelector<HTMLElement>('.capa-table-scroll')?.style.maxHeight ?? ''
  }

  it('상한 560 에 1px 만 넘치는 표(머리 32 + 17줄 × 31 = 559 > 안 높이 558)는 상한을 561 로 늘린다', () => {
    expect(capped(1, 'grow_a')).toBe('561px')
  })

  it('5px 넘게 넘치면 상한 그대로 안에서 굴린다', () => {
    expect(capped(5, 'grow_b')).toBe('560px')
  })
})

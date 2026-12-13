// Purpose: 시험 — 읽기 표가 4px 이하로만 넘치면 헛 막대 대신 맞춘다: 칸 기준 폭 합이 칸 안 폭보다 4px 이하로 넓으면 표를 칸 안 폭에 맞추고, 더 넘치면 그대로 민다(D3 — UI-PRF-03).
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

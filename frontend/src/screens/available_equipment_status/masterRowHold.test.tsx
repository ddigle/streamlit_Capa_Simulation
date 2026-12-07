// Purpose: 시험 — 설비 마스터 정렬 붙듦(grid-25 master-row-hold (가)): 반입일정 ▲ 뒤 칸을 고쳐도 줄 차례 · ▲ 그대로, 머리를 다시 누르거나 불러오기 · 저장 · 다시 열기(orderGen) 때 새 차례, 정렬 중 들어온 새 줄은 그 정렬 자리, 처음 차례는 지금과 같음.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterGrid } from './MasterGrid.tsx'
import type { GridPayload, MasterRow } from './masterTypes.ts'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '반입일정', kind: 'date', scope: 'scenario', width: 'date', help: '시나리오' },
  ],
  colSets: [['basic', '일정', '일정', [1]]],
  lockSets: {},
  lockReasons: {},
  rows: [],
  counts: { loaded: 5, total: 5, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}

// 반입일정 오름차순이면 DEMO-BIN-016 · DEMO-AVI-016 · DEMO-SNG-006 · DEMO-PLC-008 · DEMO-AVI-010 (카드 예 — 샘플 관측 값 꼴).
function rows(avi016 = '2025-02-05'): MasterRow[] {
  return [
    { id: 's:DEMO-AVI-010', values: ['DEMO-AVI-010', '2025-02-14'] },
    { id: 's:DEMO-AVI-016', values: ['DEMO-AVI-016', avi016] },
    { id: 's:DEMO-BIN-016', values: ['DEMO-BIN-016', '2025-02-03'] },
    { id: 's:DEMO-PLC-008', values: ['DEMO-PLC-008', '2025-02-12'] },
    { id: 's:DEMO-SNG-006', values: ['DEMO-SNG-006', '2025-02-09'] },
  ]
}

function names(): string[] {
  // 새 줄 표지 알약(「새 호기」)은 이름 칸 글에서 뺀다.
  return screen.getAllByRole('button', { name: /상세 열기/ }).map((button) => (button.textContent ?? '').replace('새 호기', ''))
}

function props(list: MasterRow[], orderGen = 0) {
  return {
    grid: GRID,
    rows: list,
    onOps: vi.fn<(value: unknown) => void>(),
    readOnly: false,
    openId: null,
    onOpen: vi.fn<(value: unknown) => void>(),
    onUnload: vi.fn<(value: unknown) => void>(),
    onRefuse: vi.fn<(value: unknown) => void>(),
    orderGen,
  }
}

const head = () => screen.getByRole('button', { name: /반입일정/ })

describe('설비 마스터 정렬 붙듦(grid-25)', () => {
  it('반입일정 ▲ 뒤 DEMO-AVI-016 반입일정을 2025-02-05 → 2025-02-22 로 고쳐도 2번째 · ▲ 그대로, 머리를 다시 누르면 새 차례', () => {
    const view = render(<MasterGrid {...props(rows())} />)
    fireEvent.click(head())
    expect(names()).toEqual(['DEMO-BIN-016', 'DEMO-AVI-016', 'DEMO-SNG-006', 'DEMO-PLC-008', 'DEMO-AVI-010'])
    expect(head().textContent).toContain('▲')
    // 칸 고침 답(바뀐 줄만 덮음 — 같은 orderGen).
    view.rerender(<MasterGrid {...props(rows('2025-02-22'))} />)
    expect(names()[1]).toBe('DEMO-AVI-016')
    expect(head().textContent).toContain('▲')
    // 머리를 다시 누르면(▼) 새로 셈한 차례 — 늦춘 DEMO-AVI-016 이 맨 위.
    fireEvent.click(head())
    expect(names()).toEqual(['DEMO-AVI-016', 'DEMO-AVI-010', 'DEMO-PLC-008', 'DEMO-SNG-006', 'DEMO-BIN-016'])
    // ▼ → 처음 차례(설비명 자연 차례) → ▲ 로 다시 걸면 끝 자리(새 차례).
    fireEvent.click(head())
    fireEvent.click(head())
    expect(names()).toEqual(['DEMO-BIN-016', 'DEMO-SNG-006', 'DEMO-PLC-008', 'DEMO-AVI-010', 'DEMO-AVI-016'])
  })

  it('불러오기 · 저장 · 다시 열기(orderGen 오름) 뒤에는 새 차례로 선다', () => {
    const view = render(<MasterGrid {...props(rows(), 0)} />)
    fireEvent.click(head())
    view.rerender(<MasterGrid {...props(rows('2025-02-22'), 0)} />)
    expect(names()[1]).toBe('DEMO-AVI-016')
    view.rerender(<MasterGrid {...props(rows('2025-02-22'), 1)} />)
    expect(names()).toEqual(['DEMO-BIN-016', 'DEMO-SNG-006', 'DEMO-PLC-008', 'DEMO-AVI-010', 'DEMO-AVI-016'])
    expect(head().textContent).toContain('▲')
  })

  it('정렬을 건 동안 들어온 새 줄(「호기 추가」 · 이름 바꿔 id 가 바뀐 줄)은 그 정렬 자리 · 붙든 줄끼리는 그대로', () => {
    const view = render(<MasterGrid {...props(rows())} />)
    fireEvent.click(head())
    // DEMO-AVI-016 을 늦추고(붙듦) 새 호기 DEMO-NEW-001(2025-02-10)이 들어옴.
    const next: MasterRow[] = [...rows('2025-02-22'), { id: 'n:1', values: ['DEMO-NEW-001', '2025-02-10'], tag: 'new' } as MasterRow]
    view.rerender(<MasterGrid {...props(next)} />)
    expect(names()).toEqual(['DEMO-BIN-016', 'DEMO-AVI-016', 'DEMO-SNG-006', 'DEMO-NEW-001', 'DEMO-PLC-008', 'DEMO-AVI-010'])
  })

  it('정렬하지 않은 처음 차례는 지금과 같다 — 설비명 자연 차례(새 줄도 이름 자리)', () => {
    const view = render(<MasterGrid {...props(rows())} />)
    expect(names()).toEqual(['DEMO-AVI-010', 'DEMO-AVI-016', 'DEMO-BIN-016', 'DEMO-PLC-008', 'DEMO-SNG-006'])
    const next: MasterRow[] = [...rows('2025-02-22'), { id: 'n:1', values: ['DEMO-AVI-099', ''], tag: 'new' } as MasterRow]
    view.rerender(<MasterGrid {...props(next)} />)
    expect(names()).toEqual(['DEMO-AVI-010', 'DEMO-AVI-016', 'DEMO-AVI-099', 'DEMO-BIN-016', 'DEMO-PLC-008', 'DEMO-SNG-006'])
  })
})

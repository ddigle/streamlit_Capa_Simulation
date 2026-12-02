// 설비 마스터 ① 부품 — 칸막이 폭 한계 · 39칸 표의 칸 묶음 기억 · 머리 정렬 · 고른 줄 띠의 값 넣기 op · Ctrl+Z · 설비명 누름.
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterGrid } from './MasterGrid.tsx'
import { clampSide } from './MasterSide.tsx'
import type { GridPayload, MasterRow } from './masterTypes.ts'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('clampSide', () => {
  it('오른쪽 칸 폭은 360px · 40% 와 760px · 60% 사이다(지금 SIDE_MIN · SIDE_MAX)', () => {
    expect(clampSide(100, 1500)).toBe(360)
    expect(clampSide(2000, 1500)).toBe(760)
    expect(clampSide(500, 1500)).toBe(500)
    // 좁은 틀은 비율 한계가 먼저다.
    expect(clampSide(100, 600)).toBe(240)
  })
})

const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '공정소분류', kind: 'text', scope: 'common', width: 'text', help: '공통' },
    { name: '시나리오 메모', kind: 'memo', scope: 'scenario', width: 'long', help: '시나리오' },
  ],
  colSets: [
    ['basic', '기본', '공정', [1]],
    ['all', '전체 39칸', '모든 칸', [1, 2]],
  ],
  lockSets: {},
  lockReasons: {},
  rows: [],
  counts: { loaded: 3, total: 3, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}

const ROWS: MasterRow[] = [
  { id: 's:EQ-10', values: ['EQ-10', 'B', ''] },
  { id: 's:EQ-2', values: ['EQ-2', 'A', ''] },
  { id: 's:EQ-1', values: ['EQ-1', 'C', ''] },
]

function names(): string[] {
  return screen.getAllByRole('button', { name: /상세 열기/ }).map((button) => button.textContent ?? '')
}

describe('MasterGrid', () => {
  it('처음 차례는 설비명 자연 차례이고 머리를 누르면 그 칸 오름 → 내림 → 처음 차례다', () => {
    render(<MasterGrid grid={GRID} rows={ROWS} onOps={vi.fn<(value: unknown) => void>()} readOnly={false} openId={null} onOpen={vi.fn<(value: unknown) => void>()} onUnload={vi.fn<(value: unknown) => void>()} onRefuse={vi.fn<(value: unknown) => void>()} />)
    expect(names()).toEqual(['EQ-1', 'EQ-2', 'EQ-10'])
    const head = screen.getByRole('button', { name: /공정소분류/ })
    fireEvent.click(head)
    expect(names()).toEqual(['EQ-2', 'EQ-10', 'EQ-1'])
    fireEvent.click(head)
    expect(names()).toEqual(['EQ-1', 'EQ-10', 'EQ-2'])
    fireEvent.click(head)
    expect(names()).toEqual(['EQ-1', 'EQ-2', 'EQ-10'])
  })

  it('칸 묶음은 브라우저 저장소에 기억되고 다시 그려도 그 묶음이다', () => {
    const props = { grid: GRID, rows: ROWS, onOps: vi.fn<(value: unknown) => void>(), readOnly: false, openId: null, onOpen: vi.fn<(value: unknown) => void>(), onUnload: vi.fn<(value: unknown) => void>(), onRefuse: vi.fn<(value: unknown) => void>() }
    const { unmount } = render(<MasterGrid {...props} />)
    expect(screen.queryByRole('button', { name: /시나리오 메모/ })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '전체 39칸' }))
    expect(window.localStorage.getItem('capa.equipmentGrid.colSet')).toBe('all')
    unmount()
    render(<MasterGrid {...props} />)
    expect(screen.getByRole('button', { name: /시나리오 메모/ })).toBeTruthy()
  })

  it('고른 줄 띠의 값 넣기는 잠기지 않은 고른 줄에 set op 하나를 보낸다', () => {
    const onOps = vi.fn<(value: unknown) => void>()
    render(<MasterGrid grid={GRID} rows={ROWS} onOps={onOps} readOnly={false} openId={null} onOpen={vi.fn<(value: unknown) => void>()} onUnload={vi.fn<(value: unknown) => void>()} onRefuse={vi.fn<(value: unknown) => void>()} />)
    fireEvent.click(screen.getByRole('checkbox', { name: 'EQ-1 고르기' }))
    fireEvent.click(screen.getByRole('checkbox', { name: 'EQ-2 고르기' }))
    const band = screen.getByTestId('equipment_grid_selection')
    expect(band.textContent).toContain('선택 2대')
    fireEvent.click(within(band).getByRole('button', { name: /값 넣기/ }))
    const panel = within(band).getByRole('region', { name: '고른 호기의 칸에 값 넣기' })
    fireEvent.change(within(panel).getByRole('combobox', { name: '값을 넣을 칸' }), { target: { value: '시나리오 메모' } })
    fireEvent.change(within(panel).getByRole('textbox', { name: '넣을 값' }), { target: { value: 'DEMO' } })
    fireEvent.click(within(panel).getByRole('button', { name: '넣기 (2칸)' }))
    expect(onOps).toHaveBeenCalledWith([{ op: 'set', ids: ['s:EQ-1', 's:EQ-2'], col: '시나리오 메모', text: 'DEMO' }])
  })

  it('Ctrl+Z 는 되돌릴 단계가 있을 때만 undo op 를 보낸다(빈 되돌리기 · 등급 거절 줄을 남기지 않게 — D4)', () => {
    const onOps = vi.fn<(value: unknown) => void>()
    const props = { grid: GRID, rows: ROWS, onOps, readOnly: false, openId: null, onOpen: vi.fn<(value: unknown) => void>(), onUnload: vi.fn<(value: unknown) => void>(), onRefuse: vi.fn<(value: unknown) => void>() }
    const { unmount } = render(<MasterGrid {...props} canUndo={false} />)
    fireEvent.keyDown(screen.getByRole('grid', { name: '설비 마스터' }), { key: 'z', ctrlKey: true })
    expect(onOps).not.toHaveBeenCalled()
    unmount()
    render(<MasterGrid {...props} canUndo />)
    fireEvent.keyDown(screen.getByRole('grid', { name: '설비 마스터' }), { key: 'z', ctrlKey: true })
    expect(onOps).toHaveBeenCalledWith([{ op: 'undo' }])
  })

  it('설비명을 누르면 그 줄 id 로 상세를 연다', () => {
    const onOpen = vi.fn<(value: unknown) => void>()
    render(<MasterGrid grid={GRID} rows={ROWS} onOps={vi.fn<(value: unknown) => void>()} readOnly={false} openId={null} onOpen={onOpen} onUnload={vi.fn<(value: unknown) => void>()} onRefuse={vi.fn<(value: unknown) => void>()} />)
    fireEvent.click(screen.getByRole('button', { name: 'EQ-2 상세 열기' }))
    expect(onOpen).toHaveBeenCalledWith('s:EQ-2')
  })
})

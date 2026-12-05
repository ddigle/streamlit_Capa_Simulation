// Purpose: 설비 마스터 ① 부품 — 칸막이 폭 한계 · 39칸 표의 칸 묶음 기억 · 머리 정렬 · 고른 줄 띠의 값 넣기 op · Ctrl+Z · 설비명 누름 · 저장 구획 단추 풍선.
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { MasterChanges } from './MasterChanges.tsx'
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
    { name: '시나리오 메모', kind: 'memo', scope: 'scenario', width: 'memo', help: '시나리오' },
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

  it('Ctrl+Z 는 오른쪽 「한 단계 되돌리기」 와 같은 창구(onUndo — …/undo)를 타고 op 창구 undo 를 보내지 않는다', () => {
    const onOps = vi.fn<(value: unknown) => void>()
    const onUndo = vi.fn<() => void>()
    const props = { grid: GRID, rows: ROWS, onOps, readOnly: false, openId: null, onOpen: vi.fn<(value: unknown) => void>(), onUnload: vi.fn<(value: unknown) => void>(), onRefuse: vi.fn<(value: unknown) => void>() }
    render(<MasterGrid {...props} onUndo={onUndo} />)
    fireEvent.keyDown(screen.getByRole('grid', { name: '설비 마스터' }), { key: 'z', ctrlKey: true })
    expect(onUndo).toHaveBeenCalledTimes(1)
    expect(onOps).not.toHaveBeenCalled()
  })

  it('칸 폭은 colgroup 의 고정 폭(고르기 40 · 설비명 150 · 칸 꼴 폭 · 빼기 36)이고 표 폭은 그 합이다(지금 .emg-w-*)', () => {
    window.localStorage.setItem('capa.equipmentGrid.colSet', 'all')
    const { container } = render(<MasterGrid grid={GRID} rows={ROWS} onOps={vi.fn<(value: unknown) => void>()} readOnly={false} openId={null} onOpen={vi.fn<(value: unknown) => void>()} onUnload={vi.fn<(value: unknown) => void>()} onRefuse={vi.fn<(value: unknown) => void>()} />)
    const cols = [...container.querySelectorAll<HTMLTableColElement>('.eqm-grid-table colgroup col')].map((col) => col.style.width)
    expect(cols).toEqual(['40px', '150px', '118px', '180px', '36px'])
    expect(container.querySelector<HTMLTableElement>('.eqm-grid-table')?.style.width).toBe(`${40 + 150 + 118 + 180 + 36}px`)
    window.localStorage.removeItem('capa.equipmentGrid.colSet')
  })

  it('설비명을 누르면 그 줄 id 로 상세를 연다', () => {
    const onOpen = vi.fn<(value: unknown) => void>()
    render(<MasterGrid grid={GRID} rows={ROWS} onOps={vi.fn<(value: unknown) => void>()} readOnly={false} openId={null} onOpen={onOpen} onUnload={vi.fn<(value: unknown) => void>()} onRefuse={vi.fn<(value: unknown) => void>()} />)
    fireEvent.click(screen.getByRole('button', { name: 'EQ-2 상세 열기' }))
    expect(onOpen).toHaveBeenCalledWith('s:EQ-2')
  })

  it('「호기 추가」 뒤 넣은 줄을 보이는 맨 위로 굴리고(그 차례 × 줄 높이) 같은 차례 번호로는 다시 굴리지 않는다', () => {
    const many: MasterRow[] = Array.from({ length: 60 }, (_item, k) => ({ id: `s:EQ-${k + 1}`, values: [`EQ-${k + 1}`, 'A', ''] }))
    const rows = [...many, { id: 'n:EQ-45A', values: ['EQ-45A', 'A', ''], tag: 'new' } as MasterRow]
    const props = { grid: GRID, rows, onOps: vi.fn<(value: unknown) => void>(), readOnly: false, openId: 'n:EQ-45A', onOpen: vi.fn<(value: unknown) => void>(), onUnload: vi.fn<(value: unknown) => void>(), onRefuse: vi.fn<(value: unknown) => void>() }
    const { rerender, container } = render(<MasterGrid {...props} reveal={null} />)
    const scroller = container.querySelector<HTMLDivElement>('.eq-grid-scroll')
    expect(scroller?.scrollTop).toBe(0)
    rerender(<MasterGrid {...props} reveal={{ id: 'n:EQ-45A', seq: 1 }} />)
    // 설비명 자연 차례 — EQ-45 다음(46번째 줄, 차례 45).
    expect(scroller?.scrollTop).toBe(45 * 34)
    expect(screen.getByRole('button', { name: 'EQ-45A 상세 열기' })).toBeTruthy()
    if (scroller) scroller.scrollTop = 0
    rerender(<MasterGrid {...props} rows={[...rows]} reveal={{ id: 'n:EQ-45A', seq: 1 }} />)
    expect(scroller?.scrollTop).toBe(0)
  })
})

describe('MasterChanges 저장 구획 단추 풍선', () => {
  it('「한 단계 되돌리기」 · 「리비전 저장」 풍선은 브라우저 title 이 아니라 공용 풍선(마크다운)이다 — 지금 st.button(help=) 의 Streamlit 풍선', () => {
    vi.useFakeTimers()
    try {
      render(
        <MasterChanges
          changes={null}
          onOps={vi.fn<(ops: Record<string, unknown>[]) => unknown>()}
          onOpen={vi.fn<(id: string) => void>()}
          canSave
          note=""
          setNote={vi.fn<(value: string) => void>()}
          savedBy=""
          setSavedBy={vi.fn<(value: string) => void>()}
          busy={false}
          saveHelp="공통 칸은 모든 설비 시나리오에, 시나리오 칸은 **DEMO 시나리오** 에 새 리비전으로 저장됩니다."
          onUndo={vi.fn<() => void>()}
          onDiscard={vi.fn<() => void>()}
          onSave={vi.fn<() => void>()}
          result={null}
        />,
      )
      const visible = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)
      for (const [testId, text] of [
        ['equipment_master_undo_v1', '표 · 상세의 마지막 고침부터 한 단계씩 되돌립니다.'],
        ['equipment_master_save', '공통 칸은 모든 설비 시나리오에, 시나리오 칸은 DEMO 시나리오 에 새 리비전으로 저장됩니다.'],
      ] as const) {
        const button = screen.getByTestId(testId)
        const wrap = button.closest('.eqm-tipwrap') as HTMLElement
        expect(wrap.getAttribute('title')).toBeNull()
        expect(button.getAttribute('title')).toBeNull()
        fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
        act(() => {
          vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
        })
        expect(visible().map((node) => node.textContent?.slice(0, text.length))).toEqual([text])
        fireEvent.pointerLeave(wrap, { pointerType: 'mouse' })
        act(() => {
          vi.advanceTimersByTime(1000)
        })
      }
      // 마크다운 — 굵게는 <strong> 으로(지금 Streamlit 풍선이 help= 글을 마크다운으로 그림).
      fireEvent.pointerEnter(screen.getByTestId('equipment_master_save').closest('.eqm-tipwrap') as HTMLElement, { pointerType: 'mouse' })
      act(() => {
        vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
      })
      expect(visible()[0]?.querySelector('strong')?.textContent).toBe('DEMO 시나리오')
    } finally {
      vi.useRealTimers()
    }
  })
})

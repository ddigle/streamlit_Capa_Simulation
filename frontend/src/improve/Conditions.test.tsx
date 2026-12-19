// Purpose: 시험 — 개선 화면 사이드바 「분류」 · 「상태」 · 여럿 고르는 「층」 칸의 값 글, 고르기 판의 초안 → 「적용」 과 곧 적용(분류 칩 색 점), 잠긴 칸의 까닭 풍선을 본다.
import { cleanup, fireEvent, render, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { catsText, floorsText, floorsWithPicked, ImproveCatsField, ImproveFloorsField, ImproveStateField, stateText } from './Conditions.tsx'
import type { ImproveCategory, ImproveFloorRef, ImproveState } from './types.ts'

afterEach(() => cleanup())

const CATS: ImproveCategory[] = [
  { id: 2, name: 'DEMO 안전', letter: 'B', order: 2, retired: false, color: 'blue' },
  { id: 1, name: 'DEMO 품질', letter: 'A', order: 1, retired: false, color: 'rose' },
  { id: 3, name: 'DEMO 옛 분류', letter: 'C', order: 3, retired: true, color: 'gray' },
]

const field = (container: HTMLElement, slug: string) => container.querySelector<HTMLButtonElement>(`[data-key="sidebar_page_${slug}_field"]`)!
const dialog = () => document.querySelector<HTMLElement>('dialog[open]')

describe('값 글', () => {
  it('분류는 모두면 「전체」, 하나면 그 이름, 여럿이면 「n개」', () => {
    expect(catsText([], CATS)).toBe('전체')
    expect(catsText([1], CATS)).toBe('DEMO 품질')
    expect(catsText([null], CATS)).toBe('분류 없음')
    expect(catsText([1, null], CATS)).toBe('2개')
  })

  it('상태는 「전체」 · 「진행 중」 · 「완료」', () => {
    expect([null, 'doing', 'done'].map((value) => stateText(value as ImproveState | null))).toEqual(['전체', '진행 중', '완료'])
  })

  it('층은 모두면 「전체」, 하나면 판의 이름(없으면 낱말), 여럿이면 「n개」 — 판 밖 고른 층은 끝에 낱말 그대로', () => {
    const list: ImproveFloorRef[] = [
      { floor: 'C1-2F', label: 'C1 2F' },
      { floor: 'C1-10F', label: 'C1 10F' },
    ]
    expect([floorsText([], list), floorsText(['C1-10F'], list), floorsText(['C2-1F'], list), floorsText(['C1-2F', 'C1-10F'], list)]).toEqual(['전체', 'C1 10F', 'C2-1F', '2개'])
    expect(floorsWithPicked(list, ['C2-1F', 'C1-2F'])).toEqual([...list, { floor: 'C2-1F', label: 'C2-1F' }])
    expect(floorsWithPicked(list, ['C1-2F'])).toEqual(list)
  })
})

describe('여럿 고르는 층 칸', () => {
  it('접두로 칸 · 판 · 단추 이름을 짓고, 판 차례로 칩을 세워 초안 → 「적용」 이 판 차례 값을 돌려준다(같으면 「적용」 잠김)', () => {
    const applied: string[][] = []
    const list: ImproveFloorRef[] = [
      { floor: 'C1-1F', label: 'C1 1F' },
      { floor: 'C1-2F', label: 'C1 2F' },
    ]
    const view = render(<ImproveFloorsField prefix="improve_report" choices={list} value={['C3-1F']} onApply={(floors) => void applied.push(floors)} />)
    const row = field(view.container, 'improve_report_floors')
    expect(row.textContent).toContain('C3-1F')
    fireEvent.click(row)
    const box = document.querySelector<HTMLElement>('[data-testid="improve-report-floors-window"]')!
    expect([...box.querySelectorAll('[data-key^="C"]')].map((node) => node.getAttribute('data-key'))).toEqual(['C1-1F', 'C1-2F', 'C3-1F'])
    const apply = document.querySelector<HTMLButtonElement>('[data-key="improve_report_floors_apply"]')!
    expect(apply.disabled || apply.getAttribute('aria-disabled') === 'true').toBe(true)
    fireEvent.click(within(box).getByText('C1 2F'))
    fireEvent.click(within(box).getByText('C1 1F'))
    fireEvent.click(document.querySelector<HTMLButtonElement>('[data-key="improve_report_floors_apply"]')!)
    expect(applied).toEqual([['C1-1F', 'C1-2F', 'C3-1F']])
    expect(document.querySelector('[data-testid="improve-report-floors-window"]')).toBeNull()
  })
})

describe('분류 칸', () => {
  it('판은 분류 차례 칩 + 「분류 없음」, 숨김 분류는 점선 표지이고 고른 초안은 「적용」 에서만 넘긴다', () => {
    const onApply = vi.fn<(value: (number | null)[]) => void>()
    const view = render(<ImproveCatsField categories={CATS} value={[2]} onApply={onApply} />)
    expect(field(view.container, 'improve_cats').textContent).toContain('DEMO 안전')
    fireEvent.click(field(view.container, 'improve_cats'))
    const panel = dialog()!
    const chips = within(panel)
      .getAllByRole('button')
      .filter((button) => button.hasAttribute('aria-pressed'))
    expect(chips.map((chip) => chip.textContent)).toEqual(['A DEMO 품질', 'B DEMO 안전', 'C DEMO 옛 분류', '분류 없음'])
    expect(chips.map((chip) => chip.getAttribute('aria-pressed'))).toEqual(['false', 'true', 'false', 'false'])
    expect(chips[2]!.dataset.dashed).toBe('true')
    // 분류 칩은 색 점 + 글자 + 이름(UI-ACC-03) — 점은 서버 색 열쇠를 표지로 단다, 「분류 없음」 은 점이 없다.
    expect(chips.map((chip) => chip.querySelector('.imp-cat-dot')?.getAttribute('data-cat-color') ?? null)).toEqual(['rose', 'blue', 'gray', null])
    fireEvent.click(chips[3]!)
    fireEvent.click(chips[0]!)
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(within(panel).getByRole('button', { name: '적용' }))
    expect(onApply).toHaveBeenCalledWith([1, 2, null])
    expect(dialog()).toBeNull()
  })

  it('바꾸지 않고 「적용」 하면 닫기만 한다', () => {
    const onApply = vi.fn<(value: (number | null)[]) => void>()
    const view = render(<ImproveCatsField categories={CATS} value={[]} onApply={onApply} />)
    fireEvent.click(field(view.container, 'improve_cats'))
    fireEvent.click(within(dialog()!).getByRole('button', { name: '적용' }))
    expect(onApply).not.toHaveBeenCalled()
    expect(dialog()).toBeNull()
  })

  it('잠긴 칸은 값 단추가 잠기고 감싼 칸이 까닭 풍선을 연다', () => {
    const view = render(<ImproveCatsField categories={CATS} value={[]} onApply={vi.fn<(value: (number | null)[]) => void>()} disabled why="DEMO 잠금 까닭" />)
    expect(field(view.container, 'improve_cats').disabled).toBe(true)
    const wrap = view.container.querySelector<HTMLElement>('[data-slug="page_improve_cats"] .capa-condition-tip')!
    expect(wrap.getAttribute('tabindex')).toBe('0')
    fireEvent.mouseEnter(wrap)
    expect(view.container.textContent).toContain('DEMO 잠금 까닭')
  })
})

describe('상태 칸', () => {
  it('고르면 곧 적용하고 닫힌다 — 「전체」 는 null', () => {
    const onApply = vi.fn<(value: ImproveState | null) => void>()
    const view = render(<ImproveStateField value="doing" onApply={onApply} />)
    expect(field(view.container, 'improve_state').textContent).toContain('진행 중')
    fireEvent.click(field(view.container, 'improve_state'))
    fireEvent.click(within(dialog()!).getByRole('button', { name: '완료' }))
    expect(onApply).toHaveBeenLastCalledWith('done')
    expect(dialog()).toBeNull()
    fireEvent.click(field(view.container, 'improve_state'))
    fireEvent.click(within(dialog()!).getByRole('button', { name: '전체' }))
    expect(onApply).toHaveBeenLastCalledWith(null)
  })

  it('잠긴 칸은 판을 열지 않는다', () => {
    const view = render(<ImproveStateField value={null} onApply={vi.fn<(value: ImproveState | null) => void>()} disabled why="DEMO 잠금 까닭" />)
    expect(field(view.container, 'improve_state').disabled).toBe(true)
    fireEvent.click(field(view.container, 'improve_state'))
    expect(dialog()).toBeNull()
  })
})

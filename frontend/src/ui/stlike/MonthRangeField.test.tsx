// Purpose: 시험 — 달 값 칸(값 칸 글 · 두 번 누름과 「적용」 한 번 · 같은 범위면 잠김 · 빠진 달 · 키보드 · 잠금과 까닭).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MonthRangeField } from './MonthRangeField.tsx'

afterEach(cleanup)

const MONTHS = [202611, 202612, 202701, 202702, 202703]

function field(over: Partial<Parameters<typeof MonthRangeField>[0]> = {}) {
  const onApply = vi.fn<(start: number, end: number) => void>()
  const props = { label: '기간', start: 202611, end: 202703, options: MONTHS, today: '2026-12-15', onApply, name: 'months', ...over }
  const view = render(<MonthRangeField {...props} />)
  const cell = () => view.container.querySelector('.capa-date-field') as HTMLButtonElement
  const month = (text: string) => view.container.querySelector(`[data-month-text="${text}"]`) as HTMLButtonElement
  const apply = () => view.container.querySelector('.capa-month-apply') as HTMLButtonElement
  return { view, onApply, cell, month, apply, text: () => view.container.querySelector('.capa-date-field-text')?.textContent, props }
}

describe('달 값 칸', () => {
  it('값 칸은 조회기간과 같은 글이고 누르면 같은 달 판이 뜬다 — 같은 범위면 「적용」 이 잠긴다', () => {
    const { view, cell, month, apply, text } = field()
    expect(text()).toBe('26.11 → 27.03')
    expect(view.container.querySelector('dialog')).toBeNull()
    fireEvent.click(cell())
    expect(view.container.querySelector('[data-testid="month-range"]')).not.toBeNull()
    expect(month('2026-10').disabled).toBe(true)
    expect(month('2026-11').disabled).toBe(false)
    expect(apply().disabled).toBe(true)
  })

  it('고르는 동안은 초안이고 「적용」 이 두 달을 한 번에 넘긴다 — 거꾸로 눌러도 시작 ≤ 끝', () => {
    const { view, onApply, cell, month, apply, text } = field()
    fireEvent.click(cell())
    fireEvent.click(month('2026-12'))
    fireEvent.click(month('2026-11'))
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(apply())
    expect(onApply.mock.calls).toEqual([[202611, 202612]])
    expect(view.container.querySelector('dialog')).toBeNull()
    // 새 값이 오기 전에도 값 칸은 고른 범위다.
    expect(text()).toBe('26.11 → 26.12')
  })

  it('판을 닫으면 초안은 버린다', () => {
    const { view, onApply, cell, month, text } = field()
    fireEvent.click(cell())
    fireEvent.click(month('2026-12'))
    fireEvent.click(view.getByRole('button', { name: '닫기' }))
    expect(onApply).not.toHaveBeenCalled()
    expect(text()).toBe('26.11 → 27.03')
  })

  it('방향키로 옮기고 Enter 로 고른 자리에서 한 번 더 Enter 면 적용한다', () => {
    const { onApply, cell, month } = field()
    fireEvent.click(cell())
    fireEvent.keyDown(month('2026-11'), { key: 'ArrowRight' })
    fireEvent.click(month('2026-12'))
    fireEvent.click(month('2026-12'))
    fireEvent.keyDown(month('2026-12'), { key: 'Enter' })
    expect(onApply.mock.calls).toEqual([[202612, 202612]])
  })

  it('중간에 빠진 달은 잠기고, 빠른 선택의 끝은 안쪽의 가까운 달로 당긴다', () => {
    const { view, onApply, cell, month, apply } = field({ options: [202611, 202701, 202704], start: 202611, end: 202704 })
    fireEvent.click(cell())
    expect(month('2026-12').disabled).toBe(true)
    fireEvent.click(view.getByRole('button', { name: '이번 달부터 6개월' }))
    expect(view.container.querySelector('.capa-month-draft-range')?.textContent).toBe('27.01 → 27.042개월')
    fireEvent.click(apply())
    expect(onApply.mock.calls).toEqual([[202701, 202704]])
  })

  it('고를 달이 없으면 잠그고 까닭을 풍선으로 보인다 — 고를 수 있으면 풍선이 없다', () => {
    const none = field({ options: [], start: null, end: null, lockedHelp: '조회기간에 달이 없습니다.' })
    expect([none.text(), none.cell().disabled]).toEqual(['고를 달 없음', true])
    expect((none.view.container.querySelector('.capa-month-locked') as HTMLElement).tabIndex).toBe(0)
    cleanup()
    const locked = field({ disabled: true, lockedHelp: '100% 입니다.' })
    expect([locked.text(), locked.cell().disabled]).toEqual(['26.11 → 27.03', true])
    cleanup()
    expect(field({ lockedHelp: '100% 입니다.' }).view.container.querySelector('.capa-month-locked')).toBeNull()
  })

  it('거꾸로 온 범위는 바꿔 읽고, 새 값이 오면 그 값을 보인다', () => {
    const { view, text, props } = field({ start: 202703, end: 202612 })
    expect(text()).toBe('26.12 → 27.03')
    view.rerender(<MonthRangeField {...props} start={202611} end={202611} />)
    expect(text()).toBe('26.11 → 26.11')
  })
})

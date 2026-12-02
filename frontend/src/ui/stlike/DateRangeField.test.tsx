// Purpose: 날짜 칸 · 기간 판 — 두 번 누름 범위 · 빠른 선택 · 「적용」 잠김 · 값 칸 글(지금 date_panel 과 같은 손짓).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DateRangeField } from './DateRangeField.tsx'

afterEach(() => cleanup())

function field(onApply = vi.fn<(range: { start: string | null; end: string | null }) => void>()) {
  const view = render(
    <DateRangeField
      label="조회일"
      start="2026-11-02"
      end="2027-03-31"
      min="2026-11-02"
      max="2027-12-31"
      today="2026-11-05"
      onApply={onApply}
      testId="dates"
    />,
  )
  return { view, onApply }
}

const day = (container: HTMLElement, text: string) => container.querySelector(`[data-day="${text}"]`) as HTMLButtonElement
const apply = (container: HTMLElement) => container.querySelector('.capa-date-apply') as HTMLButtonElement

describe('날짜 칸 기간 판', () => {
  it('값 칸은 조회기간 칸과 같은 글이고 판은 지금 값의 달을 연다', () => {
    const { view } = field()
    expect(view.container.querySelector('.capa-date-field-text')?.textContent).toBe('26.11.02 → 27.03.31')
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    expect(view.container.querySelector('.capa-date-year')?.textContent).toBe('2026년 11월')
    // 범위 밖(11/1)은 잠기고, 앞 달로는 넘기지 않는다(고를 날이 없다).
    expect(day(view.container, '2026-11-01').disabled).toBe(true)
    expect((view.getByLabelText('이전 달') as HTMLButtonElement).disabled).toBe(true)
    // 지금 값 그대로면 「적용」 이 잠긴다.
    expect(apply(view.container).disabled).toBe(true)
  })

  it('두 번 누름이 범위를 닫고 「적용」 만 값을 넘긴다', () => {
    const { view, onApply } = field()
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    fireEvent.click(day(view.container, '2026-11-20'))
    // 끝 날을 기다리는 동안은 잠김 · 바닥 줄 「끝 날」.
    expect(apply(view.container).disabled).toBe(true)
    expect(view.container.querySelector('.capa-date-draft-wait')?.textContent).toBe('끝 날')
    fireEvent.click(day(view.container, '2026-11-10'))
    expect(view.container.querySelector('.capa-date-draft-range')?.textContent).toBe('26.11.10 → 26.11.2011일')
    expect(onApply).not.toHaveBeenCalled()
    fireEvent.click(apply(view.container))
    expect(onApply).toHaveBeenCalledWith({ start: '2026-11-10', end: '2026-11-20' })
    // 서버가 새 값을 보내기 전에도 값 칸은 고른 값이다.
    expect(view.container.querySelector('.capa-date-field-text')?.textContent).toBe('26.11.10 → 26.11.20')
  })

  it('빠른 선택은 오늘부터 세고 범위 끝에서 자르며 비울 수 없는 칸에는 「비움」 이 없다', () => {
    const { view } = field()
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    fireEvent.click(view.getByLabelText('오늘부터 4주'))
    expect(view.container.querySelector('.capa-date-draft-range')?.textContent).toBe('26.11.05 → 26.12.0228일')
    fireEvent.click(view.getByText('전체'))
    expect(view.container.querySelector('.capa-date-draft-range')?.textContent?.startsWith('26.11.02 → 27.12.31')).toBe(true)
    expect(view.queryByText('비움')).toBeNull()
  })

  it('방향키로 옮기고 고른 자리에서 Enter 를 한 번 더 누르면 적용한다', () => {
    const { view, onApply } = field()
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    fireEvent.click(day(view.container, '2026-11-03'))
    fireEvent.click(day(view.container, '2026-11-04'))
    fireEvent.keyDown(day(view.container, '2026-11-04'), { key: 'Enter' })
    expect(onApply).toHaveBeenCalledWith({ start: '2026-11-03', end: '2026-11-04' })
  })
})

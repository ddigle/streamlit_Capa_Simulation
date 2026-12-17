// Purpose: 시험 — 날짜 칸이 화면이 준 범위 칩(chips)을 오늘 기준 주 · 달 칩 자리에 세우고(「전체」 · 「비움」 앞), 비움 칩은 비울 수 없는 칸에서도 적용되며, 범위 밖 칩은 잠기고, 칩을 주지 않으면 지금 그대로인지 본다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DateRangeField, type DateChip } from './DateRangeField.tsx'

afterEach(() => cleanup())

type Range = { start: string | null; end: string | null }

function field(chips: readonly DateChip[] | undefined, extra: { start?: string | null; end?: string | null; bounded?: boolean } = {}) {
  const onApply = vi.fn<(range: Range) => void>()
  const view = render(
    <DateRangeField
      label="기간"
      start={extra.start === undefined ? '2026-02-01' : extra.start}
      end={extra.end === undefined ? '2026-03-01' : extra.end}
      min="2016-01-01"
      max="2026-03-01"
      today="2026-03-01"
      bounded={extra.bounded ?? false}
      clearable={false}
      emptyText="전체"
      onApply={onApply}
      {...(chips ? { chips } : {})}
    />,
  )
  fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
  return { view, onApply }
}

const quickChips = (container: HTMLElement) => [...container.querySelectorAll<HTMLButtonElement>('.capa-date-quick .capa-date-chip')]
const apply = (container: HTMLElement) => container.querySelector('.capa-date-apply') as HTMLButtonElement

const MONTH: DateChip = { label: '30일', group: '보는 날까지', aria: '보는 날까지 30일', range: { start: '2026-01-30', end: '2026-03-01' } }
const ALL: DateChip = { label: '전체', range: { start: null, end: null } }

describe('화면이 준 범위 칩', () => {
  it('준 칩이 주 · 달 칩을 갈음해 앞에 서고, 「전체」(bounded) 칩은 그 인자대로 뒤에 선다', () => {
    const { view } = field([MONTH], { bounded: true })
    const chips = quickChips(view.container)
    expect(chips.map((chip) => chip.dataset.quick)).toEqual(['given', 'all'])
    expect(chips[0]!.getAttribute('aria-label')).toBe('보는 날까지 30일')
    expect(view.container.querySelector('.capa-date-quick-name')?.textContent).toBe('보는 날까지')
    expect(view.queryByLabelText('오늘부터 4주')).toBeNull()
    expect(view.queryByText('이번 달')).toBeNull()
  })

  it('칩을 누르면 그 범위가 초안이 되고 눌린 꼴이며, 그 칩에서 Enter 로 적용한다', () => {
    const { view, onApply } = field([MONTH, ALL])
    const [month] = quickChips(view.container)
    fireEvent.click(month!)
    expect(month!.getAttribute('aria-pressed')).toBe('true')
    expect(view.container.querySelector('.capa-date-draft-range')?.textContent).toBe('26.01.30 → 26.03.0131일')
    fireEvent.keyDown(month!, { key: 'Enter' })
    expect(onApply).toHaveBeenCalledWith({ start: '2026-01-30', end: '2026-03-01' })
  })

  it('비움 칩은 비울 수 없는 칸(clearable 거짓)에서도 적용된다', () => {
    const { view, onApply } = field([MONTH, ALL])
    const all = quickChips(view.container)[1]!
    expect(all.dataset.quick).toBe('given')
    expect(all.disabled).toBe(false)
    fireEvent.click(all)
    expect(view.container.querySelector('.capa-date-draft-range')?.textContent).toBe('전체')
    expect(apply(view.container).disabled).toBe(false)
    fireEvent.click(apply(view.container))
    expect(onApply).toHaveBeenCalledWith({ start: null, end: null })
  })

  it('범위가 min · max 밖이거나 거꾸로면 잠근다', () => {
    const { view } = field([
      { label: '밖', name: 'out', range: { start: '2026-02-01', end: '2026-03-02' } },
      { label: '거꾸로', name: 'back', range: { start: '2026-02-02', end: '2026-02-01' } },
      MONTH,
    ])
    expect(quickChips(view.container).map((chip) => chip.disabled)).toEqual([true, true, false])
  })

  it('같은 글의 칩도 name 으로 열쇠가 갈리어 둘 다 선다', () => {
    const { view } = field([
      { label: '30일', name: 'a', range: MONTH.range },
      { label: '30일', name: 'b', range: { start: '2026-01-01', end: '2026-01-31' } },
    ])
    expect(quickChips(view.container)).toHaveLength(2)
  })

  it('칩을 주지 않으면 지금 칩 그대로다', () => {
    const { view } = field(undefined, { bounded: true })
    const chips = quickChips(view.container)
    expect(chips.map((chip) => chip.dataset.quick)).toEqual(['ahead', 'ahead', 'ahead', 'back', 'back', 'month', 'all'])
  })

  it('한 날 칸에서는 준 칩이 서지 않는다', () => {
    const view = render(
      <DateRangeField mode="single" label="날" start="2026-02-01" end="2026-02-01" min="2016-01-01" max="2026-03-01" today="2026-03-01" onApply={vi.fn<(range: Range) => void>()} chips={[MONTH]} />,
    )
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    expect(quickChips(view.container).some((chip) => chip.dataset.quick === 'given')).toBe(false)
  })
})

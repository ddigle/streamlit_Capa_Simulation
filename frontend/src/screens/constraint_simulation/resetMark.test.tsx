// Purpose: 시험 — 제약 영향 조건 칸의 기본값 떠남 표지(개편 grid-31 · default-reset (가)): 서버가 표지를 실은 칸만 이름 곁 점 · ↺, ↺ 한 번이면 그 칸만 비우고(applyPatch undefined — 서버 기본값을 다시 따라감) 초점은 그 칸, ↺ 풍선은 공용 풍선(마우스 1초 · 키보드 초점 곧바로).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { applyPatch, EMPTY_CONDITIONS } from './conditions.ts'
import { PresetNumber, SelectField } from './widgets.tsx'

let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
    callback(0)
    return 0
  })
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

const visibleTip = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

// 합성 칸 — 제약 확보율(기본 120) 을 130 으로 고친 회차.
const TARGET = {
  label: '제약 확보율',
  input_label: '제약 확보율 직접 입력',
  unit: '%',
  step: 1,
  help: null,
  tone: 'accent' as const,
  none_label: null,
  presets: [110, 120, 130],
  value: 130,
  fallback: 120,
  min: 100,
  max: 200,
}

describe('기본값 떠남 표지 — 점 · ↺', () => {
  it('서버가 표지를 실은 칸만 이름 곁 점 · ↺ — ↺ 는 그 칸을 비우고 초점은 그 칸 입력으로', () => {
    const onReset = vi.fn<() => void>()
    const view = render(<PresetNumber name="constraint_sim_target" field={{ ...TARGET, reset: { help: '기본값으로' } }} onChange={() => {}} onReset={onReset} />)
    const mark = view.container.querySelector('[data-key=constraint_sim_target_reset]') as HTMLElement
    expect(mark.querySelector('.cs-reset-dot')?.getAttribute('aria-hidden')).toBe('true')
    const button = view.getByRole('button', { name: '제약 확보율 기본값으로' })
    expect(button.getAttribute('title')).toBeNull()
    fireEvent.click(button)
    expect(onReset).toHaveBeenCalledTimes(1)
    expect(document.activeElement).toBe(view.container.querySelector('input'))
  })

  it('표지가 없는 칸(기본값 회차) · ↺ 를 받지 않은 칸(개조 일정 — held_part)은 점 · ↺ 없음', () => {
    const plain = render(<PresetNumber name="constraint_sim_target" field={{ ...TARGET, value: 120 }} onChange={() => {}} onReset={() => {}} />)
    expect(plain.container.querySelector('.cs-reset')).toBeNull()
    cleanup()
    const noHandler = render(<PresetNumber name="constraint_sim_sched_days" field={{ ...TARGET, reset: { help: '기본값으로' } }} onChange={() => {}} />)
    expect(noHandler.container.querySelector('.cs-reset')).toBeNull()
  })

  it('제약 시작 고르기 — ↺ 뒤 초점은 그 고르기 칸, 칸 이름표 글은 그대로', () => {
    const onReset = vi.fn<() => void>()
    const view = render(
      <SelectField
        name="constraint_sim_period_start"
        label="제약 시작"
        options={[
          { value: 202701, text: '27.01' },
          { value: 202704, text: '27.04' },
        ]}
        value={202701}
        onChange={() => {}}
        reset={{ help: '기본값으로', onReset }}
      />,
    )
    expect(view.container.querySelector('label')?.textContent).toBe('제약 시작')
    fireEvent.click(view.getByRole('button', { name: '제약 시작 기본값으로' }))
    expect(onReset).toHaveBeenCalledTimes(1)
    expect(document.activeElement).toBe(view.container.querySelector('select'))
  })

  it('↺ 풍선 「기본값으로」 — 키보드 초점은 곧바로, 마우스는 1초 뒤', () => {
    const view = render(<PresetNumber name="constraint_sim_target" field={{ ...TARGET, reset: { help: '기본값으로' } }} onChange={() => {}} onReset={() => {}} />)
    const button = view.getByRole('button', { name: '제약 확보율 기본값으로' })
    fireEvent.keyDown(document.body, { key: 'Tab' })
    act(() => button.focus())
    expect(visibleTip().map((tip) => tip.textContent)).toEqual(['기본값으로'])
    fireEvent.keyDown(document, { key: 'Escape' })
    act(() => button.blur())
    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(visibleTip()).toHaveLength(0)
    const wrap = button.closest('.cs-reset-tip') as HTMLElement
    fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS - 1)
    })
    expect(visibleTip()).toHaveLength(0)
    act(() => {
      vi.advanceTimersByTime(1)
    })
    expect(visibleTip()).toHaveLength(1)
  })

  it('↺ 는 그 칸만 비운다 — 다른 고친 칸은 그대로(서버가 빈 칸을 기본값으로 다시 따라감)', () => {
    const edited = { ...EMPTY_CONDITIONS, product: 'DEMO-H16A', start: 202701, end: 202812, target: 130, modDays: 45 }
    expect(applyPatch(edited, { start: undefined })).toEqual({ held: {}, product: 'DEMO-H16A', end: 202812, target: 130, modDays: 45 })
    expect(applyPatch(edited, { target: undefined })).not.toHaveProperty('target')
  })
})

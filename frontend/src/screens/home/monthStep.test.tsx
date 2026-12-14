// Purpose: 시험 — HOME 달 넘기기(MonthStep): ‹ › 는 한 분기(3 × 칸 폭)씩 · 양 끝에서 잠김(초점은 그대로), 「이번 달」 은 칸 번호 × 칸 폭(끝 넘으면 끝) · 이번 달이 없으면 잠김, 움직임 줄이기면 곧바로, 손잡이 길 · 길 누름 셈은 단추 자리만큼 줄어든다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { homeStore } from '../../state/home.ts'
import { screenValues } from '../../state/screenValues.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { MONTH_STEP_RESERVE_PX, MONTH_STEP_WIDTH_PX } from './MonthStep.tsx'
import { THUMB_MIN_PX, thumbOf } from './monthScroll.ts'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL0a } from './slotsL0a.tsx'
import type { BoardLayout, BoardSlots, HomeMarks } from './types.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/overlay.css`, 'utf8')

const LAYOUT: BoardLayout = {
  label_width: 260,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
  head: { label: '구분', height: 45, font: 21 },
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const MONTHS = Array.from({ length: 39 }, (_, index) => `M${index}`)
const VISIBLE = 650
const TOTAL = MONTHS.length * 100
const MAX = TOTAL - VISIBLE

function marks(now: HomeMarks['now']): HomeMarks {
  return { cols: [], lob: [], top5: [], key: [], bn: [], now, lob_label: null }
}

function slotsFor(now: HomeMarks['now']): BoardSlots {
  const ctx: SlotContext = {
    block: <T,>(name: string) => (name === 'marks' ? marks(now) : undefined) as T | undefined,
    layout: LAYOUT,
    monthLabels: MONTHS,
    figures: {},
    home: homeStore,
  }
  return mergeSlots(slotsL0a(ctx))
}

/** 판을 그리고 월 칸 · 손잡이 길 치수를 심는다. scrollTo 는 자리를 옮기고 scroll 을 쏜다(부드럽게는 곧바로 끝난 것으로). */
function board(slots: BoardSlots | undefined, rail = 1000) {
  const view = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} slots={slots} />)
  const box = view.container.querySelector('[data-key=production_lob_month_scroll]') as HTMLElement
  const track = view.container.querySelector('[data-key=production_lob_custom_scrollbar]') as HTMLElement
  Object.defineProperty(box, 'clientWidth', { configurable: true, value: VISIBLE })
  Object.defineProperty(box, 'scrollWidth', { configurable: true, value: TOTAL })
  Object.defineProperty(track, 'clientWidth', { configurable: true, value: rail })
  const calls: ScrollToOptions[] = []
  box.scrollTo = ((options: ScrollToOptions) => {
    calls.push(options)
    box.scrollLeft = options.left ?? box.scrollLeft
    fireEvent.scroll(box)
  }) as typeof box.scrollTo
  fireEvent.scroll(box)
  const keys = () => [...view.container.querySelectorAll<HTMLButtonElement>('.capa-home-month-step-key')]
  return { view, box, track, calls, keys }
}

/** ‹ › 잠김 — 누르는 동안 잠기므로 disabled 가 아니라 aria-disabled 다(초점이 남음). */
function locked(key: HTMLButtonElement): boolean {
  return key.getAttribute('aria-disabled') === 'true' && !key.disabled
}

function stubMotion(reduce: boolean) {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: reduce && query.includes('reduce'), media: query, addEventListener() {}, removeEventListener() {} }))
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  // 굴린 자리는 화면 값 칸에 남는다(탭을 다녀와도 그 자리) — 시험마다 처음 자리에서 연다.
  screenValues.setState({ values: {} })
})

describe('달 넘기기', () => {
  it('손잡이 줄 맨 끝에 단추 셋(‹ · 이번 달 · ›) — 이름에 Button 없는 type=button, 겉은 앱 토큰', () => {
    stubMotion(false)
    const { view, keys } = board(slotsFor({ m: 13, label: 'M13' }))
    const bar = view.container.querySelector('[data-key=production_lob_custom_scrollbar]') as HTMLElement
    const group = bar.lastElementChild as HTMLElement
    expect(group.dataset.key).toBe('home_month_step')
    expect(group.style.width).toBe(`${MONTH_STEP_WIDTH_PX}px`)
    expect(keys().map((key) => [key.type, key.textContent?.trim(), key.getAttribute('aria-label')])).toEqual([
      ['button', '‹', '앞 3개월'],
      ['button', '이번 달', null],
      ['button', '›', '뒤 3개월'],
    ])
    const rule = css.slice(css.indexOf('.capa-home-month-step-key {'), css.indexOf('}', css.indexOf('.capa-home-month-step-key {')))
    expect(rule).toContain('height: 18px;')
    expect(rule).toContain('background: var(--capa-surface);')
    expect(rule).toContain('border: 1px solid var(--capa-border);')
    expect(rule).toContain('color: var(--capa-text);')
    // 인쇄에서는 누르는 단추를 숨긴다(이번 달 띠는 남음 — overlay.test).
    const print = css.slice(css.indexOf('@media print {'))
    expect(print.slice(0, print.indexOf('}'))).toContain('.capa-home-month-step')
  })

  it('‹ › 는 한 분기(300px)씩 부드럽게 · 양 끝에서 그 쪽 단추가 잠긴다', () => {
    stubMotion(false)
    const { box, calls, keys } = board(slotsFor({ m: 13, label: 'M13' }))
    const [back, , forward] = keys()
    expect(box.scrollLeft).toBe(0)
    expect([locked(back!), forward!.hasAttribute('aria-disabled')]).toEqual([true, false])
    act(() => back!.click())
    expect(calls).toEqual([])
    act(() => forward!.click())
    expect(calls.at(-1)).toEqual({ left: 300, behavior: 'smooth' })
    expect(back!.hasAttribute('aria-disabled')).toBe(false)
    act(() => back!.click())
    expect(calls.at(-1)).toEqual({ left: 0, behavior: 'smooth' })
    box.scrollLeft = MAX - 100
    fireEvent.scroll(box)
    act(() => forward!.click())
    expect(calls.at(-1)).toEqual({ left: MAX, behavior: 'smooth' })
    expect(locked(forward!)).toBe(true)
  })

  it('끝에 닿아 잠긴 단추는 초점을 그대로 갖고, 다시 눌러도 굴리지 않는다', () => {
    stubMotion(false)
    const { box, calls, keys } = board(slotsFor({ m: 13, label: 'M13' }))
    const forward = keys()[2]!
    box.scrollLeft = MAX - 100
    fireEvent.scroll(box)
    forward.focus()
    act(() => forward.click())
    expect(calls.at(-1)).toEqual({ left: MAX, behavior: 'smooth' })
    expect(locked(forward)).toBe(true)
    expect(document.activeElement).toBe(forward)
    const count = calls.length
    act(() => forward.click())
    expect(calls).toHaveLength(count)
    expect(document.activeElement).toBe(forward)
  })

  it('「이번 달」 은 칸 번호 × 칸 폭으로(끝을 넘으면 끝), 이번 달이 축에 없으면 잠긴다', () => {
    stubMotion(false)
    const first = board(slotsFor({ m: 13, label: 'M13' }))
    act(() => first.keys()[1]!.click())
    expect(first.calls.at(-1)).toEqual({ left: 1300, behavior: 'smooth' })
    cleanup()
    screenValues.setState({ values: {} })
    const last = board(slotsFor({ m: 38, label: 'M38' }))
    act(() => last.keys()[1]!.click())
    expect(last.calls.at(-1)).toEqual({ left: MAX, behavior: 'smooth' })
    cleanup()
    screenValues.setState({ values: {} })
    const none = board(slotsFor(null))
    expect(none.keys()[1]!.disabled).toBe(true)
    expect(none.view.container.querySelector('.capa-home-month-band')).toBeNull()
  })

  it('움직임 줄이기면 곧바로 옮긴다(behavior 없음) — 가로만', () => {
    stubMotion(true)
    const { calls, keys } = board(slotsFor({ m: 13, label: 'M13' }))
    act(() => keys()[2]!.click())
    act(() => keys()[1]!.click())
    expect(calls).toEqual([{ left: 300 }, { left: 1300 }])
    expect(calls.every((call) => !('top' in call))).toBe(true)
  })

  it('손잡이 길은 단추 묶음 + 8px 만큼 오른쪽을 비운다', () => {
    stubMotion(false)
    expect(MONTH_STEP_RESERVE_PX).toBe(MONTH_STEP_WIDTH_PX + 8)
    const view = { visible: VISIBLE, total: TOTAL, left: MAX }
    const plain = thumbOf(view, 1000)
    const reserved = thumbOf(view, 1000, MONTH_STEP_RESERVE_PX)
    expect(reserved.width).toBeCloseTo((VISIBLE / TOTAL) * (1000 - MONTH_STEP_RESERVE_PX))
    expect(reserved.left + reserved.width).toBeCloseTo(1000 - MONTH_STEP_RESERVE_PX)
    expect(plain.left + plain.width).toBeCloseTo(1000)
    expect(thumbOf({ visible: 900, total: 900, left: 0 }, 1000, MONTH_STEP_RESERVE_PX)).toEqual({ left: 0, width: 0 })
    expect(thumbOf({ visible: 10, total: 10_000, left: 0 }, 1000, MONTH_STEP_RESERVE_PX).width).toBe(THUMB_MIN_PX)
    // 판에서도 — 자리를 넘긴 판은 손잡이 폭이 줄어든 길 기준이다.
    const withStep = board(slotsFor({ m: 13, label: 'M13' }))
    const thumb = () => withStep.view.container.querySelector('.capa-home-scrollbar-thumb') as HTMLElement
    expect(parseFloat(thumb().style.width)).toBeCloseTo((VISIBLE / TOTAL) * (1000 - MONTH_STEP_RESERVE_PX))
    cleanup()
    screenValues.setState({ values: {} })
    const without = board(undefined)
    const bare = without.view.container.querySelector('.capa-home-scrollbar-thumb') as HTMLElement
    expect(parseFloat(bare.style.width)).toBeCloseTo((VISIBLE / TOTAL) * 1000)
  })

  it('손잡이 길을 누르면 단추 자리를 뺀 길 위 자리로 옮긴다 — 길 끝 − 단추 자리 − 손잡이 반에서 맨 끝', () => {
    stubMotion(false)
    const { box, track } = board(slotsFor({ m: 13, label: 'M13' }))
    const thumb = (VISIBLE / TOTAL) * (1000 - MONTH_STEP_RESERVE_PX)
    const room = 1000 - MONTH_STEP_RESERVE_PX - thumb
    fireEvent.pointerDown(track, { clientX: thumb / 2 + room })
    expect(box.scrollLeft).toBeCloseTo(MAX)
    fireEvent.pointerDown(track, { clientX: thumb / 2 + room / 2 })
    expect(box.scrollLeft).toBeCloseTo(MAX / 2)
    fireEvent.pointerDown(track, { clientX: 0 })
    expect(box.scrollLeft).toBe(0)
  })
})

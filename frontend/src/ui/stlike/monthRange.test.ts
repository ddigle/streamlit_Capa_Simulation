// Purpose: 달 판 순수 구획 — 지금 month_range.js <month-range-core> 와 같은 답(같은 사례)을 내는지 본다.
import { describe, expect, it } from 'vitest'
import {
  applyState,
  clampRange,
  fromNumber,
  monthSpan,
  pickedMonths,
  pickMonth,
  quickRange,
  rangeText,
  shortMonth,
  shownRange,
  snapRange,
  stepMonth,
  stepOpen,
  toNumber,
  yearHasMonths,
} from './monthRange.ts'

describe('month range core', () => {
  it('picks a start then closes the range in either order', () => {
    const first = pickMonth({ start: '2026-01', end: '2026-12', anchor: null }, '2026-05')
    expect(first).toEqual({ start: '2026-05', end: '2026-05', anchor: '2026-05' })
    expect(pickMonth(first, '2026-09')).toEqual({ start: '2026-05', end: '2026-09', anchor: null })
    expect(pickMonth(first, '2026-02')).toEqual({ start: '2026-02', end: '2026-05', anchor: null })
  })

  it('previews the band while waiting for the end month', () => {
    expect(shownRange({ start: '2026-05', end: '2026-05', anchor: '2026-05' }, '2026-03')).toEqual({
      start: '2026-03',
      end: '2026-05',
      preview: true,
    })
  })

  it('cuts quick ranges at the bounds and locks when nothing is left', () => {
    expect(quickRange('this', 12, '2026-12', '2025-01', '2027-06')).toEqual({ start: '2026-12', end: '2027-06' })
    expect(quickRange('last', 6, '2026-12', '2025-01', '2030-12')).toEqual({ start: '2026-11', end: '2027-04' })
    expect(quickRange('all', null, '2026-12', '2025-01', '2030-12')).toEqual({ start: '2025-01', end: '2030-12' })
    expect(quickRange('this', 6, '2031-01', '2025-01', '2030-12')).toBeNull()
  })

  it('steps by month, quarter and year inside the bounds', () => {
    expect(stepMonth('2026-01', 'ArrowLeft', '2026-01', '2026-12')).toBe('2026-01')
    expect(stepMonth('2026-01', 'ArrowDown', '2025-01', '2030-12')).toBe('2026-04')
    expect(stepMonth('2026-05', 'PageDown', '2025-01', '2030-12')).toBe('2027-05')
    expect(stepMonth('2026-05', 'End', '2025-01', '2030-12')).toBe('2026-12')
    expect(stepMonth('2026-05', 'x', '2025-01', '2030-12')).toBeNull()
  })

  it('locks apply until the range is ready and different', () => {
    const applied = { start: '2026-01', end: '2026-12' }
    expect(applyState({ start: '2026-01', end: '2026-12', anchor: null }, applied, '2025-01', '2030-12')).toBe('same')
    expect(applyState({ start: '2026-01', end: '2026-01', anchor: '2026-01' }, applied, '2025-01', '2030-12')).toBe('pending')
    expect(applyState({ start: '2024-01', end: '2026-12', anchor: null }, applied, '2025-01', '2030-12')).toBe('invalid')
    expect(applyState({ start: '2026-02', end: '2026-12', anchor: null }, applied, '2025-01', '2030-12')).toBe('ready')
  })

  it('clamps like clamp_month_range and formats short labels', () => {
    expect(clampRange({ start: '2020-01', end: '2040-01' }, '2025-01', '2030-12')).toEqual({ start: '2025-01', end: '2030-12' })
    expect(clampRange({ start: '2029-05', end: '2026-01' }, '2025-01', '2030-12')).toEqual({ start: '2029-05', end: '2029-05' })
    expect(shortMonth('2026-07')).toBe('26.07')
    expect(monthSpan('2026-11', '2028-12')).toBe(26)
    expect(yearHasMonths(2024, '2025-01', '2030-12')).toBe(false)
    expect(fromNumber(202607)).toBe('2026-07')
    expect(toNumber('2026-07')).toBe(202607)
  })
})

describe('고를 수 있는 달 목록 — 중간이 빈 칸', () => {
  const OPTIONS = ['2026-01', '2026-03', '2026-04', '2026-06']

  it('고른 끝이 목록 밖이면 안쪽의 가까운 달로 당기고, 안쪽에 고를 달이 없으면 없음', () => {
    expect(snapRange({ start: '2026-02', end: '2026-05' }, OPTIONS)).toEqual({ start: '2026-03', end: '2026-04' })
    expect(snapRange({ start: '2026-01', end: '2026-06' }, OPTIONS)).toEqual({ start: '2026-01', end: '2026-06' })
    expect(snapRange({ start: '2026-05', end: '2026-05' }, OPTIONS)).toBeNull()
    // 목록이 없으면 그대로(조회기간 판).
    expect(snapRange({ start: '2026-02', end: '2026-05' }, undefined)).toEqual({ start: '2026-02', end: '2026-05' })
  })

  it('키로 옮길 때 빠진 달은 가던 쪽으로 건너뛰고, 그쪽에 없으면 가까운 고를 달에 선다', () => {
    const step = (month: string, key: string) => stepOpen(month, key, '2026-01', '2026-06', OPTIONS)
    expect(step('2026-01', 'ArrowRight')).toBe('2026-03')
    expect(step('2026-03', 'ArrowLeft')).toBe('2026-01')
    expect(step('2026-04', 'ArrowRight')).toBe('2026-06')
    expect(step('2026-03', 'x')).toBeNull()
    expect(stepOpen('2026-01', 'ArrowRight', '2026-01', '2026-06', undefined)).toBe('2026-02')
  })

  it('달 수는 고를 수 있는 달만 세고, 값 칸 글은 조회기간과 같은 꼴이다', () => {
    expect(pickedMonths({ start: '2026-01', end: '2026-06' }, OPTIONS)).toBe(4)
    expect(pickedMonths({ start: '2026-01', end: '2026-06' }, undefined)).toBe(6)
    expect(rangeText({ start: '2026-11', end: '2027-12' })).toBe('26.11 → 27.12')
  })
})

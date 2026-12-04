// Purpose: 날짜 판 순수 구획 — 지금 date_panel.js <date-panel-core> 의 node 시험(tests/test_date_panel.py)과 같은 사례 · 같은 답.
import { describe, expect, it } from 'vitest'
import {
  applyState,
  dayIndex,
  daySpan,
  dayText,
  enterApplies,
  freeLimits,
  monthCells,
  pickRange,
  pickSingle,
  quickDay,
  quickRange,
  shiftYears,
  shortDay,
  shownRange,
  stepDay,
  valueText,
  viewHasDays,
  viewLabel,
  viewOf,
} from './dateRange.ts'

describe('date panel core', () => {
  it('closes a range with two presses in either order', () => {
    const first = pickRange({ start: '2026-01-01', end: '2026-12-31', anchor: null }, '2026-03-05')
    const forward = pickRange(first, '2026-04-02')
    expect(first).toEqual({ start: '2026-03-05', end: '2026-03-05', anchor: '2026-03-05' })
    expect(forward).toEqual({ start: '2026-03-05', end: '2026-04-02', anchor: null })
    expect(pickRange(pickRange(forward, '2026-06-10'), '2026-05-01')).toEqual({ start: '2026-05-01', end: '2026-06-10', anchor: null })
    expect(pickRange(pickRange(forward, '2026-05-07'), '2026-05-07')).toEqual({ start: '2026-05-07', end: '2026-05-07', anchor: null })
    expect(pickSingle('2026-02-03')).toEqual({ start: '2026-02-03', end: '2026-02-03', anchor: null })
  })

  it('previews the band up to the pointed day while waiting', () => {
    const waiting = { start: '2026-06-10', end: '2026-06-10', anchor: '2026-06-10' }
    expect(shownRange(waiting, '2026-06-20')).toEqual({ start: '2026-06-10', end: '2026-06-20', preview: true })
    expect(shownRange(waiting, '2026-06-02')).toEqual({ start: '2026-06-02', end: '2026-06-10', preview: true })
    expect(shownRange(waiting, null)).toEqual({ start: '2026-06-10', end: '2026-06-10', preview: true })
    expect(shownRange({ start: '2026-01-01', end: '2026-12-31', anchor: null }, '2026-05-01')).toEqual({
      start: '2026-01-01',
      end: '2026-12-31',
      preview: false,
    })
  })

  it('starts the month grid on sunday and keeps six rows', () => {
    const nov = viewOf('2026-11-15') as number
    const feb = viewOf('2027-02-15') as number
    const leap = viewOf('2028-02-15') as number
    expect(monthCells(nov).slice(0, 2)).toEqual(['2026-11-01', '2026-11-02'])
    expect(monthCells(nov)).toHaveLength(42)
    expect(monthCells(nov).filter(Boolean).pop()).toBe('2026-11-30')
    expect(monthCells(feb).slice(0, 3)).toEqual([null, '2027-02-01', '2027-02-02'])
    expect(monthCells(feb)).toHaveLength(42)
    expect(monthCells(leap).filter(Boolean).pop()).toBe('2028-02-29')
    expect(viewLabel(nov)).toBe('2026년 11월')
    expect(dayIndex('2026-02-30')).toBeNull()
    expect(dayIndex('2026-2-3')).toBeNull()
    expect(shortDay('2026-07-03')).toBe('26.07.03')
    expect(daySpan('2026-01-30', '2026-02-02')).toBe(4)
    expect(dayText(dayIndex('2026-12-31') as number)).toBe('2026-12-31')
  })

  it('counts quick ranges from today and stops at the bounds', () => {
    const q = (kind: string, length?: number, today = '2026-11-05', low = '2026-01-01', high = '2027-03-31') =>
      quickRange(kind, length, today, low, high)
    expect(q('ahead', 4)).toEqual({ start: '2026-11-05', end: '2026-12-02' })
    expect(q('back', 4)).toEqual({ start: '2026-10-09', end: '2026-11-05' })
    expect(q('month')).toEqual({ start: '2026-11-01', end: '2026-11-30' })
    expect(q('all')).toEqual({ start: '2026-01-01', end: '2027-03-31' })
    expect(q('clear')).toEqual({ start: null, end: null })
    expect(q('ahead', 26)).toEqual({ start: '2026-11-05', end: '2027-03-31' })
    expect(q('back', 12, '2026-01-10')).toEqual({ start: '2026-01-01', end: '2026-01-10' })
    expect(q('ahead', 4, '2028-01-01')).toBeNull()
    expect(q('ahead', 4, '')).toBeNull()
    expect(q('ahead', 0)).toBeNull()
  })

  it('locks quick days outside the bounds', () => {
    const q = (kind: string, high = '2027-12-31') => quickDay(kind, '2026-11-05', '2026-01-01', high)
    expect(q('today')).toEqual({ start: '2026-11-05', end: '2026-11-05' })
    expect(q('yesterday')).toEqual({ start: '2026-11-04', end: '2026-11-04' })
    expect(q('month_first')).toEqual({ start: '2026-11-01', end: '2026-11-01' })
    expect(q('next_month_first')).toEqual({ start: '2026-12-01', end: '2026-12-01' })
    expect(q('next_month_first', '2026-11-30')).toBeNull()
    expect(q('clear')).toEqual({ start: null, end: null })
    expect(q('nope')).toBeNull()
  })

  it('moves by day, week, month and year within the bounds', () => {
    const s = (day: string, key: string, shift = false) => stepDay(day, key, shift, '2025-01-01', '2030-12-31')
    expect({
      left: s('2026-11-01', 'ArrowLeft'),
      right: s('2026-11-30', 'ArrowRight'),
      up: s('2026-11-03', 'ArrowUp'),
      down: s('2026-11-28', 'ArrowDown'),
      pageUp: s('2026-03-31', 'PageUp'),
      pageDown: s('2026-01-31', 'PageDown'),
      yearUp: s('2028-02-29', 'PageUp', true),
      yearDown: s('2026-11-05', 'PageDown', true),
      home: s('2026-11-17', 'Home'),
      end: s('2026-11-17', 'End'),
      floor: s('2025-01-01', 'ArrowLeft'),
      ceiling: s('2030-12-20', 'PageDown'),
      other: s('2026-11-17', 'Tab'),
    }).toEqual({
      left: '2026-10-31',
      right: '2026-12-01',
      up: '2026-10-27',
      down: '2026-12-05',
      pageUp: '2026-02-28',
      pageDown: '2026-02-28',
      yearUp: '2027-02-28',
      yearDown: '2027-11-05',
      home: '2026-11-01',
      end: '2026-11-30',
      floor: '2025-01-01',
      ceiling: '2030-12-31',
      other: null,
    })
  })

  it('is ready to apply only a closed value that differs from now', () => {
    const now = { start: '2026-01-01', end: '2026-12-31' }
    const a = (draft: { start: string | null; end: string | null; anchor: string | null }, applied = now) =>
      applyState(draft, applied, '2025-01-01', '2030-12-31')
    expect(a({ start: '2026-03-01', end: '2026-03-01', anchor: '2026-03-01' })).toBe('pending')
    expect(a({ ...now, anchor: null })).toBe('same')
    expect(a({ start: '2026-01-01', end: '2026-06-30', anchor: null })).toBe('ready')
    expect(a({ start: '2024-12-31', end: '2026-12-31', anchor: null })).toBe('invalid')
    expect(a({ start: '2027-01-01', end: '2026-12-31', anchor: null })).toBe('invalid')
    expect(a({ start: '2026-01-01', end: null, anchor: null })).toBe('invalid')
    expect(a({ start: null, end: null, anchor: null })).toBe('ready')
    expect(a({ start: null, end: null, anchor: null }, { start: null, end: null } as never)).toBe('same')
    expect([
      viewHasDays(viewOf('2024-12-01') as number, '2025-01-01', '2030-12-31'),
      viewHasDays(viewOf('2025-01-01') as number, '2025-01-15', '2030-12-31'),
      viewHasDays(viewOf('2030-12-01') as number, '2025-01-01', '2030-12-01'),
      viewHasDays(viewOf('2031-01-01') as number, '2025-01-01', '2030-12-31'),
    ]).toEqual([false, true, true, false])
  })

  it('applies with enter again where the value was chosen', () => {
    const now = { start: '2026-01-01', end: '2026-12-31' }
    const closed = { start: '2026-02-01', end: '2026-02-20', anchor: null }
    const e = (draft: { start: string | null; end: string | null; anchor: string | null }, target: Parameters<typeof enterApplies>[2]) =>
      enterApplies(draft, now, target, '2025-01-01', '2030-12-31')
    const month = quickRange('month', null, '2026-11-05', '2025-01-01', '2030-12-31')
    const all = quickRange('all', null, '2026-11-05', '2025-01-01', '2030-12-31')
    expect({
      end: e(closed, { day: '2026-02-20' }),
      start: e(closed, { day: '2026-02-01' }),
      inside: e(closed, { day: '2026-02-10' }),
      outside: e(closed, { day: '2026-09-10' }),
      waiting: e({ ...closed, end: '2026-02-01', anchor: '2026-02-01' }, { day: '2026-02-01' }),
      same: e({ ...now, anchor: null }, { day: '2026-12-31' }),
      chip: e({ ...(month as { start: string; end: string }), anchor: null }, { range: month }),
      otherChip: e({ ...(month as { start: string; end: string }), anchor: null }, { range: all }),
      lockedChip: e({ ...(month as { start: string; end: string }), anchor: null }, { range: null }),
      clearChip: e({ start: null, end: null, anchor: null }, { range: { start: null, end: null } }),
      nothing: e(closed, null),
    }).toEqual({
      end: true,
      start: true,
      inside: false,
      outside: false,
      waiting: false,
      same: false,
      chip: true,
      otherChip: false,
      lockedChip: false,
      clearChip: true,
      nothing: false,
    })
  })

  it('reads the value text like the sidebar field', () => {
    expect(valueText('range', '2026-11-02', '2027-03-31')).toBe('26.11.02 → 27.03.31')
    expect(valueText('single', '2026-11-02', '2026-11-02')).toBe('26.11.02')
    expect(valueText('range', null, null)).toBe('')
    expect(valueText('range', '2026-11-02', null)).toBe('26.11.02 → —')
  })
})

describe('고를 수 있는 범위(지금 date_panel._limits · _shift_years)', () => {
  it('주지 않은 끝은 오늘 앞뒤 십 년 · 값이 그 밖이면 값까지 · 2월 29일은 없는 해에 28일', () => {
    expect(shiftYears('2024-02-29', 10)).toBe('2034-02-28')
    expect(shiftYears('2026-11-05', -10)).toBe('2016-11-05')
    expect(freeLimits([null, null], null, null, '2026-11-05')).toEqual(['2016-11-05', '2036-11-05'])
    expect(freeLimits(['2010-01-01', null], null, '2026-11-05', '2026-11-05')).toEqual(['2010-01-01', '2026-11-05'])
    expect(freeLimits([null, null], '2026-01-01', '2025-01-01', '2026-11-05')).toEqual(['2026-01-01', '2026-01-01'])
  })
})

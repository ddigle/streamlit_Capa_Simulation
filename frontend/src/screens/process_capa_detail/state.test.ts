// Purpose: 공정 Capa 상세 브라우저 값 — 주소 인자 읽기 · 창구 질의 짓기 · 구획 다시 펴기 · 달 넘기기 · 그림 누름 달.
import { describe, expect, it } from 'vitest'
import {
  askFromSearch,
  clampPercent,
  DEFAULT_UPEH,
  DEFAULT_VIEW,
  initialScroll,
  pressedMonth,
  reopened,
  SECTION_IDS,
  steppedMonth,
  toggledSection,
  viewSearch,
} from './state.ts'

describe('askFromSearch', () => {
  it('reads the current link words and keeps card values', () => {
    expect(askFromSearch('?process=Die%20Attach&month=202703&from=shortening&target=1.1&period=202611-202812&shortened=2&new=0&eq=x')).toEqual({
      process: 'Die Attach',
      month: 202703,
      entry: 'shortening',
      card: { target: '1.1', period: '202611-202812', shortened: '2', new: '0', eq: 'x' },
    })
  })
  it('is not a new road without a process or a month', () => {
    expect(askFromSearch('?theme=dark')).toBeNull()
    expect(askFromSearch('?month=202713')).toBeNull()
  })
})

describe('viewSearch', () => {
  const source = { revision: 'r1', period: [202611, 202812] as const }
  it('sends defaults as an empty view', () => {
    const params = viewSearch(source, null, DEFAULT_VIEW, DEFAULT_UPEH, 'light')
    expect(params.toString()).toBe('source=revision%3Ar1&from=202611&to=202812&theme=light')
  })
  it('carries the entry word apart from the period word', () => {
    const params = viewSearch(source, { process: 'P', month: 202701, entry: 'home', home: { h_rate: '1.05' } }, DEFAULT_VIEW, DEFAULT_UPEH, 'dark')
    expect(params.get('from')).toBe('202611')
    expect(params.get('entry')).toBe('home')
    expect(params.get('h_rate')).toBe('1.05')
    expect(params.get('theme')).toBe('dark')
  })
  it('sends collapsed sections, pickers, products and the UPEH trio', () => {
    const view = { ...DEFAULT_VIEW, opened: ['summary', 'units'], basis: 'schedule', unitsView: 'shortening', expand: true, split: '소요기준', products: ['A', 'B'], showAllUnits: true }
    const params = viewSearch(source, { process: 'P', keep: 202702 }, view, { percent: 200, start: 202612, end: 202703 }, 'light')
    expect(params.get('collapsed')).toBe('dynamic,downtime_effect,downtime')
    expect(params.get('basis')).toBe('schedule')
    expect(params.get('units_view')).toBe('shortening')
    expect(params.get('expand')).toBe('1')
    expect(params.get('split')).toBe('소요기준')
    expect(params.getAll('product')).toEqual(['A', 'B'])
    expect(params.get('show_all_units')).toBe('1')
    expect(params.get('upeh')).toBe('150')
    expect(params.get('upeh_from')).toBe('202612')
    expect(params.get('keep')).toBe('202702')
  })
})

describe('sections and months', () => {
  it('reopens only the entry section and keeps section order', () => {
    expect(reopened(['units'], 'summary')).toEqual(['summary', 'units'])
    expect(reopened(SECTION_IDS, 'units')).toBe(SECTION_IDS)
    expect(reopened(['units'], null)).toEqual(['units'])
  })
  it('toggles a chip in section order', () => {
    expect(toggledSection(SECTION_IDS, 'dynamic')).toEqual(['summary', 'downtime_effect', 'units', 'downtime'])
    expect(toggledSection(['units'], 'summary')).toEqual(['summary', 'units'])
  })
  it('steps months and stays at the ends', () => {
    expect(steppedMonth([1, 2, 3], 2, 1)).toBe(3)
    expect(steppedMonth([1, 2, 3], 3, 1)).toBe(3)
    expect(steppedMonth([1, 2, 3], 1, -1)).toBe(1)
  })
  it('opens with the month in the second column', () => {
    expect(initialScroll([1, 2, 3, 4], 3, 100)).toBe(100)
    expect(initialScroll([1, 2, 3, 4], 1, 100)).toBe(0)
    expect(initialScroll([1, 2], null, 100)).toBe(0)
  })
  it('reads the pressed month from the target bar customdata', () => {
    expect(pressedMonth([{ customdata: 'x' }, { customdata: [202703, 'rate', '풍선'] }], [202703])).toBe(202703)
    expect(pressedMonth([{ customdata: [202799, 'rate'] }], [202703])).toBeNull()
    expect(pressedMonth([{ customdata: [202703] }], [202703])).toBeNull()
  })
  it('clamps the percent like the current field', () => {
    expect(clampPercent(79)).toBe(80)
    expect(clampPercent(151)).toBe(150)
    expect(clampPercent(Number.NaN)).toBe(100)
  })
})

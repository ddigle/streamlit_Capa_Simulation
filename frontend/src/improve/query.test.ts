// Purpose: 시험 — 개선 화면 질의 짓기(기본 범위 31일 · 날짜 칸 끝 · 분류 없음 낱말 · 목록 「전체」 범위 · 지도 · 목록 · 보고 질의 낱말 차례)를 본다.
import { describe, expect, it } from 'vitest'
import { dayIndex } from '../ui/stlike/dateRange.ts'
import { ALL_RANGE, cardsQuery, catWord, dayBounds, DEFAULT_DAYS, followRange, mapQuery, NO_CATEGORY, reportQuery, type CardsFilter } from './query.ts'

const words = (query: string) => [...new URLSearchParams(query).entries()]

describe('기본 범위 · 날짜 칸 끝', () => {
  it('보는 날까지 기본 범위는 양 끝 포함 31일이다', () => {
    const range = followRange('2026-03-01')
    expect(range).toEqual({ start: '2026-01-30', end: '2026-03-01' })
    expect(dayIndex(range.end)! - dayIndex(range.start)! + 1).toBe(DEFAULT_DAYS + 1)
  })

  it('날 꼴이 아니면 빈 범위다', () => {
    expect(followRange('2026-02-30')).toEqual({ start: null, end: null })
    expect(followRange('')).toEqual({ start: null, end: null })
  })

  it('날짜 칸 앞 끝은 기준 해 − 10 의 1월 1일, 뒤 끝은 기준 날이다', () => {
    expect(dayBounds('2026-12-18')).toEqual({ min: '2016-01-01', max: '2026-12-18' })
  })

  it('분류 없음은 none 낱말이다', () => {
    expect(NO_CATEGORY).toBe('none')
    expect(catWord(null)).toBe('none')
    expect(catWord(7)).toBe('7')
  })
})

describe('지도 질의', () => {
  it('차례는 asof · from · to · cats(되풀이) · state · theme 이다', () => {
    const query = mapQuery(
      { asof: '2026-03-01', range: { start: '2026-02-01', end: '2026-03-01' }, cats: [2, null], state: 'doing' },
      'dark',
    )
    expect(words(query)).toEqual([
      ['asof', '2026-03-01'],
      ['from', '2026-02-01'],
      ['to', '2026-03-01'],
      ['cats', '2'],
      ['cats', 'none'],
      ['state', 'doing'],
      ['theme', 'dark'],
    ])
  })

  it('보는 날을 따라가면(range null) 범위를 싣지 않고, 밝은 테마는 theme 을 싣지 않는다', () => {
    expect(mapQuery({ asof: null, range: null, cats: [], state: null }, 'light')).toBe('')
  })
})

describe('목록 질의', () => {
  const base: CardsFilter = { range: null, all: false, floors: [], cats: [], state: null, q: '', hidden: false }

  it('차례는 from · to · floor(되풀이) · cats(되풀이) · state · q · hidden 이다', () => {
    const query = cardsQuery({
      range: { start: '2026-01-01', end: '2026-01-31' },
      all: false,
      floors: ['C1-1F', 'C2-3F'],
      cats: [null, 4],
      state: 'done',
      q: '  DEMO 낱말 ',
      hidden: true,
    })
    expect(words(query)).toEqual([
      ['from', '2026-01-01'],
      ['to', '2026-01-31'],
      ['floor', 'C1-1F'],
      ['floor', 'C2-3F'],
      ['cats', 'none'],
      ['cats', '4'],
      ['state', 'done'],
      ['q', 'DEMO 낱말'],
      ['hidden', '1'],
    ])
  })

  it('「전체」 는 range=all 하나이고 범위 낱말을 싣지 않는다', () => {
    const query = cardsQuery({ ...base, all: true, range: { start: '2026-01-01', end: '2026-01-31' } })
    expect(words(query)).toEqual([['range', ALL_RANGE]])
    expect(ALL_RANGE).toBe('all')
  })

  it('처음 값(서버 기본)은 빈 질의, 빈칸뿐인 검색어는 싣지 않는다', () => {
    expect(cardsQuery({ ...base, q: '   ' })).toBe('')
  })
})

describe('보고 질의', () => {
  it('차례는 from · to · floor(되풀이) · cats(되풀이)이고 빈 끝 · 빈 조건은 싣지 않는다(서버 기본)', () => {
    expect(words(reportQuery({ range: { start: '2026-11-18', end: '2026-12-18' }, floors: ['C1-1F', 'C1-2F'], cats: [2, null] }))).toEqual([
      ['from', '2026-11-18'],
      ['to', '2026-12-18'],
      ['floor', 'C1-1F'],
      ['floor', 'C1-2F'],
      ['cats', '2'],
      ['cats', NO_CATEGORY],
    ])
    expect(reportQuery({ range: { start: null, end: null }, floors: [], cats: [] })).toBe('')
    expect(words(reportQuery({ range: { start: null, end: '2026-12-31' }, floors: [], cats: [] }))).toEqual([['to', '2026-12-31']])
  })
})

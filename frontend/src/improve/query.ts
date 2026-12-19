// Purpose: 개선 화면 창구 질의 짓기 — 지도 · 목록 · 보고 질의 낱말과 차례, 보는 날까지 기본 범위, 날짜 칸 끝을 한 곳에서 짓는다.
// 질의의 여럿 값(분류 · 층)은 낱말을 되풀이한다(cats=1&cats=none — 서버가 getlist 로 읽는다). 주소 링크(link.ts)는 쉼표로 잇는 한 낱말이라 꼴이 다르다.
import { dayIndex, dayText, type DayRange } from '../ui/stlike/dateRange.ts'
import type { ImproveState } from './types.ts'

/** 기본 범위 날 수 — (보는 날 − DEFAULT_DAYS, 보는 날), 양 끝 포함(서버 services/improve_range.DEFAULT_DAYS 와 같다). */
export const DEFAULT_DAYS = 30
/** 날짜 칸 앞 끝 — 기준 해 − RANGE_YEARS 의 1월 1일. */
export const RANGE_YEARS = 10
/** 같은 범위인가(양 끝). */
export function sameRange(a: DayRange, b: DayRange): boolean {
  return a.start === b.start && a.end === b.end
}

/** 분류 없음의 질의 낱말(서버 improve_views.NO_CATEGORY). */
export const NO_CATEGORY = 'none'
/** 목록 범위 「전체」 의 질의 값(서버 improve_views.ALL_RANGE). */
export const ALL_RANGE = 'all'

export type MapFilter = {
  /** null = 오늘(서버 문맥). */
  asof: string | null
  /** null = 보는 날을 따라감(질의에 from · to 를 싣지 않음 — 서버 기본). */
  range: DayRange | null
  cats: (number | null)[]
  state: ImproveState | null
}
export type CardsFilter = {
  /** null 은 질의에 범위를 싣지 않음 = 서버 기본(오늘까지). */
  range: DayRange | null
  /** 참이면 range=all(범위 없음). */
  all: boolean
  floors: string[]
  cats: (number | null)[]
  state: ImproveState | null
  q: string
  hidden: boolean
}

/** 보는 날까지 기본 범위 — (asof − DEFAULT_DAYS, asof), 양 끝 포함(서버 default_range 와 같은 셈). 날 꼴이 아니면 빈 범위. */
export function followRange(asof: string): DayRange {
  const day = dayIndex(asof)
  if (day === null) return { start: null, end: null }
  return { start: dayText(day - DEFAULT_DAYS), end: dayText(day) }
}

/** 브라우저 날짜 — 서버 오늘(meta.today)을 받기 전 날짜 칸 끝 · 칩만(첫 답이 오면 서버 날로 바뀐다). */
export function localDay(now: Date = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}

/** 날짜 칸 끝 — min = (해 − RANGE_YEARS)-01-01, max = anchor. */
export function dayBounds(anchor: string): { min: string; max: string } {
  const year = Number(anchor.slice(0, 4)) - RANGE_YEARS
  return { min: `${String(year).padStart(4, '0')}-01-01`, max: anchor }
}

/** 분류 값 → 질의 낱말 — null 은 'none'. */
export function catWord(cat: number | null): string {
  return cat === null ? NO_CATEGORY : String(cat)
}

function setRange(query: URLSearchParams, range: DayRange | null): void {
  if (range?.start) query.set('from', range.start)
  if (range?.end) query.set('to', range.end)
}

function appendCats(query: URLSearchParams, cats: readonly (number | null)[]): void {
  for (const cat of cats) query.append('cats', catWord(cat))
}

/** 개선 지도 질의(R15 · R16) — 차례 asof · from · to · cats(여럿) · state · theme. theme 은 어두운 테마일 때만 싣는다. */
export function mapQuery(filter: MapFilter, theme: 'light' | 'dark'): string {
  const query = new URLSearchParams()
  if (filter.asof) query.set('asof', filter.asof)
  setRange(query, filter.range)
  appendCats(query, filter.cats)
  if (filter.state) query.set('state', filter.state)
  if (theme === 'dark') query.set('theme', 'dark')
  return query.toString()
}

/** 카드 목록 질의(R17 · R18) — 차례 from · to | range=all · floor(여럿) · cats(여럿) · state · q · hidden=1. */
export function cardsQuery(filter: CardsFilter): string {
  const query = new URLSearchParams()
  if (filter.all) query.set('range', ALL_RANGE)
  else setRange(query, filter.range)
  for (const floor of filter.floors) query.append('floor', floor)
  appendCats(query, filter.cats)
  if (filter.state) query.set('state', filter.state)
  const words = filter.q.trim()
  if (words) query.set('q', words)
  if (filter.hidden) query.set('hidden', '1')
  return query.toString()
}

/** 개선 보고 질의(R20 · R21) — 차례 from · to · floor(여럿) · cats(여럿). 빈 끝은 싣지 않는다(서버 기본 — 끝은 오늘, 시작은 보는 날까지 기본 범위). */
export function reportQuery(args: { range: DayRange; floors: string[]; cats: (number | null)[] }): string {
  const query = new URLSearchParams()
  setRange(query, args.range)
  for (const floor of args.floors) query.append('floor', floor)
  appendCats(query, args.cats)
  return query.toString()
}

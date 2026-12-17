// Purpose: 카드 목록 조건 값(순수) — 처음 조건(서버 기본 범위 · 나머지 모두), 등급 밖 「숨긴 카드」 를 걷은 질의 조건, 범위 같음 판정, 줄 → 개선 지도 링크 값.
import type { MapLink } from '../../improve/link.ts'
import type { CardsFilter } from '../../improve/query.ts'
import type { ImproveListRow } from '../../improve/types.ts'
import type { DayRange } from '../../ui/stlike/dateRange.ts'

/** 찾기 글 상한 — 서버 improve_views.QUERY_MAX(= 제목 상한 80)와 같다. */
export const QUERY_MAX = 80

/** 처음 조건 — 범위는 서버 기본(오늘까지 DEFAULT_DAYS 일), 층 · 분류 · 상태 · 찾기는 모두, 숨긴 카드 끔. */
export const FIRST_FILTER: CardsFilter = { range: null, all: false, floors: [], cats: [], state: null, q: '', hidden: false }

export function sameRange(a: DayRange, b: DayRange): boolean {
  return a.start === b.start && a.end === b.end
}

/** 질의에 실을 조건 — 「숨긴 카드」 는 관리자(can.manage)일 때만 싣는다(아니면 서버가 403 · 감사 줄). 찾기는 앞뒤 빈칸을 걷고 상한까지. */
export function queryFilter(filter: CardsFilter, manage: boolean): CardsFilter {
  return { ...filter, hidden: filter.hidden && manage, q: [...filter.q.trim()].slice(0, QUERY_MAX).join('') }
}

/** 목록 줄 → 개선 지도 주소 값 — 그 층 · 그 카드 · 지금 범위(전체 · 서버 기본이면 null — 지도가 보는 날을 따라감) · 지금 분류. */
export function linkOf(row: ImproveListRow, filter: CardsFilter): MapLink {
  return { floor: row.floor, card: row.no, range: filter.all ? null : filter.range, cats: [...filter.cats] }
}

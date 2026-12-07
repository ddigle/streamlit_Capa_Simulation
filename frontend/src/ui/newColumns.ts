// Purpose: 다시 읽는 동안 새로 생길 달 열 — 화면이 아는 조건(조회기간 → 달 목록)과 앞 답의 열을 견줘, 앞 답 달 범위 밖으로 늘어나는 달만 고른다(grid-04 reload-look (가)).
// 뼈대 칸은 이 목록으로만 선다 — 앞 답에 있던 칸은 ui/stale 흐림 그대로(이 파일은 흐림을 다루지 않는다). 주차 열(YY-W## — 월요일 시작 ISO
// 주차, 조회기간 첫날 ~ 끝날과 겹치는 주 — services/iso_week_calendar 와 같은 셈)도 같은 꼴. 앞 답 열이 달 · 주차가 아니면 빈 목록이다. 앞 답
// 범위 안의 빈 열(자료가 없는 달)은 늘어난 열이 아니라 뼈대를 세우지 않는다.
import { QueryClientContext } from '@tanstack/react-query'
import { useCallback, useContext, useSyncExternalStore } from 'react'

const MONTH = /^\d{6}$/
const WEEK = /^\d{2}-W\d{2}$/
const DAY_MS = 86_400_000

/** 조회기간(YYYYMM 수 둘) → 그 사이 달 목록(YYYYMM 글, 차례대로). 기간이 없거나 뒤집혔으면 빈 목록. */
export function periodMonths(period: readonly [number, number] | null | undefined): string[] {
  if (!period) return []
  const [from, to] = period
  if (!Number.isFinite(from) || !Number.isFinite(to) || from > to) return []
  const out: string[] = []
  let year = Math.floor(from / 100)
  let month = from % 100
  for (let guard = 0; guard < 1200; guard += 1) {
    const value = year * 100 + month
    if (value > to) break
    out.push(String(value))
    month += 1
    if (month > 12) {
      month = 1
      year += 1
    }
  }
  return out
}

/**
 * 다시 받는 동안 새로 생길 달 열 — `present` 는 앞 답의 달 열(이름), `period` 는 지금 조회기간. 받는 중이 아니면 빈 목록. 앞 답 달 범위
 * [처음, 끝] 밖의 기간 달만, 기간 차례대로.
 */
export function newMonthColumns(present: readonly string[], period: readonly [number, number] | null | undefined, fetching: boolean): string[] {
  if (!fetching || !present.length || !present.every((name) => MONTH.test(name))) return []
  const sorted = [...present].sort()
  const first = sorted[0] as string
  const last = sorted[sorted.length - 1] as string
  return periodMonths(period).filter((name) => name < first || name > last)
}

/** ISO 주차 글(YY-W##) — 그 날(UTC 자정)이 든 주. */
export function isoWeekLabel(day: Date): string {
  const weekday = (day.getUTCDay() + 6) % 7
  const thursday = new Date(day.getTime() + (3 - weekday) * DAY_MS)
  const year = thursday.getUTCFullYear()
  const week = 1 + Math.floor((thursday.getTime() - Date.UTC(year, 0, 1)) / (7 * DAY_MS))
  return `${String(year % 100).padStart(2, '0')}-W${String(week).padStart(2, '0')}`
}

/** 조회기간 → 그 첫날 ~ 끝날과 겹치는 월요일 시작 주차 목록(차례대로). */
export function periodWeeks(period: readonly [number, number] | null | undefined): string[] {
  const months = periodMonths(period)
  if (!months.length) return []
  const first = months[0] as string
  const last = months[months.length - 1] as string
  const start = Date.UTC(Number(first.slice(0, 4)), Number(first.slice(4, 6)) - 1, 1)
  const end = Date.UTC(Number(last.slice(0, 4)), Number(last.slice(4, 6)), 0)
  const monday = start - ((new Date(start).getUTCDay() + 6) % 7) * DAY_MS
  const out: string[] = []
  for (let at = monday; at <= end; at += 7 * DAY_MS) out.push(isoWeekLabel(new Date(at)))
  return out
}

/** 주차 열 판 — 앞 답 주차 범위 밖으로 늘어나는 기간 주차만(받는 중일 때만). */
export function newWeekColumns(present: readonly string[], period: readonly [number, number] | null | undefined, fetching: boolean): string[] {
  if (!fetching || !present.length || !present.every((name) => WEEK.test(name))) return []
  const sorted = [...present].sort()
  const first = sorted[0] as string
  const last = sorted[sorted.length - 1] as string
  return periodWeeks(period).filter((name) => name < first || name > last)
}

/** 새 달 열 이름 → 화면 머리 글(YY.MM — 지금 month_label 꼴). 뼈대 머리는 글 없이 막대지만 접근성 이름으로 쓴다. */
export function monthText(name: string): string {
  return MONTH.test(name) ? `${name.slice(2, 4)}.${name.slice(4, 6)}` : name
}

const NO_SUBSCRIBE = () => () => {}

/**
 * 그 화면 창구(질의 열쇠 첫 칸 = 화면 id)가 받는 중인가 — useIsFetching 과 같은 셈이되, 질의 공급자가 없는 자리(부품 시험)에서는 받는 중이
 * 아님으로 읽는다(그 표는 공급자 없이도 그려진다).
 */
export function useScreenFetching(screen: string): boolean {
  const client = useContext(QueryClientContext)
  const subscribe = useCallback((listener: () => void) => (client ? client.getQueryCache().subscribe(listener) : NO_SUBSCRIBE()), [client])
  return useSyncExternalStore(subscribe, () => (client ? client.isFetching({ queryKey: [screen] }) > 0 : false))
}

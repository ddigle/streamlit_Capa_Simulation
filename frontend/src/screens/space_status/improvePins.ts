// Purpose: Space 현황 3D 개선 카드 핀 부르기 — `/improve/pins`(R19) 질의 짓기 · react-query 열쇠 · 켰을 때만 묻는 훅, 답을 3D 칸이 받는 꼴(가정 잠김 · 핀 · 분류 · 저장 상태)로 가르고 켜기 전 가정 잠김을 층 보기 data 로 읽는다.
// 질의는 보는 날(asof — 없으면 서버 오늘)과 범위(없으면 보는 날까지 기본 범위 — 질의에 싣지 않음)만 싣는다. 열쇠에 설비 시나리오 쌍을 넣어 쌍이 바뀌면(가정 배치 ↔ 공통)
// 다시 묻는다. 같은 층 안에서 다시 묻는 동안은 앞 답을 쥐고, 층이 바뀌면 앞 층 핀을 비추지 않는다.
import { useQuery } from '@tanstack/react-query'
import { fetchAnswer, type WriteAnswer } from '../../api/write.ts'
import { IMPROVE_KEY } from '../../improve/api.ts'
import { followRange } from '../../improve/query.ts'
import type { ImproveCategory, ImprovePin, ImprovePins, ImproveStore } from '../../improve/types.ts'
import type { DayRange } from '../../ui/stlike/dateRange.ts'

export type PinsAnswer = WriteAnswer<ImprovePins>

/** 가정 배치 잠김 까닭 — 서버 api/improve_views.LOCKED_TEXT 와 같다(tests/test_improve_front_constants.py 맞댐). 켜기 전(핀을 묻기 전)에 잠글 때 쓴다. */
export const LOCKED_TEXT = '가정 배치에서는 개선 카드를 보이지 않습니다'

/** 층 보기 data 가 가정 배치인가 — 인쇄 칸 표지(print.assumption — 핀 답의 locked 와 같은 요청 쌍 · 같은 세션)로 켜기 전에 안다. */
export function islandAssumed(data: Record<string, unknown> | null | undefined): boolean {
  const print = data?.['print']
  return print !== null && typeof print === 'object' && (print as Record<string, unknown>)['assumption'] === true
}
/** 설비 시나리오 쌍(앱 값) — 열쇠에만 싣는다(서버는 요청 머리로 읽음). */
export type PinsPair = { scenario: string; revision: string | null } | null

/** 핀 질의 — 차례 asof · from · to. 범위가 없거나 한 끝이라도 비면 범위를 싣지 않는다(서버 기본 = 보는 날까지 30일). */
export function pinsQuery(ask: { asof: string | null; range: DayRange | null }): string {
  const query = new URLSearchParams()
  if (ask.asof) query.set('asof', ask.asof)
  if (ask.range?.start && ask.range.end) {
    query.set('from', ask.range.start)
    query.set('to', ask.range.end)
  }
  return query.toString()
}

/** 적용한 범위 — 보는 날까지 기본 범위와 같으면 따라감(null — 보는 날을 옮겨도 따라감), 아니면 멈춘 범위(개선 지도와 같은 셈). */
export function pinsRangeAfter(range: DayRange, asof: string): DayRange | null {
  const follow = followRange(asof)
  return range.start === follow.start && range.end === follow.end ? null : range
}

export function readPins(floor: string, query: string): Promise<PinsAnswer> {
  const floorQuery = new URLSearchParams({ floor }).toString()
  return fetchAnswer(`/improve/pins?${query ? `${floorQuery}&${query}` : floorQuery}`)
}

export function pinsKey(floor: string, query: string, pair: PinsPair) {
  return [...IMPROVE_KEY, 'pins', floor, query, pair?.scenario ?? '', pair?.revision ?? ''] as const
}

/** 켰을 때만(floor 가 있을 때) 묻는다. */
export function usePins(floor: string | null, query: string, pair: PinsPair) {
  return useQuery({
    queryKey: pinsKey(floor ?? '', query, pair),
    queryFn: () => readPins(floor ?? '', query),
    enabled: floor !== null,
    placeholderData: (previous: PinsAnswer | undefined) => (previous?.ok && previous.data.floor === floor ? previous : undefined),
    staleTime: 30_000,
  })
}

/** 3D 칸이 받는 핀 꼴 — 잠김(가정 배치 까닭) · 핀 · 분류 · 저장 상태 · 답이 적은 보는 날 · 범위. 답이 없거나 거절이면 빈 꼴(잠김 없음). */
export type PinsShown = {
  locked: string | null
  pins: ImprovePin[]
  categories: ImproveCategory[]
  store: ImproveStore | null
  echo: { asof: string; from: string; to: string } | null
}

const NONE: PinsShown = { locked: null, pins: [], categories: [], store: null, echo: null }

export function pinsShown(answer: PinsAnswer | undefined): PinsShown {
  if (!answer?.ok) return NONE
  const data = answer.data
  return {
    locked: data.locked?.why ?? null,
    pins: data.locked ? [] : data.pins,
    categories: data.categories,
    store: data.store,
    echo: { asof: data.asof, from: data.from, to: data.to },
  }
}

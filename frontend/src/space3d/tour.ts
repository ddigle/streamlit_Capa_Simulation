// Purpose: 3D 점검 순회의 순수 셈 — 고른 설비로 차례를 짓고, 장면에 있는 것만 건너뛰며 다음 · 앞 차례 · 띠 값 · 큰 지도에 찍을 번호를 낸다.
// 차례는 받은 목록 그대로이고 시작 때 이름을 함께 쥔다 — 같은 층 새 답에서 빠진 설비도 차례 · 띠 · 풍선에 이름이 남고, 다시 생기면 그대로 다시 든다.
// 첫 · 마지막에서 돌지 않는다(null).
import type { UnitBox } from './types.ts'
import { unitName } from './unitFind.ts'

/** 순회 하나 — 설비 id 차례 · 그 이름 · 지금 차례(0 부터). */
export type Tour = { readonly ids: readonly string[]; readonly names: readonly string[]; readonly at: number }

/** 큰 지도에 찍을 차례 번호 하나(1 부터). */
export type TourMark = { id: string; n: number; current: boolean }

/** 순회로 삼는 가장 적은 대수. */
export const TOUR_MIN = 2
/** 큰 지도에서 짧은 변이 이보다 작게(px) 그려진 설비에는 지금 차례가 아닌 번호를 찍지 않는다. */
export const TOUR_DOT_MIN_PX = 12

/** 장면에 있는 설비 id. */
export function presentIds(units: readonly Pick<UnitBox, 'id'>[]): Set<string> {
  return new Set(units.map((unit) => unit.id))
}

/** 받은 차례 그대로 새 순회(첫 차례부터) — 거듭된 id 는 한 번만, 두 대 미만이면 null. */
export function makeTour(units: readonly UnitBox[]): Tour | null {
  const names = new Map<string, string>()
  for (const unit of units) if (!names.has(unit.id)) names.set(unit.id, unitName(unit))
  return names.size < TOUR_MIN ? null : { ids: [...names.keys()], names: [...names.values()], at: 0 }
}

/** 지금 차례에서 dir 쪽으로 처음 만나는, 장면에 있는 차례 — 없으면 null. */
export function tourStep(tour: Tour, present: ReadonlySet<string>, dir: 1 | -1): number | null {
  for (let index = tour.at + dir; index >= 0 && index < tour.ids.length; index += dir) {
    if (present.has(tour.ids[index] ?? '')) return index
  }
  return null
}

/** 순회 띠 값 — 몇 번째(n) / 모두(m) · 지금 차례 설비와 그것이 장면에 없는가(gone) · 없는 설비 이름들(모두 missing · 지금 차례 앞 before · 뒤 after) · 앞 · 다음으로 갈 수
 * 있는가. */
export type TourView = {
  n: number
  m: number
  id: string
  name: string
  gone: boolean
  missing: string[]
  before: string[]
  after: string[]
  canPrev: boolean
  canNext: boolean
}

export function tourView(tour: Tour, present: ReadonlySet<string>): TourView {
  const id = tour.ids[tour.at] ?? ''
  const lost = (from: number, to: number) => tour.names.filter((_name, index) => index >= from && index < to && !present.has(tour.ids[index] ?? ''))
  return {
    n: tour.at + 1,
    m: tour.ids.length,
    id,
    name: tour.names[tour.at] ?? id,
    gone: !present.has(id),
    missing: lost(0, tour.ids.length),
    before: lost(0, tour.at),
    after: lost(tour.at + 1, tour.ids.length),
    canPrev: tourStep(tour, present, -1) !== null,
    canNext: tourStep(tour, present, 1) !== null,
  }
}

/** 큰 지도에 찍을 차례 번호 — 장면에 있는 설비만. */
export function tourMarks(tour: Tour, present: ReadonlySet<string>): TourMark[] {
  return tour.ids.map((id, index) => ({ id, n: index + 1, current: index === tour.at })).filter((mark) => present.has(mark.id))
}

/** 번호 동그라미 하나 — 가운데(x, y) · 둘레까지 든 반지름 r · 그 설비가 그려진 짧은 변 short(모두 px). */
export type TourDot = { mark: TourMark; x: number; y: number; r: number; short: number }

/** 지도에 그려진 글자리 하나(px) — 설비 이름 · 통로 표. */
export type TextBox = { left: number; top: number; w: number; h: number }

/** 반지름 r 동그라미를 감싼 사각이 글자리와 겹치는 넓이(px²). */
function overlap(at: { x: number; y: number; r: number }, box: TextBox): number {
  const w = Math.min(at.x + at.r, box.left + box.w) - Math.max(at.x - at.r, box.left)
  const h = Math.min(at.y + at.r, box.top + box.h) - Math.max(at.y - at.r, box.top)
  return w > 0 && h > 0 ? w * h : 0
}

/**
 * 지금 차례 동그라미의 가운데 — 설비(unit, px)의 왼쪽 위 모서리. 통로 표(tags)는 번호 위에 그려지므로, 표가 그 자리를 덮으면 네 모서리 가운데 가장
 * 덜 덮이는 곳으로 비킨다. 동그라미는 지도(size) 안에 든다.
 */
export function tourSpot(unit: TextBox, r: number, size: { w: number; h: number }, tags: readonly TextBox[]): { x: number; y: number } {
  const keep = (value: number, max: number) => Math.min(Math.max(r, value), Math.max(r, max - r))
  const corner = (x: number, y: number) => {
    const at = { x: keep(x, size.w), y: keep(y, size.h) }
    return { ...at, hidden: tags.reduce((sum, tag) => sum + overlap({ ...at, r }, tag), 0) }
  }
  const right = unit.left + unit.w
  const low = unit.top + unit.h
  const best = [corner(right, unit.top), corner(unit.left, low), corner(right, low)].reduce(
    (held, next) => (next.hidden < held.hidden ? next : held),
    corner(unit.left, unit.top),
  )
  return { x: best.x, y: best.y }
}

/**
 * 찍을 동그라미만 — 지금 차례는 늘 찍고 맨 끝에 둔다(위에 그려짐). 나머지는 설비가 짧은 변 TOUR_DOT_MIN_PX 이상으로 그려지고, 동그라미를 감싼
 * 사각이 지도에 그려진 글자리(texts — 제 설비 · 이웃 설비의 이름, 통로 표)와 하나도 겹치지 않을 때만(UI-ACC-04).
 */
export function tourDots(dots: readonly TourDot[], texts: readonly TextBox[]): TourDot[] {
  const covers = (dot: TourDot) => texts.some((box) => overlap(dot, box) > 0)
  const rest = dots.filter((dot) => !dot.mark.current && dot.short >= TOUR_DOT_MIN_PX && !covers(dot))
  return [...rest, ...dots.filter((dot) => dot.mark.current)]
}

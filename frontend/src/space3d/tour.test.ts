// Purpose: 시험 — 3D 점검 순회 셈(tour.ts): 차례 짓기 · 있는 것만 건너뛰는 앞 · 다음 · 띠 값과 없는 설비 · 번호 설비로 맞춤 · 큰 지도 번호 고르기.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { makeTour, presentIds, tourDots, TOUR_DOT_MIN_PX, TOUR_MIN, tourMarks, tourSpot, tourStep, tourView, type Tour, type TourDot } from './tour.ts'
import type { UnitBox } from './types.ts'

function unit(id: string, label = id): UnitBox {
  const tokens = TOKENS.palettes.light
  return {
    id,
    label,
    rect: { x: 0, y: 0, w: 2, h: 2 },
    height: 2.4,
    fill: tokens.SPACE_UNIT_DEFAULT_FILL,
    ink: tokens.SPACE_UNIT_DEFAULT_INK,
    paint: 'default',
    dim: false,
    marks: [],
    sign: null,
    live: null,
    stage: '가용',
    detail: '',
    storage: false,
    pre: false,
    exitPlan: false,
    legend: null,
    facts: [],
    lead: [],
  }
}

const tour = (at: number): Tour => ({ ids: ['A', 'B', 'C', 'D'], names: ['가', '나', '다', '라'], at })
const ALL = new Set(['A', 'B', 'C', 'D'])

describe('3D 점검 순회 셈', () => {
  it('지금 차례 번호는 설비 왼쪽 위 모서리이되, 통로 표가 덮으면 덜 덮이는 모서리로 비키고 지도 밖으로 나가지 않는다', () => {
    const size = { w: 400, h: 300 }
    const box = { left: 100, top: 100, w: 60, h: 40 }
    const tag = (left: number, top: number, w: number, h: number) => ({ left, top, w, h })
    expect(tourSpot(box, 9, size, [])).toEqual({ x: 100, y: 100 })
    expect(tourSpot(box, 9, size, [tag(0, 0, 91, 300)])).toEqual({ x: 100, y: 100 })
    expect(tourSpot(box, 9, size, [tag(60, 90, 60, 17)])).toEqual({ x: 160, y: 100 })
    expect(tourSpot(box, 9, size, [tag(60, 90, 160, 17)])).toEqual({ x: 100, y: 140 })
    // 네 모서리가 다 걸리면 가장 덜 덮이는 곳.
    expect(tourSpot({ ...box, h: 9 }, 9, size, [tag(60, 90, 160, 17)])).toEqual({ x: 100, y: 109 })
    expect(tourSpot({ left: 0, top: 0, w: 60, h: 40 }, 9, size, [])).toEqual({ x: 9, y: 9 })
    expect(tourSpot({ left: 340, top: 260, w: 60, h: 40 }, 9, size, [tag(300, 240, 80, 30)])).toEqual({ x: 391, y: 260 })
  })

  it('받은 차례를 그대로 지키고 거듭된 설비는 한 번만 넣으며, 첫 차례에서 시작한다 — 두 대가 안 되면 순회가 아니다', () => {
    expect(makeTour([unit('B', '둘'), unit('A', ''), unit('B', '둘'), unit('C')])).toEqual({ ids: ['B', 'A', 'C'], names: ['둘', 'A', 'C'], at: 0 })
    expect(makeTour([])).toBeNull()
    expect(makeTour([unit('A'), unit('A')])).toBeNull()
    expect(makeTour([unit('A'), unit('B')])?.ids).toHaveLength(TOUR_MIN)
  })

  it('앞 · 다음은 장면에 있는 설비만 밟고, 끝에서 처음으로 돌지 않는다', () => {
    const present = new Set(['A', 'C', 'D'])
    expect(tourStep(tour(0), present, 1)).toBe(2)
    expect(tourStep(tour(2), present, -1)).toBe(0)
    expect(tourStep(tour(3), present, 1)).toBeNull()
    expect(tourStep(tour(0), present, -1)).toBeNull()
    // 지금 차례 설비가 없어도 그 자리에서 앞뒤를 찾는다.
    expect(tourStep(tour(1), present, 1)).toBe(2)
    expect(tourStep(tour(1), present, -1)).toBe(0)
    expect(tourStep(tour(1), new Set(), 1)).toBeNull()
    expect(presentIds([unit('A'), unit('C')])).toEqual(new Set(['A', 'C']))
  })

  it('띠 값 — 숫자는 고른 차례 그대로이고, 없는 설비 이름을 따로(모두 · 지금 차례 앞 · 뒤) 내며, 앞 · 다음은 있는 설비가 있을 때만 켠다', () => {
    expect(tourView(tour(2), ALL)).toEqual({ n: 3, m: 4, id: 'C', name: '다', gone: false, missing: [], before: [], after: [], canPrev: true, canNext: true })
    expect(tourView(tour(2), new Set(['A', 'C']))).toMatchObject({ n: 3, m: 4, missing: ['나', '라'], before: ['나'], after: ['라'], canPrev: true, canNext: false })
    expect(tourView(tour(0), ALL)).toMatchObject({ canPrev: false, canNext: true })
    expect(tourView(tour(3), ALL)).toMatchObject({ canPrev: true, canNext: false })
    expect(tourView(tour(1), new Set())).toMatchObject({ n: 2, gone: true, missing: ['가', '나', '다', '라'], before: ['가'], after: ['다', '라'], canPrev: false, canNext: false })
  })

  it('지금 차례 설비가 빠지면 차례 수는 그대로 두고 없음으로 알리며, 다시 생기면 그대로 다시 든다', () => {
    expect(tourView(tour(1), new Set(['A', 'C', 'D']))).toEqual({ n: 2, m: 4, id: 'B', name: '나', gone: true, missing: ['나'], before: [], after: [], canPrev: true, canNext: true })
    expect(tourView(tour(1), ALL)).toMatchObject({ n: 2, gone: false, missing: [] })
  })

  it('큰 지도 번호는 있는 설비만 고른 차례 번호로 내고, 지금 차례 하나만 짚는다', () => {
    expect(tourMarks(tour(2), new Set(['A', 'C', 'D']))).toEqual([
      { id: 'A', n: 1, current: false },
      { id: 'C', n: 3, current: true },
      { id: 'D', n: 4, current: false },
    ])
    expect(tourMarks(tour(1), new Set(['A'])).some((mark) => mark.current)).toBe(false)
  })

  it('작게 그려진 설비와 이름(제 설비 · 이웃)을 덮는 자리에는 지금 차례 번호만 찍고, 지금 차례를 맨 끝에 둔다', () => {
    const dot = (n: number, x: number, short: number, current = false): TourDot => ({ mark: { id: `U${n}`, n, current }, x, y: 50, r: 9, short })
    const shown = (dots: TourDot[], names: { left: number; top: number; w: number; h: number }[] = []) => tourDots(dots, names).map((item) => item.mark.n)
    const line = (left: number, w = 60) => ({ left, top: 45, w, h: 11 })
    expect(shown([dot(1, 100, 40, true), dot(2, 200, 40), dot(3, 300, 40)])).toEqual([2, 3, 1])
    expect(shown([dot(1, 100, TOUR_DOT_MIN_PX - 0.1), dot(2, 200, TOUR_DOT_MIN_PX), dot(3, 300, 4, true)])).toEqual([2, 3])
    // 제 이름 · 이웃 이름 어느 쪽을 덮어도 찍지 않는다. 글자리에 닿기만 한 것은 덮은 것이 아니다.
    expect(shown([dot(1, 100, 40), dot(2, 200, 40), dot(3, 300, 40)], [line(105), line(135)])).toEqual([3])
    expect(shown([dot(1, 100, 40), dot(2, 200, 40)], [line(109)])).toEqual([1, 2])
    expect(shown([dot(1, 100, 40, true)], [line(90)])).toEqual([1])
    // 이름이 그려지지 않은 설비는 짧은 변만 본다.
    expect(shown([dot(1, 100, 13)], [])).toEqual([1])
  })
})

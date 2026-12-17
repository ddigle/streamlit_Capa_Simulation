// Purpose: 시험 — 3D 개선 카드 핀 순수 셈(장면 자리가 설비 상자와 한 식 · 머리 높이 · 도면 밖 뺌 · 가림 · 화면 고르기 반경 · 걷기 조준 걸쇠 · 깊이 시험).
import { describe, expect, it } from 'vitest'
import { CEILING_M, CELL_M, LIGHT_DROP_M, PIN_M, TOWER_LAMP_GAP_M, TOWER_LAMP_M, TOWER_POLE_M, UNIT_HEIGHT_M, UNIT_HEIGHT_SPREAD_M } from './dims.ts'
import { demoFloorInput } from './fixtures.ts'
import {
  PIN_AIM_ENTER_PX,
  PIN_AIM_EXIT_PX,
  PIN_PICK_PX,
  aimPin,
  occluded,
  pickPin,
  pinDepthTest,
  scenePins,
  type ScreenPin,
} from './pins.ts'
import { buildScene } from './scene.ts'

function at(no: number, sx: number, sy: number, depth = 10, hidden = false): ScreenPin {
  return { no, sx, sy, depth, hidden }
}

describe('상수', () => {
  it('머리 높이는 가장 높은 설비 상자 위 · 신호등 꼭대기 아래 · 조명 띠 아래', () => {
    const tallestBox = UNIT_HEIGHT_M + UNIT_HEIGHT_SPREAD_M
    const towerTop = tallestBox + TOWER_POLE_M + 4 * TOWER_LAMP_M + 3 * TOWER_LAMP_GAP_M
    expect(PIN_M).toBe(3.3)
    expect(PIN_M).toBeGreaterThan(tallestBox)
    expect(PIN_M).toBeLessThan(towerTop)
    expect(PIN_M).toBeLessThan(CEILING_M - LIGHT_DROP_M)
  })

  it('반경 — 고르기 14 · 조준 들어옴 18 · 나감 28(나감 > 들어옴)', () => {
    expect([PIN_PICK_PX, PIN_AIM_ENTER_PX, PIN_AIM_EXIT_PX]).toEqual([14, 18, 28])
    expect(PIN_AIM_EXIT_PX).toBeGreaterThan(PIN_AIM_ENTER_PX)
  })
})

describe('scenePins', () => {
  it('바닥 점은 설비 상자와 같은 식(편집기 상자 왼쪽 위 점 = 장면 상자 왼쪽 위 모서리), 머리는 PIN_M', () => {
    const scene = buildScene(demoFloorInput())
    // DEMO-EQ-01 편집기 상자 x 6 · y 28 · 높이 3 → 왼쪽 위 점 (6, 31).
    const rect = scene.units.find((unit) => unit.id === 'DEMO-EQ-01')?.rect
    // 도면 크기(칸) — scene.size 는 m 라 CELL_M 으로 나눈다.
    const [pin] = scenePins([{ no: 7, x: 6, y: 31 }], { w: scene.size.w / CELL_M, h: scene.size.h / CELL_M })
    expect(pin).toEqual({ no: 7, base: { x: rect?.x, y: rect?.y }, top: PIN_M })
  })

  it('원점 왼쪽 아래 → 왼쪽 위로 뒤집고 받은 차례 그대로', () => {
    const pins = scenePins(
      [
        { no: 3, x: 0, y: 0 },
        { no: 1, x: 12.5, y: 7.5 },
        { no: 2, x: 20, y: 10 },
      ],
      { w: 20, h: 10 },
    )
    expect(pins.map((pin) => [pin.no, pin.base.x, pin.base.y])).toEqual([
      [3, 0, 10],
      [1, 12.5, 2.5],
      [2, 20, 0],
    ])
  })

  it('도면 밖 · 유한하지 않은 자리는 싣지 않는다(끝은 안)', () => {
    const frame = { w: 20, h: 10 }
    const pins = scenePins(
      [
        { no: 1, x: -0.1, y: 5 },
        { no: 2, x: 20.1, y: 5 },
        { no: 3, x: 5, y: -0.1 },
        { no: 4, x: 5, y: 10.1 },
        { no: 5, x: Number.NaN, y: 5 },
        { no: 6, x: 5, y: Number.POSITIVE_INFINITY },
        { no: 7, x: 20, y: 10 },
      ],
      frame,
    )
    expect(pins.map((pin) => pin.no)).toEqual([7])
  })
})

describe('occluded', () => {
  it('핀보다 먼저 닿으면 가림, 뒤 · 같은 거리 · 닿지 않음은 보임', () => {
    expect(occluded(10, 4)).toBe(true)
    expect(occluded(10, 12)).toBe(false)
    expect(occluded(10, 10)).toBe(false)
    expect(occluded(10, null)).toBe(false)
    expect(occluded(10, Number.POSITIVE_INFINITY)).toBe(false)
  })
})

describe('pickPin', () => {
  it('반경 안(끝 포함) 가장 가까운 핀, 밖이면 null', () => {
    const screen = [at(1, 100, 100), at(2, 110, 100)]
    expect(pickPin(screen, { x: 104, y: 100 })).toBe(1)
    expect(pickPin(screen, { x: 107, y: 100 })).toBe(2)
    expect(pickPin(screen, { x: 100, y: 100 + PIN_PICK_PX })).toBe(1)
    expect(pickPin(screen, { x: 100, y: 100 + PIN_PICK_PX + 0.01 })).toBeNull()
    expect(pickPin(screen, { x: 100, y: 120 }, 30)).toBe(1)
  })

  it('가린 핀 · 유한하지 않은 화면 점은 고르지 않는다', () => {
    const screen = [at(1, 100, 100, 5, true), at(2, 108, 100), at(3, Number.NaN, 100)]
    expect(pickPin(screen, { x: 100, y: 100 })).toBe(2)
    expect(pickPin([at(1, 100, 100, 5, true)], { x: 100, y: 100 })).toBeNull()
    expect(pickPin([], { x: 0, y: 0 })).toBeNull()
  })

  it('같은 거리면 depth 가 가까운 쪽, 그것도 같으면 번호가 작은 쪽 — 받은 차례와 상관없다', () => {
    const near = at(5, 90, 100, 3)
    const far = at(2, 110, 100, 9)
    expect(pickPin([far, near], { x: 100, y: 100 })).toBe(5)
    expect(pickPin([near, far], { x: 100, y: 100 })).toBe(5)
    const twinA = at(8, 90, 100, 4)
    const twinB = at(4, 110, 100, 4)
    expect(pickPin([twinA, twinB], { x: 100, y: 100 })).toBe(4)
    expect(pickPin([twinB, twinA], { x: 100, y: 100 })).toBe(4)
  })
})

describe('aimPin — 걷기 조준 걸쇠', () => {
  const center = { x: 400, y: 300 }

  it('쥔 것이 없으면 들어옴 반경(18) 안 가장 가까운 핀', () => {
    expect(aimPin(null, [at(1, 400 + PIN_AIM_ENTER_PX, 300)], center)).toBe(1)
    expect(aimPin(null, [at(1, 400 + PIN_AIM_ENTER_PX + 1, 300)], center)).toBeNull()
  })

  it('쥔 핀은 나감 반경(28) 안이면 그대로 — 더 가까운 핀이 들어와도 바꾸지 않는다', () => {
    const screen = [at(1, 400 + 25, 300), at(2, 400 + 2, 300)]
    expect(aimPin(1, screen, center)).toBe(1)
    expect(aimPin(1, [at(1, 400 + PIN_AIM_EXIT_PX, 300)], center)).toBe(1)
  })

  it('쥔 핀이 나감 반경 밖이면 놓고, 들어옴 반경 안 다른 핀을 잡거나 null', () => {
    expect(aimPin(1, [at(1, 400 + PIN_AIM_EXIT_PX + 1, 300), at(2, 400, 310)], center)).toBe(2)
    expect(aimPin(1, [at(1, 400 + PIN_AIM_EXIT_PX + 1, 300)], center)).toBeNull()
  })

  it('쥔 핀이 가려지거나 화면 목록에서 빠지면 놓는다', () => {
    expect(aimPin(1, [at(1, 400, 300, 10, true), at(2, 405, 300)], center)).toBe(2)
    expect(aimPin(9, [at(2, 405, 300)], center)).toBe(2)
    expect(aimPin(9, [], center)).toBeNull()
  })

  it('들어오고 나가는 길 — 조준 점이 다가오며 18 에서 잡고, 멀어지며 28 을 넘어서야 놓는다', () => {
    let held: number | null = null
    const trail: Array<number | null> = []
    for (const offset of [40, 30, 20, 18, 10, 20, 27, 28, 29, 20]) {
      held = aimPin(held, [at(1, 400 + offset, 300)], center)
      trail.push(held)
    }
    expect(trail).toEqual([null, null, null, 1, 1, 1, 1, 1, null, null])
  })

  it('반경을 넘겨 바꿀 수 있다', () => {
    expect(aimPin(null, [at(1, 430, 300)], center, 30, 40)).toBe(1)
    expect(aimPin(1, [at(1, 435, 300)], center, 30, 40)).toBe(1)
  })
})

describe('pinDepthTest', () => {
  it('걷기만 깊이 시험을 켜고(설비 뒤 핀이 가려짐) 둘러보기 · 큰 지도는 끈다(늘 보임)', () => {
    expect(pinDepthTest('walk')).toBe(true)
    expect(pinDepthTest('orbit')).toBe(false)
    expect(pinDepthTest('map')).toBe(false)
  })
})

// Purpose: 시험 — 3D 보기 큰 지도 누름(mapPick.ts): 누른 것 가리기(개선 카드 핀 먼저 · 통로 · 설비 · 바닥 · 밖) · 가장 가까운 빈 자리 · 설비 앞(가까운 겉면 · 막힌 쪽 건너뜀 · 낮은 설비 · 사방이 막힌 안쪽 설비 · 시선 닿음) · 통로 앞(띠 밖 · 옮기지 않음) · 합성 층 모든 설비.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { BODY_RADIUS_M, SNAP_RADIUS_M, SNAP_STEP_M, STAND_OFF_M, STAND_STEP_M, STAND_STEPS, STAND_VIEW_M } from './dims.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData, demoFloor2FData } from './fixtures.ts'
import { frontOfPortal, frontOfUnit, mapHit, mapPickPose, nearestFree, unitStandDistances } from './mapPick.ts'
import { gazeTarget, isFree, portalAt } from './motion.ts'
import { buildScene } from './scene.ts'
import type { FloorScene, Portal, Pose, Rect, UnitBox } from './types.ts'

function unit(id: string, rect: Rect, height = 2.4): UnitBox {
  const tokens = TOKENS.palettes.light
  return { id, label: `SAMPLE-${id}`, rect, height, fill: tokens.SPACE_UNIT_DEFAULT_FILL, ink: tokens.SPACE_UNIT_DEFAULT_INK, paint: 'default', dim: false, marks: [], sign: null, live: null, stage: '가용', detail: 'DEMO-공정', storage: false, pre: false, exitPlan: false, legend: null, facts: [], lead: [] }
}

function portal(markId: string, trigger: Rect, center: [number, number], normal: [number, number], locked: string | null = null): Portal {
  return {
    markId,
    kind: 'door',
    label: markId,
    center: { x: center[0], y: center[1] },
    normal: { x: normal[0], y: normal[1] },
    width: Math.max(trigger.w, trigger.h),
    trigger,
    target: 'C1 2F',
    targetParam: 'C1-2F',
    locked,
  }
}

// 작은 합성 층 20 m × 12 m — 벽 없이 도면 테두리만, 설비 둘 · 기둥 하나 · 북쪽 통로(가운데 (10, 0), 깊이 1 m 띠).
const NORTH = portal('M-N', { x: 8, y: 0, w: 4, h: 1 }, [10, 0], [0, 1])
const U1 = unit('U1', { x: 6, y: 4, w: 2, h: 2 })
const U2 = unit('U2', { x: 12, y: 4, w: 2, h: 2 })

function scene(units: UnitBox[], extra: Rect[] = []): FloorScene {
  return {
    floorLabel: 'C1 1F',
    floorParam: 'C1-1F',
    epoch: null,
    size: { w: 20, h: 12 },
    ceiling: 4.2,
    walls: [],
    openings: [],
    portals: [NORTH],
    columns: extra.map((rect) => ({ rect })),
    decals: [],
    units,
    obstacles: [...units.map((item) => item.rect), ...extra],
    spawn: { x: 3, y: 9, yaw: 0, pitch: 0 },
  }
}

const SCENE = scene([U1, U2])
const at = (x: number, y: number): Pose => ({ x, y, yaw: 0.3, pitch: -0.1 })

describe('큰 지도 — 누른 것', () => {
  it('통로 띠(넓혀 봄) → 설비(나중에 그린 것) → 도면 안 바닥 차례이고 도면 밖은 null', () => {
    expect(mapHit(10, 0.5, SCENE)).toEqual({ kind: 'portal', portal: NORTH })
    expect(mapHit(10, 1.2, SCENE)).toEqual({ kind: 'floor' })
    expect(mapHit(10, 1.2, SCENE, 0.3)).toEqual({ kind: 'portal', portal: NORTH })
    expect(mapHit(7, 5, SCENE)).toEqual({ kind: 'unit', unit: U1 })
    const top = unit('TOP', { x: 7, y: 5, w: 1, h: 1 })
    expect(mapHit(7.5, 5.5, scene([U1, top]))).toEqual({ kind: 'unit', unit: top })
    expect(mapHit(3, 9, SCENE)).toEqual({ kind: 'floor' })
    expect(mapHit(-1, 9, SCENE)).toBeNull()
    expect(mapHit(3, 13, SCENE)).toBeNull()
    expect(mapHit(Number.NaN, 1, SCENE)).toBeNull()
  })
})

describe('큰 지도 — 개선 카드 핀', () => {
  const PINS = [
    { no: 5, base: { x: 7, y: 5 } },
    { no: 3, base: { x: 7.6, y: 5 } },
    { no: 9, base: { x: 10, y: 0.5 } },
  ]

  it('핀은 설비 · 통로보다 먼저 본다 — 반경 안(끝 포함)의 가장 가까운 핀, 같은 거리면 번호가 작은 것', () => {
    // 설비 U1 위 — 핀 5 가 더 가깝다.
    expect(mapHit(7.1, 5, SCENE, 0, PINS, 0.5)).toEqual({ kind: 'pin', no: 5 })
    // 두 핀 한가운데 — 같은 거리라 번호가 작은 3.
    expect(mapHit(7.3, 5, SCENE, 0, PINS, 0.5)).toEqual({ kind: 'pin', no: 3 })
    // 통로 띠 위 핀.
    expect(mapHit(10, 0.5, SCENE, 1, PINS, 0.5)).toEqual({ kind: 'pin', no: 9 })
    // 반경 끝은 든다 · 넘으면 그 자리의 것(설비).
    expect(mapHit(7, 5.5, SCENE, 0, PINS, 0.5)).toEqual({ kind: 'pin', no: 5 })
    expect(mapHit(7, 5.6, SCENE, 0, PINS, 0.5)).toEqual({ kind: 'unit', unit: U1 })
  })

  it('핀이 없거나 반경이 0 이면 지금 차례 그대로이고, 핀 누름은 설 자세가 없다(작은 창)', () => {
    expect(mapHit(7, 5, SCENE)).toEqual({ kind: 'unit', unit: U1 })
    expect(mapHit(7.1, 5, SCENE, 0, PINS)).toEqual({ kind: 'unit', unit: U1 })
    expect(mapPickPose({ kind: 'pin', no: 5 }, { x: 7, y: 5 }, at(3, 9), SCENE)).toBeNull()
  })
})

describe('큰 지도 — 가장 가까운 빈 자리', () => {
  it('빈 자리는 그대로, 막힌 자리는 격자를 가까운 차례로 훑은 첫 빈 자리', () => {
    expect(nearestFree(3, 9, SCENE)).toEqual({ x: 3, y: 9 })
    // U1 왼쪽 겉면(x 6) 안쪽 0.2 m — 몸 반지름만큼 비켜야 하므로 격자 세 칸(0.75 m) 왼쪽이 첫 빈 자리.
    const near = nearestFree(6.2, 5, SCENE)
    expect(near).not.toBeNull()
    expect(near?.x).toBeCloseTo(6.2 - 3 * SNAP_STEP_M, 9)
    expect(near?.y).toBeCloseTo(5, 9)
    expect(isFree(near?.x ?? 0, near?.y ?? 0, SCENE)).toBe(true)
    // 도면 테두리 밖으로 누른 자리도 안으로 든다.
    const edge = nearestFree(0.05, 9, SCENE)
    expect(edge?.x).toBeGreaterThanOrEqual(BODY_RADIUS_M)
  })

  it('반지름 안에 빈 자리가 없으면 null', () => {
    const full = scene([unit('ALL', { x: 0, y: 0, w: 20, h: 12 })])
    expect(nearestFree(10, 6, full)).toBeNull()
    expect(nearestFree(10, 6, SCENE, 0)).toEqual({ x: 10, y: 6 })
    expect(nearestFree(7, 5, SCENE, SNAP_STEP_M)).toBeNull()
    expect(SNAP_RADIUS_M).toBeGreaterThan(SNAP_STEP_M)
  })
})

describe('큰 지도 — 설비 앞', () => {
  it('설 거리 차례 — STAND_VIEW_M 에서 STAND_OFF_M 까지 다가서고, 그다음 STAND_VIEW_M 너머로 물러선다', () => {
    expect(unitStandDistances()).toEqual([3, 2.5, 2, 1.5, 3.5, 4, 4.5])
    expect(STAND_VIEW_M).toBeGreaterThan(STAND_OFF_M)
  })

  it('지금 자리에서 가까운 겉면 앞 STAND_VIEW_M 에 서서 설비 가운데를 보고(고개 0), 시선이 그 설비에 닿는다', () => {
    const west = frontOfUnit(U1, { x: 1, y: 5 }, SCENE)
    expect(west).toEqual({ x: 6 - STAND_VIEW_M, y: 5, yaw: 0, pitch: 0 })
    const south = frontOfUnit(U1, { x: 7, y: 11 }, SCENE)
    expect(south?.x).toBeCloseTo(7, 9)
    expect(south?.y).toBeCloseTo(6 + STAND_VIEW_M, 9)
    expect(south?.yaw).toBeCloseTo(-Math.PI / 2, 9)
    for (const pose of [west, south]) expect(pose && gazeTarget(pose, SCENE)?.id).toBe('U1')
  })

  it('막힌 겉면은 건너뛰고 다음으로 가까운 겉면에 선다', () => {
    const blocked = scene([U1, U2], [{ x: 6 - STAND_VIEW_M - 0.3, y: 4.6, w: 0.6, h: 0.8 }])
    const pose = frontOfUnit(U1, { x: 1, y: 5 }, blocked)
    expect(pose).not.toBeNull()
    expect(pose && isFree(pose.x, pose.y, blocked)).toBe(true)
    expect(pose && gazeTarget(pose, blocked)?.id).toBe('U1')
    expect(pose?.x).not.toBeCloseTo(6 - STAND_VIEW_M, 3)
  })

  it('눈높이 아래 낮은 설비 — 고개 0 으로 시선이 닿는 거리까지 물러서고, 그래도 안 닿으면 고개를 숙인다', () => {
    const low = unit('LOW', { x: 6, y: 4, w: 2, h: 2 }, 1.2)
    const lowScene = scene([low, U2])
    // 서쪽에서는 고개 0 의 눈길이 낮은 설비 위로 지나 뒤의 U2 에 닿는다 — 시선이 LOW 에 닿는 겉면 · 거리를 고른다.
    const back = frontOfUnit(low, { x: 1, y: 5 }, lowScene)
    expect(back?.pitch).toBe(0)
    expect(back && gazeTarget(back, lowScene)?.id).toBe('LOW')
    const gap = back ? Math.max(6 - back.x, back.x - 8, 4 - back.y, back.y - 6) : 0
    expect(gap).toBeGreaterThan(STAND_OFF_M)
    expect(gap).toBeLessThanOrEqual(STAND_OFF_M + STAND_STEPS * STAND_STEP_M)

    // 아주 낮은 설비는 멀리(STAND_VIEW_M 너머) 서면 고개 0 으로도 닿는다 — 먼 자리를 모두 막아 다가선 자리에서 고개를 숙이게 한다.
    const flat = unit('FLAT', { x: 6, y: 4, w: 2, h: 2 }, 0.4)
    const far = 3 - 0.4
    const flatScene = scene([flat, U2], [
      { x: 0, y: 0, w: 6 - far, h: 12 },
      { x: 0, y: 0, w: 20, h: 4 - far },
      { x: 0, y: 6 + far, w: 20, h: 12 - 6 - far },
      { x: 8 + far, y: 0, w: 20 - 8 - far, h: 12 },
    ])
    const bowed = frontOfUnit(flat, { x: 1, y: 5 }, flatScene)
    expect(bowed?.pitch).toBeLessThan(0)
    expect(bowed && gazeTarget(bowed, flatScene)?.id).toBe('FLAT')
  })

  it('사방이 이웃 설비인 안쪽 설비 — 겉면 앞 자리가 모두 막히면 통로 가운데 가장 가까운 빈 자리에서 그 설비를 본다', () => {
    for (const aisle of [1.5, 1.0]) {
      const grid: UnitBox[] = []
      for (let row = 0; row < 3; row += 1) {
        for (let col = 0; col < 3; col += 1) grid.push(unit(`G${row}${col}`, { x: 5 + col * (2 + aisle), y: 2 + row * (2 + aisle), w: 2, h: 2 }))
      }
      const packed = scene(grid)
      const middle = grid[4]
      if (!middle) throw new Error('가운데 설비가 없다')
      const pose = frontOfUnit(middle, { x: 1, y: 1 }, packed)
      expect(pose).not.toBeNull()
      expect(pose && isFree(pose.x, pose.y, packed)).toBe(true)
      expect(pose && gazeTarget(pose, packed)?.id).toBe('G11')
    }
  })

  it('둘레에 설 곳이 하나도 없으면 null', () => {
    const boxed = scene([unit('IN', { x: 9, y: 5, w: 2, h: 2 }), unit('WALL', { x: 0, y: 0, w: 20, h: 4.9 }), unit('FLOOR', { x: 0, y: 7.1, w: 20, h: 4.9 })], [
      { x: 0, y: 4.9, w: 8.9, h: 2.2 },
      { x: 11.1, y: 4.9, w: 8.9, h: 2.2 },
    ])
    const inside = boxed.units[0]
    if (!inside) throw new Error('설비가 없다')
    expect(frontOfUnit(inside, { x: 1, y: 1 }, boxed)).toBeNull()
  })
})

describe('큰 지도 — 통로 앞', () => {
  it('방 안쪽 STAND_OFF_M 에 서서 통로를 보고, 띠 밖이라 옮기지 않는다', () => {
    const pose = frontOfPortal(NORTH, SCENE)
    expect(pose).toEqual({ x: 10, y: STAND_OFF_M, yaw: -Math.PI / 2, pitch: 0 })
    expect(pose && portalAt(pose, SCENE.portals)).toBeNull()
  })

  it('앞이 막혔으면 물러서거나 가까운 띠 밖 빈 자리에 서서 통로 쪽을 본다', () => {
    const blocked = scene([U1, U2], [{ x: 9, y: 1.2, w: 2, h: 2.6 }])
    const pose = frontOfPortal(NORTH, blocked)
    expect(pose).not.toBeNull()
    expect(pose && isFree(pose.x, pose.y, blocked)).toBe(true)
    expect(pose && portalAt(pose, blocked.portals)).toBeNull()
    // 통로 가운데 쪽을 본다(앞 방향과 통로로 가는 방향의 내적 > 0).
    const toward = pose ? Math.cos(pose.yaw) * (10 - pose.x) + Math.sin(pose.yaw) * (0 - pose.y) : 0
    expect(toward).toBeGreaterThan(0)
  })
})

describe('큰 지도 — 누름 → 설 자세', () => {
  it('바닥은 그 자리(막혔으면 가장 가까운 빈 자리)에 지금 방향 그대로, 설비 · 통로는 그 앞', () => {
    expect(mapPickPose({ kind: 'floor' }, { x: 3, y: 9 }, at(1, 1), SCENE)).toEqual({ x: 3, y: 9, yaw: 0.3, pitch: -0.1 })
    const snapped = mapPickPose({ kind: 'floor' }, { x: 10.1, y: 8.1 }, at(1, 1), scene([U1, U2], [{ x: 10, y: 8, w: 0.6, h: 0.6 }]))
    expect(snapped && isFree(snapped.x, snapped.y, scene([U1, U2], [{ x: 10, y: 8, w: 0.6, h: 0.6 }]))).toBe(true)
    expect(snapped?.yaw).toBe(0.3)
    expect(mapPickPose({ kind: 'unit', unit: U1 }, { x: 7, y: 5 }, at(1, 5), SCENE)).toEqual(frontOfUnit(U1, { x: 1, y: 5 }, SCENE))
    expect(mapPickPose({ kind: 'portal', portal: NORTH }, { x: 10, y: 0.5 }, at(1, 5), SCENE)).toEqual(frontOfPortal(NORTH, SCENE))
    const full = scene([unit('ALL', { x: 0, y: 0, w: 20, h: 12 })])
    expect(mapPickPose({ kind: 'floor' }, { x: 10, y: 6 }, at(1, 1), full)).toBeNull()
  })

  it('합성 두 층의 모든 설비 · 통로 — 설 자리는 빈 곳이고, 설비는 시선이 그 설비에 닿으며, 통로는 띠 밖이다', () => {
    const misses: string[] = []
    let units = 0
    for (const data of [demoFloor1FData(), demoFloor2FData()]) {
      const floor = buildScene({ data, floors: DEMO_FLOORS })
      units += floor.units.length
      for (const item of floor.units) {
        const pose = frontOfUnit(item, floor.spawn, floor)
        if (!pose) misses.push(`${item.id}: 설 곳 없음`)
        else if (!isFree(pose.x, pose.y, floor)) misses.push(`${item.id}: 막힌 자리`)
        else if (gazeTarget(pose, floor)?.id !== item.id) misses.push(`${item.id}: 시선이 ${gazeTarget(pose, floor)?.id ?? '없음'}`)
      }
      for (const door of floor.portals) {
        const pose = frontOfPortal(door, floor)
        if (!pose) misses.push(`${door.markId}: 설 곳 없음`)
        else if (portalAt(pose, floor.portals)) misses.push(`${door.markId}: 띠 안`)
      }
    }
    expect(units).toBeGreaterThan(0)
    expect(misses).toEqual([])
    // 보관 설비(눈높이 아래)도 위 훑기에 든다.
    const floor = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS })
    expect(floor.units.find((item) => item.id === DEMO_IDS.storageUnit)?.storage).toBe(true)
  })
})

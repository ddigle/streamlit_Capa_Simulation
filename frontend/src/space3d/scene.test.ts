// Purpose: 시험 — 3D 보기 장면 짓기(좌표 뒤집기 · 벽 끊기 · 구멍 변 · 통로 · 잠김 · 기준일 판정 · 테(반입 전 · 반출/이설 예정) · 겹친 반입 예정 숨기기 · 데이터 창 줄 · 범례 · 높이 · 처음 자리 · 도착 자리 · 틀린 data).
import { describe, expect, it } from 'vitest'
import { ARRIVE_OFFSET_M, BODY_RADIUS_M, CEILING_M, CELL_M, DOOR_HEIGHT_M, PORTAL_DEPTH_M, SHUTTER_HEIGHT_M, STORAGE_HEIGHT_M, UNIT_HEIGHT_M, UNIT_HEIGHT_SPREAD_M, WALL_THICK_M } from './dims.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import {
  DEMO_FILLS,
  DEMO_FLOORS,
  DEMO_FLOOR_1F,
  DEMO_FLOOR_2F,
  DEMO_IDS,
  DEMO_LIVE_FILLS,
  DEMO_LIVE_MARK,
  DEMO_MARK_COLORS,
  DEMO_PALETTE,
  demoFloor1FData,
  demoFloorInput,
  demoFloorPaintData,
} from './fixtures.ts'
import {
  FACT_COLUMNS,
  LOCK_INACTIVE,
  LOCK_MISSING,
  arrivalPose,
  buildScene,
  coveredUnitIds,
  floorLabelOf,
  sameFloor,
  scenePoint,
  unitHeight,
  unitRing,
  unitState,
} from './scene.ts'
import { isFree } from './motion.ts'
import type { CoverUnit, UnitState } from './scene.ts'
import type { FloorScene, Pose, Rect, UnitBox } from './types.ts'

const T = WALL_THICK_M

/** 요소 · 설비만 바꾼 작은 층(캔버스 20 × 10 · 「C1 1F」). */
function tinyFloor(marks: unknown[], items: unknown[] = [], canvas = { width: 20, height: 10 }): FloorScene {
  return buildScene({ data: { floor: DEMO_FLOOR_1F, canvas, marks, items }, floors: DEMO_FLOORS })
}

function door(id: string, x: number, y: number, w: number, h: number, extra: Record<string, unknown> = {}): Record<string, unknown> {
  return { id, kind: 'door', x, y, w, h, rot: 0, label: '', ...extra }
}

function hits(pose: Pose, rect: Rect, radius: number): boolean {
  const dx = Math.max(rect.x - pose.x, 0, pose.x - (rect.x + rect.w))
  const dy = Math.max(rect.y - pose.y, 0, pose.y - (rect.y + rect.h))
  return dx * dx + dy * dy < radius * radius
}

function inside(pose: Pose, rect: Rect): boolean {
  return pose.x >= rect.x && pose.x <= rect.x + rect.w && pose.y >= rect.y && pose.y <= rect.y + rect.h
}

describe('floorLabelOf · sameFloor', () => {
  it('공백 · 「-」 를 공백 하나로 맞추고 대소문자 · 꼴을 가리지 않고 견준다', () => {
    expect(floorLabelOf('C1-2F')).toBe('C1 2F')
    expect(floorLabelOf(' C1  2F ')).toBe('C1 2F')
    expect(floorLabelOf('C1 - 2F')).toBe('C1 2F')
    expect(sameFloor('C1-2F', ' c1 2f')).toBe(true)
    expect(sameFloor('C1 2F', 'C1 1F')).toBe(false)
    expect(sameFloor('', '')).toBe(false)
  })
})

describe('buildScene — 좌표 · 층', () => {
  it('편집기 좌표(원점 왼쪽 아래)를 장면 좌표(원점 왼쪽 위)로 뒤집는다', () => {
    const scene = buildScene(demoFloorInput())
    expect(scene.size).toEqual({ w: 60, h: 40 })
    expect(scene.ceiling).toBe(CEILING_M)
    const center = scene.units.find((unit) => unit.id === DEMO_IDS.centerUnit)
    expect(center?.rect).toEqual({ x: 27, y: 18.5, w: 6, h: 3 })
    const first = scene.units.find((unit) => unit.id === 'DEMO-EQ-01')
    // 편집기 y 28 · 높이 3 → 장면 y = 40 − 31 = 9.
    expect(first?.rect).toEqual({ x: 6, y: 9, w: 6, h: 3 })
  })

  it('scenePoint 는 상자와 한 식이다 — 편집기 상자의 왼쪽 위 점(x, y + h)이 장면 상자의 왼쪽 위 모서리', () => {
    const scene = buildScene(demoFloorInput())
    const boxes: Record<string, [number, number, number, number]> = {
      'DEMO-EQ-01': [6, 28, 6, 3],
      'DEMO-EQ-05': [27, 18.5, 6, 3],
      'DEMO-EQ-09': [48, 4, 4, 2],
    }
    for (const [id, [x, y, w, h]] of Object.entries(boxes)) {
      const rect = scene.units.find((unit) => unit.id === id)?.rect
      const corner = scenePoint({ x, y: y + h }, { w: scene.size.w / CELL_M, h: scene.size.h / CELL_M })
      expect({ id, rect }).toEqual({ id, rect: { x: corner.x, y: corner.y, w: w * CELL_M, h: h * CELL_M } })
    }
    expect(scenePoint({ x: 0, y: 0 }, { w: 60, h: 40 })).toEqual({ x: 0, y: 40 })
    expect(scenePoint({ x: 60, y: 40 }, { w: 60, h: 40 })).toEqual({ x: 60, y: 0 })
    expect(scenePoint({ x: 12.5, y: 7.5 }, { w: 20, h: 10 })).toEqual({ x: 12.5, y: 2.5 })
  })

  it('층 이름 · 주소 낱말 · epoch 를 싣는다', () => {
    const scene = buildScene(demoFloorInput(DEMO_FLOOR_2F))
    expect(scene.floorLabel).toBe('C1 2F')
    expect(scene.floorParam).toBe('C1-2F')
    expect(scene.epoch).toBe('demo-c1-2f')
  })

  it('편집기 y 0 에 붙은 문은 남쪽 벽(장면 아래 변) 구멍이고 normal 은 위쪽(0, −1)이다', () => {
    const scene = tinyFloor([door('D1', 5, 0, 2, 0.4, { link: DEMO_FLOOR_2F })])
    expect(scene.openings[0]?.side).toBe('s')
    expect(scene.portals[0]?.normal).toEqual({ x: 0, y: -1 })
    expect(scene.portals[0]?.center).toEqual({ x: 6, y: 10 })
  })
})

describe('buildScene — 벽 · 구멍', () => {
  it('네 변에 벽을 세우고 문 · 반입구 구멍만큼 그 변의 벽을 끊는다(남 · 북 벽이 모서리를 덮음)', () => {
    const scene = buildScene(demoFloorInput())
    const spans = scene.walls.map((wall) => [wall.a.x, wall.a.y, wall.b.x, wall.b.y])
    expect(spans).toEqual([
      [-T, -T / 2, 26, -T / 2],
      [34, -T / 2, 60 + T, -T / 2],
      [-T, 40 + T / 2, 60 + T, 40 + T / 2],
      [-T / 2, 0, -T / 2, 32],
      [-T / 2, 36, -T / 2, 40],
      [60 + T / 2, 0, 60 + T / 2, 28],
      [60 + T / 2, 30, 60 + T / 2, 40],
    ])
    for (const wall of scene.walls) {
      expect(wall.thickness).toBe(T)
      expect(wall.height).toBe(CEILING_M)
    }
  })

  it('구멍 높이 · 변 — 안쪽 문은 side null, 연결 없는 반입구도 구멍이다', () => {
    const scene = buildScene(demoFloorInput())
    const byId = new Map(scene.openings.map((opening) => [opening.markId, opening]))
    expect(byId.get(DEMO_IDS.shutterNorth)).toMatchObject({ kind: 'shutter', side: 'n', height: SHUTTER_HEIGHT_M })
    expect(byId.get(DEMO_IDS.doorEast)).toMatchObject({ kind: 'door', side: 'e', height: DOOR_HEIGHT_M })
    expect(byId.get(DEMO_IDS.shutterWest)).toMatchObject({ kind: 'shutter', side: 'w' })
    expect(byId.get(DEMO_IDS.doorInner)?.side).toBeNull()
    expect(scene.portals.map((portal) => portal.markId)).not.toContain(DEMO_IDS.shutterWest)
  })

  it('한 변의 겹친 구멍은 합쳐 끊고 떨어진 구멍은 따로 끊는다', () => {
    const scene = tinyFloor([door('A', 4, 9.6, 2, 0.4), door('B', 5, 9.6, 3, 0.4), door('C', 12, 9.6, 2, 0.4)])
    const north = scene.walls.filter((wall) => wall.a.y === -T / 2).map((wall) => [wall.a.x, wall.b.x])
    expect(north).toEqual([
      [-T, 4],
      [8, 12],
      [14, 20 + T],
    ])
  })

  it('가장 가까운 변 하나 — 모서리에서 같으면 변을 따라 긴 쪽, 스냅 거리 밖은 안쪽 문', () => {
    // 왼쪽 위 모서리: 북 · 서 둘 다 0 — 폭 2(x) > 높이 0.4(y) 라 북쪽.
    const corner = tinyFloor([door('K', 0, 9.6, 2, 0.4)])
    expect(corner.openings[0]?.side).toBe('n')
    const tall = tinyFloor([door('K', 0, 8, 0.4, 2)])
    expect(tall.openings[0]?.side).toBe('w')
    // 북쪽 변에서 1.4 m(스냅 1.5 안) · 1.6 m(밖).
    expect(tinyFloor([door('N', 5, 8.2, 2, 0.4)]).openings[0]?.side).toBe('n')
    expect(tinyFloor([door('N', 5, 8, 2, 0.4)]).openings[0]?.side).toBeNull()
  })

  it('부딪히는 것은 벽 토막 · 설비 · 기둥이고 「설비 금지」 영역은 들지 않는다', () => {
    const scene = buildScene(demoFloorInput())
    expect(scene.obstacles).toHaveLength(scene.walls.length + scene.units.length + scene.columns.length)
    expect(scene.columns).toHaveLength(4)
    const keepOut = scene.decals.find((decal) => decal.markId === DEMO_IDS.keepOutZone)
    expect(keepOut).toMatchObject({ keepOut: true, hatch: true })
    expect(scene.obstacles).not.toContainEqual(keepOut?.rect)
    // 북쪽 첫 벽 토막의 바닥 상자.
    expect(scene.obstacles[0]).toEqual({ x: -T, y: -T, w: 26 + T, h: T })
  })
})

describe('buildScene — 통로', () => {
  it('벽 구멍 통로: normal 은 방 안쪽, center 는 구멍 가운데(가장자리 위), trigger 는 구멍 폭 × 안쪽 깊이 띠', () => {
    const scene = buildScene(demoFloorInput())
    const north = scene.portals.find((portal) => portal.markId === DEMO_IDS.shutterNorth)
    expect(north).toMatchObject({
      kind: 'shutter',
      label: 'DEMO 반입구 북',
      center: { x: 30, y: 0 },
      normal: { x: 0, y: 1 },
      width: 8,
      trigger: { x: 26, y: 0, w: 8, h: PORTAL_DEPTH_M },
      target: 'C1 2F',
      targetParam: 'C1-2F',
      locked: null,
    })
    const east = scene.portals.find((portal) => portal.markId === DEMO_IDS.doorEast)
    expect(east).toMatchObject({
      label: '문',
      center: { x: 60, y: 29 },
      normal: { x: -1, y: 0 },
      width: 2,
      trigger: { x: 60 - PORTAL_DEPTH_M, y: 28, w: PORTAL_DEPTH_M, h: 2 },
    })
  })

  it('네 변의 normal 은 모두 방 안쪽이다', () => {
    const scene = tinyFloor([
      door('N', 2, 9.6, 2, 0.4, { link: DEMO_FLOOR_2F }),
      door('S', 6, 0, 2, 0.4, { link: DEMO_FLOOR_2F }),
      door('W', 0, 4, 0.4, 2, { link: DEMO_FLOOR_2F }),
      door('E', 19.6, 4, 0.4, 2, { link: DEMO_FLOOR_2F }),
    ])
    const normals = Object.fromEntries(scene.portals.map((portal) => [portal.markId, portal.normal]))
    expect(normals).toEqual({ N: { x: 0, y: 1 }, S: { x: 0, y: -1 }, W: { x: 1, y: 0 }, E: { x: -1, y: 0 } })
  })

  it('안쪽 문 통로: normal 은 상자 짧은 변 축의 도면 가운데 쪽, trigger 는 상자를 사방 깊이 절반 넓힌 것', () => {
    const scene = buildScene(demoFloorInput())
    const inner = scene.portals.find((portal) => portal.markId === DEMO_IDS.doorInner)
    const grow = PORTAL_DEPTH_M / 2
    expect(inner?.center.x).toBeCloseTo(21)
    expect(inner?.center.y).toBeCloseTo(3.8)
    expect(inner?.normal).toEqual({ x: 0, y: 1 })
    expect(inner?.width).toBe(2)
    expect(inner?.trigger.x).toBeCloseTo(20 - grow)
    expect(inner?.trigger.y).toBeCloseTo(3.6 - grow)
    expect(inner?.trigger.w).toBeCloseTo(2 + grow * 2)
    expect(inner?.trigger.h).toBeCloseTo(0.4 + grow * 2)
  })

  it('안쪽 문은 연결을 달아도 꼴이 그대로다 — 가로로 긴 문은 가운데 쪽이 옆이어도 normal 이 짧은 변 축, 도착은 문 앞', () => {
    // 60 × 40 층 동쪽 반쪽, 벽에서 멀리 선 가로 2 m 문(편집기 x 50 · y 20) — 가운데 쪽 큰 축은 x 지만 문은 x 를 따라 선다.
    const floor = (extra: Record<string, unknown>) =>
      buildScene({ data: { floor: DEMO_FLOOR_1F, canvas: { width: 60, height: 40 }, marks: [door('X', 50, 20, 2, 0.4, extra)], items: [] }, floors: DEMO_FLOORS })
    const plain = floor({})
    const linked = floor({ link: DEMO_FLOOR_2F })
    expect(plain.openings[0]).toEqual(linked.openings[0])
    const portal = linked.portals[0]
    expect(portal?.normal).toEqual({ x: 0, y: 1 })
    expect(portal?.width).toBeCloseTo(2)
    const arrived = arrivalPose(linked, DEMO_FLOOR_2F)
    // 문(x 50~52 · y 19.6~20)의 앞(아래 — 가운데 쪽)에 서서 문 쪽이 아니라 방 쪽(+y)을 본다.
    expect(arrived.x).toBeCloseTo(51)
    expect(arrived.y).toBeGreaterThan(20)
    expect(arrived.yaw).toBeCloseTo(Math.PI / 2)
    // 세로로 긴 문은 x 축 normal — 가운데(x 30)가 왼쪽이라 −x.
    const tall = buildScene({
      data: { floor: DEMO_FLOOR_1F, canvas: { width: 60, height: 40 }, marks: [door('Y', 50, 25, 0.4, 2, { link: DEMO_FLOOR_2F })], items: [] },
      floors: DEMO_FLOORS,
    })
    expect(tall.portals[0]?.normal).toEqual({ x: -1, y: 0 })
    expect(tall.portals[0]?.width).toBeCloseTo(2)
  })

  it('잠김 — 층 목록에 없으면 「없는 층」, 비활성이면 「비활성 층」', () => {
    const scene = buildScene(demoFloorInput())
    const locks = Object.fromEntries(scene.portals.map((portal) => [portal.markId, [portal.target, portal.targetParam, portal.locked]]))
    expect(locks).toEqual({
      [DEMO_IDS.doorEast]: ['C2 1F', 'C2-1F', LOCK_INACTIVE],
      [DEMO_IDS.doorInner]: ['C3 1F', 'C3-1F', LOCK_MISSING],
      [DEMO_IDS.shutterNorth]: ['C1 2F', 'C1-2F', null],
    })
    // markId 차례.
    expect(scene.portals.map((portal) => portal.markId)).toEqual([DEMO_IDS.doorEast, DEMO_IDS.doorInner, DEMO_IDS.shutterNorth])
  })

  it('연결 층은 펼친 link 와 모양 값 look.link 둘 다 읽고, 자기 층 · 빈 값은 통로가 아니다', () => {
    const scene = tinyFloor([
      door('L1', 2, 9.6, 2, 0.4, { look: { link: 'C1-2F' } }),
      door('L2', 6, 9.6, 2, 0.4, { link: 'C1-1F' }),
      door('L3', 10, 9.6, 2, 0.4, { link: '  ' }),
      door('L4', 14, 9.6, 2, 0.4, { link: 7 }),
    ])
    expect(scene.portals.map((portal) => [portal.markId, portal.target])).toEqual([['L1', 'C1 2F']])
    expect(scene.openings).toHaveLength(4)
  })
})

describe('buildScene — 설비', () => {
  it('놓였고 도면이 있고 기준일에 아직 빠지지 않은 설비만 그린다', () => {
    const scene = buildScene(demoFloorInput())
    const ids = scene.units.map((unit) => unit.id)
    expect(ids).toHaveLength(9)
    expect(ids).not.toContain(DEMO_IDS.unplacedUnit)
    expect(ids).not.toContain(DEMO_IDS.floorlessUnit)
    expect(ids).not.toContain(DEMO_IDS.exitedUnit)
    // 반출 날이 기준일 뒤면 그린다 · 기준일이 없으면 반출 날을 보지 않는다.
    expect(ids).toContain('DEMO-EQ-06')
    const undated = buildScene({ data: { ...demoFloor1FData(), asOf: '' }, floors: DEMO_FLOORS })
    expect(undated.units.map((unit) => unit.id)).toContain(DEMO_IDS.exitedUnit)
  })

  it('데이터 창 줄은 정해진 칸 차례 · 빈 값 뺌, 지연 · 비가동은 끝에 한 줄씩', () => {
    const scene = buildScene(demoFloorInput())
    const facts = (id: string) => scene.units.find((unit) => unit.id === id)?.facts.map((fact) => [fact.name, fact.value])
    expect(facts('DEMO-EQ-01')).toEqual([
      ['공정소분류', 'DEMO-공정A'],
      ['공정구분', 'Main'],
      ['투자구분', '신규'],
      ['사용기준', '양산'],
      ['반입일정', '2026-10-05'],
      ['반입실적', '2026-10-07'],
      ['반입상태', '완료'],
      ['Qual일정', '2026-11-02'],
      ['Qual실적', '2026-11-04'],
      ['Qual상태', '완료'],
      ['단계', '가용'],
    ])
    expect(facts(DEMO_IDS.delayedUnit)?.at(-1)).toEqual(['지연', '2026-11-25 ~ 2026-12-10'])
    expect(facts(DEMO_IDS.offlineUnit)?.at(-1)).toEqual(['비가동', '2026-12-01 ~'])
    // 공백뿐인 사용기준은 뺀다.
    expect(facts('DEMO-EQ-04')?.map(([name]) => name)).toEqual(['공정소분류', '공정구분', '투자구분', '정지일정', '단계'])
    // 호기 정보 창 줄이 없으면 설비 data 의 공정 · 단계만.
    expect(facts(DEMO_IDS.sheetlessUnit)).toEqual([
      ['공정소분류', 'DEMO-공정C'],
      ['단계', '가용'],
    ])
    for (const unit of scene.units) {
      const order = unit.facts.map((fact) => FACT_COLUMNS.indexOf(fact.name as (typeof FACT_COLUMNS)[number])).filter((index) => index >= 0)
      expect(order).toEqual([...order].sort((a, b) => a - b))
    }
  })

  it('구간 원소 꼴 — 글은 그대로, 객체는 시작 ~ 끝, 그 밖은 짧은 JSON', () => {
    const scene = tinyFloor([], [
      {
        id: 'U1',
        placed: true,
        x: 2,
        y: 2,
        w: 2,
        h: 2,
        delays: ['2026-12 중', { start: '2026-12-01', end: '2026-12-05' }, { from: '2026-12-07' }, [null, null], 5],
      },
    ])
    expect(scene.units[0]?.facts.at(-1)).toEqual({ name: '지연', value: '2026-12 중, 2026-12-01 ~ 2026-12-05, 2026-12-07 ~, [null,null], 5' })
  })

  it('범례 — 채움 색이 같은(대소문자 무시) 면 칸 이름에서 끝 「 n대」(소수 포함)를 뗀다', () => {
    const scene = buildScene(demoFloorInput())
    const legend = Object.fromEntries(scene.units.map((unit) => [unit.id, unit.legend]))
    expect(legend['DEMO-EQ-01']).toBe('그룹 A')
    expect(legend['DEMO-EQ-04']).toBe('그룹 B')
    expect(legend[DEMO_IDS.delayedUnit]).toBe('지연')
    expect(legend[DEMO_IDS.storageUnit]).toBe('보관')
    // 범례 칸은 그룹 A 채움을 소문자로 싣는다 — 글 꼴이 실제로 달라야 대소문자 무시를 시험한다.
    expect(DEMO_FILLS.groupA.toLowerCase()).not.toBe(DEMO_FILLS.groupA)
    // 범례에 없는 채움은 null.
    const stray = TOKENS.palettes.light.SPACE_GUIDE
    expect(Object.values(DEMO_FILLS).map((fill) => fill.toLowerCase())).not.toContain(stray.toLowerCase())
    const plain = buildScene({ data: { ...demoFloor1FData(), items: [{ id: 'U1', placed: true, x: 1, y: 1, w: 2, h: 2, fill: stray }] }, floors: DEMO_FLOORS })
    expect(plain.units[0]?.fill).toBe(stray)
    expect(plain.units[0]?.legend).toBeNull()
  })

  it('높이 — 같은 공정은 같은 높이(값 고정), 보관은 보관 높이, 범위 안', () => {
    const scene = buildScene(demoFloorInput())
    const height = (id: string) => scene.units.find((unit) => unit.id === id)?.height
    expect(height('DEMO-EQ-01')).toBe(height('DEMO-EQ-02'))
    expect(height('DEMO-EQ-01')).toBe(height('DEMO-EQ-03'))
    expect(height('DEMO-EQ-04')).toBe(height('DEMO-EQ-06'))
    expect(height(DEMO_IDS.storageUnit)).toBe(STORAGE_HEIGHT_M)
    expect([unitHeight('DEMO-공정A', false), unitHeight('DEMO-공정B', false), unitHeight('DEMO-공정C', false)]).toEqual([2.27, 2.55, 2.65])
    expect(unitHeight('', false)).toBe(UNIT_HEIGHT_M)
    for (const detail of ['A', 'B', 'DEMO-공정D', '아주 긴 공정 이름 DEMO']) {
      const value = unitHeight(detail, false)
      expect(value).toBeGreaterThanOrEqual(UNIT_HEIGHT_M - UNIT_HEIGHT_SPREAD_M)
      expect(value).toBeLessThanOrEqual(UNIT_HEIGHT_M + UNIT_HEIGHT_SPREAD_M)
    }
  })
})

const AS_OF = '2026-12-14'
/** 기준일 전에 반입한 실물 · 기준일 뒤에 들어올 반입 예정. */
const ARRIVED = { realFrom: '2026-01-05' }
const PLANNED = { realFrom: '2027-02-01' }

/** 기준일을 실은 작은 층(캔버스 20 × 10). asOf null 이면 기준일 칸이 없다. */
function datedFloor(items: unknown[], asOf: string | null = AS_OF): FloorScene {
  const data: Record<string, unknown> = { floor: DEMO_FLOOR_1F, canvas: { width: 20, height: 10 }, marks: [], items }
  if (asOf !== null) data['asOf'] = asOf
  return buildScene({ data, floors: DEMO_FLOORS })
}

function unitAt(id: string, x: number, y: number, w: number, h: number, extra: Record<string, unknown> = {}): Record<string, unknown> {
  return { id, placed: true, x, y, w, h, ...extra }
}

function drawn(scene: FloorScene): string[] {
  return scene.units.map((unit) => unit.id)
}

describe('unitState — 기준일 판정(층 보기 그림과 같음)', () => {
  it('기준일이 없거나 날짜가 아니면 모두 보이고 모두 반입한 것으로 본다', () => {
    for (const asOf of ['', '2026/12/14', 'x']) {
      expect(unitState({ exitOn: '2026-01-01', realFrom: null }, asOf)).toMatchObject({ visible: true, real: true, exitPlan: false, stopped: false })
    }
  })

  it('반출/이설 날 당일부터 빠지고, 실물시작일 당일부터 반입한 것이다(「처음부터」 0000-01-01 포함)', () => {
    expect(unitState({ exitOn: AS_OF }, AS_OF)).toMatchObject({ visible: false, exitPlan: false })
    expect(unitState({ exitOn: '2026-12-15' }, AS_OF)).toMatchObject({ visible: true, exitPlan: true })
    expect(unitState({ realFrom: AS_OF }, AS_OF).real).toBe(true)
    expect(unitState({ realFrom: '0000-01-01' }, AS_OF).real).toBe(true)
    expect(unitState({ realFrom: '2026-12-15' }, AS_OF).real).toBe(false)
    // 날짜 꼴이 아닌 실물시작일 · 없는 실물시작일은 반입 전.
    expect(unitState({ realFrom: '2026.01.05' }, AS_OF).real).toBe(false)
    expect(unitState({}, AS_OF)).toMatchObject({ visible: true, real: false })
  })

  it('정지 중은 정지 날 ≤ 기준일 < 반출/이설 날, 지연 구간은 끝 날을 빼고 비가동 구간은 끝 날까지 든다', () => {
    expect(unitState({ stopOn: '2026-12-01', exitOn: '2027-01-01' }, AS_OF).stopped).toBe(true)
    expect(unitState({ stopOn: '2026-12-01' }, AS_OF).stopped).toBe(false)
    const ending: UnitState = unitState({ delays: [['2026-12-01', AS_OF]], offline: [['2026-12-01', AS_OF]] }, AS_OF)
    expect([ending.delay, ending.offline]).toEqual([false, true])
    const open = unitState({ delays: [['2026-12-01', null]], offline: [['2026-12-14', 'nope']] }, AS_OF)
    expect([open.delay, open.offline]).toEqual([true, true])
    // 시작이 날짜가 아니거나 배열이 아닌 원소는 건너뛴다.
    expect(unitState({ delays: [[null, null], '2026-12-01', { from: '2026-12-01' }], offline: 'x' }, AS_OF)).toMatchObject({ delay: false, offline: false })
    expect(unitState({ delays: [['2026-12-15', null]] }, AS_OF).delay).toBe(false)
  })
})

describe('buildScene — 겹친 반입 예정 숨기기(층 보기 그림과 같음)', () => {
  it('그날 보이고 반입한 호기와 넓이가 겹친 반입 전 호기는 그리지 않고 부딪히지도 않는다', () => {
    const covered = unitAt('P', 4, 3, 4, 3, PLANNED)
    const scene = datedFloor([unitAt('R', 2, 2, 4, 3, ARRIVED), covered, unitAt('N', 5, 4, 2, 2, { realFrom: null }), unitAt('F', 12, 2, 4, 3, PLANNED)])
    expect(drawn(scene)).toEqual(['R', 'F'])
    expect(scene.obstacles).toHaveLength(scene.walls.length + 2)
    const hiddenRect = { x: 4, y: 10 - 6, w: 4, h: 3 }
    expect(scene.obstacles).not.toContainEqual(hiddenRect)
  })

  it('맞닿음 · 소수 끝 오차는 겹침이 아니다(저장 정밀도로 끝을 맞춰 견줌)', () => {
    expect(drawn(datedFloor([unitAt('R', 2, 2, 4, 3, ARRIVED), unitAt('P', 6, 2, 4, 3, PLANNED)]))).toEqual(['R', 'P'])
    expect(drawn(datedFloor([unitAt('R', 0.1, 2, 0.2, 3, ARRIVED), unitAt('P', 0.3, 2, 4, 3, PLANNED)]))).toEqual(['R', 'P'])
    // 소수 자리(`decimals`)가 끝을 정한다 — 한 자리면 2.96 끝은 3 으로 맞춰 2.98 과 겹치고, 두 자리면 겹치지 않는다.
    const near = [unitAt('R', 0, 2, 2.96, 3, ARRIVED), unitAt('P', 2.98, 2, 4, 3, PLANNED)]
    expect(drawn(datedFloor(near))).toEqual(['R'])
    const fine = buildScene({ data: { floor: DEMO_FLOOR_1F, canvas: { width: 20, height: 10 }, asOf: AS_OF, decimals: 2, items: near }, floors: DEMO_FLOORS })
    expect(drawn(fine)).toEqual(['R', 'P'])
  })

  it('반입 전끼리만 겹치면 둘 다 그린다 · 실물시작일 당일이면 반입한 호기로 덮는다', () => {
    expect(drawn(datedFloor([unitAt('P1', 2, 2, 4, 3, PLANNED), unitAt('P2', 3, 3, 4, 3, { realFrom: null })]))).toEqual(['P1', 'P2'])
    expect(drawn(datedFloor([unitAt('R', 2, 2, 4, 3, { realFrom: AS_OF }), unitAt('P', 3, 3, 4, 3, PLANNED)]))).toEqual(['R'])
  })

  it('모듈은 Main 설비 묶음째 — 반입 전 모듈 하나라도 덮이면 묶음의 반입 전 모듈을 모두 숨기고 반입한 모듈은 남긴다', () => {
    const scene = datedFloor([
      unitAt('R', 2, 2, 3, 3, ARRIVED),
      unitAt('G1', 4, 2, 2, 2, { ...PLANNED, group: 'DEMO-MAIN-1' }),
      unitAt('G2', 10, 2, 2, 2, { ...PLANNED, group: 'DEMO-MAIN-1' }),
      unitAt('G3', 13, 2, 2, 2, { ...ARRIVED, group: 'DEMO-MAIN-1' }),
      // 다른 묶음의 반입 전 모듈은 숨은 모듈과 겹쳐도 남는다(덮는 쪽은 반입한 호기뿐).
      unitAt('H1', 10.5, 2.5, 2, 2, { ...PLANNED, group: 'DEMO-MAIN-2' }),
    ])
    expect(drawn(scene)).toEqual(['R', 'G3', 'H1'])
  })

  it('같은 묶음 모듈끼리의 겹침은 셈하지 않는다', () => {
    const items = [unitAt('G1', 2, 2, 4, 3, { ...ARRIVED, group: 'DEMO-MAIN-1' }), unitAt('G2', 3, 3, 4, 3, { ...PLANNED, group: 'DEMO-MAIN-1' })]
    expect(drawn(datedFloor(items))).toEqual(['G1', 'G2'])
  })

  it('「필요 단축」 표시 호기는 숨기지 않고, 묶음에 표시 모듈이 있으면 묶음을 숨기지 않는다(표시는 s · m · l · x 만)', () => {
    const real = unitAt('R', 2, 2, 6, 6, ARRIVED)
    expect(drawn(datedFloor([real, unitAt('P', 3, 3, 2, 2, { ...PLANNED, layer: 's' })]))).toEqual(['R', 'P'])
    expect(drawn(datedFloor([real, unitAt('P', 3, 3, 2, 2, { ...PLANNED, layer: 'z' })]))).toEqual(['R'])
    const marked = [
      real,
      unitAt('G1', 3, 3, 2, 2, { ...PLANNED, group: 'DEMO-MAIN-1' }),
      unitAt('G2', 12, 3, 2, 2, { ...PLANNED, group: 'DEMO-MAIN-1', layer: 'm' }),
    ]
    expect(drawn(datedFloor(marked))).toEqual(['R', 'G1', 'G2'])
  })

  it('기준일이 없으면 숨기지 않는다(반출 날도 보지 않음)', () => {
    const items = [unitAt('R', 2, 2, 4, 3, { ...ARRIVED, exitOn: '2026-01-01' }), unitAt('P', 3, 3, 4, 3, PLANNED)]
    expect(drawn(datedFloor(items, null))).toEqual(['R', 'P'])
    expect(drawn(datedFloor(items, 'x'))).toEqual(['R', 'P'])
  })

  it('반출 뒤 — 기존 설비가 빠지는 날부터 그 자리의 반입 예정이 보이고, 반입 날부터는 반입한 호기다', () => {
    const items = [unitAt('OLD', 2, 2, 6, 3, { ...ARRIVED, exitOn: '2027-03-01' }), unitAt('NEW', 2, 2, 6, 3, { realFrom: '2027-03-05' })]
    expect(drawn(datedFloor(items, AS_OF))).toEqual(['OLD'])
    expect(drawn(datedFloor(items, '2027-02-28'))).toEqual(['OLD'])
    expect(drawn(datedFloor(items, '2027-03-01'))).toEqual(['NEW'])
    expect(drawn(datedFloor(items, '2027-03-05'))).toEqual(['NEW'])
  })
})

describe('buildScene — 테 판정(도면 paintUnit 과 같음)', () => {
  const items = [
    unitAt('R', 1, 1, 3, 2, ARRIVED),
    unitAt('P', 6, 1, 3, 2, PLANNED),
    unitAt('X', 11, 1, 3, 2, { ...ARRIVED, exitOn: '2027-03-01' }),
    unitAt('PX', 16, 1, 3, 2, { ...PLANNED, exitOn: '2027-06-01' }),
  ]
  const rings = (asOf: string | null) => datedFloor(items, asOf).units.map((unit) => [unit.id, unit.pre, unit.exitPlan, unitRing(unit)])

  it('실물이 없으면 반입 전, 실물이 있고 반출/이설 날이 남았으면 반출/이설 예정 — 둘 다면 반입 전이 이긴다', () => {
    expect(rings(AS_OF)).toEqual([
      ['R', false, false, null],
      ['P', true, false, 'pre'],
      ['X', false, true, 'exit'],
      ['PX', true, true, 'pre'],
    ])
  })

  it('기준일이 없거나 날짜가 아니면 테가 없다', () => {
    for (const asOf of [null, 'x']) {
      expect(rings(asOf)).toEqual([
        ['R', false, false, null],
        ['P', false, false, null],
        ['X', false, false, null],
        ['PX', false, false, null],
      ])
    }
  })

  it('픽스처 — 1F 는 반입 전 · 반출/이설 예정 한 대씩, 2F 는 반입 전 한 대다', () => {
    const marked = (scene: FloorScene) => scene.units.flatMap((unit) => (unitRing(unit) ? [[unit.id, unitRing(unit)]] : []))
    expect(marked(buildScene(demoFloorInput()))).toEqual([
      [DEMO_IDS.preUnit, 'pre'],
      [DEMO_IDS.exitUnit, 'exit'],
    ])
    expect(marked(buildScene(demoFloorInput(DEMO_FLOOR_2F)))).toEqual([['DEMO-EQ-23', 'pre']])
  })

  it('반입 전 상자도 부딪힌다 — 지나가지 못하고 설 자리도 아니다', () => {
    const scene = buildScene(demoFloorInput())
    const pre = scene.units.find((unit) => unit.id === DEMO_IDS.preUnit)
    if (!pre) throw new Error('반입 전 설비가 없다')
    expect(scene.obstacles).toContainEqual(pre.rect)
    expect(isFree(pre.rect.x + pre.rect.w / 2, pre.rect.y + pre.rect.h / 2, scene)).toBe(false)
  })
})

describe('coveredUnitIds', () => {
  const state = (real: boolean, visible = true): UnitState => ({ ...unitState({}, ''), real, visible })
  const cover = (id: string, box: Rect, real: boolean, extra: Partial<CoverUnit> = {}): CoverUnit => ({ id, box, group: null, layer: false, state: state(real), ...extra })

  it('그날 빠진 호기는 덮지 않고, 빠진 반입 전 호기는 숨김 판정에 들지 않는다', () => {
    const gone = cover('R', { x: 0, y: 0, w: 4, h: 4 }, true, { state: state(true, false) })
    expect([...coveredUnitIds([gone, cover('P', { x: 1, y: 1, w: 2, h: 2 }, false)])]).toEqual([])
    const goneLater = cover('Q', { x: 1, y: 1, w: 2, h: 2 }, false, { state: state(false, false) })
    expect([...coveredUnitIds([cover('R', { x: 0, y: 0, w: 4, h: 4 }, true), goneLater])]).toEqual([])
  })

  it('그날 빠진 모듈의 「필요 단축」 표시도 묶음을 지킨다(층 보기 그림과 같음)', () => {
    const units = [
      cover('R', { x: 0, y: 0, w: 4, h: 4 }, true),
      cover('G1', { x: 1, y: 1, w: 2, h: 2 }, false, { group: 'DEMO-MAIN-1' }),
      cover('G2', { x: 9, y: 1, w: 2, h: 2 }, true, { group: 'DEMO-MAIN-1', layer: true, state: state(true, false) }),
    ]
    expect([...coveredUnitIds(units)]).toEqual([])
    expect([...coveredUnitIds(units.slice(0, 2))]).toEqual(['G1'])
  })
})

describe('buildScene — 바닥 칠 · 기둥', () => {
  it('영역 · 동선 · 발자국 · 베이 · 도형 · 글자를 색 hex 와 함께 싣는다', () => {
    const scene = buildScene(demoFloorInput())
    const decals = Object.fromEntries(scene.decals.map((decal) => [decal.markId, decal]))
    expect(Object.keys(decals).sort()).toEqual(['DEMO-MK-AR1', 'DEMO-MK-BY1', 'DEMO-MK-FP1', 'DEMO-MK-SP1', 'DEMO-MK-TX1', 'DEMO-MK-ZN1', 'DEMO-MK-ZN2'])
    // 색 키 · 선 처음 값이 고르는 색이 서로 달라야 어느 색을 골랐는지 가린다.
    const picked = [DEMO_MARK_COLORS.blue, DEMO_PALETTE.accent, DEMO_MARK_COLORS.green, DEMO_PALETTE.text, DEMO_MARK_COLORS.violet, DEMO_MARK_COLORS.gray]
    expect(new Set(picked).size).toBe(picked.length)
    expect(decals['DEMO-MK-ZN1']).toMatchObject({ kind: 'zone', color: DEMO_MARK_COLORS.blue, label: 'DEMO 베이 A', keepOut: false })
    // 동선은 색 키가 비면 선 처음 값 accent → 색 묶음 accent.
    expect(decals['DEMO-MK-AR1']).toMatchObject({ kind: 'arrow', color: DEMO_PALETTE.accent })
    // 발자국은 모양 값 look.line 의 색 키.
    expect(decals['DEMO-MK-FP1']).toMatchObject({ kind: 'footprints', color: DEMO_MARK_COLORS.green, rot: 90 })
    // 베이는 선 처음 값 ink → 색 묶음 text.
    expect(decals['DEMO-MK-BY1']).toMatchObject({ kind: 'bay', color: DEMO_PALETTE.text, label: 'B12' })
    expect(decals['DEMO-MK-SP1']).toMatchObject({ kind: 'shape', color: DEMO_MARK_COLORS.violet })
    expect(decals['DEMO-MK-TX1']).toMatchObject({ kind: 'text', color: DEMO_MARK_COLORS.gray, label: 'DEMO 라인 A' })
  })

  it('모르는 색 키는 빈 글, rot 은 0 · 90 · 180 · 270 밖이면 0', () => {
    const scene = tinyFloor([
      { id: 'Z', kind: 'zone', x: 1, y: 1, w: 3, h: 3, rot: 45, color: 'nope' },
      { id: 'Y', kind: 'zone', x: 5, y: 1, w: 3, h: 3, rot: -90, color: '' },
    ])
    expect(scene.decals.map((decal) => [decal.color, decal.rot])).toEqual([
      ['', 0],
      ['', 270],
    ])
  })
})

describe('buildScene — 처음 자리', () => {
  it('도면 가운데가 막히면 1 m 격자에서 가운데에 가장 가까운 빈 칸, 가장 멀리 트인 쪽을 본다(값 고정)', () => {
    const scene = buildScene(demoFloorInput())
    expect(scene.spawn).toEqual({ x: 29.5, y: 17.5, yaw: 0, pitch: 0 })
    for (const rect of scene.obstacles) expect(hits(scene.spawn, rect, BODY_RADIUS_M + 0.3)).toBe(false)
    for (const portal of scene.portals) expect(inside(scene.spawn, portal.trigger)).toBe(false)
  })

  it('도면 가운데가 비면 거기', () => {
    const scene = buildScene(demoFloorInput(DEMO_FLOOR_2F))
    expect([scene.spawn.x, scene.spawn.y]).toEqual([20, 15])
  })

  it('큰 도면 · 많은 설비에서도 고리를 넓혀 빈 칸을 찾는다', () => {
    // 도면 가운데를 큰 설비가 덮어 격자를 50 고리 넘게 훑는다.
    const items = [
      ...Array.from({ length: 400 }, (_, index) => ({ id: `U${index}`, placed: true, x: (index % 20) * 20 + 1, y: Math.floor(index / 20) * 20 + 1, w: 18, h: 18 })),
      { id: 'BIG', placed: true, x: 150, y: 150, w: 100, h: 100 },
    ]
    const scene = tinyFloor([], items, { width: 400, height: 400 })
    expect(scene.spawn.x).not.toBe(200)
    for (const rect of scene.obstacles) expect(hits(scene.spawn, rect, BODY_RADIUS_M + 0.3)).toBe(false)
  })
})

describe('arrivalPose', () => {
  it('온 층으로 되돌아가는 통로 앞 ARRIVE_OFFSET_M 에 서서 방 안쪽을 본다', () => {
    const first = buildScene(demoFloorInput())
    expect(arrivalPose(first, DEMO_FLOOR_2F)).toEqual({ x: 30, y: ARRIVE_OFFSET_M, yaw: Math.PI / 2, pitch: 0 })
    const second = buildScene(demoFloorInput(DEMO_FLOOR_2F))
    const back = arrivalPose(second, 'C1-1F')
    expect(back.x).toBe(20)
    expect(back.y).toBeCloseTo(30 - ARRIVE_OFFSET_M)
    expect(back.yaw).toBeCloseTo(-Math.PI / 2)
  })

  it('도착 자리는 빈 곳이고 어느 통로 띠에도 걸리지 않는다(바로 되돌아가지 않음)', () => {
    for (const floor of [DEMO_FLOOR_1F, DEMO_FLOOR_2F]) {
      const scene = buildScene(demoFloorInput(floor))
      for (const from of [DEMO_FLOOR_1F, DEMO_FLOOR_2F, 'C2 1F', null]) {
        const pose = arrivalPose(scene, from)
        for (const rect of scene.obstacles) expect(hits(pose, rect, BODY_RADIUS_M)).toBe(false)
        for (const portal of scene.portals) expect(inside(pose, portal.trigger)).toBe(false)
      }
    }
  })

  it('이어진 통로가 없으면 markId 차례 첫 통로 앞, 통로가 없으면 spawn', () => {
    const scene = buildScene(demoFloorInput())
    const pose = arrivalPose(scene, 'C9 9F')
    expect(pose.x).toBeCloseTo(60 - ARRIVE_OFFSET_M)
    expect(pose.y).toBe(29)
    expect(pose.yaw).toBeCloseTo(Math.PI)
    const bare = tinyFloor([])
    expect(arrivalPose(bare, DEMO_FLOOR_2F)).toEqual(bare.spawn)
  })

  it('같은 층으로 이어진 통로가 여럿이면 markId 차례 첫째', () => {
    const scene = tinyFloor([door('B2', 12, 9.6, 2, 0.4, { link: DEMO_FLOOR_2F }), door('B1', 4, 9.6, 2, 0.4, { link: DEMO_FLOOR_2F })])
    expect(arrivalPose(scene, DEMO_FLOOR_2F).x).toBe(5)
  })

  it('통로 앞이 막혀 있으면 normal 쪽으로 0.5 m 씩 민다', () => {
    // 북쪽 문 가운데 (5, 0) 앞 2.2 m 자리를 설비(장면 y 1.5 ~ 3)가 덮는다 → 3 + 반지름 뒤 첫 0.5 m 걸음(3.7).
    const scene = tinyFloor([door('D', 4, 9.6, 2, 0.4, { link: DEMO_FLOOR_2F })], [{ id: 'U', placed: true, x: 3, y: 7, w: 4, h: 1.5 }])
    const pose = arrivalPose(scene, DEMO_FLOOR_2F)
    expect(pose.x).toBe(5)
    expect(pose.y).toBeCloseTo(ARRIVE_OFFSET_M + 1.5)
  })
})

describe('buildScene — 틀린 data', () => {
  it('꼴이 틀린 칸은 건너뛰고 던지지 않는다', () => {
    const bad: unknown[] = [
      null,
      undefined,
      42,
      'x',
      [],
      { canvas: 'x', items: 'x', marks: 7, legend: 5, sheet: [] },
      {
        floor: 9,
        canvas: { width: -1, height: Number.NaN },
        items: [null, 1, { id: 'U', placed: true, x: 'a' }, { id: '', placed: true, x: 1, y: 1, w: 1, h: 1 }, { id: 'V', placed: true, x: 1, y: 1, w: 0, h: 1 }],
        marks: [null, 'm', { kind: 'door' }, { id: 'M', kind: 'door', x: 1, y: 1, w: 1, h: Number.POSITIVE_INFINITY }, { id: 'Q', kind: 'mystery', x: 1, y: 1, w: 1, h: 1 }],
        legend: { entries: [null, { look: 'fill', fill: 3, label: null }] },
        sheet: { columns: [null, 4], rows: [{ id: 'U', cells: 'no' }, null] },
        markColors: 'x',
        palette: null,
      },
    ]
    for (const data of bad) {
      const scene = buildScene({ data: data as Record<string, unknown>, floors: [] })
      expect(scene.units).toHaveLength(0)
      expect(scene.portals).toHaveLength(0)
      expect(scene.walls.length).toBeGreaterThan(0)
      expect(Number.isFinite(scene.spawn.x) && Number.isFinite(scene.spawn.y)).toBe(true)
    }
    expect(() => buildScene(null as unknown as Parameters<typeof buildScene>[0])).not.toThrow()
    expect(() => buildScene({ data: demoFloor1FData(), floors: [null, { label: 3 }] as unknown as typeof DEMO_FLOORS })).not.toThrow()
  })

  it('층 목록이 틀리면 모든 통로가 「없는 층」 으로 잠긴다', () => {
    const scene = buildScene({ data: demoFloor1FData(), floors: 'x' as unknown as typeof DEMO_FLOORS })
    expect(scene.portals.map((portal) => portal.locked)).toEqual([LOCK_MISSING, LOCK_MISSING, LOCK_MISSING])
    expect(scene.floorParam).toBe('C1-1F')
  })
})

describe('설비 면 색 · 표지 · 판정', () => {
  const LIGHT = TOKENS.palettes.light
  const painted = (data: Record<string, unknown> = demoFloorPaintData(), theme?: 'light' | 'dark') => {
    const scene = buildScene({ data, floors: DEMO_FLOORS, ...(theme ? { theme } : {}) })
    return (id: string): UnitBox => {
      const found = scene.units.find((unit) => unit.id === id)
      if (!found) throw new Error(`${id} 가 장면에 없다`)
      return found
    }
  }
  /** 합성 층의 설비 하나만 고쳐 다시 짓는다. */
  const patched = (id: string, change: Record<string, unknown>, rest: Record<string, unknown> = {}) => {
    const data = demoFloorPaintData()
    const items = (data['items'] as Record<string, unknown>[]).map((item) => (item['id'] === id ? { ...item, ...change } : item))
    return painted({ ...data, ...rest, items })(id)
  }

  it('필요 단축 호기는 구간 토큰으로 칠하고 범례 이름이 구간이다', () => {
    const unit = painted()(DEMO_IDS.shortModuleA)
    expect([unit.paint, unit.fill, unit.ink]).toEqual(['short-m', LIGHT.SPACE_SHORT_FILLS.m, LIGHT.SPACE_SHORT_INKS.m])
    expect(unit.legend).toBe('8–14일')
    expect(painted()(DEMO_IDS.dimUnit).dim).toBe(true)
    expect(unit.dim).toBe(false)
  })

  it('고정한 날에는 지연 · 보관 면을 칠하지 않고 낱말만 남긴다', () => {
    const held = painted()(DEMO_IDS.delayedPinnedUnit)
    expect([held.paint, held.fill, held.marks]).toEqual(['given', DEMO_FILLS.groupB, ['delay']])
    expect(held.legend).toBe('그룹 B')
    // 고정이 풀리면 지연 면이고, 서버 범례에 그 칸이 없어도 이름이 선다.
    const free = patched(DEMO_IDS.delayedPinnedUnit, {}, { asOfPinned: '' })
    expect([free.paint, free.fill, free.marks, free.legend]).toEqual(['delay', LIGHT.SPACE_UNIT_DELAY_FILL, ['delay'], '지연'])
    expect(patched(DEMO_IDS.dimUnit, { storage: true }, { asOfPinned: null }).legend).toBe('보관')
  })

  it('배지는 그린 모듈마다 같은 표지 글을 싣는다', () => {
    const unitOf = painted()
    for (const id of [DEMO_IDS.shortModuleA, DEMO_IDS.shortModuleB]) {
      expect(unitOf(id).sign).toEqual({ text: '−10일', strong: true })
      expect(unitOf(id).lead).toEqual([{ name: '필요 단축', value: '−10일 · D-5' }])
    }
    expect([unitOf(DEMO_IDS.dimUnit).sign, unitOf(DEMO_IDS.dimUnit).lead]).toEqual([null, []])
  })

  it('고정이 아니면 배지를 읽지 않는다', () => {
    for (const asOfPinned of ['', null, undefined, 3]) {
      const unit = patched(DEMO_IDS.shortModuleA, {}, { asOfPinned })
      expect([unit.sign, unit.lead]).toEqual([null, []])
    }
  })

  it('판정이 없는 호기는 live 가 null 이다', () => {
    const unit = painted()(DEMO_IDS.liveNone)
    expect([unit.live, unit.sign, unit.lead, unit.legend]).toEqual([null, null, [], null])
    expect([unit.paint, unit.fill, unit.marks]).toEqual(['given', DEMO_LIVE_FILLS.absent, ['stopped']])
    // 모르는 부호도 판정이 아니다.
    expect(patched(DEMO_IDS.liveDown, { live: { code: 'broken', name: '고장', lines: [] } }).live).toBeNull()
  })

  it('판정은 서버가 정한 면 · 이름 · 짧은 글 · 줄을 원천 표지와 함께 싣는다', () => {
    const unitOf = painted()
    const down = unitOf(DEMO_IDS.liveDown)
    expect([down.paint, down.fill, down.legend, down.live?.mark]).toEqual(['given', DEMO_LIVE_FILLS.down, '고장', DEMO_LIVE_MARK])
    expect(down.sign).toEqual({ text: '고장', strong: false })
    // 첫 줄 「상태 고장」 은 범례 자리의 이름을 되풀이해 뺀다.
    expect(down.lead).toEqual([{ name: '이어진 시간', value: '2시간 10분' }])
    const watch = unitOf(DEMO_IDS.liveWatch)
    expect([watch.sign, watch.legend]).toEqual([{ text: '−14%', strong: true }, '−14% · 들여다볼 설비'])
    expect(watch.lead.map((fact) => fact.name)).toEqual(['기준과의 차이', '무리 가운데 값', '무리와의 차이', '4주 효율', '실적 있는 날'])
    expect(unitOf(DEMO_IDS.liveUnknown).live?.hatch).toBe(true)
    // 짧은 글이 없는 판정은 표지가 없고, 원천 표지가 없는 답(실제 원천)은 빈 글이다.
    const mixed = unitOf(DEMO_IDS.liveMixed)
    expect([mixed.sign, mixed.live?.hatch, mixed.legend]).toEqual([null, true, '−6% 아래 · 모델 섞어 견줌'])
    expect(patched(DEMO_IDS.liveDown, {}, { live: { kind: 'state', notes: [] } }).live?.mark).toBe('')
  })

  it('테마를 주면 어두운 팔레트로 푼다', () => {
    const DARK = TOKENS.palettes.dark
    const unitOf = painted(undefined, 'dark')
    const short = unitOf(DEMO_IDS.shortModuleA)
    expect([short.fill, short.ink]).toEqual([DARK.SPACE_SHORT_FILLS.m, DARK.SPACE_SHORT_INKS.m])
    expect(short.fill).not.toBe(LIGHT.SPACE_SHORT_FILLS.m)
    // 서버가 정한 면은 이미 테마별 hex 라 그대로다.
    expect(unitOf(DEMO_IDS.liveDown).fill).toBe(DEMO_LIVE_FILLS.down)
    const bare = { ...demoFloorPaintData(), items: [{ id: 'U1', placed: true, x: 1, y: 1, w: 2, h: 2 }] }
    expect(painted(bare, 'dark')('U1').fill).toBe(DARK.SPACE_UNIT_DEFAULT_FILL)
    expect(painted(bare)('U1').fill).toBe(LIGHT.SPACE_UNIT_DEFAULT_FILL)
  })

  it('모르는 구간 글자는 서버 색으로 돌아간다', () => {
    const unit = patched(DEMO_IDS.shortModuleA, { layer: 'xl' })
    expect([unit.paint, unit.fill, unit.legend]).toEqual(['given', DEMO_FILLS.groupA, null])
  })
})

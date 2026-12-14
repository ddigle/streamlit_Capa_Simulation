// Purpose: 시험 — 3D 보기 장면 짓기(좌표 뒤집기 · 벽 끊기 · 구멍 변 · 통로 · 잠김 · 데이터 창 줄 · 범례 · 높이 · 처음 자리 · 도착 자리 · 틀린 data).
import { describe, expect, it } from 'vitest'
import { ARRIVE_OFFSET_M, BODY_RADIUS_M, CEILING_M, DOOR_HEIGHT_M, PORTAL_DEPTH_M, SHUTTER_HEIGHT_M, STORAGE_HEIGHT_M, UNIT_HEIGHT_M, UNIT_HEIGHT_SPREAD_M, WALL_THICK_M } from './dims.ts'
import { DEMO_FLOORS, DEMO_FLOOR_1F, DEMO_FLOOR_2F, DEMO_IDS, demoFloor1FData, demoFloorInput } from './fixtures.ts'
import { FACT_COLUMNS, LOCK_INACTIVE, LOCK_MISSING, arrivalPose, buildScene, floorLabelOf, sameFloor, unitHeight } from './scene.ts'
import type { FloorScene, Pose, Rect } from './types.ts'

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
    const plain = tinyFloor([], [{ id: 'U1', placed: true, x: 1, y: 1, w: 2, h: 2, fill: '#123456' }])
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

describe('buildScene — 바닥 칠 · 기둥', () => {
  it('영역 · 동선 · 발자국 · 베이 · 도형 · 글자를 색 hex 와 함께 싣는다', () => {
    const scene = buildScene(demoFloorInput())
    const decals = Object.fromEntries(scene.decals.map((decal) => [decal.markId, decal]))
    expect(Object.keys(decals).sort()).toEqual(['DEMO-MK-AR1', 'DEMO-MK-BY1', 'DEMO-MK-FP1', 'DEMO-MK-SP1', 'DEMO-MK-TX1', 'DEMO-MK-ZN1', 'DEMO-MK-ZN2'])
    expect(decals['DEMO-MK-ZN1']).toMatchObject({ kind: 'zone', color: '#0154C6', label: 'DEMO 베이 A', keepOut: false })
    expect(decals['DEMO-MK-AR1']).toMatchObject({ kind: 'arrow', color: '#0F766E' })
    expect(decals['DEMO-MK-FP1']).toMatchObject({ kind: 'footprints', color: '#2F9E44', rot: 90 })
    expect(decals['DEMO-MK-BY1']).toMatchObject({ kind: 'bay', color: '#1F2933', label: 'B12' })
    expect(decals['DEMO-MK-SP1']).toMatchObject({ kind: 'shape', color: '#7048E8' })
    expect(decals['DEMO-MK-TX1']).toMatchObject({ kind: 'text', color: '#868E96', label: 'DEMO 라인 A' })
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

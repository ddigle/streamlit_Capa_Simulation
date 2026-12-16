// Purpose: 시험 — 좁은 통로에서 비켜 서는 자리(aisleStand.ts)와 그것을 고르는 설비 앞 자세(mapPick.ts frontOfUnit): 이름판이 세 폭의 칸에 다 들어 읽히는가 · 정면이 트인 설비는 그대로인가 · 다시 골라도 같은 자리인가 · 낮은 설비 · 모듈 · 가림 · 통로 띠 · 이름판 없는 설비.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { aisleStand } from './aisleStand.ts'
import { PLATE_RISE, STAND_CLEAR_M, STAND_VIEW_M } from './dims.ts'
import { DEMO_FLOORS, demoFloor1FData, demoFloor2FData } from './fixtures.ts'
import { frontOfUnit, squareToUnit } from './mapPick.ts'
import { gazeTarget, isFree } from './motion.ts'
import { buildScene } from './scene.ts'
import type { FloorScene, Portal, Pose, Rect, UnitBox, Vec2 } from './types.ts'
import { plateOnScreen } from './walkView.ts'

/** 폭 1600 · 1280 · 390 화면의 3D 칸과 머리 조각 아래 끝 · 발치 위 끝(px). */
const PANES = [
  { w: 1302, h: 778, top: 50, foot: 651 },
  { w: 982, h: 578, top: 50, foot: 451 },
  { w: 356, h: 622, top: 88, foot: 476 },
] as const

function unit(id: string, rect: Rect, height = 2.4): UnitBox {
  const tokens = TOKENS.palettes.light
  return { id, label: `SAMPLE-${id}`, rect, height, fill: tokens.SPACE_UNIT_DEFAULT_FILL, ink: tokens.SPACE_UNIT_DEFAULT_INK, paint: 'default', dim: false, marks: [], sign: null, live: null, stage: '가용', detail: 'DEMO-공정', storage: false, pre: false, exitPlan: false, legend: null, facts: [], lead: [] }
}

/** 설비 5 × 5 가 gap 틈으로 늘어선 층 — 가운데 G22 는 사방이 이웃이다. */
function grid(w: number, h: number, gap: number, height = 2.4, columns: Rect[] = [], portals: Portal[] = []): { scene: FloorScene; middle: UnitBox } {
  const units: UnitBox[] = []
  for (let row = 0; row < 5; row += 1) {
    for (let col = 0; col < 5; col += 1) units.push(unit(`G${row}${col}`, { x: 6 + col * (w + gap), y: 6 + row * (h + gap), w, h }, height))
  }
  const scene: FloorScene = {
    floorLabel: 'C1 1F',
    floorParam: 'C1-1F',
    epoch: null,
    size: { w: 12 + 5 * (w + gap), h: 12 + 5 * (h + gap) },
    ceiling: 4.2,
    walls: [],
    openings: [],
    portals,
    columns: columns.map((rect) => ({ rect })),
    decals: [],
    units,
    obstacles: [...units.map((item) => item.rect), ...columns],
    spawn: { x: 2, y: 2, yaw: 0, pitch: 0 },
  }
  const middle = units[12]
  if (!middle) throw new Error('가운데 설비가 없다')
  return { scene, middle }
}

function must(pose: Pose | null): Pose {
  if (!pose) throw new Error('설 자리가 없다')
  return pose
}

/** 그 자세에서 설비가 읽히지 않는 까닭들 — 시선이 다른 데 · 칸마다 이름판이 밖이거나 머리 조각 · 발치에 덮임 · 글이 작음. */
function unread(item: UnitBox, pose: Pose, scene: FloorScene): string[] {
  const out: string[] = []
  const seen = gazeTarget(pose, scene)?.id
  if (seen !== item.id) out.push(`시선이 ${seen ?? '없음'}`)
  if (!isFree(pose.x, pose.y, scene)) out.push('막힌 자리')
  for (const pane of PANES) {
    const box = plateOnScreen(item, pose, pane)
    if (!box || box.x < 0 || box.y < pane.top || box.x + box.w > pane.w || box.y + box.h > pane.foot) out.push(`칸 ${pane.w} 밖`)
    else if (box.w < 80 || box.h < 20) out.push(`칸 ${pane.w} 에서 작음`)
  }
  return out
}

describe('좁은 통로 — 비켜 서서 이름판을 본다', () => {
  it('설비 크기 · 통로 폭 · 키가 달라도 가운데 설비의 이름판이 세 폭의 칸에 다 들어 읽히고 시선이 그 설비에 닿는다', () => {
    const misses: string[] = []
    for (const [w, h] of [[6, 4], [4, 6], [3, 2], [2, 2]] as const) {
      for (const gap of [0.8, 1, 1.2, 1.5, 2]) {
        for (const height of [2, 2.4, 2.8]) {
          const { scene, middle } = grid(w, h, gap, height)
          const pose = must(frontOfUnit(middle, scene.spawn, scene))
          const why = unread(middle, pose, scene)
          if (why.length) misses.push(`${w}×${h} 틈 ${gap} 키 ${height}: ${why.join(' · ')}`)
        }
      }
    }
    expect(misses).toEqual([])
  })

  it('면을 바로 보던 자리는 같은 통로에서 이름판이 칸 밖이었다(고치기 전의 꼴)', () => {
    const { scene, middle } = grid(6, 4, 1.5, 2.8)
    expect(unread(middle, must(squareToUnit(middle, scene.spawn, scene)), scene)).toEqual(['칸 1302 밖', '칸 982 밖', '칸 356 밖'])
  })

  it('고개는 키 큰 설비에서 이름판 위 끝이 들 만큼만 들고, 낮은 설비에서는 들지 않는다', () => {
    const tall = grid(6, 4, 1.5, 2.8)
    const low = grid(6, 4, 1.5, 2)
    const up = must(frontOfUnit(tall.middle, tall.scene.spawn, tall.scene))
    expect(up.pitch).toBeGreaterThan(0.1)
    expect(must(frontOfUnit(low.middle, low.scene.spawn, low.scene)).pitch).toBe(0)
    // 이름판 위 끝이 눈길 가운데에서 PLATE_RISE 만큼 위에 닿는다.
    const pane = PANES[0]
    const perM = pane.h / 2 / Math.tan((70 * Math.PI) / 360)
    expect((pane.h / 2 - (plateOnScreen(tall.middle, up, pane)?.y ?? 0)) / perM).toBeCloseTo(PLATE_RISE, 1)
  })

  it('점수가 같은 자리 가운데 지금 자리에서 가까운 쪽이고, 그 자리에서 다시 골라도 자리가 바뀌지 않는다', () => {
    const { scene, middle } = grid(6, 4, 1.5)
    const spots = new Set<string>()
    for (const from of [{ x: 2, y: 2 }, { x: 40, y: 2 }, { x: 2, y: 30 }, { x: 40, y: 30 }] satisfies Vec2[]) {
      const pose = must(frontOfUnit(middle, from, scene))
      expect(frontOfUnit(middle, pose, scene)).toEqual(pose)
      const side = (value: number, centre: number) => Math.sign(Math.round((value - centre) * 100))
      expect(side(pose.x, middle.rect.x + 3)).toBe(side(from.x, middle.rect.x + 3))
      expect(side(pose.y, middle.rect.y + 2)).toBe(side(from.y, middle.rect.y + 2))
      spots.add(`${pose.x},${pose.y}`)
    }
    expect(spots.size).toBe(4)
  })

  it('눈높이보다 낮은 설비는 고개를 숙여 이름판을 본다 — 이웃이 높아도 낮아도', () => {
    const misses: string[] = []
    for (const gap of [0.9, 1.5, 2.5]) {
      for (const low of [0.9, 1.2, 1.5]) {
        for (const around of [2.4, low]) {
          const { scene, middle } = grid(6, 4, gap, around)
          const item = { ...middle, height: low }
          const floor = { ...scene, units: scene.units.map((other) => (other.id === item.id ? item : other)) }
          const pose = must(frontOfUnit(item, floor.spawn, floor))
          const why = unread(item, pose, floor)
          if (why.length || pose.pitch >= 0) misses.push(`틈 ${gap} 키 ${low} 이웃 ${around}: 고개 ${pose.pitch} ${why.join(' · ')}`)
        }
      }
    }
    expect(misses).toEqual([])
  })

  it('붙어 선 모듈 — 멀리 트인 정면이 이웃 모듈에 가리면 제 이름판이 보이는 자리로 간다', () => {
    const { scene } = grid(6, 4, 1.5)
    const modules = [0, 1, 2].map((at) => unit(`M${at}`, { x: 21 + at * 2, y: 17, w: 2, h: 4 }))
    const units = [...scene.units.filter((item) => item.id !== 'G22'), ...modules]
    const floor = { ...scene, units, obstacles: units.map((item) => item.rect) }
    for (const item of modules) expect(unread(item, must(frontOfUnit(item, floor.spawn, floor)), floor)).toEqual([])
  })

  it('이름판 한쪽 끝만 가리는 기둥 · 눈길만 막는 낮은 설비가 앞에 있어도 그 자리에는 서지 않는다', () => {
    const { scene, middle } = grid(6, 4, 1.5)
    const { x, y } = middle.rect
    const near: Vec2 = { x: x + 5, y: y - 1 }
    const first = must(aisleStand(middle, near, scene))
    expect([Math.sign(first.x - x - 3), first.y < y]).toEqual([1, true])
    // 북쪽 면 이름판의 서쪽 끝 앞 — 가운데는 보이고 끝이 가린다.
    const post: Rect = { x: x + 2.2, y: y - 0.3, w: 0.25, h: 0.25 }
    const posted = { ...scene, columns: [{ rect: post }], obstacles: [...scene.obstacles, post] }
    expect(gazeTarget(first, posted)?.id).toBe(middle.id)
    const aside = must(aisleStand(middle, near, posted))
    expect(aside).not.toEqual(first)
    expect(unread(middle, aside, posted)).toEqual([])
    // 첫 자리와 이름판 사이의 키 1.7 설비 — 이름판은 그 위로 보이지만 눈길은 그 설비에 닿는다.
    const low = unit('LOW', { x: (first.x + x + 3) / 2 - 0.1, y: (first.y + y) / 2 - 0.1, w: 0.2, h: 0.2 }, 1.7)
    const blocked = { ...scene, units: [...scene.units, low], obstacles: [...scene.obstacles, low.rect] }
    expect(gazeTarget(first, blocked)?.id).toBe('LOW')
    const other = must(aisleStand(middle, near, blocked))
    expect(unread(middle, other, blocked)).toEqual([])
  })

  it('이름판 앞에 기둥이 선 면은 피하고, 통로 띠 안에는 서지 않는다', () => {
    const bare = grid(6, 4, 1.5)
    const near: Vec2 = { x: bare.middle.rect.x + 3, y: bare.middle.rect.y - 1 }
    const first = must(aisleStand(bare.middle, near, bare.scene))
    expect(first.y).toBeLessThan(bare.middle.rect.y)
    // 북쪽 면 이름판 앞 — 사람은 지나갈 수 있지만(0.75 m 남음) 이름판 가운데를 가린다.
    const column: Rect = { x: bare.middle.rect.x + 2.7, y: bare.middle.rect.y - 0.6, w: 0.6, h: 0.6 }
    const hidden = grid(6, 4, 1.5, 2.4, [column])
    const pose = must(aisleStand(hidden.middle, near, hidden.scene))
    expect(pose.y).toBeGreaterThan(hidden.middle.rect.y)
    expect(unread(hidden.middle, pose, hidden.scene)).toEqual([])
    const band: Portal = { markId: 'M', kind: 'door', label: '문', center: { x: first.x, y: first.y }, normal: { x: 0, y: 1 }, width: 2, trigger: { x: first.x - 1, y: first.y - 1, w: 2, h: 2 }, target: 'C1 2F', targetParam: 'C1-2F', locked: null }
    const beside = grid(6, 4, 1.5, 2.4, [], [band])
    const clear = must(aisleStand(beside.middle, near, beside.scene))
    expect(Math.abs(clear.x - first.x) >= 1 || Math.abs(clear.y - first.y) >= 1).toBe(true)
  })

  it('옆면에 이름판이 없는 작은 설비 · 몸이 들지 못하는 통로는 비켜 설 자리가 없어 정면 셈 그대로다', () => {
    for (const { scene, middle } of [grid(0.9, 0.9, 1.5), grid(6, 4, 0.6)]) {
      expect(aisleStand(middle, scene.spawn, scene)).toBeNull()
      expect(frontOfUnit(middle, scene.spawn, scene)).toEqual(squareToUnit(middle, scene.spawn, scene))
    }
  })
})

describe('설비 앞 — 정면이 트인 설비', () => {
  it('정면 STAND_CLEAR_M 이상에서 그 설비를 보는 자리는 어디서 골라도 그대로다', () => {
    let kept = 0
    for (const data of [demoFloor1FData(), demoFloor2FData()]) {
      const floor = buildScene({ data, floors: DEMO_FLOORS })
      for (const from of [floor.spawn, { x: 1, y: 1 }, { x: floor.size.w - 1, y: floor.size.h - 1 }]) {
        for (const item of floor.units) {
          const square = must(squareToUnit(item, from, floor))
          const { x, y, w, h } = item.rect
          const gap = Math.hypot(Math.max(x - square.x, 0, square.x - x - w), Math.max(y - square.y, 0, square.y - y - h))
          if (gap < STAND_CLEAR_M - 1e-6) continue
          kept += 1
          expect(frontOfUnit(item, from, floor)).toEqual(square)
        }
      }
    }
    expect(kept).toBeGreaterThan(0)
    expect(STAND_VIEW_M).toBeGreaterThan(STAND_CLEAR_M)
  })
})

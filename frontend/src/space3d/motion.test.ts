// Purpose: 시험 — 3D 보기 움직임 · 시선(motion.ts): 방향 규약(three 카메라와 맞댐) · 벽 따라 미끄러짐 · 모서리 · 큰 dt 뚫림 없음 · 도면 묶음 · 시선 가장 가까운 것 · 가림 · 원뿔 · 핀 가림 줄(firstBlock) · 통로 띠 · 키 묶음.
import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { BODY_RADIUS_M, EYE_M, GAZE_RANGE_M, LOOK_RAD_PER_PX, PITCH_LIMIT_RAD, PORTAL_DEPTH_M, RUN_MPS, TURN_RAD_PER_S, WALK_MPS } from './dims.ts'
import {
  MAX_STEP_S,
  MOVE_CODES,
  STILL,
  firstBlock,
  forwardOf,
  gazeTarget,
  isFree,
  keysToInput,
  lookBy,
  lookDirection,
  portalAt,
  rightOf,
  seesPoint,
  stepPose,
  wrapYaw,
  type MoveInput,
  type World,
} from './motion.ts'
import type { Column, FloorScene, Portal, Pose, Rect, UnitBox, WallSeg } from './types.ts'

const R = BODY_RADIUS_M
const FRAME = 1 / 60

function unit(id: string, rect: Rect, height = 2.4): UnitBox {
  const tokens = TOKENS.palettes.light
  return { id, label: `SAMPLE-${id}`, rect, height, fill: tokens.SPACE_UNIT_DEFAULT_FILL, ink: tokens.SPACE_UNIT_DEFAULT_INK, paint: 'default', dim: false, marks: [], sign: null, live: null, stage: '가용', detail: 'DEMO-공정', storage: false, pre: false, exitPlan: false, legend: null, facts: [], lead: [] }
}

function wall(a: [number, number], b: [number, number], height = 4.2, thickness = 0.3): WallSeg {
  return { a: { x: a[0], y: a[1] }, b: { x: b[0], y: b[1] }, thickness, height }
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

// 작은 합성 층 20 m × 12 m — 바깥 벽 넷(북쪽 벽은 x 8 ~ 12 에 반입구 구멍), 설비 둘, 기둥 하나.
// 북쪽 구멍은 C1 2F 로 가는 통로, 동쪽 벽 안쪽 띠는 잠긴 통로다.
const W = 20
const H = 12
const T = 0.3
const NORTH_PORTAL = portal('M-N', { x: 8, y: 0, w: 4, h: PORTAL_DEPTH_M }, [10, 0], [0, 1])
const EAST_PORTAL = portal('M-E', { x: W - PORTAL_DEPTH_M, y: 5, w: PORTAL_DEPTH_M, h: 2 }, [W, 6], [-1, 0], '비활성 층')
const U1 = unit('U1', { x: 6, y: 4, w: 2, h: 2 })
const U2 = unit('U2', { x: 12, y: 4, w: 2, h: 2 })
const COLUMN: Column = { rect: { x: 10, y: 8, w: 0.6, h: 0.6 } }
const SCENE: FloorScene = {
  floorLabel: 'C1 1F',
  floorParam: 'C1-1F',
  epoch: null,
  size: { w: W, h: H },
  ceiling: 4.2,
  walls: [
    wall([-T, -T / 2], [8, -T / 2]),
    wall([12, -T / 2], [W + T, -T / 2]),
    wall([-T, H + T / 2], [W + T, H + T / 2]),
    wall([-T / 2, 0], [-T / 2, H]),
    wall([W + T / 2, 0], [W + T / 2, H]),
  ],
  openings: [{ markId: 'M-N', kind: 'shutter', rect: { x: 8, y: 0, w: 4, h: 0.5 }, side: 'n', height: 3.6 }],
  portals: [NORTH_PORTAL, EAST_PORTAL],
  columns: [COLUMN],
  decals: [],
  units: [U1, U2],
  obstacles: [
    { x: -T, y: -T, w: 8 + T, h: T },
    { x: 12, y: -T, w: W - 12 + T, h: T },
    { x: -T, y: H, w: W + 2 * T, h: T },
    { x: -T, y: 0, w: T, h: H },
    { x: W, y: 0, w: T, h: H },
    U1.rect,
    U2.rect,
    COLUMN.rect,
  ],
  spawn: { x: 3, y: 9, yaw: 0, pitch: 0 },
}

function pose(x: number, y: number, yaw = 0, pitch = 0): Pose {
  return { x, y, yaw, pitch }
}

function move(partial: Partial<MoveInput>): MoveInput {
  return { ...STILL, ...partial }
}

/** 1/60 s 걸음으로 seconds 만큼 걷는다 — 틀마다 자리를 받아 본다. */
function walk(from: Pose, input: MoveInput, seconds: number, world: World, each?: (p: Pose) => void): Pose {
  let current = from
  for (let frame = 0; frame < Math.round(seconds / FRAME); frame += 1) {
    current = stepPose(current, input, FRAME, world)
    each?.(current)
  }
  return current
}

describe('방향 규약 — 도면 · 3D · 그리는 쪽이 같은 식', () => {
  it('yaw 0 이면 앞은 +x, 오른쪽은 +y(도면 아래)이고, yaw π/2 이면 앞이 +y · 오른쪽이 −x 다', () => {
    expect(forwardOf(0).x).toBeCloseTo(1, 12)
    expect(forwardOf(0).y).toBeCloseTo(0, 12)
    expect(rightOf(0).x).toBeCloseTo(0, 12)
    expect(rightOf(0).y).toBeCloseTo(1, 12)
    expect(forwardOf(Math.PI / 2).y).toBeCloseTo(1, 12)
    expect(rightOf(Math.PI / 2).x).toBeCloseTo(-1, 12)
  })

  it('앞 걸음은 +x, 오른쪽 옆 걸음(strafe +)은 +y 로 가고, turn + 는 yaw 를 늘린다', () => {
    const start = pose(3, 9)
    const ahead = stepPose(start, move({ forward: 1 }), 0.1, SCENE)
    expect(ahead.x).toBeCloseTo(3 + WALK_MPS * 0.1, 9)
    expect(ahead.y).toBeCloseTo(9, 9)
    const right = stepPose(start, move({ strafe: 1 }), 0.1, SCENE)
    expect(right.x).toBeCloseTo(3, 9)
    expect(right.y).toBeCloseTo(9 + WALK_MPS * 0.1, 9)
    const turned = stepPose(start, move({ turn: 1 }), 0.1, SCENE)
    expect(turned.yaw).toBeCloseTo(TURN_RAD_PER_S * 0.1, 12)
    expect(turned.x).toBe(3)
    expect(turned.y).toBe(9)
    expect(stepPose(start, move({ turn: -1 }), 0.1, SCENE).yaw).toBeLessThan(0)
  })

  it('오른쪽으로 돌면(yaw 증가) 앞 방향이 옛 오른쪽으로 기운다', () => {
    for (const yaw of [0, 0.7, Math.PI / 2, -2.3, 3]) {
      const eps = 1e-5
      const before = forwardOf(yaw)
      const after = forwardOf(yaw + eps)
      const side = rightOf(yaw)
      expect((after.x - before.x) / eps).toBeCloseTo(side.x, 4)
      expect((after.y - before.y) / eps).toBeCloseTo(side.y, 4)
    }
  })

  it('마우스 오른쪽은 yaw 증가, 위로(dy 음수)는 pitch 증가이고 pitch 는 ±PITCH_LIMIT_RAD 에 묶인다', () => {
    const start = pose(3, 9, 0.2, 0.1)
    expect(lookBy(start, 10, 0).yaw).toBeCloseTo(0.2 + 10 * LOOK_RAD_PER_PX, 12)
    expect(lookBy(start, 0, -10).pitch).toBeCloseTo(0.1 + 10 * LOOK_RAD_PER_PX, 12)
    expect(lookBy(start, 0, 10).pitch).toBeLessThan(0.1)
    expect(lookBy(start, 0, -1e6).pitch).toBe(PITCH_LIMIT_RAD)
    expect(lookBy(start, 0, 1e6).pitch).toBe(-PITCH_LIMIT_RAD)
    expect(lookBy(start, Number.NaN, Number.NaN)).toEqual(start)
    const moved = lookBy(start, 5, 5)
    expect([moved.x, moved.y]).toEqual([3, 9])
  })

  it('three 카메라가 눈에서 lookDirection 쪽을 보면 화면 오른쪽이 (−sin yaw, 0, cos yaw) — 도면 오른쪽과 같다', () => {
    const camera = new THREE.PerspectiveCamera()
    for (const yaw of [0, 0.7, Math.PI / 2, Math.PI - 0.01, -2.3]) {
      for (const pitch of [0, 0.5, -0.8, 1.1]) {
        const dir = lookDirection({ yaw, pitch })
        expect(Math.hypot(dir.x, dir.y, dir.z)).toBeCloseTo(1, 12)
        camera.position.set(4, EYE_M, 7)
        camera.lookAt(4 + dir.x, EYE_M + dir.y, 7 + dir.z)
        camera.updateMatrixWorld()
        const screenRight = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion)
        const screenAhead = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion)
        expect(screenRight.x).toBeCloseTo(-Math.sin(yaw), 6)
        expect(screenRight.y).toBeCloseTo(0, 6)
        expect(screenRight.z).toBeCloseTo(Math.cos(yaw), 6)
        expect(screenAhead.x).toBeCloseTo(dir.x, 6)
        expect(screenAhead.y).toBeCloseTo(dir.y, 6)
        expect(screenAhead.z).toBeCloseTo(dir.z, 6)
        // 도면 오른쪽(x, y) 을 3D (X, Z) 로 옮긴 것과 같다 — 눈길 × 위 = 화면 오른쪽.
        const side = rightOf(yaw)
        expect(screenRight.x).toBeCloseTo(side.x, 6)
        expect(screenRight.z).toBeCloseTo(side.y, 6)
        const cross = new THREE.Vector3(dir.x, dir.y, dir.z).cross(new THREE.Vector3(0, 1, 0)).normalize()
        expect(cross.distanceTo(screenRight)).toBeLessThan(1e-6)
      }
    }
  })

  it('yaw 는 [−π, π) 로 감기고 그 안의 값은 그대로다', () => {
    expect(wrapYaw(0.5)).toBe(0.5)
    expect(wrapYaw(-Math.PI)).toBe(-Math.PI)
    expect(wrapYaw(Math.PI)).toBeCloseTo(-Math.PI, 12)
    expect(wrapYaw(18)).toBeCloseTo(18 - 6 * Math.PI, 9)
    expect(wrapYaw(Number.NaN)).toBe(0)
    let spun = pose(3, 9)
    for (let frame = 0; frame < 100; frame += 1) spun = stepPose(spun, move({ turn: 1 }), 0.1, SCENE)
    expect(spun.yaw).toBeGreaterThanOrEqual(-Math.PI)
    expect(spun.yaw).toBeLessThan(Math.PI)
    expect(Math.cos(spun.yaw)).toBeCloseTo(Math.cos(100 * 0.1 * TURN_RAD_PER_S), 9)
  })
})

describe('걷기 — 빠르기 · 시간', () => {
  it('앞 + 옆을 함께 눌러도 빠르기는 같고(대각선이 빠르지 않음), Shift 는 달리기 빠르기다', () => {
    const start = pose(3, 9)
    const both = stepPose(start, move({ forward: 1, strafe: 1 }), 0.1, SCENE)
    expect(Math.hypot(both.x - 3, both.y - 9)).toBeCloseTo(WALK_MPS * 0.1, 9)
    const run = stepPose(start, move({ forward: 1, run: true }), 0.1, SCENE)
    expect(run.x - 3).toBeCloseTo(RUN_MPS * 0.1, 9)
    const over = stepPose(start, move({ forward: 5 }), 0.1, SCENE)
    expect(over.x - 3).toBeCloseTo(WALK_MPS * 0.1, 9)
  })

  it('dt 는 MAX_STEP_S 에서 잘리고, 0 · 음수 · 수가 아닌 dt 와 멈춘 입력은 자리를 그대로 둔다(pitch 도)', () => {
    const start = pose(3, 9, 0, 0.7)
    const long = stepPose(start, move({ forward: 1 }), 5, SCENE)
    const capped = stepPose(start, move({ forward: 1 }), MAX_STEP_S, SCENE)
    expect(long).toEqual(capped)
    expect(long.pitch).toBe(0.7)
    for (const dt of [0, -1, Number.NaN, Number.POSITIVE_INFINITY]) expect(stepPose(start, move({ forward: 1, turn: 1 }), dt, SCENE)).toEqual(start)
    expect(stepPose(start, STILL, 0.1, SCENE)).toEqual(start)
  })
})

describe('부딪힘 — 미끄러짐 · 모서리 · 뚫림 없음 · 묶음', () => {
  it('설비 옆면에 닿은 채 비스듬히 걸으면 막힌 축은 서고 다른 축으로 미끄러진다', () => {
    // U1 서쪽 면 x = 6 에 몸이 맞닿아 있다(x = 6 − r). 오른쪽 아래로 비스듬히 걷는다.
    const start = pose(6 - R, 4.5, 0.5)
    expect(isFree(start.x, start.y, SCENE)).toBe(true)
    const end = walk(start, move({ forward: 1 }), 0.2, SCENE)
    expect(end.x).toBeCloseTo(6 - R, 9)
    expect(end.y).toBeCloseTo(4.5 + WALK_MPS * 0.2 * Math.sin(0.5), 6)
  })

  it('맞붙은 설비 줄(이음매)을 따라 미끄러져도 이음매에 걸리지 않는다 — 네 면 · 두 방향', () => {
    const column: World = { size: { w: W, h: H }, obstacles: [{ x: 6, y: 2, w: 2, h: 2 }, { x: 6, y: 4, w: 2, h: 2 }] }
    const down = walk(pose(6 - R, 2.5, 0.5), move({ forward: 1 }), 1.5, column)
    expect(down.x).toBeCloseTo(6 - R, 9)
    expect(down.y).toBeCloseTo(2.5 + WALK_MPS * 1.5 * Math.sin(0.5), 6)
    const up = walk(pose(8 + R, 5.5, Math.PI + 0.5), move({ forward: 1 }), 1.5, column)
    expect(up.x).toBeCloseTo(8 + R, 9)
    expect(up.y).toBeCloseTo(5.5 - WALK_MPS * 1.5 * Math.sin(0.5), 6)
    const row: World = { size: { w: W, h: H }, obstacles: [{ x: 2, y: 6, w: 2, h: 2 }, { x: 4, y: 6, w: 2, h: 2 }] }
    const east = walk(pose(2.5, 6 - R, 0.5), move({ forward: 1 }), 1, row)
    expect(east.y).toBeCloseTo(6 - R, 9)
    expect(east.x).toBeCloseTo(2.5 + WALK_MPS * Math.cos(0.5), 6)
    const west = walk(pose(5.5, 8 + R, Math.PI + 0.5), move({ forward: 1 }), 1, row)
    expect(west.y).toBeCloseTo(8 + R, 9)
    expect(west.x).toBeCloseTo(5.5 - WALK_MPS * Math.cos(0.5), 6)
  })

  it('남 · 동 끝(H − r · W − r)을 따라 구멍을 지나 건너편 벽 토막으로 넘어가도 걸리지 않는다', () => {
    const holes: World = {
      size: { w: W, h: H },
      obstacles: [
        { x: -T, y: H, w: 8 + T, h: T },
        { x: 12, y: H, w: W - 12 + T, h: T },
        { x: W, y: -T, w: T, h: 5 + T },
        { x: W, y: 7, w: T, h: H - 7 + T },
      ],
    }
    const south = walk(pose(9, 11, Math.PI / 2 - 0.5), move({ forward: 1 }), 3, holes)
    expect(south.y).toBeCloseTo(H - R, 9)
    expect(south.x).toBeCloseTo(9 + 3 * WALK_MPS * Math.sin(0.5), 6)
    const east = walk(pose(19, 3, 0.5), move({ forward: 1 }), 3, holes)
    expect(east.x).toBeCloseTo(W - R, 9)
    expect(east.y).toBeCloseTo(3 + 3 * WALK_MPS * Math.sin(0.5), 6)
  })

  it('바깥 벽을 따라 걸으면 벽 쪽 축은 r 에 서고 벽을 따라서는 다 간다', () => {
    const start = pose(3, 1, -0.5)
    const end = walk(start, move({ forward: 1 }), 1, SCENE)
    expect(end.y).toBeCloseTo(R, 9)
    expect(end.x).toBeCloseTo(3 + WALK_MPS * Math.cos(0.5), 6)
  })

  it('방 모서리로 비스듬히 밀면 두 벽에 다 닿은 자리(W − r, r)에 선다', () => {
    const end = walk(pose(17, 3, -Math.PI / 4), move({ forward: 1 }), 3, SCENE)
    expect(end.x).toBeCloseTo(W - R, 9)
    expect(end.y).toBeCloseTo(R, 9)
  })

  it('설비 모서리로 여러 각도에서 걸어 들어가도 어느 틀에서도 몸이 설비 · 기둥에 박히지 않는다', () => {
    for (let index = 0; index <= 12; index += 1) {
      const yaw = 0.1 + (index / 12) * 1.4
      for (const run of [false, true]) {
        walk(pose(11, 3, yaw), move({ forward: 1, run }), 1.5, SCENE, (p) => {
          expect(isFree(p.x, p.y, SCENE)).toBe(true)
        })
      }
    }
    // 기둥 둘레를 옆걸음으로 돌아도 같다.
    walk(pose(9, 8.3, 0), move({ forward: 1, strafe: 0.4, turn: 0.6, run: true }), 3, SCENE, (p) => {
      expect(isFree(p.x, p.y, SCENE)).toBe(true)
    })
  })

  it('한 틀에 얇은 판보다 멀리 가도(큰 dt · 달리기) 판을 뚫지 않고 맞닿은 자리에 선다', () => {
    const thin: World = { size: { w: W, h: H }, obstacles: [{ x: 5, y: 0, w: 0.02, h: H }] }
    // 한 틀 0.6 m(달리기 × 0.1 s) — 쪼개지 않으면 몸(지름 0.7 m)이 판(0.02 m)을 넘는다.
    for (const dt of [0.1, 0.5, 30]) {
      const end = stepPose(pose(4.6, 6), move({ forward: 1, run: true }), dt, thin)
      expect(end.x).toBeCloseTo(5 - R, 9)
    }
    // 거꾸로 서쪽으로도.
    const back = stepPose(pose(5.4, 6, Math.PI), move({ forward: 1, run: true }), 1, thin)
    expect(back.x).toBeCloseTo(5.02 + R, 9)
  })

  it('도면 안 [r, W − r] × [r, H − r] 로 묶인다 — 벽 상자가 없어도, 통로 구멍으로도 빠져나가지 않는다', () => {
    const open: World = { size: { w: W, h: H }, obstacles: [] }
    const west = walk(pose(2, 6, Math.PI), move({ forward: 1, run: true }), 2, open)
    expect(west.x).toBeCloseTo(R, 12)
    const south = walk(pose(2, 6, Math.PI / 2), move({ forward: 1, run: true }), 2, open)
    expect(south.y).toBeCloseTo(H - R, 12)
    // 북쪽 벽 구멍(x 8 ~ 12) 한가운데로 걸어 나가도 y 는 r 에 선다.
    const hole = walk(pose(10, 3, -Math.PI / 2), move({ forward: 1 }), 3, SCENE)
    expect(hole.x).toBeCloseTo(10, 9)
    expect(hole.y).toBeCloseTo(R, 9)
    // 몸보다 좁은 도면은 가운데.
    const tiny = stepPose(pose(0.1, 0.4), move({ forward: 1 }), 0.1, { size: { w: 0.5, h: 0.6 }, obstacles: [] })
    expect(tiny.x).toBeCloseTo(0.25, 12)
    expect(tiny.y).toBeCloseTo(0.3, 12)
  })

  it('설비 안에 놓인 몸(잘못 옮긴 자리)도 걸어서 빠져나온다', () => {
    const stuck = pose(7, 5, 0)
    expect(isFree(stuck.x, stuck.y, SCENE)).toBe(false)
    const out = walk(stuck, move({ forward: 1 }), 1, SCENE)
    expect(out.x).toBeGreaterThan(8 + R)
    expect(isFree(out.x, out.y, SCENE)).toBe(true)
  })

  it('isFree — 빈 곳 · 맞닿음은 참, 반지름 안 · 도면 밖 · 수가 아님은 거짓, 꼴이 틀린 상자는 건너뛴다', () => {
    expect(isFree(3, 9, SCENE)).toBe(true)
    expect(isFree(6 - R, 5, SCENE)).toBe(true)
    expect(isFree(5.7, 5, SCENE)).toBe(false)
    // 모서리는 둥글다 — 대각선 거리가 r 보다 멀면 빈 곳.
    expect(isFree(6 - 0.3, 4 - 0.3, SCENE)).toBe(true)
    expect(isFree(6 - 0.2, 4 - 0.2, SCENE)).toBe(false)
    expect(isFree(0.2, 6, SCENE)).toBe(false)
    expect(isFree(W - 0.2, 6, SCENE)).toBe(false)
    expect(isFree(Number.NaN, 6, SCENE)).toBe(false)
    const broken: World = { size: { w: W, h: H }, obstacles: [{ x: Number.NaN, y: 0, w: 1, h: 1 }, { x: 2, y: 2, w: 0, h: 5 }] }
    expect(isFree(2, 3, broken)).toBe(true)
    expect(() => stepPose(pose(1, 3), move({ forward: 1 }), 0.1, broken)).not.toThrow()
  })
})

describe('시선 — 눈길이 향한 설비', () => {
  function gazeWorld(units: UnitBox[], columns: Column[] = [], walls: WallSeg[] = []) {
    return { units, columns, walls }
  }

  it('한가운데 줄이 먼저 닿은 가장 가까운 설비 — 거리는 눈에서 겉면까지', () => {
    const hit = gazeTarget(pose(3, 5), SCENE)
    expect(hit).toEqual({ id: 'U1', distance: 3 })
    // 앞 설비가 없으면 뒤 설비.
    expect(gazeTarget(pose(3, 5), gazeWorld([U2]))).toEqual({ id: 'U2', distance: 9 })
    // 거꾸로 보면 줄 뒤의 설비는 아니다.
    expect(gazeTarget(pose(3, 5, Math.PI), gazeWorld([U1, U2]))).toBeNull()
  })

  it('GAZE_RANGE_M 밖의 설비는 줄 · 원뿔 어느 길로도 고르지 않는다', () => {
    const far = unit('FAR', { x: 3 + GAZE_RANGE_M + 0.5, y: 4, w: 2, h: 2 })
    expect(gazeTarget(pose(3, 5), gazeWorld([far]))).toBeNull()
    const near = unit('NEAR', { x: 3 + GAZE_RANGE_M - 0.5, y: 4, w: 2, h: 2 })
    expect(gazeTarget(pose(3, 5), gazeWorld([near]))?.id).toBe('NEAR')
  })

  it('겉면의 점이 보이는가 — 벽 · 기둥 · 다른 설비가 눈과 그 점 사이에 있으면 가린 것이고, 제 몸 · 점 뒤의 것은 아니다', () => {
    const target = unit('T', { x: 8, y: 4, w: 2, h: 2 })
    const eye = { x: 2, y: 5 }
    const name = { x: 8, y: 2, z: 5 }
    expect(seesPoint(eye, name, target, gazeWorld([target]))).toBe(true)
    expect(seesPoint(eye, name, target, gazeWorld([target, unit('BACK', { x: 11, y: 4, w: 2, h: 2 })], [], [wall([14, 3], [14, 7])]))).toBe(true)
    expect(seesPoint(eye, name, target, gazeWorld([target, unit('FRONT', { x: 5, y: 4, w: 1, h: 2 })]))).toBe(false)
    expect(seesPoint(eye, name, target, gazeWorld([target], [{ rect: { x: 5, y: 4.8, w: 0.4, h: 0.4 } }]))).toBe(false)
    expect(seesPoint(eye, name, target, gazeWorld([target], [], [wall([5, 3], [5, 7])]))).toBe(false)
    // 낮은 설비 너머로는 보인다.
    expect(seesPoint(eye, name, target, gazeWorld([target, unit('LOW', { x: 5, y: 4, w: 1, h: 2 }, 1.2)]))).toBe(true)
  })

  it('pitch 를 따라 줄이 기운다 — 내려다보면 낮은 보관 설비 옆면에, 높이 들면 아무것도 아니다', () => {
    const low = unit('LOW', { x: 4, y: 4, w: 2, h: 2 }, 1.5)
    const down = gazeTarget(pose(2, 5, 0, -0.3), gazeWorld([low]))
    expect(down?.id).toBe('LOW')
    expect(down?.distance).toBeCloseTo(2 / Math.cos(0.3), 9)
    expect(gazeTarget(pose(2, 5, 0, 1), gazeWorld([unit('TALL', { x: 4, y: 4, w: 2, h: 2 })]))).toBeNull()
  })

  it('기둥 · 벽이 먼저 닿으면 그 뒤 설비는 아니다(낮은 벽 너머는 보인다 · 누운 벽도 잰다)', () => {
    const target = unit('T', { x: 8, y: 4, w: 2, h: 2 })
    const eye = pose(2, 5)
    expect(gazeTarget(eye, gazeWorld([target]))?.id).toBe('T')
    expect(gazeTarget(eye, gazeWorld([target], [{ rect: { x: 5, y: 4.5, w: 1, h: 1 } }]))).toBeNull()
    expect(gazeTarget(eye, gazeWorld([target], [], [wall([5, 3], [5, 7], 4.2, 0.2)]))).toBeNull()
    expect(gazeTarget(eye, gazeWorld([target], [], [wall([4.5, 3.5], [6, 6.5], 4.2, 0.2)]))).toBeNull()
    // 눈높이(EYE_M)보다 낮은 벽은 가리지 않는다.
    expect(gazeTarget(eye, gazeWorld([target], [], [wall([5, 3], [5, 7], EYE_M - 0.6, 0.2)]))?.id).toBe('T')
    // 줄이 벽과 나란해도 벽 두께 안을 지나면 가린다(가운데 선에서 두께 절반 안).
    const thick = wall([5, 3], [7, 3], 4.2, 0.4)
    const beyond = unit('B', { x: 8, y: 2, w: 2, h: 2 })
    expect(gazeTarget(pose(2, 3.1), gazeWorld([beyond]))?.id).toBe('B')
    expect(gazeTarget(pose(2, 3.1), gazeWorld([beyond], [], [thick]))).toBeNull()
    expect(gazeTarget(pose(2, 3.3), gazeWorld([unit('B2', { x: 8, y: 3.2, w: 2, h: 2 })], [], [thick]))?.id).toBe('B2')
    // 설비 뒤의 벽은 상관없다.
    expect(gazeTarget(eye, gazeWorld([target], [], [wall([11, 3], [11, 7])]))?.id).toBe('T')
  })

  it('한가운데 줄에 닿은 것이 없으면 GAZE_CONE_RAD 안에서 각이 가장 작은 설비 — 원뿔 밖 · 가린 것은 아니다', () => {
    const eye = pose(2, 5)
    // 줄(z = 5)은 상자(z 5.6 ~ 6.6)를 비껴가지만 가운데는 약 0.15 rad 안이다.
    const side = unit('SIDE', { x: 9, y: 5.6, w: 1, h: 1 })
    const hit = gazeTarget(eye, gazeWorld([side]))
    expect(hit?.id).toBe('SIDE')
    expect(hit?.distance).toBeGreaterThan(7)
    expect(hit?.distance).toBeLessThan(Math.hypot(7.5, 1.1, 0.4))
    // 가운데가 약 0.44 rad 밖이면 고르지 않는다.
    expect(gazeTarget(eye, gazeWorld([unit('WIDE', { x: 9, y: 8, w: 1, h: 1 })]))).toBeNull()
    // 둘 다 원뿔 안이면 각이 작은 것.
    const closer = unit('CLOSER', { x: 9, y: 4.6 - 1, w: 1, h: 1 })
    const straighter = unit('STRAIGHT', { x: 12, y: 5.3, w: 1, h: 1 })
    expect(gazeTarget(eye, gazeWorld([closer, straighter]))?.id).toBe('STRAIGHT')
    // 가운데로 가는 줄이 기둥에 가리면 고르지 않는다.
    expect(gazeTarget(eye, gazeWorld([side], [{ rect: { x: 5, y: 5.2, w: 0.6, h: 0.6 } }]))).toBeNull()
  })

  it('원뿔 길은 다른 설비에 가린 설비를 고르지 않는다', () => {
    // 앞 설비 A 가 시야 오른쪽을 막고, 그 뒤 B 는 A 에 완전히 가린다(한가운데 줄은 둘 다 비껴간다 · A 는 원뿔 밖).
    const front = unit('A-FRONT', { x: 2, y: 0.05, w: 1, h: 2.95 }, 2.8)
    const hidden = unit('B-HIDDEN', { x: 6, y: 0.4, w: 2, h: 0.6 }, 2.4)
    const eye = pose(0, 0, 0, -0.1)
    expect(gazeTarget(eye, gazeWorld([hidden]))?.id).toBe('B-HIDDEN')
    expect(gazeTarget(eye, gazeWorld([front, hidden]))).toBeNull()
    expect(gazeTarget(eye, gazeWorld([hidden, front]))).toBeNull()
    // 가린 후보는 건너뛰고 다음으로 나은 후보를 고른다 — 왼쪽으로 트인 C.
    const open = unit('C-OPEN', { x: 8, y: -1.2, w: 1, h: 0.6 })
    expect(gazeTarget(eye, gazeWorld([front, hidden, open]))?.id).toBe('C-OPEN')
  })

  it('꼴이 틀린 설비 · 벽 · 자세에서도 던지지 않는다', () => {
    const broken = gazeWorld(
      [unit('BAD', { x: Number.NaN, y: 4, w: 2, h: 2 }), unit('ZERO', { x: 4, y: 4, w: 2, h: 2 }, 0), U1],
      [{ rect: { x: 1, y: 1, w: -1, h: 1 } }],
      [wall([5, 5], [5, 5])],
    )
    expect(gazeTarget(pose(3, 5), broken)?.id).toBe('U1')
    expect(gazeTarget(pose(Number.NaN, 5), broken)).toBeNull()
  })
})

describe('핀 가림 줄 — firstBlock', () => {
  const eye = { x: 3, y: EYE_M, z: 5 }

  it('줄을 막는 설비 겉면까지의 거리를 낸다(설비 U1 은 x 6 에서 시작)', () => {
    expect(firstBlock(eye, { x: 9, y: EYE_M, z: 5 }, SCENE)).toBeCloseTo(3, 6)
  })

  it('설비 위로 지나는 줄(높이 2.4 위)은 막지 않는다', () => {
    expect(firstBlock({ x: 3, y: 3, z: 5 }, { x: 9, y: 3.3, z: 5 }, SCENE)).toBeNull()
  })

  it('기둥 · 벽도 막고, 줄 끝보다 먼 것은 막지 않는다', () => {
    expect(firstBlock({ x: 10.3, y: EYE_M, z: 11 }, { x: 10.3, y: EYE_M, z: 6 }, SCENE)).toBeCloseTo(11 - 8.6, 6)
    expect(firstBlock(eye, { x: 5, y: EYE_M, z: 5 }, SCENE)).toBeNull()
    expect(firstBlock({ x: 3, y: EYE_M, z: 1 }, { x: 3, y: EYE_M, z: -2 }, SCENE)).toBeCloseTo(1, 6)
  })

  it('길이 0 · 수가 아닌 점은 null', () => {
    expect(firstBlock(eye, eye, SCENE)).toBeNull()
    expect(firstBlock(eye, { x: Number.NaN, y: 0, z: 0 }, SCENE)).toBeNull()
  })
})

describe('통로 띠', () => {
  it('서 있는 점이 띠 안이면 그 통로 — 잠긴 통로도 낸다, 띠 밖이면 없음', () => {
    expect(portalAt(pose(10, 0.5), SCENE.portals)).toBe(NORTH_PORTAL)
    expect(portalAt(pose(10, PORTAL_DEPTH_M + 0.01), SCENE.portals)).toBeNull()
    expect(portalAt(pose(7.9, 0.5), SCENE.portals)).toBeNull()
    const locked = portalAt(pose(W - 0.5, 6), SCENE.portals)
    expect(locked).toBe(EAST_PORTAL)
    expect(locked?.locked).toBe('비활성 층')
    expect(portalAt(pose(Number.NaN, 0.5), SCENE.portals)).toBeNull()
    expect(portalAt(pose(10, 0.5), [])).toBeNull()
  })

  it('띠가 겹치면 가운데가 가까운 통로', () => {
    const a = portal('A', { x: 0, y: 0, w: 4, h: 4 }, [0, 2], [1, 0])
    const b = portal('B', { x: 2, y: 0, w: 4, h: 4 }, [6, 2], [-1, 0])
    expect(portalAt(pose(2.5, 2), [a, b])?.markId).toBe('A')
    expect(portalAt(pose(3.5, 2), [a, b])?.markId).toBe('B')
  })

  it('반입구 구멍으로 걸어 들어가면 도면 묶음(r) 안에서 통로 띠에 든다', () => {
    let entered: Portal | null = null
    walk(pose(10, 4, -Math.PI / 2), move({ forward: 1 }), 2, SCENE, (p) => {
      expect(p.y).toBeGreaterThanOrEqual(R - 1e-9)
      entered ??= portalAt(p, SCENE.portals)
    })
    expect(entered).toBe(NORTH_PORTAL)
    // 잠긴 동쪽 띠도 걸어서 닿는다.
    const east = walk(pose(16, 6, 0), move({ forward: 1 }), 2, SCENE)
    expect(east.x).toBeCloseTo(W - R, 9)
    expect(portalAt(east, SCENE.portals)?.markId).toBe('M-E')
  })
})

describe('키 묶음 — 글자 자리(code)로 읽는다', () => {
  const input = (...codes: string[]) => keysToInput(new Set(codes))

  it('아무것도 안 누르면 멈춤, 모르는 키는 보지 않는다', () => {
    expect(input()).toEqual(STILL)
    expect(input('KeyX', 'Space', 'KeyW-not')).toEqual(STILL)
  })

  it('W · ↑ 앞, S · ↓ 뒤, A 왼쪽, D 오른쪽, ← · Q 왼쪽 돌기, → · E 오른쪽 돌기, Shift 달리기', () => {
    expect(input('KeyW').forward).toBe(1)
    expect(input('ArrowUp').forward).toBe(1)
    expect(input('KeyS').forward).toBe(-1)
    expect(input('ArrowDown').forward).toBe(-1)
    expect(input('KeyA').strafe).toBe(-1)
    expect(input('KeyD').strafe).toBe(1)
    expect(input('ArrowLeft').turn).toBe(-1)
    expect(input('KeyQ').turn).toBe(-1)
    expect(input('ArrowRight').turn).toBe(1)
    expect(input('KeyE').turn).toBe(1)
    expect(input('ShiftLeft').run).toBe(true)
    expect(input('ShiftRight').run).toBe(true)
    expect(input('KeyW', 'KeyD', 'KeyE', 'ShiftLeft')).toEqual({ forward: 1, strafe: 1, turn: 1, run: true })
  })

  it('맞선 키는 지우고 같은 쪽 두 키는 하나다', () => {
    expect(input('KeyW', 'KeyS').forward).toBe(0)
    expect(input('KeyW', 'ArrowUp').forward).toBe(1)
    expect(input('KeyA', 'KeyD').strafe).toBe(0)
    expect(input('ArrowLeft', 'KeyQ', 'KeyE').turn).toBe(0)
  })

  it('MOVE_CODES 는 keysToInput 가 읽는 키 전부다', () => {
    for (const code of MOVE_CODES) expect(input(code)).not.toEqual(STILL)
    expect([...MOVE_CODES].sort()).toEqual(
      ['ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'KeyA', 'KeyD', 'KeyE', 'KeyQ', 'KeyS', 'KeyW', 'ShiftLeft', 'ShiftRight'].sort(),
    )
  })
})

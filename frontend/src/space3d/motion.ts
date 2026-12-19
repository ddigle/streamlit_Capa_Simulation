// Purpose: 3D 보기 걷기의 움직임 · 시선 순수 함수 — 눌린 키를 움직임으로 바꾸고, 몸 원의 부딪힘 · 미끄러짐 · 도면 묶음, 시선이 향한 설비, 겉면의 점이 보이는지, 들어선 통로를 낸다.
// 방향 규약(그리는 쪽 renderer.ts 도 같은 식 — lookDirection 을 그대로 쓰면 된다): 도면에서 앞 = (cos yaw, sin yaw), 오른쪽 =
// (−sin yaw, cos yaw). yaw 0 이면 앞이 +x, 오른쪽이 +y(도면 아래)이고 오른쪽으로 돌면 yaw 가 는다. 3D(X = x, Y 위, Z = y)에서
// 눈길은 (cos yaw · cos pitch, sin pitch, sin yaw · cos pitch) 이고 화면 오른쪽은 (−sin yaw, 0, cos yaw) 다. yaw 는 [−π, π) 로 감는다.
import {
  BODY_RADIUS_M,
  CEILING_M,
  EYE_M,
  GAZE_CONE_RAD,
  GAZE_RANGE_M,
  LOOK_RAD_PER_PX,
  PITCH_LIMIT_RAD,
  RUN_MPS,
  TURN_RAD_PER_S,
  WALK_MPS,
} from './dims.ts'
import type { FloorScene, Portal, Pose, Rect, UnitBox, Vec2, WallSeg } from './types.ts'

/** 한 틀의 움직임 — 모두 −1..1. strafe + 는 오른쪽, turn + 는 오른쪽(시계)으로 돌기. */
export type MoveInput = { forward: number; strafe: number; turn: number; run: boolean }

/** 움직임이 보는 장면 — 부딪히는 상자 · 도면 크기(m). */
export type World = Pick<FloorScene, 'obstacles' | 'size'>

/** 3D 방향 · 자리(X = 도면 x, Y = 위, Z = 도면 y). */
export type Vec3 = { x: number; y: number; z: number }

export type GazeHit = { id: string; distance: number }

/** 아무것도 누르지 않은 움직임. */
export const STILL: MoveInput = { forward: 0, strafe: 0, turn: 0, run: false }

/** 한 번에 받는 시간의 끝 — 탭이 멈췄다 돌아온 긴 틈에 멀리 뛰지 않는다. */
export const MAX_STEP_S = 0.1

/** 잘게 나눈 한 걸음의 가장 긴 길이 — 몸 반지름의 절반이라 얇은 것도 뚫고 지나가지 않는다. */
const SUB_STEP_M = BODY_RADIUS_M / 2

/** 닿음 · 겹침 판정의 여유(m · m²). 꼭 맞닿은 몸은 빈 자리로 본다. */
const TOUCH_EPS = 1e-9
/** 시선 원뿔 길에서 다른 설비가 가렸다고 볼 때 덜 재는 길이(m) — 맞닿아 선 이웃 상자의 겉면은 가림이 아니다. */
const OCCLUDE_EPS_M = 0.01

const FULL_TURN = Math.PI * 2

// 키는 글자 자리(KeyboardEvent.code)로 읽는다 — 한글 입력기 · 자판 배열과 상관없다.
const FORWARD_CODES = ['KeyW', 'ArrowUp'] as const
const BACK_CODES = ['KeyS', 'ArrowDown'] as const
const LEFT_CODES = ['KeyA'] as const
const RIGHT_CODES = ['KeyD'] as const
const TURN_LEFT_CODES = ['ArrowLeft', 'KeyQ'] as const
const TURN_RIGHT_CODES = ['ArrowRight', 'KeyE'] as const
const RUN_CODES = ['ShiftLeft', 'ShiftRight'] as const

/** keysToInput 가 읽는 글자 자리 전부 — 부르는 쪽이 이 키의 기본 동작(쪽 굴림)을 막고 눌림을 쥘 때 쓴다. */
export const MOVE_CODES: ReadonlySet<string> = new Set<string>([
  ...FORWARD_CODES,
  ...BACK_CODES,
  ...LEFT_CODES,
  ...RIGHT_CODES,
  ...TURN_LEFT_CODES,
  ...TURN_RIGHT_CODES,
  ...RUN_CODES,
])

/** 도면 위 앞 방향(단위 벡터). */
export function forwardOf(yaw: number): Vec2 {
  return { x: Math.cos(yaw), y: Math.sin(yaw) }
}

/** 도면 위 오른쪽 방향(단위 벡터) — 앞을 시계 쪽으로 90° 돌린 것. */
export function rightOf(yaw: number): Vec2 {
  return { x: -Math.sin(yaw), y: Math.cos(yaw) }
}

/** 3D 눈길(단위 벡터) — 카메라는 눈 (x, EYE_M, y) 에서 이쪽을 본다. */
export function lookDirection(pose: Pick<Pose, 'yaw' | 'pitch'>): Vec3 {
  const flat = Math.cos(pose.pitch)
  return { x: Math.cos(pose.yaw) * flat, y: Math.sin(pose.pitch), z: Math.sin(pose.yaw) * flat }
}

/** yaw 를 [−π, π) 로 감는다(그 안의 값은 그대로). 수가 아니면 0. */
export function wrapYaw(yaw: number): number {
  if (!Number.isFinite(yaw)) return 0
  if (yaw >= -Math.PI && yaw < Math.PI) return yaw
  return ((((yaw + Math.PI) % FULL_TURN) + FULL_TURN) % FULL_TURN) - Math.PI
}

function clampPitch(pitch: number): number {
  if (!Number.isFinite(pitch)) return 0
  return Math.min(PITCH_LIMIT_RAD, Math.max(-PITCH_LIMIT_RAD, pitch))
}

function unitValue(value: number): number {
  return Number.isFinite(value) ? Math.min(1, Math.max(-1, value)) : 0
}

function heldAny(codes: ReadonlySet<string>, wanted: readonly string[]): boolean {
  return wanted.some((code) => codes.has(code))
}

/** 눌린 글자 자리 → 움직임. 맞선 두 키는 지우고(앞 + 뒤 = 0), 같은 쪽 두 키는 하나로 센다(W + ↑ = 1). */
export function keysToInput(codes: ReadonlySet<string>): MoveInput {
  const axis = (plus: readonly string[], minus: readonly string[]): number => (heldAny(codes, plus) ? 1 : 0) - (heldAny(codes, minus) ? 1 : 0)
  return {
    forward: axis(FORWARD_CODES, BACK_CODES),
    strafe: axis(RIGHT_CODES, LEFT_CODES),
    turn: axis(TURN_RIGHT_CODES, TURN_LEFT_CODES),
    run: heldAny(codes, RUN_CODES),
  }
}

/** 마우스 끌기 · 잠금 움직임(px)으로 둘러본다 — 오른쪽 = yaw 증가, 위로(dy 음수) = pitch 증가, pitch 는 ±PITCH_LIMIT_RAD. */
export function lookBy(pose: Pose, dxPx: number, dyPx: number): Pose {
  const dx = Number.isFinite(dxPx) ? dxPx : 0
  const dy = Number.isFinite(dyPx) ? dyPx : 0
  return { x: pose.x, y: pose.y, yaw: wrapYaw(pose.yaw + dx * LOOK_RAD_PER_PX), pitch: clampPitch(pose.pitch - dy * LOOK_RAD_PER_PX) }
}

function isRect(rect: Rect): boolean {
  return Number.isFinite(rect.x) && Number.isFinite(rect.y) && Number.isFinite(rect.w) && Number.isFinite(rect.h) && rect.w > 0 && rect.h > 0
}

/** 값이 구간 [start, start + length] 에서 떨어진 거리(안이면 0). */
function gapTo(value: number, start: number, length: number): number {
  return Math.max(start - value, 0, value - (start + length))
}

/** 몸 원이 상자와 겹치나(꼭 맞닿음은 겹침이 아니다). */
function bodyOverlaps(x: number, y: number, rect: Rect): boolean {
  const gx = gapTo(x, rect.x, rect.w)
  const gy = gapTo(y, rect.y, rect.h)
  return gx * gx + gy * gy < BODY_RADIUS_M * BODY_RADIUS_M - TOUCH_EPS
}

/** 도면 안 [r, len − r] 로 묶는다 — 도면이 몸보다 좁으면 가운데. */
function clampInside(value: number, length: number): number {
  if (length < BODY_RADIUS_M * 2) return length / 2
  return Math.min(length - BODY_RADIUS_M, Math.max(BODY_RADIUS_M, value))
}

/**
 * 한 축으로 쓸어 옮긴다 — along 축으로 delta 만큼 가다 상자에 처음 닿는 자리에서 멈춘다(둥근 모서리 그대로).
 * 처음부터 겹친 상자는 보지 않아 갇힌 몸도 빠져나온다. across 는 다른 축의 자리. 다른 축으로 맞닿은 상자(셈 오차로 r 에 조금 못 미친
 * 거리 — 맞붙은 설비 줄 · 벽 토막의 이음매)는 막지 않아 이음매에 걸리지 않는다.
 */
function sweepAxis(along: number, across: number, delta: number, rects: readonly Rect[], horizontal: boolean): number {
  if (delta === 0) return along
  const r = BODY_RADIUS_M
  let next = along + delta
  for (const rect of rects) {
    const start = horizontal ? rect.x : rect.y
    const length = horizontal ? rect.w : rect.h
    const gap = horizontal ? gapTo(across, rect.y, rect.h) : gapTo(across, rect.x, rect.w)
    if (gap >= r - TOUCH_EPS) continue
    const reach = Math.sqrt(r * r - gap * gap)
    if (delta > 0) {
      const stop = start - reach
      if (along <= stop + TOUCH_EPS && next > stop) next = stop
    } else {
      const stop = start + length + reach
      if (along >= stop - TOUCH_EPS && next < stop) next = stop
    }
  }
  return next
}

/** 한 틀 걷기 — 돌고(turn) 나서 앞 · 옆으로 옮긴다. x · y 를 따로 풀어 벽을 따라 미끄러지고, 반지름 절반씩 잘게 나눠 뚫지 않으며, 도면 안에 묶는다. pitch 는 건드리지 않는다. */
export function stepPose(pose: Pose, input: MoveInput, dt: number, world: World): Pose {
  if (!Number.isFinite(dt) || dt <= 0) return { x: pose.x, y: pose.y, yaw: pose.yaw, pitch: pose.pitch }
  const step = Math.min(dt, MAX_STEP_S)
  const turn = unitValue(input.turn)
  const yaw = turn === 0 ? pose.yaw : wrapYaw(pose.yaw + turn * TURN_RAD_PER_S * step)
  let forward = unitValue(input.forward)
  let strafe = unitValue(input.strafe)
  const amount = Math.hypot(forward, strafe)
  if (amount > 1) {
    forward /= amount
    strafe /= amount
  }
  const distance = (input.run ? RUN_MPS : WALK_MPS) * step
  const ahead = forwardOf(yaw)
  const side = rightOf(yaw)
  const dx = (ahead.x * forward + side.x * strafe) * distance
  const dy = (ahead.y * forward + side.y * strafe) * distance
  if ((dx === 0 && dy === 0) || !Number.isFinite(pose.x) || !Number.isFinite(pose.y)) return { x: pose.x, y: pose.y, yaw, pitch: pose.pitch }
  // 이번 걸음이 쓸고 갈 칸(몸 반지름만큼 넓힘)에 걸치는 상자만 본다.
  const r = BODY_RADIUS_M
  const minX = Math.min(pose.x, pose.x + dx) - r
  const maxX = Math.max(pose.x, pose.x + dx) + r
  const minY = Math.min(pose.y, pose.y + dy) - r
  const maxY = Math.max(pose.y, pose.y + dy) + r
  const rects = world.obstacles.filter((rect) => isRect(rect) && rect.x <= maxX && rect.x + rect.w >= minX && rect.y <= maxY && rect.y + rect.h >= minY)
  const pieces = Math.max(1, Math.ceil(Math.hypot(dx, dy) / SUB_STEP_M))
  let x = pose.x
  let y = pose.y
  for (let index = 0; index < pieces; index += 1) {
    x = clampInside(sweepAxis(x, y, dx / pieces, rects, true), world.size.w)
    y = clampInside(sweepAxis(y, x, dy / pieces, rects, false), world.size.h)
  }
  return { x, y, yaw, pitch: pose.pitch }
}

/** 그 자리에 몸이 설 수 있나 — 도면 안 [r, W − r] × [r, H − r] 이고 부딪히는 상자와 겹치지 않음(맞닿음은 됨). */
export function isFree(x: number, y: number, world: World): boolean {
  if (!Number.isFinite(x) || !Number.isFinite(y)) return false
  const r = BODY_RADIUS_M
  const { w, h } = world.size
  if (x < r - TOUCH_EPS || x > w - r + TOUCH_EPS || y < r - TOUCH_EPS || y > h - r + TOUCH_EPS) return false
  return !world.obstacles.some((rect) => isRect(rect) && bodyOverlaps(x, y, rect))
}

/** 서 있는 자리(점)가 든 통로 띠 — 잠긴 통로도 낸다(옮길지는 부르는 쪽이 locked 로 가른다). 띠가 겹치면 가운데가 가까운 것, 같으면 앞 차례. */
export function portalAt(pose: Pose, portals: readonly Portal[]): Portal | null {
  let best: Portal | null = null
  let bestDistance = Number.POSITIVE_INFINITY
  for (const portal of portals) {
    const band = portal.trigger
    const inside = pose.x >= band.x && pose.x <= band.x + band.w && pose.y >= band.y && pose.y <= band.y + band.h
    if (!inside) continue
    const distance = Math.hypot(pose.x - portal.center.x, pose.y - portal.center.y)
    if (distance < bestDistance) {
      best = portal
      bestDistance = distance
    }
  }
  return best
}

/** 3D 축 상자 — 한 좌표계 안의 [min, max] 셋. */
type Box3 = { minX: number; maxX: number; minY: number; maxY: number; minZ: number; maxZ: number }

const AXIS_EPS = 1e-12

/** 줄(o + t·d, t ≥ 0)이 상자에 처음 드는 t — 안에서 출발하면 0, 안 닿으면 null. 0 인 방향 성분은 슬랩 안팎으로만 가른다. */
function rayEnter(o: Vec3, d: Vec3, box: Box3): number | null {
  let near = Number.NEGATIVE_INFINITY
  let far = Number.POSITIVE_INFINITY
  const slabs: [number, number, number, number][] = [
    [o.x, d.x, box.minX, box.maxX],
    [o.y, d.y, box.minY, box.maxY],
    [o.z, d.z, box.minZ, box.maxZ],
  ]
  for (const [origin, dir, min, max] of slabs) {
    if (Math.abs(dir) < AXIS_EPS) {
      if (origin < min || origin > max) return null
      continue
    }
    const a = (min - origin) / dir
    const b = (max - origin) / dir
    near = Math.max(near, Math.min(a, b))
    far = Math.min(far, Math.max(a, b))
  }
  if (near > far || far < 0) return null
  return Math.max(near, 0)
}

function unitBox3(unit: UnitBox): Box3 | null {
  if (!isRect(unit.rect) || !Number.isFinite(unit.height) || unit.height <= 0) return null
  const { x, y, w, h } = unit.rect
  return { minX: x, maxX: x + w, minY: 0, maxY: unit.height, minZ: y, maxZ: y + h }
}

/** 벽 토막에 줄이 드는 t — 가운데 선 a → b 를 따라 놓인 두께 · 높이 상자(어느 쪽으로 누운 벽이든 그 벽의 좌표로 옮겨 잰다). */
function wallEnter(o: Vec3, d: Vec3, wall: WallSeg): number | null {
  const length = Math.hypot(wall.b.x - wall.a.x, wall.b.y - wall.a.y)
  if (!Number.isFinite(length) || length <= 0 || !(wall.thickness > 0) || !(wall.height > 0)) return null
  const ux = (wall.b.x - wall.a.x) / length
  const uz = (wall.b.y - wall.a.y) / length
  const rx = o.x - wall.a.x
  const rz = o.z - wall.a.y
  const local: Vec3 = { x: rx * ux + rz * uz, y: o.y, z: -rx * uz + rz * ux }
  const dir: Vec3 = { x: d.x * ux + d.z * uz, y: d.y, z: -d.x * uz + d.z * ux }
  const half = wall.thickness / 2
  return rayEnter(local, dir, { minX: 0, maxX: length, minY: 0, maxY: wall.height, minZ: -half, maxZ: half })
}

type GazeScene = Pick<FloorScene, 'units' | 'walls' | 'columns'>

/** 줄이 가장 먼저 닿는 벽 · 기둥의 t(없으면 무한). 기둥은 바닥 ~ 천장(CEILING_M). */
function nearestBlock(o: Vec3, d: Vec3, scene: GazeScene): number {
  let nearest = Number.POSITIVE_INFINITY
  for (const wall of scene.walls) {
    const t = wallEnter(o, d, wall)
    if (t !== null && t < nearest) nearest = t
  }
  for (const column of scene.columns) {
    if (!isRect(column.rect)) continue
    const { x, y, w, h } = column.rect
    const t = rayEnter(o, d, { minX: x, maxX: x + w, minY: 0, maxY: CEILING_M, minZ: y, maxZ: y + h })
    if (t !== null && t < nearest) nearest = t
  }
  return nearest
}

/** 눈 → 설비 가운데 줄이 그 설비 겉면(distance)보다 먼저 다른 설비 상자에 드는가(맞닿은 이웃은 가리지 않게 조금 덜 잰다). */
function hiddenByUnit(o: Vec3, d: Vec3, distance: number, units: readonly UnitBox[], self: UnitBox): boolean {
  for (const other of units) {
    if (other === self) continue
    const box = unitBox3(other)
    const t = box ? rayEnter(o, d, box) : null
    if (t !== null && t < distance - OCCLUDE_EPS_M) return true
  }
  return false
}

/**
 * 두 점 사이 줄(from → to)을 처음 막는 것(벽 · 기둥 · 설비 상자)까지의 거리(m) — 없으면 null. 출발점이 상자 안이면 0 이다. 줄 길이보다 먼 것은
 * 막지 않는다(null). 개선 카드 핀의 걷기 가림(pins.occluded)이 핀 머리까지의 거리와 견준다.
 */
export function firstBlock(from: Vec3, to: Vec3, scene: GazeScene): number | null {
  const ray: Vec3 = { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z }
  const length = Math.hypot(ray.x, ray.y, ray.z)
  if (!(length > 0) || !Number.isFinite(length)) return null
  const way: Vec3 = { x: ray.x / length, y: ray.y / length, z: ray.z / length }
  let nearest = nearestBlock(from, way, scene)
  for (const unit of scene.units) {
    const box = unitBox3(unit)
    const t = box ? rayEnter(from, way, box) : null
    if (t !== null && t < nearest) nearest = t
  }
  return nearest <= length ? nearest : null
}

/** 그 자리(at)의 눈에서 설비 겉면의 점이 보이는가 — 벽 · 기둥 · 다른 설비가 먼저 닿으면 가린 것이다. */
export function seesPoint(at: Vec2, point: Vec3, unit: UnitBox, scene: GazeScene): boolean {
  const eye: Vec3 = { x: at.x, y: EYE_M, z: at.y }
  const to: Vec3 = { x: point.x - eye.x, y: point.y - eye.y, z: point.z - eye.z }
  const length = Math.hypot(to.x, to.y, to.z)
  if (!(length > 0)) return false
  const way: Vec3 = { x: to.x / length, y: to.y / length, z: to.z / length }
  return nearestBlock(eye, way, scene) >= length && !hiddenByUnit(eye, way, length, scene.units, unit)
}

/**
 * 시선이 향한 설비 — 눈 (x, EYE_M, y) 에서 눈길 한가운데 줄이 GAZE_RANGE_M 안에서 먼저 닿은 설비 상자(바닥 0 ~ 높이).
 * 벽 · 기둥이 먼저 닿으면 그 설비는 아니다. 한가운데 줄에 닿은 설비가 없으면, 설비 가운데(높이 절반)가 눈길에서 GAZE_CONE_RAD
 * 안이고 벽 · 기둥 · 다른 설비에 가리지 않은 것(눈 → 그 설비 가운데 줄로 본다) 가운데 각이 가장 작은 것(같으면 가까운 것 · id 차례).
 * distance 는 두 길 모두 눈에서 그 줄을 따라 상자 겉면까지(m) — 원뿔 길은 눈 → 설비 가운데 줄로 잰다.
 */
export function gazeTarget(pose: Pose, scene: GazeScene): GazeHit | null {
  if (!Number.isFinite(pose.x) || !Number.isFinite(pose.y) || !Number.isFinite(pose.yaw) || !Number.isFinite(pose.pitch)) return null
  const eye: Vec3 = { x: pose.x, y: EYE_M, z: pose.y }
  const dir = lookDirection(pose)
  let direct: GazeHit | null = null
  for (const unit of scene.units) {
    const box = unitBox3(unit)
    const t = box ? rayEnter(eye, dir, box) : null
    if (t === null || t > GAZE_RANGE_M) continue
    if (direct === null || t < direct.distance || (t === direct.distance && unit.id < direct.id)) direct = { id: unit.id, distance: t }
  }
  if (direct !== null && nearestBlock(eye, dir, scene) >= direct.distance) return direct

  let best: (GazeHit & { angle: number }) | null = null
  for (const unit of scene.units) {
    const box = unitBox3(unit)
    if (!box) continue
    const toCenter: Vec3 = { x: (box.minX + box.maxX) / 2 - eye.x, y: box.maxY / 2 - eye.y, z: (box.minZ + box.maxZ) / 2 - eye.z }
    const length = Math.hypot(toCenter.x, toCenter.y, toCenter.z)
    if (length <= 0) continue
    const way: Vec3 = { x: toCenter.x / length, y: toCenter.y / length, z: toCenter.z / length }
    const angle = Math.acos(Math.min(1, Math.max(-1, way.x * dir.x + way.y * dir.y + way.z * dir.z)))
    if (angle > GAZE_CONE_RAD) continue
    const distance = rayEnter(eye, way, box) ?? length
    if (distance > GAZE_RANGE_M) continue
    const better =
      best === null ||
      angle < best.angle ||
      (angle === best.angle && (distance < best.distance || (distance === best.distance && unit.id < best.id)))
    // 가림은 더 나은 후보에만 본다(설비끼리 견줌이 비싸다).
    if (!better || nearestBlock(eye, way, scene) < distance || hiddenByUnit(eye, way, distance, scene.units, unit)) continue
    best = { id: unit.id, distance, angle }
  }
  return best === null ? null : { id: best.id, distance: best.distance }
}

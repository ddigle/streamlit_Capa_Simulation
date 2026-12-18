// Purpose: 3D 보기 큰 지도 누름의 순수 함수 — 누른 도면 자리가 무엇인지(개선 카드 핀 · 통로 · 설비 · 바닥) 가리고, 그 앞이나 가까운 빈 자리에 설 자세를 고른다.
// 설비는 겉면 넷 가운데 지금 자리에서 가까운 쪽 STAND_VIEW_M 앞에 서서 설비 가운데를 보고(고개 0), 그 자리에서 시선(gazeTarget)이 그
// 설비에 닿아야 고른다 — 막히거나 닿지 않으면 STAND_OFF_M 까지 다가서고 그다음 물러서 보고, 그래도 없으면 고개를 숙여 본다(낮은 보관 설비는
// 눈높이 아래라 고개 0 의 눈길이 위로 지나간다). 정면이 STAND_CLEAR_M 보다 좁으면 그 설비 면이 화면을 채우고 이름판이 화면 밖이라, 그 통로에서 비켜
// 선 자리(aisleStand.ts)로 간다. 통로(문 · 반입구)는 방 안쪽(normal) STAND_OFF_M 앞 · 띠 밖에 서서 통로를 본다(옮기지 않음).
// 막힌 자리는 SNAP_STEP_M 격자를 가까운 차례로 SNAP_RADIUS_M 안에서 훑어 가장 가까운 빈 자리로 옮긴다.
import { aisleStand, seesPlate } from './aisleStand.ts'
import { EYE_M, PITCH_LIMIT_RAD, SNAP_RADIUS_M, SNAP_STEP_M, STAND_CLEAR_M, STAND_OFF_M, STAND_STEP_M, STAND_STEPS, STAND_VIEW_M } from './dims.ts'
import { gazeTarget, isFree, wrapYaw, type World } from './motion.ts'
import type { FloorScene, Portal, Pose, Rect, UnitBox, Vec2 } from './types.ts'

/** 큰 지도에서 누른 · 올린 것 — 개선 카드 핀은 번호만 싣는다(서지 않고 작은 창을 연다). */
export type MapHit = { kind: 'pin'; no: number } | { kind: 'portal'; portal: Portal } | { kind: 'unit'; unit: UnitBox } | { kind: 'floor' }

/** 큰 지도 핀 자리 — 번호와 바닥 점(장면 m). */
export type MapPinSpot = { no: number; base: Vec2 }

type PickScene = Pick<FloorScene, 'units' | 'portals' | 'walls' | 'columns' | 'obstacles' | 'size'>

function inside(x: number, y: number, rect: { x: number; y: number; w: number; h: number }, pad = 0): boolean {
  return x >= rect.x - pad && x <= rect.x + rect.w + pad && y >= rect.y - pad && y <= rect.y + rect.h + pad
}

/**
 * 도면 자리(m)에 무엇이 있나 — 개선 카드 핀(pinM 반경 안 · 끝 포함, 가장 가까운 것 — 같으면 번호가 작은 것. 핀은 다른 것 위에 그려 가장 먼저 본다),
 * 통로 띠(padM 만큼 넓혀 봄 — 얇은 띠도 누르기 쉽게, 겹치면 가운데가 가까운 것), 설비 상자(겹치면 나중에 그린 것 = 위에 보이는 것), 도면 안 바닥
 * 차례. 도면 밖이면 null.
 */
export function mapHit(
  x: number,
  y: number,
  scene: Pick<FloorScene, 'units' | 'portals' | 'size'>,
  padM = 0,
  pins: readonly MapPinSpot[] = [],
  pinM = 0,
): MapHit | null {
  if (!Number.isFinite(x) || !Number.isFinite(y)) return null
  let near: MapPinSpot | null = null
  let gap = Number.POSITIVE_INFINITY
  for (const pin of pins) {
    const distance = Math.hypot(x - pin.base.x, y - pin.base.y)
    if (distance > pinM + 1e-9) continue
    if (distance < gap - 1e-9 || (Math.abs(distance - gap) <= 1e-9 && near !== null && pin.no < near.no)) {
      near = pin
      gap = distance
    }
  }
  if (near) return { kind: 'pin', no: near.no }
  let portal: Portal | null = null
  let best = Number.POSITIVE_INFINITY
  for (const item of scene.portals) {
    if (!inside(x, y, item.trigger, padM)) continue
    const distance = Math.hypot(x - item.center.x, y - item.center.y)
    if (distance < best) {
      portal = item
      best = distance
    }
  }
  if (portal) return { kind: 'portal', portal }
  for (let index = scene.units.length - 1; index >= 0; index -= 1) {
    const unit = scene.units[index]
    if (unit && inside(x, y, unit.rect)) return { kind: 'unit', unit }
  }
  if (x < 0 || y < 0 || x > scene.size.w || y > scene.size.h) return null
  return { kind: 'floor' }
}

// 격자 칸 오프셋을 가까운 차례로(같은 거리는 위 → 아래 · 왼쪽 → 오른쪽) — 간격 · 반지름마다 한 번 짓는다.
let rings: { step: number; radius: number; offsets: Vec2[] } | null = null

function ringOffsets(step: number, radius: number): Vec2[] {
  if (rings && rings.step === step && rings.radius === radius) return rings.offsets
  const reach = Math.floor(radius / step)
  const offsets: Vec2[] = []
  for (let j = -reach; j <= reach; j += 1) {
    for (let i = -reach; i <= reach; i += 1) {
      if ((i !== 0 || j !== 0) && Math.hypot(i, j) * step <= radius + 1e-9) offsets.push({ x: i * step, y: j * step })
    }
  }
  offsets.sort((a, b) => Math.hypot(a.x, a.y) - Math.hypot(b.x, b.y) || a.y - b.y || a.x - b.x)
  rings = { step, radius, offsets }
  return offsets
}

/** 그 자리 또는 가장 가까운 빈 자리(격자 간격 step, 반지름 radius 안) — 없으면 null. */
export function nearestFree(x: number, y: number, world: World, radius: number = SNAP_RADIUS_M, step: number = SNAP_STEP_M): Vec2 | null {
  if (!Number.isFinite(x) || !Number.isFinite(y) || !(step > 0)) return null
  if (isFree(x, y, world)) return { x, y }
  for (const offset of ringOffsets(step, Math.max(0, radius))) {
    if (isFree(x + offset.x, y + offset.y, world)) return { x: x + offset.x, y: y + offset.y }
  }
  return null
}

/** 설비 가운데(높이 절반)를 보도록 숙인 고개 — ±PITCH_LIMIT_RAD 안. */
function pitchToward(at: Vec2, unit: UnitBox): number {
  const cx = unit.rect.x + unit.rect.w / 2
  const cy = unit.rect.y + unit.rect.h / 2
  const pitch = Math.atan2(unit.height / 2 - EYE_M, Math.hypot(cx - at.x, cy - at.y))
  return Math.max(-PITCH_LIMIT_RAD, Math.min(PITCH_LIMIT_RAD, pitch))
}

function facing(at: Vec2, unit: UnitBox, pitch: number): Pose {
  const cx = unit.rect.x + unit.rect.w / 2
  const cy = unit.rect.y + unit.rect.h / 2
  return { x: at.x, y: at.y, yaw: wrapYaw(Math.atan2(cy - at.y, cx - at.x)), pitch }
}

/** 설비 앞에 설 거리 차례 — STAND_VIEW_M 에서 STAND_OFF_M 까지 다가서고, 그다음 STAND_VIEW_M 너머로 STAND_STEPS 번 물러선다. */
export function unitStandDistances(): number[] {
  const out: number[] = []
  for (let d = STAND_VIEW_M; d >= STAND_OFF_M - 1e-9; d -= STAND_STEP_M) out.push(Math.round(d * 1000) / 1000)
  for (let step = 1; step <= STAND_STEPS; step += 1) out.push(Math.round((STAND_VIEW_M + step * STAND_STEP_M) * 1000) / 1000)
  return out
}

/** 그 자리에서 설비 겉면까지(m). */
function gapFrom(at: Vec2, { x, y, w, h }: Rect): number {
  return Math.hypot(Math.max(x - at.x, 0, at.x - x - w), Math.max(y - at.y, 0, at.y - y - h))
}

/**
 * 설비 앞에 설 자세 — 정면(squareToUnit)이 STAND_CLEAR_M 이상 트이고 이름판이 가려지지 않으면 그 자리, 아니면 통로에서 비켜 서서 이름판이 읽히는 자리(aisleStand), 그런 자리도 없으면
 * 다가선 정면 그대로. 설 곳이 없으면 null.
 */
export function frontOfUnit(unit: UnitBox, from: Vec2, scene: PickScene): Pose | null {
  const square = squareToUnit(unit, from, scene)
  if (square && gapFrom(square, unit.rect) >= STAND_CLEAR_M - 1e-6 && seesPlate(unit, square, scene)) return square
  return aisleStand(unit, from, scene) ?? square
}

/**
 * 설비 정면 자세 — 겉면 넷(북 · 남 · 서 · 동) 가운데에서 바깥으로 떨어진 자리를 지금 자리(from)에서 가까운 차례로, 거리는
 * unitStandDistances 차례로 본다. 빈 자리이고 고개 0 으로 설비 가운데를 볼 때 시선이 그 설비에 닿는 첫 자리,
 * 없으면 같은 차례로 고개를 가운데로 숙여 닿는 첫 자리, 그래도 없으면 가까운 겉면 자리에서 가장 가까운 빈 자리(시선이 닿는 고개 우선).
 * 설 곳이 없으면 null.
 */
export function squareToUnit(unit: UnitBox, from: Vec2, scene: PickScene): Pose | null {
  const { x, y, w, h } = unit.rect
  const cx = x + w / 2
  const cy = y + h / 2
  const spot = (face: number, distance: number): Vec2 => {
    if (face === 0) return { x: cx, y: y - distance }
    if (face === 1) return { x: cx, y: y + h + distance }
    if (face === 2) return { x: x - distance, y: cy }
    return { x: x + w + distance, y: cy }
  }
  const faces = [0, 1, 2, 3].sort((a, b) => {
    const pa = spot(a, STAND_VIEW_M)
    const pb = spot(b, STAND_VIEW_M)
    return Math.hypot(pa.x - from.x, pa.y - from.y) - Math.hypot(pb.x - from.x, pb.y - from.y) || a - b
  })
  const sees = (pose: Pose) => gazeTarget(pose, scene)?.id === unit.id
  const spots: Vec2[] = []
  for (const distance of unitStandDistances()) {
    for (const face of faces) {
      const at = spot(face, distance)
      if (isFree(at.x, at.y, scene)) spots.push(at)
    }
  }
  for (const at of spots) {
    const pose = facing(at, unit, 0)
    if (sees(pose)) return pose
  }
  for (const at of spots) {
    const pose = facing(at, unit, pitchToward(at, unit))
    if (sees(pose)) return pose
  }
  const base = spot(faces[0] ?? 0, STAND_OFF_M)
  const near = nearestFree(base.x, base.y, scene)
  if (!near) return null
  const level = facing(near, unit, 0)
  if (sees(level)) return level
  const bowed = facing(near, unit, pitchToward(near, unit))
  return sees(bowed) ? bowed : level
}

/**
 * 통로 앞에 설 자세 — 통로 가운데에서 방 안쪽(normal)으로 STAND_OFF_M, 막혔거나 띠 안이면 STAND_STEP_M 씩 STAND_STEPS 번 더 물러선
 * 첫 빈 자리에서 통로 쪽을 본다(고개 0). 없으면 STAND_OFF_M 자리에서 가장 가까운 띠 밖 빈 자리. 옮기지 않는다(띠에 들지 않음).
 */
export function frontOfPortal(portal: Portal, scene: PickScene): Pose | null {
  const yaw = wrapYaw(Math.atan2(-portal.normal.y, -portal.normal.x))
  const clear = (at: Vec2) => isFree(at.x, at.y, scene) && !inside(at.x, at.y, portal.trigger)
  for (let step = 0; step <= STAND_STEPS; step += 1) {
    const distance = STAND_OFF_M + step * STAND_STEP_M
    const at = { x: portal.center.x + portal.normal.x * distance, y: portal.center.y + portal.normal.y * distance }
    if (clear(at)) return { x: at.x, y: at.y, yaw, pitch: 0 }
  }
  const start = { x: portal.center.x + portal.normal.x * STAND_OFF_M, y: portal.center.y + portal.normal.y * STAND_OFF_M }
  for (const offset of [{ x: 0, y: 0 }, ...ringOffsets(SNAP_STEP_M, SNAP_RADIUS_M)]) {
    const at = { x: start.x + offset.x, y: start.y + offset.y }
    if (clear(at)) return { x: at.x, y: at.y, yaw: wrapYaw(Math.atan2(portal.center.y - at.y, portal.center.x - at.x)), pitch: 0 }
  }
  return null
}

/** 큰 지도 누름 → 설 자세 — 바닥은 그 자리(막혔으면 가장 가까운 빈 자리)에 지금 방향 그대로, 설비 · 통로는 그 앞, 핀은 서지 않는다(null — 작은 창).
 *  설 곳이 없으면 null. */
export function mapPickPose(hit: MapHit, at: Vec2, pose: Pose, scene: PickScene): Pose | null {
  if (hit.kind === 'pin') return null
  if (hit.kind === 'unit') return frontOfUnit(hit.unit, pose, scene)
  if (hit.kind === 'portal') return frontOfPortal(hit.portal, scene)
  const free = nearestFree(at.x, at.y, scene)
  return free ? { x: free.x, y: free.y, yaw: pose.yaw, pitch: pose.pitch } : null
}

// Purpose: 3D 보기 그리는 쪽 — 장면 모형(FloorScene)을 three 로 세워 걷기 · 둘러보기 카메라로 그리고, 시선 강조 · 개선 카드 핀 겹 · 화면 자리 · 누름 고르기 · 풀기를 맡는다(createViewer).
// 꼴은 반도체 클린룸 라인 디지털 트윈을 본보기로 한다 — 격자 무늬 에폭시 바닥, 판넬 벽과 걸레받이, FFU 천장과 조명 띠, 콘크리트 기둥,
// 받침 · 모서리 선 · 신호등 · 이름판이 달린 설비 상자(설비 테 — 반입 전 반투명 · 점선, 반출/이설 예정 바닥 두 겹 테와 둘러보기의 윗면 두 겹 테 · 정지 중과 판정의 두 빗금 · 바닥색으로 섞은 흐림, 표지는 signs.ts), 문 · 반입구 구멍의 금속 틀과 통로 빛 판 · 안내판, 바닥 칠(영역 · 동선 · 발자국 ·
// 베이 · 도형 · 글자). 둘러보기는 천장을 걷고 벽을 낮춘 돌하우스다. 정적인 것은 재료마다 한 기하로 묶고(묶음 짓개 Batch — 합친 기하와
// 같다) 설비는 InstancedMesh 라 그리기 부름 수가 설비 수를 따라 늘지 않는다. 좌표 · 방향 규약은 types.ts · motion.ts 와 같다
// (X = 도면 x, Z = 도면 y, Y 위, 눈길 = lookDirection). 둘러보기가 보는 곳은 층 가운데에서 바닥 사각 안 어디로든 옮길 수 있다(밀기 ·
// 옮겨 가기 — OrbitView). three 0.187 은 WebGL2 만 연다 — WebGL2 를 못 열면 Space3DUnavailable.
import * as THREE from 'three'
import {
  CEILING_M,
  DOOR_HEIGHT_M,
  EYE_M,
  FFU_M,
  FLOOR_MAJOR_M,
  FOG_FAR_M,
  FOG_NEAR_M,
  FRAME_M,
  HATCH_M,
  INNER_DOOR_DEPTH_M,
  LIGHT_DROP_M,
  LIGHT_ROW_M,
  ORBIT_DISTANCE_FACTOR,
  ORBIT_EL_MAX,
  ORBIT_EL_MIN,
  ORBIT_FOCUS_M,
  ORBIT_FOV_DEG,
  ORBIT_NEAR_M,
  ORBIT_PAN_MIN_SIN,
  ORBIT_PITCH_RAD,
  ORBIT_RAD_PER_PX,
  ORBIT_START_AZ,
  ORBIT_TARGET_M,
  ORBIT_WALL_M,
  ORBIT_ZOOM_STEP,
  PANEL_M,
  PASSAGE_M,
  PIN_FOOT_M,
  PIN_HEAD_PX,
  PLINTH_M,
  PORTAL_DEPTH_M,
  PRE_DASH_M,
  PRE_GAP_M,
  RING_GAP_M,
  RING_WIDTH_M,
  SKIRTING_M,
  SLAT_M,
  STATUS_RING_GAP_M,
  STATUS_RING_W_M,
  TOP_RING_SHARE,
  TOP_RING_W_M,
  TOWER_LAMP_GAP_M,
  TOWER_LAMP_M,
  TOWER_LAMP_R_M,
  TOWER_POLE_M,
  TOWER_SHORT_M,
  UNIT_HATCH_LIFT_M,
  UNIT_HATCH_M,
  WALK_FOV_DEG,
  WALL_THICK_M,
} from './dims.ts'
import {
  DECAL_LAYER,
  buildLabelAtlas,
  createMaterialKit,
  canvas2d,
  dimHex,
  edgeColor,
  hatchTone,
  makeSignTexture,
  parseHex,
  shadeHex,
  texture,
  type LabelAtlas,
  type LabelEntry,
  type MaterialKit,
} from './materials.ts'
import { lookDirection } from './motion.ts'
import { pinDepthTest, pinPaint, type ScreenPin } from './pins.ts'
import { sidePlate, signPanel, unitFaces, unitTopM } from './plates.ts'
import { unitRing } from './scene.ts'
import { planSigns, plateLayout, signGeometry, signMaterial, signMeasure, signShape, signTexture } from './signs.ts'
import { SPACE3D_TEXT } from './texts.ts'
import {
  Space3DUnavailable,
  type Decal,
  type FloorScene,
  type Opening,
  type OrbitGoal,
  type OrbitPose,
  type Portal,
  type Pose,
  type Rect,
  type ScreenPoint,
  type UnitBox,
  type UnitRing,
  type Vec2,
  type Viewer,
  type ViewerInfo,
  type ViewerOptions,
  type ViewerPin,
  type ViewerTheme,
  type ViewMode,
} from './types.ts'
import { unitName } from './unitFind.ts'
import { lampOf, unitHatches, type HatchSlant } from './unitPaint.ts'
import { walkFov } from './walkView.ts'

/** 프레임이 이 ms 를 넘는 것이 이 수만큼 이어지면 DPR 1 로 낮춘다. 이보다 긴 틈은 멈췄다 돌아온 것이라 세지 않는다. */
export const SLOW_FRAME_MS = 34
export const SLOW_FRAME_STREAK = 30
export const FRAME_GAP_MS = 500
/** 설비 빗금의 그리는 차례 — 상자 · 이름판 · 윗면 테 뒤(깊이로 이름판 밑에 든다), 바닥 칠 사이. */
export const HATCH_ORDER = 1
/** 둘러보기에 뜬 표지의 그리는 차례 — 통로 안내 스프라이트(12) 뒤. */
const SIGN_ORDER = 13
/** 반입 전 반투명 상자의 그리는 차례 — 바닥 칠 · 테 · 시선 고리(DECAL_LAYER) 뒤, 천장 조명 번짐(9) · 통로 빛 판(10) 앞. */
export const GHOST_ORDER = 8.5

// ── 순수 도우미 ─────────────────────────────────────────────────────────────

export type V3 = { x: number; y: number; z: number }
type Tuple3 = [number, number, number]
type UV = [number, number]

/** 걷기 카메라 — 눈 (x, EYE_M, y) 에서 lookDirection 쪽을 본다(화면 오른쪽 = (−sin yaw, 0, cos yaw)). */
export function placeWalkCamera(camera: THREE.PerspectiveCamera, pose: Pose): void {
  const d = lookDirection(pose)
  camera.up.set(0, 1, 0)
  camera.position.set(pose.x, EYE_M, pose.y)
  camera.lookAt(pose.x + d.x, EYE_M + d.y, pose.y + d.z)
  camera.updateMatrixWorld(true)
}

/** 둘러보기 카메라 — 보는 곳 둘레 구면(az 는 도면 방향각 — π/2 면 도면 아래쪽(남)에서 위쪽을 본다, el 은 올려본 각). */
export type OrbitState = { az: number; el: number; dist: number }

/** 둘러보기 처음 맞춤이 보는 점 — 도면 가운데 ORBIT_TARGET_M 높이. */
export function orbitTarget(size: { w: number; h: number }): V3 {
  return { x: size.w / 2, y: ORBIT_TARGET_M, z: size.h / 2 }
}

/**
 * 둘러보기 첫 화면 거리 — 층 바닥(벽 바깥 끝까지) 네 모서리와 낮춘 벽(ORBIT_WALL_M) 위 네 모서리가 화면(세로 화각 ORBIT_FOV_DEG,
 * 가로는 캔버스 가로세로 비 aspect)에 들도록 닫힌 꼴로 센다. 보는 점에서 잰 모서리 p 를 카메라 오른쪽 r · 위 u · 눈 쪽 e 로 나누면 거리
 * d 에서 화면 가로 자리는 (p·r) / ((d − p·e) · tan 가로 반각)이다(세로도 같은 꼴). 그 자리를 margin 배 한 것이 1 을 넘지 않는 가장 가까운
 * d 라, 가장 바깥 모서리가 화면 가운데에서 가장자리까지의 1/margin 자리에 든다. 아무리 작은 층도 ORBIT_NEAR_M 보다 가깝지 않다.
 */
export function orbitFitDistance(size: { w: number; h: number }, view: { az: number; el: number }, aspect: number, margin: number = ORBIT_DISTANCE_FACTOR): number {
  const ratio = Number.isFinite(aspect) && aspect > 0 ? aspect : 1
  const tanV = Math.tan((ORBIT_FOV_DEG * Math.PI) / 360)
  const tanH = tanV * ratio
  const ce = Math.cos(view.el)
  const e = { x: ce * Math.cos(view.az), y: Math.sin(view.el), z: ce * Math.sin(view.az) }
  // 오른쪽 = 위 × 눈 쪽(three lookAt 과 같다 — 바로 위에서 보아도 az 로 정해진다), 위 = 눈 쪽 × 오른쪽.
  const r = { x: Math.sin(view.az), y: 0, z: -Math.cos(view.az) }
  const u = { x: e.y * r.z - e.z * r.y, y: e.z * r.x - e.x * r.z, z: e.x * r.y - e.y * r.x }
  const t = orbitTarget(size)
  const T = WALL_THICK_M
  let need = ORBIT_NEAR_M
  for (const x of [-T, size.w + T]) {
    for (const z of [-T, size.h + T]) {
      for (const y of [0, ORBIT_WALL_M]) {
        const p = { x: x - t.x, y: y - t.y, z: z - t.z }
        const toward = p.x * e.x + p.y * e.y + p.z * e.z
        const across = Math.abs(p.x * r.x + p.y * r.y + p.z * r.z)
        const up = Math.abs(p.x * u.x + p.y * u.y + p.z * u.z)
        need = Math.max(need, (margin * across) / tanH + toward, (margin * up) / tanV + toward)
      }
    }
  }
  return need
}

/** 처음 둘러보기 — 남쪽에서 ORBIT_PITCH_RAD 로 내려다보며 층 전체가 화면에 드는 거리(aspect 는 캔버스 가로 ÷ 세로). */
export function initialOrbit(size: { w: number; h: number }, aspect: number = 1): OrbitState {
  const view = { az: ORBIT_START_AZ, el: ORBIT_PITCH_RAD }
  return { ...view, dist: orbitFitDistance(size, view, aspect) }
}

/**
 * 끌기(px) · 바퀴 눈금으로 돌린 둘러보기 — 오른쪽으로 끌면 장면이 끈 쪽으로 돌고, 아래로 끌면 더 내려다보며, zoomSteps 양수는 가깝게.
 * 가장 먼 거리는 긴 변의 세 배이고, 첫 화면 거리(fitDist)가 그보다 멀면 그 거리다(좁은 칸에서 첫 바퀴에 확 다가서지 않게).
 */
export function orbitBy(state: OrbitState, dxPx: number, dyPx: number, zoomSteps: number, longSide: number, fitDist: number = 0): OrbitState {
  const far = Math.max(Math.max(longSide, 4) * 3, fitDist)
  const el = Math.min(ORBIT_EL_MAX, Math.max(ORBIT_EL_MIN, state.el + dyPx * ORBIT_RAD_PER_PX))
  const dist = Math.min(far, Math.max(ORBIT_NEAR_M, state.dist * ORBIT_ZOOM_STEP ** zoomSteps))
  return { az: state.az + dxPx * ORBIT_RAD_PER_PX, el, dist }
}

/** 보는 곳을 층 바닥 사각 안으로 묶는다. */
export function clampTarget(at: Vec2, size: { w: number; h: number }): Vec2 {
  return { x: Math.min(size.w, Math.max(0, at.x)), y: Math.min(size.h, Math.max(0, at.y)) }
}

/**
 * 끈 px 만큼 보는 곳을 바닥 위에서 민 자리 — 잡은 바닥이 마우스를 따라오게, 보는 곳은 끈 쪽의 반대로 간다(오른쪽 = (sin az, −cos az),
 * 카메라에서 멀어지는 쪽 = (−cos az, −sin az)). px 하나는 보는 곳 거리에서 화면 세로 화각을 캔버스 높이로 나눈 길이이고, 깊이 쪽은 바닥이
 * 누워 보이는 만큼(1/sin el) 더 간다 — 낮은 고개에서는 ORBIT_PAN_MIN_SIN 으로 묶는다.
 */
export function panTarget(target: Vec2, state: OrbitState, dxPx: number, dyPx: number, viewH: number): Vec2 {
  const perPx = (2 * state.dist * Math.tan((ORBIT_FOV_DEG * Math.PI) / 360)) / Math.max(1, viewH)
  const across = dxPx * perPx
  const depth = (dyPx * perPx) / Math.max(Math.sin(state.el), ORBIT_PAN_MIN_SIN)
  const c = Math.cos(state.az)
  const s = Math.sin(state.az)
  return { x: target.x - across * s - depth * c, y: target.y + across * c - depth * s }
}

/** 앱 움직임 값과 같은 빠르기 — 처음 빠르고 끝이 느리다(0~1 로 묶음). */
export function easeOutQuad(t: number): number {
  const u = Math.min(1, Math.max(0, t))
  return u * (2 - u)
}

/** 두 자리 사이(t 0~1) — 보는 곳 · 고개 · 거리는 곧게, 방향각은 가까운 쪽으로 돈다. */
export function blendOrbit(a: OrbitPose, b: OrbitPose, t: number): OrbitPose {
  const mix = (from: number, to: number) => from + (to - from) * t
  const turn = Math.atan2(Math.sin(b.az - a.az), Math.cos(b.az - a.az))
  return { x: mix(a.x, b.x), y: mix(a.y, b.y), az: a.az + turn * t, el: mix(a.el, b.el), dist: mix(a.dist, b.dist) }
}

/** 보는 곳 위 riseM 높이의 점이 화면에 서는 세로 자리(캔버스 위에서 px — 그림을 내리지 않은 때). */
export function orbitRiseY(state: OrbitState, riseM: number, viewH: number): number {
  const deep = state.dist - riseM * Math.sin(state.el)
  return (viewH / 2) * (1 - (riseM * Math.cos(state.el)) / (Math.max(deep, 1e-3) * Math.tan((ORBIT_FOV_DEG * Math.PI) / 360)))
}

/** 옮겨 가기 하나 — to 가 null 이면 처음 맞춤으로(가는 동안 크기가 바뀌면 그 크기의 맞춤을 따라간다). lowFrom · lowTo 는 그림을 내린 px 의 처음 · 끝. */
type OrbitGlide = { from: OrbitPose; to: OrbitPose | null; start: number; ms: number; lowFrom: number; lowTo: number }

/**
 * 둘러보기 카메라 자리 — 사용자가 끌거나 바퀴를 돌리거나 보는 곳을 옮기기 전에는 층 · 캔버스 크기가 바뀔 때마다 첫 화면(initialOrbit)을 다시
 * 맞추고, 한 번 움직인 뒤에는 그 자리를 쥔다. 다른 층으로 옮기거나 처음 맞춤으로 돌아오면 처음부터 다시 맞춘다. 옮겨 가기(glideTo)는
 * 부르는 쪽이 회차마다 step 으로 잇고, 손(move · pan)이 들면 그 자리에서 멈춘다.
 */
export class OrbitView {
  state: OrbitState
  /** 보는 곳(도면 m) — null 이면 층 가운데. */
  private target: Vec2 | null = null
  private moved = false
  private glide: OrbitGlide | null = null
  /** 그림을 아래로 내린 px — 보는 곳이 서는 화면 높이만 바꾼다(데려온 설비가 데이터 창 밑에 들지 않게). */
  low = 0

  constructor(size: { w: number; h: number }, aspect: number) {
    this.state = initialOrbit(size, aspect)
  }

  get gliding(): boolean {
    return this.glide !== null
  }

  /** 지금 보는 곳(도면 m). */
  targetOf(size: { w: number; h: number }): Vec2 {
    return this.target ?? { x: size.w / 2, y: size.h / 2 }
  }

  pose(size: { w: number; h: number }): OrbitPose {
    return { ...this.targetOf(size), ...this.state }
  }

  /** 크기가 바뀜 · 장면이 바뀜(otherFloor 면 다른 층) — 움직이지 않았으면 다시 맞추고, 쥔 보는 곳은 바닥 안으로 묶는다. */
  refit(size: { w: number; h: number }, aspect: number, otherFloor = false): void {
    if (otherFloor) this.fit(size, aspect)
    if (this.target) this.target = clampTarget(this.target, size)
    if (!this.moved && !this.glide) this.state = initialOrbit(size, aspect)
  }

  /** 끌기 px · 바퀴 눈금 — 0 이 아닌 움직임이면 옮겨 가기를 멈추고, 그 뒤로 다시 맞추지 않는다. */
  move(dxPx: number, dyPx: number, zoomSteps: number, size: { w: number; h: number }, aspect: number): void {
    if (dxPx || dyPx || zoomSteps) this.hold()
    const fit = initialOrbit(size, aspect).dist
    this.state = orbitBy(this.state, dxPx, dyPx, zoomSteps, Math.max(size.w, size.h, 4), fit)
  }

  /** 밀기 px — 보는 곳만 바닥 사각 안에서 옮긴다(방향각 · 고개 · 거리 그대로). */
  pan(dxPx: number, dyPx: number, size: { w: number; h: number }, viewH: number): void {
    if (!dxPx && !dyPx) return
    this.hold()
    this.target = clampTarget(panTarget(this.targetOf(size), this.state, dxPx, dyPx, viewH), size)
  }

  /** 옮겨 가기 시작 — 지금 자리에서 목표로. ms 가 0 이하면 곧바로 닿는다. */
  glideTo(goal: OrbitGoal, size: { w: number; h: number }, aspect: number, now: number, ms: number): void {
    const from = this.pose(size)
    let to: OrbitPose | null = null
    if (goal.kind === 'look') {
      to = { ...clampTarget(goal, size), az: from.az, el: from.el, dist: goal.close ? Math.min(from.dist, ORBIT_FOCUS_M) : from.dist }
    }
    this.glide = { from, to, start: now, ms, lowFrom: this.low, lowTo: 0 }
    if (!(ms > 0)) this.finish(size, aspect)
  }

  /** 한 곳을 보러 가는 끝 자리(가는 중이 아니면 지금 자리)에서 그림을 px 만큼 내려 둔다 — 처음 맞춤으로 가는 중에는 받지 않는다. */
  lower(px: number): void {
    if (!this.glide) this.low = px
    else if (this.glide.to) this.glide.lowTo = px
  }

  /** 옮겨 가는 끝 자리(가는 중이 아니면 지금 자리). */
  goalState(): OrbitState {
    return this.glide?.to ?? this.state
  }

  /** 옮겨 가기 한 회차 — 자리가 움직였으면 참(닿은 회차 포함). */
  step(now: number, size: { w: number; h: number }, aspect: number): boolean {
    const glide = this.glide
    if (!glide) return false
    const t = (now - glide.start) / glide.ms
    if (t >= 1) {
      this.finish(size, aspect)
      return true
    }
    const eased = easeOutQuad(t)
    this.place(blendOrbit(glide.from, glide.to ?? this.fitPose(size, aspect), eased))
    this.low = glide.lowFrom + (glide.lowTo - glide.lowFrom) * eased
    return true
  }

  /** 옮겨 가던 것을 끝 자리로 마친다. */
  finish(size: { w: number; h: number }, aspect: number): void {
    const glide = this.glide
    if (!glide) return
    if (glide.to) {
      this.place(glide.to)
      this.low = glide.lowTo
      this.hold()
    } else this.fit(size, aspect)
  }

  /** 처음 맞춤 — 움직이지 않은 자리로 되돌린다(그 뒤 크기가 바뀌면 다시 맞춘다). */
  private fit(size: { w: number; h: number }, aspect: number): void {
    this.target = null
    this.moved = false
    this.glide = null
    this.low = 0
    this.state = initialOrbit(size, aspect)
  }

  private fitPose(size: { w: number; h: number }, aspect: number): OrbitPose {
    return { x: size.w / 2, y: size.h / 2, ...initialOrbit(size, aspect) }
  }

  private place(pose: OrbitPose): void {
    this.target = { x: pose.x, y: pose.y }
    this.state = { az: pose.az, el: pose.el, dist: pose.dist }
  }

  /** 지금 자리를 쥔다 — 옮겨 가던 것을 걷고, 크기가 바뀌어도 다시 맞추지 않는다. */
  private hold(): void {
    this.glide = null
    this.moved = true
  }
}

export function orbitEye(target: V3, state: OrbitState): V3 {
  const flat = Math.cos(state.el) * state.dist
  return { x: target.x + flat * Math.cos(state.az), y: target.y + Math.sin(state.el) * state.dist, z: target.z + flat * Math.sin(state.az) }
}

export function placeOrbitCamera(camera: THREE.PerspectiveCamera, target: V3, state: OrbitState): void {
  const eye = orbitEye(target, state)
  camera.up.set(0, 1, 0)
  camera.position.set(eye.x, eye.y, eye.z)
  camera.lookAt(target.x, target.y, target.z)
  camera.updateMatrixWorld(true)
}

/** 정규 장치 좌표(NDC) → 캔버스 CSS px. 카메라 뒤면 방향을 되돌려 화면 밖 가장자리 쪽 자리로 낸다(visible 거짓). */
export function ndcToScreen(x: number, y: number, z: number, behind: boolean, width: number, height: number): ScreenPoint {
  let nx = x
  let ny = y
  if (behind) {
    nx = -nx
    ny = -ny
    const m = Math.max(Math.abs(nx), Math.abs(ny))
    if (m < 1e-6) {
      nx = 0
      ny = -1.0001
    } else if (m < 1.0001) {
      nx *= 1.0001 / m
      ny *= 1.0001 / m
    }
  }
  const visible = !behind && Math.abs(nx) <= 1 && Math.abs(ny) <= 1 && z >= -1 && z <= 1
  return { x: ((nx + 1) / 2) * width, y: ((1 - ny) / 2) * height, visible }
}

/** 바닥 다각형을 위에서 보아 앞면 차례(왼쪽 위 → 왼쪽 아래 → 오른쪽 아래 → 오른쪽 위 꼴 — 도면 y 아래 기준 신발끈 넓이 음수)로. */
export function topOrder(corners: readonly Vec2[]): Vec2[] {
  let area = 0
  for (let i = 0; i < corners.length; i += 1) {
    const a = corners[i]
    const b = corners[(i + 1) % corners.length]
    if (a && b) area += a.x * b.y - b.x * a.y
  }
  return area > 0 ? [...corners].reverse() : [...corners]
}

export function rectCorners(x0: number, y0: number, x1: number, y1: number): Vec2[] {
  return [
    { x: x0, y: y0 },
    { x: x0, y: y1 },
    { x: x1, y: y1 },
    { x: x1, y: y0 },
  ]
}

/** 바닥 칠 하나의 제자리 틀 — rect 는 돌린 뒤 상자라 90° · 270° 에서 제자리 폭 · 높이가 바뀐다. 돌림은 도면(y 아래)에서 시계 방향. */
export type DecalFrame = { cx: number; cy: number; lw: number; lh: number; cos: number; sin: number }

export function decalFrame(rect: Rect, rot: number): DecalFrame {
  const r = ((((Number(rot) || 0) % 360) + 360) % 360)
  const turned = Math.round(r / 90) % 2 === 1
  const rad = (r * Math.PI) / 180
  return {
    cx: rect.x + rect.w / 2,
    cy: rect.y + rect.h / 2,
    lw: turned ? rect.h : rect.w,
    lh: turned ? rect.w : rect.h,
    cos: Math.round(Math.cos(rad) * 1e9) / 1e9,
    sin: Math.round(Math.sin(rad) * 1e9) / 1e9,
  }
}

/** 제자리 (u 왼쪽에서 · v 위에서) → 도면 자리. */
export function decalPoint(frame: DecalFrame, u: number, v: number): Vec2 {
  const dx = u - frame.lw / 2
  const dy = v - frame.lh / 2
  return { x: frame.cx + dx * frame.cos - dy * frame.sin, y: frame.cy + dx * frame.sin + dy * frame.cos }
}

/** 천장 조명 줄의 도면 y — 깊이를 고르게 나눈 칸 가운데. */
export function lightRows(depth: number, spacing: number = LIGHT_ROW_M): number[] {
  if (!(depth > 0)) return []
  const n = Math.max(1, Math.round(depth / spacing))
  const step = depth / n
  return Array.from({ length: n }, (_, k) => step * (k + 0.5))
}

/** 점선 마디 [시작, 끝] — 0 에서 시작해 마디 · 틈을 되풀이하고 끝 마디는 길이에서 자른다. */
export function dashSpans(length: number, dash: number, gap: number): Array<[number, number]> {
  const spans: Array<[number, number]> = []
  if (!(length > 0 && dash > 0 && gap >= 0)) return spans
  for (let k = 0; k * (dash + gap) < length; k += 1) {
    const from = k * (dash + gap)
    spans.push([from, Math.min(length, from + dash)])
  }
  return spans
}

export type StatusStrip = { rect: Rect; tone: 'pre' | 'exit' | 'outline' }

/** 상자에서 near ~ far 만큼 떨어진(음수면 상자 안쪽) 둘레 띠의 네 조각(가로 둘은 모서리까지, 세로 둘은 그 사이 — 서로 겹치지 않음). */
function aroundRect(rect: Rect, near: number, far: number): Rect[] {
  const width = far - near
  const x0 = rect.x - far
  const w = rect.w + far * 2
  const h = rect.h + near * 2
  return [
    { x: x0, y: rect.y - far, w, h: width },
    { x: x0, y: rect.y + rect.h + near, w, h: width },
    { x: x0, y: rect.y - near, w: width, h },
    { x: rect.x + rect.w + near, y: rect.y - near, w: width, h },
  ]
}

/** 반출/이설 예정의 두 겹 테 — near ~ far 띠를 바깥부터 짙은 테두리(폭 line) · 노랑 · 짙은 테두리(폭 line) 세 줄로 나눈다. */
function exitRing(rect: Rect, near: number, far: number, line: number): StatusStrip[] {
  const bands = [
    ['outline', far - line, far],
    ['exit', near + line, far - line],
    ['outline', near, near + line],
  ] as const
  return bands.flatMap(([tone, from, to]) => aroundRect(rect, from, to).map((strip) => ({ rect: strip, tone })))
}

/** 윗면 안쪽 테가 차지하는 띠 — 가장자리에서 떼는 틈과 폭(짧은 변이 작은 상자는 함께 줄인다). */
function topRingBand(rect: Rect): { gap: number; width: number } {
  const short = Math.min(rect.w, rect.h)
  return { gap: Math.min(STATUS_RING_GAP_M, short * 0.05), width: Math.min(TOP_RING_W_M, short * TOP_RING_SHARE) }
}

/**
 * 반출/이설 예정 상자의 윗면 조각 — 윗면 안쪽 둘레에 바닥 테와 같은 두 겹 테(위에서 볼 때 바닥 테는 가늘고 앞줄 상자에 가린다). 모서리 선 · 강조색 선이
 * 남게 가장자리에서 조금 떼고, 짧은 변이 작은 상자는 폭 · 틈을 함께 줄인다. 다른 설비는 없다(반입 전은 상자 자체가 다르다).
 */
export function topStrips(rect: Rect, ring: UnitRing | null): StatusStrip[] {
  if (ring !== 'exit') return []
  const { gap, width } = topRingBand(rect)
  return exitRing(rect, -gap - width, -gap, width / 6)
}

/** 빗금을 칠하는 면 하나 — 점은 앞면 차례, UV 는 무늬 칸. */
export type HatchFace = { points: Tuple3[]; normal: Tuple3; uvs: UV[] }

/** 설비 상자의 옆면 넷 + 윗면의 빗금 면(받침 위). 윗면은 반출/이설 예정의 두 겹 테 안쪽에만 친다. 기운 쪽은 무늬의 가로(u)를 뒤집어 바꾼다. */
export function hatchFaces(rect: Rect, height: number, ring: UnitRing | null, slant: HatchSlant): HatchFace[] {
  const e = UNIT_HATCH_LIFT_M
  const t = UNIT_HATCH_M
  const k = slant === '/' ? 1 : -1
  const faces: HatchFace[] = []
  const around = topOrder(rectCorners(rect.x - e, rect.y - e, rect.x + rect.w + e, rect.y + rect.h + e))
  around.forEach((a, i) => {
    const b = around[(i + 1) % around.length]
    if (!b) return
    const len = Math.hypot(b.x - a.x, b.y - a.y)
    const u = (k * len) / t
    faces.push({
      points: [
        [a.x, PLINTH_M, a.y],
        [b.x, PLINTH_M, b.y],
        [b.x, height, b.y],
        [a.x, height, a.y],
      ],
      normal: [-(b.y - a.y) / len, 0, (b.x - a.x) / len],
      uvs: [
        [0, PLINTH_M / t],
        [u, PLINTH_M / t],
        [u, height / t],
        [0, height / t],
      ],
    })
  })
  const band = topRingBand(rect)
  const inset = ring === 'exit' ? band.gap + band.width : 0
  const top = topOrder(rectCorners(rect.x + inset, rect.y + inset, rect.x + rect.w - inset, rect.y + rect.h - inset))
  faces.push({
    points: top.map((p) => [p.x, height + e, p.y]),
    normal: [0, 1, 0],
    uvs: top.map((p) => [(k * p.x) / t, -p.y / t]),
  })
  return faces
}

/**
 * 설비 테의 바닥 조각 — 상자 변에서 STATUS_RING_GAP_M 떨어진 폭 STATUS_RING_W_M 띠. 반입 전은 네 모서리 칸을 늘 채운 점선 한 겹,
 * 반출/이설 예정은 바깥부터 짙은 테두리 · 노랑 · 짙은 테두리 세 줄(노랑 · 짙은 테두리 두 겹)이다. 조각끼리 겹치지 않는다.
 */
export function statusStrips(rect: Rect, ring: UnitRing | null): StatusStrip[] {
  if (!ring) return []
  const near = STATUS_RING_GAP_M
  const far = near + STATUS_RING_W_M
  if (ring === 'exit') return exitRing(rect, near, far, STATUS_RING_W_M / 4)
  const w = STATUS_RING_W_M
  const left = rect.x - far
  const right = rect.x + rect.w + near
  const top = rect.y - far
  const bottom = rect.y + rect.h + near
  const strips: Rect[] = []
  for (const x of [left, right]) for (const y of [top, bottom]) strips.push({ x, y, w, h: w })
  for (const [from, to] of dashSpans(rect.w + near * 2, PRE_DASH_M, PRE_GAP_M)) {
    for (const y of [top, bottom]) strips.push({ x: rect.x - near + from, y, w: to - from, h: w })
  }
  for (const [from, to] of dashSpans(rect.h + near * 2, PRE_DASH_M, PRE_GAP_M)) {
    for (const x of [left, right]) strips.push({ x, y: rect.y - near + from, w, h: to - from })
  }
  return strips.map((strip) => ({ rect: strip, tone: 'pre' as const }))
}

/** 설비 하나가 그려지는 메시와 그 안 차례 — 실물(반출/이설 예정 포함)은 불투명(body), 반입 전은 반투명(ghost). */
export type UnitSlot = { mesh: 'body' | 'ghost'; at: number }

/** 설비를 두 메시로 가른다 — slots 는 설비 차례 → 메시 · 인스턴스, bodyUnits · ghostUnits 는 인스턴스 → 설비 차례. */
export function unitSlots(units: readonly Pick<UnitBox, 'pre' | 'exitPlan'>[]): { slots: UnitSlot[]; bodyUnits: number[]; ghostUnits: number[] } {
  const slots: UnitSlot[] = []
  const bodyUnits: number[] = []
  const ghostUnits: number[] = []
  units.forEach((unit, i) => {
    const ghost = unitRing(unit) === 'pre'
    const list = ghost ? ghostUnits : bodyUnits
    slots.push({ mesh: ghost ? 'ghost' : 'body', at: list.length })
    list.push(i)
  })
  return { slots, bodyUnits, ghostUnits }
}

/** 바라본 · 고른 설비의 몸통 색 — 제 색을 조금 밝힌다. 면 색이 뜻이라 강조색을 섞지 않는다(강조는 모서리 선 · 바닥 고리가 맡는다). */
export function litHex(fill: string): string {
  return shadeHex(fill, 0.14)
}

/** 신호등을 세우는 설비인가 — 실물이고 보관 설비가 아니며 기둥을 세울 만큼 넓은 상자. */
export function hasTower(unit: Pick<UnitBox, 'pre' | 'storage' | 'rect'>): boolean {
  return !unit.pre && !unit.storage && Math.min(unit.rect.w, unit.rect.h) >= TOWER_SHORT_M
}

/** 윗면(top)에 선 신호등의 네 등 — 위부터 고장 · 대기 · 가동 · PM(lampOf 의 자리)이고 값은 그 등 아래 끝의 높이. */
export function towerLamps(top: number): [number, number, number, number] {
  const at = (fromTop: number) => top + TOWER_POLE_M + (3 - fromTop) * (TOWER_LAMP_M + TOWER_LAMP_GAP_M)
  return [at(0), at(1), at(2), at(3)]
}

/** 문 · 반입구 틀의 제자리 — origin + along·s + inward·d(d 는 벽 가운데 선에서 방 안쪽으로). s0 · s1 은 구멍 끝. */
export type OpeningFrame = { origin: Vec2; along: Vec2; inward: Vec2; s0: number; s1: number; depth: number; onWall: boolean }

export function openingFrame(opening: Opening, portal: Portal | null, size: { w: number; h: number }, thickness: number): OpeningFrame | null {
  const r = opening.rect
  const t = thickness
  const clampSpan = (a: number, b: number, max: number): [number, number] | null => {
    const s0 = Math.max(0, Math.min(a, b))
    const s1 = Math.min(max, Math.max(a, b))
    return s1 - s0 > 0.05 ? [s0, s1] : null
  }
  if (opening.side) {
    const alongX = opening.side === 'n' || opening.side === 's'
    const span = alongX ? clampSpan(r.x, r.x + r.w, size.w) : clampSpan(r.y, r.y + r.h, size.h)
    if (!span) return null
    const [s0, s1] = span
    const table = {
      n: { origin: { x: 0, y: -t / 2 }, along: { x: 1, y: 0 }, inward: { x: 0, y: 1 } },
      s: { origin: { x: 0, y: size.h + t / 2 }, along: { x: 1, y: 0 }, inward: { x: 0, y: -1 } },
      w: { origin: { x: -t / 2, y: 0 }, along: { x: 0, y: 1 }, inward: { x: 1, y: 0 } },
      e: { origin: { x: size.w + t / 2, y: 0 }, along: { x: 0, y: 1 }, inward: { x: -1, y: 0 } },
    }[opening.side]
    return { ...table, s0, s1, depth: t, onWall: true }
  }
  // 안쪽 문 — 통로면 normal 에 맞선 면, 아니면 상자의 긴 변을 따른 면에 문틀이 선다.
  const byNormal = portal ? Math.abs(portal.normal.x) > Math.abs(portal.normal.y) : r.h > r.w
  const cx = r.x + r.w / 2
  const cy = r.y + r.h / 2
  if (byNormal) {
    const nx = portal && portal.normal.x < 0 ? -1 : 1
    return { origin: { x: cx, y: 0 }, along: { x: 0, y: 1 }, inward: { x: nx, y: 0 }, s0: r.y, s1: r.y + r.h, depth: INNER_DOOR_DEPTH_M, onWall: false }
  }
  const ny = portal && portal.normal.y < 0 ? -1 : 1
  return { origin: { x: 0, y: cy }, along: { x: 1, y: 0 }, inward: { x: 0, y: ny }, s0: r.x, s1: r.x + r.w, depth: INNER_DOOR_DEPTH_M, onWall: false }
}

export function framePoint(f: OpeningFrame, s: number, d: number): Vec2 {
  return { x: f.origin.x + f.along.x * s + f.inward.x * d, y: f.origin.y + f.along.y * s + f.inward.y * d }
}

/** 통로 안내판 글 — 이어진 통로 「→ C1 2F」, 잠긴 통로 「C2 1F · 비활성 층」. */
export function signText(portal: Portal): { main: string; sub: string } {
  const sub = portal.label || (portal.kind === 'shutter' ? '반입구' : '문')
  return { main: portal.locked ? SPACE3D_TEXT.portalLocked(portal.target, portal.locked) : SPACE3D_TEXT.portalSign(portal.target), sub }
}

/**
 * 그린 틀 사이에 그리지 않고 지나간 화면 틀(requestAnimationFrame)이 있었는지 본다 — 부르는 쪽은 바뀐 틀만 그리므로, 쉰 틀이 낀 틈은
 * 그리기 비용이 아니라 쉰 시간이다(휠 눈금 · 느린 끌기). 그릴 때마다 다음 틀 · 그다음 틀에 하나씩 걸어, 둘째가 새 그림 없이 돌면
 * 사이의 틀을 쉬었다고 친다(그리는 틀 안에서는 이 칸이 부르는 쪽 고리보다 먼저 걸려 먼저 돈다).
 */
export class IdleFrameWatch {
  private pending = 0
  private idle = false
  private readonly schedule: (run: () => void) => number
  private readonly cancel: (id: number) => void

  constructor(schedule: (run: () => void) => number, cancel: (id: number) => void) {
    this.schedule = schedule
    this.cancel = cancel
  }

  /** 그림 한 번 — 앞 그림 뒤 쉰 틀이 있었으면 true. 다음 그림까지 다시 본다. */
  rendered(): boolean {
    const idle = this.idle
    this.idle = false
    if (this.pending) this.cancel(this.pending)
    this.pending = this.schedule(() => {
      this.pending = this.schedule(() => {
        this.pending = 0
        this.idle = true
      })
    })
    return idle
  }

  stop(): void {
    if (this.pending) this.cancel(this.pending)
    this.pending = 0
  }
}

/** 프레임 틈을 세어 DPR 을 낮출 때를 알린다 — 느린 틀이 이어진 수만 센다(빠른 틀 · 긴 틈 · 쉰 틀이 낀 틈은 처음부터). */
export class DprGovernor {
  private streak = 0
  private readonly limitMs: number
  private readonly needed: number
  private readonly gapMs: number

  constructor(limitMs: number = SLOW_FRAME_MS, needed: number = SLOW_FRAME_STREAK, gapMs: number = FRAME_GAP_MS) {
    this.limitMs = limitMs
    this.needed = needed
    this.gapMs = gapMs
  }

  /** 틀 사이 ms 를 넣는다(continuous 거짓 = 사이에 쉰 틀이 있었다) — 낮출 때가 되면 true(그 뒤 다시 처음부터 센다). */
  note(intervalMs: number, continuous = true): boolean {
    if (!continuous || !(intervalMs > 0) || intervalMs > this.gapMs) {
      this.streak = 0
      return false
    }
    this.streak = intervalMs > this.limitMs ? this.streak + 1 : 0
    if (this.streak < this.needed) return false
    this.streak = 0
    return true
  }
}

// ── 묶음 짓개 ───────────────────────────────────────────────────────────────

/** 재료 하나의 정적 기하를 한 BufferGeometry 로 모은다(위치 · 법선 · UV · 색(고를 때)). */
class Batch {
  private readonly pos: number[] = []
  private readonly nor: number[] = []
  private readonly uv: number[] = []
  private readonly col: number[] = []
  private readonly idx: number[] = []
  private readonly withColor: boolean

  constructor(withColor: boolean) {
    this.withColor = withColor
  }

  get empty(): boolean {
    return this.idx.length === 0
  }

  private vertex(p: Tuple3, n: Tuple3, uv: UV, c: THREE.Color | null): void {
    this.pos.push(p[0], p[1], p[2])
    this.nor.push(n[0], n[1], n[2])
    this.uv.push(uv[0], uv[1])
    if (this.withColor) this.col.push(c ? c.r : 1, c ? c.g : 1, c ? c.b : 1)
  }

  /** 볼록 다각형(앞면 차례) — 부채꼴로 쪼갠다. */
  poly(points: readonly Tuple3[], n: Tuple3, uvs: readonly UV[], c: THREE.Color | null = null): void {
    const base = this.pos.length / 3
    points.forEach((p, i) => this.vertex(p, n, uvs[i] ?? [0, 0], c))
    for (let i = 1; i + 1 < points.length; i += 1) this.idx.push(base, base + i, base + i + 1)
  }

  /** 도면 다각형을 바닥 높이 y 에 위를 보고 눕힌다 — uvTile 이 있으면 UV 는 m 를 칸으로 나눈 값. */
  floor(points: readonly Vec2[], y: number, c: THREE.Color | null = null, uvTile: number | null = null, down = false): void {
    const ordered = topOrder(points)
    const list = down ? [...ordered].reverse() : ordered
    const uvs: UV[] = list.map((p, i) => (uvTile ? [p.x / uvTile, -p.y / uvTile] : ([[0, 1], [0, 0], [1, 0], [1, 1]][i] as UV | undefined) ?? [0, 0]))
    this.poly(
      list.map((p) => [p.x, y, p.y] as Tuple3),
      [0, down ? -1 : 1, 0],
      uvs,
      c,
    )
  }

  /** 선 토막 하나를 폭 width 의 바닥 띠로. */
  line(a: Vec2, b: Vec2, width: number, y: number, c: THREE.Color | null): void {
    const dx = b.x - a.x
    const dy = b.y - a.y
    const len = Math.hypot(dx, dy)
    if (len < 1e-6) return
    const px = (-dy / len) * (width / 2)
    const py = (dx / len) * (width / 2)
    this.floor(
      [
        { x: a.x + px, y: a.y + py },
        { x: a.x - px, y: a.y - py },
        { x: b.x - px, y: b.y - py },
        { x: b.x + px, y: b.y + py },
      ],
      y,
      c,
    )
  }

  /** 서 있는 네모(가운데 · 바깥 법선 · 폭 · 높이) — 앞에서 보아 글이 바로 읽히는 UV(u 왼쪽 → 오른쪽, v 아래 → 위). */
  upright(center: V3, normal: Vec2, w: number, h: number, uv: { u0: number; v0: number; u1: number; v1: number }, c: THREE.Color | null = null): void {
    const len = Math.hypot(normal.x, normal.y) || 1
    const nx = normal.x / len
    const nz = normal.y / len
    // 오른쪽 = 위 × 법선 = (nz, 0, −nx).
    const rx = nz * (w / 2)
    const rz = -nx * (w / 2)
    const y0 = center.y - h / 2
    const y1 = center.y + h / 2
    this.poly(
      [
        [center.x - rx, y0, center.z - rz],
        [center.x + rx, y0, center.z + rz],
        [center.x + rx, y1, center.z + rz],
        [center.x - rx, y1, center.z - rz],
      ],
      [nx, 0, nz],
      [
        [uv.u0, uv.v0],
        [uv.u1, uv.v0],
        [uv.u1, uv.v1],
        [uv.u0, uv.v1],
      ],
      c,
    )
  }

  /** 바닥 다각형을 y0 ~ y1 로 세운 기둥꼴. uTile 이 있으면 옆면 u 는 m / uTile, vTile 이 있으면 v 는 높이 m / vTile(없으면 0 ~ 1). */
  prism(
    corners: readonly Vec2[],
    y0: number,
    y1: number,
    o: { uTile?: number | null; vTile?: number | null; top?: boolean; bottom?: boolean; topColor?: THREE.Color | null; sideColor?: THREE.Color | null } = {},
  ): void {
    if (!(y1 > y0)) return
    const c = topOrder(corners)
    const uTile = o.uTile ?? null
    const vTile = o.vTile ?? null
    const v0 = vTile ? y0 / vTile : 0
    const v1 = vTile ? y1 / vTile : 1
    for (let i = 0; i < c.length; i += 1) {
      const a = c[i]
      const b = c[(i + 1) % c.length]
      if (!a || !b) continue
      const ex = b.x - a.x
      const ez = b.y - a.y
      const len = Math.hypot(ex, ez)
      if (len < 1e-6) continue
      const u1 = uTile ? len / uTile : 1
      this.poly(
        [
          [a.x, y0, a.y],
          [b.x, y0, b.y],
          [b.x, y1, b.y],
          [a.x, y1, a.y],
        ],
        [-ez / len, 0, ex / len],
        [
          [0, v0],
          [u1, v0],
          [u1, v1],
          [0, v1],
        ],
        o.sideColor ?? null,
      )
    }
    if (o.top !== false) this.floor(c, y1, o.topColor ?? null, uTile)
    if (o.bottom) this.floor(c, y0, o.sideColor ?? null, uTile, true)
  }

  build(): THREE.BufferGeometry | null {
    if (this.empty) return null
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3))
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3))
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(this.uv, 2))
    if (this.withColor) geo.setAttribute('color', new THREE.Float32BufferAttribute(this.col, 3))
    geo.setIndex(this.idx)
    geo.computeBoundingSphere()
    geo.computeBoundingBox()
    return geo
  }
}

// ── 장면 세우기 ─────────────────────────────────────────────────────────────

type Built = {
  scene: FloorScene
  root: THREE.Group
  /** 둘러보기에서 높이를 ORBIT_WALL_M 로 누르는 것(벽 · 기둥 · 문틀 · 구멍 판). */
  structure: THREE.Group
  /** 둘러보기에서 숨기는 것(천장 · 조명 · 벽 위 인방 · 벽 안내판). */
  upper: THREE.Group
  /** 둘러보기에서만 보이는 것(통로 안내 스프라이트 · 내 자리). */
  orbitOnly: THREE.Group
  sprites: THREE.Sprite[]
  me: THREE.Group
  /** 그린 설비(모서리 선 · 강조가 이 배열 차례를 쓴다). */
  units: readonly UnitBox[]
  /** 실물 몸통 · 반입 전 반투명 몸통 — 한 대도 없으면 null. */
  bodies: THREE.InstancedMesh | null
  ghosts: THREE.InstancedMesh | null
  /** 설비 차례 → 메시 · 인스턴스, 인스턴스 → 설비 차례(unitSlots). */
  slots: readonly UnitSlot[]
  bodyUnits: readonly number[]
  ghostUnits: readonly number[]
  pickables: THREE.Object3D[]
  edgeColors: THREE.BufferAttribute | null
  edgeBase: Float32Array | null
  index: Map<string, number>
  fills: THREE.Color[]
  lit: number | null
  ring: THREE.Mesh | null
  disposables: { dispose(): void }[]
}

const tmpMatrix = new THREE.Matrix4()
const tmpPos = new THREE.Vector3()
const tmpQuat = new THREE.Quaternion()
const tmpScale = new THREE.Vector3()

function unitGeometry(withColor: boolean, sideShade: number): THREE.BufferGeometry {
  const batch = new Batch(withColor)
  const side = new THREE.Color(sideShade, sideShade, sideShade)
  const top = new THREE.Color(1, 1, 1)
  batch.prism(rectCorners(-0.5, -0.5, 0.5, 0.5), 0, 1, { topColor: top, sideColor: side })
  const geo = batch.build()
  if (!geo) throw new Error('unit geometry')
  return geo
}

function decalColor(decal: Decal, palette: MaterialKit['palette']): string {
  const fallback = decal.kind === 'arrow' ? palette.accent : decal.kind === 'text' ? palette.text : palette.decalDefault
  return parseHex(decal.color, fallback)
}

function linear(hex: string): THREE.Color {
  return new THREE.Color(hex)
}

/** 장면 하나를 three 묶음으로 짓는다 — 여기서 만든 기하 · 재료 · 그림은 모두 disposables 에 들어 다음 장면이 설 때 풀린다(kit 의 것은 그대로 쓴다). */
export function buildWorld(scene: FloorScene, kit: MaterialKit, maxTexture: number, anisotropy: number): Built {
  const palette = kit.palette
  const W = Math.max(1, scene.size.w)
  const H = Math.max(1, scene.size.h)
  const ceiling = scene.ceiling > 0 ? scene.ceiling : CEILING_M
  const T = WALL_THICK_M
  const root = new THREE.Group()
  const structure = new THREE.Group()
  const upper = new THREE.Group()
  const orbitOnly = new THREE.Group()
  root.add(structure, upper, orbitOnly)
  const disposables: { dispose(): void }[] = []
  const pickables: THREE.Object3D[] = []

  const addMesh = (batch: Batch, material: THREE.Material, parent: THREE.Object3D, order = 0): THREE.Mesh | null => {
    const geo = batch.build()
    if (!geo) return null
    disposables.push(geo)
    const mesh = new THREE.Mesh(geo, material)
    mesh.renderOrder = order
    mesh.matrixAutoUpdate = false
    mesh.updateMatrix()
    parent.add(mesh)
    return mesh
  }

  // 바닥 — 벽 바깥 끝까지.
  const floor = new Batch(false)
  floor.floor(rectCorners(-T, -T, W + T, H + T), 0, null, FLOOR_MAJOR_M)
  addMesh(floor, kit.floor, root)

  // 벽 · 걸레받이 · 모서리 채움.
  const walls = new Batch(false)
  const skirting = new Batch(false)
  // 벽 · 기둥 윗면(자른 면) — 걷기에서는 천장 위라 안 보이고, 둘러보기(돌하우스)에서 벽 선을 진하게 잡는다.
  const caps = new Batch(false)
  for (const seg of scene.walls) {
    const dx = seg.b.x - seg.a.x
    const dy = seg.b.y - seg.a.y
    const len = Math.hypot(dx, dy)
    if (len < 1e-6) continue
    const th = seg.thickness > 0 ? seg.thickness : T
    const px = (-dy / len) * (th / 2)
    const py = (dx / len) * (th / 2)
    const corners = (k: number) => [
      { x: seg.a.x + px * k, y: seg.a.y + py * k },
      { x: seg.a.x - px * k, y: seg.a.y - py * k },
      { x: seg.b.x - px * k, y: seg.b.y - py * k },
      { x: seg.b.x + px * k, y: seg.b.y + py * k },
    ]
    const wallTop = seg.height > 0 ? seg.height : ceiling
    walls.prism(corners(1), 0, wallTop, { uTile: PANEL_M, top: false })
    caps.floor(corners(1), wallTop)
    skirting.prism(corners((th + 0.03) / th), 0, SKIRTING_M)
  }
  for (const [x, y] of [
    [-T, -T],
    [W, -T],
    [-T, H],
    [W, H],
  ] as const) {
    walls.prism(rectCorners(x, y, x + T, y + T), 0, ceiling, { uTile: PANEL_M, top: false })
    caps.floor(rectCorners(x, y, x + T, y + T), ceiling)
  }
  const wallMesh = addMesh(walls, kit.wall, structure)
  if (wallMesh) pickables.push(wallMesh)
  addMesh(skirting, kit.skirting, root)

  // 기둥 — 바닥 ~ 천장 콘크리트.
  const columns = new Batch(false)
  for (const col of scene.columns) {
    const r = col.rect
    if (!(r.w > 0 && r.h > 0)) continue
    columns.prism(rectCorners(r.x, r.y, r.x + r.w, r.y + r.h), 0, ceiling, { uTile: 1, vTile: 1, top: false })
    caps.floor(rectCorners(r.x, r.y, r.x + r.w, r.y + r.h), ceiling)
  }
  addMesh(caps, kit.skirting, structure)
  const columnMesh = addMesh(columns, kit.column, structure)
  if (columnMesh) pickables.push(columnMesh)

  // 천장 — FFU 판 + 조명 띠 + 빛 번짐.
  const ceil = new Batch(false)
  ceil.floor(rectCorners(0, 0, W, H), ceiling, null, FFU_M, true)
  addMesh(ceil, kit.ceiling, upper)
  const strips = new Batch(false)
  const halos = new Batch(false)
  for (const z of lightRows(H)) {
    strips.prism(rectCorners(0.4, z - 0.07, Math.max(0.5, W - 0.4), z + 0.07), ceiling - LIGHT_DROP_M, ceiling - 0.008, { bottom: true, top: false })
    halos.floor(rectCorners(0.3, z - 0.26, Math.max(0.4, W - 0.3), z + 0.26), ceiling - 0.012, null, null, true)
  }
  addMesh(strips, kit.lightStrip, upper)
  addMesh(halos, kit.lightGlow, upper, 9)

  // 바닥 칠.
  const fills = new Batch(true)
  const lines = new Batch(true)
  const solids = new Batch(true)
  const hatches = new Batch(true)
  const keepOuts = new Batch(false)
  const floorLabels: { entry: LabelEntry; place: (cellUv: { u0: number; v0: number; u1: number; v1: number }, batch: Batch) => void }[] = []
  for (const decal of scene.decals) {
    const r = decal.rect
    if (!(r.w > 0 && r.h > 0)) continue
    const f = decalFrame(r, decal.rot)
    const hex = decalColor(decal, palette)
    const c = linear(hex)
    const local = (u: number, v: number) => decalPoint(f, u, v)
    const box = [local(0, 0), local(0, f.lh), local(f.lw, f.lh), local(f.lw, 0)]
    const outline = (width: number, color: THREE.Color, sides: readonly [number, number][] = [[0, 1], [1, 2], [2, 3], [3, 0]]) => {
      for (const [i, j] of sides) {
        const a = box[i]
        const b = box[j]
        if (a && b) lines.line(a, b, width, 0.006, color)
      }
    }
    if (decal.kind === 'zone') {
      fills.floor(box, 0.004, c)
      if (decal.hatch) hatches.floor(box, 0.005, c, HATCH_M)
      if (decal.keepOut) keepOuts.floor(box, 0.005, null, HATCH_M)
      outline(0.08, decal.keepOut ? linear(palette.keepOutLine) : c)
      const name = (decal.label || '영역') + (decal.keepOut ? ' · 설비 금지' : '')
      const tw = Math.min(r.w * 0.7, 5)
      const th = tw / 4
      if (th <= r.h * 0.6) {
        floorLabels.push({
          entry: { text: name, style: 'tag', color: decal.keepOut ? palette.keepOutLine : hex },
          place: (uv, batch) => flatLabel(batch, { x: r.x + 0.15 + tw / 2, y: r.y + 0.15 + th / 2 }, tw, th, 0, uv),
        })
      }
    } else if (decal.kind === 'shape') {
      fills.floor(box, 0.004, c)
      outline(0.07, c)
    } else if (decal.kind === 'bay') {
      // 베이 ⊃ — 오른쪽이 굽은 곳, 왼쪽이 열림.
      fills.floor(box, 0.004, c)
      outline(0.1, c, [
        [3, 0],
        [2, 3],
        [1, 2],
      ])
    } else if (decal.kind === 'arrow') {
      const lh = f.lh
      const lw = f.lw
      const hl = Math.min(lh * 0.9, lw * 0.4)
      const hw = Math.min(lh, Math.max(0.3, lh * 0.9))
      const shaft = Math.max(0.1, Math.min(lh * 0.24, 0.5))
      solids.floor([local(lh * 0.15, lh / 2 - shaft / 2), local(lh * 0.15, lh / 2 + shaft / 2), local(lw - hl * 0.95, lh / 2 + shaft / 2), local(lw - hl * 0.95, lh / 2 - shaft / 2)], 0.007, c)
      solids.floor([local(lw - hl, lh / 2 - hw / 2), local(lw - hl, lh / 2 + hw / 2), local(lw, lh / 2)], 0.007, c)
    } else if (decal.kind === 'footprints') {
      const stride = 0.7
      const n = Math.max(1, Math.floor(f.lw / stride))
      for (let k = 0; k < n; k += 1) {
        const u = (k + 0.5) * (f.lw / n)
        const v = f.lh / 2 + (k % 2 === 0 ? -1 : 1) * Math.min(0.14, f.lh / 4)
        const pts: Vec2[] = []
        for (let s = 0; s < 10; s += 1) {
          const a = (s / 10) * Math.PI * 2
          pts.push(local(u + Math.cos(a) * 0.15, v + Math.sin(a) * 0.065))
        }
        solids.floor(pts, 0.007, c)
      }
    } else if (decal.kind === 'text') {
      const value = decal.label || '글자'
      const tw = Math.min(f.lw, f.lh * 4)
      const th = tw / 4
      floorLabels.push({
        entry: { text: value, style: 'floor', color: hex },
        place: (uv, batch) => flatLabel(batch, { x: f.cx, y: f.cy }, tw, th, decal.rot, uv),
      })
    }
  }
  addMesh(fills, kit.decalFill, root, DECAL_LAYER.fill)
  addMesh(hatches, kit.hatch, root, DECAL_LAYER.hatch)
  addMesh(keepOuts, kit.keepOut, root, DECAL_LAYER.hatch)
  addMesh(lines, kit.decalLine, root, DECAL_LAYER.line)
  addMesh(solids, kit.decalSolid, root, DECAL_LAYER.solid)

  // 문 · 반입구 — 틀 · 인방 · 구멍 판 · 안내판.
  const portals = new Map<string, Portal>()
  for (const p of scene.portals) portals.set(p.markId, p)
  const frames = new Batch(false)
  const lintels = new Batch(false)
  const glows = new Batch(false)
  const lockedPlates = new Batch(false)
  const shutters = new Batch(false)
  const doors = new Batch(false)
  const portalFloor = new Batch(true)
  const passages = new Batch(true)
  const sprites: THREE.Sprite[] = []
  const accent = linear(palette.accent)
  const lockedColor = linear(palette.locked)
  for (const opening of scene.openings) {
    const portal = portals.get(opening.markId) ?? null
    const f = openingFrame(opening, portal, { w: W, h: H }, T)
    if (!f) continue
    const oh = Math.min(opening.height > 0 ? opening.height : DOOR_HEIGHT_M, ceiling - 0.05)
    const half = f.depth / 2 + 0.04
    const box = (sa: number, sb: number, da: number, db: number) => [framePoint(f, sa, da), framePoint(f, sa, db), framePoint(f, sb, db), framePoint(f, sb, da)]
    frames.prism(box(f.s0 - FRAME_M * 0.6, f.s0 + FRAME_M * 0.4, -half, half), 0, oh + FRAME_M)
    frames.prism(box(f.s1 - FRAME_M * 0.4, f.s1 + FRAME_M * 0.6, -half, half), 0, oh + FRAME_M)
    frames.prism(box(f.s0 - FRAME_M * 0.6, f.s1 + FRAME_M * 0.6, -half, half), oh, oh + FRAME_M, { bottom: true })
    if (f.onWall) lintels.prism(box(f.s0, f.s1, -T / 2, T / 2), oh, ceiling, { uTile: PANEL_M })
    const mid = framePoint(f, (f.s0 + f.s1) / 2, 0)
    const span = f.s1 - f.s0
    const plane = { x: mid.x, y: oh / 2, z: mid.y }
    if (portal && !portal.locked) {
      glows.upright(plane, f.inward, span, oh, { u0: 0, v0: 0, u1: 1, v1: 1 })
    } else if (portal) {
      lockedPlates.upright(plane, f.inward, span, oh, { u0: 0, v0: 0, u1: 1, v1: 1 })
    } else if (f.onWall && opening.kind === 'shutter') {
      shutters.upright(plane, f.inward, span, oh, { u0: 0, v0: 0, u1: span, v1: oh / SLAT_M })
    } else if (f.onWall) {
      const leaf = { x: mid.x + f.inward.x * 0.02, y: oh / 2, z: mid.y + f.inward.y * 0.02 }
      doors.upright(leaf, f.inward, span, oh, { u0: 0, v0: 0, u1: 1, v1: 1 })
    }
    if (!portal) continue
    if (f.onWall) passage(passages, f, oh, passageTone(portal, palette))
    // 바닥 띠 + 바깥(구멍) 쪽을 가리키는 꺾쇠 둘.
    const tr = portal.trigger
    if (tr.w > 0 && tr.h > 0) {
      portalFloor.floor(rectCorners(tr.x, tr.y, tr.x + tr.w, tr.y + tr.h), 0.009, portal.locked ? lockedColor : accent)
      if (!portal.locked) {
        const out = { x: -f.inward.x, y: -f.inward.y }
        const side = f.along
        const reach = Math.min(0.45, span / 3)
        for (const back of [0.25, 0.75]) {
          const tip = framePoint(f, (f.s0 + f.s1) / 2, f.depth / 2 + back)
          const tipPt = { x: tip.x + out.x * 0.12, y: tip.y + out.y * 0.12 }
          for (const sgn of [-1, 1]) {
            const arm = { x: tip.x - out.x * 0.28 + side.x * reach * sgn, y: tip.y - out.y * 0.28 + side.y * reach * sgn }
            portalFloor.line(tipPt, arm, 0.1, 0.0095, accent)
          }
        }
      }
    }
    const { main, sub } = signText(portal)
    // 바닥 글 — 띠 바로 앞(방 쪽)에 방에서 통로를 보고 읽히게 눕힌다(안내판은 눈높이보다 높아 가까이서는 화면 밖이다).
    const lw = Math.min(span * 0.8, 3.2)
    const lh = lw / 4
    const bandEdge = triggerReach(portal.trigger, f)
    const labelAt = framePoint(f, (f.s0 + f.s1) / 2, bandEdge + 0.15 + lh / 2)
    const facing = { x: -f.inward.x, y: -f.inward.y }
    const rot = (Math.atan2(facing.x, -facing.y) * 180) / Math.PI
    floorLabels.push({
      entry: { text: main, style: 'tag', color: portal.locked ? palette.locked : palette.accent },
      place: (uv, batch) => flatLabel(batch, labelAt, lw, lh, rot, uv),
    })
    const tex = makeSignTexture(main, sub, portal.locked !== null, palette, anisotropy)
    disposables.push(tex)
    const room = ceiling - oh
    let sh = Math.max(0.3, Math.min(0.55, room * 0.8))
    let sw = sh * 4
    const roomW = Math.max(1.2, span)
    if (sw > roomW) {
      sw = roomW
      sh = sw / 4
    }
    const sy = f.onWall ? oh + Math.min(0.5, room / 2) : oh + FRAME_M + sh / 2 + 0.05
    const signMat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false })
    disposables.push(signMat)
    const sign = new Batch(false)
    const faces = f.onWall ? [1] : [1, -1]
    for (const k of faces) {
      const at = framePoint(f, (f.s0 + f.s1) / 2, k * (f.depth / 2 + 0.03))
      sign.upright({ x: at.x, y: sy, z: at.y }, { x: f.inward.x * k, y: f.inward.y * k }, sw, sh, { u0: 0, v0: 0, u1: 1, v1: 1 })
    }
    // 복도 안쪽 끝 벽에 같은 안내판을 크게 — 통로 앞에 바짝 서도(위 안내판이 화면 밖) 빛 판 너머로 갈 층이 읽힌다.
    if (f.onWall) {
      const bw = Math.min(span * 0.7, 4.8)
      const back = framePoint(f, (f.s0 + f.s1) / 2, -f.depth / 2 - PASSAGE_M + 0.02)
      sign.upright({ x: back.x, y: Math.min(EYE_M, oh * 0.6), z: back.y }, f.inward, bw, bw / 4, { u0: 0, v0: 0, u1: 1, v1: 1 })
    }
    addMesh(sign, signMat, upper, 11)
    const spriteMat = new THREE.SpriteMaterial({ map: tex, transparent: true, toneMapped: false })
    disposables.push(spriteMat)
    const sprite = new THREE.Sprite(spriteMat)
    const inner = framePoint(f, (f.s0 + f.s1) / 2, f.depth / 2 + 1.2)
    sprite.position.set(inner.x, ORBIT_WALL_M + 0.9, inner.y)
    sprite.renderOrder = 12
    orbitOnly.add(sprite)
    sprites.push(sprite)
  }
  addMesh(frames, kit.frame, structure)
  addMesh(lintels, kit.wall, upper)
  addMesh(shutters, kit.shutter, structure)
  addMesh(doors, kit.door, structure)
  addMesh(glows, kit.portalGlow, structure, 10)
  addMesh(lockedPlates, kit.portalLocked, structure, 10)
  addMesh(portalFloor, kit.portalFloor, root, DECAL_LAYER.portal)
  addMesh(passages, kit.passage, upper)

  // 설비 — 몸통(실물 · 반입 전 반투명) · 받침 · 신호등(InstancedMesh), 모서리 선 · 이름판 · 바닥 테(묶음). 받침 · 신호등은 실물 몫이다.
  const units = scene.units.filter((u) => u.rect.w > 0 && u.rect.h > 0)
  const index = new Map<string, number>()
  const fillColors: THREE.Color[] = []
  const { slots, bodyUnits, ghostUnits } = unitSlots(units)
  let bodies: THREE.InstancedMesh | null = null
  let ghosts: THREE.InstancedMesh | null = null
  let edgeColors: THREE.BufferAttribute | null = null
  let edgeBase: Float32Array | null = null
  if (units.length > 0) {
    const bodyGeo = unitGeometry(true, 0.86)
    const plainGeo = unitGeometry(false, 1)
    const poleGeo = new THREE.CylinderGeometry(0.022, 0.022, 1, 8).translate(0, 0.5, 0)
    const lampGeo = new THREE.CylinderGeometry(TOWER_LAMP_R_M, TOWER_LAMP_R_M, 1, 16).translate(0, 0.5, 0)
    disposables.push(bodyGeo, plainGeo, poleGeo, lampGeo)
    const towered = units.filter(hasTower)
    const litLamps = towered.filter((u) => lampOf(u.live) !== null).length
    if (bodyUnits.length > 0) bodies = new THREE.InstancedMesh(bodyGeo, kit.unitBody, bodyUnits.length)
    if (ghostUnits.length > 0) {
      ghosts = new THREE.InstancedMesh(bodyGeo, kit.unitGhost, ghostUnits.length)
      ghosts.renderOrder = GHOST_ORDER
    }
    const plinths = new THREE.InstancedMesh(plainGeo, kit.plinth, Math.max(1, bodyUnits.length))
    const poles = new THREE.InstancedMesh(poleGeo, kit.pole, Math.max(1, towered.length))
    const lampsOff = new THREE.InstancedMesh(lampGeo, kit.lampOff, Math.max(1, towered.length * 4 - litLamps))
    const lamps = new THREE.InstancedMesh(lampGeo, kit.lampOn, Math.max(1, litLamps))
    plinths.count = bodyUnits.length
    poles.count = towered.length
    lampsOff.count = towered.length * 4 - litLamps
    lamps.count = litLamps
    const status = new Batch(true)
    const tops = new Batch(true)
    const hatched = new Batch(true)
    const faded = (hex: string) => dimHex(hex, palette.floor, kit.dimShare)
    const ringTone = (of: (hex: string) => string) => ({ pre: linear(of(palette.ringPre)), exit: linear(of(palette.ringExit)), outline: linear(of(palette.ringExitOutline)) })
    const ringFull = ringTone((hex) => hex)
    const ringFaded = ringTone(faded)
    const edgePos: number[] = []
    const edgeCol: number[] = []
    units.forEach((u, i) => {
      index.set(u.id, i)
      const r = u.rect
      const h = unitTopM(u)
      const ring = unitRing(u)
      const shown = (hex: string) => (u.dim ? faded(hex) : hex)
      const statusTone = u.dim ? ringFaded : ringFull
      const color = linear(shown(u.fill))
      fillColors.push(color)
      tmpPos.set(r.x + r.w / 2, PLINTH_M, r.y + r.h / 2)
      tmpScale.set(r.w, h - PLINTH_M, r.h)
      const slot = slots[i]
      const body = slot?.mesh === 'ghost' ? ghosts : bodies
      if (slot) {
        body?.setMatrixAt(slot.at, tmpMatrix.compose(tmpPos, tmpQuat, tmpScale))
        body?.setColorAt(slot.at, color)
      }
      if (slot?.mesh === 'body') {
        const inset = Math.min(0.08, r.w / 4, r.h / 4)
        tmpPos.set(r.x + r.w / 2, 0, r.y + r.h / 2)
        tmpScale.set(r.w - inset * 2, PLINTH_M, r.h - inset * 2)
        plinths.setMatrixAt(slot.at, tmpMatrix.compose(tmpPos, tmpQuat, tmpScale))
      }
      for (const strip of statusStrips(r, ring)) {
        status.floor(rectCorners(strip.rect.x, strip.rect.y, strip.rect.x + strip.rect.w, strip.rect.y + strip.rect.h), 0.011, statusTone[strip.tone])
      }
      for (const strip of topStrips(r, ring)) {
        tops.floor(rectCorners(strip.rect.x, strip.rect.y, strip.rect.x + strip.rect.w, strip.rect.y + strip.rect.h), h + 0.006, statusTone[strip.tone])
      }
      for (const hatch of unitHatches(u, scene.live === true, palette.hatch)) {
        const tone = linear(shown(hatchTone(u.fill, hatch)))
        for (const face of hatchFaces(r, h, ring, hatch.slant)) hatched.poly(face.points, face.normal, face.uvs, tone)
      }
      // 모서리 선 — 상자 12 줄(바닥 받침 위부터).
      const e = 0.004
      const x0 = r.x - e
      const x1 = r.x + r.w + e
      const z0 = r.y - e
      const z1 = r.y + r.h + e
      const y0 = PLINTH_M
      const y1 = h + e
      const corners: Tuple3[] = [
        [x0, y0, z0],
        [x1, y0, z0],
        [x1, y0, z1],
        [x0, y0, z1],
        [x0, y1, z0],
        [x1, y1, z0],
        [x1, y1, z1],
        [x0, y1, z1],
      ]
      const pairs = [
        [0, 1],
        [1, 2],
        [2, 3],
        [3, 0],
        [4, 5],
        [5, 6],
        [6, 7],
        [7, 4],
        [0, 4],
        [1, 5],
        [2, 6],
        [3, 7],
      ] as const
      const ec = linear(shown(u.pre ? palette.ringPre : edgeColor(u.fill, u.ink, palette)))
      for (const [a, b] of pairs) {
        for (const k of [a, b]) {
          const p = corners[k]
          if (p) edgePos.push(p[0], p[1], p[2])
          edgeCol.push(ec.r, ec.g, ec.b)
        }
      }
    })
    // 신호등 — 설비 상태의 판정이 가리키는 자리 등 하나만 켠다. 다른 색 기준 · 상태 모름 · 판정 없음은 넷 다 꺼진 회색이다.
    const lampTone = [palette.lampDown, palette.lampIdle, palette.lampRun, palette.lampPm].map(linear)
    let offAt = 0
    let litAt = 0
    towered.forEach((u, k) => {
      const r = u.rect
      const h = unitTopM(u)
      const off = Math.min(0.3, r.w / 4, r.h / 4)
      const tx = r.x + r.w - off
      const tz = r.y + off
      tmpScale.set(1, TOWER_POLE_M, 1)
      poles.setMatrixAt(k, tmpMatrix.compose(tmpPos.set(tx, h, tz), tmpQuat, tmpScale))
      const on = lampOf(u.live)
      tmpScale.set(1, TOWER_LAMP_M, 1)
      towerLamps(h).forEach((y, slot) => {
        tmpMatrix.compose(tmpPos.set(tx, y, tz), tmpQuat, tmpScale)
        const tone = lampTone[slot]
        if (slot === on && tone) {
          lamps.setMatrixAt(litAt, tmpMatrix)
          lamps.setColorAt(litAt, tone)
          litAt += 1
        } else {
          lampsOff.setMatrixAt(offAt, tmpMatrix)
          offAt += 1
        }
      })
    })
    for (const mesh of [bodies, ghosts, plinths, poles, lampsOff, lamps]) {
      if (!mesh) continue
      mesh.instanceMatrix.needsUpdate = true
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
      mesh.computeBoundingSphere()
      mesh.computeBoundingBox()
      root.add(mesh)
      disposables.push(mesh)
    }
    // 실물 · 신호등이 하나도 없으면 빈 묶음은 그리지 않는다.
    plinths.visible = bodyUnits.length > 0
    for (const mesh of [poles, lampsOff]) mesh.visible = towered.length > 0
    lamps.visible = litLamps > 0
    for (const mesh of [bodies, ghosts]) if (mesh) pickables.push(mesh)
    addMesh(status, kit.statusRing, root, DECAL_LAYER.status)
    // 걷기에서는 눈높이보다 낮은 보관 설비의 윗면이 보이므로 둘러보기 묶음에만 둔다. 상자 · 모서리 선 뒤, 이름판 앞에 그린다.
    addMesh(tops, kit.topRing, orbitOnly, 1)
    addMesh(hatched, kit.unitHatch, root, HATCH_ORDER)

    const edgeGeo = new THREE.BufferGeometry()
    edgeGeo.setAttribute('position', new THREE.Float32BufferAttribute(edgePos, 3))
    edgeColors = new THREE.Float32BufferAttribute(edgeCol, 3)
    edgeBase = new Float32Array(edgeCol)
    edgeGeo.setAttribute('color', edgeColors)
    edgeGeo.computeBoundingSphere()
    disposables.push(edgeGeo)
    const edges = new THREE.LineSegments(edgeGeo, kit.edges)
    edges.matrixAutoUpdate = false
    root.add(edges)
  }

  // 글자판 — 설비 이름판(윗면 + 옆면 넷) · 바닥 글 · 영역 꼬리표.
  const plateEntries: LabelEntry[] = units.map((u) => ({
    text: unitName(u),
    style: 'plate',
    color: u.dim ? dimHex(u.fill, palette.floor, kit.dimShare) : u.fill,
    faded: u.dim,
  }))
  if (plateEntries.length > 0) {
    const atlas = buildLabelAtlas(plateEntries, maxTexture, palette, anisotropy)
    placeAtlas(atlas, root, disposables, (batch, i, uv) => {
      const u = units[i]
      if (u) unitPlates(batch, u, uv)
    }, { alphaTest: 0.5 }, 0)
  }
  placeSigns(units, kit, anisotropy, orbitOnly, upper, disposables)
  if (floorLabels.length > 0) {
    const atlas = buildLabelAtlas(
      floorLabels.map((l) => l.entry),
      maxTexture,
      palette,
      anisotropy,
    )
    placeAtlas(atlas, root, disposables, (batch, i, uv) => floorLabels[i]?.place(uv, batch), { decal: true }, DECAL_LAYER.text)
  }

  // 내 자리(둘러보기) — 강조색 원판 + 바라보는 쪽 뿔.
  const me = new THREE.Group()
  const meDisc = new THREE.CylinderGeometry(0.42, 0.42, 0.06, 28)
  const meCone = new THREE.ConeGeometry(0.22, 0.6, 18).rotateZ(-Math.PI / 2).translate(0.55, 0.35, 0)
  const meMat = new THREE.MeshBasicMaterial({ color: accent, toneMapped: false })
  disposables.push(meDisc, meCone, meMat)
  me.add(new THREE.Mesh(meDisc, meMat), new THREE.Mesh(meCone, meMat))
  const mePole = new THREE.CylinderGeometry(0.05, 0.05, EYE_M, 10).translate(0, EYE_M / 2, 0)
  disposables.push(mePole)
  me.add(new THREE.Mesh(mePole, meMat))
  orbitOnly.add(me)

  return {
    scene,
    root,
    structure,
    upper,
    orbitOnly,
    sprites,
    me,
    units,
    bodies,
    ghosts,
    slots,
    bodyUnits,
    ghostUnits,
    pickables,
    edgeColors,
    edgeBase,
    index,
    fills: fillColors,
    lit: null,
    ring: null,
    disposables,
  }
}

/** 통로 띠가 방 쪽으로 닿는 끝 — 틀 가운데 선에서 안쪽으로 잰 거리(띠가 없으면 벽 안쪽 면 + PORTAL_DEPTH_M). */
export function triggerReach(trigger: Rect, f: OpeningFrame): number {
  if (!(trigger.w > 0 && trigger.h > 0)) return f.depth / 2 + PORTAL_DEPTH_M
  let best = -Infinity
  for (const c of rectCorners(trigger.x, trigger.y, trigger.x + trigger.w, trigger.y + trigger.h)) {
    best = Math.max(best, (c.x - f.origin.x) * f.inward.x + (c.y - f.origin.y) * f.inward.y)
  }
  return best
}

/** 통로 너머 짧은 복도의 색 — 이어진 통로는 강조색을 어둡게, 잠긴 통로는 회색을 어둡게. */
export function passageTone(portal: Pick<Portal, 'locked'>, palette: Pick<MaterialKit['palette'], 'accent' | 'locked'>): string {
  return portal.locked ? shadeHex(palette.locked, -0.45) : shadeHex(palette.accent, -0.55)
}

/** 벽 구멍 바깥의 짧은 복도(깊이 PASSAGE_M) — 구멍으로 빈 바깥이 보이지 않게 바닥 · 옆 · 안쪽 끝 · 천장을 세운다(방 쪽은 연다). */
function passage(batch: Batch, f: OpeningFrame, oh: number, toneHex: string): void {
  const tone = linear(toneHex)
  const floorTone = linear(shadeHex(toneHex, 0.18))
  const a = f.s0 - 0.3
  const b = f.s1 + 0.3
  const near = -f.depth / 2
  const far = near - PASSAGE_M
  const top = oh + 0.3
  const at = (s: number, d: number) => framePoint(f, s, d)
  batch.floor([at(a, near), at(a, far), at(b, far), at(b, near)], 0, floorTone)
  batch.floor([at(a, near), at(a, far), at(b, far), at(b, near)], top, tone, null, true)
  const backMid = at((a + b) / 2, far)
  const full = { u0: 0, v0: 0, u1: 1, v1: 1 }
  batch.upright({ x: backMid.x, y: top / 2, z: backMid.y }, f.inward, b - a, top, full, tone)
  for (const [s, k] of [
    [a, 1],
    [b, -1],
  ] as const) {
    const mid = at(s, (near + far) / 2)
    batch.upright({ x: mid.x, y: top / 2, z: mid.y }, { x: f.along.x * k, y: f.along.y * k }, PASSAGE_M, top, full, linear(shadeHex(toneHex, 0.08)))
  }
}

/** 눕힌 글자판 하나 — 가운데 · 폭 · 높이 · 돌림(도면 시계 방향 도). 글 위쪽은 돌리기 전 북(−y). */
function flatLabel(batch: Batch, center: Vec2, w: number, h: number, rotDeg: number, uv: { u0: number; v0: number; u1: number; v1: number }): void {
  const rad = (((Number(rotDeg) || 0) % 360) * Math.PI) / 180
  const rx = Math.cos(rad)
  const ry = Math.sin(rad)
  // 글 위쪽 = 오른쪽을 반시계로 90°(도면 y 아래) = (ry, −rx).
  const ux = ry
  const uy = -rx
  const p = (sx: number, sy: number): Vec2 => ({ x: center.x + rx * sx * (w / 2) + ux * sy * (h / 2), y: center.y + ry * sx * (w / 2) + uy * sy * (h / 2) })
  // 앞면 차례(왼쪽 위 → 왼쪽 아래 → 오른쪽 아래 → 오른쪽 위)와 UV 를 짝짓는다.
  const tl = p(-1, 1)
  const bl = p(-1, -1)
  const br = p(1, -1)
  const tr = p(1, 1)
  batch.poly(
    [
      [tl.x, 0.008, tl.y],
      [bl.x, 0.008, bl.y],
      [br.x, 0.008, br.y],
      [tr.x, 0.008, tr.y],
    ],
    [0, 1, 0],
    [
      [uv.u0, uv.v1],
      [uv.u0, uv.v0],
      [uv.u1, uv.v0],
      [uv.u1, uv.v1],
    ],
  )
}

/** 설비 이름판 — 윗면 하나 + 옆면 넷(면이 1 m 이상일 때, 위쪽 띠). */
function unitPlates(batch: Batch, u: UnitBox, uv: { u0: number; v0: number; u1: number; v1: number }): void {
  const r = u.rect
  const h = unitTopM(u)
  const top = plateLayout(r)
  const cx = r.x + r.w / 2
  const cz = r.y + r.h / 2
  const y = h + 0.008
  const hw = top.w / 2
  const hh = top.h / 2
  if (top.turned) {
    // 시계 방향으로 돌린 글 — 오른쪽 = +z(남), 위 = +x(동).
    batch.poly(
      [
        [cx + hh, y, cz - hw],
        [cx - hh, y, cz - hw],
        [cx - hh, y, cz + hw],
        [cx + hh, y, cz + hw],
      ],
      [0, 1, 0],
      [
        [uv.u0, uv.v1],
        [uv.u0, uv.v0],
        [uv.u1, uv.v0],
        [uv.u1, uv.v1],
      ],
    )
  } else {
    batch.poly(
      [
        [cx - hw, y, cz - hh],
        [cx - hw, y, cz + hh],
        [cx + hw, y, cz + hh],
        [cx + hw, y, cz - hh],
      ],
      [0, 1, 0],
      [
        [uv.u0, uv.v1],
        [uv.u0, uv.v0],
        [uv.u1, uv.v0],
        [uv.u1, uv.v1],
      ],
    )
  }
  for (const face of unitFaces(r)) {
    const plate = sidePlate(face.len, h)
    if (plate) batch.upright({ x: face.c.x + face.n.x * 0.012, y: plate.y, z: face.c.y + face.n.y * 0.012 }, face.n, plate.w, plate.h, uv)
  }
}

/** 설비 표지 — 둘러보기는 윗면 위에 뜬 표지, 걷기는 옆면 판. 글자판은 하나이고 묶음은 보는 법마다 하나다. 표지가 하나도 없으면 아무것도 만들지 않는다. */
function placeSigns(units: readonly UnitBox[], kit: MaterialKit, anisotropy: number, orbitOnly: THREE.Object3D, upper: THREE.Object3D, disposables: { dispose(): void }[]): void {
  if (!units.some((unit) => unit.sign || unit.marks.length > 0)) return
  const plan = planSigns(units, signMeasure())
  if (!plan) return
  const map = signTexture(plan, kit.palette, anisotropy)
  const geo = signGeometry(units, plan)
  const floating = signMaterial(map, kit.viewHalf)
  const mesh = new THREE.Mesh(geo, floating)
  mesh.renderOrder = SIGN_ORDER
  mesh.frustumCulled = false
  orbitOnly.add(mesh)
  disposables.push(map, geo, floating)
  const panels = new Batch(false)
  units.forEach((unit, i) => {
    const cell = plan.cells[plan.of[i] ?? -1]
    if (!cell) return
    const { ratio, uv } = signShape(plan, cell)
    for (const face of unitFaces(unit.rect)) {
      const panel = signPanel(face.len, unitTopM(unit), ratio)
      if (panel) panels.upright({ x: face.c.x + face.n.x * 0.012, y: panel.y, z: face.c.y + face.n.y * 0.012 }, face.n, panel.w, panel.h, uv)
    }
  })
  const panelGeo = panels.build()
  if (!panelGeo) return
  const flat = new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.3, toneMapped: false })
  upper.add(new THREE.Mesh(panelGeo, flat))
  disposables.push(panelGeo, flat)
}

function placeAtlas(
  atlas: LabelAtlas,
  parent: THREE.Object3D,
  disposables: { dispose(): void }[],
  place: (batch: Batch, index: number, uv: { u0: number; v0: number; u1: number; v1: number }) => void,
  o: { alphaTest?: number; decal?: boolean },
  order: number,
): void {
  const batches = atlas.pages.map(() => new Batch(false))
  atlas.cells.forEach((cell, i) => {
    const batch = batches[cell.page]
    if (batch) place(batch, i, cell)
  })
  atlas.pages.forEach((tex, page) => {
    disposables.push(tex)
    const geo = batches[page]?.build()
    if (!geo) return
    disposables.push(geo)
    const mat = new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      alphaTest: o.alphaTest ?? 0,
      depthWrite: !o.decal,
      polygonOffset: o.decal === true,
      polygonOffsetFactor: o.decal ? -1 - DECAL_LAYER.text : 0,
      polygonOffsetUnits: o.decal ? -2 - DECAL_LAYER.text * 2 : 0,
      // 눕힌 글 · 설비 이름판 모두 바깥에서 본 앞면만 그린다 — 반투명 상자 너머로 먼 쪽 이름판의 뒷면(거울 글)이 비치지 않게.
      side: THREE.FrontSide,
    })
    disposables.push(mat)
    const mesh = new THREE.Mesh(geo, mat)
    mesh.renderOrder = order
    mesh.matrixAutoUpdate = false
    parent.add(mesh)
  })
}

function ringGeometry(rect: Rect): THREE.BufferGeometry | null {
  const g = RING_GAP_M
  const w = RING_WIDTH_M
  const x0 = rect.x - g - w
  const x1 = rect.x + rect.w + g + w
  const z0 = rect.y - g - w
  const z1 = rect.y + rect.h + g + w
  const batch = new Batch(false)
  const y = 0.012
  batch.floor(rectCorners(x0, z0, x1, z0 + w), y)
  batch.floor(rectCorners(x0, z1 - w, x1, z1), y)
  batch.floor(rectCorners(x0, z0 + w, x0 + w, z1 - w), y)
  batch.floor(rectCorners(x1 - w, z0 + w, x1, z1 - w), y)
  return batch.build()
}

/** 데이터 창을 붙이는 점의 높이 — 설비 상자 윗면 조금 위. */
function panelSpotM(unit: Pick<UnitBox, 'height'>): number {
  return unitTopM(unit) + 0.3
}

// ── 개선 카드 핀 ─────────────────────────────────────────────────────────────

/** 핀 머리 그림판 한 칸(px) · 한 줄 칸 수 — 같은 칠의 핀은 한 칸을 나눈다. */
const PIN_CELL_PX = 64
const PIN_ROW_CELLS = 8
/** 핀 머리 그리는 차례 — 뜬 표지(SIGN_ORDER) 위. */
export const PIN_ORDER = 14
/** 핀 세로 줄 그리는 차례 — 통로 안내 스프라이트(12) 뒤 · 뜬 표지(SIGN_ORDER) 앞, 늘 머리(PIN_ORDER) 앞이다. 줄은 깊이를 쓰지 않아
 *  걷기(머리 깊이 시험 켬)에서도 머리가 제 줄 위에 그려진다 — 줄이 깊이를 쓰면 올려다볼 때 머리 가운데 아래로 줄이 비친다. */
export const PIN_LINE_ORDER = 12.5

/** 핀 머리 한 칸 — 칠(pinPaint)뿐이다. 화면 핀은 분류를 색만으로 나타내 글자를 그리지 않는다. */
export type PinCell = { ring: string; fill: string }

/** 핀 머리 칸 짜임(순수) — 같은 칠은 한 칸이다. of[i] 는 핀 i 의 칸. */
export function planPinCells(pins: readonly Pick<ViewerPin, 'state' | 'color'>[], theme: ViewerTheme): { cells: PinCell[]; of: number[] } {
  const cells: PinCell[] = []
  const seen = new Map<string, number>()
  const of = pins.map((pin) => {
    const cell: PinCell = pinPaint(pin, theme)
    const key = `${cell.ring}|${cell.fill}`
    const found = seen.get(key)
    if (found !== undefined) return found
    cells.push(cell)
    seen.set(key, cells.length - 1)
    return cells.length - 1
  })
  return { cells, of }
}

/** 칸 i 의 UV — 그림판 왼쪽 위부터 한 줄 PIN_ROW_CELLS 칸. */
export function pinCellUv(index: number, count: number): { u0: number; v0: number; u1: number; v1: number } {
  const rows = Math.max(1, Math.ceil(count / PIN_ROW_CELLS))
  const pageH = 2 ** Math.ceil(Math.log2(rows * PIN_CELL_PX))
  const pageW = PIN_ROW_CELLS * PIN_CELL_PX
  const x = (index % PIN_ROW_CELLS) * PIN_CELL_PX
  const y = Math.floor(index / PIN_ROW_CELLS) * PIN_CELL_PX
  return { u0: x / pageW, u1: (x + PIN_CELL_PX) / pageW, v1: 1 - y / pageH, v0: 1 - (y + PIN_CELL_PX) / pageH }
}

function pinTexture(cells: readonly PinCell[], anisotropy: number): THREE.CanvasTexture {
  const rows = Math.max(1, Math.ceil(cells.length / PIN_ROW_CELLS))
  const { canvas, ctx } = canvas2d(PIN_ROW_CELLS * PIN_CELL_PX, 2 ** Math.ceil(Math.log2(rows * PIN_CELL_PX)))
  const half = PIN_CELL_PX / 2
  cells.forEach((cell, i) => {
    const cx = (i % PIN_ROW_CELLS) * PIN_CELL_PX + half
    const cy = Math.floor(i / PIN_ROW_CELLS) * PIN_CELL_PX + half
    ctx.beginPath()
    ctx.arc(cx, cy, half - 6, 0, Math.PI * 2)
    ctx.fillStyle = cell.fill
    ctx.fill()
    ctx.lineWidth = 6
    ctx.strokeStyle = cell.ring
    ctx.stroke()
  })
  return texture(canvas, false, anisotropy)
}

/** 핀 머리 꼭짓점 셰이더 — 네 꼭짓점이 머리 점 하나에 있고 화면에서 PIN_HEAD_PX 로 편다(거리와 상관없이 같은 크기 — 뜬 표지 셰이더 꼴). */
function pinVertex(source: string): string {
  return source
    .replace(
      '#include <common>',
      `#include <common>
attribute vec2 pinCorner;
uniform vec2 viewHalf;`,
    )
    .replace(
      '#include <project_vertex>',
      `vec4 mvPosition = modelViewMatrix * vec4(transformed, 1.0);
gl_Position = projectionMatrix * mvPosition;
gl_Position.xy += pinCorner * ${PIN_HEAD_PX.toFixed(1)} / viewHalf * gl_Position.w;`,
    )
}

/** 핀 겹 — 머리(늘 카메라를 보는 기하 하나) · 세로 줄(LineSegments 하나) · 이 겹이 만든 자원. */
export type PinLayer = { root: THREE.Group; head: THREE.Mesh; line: THREE.LineSegments; disposables: { dispose(): void }[] }

/**
 * 핀 겹을 짓는다(핀이 없으면 null) — 머리는 분류 색 동그라미(진행 중 빈 · 완료 찬 — 글자 없음)이고 깊이 시험은 보는 법(pinDepthTest — 걷기만 켬)을 따른다. 세로 줄은
 * 바닥 위에서 머리까지이고 깊이 시험을 늘 켠다(걷기에서 설비 뒤 줄이 가려짐). 줄은 깊이를 쓰지 않고 머리 앞 차례(PIN_LINE_ORDER)에 그린다 —
 * 머리가 제 줄에 가리지 않는다. viewHalf 는 뜬 표지와 같은 캔버스 반 크기다.
 */
export function buildPins(pins: readonly ViewerPin[], theme: ViewerTheme, mode: ViewMode, viewHalf: { value: THREE.Vector2 }, anisotropy: number): PinLayer | null {
  if (pins.length === 0) return null
  const plan = planPinCells(pins, theme)
  const map = pinTexture(plan.cells, anisotropy)
  const position: number[] = []
  const uv: number[] = []
  const corner: number[] = []
  const index: number[] = []
  const linePosition: number[] = []
  const lineColor: number[] = []
  pins.forEach((pin, i) => {
    const cell = plan.cells[plan.of[i] ?? 0]
    if (!cell) return
    const at = pinCellUv(plan.of[i] ?? 0, plan.cells.length)
    const base = position.length / 3
    for (const [x, y] of [
      [-0.5, -0.5],
      [0.5, -0.5],
      [0.5, 0.5],
      [-0.5, 0.5],
    ] as const) {
      position.push(pin.base.x, pin.top, pin.base.y)
      uv.push(x < 0 ? at.u0 : at.u1, y < 0 ? at.v0 : at.v1)
      corner.push(x, y)
    }
    index.push(base, base + 1, base + 2, base, base + 2, base + 3)
    linePosition.push(pin.base.x, PIN_FOOT_M, pin.base.y, pin.base.x, pin.top, pin.base.y)
    const tone = linear(cell.ring)
    lineColor.push(tone.r, tone.g, tone.b, tone.r, tone.g, tone.b)
  })
  const headGeo = new THREE.BufferGeometry()
  headGeo.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  headGeo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  headGeo.setAttribute('pinCorner', new THREE.Float32BufferAttribute(corner, 2))
  headGeo.setIndex(index)
  const headMat = new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.05, depthWrite: false, depthTest: pinDepthTest(mode), toneMapped: false, fog: false })
  headMat.onBeforeCompile = (shader) => {
    shader.uniforms['viewHalf'] = viewHalf
    shader.vertexShader = pinVertex(shader.vertexShader)
  }
  const head = new THREE.Mesh(headGeo, headMat)
  head.renderOrder = PIN_ORDER
  head.frustumCulled = false
  const lineGeo = new THREE.BufferGeometry()
  lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(linePosition, 3))
  lineGeo.setAttribute('color', new THREE.Float32BufferAttribute(lineColor, 3))
  const lineMat = new THREE.LineBasicMaterial({ vertexColors: true, toneMapped: false, depthTest: true, depthWrite: false, transparent: true })
  const line = new THREE.LineSegments(lineGeo, lineMat)
  line.renderOrder = PIN_LINE_ORDER
  const root = new THREE.Group()
  root.name = 'improve-pins'
  root.add(line, head)
  return { root, head, line, disposables: [map, headGeo, headMat, lineGeo, lineMat] }
}

/** 핀 머리의 화면 자리(투영만 — 가림은 부르는 쪽). depth 는 카메라에서 머리까지 거리(m). */
export function projectPins(pins: readonly ViewerPin[], camera: THREE.PerspectiveCamera, width: number, height: number): ScreenPin[] {
  return pins.map((pin) => {
    const v = new THREE.Vector3(pin.base.x, pin.top, pin.base.y)
    const depth = v.distanceTo(camera.position)
    const view = v.clone().applyMatrix4(camera.matrixWorldInverse)
    const behind = view.z > -camera.near
    v.project(camera)
    const at = ndcToScreen(v.x, v.y, v.z, behind, width, height)
    return { no: pin.no, sx: at.x, sy: at.y, depth, hidden: !at.visible }
  })
}

/** 얹은 핀과 그 겹 — 장면 뿌리를 다시 지으면 attach 로 새 뿌리에 다시 얹고(테마 색 · 깊이 시험을 지금 것으로), 뿌리를 걷으면(null) 겹을 푼다.
 *  createViewer 가 쥐고, WebGL 없이 시험한다. */
export class PinShelf {
  pins: readonly ViewerPin[] = []
  layer: PinLayer | null = null
  private root: THREE.Object3D | null = null
  private readonly viewHalf: { value: THREE.Vector2 }
  private readonly anisotropy: number

  constructor(viewHalf: { value: THREE.Vector2 }, anisotropy: number) {
    this.viewHalf = viewHalf
    this.anisotropy = anisotropy
  }

  /** 핀을 바꿔 얹는다(빈 배열 = 걷음). */
  set(pins: readonly ViewerPin[], theme: ViewerTheme, mode: ViewMode): void {
    this.pins = [...pins]
    this.place(theme, mode)
  }

  /** 새 뿌리에 다시 얹는다 — null 이면 겹만 푼다(핀은 쥔 채). */
  attach(root: THREE.Object3D | null, theme: ViewerTheme, mode: ViewMode): void {
    this.root = root
    this.place(theme, mode)
  }

  /** 보는 법이 바뀜 — 머리 깊이 시험만 고친다(걷기만 켬). */
  setMode(mode: ViewMode): void {
    if (this.layer) (this.layer.head.material as THREE.MeshBasicMaterial).depthTest = pinDepthTest(mode)
  }

  private drop(): void {
    if (!this.layer) return
    this.layer.root.removeFromParent()
    for (const item of this.layer.disposables) item.dispose()
    this.layer = null
  }

  private place(theme: ViewerTheme, mode: ViewMode): void {
    this.drop()
    if (!this.root) return
    this.layer = buildPins(this.pins, theme, mode, this.viewHalf, this.anisotropy)
    if (this.layer) this.root.add(this.layer.root)
  }
}

// ── 그리는 쪽 ───────────────────────────────────────────────────────────────

function openContext(canvas: HTMLCanvasElement): WebGL2RenderingContext {
  let gl: WebGL2RenderingContext | null = null
  try {
    gl = canvas.getContext('webgl2', { antialias: true, alpha: false, depth: true, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: false })
  } catch {
    gl = null
  }
  if (!gl || gl.isContextLost()) throw new Space3DUnavailable('webgl2')
  return gl
}

/** 그리는 쪽을 연다 — WebGL2 를 못 열면 Space3DUnavailable 을 던진다. 캔버스 하나에 한 번만 연다(풀면 문맥을 잃게 해 다시 쓸 수 없다). */
export function createViewer(canvas: HTMLCanvasElement, options: ViewerOptions): Viewer {
  const gl = openContext(canvas)
  let renderer: THREE.WebGLRenderer
  try {
    renderer = new THREE.WebGLRenderer({ canvas, context: gl, antialias: true, powerPreference: 'high-performance' })
  } catch (error) {
    throw new Space3DUnavailable(error instanceof Error ? error.message : 'webgl2')
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1
  renderer.shadowMap.enabled = false

  const maxDpr = options.maxDpr ?? 1.5
  const deviceDpr = typeof window !== 'undefined' && window.devicePixelRatio > 0 ? window.devicePixelRatio : 1
  let dpr = Math.max(1, Math.min(deviceDpr, maxDpr))
  const anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy())
  const maxTexture = renderer.capabilities.maxTextureSize

  let theme: ViewerTheme = options.theme
  const kit = createMaterialKit(theme, anisotropy)
  const world = new THREE.Scene()
  const hemi = new THREE.HemisphereLight(kit.palette.hemiSky, kit.palette.hemiGround, 2.5)
  const sun = new THREE.DirectionalLight(kit.palette.sun, 1.1)
  // 해 반대쪽 낮은 채움 빛 — 해를 등진 설비 옆면이 채움 색에서 너무 멀어지지 않게.
  const fillLight = new THREE.DirectionalLight(kit.palette.sun, 0.75)
  world.add(hemi, sun, sun.target, fillLight, fillLight.target)
  const background = new THREE.Color(kit.palette.background)
  world.background = background
  const fog = new THREE.Fog(kit.palette.background, FOG_NEAR_M, FOG_FAR_M)
  world.fog = fog

  const camera = new THREE.PerspectiveCamera(WALK_FOV_DEG, 1, 0.05, 300)
  const raycaster = new THREE.Raycaster()
  const governor = new DprGovernor()
  const idleWatch =
    typeof requestAnimationFrame === 'function'
      ? new IdleFrameWatch(
          (run) => requestAnimationFrame(run),
          (id) => cancelAnimationFrame(id),
        )
      : null

  let built: Built | null = null
  // 얹은 개선 카드 핀 — 장면을 다시 지으면(층 · 테마) 새 뿌리에 다시 얹는다.
  const pinShelf = new PinShelf(kit.viewHalf, anisotropy)
  let mode: ViewMode = 'walk'
  let pose: Pose = { x: 0, y: 0, yaw: 0, pitch: 0 }
  let highlight: string | null = null
  let cssW = Math.max(1, canvas.clientWidth || canvas.width || 1)
  let cssH = Math.max(1, canvas.clientHeight || canvas.height || 1)
  const orbit = new OrbitView({ w: 10, h: 10 }, cssW / cssH)
  let lastFrame = 0
  let frameMs = 0
  let disposed = false
  const info: ViewerInfo = { drawCalls: 0, triangles: 0, frameMs: 0 }

  renderer.setPixelRatio(dpr)
  renderer.setSize(cssW, cssH, false)

  const floorSize = () => built?.scene.size ?? { w: 10, h: 10 }
  const target = (): V3 => {
    const at = orbit.targetOf(floorSize())
    return { x: at.x, y: ORBIT_TARGET_M, z: at.y }
  }
  const longSide = () => {
    const s = floorSize()
    return Math.max(s.w, s.h, 4)
  }

  function updateCamera(): void {
    if (mode === 'walk') {
      camera.fov = walkFov(cssW / cssH)
      camera.near = 0.05
      camera.far = Math.max(150, longSide() * 2.5)
      fog.near = FOG_NEAR_M
      fog.far = FOG_FAR_M
      placeWalkCamera(camera, pose)
    } else {
      camera.fov = ORBIT_FOV_DEG
      const dist = orbit.state.dist
      camera.near = Math.max(0.1, dist * 0.01)
      camera.far = dist * 4 + longSide() * 2
      fog.near = dist * 1.4
      fog.far = dist * 4 + longSide()
      placeOrbitCamera(camera, target(), orbit.state)
      const k = dist * 0.028
      for (const sprite of built?.sprites ?? []) sprite.scale.set(k * 4, k, 1)
    }
    kit.viewHalf.value.set(cssW / 2, cssH / 2)
    camera.aspect = cssW / cssH
    // 내린 만큼 그림 창을 위로 민다(둘 다 투영 행렬을 새로 셈한다 — 누른 설비 고르기 · 화면 자리 셈도 이 행렬을 따른다).
    if (mode === 'orbit' && orbit.low > 0) camera.setViewOffset(cssW, cssH, 0, -orbit.low, cssW, cssH)
    else camera.clearViewOffset()
  }

  function applyMode(): void {
    if (!built) return
    const orbitView = mode === 'orbit'
    const ceiling = built.scene.ceiling > 0 ? built.scene.ceiling : CEILING_M
    built.structure.scale.y = orbitView ? ORBIT_WALL_M / ceiling : 1
    built.upper.visible = !orbitView
    built.orbitOnly.visible = orbitView
    built.root.updateMatrixWorld(true)
  }

  function placeMe(): void {
    if (!built) return
    built.me.position.set(pose.x, 0.03, pose.y)
    built.me.rotation.set(0, -pose.yaw, 0)
    built.me.updateMatrixWorld(true)
  }

  function disposeBuilt(): void {
    if (!built) return
    pinShelf.attach(null, theme, mode)
    built.ring?.geometry.dispose()
    world.remove(built.root)
    for (const d of built.disposables) d.dispose()
    built = null
  }

  function aimSun(size: { w: number; h: number }): void {
    const cx = size.w / 2
    const cz = size.h / 2
    const L = Math.max(size.w, size.h, 10)
    sun.position.set(cx + L * 0.35, L * 0.9 + 20, cz + L * 0.55)
    sun.target.position.set(cx, 0, cz)
    sun.target.updateMatrixWorld(true)
    fillLight.position.set(cx - L * 0.6, L * 0.35, cz - L * 0.45)
    fillLight.target.position.set(cx, 0, cz)
    fillLight.target.updateMatrixWorld(true)
  }

  function build(scene: FloorScene): void {
    disposeBuilt()
    built = buildWorld(scene, kit, maxTexture, anisotropy)
    world.add(built.root)
    aimSun(scene.size)
    applyMode()
    placeMe()
    applyHighlight(highlight)
    pinShelf.attach(built.root, theme, mode)
  }

  /** 설비 하나의 몸통 색을 바꾼다 — 실물이면 불투명 메시, 반입 전이면 반투명 메시의 그 인스턴스. */
  function paintBody(i: number, color: THREE.Color): void {
    const slot = built?.slots[i]
    const mesh = slot?.mesh === 'ghost' ? built?.ghosts : built?.bodies
    if (!slot || !mesh) return
    mesh.setColorAt(slot.at, color)
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }

  function restoreLit(): void {
    if (!built || built.lit === null) return
    const i = built.lit
    const fill = built.fills[i]
    if (fill) paintBody(i, fill)
    if (built.edgeColors && built.edgeBase) {
      const arr = built.edgeColors.array as Float32Array
      arr.set(built.edgeBase.subarray(i * 72, i * 72 + 72), i * 72)
      built.edgeColors.needsUpdate = true
    }
    built.lit = null
  }

  function applyHighlight(unitId: string | null): void {
    highlight = unitId
    if (!built) return
    restoreLit()
    if (built.ring) {
      built.ring.geometry.dispose()
      built.root.remove(built.ring)
      built.ring = null
    }
    const i = unitId === null ? undefined : built.index.get(unitId)
    if (i === undefined) return
    const unit = built.units[i]
    const fill = built.fills[i]
    if (!unit || !fill) return
    const accentHex = kit.palette.accent
    paintBody(i, linear(litHex(unit.fill)))
    if (built.edgeColors) {
      const arr = built.edgeColors.array as Float32Array
      const a = linear(accentHex)
      for (let k = 0; k < 24; k += 1) arr.set([a.r, a.g, a.b], i * 72 + k * 3)
      built.edgeColors.needsUpdate = true
    }
    built.lit = i
    const geo = ringGeometry(unit.rect)
    if (geo) {
      const ring = new THREE.Mesh(geo, kit.ring)
      ring.renderOrder = DECAL_LAYER.ring
      built.root.add(ring)
      built.ring = ring
    }
  }

  const viewer: Viewer = {
    setScene(scene: FloorScene) {
      if (disposed) return
      const prev = built?.scene
      const same = prev !== undefined && prev.floorLabel === scene.floorLabel && prev.size.w === scene.size.w && prev.size.h === scene.size.h
      build(scene)
      orbit.refit(scene.size, cssW / cssH, !same)
      updateCamera()
    },
    setTheme(next: ViewerTheme) {
      if (disposed || next === theme) return
      theme = next
      kit.applyTheme(next)
      hemi.color.set(kit.palette.hemiSky)
      hemi.groundColor.set(kit.palette.hemiGround)
      sun.color.set(kit.palette.sun)
      fillLight.color.set(kit.palette.sun)
      background.set(kit.palette.background)
      fog.color.set(kit.palette.background)
      // 글자판 · 안내판 · 바닥 칠 색은 장면에 구워져 있어 다시 세운다(카메라 · 강조는 그대로).
      if (built) build(built.scene)
      updateCamera()
    },
    setMode(next: ViewMode) {
      if (disposed) return
      mode = next
      orbit.finish(floorSize(), cssW / cssH)
      applyMode()
      pinShelf.setMode(mode)
      updateCamera()
    },
    setPose(next: Pose) {
      if (disposed) return
      pose = { ...next }
      placeMe()
      if (mode === 'walk') updateCamera()
    },
    orbit(dxPx: number, dyPx: number, zoomSteps: number) {
      if (disposed) return
      orbit.move(dxPx, dyPx, zoomSteps, floorSize(), cssW / cssH)
      if (mode === 'orbit') updateCamera()
    },
    orbitPose(): OrbitPose {
      return orbit.pose(floorSize())
    },
    glideOrbit(goal: OrbitGoal, ms: number) {
      if (disposed) return
      orbit.glideTo(goal, floorSize(), cssW / cssH, performance.now(), ms)
      if (mode === 'orbit') updateCamera()
    },
    pan(dxPx: number, dyPx: number) {
      if (disposed) return
      orbit.pan(dxPx, dyPx, floorSize(), cssH)
      if (mode === 'orbit') updateCamera()
    },
    lowerOrbit(unitId: string, topPx: number) {
      const unit = built?.scene.units.find((item) => item.id === unitId)
      if (disposed || !unit) return
      orbit.lower(Math.max(0, topPx - orbitRiseY(orbit.goalState(), panelSpotM(unit) - ORBIT_TARGET_M, cssH)))
      if (mode === 'orbit') updateCamera()
    },
    step(now: number): boolean {
      if (disposed || !orbit.step(now, floorSize(), cssW / cssH)) return false
      if (mode === 'orbit') updateCamera()
      return true
    },
    get gliding(): boolean {
      return orbit.gliding
    },
    setHighlight(unitId: string | null) {
      if (disposed || unitId === highlight) return
      applyHighlight(unitId)
    },
    project(unitId: string): ScreenPoint | null {
      if (!built) return null
      const unit = built.scene.units.find((u) => u.id === unitId)
      if (!unit) return null
      const v = new THREE.Vector3(unit.rect.x + unit.rect.w / 2, panelSpotM(unit), unit.rect.y + unit.rect.h / 2)
      const view = v.clone().applyMatrix4(camera.matrixWorldInverse)
      const behind = view.z > -camera.near
      v.project(camera)
      return ndcToScreen(v.x, v.y, v.z, behind, cssW, cssH)
    },
    pickAt(clientX: number, clientY: number): string | null {
      if (!built || built.pickables.length === 0) return null
      const box = canvas.getBoundingClientRect()
      if (!(box.width > 0 && box.height > 0)) return null
      const ndc = new THREE.Vector2(((clientX - box.left) / box.width) * 2 - 1, -(((clientY - box.top) / box.height) * 2 - 1))
      raycaster.setFromCamera(ndc, camera)
      const hit = raycaster.intersectObjects(built.pickables, false)[0]
      if (!hit || hit.instanceId === undefined) return null
      // 인스턴스 → 설비 차례(벽 · 기둥이 먼저 맞으면 설비가 아니다).
      const order = hit.object === built.bodies ? built.bodyUnits : hit.object === built.ghosts ? built.ghostUnits : null
      const at = order?.[hit.instanceId]
      return at === undefined ? null : (built.units[at]?.id ?? null)
    },
    setPins(next: readonly ViewerPin[]) {
      if (disposed) return
      pinShelf.set(next, theme, mode)
    },
    pinScreens(): ScreenPin[] {
      return pinShelf.layer ? projectPins(pinShelf.pins, camera, cssW, cssH) : []
    },
    resize(widthPx: number, heightPx: number) {
      if (disposed) return
      const beforeH = cssH
      cssW = Math.max(1, Math.round(widthPx))
      cssH = Math.max(1, Math.round(heightPx))
      orbit.low *= cssH / beforeH
      renderer.setPixelRatio(dpr)
      renderer.setSize(cssW, cssH, false)
      orbit.refit(floorSize(), cssW / cssH)
      updateCamera()
    },
    render() {
      if (disposed) return
      const now = performance.now()
      // 쉰 틀이 낀 틈(바뀐 것이 없어 그리지 않은 틀)은 프레임 시간으로 세지 않는다.
      const continuous = !(idleWatch?.rendered() ?? false)
      if (lastFrame > 0) {
        const gap = now - lastFrame
        if (continuous && gap > 0 && gap <= FRAME_GAP_MS) frameMs = frameMs > 0 ? frameMs * 0.9 + gap * 0.1 : gap
        if (governor.note(gap, continuous) && dpr > 1) {
          dpr = 1
          renderer.setPixelRatio(dpr)
          renderer.setSize(cssW, cssH, false)
        }
      }
      lastFrame = now
      renderer.render(world, camera)
      info.drawCalls = renderer.info.render.calls
      info.triangles = renderer.info.render.triangles
      info.frameMs = Math.round(frameMs * 10) / 10
    },
    get info(): ViewerInfo {
      return { ...info }
    },
    dispose() {
      if (disposed) return
      disposed = true
      idleWatch?.stop()
      disposeBuilt()
      kit.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
  updateCamera()
  return viewer
}

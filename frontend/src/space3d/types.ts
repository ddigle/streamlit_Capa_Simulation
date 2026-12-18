// Purpose: 3D 보기 장면 계약 — 층 보기 data 를 바꾼 장면 모형 · 자세 · 통로 · 그리는 쪽(Viewer)의 꼴.
// 짓는 쪽 scene.ts, 쓰는 쪽 motion.ts · renderer.ts · Space3DView.tsx. 좌표는 도면 m(도면 칸 × CELL_M)이고 원점은 도면 왼쪽 위,
// x 는 오른쪽 · y 는 아래쪽이다. 3D 로는 X = x, Z = y, Y 가 위다. 방향 yaw 는 도면에서 앞 방향이 (cos yaw, sin yaw) 인 각도
// (0 = 오른쪽, π/2 = 아래쪽)이고 pitch 는 위로 들수록 양수다.
import type { ImproveState } from '../improve/types.ts'
import type { EditorData } from '../space/bridge.ts'
import type { LiveMark } from '../space/live.ts'
import type { ScenePin, ScreenPin } from './pins.ts'
import type { PaintKey, UnitMark, UnitSign } from './unitPaint.ts'

export type Vec2 = { x: number; y: number }

/** 축에 맞춘 상자(왼쪽 위 + 폭 · 높이). */
export type Rect = { x: number; y: number; w: number; h: number }

/** 서 있는 자리와 바라보는 쪽. */
export type Pose = { x: number; y: number; yaw: number; pitch: number }

/** 데이터 창 한 줄(빈 값은 싣지 않는다). */
export type Fact = { name: string; value: string }

/** 설비 테 — 반입 전('pre' · 그날 실물 없음) · 반출/이설 예정('exit'). 한 상자에 하나다(둘 다면 반입 전). */
export type UnitRing = 'pre' | 'exit'

export type UnitBox = {
  id: string
  label: string
  rect: Rect
  height: number
  /** 지금 칠할 면 · 글자 색 — 테마까지 푼 hex 라 빈 글이 없다(차례는 unitPaint.ts). */
  fill: string
  ink: string
  /** 면 색의 뜻 — 시험 · 탐침 · 범례 이름이 쓴다(그림은 fill · ink 를 쓴다). */
  paint: PaintKey
  /** 흐림 — 필요 단축에서 단축 없는 호기. */
  dim: boolean
  /** 덧표시(정해진 차례, 참인 것만) — 지연 · 보관은 면 색이 이미 말해도 싣는다(기준일을 고정한 동안 글로만 남는다). */
  marks: readonly UnitMark[]
  /** 표지 글 — 판정의 짧은 글, 없으면 단축 배지 윗줄. 없으면 null. */
  sign: UnitSign | null
  /** 설비 상태 · 효율 차이의 판정과 그 원천 표지 낱말(실제 원천이면 빈 글). 판정이 없으면 null. */
  live: (LiveMark & { mark: string }) | null
  stage: string
  detail: string
  storage: boolean
  /** 그날 실물이 없다(반입 전). */
  pre: boolean
  /** 반출/이설 날이 정해졌고 아직 그날 전. */
  exitPlan: boolean
  /** 판정 이름 → 범례에서 같은 채움의 이름(「그룹 A 2대」 → 「그룹 A」) → 지연 · 보관, 없으면 null. */
  legend: string | null
  /** 데이터 창 줄 — 차례 고정(호기 정보 창 칸 · 지연 · 비가동). */
  facts: readonly Fact[]
  /** 데이터 창 맨 앞 줄 — 판정의 줄, 또는 필요 단축 한 줄. */
  lead: readonly Fact[]
}

/** 벽 한 토막(가운데 선 a → b). */
export type WallSeg = { a: Vec2; b: Vec2; thickness: number; height: number }

export type Side = 'n' | 's' | 'e' | 'w'

/** 문 · 반입구 — 가장자리 벽에 난 구멍이면 side 가 그 벽, 안쪽에 선 것이면 null(문틀만 선다). */
export type Opening = { markId: string; kind: 'door' | 'shutter'; rect: Rect; side: Side | null; height: number }

/** 통로 — 연결 층이 정해진 문 · 반입구. normal 은 방 안쪽을 향한 단위 벡터, trigger 는 들어서면 옮기는 띠. */
export type Portal = {
  markId: string
  kind: 'door' | 'shutter'
  label: string
  center: Vec2
  normal: Vec2
  width: number
  trigger: Rect
  /** 연결 층 이름(「C1 2F」) · 주소 낱말(「C1-2F」). */
  target: string
  targetParam: string
  /** 옮길 수 없는 까닭(없는 층 · 비활성 층) — 없으면 null. */
  locked: string | null
}

export type Column = { rect: Rect }

/** 바닥에 칠하는 것 — 영역 · 동선 · 발자국 · 베이 · 도형 · 글자. rot 은 도(0 · 90 · 180 · 270). */
export type Decal = {
  markId: string
  kind: 'zone' | 'arrow' | 'footprints' | 'bay' | 'shape' | 'text'
  rect: Rect
  rot: number
  color: string
  label: string
  hatch: boolean
  keepOut: boolean
}

export type FloorScene = {
  floorLabel: string
  floorParam: string
  epoch: string | null
  size: { w: number; h: number }
  ceiling: number
  walls: readonly WallSeg[]
  openings: readonly Opening[]
  portals: readonly Portal[]
  columns: readonly Column[]
  decals: readonly Decal[]
  units: readonly UnitBox[]
  /** 설비 상태 · 효율 차이를 켠 장면 — 정지 빗금을 그 상자 글자색으로 친다(도면과 같은 규칙). */
  live?: boolean
  /** 부딪히는 것(벽 토막 · 설비 · 기둥)의 바닥 상자 — 몸 반지름은 motion 이 더한다. 구멍은 벽 상자에서 이미 비어 있다. */
  obstacles: readonly Rect[]
  /** 처음 설 자리(설비 · 기둥 밖, 가장 넓은 빈 곳 쪽을 봄). */
  spawn: Pose
}

/** 층 목록 한 줄(창구 meta.floors 와 같은 꼴). */
export type FloorRef = { label: string; param: string; inactive: boolean }

/** 장면을 짓는 재료 — 층 보기 data(편집기 data 그대로)와 층 목록, 설비 색을 풀 테마(없으면 밝음). */
export type FloorInput = { data: EditorData; floors: readonly FloorRef[]; theme?: ViewerTheme }

export type ViewMode = 'walk' | 'orbit'

export type ViewerTheme = 'light' | 'dark'

export type ViewerOptions = { theme: ViewerTheme; maxDpr?: number }

/** 화면 위 자리(캔버스 왼쪽 위 기준 CSS px). visible 거짓이면 카메라 뒤 · 화면 밖. */
export type ScreenPoint = { x: number; y: number; visible: boolean }

export type ViewerInfo = { drawCalls: number; triangles: number; frameMs: number }

/** 둘러보기 카메라 자리 — 보는 곳(도면 m)과 그 둘레 구면(방향각 · 고개 · 거리). */
export type OrbitPose = { x: number; y: number; az: number; el: number; dist: number }

/** 그리는 쪽에 얹는 개선 카드 핀 — 장면 핀에 상태(진행 중 = 빈 머리 · 완료 = 찬 머리) · 분류 색(#RRGGBB 또는 도면 요소 색 열쇠 — 그리는 쪽이 테마 색으로
 *  푼다, 빈 글 = 분류 없음)을 더한 것. 화면 핀은 분류를 색만으로 나타낸다 — 분류 글자는 싣지 않는다(이름은 작은 창 · 읽기 이름이 맡는다). */
export type ViewerPin = ScenePin & { state: ImproveState; color: string }

/** 둘러보기에서 옮겨 갈 곳 — 그 자리를 봄(close 면 설비 둘레가 보일 만큼 다가섬) · 처음 맞춤. */
export type OrbitGoal = { kind: 'look'; x: number; y: number; close?: boolean } | { kind: 'fit' }

/** 그리는 쪽 — renderer.ts 의 createViewer 가 낸다. 프레임 고리는 부르는 쪽(Space3DView)이 쥔다. */
export interface Viewer {
  setScene(scene: FloorScene): void
  setTheme(theme: ViewerTheme): void
  setMode(mode: ViewMode): void
  /** 걷기 카메라 자세(눈높이는 그리는 쪽이 EYE_M 로). */
  setPose(pose: Pose): void
  /** 둘러보기 카메라 — 끌기 px · 바퀴 눈금. 옮겨 가던 것은 그 자리에서 멈춘다. */
  orbit(dxPx: number, dyPx: number, zoomSteps: number): void
  /** 둘러보기 지금 자리(옮겨 가는 중이면 그 사이 자리). */
  orbitPose(): OrbitPose
  /** 둘러보기 보는 곳을 ms 동안 옮겨 간다 — 0 이면 곧바로, 가던 것이 있으면 지금 자리에서 새로. */
  glideOrbit(goal: OrbitGoal, ms: number): void
  /** 둘러보기 보는 곳을 끈 px 만큼 바닥 위에서 민다(잡은 바닥이 마우스를 따라옴). 옮겨 가던 것은 그 자리에서 멈춘다. */
  pan(dxPx: number, dyPx: number): void
  /** 둘러보기로 데려온 설비의 윗면 자리(project)가 옮겨 간 끝에 캔버스 위에서 topPx 보다 높으면, 모자란 만큼 그림을 내린다 — 보는 곳 · 방향각 · 고개 · 거리는 그대로이고,
   * 다른 곳을 보러 가거나 처음 맞춤으로 돌아가면 걷힌다. */
  lowerOrbit(unitId: string, topPx: number): void
  /** 옮겨 가기 한 회차(now 는 performance.now 시계) — 이 회차에 카메라가 움직였는가(닿은 회차 포함). */
  step(now: number): boolean
  /** 옮겨 가는 중인가. */
  readonly gliding: boolean
  setHighlight(unitId: string | null): void
  /** 설비 상자 윗면 가운데의 화면 자리(데이터 창을 붙인다). */
  project(unitId: string): ScreenPoint | null
  /** 둘러보기에서 누른 자리의 설비(없으면 null). */
  pickAt(clientX: number, clientY: number): string | null
  /** 개선 카드 핀을 얹는다(빈 배열 = 걷음). 장면을 다시 지어도(층 · 테마) 그리는 쪽이 다시 얹는다. */
  setPins(pins: readonly ViewerPin[]): void
  /** 얹은 핀 머리의 화면 자리(칸 왼쪽 위 기준 CSS px) — 투영만 한다: hidden 은 카메라 뒤 · 칸 밖이고, 걷기의 가림(벽 · 기둥 · 설비)은 부르는 쪽이 motion.firstBlock 으로 본다. */
  pinScreens(): ScreenPin[]
  resize(widthPx: number, heightPx: number): void
  render(): void
  readonly info: ViewerInfo
  dispose(): void
}

/** WebGL 을 열 수 없을 때 createViewer 가 던진다 — 화면은 도면(2D)으로 돌아가고 알림 한 줄. */
export class Space3DUnavailable extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'Space3DUnavailable'
  }
}

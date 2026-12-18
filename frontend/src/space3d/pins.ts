// Purpose: 3D 개선 카드 핀 순수 셈 — 장면 자리 · 머리 높이 · 가림 · 화면 고르기 · 걷기 조준(three 없음).
// 핀 자리는 답 JSON 칸 그대로(편집기 칸 · 원점 왼쪽 아래)이고, 장면 점은 설비 상자와 같은 식(scene.ts scenePoint)으로 뒤집는다.
// 화면 고르기 · 조준은 그리는 쪽이 투영한 화면 점(CSS px)을 받아 고른다 — 가린 핀(hidden)은 고르지 않는다.
// 반경은 끝을 넣는다(거리 ≤ 반경). 같은 거리면 깊이가 가까운 쪽, 그것도 같으면 번호가 작은 쪽이다(같은 입력 → 같은 답).
// 머리 칠(pinPaint)은 도면 핀(improve_pins.js improveColor · 섬 CSS sle-imp-*)과 같은 뜻 — 진행 중 빈 머리 · 완료 찬 머리, 테 · 글자는 분류 색이다.
import type { ImproveState } from '../improve/types.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { PIN_M } from './dims.ts'
import { scenePoint } from './scene.ts'
import type { Vec2, ViewerTheme } from './types.ts'

/** 둘러보기 · 큰 지도에서 누른 점과 핀 머리 사이 고르는 반경(CSS px). */
export const PIN_PICK_PX = 14
/** 걷기 조준 — 쥐지 않은 핀은 조준 점에서 이 안에 들어와야 잡고, 쥔 핀은 나가는 반경 밖으로 나가야 놓는다(떨림 막기). */
export const PIN_AIM_ENTER_PX = 18
export const PIN_AIM_EXIT_PX = 28

/** 답 JSON 핀 칸 그대로(칸 · 원점 왼쪽 아래). */
export type PinSpot = { no: number; x: number; y: number }
/** 장면 핀 — base 는 바닥 점(m · 원점 왼쪽 위), top 은 머리 높이(PIN_M). */
export type ScenePin = { no: number; base: Vec2; top: number }
/** 그리는 쪽이 투영한 핀 머리 — sx · sy 는 화면 px, depth 는 카메라에서 떨어진 거리(작을수록 가까움), hidden 은 가림 · 화면 밖 · 카메라 뒤. */
export type ScreenPin = { no: number; sx: number; sy: number; depth: number; hidden: boolean }
/** 보는 법 — 걷기 · 둘러보기에 큰 지도(M)를 더한 셋(types.ts ViewMode 는 장면 카메라 둘만이다). */
export type ViewMode = 'walk' | 'orbit' | 'map'

/** 같은 거리로 보는 차이. */
const EPS = 1e-9

/**
 * 답 핀 → 장면 핀. frame 은 도면 크기(칸 — 편집기 캔버스, FloorScene.size(m) 가 아니다). 자리가 유한한 수가 아니거나 도면(0 ~ frame.w ·
 * 0 ~ frame.h, 끝 포함) 밖인 핀은 싣지 않는다 — 3D 는 도면 밖 카드를 그리지 않는다(벽 밖에 뜬 핀이 되지 않게). 차례는 받은 그대로다.
 */
export function scenePins(pins: readonly PinSpot[], frame: { w: number; h: number }): ScenePin[] {
  const out: ScenePin[] = []
  for (const pin of pins) {
    if (!Number.isFinite(pin.x) || !Number.isFinite(pin.y)) continue
    if (pin.x < 0 || pin.y < 0 || pin.x > frame.w || pin.y > frame.h) continue
    out.push({ no: pin.no, base: scenePoint({ x: pin.x, y: pin.y }, frame), top: PIN_M })
  }
  return out
}

/** 가림 — 핀까지 거리보다 먼저 닿은 것(설비 · 기둥)이 있으면 참. hit 가 null 이면 거짓. */
export function occluded(pinDistance: number, hitDistance: number | null): boolean {
  if (hitDistance === null || !Number.isFinite(hitDistance)) return false
  return hitDistance < pinDistance - EPS
}

function usable(pin: ScreenPin): boolean {
  return !pin.hidden && Number.isFinite(pin.sx) && Number.isFinite(pin.sy) && Number.isFinite(pin.depth)
}

function distanceTo(pin: ScreenPin, at: Vec2): number {
  return Math.hypot(pin.sx - at.x, pin.sy - at.y)
}

/** 고르는 차례 — 화면 거리가 가까운 쪽, 같으면 depth 가 가까운 쪽, 그것도 같으면 번호가 작은 쪽이 앞이다. */
function ranksBefore(pin: ScreenPin, distance: number, best: ScreenPin, bestDistance: number): boolean {
  if (Math.abs(distance - bestDistance) > EPS) return distance < bestDistance
  if (Math.abs(pin.depth - best.depth) > EPS) return pin.depth < best.depth
  return pin.no < best.no
}

/** 누른 점에서 radius 안(끝 포함), 가리지 않은 가장 가까운 핀(같으면 depth 가 가까운 쪽, 그다음 번호가 작은 쪽) — 없으면 null. */
export function pickPin(screen: readonly ScreenPin[], at: Vec2, radiusPx: number = PIN_PICK_PX): number | null {
  let best: ScreenPin | null = null
  let bestDistance = Number.POSITIVE_INFINITY
  for (const pin of screen) {
    if (!usable(pin)) continue
    const distance = distanceTo(pin, at)
    if (distance > radiusPx + EPS) continue
    if (best === null || ranksBefore(pin, distance, best, bestDistance)) {
      best = pin
      bestDistance = distance
    }
  }
  return best ? best.no : null
}

/**
 * 걷기 조준 — 쥔 핀은 exit 반경 안(끝 포함)이고 가리지 않았으면 그대로, 아니면(나감 · 가려짐 · 화면 목록에 없음) enter 반경 안 가장
 * 가까운 핀(pickPin 과 같은 차례) — 없으면 null.
 */
export function aimPin(
  held: number | null,
  screen: readonly ScreenPin[],
  center: Vec2,
  enterPx: number = PIN_AIM_ENTER_PX,
  exitPx: number = PIN_AIM_EXIT_PX,
): number | null {
  if (held !== null) {
    const pin = screen.find((item) => item.no === held)
    if (pin && usable(pin) && distanceTo(pin, center) <= exitPx + EPS) return held
  }
  return pickPin(screen, center, enterPx)
}

/** 핀 머리 깊이 시험 — 걷기만 참(설비 뒤 핀이 가려짐), 둘러보기 · 큰 지도는 거짓(늘 보임). */
export function pinDepthTest(mode: ViewMode): boolean {
  return mode === 'walk'
}

const PIN_HEX = /^#[0-9A-Fa-f]{6}$/

/** 분류 색 → #RRGGBB — #RRGGBB 는 그대로, 색 열쇠(blue · rose …)는 그 테마의 Space 표지 글 색(카드 창 catColors.css · 도면 핀과 같은 표), 그 밖은 빈 글(분류 없음). */
export function pinHex(color: string, theme: ViewerTheme): string {
  if (PIN_HEX.test(color)) return color.toUpperCase()
  const named: Readonly<Record<string, string>> = TOKENS.palettes[theme].SPACE_MARK_TEXT_COLORS
  return Object.hasOwn(named, color) ? (named[color] ?? '') : ''
}

/** 핀 머리 칠 — 테 · 바탕 · 글자 색(#RRGGBB). 진행 중은 빈 머리(바탕 = 겉면 색 · 글자 = 분류 색), 완료는 찬 머리(바탕 = 분류 색 · 글자 = 겉면 색).
 *  분류가 없으면 분류 색 대신 흐린 글자색이다(도면 핀 --sle-muted 와 같은 뜻). */
export function pinPaint(pin: { state: ImproveState; color: string }, theme: ViewerTheme): { ring: string; fill: string; ink: string } {
  const palette = TOKENS.palettes[theme]
  const tone = pinHex(pin.color, theme) || palette.TEXT_MUTED
  return pin.state === 'done' ? { ring: tone, fill: tone, ink: palette.SURFACE } : { ring: tone, fill: palette.SURFACE, ink: tone }
}

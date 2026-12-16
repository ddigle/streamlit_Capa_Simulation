// Purpose: 설비 상자의 옆면 넷과 거기 붙는 판(이름판 · 표지 판)이 설 자리 — 그리는 쪽(renderer.ts · signs.ts)과 설 자리를 고르는 쪽(aisleStand.ts)이 같은 자리를 쓴다. three 를 들이지 않는다.
import { PLINTH_M, SIGN_PANEL_M } from './dims.ts'
import type { Rect, UnitBox, Vec2 } from './types.ts'

/** 설비 상자 윗면의 높이 — 받침보다 낮은 상자는 없다. */
export function unitTopM(unit: Pick<UnitBox, 'height'>): number {
  return Math.max(PLINTH_M + 0.2, unit.height)
}

/** 설비 옆면 넷 — 면 가운데 · 바깥 법선 · 길이. */
export function unitFaces(r: Rect): { c: Vec2; n: Vec2; len: number }[] {
  const cx = r.x + r.w / 2
  const cz = r.y + r.h / 2
  return [
    { c: { x: cx, y: r.y + r.h }, n: { x: 0, y: 1 }, len: r.w },
    { c: { x: cx, y: r.y }, n: { x: 0, y: -1 }, len: r.w },
    { c: { x: r.x + r.w, y: cz }, n: { x: 1, y: 0 }, len: r.h },
    { c: { x: r.x, y: cz }, n: { x: -1, y: 0 }, len: r.h },
  ]
}

/** 옆면에 붙는 판 하나 — 폭 · 높이 · 판 가운데 높이(m). */
export type SidePlate = { w: number; h: number; y: number }

/** 옆면 이름판(위쪽 띠, 4:1) — 면이 1 m 미만이거나 받침에 닿을 만큼 낮은 상자면 없다. */
export function sidePlate(len: number, height: number): SidePlate | null {
  if (len < 1) return null
  const w = Math.min(len * 0.6, 1.8)
  const h = w / 4
  const y = height - 0.2 - h / 2
  return y - h / 2 < PLINTH_M + 0.05 ? null : { w, h, y }
}

/** 옆면 표지 판 — 이름판 바로 아래(이름판이 없으면 그 자리)에, 면 폭과 받침 위 남은 높이에 맞춰 줄인다. 좁은 면 · 자리가 없으면 없다. */
export function signPanel(len: number, height: number, ratio: number): SidePlate | null {
  if (len < 0.6) return null
  const name = sidePlate(len, height)
  const top = name ? name.y - name.h / 2 - 0.06 : height - 0.2
  const h = Math.min(SIGN_PANEL_M, (len * 0.94) / ratio, top - PLINTH_M - 0.05)
  return h < 0.12 ? null : { w: h * ratio, h, y: top - h / 2 }
}

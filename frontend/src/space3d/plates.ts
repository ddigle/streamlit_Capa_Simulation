// Purpose: 설비 상자의 옆면 넷과 거기 붙는 판(이름판 · 표지 판)의 크기와 설 자리 — 그리는 쪽(renderer.ts · signs.ts)과 설 자리 · 비친 자리를 셈하는 쪽(aisleStand.ts · walkView.ts)이 같은 자리를 쓴다. three 를 들이지 않는다.
import { PLINTH_M, SIGN_PANEL_M } from './dims.ts'
import type { Rect, UnitBox, Vec2 } from './types.ts'
import type { UnitMark } from './unitPaint.ts'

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

/** 표지로 다는 덧표시(왼쪽부터) — 정지 중은 빗금이, 지연 · 보관은 면 색이 말한다. */
export const SIGN_MARKS = ['offline', 'flag'] as const satisfies readonly UnitMark[]
export type SignMark = (typeof SIGN_MARKS)[number]

/** 표지 한 칸의 기준 px — 칸 높이 · 표식 칸 폭 · 글 크기 · 글 좌우 여백 · 칸 가장자리. */
export const SIGN_CELL = { h: 64, mark: 60, text: 40, pad: 28, edge: 2 } as const

/** 표지 한 칸의 폭(기준 px) — 덧표시 수와 굵은 글의 폭(글이 없으면 0). */
export function signCellW(marks: number, textW: number): number {
  return marks * SIGN_CELL.mark + (textW > 0 ? Math.ceil(textW) + SIGN_CELL.pad : 0) + SIGN_CELL.edge * 2
}

/** 표지 판의 가로세로 비 어림 — 글 폭을 재지 않고 글자로 넉넉히 센다(숫자 · 영문 0.65 em, 한글과 부호 「−」 는 1). 표지가 없으면 0. */
export function signRatio(unit: Pick<UnitBox, 'marks' | 'sign'>): number {
  const marks = SIGN_MARKS.filter((mark) => unit.marks.includes(mark)).length
  const em = [...(unit.sign?.text ?? '')].reduce((sum, char) => sum + (char >= '\u1100' ? 1 : 0.65), 0)
  return marks === 0 && em === 0 ? 0 : signCellW(marks, em * SIGN_CELL.text) / SIGN_CELL.h
}

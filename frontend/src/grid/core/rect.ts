// Purpose: 편집 표 바닥 — 고른 범위(보기 좌표 — c 는 열쇠 칸을 포함한 전체 칸 번호).
// 지금 범용 그리드 eg_select.js `<eg-rect>` 와 쌍둥이(공용 사례 파일로 맞댄다).
import type { Cell } from './nav.ts'

export interface Rect {
  r0: number
  r1: number
  c0: number
  c1: number
}

export function rectNorm(a: Cell, b: Cell): Rect {
  return { r0: Math.min(a.r, b.r), r1: Math.max(a.r, b.r), c0: Math.min(a.c, b.c), c1: Math.max(a.c, b.c) }
}

export function rectSize(rect: Rect): { h: number; w: number; cells: number } {
  const h = rect.r1 - rect.r0 + 1
  const w = rect.c1 - rect.c0 + 1
  return { h, w, cells: h * w }
}

export function rectHas(rect: Rect, r: number, c: number): boolean {
  return r >= rect.r0 && r <= rect.r1 && c >= rect.c0 && c <= rect.c1
}

/** 칸이 범위 둘레의 어느 변에 닿는가 — 1 위 · 2 아래 · 4 왼쪽 · 8 오른쪽(범위 밖이면 0). */
export function rectEdges(rect: Rect, r: number, c: number): number {
  if (!rectHas(rect, r, c)) return 0
  return (r === rect.r0 ? 1 : 0) | (r === rect.r1 ? 2 : 0) | (c === rect.c0 ? 4 : 0) | (c === rect.c1 ? 8 : 0)
}

/** 큰 고름 — 'all' 표 전체, 'row' 고른 줄들의 모든 칸, 'col' 고른 칸들의 모든 줄. 고정 모서리와 맞은편 모서리만(지금 칸은 그대로). */
export function rectSpan(kind: string, fixed: Cell, focus: Cell, rows: number, cols: number): { origin: Cell; focus: Cell } | null {
  if (rows <= 0 || cols <= 0) return null
  if (kind === 'all') return { origin: { r: 0, c: 0 }, focus: { r: rows - 1, c: cols - 1 } }
  if (kind === 'row') return { origin: { r: fixed.r, c: 0 }, focus: { r: focus.r, c: cols - 1 } }
  if (kind === 'col') return { origin: { r: 0, c: fixed.c }, focus: { r: rows - 1, c: focus.c } }
  return null
}

export interface DragView {
  left: number
  top: number
  width: number
  height: number
  headH: number
  frozenWidth: number
  scrollLeft: number
}

/** 끌기 자동 스크롤 한 프레임 — 손이 표 창 밖이면 멀수록 빨리 min(4 + 거리 × 0.5, 80)px. */
export function dragScrollStep(x: number, y: number, view: DragView, leftOverFrozen: boolean): { dx: number; dy: number } {
  const speed = (distance: number) => Math.min(4 + distance * 0.5, 80)
  let dx = 0
  let dy = 0
  const bodyTop = view.top + view.headH
  const bottom = view.top + view.height
  if (y < bodyTop) dy = -speed(bodyTop - y)
  else if (y > bottom) dy = speed(y - bottom)
  const right = view.left + view.width
  const leftEdge = view.left + (leftOverFrozen && view.scrollLeft > 0 ? view.frozenWidth : 0)
  if (x > right) dx = speed(x - right)
  else if (x < leftEdge) dx = -speed(leftEdge - x)
  return { dx: Math.round(dx), dy: Math.round(dy) }
}

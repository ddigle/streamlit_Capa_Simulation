// Purpose: 편집 표 바닥 — 붙여넣기 판(값 하나 → 고른 범위, 정수 배면 되풀이, 아니면 기준 칸부터).
// 지금 범용 그리드 eg_fill.js `<eg-paste>` 와 쌍둥이(공용 사례 파일로 맞댄다).
import { pasteAtAnchor } from './clip.ts'
import type { Rect } from './rect.ts'

export interface PastePlan {
  tiled: boolean
  r0: number
  r1: number
  c0: number
  c1: number
  values: (string | null)[][]
  cells: number
  valueCells: number
  clipped: number
  skipped: number
  span: Rect
}

/**
 * rect = 고른 범위, matrix = 칸 판, rows · cols = 보기 줄 수 · 전체 칸 수, keyCount = 앞의 잠긴 분류 칸 수. 되풀이면 values 는 덩어리 한
 * 벌(서버 write 가 (i mod h, j mod w) 로 되풀이)이고 c0 은 첫 값 칸이다. valueCells 는 싣는 값 칸 수, cells 는 실제로 쓰는 칸 수.
 */
export function planPaste(rect: Rect, matrix: readonly (readonly string[])[], rows: number, cols: number, keyCount: number): PastePlan {
  const bh = matrix.length
  const bw = matrix.reduce((most, line) => Math.max(most, line.length), 0)
  const h = rect.r1 - rect.r0 + 1
  const w = rect.c1 - rect.c0 + 1
  const tiled = bh > 0 && bw > 0 && (h > bh || w > bw) && h % bh === 0 && w % bw === 0
  if (!tiled) {
    const plan = pasteAtAnchor(rect.r0, rect.c0, matrix, rows, cols, keyCount)
    return { ...plan, tiled: false, valueCells: plan.values.reduce((sum, line) => sum + line.length, 0) }
  }
  const v0 = Math.max(rect.c0, keyCount)
  const span = { r0: rect.r0, r1: rect.r1, c0: rect.c0, c1: rect.c1 }
  const skipped = h * (Math.min(v0, rect.c1 + 1) - rect.c0)
  if (v0 > rect.c1) return { tiled: true, r0: rect.r0, r1: rect.r1, c0: v0, c1: rect.c1, values: [], cells: 0, valueCells: 0, clipped: 0, skipped, span }
  const shift = (v0 - rect.c0) % bw
  const values = matrix.map((line) => {
    const out: (string | null)[] = []
    for (let j = 0; j < bw; j += 1) {
      const value = line[(j + shift) % bw]
      out.push(value === undefined ? null : value)
    }
    return out
  })
  let cells = 0
  for (let i = 0; i < h; i += 1) {
    const line = values[i % bh]!
    for (let c = v0; c <= rect.c1; c += 1) if (line[(c - v0) % bw] !== null) cells += 1
  }
  return { tiled: true, r0: rect.r0, r1: rect.r1, c0: v0, c1: rect.c1, values, cells, valueCells: bh * bw, clipped: 0, skipped, span }
}

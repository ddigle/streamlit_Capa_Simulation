// Purpose: 편집 표 바닥 — 채우기 판(원본 덩어리를 한 방향으로 되풀이 — 수열 외삽 없음).
// 지금 범용 그리드 eg_fill.js `<eg-fill>` 와 쌍둥이(공용 사례 파일로 맞댄다).
// 채우기는 값을 싣지 않는다 — `fill` op 를 보내고 서버가 지금 원본 칸 값(초안 ∪ 양식)에서 되풀이한다.
import type { Cell } from './nav.ts'
import type { Rect } from './rect.ts'

export type FillDir = 'down' | 'up' | 'right' | 'left'

export interface FillPlan {
  dir: FillDir
  rows: number[]
  cols: number[]
  srcRows: number[]
  srcCols: number[]
  cells: number
  skipped: number
  span: Rect
}

export type FillResult = FillPlan | { error: 'locked' | 'noSource' }

export function fillSpan(a: number, b: number, descending: boolean): number[] {
  const out: number[] = []
  if (descending) for (let k = b; k >= a; k -= 1) out.push(k)
  else for (let k = a; k <= b; k += 1) out.push(k)
  return out
}

/** src = 원본 범위(값 칸만 원본), ext = 채울 범위(원본 바깥 한 방향). */
export function fillPlan(src: Rect, dir: FillDir, ext: Rect, keyCount: number): FillResult {
  const v0 = Math.max(src.c0, keyCount)
  if (v0 > src.c1) return { error: 'locked' }
  const back = dir === 'up' || dir === 'left'
  const srcRows = fillSpan(src.r0, src.r1, false)
  const srcCols = fillSpan(v0, src.c1, false)
  const span = { r0: Math.min(src.r0, ext.r0), r1: Math.max(src.r1, ext.r1), c0: Math.min(src.c0, ext.c0), c1: Math.max(src.c1, ext.c1) }
  if (dir === 'down' || dir === 'up') {
    const rows = fillSpan(ext.r0, ext.r1, back)
    return { dir, rows, cols: srcCols, srcRows, srcCols, cells: rows.length * srcCols.length, skipped: rows.length * (v0 - src.c0), span }
  }
  const all = fillSpan(ext.c0, ext.c1, back)
  const cols = all.filter((c) => c >= keyCount)
  if (!cols.length) return { error: 'locked' }
  return { dir, rows: srcRows, cols, srcRows, srcCols, cells: srcRows.length * cols.length, skipped: srcRows.length * (all.length - cols.length), span }
}

/** 손잡이를 끈 칸 → 판. 더 멀리 나간 축 하나로(같으면 세로). 범위 안(되끌기)이면 null. */
export function fillByHandle(rect: Rect, cell: Cell, keyCount: number): FillResult | null {
  const down = cell.r - rect.r1
  const up = rect.r0 - cell.r
  const right = cell.c - rect.c1
  const left = rect.c0 - cell.c
  const vertical = Math.max(down, up, 0)
  const horizontal = Math.max(right, left, 0)
  if (!vertical && !horizontal) return null
  const ext: Rect = { ...rect }
  let dir: FillDir
  if (vertical >= horizontal) {
    dir = down > 0 ? 'down' : 'up'
    if (dir === 'down') Object.assign(ext, { r0: rect.r1 + 1, r1: cell.r })
    else Object.assign(ext, { r0: cell.r, r1: rect.r0 - 1 })
  } else {
    dir = right > 0 ? 'right' : 'left'
    if (dir === 'right') Object.assign(ext, { c0: rect.c1 + 1, c1: cell.c })
    else Object.assign(ext, { c0: cell.c, c1: rect.c0 - 1 })
  }
  return fillPlan(rect, dir, ext, keyCount)
}

/** Ctrl+D(axis 'down') · Ctrl+R('right') → 판. 여러 줄이면 첫 줄이 원본, 한 줄이면 바로 위 줄. 칸도 같되 분류 칸은 건너뛴다. */
export function fillByKey(rect: Rect, axis: 'down' | 'right', keyCount: number): FillResult {
  if (axis === 'down') {
    if (rect.r0 === rect.r1) {
      if (rect.r0 <= 0) return { error: 'noSource' }
      return fillPlan({ ...rect, r0: rect.r0 - 1, r1: rect.r0 - 1 }, 'down', rect, keyCount)
    }
    return fillPlan({ ...rect, r1: rect.r0 }, 'down', { ...rect, r0: rect.r0 + 1 }, keyCount)
  }
  const v0 = Math.max(rect.c0, keyCount)
  if (v0 > rect.c1) return { error: 'locked' }
  const single = v0 === rect.c1
  if (single && v0 - 1 < keyCount) return { error: 'noSource' }
  const src: Rect = { ...rect, ...(single ? { c0: v0 - 1, c1: v0 - 1 } : { c0: v0, c1: v0 }) }
  const plan = fillPlan(src, 'right', { ...rect, c0: single ? v0 : v0 + 1 }, keyCount)
  if (!('error' in plan)) plan.skipped += (rect.r1 - rect.r0 + 1) * (v0 - rect.c0)
  return plan
}

// 읽기 표 순수 함수 — 찾기 · 정렬 · 보이는 줄 고르기. 앱 전체 읽기 표(지금 st.dataframe 80자리)가 함께 쓴다.
// 칸은 {원래 값, 보일 글} 이다(결정 4 — 글은 서버가 짓는다). 정렬은 원래 값으로(화면은 표시명, 정렬 ·
// 찾기 · CSV 는 원본 — UI-DAT-10), 찾기는 보일 글과 원래 값 둘 다에서 찾는다.
import type { Cell } from '../api/types.ts'

export type SortDir = 'asc' | 'desc'
export type Sort = { column: number; dir: SortDir } | null

/** 머리 누름 차례 — 오름 → 내림 → 처음 차례. */
export function nextSort(current: Sort, column: number): Sort {
  if (!current || current.column !== column) return { column, dir: 'asc' }
  return current.dir === 'asc' ? { column, dir: 'desc' } : null
}

function normalized(text: string): string {
  return text.normalize('NFC').toLocaleLowerCase('ko')
}

/** 찾을 글이 그 줄의 어느 칸(보일 글 또는 원래 값)에 들면 참. 빈 글이면 모든 줄. */
export function matches(row: readonly Cell[], query: string): boolean {
  const wanted = normalized(query.trim())
  if (!wanted) return true
  return row.some(
    (cell) =>
      normalized(cell.text).includes(wanted) ||
      (cell.value !== null && normalized(String(cell.value)).includes(wanted)),
  )
}

function compare(left: Cell['value'], right: Cell['value']): number {
  if (left === right) return 0
  if (left === null) return 1 // 빈 칸은 늘 끝
  if (right === null) return -1
  if (typeof left === 'number' && typeof right === 'number') return left - right
  return String(left).localeCompare(String(right), 'ko')
}

/** 찾고 정렬한 줄의 원래 차례 번호(안정 정렬 — 같은 값은 처음 차례). */
export function visibleOrder(rows: readonly (readonly Cell[])[], query: string, sort: Sort): number[] {
  const kept = rows.map((_row, index) => index).filter((index) => matches(rows[index] ?? [], query))
  if (!sort) return kept
  const sign = sort.dir === 'asc' ? 1 : -1
  return kept
    .map((index) => ({ index, value: rows[index]?.[sort.column]?.value ?? null }))
    .sort((a, b) => {
      if (a.value === null || b.value === null) return compare(a.value, b.value) || a.index - b.index
      return sign * compare(a.value, b.value) || a.index - b.index
    })
    .map((item) => item.index)
}

/** 보이는 줄만 그릴 창 — 줄 높이 고정 전제. `overscan` 줄을 위아래로 더 그린다. */
export function rowWindow(
  total: number,
  scrollTop: number,
  viewport: number,
  rowHeight: number,
  overscan = 8,
): { start: number; end: number } {
  if (total <= 0 || rowHeight <= 0) return { start: 0, end: 0 }
  const first = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan)
  const count = Math.ceil(viewport / rowHeight) + overscan * 2
  return { start: Math.min(first, total), end: Math.min(total, first + count) }
}

/** 막대 칸 채움(0 ~ 1) — 끝(max)을 넘으면 1, 빈 값 · 무한대는 0. */
export function barFill(value: Cell['value'], min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || max <= min) return 0
  return Math.min(1, Math.max(0, (value - min) / (max - min)))
}

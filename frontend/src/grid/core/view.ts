// Purpose: 편집 표 바닥 — 보기 차례(거르기 · 정렬).
// 지금 범용 그리드 eg_pure.js `<eg-view>` 와 쌍둥이(공용 사례 파일로 맞댄다). 한국어는 Intl.Collator('ko', numeric).

export interface SortState {
  col: number
  dir: 'asc' | 'desc'
}

const VIEW_COLLATOR = new Intl.Collator('ko', { numeric: true, sensitivity: 'base' })

/**
 * 보기 차례(보기 줄 → 원본 줄). filters = {열쇠 칸 번호: [사전 코드…]} — 모두 맞는 줄만. sort 면 keyOf(원본 줄)로 안정 정렬하고 빈 값
 * (NaN · 빈 글)은 방향과 상관없이 끝에 둔다. numeric 이면 수로, 아니면 한국어 자연 차례로 견준다.
 */
export function viewOrder(
  rows: number,
  keyCodes: readonly ArrayLike<number>[],
  filters: Readonly<Record<string, readonly number[]>> | null | undefined,
  sort: SortState | null | undefined,
  keyOf: ((row: number) => unknown) | null | undefined,
  numeric: boolean,
): Int32Array {
  const picks: [ArrayLike<number>, Set<number>][] = []
  for (const [col, codes] of Object.entries(filters || {})) {
    const index = Number(col)
    const column = keyCodes[index]
    if (column && Array.isArray(codes)) picks.push([column, new Set(codes.map(Number))])
  }
  const order: number[] = []
  for (let r = 0; r < rows; r += 1) if (picks.every(([codes, set]) => set.has(codes[r] as number))) order.push(r)
  if (sort && keyOf) {
    const keys = new Map(order.map((r) => [r, keyOf(r)]))
    const blank = (value: unknown) =>
      numeric
        ? value === null || value === undefined || (typeof value === 'number' && Number.isNaN(value))
        : value === '' || value === null || value === undefined
    const sign = sort.dir === 'desc' ? -1 : 1
    order.sort((a, b) => {
      const x = keys.get(a)
      const y = keys.get(b)
      const bx = blank(x)
      const by = blank(y)
      if (bx || by) return bx === by ? a - b : bx ? 1 : -1
      const diff = numeric ? Number(x) - Number(y) : VIEW_COLLATOR.compare(String(x), String(y))
      return diff ? diff * sign : a - b
    })
  }
  return Int32Array.from(order)
}

/** 원본 줄 → 보기 줄(보기에 없으면 -1). */
export function viewRank(order: ArrayLike<number>, rows: number): Int32Array {
  const rank = new Int32Array(rows).fill(-1)
  for (let k = 0; k < order.length; k += 1) rank[order[k] as number] = k
  return rank
}

export function nextSort(sort: SortState | null | undefined, col: number): SortState | null {
  if (!sort || sort.col !== col) return { col, dir: 'asc' }
  return sort.dir === 'asc' ? { col, dir: 'desc' } : null
}

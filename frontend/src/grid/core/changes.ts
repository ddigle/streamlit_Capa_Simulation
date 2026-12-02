// Purpose: 편집 표 바닥 — 「적용 전 변경」 줄.
// 지금 범용 그리드 eg_pure.js `<eg-changes>` 와 쌍둥이(공용 사례 파일로 맞댄다).
import type { CellValue } from './format.ts'

/** 초안 칸 값의 「못 읽은 글」 표지(파이썬 · 지금 JS 와 같은 글). */
export const DRAFT_BAD = 'bad'

export interface BadCell {
  text: string
  code: string
}

export interface ChangeEntry {
  row: number
  col: number
  before: CellValue
  after: CellValue
  bad: BadCell | null
}

/**
 * 초안 칸(draft ∪ bad)을 보기 차례(줄 → 칸)로, 보기에 없는 줄(필터)은 그 뒤에 원본 차례로. 앞 limit 개와 전체 수. 셀번호 = 줄 × 값 칸 + 칸.
 */
export function changeEntries(
  draft: ReadonlyMap<number, CellValue>,
  bad: ReadonlyMap<number, BadCell>,
  values: ArrayLike<CellValue | number>,
  valueCount: number,
  rank: ArrayLike<number> | null,
  limit: number,
): { entries: ChangeEntry[]; total: number } {
  const cells = Array.from(draft.keys())
  for (const cell of bad.keys()) if (!draft.has(cell)) cells.push(cell)
  const place = (cell: number): [number, number, number] => {
    const row = Math.floor(cell / valueCount)
    const at = rank && row < rank.length ? (rank[row] as number) : -1
    return [at < 0 ? 1 : 0, at < 0 ? row : at, cell % valueCount]
  }
  const keyed = cells.map((cell) => [place(cell), cell] as const)
  keyed.sort((x, y) => x[0][0] - y[0][0] || x[0][1] - y[0][1] || x[0][2] - y[0][2])
  const entries: ChangeEntry[] = []
  for (const [, cell] of keyed.slice(0, Math.max(limit, 0))) {
    const row = Math.floor(cell / valueCount)
    const col = cell % valueCount
    const base = values[cell]
    const value = draft.get(cell)
    const isBad = value === DRAFT_BAD || bad.has(cell)
    entries.push({
      row,
      col,
      before: base === undefined || (typeof base === 'number' && Number.isNaN(base)) ? null : base,
      after: isBad || value === undefined ? null : value,
      bad: isBad ? bad.get(cell) || { text: '', code: 'num' } : null,
    })
  }
  return { entries, total: keyed.length }
}

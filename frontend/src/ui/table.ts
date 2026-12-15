// Purpose: 읽기 표 순수 함수 — 찾기 · 정렬 · 보이는 줄 고르기.
// 앱 전체 읽기 표(지금 st.dataframe 80자리)가 함께 쓴다.
// 칸은 {원래 값, 보일 글} 이다(결정 4 — 글은 서버가 짓는다). 정렬은 원래 값으로(화면은 표시명, 정렬 ·
// 찾기 · CSV 는 원본 — UI-DAT-10), 찾기는 보일 글과 원래 값 둘 다에서 찾는다. 찾기는 줄을 거르지 않는다 —
// 맞는 칸을 밝히고 건수와 위아래 이동을 준다(지금 표 도구 막대 찾기 — glide 와 같다).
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

/** 찾을 글이 그 칸(보일 글 또는 원래 값)에 들면 참. 빈 글이면 거짓(밝힐 것이 없다). */
export function cellMatches(cell: Cell, query: string): boolean {
  const wanted = normalized(query.trim())
  if (!wanted) return false
  return normalized(cell.text).includes(wanted) || (cell.value !== null && normalized(String(cell.value)).includes(wanted))
}

/** 찾을 글이 그 줄의 어느 칸에 들면 참. 빈 글이면 모든 줄. */
export function matches(row: readonly Cell[], query: string): boolean {
  if (!query.trim()) return true
  return row.some((cell) => cellMatches(cell, query))
}

export type SearchHit = { position: number; column: number }

/** 맞는 칸들 — 보이는 차례(위 → 아래, 왼쪽 → 오른쪽). 위아래 이동은 이 차례로 돈다. */
export function searchHits(rows: readonly (readonly Cell[])[], order: readonly number[], query: string): SearchHit[] {
  if (!query.trim()) return []
  const hits: SearchHit[] = []
  order.forEach((rowIndex, position) => {
    ;(rows[rowIndex] ?? []).forEach((cell, column) => {
      if (cellMatches(cell, query)) hits.push({ position, column })
    })
  })
  return hits
}

/** 찾기 건수 글 — 지금 표 도구 막대 찾기와 같은 꼴(「1 result」 · 「3 results」). */
export function resultLabel(count: number): string {
  return `${count} result${count === 1 ? '' : 's'}`
}

/** 위아래 이동 — 끝에서 처음으로 돈다. 맞는 칸이 없으면 -1. */
export function stepHit(current: number, count: number, step: 1 | -1): number {
  if (count <= 0) return -1
  return (((current < 0 ? (step === 1 ? -1 : 0) : current) + step) % count + count) % count
}

function compare(left: Cell['value'], right: Cell['value']): number {
  if (left === right) return 0
  if (left === null) return 1 // 빈 칸은 늘 끝
  if (right === null) return -1
  if (typeof left === 'number' && typeof right === 'number') return left - right
  return String(left).localeCompare(String(right), 'ko')
}

/** 색인 칸 자리 — 정렬 칸 번호가 이것이면 줄 칸이 아니라 색인 값으로 정렬한다(막대 「(index)」 를 켠 표). */
export const INDEX_COLUMN = -1

/** 색인 칸 값 — 덩이가 실은 색인(서버 — 기본 0 ~ n-1 이 아닌 프레임)이 있으면 그것, 없으면 줄 차례(지금 앱 표 대부분의 기본 색인). */
export function indexCells(count: number, given?: readonly Cell[]): Cell[] {
  if (given && given.length === count) return [...given]
  return Array.from({ length: count }, (_, index) => ({ value: index, text: String(index) }))
}

/** 정렬한 줄의 원래 차례 번호(안정 정렬 — 같은 값은 처음 차례). 찾기는 줄을 거르지 않는다. 정렬 칸이 `INDEX_COLUMN` 이면
 *  `indexValues`(색인 칸 값)로 정렬한다. */
export function visibleOrder(rows: readonly (readonly Cell[])[], sort: Sort, indexValues?: readonly Cell[]): number[] {
  const kept = rows.map((_row, index) => index)
  if (!sort) return kept
  const sign = sort.dir === 'asc' ? 1 : -1
  const valueAt = (row: number) => (sort.column === INDEX_COLUMN ? (indexValues?.[row]?.value ?? row) : (rows[row]?.[sort.column]?.value ?? null))
  return kept
    .map((index) => ({ index, value: valueAt(index) }))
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

/** 칸 폭 나눔(glide — 표 폭을 채우는 st.dataframe): 칸마다 기준 폭에 남는 폭을 늘어나는 칸 수로 똑같이 나눠 더한다(지금 Streamlit 이
 *  고정하지 않은 칸마다 grow 1 을 준다 — 폭 비가 아니라 같은 몫). 붙박이 칸(pinned) · 색인 칸은 늘지 않는다(`grow` 거짓 — 두 앱 잰 값:
 *  Qual 「호기별」 표 붙박이 「호기」 80px 는 그대로, 나머지 다섯 칸이 남는 폭을 고루). 표 칸이 기준 폭 합보다 좁거나 아직 재지 못했으면(0)
 *  기준 폭 그대로다. 돌려주는 값은 칸 폭의 % — 표(table-layout: fixed · 폭 100%) 안 col 폭이다. */
export function columnShares(basePx: readonly number[], boxWidth: number, grow?: readonly boolean[]): number[] {
  const total = basePx.reduce((sum, width) => sum + width, 0)
  if (!total) return basePx.map(() => 0)
  const growing = basePx.filter((_, index) => grow?.[index] ?? true).length
  const extra = growing ? Math.max(0, boxWidth - total) / growing : 0
  const filled = total + extra * growing
  return basePx.map((width, index) => ((width + ((grow?.[index] ?? true) ? extra : 0)) / filled) * 100)
}

/** 줄이는 칸 하나(보드 답 NB-FIT-STATIC 다): 기준 폭 합(`lead` — 색인 칸 몫 포함)이 표 칸 안 폭보다 넓으면 `at` 칸 기준 폭만 모자란 만큼
 *  줄인다 — 바닥 `floorPx` 아래로는 줄이지 않고(그래도 넘치면 지금처럼 표 안에서 가로로 민다), 다른 칸 기준 폭은 그대로다. 칸 안 폭을
 *  아직 재지 못했거나(0) 넉넉하면, 또는 그 칸이 없으면(`at` < 0 · 숨긴 칸 0) 기준 폭 그대로다. */
export function fitColumnPx(basePx: readonly number[], boxWidth: number, at: number, floorPx: number, lead = 0): number[] {
  const width = basePx[at] ?? 0
  const total = basePx.reduce((sum, px) => sum + px, 0) + lead
  if (at < 0 || !width || boxWidth <= 0 || total <= boxWidth) return [...basePx]
  const give = Math.min(total - boxWidth, Math.max(0, width - floorPx))
  return basePx.map((px, index) => (index === at ? px - give : px))
}

/** 헛 막대로 보는 넘침 상한(px) — 이 이하 넘침은 막대만 서고 굴릴 것이 없어 표 폭 · 높이 상한을 맞춘다. */
export const SQUEEZE_PX = 4

/** 줄이는 칸을 준 표의 나머지 칸 기준 폭 바닥 — 머리 글이 잘리지 않게 머리 글 폭(`headPx` — 글 + 안 여백)까지 올린다. 올린 몫은 줄이는
 *  칸(`at`)이 바닥 `floorPx` 까지 더 내준다. 거기서 모자라면 내줄 수 있는 만큼만 고르게 올려 없던 가로 굴림을 만들지 않고, 바닥까지 줄여도
 *  이미 가로로 미는 표는 다 올린다. 남는 폭을 나눠 받으면 머리 글이 이미 다 드는 표 · 칸 안 폭을 아직 재지 못한 표(0) · 줄이는 칸이 없거나
 *  숨긴 표는 기준 폭 그대로다. */
export function headFloorPx(basePx: readonly number[], headPx: readonly number[], boxWidth: number, at: number, floorPx: number, lead = 0): number[] {
  const fit = basePx[at] ?? 0
  if (at < 0 || !fit || boxWidth <= 0) return [...basePx]
  const total = basePx.reduce((sum, px) => sum + px, 0) + lead
  const spare = Math.max(0, boxWidth - total) / basePx.filter((px) => px > 0).length
  const lacks = basePx.map((px, index) => (index === at || !px ? 0 : Math.max(0, (headPx[index] ?? 0) - px)))
  if (lacks.every((lack) => lack <= spare)) return [...basePx]
  const want = lacks.reduce((sum, lack) => sum + lack, 0)
  const room = boxWidth - total + Math.max(0, fit - floorPx)
  const share = room < -SQUEEZE_PX ? 1 : Math.min(1, Math.max(0, room) / want)
  return basePx.map((px, index) => px + (lacks[index] ?? 0) * share)
}

/** 자동 폭(glide — 칸 설정 없는 st.dataframe 칸): 머리 · 칸 글 폭 가운데 가장 넓은 것 + 칸 안 여백 0.5rem 둘,
 *  최소 3.125rem · 최대 31.25rem(뿌리 14px — 44 · 438px). */
export const AUTO_PAD_PX = 14
export const AUTO_MIN_PX = 44
export const AUTO_MAX_PX = 438
export function autoColumnPx(textWidths: readonly number[]): number {
  const widest = textWidths.reduce((most, width) => Math.max(most, width), 0)
  return Math.max(AUTO_MIN_PX, Math.min(AUTO_MAX_PX, Math.ceil(widest + AUTO_PAD_PX)))
}

/** glide 자동 폭이 재는 줄(지금 Streamlit 번들 glide-data-grid 칸 폭 재기 — 표본 열 줄): 열 줄 이하면 모두, 넘으면 첫 아홉
 *  줄과 끝 줄이다(긴 표의 뒤쪽 긴 글은 재지 않는다). */
export const GLIDE_SAMPLE_ROWS = 10
export function glideSampleRows<T>(rows: readonly T[]): T[] {
  if (rows.length <= GLIDE_SAMPLE_ROWS) return [...rows]
  return [...rows.slice(0, GLIDE_SAMPLE_ROWS - 1), rows[rows.length - 1] as T]
}

/** glide 칸 폭 재기(measureColumn) 그대로 — 표본 칸 폭(글 + 여백)이 다섯을 넘으면 평균의 두 배 이상인 칸(튀는 값)을 빼고,
 *  머리 글 폭과 견줘 가장 넓은 것(최소 · 최대 사이). */
export function glideAutoPx(headerWidth: number, cellWidths: readonly number[]): number {
  let kept = cellWidths
  if (cellWidths.length > 5) {
    const padded = cellWidths.map((width) => width + AUTO_PAD_PX)
    const mean = padded.reduce((sum, width) => sum + width, 0) / padded.length
    kept = cellWidths.filter((_, index) => (padded[index] as number) < mean * 2)
  }
  return autoColumnPx([headerWidth, ...kept])
}

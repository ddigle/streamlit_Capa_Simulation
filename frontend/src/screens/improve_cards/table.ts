// Purpose: 카드 목록 표 짓기(순수) — 목록 답 줄(ImproveListRow)을 읽기 표 덩이 · 줄 표지(숨긴 카드) · 칸 표지(분류 색)로, 사이드바 층 고르기 판의 층 목록을 본 답들에서 모은다.
import type { Cell, Column, TableBlock } from '../../api/types.ts'
import type { ImproveCategory, ImproveListRow } from '../../improve/types.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { HEAD, NO_CATEGORY, OFF_PLAN_HELP, STATE_TEXT } from './texts.ts'

/** 줄 높이 — 표 줄 높이 단계 「넉넉」(토큰 rowSteps.relaxed 34px — UI-ACC-01) — 대표 미리보기가 이 높이 안에 선다. */
export const ROW_PX = TOKENS.rowSteps.relaxed
/** 미리보기 칸 폭 — 줄 높이 안 4:3 그림 + 칸 안 여백. */
const THUMB_PX = 56

const COLUMNS: readonly Column[] = [
  { name: 'thumb', label: HEAD.thumb, kind: 'picture', align: 'left', px: THUMB_PX },
  { name: 'no', label: HEAD.no, kind: 'number', align: 'right', auto: true },
  { name: 'title', label: HEAD.title, kind: 'text', align: 'left', width: 'medium' },
  { name: 'floor', label: HEAD.floor, kind: 'text', align: 'left', auto: true },
  { name: 'place', label: HEAD.place, kind: 'text', align: 'left', width: 'medium' },
  { name: 'cat', label: HEAD.cat, kind: 'text', align: 'left', auto: true },
  { name: 'state', label: HEAD.state, kind: 'text', align: 'left', auto: true },
  { name: 'before', label: HEAD.before, kind: 'date', align: 'left', auto: true },
  { name: 'after', label: HEAD.after, kind: 'date', align: 'left', auto: true },
  { name: 'author', label: HEAD.author, kind: 'text', align: 'left', auto: true },
  { name: 'off_plan', label: HEAD.offPlan, kind: 'text', align: 'left', auto: true, help: OFF_PLAN_HELP },
]
/** 칸 차례(그림 칸 · 분류 색 칸을 묻는 자리). */
export const THUMB_COLUMN = COLUMNS.findIndex((column) => column.name === 'thumb')
export const CAT_COLUMN = COLUMNS.findIndex((column) => column.name === 'cat')

const text = (value: string | null): Cell => ({ value, text: value ?? '' })

/** 분류 칸 글 — 「글자 이름」(글자가 비면 이름만), 분류 없음, 목록에 없는 id 는 번호. */
export function catText(cat: number | null, categories: readonly ImproveCategory[]): string {
  if (cat === null) return NO_CATEGORY
  const item = categories.find((category) => category.id === cat)
  if (!item) return `#${cat}`
  return item.letter ? `${item.letter} ${item.name}` : item.name
}

/** 목록 답 줄 → 읽기 표 덩이(줄 차례 그대로 — 서버가 번호 차례로 준다). 사진 칸 글은 비고 그림은 화면이 cellPicture 로 준다. */
export function cardsTable(rows: readonly ImproveListRow[], categories: readonly ImproveCategory[]): TableBlock {
  return {
    columns: [...COLUMNS],
    rows: rows.map((row) => [
      { value: null, text: '' },
      { value: row.no, text: String(row.no) },
      text(row.title),
      text(row.floor_label),
      text(row.place),
      text(catText(row.cat, categories)),
      text(row.state === null ? null : STATE_TEXT[row.state]),
      text(row.before),
      text(row.after),
      text(row.author),
      text(row.off_plan === null ? null : HEAD.offPlan),
    ]),
    height: 'content',
  }
}

/** 줄 표지 — 숨긴 카드는 흐린다(화면 CSS). */
export function rowMarks(row: ImproveListRow | undefined): Record<string, string | undefined> {
  return { 'data-hidden': row?.hidden ? 'true' : undefined }
}

/** 칸 표지 — 분류 칸에 분류 색 낱말(서버 색 열쇠 — 화면 CSS 가 점으로 그린다). 분류 없음 · 목록에 없는 분류는 표지 없음. */
export function cellMarks(row: ImproveListRow | undefined, column: number, categories: readonly ImproveCategory[]): Record<string, string | undefined> {
  if (column !== CAT_COLUMN || !row || row.cat === null) return {}
  const item = categories.find((category) => category.id === row.cat)
  return item ? { 'data-cat-color': item.color } : {}
}

export type FloorChoice = { floor: string; label: string }

/** 층 고르기 판의 층 — 목록 답은 층 목록을 따로 싣지 않으므로 이 화면이 본 답들의 층(이름 붙여)을 모은다. 바뀌지 않았으면 같은 Map. */
export function seenFloors(seen: ReadonlyMap<string, string>, rows: readonly ImproveListRow[]): ReadonlyMap<string, string> {
  const fresh = rows.filter((row) => seen.get(row.floor) !== row.floor_label)
  if (!fresh.length) return seen
  const next = new Map(seen)
  for (const row of fresh) next.set(row.floor, row.floor_label)
  return next
}

/** 고르기 판에 세울 층 — 본 층 + 지금 고른 층(본 적 없으면 낱말 그대로), 층 낱말 차례. */
export function floorChoices(seen: ReadonlyMap<string, string>, picked: readonly string[]): FloorChoice[] {
  const all = new Map(seen)
  for (const floor of picked) if (!all.has(floor)) all.set(floor, floor)
  return [...all]
    .map(([floor, label]) => ({ floor, label }))
    .sort((a, b) => a.floor.localeCompare(b.floor, 'en', { numeric: true }))
}

/** 층 칸 값 글 — 모두면 「전체」, 하나면 그 이름, 여럿이면 「n개」. */
export function floorsText(picked: readonly string[], seen: ReadonlyMap<string, string>, all: string, count: (n: number) => string): string {
  if (!picked.length) return all
  if (picked.length === 1) {
    const [only] = picked
    return only === undefined ? all : (seen.get(only) ?? only)
  }
  return count(picked.length)
}

// Purpose: 조회기간 달 판의 순수 구획 — 지금 앱 month_range.js 의 <month-range-core> 를 그대로 옮겼다(시험이 같은 사례로 맞댄다).
// 달 글은 「YYYY-MM」, 범위는 { start, end }, 초안은 끝 달을 기다리는 동안 anchor 를 든다.
export type MonthDraft = { start: string; end: string; anchor: string | null }
export type MonthRange = { start: string; end: string }
export type ApplyState = 'pending' | 'invalid' | 'same' | 'ready'

const MONTH_PATTERN = /^([0-9]{4})-(0[1-9]|1[0-2])$/
export const GRID_COLUMNS = 3

export function monthIndex(text: string | null | undefined): number | null {
  const found = MONTH_PATTERN.exec(String(text ?? ''))
  return found ? Number(found[1]) * 12 + Number(found[2]) - 1 : null
}

export function monthText(index: number): string {
  const year = Math.floor(index / 12)
  const month = index - year * 12 + 1
  return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}`
}

export function shortMonth(text: string): string {
  const index = monthIndex(text)
  if (index === null) return ''
  const year = Math.floor(index / 12)
  return `${String(year % 100).padStart(2, '0')}.${String(index - year * 12 + 1).padStart(2, '0')}`
}

export function yearOf(text: string): number | null {
  const index = monthIndex(text)
  return index === null ? null : Math.floor(index / 12)
}

export function monthSpan(start: string, end: string): number {
  const from = monthIndex(start)
  const to = monthIndex(end)
  return from === null || to === null || from > to ? 0 : to - from + 1
}

export function within(text: string, minMonth: string, maxMonth: string): boolean {
  const index = monthIndex(text)
  const low = monthIndex(minMonth)
  const high = monthIndex(maxMonth)
  return index !== null && low !== null && high !== null && index >= low && index <= high
}

/** 누름 하나 — 끝을 기다리지 않으면 그 달에서 새로 시작하고, 기다리면 먼저 누른 달과 이어 닫는다. */
export function pickMonth(draft: MonthDraft, month: string): MonthDraft {
  if (!draft.anchor) return { start: month, end: month, anchor: month }
  return (monthIndex(draft.anchor) ?? 0) <= (monthIndex(month) ?? 0)
    ? { start: draft.anchor, end: month, anchor: null }
    : { start: month, end: draft.anchor, anchor: null }
}

export function shownRange(draft: MonthDraft, pointed: string | null): MonthRange & { preview: boolean } {
  if (draft.anchor && pointed) {
    const forward = (monthIndex(draft.anchor) ?? 0) <= (monthIndex(pointed) ?? 0)
    return { start: forward ? draft.anchor : pointed, end: forward ? pointed : draft.anchor, preview: true }
  }
  return { start: draft.start, end: draft.end, preview: Boolean(draft.anchor) }
}

/** 빠른 선택 — this(이번 달부터) · last(지난달부터) `length` 개월, all(고를 수 있는 범위 전부). */
export function quickRange(
  kind: 'this' | 'last' | 'all',
  length: number | null,
  thisMonth: string,
  minMonth: string,
  maxMonth: string,
): MonthRange | null {
  const low = monthIndex(minMonth)
  const high = monthIndex(maxMonth)
  if (low === null || high === null || low > high) return null
  if (kind === 'all') return { start: minMonth, end: maxMonth }
  const now = monthIndex(thisMonth)
  const count = Number(length)
  if (now === null || !Number.isInteger(count) || count < 1) return null
  const first = kind === 'last' ? now - 1 : now
  const start = Math.max(first, low)
  const end = Math.min(first + count - 1, high)
  return start > end ? null : { start: monthText(start), end: monthText(end) }
}

export function stepMonth(month: string, key: string, minMonth: string, maxMonth: string): string | null {
  const index = monthIndex(month)
  if (index === null) return null
  const year = Math.floor(index / 12)
  const moves: Record<string, number> = {
    ArrowLeft: index - 1,
    ArrowRight: index + 1,
    ArrowUp: index - GRID_COLUMNS,
    ArrowDown: index + GRID_COLUMNS,
    PageUp: index - 12,
    PageDown: index + 12,
    Home: year * 12,
    End: year * 12 + 11,
  }
  const target = moves[key]
  if (target === undefined) return null
  const low = monthIndex(minMonth) ?? target
  const high = monthIndex(maxMonth) ?? target
  return monthText(Math.min(Math.max(target, low), high))
}

export function applyState(draft: MonthDraft, applied: MonthRange, minMonth: string, maxMonth: string): ApplyState {
  if (draft.anchor) return 'pending'
  if (
    !within(draft.start, minMonth, maxMonth) ||
    !within(draft.end, minMonth, maxMonth) ||
    (monthIndex(draft.start) ?? 0) > (monthIndex(draft.end) ?? 0)
  ) {
    return 'invalid'
  }
  if (draft.start === applied.start && draft.end === applied.end) return 'same'
  return 'ready'
}

export function yearHasMonths(year: number, minMonth: string, maxMonth: string): boolean {
  return year * 12 + 11 >= (monthIndex(minMonth) ?? 0) && year * 12 <= (monthIndex(maxMonth) ?? 0)
}

/** YYYYMM 정수 ↔ 「YYYY-MM」. */
export function fromNumber(value: number): string {
  return `${String(Math.floor(value / 100)).padStart(4, '0')}-${String(value % 100).padStart(2, '0')}`
}

export function toNumber(text: string): number {
  return Number(text.replace('-', ''))
}

/** 고를 수 있는 범위 밖 · 깨진 값을 범위 끝으로 끼운다. 시작 > 끝이면 끝을 시작에 맞춘다(지금
 *  clamp_month_range 와 같은 규칙 — 범위 밖 시작은 최소 달, 범위 밖 끝은 최대 달). */
export function clampRange(range: MonthRange, minMonth: string, maxMonth: string): MonthRange {
  const start = within(range.start, minMonth, maxMonth) ? range.start : minMonth
  let end = within(range.end, minMonth, maxMonth) ? range.end : maxMonth
  if ((monthIndex(start) ?? 0) > (monthIndex(end) ?? 0)) end = start
  return { start, end }
}

/** 고를 수 있는 달 목록이 중간에 비어 있을 때 — 범위 끝이 목록 밖이면 안쪽의 가장 가까운 달로 당긴다(시작은 그 뒤 첫 달, 끝은 그 앞 마지막
 *  달). 안쪽에 고를 달이 없으면 null. 목록을 주지 않으면 그대로(조회기간 판). */
export function snapRange(range: MonthRange, options: readonly string[] | undefined): MonthRange | null {
  if (!options) return range
  const start = options.find((month) => month >= range.start)
  const end = options.findLast((month) => month <= range.end)
  return start === undefined || end === undefined || start > end ? null : { start, end }
}

/** 키 하나로 옮길 달(stepMonth) — 목록에 없는 달은 가던 쪽의 다음 고를 달로 건너뛰고, 그쪽에 없으면 되돌아 가장 가까운 달이다. */
export function stepOpen(month: string, key: string, minMonth: string, maxMonth: string, options: readonly string[] | undefined): string | null {
  const next = stepMonth(month, key, minMonth, maxMonth)
  if (next === null || !options || options.includes(next)) return next
  const before = options.findLast((item) => item < next)
  const after = options.find((item) => item > next)
  return (next < month ? (before ?? after) : (after ?? before)) ?? null
}

/** 범위의 달 수 — 목록이 있으면 고를 수 있는 달만 센다. */
export function pickedMonths(range: MonthRange, options: readonly string[] | undefined): number {
  return options ? options.filter((month) => month >= range.start && month <= range.end).length : monthSpan(range.start, range.end)
}

/** 값 칸 글 — 조회기간 칸과 같은 「26.11 → 27.12」. */
export function rangeText(range: MonthRange): string {
  return `${shortMonth(range.start)} → ${shortMonth(range.end)}`
}

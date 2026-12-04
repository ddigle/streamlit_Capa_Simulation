// Purpose: 날짜 칸 기간 판의 판정 — 지금 앱 components/date_panel_assets/date_panel.js 의 `// <date-panel-core>` 구획을 그대로 옮긴 순수 함수(DOM 을 모른다).
// 날은 'YYYY-MM-DD' 글, 달은 「해 × 12 + 달(0 ~ 11)」 번호 하나다. 지금 판이 바뀌면 같이 고친다(시험은
// tests/test_date_panel.py 의 node 시험 사례를 dateRange.test.ts 로 옮겼다).

export type DayRange = { start: string | null; end: string | null }
export type DayDraft = DayRange & { anchor: string | null }
export type ApplyState = 'pending' | 'invalid' | 'same' | 'ready'
export type DateMode = 'range' | 'single'

const DAY_PATTERN = /^([0-9]{4})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/
const DAY_MS = 86400000
const WEEK_DAYS = 7
export const MONTH_CELLS = 42

export function dayIndex(text: string | null | undefined): number | null {
  const found = DAY_PATTERN.exec(String(text ?? ''))
  if (!found) return null
  const month = Number(found[2]) - 1
  const day = Number(found[3])
  const stamp = new Date(0)
  stamp.setUTCFullYear(Number(found[1]), month, day)
  if (stamp.getUTCMonth() !== month || stamp.getUTCDate() !== day) return null
  return Math.round(stamp.getTime() / DAY_MS)
}

export function dayText(index: number): string {
  const stamp = new Date(index * DAY_MS)
  return (
    String(stamp.getUTCFullYear()).padStart(4, '0') +
    '-' +
    String(stamp.getUTCMonth() + 1).padStart(2, '0') +
    '-' +
    String(stamp.getUTCDate()).padStart(2, '0')
  )
}

export function shortDay(text: string | null): string {
  if (text === null || dayIndex(text) === null) return ''
  return `${text.slice(2, 4)}.${text.slice(5, 7)}.${text.slice(8, 10)}`
}

export function daySpan(start: string | null, end: string | null): number {
  const from = dayIndex(start)
  const to = dayIndex(end)
  return from === null || to === null || from > to ? 0 : to - from + 1
}

export function within(text: string | null, minDay: string, maxDay: string): boolean {
  const index = dayIndex(text)
  const low = dayIndex(minDay)
  const high = dayIndex(maxDay)
  return index !== null && low !== null && high !== null && index >= low && index <= high
}

/** 달 번호 — 해 × 12 + 달(0 ~ 11). 판이 보는 달은 이 번호 하나다. */
export function viewOf(text: string | null): number | null {
  if (text === null || dayIndex(text) === null) return null
  return Number(text.slice(0, 4)) * 12 + Number(text.slice(5, 7)) - 1
}

export function viewFirstDay(view: number): string {
  const year = Math.floor(view / 12)
  const month = view - year * 12 + 1
  return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-01`
}

export function viewLastIndex(view: number): number {
  return (dayIndex(viewFirstDay(view + 1)) as number) - 1
}

export function viewLabel(view: number): string {
  const year = Math.floor(view / 12)
  return `${year}년 ${view - year * 12 + 1}월`
}

/** 한 달의 격자 — 일요일에 시작하는 여섯 줄 일곱 칸(늘 42칸). 그 달 밖 칸은 null 이다. */
export function monthCells(view: number): (string | null)[] {
  const first = dayIndex(viewFirstDay(view)) as number
  const last = viewLastIndex(view)
  // 1970-01-01 이 목요일이다(일요일 0 기준 4).
  const lead = (((first + 4) % WEEK_DAYS) + WEEK_DAYS) % WEEK_DAYS
  const cells: (string | null)[] = []
  for (let slot = 0; slot < MONTH_CELLS; slot += 1) {
    const index = first + slot - lead
    cells.push(index < first || index > last ? null : dayText(index))
  }
  return cells
}

/** 달 넘김 단추가 설 수 있는가 — 그 달에 고를 수 있는 날이 하루라도 있어야 한다. */
export function viewHasDays(view: number, minDay: string, maxDay: string): boolean {
  const low = dayIndex(minDay)
  const high = dayIndex(maxDay)
  if (low === null || high === null) return false
  return viewLastIndex(view) >= low && (dayIndex(viewFirstDay(view)) as number) <= high
}

/** 범위의 누름 하나. 끝을 기다리지 않으면 그 날에서 새로 시작하고, 기다리면 먼저 누른 날과 이어 닫는다. */
export function pickRange(draft: DayDraft, day: string): DayDraft {
  if (!draft.anchor) return { start: day, end: day, anchor: day }
  return (dayIndex(draft.anchor) as number) <= (dayIndex(day) as number)
    ? { start: draft.anchor, end: day, anchor: null }
    : { start: day, end: draft.anchor, anchor: null }
}

export function pickSingle(day: string): DayDraft {
  return { start: day, end: day, anchor: null }
}

/** 칠할 범위 — 끝을 기다리는 동안은 먼저 누른 날과 지금 가리킨 날 사이(미리 보기)다. */
export function shownRange(draft: DayDraft, pointed: string | null): DayRange & { preview: boolean } {
  if (draft.anchor && pointed) {
    const forward = (dayIndex(draft.anchor) as number) <= (dayIndex(pointed) as number)
    return { start: forward ? draft.anchor : pointed, end: forward ? pointed : draft.anchor, preview: true }
  }
  return { start: draft.start, end: draft.end, preview: Boolean(draft.anchor) }
}

/** 범위의 빠른 선택. `ahead` — 오늘부터 n주, `back` — 오늘까지 n주, `month` — 이번 달, `all` — 고를 수 있는 범위 전부,
 *  `clear` — 비움. 범위 끝에 걸리면 그 끝에서 자르고, 남는 날이 없으면 null(단추가 잠긴다). */
export function quickRange(kind: string, length: number | null | undefined, today: string, minDay: string, maxDay: string): DayRange | null {
  if (kind === 'clear') return { start: null, end: null }
  const low = dayIndex(minDay)
  const high = dayIndex(maxDay)
  if (low === null || high === null || low > high) return null
  if (kind === 'all') return { start: minDay, end: maxDay }
  const now = dayIndex(today)
  if (now === null) return null
  let first: number
  let last: number
  if (kind === 'month') {
    const view = viewOf(today) as number
    first = dayIndex(viewFirstDay(view)) as number
    last = viewLastIndex(view)
  } else {
    const count = Number(length)
    if (!Number.isInteger(count) || count < 1) return null
    first = kind === 'back' ? now - count * WEEK_DAYS + 1 : now
    last = kind === 'back' ? now : now + count * WEEK_DAYS - 1
  }
  const start = Math.max(first, low)
  const end = Math.min(last, high)
  return start > end ? null : { start: dayText(start), end: dayText(end) }
}

/** 한 날의 빠른 선택. 고를 수 없는 날이면 null(단추가 잠긴다). */
export function quickDay(kind: string, today: string, minDay: string, maxDay: string): DayRange | null {
  if (kind === 'clear') return { start: null, end: null }
  const now = dayIndex(today)
  if (now === null) return null
  const view = viewOf(today) as number
  const indexes: Record<string, number> = {
    today: now,
    yesterday: now - 1,
    month_first: dayIndex(viewFirstDay(view)) as number,
    next_month_first: dayIndex(viewFirstDay(view + 1)) as number,
  }
  const index = indexes[kind]
  if (index === undefined) return null
  const day = dayText(index)
  return within(day, minDay, maxDay) ? { start: day, end: day } : null
}

/** 방향키 한 번의 새 날. 다루지 않는 키는 null, 범위 끝에서는 그 끝에 멈춘다. 달 · 해 이동은 같은 날짜로 가고 그 달에
 *  없는 날이면 그 달 끝날이다. */
export function stepDay(day: string, key: string, shift: boolean, minDay: string, maxDay: string): string | null {
  const index = dayIndex(day)
  if (index === null) return null
  const view = viewOf(day) as number
  const shifted = (months: number) => {
    const target = view + months
    const wanted = (dayIndex(viewFirstDay(target)) as number) + Number(day.slice(8, 10)) - 1
    return Math.min(wanted, viewLastIndex(target))
  }
  const moves: Record<string, number> = {
    ArrowLeft: index - 1,
    ArrowRight: index + 1,
    ArrowUp: index - WEEK_DAYS,
    ArrowDown: index + WEEK_DAYS,
    PageUp: shifted(shift ? -12 : -1),
    PageDown: shifted(shift ? 12 : 1),
    Home: dayIndex(viewFirstDay(view)) as number,
    End: viewLastIndex(view),
  }
  const moved = moves[key]
  if (moved === undefined) return null
  return dayText(Math.min(Math.max(moved, dayIndex(minDay) as number), dayIndex(maxDay) as number))
}

export function isEmpty(range: DayRange): boolean {
  return range.start === null && range.end === null
}

/** 「적용」 의 상태 — `pending`(끝 날을 기다림) · `invalid`(고를 수 없는 값) · `same`(지금 값 그대로) · `ready`. */
export function applyState(draft: DayDraft, applied: DayRange, minDay: string, maxDay: string): ApplyState {
  if (draft.anchor) return 'pending'
  if (!isEmpty(draft)) {
    if (
      !within(draft.start, minDay, maxDay) ||
      !within(draft.end, minDay, maxDay) ||
      (dayIndex(draft.start) as number) > (dayIndex(draft.end) as number)
    ) {
      return 'invalid'
    }
  }
  if (draft.start === applied.start && draft.end === applied.end) return 'same'
  return 'ready'
}

/** 키보드 Enter 가 「적용」 인가 — 초안이 적용할 수 있고(`ready`) 초점이 그 값을 고른 자리일 때다. `target` 은 격자 칸이면
 *  `{ day }`(띠의 시작 · 끝 칸), 빠른 선택 칩이면 `{ range }`(그 칩이 놓는 값 — 초안과 같아야 한다). */
export function enterApplies(
  draft: DayDraft,
  applied: DayRange,
  target: { day?: string | null; range?: DayRange | null } | null,
  minDay: string,
  maxDay: string,
): boolean {
  if (applyState(draft, applied, minDay, maxDay) !== 'ready') return false
  if (target?.day) return target.day === draft.start || target.day === draft.end
  const range = target ? (target.range ?? null) : null
  return Boolean(range) && range?.start === draft.start && range?.end === draft.end
}

/** 값 칸 · 바닥 줄의 글 — 범위는 「26.11.02 → 27.03.31」, 한 날은 「26.11.02」, 비었으면 빈 글자. */
export function valueText(mode: DateMode, start: string | null, end: string | null): string {
  if (start === null && end === null) return ''
  if (mode === 'single') return shortDay(start)
  return `${start ? shortDay(start) : '—'} → ${end ? shortDay(end) : '—'}`
}

/** 주지 않은 끝의 폭(지금 date_panel._FREE_YEARS). */
const FREE_YEARS = 10

/** 날 글을 해만큼 옮긴다 — 2월 29일이 없는 해면 28일(지금 date_panel._shift_years). */
export function shiftYears(text: string, years: number): string {
  const year = Number(text.slice(0, 4)) + years
  const moved = `${String(year).padStart(4, '0')}${text.slice(4)}`
  return dayIndex(moved) === null ? `${String(year).padStart(4, '0')}${text.slice(4, 8)}28` : moved
}

/** 고를 수 있는 범위(지금 date_panel._limits) — 준 끝은 그대로, 주지 않은 끝은 오늘 앞뒤 십 년(값이 그 밖이면 값까지). */
export function freeLimits(values: readonly (string | null)[], min: string | null, max: string | null, today: string): [string, string] {
  const held = values.filter((value): value is string => value !== null && dayIndex(value) !== null)
  const low = min ?? [shiftYears(today, -FREE_YEARS), ...held].reduce((a, b) => (b < a ? b : a))
  const high = max ?? [shiftYears(today, FREE_YEARS), ...held].reduce((a, b) => (b > a ? b : a))
  return [low, high > low ? high : low]
}

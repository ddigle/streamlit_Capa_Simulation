// Purpose: 편집 표 바닥 — 글 · 고르기 칸 다듬기와 표시(파이썬 _coerce_text · _coerce_choice · format_value 쌍둥이), 줄 규칙 · 줄 지우기 판 · 고르기 목록 도우미.
// 지금 범용 그리드 eg_rows.js `<eg-kinds>` 와 쌍둥이(공용 사례 파일로 맞댄다). 이 모듈을 들이면 KINDS 에 text · choice · suggest 가 선다.
import { KINDS, numberText, STRIP_EDGES, type Fmt, type KindRule, type Parsed } from './format.ts'

// 제어 글자 거름(파이썬 _CONTROL 과 같음) — 일부러 제어 글자를 맞춘다.
// oxlint-disable-next-line no-control-regex
const KIND_CONTROL = /[\x00-\x1f\x7f]/
const KIND_BLANK: Parsed = { value: null, error: null, text: null }

const TEXT: KindRule = {
  parse(raw, fmt, template) {
    if (raw === null || raw === undefined) return KIND_BLANK
    let text: string
    let body: string
    if (typeof raw === 'number') {
      text = Number.isFinite(raw) ? numberText(raw) : String(raw)
      body = text
    } else if (typeof raw === 'string') {
      text = raw
      body = raw.replace(STRIP_EDGES, '')
    } else return { value: null, error: 'text', text: String(raw) }
    if (!body) return KIND_BLANK
    if (template !== null && template !== undefined && body === template) return { value: body, error: null, text: null }
    if (KIND_CONTROL.test(body)) return { value: null, error: 'text', text }
    if (fmt.maxLength && Array.from(body).length > fmt.maxLength) return { value: null, error: 'len', text }
    if (fmt.pattern && !new RegExp('^(?:' + fmt.pattern + ')$').test(body)) return { value: null, error: 'pattern', text }
    return { value: body, error: null, text: null }
  },
  format(value) {
    return typeof value === 'number' ? numberText(value) : String(value)
  },
}

const CHOICE: KindRule = {
  parse(raw, fmt: Fmt) {
    const options = fmt.options || []
    if (raw === null || raw === undefined) return KIND_BLANK
    if (typeof raw === 'number') {
      if (Number.isFinite(raw) && raw === Math.floor(raw) && raw >= 0 && raw < options.length) return { value: raw + 0, error: null, text: null }
      return { value: null, error: 'choice', text: Number.isFinite(raw) ? numberText(raw) : String(raw) }
    }
    if (typeof raw !== 'string') return { value: null, error: 'choice', text: String(raw) }
    const body = raw.replace(STRIP_EDGES, '')
    if (!body) return KIND_BLANK
    const at = options.indexOf(body)
    return at >= 0 ? { value: at, error: null, text: null } : { value: null, error: 'choice', text: raw }
  },
  format(value, fmt) {
    const options = fmt.options || []
    return typeof value === 'number' && value === Math.floor(value) && value >= 0 && value < options.length ? String(options[value]) : ''
  },
}

KINDS.text = TEXT
KINDS.choice = CHOICE
// 글 + 후보 칸 — 값은 글이라 다듬기 · 표시가 글 칸과 같다(목록 밖 글도 받는다).
KINDS.suggest = TEXT

export interface LockKind {
  cols?: readonly string[]
  reason?: string | null
  remove?: string | null
  fresh?: boolean
}

export interface Locks {
  kinds?: readonly LockKind[]
  rows?: readonly number[]
}

/** 줄 규칙(껍데기 locks)에서 원본 줄의 규칙. */
export function rowRule(locks: Locks | null | undefined, row: number): LockKind | null {
  if (!locks) return null
  const at = (locks.rows || [])[row]
  return at !== undefined && at >= 0 ? (locks.kinds || [])[at] || null : null
}

export interface RowPlan {
  keys: string[]
  restore: boolean
  why: string
}

/** 고른 줄 → 줄 지우기 판. 지울 수 없는 줄은 빼고 그 까닭을 남긴다. 고른 줄이 모두 지운 줄이면 되살리기다. */
export function rowPlan(rows: readonly number[], keys: readonly string[], locks: Locks | null, removed: ReadonlySet<number>): RowPlan {
  const plan: RowPlan = { keys: [], restore: true, why: '' }
  for (const row of rows) {
    const rule = rowRule(locks, row)
    if (rule && rule.remove) {
      plan.why = String(rule.remove)
      continue
    }
    plan.keys.push(keys[row] ?? '')
    if (!removed.has(row)) plan.restore = false
  }
  if (!plan.keys.length) plan.restore = false
  return plan
}

export interface ListItem {
  label: string
  value: string
}

/** 고르기 목록 거름 — 같음 → 앞머리 맞음 → 포함, 그 안은 항목 차례. 글이 null · 빈 글이면 전부. */
export function listFilter(items: readonly ListItem[], query: string | null | undefined): ListItem[] {
  const q = (query || '').replace(STRIP_EDGES, '').toLowerCase()
  if (!q) return items.slice()
  const ranks: ListItem[][] = [[], [], [], []]
  for (const item of items) {
    const both = [item.label.toLowerCase(), item.value.toLowerCase()]
    const rank = both.includes(q) ? 0 : both.some((t) => t.startsWith(q)) ? 1 : both.some((t) => t.includes(q)) ? 2 : 3
    ranks[rank]!.push(item)
  }
  return ranks[0]!.concat(ranks[1]!, ranks[2]!)
}

export interface SuggestSpec {
  items?: readonly (string | readonly [string, string])[]
  by?: string | null
  table?: Readonly<Record<string, readonly (string | readonly [string, string])[]>>
}

/** 글 + 후보 칸의 후보 → [{label, value}]. by 가 있으면 같은 줄 그 칸 글로 table 에서 고른다(없으면 대소문자 무시 첫 열쇠, 그래도 없으면 items). */
export function suggestItems(spec: SuggestSpec | null | undefined, byText: unknown): ListItem[] {
  if (!spec) return []
  const table = spec.table || {}
  const text = spec.by ? String(byText || '').replace(STRIP_EDGES, '') : ''
  const folded = text.toLowerCase()
  const key = Object.hasOwn(table, text) ? text : Object.keys(table).find((name) => name.toLowerCase() === folded)
  const list = spec.by && key !== undefined ? (table[key] ?? []) : spec.items || []
  return list.map((item) => (Array.isArray(item) ? { label: String(item[0]), value: String(item[1]) } : { label: String(item), value: String(item) }))
}

/** 두 항목 목록이 같은가(차례 · 보이는 글 · 넣을 글). */
export function sameItems(a: readonly ListItem[], b: readonly ListItem[]): boolean {
  return a.length === b.length && a.every((item, k) => item.label === b[k]?.label && item.value === b[k]?.value)
}

/** 강조할 항목 — 친 글로 거른 목록은 맨 위, 그 밖은 text 와 같은 항목(넣을 글 먼저, 다음 보이는 글). 없으면 -1. */
export function listMatch(items: readonly ListItem[], text: string, query?: string | null): number {
  if (query && query.replace(STRIP_EDGES, '')) return items.length ? 0 : -1
  const body = text.replace(STRIP_EDGES, '')
  if (!body) return -1
  const at = items.findIndex((item) => item.value === body)
  return at >= 0 ? at : items.findIndex((item) => item.label === body)
}

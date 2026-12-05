// Purpose: 편집 표 바닥 — 값 다듬기(파이썬 services/edit_grid.coerce 쌍둥이)와 표시 형식(format_value).
// 지금 범용 그리드 eg_pure.js
// `<eg-format>` 와 쌍둥이(공용 사례 파일로 맞댄다). 글 · 고르기 형식은 KINDS 에 단 갈래(kinds.ts)가 맡는다. 결정 4 「그리기만」 의 예외 자리다 — 칸을 고친
// 순간 서버를 기다리지 않고 칠하려고 쌍둥이를 둔다. 서버 답이 오면 서버 값으로 덧칠한다.

export type CellValue = number | string | null

export interface Fmt {
  kind: string
  digits?: number
  int?: boolean
  min?: number | null
  max?: number | null
  blankZero?: boolean
  options?: readonly string[]
  pattern?: string | null
  maxLength?: number
  /** 보이는 글 끝 단위(로컬 편집 꾸러미 단위 수 칸 — 지금 NumberColumn format "%.2f 대"). */
  suffix?: string
}

export interface Parsed {
  value: CellValue
  error: string | null
  text: string | null
}

export interface KindRule {
  parse(raw: unknown, fmt: Fmt, template: unknown): Parsed
  format(value: unknown, fmt: Fmt): string
  /** 칸 편집기의 처음 글(없으면 보이는 글 — 단위 수 칸은 단위 없는 원값). */
  edit?(value: unknown, fmt: Fmt): string
}

/** 형식 갈래(글 · 고르기 · 글 + 후보). kinds.ts 가 단다. */
export const KINDS: Record<string, KindRule> = {}

export const STRIP_EDGES = /^[ \t\n\r\f\v\u00a0\u3000]+|[ \t\n\r\f\v\u00a0\u3000]+$/g
const STRIP_END = /[ \t\n\r\f\v\u00a0\u3000]+$/
const NUMBER_TEXT = /^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/
const GROUPED_TEXT = /^[+-]?[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]*)?$/
const NONFINITE_TEXT = /^[+-]?(?:inf|infinity|nan)$/i

export function numberText(value: unknown): string {
  return String(value)
}

/** percent 면 소수점을 두 자리 옮긴 글로 읽는다(「99.99%」 → 0.9999 — 100 으로 나누면 0.9998999… 이 된다). */
export function parseNumberText(body: string, percent: boolean): { value: number | null; error: string | null } {
  let text = body
  if (text.indexOf(',') >= 0) {
    if (!GROUPED_TEXT.test(text)) return { value: null, error: 'num' }
    text = text.replace(/,/g, '')
  }
  if (NONFINITE_TEXT.test(text)) return { value: null, error: 'finite' }
  if (!NUMBER_TEXT.test(text)) return { value: null, error: 'num' }
  let value: number
  if (percent) value = /e/i.test(text) ? Number(text) / 100 : Number(text + 'e-2')
  else value = Number(text)
  if (!Number.isFinite(value)) return { value: null, error: 'finite' }
  return { value, error: null }
}

/** 칸에 적은 글(또는 수) → {value, error, text}. 빈 글은 빈칸(null — blankZero 면 0). 범위 검사는 양식과 같은 값이면 하지 않는다. */
export function parseInput(raw: unknown, fmt: Fmt, templateValue?: unknown): Parsed {
  const kind = KINDS[fmt.kind]
  if (kind) return kind.parse(raw, fmt, templateValue)
  const blank: Parsed = { value: fmt.blankZero ? 0 : null, error: null, text: null }
  if (raw === null || raw === undefined) return blank
  let number: number
  let text: string
  if (typeof raw === 'number') {
    text = numberText(raw)
    if (!Number.isFinite(raw)) return { value: null, error: 'finite', text }
    number = raw
  } else if (typeof raw === 'string') {
    text = raw
    let body = raw.replace(STRIP_EDGES, '')
    if (!body) return blank
    const percent = fmt.kind === 'percent' && body.endsWith('%')
    if (percent) body = body.slice(0, -1).replace(STRIP_END, '')
    const parsed = parseNumberText(body, percent)
    if (parsed.error || parsed.value === null) return { value: null, error: parsed.error ?? 'num', text }
    number = parsed.value
  } else {
    return { value: null, error: 'num', text: String(raw) }
  }
  number += 0
  const template =
    templateValue === null || templateValue === undefined || (typeof templateValue === 'number' && Number.isNaN(templateValue))
      ? null
      : templateValue
  if (template !== null && number === template) return { value: number, error: null, text: null }
  if (fmt.min !== null && fmt.min !== undefined && number < fmt.min) return { value: null, error: 'min', text }
  if (fmt.max !== null && fmt.max !== undefined && number > fmt.max) return { value: null, error: 'max', text }
  if (fmt.int && number !== Math.floor(number)) return { value: null, error: 'int', text }
  return { value: number, error: null, text: null }
}

function groupDigits(digits: string): string {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
}

export function groupedText(text: string): string {
  const sign = text.startsWith('-') ? '-' : ''
  const body = sign ? text.slice(1) : text
  const dot = body.indexOf('.')
  return sign + (dot < 0 ? groupDigits(body) : groupDigits(body.slice(0, dot)) + body.slice(dot))
}

export function stripZeros(text: string): string {
  return text.indexOf('.') < 0 ? text : text.replace(/0+$/, '').replace(/\.$/, '')
}

/** 유효숫자 digits 자리(%g 꼴 — 지수 -4 이상 digits 미만이면 고정 소수, 아니면 e±XX). */
export function significantText(value: number, digits: number): string {
  if (value === 0) return '0'
  const rounded = Number(Math.abs(value).toPrecision(digits))
  const parts = rounded.toExponential(digits - 1).split('e')
  const exponent = Number(parts[1])
  const sign = value < 0 ? '-' : ''
  if (exponent >= -4 && exponent < digits) return sign + groupedText(stripZeros(rounded.toFixed(Math.max(digits - 1 - exponent, 0))))
  const mantissa = stripZeros(parts[0] ?? '')
  const size = String(Math.abs(exponent)).padStart(2, '0')
  return sign + mantissa + 'e' + (exponent >= 0 ? '+' : '-') + size
}

function isBlankValue(value: unknown): boolean {
  return value === null || value === undefined || (typeof value === 'number' && Number.isNaN(value))
}

/** 칸에 보이는 글. percent 소수 digits 자리 고정 · fixed 천 단위 + 소수 digits · sig 유효숫자. 빈칸은 빈 글. */
export function formatValue(value: unknown, fmt: Fmt): string {
  if (isBlankValue(value)) return ''
  const kind = KINDS[fmt.kind]
  if (kind) return kind.format(value, fmt)
  const number = Number(value) + 0
  const digits = Number(fmt.digits) || 0
  if (fmt.kind === 'percent') return groupedText((number * 100).toFixed(digits)) + '%'
  if (fmt.kind === 'fixed') return groupedText(number.toFixed(digits))
  return significantText(number, Math.max(digits, 1))
}

/** 칸 편집기의 처음 글 — percent 는 「98.75%」(100 배를 15자리로 다듬음), 그 밖은 원값 글. */
export function editText(value: unknown, fmt: Fmt): string {
  if (isBlankValue(value)) return ''
  const kind = KINDS[fmt.kind]
  if (kind) return kind.edit ? kind.edit(value, fmt) : kind.format(value, fmt)
  if (fmt.kind === 'percent') return numberText(Number((Number(value) * 100).toPrecision(15))) + '%'
  return numberText(value)
}

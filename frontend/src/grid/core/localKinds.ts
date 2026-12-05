// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미(st.data_editor 짝) 칸 형식 넷: 불(CheckboxColumn) · 날짜(DateColumn YYYY-MM-DD) · 고르기 글(SelectboxColumn) · 단위 수(NumberColumn format "%.2f 대").
// 범용 편집 그리드 형식(kinds.ts — 지금 eg_rows.js 쌍둥이)과 따로 둔다 — 서버 편집본 표에는 없는 지금 st.data_editor 칸 꼴이라 공용 사례 파일 밖이다.
// 값: 불은 1 · 0(지금 bool), 날짜는 「YYYY-MM-DD」 글, 고르기 글은 선택지 글 그대로(범용 choice 처럼 번호가 아니다 — 저장 값이 글), 단위 수는 수.
import { KINDS, numberText, parseInput, STRIP_EDGES, type KindRule, type Parsed } from './format.ts'

const BLANK: Parsed = { value: null, error: null, text: null }
const TRUE_WORDS = new Set(['true', '1', 'y', 'yes', 'on', 't'])
const FALSE_WORDS = new Set(['false', '0', 'n', 'no', 'off', 'f', ''])

/** 불 칸 — 지금 CheckboxColumn(빈 값은 거짓으로 보인다). 붙여 넣은 글 true/false · 1/0 을 읽는다. */
const BOOL: KindRule = {
  parse(raw) {
    if (raw === null || raw === undefined) return { value: 0, error: null, text: null }
    if (typeof raw === 'boolean') return { value: raw ? 1 : 0, error: null, text: null }
    if (typeof raw === 'number') return raw === 1 || raw === 0 ? { value: raw, error: null, text: null } : { value: null, error: 'bool', text: numberText(raw) }
    const body = String(raw).replace(STRIP_EDGES, '').toLowerCase()
    if (TRUE_WORDS.has(body)) return { value: 1, error: null, text: null }
    if (FALSE_WORDS.has(body)) return { value: 0, error: null, text: null }
    return { value: null, error: 'bool', text: String(raw) }
  },
  format(value) {
    return value === 1 || value === true ? 'true' : 'false'
  },
}

const DATE_TEXT = /^(\d{4})[-./](\d{1,2})[-./](\d{1,2})$/
const DATE_DIGITS = /^(\d{4})(\d{2})(\d{2})$/

/** 「YYYY-MM-DD」 로 맞춘 날짜 글 — 없는 날(2월 30일 등)은 null. */
export function dateText(body: string): string | null {
  const hit = DATE_TEXT.exec(body) ?? DATE_DIGITS.exec(body)
  if (!hit) return null
  const year = Number(hit[1])
  const month = Number(hit[2])
  const day = Number(hit[3])
  const at = new Date(Date.UTC(year, month - 1, day))
  if (at.getUTCFullYear() !== year || at.getUTCMonth() !== month - 1 || at.getUTCDate() !== day) return null
  return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`
}

/** 날짜 칸 — 지금 DateColumn(format "YYYY-MM-DD"). 적은 글은 YYYY-MM-DD · YYYY/MM/DD · YYYY.MM.DD · YYYYMMDD 를 읽는다. */
const DATE: KindRule = {
  parse(raw, _fmt, template) {
    if (raw === null || raw === undefined) return BLANK
    const text = String(raw)
    const body = text.replace(STRIP_EDGES, '')
    if (!body) return BLANK
    if (template !== null && template !== undefined && body === template) return { value: body, error: null, text: null }
    const value = dateText(body)
    return value ? { value, error: null, text: null } : { value: null, error: 'date', text }
  },
  format(value) {
    return String(value)
  },
}

/** 고르기 글 칸 — 지금 SelectboxColumn(값은 선택지 글). 목록 밖 글은 거절하되 양식 값(전부터 든 목록 밖 값)은 그대로 둔다. */
const PICK: KindRule = {
  parse(raw, fmt, template) {
    if (raw === null || raw === undefined) return BLANK
    const text = typeof raw === 'number' ? numberText(raw) : String(raw)
    const body = text.replace(STRIP_EDGES, '')
    if (!body) return BLANK
    if (template !== null && template !== undefined && body === String(template)) return { value: body, error: null, text: null }
    return (fmt.options ?? []).includes(body) ? { value: body, error: null, text: null } : { value: null, error: 'choice', text }
  },
  format(value) {
    return typeof value === 'number' ? numberText(value) : String(value)
  },
}

/** 단위 수 칸 — 지금 NumberColumn(format "%.2f 대"): 보이는 글은 소수 digits 자리 + 단위(천 단위 쉼표 없음 — printf 꼴), 편집기는 원값. */
const UNIT: KindRule = {
  parse(raw, fmt, template) {
    // 보이는 글(「6.00 대」)을 붙여 넣어도 읽게 단위를 뗀다.
    const suffix = (fmt.suffix ?? '').trim()
    const body = typeof raw === 'string' && suffix && raw.trim().endsWith(suffix) ? raw.trim().slice(0, -suffix.length) : raw
    return parseInput(body, { ...fmt, kind: 'fixed' }, template)
  },
  format(value, fmt) {
    return Number(value).toFixed(Number(fmt.digits) || 0) + (fmt.suffix ?? '')
  },
  edit(value) {
    return numberText(value)
  },
}

KINDS.bool = BOOL
KINDS.date = DATE
KINDS.pick = PICK
KINDS.unit = UNIT

/** 글처럼 왼쪽 맞춤인 로컬 형식(날짜 · 고르기 글 — 지금 glide 칸 맞춤). */
export const LOCAL_TEXT_KINDS: readonly string[] = ['date', 'pick']

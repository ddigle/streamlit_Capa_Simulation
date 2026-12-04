// Purpose: 바깥 틀 공정 글자 — 머리 칩 · 판 · 탭 풍선이 그 화면 글자로 적는다(지금 process_field._label_of · process_labels.unique_format_func).
// 표시명 화면 · 따라가지 않는 화면(HOME)은 공용 표시명 프로필(Admin Proc Rename — 껍데기 상태 process_labels)로 적고, 그 화면이
// 마지막으로 그린 선택지로 겹친 표시명을 「표시명 (원본)」 으로 가른다(값 칸 글자와 같다). 원본 이름으로 그리는 화면(Space)은 원본
// 그대로다(한 화면 한 이름 — 2026-11-10 보드 Q-3 · 2차 보드 Q2-17 · Q2-18). 프로필이 비었으면(DB 를 읽지 못함 · 표시명 없음) 보낸
// 화면이 실은 글자(sharedProcess labels)다.
import { FOLLOWERS, type SharedProcessState } from './sharedProcess.ts'

/** 원본 이름으로 그리는 화면(지금 shared_process.ORIGINAL_NAME_SCREENS — Space 현황). */
export const ORIGINAL_NAME_SCREENS: ReadonlySet<string> = new Set(['space_status'])

/** 비교 · 저장용 글자(지금 normalize_process_text — U+00A0 을 빈칸으로, 앞뒤 공백을 걷음). */
export function normalizeProcessText(value: string): string {
  return value.replaceAll(' ', ' ').trim()
}

/** 한 값의 표시 글자(지금 apply_process_label) — 프로필에 없으면 원본 그대로. */
export function applyProcessLabel(value: string, profile: Readonly<Record<string, string>>): string {
  return profile[normalizeProcessText(value)] ?? value
}

/** 선택 상자 하나의 글자(지금 ProcessLabels.unique_format_func) — 표시명이 없는 선택지 · 표지값은 글자 그대로, 표시명이 다른
 *  선택지 글자나 표지값과 겹치면 「표시명 (원본)」, 그래도 겹치면 표시명 붙은 쪽에만 「 (2)」 · 「 (3)」(보일 글자 · 원본 차례).
 *  선택지 밖 값은 원본 글자 뒤에 U+2060 을 붙인다(지금 OptionLabelFormatter — 어떤 선택지 글자와도 겹치지 않게). */
export function uniqueFormat(
  profile: Readonly<Record<string, string>>,
  options: readonly string[],
  reserved: readonly string[] = [],
): (value: string) => string {
  const values = [...new Set(options)]
  const reservedTexts = new Set(reserved)
  const reservedKeys = new Set(reserved.map(normalizeProcessText))
  const base = new Map(values.map((value) => [value, reservedTexts.has(value) ? value : applyProcessLabel(value, profile)]))
  const counts = new Map<string, number>()
  for (const text of base.values()) {
    const key = normalizeProcessText(text)
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  const shown = new Map<string, string>()
  for (const [value, text] of base) if (text === value) shown.set(value, text)
  const used = new Set([...shown.values()].map(normalizeProcessText))
  const wanted = new Map<string, string>()
  for (const [value, text] of base) {
    if (shown.has(value)) continue
    const key = normalizeProcessText(text)
    const clashes = (counts.get(key) ?? 0) > 1 || reservedKeys.has(key)
    wanted.set(value, clashes ? `${text} (${value})` : text)
  }
  const order = [...wanted.keys()].sort((a, b) => {
    const left = wanted.get(a) ?? ''
    const right = wanted.get(b) ?? ''
    return left < right ? -1 : left > right ? 1 : a < b ? -1 : a > b ? 1 : 0
  })
  for (const value of order) {
    const text = wanted.get(value) ?? value
    let candidate = text
    let suffix = 2
    while (used.has(normalizeProcessText(candidate))) {
      candidate = `${text} (${suffix})`
      suffix += 1
    }
    used.add(normalizeProcessText(candidate))
    shown.set(value, candidate)
  }
  return (value: string) => shown.get(value) ?? `${value}⁠`
}

/** 원본 → 그 화면의 보이는 글자(지금 process_field._label_of). `screenId` 는 껍데기 화면 id(탭 키). */
export function screenLabelOf(
  screenId: string | null,
  state: Pick<SharedProcessState, 'values' | 'labels' | 'drawn'>,
  profile: Readonly<Record<string, string>> | null | undefined,
): (value: string) => string {
  if (screenId !== null && ORIGINAL_NAME_SCREENS.has(screenId)) return (value) => value
  const names = profile ?? {}
  const hasProfile = Object.keys(names).length > 0
  const follower = screenId === null ? undefined : FOLLOWERS[screenId]
  const drawn = follower ? (state.drawn[follower.name]?.options ?? []) : []
  const onScreen = new Set(drawn)
  const shown = uniqueFormat(names, drawn)
  // 그 선택지 밖 값 · 아직 그리지 않은 화면 · 따라가지 않는 화면은 공용 값과 이 탭에 그린 모든 따라가는 화면의 선택지를 합친
  // 목록으로 가른다 — 맨 표시명이 다른 공정 이름으로 읽히지 않게.
  const known = [...state.values]
  for (const entry of Object.values(FOLLOWERS)) known.push(...(state.drawn[entry.name]?.options ?? []))
  const wide = uniqueFormat(names, known)
  return (value: string) => {
    if (onScreen.has(value)) return shown(value)
    return hasProfile ? wide(value) : (state.labels[value] ?? value)
  }
}

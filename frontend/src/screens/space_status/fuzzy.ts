// Purpose: 고르기 칸 거름 — 지금 Streamlit selectbox 의 기본 퍼지 거름(fzy 규칙.
// 친 글자가 차례대로 든 이름만, 맞음 점수 높은 차례)
// 그대로(결정 기록 「Space 설비 찾기」 — 「거름은 기본 퍼지 그대로」). 대소문자는 가리지 않는다. 빈 글이면 받은 차례 그대로다.

const SCORE_MIN = -Infinity
const SCORE_MAX = Infinity
const GAP_LEADING = -0.005
const GAP_TRAILING = -0.005
const GAP_INNER = -0.01
const MATCH_CONSECUTIVE = 1.0
const MATCH_SLASH = 0.9
const MATCH_WORD = 0.8
const MATCH_CAPITAL = 0.7
const MATCH_DOT = 0.6

/** 친 글자가 차례대로 모두 드는가(fzy hasMatch). */
export function hasMatch(needle: string, haystack: string): boolean {
  const lowerNeedle = needle.toLowerCase()
  const lowerHay = haystack.toLowerCase()
  let at = 0
  for (const char of lowerNeedle) {
    at = lowerHay.indexOf(char, at) + 1
    if (at === 0) return false
  }
  return true
}

function isLower(char: string): boolean {
  return char.toLowerCase() === char && char.toUpperCase() !== char
}

function isUpper(char: string): boolean {
  return char.toUpperCase() === char && char.toLowerCase() !== char
}

function bonuses(haystack: string): number[] {
  let last = '/'
  return Array.from(haystack, (char) => {
    let bonus = 0
    if (last === '/') bonus = MATCH_SLASH
    else if (last === '-' || last === '_' || last === ' ') bonus = MATCH_WORD
    else if (last === '.') bonus = MATCH_DOT
    else if (isLower(last) && isUpper(char)) bonus = MATCH_CAPITAL
    last = char
    return bonus
  })
}

/** 맞음 점수(fzy score) — 붙어 맞을수록 · 낱말 머리에서 맞을수록 높다. */
export function score(needle: string, haystack: string): number {
  const n = needle.length
  const m = haystack.length
  if (n === 0 || m === 0 || m > 1024) return SCORE_MIN
  if (n === m) return SCORE_MAX
  const lowerNeedle = needle.toLowerCase()
  const lowerHay = haystack.toLowerCase()
  const bonus = bonuses(haystack)
  const best: number[][] = Array.from({ length: n }, () => new Array<number>(m).fill(SCORE_MIN))
  const ending: number[][] = Array.from({ length: n }, () => new Array<number>(m).fill(SCORE_MIN))
  for (let i = 0; i < n; i += 1) {
    let prev = SCORE_MIN
    const gap = i === n - 1 ? GAP_TRAILING : GAP_INNER
    for (let j = 0; j < m; j += 1) {
      if (lowerNeedle[i] === lowerHay[j]) {
        let here = SCORE_MIN
        if (i === 0) here = j * GAP_LEADING + (bonus[j] ?? 0)
        else if (j > 0) {
          const before = best[i - 1]?.[j - 1] ?? SCORE_MIN
          const chained = ending[i - 1]?.[j - 1] ?? SCORE_MIN
          here = Math.max(before + (bonus[j] ?? 0), chained + MATCH_CONSECUTIVE)
        }
        ending[i]![j] = here
        prev = Math.max(here, prev + gap)
      } else {
        ending[i]![j] = SCORE_MIN
        prev = prev + gap
      }
      best[i]![j] = prev
    }
  }
  return best[n - 1]?.[m - 1] ?? SCORE_MIN
}

/** 거른 선택지 — 친 글자가 모두 차례대로 든 것만, 점수 높은 차례(같으면 받은 차례). */
export function fuzzyFilter(options: readonly string[], query: string): string[] {
  const needle = query.trim()
  if (!needle) return [...options]
  return options
    .map((option, index) => ({ option, index }))
    .filter((item) => hasMatch(needle, item.option))
    .map((item) => ({ ...item, score: score(needle, item.option) }))
    .sort((left, right) => right.score - left.score || left.index - right.index)
    .map((item) => item.option)
}

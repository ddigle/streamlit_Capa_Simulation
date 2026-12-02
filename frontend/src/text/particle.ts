// Purpose: 이름 뒤 조사 고르기 — 지금 services/korean_particle.py 와 같은 표 · 같은 규칙(한글 음절 · 숫자 · % 는 끝소리를 알고, 영문 끝은 고정 어휘 · 한 글자 · 대문자 두세 글자만 글자로 읽는다.
// 읽지 못하면 「은(는)」 꼴). 화면 탭 깔때기 풍선 「PMC 는 이 화면에 없음」 이 쓴다.
const KNOWN_FINAL: Readonly<Record<string, number>> = { '0': 21, '1': 8, '2': 0, '3': 16, '4': 0, '5': 0, '6': 1, '7': 8, '8': 8, '9': 0, '%': 0 }
const LATIN_TAIL_FINAL: readonly [string, number][] = [
  ['F', 0],
  ['DB', 0],
  ['size', 0],
  ['Capa', 0],
  ['Kea', 0],
  ['Shift', 0],
]
const LETTER_NAME_FINAL: Readonly<Record<string, number>> = { L: 8, M: 16, N: 4, R: 8 }
const SPELLED_CAPITALS = 3
const HANGUL_FIRST = 0xac00
const HANGUL_LAST = 0xd7a3
const FINALS = 28
const SKIPPED_TAIL = '"\'`)]」』*\\'

function spelledFinal(head: string): number | null {
  const letters = /[A-Za-z]+$/.exec(head)?.[0] ?? ''
  if (!letters) return null
  if (letters.length === 1 || (letters.length <= SPELLED_CAPITALS && letters === letters.toUpperCase())) {
    return LETTER_NAME_FINAL[(letters.at(-1) ?? '').toUpperCase()] ?? 0
  }
  return null
}

/** 끝소리의 종성 번호 — 받침이 없으면 0, 읽는 법을 알 수 없으면 null(지금 _final_consonant). */
export function finalConsonant(word: string): number | null {
  const text = word.trim()
  let end = text.length
  while (end && (/\s/.test(text[end - 1] ?? '') || SKIPPED_TAIL.includes(text[end - 1] ?? ''))) end -= 1
  if (!end) return null
  const char = text[end - 1] ?? ''
  const code = char.codePointAt(0) ?? 0
  if (code >= HANGUL_FIRST && code <= HANGUL_LAST) return (code - HANGUL_FIRST) % FINALS
  if (char in KNOWN_FINAL) return KNOWN_FINAL[char] ?? null
  const head = text.slice(0, end)
  const known = LATIN_TAIL_FINAL.find(([tail]) => head.endsWith(tail))
  if (known) return known[1]
  return spelledFinal(head)
}

/** 보조사 은/는(지금 topic_particle). */
export function topicParticle(word: string): string {
  const final = finalConsonant(word)
  if (final === null) return '은(는)'
  return final ? '은' : '는'
}

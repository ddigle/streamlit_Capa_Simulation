// Purpose: 한글 조합 키 거름 — 조합 중 keydown 은 칸 동작으로 쓰지 않는다(isComposing 또는 keyCode 229).
// 지금 시나리오 목록 list.js
// `<list-ime>` 와 쌍둥이(공용 사례 파일로 맞댄다). 표 · 고르기 판 · 찾기 칸 · 채팅 칸이 이 도우미 하나를 쓴다(frontend 설계 12-2).

export interface KeyLike {
  isComposing?: boolean
  keyCode?: number
  key?: string
  code?: string
}

export function composingKey(event: KeyLike): boolean {
  return Boolean(event.isComposing) || event.keyCode === 229
}

/** 조합 중 Enter — 기억했다가 조합이 끝난 뒤 한 번 확정한다(그 플랫폼이 둘째 keydown 을 보내도 편집이 이미 닫혀 두 번 되지 않는다). */
export function remembersEnter(event: KeyLike): boolean {
  return composingKey(event) && (event.code === 'Enter' || event.key === 'Enter')
}

/**
 * 칸 위 타자로 편집 열기(지금 목록 표의 꼴) — 일반 글자는 그 글자로, 자모 · Process 키는 글자를 넣지 않고 값을 전체 고른 채 연다.
 * React 편집 표 바닥은 늘 초점을 쥔 숨은 입력 칸으로 조합을 처음부터 받으므로 이 길을 타지 않는다(사례 계약 몫으로 둔다).
 */
export function typedStart(key: unknown, ctrl: boolean, meta: boolean, alt: boolean): { select: true } | { text: string } | null {
  if (ctrl || meta || alt) return null
  if (key === 'Process') return { select: true }
  if (typeof key !== 'string' || key.length !== 1 || key === ' ') return null
  if (/[\u1100-\u11ff\u3130-\u318f]/.test(key)) return { select: true }
  return { text: key }
}

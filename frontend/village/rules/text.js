// Purpose: 남이 보낸 글을 허브와 같은 규칙으로 다듬는다(순수 — DOM · 캔버스 · 다리 0).

// 남이 보낸 글은 글로만 쓴다 — 허브와 같은 규칙: 제어 문자(Cc) · < · > 만 걷고 코드 포인트 max 개로 자른다.
// 이모지 결합(ZWJ) · 변형 선택자는 남긴다(합친 이모지가 깨지지 않게).
export function cleanText(s, max) {
  if (typeof s !== 'string') return '';
  return Array.from(s.replace(/[\p{Cc}<>]/gu, '')).slice(0, max).join('');
}

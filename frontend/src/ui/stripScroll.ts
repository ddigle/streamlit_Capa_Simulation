// Purpose: 가로로 넘치는 줄의 굴림 셈 — 고른 칸이 다 보이게 할 가로 위치(앱 탭 줄 shell/PageTabs · 공용 탭 줄 ui/kit/Tabs 가 함께 쓴다)와 칸이 더 있는 쪽.

/** 가장자리 흐림 폭(지금 탭 줄 EDGE_PX — 2rem). */
export const EDGE_PX = 32

/** 고른 칸이 보이게 할 가로 위치 — 보이면 그대로, 왼쪽 · 오른쪽으로 벗어나면 가장자리 폭만큼 들인다(지금 revealScroll). */
export function revealScroll(left: number, right: number, scrollLeft: number, clientWidth: number, edge = EDGE_PX): number {
  if (left < scrollLeft + edge) return Math.max(0, left - edge)
  if (right > scrollLeft + clientWidth - edge) return right - clientWidth + edge
  return scrollLeft
}

/** 칸이 더 있는 쪽 — 넘치지 않으면 빈 글. */
export type StripMore = '' | 'start' | 'end' | 'both'

/** 넘친 줄의 어느 쪽에 칸이 더 있나(지금 overflowEdges) — 굴린 위치는 소수일 수 있어 1px 안쪽은 끝으로 본다. */
export function stripMore(scrollLeft: number, scrollWidth: number, clientWidth: number): StripMore {
  const max = scrollWidth - clientWidth
  if (!(max > 1)) return ''
  const start = scrollLeft > 1
  const end = scrollLeft < max - 1
  return start && end ? 'both' : start ? 'start' : 'end'
}

/** 그 줄의 어느 쪽에 칸이 더 있나. */
export const moreOf = (list: HTMLElement): StripMore => stripMore(list.scrollLeft, list.scrollWidth, list.clientWidth)

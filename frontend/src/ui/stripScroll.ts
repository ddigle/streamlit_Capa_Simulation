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

/** 가린 폭이 이 안쪽이면 그 쪽은 끝으로 본다 — 칸 안 여백(앱 탭 오른 0.25rem, 화면 안 탭 24px)만 가려 글 · 그림은 다 보인다. 칸 하나는
 * 이보다 넓어(앱 탭 최소 5.5rem) 가려진 칸이 있으면 표지는 늘 선다. 시작 쪽 문턱은 줄이 따로 줄 수 있다(앱 탭 줄 — shell/PageTabs). */
export const STRIP_SLACK_PX = 4

/** 넘친 줄의 어느 쪽에 칸이 더 있나(지금 overflowEdges) — 가린 폭이 문턱 안쪽인 쪽은 끝이다(굴린 위치가 소수이거나 몇 px 만 넘친 줄). */
export function stripMore(scrollLeft: number, scrollWidth: number, clientWidth: number, startSlack = STRIP_SLACK_PX): StripMore {
  const start = scrollLeft > startSlack
  const end = scrollWidth - clientWidth - scrollLeft > STRIP_SLACK_PX
  return start && end ? 'both' : start ? 'start' : end ? 'end' : ''
}

/** 그 줄의 어느 쪽에 칸이 더 있나. */
export const moreOf = (list: HTMLElement, startSlack = STRIP_SLACK_PX): StripMore =>
  stripMore(list.scrollLeft, list.scrollWidth, list.clientWidth, startSlack)

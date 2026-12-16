// Purpose: 가로로 넘치는 줄의 굴림 셈 — 고른 칸이 다 보이게 할 가로 위치(앱 탭 줄 shell/PageTabs · 공용 탭 줄 ui/kit/Tabs 가 함께 쓴다).

/** 가장자리 흐림 폭(지금 탭 줄 EDGE_PX — 2rem). */
export const EDGE_PX = 32

/** 고른 칸이 보이게 할 가로 위치 — 보이면 그대로, 왼쪽 · 오른쪽으로 벗어나면 가장자리 폭만큼 들인다(지금 revealScroll). */
export function revealScroll(left: number, right: number, scrollLeft: number, clientWidth: number, edge = EDGE_PX): number {
  if (left < scrollLeft + edge) return Math.max(0, left - edge)
  if (right > scrollLeft + clientWidth - edge) return right - clientWidth + edge
  return scrollLeft
}

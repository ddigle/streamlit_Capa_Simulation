// Purpose: 단추 아래로 펴지는 판의 가로 자리 한 벌 — 세 팝오버 부품(stlike · 필요 단축 일정 · Admin)이 함께 써 판이 보이는 칸(창 · 판을 자르는 그릇) 밖으로 나가지 않게 한다.
// 판은 CSS 가 정한 자리(단추 왼쪽 끝 맞춤)에 서고, 보이는 칸 오른쪽을 넘으면 판 오른쪽 끝을 단추 오른쪽 끝에 맞춘다. 그래도 왼쪽이 모자라면
// 보이는 칸 오른쪽 끝에 붙이고, 왼쪽 끝에서 멈춘다. 자르는 그릇은 가로로 넘친 것을 자르거나 굴리는 조상(화면 칸 · 옆 칸 · 팝업)이다.
// 판은 여는 단추를 감싼 칸에 붙은 absolute 칸이라 굴림은 따라가고, 창 크기가 바뀌면 다시 잰다.
import { useLayoutEffect, type RefObject } from 'react'

/** 보이는 칸 가장자리에서 남기는 틈. */
export const POPOVER_EDGE_PX = 8

/** 판이 보이는 가로 범위 — 창과 판을 자르는 조상들의 안쪽이 겹치는 몫. 창에 고정된 조상(모달 팝업 등) 바깥은 판을 자르지 않는다. */
function visibleSpan(panel: HTMLElement): { left: number; right: number } {
  let left = 0
  let right = document.documentElement.clientWidth || window.innerWidth
  for (let node = panel.parentElement; node && node !== document.body && node !== document.documentElement; node = node.parentElement) {
    const style = getComputedStyle(node)
    if (style.overflowX && style.overflowX !== 'visible' && node.clientWidth > 0) {
      const inner = node.getBoundingClientRect().left + node.clientLeft
      left = Math.max(left, inner)
      right = Math.min(right, inner + node.clientWidth)
    }
    if (style.position === 'fixed') break
  }
  return { left, right }
}

/** 판 하나의 가로 자리를 정한다 — 들면 CSS 자리 그대로(안쪽 left 를 적지 않는다). */
export function placePanel(panel: HTMLElement, toggle: HTMLElement | null): void {
  panel.style.left = ''
  panel.style.right = ''
  const span = visibleSpan(panel)
  const low = span.left + POPOVER_EDGE_PX
  const high = span.right - POPOVER_EDGE_PX
  const rest = panel.getBoundingClientRect()
  let left = rest.left
  if (rest.right > high) {
    const end = Math.min(toggle?.getBoundingClientRect().right ?? high, high) - rest.width
    left = end >= low ? end : high - rest.width
  }
  left = Math.max(left, low)
  if (Math.abs(left - rest.left) < 0.5) return
  panel.style.right = 'auto'
  panel.style.left = '0px'
  panel.style.left = `${left - panel.getBoundingClientRect().left}px`
}

/** 판이 열려 있는 동안 자리를 잡는다 — 그리기 전에 한 번, 창 크기가 바뀔 때마다. */
export function usePanelPlace(open: boolean, panel: RefObject<HTMLElement | null>, toggle: RefObject<HTMLElement | null>): void {
  useLayoutEffect(() => {
    if (!open) return
    const place = () => {
      if (panel.current) placePanel(panel.current, toggle.current)
    }
    place()
    window.addEventListener('resize', place)
    return () => window.removeEventListener('resize', place)
  }, [open, panel, toggle])
}

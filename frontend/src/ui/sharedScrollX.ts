// Purpose: 같은 축 가로 굴림 한 값 — 한 화면 안에서 같은 무리 이름(data-scroll-x)을 단 가로 그릇들이 한 scrollLeft 를 나눠 쓴다(D3-Q3 가 · UI-DAT-13 가칭 · UI-PRF-03).
// 필요 단축 일정의 계획 · LOB 요약과 공정 카드 달 표처럼 같은 달 칸 폭으로 그린 표끼리만 묶는다 — 축이 다른 그릇(호기 일정 줄의 날짜 축)은
// 다른 무리 이름을 달거나 달지 않는다. 굴림 알림은 거품이 일지 않아 뿌리에서 붙잡기(capture)로 듣는다.
import { useEffect, useLayoutEffect, useRef, type RefObject } from 'react'

export const SCROLL_X_ATTR = 'data-scroll-x'

/** 끝에 닿아 나눈 값보다 덜 간 그릇의 알림인가 — 따라 옮기다 끝에 막힌 그릇이 앞 그릇을 끌어당기지 않게 거른다. */
function stoppedShort(element: HTMLElement, shared: number): boolean {
  return element.scrollLeft < shared && element.scrollLeft >= element.scrollWidth - element.clientWidth - 1
}

/** 뿌리 아래 `data-scroll-x="<group>"` 그릇들의 가로 자리를 한 값으로 — 하나를 굴리면 나머지가 따라오고, 새로 선 그릇(다시 받은 카드)도
 *  지금 자리를 받는다. 따라 옮긴 그릇이 내는 굴림 알림은 값이 같아 되돌아 퍼지지 않는다. */
export function useSharedScrollX(root: RefObject<HTMLElement | null>, group: string): void {
  const shared = useRef(0)
  const selector = `[${SCROLL_X_ATTR}="${group}"]`

  useEffect(() => {
    const box = root.current
    if (!box) return undefined
    const onScroll = (event: Event) => {
      const target = event.target
      if (!(target instanceof HTMLElement) || !target.matches(selector)) return
      const x = target.scrollLeft
      if (x === shared.current || stoppedShort(target, shared.current)) return
      shared.current = x
      for (const other of box.querySelectorAll<HTMLElement>(selector)) {
        if (other !== target && other.scrollLeft !== x) other.scrollLeft = x
      }
    }
    box.addEventListener('scroll', onScroll, true)
    return () => box.removeEventListener('scroll', onScroll, true)
  }, [root, selector])

  // 그릴 때마다 — 새로 선 그릇(카드를 다시 받음 · 공정을 더 고름)이 지금 자리에 선다. 이미 그 자리면 건드리지 않는다.
  useLayoutEffect(() => {
    const box = root.current
    const x = shared.current
    if (!box || x === 0) return
    for (const element of box.querySelectorAll<HTMLElement>(selector)) {
      if (element.scrollLeft !== x) element.scrollLeft = x
    }
  })
}

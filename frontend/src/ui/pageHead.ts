// Purpose: 페이지째 구르는 보는 시트의 머리 줄 · 가로 손잡이 붙임(UI-DAT-13 가칭 · 보드 답 D3-FIT 줄 1) — 가로로 구르는 그릇 안 머리 줄을 화면 칸 굴림에 맞춰 내려 위에 붙이는 데 쓰는 굴림 거리(그릇 높이 − 머리 높이)를 그릇에 적는다.
// 붙이는 일 자체는 pageHead.css 의 스크롤 연동 애니메이션(그릇이 화면 칸 위끝을 지나는 동안 머리 줄을 그만큼 내림 — 합성기에서 굴림과 같은 틀로 움직여
// 흔들리지 않는다)이 하고, 이 훅은 크기가 바뀔 때만 거리를 다시 잰다(굴릴 때는 JS 가 돌지 않는다). 머리 줄은 한 표 그대로라 가로 굴림 · 칸 맞춤 ·
// 읽기 도구 표 머리는 지금대로다. 손잡이는 그릇 밖이라 보통 붙박음(capa-pagehead-bar)으로 붙는다.
import { useLayoutEffect, type RefObject } from 'react'
import './pageHead.css'

/** 그릇에 적는 굴림 거리 CSS 변수 — 머리 줄이 그릇 안에서 내려갈 수 있는 끝(px). */
export const PAGEHEAD_TRAVEL = '--capa-pagehead-travel'

/** 그릇 높이 − 머리 줄 높이(아래로 0 에서 자름) — 머리 줄이 그릇 바닥을 넘어 내려가지 않는다. */
export function pageHeadTravel(boxHeight: number, headHeight: number): number {
  return Math.max(Math.round(boxHeight - headHeight), 0)
}

/**
 * 그릇(`box` — 가로로 구르는 표 상자, capa-pagehead-box)과 그 안 머리 줄(`head` 고르개 — 그릇 기준)의 크기가 바뀔 때마다 굴림 거리를
 * 그릇에 적는다. 머리 줄 요소가 여럿이면(칸마다 따로 선 격자 머리) 첫 요소의 높이를 쓴다.
 */
export function usePageHead(box: RefObject<HTMLElement | null>, head: string, deps: readonly unknown[] = []): void {
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const measure = () => {
      const row = element.querySelector<HTMLElement>(head)
      const travel = row ? pageHeadTravel(element.clientHeight, row.offsetHeight) : 0
      element.style.setProperty(PAGEHEAD_TRAVEL, `${travel}px`)
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    if (element.firstElementChild) observer.observe(element.firstElementChild)
    const row = element.querySelector<HTMLElement>(head)
    if (row) observer.observe(row)
    return () => observer.disconnect()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [box, head, ...deps])
}

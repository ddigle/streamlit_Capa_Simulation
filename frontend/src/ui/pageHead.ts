// Purpose: 페이지째 구르는 보는 시트의 머리 줄 · 가로 손잡이 붙임(UI-DAT-13 가칭 · 보드 답 D3-FIT 줄 1) — 가로로 구르는 그릇 안 머리 줄을 화면 칸 굴림에 맞춰 내려 위에 붙이는 데 쓰는 굴림 거리(그릇 높이 − 머리 높이)와 머리 높이(붙은 머리 밑에 초점 · 찾은 줄이 숨지 않게 비울 몫)를 그릇에 적고, 그 몫을 비워 표 안 줄 띠가 보이게 바깥 그릇을 굴린다.
// 붙이는 일 자체는 pageHead.css 의 스크롤 연동 애니메이션(그릇이 화면 칸 위끝을 지나는 동안 머리 줄을 그만큼 내림 — 합성기에서 굴림과 같은 틀로 움직여
// 흔들리지 않는다)이 하고, 이 훅은 크기가 바뀔 때만 거리를 다시 잰다(굴릴 때는 JS 가 돌지 않는다). 머리 줄은 한 표 그대로라 가로 굴림 · 칸 맞춤 ·
// 읽기 도구 표 머리는 지금대로다. 손잡이는 그릇 밖이라 보통 붙박음(capa-pagehead-bar)으로 붙는다.
import { useLayoutEffect, type RefObject } from 'react'
import './pageHead.css'

/** 그릇에 적는 굴림 거리 CSS 변수 — 머리 줄이 그릇 안에서 내려갈 수 있는 끝(px). */
export const PAGEHEAD_TRAVEL = '--capa-pagehead-travel'
/** 그릇에 적는 머리 줄 높이 CSS 변수(px) — 붙은 머리 밑에 초점 줄 · 찾은 줄이 숨지 않게 비울 높이(pageHead.css scroll-margin · DataTable 찾기). */
export const PAGEHEAD_HEAD = '--capa-pagehead-head'

/** 붙은 머리 줄이 화면 칸 위끝에서 덮는 높이(px) — 그릇에 적은 머리 높이 + 손잡이 몫(--capa-pagehead-inset). 적지 않았으면 0. */
export function pageHeadCover(box: HTMLElement): number {
  const style = getComputedStyle(box)
  return (Number.parseFloat(style.getPropertyValue(PAGEHEAD_HEAD)) || 0) + (Number.parseFloat(style.getPropertyValue('--capa-pagehead-inset')) || 0)
}

/** 표 칸 안 세로 띠(`top` — 칸 위끝에서 px, 높이 `height`)가 보이도록 바깥 스크롤 그릇을 안쪽부터 차례로 가장 적게 굴린다
 *  (scrollIntoView block 'nearest' 와 같은 셈 — 그 줄이 아직 그려지지 않았어도 된다). `clear` 는 그릇 위끝에서 비워 둘 높이(그릇 위끝에
 *  붙은 찾기 상자 몫 — 위로 옮긴 줄이 상자 밑에 숨지 않게). */
export function revealBand(element: HTMLElement, top: number, height: number, clear: number): void {
  for (let owner = element.parentElement; owner; owner = owner.parentElement) {
    const style = getComputedStyle(owner)
    if (!/(auto|scroll|overlay)/.test(style.overflowY) || owner.scrollHeight <= owner.clientHeight) continue
    const room = owner.getBoundingClientRect()
    const roomTop = room.top + clear
    const bandTop = element.getBoundingClientRect().top + top
    if (bandTop < roomTop) owner.scrollTop -= roomTop - bandTop
    else if (bandTop + height > room.bottom) owner.scrollTop += Math.min(bandTop + height - room.bottom, bandTop - roomTop)
  }
}

/** 그릇 높이 − 머리 줄 높이(아래로 0 에서 자름) — 머리 줄이 그릇 바닥을 넘어 내려가지 않는다. */
export function pageHeadTravel(boxHeight: number, headHeight: number): number {
  return Math.max(Math.round(boxHeight - headHeight), 0)
}

/**
 * 그릇(`box` — 굴림 연동의 기준 상자, capa-pagehead-box)과 그 안 머리 줄(`head` 고르개 — 그릇 기준)의 크기가 바뀔 때마다 굴림 거리를
 * 그릇에 적는다. 머리 줄 요소가 여럿이면(칸마다 따로 선 격자 머리) 첫 요소의 높이를 쓴다. `content` 를 주면 그릇 대신 그 요소(머리 줄이
 * 든 표 — 그릇 안)의 높이로 센다(카드처럼 표 아래에 다른 글이 이어지는 그릇).
 */
export function usePageHead(box: RefObject<HTMLElement | null>, head: string, deps: readonly unknown[] = [], content?: string): void {
  useLayoutEffect(() => {
    const element = box.current
    if (!element) return
    const sized = () => (content ? element.querySelector<HTMLElement>(content) : null) ?? element
    const measure = () => {
      const row = element.querySelector<HTMLElement>(head)
      const holder = sized()
      const height = holder === element ? element.clientHeight : holder.offsetHeight
      const travel = row ? pageHeadTravel(height, row.offsetHeight) : 0
      element.style.setProperty(PAGEHEAD_TRAVEL, `${travel}px`)
      element.style.setProperty(PAGEHEAD_HEAD, `${row ? row.offsetHeight : 0}px`)
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    if (element.firstElementChild) observer.observe(element.firstElementChild)
    const holder = sized()
    if (holder !== element) observer.observe(holder)
    const row = element.querySelector<HTMLElement>(head)
    if (row) observer.observe(row)
    return () => observer.disconnect()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [box, head, content, ...deps])
}

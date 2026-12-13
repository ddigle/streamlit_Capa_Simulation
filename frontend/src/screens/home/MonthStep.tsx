// Purpose: HOME 달 넘기기 — 손잡이 줄 오른쪽 끝 작은 단추 셋 「‹ · 이번 달 · ›」. ‹ › 는 한 분기(3달)씩, 「이번 달」 은 이번 달 칸(서버 marks.now)을 왼쪽 끝으로
// 월 칸을 가로로만 굴린다(움직임 줄이기면 곧바로). 양 끝에서는 그 쪽 단추가, 이번 달이 축에 없으면 「이번 달」 이 잠긴다 — ‹ › 는 누르는 동안
// 잠길 수 있어 aria-disabled 로 잠근다(disabled 로 바꾸면 초점이 문서로 빠져 키보드 · 읽기 도구 자리를 잃음).
// 손잡이 줄 높이(layout.scrollbar)는 그대로 두고 18px 단추를 줄 가운데에 얹는다 — 손잡이 길은 MONTH_STEP_RESERVE_PX 만큼 오른쪽을 비운다.
import { useEffect, useRef, useState } from 'react'

/** 단추 묶음 폭(‹ 20 · 이번 달 48 · › 20 · 틈 2 × 2). */
export const MONTH_STEP_WIDTH_PX = 92
/** 손잡이 길에서 비우는 폭 — 묶음 폭 + 8. */
export const MONTH_STEP_RESERVE_PX = MONTH_STEP_WIDTH_PX + 8
/** ‹ › 한 번에 굴리는 달 수(한 분기). */
export const MONTH_STEP_MONTHS = 3

type Ends = { start: boolean; end: boolean }

function calm(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** 같은 판의 월 칸 가로 스크롤 상자(손잡이 줄과 형제). */
function scroller(node: HTMLElement | null): HTMLElement | null {
  return node?.closest('[data-key=production_lob_month_region]')?.querySelector<HTMLElement>('[data-key=production_lob_month_scroll]') ?? null
}

export function MonthStep(props: { monthWidth: number; now: { m: number } | null }) {
  const root = useRef<HTMLFieldSetElement>(null)
  const [ends, setEnds] = useState<Ends>({ start: true, end: true })
  useEffect(() => {
    const box = scroller(root.current)
    if (!box) return
    const update = () => {
      const max = box.scrollWidth - box.clientWidth
      const next = { start: box.scrollLeft <= 0, end: box.scrollLeft >= max - 1 }
      setEnds((before) => (before.start === next.start && before.end === next.end ? before : next))
    }
    update()
    box.addEventListener('scroll', update, { passive: true })
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update)
    observer?.observe(box)
    return () => {
      box.removeEventListener('scroll', update)
      observer?.disconnect()
    }
  }, [])
  const go = (left: number) => {
    const box = scroller(root.current)
    if (!box) return
    const target = Math.min(Math.max(0, box.scrollWidth - box.clientWidth), Math.max(0, left))
    if (calm()) box.scrollTo({ left: target })
    else box.scrollTo({ left: target, behavior: 'smooth' })
  }
  const step = MONTH_STEP_MONTHS * props.monthWidth
  const here = () => scroller(root.current)?.scrollLeft ?? 0
  const now = props.now
  return (
    <fieldset ref={root} className="capa-home-month-step" aria-label="달 넘기기" data-key="home_month_step" style={{ width: MONTH_STEP_WIDTH_PX }}>
      <button type="button" className="capa-home-month-step-key" aria-label="앞 3개월" aria-disabled={ends.start || undefined} onClick={() => ends.start || go(here() - step)}>
        ‹
      </button>
      <button type="button" className="capa-home-month-step-key" data-now disabled={!now} onClick={() => now && go(now.m * props.monthWidth)}>
        이번 달
      </button>
      <button type="button" className="capa-home-month-step-key" aria-label="뒤 3개월" aria-disabled={ends.end || undefined} onClick={() => ends.end || go(here() + step)}>
        ›
      </button>
    </fieldset>
  )
}

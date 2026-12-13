// Purpose: 시험 — 표 위 손수 가로 막대(ui/HScrollbar)가 지금 horizontal_scrollbar 의 손잡이 셈 · 숨김 · 키 · 시작 위치 · 휠을 따르고, passVertical 막대는 세로 휠을 페이지로 넘긴다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { HScrollbar, MONTH_SCROLL_LABEL, thumbOf } from './HScrollbar.tsx'

afterEach(() => cleanup())

/** happy-dom 은 배치를 하지 않는다 — 폭 셋을 손으로 단다. */
function sized(element: HTMLElement, sizes: { client: number; scroll: number }) {
  Object.defineProperty(element, 'clientWidth', { configurable: true, get: () => sizes.client })
  Object.defineProperty(element, 'scrollWidth', { configurable: true, get: () => sizes.scroll })
}

function Harness(props: { initial?: number; passVertical?: boolean }) {
  const target = useRef<HTMLDivElement>(null)
  return (
    <div>
      <HScrollbar
        target={target}
        {...(props.initial === undefined ? {} : { initialOffsetPx: props.initial })}
        {...(props.passVertical ? { passVertical: true } : {})}
      />
      <div ref={target} data-testid="target">
        <div />
      </div>
    </div>
  )
}

describe('손수 가로 막대', () => {
  it('손잡이 폭은 보이는 몫의 비율 · 최소 max(높이 × 2, 40) · 자리는 굴린 비율(지금 thumbMetrics)', () => {
    expect(thumbOf(500, 400, 1600, 0, 10)).toEqual({ width: 125, left: 0, limit: 1200, now: 0 })
    expect(thumbOf(500, 400, 1600, 600, 10)).toEqual({ width: 125, left: 187.5, limit: 1200, now: 50 })
    // 아주 긴 표 — 손잡이는 40px 아래로 줄지 않는다.
    expect(thumbOf(500, 100, 100_000, 0, 10).width).toBe(40)
    // 넘치지 않으면 손잡이 없음(길을 숨긴다).
    expect(thumbOf(500, 400, 400, 0, 10)).toEqual({ width: 0, left: 0, limit: 0, now: 0 })
    // 붙박인 앞 칸 폭(inset)은 보이는 몫 · 전체 폭에서 함께 뺀다.
    expect(thumbOf(500, 600, 1800, 0, 10, 200).width).toBeCloseTo((500 * 400) / 1600)
  })

  it('넘치지 않으면 길만 숨고 칸 높이 10px 는 남는다 · 이름은 「월별 데이터 가로 스크롤」', () => {
    const view = render(<Harness />)
    const host = view.container.querySelector('.capa-hscroll') as HTMLElement
    const track = view.container.querySelector('[role=scrollbar]') as HTMLElement
    expect(host.style.height).toBe('10px')
    expect(track.hidden).toBe(true)
    expect(track.getAttribute('aria-label')).toBe(MONTH_SCROLL_LABEL)
    expect(track.getAttribute('aria-orientation')).toBe('horizontal')
  })

  it('키: ← → 80px · Home · End(지금 keyActions)', () => {
    const view = render(<Harness />)
    const target = view.getByTestId('target')
    sized(target, { client: 400, scroll: 1600 })
    const track = view.container.querySelector('[role=scrollbar]') as HTMLElement
    fireEvent.scroll(target)
    expect(track.hidden).toBe(false)
    fireEvent.keyDown(track, { key: 'ArrowRight' })
    expect(target.scrollLeft).toBe(80)
    fireEvent.keyDown(track, { key: 'End' })
    expect(target.scrollLeft).toBe(1200)
    fireEvent.keyDown(track, { key: 'Home' })
    expect(target.scrollLeft).toBe(0)
  })

  it('시작 위치는 대상 요소마다 한 번 — 표지를 남기고, 주지 않으면 대상 자리를 건드리지 않는다', () => {
    const view = render(<Harness initial={300} />)
    const target = view.getByTestId('target')
    sized(target, { client: 400, scroll: 1600 })
    fireEvent.scroll(target)
    expect(target.scrollLeft).toBe(300)
    expect(target.dataset.capaInitialScrollOffset).toBe('300')
    target.scrollLeft = 500
    fireEvent.scroll(target)
    expect(target.scrollLeft).toBe(500)
    cleanup()
    const other = render(<Harness />)
    const free = other.getByTestId('target')
    sized(free, { client: 400, scroll: 1600 })
    free.scrollLeft = 120
    fireEvent.scroll(free)
    expect(free.scrollLeft).toBe(120)
    expect(free.dataset.capaInitialScrollOffset).toBeUndefined()
  })

  it('휠: 지금 막대는 세로 휠도 막고 가로로 옮긴다 · passVertical 막대는 세로 휠을 막지 않고(페이지로 넘김) 가로 · Shift 휠만 받는다', () => {
    const wheel = (track: HTMLElement, init: WheelEventInit) => {
      const event = new WheelEvent('wheel', { bubbles: true, cancelable: true, ...init })
      // happy-dom 의 WheelEvent 는 수식 키 초기값을 싣지 않는다 — 손으로 단다.
      if (init.shiftKey) Object.defineProperty(event, 'shiftKey', { value: true })
      track.dispatchEvent(event)
      return event.defaultPrevented
    }
    const plain = render(<Harness />)
    const plainTarget = plain.getByTestId('target')
    sized(plainTarget, { client: 400, scroll: 1600 })
    const plainTrack = plain.container.querySelector('[role=scrollbar]') as HTMLElement
    expect(wheel(plainTrack, { deltaY: 120 })).toBe(true)
    expect(plainTarget.scrollLeft).toBe(120)
    cleanup()

    const passing = render(<Harness passVertical />)
    const target = passing.getByTestId('target')
    sized(target, { client: 400, scroll: 1600 })
    const track = passing.container.querySelector('[role=scrollbar]') as HTMLElement
    expect(wheel(track, { deltaY: 120 })).toBe(false)
    expect(target.scrollLeft).toBe(0)
    expect(wheel(track, { deltaX: 90, deltaY: 10 })).toBe(true)
    expect(target.scrollLeft).toBe(90)
    expect(wheel(track, { deltaY: 60, shiftKey: true })).toBe(true)
    expect(target.scrollLeft).toBe(150)
  })
})

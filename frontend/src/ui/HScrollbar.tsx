// Purpose: 표 위 손수 가로 막대 — 지금 components/horizontal_scrollbar.py(Components v2 막대)와 같은 꼴 · 같은 동작으로 대상 상자의 scrollLeft 를 잡는다.
// 길(트랙)은 높이 10px · 둥근 끝 · SCROLLBAR_TRACK 바탕, 손잡이는 같은 높이에 2px 길 색 테두리 · SCROLLBAR_THUMB(올리면 _HOVER, 끄는 동안
// _ACTIVE). 손잡이 폭은 보이는 몫의 비율(최소 max(높이 × 2, 40)px), 넘치지 않으면 길을 숨긴다 — 막대 칸 높이는 남아 이웃 칸(분류 칸)과
// 첫 행이 맞는다(지금 컴포넌트 칸은 height 로 못박혀 길만 숨는다). 길 누름은 손잡이 가운데를 그 자리로 옮기고 그대로 끌기를 잇는다,
// 휠은 큰 쪽 변화량으로 옮긴다, 키는 ← → 80px · PageUp/PageDown 보이는 폭 × 0.8(최소 80) · Home · End. 시작 위치(initialOffsetPx)는 대상
// 요소마다 한 번만 건다 — 같은 요소가 살아 있으면 사용자가 옮겨 둔 자리를 뺏지 않는다(지금 data-capa-initial-scroll-offset 표지).
// `inset` 은 대상 안에서 붙박인(sticky) 앞 칸 폭 — 보이는 몫 · 전체 폭에서 함께 빼 손잡이 비율이 지금 막대(달 칸 상자만 잼)와 같다.
// `passVertical` 을 켜면 세로 휠(Shift 없이 세로 변화가 큰 것)은 막대가 받지 않고 페이지로 넘긴다 — 페이지를 내리는 동안 포인터 밑을 지나는
// 붙은 막대(필요 단축 일정 카드 머리)가 휠을 가두지 않게(UI-PRF-03). 가로 휠 · Shift+휠은 그대로 막대가 받는다.
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type RefObject } from 'react'
import './hscrollbar.css'

/** 지금 tokens.SCROLLBAR_HEIGHT_PX. */
export const SCROLLBAR_PX = 10
/** 지금 render_horizontal_scrollbar 의 기본 aria-label. */
export const MONTH_SCROLL_LABEL = '월별 데이터 가로 스크롤'
const INITIAL_OFFSET_MARK = 'capaInitialScrollOffset'
const KEY_STEP_PX = 80

type Thumb = { width: number; left: number; limit: number; now: number }

/** 대상 상자의 가로 자리를 바꾼다(부품 밖 함수 — 받은 요소를 손대는 곳은 여기 둘뿐). */
function scrollTo(element: HTMLElement, left: number): void {
  element.scrollLeft = left
}

/** 시작 위치를 한 번 건다 — 건 값을 요소에 적어 두어 같은 요소면 다시 걸지 않는다. 걸었으면 참. */
function applyInitial(element: HTMLElement, initial: number, limit: number): boolean {
  if (element.dataset[INITIAL_OFFSET_MARK] === String(initial) || (limit <= 0 && initial > 0)) return false
  element.dataset[INITIAL_OFFSET_MARK] = String(initial)
  element.scrollLeft = Math.min(initial, limit)
  return true
}

/** 막대가 잡는 상자의 id(aria-controls) — 없으면 받은 id 를 단다. */
function controlsOf(element: HTMLElement, fallback: string): string {
  if (!element.id) element.id = fallback
  return element.id
}

/** 손잡이 폭 · 자리(지금 thumbMetrics · render) — 길 폭 · 대상의 보이는 몫 · 전체 폭 · 가로 자리에서. */
export function thumbOf(trackWidth: number, clientWidth: number, scrollWidth: number, scrollLeft: number, height: number, inset = 0): Thumb {
  const limit = Math.max(scrollWidth - clientWidth, 0)
  if (limit <= 0 || trackWidth <= 0) return { width: 0, left: 0, limit, now: 0 }
  const minWidth = Math.max(height * 2, 40)
  const visible = Math.max(clientWidth - inset, 0)
  const content = Math.max(scrollWidth - inset, 1)
  const width = Math.min(trackWidth, Math.max(minWidth, (trackWidth * visible) / content))
  const travel = Math.max(trackWidth - width, 0)
  return { width, left: (travel * scrollLeft) / limit, limit, now: Math.round((100 * scrollLeft) / limit) }
}

export function HScrollbar(props: {
  target: RefObject<HTMLElement | null>
  height?: number
  label?: string
  initialOffsetPx?: number
  inset?: number
  /** 막대 칸 자체의 밖 꼴(왼쪽 들여쓰기 등). */
  style?: CSSProperties
  className?: string
  dataKey?: string
  /** 세로 휠을 페이지로 넘긴다(붙은 막대 — 휠 갇힘 막음). 끄면 지금 막대처럼 세로 휠도 가로로 옮긴다. */
  passVertical?: boolean
}) {
  const height = props.height ?? SCROLLBAR_PX
  const inset = props.inset ?? 0
  // 시작 위치를 주지 않으면(부르는 쪽이 가로 자리를 쥠 — 화면 값 칸) 대상 자리를 건드리지 않는다.
  const initial = props.initialOffsetPx === undefined ? null : Math.max(0, props.initialOffsetPx)
  const track = useRef<HTMLDivElement>(null)
  const [thumb, setThumb] = useState<Thumb>({ width: 0, left: 0, limit: 0, now: 0 })
  const [dragging, setDragging] = useState(false)
  const drag = useRef<{ pointer: number; startX: number; startLeft: number } | null>(null)
  const fallbackId = useId()
  const [controls, setControls] = useState<string | undefined>(undefined)

  const render = useCallback(() => {
    const target = props.target.current
    const rail = track.current
    if (!target || !rail) return
    const limit = Math.max(target.scrollWidth - target.clientWidth, 0)
    // 시작 위치 — 대상 요소에 건 값을 적어 둔다. 그림이 아직 없어 한도가 0 이면 다음 크기 변화에 다시 본다.
    if (initial !== null) applyInitial(target, initial, limit)
    const next = thumbOf(rail.clientWidth, target.clientWidth, target.scrollWidth, target.scrollLeft, height, inset)
    setThumb((before) =>
      before.width === next.width && before.left === next.left && before.limit === next.limit && before.now === next.now ? before : next,
    )
  }, [props.target, height, inset, initial])

  useLayoutEffect(() => {
    render()
  }, [render])

  useEffect(() => {
    const target = props.target.current
    const rail = track.current
    if (!target || !rail) return
    setControls(controlsOf(target, fallbackId))
    target.addEventListener('scroll', render, { passive: true })
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => render())
    observer?.observe(rail)
    observer?.observe(target)
    if (target.firstElementChild) observer?.observe(target.firstElementChild)
    return () => {
      target.removeEventListener('scroll', render)
      observer?.disconnect()
    }
  }, [props.target, render, fallbackId])

  // 휠 — 기본 굴림(세로 문서)을 막아야 해서 수동(passive: false)으로 단다. passVertical 이면 세로 휠은 막지 않고 페이지로 넘긴다.
  const passVertical = Boolean(props.passVertical)
  useEffect(() => {
    const rail = track.current
    if (!rail) return
    const onWheel = (event: WheelEvent) => {
      const target = props.target.current
      if (!target || target.scrollWidth - target.clientWidth <= 0) return
      if (passVertical && !event.shiftKey && Math.abs(event.deltaY) > Math.abs(event.deltaX)) return
      event.preventDefault()
      scrollTo(target, target.scrollLeft + (Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY))
    }
    rail.addEventListener('wheel', onWheel, { passive: false })
    return () => rail.removeEventListener('wheel', onWheel)
  }, [props.target, passVertical])

  const travel = () => {
    const rail = track.current
    return rail ? Math.max(rail.clientWidth - thumb.width, 0) : 0
  }
  const toTrack = (clientX: number) => {
    const target = props.target.current
    const rail = track.current
    if (!target || !rail) return
    const room = travel()
    const next = Math.min(Math.max(clientX - rail.getBoundingClientRect().left - thumb.width / 2, 0), room)
    scrollTo(target, room > 0 ? (thumb.limit * next) / room : 0)
  }

  const hidden = thumb.limit <= 0
  return (
    <div
      className={`capa-hscroll${props.className ? ` ${props.className}` : ''}`}
      style={{ height, ...props.style }}
      data-key={props.dataKey}
    >
      <div
        ref={track}
        className="capa-hscroll-track"
        data-dragging={dragging || undefined}
        role="scrollbar"
        aria-controls={controls}
        aria-orientation="horizontal"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={thumb.now}
        aria-label={props.label ?? MONTH_SCROLL_LABEL}
        tabIndex={0}
        hidden={hidden}
        style={{ height }}
        onPointerDown={(event) => {
          const target = props.target.current
          if (!target || thumb.limit <= 0) return
          event.preventDefault()
          event.currentTarget.focus({ preventScroll: true })
          if (!(event.target as Element).classList.contains('capa-hscroll-thumb')) toTrack(event.clientX)
          drag.current = { pointer: event.pointerId, startX: event.clientX, startLeft: target.scrollLeft }
          event.currentTarget.setPointerCapture?.(event.pointerId)
          setDragging(true)
        }}
        onPointerMove={(event) => {
          const target = props.target.current
          const held = drag.current
          if (!target || !held || held.pointer !== event.pointerId) return
          const room = travel()
          if (room <= 0) return
          scrollTo(target, held.startLeft + ((event.clientX - held.startX) * thumb.limit) / room)
        }}
        onPointerUp={(event) => {
          if (drag.current?.pointer !== event.pointerId) return
          drag.current = null
          setDragging(false)
          if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
        }}
        onPointerCancel={(event) => {
          if (drag.current?.pointer !== event.pointerId) return
          drag.current = null
          setDragging(false)
        }}
        onKeyDown={(event) => {
          const target = props.target.current
          if (!target || thumb.limit <= 0) return
          const page = Math.max(target.clientWidth * 0.8, KEY_STEP_PX)
          const moves: Record<string, number> = {
            ArrowLeft: target.scrollLeft - KEY_STEP_PX,
            ArrowRight: target.scrollLeft + KEY_STEP_PX,
            PageUp: target.scrollLeft - page,
            PageDown: target.scrollLeft + page,
            Home: 0,
            End: thumb.limit,
          }
          const next = moves[event.key]
          if (next === undefined) return
          event.preventDefault()
          scrollTo(target, next)
        }}
      >
        <div className="capa-hscroll-thumb" style={{ width: thumb.width, transform: `translateX(${thumb.left}px)` }} />
      </div>
    </div>
  )
}

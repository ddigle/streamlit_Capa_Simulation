// Purpose: 붙여넣기 창 크기 손잡이(오른쪽 변 · 아래 변 · 오른쪽 아래 모서리)와 크기 기억 — 지금 paste_window(창 폭 · 글 칸 높이)를 이 화면들 제 팝업 안에서 같은 값으로.
// 지금 paste_window.js 와 같은 잣대: 끌면 창 폭(가운데 놓인 창이라 손 이동의 두 배)과 글 칸 높이(손 이동만큼)가 따르고, 손을 떼면 그
// 브라우저 localStorage(「capa-paste-size:paste」 — 같은 꼴 창이 한 크기를 함께 씀, 읽기 · 쓰기 모두 try/catch)에 적는다. 두 번 누르면 기본
// 크기로 돌아가고 기억을 지운다. 모서리는 탭 자리 · 방향키 40px. 폭은 [min(360, 창 − 32), 창 − 32], 글 칸은 [100, 창 높이 − 글 칸 밖 높이].
// 기본 크기 서식은 그 화면 것(기억이 없으면 덮지 않는다). 서버로 보내지 않는 보기 상태다(지금 Components v2 브라우저 전용 보기 상태).
import { useCallback, useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent, type RefObject } from 'react'
import './pasteWindow.css'

export const PASTE_SIZE_STORAGE = 'capa-paste-size:paste'
export const PASTE_HANDLE_LABEL = '창 크기 조절 — 끌거나 방향키로, 두 번 누르면 기본 크기'
const MIN_WIDTH = 360
const MIN_TEXT = 100
const VIEWPORT_GUTTER = 32
// 글 칸 밖 높이의 기본값(글 칸을 잴 수 없을 때) · 글 칸 아래 창 여백과 창 · 화면 사이 틈 · 방향키 한 걸음.
const WINDOW_CHROME = 230
const FORM_BOTTOM_GAP = 32
const KEY_STEP = 40

export type PasteSize = { width: number; text: number }

/** 창 폭 · 글 칸 높이를 화면 안으로(지금 clampSize). `chrome` 은 화면 위 끝부터 글 칸 아래까지 글 칸 밖 높이. */
export function clampSize(size: PasteSize, viewport: { width: number; height: number }, chrome = WINDOW_CHROME): PasteSize {
  const maxWidth = Math.max(MIN_WIDTH, viewport.width - VIEWPORT_GUTTER)
  const maxText = Math.max(MIN_TEXT, viewport.height - chrome)
  const within = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))
  return {
    width: Math.round(within(size.width, Math.min(MIN_WIDTH, maxWidth), maxWidth)),
    text: Math.round(within(size.text, MIN_TEXT, maxText)),
  }
}

/** 끈 만큼의 크기(지금 dragSize) — 폭은 손 이동의 두 배, 글 칸은 손 이동만큼. */
export function dragSize(start: PasteSize, delta: { x: number; y: number }, axes: { x: boolean; y: boolean }): PasteSize {
  return { width: axes.x ? start.width + 2 * delta.x : start.width, text: axes.y ? start.text + delta.y : start.text }
}

export function parseSize(raw: string | null): PasteSize | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<PasteSize> | null
    if (value && Number.isFinite(value.width) && Number.isFinite(value.text)) return { width: value.width as number, text: value.text as number }
  } catch {
    return null
  }
  return null
}

function load(): PasteSize | null {
  try {
    return parseSize(window.localStorage.getItem(PASTE_SIZE_STORAGE))
  } catch {
    return null
  }
}

function save(size: PasteSize | null) {
  try {
    if (size) window.localStorage.setItem(PASTE_SIZE_STORAGE, JSON.stringify(size))
    else window.localStorage.removeItem(PASTE_SIZE_STORAGE)
  } catch {
    // 저장을 못 하면 이 창에서만 유지한다.
  }
}

/** 창(dialog)과 글 칸에 걸 크기 서식 · 손잡이 셋. 창이 열린 동안만 부른다(닫히면 걷혀 다음에 열 때 기억을 다시 읽는다). */
export function usePasteWindow(text: RefObject<HTMLElement | null>, frame?: RefObject<HTMLElement | null>, open = true) {
  // 창을 따로 주지 않으면 글 칸을 품은 dialog 다(부품이 dialog 를 쥔 화면 — 표준 목표 Dialog).
  const frameOf = useCallback((): HTMLElement | null => frame?.current ?? text.current?.closest('dialog') ?? null, [frame, text])
  const [size, setSize] = useState<PasteSize | null>(() => load())
  const drag = useRef<{ x: number; y: number; start: PasteSize; axes: { x: boolean; y: boolean }; moved: PasteSize | null } | null>(null)

  const measured = useCallback((): PasteSize => {
    const box = frameOf()?.getBoundingClientRect()
    const area = text.current?.getBoundingClientRect()
    return { width: box?.width ?? MIN_WIDTH, text: area?.height ?? MIN_TEXT }
  }, [frameOf, text])
  // 화면 위 끝(창이 스크롤된 만큼 되돌린 자리)부터 글 칸 아래 + 틈까지에서 글 칸 높이를 뺀 것 — 지금 outsideText.
  const chrome = useCallback((): number => {
    const area = text.current
    if (!area) return WINDOW_CHROME
    const rect = area.getBoundingClientRect()
    return Math.ceil(rect.top + (frameOf()?.scrollTop ?? 0) + FORM_BOTTOM_GAP)
  }, [frameOf, text])
  const fit = useCallback(
    (wanted: PasteSize): PasteSize => {
      const viewport = { width: window.innerWidth, height: window.innerHeight }
      const width = clampSize(wanted, viewport).width
      return { width, text: clampSize(wanted, viewport, chrome()).text }
    },
    [chrome],
  )
  // 열 때마다 기억 칸을 다시 읽어(다른 화면 붙여넣기 창이 바꾼 크기 · 지운 기억을 따른다 — 지금 창을 열 때 읽는 것과 같다) 화면 안으로
  // 맞춘다(창 크기가 그 사이 바뀌었을 수 있다). 늘 붙어 있는 창(표준 목표)은 open 이 열림을 알린다.
  useEffect(() => {
    if (!open) return
    const held = load()
    setSize(held ? fit(held) : null)
    // 열 때 한 번.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [open])
  useEffect(() => () => document.documentElement.removeAttribute('data-capa-paste-dragging'), [])

  const down = (axes: { x: boolean; y: boolean }) => (event: PointerEvent<HTMLElement>) => {
    if (event.button !== 0) return
    event.preventDefault()
    event.currentTarget.setPointerCapture?.(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, start: measured(), axes, moved: null }
    document.documentElement.setAttribute('data-capa-paste-dragging', '')
  }
  const move = (event: PointerEvent<HTMLElement>) => {
    const held = drag.current
    if (!held) return
    const next = fit(dragSize(held.start, { x: event.clientX - held.x, y: event.clientY - held.y }, held.axes))
    held.moved = next
    setSize(next)
  }
  const up = (event: PointerEvent<HTMLElement>) => {
    const held = drag.current
    if (!held) return
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
    if (held.moved) save(held.moved)
    drag.current = null
    document.documentElement.removeAttribute('data-capa-paste-dragging')
  }
  const reset = () => {
    save(null)
    setSize(null)
  }
  const key = (event: KeyboardEvent<HTMLElement>) => {
    const steps: Record<string, { x: number; y: number }> = {
      ArrowRight: { x: KEY_STEP, y: 0 },
      ArrowLeft: { x: -KEY_STEP, y: 0 },
      ArrowDown: { x: 0, y: KEY_STEP },
      ArrowUp: { x: 0, y: -KEY_STEP },
    }
    const step = steps[event.key]
    if (!step) return
    event.preventDefault()
    const start = measured()
    const next = fit({ width: start.width + step.x, text: start.text + step.y })
    save(next)
    setSize(next)
  }
  const handlers = (axes: { x: boolean; y: boolean }) => ({
    onPointerDown: down(axes),
    onPointerMove: move,
    onPointerUp: up,
    onPointerCancel: up,
    onDoubleClick: reset,
  })
  const handles = (
    <>
      <div className="capa-paste-handle capa-paste-handle-right" data-capa-paste-handle="right" {...handlers({ x: true, y: false })} />
      <div className="capa-paste-handle capa-paste-handle-bottom" data-capa-paste-handle="bottom" {...handlers({ x: false, y: true })} />
      <button
        type="button"
        className="capa-paste-handle capa-paste-handle-corner"
        data-capa-paste-handle="corner"
        aria-label={PASTE_HANDLE_LABEL}
        title={PASTE_HANDLE_LABEL}
        onKeyDown={key}
        {...handlers({ x: true, y: true })}
      />
    </>
  )
  // 기억한 크기만 덮는다 — 없으면 그 화면 기본 서식 그대로(지금 unpaint).
  const dialogStyle: CSSProperties | undefined = size
    ? { width: `min(${size.width}px, calc(100vw - ${VIEWPORT_GUTTER}px))`, maxWidth: `calc(100vw - ${VIEWPORT_GUTTER}px)` }
    : undefined
  const textStyle: CSSProperties | undefined = size ? { height: size.text } : undefined
  return { handles, dialogStyle, textStyle, size }
}

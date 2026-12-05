// Purpose: 「엑셀·CSV로 한꺼번에」 팝업 크기 조절 손잡이 · 크기 기억 — 지금 paste_window(창 오른쪽 아래 손잡이 · 오른 변 · 아래 변).
// 끌면 창 폭과 글 칸 높이가 따르고(창은 가운데라 폭은 손 이동의 두 배, 글 칸은 손 이동만큼), 놓으면 이 브라우저 저장소(capa-paste-size:<칸>)에
// 기억해 다음에 연 창이 그 크기로 선다. 모서리 손잡이에 초점을 두면 방향키로 40px 씩, 두 번 누르면 기본 크기로 돌아간다. 폭은 360px 와
// 창 폭 − 32px 사이, 글 칸은 100px 와 「창 높이 − 글 칸 밖 높이」 사이로 잡는다(지금 clampSize). 서버로 보내지 않는다(보기 상태).
import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { createPortal } from 'react-dom'
import './pasteResize.css'

export const PASTE_SIZE_PREFIX = 'capa-paste-size:'
export const PASTE_HANDLE_LABEL = '창 크기 조절 — 끌거나 방향키로, 두 번 누르면 기본 크기'
const MIN_WIDTH = 360
const MIN_TEXT = 100
const VIEWPORT_GUTTER = 32
const WINDOW_CHROME = 230
const FORM_BOTTOM_GAP = 32
const KEY_STEP = 40

export type PasteSize = { width: number; text: number }

/** 지금 paste_window clampSize — 폭은 [min(360, 창 − 32), 창 − 32], 글 칸은 [100, 창 높이 − chrome]. */
export function clampSize(size: PasteSize, screen: { width: number; height: number }, chrome = WINDOW_CHROME): PasteSize {
  const maxWidth = Math.max(MIN_WIDTH, screen.width - VIEWPORT_GUTTER)
  const maxText = Math.max(MIN_TEXT, screen.height - chrome)
  const within = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))
  return { width: Math.round(within(size.width, Math.min(MIN_WIDTH, maxWidth), maxWidth)), text: Math.round(within(size.text, MIN_TEXT, maxText)) }
}

/** 지금 dragSize — 창은 가운데 놓여 양쪽으로 넓어지므로 손 이동의 두 배가 폭, 글 칸은 손 이동만큼. */
export function dragSize(start: PasteSize, delta: { x: number; y: number }, axes: { x: boolean; y: boolean }): PasteSize {
  return { width: axes.x ? start.width + 2 * delta.x : start.width, text: axes.y ? start.text + delta.y : start.text }
}

export function parseSize(raw: string | null): PasteSize | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<PasteSize>
    if (typeof value.width === 'number' && Number.isFinite(value.width) && typeof value.text === 'number' && Number.isFinite(value.text)) {
      return { width: value.width, text: value.text }
    }
  } catch {
    return null
  }
  return null
}

function load(key: string): PasteSize | null {
  try {
    return parseSize(window.localStorage.getItem(key))
  } catch {
    return null
  }
}

function save(key: string, size: PasteSize | null): void {
  try {
    if (size) window.localStorage.setItem(key, JSON.stringify(size))
    else window.localStorage.removeItem(key)
  } catch {
    // 저장을 못 하면 이 창에서만 유지한다.
  }
}

type Axes = { x: boolean; y: boolean }

function viewport(): { width: number; height: number } {
  return { width: window.innerWidth, height: window.innerHeight }
}
const HANDLES: [string, Axes][] = [
  ['right', { x: true, y: false }],
  ['bottom', { x: false, y: true }],
  ['corner', { x: true, y: true }],
]

/** 손잡이 셋 — `area` 는 창 안 글 칸(textarea). 창(<dialog>) 안에 붙어 창이 닫히면 함께 걷힌다. */
export function PasteResize(props: { sizeKey: string; area: () => HTMLTextAreaElement | null }) {
  const anchor = useRef<HTMLSpanElement | null>(null)
  // 손잡이를 붙일 창(<dialog>) — 그리기 자리로만 쓰고, 크기는 host() 로 그때그때 찾아 고친다.
  const [target, setTarget] = useState<HTMLDialogElement | null>(null)
  const attach = useCallback((node: HTMLSpanElement | null) => {
    anchor.current = node
    setTarget(node?.closest('dialog') ?? null)
  }, [])
  const storageKey = PASTE_SIZE_PREFIX + props.sizeKey
  const { area } = props
  const base = useRef<string | null>(null)
  const drag = useRef<{ x: number; y: number; start: PasteSize; size: PasteSize | null; axes: Axes } | null>(null)

  const host = useCallback((): HTMLDialogElement | null => anchor.current?.closest('dialog') ?? null, [])
  const measured = useCallback((): PasteSize => {
    const text = area()
    return { width: host()?.getBoundingClientRect().width ?? MIN_WIDTH, text: text?.getBoundingClientRect().height ?? MIN_TEXT }
  }, [area, host])
  // 화면 위 끝부터 글 칸 아래까지 글 칸 밖 높이(지금 outsideText — 창 스크롤만큼 되돌림).
  const outside = useCallback((): number => {
    const text = area()
    const dialog = host()
    if (!text || !dialog) return WINDOW_CHROME
    const rect = text.getBoundingClientRect()
    return Math.ceil(rect.bottom + dialog.scrollTop - rect.height + FORM_BOTTOM_GAP)
  }, [area, host])
  const paint = useCallback(
    (size: PasteSize): PasteSize => {
      const dialog = host()
      if (!dialog) return size
      if (base.current === null) base.current = dialog.style.width
      // 폭을 먼저 입힌다 — 폭에 따라 작업 줄이 접혀 글 칸 밖 높이가 달라진다.
      dialog.style.width = `min(${clampSize(size, viewport()).width}px, calc(100vw - ${VIEWPORT_GUTTER}px))`
      const fitted = clampSize(size, viewport(), outside())
      dialog.style.setProperty('--eq-paste-text-h', `${fitted.text}px`)
      dialog.setAttribute('data-paste-sized', '')
      return fitted
    },
    [host, outside],
  )
  // 창 크기를 걷는다 — 닫힌 뒤(이 칸이 걷힌 뒤)에도 <dialog> 는 남으므로 그 창을 받아 되돌린다(host() 는 그때 이미 비었을 수 있음).
  const unpaint = useCallback(
    (dialog: HTMLDialogElement | null = host()) => {
      if (!dialog) return
      if (base.current !== null) dialog.style.width = base.current
      dialog.style.removeProperty('--eq-paste-text-h')
      dialog.removeAttribute('data-paste-sized')
    },
    [host],
  )

  // 창이 선 뒤(손잡이 자리를 찾은 뒤) 기억한 크기를 입히고, 창이 닫히면(이 칸이 걷히면) 기본 크기로 되돌린다.
  useEffect(() => {
    if (!target) return
    const remembered = load(storageKey)
    if (remembered) paint(remembered)
    return () => unpaint(target)
  }, [target, storageKey, paint, unpaint])

  const down = (axes: Axes) => (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return
    event.preventDefault()
    event.currentTarget.setPointerCapture?.(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, start: measured(), size: null, axes }
    document.documentElement.setAttribute('data-capa-paste-dragging', '')
  }
  const move = (event: PointerEvent<HTMLDivElement>) => {
    const held = drag.current
    if (!held) return
    held.size = paint(dragSize(held.start, { x: event.clientX - held.x, y: event.clientY - held.y }, held.axes))
  }
  const up = (event: PointerEvent<HTMLDivElement>) => {
    const held = drag.current
    if (!held) return
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
    if (held.size) save(storageKey, held.size)
    drag.current = null
    document.documentElement.removeAttribute('data-capa-paste-dragging')
  }
  const reset = () => {
    save(storageKey, null)
    unpaint()
  }
  const key = (event: KeyboardEvent<HTMLDivElement>) => {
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
    save(storageKey, paint({ width: start.width + step.x, text: start.text + step.y }))
  }

  return (
    <span ref={attach} className="eq-paste-anchor" aria-hidden="true">
      {target
        ? createPortal(
            <>
              {HANDLES.map(([name, axes]) => (
                <div
                  key={name}
                  className={`capa-paste-handle capa-paste-handle-${name}`}
                  data-capa-paste-handle={name}
                  onPointerDown={down(axes)}
                  onPointerMove={move}
                  onPointerUp={up}
                  onPointerCancel={up}
                  onDoubleClick={reset}
                  {...(name === 'corner'
                    ? { tabIndex: 0, role: 'button', 'aria-label': PASTE_HANDLE_LABEL, title: PASTE_HANDLE_LABEL, onKeyDown: key }
                    : {})}
                />
              ))}
            </>,
            target,
          )
        : null}
    </span>
  )
}

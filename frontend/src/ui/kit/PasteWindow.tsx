// Purpose: 공용 붙여넣기 창(규격 K1 paste) — 다섯 붙여넣기 · 양식 창이 쓰는 한 부품: 제목 옆 작업 줄(왼쪽 「적용」 · 그 오른쪽 「양식 다운로드」), 글 칸, 창 크기 손잡이 한 꼴 · 크기 기억.
// 창 상자 · 여닫기는 공용 팝업 부품(Dialog kind paste) 그대로다. 손잡이 셋(오른쪽 변 · 아래 변 · 오른쪽 아래 모서리)은 끌거나(모서리는 Tab ·
// 방향키 40px) 두 번 눌러 기본 크기로 — 셈 · 기억은 pasteSize.ts 한 벌. 글 칸은 창 안 첫 <textarea> 다.
import { useEffect, useRef, type KeyboardEvent, type PointerEvent, type ReactNode, type RefObject } from 'react'
import { DialogBox, type LegacyLook } from './Dialog.tsx'
import { dragSize, loadSize, PASTE_HANDLE_LABEL, PASTE_KEY_STEP, pasteSizer, saveSize, type Axes, type PasteSize } from './pasteSize.ts'
import './paste.css'

const DRAGGING = 'data-capa-paste-dragging'

/** 손잡이 셋 — 창이 선 뒤 기억한 크기를 입히고, 창이 닫히면(손잡이가 걷히면) 기본 크기로 되돌린다. */
function PasteHandles(props: { dialog: RefObject<HTMLDialogElement | null>; sizeKey: string; last?: string | undefined }) {
  const { dialog, sizeKey, last } = props
  const drag = useRef<{ x: number; y: number; start: PasteSize; size: PasteSize | null; axes: Axes } | null>(null)
  const sizer = () => (dialog.current ? pasteSizer(dialog.current, last) : null)
  useEffect(() => {
    const host = dialog.current
    // 기억한 크기는 창이 열린 뒤(모달로 선 다음 그림)에 입힌다 — 닫힌 창에서는 글 칸 밖 높이를 잴 수 없다.
    const frame = window.requestAnimationFrame(() => {
      if (!host) return
      const remembered = loadSize(sizeKey)
      if (remembered) pasteSizer(host, last).paint(remembered)
    })
    return () => {
      window.cancelAnimationFrame(frame)
      if (host) pasteSizer(host, last).unpaint()
      document.documentElement.removeAttribute(DRAGGING)
    }
  }, [dialog, sizeKey, last])

  const down = (axes: Axes) => (event: PointerEvent<HTMLElement>) => {
    const it = sizer()
    if (event.button !== 0 || !it) return
    event.preventDefault()
    event.currentTarget.setPointerCapture?.(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, start: it.measured(), size: null, axes }
    document.documentElement.setAttribute(DRAGGING, '')
  }
  const move = (event: PointerEvent<HTMLElement>) => {
    const held = drag.current
    const it = sizer()
    if (!held || !it) return
    held.size = it.paint(dragSize(held.start, { x: event.clientX - held.x, y: event.clientY - held.y }, held.axes))
  }
  const up = (event: PointerEvent<HTMLElement>) => {
    const held = drag.current
    if (!held) return
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId)
    if (held.size) saveSize(sizeKey, held.size)
    drag.current = null
    document.documentElement.removeAttribute(DRAGGING)
  }
  const reset = () => {
    saveSize(sizeKey, null)
    sizer()?.unpaint()
  }
  const key = (event: KeyboardEvent<HTMLElement>) => {
    const steps: Record<string, { x: number; y: number }> = {
      ArrowRight: { x: PASTE_KEY_STEP, y: 0 },
      ArrowLeft: { x: -PASTE_KEY_STEP, y: 0 },
      ArrowDown: { x: 0, y: PASTE_KEY_STEP },
      ArrowUp: { x: 0, y: -PASTE_KEY_STEP },
    }
    const step = steps[event.key]
    const it = sizer()
    if (!step || !it) return
    event.preventDefault()
    const start = it.measured()
    saveSize(sizeKey, it.paint({ width: start.width + step.x, text: start.text + step.y }))
  }
  const handlers = (axes: Axes) => ({ onPointerDown: down(axes), onPointerMove: move, onPointerUp: up, onPointerCancel: up, onDoubleClick: reset })
  return (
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
}

type PasteBase = {
  title: string
  icon?: string | null | undefined
  onClose: () => void
  /** 제목 옆 작업 줄 — 왼쪽 「적용」(주) · 그 오른쪽 「양식 다운로드」. */
  actions?: ReactNode
  children: ReactNode
  open?: boolean | undefined
  /** 크기 기억 칸(capa-paste-size:<칸>) — 같은 꼴 창이 한 크기를 함께 쓴다. */
  sizeKey?: string | undefined
  /** 글 칸 밖 높이를 잴 때 글 칸 아래 마지막 칸(확인 체크 등). */
  last?: string | undefined
  name?: string | undefined
  testId?: string | undefined
}
/** 옮기는 동안만 — 옛 겉과 함께만 여는 탈출구(그 자리 지금 폭 · 옛 크기 표지 · 닫기 이름). */
type PasteLegacy = { look: LegacyLook; width?: string | undefined; dataSize?: string | undefined; closeLabel?: string | undefined }
type PasteKit = { look?: 'kit' | undefined } & { [K in Exclude<keyof PasteLegacy, 'look'>]?: never }
export type PasteWindowProps = PasteBase & (PasteKit | PasteLegacy)

export function PasteWindow(props: PasteWindowProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const open = props.open ?? true
  return (
    <DialogBox
      look={props.look}
      kind="paste"
      size="lg"
      open={open}
      title={props.title}
      icon={props.icon}
      onClose={props.onClose}
      actions={props.actions}
      name={props.name}
      testId={props.testId}
      width={props.width}
      dataSize={props.dataSize}
      closeLabel={props.closeLabel}
      dialogRef={dialog}
      tail={open ? <PasteHandles dialog={dialog} sizeKey={props.sizeKey ?? 'paste'} last={props.last} /> : null}
    >
      {props.children}
    </DialogBox>
  )
}

// Purpose: 팝업(<dialog> 모달)과 팝오버의 여닫기 · 초점 거동 한 벌 — 지금 st.dialog · st.popover 에서 잰 그대로(결정 9 · 시험 빌드 틈 T11).
// 팝업: 열면 초점이 팝업 칸 자신에 서고(브라우저 기본은 첫 단추), Tab · Shift+Tab 은 팝업 안에서만 돌고(브라우저 기본은 한 번 창 밖으로
// 나간다), Esc · 바깥(가림막) 누름 · × 로 닫히며, 닫으면 연 자리로 초점이 돌아간다 — 팝업이 닫히지 않고 통째로 걷혀도 같다.
// 팝오버: 바깥 누름 · Esc 로 닫히고, Esc 면 안에 있던 초점이 연 단추로 돌아간다(바깥 누름은 누른 곳에 초점을 둔다 — 브라우저 기본).
// 여닫기는 부르는 쪽이 쥔다 — 이 파일은 브라우저 <dialog> 를 열고 닫고 초점만 옮긴다. 읽기 표 · Space 층 표 전체 화면(표를 싼 <dialog>)은
// openInPlace · closeInPlace — 열면 팝업 칸, 닫으면 「전체 화면」 단추로(shell-17 fullscreen-trap (나)). 편집 표 전체 화면은 표로 가는 지금 꼴(예외).
import { useEffect, useRef, type KeyboardEvent, type MouseEvent, type RefObject } from 'react'
import './modal.css'

const openers = new WeakMap<HTMLDialogElement, HTMLElement>()

/** 연 자리로 초점을 돌린다 — 초점이 팝업 안 · 팝업 칸이거나 어디에도 없을 때만(사용자가 다른 곳에 둔 초점은 그대로). */
export function restoreFocus(dialog: HTMLDialogElement): void {
  const opener = openers.get(dialog)
  openers.delete(dialog)
  if (!opener || !opener.isConnected) return
  const active = document.activeElement
  if (active === null || active === document.body || dialog.contains(active)) opener.focus({ preventScroll: true })
}

/** 모달로 연다 — 연 자리를 적고 팝업 칸 자신에 초점을 둔다. 어느 길로 닫히든(Esc · 가림막 · close()) 연 자리로 돌아간다. */
export function openModal(dialog: HTMLDialogElement): void {
  if (dialog.open) return
  const active = document.activeElement
  if (active instanceof HTMLElement && active !== document.body && !dialog.contains(active)) openers.set(dialog, active)
  if (!dialog.hasAttribute('tabindex')) dialog.tabIndex = -1
  dialog.showModal?.()
  dialog.focus({ preventScroll: true })
  dialog.addEventListener('close', () => restoreFocus(dialog), { once: true })
}

/**
 * 제자리 전체 화면(shell-17) — 표를 싼 <dialog>(여는 「전체 화면」 단추가 그 안에 있음)를 모달로 열고 팝업 칸 자신에 초점을 둔다(가둠은
 * showModal 의 바깥 inert 그대로). 닫기는 closeInPlace.
 */
export function openInPlace(dialog: HTMLDialogElement): void {
  if (dialog.open) return
  if (!dialog.hasAttribute('tabindex')) dialog.tabIndex = -1
  dialog.showModal?.()
  dialog.focus({ preventScroll: true })
}

/** 제자리 전체 화면을 닫고 초점을 연 단추(「전체 화면」)로 돌린다 — 단추가 없으면 문서에 둔다(shell-17). */
export function closeInPlace(dialog: HTMLDialogElement, back: HTMLElement | null): void {
  if (dialog.open) dialog.close?.()
  if (back?.isConnected) back.focus({ preventScroll: true })
}

/** 닫는다 — 연 자리로 초점. */
export function closeModal(dialog: HTMLDialogElement): void {
  if (dialog.open) dialog.close?.()
  restoreFocus(dialog)
}

const FOCUSABLE =
  'a[href], area[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), summary, iframe, [contenteditable="true"], [tabindex]'

/** 팝업 안 Tab 자리(차례대로) — 숨은 것 · tabindex -1 · 같은 이름 라디오의 고르지 않은 것 · 안쪽 다른 팝업은 뺀다. */
function stops(dialog: HTMLDialogElement): HTMLElement[] {
  return [...dialog.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((node) => {
    if (node.tabIndex < 0 || node.closest('dialog') !== dialog || node.getClientRects().length === 0) return false
    if (node instanceof HTMLInputElement && node.type === 'radio' && !node.checked && node.name) {
      const group = dialog.querySelectorAll<HTMLInputElement>(`input[type="radio"][name="${CSS.escape(node.name)}"]`)
      return ![...group].some((radio) => radio.checked)
    }
    return true
  })
}

/** Tab · Shift+Tab 을 팝업 안에서 돌린다(끝에서 처음으로, 처음 · 팝업 칸에서 끝으로). */
export function keepTabInside(event: KeyboardEvent<HTMLDialogElement>): void {
  if (event.key !== 'Tab' || event.defaultPrevented) return
  const dialog = event.currentTarget
  if (!(event.target instanceof Element) || event.target.closest('dialog') !== dialog) return
  const list = stops(dialog)
  const first = list[0]
  const last = list[list.length - 1]
  if (!first || !last) {
    event.preventDefault()
    return
  }
  const active = document.activeElement
  if (event.shiftKey && (active === first || active === dialog)) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus()
  }
}

// 가림막에서 누르기 시작한 팝업 — 안에서 누른 채 가림막으로 끌어 뗀 누름(글 고르기 끌기)은 닫지 않는다(지금 st.dialog 잰 값).
const pressedOnBackdrop = new WeakSet<HTMLDialogElement>()

function onBackdrop(dialog: HTMLDialogElement, event: MouseEvent<HTMLDialogElement>): boolean {
  if (event.target !== dialog) return false
  const box = dialog.getBoundingClientRect()
  const sized = box.width > 0 || box.height > 0
  return !(sized && event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom)
}

/** 누름이 가림막에서 시작했는지 적는다. */
export function notePress(event: MouseEvent<HTMLDialogElement>): void {
  const dialog = event.currentTarget
  if (onBackdrop(dialog, event)) pressedOnBackdrop.add(dialog)
  else pressedOnBackdrop.delete(dialog)
}

/** 가림막에서 누르고 가림막에서 뗀 누름이면 닫는다 — 모달 <dialog> 는 가림막 누름도 자신이 받는다. 팝업 상자 안(여백 포함)에서
 *  누르거나 뗀 누름은 닫지 않는다. 닫기는 브라우저 close() 라 부르는 쪽 onClose 가 Esc 와 같이 받는다. */
export function closeOnBackdrop(event: MouseEvent<HTMLDialogElement>): void {
  const dialog = event.currentTarget
  const began = pressedOnBackdrop.has(dialog)
  pressedOnBackdrop.delete(dialog)
  if (began && onBackdrop(dialog, event) && dialog.open) dialog.close?.()
}

/** <dialog> 에 펼쳐 다는 손잡이 — 가림막 누름 · Tab 돌리기 · 팝업 칸 초점 자리. */
export const MODAL_PROPS = { tabIndex: -1, onMouseDown: notePress, onClick: closeOnBackdrop, onKeyDown: keepTabInside } as const

/** 모달 팝업 — `open` 을 따라 열고 닫는다(연 자리 초점 · 팝업 칸 초점). 통째로 걷혀도(열린 채 걷힘) 연 자리로 초점이 돌아간다.
 *  `ref` 를 <dialog> 에 달고 `MODAL_PROPS` 를 펼친다. */
export function useModal(open: boolean): RefObject<HTMLDialogElement | null> {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open) openModal(dialog)
    else closeModal(dialog)
  }, [open])
  useEffect(() => {
    const dialog = ref.current
    return () => {
      if (dialog) closeModal(dialog)
    }
  }, [])
  return ref
}

/** 팝오버 닫기 — 열린 동안 바깥 누름(mousedown) · Esc 로 닫고, Esc 면 상자 안에 있던 초점을 연 단추로 돌린다(지금 st.popover). */
export function usePopoverDismiss(
  open: boolean,
  close: () => void,
  box: RefObject<HTMLElement | null>,
  toggle: RefObject<HTMLElement | null>,
): void {
  useEffect(() => {
    if (!open) return
    const onDown = (event: globalThis.MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) close()
    }
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return
      const active = document.activeElement
      const inside = active === null || active === document.body || Boolean(box.current?.contains(active))
      close()
      if (inside) toggle.current?.focus()
    }
    document.addEventListener('mousedown', onDown)
    window.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      window.removeEventListener('keydown', onKey)
    }
  }, [open, close, box, toggle])
}

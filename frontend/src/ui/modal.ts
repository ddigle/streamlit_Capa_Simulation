// Purpose: 팝업(<dialog> 모달)과 팝오버의 여닫기 · 초점 거동 한 벌 — 지금 st.dialog · st.popover 에서 잰 그대로(결정 9 · 시험 빌드 틈 T11).
// 팝업: 열면 초점이 팝업 칸 자신에 서고(브라우저 기본은 첫 단추), Tab · Shift+Tab 은 팝업 안에서만 돌고(브라우저 기본은 한 번 창 밖으로
// 나간다), Esc · 바깥(가림막) 누름 · × 로 닫히며, 닫으면 연 자리로 초점이 돌아간다 — 팝업이 닫히지 않고 통째로 걷혀도 같다.
// 눌러 둔 Esc 의 되풀이 keydown 으로는 닫히지 않는다(지금 st.dialog).
// 팝오버: 바깥 누름 · Esc 로 닫히고, Esc 면 안에 있던 초점이 연 단추로 돌아간다(바깥 누름은 누른 곳에 초점을 둔다 — 브라우저 기본).
// 판을 닫은 Esc 는 키를 막아(지금 st.popover — defaultPrevented) 둘레 팝업(<dialog>)의 닫기 요청으로 번지지 않는다 — 판이 위에 뜬
// 팝업 뒤에 있으면 막지 않아 그 팝업이 받는다. 판은 늘 하나만 연다 — 판을 열면 다른 판이 닫힌다(판 안에서 연 판은 바깥 판을 둔다).
// 판 끝 Tab 은 맞댄 지금 판 꼴을 따른다(PopoverTab) — st.popover 는 끝 칸에 남고(팝업 안이면 팝업 첫 칸으로), st.dataframe 칸 보이기 ·
// 숨기기 판은 돈다.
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

/** 초점 둘 곳을 잃었나 — 쥔 요소가 걷히거나 잠겨 문서에 떨어졌거나, 닫힌 팝업 칸에 남았다. */
export function focusLost(): boolean {
  const held = document.activeElement
  return held === null || held === document.body || (held instanceof HTMLDialogElement && !held.open)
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

/** `root` 안 Tab 자리(차례대로) — 숨은 것 · tabindex -1 · 같은 이름 라디오의 고르지 않은 것 · `owned` 가 아닌 것은 뺀다. */
function stopsIn(root: HTMLElement, owned: (node: HTMLElement) => boolean): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((node) => {
    if (node.tabIndex < 0 || !owned(node) || node.getClientRects().length === 0) return false
    if (node instanceof HTMLInputElement && node.type === 'radio' && !node.checked && node.name) {
      const group = root.querySelectorAll<HTMLInputElement>(`input[type="radio"][name="${CSS.escape(node.name)}"]`)
      return ![...group].some((radio) => radio.checked)
    }
    return true
  })
}

/** 팝업 안 Tab 자리 — 안쪽 다른 팝업은 뺀다. */
function stops(dialog: HTMLDialogElement): HTMLElement[] {
  return stopsIn(dialog, (node) => node.closest('dialog') === dialog)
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

/** 칸을 품은 가장 가까운 열린 <dialog> — 닫힌 채 표를 싸 둔 전체 화면 <dialog>(읽기 표 · 편집 표 · Space 층 표)는 건너뛴다. */
function openDialogOf(target: EventTarget | null): HTMLDialogElement | null {
  let at = target instanceof Element ? target.closest('dialog') : null
  while (at && !at.open) at = at.parentElement?.closest('dialog') ?? null
  return at
}

/** 팝업 키 — 눌러 둔 Esc 의 되풀이(repeat) keydown 은 막는다. 첫 Esc 가 판을 닫거나 찾기 글을 지운 뒤 되풀이가 팝업 닫기 요청(cancel)이
 *  되어 팝업까지 닫히지 않게 한다(지금 st.dialog 는 눌러 둔 Esc 에 남는다 — esc-review). 첫 Esc 는 브라우저에 둔다. 그 밖은 Tab 돌리기.
 *  되풀이 막음은 이 팝업이 가장 가까운 열린 <dialog> 일 때만이다 — 팝업 안에서 연 전체 화면 표(제 <dialog>)의 Esc 는 그 표 몫으로 둔다. */
export function modalKeyDown(event: KeyboardEvent<HTMLDialogElement>): void {
  if (event.key === 'Escape' && event.repeat && openDialogOf(event.target) === event.currentTarget) {
    event.preventDefault()
    return
  }
  keepTabInside(event)
}

/** <dialog> 에 펼쳐 다는 손잡이 — 가림막 누름 · 팝업 키(되풀이 Esc 막음 · Tab 돌리기) · 팝업 칸 초점 자리. */
export const MODAL_PROPS = { tabIndex: -1, onMouseDown: notePress, onClick: closeOnBackdrop, onKeyDown: modalKeyDown } as const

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

/**
 * 팝오버 판 끝 Tab — 맞댄 지금 판 꼴(두 앱 장면 pop-build).
 * - 'hold' 지금 st.popover: 끝 칸 너머 Tab 은 판 아래 화면으로 가지 않고 초점이 끝 칸에 남는다. 판이 열린 팝업 안이면 팝업 첫 칸으로
 *   간다(지금 st.dialog 안 st.popover). 어느 쪽이든 판은 열린 채다. 지금 앱의 「끝 칸에 남음」 은 문서 밖으로 나간 초점을 120ms 뒤
 *   되돌리는 껍데기(alert_center.js returnDialogFocus)라 천천히 누를 때만 남고, 빨리 · 눌러 둔 채면 문서 첫 칸으로 간다 — 새 화면은
 *   누름 간격과 상관없이 늘 남긴다. 첫 칸 앞 Shift+Tab 은 브라우저 차례대로 판 밖이다(지금도 판 밖 — 판을 닫지 않음).
 * - 'cycle' 지금 st.dataframe · st.data_editor 칸 보이기 · 숨기기 판: 끝 칸 너머 Tab 은 첫 칸으로, 첫 칸 앞 Shift+Tab 은 끝 칸으로
 *   돈다. 겉이 같은 편집 표 「열 n개 숨김」 판도 같은 걸음이다(맞댈 지금 판은 없음 — 열 때 판 자체 초점도 같음, 보드 MB-KEYS 가).
 * - 'free' 브라우저 차례 그대로 — 맞댈 지금 판이 없는 손 팝오버(편집 표 「단축키」 판 — Tab 자리가 없다).
 */
export type PopoverTab = 'hold' | 'cycle' | 'free'

/** 팝오버 판 안 Tab 자리 — 상자 안 연 단추 뒤 칸(안쪽 다른 팝업 칸은 뺀다). */
function popoverStops(box: HTMLElement, toggle: HTMLElement | null): HTMLElement[] {
  const home = box.closest('dialog')
  return stopsIn(box, (node) => {
    if (node === toggle || node.closest('dialog') !== home) return false
    return !toggle || Boolean(toggle.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)
  })
}

/** 판 안 칸에서 판 끝을 넘는 Tab 을 `tab` 꼴로 받는다 — 연 단추 · 판 밖 초점 · 이미 막은 Tab 은 브라우저에 둔다. cycle 은 판 자체에
 *  선 초점(열 때 판에 초점을 두는 읽기 표 · Space 층 표 · 편집 표 막대 칸 판 · 편집 표 「열 n개 숨김」 판 — ui/DataTable usePickMenu)의 Tab 도 판 안 첫 칸 · 끝 칸으로 받는다. */
function popoverTab(event: globalThis.KeyboardEvent, tab: PopoverTab, box: HTMLElement | null, toggle: HTMLElement | null): void {
  if (tab === 'free' || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return
  const active = document.activeElement
  if (!box || !(active instanceof HTMLElement) || active === toggle || !box.contains(active)) return
  const list = popoverStops(box, toggle)
  const first = list[0]
  const last = list[list.length - 1]
  if (!first || !last) return
  if (!event.shiftKey && active === last) {
    event.preventDefault()
    if (tab === 'cycle') first.focus()
    else {
      const dialog = box.closest('dialog')
      if (dialog?.open) stops(dialog)[0]?.focus()
    }
  } else if (event.shiftKey && active === first && tab === 'cycle') {
    event.preventDefault()
    last.focus()
  } else if (tab === 'cycle' && !list.includes(active)) {
    // 판 자체(칸이 아닌 곳 — 열 때 초점이 서는 판 칸)에서 Tab 은 첫 칸, Shift+Tab 은 끝 칸 — 판 밖으로 나가지 않는다(지금 st.dataframe 칸 판).
    event.preventDefault()
    ;(event.shiftKey ? last : first).focus()
  }
}

// 팝오버 손잡이가 판을 닫으며 막은 Esc — 판이 여럿 열려 있어도 한 Esc 로 모두 닫는다(판 안 다른 손잡이가 먼저 막은 Esc 는 건드리지 않는다).
const dismissedEscapes = new WeakSet<Event>()

// 열린 판 — 판을 열면 다른 판을 닫는다(지금 st.popover 는 둘째 판을 열면 첫째가 닫혀 늘 하나만 — 보드 D7-KEYS ⑤). 여는 판을 품은
// 바깥 판(판 안에서 연 판)과 여는 판이 품은 판은 그대로 둔다. 여는 판이 품은 판이 장부에 먼저 있는 때는 바깥 · 안 판을 연 채 숨었던
// 화면(<Activity hidden>)이 다시 보일 때다 — 효과가 안 판부터 다시 돌아 바깥 판이 열리기 전에 안 판이 장부에 든다.
type OpenPopover = { box: RefObject<HTMLElement | null>; close: RefObject<() => void> }
const openPopovers = new Set<OpenPopover>()

/** 판이 위에 뜬 다른 팝업 뒤에 있나 — Esc 를 받은 칸의 가장 가까운 열린 <dialog> 가 판을 품지 않는다(판을 연 채 판 밖 단추로 연 팝업).
 *  닫힌 채 표를 싸 둔 <dialog> 는 건너뛴다(openDialogOf). */
function behindDialog(box: HTMLElement | null, target: EventTarget | null): boolean {
  const at = openDialogOf(target)
  return Boolean(box && at && !at.contains(box))
}

/** 팝오버 닫기 — 열린 동안 바깥 누름(mousedown) · Esc 로 닫고, Esc 면 상자 안에 있던 초점을 연 단추로 돌린다(지금 st.popover).
 *  판을 닫은 Esc 는 키를 막는다(지금 st.popover — defaultPrevented). 막지 않으면 판이 팝업(<dialog>) 안일 때 브라우저가 그 팝업에
 *  닫기 요청(cancel)을 보낸다 — 팝업 쪽 onCancel 로 막아도 Chrome 은 막은 cancel 을 거듭 받지 않아(cancelable=false 로 옴) 둘째나
 *  셋째 Esc 에 팝업까지 닫힌다(두 앱 장면 esc-build · esc-review — 가용설비 Cut-off 「표 보기」).
 *  판이 위에 뜬 팝업 뒤에 있으면(판을 연 채 판 밖 단추로 팝업을 열었다) 그 Esc 는 팝업 몫이다 — 판은 닫되 키는 막지 않아 팝업이
 *  첫 Esc 에 닫힌다(지금 앱은 팝업이 뜨며 판이 걷혀 첫 Esc 가 팝업을 닫는다).
 *  판 끝 Tab 은 `tab` 꼴(기본 지금 st.popover — PopoverTab). */
export function usePopoverDismiss(
  open: boolean,
  close: () => void,
  box: RefObject<HTMLElement | null>,
  toggle: RefObject<HTMLElement | null>,
  tab: PopoverTab = 'hold',
): void {
  useEffect(() => {
    if (!open) return
    const onDown = (event: globalThis.MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) close()
    }
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Tab') {
        popoverTab(event, tab, box.current, toggle.current)
        return
      }
      if (event.key !== 'Escape' || (event.defaultPrevented && !dismissedEscapes.has(event))) return
      if (!behindDialog(box.current, event.target)) {
        event.preventDefault()
        dismissedEscapes.add(event)
      }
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
  }, [open, close, box, toggle, tab])
  // 늘 하나만 — 열릴 때 한 번 다른 판을 닫는다(닫기 함수가 그림마다 새로 와도 열림이 바뀔 때만). 바깥 누름 없이 키보드로 둘째 단추에
  // 가 열어도 첫째가 닫힌다.
  const closeRef = useRef(close)
  useEffect(() => {
    closeRef.current = close
  }, [close])
  useEffect(() => {
    if (!open) return
    const mine: OpenPopover = { box, close: closeRef }
    for (const other of [...openPopovers]) {
      const here = box.current
      const there = other.box.current
      if (here && there && (there.contains(here) || here.contains(there))) continue
      other.close.current()
    }
    openPopovers.add(mine)
    return () => {
      openPopovers.delete(mine)
    }
  }, [open, box])
}

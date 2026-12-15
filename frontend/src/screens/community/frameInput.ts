// Purpose: 커뮤니티 게임 창(같은 출처 iframe) 입력 다리 — 창 안의 F8 · 누름은 곧바로, Esc 는 게임이 쓰지 않았을 때만 한 바퀴 뒤 바깥 문서에 다시 내고(바깥 틀 단축키 · 떠 있는 판 닫기가 듣게), 폼 · 판이 걷히면 초점을 게임으로 돌린다.
// 창 안 사건은 바깥 문서로 오르지 않고, 게임 키는 창 문서가 받으므로 바깥 틀이 창 문서를 듣는다(모듈 창 입력 다리와 같은 길 — ModuleWindows).

/** 게임 창에서 바깥 틀로 넘기는 키 — Alarm 단축키(F8) · 떠 있는 판 닫기(Esc). 같은 출처 창 안 사건은 바깥 문서로 오르지 않는다. */
export const FORWARDED_KEYS: ReadonlySet<string> = new Set(['F8', 'Escape'])

/**
 * 게임 창 문서의 키 · 누름을 바깥 문서에 다시 낸다(바깥 틀의 F8 · 판 밖 누름 · Esc 가 듣게) — 창 문서가 다시 읽히면 새 문서로 옮긴다.
 * 붙잡기 단계라 게임보다 먼저 듣는다. 그래서 Esc 는 한 바퀴 뒤에 보고, 게임이 자기 판을 닫는 데 썼으면(preventDefault) 내지 않는다 —
 * 게임 판을 닫는 Esc 가 바깥에 떠 있는 판까지 닫지 않게. 걸린 Esc 는 창 문서를 놓을 때 버린다.
 */
export function forwardFrameInput(frame: HTMLIFrameElement): () => void {
  const outer = frame.ownerDocument
  let doc: Document | null = null
  const pending = new Set<ReturnType<typeof setTimeout>>()
  const forward = (event: KeyboardEvent) => {
    const { key, code, ctrlKey, altKey, metaKey, shiftKey, repeat } = event
    outer.dispatchEvent(new KeyboardEvent('keydown', { key, code, ctrlKey, altKey, metaKey, shiftKey, repeat, bubbles: true, cancelable: true }))
  }
  const onKey = (event: KeyboardEvent) => {
    if (!FORWARDED_KEYS.has(event.key)) return
    if (event.key !== 'Escape') {
      forward(event)
      return
    }
    const timer = setTimeout(() => {
      pending.delete(timer)
      if (!event.defaultPrevented) forward(event)
    }, 0)
    pending.add(timer)
  }
  const onDown = () => {
    const Pointer = outer.defaultView?.PointerEvent ?? MouseEvent
    outer.dispatchEvent(new Pointer('pointerdown', { bubbles: true, cancelable: true }))
  }
  const detach = () => {
    doc?.removeEventListener('keydown', onKey, true)
    doc?.removeEventListener('pointerdown', onDown, true)
    doc = null
    for (const timer of pending) clearTimeout(timer)
    pending.clear()
  }
  const attach = () => {
    detach()
    doc = frame.contentDocument
    doc?.addEventListener('keydown', onKey, true)
    doc?.addEventListener('pointerdown', onDown, true)
  }
  frame.addEventListener('load', attach)
  attach()
  return () => {
    frame.removeEventListener('load', attach)
    detach()
  }
}

/** 게임 창에 초점을 돌린다(키가 게임에 닿게) — 창 문서가 아직이면 창만. */
export function focusFrame(frame: HTMLIFrameElement | null): void {
  if (!frame) return
  try {
    frame.contentWindow?.focus()
    frame.contentDocument?.getElementById('cv')?.focus({ preventScroll: true })
  } catch {
    // 창이 떠나는 중.
  }
}

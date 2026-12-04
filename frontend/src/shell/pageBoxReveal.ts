// Purpose: 화면 조작 상자(Space 현황 「Space 도면」)가 사이드바 바닥 앱 정보 카드에 걸린 채 서면 사이드바를 그만큼 굴려 보인다(지금 page_box_reveal).
// 지금 앱 결정(2026-11-07 「Space 도면 상자가 바닥 카드에 걸린 채 서면 사이드바를 그만큼 올린다」 · 설계 규칙 UI-PRF-03 예외) 그대로다.
// 한 화면의 공간 때문에 그룹 접힘 · 상자 차례를 달리하지 않고(UI-CON-03) 사이드바가 스스로 굴린다. 상자의 줄 수가 달라진
// 때(없던 상자가 섬 — 화면 진입 · 돌아옴 — 이나 가정 설비 시나리오로 줄이 늚)만 상자가 다 보일 만큼 굴리고, 줄 수가 그대로인
// 때 · 상자 안 여닫기에서는 움직이지 않아 사람이 보던 스크롤 자리가 남는다. 카드에 걸리지 않으면 움직이지 않고, 위로는 굴리지
// 않으며, 접은 사이드바는 건드리지 않는다(펼칠 때 다시 잰다). 줄이 차는 동안 자리가 흔들리므로 처음 잰 뒤 SETTLE_MS 간격으로
// SETTLE_LOOKS 번 더 재고, 그 사이 사람이 사이드바에 손을 대면(휠 · 터치 · 누름 · 키) 멈춘다.

/** 상자와 카드 윗선 · 사이드바 윗선 사이에 남기는 틈(지금 REVEAL_GAP_PX). */
export const REVEAL_GAP_PX = 8
/** 첫 재기 뒤 다시 재는 간격 · 사이드바가 펼쳐진 뒤 재는 때(지금 SETTLE_MS). */
export const SETTLE_MS = 600
/** 첫 재기 뒤 다시 재는 횟수(지금 SETTLE_LOOKS). */
export const SETTLE_LOOKS = 3

const INPUTS = ['wheel', 'touchmove', 'pointerdown', 'keydown'] as const
const BOX = '.capa-sidebar-page-box > .capa-page-box'
const CARD = '.capa-credits'
const SHELL = '.capa-shell'

/** 굴릴 양 — 상자 아래가 카드 윗선 위면 0, 아니면 아래가 카드 위 틈만큼 오를 때까지(상자가 창보다 크면 위가 사이드바 윗선 아래
 *  틈에 설 때까지). 위로는 굴리지 않는다(지금 page_box_reveal 의 revealScroll 그대로). */
export function revealScroll(boxTop: number, boxBottom: number, viewTop: number, viewBottom: number, gap: number): number {
  if (boxBottom <= viewBottom) return 0
  return Math.max(0, Math.min(boxBottom + gap - viewBottom, boxTop - viewTop - gap))
}

/** 상자의 줄 수 — 상자 칸(제목 줄 · 화면이 꽂은 칸)과 그 바로 안 줄을 센다(지금 상자 칸의 자식 수). 상자가 없으면 0. */
export function pageBoxRows(box: Element | null): number {
  if (!box) return 0
  let count = 0
  for (const child of Array.from(box.children)) count += 1 + child.children.length
  return count
}

function shown(element: Element): boolean {
  return element.getClientRects().length > 0
}

/** 사이드바가 접혔나 — 넓은 창은 display: none(칸 없음), 좁은 창은 화면 밖으로 밀어 둔 서랍. */
function folded(side: HTMLElement): boolean {
  if (!shown(side)) return true
  const rect = side.getBoundingClientRect()
  return rect.width === 0 || rect.right <= 0
}

/** 사이드바(`side` — 굴리는 칸)에 상자 보이기를 건다. 떼는 함수를 돌려준다. */
export function watchPageBox(side: HTMLElement): () => void {
  let seen = 0
  let touched = false
  let frame = 0
  const timers = new Set<number>()
  const later = (run: () => void, ms: number) => {
    const id = window.setTimeout(() => {
      timers.delete(id)
      run()
    }, ms)
    timers.add(id)
  }
  // 숨은 화면의 상자(Activity — display: none)는 세지 않는다 — 지금 보이는 화면의 상자 하나.
  const visibleBox = (): HTMLElement | null =>
    Array.from(side.querySelectorAll<HTMLElement>(BOX)).find((element) => shown(element)) ?? null

  const reveal = (box: HTMLElement): boolean => {
    if (folded(side)) return false
    const card = side.querySelector(CARD)
    const area = side.getBoundingClientRect()
    const rect = box.getBoundingClientRect()
    const bottom = card && shown(card) ? card.getBoundingClientRect().top : area.bottom
    const moved = revealScroll(rect.top, rect.bottom, area.top, bottom, REVEAL_GAP_PX)
    if (moved > 0) side.scrollTop += moved
    return true
  }

  const settle = (box: HTMLElement, looks: number) => {
    later(() => {
      if (!box.isConnected || touched) return
      if (!reveal(box)) seen = 0
      else if (looks > 1) settle(box, looks - 1)
    }, SETTLE_MS)
  }

  const check = () => {
    const box = visibleBox()
    const count = pageBoxRows(box)
    if (count === seen) return
    // 접힌 사이드바에 선 상자는 세지 않아 펼칠 때 다시 잰다.
    if (box && !reveal(box)) return
    seen = count
    if (!box) return
    // 화면을 연 누름(사이드바 링크)은 상자가 서기 전 입력이라 재기를 멈추지 않는다.
    touched = false
    settle(box, SETTLE_LOOKS)
  }

  const next = () => {
    window.cancelAnimationFrame(frame)
    frame = window.requestAnimationFrame(check)
  }

  const slot = side.querySelector('.capa-sidebar-page-box') ?? side
  const observer = new MutationObserver(next)
  observer.observe(slot, { subtree: true, childList: true, attributes: true, attributeFilter: ['style', 'hidden'] })
  // 사이드바가 펼쳐지면(넓은 창 접기 · 좁은 창 서랍) 폭 · 자리가 다 돌아온 뒤에 잰다.
  const shell = side.closest(SHELL)
  const opened = new MutationObserver(() => later(next, SETTLE_MS))
  if (shell) opened.observe(shell, { attributes: true, attributeFilter: ['data-sidebar'] })

  const onInput = (event: Event) => {
    const target = event.target
    if (target instanceof Node && side.contains(target)) touched = true
  }
  for (const name of INPUTS) side.ownerDocument.addEventListener(name, onInput, { capture: true, passive: true })
  next()

  return () => {
    observer.disconnect()
    opened.disconnect()
    window.cancelAnimationFrame(frame)
    for (const id of timers) window.clearTimeout(id)
    timers.clear()
    for (const name of INPUTS) side.ownerDocument.removeEventListener(name, onInput, { capture: true })
  }
}

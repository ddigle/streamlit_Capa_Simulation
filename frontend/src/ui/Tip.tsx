// Purpose: 풍선 한 부품 — 물음표 ⓘ(help=) · 단추 까닭 · 칩 풍선 · 표 부품 잠긴 단추 · HOME 공정 타일 · 3D 큰 지도 그림 값이 함께 쓰는 시계 · 자리 · 모습.
// 마우스는 앱 전체 지연 하나(--capa-tip-delay — 지금 앱 tip_delay 1초) 뒤에 뜬다(설계 규칙 UI-NAV-04). 키보드 초점(:focus-visible —
// Tab 으로 닿음)은 기다리지 않고 곧바로 뜨고(개편 kbd-tip (가)), 누른 초점은 0.2초 이르게(0.8초 — 지금 Streamlit 풍선이 초점이면 JS 지연
// 없이 글 상자를 세우고 CSS 나머지만 기다림 · UI-NAV-04 예외 · 6-44 ①) 뜬다. 꺼진 단추는 지금처럼 감싼 칸이 Tab 을 받는다.
// 마우스를 떼면 0.3초 뒤 닫히고(Streamlit closeDelay), 초점을 잃거나 Esc 면 곧바로 닫힌다. 한 번에 하나만 뜬다 — 다른 표지에 마우스가
// 들어오면 닫힘을 기다리던 앞 풍선은 곧바로 걷힌다. 이어 가기(개편 shell-14 — 레퍼런스 값 0.3초 · 검수 전): 공용 풍선이 떠 있거나
// 닫힌 지(떼면 0.3초 뒤 닫힘 · Esc · 초점 잃음 · 다른 풍선) 0.3초 안에 다른 표지에 마우스를 올리면 기다리지 않고 곧바로 뜬다 — 처음
// 지나가는 마우스는 그대로 1초다. 줄 끝 ⓘ(Help · 필요 단축 ⓘ — press)는 누르거나 Enter · Space 면 곧바로 열려 고정된다(개편 shell-09):
// 마우스가 떠나도 남고 Esc · 바깥 누름 · 다시 누름 · 초점을 잃음(Tab 으로 떠남)에 닫힌다 — 고정한 풍선의 Esc 는 풍선만 닫고 멈춰
// 둘레 팝업(HOME 공정 필터 팝업 · 팝오버)은 남고, 표지가 굴려져 창 밖으로 나가면 닫힌다. 꺼진 단추 까닭 · 칩은 고정하지 않는다
// (누른 초점 0.8초 그대로). 기다리는 동안 풍선은
// hidden 이다(보이지 않고 화면 확인의 「풍선 0」 셈에도 들지 않는다). 풍선 글은 마우스를 받지 않는다(지금 앱 app_header — 곁 칸을 막지 않게).
// 자리는 창에 고정 — 표지 위 10px(ⓘ 는 오른쪽 끝을 ⓘ 오른쪽 끝에 맞춤 — 지금 위젯 · 캡션 help 풍선 잰 값, 왼쪽으로 넘치면 왼쪽 끝 맞춤,
// 단추 · 칩은 가운데), 위에 자리가 없으면 아래, 창 가장자리 안으로 당긴다.
// 모은 두 갈래(표 부품 잠긴 단추 'grid' · HOME 공정 타일 'tile' — 따로 지었던 풍선)는 시계만 이 부품을 쓰고 꼴 · 자리 · 여는 길은 지금
// 그대로다: 마우스는 앱 전체 지연 뒤 · 떼면 곧바로 닫힘 · Esc · 한 번에 하나 · 이어 가기와 무관, 'grid' 는 키보드 초점이면 곧바로(지금
// :focus-visible — 누른 초점은 열지 않음), 'tile' 은 초점과 무관(마우스만). 상자 꼴 · 자리는 부르는 쪽 CSS 가 맡는다(TipBubble className).
// 그림 값 갈래 'plot'(3D 큰 지도 — 마우스를 따라 옮기는 풍선)은 'tile' 과 같은 길이다 — 그림에 처음 들 때만 앱 전체 지연을 기다리고, 그 안에서
// 옮기는 동안은 열린 채(글 · 자리는 부르는 쪽이 바꿈), 떠나면 곧바로 닫힌다(UI-NAV-04 그림 값 풍선).
import { useEffect, useId, useLayoutEffect, useRef, useState, type FocusEvent, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import { Icon } from './Icon.tsx'
import { Markdown } from './Markdown.tsx'
import './tip.css'

/** 앱 전체 풍선 지연을 못 읽을 때의 값 — 지금 앱 `tip_delay.TIP_DELAY_MS` 와 같다(tests/test_web_tip_delay.py 가 맞댄다). */
export const TIP_DELAY_FALLBACK_MS = 1000
/** 초점은 이만큼 이르게 뜬다 — 지금 Streamlit 도움말 풍선의 JS 지연(`tip_delay.STREAMLIT_TIP_OPEN_MS`). */
export const TIP_FOCUS_LEAD_MS = 200
/** 마우스를 뗀 뒤 닫히기까지 — Streamlit 1.63 풍선 closeDelay(지금 앱 잰 값 0.32 ~ 0.33초). */
export const TIP_CLOSE_MS = 300
/** 표지와 풍선 사이 — Streamlit 풍선 offset(지금 앱 잰 틈 10.3 ~ 10.4px). */
export const TIP_GAP_PX = 10
/** 이어 가기 창 — 공용 풍선이 닫힌 뒤 이 안에 다른 표지에 마우스를 올리면 곧바로 뜬다(떠 있는 동안도 곧바로 — Radix skipDelayDuration
 *  300 · 12-04 레퍼런스 흡수 「이어 가기 지연」). */
export const TIP_CHAIN_MS = 300
/** 창 가장자리에서 당겨 두는 틈. */
const EDGE_PX = 8
const TIP_VARIABLE = '--capa-tip-delay'

/** 앱 전체 풍선 지연(ms) — 뿌리의 `--capa-tip-delay` 를 읽고, 못 읽으면 1초. */
export function tipDelayMs(): number {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(TIP_VARIABLE).trim()
  const value = parseFloat(raw)
  if (!Number.isFinite(value) || value < 0) return TIP_DELAY_FALLBACK_MS
  return raw.endsWith('ms') ? value : raw.endsWith('s') ? value * 1000 : TIP_DELAY_FALLBACK_MS
}

// 마지막 입력이 키보드인가 — 키보드 초점과 누른 초점을 가른다. 브라우저 :focus-visible 은 글 칸을 누를 때도 서므로 마지막 입력(키 ·
// 누름)과 함께 본다. 아무 입력 전은 키보드로 친다(브라우저도 입력 전 초점에는 :focus-visible 을 세운다). 단축키 조합(Ctrl · Alt ·
// Meta)은 입력 갈래를 바꾸지 않는다.
let keyboardLast = true
if (typeof document !== 'undefined') {
  document.addEventListener(
    'keydown',
    (event) => {
      if (!event.metaKey && !event.altKey && !event.ctrlKey) keyboardLast = true
    },
    true,
  )
  const pressed = () => {
    keyboardLast = false
  }
  document.addEventListener('pointerdown', pressed, true)
  document.addEventListener('mousedown', pressed, true)
}

/** 키보드로 닿은 초점인가 — 마지막 입력이 키보드이고 초점 받은 요소가 :focus-visible 이다(못 재는 브라우저는 마지막 입력만). */
function keyboardFocus(target: EventTarget): boolean {
  if (!keyboardLast || !(target instanceof Element)) return false
  try {
    return target.matches(':focus-visible')
  } catch {
    return true
  }
}

// 한 번에 하나 — 새 풍선이 뜨면 앞 풍선을 닫는다(Streamlit 풍선과 같다).
let closeShown: (() => void) | null = null
// 공용 풍선이 마지막으로 닫힌 시각 — 이어 가기 창을 잰다(Date — 시험의 가짜 시계가 함께 간다).
let lastClosedAt = Number.NEGATIVE_INFINITY

/** 다른 표지에 마우스가 들어옴 — 이어 가는가(앞 풍선이 떠 있거나, 닫힌 지 TIP_CHAIN_MS 안)를 가리고, 떠 있던 앞 풍선은 곧바로
 *  걷는다(다른 표지에 올리면 앞 풍선이 곧바로 사라진다 — 지금 Streamlit 풍선과 같음). */
function enterOther(own: () => void): boolean {
  const lingering = closeShown !== null && closeShown !== own
  if (lingering) closeShown?.()
  return lingering || Date.now() - lastClosedAt <= TIP_CHAIN_MS
}

// 'start' 는 왼쪽 끝을 표지 왼쪽 끝에(표 머리 풍선), 'end' 는 오른쪽 끝을 표지 오른쪽 끝에(ⓘ — 지금 Streamlit help 풍선 TOP_RIGHT), 'center' 는 가운데.
type Align = 'start' | 'end' | 'center'

/** 풍선 갈래 — 'help'(공용: ⓘ · 단추 까닭 · 팝오버 · 칩 · 화면 손 풍선), 'grid'(표 부품 잠긴 단추 — 지금 grid.js tipWrap),
 *  'tile'(HOME 공정 타일 — 지금 process_picker 제 풍선), 'plot'(그림 값 — 3D 큰 지도). 모은 셋의 여는 길은 머리말 그대로. */
export type TipKind = 'help' | 'grid' | 'tile' | 'plot'

/** 풍선 하나의 시계 · 표지 — 부품마다 한 번 지어 같은 것을 쓴다(회차마다 새로 짓지 않아 「한 번에 하나」 를 가를 수 있다). */
class TipClock {
  anchor: HTMLElement | null = null
  private openTimer: number | null = null
  private openDue = Number.POSITIVE_INFINITY
  private closeTimer: number | null = null
  private shown = false
  // 모은 갈래('grid' · 'tile') 몫 — 마우스가 표지 위에 있는가 · 키보드 초점으로 연 채인가(지금 :hover · :focus-visible 이 따로 연다).
  private hovering = false
  private held = false
  // 누름으로 고정한 채인가(줄 끝 ⓘ).
  private pinned = false
  private readonly report: (open: boolean, pinned: boolean) => void
  /** 공용 갈래('help')만 한 번에 하나 · 이어 가기 · Esc 에 든다. */
  readonly shared: boolean

  constructor(report: (open: boolean, pinned: boolean) => void, kind: TipKind) {
    this.report = report
    this.shared = kind === 'help'
  }

  private clearOpen() {
    if (this.openTimer !== null) window.clearTimeout(this.openTimer)
    this.openTimer = null
    this.openDue = Number.POSITIVE_INFINITY
  }

  private clearClose() {
    if (this.closeTimer !== null) window.clearTimeout(this.closeTimer)
    this.closeTimer = null
  }

  readonly hide = () => this.close()

  /** 닫는다 — 떠 있던 공용 풍선이 닫힌 때(뗀 뒤 0.3초 · Esc · 초점 잃음 · 다른 풍선)가 이어 가기 창의 시작이다. */
  private close() {
    if (this.shared && this.shown) lastClosedAt = Date.now()
    this.clearOpen()
    this.clearClose()
    if (closeShown === this.hide) closeShown = null
    this.shown = false
    this.held = false
    this.pinned = false
    this.report(false, false)
  }

  private readonly show = () => {
    this.openTimer = null
    this.openDue = Number.POSITIVE_INFINITY
    if (this.shared) {
      if (closeShown && closeShown !== this.hide) closeShown()
      closeShown = this.hide
    }
    this.shown = true
    this.report(true, this.pinned)
  }

  /** `ms` 뒤에 띄운다(0 이면 곧바로) — 늦게 뜨는 쪽이 이미 걸린 이른 쪽을 밀어내지 않는다(마우스 1초를 건 뒤 누른 초점은 0.8초로 당긴다). */
  schedule(ms: number, target: HTMLElement) {
    this.anchor = target
    this.clearClose()
    if (this.shown) return
    if (ms <= 0) {
      this.clearOpen()
      this.show()
      return
    }
    const due = performance.now() + ms
    if (due >= this.openDue) return
    this.clearOpen()
    this.openDue = due
    this.openTimer = window.setTimeout(this.show, ms)
  }

  /** 누름(줄 끝 ⓘ) — 고정한 채면 닫고, 아니면 곧바로 열어 고정한다(떠 있던 것도 고정). */
  press(target: HTMLElement) {
    if (this.pinned) {
      this.close()
      return
    }
    this.pinned = true
    this.anchor = target
    this.clearClose()
    this.clearOpen()
    if (this.shown) this.report(true, true)
    else this.show()
  }

  /** 모은 갈래 — 마우스가 들어옴(앱 전체 지연 뒤). */
  hover(ms: number, target: HTMLElement) {
    this.hovering = true
    this.schedule(ms, target)
  }

  /** 모은 갈래 — 키보드 초점으로 곧바로 열고 초점이 남은 동안 마우스가 떠나도 둔다. */
  hold(target: HTMLElement) {
    this.held = true
    this.schedule(0, target)
  }

  /** 모은 갈래 — 초점을 잃음: 키보드로 연 몫만 걷고, 마우스가 아직 위에 있으면 둔다. */
  release() {
    if (!this.held) return
    this.held = false
    if (!this.hovering) this.close()
  }

  /** 마우스가 떠남 — 기다리던 것은 걷고, 뜬 것은 0.3초 뒤 닫는다(닫힌 때가 이어 가기 창의 시작). 모은 갈래는 곧바로 닫는다(지금
   *  :hover 꼴) — 키보드 초점으로 연 채면 둔다. */
  leave() {
    this.hovering = false
    this.clearOpen()
    if (!this.shown || this.held || this.pinned) return
    if (!this.shared) {
      this.close()
      return
    }
    this.clearClose()
    this.closeTimer = window.setTimeout(() => this.close(), TIP_CLOSE_MS)
  }
}

export type Tip = {
  id: string
  open: boolean
  /** 누름으로 고정한 채(줄 끝 ⓘ). */
  pinned: boolean
  align: Align
  clock: TipClock
  /** 표지(또는 표지를 감싼 칸)에 펼쳐 단다 — 마우스 · 초점 · Esc. */
  handlers: {
    onPointerEnter: (event: PointerEvent<HTMLElement>) => void
    onPointerLeave: (event: PointerEvent<HTMLElement>) => void
    onFocus: (event: FocusEvent<HTMLElement>) => void
    onBlur: (event: FocusEvent<HTMLElement>) => void
    onKeyDown: (event: KeyboardEvent<HTMLElement>) => void
  }
  hide: () => void
  /** 누름 — 줄 끝 ⓘ 만 단다(표지의 누름 · Enter · Space). 공용 `handlers` 에는 넣지 않는다(부르는 쪽 누름 처리를 덮지 않게). */
  press: (target: HTMLElement) => void
}

/** 풍선 상태 — 표지에 `handlers` 를 달고 `TipBubble` 을 표지 곁(형제)에 둔다. `align` 은 ⓘ 표지가 'end', 단추 · 칩이 'center'.
 *  `kind` 는 모은 갈래('grid' · 'tile' — 머리말)에만 준다. */
export function useTip(align: Align = 'center', options: { kind?: TipKind } = {}): Tip {
  const kind = options.kind ?? 'help'
  const id = useId()
  const [state, setState] = useState({ open: false, pinned: false })
  const [clock] = useState(
    () => new TipClock((open, pinned) => setState((prev) => (prev.open === open && prev.pinned === pinned ? prev : { open, pinned })), kind),
  )
  const { open, pinned } = state

  useEffect(() => clock.hide, [clock])
  // 뜬 동안 Esc 는 어디서 눌러도 닫는다(Streamlit 풍선 — 문서 keydown). 모은 갈래는 지금 :hover 꼴이라 Esc 와 무관하다.
  useEffect(() => {
    if (!open || !clock.shared) return
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Escape') clock.hide()
    }
    document.addEventListener('keydown', onKey, true)
    return () => document.removeEventListener('keydown', onKey, true)
  }, [open, clock])
  // 고정한 동안 Esc 는 풍선만 닫고 멈춘다 — 둘레 팝업(HOME 공정 필터 팝업 · 팝오버 · 머리 칩 판)이 같은 Esc 로 닫혀 초안을 잃지 않게
  // 창 잡기 단계에서 문서 · 팝업 듣기보다 먼저 받고 브라우저 <dialog> 기본 닫기도 막는다. 고정하지 않은 풍선은 위 그대로 Esc 를 흘린다.
  useEffect(() => {
    if (!pinned) return
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape') return
      event.preventDefault()
      event.stopPropagation()
      // 멈춘 Esc 는 문서의 입력 갈래 듣기에 닿지 않으므로 여기서 적는다.
      keyboardLast = true
      clock.hide()
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [pinned, clock])
  // 고정한 동안 표지 밖을 누르면 닫는다(표지를 다시 누르는 것은 press 가 받는다).
  useEffect(() => {
    if (!pinned) return
    const onDown = (event: globalThis.PointerEvent) => {
      const anchor = clock.anchor
      if (anchor && event.target instanceof Node && anchor.contains(event.target)) return
      clock.hide()
    }
    document.addEventListener('pointerdown', onDown, true)
    return () => document.removeEventListener('pointerdown', onDown, true)
  }, [pinned, clock])

  return {
    id,
    open,
    pinned,
    align,
    clock,
    hide: clock.hide,
    press: (target) => clock.press(target),
    handlers: {
      onPointerEnter: (event) => {
        if (event.pointerType === 'touch') return
        if (!clock.shared) {
          clock.hover(tipDelayMs(), event.currentTarget)
          return
        }
        clock.schedule(enterOther(clock.hide) ? 0 : tipDelayMs(), event.currentTarget)
      },
      onPointerLeave: (event) => {
        if (event.pointerType !== 'touch') clock.leave()
      },
      // 키보드 초점은 곧바로, 누른 초점은 0.8초(감싼 칸이 받으면 초점 받은 것은 안의 요소 — event.target 으로 가른다).
      onFocus: (event) => {
        const keyboard = keyboardFocus(event.target)
        if (clock.shared) clock.schedule(keyboard ? 0 : Math.max(0, tipDelayMs() - TIP_FOCUS_LEAD_MS), event.currentTarget)
        else if (kind === 'grid' && keyboard) clock.hold(event.currentTarget)
      },
      onBlur: (event) => {
        // 감싼 칸 안에서 옮긴 초점은 잃은 것이 아니다.
        if (event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget)) return
        if (clock.shared) clock.hide()
        else clock.release()
      },
      onKeyDown: (event) => {
        if (clock.shared && event.key === 'Escape') clock.hide()
      },
    },
  }
}

/** 표지가 보일 수 있는 사각 — 창 안이고, 가장 가까운 스크롤 조상(overflow auto · scroll)이 있으면 그 사각 안. 화면 칸이 굴러 표지가 칸 위
 *  머리 띠(머리 · 탭 줄) 밑으로 들어가면 창 안이어도 칸 사각 밖이라 가려진 것이다. 창에 붙박은 조상(position fixed — 팝업 · 모달 창)을
 *  넘어서는 찾지 않는다(그 밖 스크롤 상자는 붙박은 것을 자르지 않음). 크기를 재지 못한 조상(크기 0)은 보지 않는다. */
function visibleBox(target: HTMLElement): { top: number; right: number; bottom: number; left: number } {
  const box = { top: 0, right: window.innerWidth, bottom: window.innerHeight, left: 0 }
  for (let node = target.parentElement; node && node !== document.body && node !== document.documentElement; node = node.parentElement) {
    const style = getComputedStyle(node)
    if (/(auto|scroll|overlay)/.test(`${style.overflow} ${style.overflowX} ${style.overflowY}`)) {
      const r = node.getBoundingClientRect()
      if (r.width === 0 && r.height === 0) break
      return { top: Math.max(box.top, r.top), right: Math.min(box.right, r.right), bottom: Math.min(box.bottom, r.bottom), left: Math.max(box.left, r.left) }
    }
    if (style.position === 'fixed') break
  }
  return box
}

/** 창에 고정한 풍선 상자를 표지 곁에 둔다 — 표지 위 10px(ⓘ 는 오른쪽 끝 맞춤 · 넘치면 왼쪽 끝), 위에 자리가 없으면 아래, 창 가장자리 안. */
function placeBubble(bubble: HTMLElement, target: HTMLElement, align: Align): void {
  const a = target.getBoundingClientRect()
  const b = bubble.getBoundingClientRect()
  let wanted = align === 'start' ? a.left : align === 'end' ? a.right - b.width : a.left + a.width / 2 - b.width / 2
  // 오른쪽 끝 맞춤이 창 왼쪽으로 넘치면 왼쪽 끝 맞춤으로 뒤집는다(지금 help 풍선 — 산출 결과 「계산 밖 n공정」 ⓘ 554.9 ↔ 풍선 555 ~ 1134).
  if (align === 'end' && wanted < EDGE_PX) wanted = a.left
  const left = Math.max(EDGE_PX, Math.min(wanted, window.innerWidth - b.width - EDGE_PX))
  const above = a.top - TIP_GAP_PX - b.height
  const top = above >= EDGE_PX || a.bottom + TIP_GAP_PX + b.height > window.innerHeight ? above : a.bottom + TIP_GAP_PX
  bubble.style.top = `${Math.max(EDGE_PX, top)}px`
  bubble.style.left = `${left}px`
}

/** 풍선 상자 — 뜬 동안만 보인다. `markdown` 이면 글을 Markdown 으로 그리고(help= 글) 뜬 동안만 짓는다 — 아니면 맨 글을 늘 두고
 *  숨겨(읽기 도구가 aria-describedby 로 읽는다) 뜰 때 보인다. 자리는 그리기 전(레이아웃 효과)에 재어 상자에 바로 적는다.
 *  `className` 을 주면 그 꼴 · 자리를 부르는 쪽 CSS 가 맡는다(모은 갈래 — 표지 안에 붙은 상자, 창 고정 자리를 재지 않는다).
 *  `children` 을 주면 맨 글 대신 그것을 그린다(판정 글자처럼 글 속에 작은 부품이 드는 풍선 — 읽는 글은 그 내용 그대로). */
export function TipBubble(props: { tip: Tip; text: string; markdown?: boolean | undefined; className?: string | undefined; children?: ReactNode }) {
  const { open, pinned, clock, align } = props.tip
  const placed = props.className === undefined
  const box = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => {
    const bubble = box.current
    const target = clock.anchor
    if (!placed || !open || !bubble || !target) return
    placeBubble(bubble, target, align)
    bubble.setAttribute('data-placed', '')
    return () => bubble.removeAttribute('data-placed')
  }, [placed, open, clock, align])
  // 고정한 풍선은 오래 남으므로 굴리거나 창을 바꾸면 표지를 따라 다시 잰다(마우스 풍선은 그 사이 떠남으로 닫힌다 — 그대로). 표지가
  // 보일 수 있는 사각(창 · 가장 가까운 스크롤 조상) 밖으로 다 나가면 닫는다 — 창 가장자리 안으로 당긴 풍선이 표지 없이 가장자리에 붙어
  // 남거나, 칸 위 머리 띠 밑에 가려진 표지 대신 본문을 가린 채 남지 않게.
  useEffect(() => {
    if (!placed || !open || !pinned) return
    const follow = () => {
      const target = clock.anchor
      if (!box.current || !target) return
      const a = target.getBoundingClientRect()
      const view = visibleBox(target)
      if (a.bottom < view.top || a.top > view.bottom || a.right < view.left || a.left > view.right) {
        clock.hide()
        return
      }
      placeBubble(box.current, target, align)
    }
    window.addEventListener('scroll', follow, { capture: true, passive: true })
    window.addEventListener('resize', follow)
    return () => {
      window.removeEventListener('scroll', follow, { capture: true })
      window.removeEventListener('resize', follow)
    }
  }, [placed, open, pinned, clock, align])
  if (props.markdown && !open) return null
  return (
    <span ref={box} className={props.className ?? 'capa-tip'} role="tooltip" id={props.tip.id} hidden={!open}>
      {props.markdown ? <Markdown text={props.text} /> : (props.children ?? props.text)}
    </span>
  )
}

/** 풍선(help=) — 물음표 표지. 마우스를 1초 올리거나 키보드 초점(곧바로) · 누른 초점(0.8초)을 두면 글이 서고, 누르거나 Enter · Space 면
 *  곧바로 열려 고정된다(Esc · 바깥 누름 · 다시 누름 · Tab 으로 떠남에 닫힘). 표지는 초점을 받는 단추다.
 *  `markdown` 이 거짓이면 글을 맨 글로 싣는다(부르는 쪽이 서버 글을 그대로 넘기는 자리). `buttonClassName` 은 표지 단추 꼴
 *  (기본 st-help — 화면이 제 ⓘ 자리 · 크기를 지키며 풍선만 이 부품으로 쓸 때). */
export function Help(props: {
  text: string | null | undefined
  label?: string | undefined
  markdown?: boolean | undefined
  className?: string | undefined
  buttonClassName?: string | undefined
}) {
  // 지금 위젯 · 캡션 help ⓘ 풍선은 오른쪽 끝을 ⓘ 오른쪽 끝에 맞추고 넘치면 창 가장자리(두 앱 잰 값 — 표준 목표 ⓘ 697.6 ~ 711.6 ↔
  // 풍선 32 ~ 712, VOC 1394.5 ~ 1408.5 ↔ 983 ~ 1409, 공정 상세 744.6 ~ 758.6 ↔ 79 ~ 759).
  const tip = useTip('end')
  if (!props.text) return null
  const markdown = props.markdown ?? true
  const button = (
    <button
      type="button"
      className={props.buttonClassName ?? 'st-help'}
      aria-label={props.label ?? '도움말'}
      aria-describedby={markdown && !tip.open ? undefined : tip.id}
      data-help=""
      {...tip.handlers}
      onClick={(event) => tip.press(event.currentTarget)}
    >
      <Icon name="help" />
    </button>
  )
  const bubble = <TipBubble tip={tip} text={props.text} markdown={markdown} />
  if (!props.className) {
    return (
      <>
        {button}
        {bubble}
      </>
    )
  }
  return (
    <span className={props.className}>
      {button}
      {bubble}
    </span>
  )
}

/** 표지 곁에 풍선을 다는 감싼 칸 — 잠긴 단추처럼 표지가 마우스 · 초점을 받지 못하는 자리에서 칸이 받는다(UI-INP-07).
 *  `focusable` 이면 칸이 Tab 차례에 들어 키보드로도 까닭 풍선을 연다(안의 단추가 진짜 disabled 라 초점을 받지 못하는 자리). */
export function Tipped(props: {
  text: string
  className?: string | undefined
  stretch?: boolean | undefined
  focusable?: boolean | undefined
  markdown?: boolean | undefined
  dataKey?: string | undefined
  children: ReactNode
}) {
  const tip = useTip('center')
  return (
    <span
      className={props.className}
      data-stretch={props.stretch || undefined}
      data-key={props.dataKey}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 꺼진 단추는 초점을 받지 못해 감싼 칸이 키보드 자리를 갖는다(UI-INP-07)
      tabIndex={props.focusable ? 0 : undefined}
      aria-describedby={props.focusable && (!props.markdown || tip.open) ? tip.id : undefined}
      {...tip.handlers}
    >
      {props.children}
      <TipBubble tip={tip} text={props.text} markdown={props.markdown} />
    </span>
  )
}

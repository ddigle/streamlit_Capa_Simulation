// Purpose: 공용 옆 판 그릇(개편 grid-26 · UI-LAY-09) — 왼쪽 본문 · 오른쪽 칸 두 칸 틀: 칸막이 끌기 · ← → · 머리 접기 단추 · 접힌 동안 떠 있는 이름 단추 · 폭 · 접힘을 이 브라우저에 기억 · 좁은 창에서 위아래로 쌓임.
// 공정 Capa 상세 「산출 근거」 옆 판은 공용 겉(side — ui/sidePane.css)으로, 설비 마스터 두 칸 틀(MasterSide.tsx MasterFrame — 지금 side_panel.split_frame 꼴)은
// 옛 겉 이름(look master — 지금 DOM · 클래스 eqm-* · 저장 칸 그대로)으로 부른다. 폭은 360px · 40% 와 760px · 본문 몫(--capa-side-max-share — 지금
// 60%, 테마 층 iX 50%) 사이(지금 SIDE_MIN · SIDE_MAX), 처음 폭은 옛 7:3 의 오른쪽(30% − 28px). 칸막이 손잡이(SideGrip — 끌기 · ← →)는 시나리오 목록
// 두 칸(몫 %으로 기억 · 칸막이 위 접기 단추 — ListManagement)도 함께 쓴다.
import { useCallback, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode, type RefObject } from 'react'
import { createPortal } from 'react-dom'
import './sidePane.css'

const MIN_PX = 360
const MIN_SHARE = 0.4
const MAX_PX = 760
const MAX_SHARE = 0.6
/** 상한 몫 — 틀 CSS 와 같은 이름(--capa-side-max-share)을 그 틀에서 읽는다(끌기 · ← → 가 CSS 상한과 어긋나지 않게). */
const MAX_SHARE_VAR = '--capa-side-max-share'

export function sideMaxShare(node: Element | null | undefined): number {
  if (!node || typeof getComputedStyle !== 'function') return MAX_SHARE
  const value = Number.parseFloat(getComputedStyle(node).getPropertyValue(MAX_SHARE_VAR))
  return value > 0 && value <= 1 ? value : MAX_SHARE
}

export type SideHeld = { width: number | null; folded: boolean }

/** 이 브라우저에 기억한 폭 · 접힘 — 기억이 없거나 못 읽으면 접힘은 `firstFolded`(부르는 화면이 고르는 처음 꼴 — 기본 펼침). */
export function readSideHeld(store: string, firstFolded = false): SideHeld {
  try {
    const raw = window.localStorage.getItem(store)
    const value = raw ? (JSON.parse(raw) as Partial<SideHeld>) : {}
    return { width: typeof value.width === 'number' ? value.width : null, folded: typeof value.folded === 'boolean' ? value.folded : firstFolded }
  } catch {
    return { width: null, folded: firstFolded }
  }
}

export function writeSideHeld(store: string, held: SideHeld): void {
  try {
    window.localStorage.setItem(store, JSON.stringify(held))
  } catch {
    // 막힌 저장소 — 이 문서 동안만 남는다.
  }
}

export function clampSide(width: number, frame: number, maxShare: number = MAX_SHARE): number {
  const low = Math.min(MIN_PX, frame * MIN_SHARE)
  const high = Math.min(MAX_PX, frame * maxShare)
  return Math.round(Math.min(Math.max(width, low), Math.max(low, high)))
}

/** 두 칸이 쌓이는 좁은 창인가(매체 질의 — 접힘은 넓은 창에서만, 좁은 창에는 펴기 단추가 없다). */
export function useStacked(media: string): boolean {
  const subscribe = useCallback(
    (listener: () => void) => {
      if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
      const list = window.matchMedia(media)
      list.addEventListener('change', listener)
      return () => list.removeEventListener('change', listener)
    },
    [media],
  )
  return useSyncExternalStore(
    subscribe,
    () => typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia(media).matches,
    () => false,
  )
}

/** 그릇 부분 이름(CSS 이름 · 폭 변수). */
type SidePaneNames = {
  frame: string
  left: string
  right: string
  splitter: string
  grip: string
  top: string
  fold: string
  rail: string
  railLabel: string
  body: string
  widthVar: string
}

/** 겉 — side: 공용 겉, master: 설비 마스터 옛 겉(겉을 걷을 때 side 하나로). 화면은 이름을 짓지 않고 겉만 고른다. */
export type SidePaneLook = 'side' | 'master'

const NAMES: Record<SidePaneLook, SidePaneNames> = {
  side: {
    frame: 'capa-side-frame',
    left: 'capa-side-left',
    right: 'capa-side-right',
    splitter: 'capa-side-splitter',
    grip: 'capa-side-grip',
    top: 'capa-side-top',
    fold: 'capa-side-fold',
    rail: 'capa-side-rail',
    railLabel: 'capa-side-rail-label',
    body: 'capa-side-body',
    widthVar: '--capa-side-w',
  },
  master: {
    frame: 'eqm-frame',
    left: 'eqm-left',
    right: 'eqm-right',
    splitter: 'eqm-splitter',
    grip: 'eqm-grip',
    top: 'eqm-side-top',
    fold: 'eqm-fold',
    rail: 'eqm-rail',
    railLabel: 'eqm-rail-label',
    body: 'eqm-side-body',
    widthVar: '--eqm-side-w',
  },
}

/** 칸막이 손잡이 — 끌면 놓을 때까지 창이 받고(`onDrag` — 마우스 x · 틀 자리), ← → 는 한 걸음(`onStep`). 끌기를 놓거나 한 걸음 옮기면 `onSettle`(폭 기억). */
export function SideGrip(props: {
  className: string
  frame: RefObject<HTMLElement | null>
  onDrag: (clientX: number, rect: DOMRect) => void
  onStep: (dir: -1 | 1) => void
  onSettle: () => void
}) {
  const { frame, onDrag, onStep, onSettle } = props
  return (
    <button
      type="button"
      className={props.className}
      aria-label="칸막이 — 끌거나 ← → 로 폭 바꾸기"
      onPointerDown={(event) => {
        const rect = frame.current?.getBoundingClientRect()
        if (!rect) return
        event.currentTarget.setPointerCapture(event.pointerId)
        const onMove = (moveEvent: PointerEvent) => onDrag(moveEvent.clientX, rect)
        const onUp = () => {
          window.removeEventListener('pointermove', onMove)
          window.removeEventListener('pointerup', onUp)
          onSettle()
        }
        window.addEventListener('pointermove', onMove)
        window.addEventListener('pointerup', onUp)
      }}
      onKeyDown={(event) => {
        const dir = event.key === 'ArrowLeft' ? -1 : event.key === 'ArrowRight' ? 1 : 0
        if (!dir) return
        event.preventDefault()
        onStep(dir)
        onSettle()
      }}
    />
  )
}

/** data-key 표지 — 부르는 화면 이름으로(지문 · 걷기 도구가 읽는 자리). */
export type SidePaneKeys = { frame: string; left: string; right: string; splitter: string; body: string }

export function SidePane(props: {
  left: ReactNode
  /** 오른쪽 칸 머리(접기 단추 앞) — 펼친 동안만 선다. */
  head: ReactNode
  /** 접힌 동안 떠 있는 펴기 단추의 이름(지금 칸 이름). */
  railLabel: string
  folded: boolean
  onFold: (folded: boolean) => void
  /** 폭 · 접힘을 기억하는 이 브라우저 저장소 칸. */
  store: string
  /** 두 칸이 쌓이는 좁은 창 매체 질의(CSS 의 쌓임 문턱과 같은 값). */
  stackMedia: string
  look?: SidePaneLook
  keys: SidePaneKeys
  /** 오른쪽 칸 본문 글자 언어(없으면 문서 언어). */
  bodyLang?: string | undefined
  /** 접힌 동안 펴기 단추를 세울 바깥 자리(그 화면 값 띠 오른쪽 끝 등) — 주면 틀 위 자리(35px)를 비우지 않는다(혼자 한 줄 단추 없음 — UI-LAY-13). */
  railSlot?: HTMLElement | null | undefined
  children: ReactNode
}) {
  const names = NAMES[props.look ?? 'side']
  const frame = useRef<HTMLDivElement>(null)
  const [width, setWidthState] = useState<number | null>(() => readSideHeld(props.store).width)
  const widthRef = useRef(width)
  const setWidth = (value: number | null) => {
    widthRef.current = value
    setWidthState(value)
  }
  const box = () => frame.current?.getBoundingClientRect().width ?? 1200
  const current = () => widthRef.current ?? box() * 0.3 - 28

  const style = width !== null ? { [names.widthVar]: `${width}px` } : undefined
  // 넓은 창에서 접어 둔 채(기억한 값) 좁은 창으로 오면 펼친 꼴로 그린다 — 좁은 창에는 펴기 단추가 없어 막히지 않게(지금 side_panel).
  const stacked = useStacked(props.stackMedia)
  const folded = props.folded && !stacked
  const railOut = folded && props.railSlot ? props.railSlot : null
  // 접기 단추가 바깥 자리 ↔ 칸 머리로 옮겨 서면(다른 단추가 됨) 눌러 둔 초점을 새 단추로 옮긴다 — 키보드로 편 사람이 문서 맨 앞으로 떨어지지 않게.
  const foldRef = useRef<HTMLButtonElement>(null)
  const refocus = useRef(false)
  useLayoutEffect(() => {
    if (!refocus.current) return
    refocus.current = false
    if (foldRef.current && document.activeElement !== foldRef.current) foldRef.current.focus()
  })
  const foldButton = (
    // 지금 side_panel splitter.js — 편 동안 「›」 접기 단추(28×28), 접힌 동안 영역 오른쪽 위에 뜬 「<지금 칸 이름>」 펴기 단추(ess-rail).
    <button
      ref={foldRef}
      type="button"
      className={folded ? `${names.fold} ${names.rail}` : names.fold}
      title={folded ? '오른쪽 칸 펼치기' : '오른쪽 칸 접기'}
      aria-label={folded ? `오른쪽 칸 펼치기 — ${props.railLabel}` : '오른쪽 칸 접기'}
      aria-expanded={!folded}
      onClick={(event) => {
        refocus.current = document.activeElement === event.currentTarget
        props.onFold(!props.folded)
        writeSideHeld(props.store, { width: widthRef.current, folded: !props.folded })
      }}
    >
      {folded ? <span className={names.railLabel}>{props.railLabel}</span> : '›'}
    </button>
  )
  return (
    <div className={names.frame} ref={frame} data-key={props.keys.frame} data-folded={folded || undefined} data-rail-out={railOut ? '' : undefined} style={style}>
      <div className={names.left} data-key={props.keys.left}>
        {props.left}
      </div>
      <div className={names.right} data-key={props.keys.right}>
        <div className={names.splitter} data-key={props.keys.splitter}>
          <SideGrip
            className={names.grip}
            frame={frame}
            onDrag={(clientX, rect) => setWidth(clampSide(rect.right - clientX, rect.width, sideMaxShare(frame.current)))}
            onStep={(dir) => setWidth(clampSide(current() - dir * 24, box(), sideMaxShare(frame.current)))}
            onSettle={() => writeSideHeld(props.store, { width: widthRef.current, folded: props.folded })}
          />
        </div>
        <div className={names.top}>
          {!folded ? props.head : null}
          {railOut ? createPortal(foldButton, railOut) : foldButton}
        </div>
        {!folded ? (
          <div className={names.body} lang={props.bodyLang} data-key={props.keys.body}>
            {props.children}
          </div>
        ) : null}
      </div>
    </div>
  )
}

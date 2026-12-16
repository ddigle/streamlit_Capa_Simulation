// Purpose: 공용 팝오버 부품(규격 K12) — 단추 아래로 펴지는 판 한 벌: 여는 단추(그림 · 글 · ▾ ↔ ▴ · 풍선) · 판 · 닫기(바깥 누름 · Esc · 하나만 열림) · 초점 돌리기 · 보이는 칸 안 자리.
// 닫기 · 초점 · 판 끝 Tab 은 ui/modal.ts usePopoverDismiss 한 벌, 가로 자리는 ui/popoverPlace.ts 다. 화면은 정해 둔 변형만 고른다(PopoverProps —
// docs/react/kit/k12-popover-menu.md). look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 꼴(짜임 · 클래스 · 풍선 길 · 자리 셈)을 그대로 그려
// 꼴 바뀜 0 으로 한 벌에 모은다(팝업 · 단추 선례). 화면의 팝오버 부품은 이름만 남은 얇은 감싸개로 이 부품을 부르고(kitCoverage 장부), 겉 입힘(규격 ④)
// 에서 'kit' 하나로 걷는다. 항목을 고르는 판(「<동사> ▾」 · 「내려받기 ▾」)은 Menu · DownloadMenu 가 배관 PopoverBox 위에 짓는다.
import { useCallback, useId, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode, type RefObject } from 'react'
import { popoverShift } from '../../grid/core/equip/place.ts'
import { Icon } from '../Icon.tsx'
import { usePopoverDismiss, type PopoverTab } from '../modal.ts'
import { POPOVER_EDGE_PX, usePanelPlace } from '../popoverPlace.ts'
import { TipBubble, useTip } from '../Tip.tsx'
import { Button } from './Button.tsx'
import './popover.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type PopoverLook = 'kit' | LegacyPopoverLook
export type LegacyPopoverLook = 'stl' | 'adm' | 'shk' | 'space' | 'pcd' | 'eql'
/** 메뉴만 쓰는 옛 겉 — 산출 결과 · Static 대비 일정 「내려받기 ▾」, 생산 계획 「⋯」. */
export type LegacyMenuLook = 'calc' | 'gap' | 'plan'

/** 화면이 고르는 정해 둔 변형(규격 K12). */
type PopoverVariant = {
  /** 여는 단추 글(▾ 는 부품이 붙인다). */
  label: string
  icon?: string | null | undefined
  /** 단추 글을 걷고 그림만(이름은 풍선 · 접근성 이름). */
  iconOnly?: boolean | undefined
  /** 바탕 없는 여는 단추(표 도구 · 그림 제목 줄). */
  quiet?: boolean | undefined
  size?: 'sm' | 'md' | undefined
  name?: string | undefined
  testId?: string | undefined
  disabled?: boolean | undefined
  /** 단추 풍선 — 누르면 무엇이 펴지는지. */
  help?: string | null | undefined
  /** 판이 붙는 쪽 — start: 단추 왼쪽 끝, end: 단추 오른쪽 끝(줄 오른쪽 끝 단추). */
  align?: 'start' | 'end' | undefined
  /** 바깥이 쥔 열림 — 없으면 부품이 쥔다. */
  open?: boolean | undefined
  onOpenChange?: ((open: boolean) => void) | undefined
  children: ReactNode | ((close: () => void) => ReactNode)
}
/** 옮기는 동안만 여는 탈출구 — 옛 겉(look)과 함께만 쓴다. */
type LegacyHatches = {
  look: LegacyPopoverLook
  /** 넓은 꼴 — 겉마다 뜻이 다르다(adm · eql 넓은 판, shk · space 단추가 줄을 채움). */
  wide?: boolean | undefined
  /** 판 폭(px — space 만). */
  width?: number | undefined
  /** 판 접근성 이름 — 단추 글과 다른 겉(eql)만. */
  panelName?: string | undefined
}
type NoHatches = { look?: 'kit' | undefined } & { [K in Exclude<keyof LegacyHatches, 'look'>]?: never }

export type PopoverProps = PopoverVariant & (NoHatches | LegacyHatches)

type Held = PopoverVariant & Partial<Omit<LegacyHatches, 'look'>>

/** 배관 몫 — Menu · DownloadMenu 만 준다(ui/kit 안에서만 — kitCoverage 그물). */
type BoxProps = Held & {
  look?: PopoverLook | LegacyMenuLook | undefined
  /** 판이 메뉴 그릇인가 — 여는 단추가 메뉴를 연다고 말하고 판이 role=menu 가 된다(규격 겉 — 옛 겉은 겉 표가 정한다). */
  menu?: boolean | undefined
  onKeyDown?: ((event: KeyboardEvent<HTMLElement>) => void) | undefined
  /** 여는 단추 — 고른 줄이 초점을 돌려줄 자리. */
  toggleRef?: RefObject<HTMLButtonElement | null> | undefined
}

type Skin = {
  tag: 'div' | 'span'
  root: (props: Held) => string
  toggle: string
  /** 이름(data-key)을 다는 자리 — 없으면 뿌리. */
  nameOn?: 'toggle'
  /** 단추 종류 표지(data-kind)를 다는 겉. */
  kindMark?: boolean
  /** 여는 단추가 판을 가리키는 표지(aria-controls). */
  controls?: boolean
  /** 여는 단추가 여는 것(aria-haspopup). */
  opens?: 'menu' | 'dialog'
  /** 단추 글 — span: <span> 안, bare: 글 그대로 + 손 그림 ▾. */
  face: 'span' | 'bare'
  /** 단추 풍선 — held: 풍선 글이 있는 동안 가리킴, open: 뜬 동안만, title: 브라우저 title. */
  tip: 'held' | 'open' | 'title'
  markdown?: boolean
  panelTag: 'section' | 'div' | 'span'
  panel: (props: Held) => string
  panelId?: boolean
  /** 판에 접근성 이름(단추 글)을 다나. */
  panelLabel?: boolean
  panelRole?: 'menu'
  /** 넓은 판 표지(data-wide). */
  wideMark?: boolean
  /** 가로 자리 — fit: 보이는 칸 안으로(단추 오른쪽 끝 맞춤 먼저), shift: 넘친 만큼만 왼쪽으로, css: 그 자리 CSS 그대로. */
  place: 'fit' | 'shift' | 'css'
  tab: PopoverTab
  /** 열면 판 첫 칸으로 초점을 옮기고, 초점이 밖으로 나가면 닫나(불러오기 줄). */
  takesFocus?: boolean
}

const SKINS: Record<PopoverLook | LegacyMenuLook, Skin> = {
  kit: {
    tag: 'span',
    root: () => 'kit-pop',
    toggle: '',
    face: 'span',
    tip: 'held',
    panelTag: 'section',
    panel: () => 'kit-pop-panel',
    panelId: true,
    panelLabel: true,
    place: 'fit',
    tab: 'hold',
  },
  stl: {
    tag: 'div',
    root: () => 'stl-popover',
    toggle: 'stl-button stl-button-secondary',
    face: 'span',
    tip: 'held',
    panelTag: 'section',
    panel: () => 'stl-popover-panel',
    panelLabel: true,
    place: 'fit',
    tab: 'hold',
  },
  adm: {
    tag: 'span',
    root: () => 'adm-popover',
    toggle: 'adm-button capa-popover-toggle',
    kindMark: true,
    controls: true,
    face: 'span',
    tip: 'held',
    panelTag: 'section',
    panel: () => 'adm-popover-body',
    panelId: true,
    panelLabel: true,
    wideMark: true,
    place: 'fit',
    tab: 'hold',
  },
  shk: {
    tag: 'div',
    root: (props) => (props.wide ? 'shk-popover shk-popover-wide' : 'shk-popover'),
    toggle: 'capa-button',
    controls: true,
    face: 'span',
    tip: 'held',
    panelTag: 'div',
    panel: () => 'shk-popover-panel',
    panelId: true,
    place: 'fit',
    tab: 'hold',
  },
  space: {
    tag: 'div',
    root: (props) => `st-popover${props.wide ? ' st-stretch' : ''}`,
    toggle: 'st-button st-button-secondary st-popover-button',
    face: 'span',
    tip: 'open',
    markdown: true,
    panelTag: 'div',
    panel: () => 'st-popover-body',
    place: 'css',
    tab: 'hold',
  },
  pcd: {
    tag: 'span',
    root: () => 'pcd-menu',
    toggle: 'pcd-secondary capa-popover-toggle',
    face: 'span',
    tip: 'held',
    panelTag: 'span',
    panel: () => 'pcd-menu-panel',
    place: 'css',
    tab: 'hold',
  },
  // 설비 마스터 불러오기 줄 「공정별」 · 「조건별」 — 열면 판 첫 칸으로 초점, 초점이 밖으로 나가면 닫힘(지금 표 부품 grid.js).
  eql: {
    tag: 'div',
    root: () => 'eql-pop-wrap',
    toggle: 'eql-btn',
    opens: 'dialog',
    face: 'bare',
    tip: 'title',
    panelTag: 'section',
    panel: (props) => `eql-pop${props.wide ? ' eql-pop-wide' : ''}`,
    panelLabel: true,
    place: 'shift',
    tab: 'free',
    takesFocus: true,
  },
  calc: {
    tag: 'div',
    root: () => 'calc-download',
    toggle: 'calc-button calc-button-small capa-popover-toggle',
    opens: 'menu',
    face: 'span',
    tip: 'held',
    panelTag: 'div',
    panel: () => 'calc-menu calc-download-menu',
    panelRole: 'menu',
    place: 'css',
    tab: 'hold',
  },
  gap: {
    tag: 'div',
    root: () => 'eqg-download',
    toggle: 'eqg-download-button',
    opens: 'menu',
    face: 'span',
    tip: 'held',
    panelTag: 'div',
    panel: () => 'eqg-download-menu',
    panelRole: 'menu',
    place: 'css',
    tab: 'hold',
  },
  plan: {
    tag: 'div',
    root: () => 'capa-st-popover',
    toggle: 'capa-button capa-popover-toggle',
    nameOn: 'toggle',
    face: 'span',
    tip: 'held',
    panelTag: 'div',
    panel: () => 'capa-st-popover-body',
    panelRole: 'menu',
    place: 'css',
    tab: 'hold',
  },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const POPOVER_LOOKS = Object.keys(SKINS) as (PopoverLook | LegacyMenuLook)[]

/** 판 자리 — 넘친 만큼만 왼쪽으로 당긴다(왼쪽 끝 틈은 남김). */
function shiftPanel(panel: HTMLElement): void {
  panel.style.left = ''
  const rect = panel.getBoundingClientRect()
  const shift = popoverShift(rect.left, rect.width, document.documentElement.clientWidth, POPOVER_EDGE_PX)
  if (shift) panel.style.left = `${shift}px`
}

/** 손 그림 ▾ — 글 그대로 단추(eql). */
function BareCaret() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 9l6 6 6-6" />
    </svg>
  )
}

/** 부품 안 배관 — 메뉴 그릇 · 판 키까지 받는다. 화면은 Popover · Menu · DownloadMenu 를 부른다. */
export function PopoverBox(props: BoxProps) {
  const look = props.look ?? 'kit'
  const skin = SKINS[look]
  const { onOpenChange } = props
  const [held, setHeld] = useState(false)
  const open = props.open ?? held
  const setOpen = useCallback(
    (value: boolean) => {
      setHeld(value)
      onOpenChange?.(value)
    },
    [onOpenChange],
  )
  const close = useCallback(() => setOpen(false), [setOpen])
  const box = useRef<HTMLDivElement>(null)
  const ownToggle = useRef<HTMLButtonElement>(null)
  const toggle = props.toggleRef ?? ownToggle
  const panel = useRef<HTMLDivElement>(null)
  const panelId = useId()
  const tip = useTip('center')
  usePopoverDismiss(open, close, box, toggle, skin.tab)
  usePanelPlace(open && skin.place === 'fit', panel, toggle)
  const ownPlace = skin.place === 'shift'
  const takesFocus = Boolean(skin.takesFocus)
  useLayoutEffect(() => {
    const node = panel.current
    if (!open || !node) return
    if (ownPlace) shiftPanel(node)
    // 열자마자 누른 Esc 가 판에 닿게 — 판 안 첫 칸으로(이미 안이면 그대로).
    if (takesFocus && !node.contains(document.activeElement)) node.querySelector<HTMLElement>('input, select, button')?.focus()
  }, [open, ownPlace, takesFocus])

  const help = props.help || null
  const describedBy = help && (skin.tip === 'held' || (skin.tip === 'open' && tip.open)) ? tip.id : undefined
  const caret = <Icon name={open ? 'expand_less' : 'expand_more'} />
  const Root = skin.tag
  // 메뉴 그릇은 구획이 아니다 — 규격 겉도 <div role=menu> 다.
  const Panel = look === 'kit' && props.menu ? 'div' : skin.panelTag
  const style: CSSProperties | undefined = props.width ? { width: `min(${props.width}px, 92vw)` } : undefined
  return (
    <Root
      className={skin.root(props)}
      ref={box}
      data-key={skin.nameOn === 'toggle' ? undefined : props.name}
      onKeyDown={props.onKeyDown}
      onBlur={
        takesFocus
          ? (event) => {
              const next = event.relatedTarget as Node | null
              if (open && next && box.current && !box.current.contains(next)) setOpen(false)
            }
          : undefined
      }
    >
      {look === 'kit' ? (
        <Button
          buttonRef={toggle}
          label={props.label}
          icon={props.icon}
          iconOnly={props.iconOnly}
          kind={props.quiet ? 'tertiary' : 'secondary'}
          size={props.size}
          disabled={props.disabled}
          help={help}
          expanded={open}
          controls={open ? panelId : undefined}
          opens={props.menu ? 'menu' : undefined}
          testId={props.testId}
          trailing={props.iconOnly ? undefined : caret}
          onClick={() => setOpen(!open)}
        />
      ) : (
        <button
          ref={toggle}
          type="button"
          className={skin.toggle}
          data-kind={skin.kindMark ? 'secondary' : undefined}
          title={skin.tip === 'title' ? (help ?? undefined) : undefined}
          data-key={skin.nameOn === 'toggle' ? props.name : undefined}
          aria-label={props.iconOnly ? props.label : undefined}
          aria-haspopup={skin.opens}
          aria-expanded={open}
          aria-controls={skin.controls ? panelId : undefined}
          aria-describedby={describedBy}
          disabled={props.disabled}
          data-testid={props.testId}
          onClick={() => setOpen(!open)}
          {...(help && skin.tip !== 'title' ? tip.handlers : {})}
        >
          {skin.face === 'bare' ? (
            <>
              {props.label} <BareCaret />
            </>
          ) : (
            <>
              <Icon name={props.icon} />
              {props.iconOnly ? null : <span>{props.label}</span>}
              {caret}
            </>
          )}
        </button>
      )}
      {look !== 'kit' && help && skin.tip !== 'title' ? <TipBubble tip={tip} text={help} markdown={skin.markdown} /> : null}
      {open ? (
        <Panel
          ref={panel}
          className={look === 'kit' && props.menu ? 'kit-pop-panel kit-menu' : skin.panel(props)}
          id={skin.panelId ? panelId : undefined}
          role={look === 'kit' && props.menu ? 'menu' : skin.panelRole}
          aria-label={skin.panelLabel ? (props.panelName ?? props.label) : undefined}
          data-wide={(skin.wideMark && props.wide) || undefined}
          data-align={look === 'kit' ? (props.align ?? 'start') : undefined}
          style={style}
        >
          {typeof props.children === 'function' ? props.children(close) : props.children}
        </Panel>
      ) : null}
    </Root>
  )
}

export function Popover(props: PopoverProps) {
  return <PopoverBox {...props} />
}

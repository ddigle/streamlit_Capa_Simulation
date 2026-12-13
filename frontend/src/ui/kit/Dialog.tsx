// Purpose: 공용 팝업 부품(규격 K1) — <dialog> 한 벌이 머리(아이콘 · 제목 · 작업 줄 · 닫기 그림) · 몸 · 아래 작업 줄을 그리고, 여닫기 · 초점 · Esc · 칸 하나짜리 Enter 는 ui/modal.ts 한 벌로 한다.
// 화면은 정해 둔 변형(size · kind · actions · footer · onEnter)만 고른다(docs/react/kit.md — 화면이 머리 · 닫기 · 모서리를 따로 바꾸지 못함).
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 꼴(짜임 · 클래스)을 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고(KPI 카드 ·
// 옆 판 선례), 겉 입힘(규격 ④)에서 'kit' 하나로 걷는다.
import { useId, type CSSProperties, type KeyboardEvent, type ReactNode, type RefObject, type SyntheticEvent } from 'react'
import { Icon } from '../Icon.tsx'
import { MODAL_PROPS, useModal } from '../modal.ts'
import './dialog.css'

/** 크기 단계 — 화면이 고르는 폭(규격 값은 부품 토큰 --c-dialog-w-*). */
export type DialogSize = 'sm' | 'md' | 'lg' | 'full'
/** 종류 — 확인창(confirm)은 Enter 로 주 동작을 하지 않는다(되돌릴 수 없는 동작). */
export type DialogKind = 'form' | 'picker' | 'paste' | 'confirm' | 'viewer'
/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type DialogLook = 'kit' | 'stl' | 'stc' | 'st' | 'adm' | 'home' | 'shk' | 'paste'

type Skin = {
  root: string
  head: string
  headTag: 'header' | 'div'
  title?: string
  /** 제목 앞 아이콘 짜임 — span: 아이콘 + <span>제목</span>, gap: 아이콘 · 띄어 쓴 제목, tight: 아이콘에 붙은 제목, none: 제목만. */
  icon: 'span' | 'gap' | 'tight' | 'none'
  /** 머리 작업 줄 칸 — 없으면 머리에 작업 줄을 두지 않는 겉. always 면 비어도 칸을 그린다. */
  actions?: string
  actionsAlways?: boolean
  close: string
  /** 닫기 그림 — x: 규격 선 그림, stl: 지금 st.dialog 번들 그림, icon: 아이콘 글꼴 close. */
  glyph: 'x' | 'stl' | 'icon'
  body: string
  /** 몸 내용이 없을 때도 몸 칸을 그리나. */
  bodyWhenEmpty: boolean
  foot?: string
  /** open: 열린 동안만 머리 · 몸을 그림, frame: 머리 · 몸 칸은 늘 · 몸 내용은 열린 동안만. */
  mount: 'open' | 'frame'
  /** Esc — own: 브라우저 닫기를 막고 onClose(부르는 쪽이 닫음), native: 브라우저가 닫고 close 사건으로 onClose. */
  escape: 'own' | 'native'
  /** 닫기 단추 — call: onClose 를 부름, dialog: 브라우저 close()(close 사건으로 onClose). */
  closeVia: 'call' | 'dialog'
}

const SKINS: Record<DialogLook, Skin> = {
  kit: {
    root: 'kit-dialog',
    head: 'kit-dialog-head',
    headTag: 'header',
    title: 'kit-dialog-title',
    icon: 'span',
    actions: 'kit-dialog-actions',
    close: 'kit-dialog-close',
    glyph: 'x',
    body: 'kit-dialog-body',
    bodyWhenEmpty: false,
    foot: 'kit-dialog-foot',
    mount: 'open',
    escape: 'own',
    closeVia: 'call',
  },
  stl: {
    root: 'stl-dialog',
    head: 'stl-dialog-head',
    headTag: 'div',
    title: 'stl-dialog-title',
    icon: 'span',
    close: 'stl-dialog-close',
    glyph: 'stl',
    body: 'stl-dialog-body',
    bodyWhenEmpty: true,
    foot: 'stl-dialog-foot',
    mount: 'open',
    escape: 'own',
    closeVia: 'call',
  },
  stc: {
    root: 'stc-dialog',
    head: 'stc-dialog-head',
    headTag: 'div',
    icon: 'none',
    actions: 'stc-dialog-head-tools',
    actionsAlways: true,
    close: 'stc-dialog-close',
    glyph: 'icon',
    body: 'stc-dialog-body',
    bodyWhenEmpty: false,
    mount: 'open',
    escape: 'native',
    closeVia: 'call',
  },
  st: {
    root: 'capa-st-dialog',
    head: 'capa-st-dialog-head',
    headTag: 'header',
    icon: 'none',
    actions: 'capa-st-dialog-actions',
    close: 'capa-st-dialog-close',
    glyph: 'icon',
    body: 'capa-st-dialog-body',
    bodyWhenEmpty: true,
    mount: 'frame',
    escape: 'native',
    closeVia: 'dialog',
  },
  adm: {
    root: 'adm-dialog',
    head: 'adm-dialog-head',
    headTag: 'div',
    icon: 'none',
    actions: 'adm-dialog-actions',
    close: 'adm-dialog-close',
    glyph: 'icon',
    body: 'adm-dialog-body',
    bodyWhenEmpty: true,
    mount: 'frame',
    escape: 'own',
    closeVia: 'call',
  },
  home: {
    root: 'capa-dialog capa-home-dialog capa-stale-keep',
    head: 'capa-dialog-head',
    headTag: 'header',
    icon: 'gap',
    close: 'capa-button',
    glyph: 'icon',
    body: 'capa-dialog-body',
    bodyWhenEmpty: true,
    mount: 'frame',
    escape: 'native',
    closeVia: 'call',
  },
  shk: {
    root: 'capa-dialog',
    head: 'capa-dialog-head',
    headTag: 'header',
    title: 'shk-row-inline',
    icon: 'tight',
    close: 'capa-button',
    glyph: 'icon',
    body: 'capa-dialog-body',
    bodyWhenEmpty: true,
    mount: 'frame',
    escape: 'native',
    closeVia: 'call',
  },
  paste: {
    root: 'capa-dialog capa-paste-dialog',
    head: 'capa-dialog-head capa-paste-head',
    headTag: 'header',
    icon: 'none',
    actions: 'capa-action-row',
    actionsAlways: true,
    close: 'capa-button capa-dialog-close',
    glyph: 'icon',
    body: 'capa-dialog-body',
    bodyWhenEmpty: true,
    mount: 'frame',
    escape: 'native',
    closeVia: 'call',
  },
}

/** 옛 겉 이름 목록(그물 · 견본이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const DIALOG_LOOKS = Object.keys(SKINS) as DialogLook[]

/** Enter 로 고칠 칸 — 글 · 수 · 날짜를 치는 칸(고르기 · 켜기 · 단추 · 파일은 칸으로 세지 않는다). */
const TYPED = new Set(['text', 'search', 'number', 'password', 'email', 'tel', 'url', 'date', 'month', 'week', 'time'])

function typedFields(dialog: HTMLElement): Element[] {
  return [...dialog.querySelectorAll('input, textarea, select')].filter((node) => {
    if (node.closest('dialog') !== dialog && node.closest('[data-kit-dialog]') !== dialog) return false
    if (node instanceof HTMLInputElement) return TYPED.has(node.type) && !node.disabled
    return !(node as HTMLTextAreaElement | HTMLSelectElement).disabled
  })
}

/** 칸 하나짜리 팝업의 Enter 인가(규격 K1 키보드 — 한글 조합 중 · 덧쇠 · 여러 칸 · 글 상자 줄바꿈은 아님). */
export function isSingleFieldEnter(event: KeyboardEvent<HTMLElement>): boolean {
  if (event.key !== 'Enter' || event.defaultPrevented || event.nativeEvent.isComposing) return false
  if (event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return false
  const target = event.target
  if (!(target instanceof HTMLInputElement) || !TYPED.has(target.type)) return false
  const fields = typedFields(event.currentTarget)
  return fields.length === 1 && fields[0] === target
}

function CloseGlyph(props: { glyph: Skin['glyph'] }) {
  if (props.glyph === 'icon') return <Icon name="close" />
  if (props.glyph === 'stl') {
    // 지금 st.dialog 닫기 × — Streamlit 번들 그림 그대로(10px 판 · 획 2 · 둥근 끝, 글자색).
    return (
      <svg className="stl-dialog-x" aria-hidden="true" width="10" height="10" viewBox="0 0 10 10" focusable="false">
        <path d="M9 1L5 5M1 9L5 5M5 5L1 1M5 5L9 9" stroke="currentColor" strokeLinecap="round" strokeWidth="2" />
      </svg>
    )
  }
  return (
    <svg className="kit-dialog-x" aria-hidden="true" viewBox="0 0 16 16" focusable="false">
      <path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeLinecap="round" />
    </svg>
  )
}

function Title(props: { skin: Skin; icon: string | null | undefined; title: ReactNode }) {
  const { skin, icon, title } = props
  if (skin.icon === 'span')
    return (
      <>
        <Icon name={icon} />
        <span>{title}</span>
      </>
    )
  if (skin.icon === 'gap')
    return (
      <>
        <Icon name={icon} /> {title}
      </>
    )
  if (skin.icon === 'tight')
    return (
      <>
        <Icon name={icon} />
        {title}
      </>
    )
  return <>{title}</>
}

type FrameProps = {
  look?: DialogLook | undefined
  title: ReactNode
  titleId: string
  icon?: string | null | undefined
  /** 머리 작업 줄 — 붙여넣기 · 양식 창만(규격 K1: 그 밖 팝업의 작업 단추는 아래 줄). */
  actions?: ReactNode
  /** 아래 작업 줄 — 본문 끝 아래, 주 단추 앞(왼쪽). */
  footer?: ReactNode
  closeLabel?: string | undefined
  closeTitle?: string | undefined
  onCloseButton: () => void
  /** 몸 내용을 그리나(frame 겉의 닫힌 동안은 거짓). */
  showBody: boolean
  children?: ReactNode
  tail?: ReactNode
}

/** 팝업 상자 안 짜임 한 벌(머리 · 몸 · 아래 줄 · 꼬리) — <dialog> 와 견본 화면이 같이 쓴다. */
export function DialogFrame(props: FrameProps) {
  const skin = SKINS[props.look ?? 'kit']
  const { titleId } = props
  const Head = skin.headTag
  const actions = skin.actions && (skin.actionsAlways || props.actions != null) ? <div className={skin.actions}>{props.actions}</div> : null
  const hasBody = props.children != null
  const footer = props.footer != null ? skin.foot ? <div className={skin.foot}>{props.footer}</div> : props.footer : null
  return (
    <>
      <Head className={skin.head}>
        <h2 id={titleId} className={skin.title}>
          <Title skin={skin} icon={props.icon} title={props.title} />
        </h2>
        {actions}
        <button type="button" className={skin.close} aria-label={props.closeLabel ?? '닫기'} title={props.closeTitle} onClick={props.onCloseButton}>
          <CloseGlyph glyph={skin.glyph} />
        </button>
      </Head>
      {hasBody || skin.bodyWhenEmpty ? (
        <div className={skin.body}>
          {props.showBody ? props.children : null}
          {skin.foot ? null : footer}
        </div>
      ) : null}
      {skin.foot ? footer : null}
      {props.tail}
    </>
  )
}

export type DialogProps = {
  open: boolean
  title: ReactNode
  onClose: () => void
  icon?: string | null | undefined
  size?: DialogSize | undefined
  kind?: DialogKind | undefined
  actions?: ReactNode
  footer?: ReactNode
  /** 칸 하나짜리 팝업의 주 동작 — 그 칸에서 Enter(한글 조합 · 확인창은 밖). */
  onEnter?: (() => void) | undefined
  children?: ReactNode
  /** 몸 뒤에 둘 것(붙여넣기 창 크기 손잡이). */
  tail?: ReactNode
  name?: string | undefined
  testId?: string | undefined
  style?: CSSProperties | undefined
  closeLabel?: string | undefined
  closeTitle?: string | undefined
  /** 옛 겉의 크기 표지(data-size)와 넓은 창 표지(data-wide) — 그 자리 CSS 가 읽는다. */
  dataSize?: string | undefined
  wide?: boolean | undefined
  /** Esc 를 먼저 받는 자리(찾기 글 지우기 등) — event.preventDefault() 면 닫지 않는다. */
  onCancel?: ((event: SyntheticEvent<HTMLDialogElement>) => void) | undefined
  onKeyDown?: ((event: KeyboardEvent<HTMLDialogElement>) => void) | undefined
  /** 상자를 쥐어야 하는 부르는 쪽(붙여넣기 창 손잡이) — 주면 그 ref 에도 상자를 단다. */
  dialogRef?: RefObject<HTMLDialogElement | null> | undefined
  look?: DialogLook | undefined
}

/** 공용 팝업 — `open` 을 따라 모달로 열고 닫는다(연 자리 초점 · Tab 가둠 · Esc · 가림막 누름 — ui/modal.ts). */
export function Dialog(props: DialogProps) {
  const look = props.look ?? 'kit'
  const skin = SKINS[look]
  const elementRef = useModal(props.open)
  const { dialogRef } = props
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const onKeyDown = (event: KeyboardEvent<HTMLDialogElement>) => {
    props.onKeyDown?.(event)
    if (props.onEnter && props.kind !== 'confirm' && isSingleFieldEnter(event)) {
      event.preventDefault()
      props.onEnter()
      return
    }
    MODAL_PROPS.onKeyDown(event)
  }
  const onCancel = (event: SyntheticEvent<HTMLDialogElement>) => {
    props.onCancel?.(event)
    if (event.defaultPrevented) return
    if (skin.escape === 'own') {
      event.preventDefault()
      props.onClose()
    }
  }
  const closeButton = skin.closeVia === 'dialog' ? () => elementRef.current?.close() : props.onClose
  const frame = (
    <DialogFrame
      look={look}
      title={props.title}
      titleId={titleId}
      icon={props.icon}
      actions={props.actions}
      footer={props.footer}
      closeLabel={props.closeLabel}
      closeTitle={props.closeTitle}
      onCloseButton={closeButton}
      showBody={skin.mount === 'open' || props.open}
      tail={props.tail}
    >
      {props.children}
    </DialogFrame>
  )
  return (
    <dialog
      ref={(node) => {
        elementRef.current = node
        if (dialogRef) dialogRef.current = node
      }}
      className={skin.root}
      data-size={look === 'kit' ? (props.size ?? 'md') : props.dataSize}
      data-kind={look === 'kit' ? (props.kind ?? 'form') : props.kind}
      data-wide={props.wide || undefined}
      data-key={props.name}
      data-testid={props.testId}
      aria-labelledby={titleId}
      style={props.style}
      onClose={props.onClose}
      onCancel={onCancel}
      {...MODAL_PROPS}
      onKeyDown={onKeyDown}
    >
      {skin.mount === 'frame' || props.open ? frame : null}
    </dialog>
  )
}

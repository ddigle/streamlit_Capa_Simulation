// Purpose: 공용 팝업 부품(규격 K1) — <dialog> 한 벌이 머리(아이콘 · 제목 · 작업 줄 · 닫기 그림) · 몸 · 아래 작업 줄을 그리고, 여닫기 · 초점 · Esc · 칸 하나짜리 Enter 는 ui/modal.ts 한 벌로 한다.
// 화면은 정해 둔 변형만 고른다(DialogProps — size · kind · actions · footer · onEnter · 이름표, docs/react/kit.md K1 — 화면이 머리 · 닫기 · 모서리를
// 따로 바꾸지 못함). look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 꼴(짜임 · 클래스)을 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고
// (KPI 카드 · 옆 판 선례), 옛 겉과 함께만 탈출구(LegacyDialogProps — 폭 · 옛 크기 표지 · Esc 먼저 받기 …)가 열린다. 겉 입힘(규격 ④)에서
// 'kit' 하나로 걷는다. 부품 안 배관(손잡이 꼬리 · 상자 ref)은 DialogBox — ui/kit 안에서만(kitCoverage 그물).
import { createContext, useContext, useId, type KeyboardEvent, type ReactNode, type RefObject, type SyntheticEvent } from 'react'
import { Icon } from '../Icon.tsx'
import { MODAL_PROPS, useModal } from '../modal.ts'
import './dialog.css'

/** 크기 단계 — 화면이 고르는 폭(규격 값은 부품 토큰 --c-dialog-w-*). */
export type DialogSize = 'sm' | 'md' | 'lg' | 'full'
/** 종류 — 확인창(confirm)은 Enter 로 주 동작을 하지 않는다(되돌릴 수 없는 동작). */
export type DialogKind = 'form' | 'picker' | 'paste' | 'confirm' | 'viewer'
/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type DialogLook = 'kit' | LegacyLook
export type LegacyLook = 'stl' | 'stc' | 'st' | 'adm' | 'home' | 'shk' | 'paste'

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

/** Enter 로 고칠 칸 — 글 · 수 · 날짜를 치는 칸. 고르기 상자 · 글 상자도 칸으로 센다(칸 둘이면 Enter 는 주 동작이 아님 — 보드 답 D2-BULK Q5
 *  「칸 하나짜리 팝업만」). 켜기 · 라디오 · 단추 · 파일은 칸으로 세지 않는다. */
const TYPED = new Set(['text', 'search', 'number', 'password', 'email', 'tel', 'url', 'date', 'month', 'week', 'time'])

function typedFields(dialog: HTMLElement): Element[] {
  return [...dialog.querySelectorAll('input, textarea, select')].filter((node) => {
    if (node.closest('dialog') !== dialog) return false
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
  onCloseButton: () => void
  /** 몸 내용을 그리나(frame 겉의 닫힌 동안은 거짓). */
  showBody: boolean
  children?: ReactNode
  tail?: ReactNode
}

/** 팝업 상자 안 짜임 한 벌(머리 · 몸 · 아래 줄 · 꼬리). */
function DialogFrame(props: FrameProps) {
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
        <button type="button" className={skin.close} aria-label={props.closeLabel ?? '닫기'} onClick={props.onCloseButton}>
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

/** 화면이 고르는 정해 둔 변형(규격 K1 — 보드 답 D2-Q3 가). 겉(머리 · 닫기 · 모서리 · 폭 낱값)은 고르지 못한다. */
type DialogVariant = {
  open: boolean
  title: ReactNode
  onClose: () => void
  icon?: string | null | undefined
  size?: DialogSize | undefined
  kind?: DialogKind | undefined
  /** 머리 작업 줄 — 붙여넣기 · 양식 창만. */
  actions?: ReactNode
  /** 아래 작업 줄(붙박이) — 그 밖 팝업의 작업 단추. */
  footer?: ReactNode
  /** 칸 하나짜리 팝업의 주 동작 — 그 칸에서 Enter(한글 조합 · 확인창은 밖). */
  onEnter?: (() => void) | undefined
  children?: ReactNode
  /** 이름표 — 지금 앱 위젯 열쇠(data-key) · 시험 표지(data-testid). 겉이 아니다. */
  name?: string | undefined
  testId?: string | undefined
}

/** 옮기는 동안만 여는 탈출구 — 옛 겉(look)과 함께만 쓰고, 부르는 곳은 장부(kitCoverage LEGACY_LOOK_CALLERS)에 묶인다. 겉 입힘(④)에서 걷는다. */
type LegacyHatches = {
  look: LegacyLook
  /** 그 자리 지금 폭(인라인 width · max-width — 낱값은 옛 겉에서만). */
  width?: string | undefined
  maxWidth?: string | undefined
  /** 옛 겉의 크기 표지(data-size)와 넓은 창 표지(data-wide) — 그 자리 CSS 가 읽는다. */
  dataSize?: string | undefined
  wide?: boolean | undefined
  /** 닫기 그림 이름을 지금 앱 글로(서버 글 「닫기」 등). */
  closeLabel?: string | undefined
  /** 키를 먼저 받는 자리 — Esc 를 먼저 받는 곳(찾기 글 지우기 등)은 keydown 을 preventDefault() 해 막는다: 팝업 키(modalKeyDown)로 가지
   *  않고 브라우저 닫기 요청(cancel)도 서지 않아 팝업이 남는다. cancel 을 막는 탈출구는 두지 않는다 — Chrome 은 막은 cancel 을 거듭 받지
   *  않아(cancelable=false 로 옴) 둘째나 셋째 Esc 에 팝업까지 닫힌다(ui/modal.ts usePopoverDismiss · reference_data/pickers.tsx 공정 팝업). */
  onKeyDown?: ((event: KeyboardEvent<HTMLDialogElement>) => void) | undefined
}

type NoHatches = { look?: 'kit' | undefined } & { [K in Exclude<keyof LegacyHatches, 'look'>]?: never }

/** 규격 겉 팝업 — 정해 둔 변형만. */
export type DialogProps = DialogVariant & NoHatches
/** 옛 겉 팝업 — 옮기는 동안만(장부). */
export type LegacyDialogProps = DialogVariant & LegacyHatches

/** 부품 안 배관 — 공용 붙여넣기 창 손잡이(몸 뒤 꼬리 · 상자 ref). ui/kit 안에서만 쓴다(kitCoverage 그물). */
type BoxProps = DialogVariant &
  Partial<Omit<LegacyHatches, 'look'>> & {
    look?: DialogLook | undefined
    tail?: ReactNode
    dialogRef?: RefObject<HTMLDialogElement | null> | undefined
  }

/** 견본 화면 표지 — 이 칸 안의 공용 팝업은 모달이 아니라 제자리에 열린 채 선다(개발 길 /_dev/kit 만 — kitCoverage 그물). */
const Specimen = createContext(false)
export const KitSpecimen = Specimen.Provider

/** 공용 팝업 — `open` 을 따라 모달로 열고 닫는다(연 자리 초점 · Tab 가둠 · Esc · 가림막 누름 — ui/modal.ts). */
export function Dialog(props: DialogProps | LegacyDialogProps) {
  return <DialogBox {...props} />
}

/** 팝업 상자 한 벌(배관 포함) — 화면은 Dialog 를 부른다. */
export function DialogBox(props: BoxProps) {
  const look = props.look ?? 'kit'
  const skin = SKINS[look]
  const specimen = useContext(Specimen) && look === 'kit'
  const elementRef = useModal(props.open && !specimen)
  const { dialogRef } = props
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const onKeyDown = (event: KeyboardEvent<HTMLDialogElement>) => {
    props.onKeyDown?.(event)
    // 먼저 받은 자리(옛 겉 onKeyDown · 안쪽 칸)가 이미 막은 키는 팝업 몫이 아니다 — Enter 주 동작 · 팝업 키(되풀이 Esc 막음 · Tab 돌리기)로
    // 가지 않는다(팝업 키도 막은 키는 건드리지 않는다).
    if (event.defaultPrevented) return
    if (props.onEnter && props.kind !== 'confirm' && isSingleFieldEnter(event)) {
      event.preventDefault()
      props.onEnter()
      return
    }
    MODAL_PROPS.onKeyDown(event)
  }
  // 안쪽 <dialog>(표 전체 화면 · 기간 판)의 close · cancel 은 브라우저에서는 번지지 않지만 React 나무를 따라 이리로 올라온다 — 이 팝업
  // 자신의 것만 받는다(안쪽을 닫았는데 바깥 팝업까지 닫히지 않게). 안쪽 cancel 의 기본 동작도 막지 않는다.
  const onClose = (event: SyntheticEvent<HTMLDialogElement>) => {
    if (event.target === event.currentTarget) props.onClose()
  }
  const onCancel = (event: SyntheticEvent<HTMLDialogElement>) => {
    if (event.target !== event.currentTarget) return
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
      onCloseButton={closeButton}
      showBody={skin.mount === 'open' || props.open}
      tail={props.tail}
    >
      {props.children}
    </DialogFrame>
  )
  const box = {
    className: skin.root,
    'data-size': look === 'kit' ? (props.size ?? 'md') : props.dataSize,
    'data-kind': look === 'kit' ? (props.kind ?? 'form') : props.kind,
    'data-wide': props.wide || undefined,
    'data-key': props.name,
    'data-testid': props.testId,
    style: props.width || props.maxWidth ? { width: props.width, maxWidth: props.maxWidth } : undefined,
  }
  if (specimen) {
    // 견본 — 모달 여닫기 · 가림막 없이 제자리에 열린 채(같은 짜임 · 같은 겉).
    return (
      <dialog
        ref={(node) => {
          if (dialogRef) dialogRef.current = node
        }}
        open
        data-specimen=""
        aria-labelledby={titleId}
        {...box}
      >
        {frame}
      </dialog>
    )
  }
  // 팝업은 늘 촘촘(원칙 문서 3장 화면 종류 표 — 보는 화면 안에서 열려도) — 밀도 표지가 덩이 사이 · 상자 안 여백을 그 값으로 읽게 한다.
  return (
    <dialog
      ref={(node) => {
        elementRef.current = node
        if (dialogRef) dialogRef.current = node
      }}
      {...box}
      data-density="work"
      aria-labelledby={titleId}
      onClose={onClose}
      onCancel={onCancel}
      {...MODAL_PROPS}
      onKeyDown={onKeyDown}
    >
      {skin.mount === 'frame' || props.open ? frame : null}
    </dialog>
  )
}

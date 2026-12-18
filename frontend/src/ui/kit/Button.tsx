// Purpose: 공용 단추 부품(규격 K5) — 종류(주 · 보조 · 바탕 없음 · 위험) · 크기(sm · md · lg) · 그림 · 잠긴 까닭 풍선 · 일하는 중 흐림 · 내려받기 고리 · 여는 단추 표지를 한 벌로 그린다.
// 주 단추(칠함)는 한 작업 단위에 하나(규칙집 칠한 단추 하나 — 화면이 지킨다). 잠긴 단추는 까닭 풍선이 있으면 초점을 받아야 풍선을 열므로 진짜
// disabled 대신 aria-disabled 로 잠그고 누름을 막는다(UI-INP-07). 일하는 중은 흐림만 — 스피너를 두지 않는다. 그림만 단추는 이름을 풍선으로.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 꼴(짜임 · 클래스 · 풍선 길)을 그대로 그려 꼴 바뀜 0 으로 한 벌에 모은다(팝업 선례 —
// Dialog). 화면의 단추 부품은 이름만 남은 얇은 감싸개로 이 부품을 부르고(kitCoverage 장부), 겉 입힘(규격 ④)에서 'kit' 하나로 걷는다.
import type { AriaAttributes, KeyboardEvent, ReactNode, Ref } from 'react'
import { Icon } from '../Icon.tsx'
import { TipBubble, useTip } from '../Tip.tsx'
import './button.css'

export type ButtonKind = 'primary' | 'secondary' | 'tertiary' | 'danger'
/** 높이 단계 — 작은 24 · 보통 32 · 큰 40(규칙집 4장 「단추 높이」). */
export type ButtonSize = 'sm' | 'md' | 'lg'
/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type ButtonLook = 'kit' | LegacyButtonLook
export type LegacyButtonLook =
  | 'st'
  | 'stl'
  | 'adm'
  | 'admlink'
  | 'hs'
  | 'space'
  | 'calc'
  | 'pcd'
  | 'capa'
  | 'pick'
  | 'tool'
  | 'bar'
  | 'glyph'
  | 'copy'
  | 'map3d'
  | 'more3d'

/** 화면이 고르는 정해 둔 변형(규격 K5). */
type ButtonVariant = {
  label: string
  kind?: ButtonKind | undefined
  size?: ButtonSize | undefined
  icon?: string | null | undefined
  /** 그림만(아는 도구 · 상태 표지만 — 이름은 풍선과 접근성 이름). */
  iconOnly?: boolean | undefined
  disabled?: boolean | undefined
  busy?: boolean | undefined
  /** 잠긴 까닭(잠긴 동안만 풍선). */
  why?: string | null | undefined
  /** 단추 풍선 — 누르면 무엇이 되는지(잠긴 까닭이 있으면 그것이 먼저). */
  help?: string | null | undefined
  stretch?: boolean | undefined
  type?: 'button' | 'submit' | undefined
  /** 고리 단추(내려받기) — 주면 <a> 로 그린다. */
  href?: string | undefined
  download?: string | boolean | undefined
  /** 좁은 창에서 걷는 글 몫(label 안의 조각) — 원래 이름은 접근성 이름 · 풍선에 남는다. */
  cut?: string | undefined
  /** 판을 여닫는 단추 — 지금 열렸나 · 여는 판의 id. */
  expanded?: boolean | undefined
  controls?: string | undefined
  /** 여는 것이 메뉴일 때(aria-haspopup). */
  opens?: 'menu' | undefined
  /** 켜고 끄는 단추 — 지금 켰나. */
  pressed?: boolean | undefined
  /** 이 단추와 같은 일을 하는 글쇠(aria-keyshortcuts). */
  shortcut?: string | undefined
  /** 값 표지(숨긴 칸 수 등) — 0 · 없으면 표지 없음. */
  count?: number | undefined
  name?: string | undefined
  testId?: string | undefined
  onClick?: (() => void) | undefined
  onKeyDown?: ((event: KeyboardEvent<HTMLButtonElement>) => void) | undefined
  buttonRef?: Ref<HTMLButtonElement> | undefined
  /** 단추 글 뒤에 붙는 것(「<동사> ▾」 의 ▾ 등). */
  trailing?: ReactNode
}

/** 옮기는 동안만 여는 탈출구 — 옛 겉(look)과 함께만 쓴다. */
type LegacyHatches = {
  look: LegacyButtonLook
  /** 그 자리 CSS 가 읽는 클래스(옛 겉 pcd · capa 만). */
  className?: string | undefined
  /** 글꼴 아이콘이 아닌 그림(편집 표 막대의 선 그림). */
  glyph?: ReactNode
  /** 글이 아닌 단추 속(옛 겉 stl — 부르는 쪽이 자식으로 준 것). */
  face?: ReactNode
  /** 위험 표지 — 종류와 따로 다는 옛 겉 stl 만(규격은 kind danger). */
  danger?: boolean | undefined
}
type NoHatches = { look?: 'kit' | undefined } & { [K in Exclude<keyof LegacyHatches, 'look'>]?: never }

export type ButtonProps = ButtonVariant & (NoHatches | LegacyHatches)

type Marks = Record<`data-${string}`, string | number | boolean | undefined>
type Held = ButtonVariant & Partial<Omit<LegacyHatches, 'look'>>
type Skin = {
  root: (props: Held) => string
  marks?: (props: Held) => Marks
  /** 단추 글 — span: <span> 안, bare: 글 그대로. */
  text: 'span' | 'bare'
  /** 접근성 이름(aria-label)을 늘 따로 다나 — 아니면 글이 보이지 않거나(그림만) 줄인(cut) 때만. */
  named?: boolean
  /** 일하는 중이면 잠그나. */
  busyLocks: boolean
  /** 일하는 중 표지(aria-busy)를 다나. */
  busyMark: boolean
  /** 일하는 중 그림 — 없으면 그림 그대로. */
  busyIcon?: (props: Held) => ReactNode
  /** 잠근 채 풍선을 여는 길 — soft: 단추가 초점을 받음(aria-disabled), wrap: 감싼 칸이 초점을 받음, none: 마우스만. */
  lock: 'soft' | 'wrap' | 'none'
  /** 풍선 — wrap: 감싼 칸이 마우스 · 초점을 받음, self: 단추가 받고 풍선은 곁에, title: 브라우저 title. */
  tip: 'wrap' | 'self' | 'title'
  /** 풍선 글 — help: 주는 풍선 글, label: 단추 이름. */
  tipText: 'help' | 'label'
  markdown?: boolean
  /** 단추가 풍선을 가리키는 때(aria-describedby) — held: 풍선 글이 있는 동안, open: 뜬 동안, none: 없음(감싼 칸이 가리키거나 이름과 같음). */
  describe: 'held' | 'open' | 'none'
  /** 누르면 풍선을 걷나(도구 단추). */
  pressHides?: boolean
  /** 감싼 칸 — 풍선이 없어도 두는 겉은 always. */
  wrap?: { className?: string; marks?: (props: Held) => Marks; always?: boolean }
  cutClass?: string
  countClass?: string
  /** 잠긴 까닭(why)이 있는 동안만 규격처럼 단추가 초점을 받고(soft) 곁 풍선을 연다 — 그 밖(켜짐 · 까닭 없는 잠김)은 이 겉 그대로. */
  lockTip?: boolean
}

const kindOf = (props: Held) => props.kind ?? 'secondary'
const stretchOf = (props: Held) => props.stretch || undefined

const SKINS: Record<ButtonLook, Skin> = {
  kit: {
    root: () => 'kit-btn',
    marks: (props) => ({
      'data-kind': kindOf(props),
      'data-size': props.size ?? 'md',
      'data-icon-only': props.iconOnly || undefined,
      'data-stretch': stretchOf(props),
      'data-busy': props.busy || undefined,
    }),
    text: 'span',
    busyLocks: true,
    busyMark: true,
    lock: 'soft',
    tip: 'self',
    tipText: 'help',
    describe: 'held',
    wrap: { className: 'kit-btn-tipwrap', marks: (props) => ({ 'data-stretch': stretchOf(props) }) },
    cutClass: 'kit-btn-cut',
    countClass: 'kit-btn-count',
  },
  // 공용 위젯 꼴(ui/controls) — 지금 st.button(help=) 풍선(마크다운)을 감싼 칸이 연다.
  st: {
    root: () => 'st-button',
    marks: (props) => ({ 'data-kind': kindOf(props), 'data-width': props.stretch ? 'stretch' : 'content', 'data-busy': props.busy || undefined }),
    text: 'span',
    busyLocks: false,
    busyMark: true,
    lock: 'none',
    tip: 'wrap',
    tipText: 'help',
    markdown: true,
    describe: 'open',
    wrap: { className: 'st-tipwrap', marks: (props) => ({ 'data-width': props.stretch ? 'stretch' : 'content' }) },
  },
  // 지금 앱 꼴(ui/stlike) — 위험은 종류가 아니라 표지, 일하는 중은 도는 표지.
  stl: {
    root: (props) => `stl-button stl-button-${kindOf(props)}`,
    marks: (props) => ({ 'data-stretch': stretchOf(props), 'data-danger': props.danger || undefined, 'data-busy': props.busy || undefined }),
    text: 'span',
    busyLocks: true,
    busyMark: false,
    busyIcon: () => <span className="stl-spinner" aria-hidden="true" />,
    lock: 'soft',
    tip: 'wrap',
    tipText: 'help',
    describe: 'held',
    wrap: { className: 'stl-tipwrap', marks: (props) => ({ 'data-stretch': stretchOf(props) }) },
  },
  adm: {
    root: () => 'adm-button',
    marks: (props) => ({ 'data-kind': kindOf(props) }),
    text: 'span',
    named: true,
    busyLocks: false,
    busyMark: false,
    lock: 'wrap',
    tip: 'wrap',
    tipText: 'help',
    describe: 'none',
    wrap: { className: 'adm-help-wrap', always: true },
    cutClass: 'adm-cut',
  },
  // Admin 내려받기 고리 — 풍선이 있을 때만 감싼다.
  admlink: {
    root: () => 'adm-button',
    marks: () => ({ 'data-kind': 'secondary' }),
    text: 'span',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'wrap',
    tipText: 'help',
    describe: 'none',
    wrap: {},
    cutClass: 'adm-cut',
  },
  hs: {
    root: (props) => (props.kind === 'primary' ? 'hs-button hs-button-primary' : 'hs-button'),
    text: 'span',
    busyLocks: true,
    busyMark: true,
    busyIcon: (props) => (props.icon ? <Icon name="progress_activity" className="hs-spin" /> : null),
    lock: 'wrap',
    tip: 'wrap',
    tipText: 'help',
    describe: 'none',
    wrap: { className: 'hs-tipped' },
  },
  // Space 도면 편집기 — 잠긴 단추도 마우스를 올리면 까닭 풍선(지금 st.button(disabled=True, help=)).
  space: {
    root: (props) => `st-button st-button-${kindOf(props)}${props.stretch ? ' st-stretch' : ''}`,
    text: 'span',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'self',
    tipText: 'help',
    markdown: true,
    describe: 'open',
  },
  calc: {
    root: (props) => `calc-button${props.stretch ? ' calc-button-wide' : props.size === 'sm' ? ' calc-button-small' : ''}`,
    text: 'span',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'wrap',
    tipText: 'help',
    describe: 'none',
  },
  pcd: {
    root: (props) => `pcd-tertiary ${props.className ?? ''}`,
    text: 'span',
    busyLocks: false,
    busyMark: false,
    lock: 'wrap',
    tip: 'wrap',
    tipText: 'help',
    describe: 'none',
    wrap: { className: 'pcd-tertiary-wrap', always: true },
  },
  // 기준 정보 작업 줄 — 바깥 틀 단추 클래스를 부르는 쪽이 준다.
  capa: {
    root: (props) => props.className ?? 'capa-button',
    text: 'bare',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'self',
    tipText: 'help',
    describe: 'held',
  },
  // 편집 표 「열 n개 숨김」 — 값 표지는 글이 말하고 data-count 로만 남긴다.
  pick: {
    root: () => 'capa-button',
    marks: (props) => ({ 'data-count': props.count }),
    text: 'bare',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'title',
    tipText: 'help',
    describe: 'none',
  },
  // 읽기 표 막대 — 이름은 풍선(누르면 걷음).
  tool: {
    root: () => 'capa-tool',
    text: 'span',
    named: true,
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'self',
    tipText: 'label',
    describe: 'none',
    pressHides: true,
    countClass: 'capa-tool-count',
  },
  // 편집 표 막대 — 잠긴 단추의 이름 풍선은 감싼 칸이 연다.
  bar: {
    root: () => 'capa-tool',
    text: 'span',
    named: true,
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'wrap',
    tipText: 'label',
    describe: 'open',
    pressHides: true,
    wrap: { className: 'cg-bar-slot' },
    countClass: 'capa-tool-count',
  },
  // 편집 표 막대의 선 그림 단추(「단축키」).
  glyph: {
    root: () => 'cg-tb-btn cg-tb-glyph',
    text: 'span',
    named: true,
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'title',
    tipText: 'label',
    describe: 'none',
  },
  copy: {
    root: () => 'capa-diag-copy-button',
    text: 'bare',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'title',
    tipText: 'help',
    describe: 'none',
  },
  // 3D 보기 둘레 — 「지도」 · 「개선 카드」(켜고 끔 — 가정 배치면 까닭 풍선과 함께 잠김) · 데이터 판 「더 보기」.
  map3d: {
    root: () => 'capa-space3d-mapbtn',
    text: 'span',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'title',
    tipText: 'help',
    describe: 'none',
    lockTip: true,
  },
  more3d: {
    root: () => 'capa-space3d-more',
    text: 'bare',
    busyLocks: false,
    busyMark: false,
    lock: 'none',
    tip: 'title',
    tipText: 'help',
    describe: 'none',
  },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const BUTTON_LOOKS = Object.keys(SKINS) as ButtonLook[]

/** 단추 글 — `cut` 조각은 좁은 창에서 걷는다(글은 늘 이름 전체라 찾기 · 읽기 이름은 그대로). */
function Face(props: { label: string; cut?: string | undefined; cutClass?: string | undefined }) {
  const at = props.cut && props.cutClass ? props.label.indexOf(props.cut) : -1
  if (!props.cut || at < 0) return <>{props.label}</>
  return (
    <>
      {props.label.slice(0, at)}
      <span className={props.cutClass}>{props.cut}</span>
      {props.label.slice(at + props.cut.length)}
    </>
  )
}

/** 잠긴 까닭 풍선을 다는 겉(lockTip)이 까닭과 함께 잠긴 동안의 겉 — 초점을 받는 잠김(soft) · 곁 풍선(self) · 풍선을 가리킴(held). */
function lockedSkin(skin: Skin, props: ButtonProps): Skin {
  const locked = Boolean(props.disabled || (props.busy && skin.busyLocks))
  return skin.lockTip && locked && props.why ? { ...skin, lock: 'soft', tip: 'self', describe: 'held' } : skin
}

export function Button(props: ButtonProps) {
  const skin = lockedSkin(SKINS[props.look ?? 'kit'], props)
  const { buttonRef } = props
  const tip = useTip('center')
  const locked = Boolean(props.disabled || (props.busy && skin.busyLocks))
  const spoken = (locked ? props.why : null) || props.help || null
  // 글이 보이지 않는 규격 단추(그림만) · 글을 줄인 단추는 풍선이 원래 이름이다.
  const shortened = Boolean(props.cut && skin.cutClass)
  const tipText = skin.tipText === 'label' ? props.label : (spoken ?? (shortened || (props.iconOnly && skin === SKINS.kit) ? props.label : null))
  const bubble = skin.tip === 'title' ? null : tipText
  // 까닭 풍선이 있는 잠긴 단추는 초점을 받아야 풍선을 연다 — 진짜 disabled 대신 aria-disabled 로 잠그거나(soft) 감싼 칸이 초점을 받는다(wrap).
  const softLock = locked && skin.lock === 'soft' && Boolean(spoken)
  const wrapHolds = Boolean(bubble) && locked && skin.lock === 'wrap'
  const handlers = bubble && skin.tip === 'self' ? tip.handlers : null
  const marks = skin.marks?.(props)
  const common: AriaAttributes & Marks & { className: string; title?: string | undefined } = {
    className: skin.root(props),
    ...marks,
    'data-key': props.name,
    'data-testid': props.testId,
    title: skin.tip === 'title' ? (tipText ?? undefined) : undefined,
    'aria-label': skin.named || shortened || props.iconOnly ? props.label : undefined,
    'aria-describedby': bubble && (skin.describe === 'held' || (skin.describe === 'open' && tip.open)) ? tip.id : undefined,
    'aria-haspopup': props.opens,
    'aria-expanded': props.expanded,
    'aria-controls': props.controls,
    'aria-pressed': props.pressed,
    'aria-keyshortcuts': props.shortcut,
  }
  const face = props.face ?? <Face label={props.label} cut={props.cut} cutClass={skin.cutClass} />
  const inside = (
    <>
      {props.glyph ?? (props.busy && skin.busyIcon ? skin.busyIcon(props) : <Icon name={props.icon} />)}
      {props.iconOnly ? null : skin.text === 'span' ? <span>{face}</span> : face}
      {skin.countClass && props.count ? (
        <span className={skin.countClass} data-testid="capa-tool-count">
          {props.count}
        </span>
      ) : null}
      {props.trailing}
    </>
  )
  const control =
    props.href && !locked ? (
      <a {...common} {...handlers} href={props.href} download={props.download}>
        {inside}
      </a>
    ) : (
      <button
        {...common}
        {...handlers}
        ref={buttonRef}
        type={props.type ?? 'button'}
        disabled={locked && !softLock}
        aria-disabled={softLock || undefined}
        aria-busy={(skin.busyMark && props.busy) || undefined}
        onClick={() => {
          if (locked) return
          if (skin.pressHides) tip.hide()
          props.onClick?.()
        }}
        onKeyDown={
          handlers || props.onKeyDown
            ? (event) => {
                handlers?.onKeyDown(event)
                props.onKeyDown?.(event)
              }
            : undefined
        }
      >
        {inside}
      </button>
    )
  const balloon = bubble ? <TipBubble tip={tip} text={bubble} markdown={skin.markdown} /> : null
  const wrap = skin.wrap
  if (!wrap || !(balloon || wrap.always)) {
    return (
      <>
        {control}
        {balloon}
      </>
    )
  }
  return (
    <span
      className={wrap.className}
      {...wrap.marks?.(props)}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 꺼진 단추는 초점을 받지 못해 감싼 칸이 키보드 자리를 갖는다(UI-INP-07)
      tabIndex={wrapHolds ? 0 : undefined}
      aria-describedby={wrapHolds ? tip.id : undefined}
      {...(bubble && skin.tip === 'wrap' ? tip.handlers : {})}
    >
      {control}
      {balloon}
    </span>
  )
}

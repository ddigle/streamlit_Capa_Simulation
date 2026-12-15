// Purpose: 공용 펼침 부품(규격 K11) — 머리 한 줄(세모 · 그림 · 이름)을 누르면 아래 몸을 펴고 접는다. 열림은 부르는 쪽이 쥐고, 접힌 몸의 속은 기본으로 그려 둔다(안의 글 칸 값을 지킴).
// 접는 길이 셋이다 — keep(속을 그려 두고 숨김 — 기본) · empty(속만 걷음 — 속이 무거운 자리 lazy) · drop(몸째 걷음 — 옛 겉만).
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx) — 그 자리 짜임 · 클래스 · 접는 길을 그대로 그린다. 머리 속은 펼침 머리 한 벌(ui/ExpanderHead).
import { useId, type ReactNode, type Ref } from 'react'
import { ExpanderHeadParts } from '../ExpanderHead.tsx'
import { Icon } from '../Icon.tsx'
import './expander.css'

export type LegacyExpanderLook = 'st' | 'stl' | 'calc' | 'stc' | 'space' | 'pcd' | 'adm' | 'hs' | 'shk' | 'out' | 'home' | 'cs'

type ExpanderVariant = {
  label: ReactNode
  /** 상자의 접근성 이름 — 머리 글만으로 어느 것인지 모자랄 때. */
  boxLabel?: string | undefined
  icon?: string | null | undefined
  children: ReactNode
  name?: string | undefined
  testId?: string | undefined
  /** 화면이 다시 읽는 동안 머리만 천천히 흐린다(ui/stale.ts staleMark). */
  staleSlow?: 'true' | undefined
}
type Held = { open: boolean; onToggle: (open: boolean) => void }
export type ExpanderProps = ExpanderVariant &
  (
    | (Held & { look?: 'kit' | undefined; /** 접힌 동안 속을 그리지 않는다(속이 무거운 자리). */ lazy?: boolean | undefined; boxRef?: never; place?: never })
    | (Held & { look: Exclude<LegacyExpanderLook, 'home' | 'out'>; lazy?: never; boxRef?: never; place?: never })
    /** 브라우저가 열림을 쥐는 <details> — HOME 펼침 · 진척 비교의 「지금 범위 밖 공정」. `place` 는 화면이 자리를 잡는 클래스. */
    | { look: 'home' | 'out'; open?: never; onToggle?: never; lazy?: never; boxRef?: Ref<HTMLDetailsElement> | undefined; place?: string | undefined }
  )

type Skin = {
  tag: 'section' | 'div' | 'details'
  root: string
  head?: string
  /** 몸 칸 — 없으면 속을 머리 바로 뒤에 둔다. */
  body?: string
  closed: 'keep' | 'empty' | 'drop'
  /** 머리가 몸을 가리키나(aria-controls). */
  controls?: boolean
  face: 'parts' | 'kit' | 'chevron-end' | 'span' | 'bare'
}

const SKINS: Record<'kit' | LegacyExpanderLook, Skin> = {
  kit: { tag: 'section', root: 'kit-exp', head: 'kit-exp-head', body: 'kit-exp-body', closed: 'keep', controls: true, face: 'kit' },
  st: { tag: 'section', root: 'st-expander capa-exp', head: 'st-expander-head capa-exp-head', body: 'st-expander-body', closed: 'keep', controls: true, face: 'parts' },
  stl: { tag: 'section', root: 'stl-expander capa-exp', head: 'stl-expander-head capa-exp-head', body: 'stl-expander-body', closed: 'keep', controls: true, face: 'parts' },
  // 머리를 품은 칸(capa-stale-split)은 화면이 다시 읽는 동안 펼침 머리만 천천히 흐린다(styles/screens.css).
  calc: {
    tag: 'section',
    root: 'calc-expander capa-exp capa-stale-split',
    head: 'calc-expander-head capa-exp-head capa-stale-head',
    body: 'calc-expander-body',
    closed: 'empty',
    controls: true,
    face: 'parts',
  },
  stc: { tag: 'section', root: 'stc-expander capa-exp', head: 'stc-expander-head capa-exp-head', body: 'stc-expander-body', closed: 'empty', controls: true, face: 'parts' },
  space: { tag: 'section', root: 'st-expander capa-exp', head: 'st-expander-head capa-exp-head', body: 'st-expander-body', closed: 'empty', controls: true, face: 'parts' },
  pcd: {
    tag: 'section',
    root: 'pcd-expander capa-exp capa-stale-split',
    head: 'pcd-expander-head capa-exp-head capa-stale-head',
    body: 'pcd-expander-body',
    closed: 'drop',
    controls: true,
    face: 'parts',
  },
  // Admin — 그림이 앞, 세모가 줄 끝.
  adm: { tag: 'section', root: 'adm-expander', head: 'adm-expander-head', body: 'adm-expander-body', closed: 'drop', face: 'chevron-end' },
  hs: { tag: 'div', root: 'hs-expander capa-exp', head: 'hs-expander-head capa-exp-head', body: 'hs-expander-body', closed: 'drop', face: 'parts' },
  shk: {
    tag: 'details',
    root: 'shk-expander capa-exp capa-stale-split',
    head: 'capa-exp-head capa-stale-head',
    body: 'shk-expander-body',
    closed: 'keep',
    face: 'parts',
  },
  out: { tag: 'details', root: 'shk-prog-out', closed: 'keep', face: 'bare' },
  home: { tag: 'details', root: 'capa-home-expander capa-stale-split', head: 'capa-stale-head', body: 'capa-home-expander-body', closed: 'keep', face: 'span' },
  cs: { tag: 'details', root: 'cs-expander', closed: 'keep', face: 'bare' },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const EXPANDER_LOOKS = (Object.keys(SKINS) as (keyof typeof SKINS)[]).filter((look) => look !== 'kit')

function Face(props: { face: Skin['face']; open: boolean; label: ReactNode; icon?: string | null | undefined }) {
  const { face, open, label, icon } = props
  if (face === 'parts') return <ExpanderHeadParts icon={icon} open={open} label={label} />
  if (face === 'bare') return <>{label}</>
  if (face === 'span') return <span className="capa-home-expander-label">{label}</span>
  if (face === 'chevron-end') {
    return (
      <>
        <Icon name={icon} />
        <span>{label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="adm-expander-chevron" />
      </>
    )
  }
  return (
    <>
      <Icon name={open ? 'keyboard_arrow_down' : 'keyboard_arrow_right'} className="kit-exp-arrow" />
      <Icon name={icon} />
      <span className="kit-exp-label">{label}</span>
    </>
  )
}

export function Expander(props: ExpanderProps) {
  const skin = SKINS[props.look ?? 'kit']
  const bodyId = useId()
  const open = Boolean(props.open)
  const face = <Face face={skin.face} open={open} label={props.label} icon={props.icon} />
  const iconMark = skin.face === 'parts' && props.icon ? '' : undefined
  if (skin.tag === 'details') {
    const { onToggle, boxRef } = props
    return (
      <details
        ref={boxRef}
        className={props.place ? `${skin.root} ${props.place}` : skin.root}
        open={props.open}
        aria-label={props.boxLabel}
        data-key={props.name}
        data-testid={props.testId}
        onToggle={onToggle ? (event) => onToggle(event.currentTarget.open) : undefined}
      >
        <summary className={skin.head} data-icon={iconMark}>
          {face}
        </summary>
        {skin.body ? <div className={skin.body}>{props.children}</div> : props.children}
      </details>
    )
  }
  const Root = skin.tag
  const closed = props.lazy ? 'empty' : skin.closed
  return (
    <Root className={skin.root} aria-label={props.boxLabel} data-key={props.name} data-testid={props.testId} data-open={open || undefined}>
      <button
        type="button"
        className={skin.head}
        data-icon={iconMark}
        data-stale-slow={props.staleSlow}
        aria-expanded={open}
        aria-controls={skin.controls ? bodyId : undefined}
        onClick={() => props.onToggle?.(!open)}
      >
        {face}
      </button>
      {open || closed !== 'drop' ? (
        <div className={skin.body} id={skin.controls ? bodyId : undefined} hidden={!open}>
          {open || closed === 'keep' ? props.children : null}
        </div>
      ) : null}
    </Root>
  )
}

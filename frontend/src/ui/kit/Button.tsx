// Purpose: 공용 단추 부품(규격 K5) — 종류(주 · 보조 · 바탕 없음 · 위험) · 크기(sm · md) · 그림 · 잠긴 까닭 풍선 · 일하는 중 흐림 · 내려받기 고리를 한 벌로 그린다.
// 주 단추(칠함)는 한 작업 단위에 하나(규칙집 칠한 단추 하나 — 화면이 지킨다). 잠긴 단추는 까닭 풍선이 있으면 초점을 받아야 풍선을 열므로 진짜
// disabled 대신 aria-disabled 로 잠그고 누름을 막는다(UI-INP-07). 일하는 중은 흐림만 — 스피너를 두지 않는다. 그림만 단추는 이름을 풍선으로.
import type { ReactNode } from 'react'
import { Icon } from '../Icon.tsx'
import { TipBubble, useTip } from '../Tip.tsx'
import './button.css'

export type ButtonKind = 'primary' | 'secondary' | 'tertiary' | 'danger'
export type ButtonSize = 'sm' | 'md'

export type ButtonProps = {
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
  stretch?: boolean | undefined
  type?: 'button' | 'submit' | undefined
  /** 고리 단추(내려받기) — 주면 <a> 로 그린다. */
  href?: string | undefined
  download?: string | boolean | undefined
  name?: string | undefined
  testId?: string | undefined
  onClick?: (() => void) | undefined
  /** 단추 글 뒤에 붙는 것(「<동사> ▾」 의 ▾ 등). */
  trailing?: ReactNode
}

export function Button(props: ButtonProps) {
  const tip = useTip('center')
  const locked = Boolean(props.disabled || props.busy)
  const why = locked ? (props.why ?? null) : null
  const tipText = why ?? (props.iconOnly ? props.label : null)
  // 까닭 풍선이 있는 잠긴 단추는 초점을 받아야 풍선을 연다 — 진짜 disabled 대신 aria-disabled 로 잠근다.
  const softLock = locked && Boolean(why)
  const common = {
    className: 'kit-btn',
    'data-kind': props.kind ?? 'secondary',
    'data-size': props.size ?? 'md',
    'data-icon-only': props.iconOnly || undefined,
    'data-stretch': props.stretch || undefined,
    'data-busy': props.busy || undefined,
    'data-key': props.name,
    'data-testid': props.testId,
    'aria-label': props.iconOnly ? props.label : undefined,
    'aria-describedby': tipText ? tip.id : undefined,
    ...(tipText ? tip.handlers : {}),
  }
  const inside = (
    <>
      <Icon name={props.icon} />
      {props.iconOnly ? null : <span>{props.label}</span>}
      {props.trailing}
    </>
  )
  const control =
    props.href && !locked ? (
      <a {...common} href={props.href} download={props.download}>
        {inside}
      </a>
    ) : (
      <button
        {...common}
        type={props.type ?? 'button'}
        disabled={locked && !softLock}
        aria-disabled={softLock || undefined}
        aria-busy={props.busy || undefined}
        onClick={() => {
          if (!locked) props.onClick?.()
        }}
      >
        {inside}
      </button>
    )
  if (!tipText) return control
  return (
    <span className="kit-btn-tipwrap" data-stretch={props.stretch || undefined}>
      {control}
      <TipBubble tip={tip} text={tipText} />
    </span>
  )
}

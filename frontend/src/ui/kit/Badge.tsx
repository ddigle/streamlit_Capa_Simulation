// Purpose: 공용 배지 부품(규격 K13) — 색 + 글자로 상태를 짧게 말한다(누르지 않음). 색은 판정 셋(확보 · 경고 · 부족)과 중립 하나뿐이고, 색만으로 말하지 않게 글이 늘 있다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx) — 그 자리 클래스와 서버가 준 색 · 상태 낱말(mark)을 그대로 그린다.
import type { ReactNode } from 'react'
import { Icon } from '../Icon.tsx'
import './badge.css'

export type BadgeTone = 'neutral' | 'secure' | 'warning' | 'shortage'
export type LegacyBadgeLook = 'st' | 'stl' | 'pcd' | 'stc' | 'capa' | 'cs' | 'hs' | 'shk' | 'prog'

type BadgeVariant = {
  children: ReactNode
  icon?: string | null | undefined
  /** 브라우저 풍선 — 글 밖에 덧붙일 말이 있을 때만. */
  title?: string | undefined
  name?: string | undefined
}
export type BadgeProps = BadgeVariant &
  (
    | { look?: 'kit' | undefined; tone?: BadgeTone | undefined; mark?: never }
    /** 옛 겉 — `mark` 는 서버가 준 색 · 상태 낱말(그 자리 CSS 가 읽는다). */
    | { look: LegacyBadgeLook; tone?: never; mark?: string | undefined }
  )

type Skin = { className: string; mark?: 'data-color' | 'data-status' | 'data-tone'; known?: ReadonlySet<string> }

const SKINS: Record<LegacyBadgeLook, Skin> = {
  st: { className: 'st-badge', mark: 'data-color' },
  stl: { className: 'stl-badge', mark: 'data-color' },
  // 공정 Capa 상세는 모르는 색을 회색으로 그린다.
  pcd: { className: 'pcd-badge', mark: 'data-color', known: new Set(['gray', 'blue', 'green', 'orange', 'red', 'violet', 'yellow']) },
  stc: { className: 'stc-badge', mark: 'data-color' },
  capa: { className: 'capa-badge', mark: 'data-color' },
  cs: { className: 'capa-badge cs-badge', mark: 'data-color' },
  hs: { className: 'hs-badge' },
  shk: { className: 'shk-badge', mark: 'data-status' },
  prog: { className: 'shk-prog-badge', mark: 'data-tone' },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const BADGE_LOOKS = Object.keys(SKINS) as LegacyBadgeLook[]

export function Badge(props: BadgeProps) {
  const skin = props.look && props.look !== 'kit' ? SKINS[props.look] : null
  const marks = skin
    ? skin.mark && { [skin.mark]: skin.known && !skin.known.has(props.mark ?? '') ? 'gray' : props.mark }
    : { 'data-tone': props.tone ?? 'neutral' }
  return (
    <span className={skin?.className ?? 'kit-badge'} {...marks} title={props.title} data-key={props.name}>
      <Icon name={props.icon} />
      {props.children}
    </span>
  )
}

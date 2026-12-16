// Purpose: 공용 칩 부품(규격 K13) — 고른 값 · 짧은 상태 하나를 알약으로 보인다. 「빼기」(onRemove)를 주면 칩 끝 그림 단추가 그 값을 뺀다.
// 누르면 켜고 끄는 칩은 이 부품이 아니라 칩 고르기(Pills)다. look 은 옮기는 동안만 쓰는 옛 겉 이름(단추 선례 — Button.tsx).
import type { ReactNode } from 'react'
import { Icon } from '../Icon.tsx'
import './chip.css'

export type LegacyChipLook = 'st' | 'calc' | 'eq' | 'pcd' | 'cs' | 'hs' | 'shk' | 'smg' | 'band' | 'map3d' | 'map3dMark'

type ChipVariant = {
  /** 칩 글 — 빼기 단추의 접근성 이름(「<글> 빼기」)도 여기서 짓는다. */
  text: string
  icon?: string | null | undefined
  /** 켠 값(옅은 바탕 + 테두리). */
  on?: boolean | undefined
  /** 빼기 — 주면 칩 끝에 「×」 그림 단추. */
  onRemove?: (() => void) | undefined
  disabled?: boolean | undefined
}
export type ChipProps = ChipVariant &
  (
    | { look?: 'kit' | undefined; mark?: never; lead?: never }
    /** 옛 겉 — `mark` 는 그 자리 CSS 가 읽는 상태 낱말, `lead` 는 글 앞 그림(3D 보기의 테 표지). */
    | { look: LegacyChipLook; mark?: string | boolean | undefined; lead?: ReactNode }
  )

type Skin = { className: string; mark?: 'data-status' | 'data-tone' | 'data-absent' | 'data-ring' | 'data-mark'; text?: 'span'; remove?: string }

const SKINS: Record<LegacyChipLook, Skin> = {
  st: { className: 'st-chip' },
  calc: { className: 'calc-chip' },
  eq: { className: 'eq-chip' },
  pcd: { className: 'pcd-chip', remove: 'pcd-chip-x' },
  cs: { className: 'cs-chip', text: 'span' },
  // 설정에 없는 공정(옛 값)은 흐린 칩.
  hs: { className: 'hs-chip', text: 'span', mark: 'data-absent' },
  shk: { className: 'shk-chip capa-figure', mark: 'data-status' },
  smg: { className: 'smg-calc-chip', mark: 'data-tone' },
  band: { className: 'capa-band-chip' },
  map3d: { className: 'capa-space3d-chip', mark: 'data-ring' },
  // 3D 데이터 창의 덧표시(테가 아닌 표지) 칩.
  map3dMark: { className: 'capa-space3d-chip', mark: 'data-mark' },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const CHIP_LOOKS = Object.keys(SKINS) as LegacyChipLook[]

export function Chip(props: ChipProps) {
  const skin = props.look && props.look !== 'kit' ? SKINS[props.look] : null
  const marks = skin ? skin.mark && { [skin.mark]: props.mark || undefined } : { 'data-on': props.on || undefined }
  return (
    <span className={skin?.className ?? 'kit-chip'} {...marks}>
      {props.lead}
      <Icon name={props.icon} />
      {!skin || skin.text === 'span' ? <span>{props.text}</span> : props.text}
      {props.onRemove ? (
        <button type="button" className={skin ? skin.remove : 'kit-chip-x'} aria-label={`${props.text} 빼기`} disabled={props.disabled} onClick={props.onRemove}>
          <Icon name="close" />
        </button>
      ) : null}
    </span>
  )
}

// Purpose: 공용 칩 고르기 부품(규격 K6) — 떨어진 칩을 눌러 켜고 끈다. 여럿을 켜거나, 하나만 켜고 다시 눌러 비우거나, 낱말 하나를 값으로 적는 자리 — 무엇이 켜졌는지(selected)와 누른 뒤 일은 부르는 쪽이 쥔다.
// 늘 하나가 골라져 있는 보기 · 종류는 고르기 묶음(Segmented)이다. look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx).
import type { ReactNode } from 'react'
import { TipBubble, useTip } from '../Tip.tsx'
import './pills.css'

export type LegacyPillsLook = 'pcd' | 'space' | 'cs' | 'eqm' | 'home'

export type PillOption = {
  value: string
  label: string
  disabled?: boolean | undefined
  /** 풍선 — 누르면 무엇이 되는지나 잠긴 까닭. */
  help?: string | null | undefined
  /** 옛 값 표지(점선 테). */
  dashed?: boolean | undefined
  /** 이름 앞 그림 표지(분류 색 점 등 — 그림만, 이름은 label 이 말한다). */
  mark?: ReactNode
  name?: string | undefined
}
export type PillsProps = {
  label: string
  options: readonly PillOption[]
  selected: readonly string[]
  /** 누른 칩의 값과 차례 — 켜고 끄는 일은 부르는 쪽. */
  onPress: (value: string, index: number) => void
  disabled?: boolean | undefined
  name?: string | undefined
  testId?: string | undefined
} & (
  | { look?: 'kit' | undefined; id?: never; tone?: never; columns?: never }
  /** 옛 겉 — `id` 는 이름표가 가리키는 칸, `tone` · `columns` 는 그 자리 CSS 가 읽는 표지. */
  | { look: LegacyPillsLook; id?: string | undefined; tone?: string | undefined; columns?: number | undefined }
)

type Skin = {
  tag: 'fieldset' | 'div'
  role?: 'group'
  root: string
  item: string
  /** 이름 — legend: 숨긴 이름표, label: aria-label, none: 곁 이름 줄이 말한다. */
  naming: 'legend' | 'label' | 'none'
  on?: 'data-on' | 'data-selected'
  /** 켬을 aria-pressed 로 말하나(HOME 은 칠한 종류 표지만). */
  pressed: boolean
}

const SKINS: Record<'kit' | LegacyPillsLook, Skin> = {
  kit: { tag: 'fieldset', root: 'kit-pills', item: 'kit-pill', naming: 'label', pressed: true },
  pcd: { tag: 'fieldset', root: 'pcd-pills', item: 'pcd-pill', naming: 'legend', on: 'data-on', pressed: true },
  space: { tag: 'fieldset', root: 'st-pills-options', item: 'st-pill', naming: 'label', on: 'data-selected', pressed: true },
  cs: { tag: 'fieldset', root: 'cs-pills', item: 'cs-pill', naming: 'legend', pressed: true },
  eqm: { tag: 'div', role: 'group', root: 'eqm-chips', item: 'eqm-chip', naming: 'label', pressed: true },
  home: { tag: 'div', root: 'capa-pill-row', item: 'capa-pill', naming: 'none', pressed: false },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const PILLS_LOOKS = (Object.keys(SKINS) as (keyof typeof SKINS)[]).filter((look) => look !== 'kit')

function Pill(props: { skin: Skin; option: PillOption; on: boolean; locked: boolean; onPress: () => void }) {
  const { skin, option, on } = props
  const tip = useTip('center')
  const marks = skin.on ? { [skin.on]: on || undefined } : skin.pressed ? {} : { 'data-kind': on ? 'primary' : 'secondary' }
  return (
    <>
      <button
        type="button"
        className={skin.item}
        aria-pressed={skin.pressed ? on : undefined}
        {...marks}
        data-key={option.name}
        data-dashed={option.dashed || undefined}
        disabled={props.locked}
        aria-describedby={option.help ? tip.id : undefined}
        onClick={props.onPress}
        {...(option.help ? tip.handlers : {})}
      >
        {option.mark ? (
          <span className="kit-pill-mark" aria-hidden="true">
            {option.mark}
          </span>
        ) : null}
        {option.label}
      </button>
      {option.help ? <TipBubble tip={tip} text={option.help} /> : null}
    </>
  )
}

export function Pills(props: PillsProps) {
  const skin = SKINS[props.look ?? 'kit']
  const common = {
    id: props.id,
    className: skin.root,
    role: skin.role,
    'aria-label': skin.naming === 'label' ? props.label : undefined,
    'data-key': props.name,
    'data-testid': props.testId,
    'data-tone': props.tone,
    'data-columns': props.columns,
  }
  const inside = (
    <>
      {skin.naming === 'legend' ? <legend className="capa-sr-only">{props.label}</legend> : null}
      {props.options.map((option, index) => (
        <Pill
          key={option.value || '(비움)'}
          skin={skin}
          option={option}
          on={props.selected.includes(option.value)}
          locked={Boolean(props.disabled || option.disabled)}
          onPress={() => props.onPress(option.value, index)}
        />
      ))}
    </>
  )
  return skin.tag === 'div' ? <div {...common}>{inside}</div> : <fieldset {...common}>{inside}</fieldset>
}

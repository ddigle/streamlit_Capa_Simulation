// Purpose: 공용 라디오 부품(규격 K6) — 이름이 길거나 곁글이 붙는 갈래 가운데 하나를 동그라미 목록으로 고른다. 브라우저 라디오라 묶음에 한 번 닿고 화살표 키로 옮긴다.
// 짧은 이름의 보기 · 종류 고르기는 고르기 묶음(Segmented)이다. look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx).
import { useId } from 'react'
import { Help, Tipped } from '../Tip.tsx'
import './radio.css'

export type LegacyRadioLook = 'stl' | 'stlbare' | 'space' | 'shk' | 'home'

export type RadioOption<V extends string = string> = {
  value: V
  label: string
  /** 이름 아래 곁글. */
  caption?: string | undefined
  /** 잠긴 까닭 — 주면 이 갈래만 잠근다. */
  why?: string | null | undefined
}
export type RadioProps<V extends string = string> = {
  label: string
  options: readonly RadioOption<V>[]
  value: V | null
  onChange: (value: V) => void
  /** 늘어놓는 방향 — 기본은 아래로. */
  row?: boolean | undefined
  help?: string | null | undefined
  name?: string | undefined
  testId?: string | undefined
  /** 목록을 다시 읽는 동안 흐린다(ui/stale.ts staleMark) — 그동안 고른 것을 받을지는 부르는 쪽. */
  stale?: 'true' | undefined
  look?: 'kit' | LegacyRadioLook | undefined
}

type Skin = {
  root: string
  /** 보이는 이름표 — 없으면 접근성 이름만. */
  title?: string
  titleSpan?: boolean
  list?: string
  item?: string
  input?: string
  dot?: string
  text?: string
  /** 글 칸 안에 이름 · 곁글을 나눠 두나. */
  nested?: string
  /** 라디오 칸에 값 글을 다나. */
  values?: boolean
  /** 라디오 묶음 이름 — 없으면 부품이 매긴다. */
  group?: string
  /** 라디오 칸이 갈래 이름만 말하나(곁글을 이름에 넣지 않음). */
  named?: boolean
}

const SKINS: Record<'kit' | LegacyRadioLook, Skin> = {
  kit: { root: 'kit-radio', title: 'kit-radio-label', titleSpan: true, list: 'kit-radio-list', item: 'kit-radio-item', input: 'kit-radio-input', dot: 'kit-radio-dot', text: 'kit-radio-text', nested: 'kit-radio-caption', values: true },
  stl: { root: 'stl-field', title: 'stl-label', list: 'stl-radio-list', item: 'stl-radio', dot: 'stl-radio-dot', text: 'stl-radio-text', nested: 'stl-caption' },
  // 이름표를 접은 목록(「이 등급으로 보기」 판).
  stlbare: { root: 'stl-radio-list', item: 'stl-radio', dot: 'stl-radio-dot', text: 'stl-radio-text', values: true },
  space: { root: 'st-radio', title: 'st-widget-label', titleSpan: true, list: 'st-radio-options', item: 'st-radio-option', dot: 'st-radio-dot', text: '', values: true },
  shk: { root: 'shk-radios', group: 'shk-level' },
  home: { root: 'capa-home-radio', item: 'capa-home-radio-item', text: 'capa-home-radio-text', nested: 'capa-caption', group: 'home_key_process_preset_pick', named: true },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const RADIO_LOOKS = (Object.keys(SKINS) as (keyof typeof SKINS)[]).filter((look) => look !== 'kit')

export function Radio<V extends string = string>(props: RadioProps<V>) {
  const group = useId()
  const kit = !props.look || props.look === 'kit'
  const skin = SKINS[props.look ?? 'kit']
  const items = props.options.map((option) => {
    const face = skin.nested ? (
      <>
        <span>{option.label}</span>
        {option.caption ? <span className={skin.nested}>{option.caption}</span> : null}
      </>
    ) : (
      option.label
    )
    const item = (
      <label key={option.value} className={skin.item} data-disabled={option.why ? true : undefined} title={kit ? undefined : (option.why ?? undefined)}>
        <input
          type="radio"
          name={skin.group ?? group}
          className={skin.input}
          aria-label={skin.named ? option.label : undefined}
          value={skin.values ? option.value : undefined}
          checked={option.value === props.value}
          disabled={Boolean(option.why)}
          onChange={() => props.onChange(option.value)}
        />
        {skin.dot ? <span className={skin.dot} aria-hidden="true" /> : null}
        {skin.text === undefined ? face : <span className={skin.text || undefined}>{face}</span>}
      </label>
    )
    return kit && option.why ? (
      <Tipped key={option.value} text={option.why} className="kit-radio-why" focusable>
        {item}
      </Tipped>
    ) : (
      item
    )
  })
  return (
    <div
      className={skin.root}
      role="radiogroup"
      aria-label={props.label}
      aria-busy={props.stale ? true : undefined}
      data-key={props.name}
      data-testid={props.testId}
      data-row={(kit && props.row) || undefined}
      data-stale={props.stale}
    >
      {skin.title ? (
        <div className={skin.title}>
          {skin.titleSpan ? <span>{props.label}</span> : props.label}
          <Help text={props.help} />
        </div>
      ) : null}
      {skin.list ? <div className={skin.list}>{items}</div> : items}
    </div>
  )
}

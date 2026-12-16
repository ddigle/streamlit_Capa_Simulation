// Purpose: 공용 고르기 묶음 부품(규격 K6) — 붙은 단추 가운데 늘 하나를 고른다(보기 · 종류). 묶음에 Tab 한 번으로 닿고 ← → · Home · End 로 옮기며(글쇠는 탭 줄과 한 벌 — roving), 잠긴 갈래는 까닭 풍선을 단다(UI-INP-07).
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx) — 그 자리 짜임 · 클래스 · 이름 붙이는 길 · 고른 것을 다시 누를 때 알리는지를 그대로 둔다.
import { useId, type ComponentProps, type ReactNode } from 'react'
import { Icon } from '../Icon.tsx'
import { TipBubble, useTip } from '../Tip.tsx'
import { useRoving } from './roving.ts'
import './segmented.css'

export type LegacySegmentedLook = 'stl' | 'calc' | 'eq' | 'stc' | 'pcd' | 'cs' | 'home' | 'homeview' | 'kinds' | 'lc' | 'shk' | 'space' | 'eqm' | 'alarm'

export type SegmentedOption<V extends string = string> = {
  value: V
  label: string
  icon?: string | null | undefined
  /** 이 갈래의 뜻(브라우저 풍선) — 이름만으로 모자랄 때. */
  tip?: string | undefined
  /** 잠긴 까닭 — 주면 이 갈래만 잠그고 풍선이 까닭을 말한다. */
  why?: string | null | undefined
  /** 까닭을 묶음 곁 풍선이 말하는 잠금. */
  disabled?: boolean | undefined
  /** 남은 일 표지 — 적용 전 편집이 있거나(점) 아직 세지 못하는 갈래. */
  pending?: boolean | undefined
}

export type SegmentedProps<V extends string = string> = {
  /** 묶음 이름 — 접근성 이름(labelShown 이면 위에 보인다). */
  label: string
  labelShown?: boolean | undefined
  /** 보이는 이름표가 따로 있으면 그 id — 이름을 그 글이 말한다. */
  labelledBy?: string | undefined
  options: readonly SegmentedOption<V>[]
  value: V | null
  onChange: (value: V) => void
  /** 묶음째 잠금 — 까닭은 이름 곁 ⓘ 가 말한다. */
  disabled?: boolean | undefined
  size?: 'sm' | 'md' | undefined
  name?: string | undefined
  testId?: string | undefined
  look?: 'kit' | LegacySegmentedLook | undefined
  /** 손 고르기 — 화살표는 초점만 옮기고 Enter · Space 로 고른다. 고르면 무거운 계산이 돌거나, 편집 표가 열려 초점을 받거나, 하던 것이 바뀌는 묶음만. */
  manual?: boolean | undefined
}

type Skin = {
  tag: 'fieldset' | 'div'
  role?: 'group' | 'radiogroup'
  root: string
  /** 이름표(legend) — always: 늘 두고 숨기거나 보인다, shown: 보일 때만 두고 아니면 aria-label. */
  legend: 'always' | 'shown'
  legendClass?: string
  /** 갈래를 담는 안쪽 칸. */
  inner?: string
  item?: string
  /** 갈래 — button: 누름 단추(aria-pressed), radio: 단추(role=radio), input: 숨은 라디오를 품은 이름표. */
  kind: 'button' | 'radio' | 'input'
  on?: 'data-active' | 'data-selected' | 'data-on' | 'data-checked'
  span?: boolean
  /** 고른 것을 다시 눌러도 알리나. */
  again?: boolean
  /** 묶음째 잠금을 어디에 거나. */
  lock?: 'root' | 'item'
  dot?: string
  values?: boolean
}

const SKINS: Record<LegacySegmentedLook, Skin> = {
  // 지금 앱 꼴(ui/stlike) — 숨은 라디오.
  stl: { tag: 'fieldset', root: 'stl-field stl-fieldset', legend: 'always', legendClass: 'stl-label', inner: 'stl-segmented', item: 'stl-segment', kind: 'input', on: 'data-checked', span: true },
  calc: { tag: 'fieldset', root: 'calc-segmented', legend: 'shown', item: 'calc-segment', kind: 'button', again: true },
  eq: { tag: 'div', role: 'group', root: 'eq-segmented', legend: 'shown', item: 'eq-segment', kind: 'button', again: true },
  stc: { tag: 'fieldset', root: 'stc-segmented', legend: 'shown', item: 'stc-segment', kind: 'button', on: 'data-selected' },
  pcd: { tag: 'fieldset', root: 'pcd-segmented', legend: 'always', item: 'pcd-segment', kind: 'button', on: 'data-on', span: true },
  cs: { tag: 'fieldset', root: 'cs-segmented', legend: 'always', item: 'cs-segment', kind: 'button', lock: 'root' },
  home: { tag: 'fieldset', root: 'capa-segmented-field', legend: 'always', legendClass: 'capa-segmented-label', inner: 'capa-segmented', item: 'capa-segment', kind: 'button', on: 'data-active', again: true },
  homeview: { tag: 'fieldset', root: 'capa-segmented capa-home-view-switch', legend: 'shown', item: 'capa-segment', kind: 'button', on: 'data-active', again: true },
  // 기준 정보 종류 단추 — 적용 전 편집이 있는 종류에 점.
  kinds: { tag: 'div', role: 'radiogroup', root: 'capa-segments', legend: 'shown', item: 'capa-segment', kind: 'radio', on: 'data-active', again: true, dot: 'capa-segment-dot', values: true },
  lc: { tag: 'fieldset', root: 'capa-st-segmented', legend: 'shown', item: 'capa-st-segment', kind: 'button', again: true, lock: 'item' },
  shk: { tag: 'fieldset', root: 'shk-segmented', legend: 'shown', kind: 'button', again: true },
  space: { tag: 'fieldset', root: 'st-segmented', legend: 'shown', legendClass: 'st-widget-label', inner: 'st-segmented-options', kind: 'button' },
  eqm: { tag: 'div', role: 'group', root: 'eqm-seg', legend: 'shown', kind: 'button', again: true },
  alarm: { tag: 'fieldset', root: 'capa-alarm-seg', legend: 'shown', kind: 'button', again: true, values: true },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const SEGMENTED_LOOKS = Object.keys(SKINS) as LegacySegmentedLook[]

/** 규격 겉의 갈래 하나 — 잠긴 갈래는 초점을 받아 까닭 풍선을 연다. */
function Segment(props: { option: SegmentedOption; on: boolean; locked: boolean; keys: Pick<ComponentProps<'button'>, 'ref' | 'tabIndex' | 'onFocus' | 'onBlur' | 'onKeyDown'>; onPick: () => void }) {
  const { option, on, locked, keys } = props
  const tip = useTip('center')
  const why = option.why ?? null
  const soft = locked && Boolean(why)
  const tips: Partial<typeof tip.handlers> = why ? tip.handlers : {}
  return (
    <>
      <button
        {...tips}
        {...keys}
        type="button"
        className="kit-seg-item"
        aria-pressed={on}
        aria-disabled={soft || undefined}
        aria-describedby={why ? tip.id : undefined}
        disabled={locked && !soft}
        title={option.tip}
        onClick={() => {
          if (!locked) props.onPick()
        }}
        onFocus={(event) => {
          tips.onFocus?.(event)
          keys.onFocus?.(event)
        }}
        onBlur={(event) => {
          tips.onBlur?.(event)
          keys.onBlur?.(event)
        }}
        onKeyDown={(event) => {
          tips.onKeyDown?.(event)
          keys.onKeyDown?.(event)
        }}
      >
        <Icon name={option.icon} />
        <span>{option.label}</span>
        {option.pending ? (
          <span className="kit-seg-dot">
            <span className="capa-sr-only">적용 전 편집 있음</span>
          </span>
        ) : null}
      </button>
      {why ? <TipBubble tip={tip} text={why} /> : null}
    </>
  )
}

export function Segmented<V extends string = string>(props: SegmentedProps<V>) {
  const group = useId()
  const { options, value, onChange } = props
  const skin = !props.look || props.look === 'kit' ? null : SKINS[props.look]
  const input = skin?.kind === 'input'
  /** 잠긴 갈래 — why 로 잠긴 규격 겉만 초점을 받는다(까닭 풍선). */
  const shut = (option: SegmentedOption<V>) => Boolean(option.disabled || (skin ? props.disabled && skin.lock : props.disabled || option.why))
  const stops = (option: SegmentedOption<V>) => !shut(option) || (!skin && Boolean(option.why))
  const roving = useRoving<V>({
    keys: options.map((option) => option.value),
    value,
    onPick: onChange,
    stops: (index) => stops(options[index]!),
    picks: (index) => !shut(options[index]!) && !props.disabled,
    manual: props.manual,
    vertical: input,
  })
  /** 누름(마우스 · Enter · Space) — 기다리던 화살표 고름을 대신한다. */
  const press = (option: SegmentedOption<V>) => {
    roving.cancel()
    if (!props.disabled && (skin?.again || option.value !== value)) onChange(option.value)
  }
  if (!skin) {
    return (
      <fieldset
        className="kit-seg"
        data-size={props.size ?? 'md'}
        data-key={props.name}
        data-testid={props.testId}
        aria-label={props.labelShown || props.labelledBy ? undefined : props.label}
        aria-labelledby={props.labelledBy}
      >
        {props.labelShown ? <legend className="kit-seg-label">{props.label}</legend> : null}
        <div className="kit-seg-items">
          {options.map((option, index) => (
            <Segment
              key={option.value}
              option={option}
              on={option.value === roving.shown}
              locked={shut(option)}
              keys={{ ...roving.item(index), tabIndex: roving.tabIndex(index) }}
              onPick={() => press(option)}
            />
          ))}
        </div>
      </fieldset>
    )
  }
  const item = (option: SegmentedOption<V>, index: number): ReactNode => {
    const on = option.value === roving.shown
    const marks = skin.on ? { [skin.on]: on || undefined } : {}
    const locked = Boolean(option.disabled || (props.disabled && skin.lock === 'item')) || undefined
    const keys = roving.item(index)
    const inside = (
      <>
        <Icon name={option.icon} />
        {skin.span ? <span>{option.label}</span> : option.label}
        {skin.dot && option.pending ? <span className={skin.dot} aria-hidden="true" /> : null}
      </>
    )
    if (input) {
      return (
        <label key={option.value} className={skin.item} {...marks}>
          <input
            {...keys}
            type="radio"
            name={group}
            value={option.value}
            checked={on}
            onChange={() => press(option)}
            // 라디오는 Enter 로 고르지 않는다 — 초점만 옮긴 갈래(손 고르기)는 Space 와 같게 고른다.
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !on) {
                event.preventDefault()
                press(option)
              } else keys.onKeyDown(event)
            }}
          />
          {inside}
        </label>
      )
    }
    return (
      <button
        key={option.value}
        {...keys}
        type="button"
        tabIndex={roving.tabIndex(index)}
        role={skin.kind === 'radio' ? 'radio' : undefined}
        aria-checked={skin.kind === 'radio' ? on : undefined}
        aria-pressed={skin.kind === 'radio' ? undefined : on}
        className={skin.item}
        {...marks}
        data-pending={option.pending || undefined}
        data-value={skin.values ? option.value : undefined}
        disabled={locked}
        title={option.tip}
        onClick={() => press(option)}
      >
        {inside}
      </button>
    )
  }
  const named = skin.legend === 'always' || props.labelShown
  const common = {
    className: skin.root,
    role: skin.role,
    'data-key': props.name,
    'data-testid': props.testId,
    'aria-label': named || props.labelledBy ? undefined : props.label,
    'aria-labelledby': props.labelledBy,
  }
  const items = options.map(item)
  const inside = (
    <>
      {named ? <legend className={props.labelShown ? skin.legendClass : 'capa-sr-only'}>{props.label}</legend> : null}
      {skin.inner ? (
        <div className={skin.inner} data-compact={props.size === 'sm' || undefined}>
          {items}
        </div>
      ) : (
        items
      )}
    </>
  )
  return skin.tag === 'div' ? (
    <div {...common}>{inside}</div>
  ) : (
    <fieldset {...common} disabled={(skin.lock === 'root' && props.disabled) || undefined}>
      {inside}
    </fieldset>
  )
}

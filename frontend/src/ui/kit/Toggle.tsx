// Purpose: 공용 토글 부품(규격 K6) — 켜고 끄는 보기 하나를 밀이 단추 + 이름으로 그린다. 잠긴 까닭 · 뜻은 이름 곁 ⓘ 풍선이 말하고(UI-INP-07), 이름 글을 눌러도 바뀐다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx) — 그 자리 짜임 · 클래스 · 풍선 자리를 그대로 그린다.
import { useId } from 'react'
import { Help } from '../Tip.tsx'
import './toggle.css'

export type LegacyToggleLook = 'st' | 'calc' | 'pcd' | 'cs' | 'home' | 'lc' | 'stc' | 'space'

type ToggleVariant = {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  disabled?: boolean | undefined
  /** ⓘ 풍선 글 — 뜻이나 잠긴 까닭. */
  help?: string | null | undefined
  /** 이름을 눈에서만 걷는다(바로 곁에 같은 글이 있을 때) — 접근성 이름은 남는다. */
  labelHidden?: boolean | undefined
  name?: string | undefined
  testId?: string | undefined
}
export type ToggleProps = ToggleVariant & { look?: 'kit' | LegacyToggleLook | undefined }

type Skin = {
  root: string
  track: string
  thumb?: string
  text?: string
  input?: string
  /** 브라우저 체크 칸 그대로 두는 겉(공정 Capa 상세) — 밀이 단추라고 말하지 않는다. */
  plain?: boolean
  /** 이름표를 감싼 칸 — 열쇠(name)와 ⓘ 가 이 칸에 든다. */
  wrap?: string
  /** 잠기면 켠 값을 쥐고도 끈 칸으로 보인다(Space 현황). */
  lockedOff?: boolean
  testIdOnInput?: boolean
  help?: { className?: string; buttonClassName?: string }
}

const SKINS: Record<'kit' | Exclude<LegacyToggleLook, 'cs'>, Skin> = {
  kit: { root: 'kit-toggle', track: 'kit-toggle-track', text: 'kit-toggle-text', input: 'kit-toggle-input' },
  st: { root: 'st-toggle', track: 'st-toggle-track' },
  calc: { root: 'calc-toggle', track: 'calc-toggle-track', thumb: 'calc-toggle-thumb' },
  pcd: { root: 'pcd-toggle', track: 'pcd-switch', plain: true, wrap: 'pcd-toggle-wrap', help: { className: 'pcd-help', buttonClassName: 'pcd-help-mark' } },
  home: { root: 'capa-toggle', track: 'capa-toggle-track', thumb: 'capa-toggle-thumb', text: 'capa-toggle-label' },
  lc: { root: 'capa-st-toggle', track: 'capa-st-toggle-track' },
  stc: { root: 'stc-toggle', track: 'stc-toggle-track', thumb: 'stc-toggle-thumb', text: 'stc-toggle-label' },
  space: {
    root: 'st-toggle',
    track: 'st-toggle-track',
    thumb: 'st-toggle-knob',
    text: 'st-toggle-label',
    input: 'st-toggle-input',
    lockedOff: true,
    testIdOnInput: true,
  },
}

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const TOGGLE_LOOKS: LegacyToggleLook[] = [...(Object.keys(SKINS) as (keyof typeof SKINS)[]).filter((look) => look !== 'kit'), 'cs']

/** 제약 시뮬레이션의 옛 겉 — 밀이 단추가 <button role=switch> 이고 이름표가 따로다. */
function ButtonToggle(props: ToggleProps) {
  const id = useId()
  return (
    <div className="cs-toggle-row" data-key={props.name} data-disabled={props.disabled || undefined}>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={props.checked}
        aria-label={props.label}
        disabled={props.disabled}
        className="cs-toggle"
        onClick={() => props.onChange(!props.checked)}
      >
        <span className="cs-toggle-knob" />
      </button>
      <label htmlFor={id} className="cs-toggle-label">
        {props.label}
      </label>
      <Help text={props.help} buttonClassName="cs-help" />
    </div>
  )
}

export function Toggle(props: ToggleProps) {
  if (props.look === 'cs') return <ButtonToggle {...props} />
  const skin = SKINS[props.look ?? 'kit']
  const checked = skin.lockedOff && props.disabled ? false : props.checked
  const help = <Help text={props.help} {...skin.help} />
  const box = (
    <label
      className={skin.root}
      data-key={skin.wrap ? undefined : props.name}
      data-testid={skin.testIdOnInput ? undefined : props.testId}
      data-disabled={props.disabled || undefined}
    >
      <input
        type="checkbox"
        role={skin.plain ? undefined : 'switch'}
        aria-checked={skin.plain ? undefined : checked}
        className={skin.input}
        checked={checked}
        disabled={props.disabled}
        data-testid={skin.testIdOnInput ? props.testId : undefined}
        onChange={(event) => props.onChange(event.currentTarget.checked)}
      />
      <span className={skin.track} aria-hidden="true">
        {skin.thumb ? <span className={skin.thumb} /> : null}
      </span>
      <span className={props.labelHidden ? 'capa-sr-only' : skin.text}>{props.label}</span>
      {skin.wrap ? null : help}
    </label>
  )
  if (!skin.wrap) return box
  return (
    <span className={skin.wrap} data-key={props.name}>
      {box}
      {help}
    </span>
  )
}

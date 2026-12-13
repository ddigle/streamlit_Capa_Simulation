// Purpose: 지금 앱(Streamlit 1.6x) 위젯과 같은 모습의 작은 부품 — 단추 셋(primary · secondary · tertiary) · 고르기 줄 (segmented_control) · 체크 · 글 칸 · 숫자 칸 · 고르기 상자 · 라디오 · 팝업(st.dialog small/medium/large) · 팝오버 · 펼침 상자 · 풍선(help=) · 배지 · 탭 줄(st.tabs).
// 색 · 둥글기 · 글꼴은 토큰 변수만 쓴다(결정 9 — 모습은 그대로).
// 잠긴 단추의 까닭 풍선은 잠긴 동안만 단다(설계 규칙 UI-INP-07) — 단추를 감싼 칸이 마우스 · 키보드 초점을 받는다.
import { useCallback, useId, useRef, useState, type ReactNode } from 'react'
import { ExpanderHeadParts } from '../ExpanderHead.tsx'
import { Icon } from '../Icon.tsx'
import { KpiCard } from '../KpiCard.tsx'
import { MODAL_PROPS, useModal, usePopoverDismiss } from '../modal.ts'
import { Help as TipHelp, TipBubble, useTip } from '../Tip.tsx'
import './stlike.css'

export type ButtonKind = 'primary' | 'secondary' | 'tertiary'

/** 풍선 — 물음표 표지(지금 help= 아이콘). 풍선 한 부품(Tip.tsx) — 마우스 1초 · 초점 0.8초 뒤 글이 선다. 글은 지금 help= 처럼
 *  마크다운(굵게 · 코드 · 서버가 이름을 막은 역빗금은 걷힘 — ui/markdown). */
export function Help(props: { text: string | null | undefined; label?: string | undefined }) {
  return <TipHelp text={props.text} label={props.label} className="stl-help" />
}

export function StButton(props: {
  kind?: ButtonKind | undefined
  icon?: string | null | undefined
  disabled?: boolean | undefined
  busy?: boolean | undefined
  help?: string | null | undefined
  stretch?: boolean | undefined
  danger?: boolean | undefined
  testId?: string | undefined
  name?: string | undefined
  onClick?: (() => void) | undefined
  children: ReactNode
}) {
  const kind = props.kind ?? 'secondary'
  const disabled = Boolean(props.disabled || props.busy)
  const tip = useTip('center')
  // 까닭 풍선이 있는 잠긴 단추는 초점을 받아야 풍선을 연다 — 진짜 disabled 대신 aria-disabled 로 잠그고 누름을 막는다.
  const softLock = disabled && Boolean(props.help)
  const button = (
    <button
      type="button"
      className={`stl-button stl-button-${kind}`}
      data-stretch={props.stretch || undefined}
      data-danger={props.danger || undefined}
      data-busy={props.busy || undefined}
      data-testid={props.testId}
      data-key={props.name}
      disabled={disabled && !softLock}
      aria-disabled={softLock || undefined}
      aria-describedby={props.help ? tip.id : undefined}
      onClick={() => {
        if (!disabled) props.onClick?.()
      }}
    >
      {props.busy ? <span className="stl-spinner" aria-hidden="true" /> : <Icon name={props.icon} />}
      <span>{props.children}</span>
    </button>
  )
  if (!props.help) return button
  // 감싼 칸이 마우스 · 초점을 받아 풍선(공용 풍선 부품)을 연다 — 잠긴 단추도 까닭을 보인다(UI-INP-07).
  return (
    <span className="stl-tipwrap" data-stretch={props.stretch || undefined} {...tip.handlers}>
      {button}
      <TipBubble tip={tip} text={props.help} />
    </span>
  )
}

export function Segmented<T extends string>(props: {
  label: string
  options: readonly T[]
  value: T
  onChange: (value: T) => void
  labelHidden?: boolean | undefined
  name?: string | undefined
  icons?: Partial<Record<T, string>> | undefined
  compact?: boolean | undefined
}) {
  const group = useId()
  return (
    <fieldset className="stl-field stl-fieldset" data-key={props.name}>
      <legend className={props.labelHidden ? 'capa-sr-only' : 'stl-label'}>{props.label}</legend>
      <div className="stl-segmented" data-compact={props.compact || undefined}>
        {props.options.map((option) => (
          <label key={option} className="stl-segment" data-checked={option === props.value || undefined}>
            <input
              type="radio"
              name={group}
              value={option}
              checked={option === props.value}
              onChange={() => props.onChange(option)}
            />
            <Icon name={props.icons?.[option]} />
            <span>{option}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function Checkbox(props: {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
  help?: string | null | undefined
  name?: string | undefined
  disabled?: boolean | undefined
}) {
  return (
    <label className="stl-check" data-key={props.name} data-disabled={props.disabled || undefined}>
      <input
        type="checkbox"
        checked={props.checked}
        disabled={props.disabled}
        onChange={(event) => props.onChange(event.target.checked)}
      />
      <span className="stl-check-box" aria-hidden="true">
        <Icon name="check" />
      </span>
      <span className="stl-check-label">{props.label}</span>
      <Help text={props.help} />
    </label>
  )
}

function FieldLabel(props: { label: string; help?: string | null | undefined; htmlFor: string; hidden?: boolean | undefined }) {
  if (props.hidden) return null
  return (
    <div className="stl-label">
      <label htmlFor={props.htmlFor}>{props.label}</label>
      <Help text={props.help} />
    </div>
  )
}

export function TextInput(props: {
  label: string
  value: string
  onChange: (value: string) => void
  help?: string | null | undefined
  placeholder?: string | undefined
  labelHidden?: boolean | undefined
  name?: string | undefined
  disabled?: boolean | undefined
  maxLength?: number | undefined
}) {
  const id = useId()
  return (
    <div className="stl-field" data-key={props.name}>
      <FieldLabel label={props.label} help={props.help} htmlFor={id} hidden={props.labelHidden} />
      <input
        id={id}
        className="stl-input"
        value={props.value}
        placeholder={props.placeholder}
        disabled={props.disabled}
        maxLength={props.maxLength}
        aria-label={props.labelHidden ? props.label : undefined}
        onChange={(event) => props.onChange(event.target.value)}
      />
    </div>
  )
}

export function TextArea(props: {
  label: string
  value: string
  onChange: (value: string) => void
  height?: number | undefined
  help?: string | null | undefined
  name?: string | undefined
}) {
  const id = useId()
  return (
    <div className="stl-field" data-key={props.name}>
      <FieldLabel label={props.label} help={props.help} htmlFor={id} />
      <textarea
        id={id}
        className="stl-input stl-textarea"
        style={{ height: props.height ?? 100 }}
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
      />
    </div>
  )
}

export function NumberInput(props: {
  label: string
  value: number
  onChange: (value: number) => void
  min?: number | undefined
  max?: number | undefined
  step?: number | undefined
  help?: string | null | undefined
  name?: string | undefined
}) {
  const id = useId()
  // 치는 동안의 글만 들고(초안), 확정(Enter · 초점 떠남)하면 값으로 올린다 — 값이 바뀌면 그 값을 보인다.
  const [typing, setTyping] = useState<string | null>(null)
  const text = typing ?? String(props.value)
  const clamp = (value: number) => Math.min(props.max ?? Infinity, Math.max(props.min ?? -Infinity, value))
  const commit = (raw: string) => {
    const parsed = Number.parseInt(raw, 10)
    if (Number.isFinite(parsed)) props.onChange(clamp(parsed))
    setTyping(null)
  }
  const step = props.step ?? 1
  return (
    <div className="stl-field" data-key={props.name}>
      <FieldLabel label={props.label} help={props.help} htmlFor={id} />
      <div className="stl-number">
        <input
          id={id}
          className="stl-input"
          inputMode="numeric"
          value={text}
          onChange={(event) => setTyping(event.target.value)}
          onBlur={(event) => commit(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit(event.currentTarget.value)
          }}
        />
        <button type="button" className="stl-number-step" aria-label="줄이기" onClick={() => props.onChange(clamp(props.value - step))}>
          <Icon name="remove" />
        </button>
        <button type="button" className="stl-number-step" aria-label="늘리기" onClick={() => props.onChange(clamp(props.value + step))}>
          <Icon name="add" />
        </button>
      </div>
    </div>
  )
}

export type Choice = { value: string; label: string }

export function Select(props: {
  label: string
  options: readonly Choice[]
  value: string | null
  onChange: (value: string) => void
  placeholder?: string | undefined
  help?: string | null | undefined
  name?: string | undefined
  labelHidden?: boolean | undefined
}) {
  const id = useId()
  return (
    <div className="stl-field" data-key={props.name}>
      <FieldLabel label={props.label} help={props.help} htmlFor={id} hidden={props.labelHidden} />
      <div className="stl-select">
        <select
          id={id}
          className="stl-input"
          value={props.value ?? ''}
          aria-label={props.labelHidden ? props.label : undefined}
          onChange={(event) => props.onChange(event.target.value)}
        >
          {props.value === null ? (
            <option value="" disabled>
              {props.placeholder ?? ''}
            </option>
          ) : null}
          {props.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon name="expand_more" className="stl-select-chevron" />
      </div>
    </div>
  )
}

export function Radio(props: {
  label: string
  options: readonly (Choice & { caption?: string | undefined })[]
  value: string | null
  onChange: (value: string) => void
  name?: string | undefined
}) {
  const group = useId()
  return (
    <div className="stl-field" data-key={props.name} role="radiogroup" aria-label={props.label}>
      <div className="stl-label">{props.label}</div>
      <div className="stl-radio-list">
        {props.options.map((option) => (
          <label key={option.value} className="stl-radio">
            <input
              type="radio"
              name={group}
              checked={option.value === props.value}
              onChange={() => props.onChange(option.value)}
            />
            <span className="stl-radio-dot" aria-hidden="true" />
            <span className="stl-radio-text">
              <span>{option.label}</span>
              {option.caption ? <span className="stl-caption">{option.caption}</span> : null}
            </span>
          </label>
        ))}
      </div>
    </div>
  )
}

/** st.dialog 폭(지금 잰 값) — small 437.5px(조회기간 팝업) · medium 750px(시나리오 팝업) · large 는 창이 넓어도 1120px(80rem — 뿌리
 *  14px)에서 멈춘다(1280 · 1440 · 1920 창 실측, 지금 앱 qual_deadline_calculator 주석과 같음). 좁은 창은 양옆 14px. */
export const DIALOG_WIDTH = { small: 437.5, medium: 750, large: 1120 } as const

export function dialogWidth(width: keyof typeof DIALOG_WIDTH): string {
  return `min(${DIALOG_WIDTH[width]}px, calc(100vw - 28px))`
}

/** st.dialog — 바탕을 덮고 가운데 선다(브라우저 dialog 의 모달). Esc · 바깥 누름 · ✕ 로 닫는다. 한 번에 하나. */
export function Dialog(props: {
  title: string
  icon?: string | null | undefined
  width?: keyof typeof DIALOG_WIDTH | undefined
  open: boolean
  onClose: () => void
  name?: string | undefined
  children: ReactNode
}) {
  const titleId = useId()
  const { open } = props
  // 여닫기 · 초점(열면 팝업 칸 · Tab 은 안에서만 · 닫으면 연 자리)은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog 잰 값).
  const element = useModal(open)
  return (
    // 바탕 누름으로 닫기(지금 st.dialog 와 같다 — MODAL_PROPS) — 키보드는 Esc(cancel)가 같은 일을 한다.
    // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={element}
      className="stl-dialog"
      aria-labelledby={titleId}
      data-key={props.name}
      style={{ width: dialogWidth(props.width ?? 'medium') }}
      // 안쪽 <dialog>(표 전체 화면 · 기간 판)의 close · cancel 은 브라우저에서는 번지지 않지만 React 나무를 따라 이리로 올라온다 — 이 팝업
      // 자신의 것만 받는다(안쪽을 닫았는데 바깥 팝업까지 닫히지 않게). 안쪽 cancel 의 기본 동작도 막지 않는다.
      onClose={(event) => {
        if (event.target === event.currentTarget) props.onClose()
      }}
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return
        event.preventDefault()
        props.onClose()
      }}
      {...MODAL_PROPS}
    >
      {open ? (
        <>
          <div className="stl-dialog-head">
            <h2 id={titleId} className="stl-dialog-title">
              <Icon name={props.icon} />
              <span>{props.title}</span>
            </h2>
            <button type="button" className="stl-dialog-close" aria-label="닫기" onClick={props.onClose}>
              {/* 지금 st.dialog 닫기 × — Streamlit 번들 그림 그대로(10px 판 · 획 2 · 둥근 끝, 글자색). 아이콘 글꼴 「close」 는 획이 가늘었다. */}
              <svg className="stl-dialog-x" aria-hidden="true" width="10" height="10" viewBox="0 0 10 10" focusable="false">
                <path d="M9 1L5 5M1 9L5 5M5 5L1 1M5 5L9 9" stroke="currentColor" strokeLinecap="round" strokeWidth="2" />
              </svg>
            </button>
          </div>
          <div className="stl-dialog-body">{props.children}</div>
        </>
      ) : null}
    </dialog>
  )
}

/** st.popover — 단추 아래 떠 있는 칸. 바깥 누름 · Esc 로 닫는다. */
export function Popover(props: {
  label: string
  icon?: string | null | undefined
  name?: string | undefined
  disabled?: boolean | undefined
  /** 단추 풍선(지금 st.popover(help=)) — 비면 없음. */
  help?: string | null | undefined
  children: ReactNode | ((close: () => void) => ReactNode)
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const tip = useTip('center')
  const close = useCallback(() => setOpen(false), [])
  // 바깥 누름 · Esc 로 닫고, Esc 면 안에 있던 초점을 이 단추로 돌린다(지금 st.popover — ui/modal.ts).
  usePopoverDismiss(open, close, box, toggle)
  return (
    <div className="stl-popover" ref={box} data-key={props.name}>
      <button
        ref={toggle}
        type="button"
        className="stl-button stl-button-secondary"
        aria-expanded={open}
        aria-describedby={props.help ? tip.id : undefined}
        disabled={props.disabled}
        onClick={() => setOpen(!open)}
        {...(props.help ? tip.handlers : {})}
      >
        <Icon name={props.icon} />
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} /> : null}
      {open ? (
        <section className="stl-popover-panel" aria-label={props.label}>
          {typeof props.children === 'function' ? props.children(close) : props.children}
        </section>
      ) : null}
    </div>
  )
}

export function Expander(props: {
  label: string
  open: boolean
  onToggle: (open: boolean) => void
  name?: string | undefined
  children: ReactNode
}) {
  const bodyId = useId()
  return (
    // 지금 st.expander 와 같은 한 벌 — 상자 · 머리(왼쪽 세모 · 33px · 마우스 올림 바탕 · 펼치면 아래 모서리 각짐)는 공용 .capa-exp ·
    // .capa-exp-head(styles/screens.css), 본문은 안쪽 1rem.
    <section className="stl-expander capa-exp" data-key={props.name} data-open={props.open || undefined}>
      <button
        type="button"
        className="stl-expander-head capa-exp-head"
        aria-expanded={props.open}
        aria-controls={bodyId}
        onClick={() => props.onToggle(!props.open)}
      >
        <ExpanderHeadParts open={props.open} label={props.label} />
      </button>
      <div className="stl-expander-body" id={bodyId} hidden={!props.open}>
        {props.children}
      </div>
    </section>
  )
}

export function Badge(props: { color: string; icon?: string | null | undefined; children: ReactNode }) {
  return (
    <span className="stl-badge" data-color={props.color}>
      <Icon name={props.icon} />
      {props.children}
    </span>
  )
}

export function Caption(props: { children: ReactNode; className?: string | undefined }) {
  return <p className={`stl-caption${props.className ? ` ${props.className}` : ''}`}>{props.children}</p>
}

/** 값 지표(st.metric) — 이름 위 · 값 아래. 공용 KPI 칸 부품을 st.metric 꼴 이름으로 부른다(개편 views-19 ③ — 꼴 그대로). */
export function Metric(props: { label: string; value: string }) {
  return <KpiCard item={{ label: props.label, value: props.value }} look="stl" />
}

export type TabSpec = { key: string; label: string; icon?: string | null | undefined }

/** st.tabs — 고른 탭은 바탕색 밑줄 · 글자색. 화살표 · Home · End 로 옮긴다. */
export function Tabs(props: { tabs: readonly TabSpec[]; value: string; onChange: (key: string) => void; label: string }) {
  const list = useRef<HTMLDivElement>(null)
  const move = (step: number | 'home' | 'end') => {
    const keys = props.tabs.map((tab) => tab.key)
    const at = keys.indexOf(props.value)
    const next = step === 'home' ? 0 : step === 'end' ? keys.length - 1 : (at + step + keys.length) % keys.length
    const key = keys[next]
    if (key) {
      props.onChange(key)
      const buttons = list.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')
      buttons?.[next]?.focus()
    }
  }
  const steps: Record<string, number | 'home' | 'end'> = { ArrowRight: 1, ArrowLeft: -1, Home: 'home', End: 'end' }
  return (
    <div className="stl-tabs" role="tablist" aria-label={props.label} ref={list}>
      {props.tabs.map((tab) => (
        <button
          key={tab.key}
          type="button"
          role="tab"
          className="stl-tab"
          aria-selected={tab.key === props.value}
          tabIndex={tab.key === props.value ? 0 : -1}
          onClick={() => props.onChange(tab.key)}
          onKeyDown={(event) => {
            const step = steps[event.key]
            if (step !== undefined) {
              event.preventDefault()
              move(step)
            }
          }}
        >
          <Icon name={tab.icon} />
          <span>{tab.label}</span>
        </button>
      ))}
    </div>
  )
}

/** 자리 알림(st.error · st.warning · st.success · st.info) — 입력 곁 거부 · 경고처럼 그 자리에서 고칠 것만. */
export function Notice(props: { kind: 'error' | 'warning' | 'success' | 'info'; icon?: string | null | undefined; children: ReactNode }) {
  const icons = { error: 'block', warning: 'warning', success: 'check_circle', info: 'info' } as const
  return (
    <div className="stl-notice" data-kind={props.kind} role={props.kind === 'error' ? 'alert' : undefined}>
      <Icon name={props.icon ?? icons[props.kind]} />
      <div className="stl-notice-text">{props.children}</div>
    </div>
  )
}

/** st.spinner — 오래 걸리는 판정 동안의 한 줄. */
export function Spinner(props: { text: string }) {
  return (
    <output className="stl-spinner-line">
      <span className="stl-spinner" aria-hidden="true" />
      <span>{props.text}</span>
    </output>
  )
}

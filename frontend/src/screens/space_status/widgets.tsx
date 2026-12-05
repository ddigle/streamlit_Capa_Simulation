// Purpose: Space 현황 화면의 입력 부품 — 지금 앱의 Streamlit 단추 · 고르기 · 토글 · 라디오 · 체크 · 팝오버 · 펼침 · 캡션 꼴(결정 9).
// 글은 모두 부르는 쪽(서버가 지은 글)이 넘긴다. 풍선(help)은 지금 앱처럼 이름 곁 「?」 표지에 걸고, 꺼진 칸은 칸 자체에 건다.
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { ExpanderHeadParts } from '../../ui/ExpanderHead.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { Help as TipHelp, TipBubble, useTip } from '../../ui/Tip.tsx'
import { fuzzyFilter } from './fuzzy.ts'

/** 이름 곁 「?」 풍선 — 지금 앱 위젯 help 표지(공용 풍선 부품: Streamlit 풍선 모습 · 마우스 1초 · 초점 0.8초 · Esc 닫힘). 글은 지금 help= 처럼
 *  Markdown 으로 그린다(서버가 마크다운 막음 처리한 글의 역빗금이 보이지 않게 — 공용 풍선 기본). */
export function Help(props: { text: string | null | undefined }) {
  return <TipHelp text={props.text} />
}

/** 단추(지금 st.button) — 풍선(help=)은 브라우저 title 이 아니라 공용 풍선이다(지금 Streamlit 풍선 — 마우스 1초 · 초점 0.8초 · Esc 닫힘).
 *  잠긴 단추에도 마우스를 올리면 까닭 풍선이 선다(지금 st.button(disabled=True, help=) — 두 앱 장면 w10-space probe 잠긴 「배치 저장」). */
export function StButton(props: {
  label: string
  onClick?: () => void | undefined
  kind?: 'primary' | 'secondary' | undefined
  icon?: string | undefined
  disabled?: boolean | undefined
  help?: string | null | undefined
  testId?: string | undefined
  stretch?: boolean | undefined
}) {
  const tip = useTip('center')
  return (
    <>
      <button
        type="button"
        className={`st-button st-button-${props.kind ?? 'secondary'}${props.stretch ? ' st-stretch' : ''}`}
        onClick={props.onClick}
        disabled={props.disabled}
        aria-describedby={props.help && tip.open ? tip.id : undefined}
        data-testid={props.testId}
        {...(props.help ? tip.handlers : {})}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
      </button>
      {/* help= 글은 지금 Streamlit 풍선처럼 Markdown(뜬 동안만 짓는다). */}
      {props.help ? <TipBubble tip={tip} text={props.help} markdown /> : null}
    </>
  )
}

/** 토글 — 잠기면 끈 채 꺼진 칸이고 풍선이 까닭이다(지금 화면: 잠긴 회차에는 다른 key 의 꺼진 토글). */
export function StToggle(props: {
  label: string
  checked: boolean
  onChange: (value: boolean) => void
  disabled?: boolean | undefined
  help?: string | null | undefined
  testId?: string | undefined
}) {
  const checked = props.disabled ? false : props.checked
  return (
    <label className="st-toggle" data-disabled={props.disabled || undefined}>
      <input
        type="checkbox"
        role="switch"
        className="st-toggle-input"
        checked={checked}
        disabled={props.disabled}
        aria-checked={checked}
        data-testid={props.testId}
        onChange={(event) => props.onChange(event.currentTarget.checked)}
      />
      <span className="st-toggle-track" aria-hidden="true">
        <span className="st-toggle-knob" />
      </span>
      <span className="st-toggle-label">{props.label}</span>
      <Help text={props.help} />
    </label>
  )
}

export function StCheckbox(props: {
  label: string
  checked: boolean
  onChange: (value: boolean) => void
  swatch?: string | null | undefined
  disabled?: boolean | undefined
  testId?: string | undefined
}) {
  return (
    <label className="st-checkbox" data-disabled={props.disabled || undefined}>
      <input
        type="checkbox"
        className="st-checkbox-input"
        checked={props.checked}
        disabled={props.disabled}
        data-testid={props.testId}
        onChange={(event) => props.onChange(event.currentTarget.checked)}
      />
      <span className="st-checkbox-box" aria-hidden="true">
        <Icon name="check" />
      </span>
      {props.swatch ? <span className="st-swatch" style={{ background: props.swatch }} aria-hidden="true" /> : null}
      <span className="st-checkbox-label">{props.label}</span>
    </label>
  )
}

/** 가로 라디오 — 이름 줄 + 「?」 + 고를 것들. */
export function StRadio(props: {
  label: string
  options: readonly string[]
  value: string
  onChange: (value: string) => void
  help?: string | null | undefined
  disabledOptions?: Readonly<Record<string, string>> | undefined
  testId?: string | undefined
}) {
  const name = useId()
  return (
    <div className="st-radio" role="radiogroup" aria-label={props.label} data-testid={props.testId}>
      <div className="st-widget-label">
        <span>{props.label}</span>
        <Help text={props.help} />
      </div>
      <div className="st-radio-options">
        {props.options.map((option) => {
          const locked = props.disabledOptions?.[option]
          return (
            <label key={option} className="st-radio-option" data-disabled={locked ? true : undefined} title={locked}>
              <input
                type="radio"
                name={name}
                value={option}
                checked={props.value === option}
                disabled={Boolean(locked)}
                onChange={() => props.onChange(option)}
              />
              <span className="st-radio-dot" aria-hidden="true" />
              <span>{option}</span>
            </label>
          )
        })}
      </div>
    </div>
  )
}

/** 고르기 칸 — 지금 Streamlit selectbox 꼴(칸을 누르면 목록, 글자를 치면 기본 퍼지 거름 · 맞음 점수 차례). 이름 줄은
 *  접근성 이름으로만 둔다(지금 화면 label_visibility="collapsed"). `value` 가 null 이면 자리 글(placeholder)이다. */
export function StSelect(props: {
  label: string
  options: readonly string[]
  value: string | null
  onChange: (value: string) => void
  placeholder?: string | undefined
  disabled?: boolean | undefined
  testId?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const box = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const listId = useId()
  const shown = useMemo(() => fuzzyFilter(props.options, query), [props.options, query])

  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])

  const pick = (option: string) => {
    setOpen(false)
    setQuery('')
    props.onChange(option)
  }
  const start = () => {
    if (props.disabled) return
    setOpen(true)
    setQuery('')
    setActive(Math.max(0, props.value ? shown.indexOf(props.value) : 0))
    queueMicrotask(() => input.current?.focus())
  }

  return (
    <div className="st-select" ref={box} data-open={open || undefined} data-disabled={props.disabled || undefined}>
      <input
        ref={input}
        className="st-select-input"
        role="combobox"
        aria-label={props.label}
        aria-expanded={open}
        aria-controls={listId}
        data-testid={props.testId}
        disabled={props.disabled}
        readOnly={!open}
        value={open ? query : (props.value ?? '')}
        placeholder={open ? (props.value ?? props.placeholder) : props.placeholder}
        onMouseDown={(event) => {
          if (!open) {
            event.preventDefault()
            start()
          }
        }}
        onFocus={() => undefined}
        onChange={(event) => {
          setQuery(event.currentTarget.value)
          setActive(0)
        }}
        onKeyDown={(event) => {
          if (!open && (event.key === 'Enter' || event.key === 'ArrowDown' || event.key === ' ')) {
            event.preventDefault()
            start()
            return
          }
          if (!open) return
          if (event.key === 'ArrowDown') {
            event.preventDefault()
            setActive((index) => Math.min(shown.length - 1, index + 1))
          } else if (event.key === 'ArrowUp') {
            event.preventDefault()
            setActive((index) => Math.max(0, index - 1))
          } else if (event.key === 'Enter') {
            event.preventDefault()
            const chosen = shown[active]
            if (chosen !== undefined) pick(chosen)
          } else if (event.key === 'Escape') {
            setOpen(false)
          }
        }}
      />
      <Icon name="expand_more" className="st-select-chevron" />
      {open ? (
        <div className="st-select-list" id={listId} aria-label={props.label}>
          {shown.length === 0 ? <div className="st-select-empty">No results</div> : null}
          {shown.map((option, index) => (
            <button
              key={option}
              type="button"
              tabIndex={-1}
              className="st-select-option"
              aria-pressed={option === props.value}
              data-active={index === active || undefined}
              onMouseDown={(event) => {
                event.preventDefault()
                pick(option)
              }}
              onMouseEnter={() => setActive(index)}
            >
              {option}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}

/** 팝오버 — 단추를 누르면 그 아래 칸이 열린다(지금 st.popover). 바깥을 누르거나 Esc 면 닫는다. */
export function StPopover(props: {
  label: string
  icon?: string | undefined
  disabled?: boolean | undefined
  help?: string | null | undefined
  children: ReactNode
  testId?: string | undefined
  stretch?: boolean | undefined
  width?: number | undefined
  open?: boolean | undefined
  onOpenChange?: (open: boolean) => void | undefined
}) {
  const [held, setHeld] = useState(false)
  const open = props.open ?? held
  const setOpen = (value: boolean) => {
    setHeld(value)
    props.onOpenChange?.(value)
  }
  const box = useRef<HTMLDivElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  // 단추 풍선(지금 st.popover(help=)) — 공용 풍선 부품(Streamlit 풍선 모습 · 마우스 1초 · Esc 닫힘).
  const tip = useTip('center')
  // 바깥 누름 · Esc 로 닫고, Esc 면 안에 있던 초점을 이 단추로 돌린다(지금 st.popover — 공용 팝오버 거동 ui/modal.ts).
  usePopoverDismiss(open, () => setOpen(false), box, toggle)
  return (
    <div className={`st-popover${props.stretch ? ' st-stretch' : ''}`} ref={box}>
      <button
        ref={toggle}
        type="button"
        className="st-button st-button-secondary st-popover-button"
        aria-expanded={open}
        disabled={props.disabled}
        aria-describedby={props.help && tip.open ? tip.id : undefined}
        data-testid={props.testId}
        onClick={() => setOpen(!open)}
        {...(props.help ? tip.handlers : {})}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} markdown /> : null}
      {open ? (
        <div className="st-popover-body" style={props.width ? { width: `min(${props.width}px, 92vw)` } : undefined}>
          {props.children}
        </div>
      ) : null}
    </div>
  )
}

/** 펼침 상자(지금 st.expander) — 머리는 공용 한 벌(ui/ExpanderHead — 왼쪽 세모 · 33px). 열림은 이 상자가 쥐고, 상자가 걷히거나(그리지
 *  않는 회차 — 층을 엶 · 「사용 편집」 · 색 기준을 바꿈) 화면이 숨으면(다른 화면 — <Activity hidden>) 접힌다: 지금 Space 의 키 단
 *  st.expander 는 그리지 않은 회차가 한 번이라도 있으면 접힌 채 다시 선다(두 앱 장면 w10-space probe — 「비활성 층 n개」 · 「도면에 자리가
 *  없는 추가 호기 n대」 모두 층 다녀옴 · 사용 편집 껐다 켬 · 색 기준 다녀옴 · HOME 다녀옴 뒤 접힘). `open` 을 주면 부르는 쪽이 쥔다. */
export function StExpander(props: {
  label: string
  open?: boolean | undefined
  onToggle?: ((open: boolean) => void) | undefined
  children: ReactNode
  testId?: string | undefined
}) {
  const bodyId = useId()
  const [held, setHeld] = useState(false)
  // 숨은 화면(<Activity hidden>)은 효과를 걷는다 — 그때 접어 둔다(걷힐 때도 같은 길).
  useEffect(() => () => setHeld(false), [])
  const open = props.open ?? held
  const toggle = () => {
    if (props.open === undefined) setHeld(!open)
    props.onToggle?.(!open)
  }
  return (
    <section className="st-expander capa-exp" data-open={open || undefined} data-testid={props.testId}>
      <button type="button" className="st-expander-head capa-exp-head" aria-expanded={open} aria-controls={bodyId} onClick={toggle}>
        <ExpanderHeadParts open={open} label={props.label} />
      </button>
      <div className="st-expander-body" id={bodyId} hidden={!open}>
        {open ? props.children : null}
      </div>
    </section>
  )
}

/** 캡션 한 마디(+ 「?」 풍선) — 지금 st.caption(help=…). */
export function StCaption(props: { text: string; icon?: string | null; help?: string | null; testId?: string }) {
  return (
    <p className="st-caption" data-testid={props.testId}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.text}</span>
      <Help text={props.help} />
    </p>
  )
}

/** 알림 상자(지금 st.warning · st.error · st.info) — 자리에 서는 거절 · 충돌 글. */
export function StNotice(props: { kind: 'warning' | 'error' | 'info'; text: string; testId?: string }) {
  const icon = props.kind === 'warning' ? 'sync_problem' : props.kind === 'error' ? 'error' : 'info'
  return (
    <div className={`st-notice st-notice-${props.kind}`} role={props.kind === 'info' ? 'status' : 'alert'} data-testid={props.testId}>
      <Icon name={icon} />
      <span>{props.text}</span>
    </div>
  )
}

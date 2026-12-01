// 표준 목표 화면이 쓰는 입력 부품 — 지금 앱 Streamlit 위젯(전환 단추 줄 · 토글 · 고르기 · 여러 고르기 · 날짜 범위 칸 ·
// 체크 · 펼침 · 팝업 · 풍선)과 같은 꼴 · 같은 동작. 글은 모두 서버가 준 값이다(결정 4). 공용 부품으로 올릴 때(통합 단계)
// 이 파일을 그대로 옮긴다.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import type { Option } from './api.ts'

/** 풍선 — 「?」 표지에 마우스를 올리거나 키보드로 닿으면 글이 선다(지금 위젯 help · 잠근 칸 까닭). */
export function HelpTip(props: { text: string; testId?: string }) {
  const id = useId()
  return (
    <span className="stc-help" data-testid={props.testId}>
      <button type="button" className="stc-help-mark" aria-describedby={id} aria-label={props.text}>
        <Icon name="help" />
      </button>
      <span role="tooltip" id={id} className="stc-help-bubble">
        {props.text}
      </span>
    </span>
  )
}

/** 꺼진 단추 · 칸에 까닭 풍선 — 꺼진 요소는 포커스를 받지 않으므로 감싼 칸이 키보드 자리를 갖는다(UI-INP-07). */
export function WithReason(props: { reason: string | null | undefined; children: ReactNode }) {
  const id = useId()
  if (!props.reason) return <>{props.children}</>
  return (
    // 꺼진 단추는 포커스를 받지 않아 감싼 칸이 키보드 자리를 갖고 그 까닭을 읽힌다(풍선 — UI-INP-07).
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
    <span className="stc-reason" tabIndex={0} aria-describedby={id}>
      {props.children}
      <span role="tooltip" id={id} className="stc-help-bubble">
        {props.reason}
      </span>
    </span>
  )
}

/** 전환 단추 줄(`st.segmented_control(required=True)`) — 늘 하나가 골라져 있고 고른 것을 다시 눌러도 그대로다. */
export function Segmented(props: {
  label: string
  options: readonly string[]
  value: string
  onChange: (value: string) => void
}) {
  return (
    <fieldset className="stc-segmented" aria-label={props.label} data-testid="stc-output">
      {props.options.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={option === props.value}
          className="stc-segment"
          data-selected={option === props.value || undefined}
          onClick={() => {
            if (option !== props.value) props.onChange(option)
          }}
        >
          {option}
        </button>
      ))}
    </fieldset>
  )
}

/** 토글(`st.toggle`). */
export function Toggle(props: { label: string; checked: boolean; onChange: (value: boolean) => void; testId?: string }) {
  return (
    <label className="stc-toggle" data-testid={props.testId}>
      <input
        type="checkbox"
        role="switch"
        checked={props.checked}
        aria-checked={props.checked}
        onChange={(event) => props.onChange(event.target.checked)}
      />
      <span className="stc-toggle-track" aria-hidden="true">
        <span className="stc-toggle-thumb" />
      </span>
      <span className="stc-toggle-label">{props.label}</span>
    </label>
  )
}

/** 체크(`st.checkbox`). */
export function Checkbox(props: { label: string; checked: boolean; onChange: (value: boolean) => void; testId?: string }) {
  return (
    <label className="stc-checkbox" data-testid={props.testId}>
      <input type="checkbox" checked={props.checked} onChange={(event) => props.onChange(event.target.checked)} />
      <span className="stc-checkbox-box" aria-hidden="true">
        <Icon name="check" />
      </span>
      <span>{props.label}</span>
    </label>
  )
}

/** 고르기(`st.selectbox`) — 이름표 위 · 칸 아래. 잠근 칸에만 까닭 풍선(UI-INP-07). */
export function Select(props: {
  label: string
  options: readonly Option[]
  value: string | null
  onChange: (value: string | null) => void
  placeholder?: string
  disabled?: boolean
  help?: string | null
  testId?: string
}) {
  const id = useId()
  return (
    <div className="stc-field" data-testid={props.testId} data-disabled={props.disabled || undefined}>
      <div className="stc-field-label">
        <label htmlFor={id}>{props.label}</label>
        {props.help ? <HelpTip text={props.help} /> : null}
      </div>
      <div className="stc-select">
        <select
          id={id}
          value={props.value ?? ''}
          disabled={props.disabled}
          onChange={(event) => props.onChange(event.target.value === '' ? null : event.target.value)}
          data-empty={props.value === null || undefined}
        >
          {props.value === null || props.placeholder ? (
            <option value="" disabled={props.value !== null}>
              {props.placeholder ?? ''}
            </option>
          ) : null}
          {props.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon name="expand_more" className="stc-select-chevron" />
      </div>
    </div>
  )
}

/** 여러 고르기(`st.multiselect`) — 고른 값은 칸 안 표(칩), 칸을 누르면 남은 선택지 목록이 선다. */
export function MultiSelect(props: {
  label: string
  options: readonly Option[]
  selected: readonly string[]
  placeholder: string
  onChange: (values: string[]) => void
  testId?: string
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const listId = useId()
  const labelId = useId()
  const byValue = new Map(props.options.map((option) => [option.value, option.label]))
  const rest = props.options.filter((option) => !props.selected.includes(option.value))

  useEffect(() => {
    if (!open) return
    const away = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', away)
    return () => document.removeEventListener('mousedown', away)
  }, [open])

  return (
    <div className="stc-field" data-testid={props.testId} ref={box}>
      <div className="stc-field-label" id={labelId}>
        {props.label}
      </div>
      <div className="stc-multi" data-open={open || undefined}>
        <div className="stc-chips">
          {props.selected.map((value) => (
            <span key={value} className="stc-chip">
              <span className="stc-chip-text">{byValue.get(value) ?? value}</span>
              <button
                type="button"
                className="stc-chip-remove"
                aria-label={`${byValue.get(value) ?? value} 빼기`}
                onClick={() => props.onChange(props.selected.filter((item) => item !== value))}
              >
                <Icon name="close" />
              </button>
            </span>
          ))}
          <button
            type="button"
            className="stc-multi-open"
            aria-haspopup="true"
            aria-expanded={open}
            aria-controls={listId}
            aria-labelledby={labelId}
            onClick={() => setOpen(!open)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') setOpen(false)
            }}
          >
            {props.selected.length ? '' : <span className="stc-placeholder">{props.placeholder}</span>}
          </button>
        </div>
        <div className="stc-multi-tools">
          {props.selected.length ? (
            <button type="button" className="stc-multi-clear" aria-label="모두 빼기" onClick={() => props.onChange([])}>
              <Icon name="close" />
            </button>
          ) : null}
          <Icon name="expand_more" className="stc-select-chevron" />
        </div>
        {open ? (
          <ul className="stc-menu" id={listId} aria-labelledby={labelId}>
            {rest.length ? (
              rest.map((option) => (
                <li key={option.value}>
                  <button
                    type="button"
                    onClick={() => {
                      props.onChange([...props.selected, option.value])
                    }}
                  >
                    {option.label}
                  </button>
                </li>
              ))
            ) : (
              <li className="stc-menu-empty">
                고를 것이 없습니다
              </li>
            )}
          </ul>
        ) : null}
      </div>
    </div>
  )
}

function shortDay(day: string): string {
  return `${day.slice(2, 4)}.${day.slice(5, 7)}.${day.slice(8, 10)}`
}

/** 날짜 범위 칸(`date_panel.date_range_field`) — 값 칸 「26.11.02 → 27.03.31」 을 누르면 판이 서고 「적용」 때만 바뀐다. */
export function DateRange(props: {
  label: string
  start: string
  end: string
  min: string
  max: string
  onApply: (start: string, end: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState({ start: props.start, end: props.end })
  const panel = useRef<HTMLDialogElement>(null)
  const startId = useId()
  const endId = useId()
  const same = draft.start === props.start && draft.end === props.end
  const valid = draft.start !== '' && draft.end !== '' && draft.start <= draft.end

  useEffect(() => {
    const element = panel.current
    if (!element) return
    if (open && !element.open) element.showModal?.()
    if (!open && element.open) element.close()
  }, [open])

  return (
    <div className="stc-field" data-testid="stc-dates">
      <div className="stc-field-label">{props.label}</div>
      <button
        type="button"
        className="stc-date-field"
        aria-haspopup="dialog"
        onClick={() => {
          setDraft({ start: props.start, end: props.end })
          setOpen(true)
        }}
      >
        <Icon name="calendar_month" />
        <span className="stc-date-text">{`${shortDay(props.start)} → ${shortDay(props.end)}`}</span>
        <Icon name="unfold_more" className="stc-date-chevron" />
      </button>
      <dialog ref={panel} className="stc-date-panel" aria-label={props.label} onClose={() => setOpen(false)}>
        <div className="stc-date-panel-head">{props.label}</div>
        <div className="stc-date-inputs">
          <label htmlFor={startId}>시작</label>
          <input
            id={startId}
            type="date"
            min={props.min}
            max={props.max}
            value={draft.start}
            onChange={(event) => setDraft({ ...draft, start: event.target.value })}
          />
          <label htmlFor={endId}>끝</label>
          <input
            id={endId}
            type="date"
            min={props.min}
            max={props.max}
            value={draft.end}
            onChange={(event) => setDraft({ ...draft, end: event.target.value })}
          />
        </div>
        <div className="stc-date-panel-foot">
          <button type="button" className="stc-button" onClick={() => setOpen(false)}>
            닫기
          </button>
          <button
            type="button"
            className="stc-button stc-button-primary"
            disabled={same || !valid}
            onClick={() => {
              props.onApply(draft.start, draft.end)
              setOpen(false)
            }}
          >
            적용
          </button>
        </div>
      </dialog>
    </div>
  )
}

/** 펼침(`st.expander`) — 펼침은 화면 값 칸이 든다(탭을 다녀와도 남는다). */
export function Expander(props: {
  label: string
  open: boolean
  onToggle: (open: boolean) => void
  children: ReactNode
  testId?: string
}) {
  const bodyId = useId()
  return (
    <section className="stc-expander" data-testid={props.testId} data-open={props.open || undefined}>
      <button
        type="button"
        className="stc-expander-head"
        aria-expanded={props.open}
        aria-controls={bodyId}
        onClick={() => props.onToggle(!props.open)}
      >
        <Icon name={props.open ? 'expand_more' : 'chevron_right'} />
        <span>{props.label}</span>
      </button>
      <div className="stc-expander-body" id={bodyId} hidden={!props.open}>
        {props.open ? props.children : null}
      </div>
    </section>
  )
}

/** 팝업(`st.dialog`) — 닫기(X · 바깥 · Esc)는 onClose. 큰 창 · 작은 창 폭은 지금 앱 값. */
export function Dialog(props: {
  title: string
  size: 'large' | 'small'
  open: boolean
  onClose: () => void
  children: ReactNode
  head?: ReactNode
  testId?: string
}) {
  const element = useRef<HTMLDialogElement>(null)
  const { onClose } = props
  useEffect(() => {
    const dialog = element.current
    if (!dialog) return
    if (props.open && !dialog.open) dialog.showModal?.()
    if (!props.open && dialog.open) dialog.close()
  }, [props.open])
  // 바깥(가림막)을 누르면 닫는다 — 지금 st.dialog 와 같다. 가림막 누름은 <dialog> 자신이 받는다.
  useEffect(() => {
    const dialog = element.current
    if (!dialog) return
    const outside = (event: MouseEvent) => {
      if (event.target === dialog) onClose()
    }
    dialog.addEventListener('click', outside)
    return () => dialog.removeEventListener('click', outside)
  }, [onClose])
  return (
    <dialog
      ref={element}
      className="stc-dialog"
      data-size={props.size}
      aria-label={props.title}
      data-testid={props.testId}
      onClose={props.onClose}
    >
      {props.open ? (
        <>
          <div className="stc-dialog-head">
            <h2>{props.title}</h2>
            <div className="stc-dialog-head-tools">{props.head}</div>
            <button type="button" className="stc-dialog-close" aria-label="닫기" onClick={props.onClose}>
              <Icon name="close" />
            </button>
          </div>
          <div className="stc-dialog-body">{props.children}</div>
        </>
      ) : null}
    </dialog>
  )
}

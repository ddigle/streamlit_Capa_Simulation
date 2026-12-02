// Purpose: 입력 부품 — 지금 앱의 Streamlit 위젯(글 칸 · 글 상자 · 고르기 · 여럿 고르기 · 토글 · 체크 · 단추 · 테두리 칸 · 펼침 상자 · 배지 · 경고 칸 · 풍선 · 점선 자리)과 같은 모습 · 같은 동작을 짓는다(결정 9).
// 글은 부르는 화면이
// 서버에서 받아 넘긴다(결정 4) — 이 파일은 글을 짓지 않는다. 조합(한글 입력기) 중인 칸에는 값을 다시 쓰지
// 않는다(frontend 12-2).
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Icon } from './Icon.tsx'
import { Markdown } from './Markdown.tsx'
import './controls.css'

/** 풍선(help=) — 물음표 아이콘. 올리거나 초점을 주면 Markdown 글이 뜬다. 풍선은 창에 고정한 자리로 띄워 화면 칸의
 *  스크롤 경계에 잘리지 않게 하고, 창 가장자리 안으로 당긴다(지금 Streamlit 풍선처럼). */
export function Help(props: { text: string | null | undefined; label?: string | undefined }) {
  const [place, setPlace] = useState<{ top: number; left: number } | null>(null)
  const id = useId()
  if (!props.text) return null
  const show = (target: HTMLElement) => {
    const rect = target.getBoundingClientRect()
    const width = Math.min(400, window.innerWidth - 32)
    const left = Math.max(16, Math.min(rect.left + rect.width / 2 - width / 2, window.innerWidth - width - 16))
    setPlace({ top: rect.bottom + 6, left })
  }
  return (
    <button
      type="button"
      className="st-help"
      aria-label={props.label ?? '도움말'}
      aria-describedby={place ? id : undefined}
      data-help=""
      onMouseEnter={(event) => show(event.currentTarget)}
      onMouseLeave={() => setPlace(null)}
      onFocus={(event) => show(event.currentTarget)}
      onBlur={() => setPlace(null)}
      onKeyDown={(event) => {
        if (event.key === 'Escape') setPlace(null)
      }}
    >
      <Icon name="help" />
      {place ? (
        <span className="st-help-bubble" role="tooltip" id={id} style={{ top: place.top, left: place.left }}>
          <Markdown text={props.text} />
        </span>
      ) : null}
    </button>
  )
}

function Label(props: { label: string; help?: string | null | undefined; htmlFor?: string | undefined; id?: string | undefined; hidden?: boolean | undefined }) {
  return (
    <div className={props.hidden ? 'st-label capa-sr-only' : 'st-label'}>
      <label htmlFor={props.htmlFor} id={props.id}>
        {props.label}
      </label>
      <Help text={props.help} />
    </div>
  )
}

/** 조합 중에는 값 · 상태를 건드리지 않는 입력 손잡이 — 조합이 끝나면 한 번 알린다. */
function useComposition(onCommit: (value: string) => void) {
  const composing = useRef(false)
  return {
    onCompositionStart: () => {
      composing.current = true
    },
    onCompositionEnd: (event: { currentTarget: { value: string } }) => {
      composing.current = false
      onCommit(event.currentTarget.value)
    },
    composing,
  }
}

export function TextInput(props: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder?: string | undefined
  maxLength?: number | undefined
  help?: string | null | undefined
  dataKey?: string | undefined
  disabled?: boolean | undefined
}) {
  const id = useId()
  return (
    <div className="st-widget" data-key={props.dataKey}>
      <Label label={props.label} help={props.help} htmlFor={id} />
      <input
        id={id}
        className="st-input"
        type="text"
        value={props.value}
        placeholder={props.placeholder}
        maxLength={props.maxLength}
        disabled={props.disabled}
        autoComplete="off"
        onChange={(event) => props.onChange(event.currentTarget.value)}
      />
    </div>
  )
}

/** 찾기 칸 — 제어하지 않는 입력(조합 중 값을 다시 쓰지 않는다). 조합이 끝난 값만 알린다(조합 중 글자가 창구를 부르지
 *  않게 — frontend 12-2). */
export function SearchInput(props: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder?: string | undefined
  dataKey?: string | undefined
}) {
  const id = useId()
  const { onCompositionStart, onCompositionEnd, composing } = useComposition((value) => props.onChange(value))
  return (
    <div className="st-widget" data-key={props.dataKey}>
      <Label label={props.label} htmlFor={id} />
      <input
        id={id}
        className="st-input"
        type="text"
        defaultValue={props.value}
        placeholder={props.placeholder}
        autoComplete="off"
        onCompositionStart={onCompositionStart}
        onCompositionEnd={onCompositionEnd}
        onChange={(event) => {
          if (!composing.current) props.onChange(event.currentTarget.value)
        }}
      />
    </div>
  )
}

export function TextArea(props: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder?: string | undefined
  maxLength?: number | undefined
  height?: number | undefined
  help?: string | null | undefined
  dataKey?: string | undefined
}) {
  const id = useId()
  // 글자 수(「12/4000」)는 지금 st.text_area 처럼 칸에 초점이 있을 때만 보인다.
  const [focused, setFocused] = useState(false)
  return (
    <div className="st-widget" data-key={props.dataKey}>
      <Label label={props.label} help={props.help} htmlFor={id} />
      <textarea
        id={id}
        className="st-textarea"
        value={props.value}
        placeholder={props.placeholder}
        maxLength={props.maxLength}
        style={props.height ? { height: props.height } : undefined}
        onChange={(event) => props.onChange(event.currentTarget.value)}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
      />
      {/* 자리는 늘 두고 보이기만 바꾼다 — 초점이 빠질 때(옆 단추 누름) 줄이 움직여 누름이 빗나가지 않게. */}
      {props.maxLength ? (
        <span className="st-count" aria-hidden="true" style={focused ? undefined : { visibility: 'hidden' }}>
          {props.value.length}/{props.maxLength}
        </span>
      ) : null}
    </div>
  )
}

function useOutside(open: boolean, close: () => void) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const onDown = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) close()
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open, close])
  return box
}

function Options(props: {
  id: string
  options: readonly string[]
  selected: (option: string) => boolean
  onPick: (option: string) => void
}) {
  return (
    <div className="st-options" id={props.id}>
      {props.options.map((option) => (
        <button
          key={option}
          type="button"
          className="st-option"
          aria-pressed={props.selected(option)}
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => props.onPick(option)}
        >
          {option}
        </button>
      ))}
    </div>
  )
}

export function SelectBox(props: {
  label: string
  options: readonly string[]
  value: string
  onChange: (value: string) => void
  dataKey?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const labelId = useId()
  const listId = useId()
  const box = useOutside(open, () => setOpen(false))
  return (
    <div className="st-widget st-select" data-key={props.dataKey} ref={box}>
      <Label label={props.label} id={labelId} />
      <button
        type="button"
        className="st-select-button"
        aria-haspopup="true"
        aria-expanded={open}
        aria-controls={listId}
        aria-labelledby={labelId}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => {
          if (event.key === 'Escape') setOpen(false)
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            const at = props.options.indexOf(props.value)
            const next = event.key === 'ArrowDown' ? Math.min(props.options.length - 1, at + 1) : Math.max(0, at - 1)
            const picked = props.options[next]
            if (picked !== undefined) props.onChange(picked)
          }
        }}
      >
        <span className="st-select-value">{props.value}</span>
        <Icon name="expand_more" className="st-select-chevron" />
      </button>
      {open ? (
        <Options
          id={listId}
          options={props.options}
          selected={(option) => option === props.value}
          onPick={(option) => {
            props.onChange(option)
            setOpen(false)
          }}
        />
      ) : null}
    </div>
  )
}

export function MultiSelect(props: {
  label: string
  options: readonly string[]
  value: readonly string[]
  onChange: (value: string[]) => void
  placeholder?: string | undefined
  dataKey?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const labelId = useId()
  const listId = useId()
  const box = useOutside(open, () => setOpen(false))
  const toggle = (option: string) => {
    const next = props.value.includes(option)
      ? props.value.filter((item) => item !== option)
      : props.options.filter((item) => item === option || props.value.includes(item))
    props.onChange(next)
  }
  const left = props.options.filter((option) => !props.value.includes(option))
  return (
    <div className="st-widget st-select" data-key={props.dataKey} ref={box}>
      <Label label={props.label} id={labelId} />
      <div className="st-select-button" data-multi="">
        <span className="st-select-value">
          {props.value.length ? (
            props.value.map((item) => (
              <span key={item} className="st-chip">
                {item}
                <button type="button" aria-label={`${item} 빼기`} onClick={() => toggle(item)}>
                  <Icon name="close" />
                </button>
              </span>
            ))
          ) : (
            <span className="st-select-placeholder">{props.placeholder}</span>
          )}
        </span>
        <button
          type="button"
          className="st-help"
          aria-haspopup="true"
          aria-expanded={open}
          aria-controls={listId}
          aria-labelledby={labelId}
          onClick={() => setOpen(!open)}
          onKeyDown={(event) => {
            if (event.key === 'Escape') setOpen(false)
          }}
        >
          <Icon name="expand_more" className="st-select-chevron" />
        </button>
      </div>
      {open && left.length ? (
        <Options id={listId} options={left} selected={() => false} onPick={toggle} />
      ) : null}
    </div>
  )
}

export function Toggle(props: { label: string; checked: boolean; onChange: (value: boolean) => void; dataKey?: string | undefined; hideLabel?: boolean | undefined }) {
  return (
    <label className="st-toggle" data-key={props.dataKey}>
      <input type="checkbox" role="switch" aria-checked={props.checked} checked={props.checked} onChange={(event) => props.onChange(event.currentTarget.checked)} />
      <span className="st-toggle-track" aria-hidden="true" />
      <span className={props.hideLabel ? 'capa-sr-only' : undefined}>{props.label}</span>
    </label>
  )
}

export function Checkbox(props: { label: string; checked: boolean; onChange: (value: boolean) => void; dataKey?: string | undefined }) {
  return (
    <label className="st-check" data-key={props.dataKey}>
      <input type="checkbox" checked={props.checked} onChange={(event) => props.onChange(event.currentTarget.checked)} />
      <span className="st-check-box" aria-hidden="true">
        {props.checked ? <Icon name="check" /> : null}
      </span>
      <span className="st-check-label">{props.label}</span>
    </label>
  )
}

export function Button(props: {
  label: string
  icon?: string | null | undefined
  kind?: 'secondary' | 'primary' | 'tertiary' | undefined
  width?: 'content' | 'stretch' | undefined
  type?: 'button' | 'submit' | undefined
  onClick?: (() => void) | undefined
  disabled?: boolean | undefined
  busy?: boolean | undefined
  help?: string | null | undefined
  dataKey?: string | undefined
}) {
  return (
    <button
      type={props.type ?? 'button'}
      className="st-button"
      data-kind={props.kind ?? 'secondary'}
      data-width={props.width ?? 'content'}
      data-key={props.dataKey}
      data-busy={props.busy || undefined}
      aria-busy={props.busy || undefined}
      disabled={props.disabled}
      title={props.help ?? undefined}
      onClick={props.onClick}
    >
      <Icon name={props.icon} />
      <span>{props.label}</span>
    </button>
  )
}

export function Box(props: { children: ReactNode; dataKey?: string | undefined; className?: string | undefined; label?: string | undefined }) {
  return (
    <section className={props.className ? `st-box ${props.className}` : 'st-box'} data-key={props.dataKey} aria-label={props.label}>
      {props.children}
    </section>
  )
}

export function Expander(props: {
  label: ReactNode
  open: boolean
  onToggle: (open: boolean) => void
  children: ReactNode
  dataKey?: string | undefined
}) {
  const bodyId = useId()
  return (
    <section className="st-expander" data-key={props.dataKey} data-open={props.open || undefined}>
      <button
        type="button"
        className="st-expander-head"
        aria-expanded={props.open}
        aria-controls={bodyId}
        onClick={() => props.onToggle(!props.open)}
      >
        <span className="st-expander-label">{props.label}</span>
        <Icon name={props.open ? 'expand_less' : 'expand_more'} />
      </button>
      {/* 접어도 안의 글 칸 값은 지킨다(지금 st.expander 는 접어도 위젯이 산다). */}
      <div className="st-expander-body" id={bodyId} hidden={!props.open}>
        {props.children}
      </div>
    </section>
  )
}

export function Divider() {
  return <hr className="st-divider" />
}

export function Badge(props: { color: string; children: ReactNode }) {
  return (
    <span className="st-badge" data-color={props.color}>
      {props.children}
    </span>
  )
}

export function Alert(props: { kind: 'error' | 'warning'; children: ReactNode; icon?: string | null | undefined }) {
  return (
    <div className="st-alert" data-kind={props.kind} role={props.kind === 'error' ? 'alert' : 'status'}>
      <Icon name={props.icon} />
      <div>{props.children}</div>
    </div>
  )
}

export function Heading(props: { icon?: string | null | undefined; text: string; help?: string | null | undefined; level?: 3 | 4 | undefined }) {
  const Tag = props.level === 3 ? 'h3' : 'h4'
  return (
    <Tag className="st-heading">
      <Icon name={props.icon} />
      <span>{props.text}</span>
      <Help text={props.help} />
    </Tag>
  )
}

/** 점선 자리 — 제목 한 줄과 표지 한 줄(지금 module_slot.slot_html). */
export function Slot(props: { title: string; text?: string | undefined; minHeight: string; dataKey?: string | undefined }) {
  return (
    <section className="st-slot" aria-label={props.title} data-key={props.dataKey} style={{ minHeight: props.minHeight }}>
      <strong>{props.title}</strong>
      {props.text ? <span>{props.text}</span> : null}
    </section>
  )
}

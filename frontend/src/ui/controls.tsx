// Purpose: 입력 부품 — 지금 앱의 Streamlit 위젯(글 칸 · 글 상자 · 고르기 · 여럿 고르기 · 토글 · 체크 · 단추 · 테두리 칸 · 펼침 상자 · 배지 · 경고 칸 · 풍선 · 점선 자리)과 같은 모습 · 같은 동작을 짓는다(결정 9).
// 글은 부르는 화면이
// 서버에서 받아 넘긴다(결정 4) — 이 파일은 글을 짓지 않는다. 조합(한글 입력기) 중인 칸에는 값을 다시 쓰지
// 않는다(frontend 12-2).
import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { ExpanderHeadParts } from './ExpanderHead.tsx'
import { Icon } from './Icon.tsx'
import { StateBox } from './StateBox.tsx'
import { Help as TipHelp, TipBubble, useTip } from './Tip.tsx'
import './controls.css'

/** 풍선(help=) — 물음표 아이콘. 풍선 한 부품(Tip.tsx)의 Markdown 꼴 — 마우스 1초 · 초점 0.8초 뒤 뜨고 창에 고정한 자리로
 *  띄워 화면 칸의 스크롤 경계에 잘리지 않는다(지금 Streamlit 풍선처럼). */
export function Help(props: { text: string | null | undefined; label?: string | undefined }) {
  return <TipHelp text={props.text} label={props.label} markdown />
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

// st.text_area 높이 N 가운데 글 상자 밖 몫(라벨 줄 21px · 그 아래 7px)과 글 상자 최소 높이. 지금 테두리는 글 칸(textarea) 바깥 칸이
// 그려 글 칸 110 · 테두리 칸 112 인데, 새 글 상자는 제 테두리를 높이에 넣으므로(border-box) 상자 높이 = N − 28 · 최소 4.25rem + 2px.
const TEXT_AREA_FRAME_PX = 28
const TEXT_AREA_MIN_PX = 61.5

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
      {/* 글자 수는 글 상자 안 오른쪽 아래에 겹쳐 선다(지금 st.text_area 입력 안내 — 줄 자리를 차지하지 않음). */}
      <div className="st-textarea-frame">
        <textarea
          id={id}
          className="st-textarea"
          value={props.value}
          placeholder={props.placeholder}
          maxLength={props.maxLength}
          // 지금 st.text_area(height=N)는 N 이 위젯 칸 전체(라벨 줄 1.5rem · 그 아래 0.5rem · 테두리 칸) 높이라 테두리 칸은 N − 28px 로 선다
          // (VOC 「내용」 height 140 → 테두리 칸 112 · 글 칸 110 — 두 앱 잼 w10 fieldprobe).
          style={props.height ? { height: Math.max(props.height - TEXT_AREA_FRAME_PX, TEXT_AREA_MIN_PX) } : undefined}
          onChange={(event) => props.onChange(event.currentTarget.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
        />
        {props.maxLength ? (
          <span className="st-count" aria-hidden="true" style={focused ? undefined : { visibility: 'hidden' }}>
            {props.value.length}/{props.maxLength}
          </span>
        ) : null}
      </div>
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
  const tip = useTip('center')
  const button = (
    <button
      type={props.type ?? 'button'}
      className="st-button"
      data-kind={props.kind ?? 'secondary'}
      data-width={props.width ?? 'content'}
      data-key={props.dataKey}
      data-busy={props.busy || undefined}
      aria-busy={props.busy || undefined}
      aria-describedby={props.help && tip.open ? tip.id : undefined}
      disabled={props.disabled}
      onClick={props.onClick}
    >
      <Icon name={props.icon} />
      <span>{props.label}</span>
    </button>
  )
  if (!props.help) return button
  // st.button(help=) 풍선 — 브라우저 title 이 아니라 공용 풍선(지금 Streamlit 풍선 · 마우스 1초 · 초점 0.8초 · 마크다운). 감싼 칸이 마우스 ·
  // 초점을 받아 잠긴 단추도 까닭을 보인다(UI-INP-07).
  return (
    <span className="st-tipwrap" data-width={props.width ?? 'content'} {...tip.handlers}>
      {button}
      <TipBubble tip={tip} text={props.help} markdown />
    </span>
  )
}

export function Box(props: {
  children: ReactNode
  dataKey?: string | undefined
  className?: string | undefined
  label?: string | undefined
  /** 다시 읽는 동안 흐림 표지(ui/stale.ts staleMark). */
  stale?: 'true' | undefined
}) {
  return (
    <section className={props.className ? `st-box ${props.className}` : 'st-box'} data-key={props.dataKey} aria-label={props.label} data-stale={props.stale}>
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
  icon?: string | null | undefined
  /** 다시 읽는 동안 머리만 천천히 흐림(지금 st.expander 머리 기본 낡음 흐림 — ui/stale.ts staleMark). */
  staleSlow?: 'true' | undefined
}) {
  const bodyId = useId()
  return (
    <section className="st-expander capa-exp" data-key={props.dataKey} data-open={props.open || undefined}>
      <button
        type="button"
        className="st-expander-head capa-exp-head"
        data-icon={props.icon ? '' : undefined}
        data-stale-slow={props.staleSlow}
        aria-expanded={props.open}
        aria-controls={bodyId}
        onClick={() => props.onToggle(!props.open)}
      >
        <ExpanderHeadParts icon={props.icon} open={props.open} label={props.label} />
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

/** 점선 자리 — 제목 한 줄과 표지 한 줄(지금 module_slot.slot_html). 표지가 빈 글이어도 빈 줄 칸을 둔다(지금 자리는 늘
 *  <span> 을 그려 제목 아래 칸 사이 8px 가 선다 — 「연결 대기」 자리 84px). 인쇄 높이는 자리마다(지금 print_min_height). */
export function Slot(props: {
  title: string
  text?: string | undefined
  minHeight: string
  printMinHeight?: string | undefined
  dataKey?: string | undefined
}) {
  // 상태 그릇(ui/StateBox)의 빈 상태 — 같은 태그 · 클래스 · 글 · 높이(그릇이 minHeight 를 앞에 둔다 — 지금 style 차례 그대로).
  const style = { '--st-slot-print-min-height': props.printMinHeight ?? '240px' } as CSSProperties
  return (
    <StateBox state="empty" as="section" className="st-slot" label={props.title} dataKey={props.dataKey} height={props.minHeight} style={style}>
      <strong>{props.title}</strong>
      <span>{props.text ?? ''}</span>
    </StateBox>
  )
}

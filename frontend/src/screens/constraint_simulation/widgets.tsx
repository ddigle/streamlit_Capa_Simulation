// Purpose: 조건 카드 입력 부품 — 지금 앱 Streamlit 위젯(selectbox · segmented_control · pills + number_input · toggle · multiselect · date 칸)과 같은 자리 · 같은 꼴로 그린다(결정 9).
// 숫자 칸은 Enter · 칸 떠남에 확정한다(치는 동안 서버를 부르지 않는다).
// 글(라벨 · 풍선)은 모두 서버 덩이에서 온다(결정 4).
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { Help as TipHelp, Tipped } from '../../ui/Tip.tsx'

/** 라벨 끝 ⓘ — 마우스 1초 · 초점 0.8초에 연다(지금 위젯 help 풍선 — 공용 풍선 부품: Streamlit 풍선 모습 · Esc 닫힘). 표지 자리 · 크기는 이 화면 꼴. */
export function Help(props: { text: string | null | undefined; label?: string }) {
  return <TipHelp text={props.text} label={props.label} buttonClassName="cs-help" />
}

/** 캡션 한 줄 — `**굵게**` · `:material/이름:` · 마크다운 막음(`\(`)만 푼다(지금 st.caption 의 그 몫). */
export function Caption(props: { text: string; help?: string | null | undefined; className?: string | undefined }) {
  return (
    <p className={`cs-caption${props.className ? ` ${props.className}` : ''}`}>
      <InlineMarkdown text={props.text} />
      <Help text={props.help} />
    </p>
  )
}

const TOKEN = /(\*\*[^*]+\*\*|:material\/[a-z0-9_]+:|:[a-z]+-badge\[[^\]]*\])/g

function unescape(text: string): string {
  return text.replace(/\\([!-/:-@[-`{-~])/g, '$1')
}

export function InlineMarkdown(props: { text: string }) {
  const parts = props.text.split(TOKEN).filter((part) => part !== '')
  return (
    <>
      {parts.map((part, index) => {
        if (part.startsWith('**') && part.endsWith('**')) return <strong key={index}>{unescape(part.slice(2, -2))}</strong>
        const icon = /^:material\/([a-z0-9_]+):$/.exec(part)
        if (icon) return <Icon key={index} name={icon[1]} className="cs-inline-icon" />
        const badge = /^:([a-z]+)-badge\[([^\]]*)\]$/.exec(part)
        if (badge) {
          return (
            <span key={index} className="capa-badge cs-badge" data-color={badge[1]}>
              {unescape(badge[2] ?? '')}
            </span>
          )
        }
        return <span key={index}>{unescape(part)}</span>
      })}
    </>
  )
}

/** 기본값을 떠난 칸 표지(개편 grid-31 · default-reset (가)) — 칸 이름 곁 점 + ↺. ↺ 를 누르면 그 칸만 비워(보내지 않음 — 서버 기본값을
 *  다시 따라감) 초점을 그 칸으로 돌린다. ↺ 풍선 글은 서버(「기본값으로」), 공용 풍선(마우스 1초 · 키보드 초점 곧바로 — kbd-tip (가)).
 *  점은 꾸밈이고 뜻은 ↺ 단추 이름(「<칸 이름> 기본값으로」)이 나른다(색만으로 말하지 않음). */
export type ResetSpec = { help: string; onReset: () => void; focus: () => void }

export function ResetMark(props: { name: string; label: string; reset: ResetSpec | null | undefined; disabled?: boolean | undefined }) {
  const { reset } = props
  if (!reset) return null
  return (
    <span className="cs-reset" data-key={`${props.name}_reset`}>
      <span className="cs-reset-dot" aria-hidden="true" />
      <Tipped text={reset.help} className="cs-reset-tip" markdown={false}>
        <button
          type="button"
          className="cs-reset-button"
          aria-label={`${props.label} ${reset.help}`}
          disabled={props.disabled}
          onClick={() => {
            reset.onReset()
            // 다시 그린 뒤 그 칸으로(↺ 단추는 표지가 걷히며 사라진다).
            window.requestAnimationFrame(() => reset.focus())
          }}
        >
          <span aria-hidden="true">↺</span>
        </button>
      </Tipped>
    </span>
  )
}

function FieldLabel(props: { id: string; label: string; help?: string | null | undefined; hidden?: boolean | undefined; name?: string; reset?: ResetSpec | null | undefined }) {
  return (
    <div className={`cs-label cs-label-end${props.hidden ? ' capa-sr-only' : ''}`}>
      <label htmlFor={props.id}>{props.label}</label>
      <Help text={props.help} />
      <ResetMark name={props.name ?? props.id} label={props.label} reset={props.reset} />
    </div>
  )
}

export type Option<T extends string | number> = { value: T; text: string }

export function SelectField<T extends string | number>(props: {
  name: string
  label: string
  help?: string | null | undefined
  options: readonly Option<T>[]
  value: T | null
  disabled?: boolean | undefined
  onChange: (value: T) => void
  /** 기본값을 떠난 칸이면 이름 곁 점 · ↺(개편 grid-31) — 그 칸을 비우는 일 · 풍선 글. 초점은 이 고르기 칸으로 돌아온다. */
  reset?: { help: string; onReset: () => void } | null | undefined
}) {
  const id = useId()
  const index = props.options.findIndex((option) => option.value === props.value)
  const reset = props.reset ? { ...props.reset, focus: () => document.getElementById(id)?.focus() } : null
  return (
    <div className="cs-field" data-key={props.name}>
      <FieldLabel id={id} label={props.label} help={props.help} name={props.name} reset={reset} />
      <div className="cs-select" data-disabled={props.disabled || undefined}>
        <select
          id={id}
          aria-label={props.label}
          value={index < 0 ? '' : String(index)}
          disabled={props.disabled || !props.options.length}
          onChange={(event) => {
            const picked = props.options[Number(event.currentTarget.value)]
            if (picked) props.onChange(picked.value)
          }}
        >
          {index < 0 ? <option value="">-</option> : null}
          {props.options.map((option, optionIndex) => (
            <option key={String(option.value)} value={String(optionIndex)}>
              {option.text}
            </option>
          ))}
        </select>
        <Icon name="expand_more" className="cs-select-chevron" />
      </div>
    </div>
  )
}

/** 모드 전환 — 라벨을 숨긴 segmented_control, 뜻은 같은 줄 끝 ⓘ 하나. 잠근 갈래는 까닭 풍선이다. */
export function Segmented(props: {
  name: string
  label: string
  help?: string | null | undefined
  options: readonly Option<string>[]
  value: string
  /** 잠긴 줄(지금 st.segmented_control(disabled=True) — 단추마다 풍선 없이 잠김, 뜻은 이름 곁 ⓘ). */
  disabled?: boolean | undefined
  onChange: (value: string) => void
}) {
  return (
    <div className="cs-segmented-row" data-key={props.name}>
      <fieldset className="cs-segmented" disabled={props.disabled}>
        <legend className="capa-sr-only">{props.label}</legend>
        {props.options.map((option) => {
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={props.value === option.value}
              className="cs-segment"
              onClick={() => {
                if (!props.disabled && option.value !== props.value) props.onChange(option.value)
              }}
            >
              {option.text}
            </button>
          )
        })}
      </fieldset>
      <Help text={props.help} />
    </div>
  )
}

export function Toggle(props: {
  name: string
  label: string
  help?: string | null | undefined
  value: boolean
  disabled?: boolean | undefined
  onChange: (value: boolean) => void
}) {
  const id = useId()
  return (
    <div className="cs-toggle-row" data-key={props.name} data-disabled={props.disabled || undefined}>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={props.value}
        aria-label={props.label}
        disabled={props.disabled}
        className="cs-toggle"
        onClick={() => props.onChange(!props.value)}
      >
        <span className="cs-toggle-knob" />
      </button>
      <label htmlFor={id} className="cs-toggle-label">
        {props.label}
      </label>
      <Help text={props.help} />
    </div>
  )
}

/** 숫자 칸(+/− 단추) — Enter · 칸 떠남에 확정한다. 범위 밖이면 끝으로 끼운다(위젯이 막는 것과 같은 결과). */
export function NumberField(props: {
  name: string
  label: string
  labelHidden?: boolean | undefined
  help?: string | null | undefined
  value: number | null
  /** 값이 없을 때(「없음」) 빈 칸에 보일 글 — +/− 는 `fallback` 에서 시작한다. */
  placeholder?: string | undefined
  fallback?: number | undefined
  min: number
  max: number
  step: number
  digits?: number | undefined
  disabled?: boolean | undefined
  onCommit: (value: number) => void
}) {
  const id = useId()
  const shown = props.value === null ? '' : props.value.toFixed(props.digits ?? 0)
  const base = props.value ?? props.fallback ?? props.min
  const [draft, setDraft] = useState<string | null>(null)
  const commit = (text: string) => {
    setDraft(null)
    const number = Number(text)
    if (!Number.isFinite(number) || text.trim() === '') return
    const clamped = Math.min(props.max, Math.max(props.min, number))
    if (clamped !== props.value) props.onCommit(clamped)
  }
  return (
    <div className="cs-field" data-key={props.name}>
      <FieldLabel id={id} label={props.label} help={props.help} hidden={props.labelHidden} />
      <div className="cs-number" data-disabled={props.disabled || undefined}>
        <input
          id={id}
          inputMode="decimal"
          value={draft ?? shown}
          placeholder={props.placeholder}
          disabled={props.disabled}
          onChange={(event) => setDraft(event.currentTarget.value)}
          onBlur={(event) => commit(event.currentTarget.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit(event.currentTarget.value)
            if (event.key === 'Escape') setDraft(null)
          }}
        />
        <button
          type="button"
          aria-label="줄이기"
          disabled={props.disabled || base - props.step < props.min}
          onClick={() => props.onCommit(Math.max(props.min, base - props.step))}
        >
          <Icon name="remove" />
        </button>
        <button
          type="button"
          aria-label="늘리기"
          disabled={props.disabled || base + props.step > props.max}
          onClick={() => props.onCommit(Math.min(props.max, props.value === null ? base : base + props.step))}
        >
          <Icon name="add" />
        </button>
      </div>
    </div>
  )
}

/** 버튼 + 직접 입력(지금 preset_number_field) — 정본 하나를 두 칸이 나눈다. 맞춤 값이면 보이는 버튼은 모두 꺼진다. */
export function PresetNumber(props: {
  name: string
  field: {
    label: string
    input_label: string
    unit: string
    step: number
    help: string | null
    tone: 'warning' | 'accent'
    none_label: string | null
    none_placeholder?: string
    digits?: number
    presets: (number | null)[]
    value: number | null
    fallback: number
    min: number
    max: number
    disabled?: boolean | undefined
    /** 기본값을 떠난 칸이면 서버가 싣는 표지(개편 grid-31 — 풍선 글). */
    reset?: { help: string } | null | undefined
  }
  onChange: (value: number | null) => void
  /** ↺ 를 누르면 — 그 칸을 비워 서버 기본값을 다시 따라감(applyPatch undefined). 없으면 ↺ 를 두지 않는다(개조 일정 칸 — held_part). */
  onReset?: (() => void) | undefined
}) {
  const { field } = props
  const label = (preset: number | null) => (preset === null ? (field.none_label ?? '') : `${preset}${field.unit}`)
  const box = useRef<HTMLDivElement>(null)
  const reset =
    field.reset && props.onReset
      ? { help: field.reset.help, onReset: props.onReset, focus: () => box.current?.querySelector<HTMLInputElement>('input')?.focus() }
      : null
  return (
    <div className="cs-field" data-key={props.name} ref={box}>
      <div className="cs-label">
        <span>{field.label}</span>
        <Help text={field.help} />
        <ResetMark name={props.name} label={field.label} reset={reset} disabled={field.disabled} />
      </div>
      <fieldset className="cs-pills" data-tone={field.tone}>
        <legend className="capa-sr-only">{field.label}</legend>
        {field.presets.map((preset) => (
          <button
            key={String(preset)}
            type="button"
            className="cs-pill"
            aria-pressed={field.value === preset}
            disabled={field.disabled}
            onClick={() => props.onChange(preset)}
          >
            {label(preset)}
          </button>
        ))}
      </fieldset>
      <div className="cs-number-row">
        <NumberField
          name={`${props.name}_input`}
          label={field.input_label}
          labelHidden
          value={field.value ?? (field.none_placeholder ? null : field.fallback)}
          placeholder={field.none_placeholder}
          fallback={field.fallback}
          min={field.min}
          max={field.max}
          step={field.step}
          digits={field.digits}
          disabled={field.disabled}
          onCommit={(value) => {
            // 칸이 보이는 자리까지 반 올림(정수 칸 109.5 → 110, 소수 첫째 칸 112.25 → 112.3).
            const scale = 10 ** (field.digits ?? 0)
            props.onChange(Math.floor(value * scale + 0.5) / scale)
          }}
        />
        <span className="cs-caption cs-unit-caption">{field.unit} 직접 입력</span>
      </div>
    </div>
  )
}

/** 여럿 고름(찾기 됨) — 고른 것은 칩, 목록은 고른 차례를 지킨다. 「전체 선택」 은 두지 않는다(지금 select_all=False). */
export function MultiSelect(props: {
  name: string
  label: string
  help?: string | null | undefined
  options: readonly Option<string>[]
  value: readonly string[]
  placeholder: string
  disabled?: boolean | undefined
  onChange: (value: string[]) => void
}) {
  const id = useId()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const box = useRef<HTMLDivElement>(null)
  const texts = useMemo(() => new Map(props.options.map((option) => [option.value, option.text])), [props.options])
  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])
  const left = props.options.filter(
    (option) => !props.value.includes(option.value) && option.text.toLowerCase().includes(query.trim().toLowerCase()),
  )
  return (
    <div className="cs-field" data-key={props.name} ref={box}>
      <FieldLabel id={id} label={props.label} help={props.help} />
      <div className="cs-multi" data-disabled={props.disabled || undefined} data-open={open || undefined}>
        <div className="cs-multi-box">
          {props.value.map((unit) => (
            <span key={unit} className="cs-chip">
              <span>{texts.get(unit) ?? unit}</span>
              <button
                type="button"
                aria-label={`${texts.get(unit) ?? unit} 빼기`}
                disabled={props.disabled}
                onClick={() => props.onChange(props.value.filter((item) => item !== unit))}
              >
                <Icon name="close" />
              </button>
            </span>
          ))}
          <input
            id={id}
            className="cs-multi-input"
            value={query}
            disabled={props.disabled}
            placeholder={props.value.length ? '' : props.placeholder}
            onFocus={() => setOpen(true)}
            onChange={(event) => {
              setQuery(event.currentTarget.value)
              setOpen(true)
            }}
            onKeyDown={(event) => {
              if (event.key === 'Escape') setOpen(false)
            }}
          />
          <Icon name="expand_more" className="cs-select-chevron" />
        </div>
        {open && !props.disabled ? (
          <ul className="cs-multi-list" aria-label={props.label}>
            {left.length ? (
              left.map((option) => (
                <li key={option.value}>
                  <button
                    type="button"
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => {
                      props.onChange([...props.value, option.value])
                      setQuery('')
                      setOpen(false)
                    }}
                  >
                    {option.text}
                  </button>
                </li>
              ))
            ) : (
              <li className="cs-multi-empty">결과 없음</li>
            )}
          </ul>
        ) : null}
      </div>
    </div>
  )
}

export function DateField(props: {
  name: string
  label: string
  help?: string | null | undefined
  value: string
  disabled?: boolean | undefined
  onChange: (value: string) => void
}) {
  const id = useId()
  return (
    // 글자 언어 ko — 지금 날짜 칸 부품 뿌리(date_panel.html <div class="capa-date-root" lang="ko">)와 같다(문서는 en).
    <div className="cs-field" lang="ko" data-key={props.name}>
      <FieldLabel id={id} label={props.label} help={props.help} />
      <div className="cs-date" data-disabled={props.disabled || undefined}>
        <input
          id={id}
          type="date"
          value={props.value}
          disabled={props.disabled}
          onChange={(event) => {
            if (event.currentTarget.value) props.onChange(event.currentTarget.value)
          }}
        />
      </div>
    </div>
  )
}

/** 테두리 상자(st.container(border=True)) — 제목 줄 · 풍선. */
export function Box(props: { name?: string | undefined; title?: string | undefined; help?: string | null | undefined; children: ReactNode }) {
  return (
    <section className="cs-box" data-key={props.name}>
      {props.title ? (
        <h3 className="cs-box-title">
          <strong>{props.title}</strong>
          <Help text={props.help} />
        </h3>
      ) : null}
      {props.children}
    </section>
  )
}

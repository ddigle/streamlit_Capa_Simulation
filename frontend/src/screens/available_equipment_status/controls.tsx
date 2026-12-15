// Purpose: 가용설비 현황 조작 부품 — 지금 Streamlit 위젯 꼴을 입힌 탭(stateful_tabs) · 고르기 줄(segmented_control) · 고르기(selectbox) · 여럿 고르기(multiselect) · 사이드바 설정 상자(settings_box).
// 화면 글은 부르는 쪽이 준다.
import { useContext, useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { PageBoxSlotContext } from '../../shell/slots.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Chip } from '../../ui/kit/Chip.tsx'
import { Help } from '../../ui/controls.tsx'
import { TipBubble, useTip } from '../../ui/Tip.tsx'

export type TabItem<T extends string> = { id: T; label: string; icon: string }

/** 화면 안 탭 줄(st.tabs 꼴 — 아이콘 + 이름, 고른 탭 밑줄). 저장 안 한 편집이 있으면 이름 옆 점. */
export function ScreenTabs<T extends string>(props: {
  items: readonly TabItem<T>[]
  value: T
  onChange: (value: T) => void
  label: string
  dots?: ReadonlySet<T>
  testId: string
}) {
  return (
    <div className="eq-tabs" role="tablist" aria-label={props.label} data-testid={props.testId}>
      {props.items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          aria-selected={props.value === item.id}
          className="eq-tab"
          data-tab={item.id}
          onClick={() => props.onChange(item.id)}
        >
          <Icon name={item.icon} />
          <span>{item.label}</span>
          {props.dots?.has(item.id) ? <span className="eq-tab-dot" aria-label="저장하지 않은 편집" /> : null}
        </button>
      ))}
    </div>
  )
}

/** 고르기 줄(st.segmented_control — 반드시 하나). */
export function Segmented(props: {
  options: readonly string[]
  value: string
  onChange: (value: string) => void
  label: string
  disabled?: ReadonlySet<string>
  testId: string
}) {
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 단추 묶음(st.segmented_control)의 접근성 이름
    <div className="eq-segmented" role="group" aria-label={props.label} data-testid={props.testId}>
      {props.options.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={props.value === option}
          className="eq-segment"
          onClick={() => props.onChange(option)}
          data-pending={props.disabled?.has(option) || undefined}
        >
          {option}
        </button>
      ))}
    </div>
  )
}

/** 고르기(st.selectbox — 라벨 줄 없이 접근성 이름만). `locked` 는 잠근 선택지 → 까닭(그 줄을 흐리게 막고 까닭을 풍선 이름으로 —
 *  UI-INP-07, 고른 채 잠기면 부르는 쪽이 결과 자리에 까닭을 적는다). */
export function Select(props: {
  options: readonly string[]
  value: string
  onChange: (value: string) => void
  label: string
  testId: string
  locked?: Readonly<Record<string, string>> | undefined
}) {
  return (
    <select
      className="eq-select"
      aria-label={props.label}
      value={props.value}
      data-testid={props.testId}
      onChange={(event) => props.onChange(event.currentTarget.value)}
    >
      {props.options.map((option) => {
        const reason = props.locked?.[option]
        return (
          <option key={option} value={option} disabled={Boolean(reason)} title={reason}>
            {option}
          </option>
        )
      })}
    </select>
  )
}

export type Choice = { value: string; label: string }

/** 여럿 고르기(st.multiselect — 고른 값은 알약, 펼치면 찾기 + 체크 목록). 비면 placeholder. */
export function MultiSelect(props: {
  label: string
  options: readonly Choice[]
  value: readonly string[]
  onChange: (value: string[]) => void
  placeholder: string
  testId: string
  /** 칸 이름 곁 풍선(st.multiselect help=) — 비면 없음. */
  help?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const box = useRef<HTMLDivElement>(null)
  const field = useRef<HTMLButtonElement>(null)
  const listId = useId()
  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    // 목록이 열린 동안 칸 안 Esc 는 목록만 닫는다(지금 st.multiselect — 둘레 판 · 팝업은 그대로, 다음 Esc 가 판을 닫는다). 키를 막아
    // 둘레 손 팝오버(창에서 듣는다 — 문서가 먼저) · 팝업(<dialog>)으로 번지지 않는다. 목록 안 초점은 칸 단추로 돌린다(목록이 걷히며
    // 초점을 잃지 않게).
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented || !box.current?.contains(document.activeElement)) return
      event.preventDefault()
      const inList = Boolean(document.getElementById(listId)?.contains(document.activeElement))
      setOpen(false)
      if (inList) field.current?.focus()
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, listId])
  const labelOf = new Map(props.options.map((option) => [option.value, option.label]))
  const wanted = query.trim().toLocaleLowerCase('ko')
  const shown = props.options.filter((option) => !wanted || option.label.toLocaleLowerCase('ko').includes(wanted))
  const toggle = (value: string) => {
    props.onChange(props.value.includes(value) ? props.value.filter((item) => item !== value) : [...props.value, value])
  }
  return (
    <div className="eq-multi" ref={box} data-testid={props.testId}>
      <span className="eq-field-label" data-help={props.help ? '' : undefined}>
        {props.label}
        {props.help ? <Help text={props.help} /> : null}
      </span>
      <button
        ref={field}
        type="button"
        className="eq-multi-field"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen(!open)}
      >
        {props.value.length ? (
          props.value.map((value) => (
            <Chip key={value} look="eq" text={labelOf.get(value) ?? value} />
          ))
        ) : (
          <span className="eq-placeholder">{props.placeholder}</span>
        )}
        <Icon name="expand_more" className="eq-multi-chevron" />
      </button>
      {open ? (
        <div className="eq-multi-pop" id={listId} aria-label={props.label}>
          <input
            className="eq-multi-search"
            value={query}
            placeholder={props.placeholder}
            aria-label={props.label}
            onChange={(event) => setQuery(event.currentTarget.value)}
          />
          {props.value.length ? (
            <button type="button" className="eq-multi-clear" onClick={() => props.onChange([])}>
              ×
            </button>
          ) : null}
          <div className="eq-multi-list">
            {shown.map((option) => (
              <label key={option.value} className="eq-multi-option">
                <input type="checkbox" checked={props.value.includes(option.value)} onChange={() => toggle(option.value)} />
                <span>{option.label}</span>
              </label>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  )
}

/** 사이드바 「… 설정」 상자 — 상자 자체가 전폭 단추라 누르면 팝업(지금 settings_box). 조회 조건 패널 밑 · 카드 위. */
/** `emptyConditions` — 설비 DB 를 못 읽은 회차: 지금 앱은 조회 조건 제목 아래 칸 없는 조건 패널(빈 띠 — 위 · 아래 안 여백과 1px 선만)을
 *  세운 뒤 이 상자를 둔다(설비 시나리오 칸이 서지 않음). 새 껍데기 조건 패널은 칸이 없으면 서지 않아 이 상자 자리 앞에 같은 빈 띠를 둔다. */
export function SettingsBox(props: { label: string; help: string; onOpen: () => void; disabled?: boolean; emptyConditions?: boolean; children?: ReactNode }) {
  const slot = useContext(PageBoxSlotContext)
  // 상자 단추 풍선 — 지금 settings_box 의 st.button(help=) 풍선과 같은 공용 풍선 부품(마우스 1초 · 초점 0.8초 · Esc 닫힘, 맨 글).
  const tip = useTip('center')
  if (!slot) return null
  return createPortal(
    <>
      {props.emptyConditions ? <div className="capa-conditions eq-empty-conditions" data-testid="equipment_empty_conditions" aria-hidden="true" /> : null}
      <button
        type="button"
        className="eq-settings-box"
        data-key="equipment_settings_open_v1"
        aria-describedby={props.help ? tip.id : undefined}
        disabled={props.disabled}
        onClick={props.onOpen}
        {...(props.help ? tip.handlers : {})}
      >
        <Icon name="settings" />
        <span className="eq-settings-label">{props.label}</span>
        <span className="eq-settings-mark" aria-hidden="true">
          ⇕
        </span>
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} /> : null}
    </>,
    slot,
  )
}

/** 결과 제목 줄 — 제목(h4)과 오른쪽 끝 작은 값 글(render_heading_value). 자리가 모자라면 값 글이 다음 줄 오른쪽으로 내려간다.
 *  `push` 는 지금 「push」 값 글(VALUE_END_STYLE — 좁은 창에서도 줄 오른쪽 끝)이다. */
/** 소제목 줄(지금 profile_caption.render_profile_heading · render_heading_value) — 제목 곁 풍선은 st.markdown(help=) 의 ⓘ 표지(공용
 *  풍선)이고, 값 글은 제목 바로 뒤(after) 또는 줄 오른쪽 끝(push). */
export function HeadingValue(props: { title: string; value?: string | null; icon?: string | null; help?: string | null; push?: boolean }) {
  return (
    <div className="eq-heading-row">
      <h4 className="eq-heading">
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.title}</span>
        <Help text={props.help} />
      </h4>
      {props.value ? <span className={props.push ? 'eq-heading-value eq-heading-push' : 'eq-heading-value'}>{props.value}</span> : null}
    </div>
  )
}

/** 마크다운 제목 글(「#### :material/x: 이름」)을 아이콘 · 글로 가른다. */
export function headingParts(markdown: string): { icon: string | null; text: string } {
  const body = markdown.replace(/^#+\s*/, '')
  const match = /^:material\/([a-z_]+):\s*(.*)$/.exec(body)
  return match ? { icon: match[1] ?? null, text: match[2] ?? '' } : { icon: null, text: body }
}

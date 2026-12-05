// Purpose: 산출 결과 화면의 입력 부품 — 지금 Streamlit 위젯(탭 · 표시 방식 고름 · 고르기 상자 · 토글 · 여러 고름 · 풍선 · 「내려받기 ▾」 · 접는 상자)과 같은 꼴 · 같은 낱말로 그린다(결정 9).
// 글은 모두 서버 덩이에서 받는다(결정 4) — 여기는 꼴과 키보드 동작만.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { ExpanderHeadParts } from '../../ui/ExpanderHead.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Help as TipHelp } from '../../ui/Tip.tsx'

/** 안쪽 탭 줄(st.tabs — 아이콘 + 글, 열린 탭은 강조색 밑줄). 화살표 키로 옮긴다. */
export function InnerTabs(props: {
  tabs: { label: string; icon: string }[]
  active: string
  onPick: (label: string) => void
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([])
  return (
    <div className="calc-tabs" role="tablist" data-key="calculation_result_active_tab">
      {props.tabs.map((tab, index) => (
        <button
          key={tab.label}
          ref={(element) => {
            refs.current[index] = element
          }}
          type="button"
          role="tab"
          className="calc-tab"
          aria-selected={tab.label === props.active}
          tabIndex={tab.label === props.active ? 0 : -1}
          onClick={() => props.onPick(tab.label)}
          onKeyDown={(event) => {
            const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
            if (!step) return
            event.preventDefault()
            const next = (index + step + props.tabs.length) % props.tabs.length
            refs.current[next]?.focus()
            props.onPick(props.tabs[next]?.label ?? tab.label)
          }}
        >
          <Icon name={tab.icon} />
          <span>{tab.label}</span>
        </button>
      ))}
    </div>
  )
}

/** 풍선 ⓘ — 칸 이름 곁 물음표(st 위젯 help — 공용 풍선 부품: Streamlit 풍선 모습 · 마우스 1초 · 초점 0.8초 · Esc 닫힘). 표지 꼴은 이 화면 것. */
export function HelpTip(props: { text: string | null | undefined }) {
  return <TipHelp text={props.text} markdown={false} buttonClassName="calc-help" />
}

function Label(props: { id?: string; text: string; help?: string | null | undefined; hidden?: boolean | undefined }) {
  return (
    <div className="calc-label" id={props.id} hidden={props.hidden}>
      <span>{props.text}</span>
      <HelpTip text={props.help} />
    </div>
  )
}

/** st.segmented_control — 한 줄 단추 무리, 고른 단추가 강조색. */
export function Segmented(props: {
  label: string
  help?: string | null
  options: string[]
  value: string
  onPick: (value: string) => void
  name: string
}) {
  const id = useId()
  return (
    <div className="calc-field" data-key={props.name}>
      <Label id={id} text={props.label} help={props.help} />
      <fieldset className="calc-segmented" aria-labelledby={id}>
        {props.options.map((option) => (
          <button
            key={option}
            type="button"
            aria-pressed={option === props.value}
            className="calc-segment"
            onClick={() => props.onPick(option)}
          >
            {option}
          </button>
        ))}
      </fieldset>
    </div>
  )
}

/** st.selectbox — 칸 하나 + 펼침 표지. 잠기면 풍선이 까닭을 말한다(UI-INP-07). */
export function SelectBox(props: {
  label: string
  options: string[]
  texts?: string[]
  value: string
  onPick: (value: string) => void
  disabled?: boolean
  help?: string | null
  name: string
  collapsed?: boolean
  width?: number
}) {
  const id = useId()
  return (
    <div className="calc-field" data-key={props.name} style={props.width ? { width: props.width } : undefined}>
      <Label id={id} text={props.label} help={props.help} hidden={props.collapsed} />
      <div className="calc-select" data-disabled={props.disabled || undefined}>
        <select
          aria-labelledby={props.collapsed ? undefined : id}
          aria-label={props.collapsed ? props.label : undefined}
          value={props.value}
          disabled={props.disabled}
          onChange={(event) => props.onPick(event.target.value)}
        >
          {props.options.map((option, index) => (
            <option key={option} value={option}>
              {props.texts?.[index] ?? option}
            </option>
          ))}
        </select>
        <Icon name="keyboard_arrow_down" className="calc-select-chevron" />
      </div>
    </div>
  )
}

/** st.toggle — 밀어 켜는 단추 + 글. */
export function Toggle(props: { label: string; value: boolean; onChange: (value: boolean) => void; name: string }) {
  return (
    <label className="calc-toggle" data-key={props.name}>
      <input type="checkbox" role="switch" aria-checked={props.value} checked={props.value} onChange={(event) => props.onChange(event.target.checked)} />
      <span className="calc-toggle-track" aria-hidden="true">
        <span className="calc-toggle-thumb" />
      </span>
      <span>{props.label}</span>
    </label>
  )
}

/** st.button(width="stretch") — 카드 안 넓은 단추. */
export function WideButton(props: { label: string; icon?: string; onClick: () => void; name: string; disabled?: boolean }) {
  return (
    <button type="button" className="calc-button calc-button-wide" data-key={props.name} onClick={props.onClick} disabled={props.disabled}>
      <Icon name={props.icon} />
      <span>{props.label}</span>
    </button>
  )
}

/** st.multiselect(placeholder 「전체」 · select_all) — 고른 값은 칩, 펼치면 체크 목록. */
export function MultiSelect(props: {
  label: string
  options: string[]
  texts: string[]
  value: readonly string[]
  placeholder: string
  selectAll: string
  onChange: (value: string[]) => void
  name: string
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const id = useId()
  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])
  const textOf = (value: string) => props.texts[props.options.indexOf(value)] ?? value
  const toggle = (option: string) => {
    const has = props.value.includes(option)
    const next = has ? props.value.filter((value) => value !== option) : [...props.value, option]
    props.onChange(props.options.filter((value) => next.includes(value)))
  }
  return (
    <div className="calc-field" data-key={props.name} ref={box}>
      <Label id={id} text={props.label} />
      <div className="calc-multi" data-open={open || undefined}>
        <button
          type="button"
          className="calc-multi-head"
          aria-expanded={open}
          aria-labelledby={id}
          onClick={() => setOpen(!open)}
          onKeyDown={(event) => {
            if (event.key === 'Escape') setOpen(false)
          }}
        >
          {props.value.length === 0 ? <span className="calc-multi-placeholder">{props.placeholder}</span> : null}
          {props.value.map((value) => (
            <span key={value} className="calc-chip">
              {textOf(value)}
            </span>
          ))}
          <Icon name="keyboard_arrow_down" className="calc-select-chevron" />
        </button>
        {props.value.length > 0 ? (
          <button type="button" className="calc-multi-clear" aria-label={props.placeholder} onClick={() => props.onChange([])}>
            <Icon name="close" />
          </button>
        ) : null}
        {open ? (
          <div className="calc-menu" aria-labelledby={id}>
            <button type="button" className="calc-menu-item calc-menu-all" onClick={() => props.onChange([...props.options])}>
              {props.selectAll}
            </button>
            {props.options.map((option) => (
              <label key={option} className="calc-menu-item">
                <input type="checkbox" checked={props.value.includes(option)} onChange={() => toggle(option)} />
                <span>{textOf(option)}</span>
              </label>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  )
}

/** 「내려받기 ▾」 메뉴(table_toolbar.render_download_menu) — 안에 CSV · 시트 엑셀 받기. 파일은 서버가 누를 때 짓는다. */
export function DownloadMenu(props: { label: string; items: { label: string; href: string; file: string }[]; name: string }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', escape)
    }
  }, [open])
  return (
    <div className="calc-download" ref={box} data-key={props.name}>
      <button type="button" className="calc-button calc-button-small capa-popover-toggle" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name="download" />
        <span>{props.label}</span>
        <Icon name="expand_more" />
      </button>
      {open ? (
        <div className="calc-menu calc-download-menu" role="menu">
          {props.items.map((item) => (
            <a key={item.href} role="menuitem" className="calc-button calc-download-item" href={item.href} download={item.file} onClick={() => setOpen(false)}>
              <Icon name="download" />
              <span>{item.label}</span>
            </a>
          ))}
        </div>
      ) : null}
    </div>
  )
}

/** CSV 단추 하나(render_csv_download — 메뉴 없이). */
export function DownloadButton(props: { label: string; href: string; file: string; name: string; full?: boolean }) {
  // full — 지금 render_csv_download(st.download_button secondary · 35px) 꼴. 아니면 표 머리 줄 내려받기 단추 꼴(28px).
  return (
    <a className={props.full ? 'calc-button' : 'calc-button calc-button-small'} href={props.href} download={props.file} data-key={props.name}>
      <Icon name="download" />
      <span>{props.label}</span>
    </a>
  )
}

/** 접는 상자(st.expander) — 편 상태는 부르는 쪽(화면 값 칸)이 든다. */
export function Expander(props: { label: string; open: boolean; onToggle: (open: boolean) => void; name: string; children: ReactNode }) {
  const body = useId()
  return (
    // 머리를 품은 칸(.capa-stale-split) — 화면이 다시 읽는 동안 펼침 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림, screens.css).
    // 머리는 펼침 머리 한 벌(ui/ExpanderHead — 지금 st.expander 33px · 왼쪽 세모 · 바탕 없음, 두 앱 장면 w10-scr-b exp).
    <section className="calc-expander capa-exp capa-stale-split" data-key={props.name} data-open={props.open || undefined}>
      <button type="button" className="calc-expander-head capa-exp-head capa-stale-head" aria-expanded={props.open} aria-controls={body} onClick={() => props.onToggle(!props.open)}>
        <ExpanderHeadParts open={props.open} label={props.label} />
      </button>
      <div className="calc-expander-body" id={body} hidden={!props.open}>
        {props.open ? props.children : null}
      </div>
    </section>
  )
}

// Purpose: 공정 Capa 상세가 쓰는 작은 조작 부품 — 지금 Streamlit 위젯 꼴(tertiary 단추 · pills · segmented_control · toggle · 팝오버 메뉴 · 접는 상자 · 캡션 풍선 ⓘ · 배지)을 이 화면 안에서 같은 모습으로 짓는다(결정 9).
// 글은 서버가 준다.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'

/** 캡션 · 위젯 곁 풍선(지금 st.caption(help=) · 위젯 help — 물음표 원 하나, 올리거나 초점이면 글). */
export function Help(props: { text: string | null | undefined; label?: string }) {
  const id = useId()
  if (!props.text) return null
  return (
    <span className="pcd-help">
      <button type="button" className="pcd-help-mark" aria-label={props.label ?? '도움말'} aria-describedby={id}>
        <Icon name="help" />
      </button>
      <span role="tooltip" id={id} className="pcd-tip">
        {props.text}
      </span>
    </span>
  )
}

/** 캡션 한 줄 — 아이콘 · **굵은 낱말** · 글 · 풍선. 굵은 낱말은 서버가 나눠 준다. */
export function Caption(props: { icon?: string | null; strong?: string; text: string; help?: string | null; className?: string; dataKey?: string }) {
  return (
    <p className={`pcd-caption ${props.className ?? ''}`} data-key={props.dataKey}>
      {props.icon ? <Icon name={props.icon} /> : null}
      {props.strong ? <strong>{props.strong}</strong> : null}
      <span>{props.text}</span>
      <Help text={props.help} />
    </p>
  )
}

const BADGE_COLORS = new Set(['gray', 'blue', 'green', 'orange', 'red', 'violet', 'yellow'])

export function Badge(props: { color: string; text: string }) {
  return (
    <span className="pcd-badge" data-color={BADGE_COLORS.has(props.color) ? props.color : 'gray'}>
      {props.text}
    </span>
  )
}

export function TertiaryButton(props: {
  label: string
  icon?: string | null
  help?: string | null
  disabled?: boolean
  dataKey?: string
  className?: string
  srOnlyLabel?: boolean
  onClick?: () => void
}) {
  return (
    <span className="pcd-tertiary-wrap">
      <button
        type="button"
        className={`pcd-tertiary ${props.className ?? ''}`}
        data-key={props.dataKey}
        disabled={props.disabled}
        title={props.help ?? undefined}
        aria-label={props.srOnlyLabel ? props.label : undefined}
        onClick={props.onClick}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        {props.srOnlyLabel ? null : <span>{props.label}</span>}
      </button>
    </span>
  )
}

/** st.page_link 꼴 — 아이콘 + 글, 꺼지면 흐리게 · 누르지 못함(풍선이 까닭). */
export function PageLink(props: { label: string; icon?: string; href: string; disabled?: boolean; help?: string | null; onGo: (href: string) => void }) {
  return (
    <a
      className="pcd-page-link"
      href={props.disabled ? undefined : props.href}
      aria-disabled={props.disabled || undefined}
      title={props.help ?? undefined}
      onClick={(event) => {
        event.preventDefault()
        if (!props.disabled) props.onGo(props.href)
      }}
    >
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.label}</span>
    </a>
  )
}

/** st.pills(selection_mode="multi") — 라벨은 숨기고(접근 이름만) 칩 여럿. */
export function Pills(props: { label: string; options: [string, string][]; selected: readonly string[]; dataKey: string; onToggle: (value: string) => void }) {
  return (
    <fieldset className="pcd-pills" data-key={props.dataKey}>
      <legend className="capa-sr-only">{props.label}</legend>
      {props.options.map(([value, text]) => {
        const on = props.selected.includes(value)
        return (
          <button key={value} type="button" className="pcd-pill" aria-pressed={on} data-on={on || undefined} onClick={() => props.onToggle(value)}>
            {text}
          </button>
        )
      })}
    </fieldset>
  )
}

/** st.segmented_control(required) — 붙은 단추 하나 고름(라디오). */
export function Segmented(props: { label: string; options: [string, string][]; value: string; dataKey: string; onChange: (value: string) => void }) {
  const name = useId()
  return (
    <fieldset className="pcd-segmented" data-key={props.dataKey}>
      <legend className="capa-sr-only">{props.label}</legend>
      {props.options.map(([value, text]) => {
        const on = props.value === value
        return (
          <label key={value} className="pcd-segment" data-on={on || undefined}>
            <input type="radio" name={name} value={value} checked={on} onChange={() => props.onChange(value)} />
            <span>{text}</span>
          </label>
        )
      })}
    </fieldset>
  )
}

/** st.toggle — 스위치 + 글 + 풍선. */
export function Toggle(props: { label: string; on: boolean; disabled?: boolean; help?: string | null; dataKey: string; onChange: (on: boolean) => void }) {
  return (
    <span className="pcd-toggle-wrap" data-key={props.dataKey}>
      <label className="pcd-toggle" data-disabled={props.disabled || undefined}>
        <input type="checkbox" checked={props.on} disabled={props.disabled} onChange={(event) => props.onChange(event.target.checked)} />
        <span className="pcd-switch" aria-hidden="true" />
        <span>{props.label}</span>
      </label>
      <Help text={props.help} />
    </span>
  )
}

/** st.popover 꼴 메뉴 — 단추를 누르면 아래에 판이 서고, 밖을 누르거나 Esc 면 닫힌다. */
export function Menu(props: { label: string; icon?: string; dataKey: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    if (!open) return
    const onDown = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])
  return (
    <span className="pcd-menu" ref={box} data-key={props.dataKey}>
      <button type="button" className="pcd-secondary" aria-expanded={open} onClick={() => setOpen(!open)}>
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {open ? (
        <span className="pcd-menu-panel">{props.children}</span>
      ) : null}
    </span>
  )
}

/** 내려받기 단추(st.download_button 꼴) — 서버 주소로 받는다. */
export function Download(props: { label: string; href: string; fileName: string; dataKey: string; icon?: string }) {
  return (
    <a className="pcd-secondary pcd-download" href={props.href} download={props.fileName} data-key={props.dataKey}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.label}</span>
    </a>
  )
}

/** st.expander 꼴 접는 상자 — 펼침은 부르는 쪽이 쥔다(화면 값 칸). */
export function Expander(props: { label: string; icon?: string; open: boolean; dataKey: string; onToggle: (open: boolean) => void; children: ReactNode }) {
  const body = useId()
  return (
    <section className="pcd-expander" data-key={props.dataKey} data-open={props.open || undefined}>
      <button type="button" className="pcd-expander-head" aria-expanded={props.open} aria-controls={body} onClick={() => props.onToggle(!props.open)}>
        {props.icon ? <Icon name={props.icon} /> : null}
        <span className="pcd-expander-label">{props.label}</span>
        <Icon name={props.open ? 'expand_less' : 'expand_more'} className="pcd-expander-chevron" />
      </button>
      {props.open ? (
        <div className="pcd-expander-body" id={body}>
          {props.children}
        </div>
      ) : null}
    </section>
  )
}

/** 「데이터 Error」 마크 — 글은 알림(PD-01)으로만 간다(지금 data_error_mark). `next` 는 마크 곁 「Alarm 확인 필요」(서버 글). */
export function ErrorMark(props: { text: string; next?: string | null | undefined; dataKey?: string }) {
  return (
    <span className="pcd-error-mark-row">
      <span className="capa-data-error-mark" data-code="PD-01" data-key={props.dataKey ?? 'capa-data-error-mark'}>
        <span className="capa-data-error-mark-icon" aria-hidden="true">
          !
        </span>
        {props.text}
      </span>
      {props.next ? <span className="pcd-error-mark-next">{props.next}</span> : null}
    </span>
  )
}

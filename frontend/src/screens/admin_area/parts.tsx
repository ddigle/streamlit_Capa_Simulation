// Purpose: Admin Area 의 작은 부품 — 지금 Streamlit 단추 · 팝오버 · 팝업 · 알림 상자 · 풍선 · 알림창(flash) 꼴.
// 이 화면 안에만 둔다(공용 부품으로 올리는 일은 통합 단계 몫). 꼴은 admin.css 의 토큰 변수만 쓴다.
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { Icon } from '../../ui/Icon.tsx'

export function Button(props: {
  label: string
  icon?: string
  kind?: 'primary' | 'secondary' | 'tertiary'
  disabled?: boolean
  help?: string | null | undefined
  onClick?: () => void
  name?: string
  type?: 'button' | 'submit'
}) {
  return (
    <span className="adm-help-wrap" data-help={props.help ?? undefined}>
      <button
        type={props.type ?? 'button'}
        className="adm-button"
        data-kind={props.kind ?? 'secondary'}
        data-key={props.name}
        disabled={props.disabled}
        title={props.help ?? undefined}
        aria-label={props.label}
        onClick={props.onClick}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
      </button>
    </span>
  )
}

export function LinkButton(props: { label: string; icon?: string; href: string; help?: string; name?: string }) {
  return (
    <a className="adm-button" data-kind="secondary" data-key={props.name} href={props.href} title={props.help} download>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.label}</span>
    </a>
  )
}

/** 물음표 풍선(Streamlit help) — 마우스 · 키보드로 연다. */
export function Help(props: { text: string | null | undefined }) {
  if (!props.text) return null
  return (
    <button type="button" className="adm-help" aria-label={props.text} title={props.text}>
      <Icon name="help" />
    </button>
  )
}

/** 표 위 작은 표 도구 단추(지금 table_toolbar 의 CSV 내려받기 아이콘 단추). */
export function Popover(props: {
  label: string
  icon?: string
  name: string
  children: ReactNode
  wide?: boolean
  /** 단추 풍선(지금 st.popover(help=)) — 비면 없음. */
  help?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const id = useId()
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
    <span className="adm-popover" ref={box} data-key={props.name}>
      <button
        type="button"
        className="adm-button"
        data-kind="secondary"
        aria-expanded={open}
        aria-controls={id}
        title={props.help}
        onClick={() => setOpen(!open)}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {open ? (
        <section className="adm-popover-body" id={id} aria-label={props.label} data-wide={props.wide || undefined}>
          {props.children}
        </section>
      ) : null}
    </span>
  )
}

export function Dialog(props: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])
  return (
    <dialog
      ref={ref}
      className="adm-dialog"
      data-wide={props.wide || undefined}
      aria-label={props.title}
      onCancel={(event) => {
        event.preventDefault()
        props.onClose()
      }}
    >
      <div className="adm-dialog-head">
        <h2>{props.title}</h2>
        <button type="button" className="adm-dialog-close" aria-label="닫기" onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </div>
      <div className="adm-dialog-body">{props.children}</div>
    </dialog>
  )
}

// ---------------------------------------------------------------- 진단 글 복사(지금 diagnostic_copy — UI-NTF-10)
// 클립보드에 넣으면 「복사했습니다」 를 잠깐 보이고, 막히면(보안 연결 아님) 글을 고른 채 읽기 전용 칸으로 펴고 Ctrl+C 를
// 청한다. execCommand('copy') 는 쓰지 않는다(막힌 클립보드에서도 참을 돌려 「복사했습니다」 가 거짓이 된다). 서버로 보내지 않는다.
const COPY_LABEL = '복사'
const COPY_TITLE = '이 펼침의 글을 통째로 복사'
const COPIED_MESSAGE = '복사했습니다'
const MANUAL_MESSAGE = 'Ctrl+C 로 복사하세요'
const COPIED_MS = 1800

export function DiagnosticCopy(props: { text: string; name: string }) {
  const [state, setState] = useState('')
  const [manual, setManual] = useState(false)
  const area = useRef<HTMLTextAreaElement>(null)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  useEffect(() => {
    if (!manual) return
    area.current?.focus({ preventScroll: true })
    area.current?.select()
  }, [manual])
  const done = () => {
    setManual(false)
    setState(COPIED_MESSAGE)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setState((now) => (now === COPIED_MESSAGE ? '' : now)), COPIED_MS)
  }
  const fallback = () => {
    setManual(true)
    setState(MANUAL_MESSAGE)
  }
  const copy = () => {
    let clip: Clipboard | null = null
    try {
      clip = window.isSecureContext && typeof navigator.clipboard?.writeText === 'function' ? navigator.clipboard : null
    } catch {
      clip = null
    }
    if (!clip) {
      fallback()
      return
    }
    try {
      clip.writeText(props.text).then(done, fallback)
    } catch {
      fallback()
    }
  }
  return (
    <div className="adm-diag-copy" data-key={`capa_diagnostic_copy_${props.name}`}>
      <button type="button" className="adm-button" data-kind="secondary" title={COPY_TITLE} onClick={copy}>
        <span>{COPY_LABEL}</span>
      </button>
      {state ? (
        <output className="adm-diag-copy-state">{state}</output>
      ) : null}
      {manual ? <textarea ref={area} className="adm-diag-copy-area" rows={8} readOnly aria-label="복사할 글" value={props.text} /> : null}
    </div>
  )
}

export function Notice(props: { kind: 'info' | 'warning' | 'error' | 'success'; icon?: string; children: ReactNode }) {
  return (
    <div className="adm-notice" data-kind={props.kind} role={props.kind === 'error' ? 'alert' : 'status'}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <div>{props.children}</div>
    </div>
  )
}

/** 제목 줄 — 제목(h4) · 공용 버전 줄 · 숨은 데이터 표지(풍선) · 오른쪽 끝 단추 칸(지금 render_profile_heading). */
export function HeadingRow(props: {
  title: string
  caption?: string
  help?: string | null
  mark?: { text: string; help: string } | null
  tools?: ReactNode
  name: string
}) {
  return (
    <div className="adm-heading-row" data-key={props.name}>
      <div className="adm-heading-box">
        <h4 className="adm-heading">
          {props.title}
          <Help text={props.help} />
        </h4>
        {props.caption ? <span className="adm-caption adm-version">{props.caption}</span> : null}
        {props.mark ? (
          <span className="adm-caption adm-mark">
            {props.mark.text}
            <Help text={props.mark.help} />
          </span>
        ) : null}
      </div>
      {props.tools ? <div className="adm-heading-tools">{props.tools}</div> : null}
    </div>
  )
}

// ---------------------------------------------------------------- 알림창(flash) — 동작 결과는 알림창 · Alarm 으로(UI-NTF-03)
// 지금 `flash.queue_flash` 처럼 사건 알림 표지(FL-01 ~ FL-04 — 코드 · 단계는 서버 덩이 admin_area/flash)로 껍데기
// 알림 칸에 보낸다. 성공 · 안내는 알림창으로만, 거부 · 실패는 자리에도 그린다(부르는 쪽).
type FlashKind = 'success' | 'info' | 'warning' | 'error'
type FlashCodes = Record<FlashKind, { code: string; level: AlertNote['level'] }>
const FALLBACK: FlashCodes = {
  success: { code: 'FL-01', level: 'info' },
  info: { code: 'FL-02', level: 'info' },
  warning: { code: 'FL-03', level: 'check' },
  error: { code: 'FL-04', level: 'error' },
}
let codes: FlashCodes = FALLBACK

export function useFlashCodes(given: FlashCodes | undefined): void {
  useEffect(() => {
    if (given) codes = given
  }, [given])
}

export function flash(text: string, kind: FlashKind = 'success'): void {
  if (!text) return
  const { code, level } = codes[kind]
  alertsStore
    .getState()
    .ingest([{ code, kind: 'event', level, short: text, full: text }], { title: 'Admin Area', href: 'admin_area' })
}

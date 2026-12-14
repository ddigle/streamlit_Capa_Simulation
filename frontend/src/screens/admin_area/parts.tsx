// Purpose: Admin Area 의 작은 부품 — 지금 Streamlit 단추 · 팝오버 · 팝업 · 알림 상자 · 풍선 · 알림창(flash) 꼴.
// 이 화면 안에만 둔다(공용 부품으로 올리는 일은 통합 단계 몫). 꼴은 admin.css 의 토큰 변수만 쓴다.
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { Dialog as KitDialog } from '../../ui/kit/Dialog.tsx'
import { PasteWindow } from '../../ui/kit/PasteWindow.tsx'
import { Help as TipHelp, TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'

/** 단추 글 — `cut` 은 좁은 작업 면에서 걷는 몫(목업 꼴 「CSV<걷음 다운로드>」 · 「<걷음 Excel >붙여넣기」 — admin.css 좁은 꼴). 글은 늘
 *  이름 전체라 알림 탭 길 · 찾기는 그대로이고, 읽기 이름은 부르는 쪽이 aria-label 로, 원래 이름은 공용 풍선으로 둔다. */
function ButtonLabel(props: { label: string; cut?: string | undefined }) {
  const at = props.cut ? props.label.indexOf(props.cut) : -1
  if (!props.cut || at < 0) return <span>{props.label}</span>
  return (
    <span>
      {props.label.slice(0, at)}
      <span className="adm-cut">{props.cut}</span>
      {props.label.slice(at + props.cut.length)}
    </span>
  )
}

export function Button(props: {
  label: string
  icon?: string
  kind?: 'primary' | 'secondary' | 'tertiary'
  disabled?: boolean
  help?: string | null | undefined
  onClick?: () => void
  name?: string
  type?: 'button' | 'submit'
  /** 좁은 작업 면에서 걷는 글 몫 — 원래 이름은 읽기 이름 · 공용 풍선(help 가 없을 때)에 남는다(UI-LAY-11 줄이는 차례 · UI-TXT-02). */
  cut?: string
}) {
  const button = (
    <button
      type={props.type ?? 'button'}
      className="adm-button"
      data-kind={props.kind ?? 'secondary'}
      data-key={props.name}
      disabled={props.disabled}
      aria-label={props.label}
      onClick={props.onClick}
    >
      {props.icon ? <Icon name={props.icon} /> : null}
      <ButtonLabel label={props.label} cut={props.cut} />
    </button>
  )
  // 단추 풍선(지금 st.button(help=)) — 공용 풍선 부품. 꺼진 단추는 감싼 칸이 마우스 · Tab 을 받아 까닭을 연다(UI-INP-07). 글을 줄인
  // 단추(cut)는 풍선이 원래 이름이다.
  const tip = props.help || (props.cut ? props.label : null)
  if (!tip) return <span className="adm-help-wrap">{button}</span>
  return (
    <Tipped text={tip} className="adm-help-wrap" focusable={props.disabled}>
      {button}
    </Tipped>
  )
}

export function LinkButton(props: { label: string; icon?: string; href: string; help?: string; name?: string; cut?: string }) {
  const link = (
    <a
      className="adm-button"
      data-kind="secondary"
      data-key={props.name}
      href={props.href}
      download
      aria-label={props.cut ? props.label : undefined}
    >
      {props.icon ? <Icon name={props.icon} /> : null}
      <ButtonLabel label={props.label} cut={props.cut} />
    </a>
  )
  // 내려받기 단추 풍선(지금 st.download_button(help=)) — 공용 풍선 부품. 글을 줄인 단추(cut)는 풍선이 원래 이름이다.
  const tip = props.help || (props.cut ? props.label : null)
  return tip ? <Tipped text={tip}>{link}</Tipped> : link
}

/** 물음표 풍선(Streamlit help) — 마우스 1초 · 초점 0.8초에 연다(공용 풍선 부품: Streamlit 풍선 모습 · Esc 닫힘). 표지 꼴은 이 화면 것. */
export function Help(props: { text: string | null | undefined }) {
  return <TipHelp text={props.text} buttonClassName="adm-help" />
}

/** 팝오버 몸이 창 가장자리에서 멈추는 틈(지금 st.popover 잰 값 — 390 창에서 몸 오른쪽 끝 382). */
const POPOVER_EDGE_PX = 8

/** 팝오버 몸 자리 — 지금 st.popover 처럼 단추 왼쪽 끝에 맞추고, 창 오른쪽을 넘으면 넘친 만큼 왼쪽으로 밀되 창 왼쪽 가장자리에서 멈춘다.
 *  창 크기가 바뀌면 다시 잰다. 몸은 단추를 감싼 칸에 붙은 absolute 칸이라 굴림은 따라간다. */
export function placePopoverBody(panel: HTMLElement, viewWidth: number): number {
  panel.style.left = '0px'
  const rect = panel.getBoundingClientRect()
  const room = viewWidth - POPOVER_EDGE_PX
  let shift = rect.right > room ? room - rect.right : 0
  if (rect.left + shift < POPOVER_EDGE_PX) shift = POPOVER_EDGE_PX - rect.left
  panel.style.left = `${shift}px`
  return shift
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
  const toggle = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLElement>(null)
  const id = useId()
  // 단추 풍선(지금 st.popover(help=)) — 공용 풍선 부품(Streamlit 풍선 모습 · 마우스 1초 · Esc 닫힘).
  const tip = useTip('center')
  const close = useCallback(() => setOpen(false), [])
  // 바깥 누름 · Esc 로 닫고, Esc 면 안에 있던 초점을 이 단추로 돌린다(지금 st.popover — 공용 팝오버 거동 ui/modal.ts).
  usePopoverDismiss(open, close, box, toggle)
  // 몸 자리 — 단추 왼쪽 맞춤 · 창 안으로 밀기(좁은 창에서 몸이 창 왼쪽 밖으로 나가지 않게).
  useLayoutEffect(() => {
    if (!open) return
    const place = () => {
      if (panel.current) placePopoverBody(panel.current, document.documentElement.clientWidth || window.innerWidth)
    }
    place()
    window.addEventListener('resize', place)
    return () => window.removeEventListener('resize', place)
  }, [open])
  return (
    <span className="adm-popover" ref={box} data-key={props.name}>
      <button
        ref={toggle}
        type="button"
        className="adm-button capa-popover-toggle"
        data-kind="secondary"
        aria-expanded={open}
        aria-controls={id}
        aria-describedby={props.help ? tip.id : undefined}
        onClick={() => setOpen(!open)}
        {...(props.help ? tip.handlers : {})}
      >
        {props.icon ? <Icon name={props.icon} /> : null}
        <span>{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} />
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} /> : null}
      {open ? (
        <section ref={panel} className="adm-popover-body" id={id} aria-label={props.label} data-wide={props.wide || undefined}>
          {props.children}
        </section>
      ) : null}
    </span>
  )
}

/** 연 동안만 서는 팝업 — 짜임 · 여닫기 · 초점 · 가림막 누름은 공용 팝업 부품(ui/kit/Dialog — 옛 겉 adm, 꼴 바뀜 0). 걷히면 연 자리로 초점.
 *  Esc 는 브라우저 닫기를 막고 onClose(부르는 쪽이 걷음). 'paste' 는 공용 붙여넣기 창(제목 옆 작업 줄 · 창 크기 손잡이 한 꼴 · 크기 기억 —
 *  글 칸 밖 높이는 확인 체크까지). */
export function Dialog(props: {
  title: string
  onClose: () => void
  children: ReactNode
  wide?: boolean
  /** 'paste' — 지금 붙여넣기 창(paste_window 기본 크기 1120px · 제목 줄 작업 단추). */
  size?: 'paste'
  /** 창 제목 옆 작업 줄(지금 paste_form 이 창 제목 줄로 옮기는 「적용」 · 「CSV 양식 다운로드」). */
  actions?: ReactNode
}) {
  if (props.size === 'paste') {
    return (
      <PasteWindow look="adm" title={props.title} onClose={props.onClose} dataSize="paste" actions={props.actions} last=".adm-paste-confirm">
        {props.children}
      </PasteWindow>
    )
  }
  return (
    <KitDialog look="adm" title={props.title} open onClose={props.onClose} wide={props.wide} actions={props.actions}>
      {props.children}
    </KitDialog>
  )
}

// ---------------------------------------------------------------- 진단 글 복사(지금 diagnostic_copy — UI-NTF-10)
// 클립보드에 넣으면 「복사했습니다」 를 잠깐 보이고, 막히면(보안 연결 아님) 글을 고른 채 읽기 전용 칸으로 펴고 Ctrl+C 를
// 청한다. execCommand('copy') 는 쓰지 않는다(막힌 클립보드에서도 참을 돌려 「복사했습니다」 가 거짓이 된다). 서버로 보내지 않는다.
const COPY_LABEL = '복사'
const COPY_TITLE = '이 펼침의 글을 통째로 복사'
export const COPIED_MESSAGE = '복사했습니다'
export const MANUAL_MESSAGE = 'Ctrl+C 로 복사하세요'
const COPIED_MS = 1800

/** 클립보드에 넣기 — 되면 `done`, 막히면(보안 연결 아님 · 거절) `fallback`(「복사」 · 「한 줄 복사」 가 함께 쓴다). */
export function writeClipboard(text: string, done: () => void, fallback: () => void) {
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
    clip.writeText(text).then(done, fallback)
  } catch {
    fallback()
  }
}

/** 「복사했습니다」 를 잠깐 보이는 상태 칸 — 다른 글이 들어오면 그대로 둔다. */
function useCopyState() {
  const [state, setState] = useState('')
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  const copied = () => {
    setState(COPIED_MESSAGE)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setState((now) => (now === COPIED_MESSAGE ? '' : now)), COPIED_MS)
  }
  return { state, setState, copied }
}

export function DiagnosticCopy(props: { text: string; name: string }) {
  const { state, setState, copied } = useCopyState()
  const [manual, setManual] = useState(false)
  const area = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    if (!manual) return
    area.current?.focus({ preventScroll: true })
    area.current?.select()
  }, [manual])
  const done = () => {
    setManual(false)
    copied()
  }
  const fallback = () => {
    setManual(true)
    setState(MANUAL_MESSAGE)
  }
  const copy = () => writeClipboard(props.text, done, fallback)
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

// ---------------------------------------------------------------- 한 줄 복사(지금 diagnostic_copy.render_line_copy)
// 리뷰 압축본에 그대로 옮길 한 줄(Admin 「배포 확인」)을 읽기 전용 칸에 보이고 옆 단추로 가져간다(운영 탐침 「한 줄 복사」 와 같은
// 꼴). 막히면 칸의 글을 고른 채 Ctrl+C 를 청한다. 서버로 보내지 않는다.
const LINE_COPY_LABEL = '한 줄 복사'
const LINE_COPY_TITLE = '리뷰 압축본에 옮길 한 줄을 복사합니다.'
const LINE_TEXT_LABEL = '알려 줄 한 줄'

export function LineCopy(props: { text: string; name: string }) {
  const { state, setState, copied } = useCopyState()
  const field = useRef<HTMLTextAreaElement>(null)
  const fallback = () => {
    setState(MANUAL_MESSAGE)
    field.current?.focus({ preventScroll: true })
    field.current?.select()
  }
  return (
    <div className="adm-line-copy" data-key={`capa_line_copy_${props.name}`}>
      <textarea ref={field} className="adm-line-copy-text" rows={2} readOnly aria-label={LINE_TEXT_LABEL} value={props.text} />
      <button type="button" className="adm-button" data-kind="secondary" title={LINE_COPY_TITLE} onClick={() => writeClipboard(props.text, copied, fallback)}>
        <span>{LINE_COPY_LABEL}</span>
      </button>
      {state ? <output className="adm-diag-copy-state">{state}</output> : null}
    </div>
  )
}

/** 화면 값 칸에 열림을 기억하는 펼침(지금 remembered_expander — 다녀와도 그대로). 열림 칸은 `expander.<name>` 이라 「그 화면으로」 가
 *  대상(goto_target)을 받으면 그 칸을 켜 연다(index.tsx — UI-NAV-01). */
export const EXPANDER_SCREEN = 'admin_area'

export function Expander(props: { title: string; icon: string; name: string; children: ReactNode; onOpen?: () => void }) {
  const [open, setOpen] = useScreenValue(EXPANDER_SCREEN, `expander.${props.name}`, false)
  // 펼 때 값을 다시 묻는 자리(onOpen) — 지금 펼침은 회차마다 다시 짓는다(「통합인증 점검」 의 사건 고리 · 누계).
  const toggle = () => {
    if (!open) props.onOpen?.()
    setOpen(!open)
  }
  return (
    <section className="adm-expander" data-key={props.name} data-open={open || undefined}>
      <button type="button" className="adm-expander-head" aria-expanded={open} onClick={toggle}>
        <Icon name={props.icon} />
        <span>{props.title}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="adm-expander-chevron" />
      </button>
      {open ? <div className="adm-expander-body">{props.children}</div> : null}
    </section>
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

/** 서버가 지금 st.error 마크다운 글 그대로 보낸 저장 거부 한 줄 — 「`값`」 은 줄 안 코드로, 막은 구두점(`\(` 등)은 글자로 그린다
 *  (지금 Proc Rename · 표시순서 관리 · 라인 그룹 저장 거부 `save_status.error(refused)` 의 겹친 값 「`Top` · `TOP`」). */
export function InlineMarkdown(props: { text: string }) {
  const parts = props.text.split(/(`[^`]+`)/)
  return (
    <>
      {parts.map((part, index) =>
        part.length > 1 && part.startsWith('`') && part.endsWith('`') ? (
          <code key={index} className="adm-inline-code">
            {part.slice(1, -1)}
          </code>
        ) : (
          <span key={index}>{part.replace(/\\([!-/:-@[-`{-~])/g, '$1')}</span>
        ),
      )}
    </>
  )
}

/** 제목 줄 — 제목(h4) · 공용 버전 줄 · 숨은 데이터 표지(풍선) · 오른쪽 끝 단추 칸(지금 render_profile_heading). */
export function HeadingRow(props: {
  title: string
  caption?: string
  /** 좁은 작업 면의 짧은 판 글(서버가 출처를 뺀 글 — 보드 답 MB-ADMIN ③). 없으면 좁은 면에서도 caption 을 말줄임한다. */
  short?: string | null | undefined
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
        {props.caption ? (
          // 좁은 작업 면에서는 한 줄 말줄임 — 전체 글은 브라우저 풍선(admin.css 좁은 꼴). 짧은 글이 있으면 좁은 면은 그 글로 바꿔 선다.
          <span className="adm-caption adm-version" title={props.caption}>
            {props.short ? (
              <>
                <span className="adm-version-wide">{props.caption}</span>
                <span className="adm-version-narrow">{props.short}</span>
              </>
            ) : (
              props.caption
            )}
          </span>
        ) : null}
        {props.mark ? (
          <span className="adm-caption adm-mark">
            {props.mark.text}
            <Help text={props.mark.help} />
          </span>
        ) : null}
      </div>
      {props.tools ? <div className="adm-heading-tools adm-heading-tools-end">{props.tools}</div> : null}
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

/** 코드 · 등급을 정해 낸 알림창 · Alarm 한 줄(붙여넣기 창을 연 회차 PA-01 등 — 지금 queue_flash(alert=…)). */
export function flashNote(code: string, level: AlertNote['level'], text: string): void {
  if (!text) return
  alertsStore.getState().ingest([{ code, kind: 'event', level, short: text, full: text }], { title: 'Admin Area', href: 'admin_area' })
}

export function flash(text: string, kind: FlashKind = 'success'): void {
  if (!text) return
  const { code, level } = codes[kind]
  alertsStore
    .getState()
    .ingest([{ code, kind: 'event', level, short: text, full: text }], { title: 'Admin Area', href: 'admin_area' })
}

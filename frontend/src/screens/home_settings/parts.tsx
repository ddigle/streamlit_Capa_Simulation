// Purpose: 「HOME 설정」 편집기들이 함께 쓰는 작은 부품 — 테 두른 상자 · 제목 줄(제목 + 공용 버전 줄) · 저장 줄(저장 단추 + 변경 메모) · 저장 결과 알림 칸(누른 단추 바로 아래 한 자리) · 칸(수 · 글 · 고르기 · 체크) · 풍선.
// 꼴은 지금 앱 Streamlit 부품을 눈으로 맞춘
// 값이고(결정 9) 글은 모두 서버가 준다(결정 4).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useId, useState, type ReactNode } from 'react'
import { createStore, useStore } from 'zustand'
import { Icon } from '../../ui/Icon.tsx'
import { Tipped as SharedTipped, Help as TipHelp } from '../../ui/Tip.tsx'
import { afterSave, refusalText, send, type SaveAnswer } from './api.ts'

export type Notice = { kind: 'success' | 'info' | 'error' | 'warning'; text: string } | null

const NOTICE_ICON: Record<NonNullable<Notice>['kind'], string> = {
  success: 'check_circle',
  info: 'info',
  error: 'error',
  warning: 'warning',
}

export function Box(props: { name: string; children: ReactNode; plain?: boolean | undefined }) {
  return (
    <section className={props.plain ? 'hs-box hs-box-plain' : 'hs-box'} data-key={props.name}>
      {props.children}
    </section>
  )
}

/** 폼 상자 — 지금 st.form(border=True): 저장 줄 · 결과 칸 · 입력 칸 · 표를 한 테두리 안에(테 1px · 안 여백 13px · 칸 사이 1rem).
 *  읽기 전용(저장 줄 없음 — 지금 st.container())이면 테 없이 칸만 잇는다. */
export function Form(props: { name: string; children: ReactNode; plain?: boolean | undefined }) {
  return (
    <div className={props.plain ? 'hs-form hs-form-plain' : 'hs-form'} data-key={`${props.name}_form`}>
      {props.children}
    </div>
  )
}

export function Heading(props: { icon: string; title: string; caption?: string | null | undefined; help?: string | null | undefined; mark?: ReactNode }) {
  return (
    <div className="hs-heading">
      <h4 className="hs-heading-title">
        <Icon name={props.icon} />
        <span>{props.title}</span>
        {props.help ? <HelpTip text={props.help} /> : null}
      </h4>
      {props.caption ? <span className="hs-caption hs-heading-caption">{props.caption}</span> : null}
      {props.mark}
    </div>
  )
}

/** 풍선 — 「?」 에 마우스 1초 · 초점 0.8초에 글이 선다(지금 Streamlit help — 공용 풍선 부품: Streamlit 풍선 모습 · Esc 닫힘). 표지 꼴은 이 화면 것. */
export function HelpTip(props: { text: string; label?: string | undefined }) {
  return <TipHelp text={props.text} label={props.label} buttonClassName="hs-help" />
}

/** 풍선을 단 단추 감싸개 — 꺼진 단추는 마우스 사건도 키보드 초점도 받지 않으므로 바깥 칸이 풍선을 든다. 꺼진 단추면 감싸개가
 *  Tab 차례에 들어 키보드로도 까닭 풍선이 선다(설계 규칙 UI-INP-07 — 지금 Streamlit 꺼진 단추 help 풍선의 키보드 몫 · 공용 풍선 부품). */
export function Tipped(props: { tip: string | null | undefined; disabled?: boolean | undefined; children: ReactNode }) {
  if (!props.tip) return <>{props.children}</>
  return (
    <SharedTipped text={props.tip} className="hs-tipped" focusable={props.disabled}>
      {props.children}
    </SharedTipped>
  )
}

export function Button(props: {
  label: string
  icon?: string | undefined
  primary?: boolean | undefined
  disabled?: boolean | undefined
  busy?: boolean | undefined
  tip?: string | null | undefined
  onClick: () => void
  name?: string | undefined
}) {
  const button = (
    <button
      type="button"
      className={props.primary ? 'hs-button hs-button-primary' : 'hs-button'}
      disabled={props.disabled || props.busy}
      aria-busy={props.busy || undefined}
      data-key={props.name}
      onClick={props.onClick}
    >
      {props.icon ? (props.busy ? <Icon name="progress_activity" className="hs-spin" /> : <Icon name={props.icon} />) : null}
      <span>{props.label}</span>
    </button>
  )
  return (
    <Tipped tip={props.tip} disabled={props.disabled || props.busy}>
      {button}
    </Tipped>
  )
}

export function NoticeLine(props: { notice: Notice; icon?: string | undefined }) {
  if (!props.notice) return null
  const icon = props.icon ?? NOTICE_ICON[props.notice.kind]
  if (props.notice.kind === 'error') {
    return (
      <div className="hs-notice hs-notice-error" role="alert">
        <Icon name={icon} />
        <span>{props.notice.text}</span>
      </div>
    )
  }
  return (
    <output className={`hs-notice hs-notice-${props.notice.kind}`}>
      <Icon name={icon} />
      <span>{props.notice.text}</span>
    </output>
  )
}

export function Caption(props: { children: ReactNode; help?: string | null | undefined }) {
  return (
    <p className="hs-caption">
      {props.children}
      {props.help ? <HelpTip text={props.help} /> : null}
    </p>
  )
}

/** 저장 줄 — 저장 단추(앞) + 변경 메모 칸(뒤, 이름표 숨김). 읽기 전용이면 줄이 없다(UI-INP-07 예외 — 등급 밖은 숨김). */
export function SaveRow(props: {
  label: string
  help: string
  busy: boolean
  disabled?: boolean | undefined
  tip?: string | null | undefined
  onSave: () => void
  note?: string | undefined
  setNote?: (value: string) => void
  noteLabel?: string | undefined
  placeholder?: string | undefined
  name: string
  children?: ReactNode
  /** 오른쪽 끝을 표 도구 막대 자리로 비운다(지금 toolbar_room_css — 120px, 표 앞 띄움 대신 막대가 이 빈 자리 위에 선다). */
  room?: boolean | undefined
}) {
  return (
    <div className="hs-save-row" data-room={props.room || undefined} data-key={`${props.name}_save_row`}>
      <Button
        label={props.label}
        icon="save"
        primary
        busy={props.busy}
        disabled={props.disabled}
        tip={props.disabled ? props.tip : props.help}
        onClick={props.onSave}
        name={`${props.name}_save`}
      />
      {props.setNote ? (
        <input
          className="hs-input hs-note"
          aria-label={props.noteLabel ?? '변경 메모'}
          placeholder={props.placeholder}
          value={props.note ?? ''}
          onChange={(event) => props.setNote?.(event.target.value)}
        />
      ) : null}
      {props.children}
    </div>
  )
}

export function NumberField(props: {
  label: string
  value: string
  onChange: (value: string) => void
  step?: number | undefined
  help?: string | null | undefined
  disabled?: boolean | undefined
  name: string
}) {
  const id = useId()
  return (
    <div className="hs-field" data-key={props.name}>
      <label className="hs-label" htmlFor={id}>
        <span>{props.label}</span>
        {props.help ? <HelpTip text={props.help} /> : null}
      </label>
      <input
        id={id}
        className="hs-input"
        type="number"
        inputMode="decimal"
        step={props.step ?? 1}
        value={props.value}
        disabled={props.disabled}
        onChange={(event) => props.onChange(event.target.value)}
      />
    </div>
  )
}

export function SelectField(props: {
  label: string
  value: string
  options: { value: string; label: string }[]
  onChange: (value: string) => void
  disabled?: boolean | undefined
  name: string
  hideLabel?: boolean | undefined
}) {
  const id = useId()
  return (
    <div className="hs-field" data-key={props.name}>
      <label className={props.hideLabel ? 'hs-label capa-sr-only' : 'hs-label'} htmlFor={id}>
        {props.label}
      </label>
      <div className="hs-select-wrap">
        <select id={id} className="hs-select" value={props.value} disabled={props.disabled} onChange={(event) => props.onChange(event.target.value)}>
          {props.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon name="expand_more" className="hs-select-chevron" />
      </div>
    </div>
  )
}

export function Checkbox(props: { label: string; checked: boolean; onChange: (value: boolean) => void; help?: string | null | undefined; name: string }) {
  return (
    <label className="hs-check" data-key={props.name}>
      <input type="checkbox" checked={props.checked} onChange={(event) => props.onChange(event.target.checked)} />
      <span>{props.label}</span>
      {props.help ? <HelpTip text={props.help} /> : null}
    </label>
  )
}

// 저장 결과 알림 칸(편집기 이름 → 글) — 저장 뒤 새 저장본으로 편집기가 다시 서도(열쇠 = version) 알림이 남게 화면 밖에 둔다. 팝업을
// 닫으면 걷는다(지금 flash 는 다음 회차 한 번 — 닫는 회차에 사라진다).
const notices = createStore<Readonly<Record<string, Notice>>>()(() => ({}))

// 변경 메모 칸(편집기 이름 → 글) — 겹침 거절 뒤 새 저장본으로 편집기가 다시 서도 적은 메모는 남는다(지금 「거절된 저장은 적은
// 메모를 지우지 않는다」). 저장이 되면 비우고, 팝업을 닫으면 걷는다(지금 폼 칸과 같다).
const notes = createStore<Readonly<Record<string, string>>>()(() => ({}))

export function useNote(name: string): [string, (value: string) => void] {
  const value = useStore(notes, (state) => state[name] ?? '')
  const set = useCallback((next: string) => notes.setState({ [name]: next }), [name])
  return [value, set]
}

export function clearNotices(): void {
  notices.setState({}, true)
  notes.setState({}, true)
}

/** 저장 한 번 — 보내고, 답 글을 알림 칸에 두고, 성공이면 팝업 재료와 공용 프로필을 읽는 화면 값을 다시 받게 한다. */
export function useSaver(name: string, fallback = '저장하지 못했습니다') {
  const client = useQueryClient()
  const [busy, setBusy] = useState(false)
  const notice = useStore(notices, (state) => state[name] ?? null)
  const setNotice = useCallback((next: Notice) => notices.setState({ [name]: next }), [name])
  const run = useCallback(
    async (method: 'PUT' | 'POST', path: string, payload: unknown, onDone?: (answer: SaveAnswer) => void): Promise<SaveAnswer | null> => {
      setBusy(true)
      try {
        const answer = await send(method, path, payload)
        // 새 저장본(version)을 받을 때까지 단추를 쥔다 — 받기 전에 다시 누르면 옛 version 으로 대조해 겹침이 된다(지금 앱은 저장 뒤
        // 앱 전체 회차가 새 저장본으로 다시 선다). 결과 글 · 뒤처리(`onDone` — 고칠 프리셋 옮기기 · 대기 비우기)는 새 저장본과 함께
        // 선다(지금 flash 가 다시 선 회차에 함께 그려지는 것과 같다).
        if (answer.status === 'saved') {
          await afterSave(client)
          notes.setState({ [name]: '' })
        }
        if (answer.message) setNotice({ kind: answer.status === 'saved' ? 'success' : 'info', text: answer.message })
        else setNotice(null)
        onDone?.(answer)
        return answer
      } catch (error) {
        setNotice({ kind: 'error', text: refusalText(error, fallback) })
        // 겹침이면 남의 새 저장본을 받는다(지금 화면 — 거절 뒤 캐시를 비워 다음 회차가 최신을 그림).
        void client.invalidateQueries({ queryKey: ['home', 'settings'] })
        return null
      } finally {
        setBusy(false)
      }
    },
    [client, fallback, setNotice, name],
  )
  return { busy, notice, setNotice, run }
}

/** 수 칸 글 → 수(빈칸 · 못 읽음은 null). */
export function toNumber(text: string): number | null {
  const trimmed = text.trim()
  if (!trimmed) return null
  const value = Number(trimmed)
  return Number.isFinite(value) ? value : null
}

export function numberText(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return ''
  return digits ? value.toFixed(digits) : String(Math.round(value))
}

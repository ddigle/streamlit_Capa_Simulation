// Purpose: 기준 정보 고르기 부품 — 「표 조건」 카드의 여러 개 고르기(지금 st.multiselect · placeholder 「전체」 · select_all — 펼친 목록 맨 위 「Select all」, 찾기 글이 있으면 「Select n matches」 로 맞는 것만 담기 · 고른 것이 있으면 칸 끝 지우기)와 조회 조건 「공정」 칸의 고르는 판(지금 공용 공정 팝업 — 여럿 고른 뒤 「적용」 한 번).
// 값은 원본, 글은 서버가 준 표시명이다.
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import type { Option } from './api.ts'

const SEARCH = '찾기'
const APPLY = '적용'
const ALL = '전체'
const CLOSE = '닫기'

export function MultiPick(props: {
  label: string
  options: Option[]
  selected: readonly string[]
  placeholder: string
  onChange: (values: string[]) => void
  dataKey: string
  /** 모두 담기 글(지금 Streamlit 1.63 「Select all」) · 찾기 글에 맞는 것만 담기 글(「Select {n} matches」) — 없으면 줄을 세우지 않는다. */
  selectAll?: string | undefined
  selectMatches?: string | undefined
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const listId = useId()
  const box = useRef<HTMLDivElement>(null)
  const chosen = useMemo(() => new Set(props.selected), [props.selected])
  const textOf = useMemo(() => new Map(props.options.map((option) => [String(option.value), option.text])), [props.options])
  const shown = props.options.filter((option) => !query || option.text.toLowerCase().includes(query.toLowerCase()))

  useEffect(() => {
    if (!open) return
    const onDown = (event: MouseEvent) => {
      if (box.current && event.target instanceof Node && !box.current.contains(event.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])

  const toggle = (value: string) => {
    const next = props.options.map((option) => String(option.value)).filter((item) => (item === value ? !chosen.has(item) : chosen.has(item)))
    props.onChange(next)
  }
  // 보이는 것 가운데 아직 고르지 않은 것이 있을 때만 담기 줄 — 찾기 글이 있으면 맞는 것만(차례는 선택지 차례).
  const left = shown.filter((option) => !chosen.has(String(option.value)))
  const bulk = query ? props.selectMatches?.replace('{n}', String(shown.length)) : props.selectAll
  const addShown = () => {
    const adding = new Set(shown.map((option) => String(option.value)))
    props.onChange(props.options.map((option) => String(option.value)).filter((item) => chosen.has(item) || adding.has(item)))
  }

  return (
    <div className="capa-multipick" ref={box} data-key={props.dataKey}>
      <span className="capa-field-label">{props.label}</span>
      <button
        type="button"
        className="capa-multipick-field"
        aria-expanded={open}
        aria-controls={listId}
        aria-label={props.label}
        onClick={() => setOpen(!open)}
      >
        {props.selected.length ? (
          <span className="capa-multipick-chips">
            {props.selected.map((value) => (
              <span key={value} className="capa-multipick-chip">
                {textOf.get(value) ?? value}
              </span>
            ))}
          </span>
        ) : (
          <span className="capa-multipick-placeholder">{props.placeholder}</span>
        )}
        <Icon name="expand_more" />
      </button>
      {props.selected.length ? (
        <button type="button" className="capa-multipick-clear" aria-label={props.placeholder} data-key={`${props.dataKey}_clear`} onClick={() => props.onChange([])}>
          <Icon name="close" />
        </button>
      ) : null}
      {open ? (
        <div className="capa-multipick-menu">
          <input className="capa-input" aria-label={SEARCH} placeholder={SEARCH} value={query} onChange={(event) => setQuery(event.target.value)} />
          {bulk && left.length ? (
            <button type="button" className="capa-multipick-all" data-key={`${props.dataKey}_all`} onClick={addShown}>
              {bulk}
            </button>
          ) : null}
          <ul id={listId} aria-label={props.label}>
            {shown.map((option) => {
              const value = String(option.value)
              return (
                <li key={value}>
                  <label>
                    <input type="checkbox" checked={chosen.has(value)} onChange={() => toggle(value)} />
                    {option.text}
                  </label>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

/** 조회 조건 「공정」 판 — 고른 뒤 「적용」 한 번(빈 선택 = 전체). */
export function ProcessDialog(props: { options: Option[]; selected: readonly string[]; onClose: () => void; onApply: (values: string[]) => void }) {
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const [draft, setDraft] = useState<string[]>([...props.selected])
  const [query, setQuery] = useState('')
  // 연 첫 그림에서 찾기 칸에 초점(지금 공용 공정 판 process_field.js) — 공용 팝업 거동이 팝업 칸에 둔 초점 뒤에 선다(효과 차례).
  const search = useRef<HTMLInputElement>(null)
  useEffect(() => {
    search.current?.focus({ preventScroll: true })
  }, [])
  const chosen = new Set(draft)
  const order = props.options.map((option) => String(option.value))
  const shown = props.options.filter((option) => !query || option.text.toLowerCase().includes(query.toLowerCase()))
  const toggle = (value: string) => setDraft(order.filter((item) => (item === value ? !chosen.has(item) : chosen.has(item))))
  return (
    <dialog
      ref={dialog}
      className="capa-dialog capa-dialog-small"
      data-key="sidebar_process_dialog"
      aria-labelledby={titleId}
      onClose={props.onClose}
      {...MODAL_PROPS}
      onKeyDown={(event) => {
        // 찾기 칸이 받은 Esc 는 찾기 글이 있으면 글만 지우고 판은 둔다. 찾기 칸 밖(팝업 제목 · 공정 단추 등)에서 누른 Esc 는 글을 두고
        // 팝업을 닫는다(지금 process_field clearSearchOnEscape — event.target 이 찾기 칸일 때만. 두 앱 장면 esc-review F3).
        // 글을 지운 Esc 는 키를 막아 팝업 닫기 요청(cancel)을 세우지 않는다 — cancel 을 onCancel 로 막으면 Chrome 이 막은 cancel 을
        // 거듭 받지 않아 둘째나 셋째 Esc 에 팝업이 닫혔다(esc-build · esc-review).
        if (event.key === 'Escape' && query && event.target === search.current) {
          event.preventDefault()
          setQuery('')
          return
        }
        MODAL_PROPS.onKeyDown(event)
      }}
    >
      <header className="capa-dialog-head">
        <h2 id={titleId}>공정</h2>
        <button type="button" className="capa-button" aria-label={CLOSE} onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body">
        <div className="capa-action-row">
          <button type="button" className="capa-button capa-button-primary" data-key="sidebar_process_apply" onClick={() => props.onApply(draft)}>
            <Icon name="check" />
            {APPLY}
          </button>
          <button type="button" className="capa-button" onClick={() => setDraft([])}>
            {ALL}
          </button>
        </div>
        <input ref={search} className="capa-input" aria-label={SEARCH} placeholder={SEARCH} value={query} onChange={(event) => setQuery(event.target.value)} />
        <div className="capa-process-tiles">
          {shown.map((option) => {
            const value = String(option.value)
            return (
              <button
                key={value}
                type="button"
                className="capa-process-tile"
                aria-pressed={chosen.has(value)}
                data-value={value}
                onClick={() => toggle(value)}
              >
                {option.text}
              </button>
            )
          })}
        </div>
      </div>
    </dialog>
  )
}

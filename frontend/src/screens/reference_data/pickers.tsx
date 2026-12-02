// 기준 정보 고르기 부품 — 「표 조건」 카드의 여러 개 고르기(지금 st.multiselect · placeholder 「전체」)와 조회 조건 「공정」 칸의
// 고르는 판(지금 공용 공정 팝업 — 여럿 고른 뒤 「적용」 한 번). 값은 원본, 글은 서버가 준 표시명이다.
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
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
      {open ? (
        <div className="capa-multipick-menu">
          <input className="capa-input" aria-label={SEARCH} placeholder={SEARCH} value={query} onChange={(event) => setQuery(event.target.value)} />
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
  const dialog = useRef<HTMLDialogElement>(null)
  const [draft, setDraft] = useState<string[]>([...props.selected])
  const [query, setQuery] = useState('')
  useEffect(() => {
    const element = dialog.current
    if (element && !element.open) element.showModal()
  }, [])
  const chosen = new Set(draft)
  const order = props.options.map((option) => String(option.value))
  const shown = props.options.filter((option) => !query || option.text.toLowerCase().includes(query.toLowerCase()))
  const toggle = (value: string) => setDraft(order.filter((item) => (item === value ? !chosen.has(item) : chosen.has(item))))
  return (
    <dialog ref={dialog} className="capa-dialog capa-dialog-small" data-key="sidebar_process_dialog" onClose={props.onClose}>
      <header className="capa-dialog-head">
        <h2>공정</h2>
        <button type="button" className="capa-button" aria-label={CLOSE} onClick={props.onClose}>
          ×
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
        <input className="capa-input" aria-label={SEARCH} placeholder={SEARCH} value={query} onChange={(event) => setQuery(event.target.value)} />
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

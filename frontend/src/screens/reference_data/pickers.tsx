// Purpose: 기준 정보 고르기 부품 — 「표 조건」 카드의 여러 개 고르기(지금 st.multiselect · placeholder 「전체」 · select_all — 펼친 목록 맨 위 「Select all」, 찾기 글이 있으면 「Select n matches」 로 맞는 것만 담기 · 고른 것이 있으면 칸 끝 지우기).
// 값은 원본, 글은 서버가 준 표시명이다.
import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import type { Option } from './api.ts'

const SEARCH = '찾기'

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

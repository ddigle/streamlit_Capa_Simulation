// Purpose: 공용 공정 팝업 — 사이드바 조회 조건 「공정」 칸을 누르면 뜨는 판(지금 process_field 의 팝업 · 판과 같은 꼴.
// 머리 「선택 n / N」 +
// 찾기, 「전체」 · 「적용」, 공정 타일). 판은 초안만 바꾸고 「적용」 이 공용 값으로 보낸다(여러 개 따라감 — apply_from_screen).
// 글은 서버 덩이(texts.picker)에서 받는다.
import { useEffect, useMemo, useRef, useState } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'

export type PickerTexts = {
  title: string
  icon: string
  search: string
  search_label: string
  all: string
  apply: string
  none: string
  count: string
}

export function countText(template: string, n: number, total: number): string {
  return template.replace('{n}', String(n)).replace('{total}', String(total))
}

export function ProcessPicker(props: {
  texts: PickerTexts
  options: string[]
  labels: string[]
  selected: readonly string[]
  onApply: (chosen: string[]) => void
  onClose: () => void
}) {
  const { texts, options, labels } = props
  const [draft, setDraft] = useState<string[]>(() => options.filter((option) => props.selected.includes(option)))
  const [query, setQuery] = useState('')
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 연 첫 그림에서 찾기 칸에 초점(지금 process_field.js — 치면 좁혀지고 Tab 이 「전체」 · 「적용」 · 판으로). 공용 팝업 거동이 팝업 칸에 둔 초점
  // 뒤에 선다(효과 차례).
  const search = useRef<HTMLInputElement>(null)
  useEffect(() => {
    search.current?.focus({ preventScroll: true })
  }, [])
  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return options.map((option, index) => ({
      option,
      label: labels[index] ?? option,
      hidden: needle !== '' && !(labels[index] ?? option).toLowerCase().includes(needle),
    }))
  }, [options, labels, query])
  const toggle = (option: string) =>
    setDraft((before) => {
      const next = before.includes(option) ? before.filter((value) => value !== option) : [...before, option]
      return options.filter((value) => next.includes(value))
    })
  return (
    <dialog
      ref={dialog}
      className="calc-picker"
      data-key="sidebar_process_open_dialog"
      aria-label={texts.title}
      onCancel={(event) => {
        if (query) {
          event.preventDefault()
          setQuery('')
          return
        }
        props.onClose()
      }}
      onClose={props.onClose}
      {...MODAL_PROPS}
    >
      <div className="calc-picker-title">
        <Icon name={texts.icon} />
        <span>{texts.title}</span>
        <button type="button" className="calc-picker-close" aria-label="close" onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </div>
      <div className="calc-picker-head">
        <span className="calc-picker-count" aria-live="polite">
          {countText(texts.count, draft.length, options.length)}
        </span>
        <input
          ref={search}
          className="calc-picker-search"
          type="search"
          placeholder={texts.search}
          aria-label={texts.search_label}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
      </div>
      <div className="calc-picker-actions">
        <button type="button" className="calc-button" onClick={() => setDraft([])}>
          <Icon name="filter_alt_off" />
          <span>{texts.all}</span>
        </button>
        <button
          type="button"
          className="calc-button calc-button-primary"
          onClick={() => {
            props.onApply(draft)
            props.onClose()
          }}
        >
          <Icon name="check" />
          <span>{texts.apply}</span>
        </button>
      </div>
      <fieldset className="calc-picker-grid" aria-label={texts.title}>
        {shown.map((item) => (
          <button
            key={item.option}
            type="button"
            className="calc-picker-tile"
            aria-pressed={draft.includes(item.option)}
            hidden={item.hidden}
            onClick={() => toggle(item.option)}
          >
            <span className="calc-picker-name">{item.label}</span>
            <Icon name={draft.includes(item.option) ? 'check' : 'remove'} className="calc-picker-mark" />
          </button>
        ))}
      </fieldset>
      {shown.every((item) => item.hidden) ? <p className="calc-picker-empty">{texts.none}</p> : null}
    </dialog>
  )
}

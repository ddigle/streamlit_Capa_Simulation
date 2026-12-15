// Purpose: 공용 공정 팝업 — 사이드바 조회 조건 「공정」 칸을 누르면 뜨는 판(지금 process_field 의 st.dialog(width large) · 판(process_field.js)과 같은 꼴 · 동작).
// 머리: 「filter_alt 공정」 큰 제목 + 테두리 없는 ×. 판: 머리 줄(굵은 수 「선택 n / N」 · 하나 고름은 「N개 공정」 + 찾기 칸 240px), 여러 개
// 고름만 「전체」 · 「적용」 줄, 공정 타일(168 × 38 · 표식 아이콘이 앞 · 고른 타일은 강조색 면). 여러 개 고름은 타일이 초안만 켜고 끄고
// 「적용」 이 초안을 보낸다(초안이 지금 값 그대로면 잠김 — 모두 켬은 고르지 않음과 같다, 판이 공정 일부만 보이면 다르다), 「전체」 는 공용 값을 지우고 닫는다(지울 값이
// 없으면 잠김 — 지우개를 받지 않은 부름은 초안만 비운다). 하나 고름(공정 Capa 상세 · 제약 시뮬레이션)은 다른 타일을 누르면 곧바로 그
// 공정을 보내고 닫힌다 · 지금 공정을 다시 누르면 보내지 않는다. 키: 찾기 칸 Enter · ↓ 는 보이는 첫 타일, 판 안 ←→↑↓ · Home · End,
// Ctrl(⌘)+Enter 는 「적용」, 찾기 칸에 글이 있을 때 Esc 는 글만 지운다(팝업은 그대로). 판 Tab 자리는 타일 하나(나머지 -1). 열면 찾기 칸에
// 초점. 글은 서버 덩이(texts.picker) 또는 부르는 쪽 글이다.
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import './picker.css'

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

/** 「적용」 상태 — 지금 process_field.js applyState: 하나 고름은 none, 초안이 지금 값 그대로면 same(모두 켬 = 고르지 않음). `total` 0 은
 *  모두 켬을 고르지 않음으로 보지 않는다(지금 판 data `wholeIsAll: false`). */
export function applyState(single: boolean, draft: readonly string[], applied: readonly string[], total: number): 'none' | 'same' | 'ready' {
  if (single) return 'none'
  const whole = (picked: readonly string[]) => (total > 0 && picked.length >= total ? [] : picked)
  const left = whole(draft)
  const right = whole(applied)
  return left.length === right.length && right.every((item) => left.includes(item)) ? 'same' : 'ready'
}

/** 방향키 한 번의 새 자리(보이는 타일 안 순번) — 지금 stepIndex. 다루지 않는 키는 null. */
export function stepIndex(index: number, key: string, count: number, perRow: number): number | null {
  if (count <= 0) return null
  const row = Math.max(1, perRow)
  const moves: Record<string, number> = { ArrowLeft: index - 1, ArrowRight: index + 1, ArrowUp: index - row, ArrowDown: index + row, Home: 0, End: count - 1 }
  const next = moves[key]
  return next === undefined ? null : Math.min(Math.max(next, 0), count - 1)
}

function normal(text: string): string {
  return text.normalize('NFC').trim().toLowerCase()
}

export function ProcessPicker(props: {
  texts: PickerTexts
  options: string[]
  labels: string[]
  selected: readonly string[]
  /** 하나 고름이면 타일 누름이 곧 적용이다(기본 여러 개 고름). */
  mode?: 'multi' | 'single'
  /** 공용 값이 있나 — 「전체」 가 지울 값(없으면 잠김). 지우개(onClear)와 함께 준다. */
  hasShared?: boolean
  /** 판이 그 화면의 전체 공정을 보이나(기본 그렇다) — 일부만 보이면 모두 켬도 고른 것이라 「적용」 이 그대로 보낸다. */
  wholeIsAll?: boolean
  /** 「전체」 — 공용 값을 지운다(지금 shared_process.clear). 주지 않으면 「전체」 는 초안만 비운다. */
  onClear?: () => void
  onApply: (chosen: string[]) => void
  onClose: () => void
}) {
  const { texts, options, labels } = props
  const single = props.mode === 'single'
  const applied = useMemo(() => options.filter((option) => props.selected.includes(option)), [options, props.selected])
  const [draft, setDraft] = useState<string[]>(applied)
  const [query, setQuery] = useState('')
  const [focus, setFocus] = useState(() => Math.max(applied[0] ? options.indexOf(applied[0]) : 0, 0))
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const search = useRef<HTMLInputElement>(null)
  const grid = useRef<HTMLDivElement>(null)
  // 연 첫 그림에서 찾기 칸에 초점(지금 판 — requestAnimationFrame 뒤 search.focus).
  useEffect(() => {
    const frame = requestAnimationFrame(() => search.current?.focus({ preventScroll: true }))
    return () => cancelAnimationFrame(frame)
  }, [])

  const shown = useMemo(() => {
    const needle = normal(query)
    return options.map((option, index) => {
      const label = labels[index] ?? option
      return { option, label, index, hidden: needle !== '' && !normal(label).includes(needle) && !normal(option).includes(needle) }
    })
  }, [options, labels, query])
  const visible = shown.filter((item) => !item.hidden)
  const tabTile = shown[focus] && !shown[focus].hidden ? focus : (visible[0]?.index ?? -1)
  const status = applyState(single, draft, applied, props.wholeIsAll === false ? 0 : options.length)
  // 지우개가 있으면 지울 공용 값이 있을 때만, 없으면(초안만 비움) 늘 누를 수 있다.
  const clearable = props.onClear ? Boolean(props.hasShared) : true

  const tileAt = (index: number) => grid.current?.querySelector<HTMLButtonElement>(`[data-index="${index}"]`) ?? null
  const focusTile = (index: number | undefined) => {
    if (index === undefined) return
    setFocus(index)
    tileAt(index)?.focus()
  }
  const apply = () => {
    if (status !== 'ready') return
    props.onApply(draft)
    props.onClose()
  }
  const press = (option: string) => {
    if (single) {
      // 지금 공정을 다시 누르면 바뀌는 것이 없다 — 보내지 않는다(닫기는 × · Esc).
      if (applied[0] !== option) {
        props.onApply([option])
        props.onClose()
      }
      return
    }
    setDraft((before) => {
      const next = before.includes(option) ? before.filter((value) => value !== option) : [...before, option]
      return options.filter((value) => next.includes(value))
    })
  }
  // 한 줄 타일 수 — 보이는 첫 타일과 윗선이 같은 타일 수.
  const perRow = () => {
    const tiles = visible.map((item) => tileAt(item.index)).filter((tile): tile is HTMLButtonElement => tile !== null)
    const top = tiles[0]?.offsetTop
    return top === undefined ? 1 : Math.max(tiles.filter((tile) => tile.offsetTop === top).length, 1)
  }
  const onKey = (event: KeyboardEvent<HTMLDialogElement>) => {
    if (event.nativeEvent.isComposing) return
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      apply()
      return
    }
    if (event.target === search.current) {
      if (event.key === 'Enter' || event.key === 'ArrowDown') {
        event.preventDefault()
        focusTile(visible[0]?.index)
      }
      return
    }
    const tile = (event.target as Element).closest?.('.calc-picker-tile') as HTMLElement | null
    if (!tile) return
    const at = visible.findIndex((item) => item.index === Number(tile.dataset.index))
    const next = stepIndex(at, event.key, visible.length, perRow())
    if (next === null) return
    event.preventDefault()
    focusTile(visible[next]?.index)
  }

  return (
    <dialog
      ref={dialog}
      className="capa-dialog calc-picker"
      data-key="sidebar_process_open_dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        // 찾기 칸에 글이 있으면 Esc 는 글만 지운다(지금 clearSearchOnEscape).
        if (query && document.activeElement === search.current) {
          event.preventDefault()
          setQuery('')
          return
        }
        props.onClose()
      }}
      onClose={props.onClose}
      {...MODAL_PROPS}
      onKeyDown={(event) => {
        onKey(event)
        MODAL_PROPS.onKeyDown(event)
      }}
    >
      <header className="capa-dialog-head calc-picker-title">
        <h2 id={titleId}>
          <Icon name={texts.icon} />
          <span>{texts.title}</span>
        </h2>
        <button type="button" className="calc-picker-close" aria-label="닫기" onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </header>
      {/* 글자 언어 ko — 지금 공정 판 부품 뿌리(process_field.html <div class="capa-proc-root" lang="ko">)와 같다(머리는 st.dialog — 문서 en). */}
      <div className="calc-picker-body" lang="ko">
        <div className="calc-picker-head">
          <span className="calc-picker-count" aria-live="polite">
            {single ? countText(texts.count, 0, options.length) : countText(texts.count, draft.length, options.length)}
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
        <div className="calc-picker-actions" hidden={single}>
          <button
            type="button"
            className="calc-picker-all"
            disabled={!clearable}
            onClick={() => {
              if (props.onClear) {
                props.onClear()
                props.onClose()
              } else setDraft([])
            }}
          >
            <Icon name="filter_alt_off" />
            {texts.all}
          </button>
          <button type="button" className="calc-picker-apply calc-button-primary" disabled={status !== 'ready'} onClick={apply}>
            <Icon name="check" />
            {texts.apply}
          </button>
        </div>
        {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 지금 판(process_field.js)의 타일 판 listbox — 방향키로 옮기는 단추 타일 */}
        <div ref={grid} className="calc-picker-grid" role="listbox" aria-label={texts.title} aria-multiselectable={!single}>
          {shown.map((item) => {
            const on = draft.includes(item.option)
            return (
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 지금 판 타일(button role=option · aria-selected)
              <button role="option"
                key={item.option}
                type="button"
                className="calc-picker-tile"
                data-index={item.index}
                aria-selected={on}
                tabIndex={item.index === tabTile ? 0 : -1}
                hidden={item.hidden}
                title={item.label === item.option ? item.label : `${item.label}\n원본 공정: ${item.option}`}
                onFocus={() => setFocus(item.index)}
                onClick={() => {
                  setFocus(item.index)
                  press(item.option)
                }}
              >
                <Icon name={on ? 'check' : 'remove'} className="calc-picker-mark" />
                <span className="calc-picker-name">{item.label}</span>
              </button>
            )
          })}
        </div>
        {visible.length === 0 ? <p className="calc-picker-empty">{texts.none}</p> : null}
      </div>
    </dialog>
  )
}

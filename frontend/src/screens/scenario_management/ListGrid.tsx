// Purpose: 목록 관리 표 — 시나리오 표 · 리비전 표 · 점검 칸 리비전 표(지금 list.js 한 등록 · 네 마운트의 React 판).
// 줄을 누르면 연다(고른다) · 연 줄의 이름 칸을 한 번 더 누르면(또는 Enter · F2) 고친다 · Enter 확정 · Esc 취소 ·
// 한글 조합 동안은 바깥 상태로 올리지 않는다(조합 끝 · 확정 때만) · 손잡이를 끌거나 Alt+↑↓ 로 줄을 옮긴다(시나리오 표).
// 시나리오 표는 표 위 작업 줄(↑ 위로 · ↓ 아래로 · ⤒ 맨 위로 — 연 줄을 옮김, 끝에 닿으면 까닭 풍선)과 순서 칸 자리 번호 고치기,
// 표 밑 줄(「⌨ 키보드 조작」 표지와 풍선 · 고친 칸 · 막힘 범례 — 범례는 고치는 등급만)을 단다(지금 list.js 시나리오 마운트).
// 업무 판정(막힘 · 같은 이름)은 서버가 한다 — 표는 고친 것을 초안으로 올리고 서버가 준 막힘 표지를 그린다.
import { useRef, useState, type KeyboardEvent } from 'react'
import type { Cell } from '../../api/types.ts'
import { Icon } from '../../ui/Icon.tsx'

export type GridColumn = { key: string; head: string; width?: string; editable?: boolean; tip?: boolean; align?: 'right' }

// 작업 줄 단추 — 지금 list.js `toolButton` 의 글 · 풍선(누를 수 있을 때) · 끝 까닭(누를 수 없을 때). step null 은 맨 위로.
const TOOLS: readonly { label: string; step: number | null; tip: string; endTip: string }[] = [
  { label: '↑ 위로', step: -1, tip: '연 줄을 한 칸 위로 옮깁니다', endTip: '맨 위 줄입니다' },
  { label: '↓ 아래로', step: 1, tip: '연 줄을 한 칸 아래로 옮깁니다', endTip: '맨 아래 줄입니다' },
  { label: '⤒ 맨 위로', step: null, tip: '연 줄을 맨 위로 옮깁니다', endTip: '맨 위 줄입니다' },
]
const KEYS_MARK = '⌨ 키보드 조작'
const LEGEND: readonly { kind: 'changed' | 'error'; label: string }[] = [
  { kind: 'changed', label: '고친 칸' },
  { kind: 'error', label: '막힘' },
]

export function ListGrid(props: {
  label: string
  columns: readonly GridColumn[]
  rows: readonly Record<string, Cell | undefined>[]
  ids: readonly string[]
  marks?: readonly { saved?: string; place?: number; problem?: string }[]
  selected: string | null
  readonly: boolean
  movable?: boolean
  /** 표 위 작업 줄(시나리오 표) — 값만 보는 등급에도 빈 줄로 선다(오른쪽 칸 머리와 윗선을 맞추는 자리). */
  tools?: boolean
  /** 표 밑 줄의 「⌨ 키보드 조작」 풍선 글(시나리오 표). 고치는 등급이면 「고친 칸 · 막힘」 범례도 선다. */
  keysHelp?: string
  name: string
  onSelect: (id: string) => void
  onRename?: (id: string, text: string, shownBefore: string) => void
  onMove?: (id: string, before: string | null) => void
  tones?: readonly (string | undefined)[]
}) {
  const { columns, rows, ids } = props
  const [editing, setEditing] = useState<string | null>(null)
  const [editingColumn, setEditingColumn] = useState<string>('name')
  const [draftText, setDraftText] = useState('')
  const [dragging, setDragging] = useState<string | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const composing = useRef(false)
  const editable = !props.readonly && Boolean(props.onRename)

  const movable = Boolean(props.movable) && !props.readonly && Boolean(props.onMove)
  const startEdit = (id: string, value: string, column = 'name') => {
    if (column === 'place' ? !movable : !editable) return
    setEditing(id)
    setEditingColumn(column)
    setDraftText(value)
  }
  const commit = (id: string, before: string) => {
    if (composing.current) return
    setEditing(null)
    if (editingColumn === 'place') {
      // 순서 칸 — 자리 번호(1부터)로 끼운다. 숫자가 아니거나 같은 자리면 그대로(지금 list.js `parsePlace`).
      const place = /^\d+$/.test(draftText.trim()) ? Number(draftText.trim()) : null
      if (place !== null && place !== ids.indexOf(id) + 1) props.onMove?.(id, beforeForPlace(ids, id, place))
      return
    }
    if (draftText.trim() !== before.trim()) props.onRename?.(id, draftText, before)
  }
  const step = (id: string, by: number | null) => {
    const before = beforeForStep(ids, id, by)
    if (before !== undefined) props.onMove?.(id, before)
  }

  // 칸 폭 — 손잡이 28px · 지정 폭 · 나머지는 나눠 갖는다(지금 list.css 폭).
  const template = [props.movable ? '28px' : null, ...columns.map((column) => column.width ?? 'minmax(120px, 1fr)')]
    .filter(Boolean)
    .join(' ')
  const onRowKey = (event: KeyboardEvent<HTMLDivElement>, index: number, id: string, name: string) => {
    if (editing) return
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && event.altKey && movable) {
      event.preventDefault()
      // 끝 줄에서는 움직이지 않는다(지금 list.js `beforeForStep` — 맨 위 줄 Alt+↑ 이 맨 아래로 가지 않는다).
      step(id, event.key === 'ArrowDown' ? 1 : -1)
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      // 머리 줄이 첫 자식이라 자료 줄 n 은 n + 1 번째다.
      const next = event.currentTarget.parentElement?.children[index + 1 + (event.key === 'ArrowDown' ? 1 : -1)] as HTMLElement | undefined
      next?.focus()
      return
    }
    if (event.key === ' ') {
      event.preventDefault()
      props.onSelect(id)
      return
    }
    if (event.key === 'Enter' || event.key === 'F2') {
      event.preventDefault()
      if (editable) startEdit(id, name)
      else props.onSelect(id)
    }
  }

  const opened = props.selected !== null && ids.includes(props.selected) ? props.selected : null
  return (
    // 글자 언어 ko — 지금 시나리오 목록 표 부품 뿌리(scenario_list_grid grid.html <div class="emg sgl" lang="ko">)와 같다(문서는 en).
    <div className="smg-grid" lang="ko" data-key={props.name} data-readonly={props.readonly || undefined}>
      {props.tools ? (
        <div className="smg-tools" data-key={`${props.name}_tools`}>
          {movable
            ? TOOLS.map((tool) => {
                const stuck = opened === null || beforeForStep(ids, opened, tool.step) === undefined
                return (
                  // 꺼진 단추는 마우스 · 초점을 받지 않아 감싼 칸이 탭 자리와 까닭 풍선을 맡는다(지금 list.js `paintTools`).
                  <span
                    key={tool.label}
                    className="smg-tool-slot"
                    title={stuck ? tool.endTip : undefined}
                    // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex
                    tabIndex={stuck ? 0 : -1}
                    aria-label={stuck ? `${tool.label} — ${tool.endTip}` : undefined}
                  >
                    <button
                      type="button"
                      className="smg-tool"
                      disabled={stuck}
                      title={stuck ? undefined : tool.tip}
                      onClick={() => {
                        if (opened !== null) step(opened, tool.step)
                      }}
                    >
                      {tool.label}
                    </button>
                  </span>
                )
              })
            : null}
        </div>
      ) : null}
      <div className="smg-grid-scroll">
        <div aria-label={props.label} className="smg-grid-table" role="grid" style={{ gridTemplateColumns: template }}>
          {/* 줄을 끌어 옮기고 칸이 칸막이 폭을 따라야 해 <table> 대신 ARIA grid 꼴(div + role)을 쓴다 — 편집 표(EditGrid)와 같다. */}
          {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role */}
          <div className="smg-grid-head" role="row">
            {props.movable ? (
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
              <div className="smg-grip-head smg-th" role="columnheader" aria-label="옮기기" />
            ) : null}
            {columns.map((column) => (
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
              <div key={column.key} className="smg-th" role="columnheader" data-align={column.align}>
                {column.head}
              </div>
            ))}
          </div>
            {rows.map((row, index) => {
              const id = ids[index] ?? String(index)
              const mark = props.marks?.[index] ?? {}
              const open = id === props.selected
              const nameCell = row.name?.text ?? ''
              return (
                <div
                  key={id}
                  // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                  role="row"
                  tabIndex={0}
                  className="smg-grid-row"
                  data-open={open || undefined}
                  data-over={over === id || undefined}
                  data-dragging={dragging === id || undefined}
                  data-problem={mark.problem ? true : undefined}
                  aria-selected={open}
                  onClick={() => {
                    if (!open) props.onSelect(id)
                  }}
                  onKeyDown={(event) => onRowKey(event, index, id, nameCell)}
                  onDragOver={(event) => {
                    if (!dragging) return
                    event.preventDefault()
                    setOver(id)
                  }}
                  onDrop={(event) => {
                    event.preventDefault()
                    if (dragging && dragging !== id) props.onMove?.(dragging, id)
                    setDragging(null)
                    setOver(null)
                  }}
                >
                  {props.movable ? (
                    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                    <div className="smg-grip smg-td" role="gridcell">
                      {props.readonly ? null : (
                        <span
                          className="smg-grip-handle"
                          draggable
                          aria-label="끌어 옮기기"
                          onDragStart={(event) => {
                            event.dataTransfer.effectAllowed = 'move'
                            event.dataTransfer.setData('text/plain', id)
                            setDragging(id)
                          }}
                          onDragEnd={() => {
                            setDragging(null)
                            setOver(null)
                          }}
                        >
                          <Icon name="drag_indicator" />
                        </span>
                      )}
                    </div>
                  ) : null}
                  {columns.map((column) => {
                    const cell = row[column.key]
                    const text = cell?.text ?? ''
                    if (column.key === 'place' && !(editing === id && editingColumn === 'place')) {
                      const moved = mark.place !== undefined
                      return (
                        // 순서 칸 누름은 자리 번호 고치기를 연다(지금 list.js — 고치는 등급만). 옮긴 줄은 고친 칸 색 · 저장 차례 풍선.
                        // oxlint-disable-next-line jsx-a11y/click-events-have-key-events
                        <div
                          key={column.key}
                          // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                          role="gridcell"
                          tabIndex={-1}
                          data-align="right"
                          className="smg-place smg-td"
                          data-edited={moved || undefined}
                          title={moved ? `저장 차례 ${mark.place ?? '새'}번째` : undefined}
                          onClick={(event) => {
                            if (!movable) return
                            event.stopPropagation()
                            startEdit(id, String(index + 1), 'place')
                          }}
                        >
                          {index + 1}
                        </div>
                      )
                    }
                    if ((column.editable || column.key === 'place') && editing === id && editingColumn === column.key) {
                      return (
                        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                        <div key={column.key} role="gridcell" className="smg-edit-cell smg-td">
                          <input
                            className="smg-edit-input"
                            // 고치기를 연 칸은 곧바로 글을 받는다(지금 표와 같다).
                            // oxlint-disable-next-line jsx-a11y/no-autofocus
                            autoFocus
                            value={draftText}
                            aria-label={`${column.head} 고치기`}
                            onChange={(event) => setDraftText(event.target.value)}
                            onFocus={(event) => event.currentTarget.select()}
                            onCompositionStart={() => {
                              composing.current = true
                            }}
                            onCompositionEnd={(event) => {
                              composing.current = false
                              setDraftText(event.currentTarget.value)
                            }}
                            inputMode={column.key === 'place' ? 'numeric' : undefined}
                            onKeyDown={(event) => {
                              event.stopPropagation()
                              if (event.nativeEvent.isComposing) return
                              if (event.key === 'Enter') commit(id, text)
                              if (event.key === 'Escape') setEditing(null)
                            }}
                            onBlur={() => commit(id, text)}
                          />
                        </div>
                      )
                    }
                    const tone = column.key === 'calc' ? props.tones?.[index] : undefined
                    return (
                      // 이름 칸 누름은 고치기를 연다 — 키보드는 줄의 Enter · F2 가 같은 일을 한다.
                      // oxlint-disable-next-line jsx-a11y/click-events-have-key-events
                      <div
                        key={column.key}
                        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                        role="gridcell"
                        tabIndex={-1}
                        className="smg-td"
                        data-align={column.align}
                        title={column.tip ? (mark.problem ?? text) : (column.editable ? mark.problem : undefined)}
                        data-edited={column.editable && mark.saved !== undefined ? true : undefined}
                        onClick={(event) => {
                          if (column.editable && open && editable) {
                            event.stopPropagation()
                            startEdit(id, text)
                          }
                        }}
                      >
                        {tone ? (
                          <span className="smg-calc-chip" data-tone={tone}>
                            {text}
                          </span>
                        ) : (
                          text
                        )}
                        {column.editable && mark.problem ? <Icon name="error" className="smg-problem-mark" /> : null}
                      </div>
                    )
                  })}
                </div>
              )
            })}
        </div>
      </div>
      {props.keysHelp ? (
        <div className="smg-grid-foot" data-key={`${props.name}_foot`}>
          <span className="smg-keys" title={props.keysHelp} aria-label={`${KEYS_MARK} — ${props.keysHelp}`}>
            {KEYS_MARK}
          </span>
          <output className="smg-grid-note" />
          {editable ? (
            <span className="smg-legend">
              {LEGEND.map((item) => (
                <span key={item.kind}>
                  <span className="smg-swatch" data-kind={item.kind} />
                  <span>{item.label}</span>
                </span>
              ))}
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

/** 자리 번호(1부터)로 끼울 때의 `before` — 끝 밖 번호는 끝에 붙는다(지금 list.js `beforeForPlace`). */
export function beforeForPlace(order: readonly string[], id: string, place: number): string | null {
  const rest = order.filter((item) => item !== id)
  const at = Math.min(Math.max(Math.trunc(place) - 1, 0), rest.length)
  return at < rest.length ? (rest[at] ?? null) : null
}

/** 위로 · 아래로(±1) · 맨 위로(null)의 `before`. 끝에 닿아 움직일 수 없으면 undefined(지금 list.js `beforeForStep`). */
export function beforeForStep(order: readonly string[], id: string, step: number | null): string | null | undefined {
  const index = order.indexOf(id)
  if (index < 0) return undefined
  if (step === null) return index === 0 ? undefined : (order[0] ?? undefined)
  const target = index + step
  if (target < 0 || target >= order.length) return undefined
  return beforeForPlace(order, id, target + 1)
}

/** 줄 옮기기 — 파이썬 `move_before` 와 같은 답(시험이 대 본다). `before` 가 없거나 모르는 줄이면 끝이다. */
export function moveBefore(order: readonly string[], id: string, before: string | null): string[] {
  if (!order.includes(id)) return [...order]
  const rest = order.filter((item) => item !== id)
  if (before === null || !rest.includes(before)) return [...rest, id]
  const at = rest.indexOf(before)
  return [...rest.slice(0, at), id, ...rest.slice(at)]
}

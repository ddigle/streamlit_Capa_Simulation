// 목록 관리 표 — 시나리오 표 · 리비전 표 · 점검 칸 리비전 표(지금 list.js 한 등록 · 네 마운트의 React 판).
// 줄을 누르면 연다(고른다) · 연 줄의 이름 칸을 한 번 더 누르면(또는 Enter · F2) 고친다 · Enter 확정 · Esc 취소 ·
// 한글 조합 동안은 바깥 상태로 올리지 않는다(조합 끝 · 확정 때만) · 손잡이를 끌거나 Alt+↑↓ 로 줄을 옮긴다(시나리오 표).
// 업무 판정(막힘 · 같은 이름)은 서버가 한다 — 표는 고친 것을 초안으로 올리고 서버가 준 막힘 표지를 그린다.
import { useRef, useState, type KeyboardEvent } from 'react'
import type { Cell } from '../../api/types.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Help } from '../../ui/stlike/stlike.tsx'

export type GridColumn = { key: string; head: string; width?: string; editable?: boolean; tip?: boolean; align?: 'right' }

export function ListGrid(props: {
  label: string
  columns: readonly GridColumn[]
  rows: readonly Record<string, Cell | undefined>[]
  ids: readonly string[]
  marks?: readonly { saved?: string; place?: number; problem?: string }[]
  selected: string | null
  readonly: boolean
  movable?: boolean
  keysHelp?: string
  name: string
  onSelect: (id: string) => void
  onRename?: (id: string, text: string, shownBefore: string) => void
  onMove?: (id: string, before: string | null) => void
  tones?: readonly (string | undefined)[]
}) {
  const { columns, rows, ids } = props
  const [editing, setEditing] = useState<string | null>(null)
  const [draftText, setDraftText] = useState('')
  const [dragging, setDragging] = useState<string | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const composing = useRef(false)
  const editable = !props.readonly && Boolean(props.onRename)

  const startEdit = (id: string, value: string) => {
    if (!editable) return
    setEditing(id)
    setDraftText(value)
  }
  const commit = (id: string, before: string) => {
    if (composing.current) return
    setEditing(null)
    if (draftText.trim() !== before.trim()) props.onRename?.(id, draftText, before)
  }

  // 칸 폭 — 손잡이 28px · 지정 폭 · 나머지는 나눠 갖는다(지금 list.css 폭).
  const template = [props.movable ? '28px' : null, ...columns.map((column) => column.width ?? 'minmax(120px, 1fr)')]
    .filter(Boolean)
    .join(' ')
  const onRowKey = (event: KeyboardEvent<HTMLDivElement>, index: number, id: string, name: string) => {
    if (editing) return
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && event.altKey && props.movable && !props.readonly) {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 2 : -1
      const target = index + step
      props.onMove?.(id, target >= ids.length ? null : (ids[Math.max(target, 0)] ?? null))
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

  return (
    <div className="smg-grid" data-key={props.name} data-readonly={props.readonly || undefined}>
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
                    if (column.key === 'place') {
                      return (
                        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
                        <div key={column.key} role="gridcell" data-align="right" className="smg-place smg-td">
                          {index + 1}
                          {mark.place !== undefined ? <span className="smg-place-was">({mark.place ?? '새'})</span> : null}
                        </div>
                      )
                    }
                    if (column.editable && editing === id) {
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
                            onCompositionStart={() => {
                              composing.current = true
                            }}
                            onCompositionEnd={(event) => {
                              composing.current = false
                              setDraftText(event.currentTarget.value)
                            }}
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
        <div className="smg-grid-help">
          <Help text={props.keysHelp} label="키보드" />
        </div>
      ) : null}
    </div>
  )
}

/** 줄 옮기기 — 파이썬 `move_before` 와 같은 답(시험이 대 본다). `before` 가 없거나 모르는 줄이면 끝이다. */
export function moveBefore(order: readonly string[], id: string, before: string | null): string[] {
  if (!order.includes(id)) return [...order]
  const rest = order.filter((item) => item !== id)
  if (before === null || !rest.includes(before)) return [...rest, id]
  const at = rest.indexOf(before)
  return [...rest.slice(0, at), id, ...rest.slice(at)]
}

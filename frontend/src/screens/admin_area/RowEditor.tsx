// Purpose: 줄 편집 표 — 지금 `st.data_editor`(글 · 수 · 고르기 칸, 줄 더하기 · 지우기, 잠긴 칸)의 이 화면 몫 대역.
// 범용 편집 표 바닥(frontend/src/grid — 서버 편집본 · 달 칸 꼴)은 줄이 늘고 주는 두 칸 글 표에 맞지 않아 쓰지
// 않는다(웨이브 C 가 편집 표 바닥을 이 꼴로 넓히면 갈아 끼운다 — open point). 고친 값은 화면 값 칸에 두어
// 탭 · 화면을 다녀와도 남고, 판(version)이 바뀌면 새 저장본으로 다시 선다.
import { useMemo, useRef } from 'react'
import { EditMark } from '../../grid/view/LocalBar.tsx'
import { useGlideWidths, type GlideColumn } from '../../grid/view/glideWidth.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'
import './rowEditor.css'

export type EditColumn = {
  name: string
  label: string
  kind: 'text' | 'number' | 'select'
  options?: readonly string[] | undefined
  readOnly?: boolean
  /** 잠긴 칸의 보일 글(줄마다 — 서버가 지은 표시명 꼴). */
  texts?: readonly string[] | undefined
  required?: boolean
  help?: string | null
}

export type Row = (string | number | null)[]

// 「고르기」 칸 폭(이 화면 몫 — 지금 glide 줄 표지 칸 자리).
const PICK_W = 33

function same(a: readonly Row[], b: readonly Row[]): boolean {
  if (a.length !== b.length) return false
  return a.every((row, index) => row.length === b[index]?.length && row.every((cell, at) => cell === b[index]?.[at]))
}

export function useEditorRows(screen: string, name: string, version: number, initial: readonly Row[]) {
  const key = `${name}.draft`
  const [held, setHeld] = useScreenValue<{ version: number; rows: Row[] } | null>(screen, key, null)
  const rows = held && held.version === version ? held.rows : (initial as Row[])
  const dirty = held !== null && held.version === version && !same(held.rows, initial)
  return {
    rows,
    dirty,
    set: (next: Row[]) => setHeld({ version, rows: next }),
    reset: () => setHeld(null),
  }
}

/** 머리 칸 — 고칠 수 있는 칸은 glide 편집 표지, 칸 help 는 지금 column_config help 의 glide 머리 풍선(공용 풍선 — 머리에 올리면 선다). */
function HeadCell(props: { column: EditColumn; editable: boolean }) {
  const tip = useTip('start')
  const help = props.column.help || null
  return (
    <th scope="col" aria-describedby={help && tip.open ? tip.id : undefined} {...(help ? { onPointerEnter: tip.handlers.onPointerEnter, onPointerLeave: tip.handlers.onPointerLeave } : {})}>
      {props.editable ? <EditMark /> : null}
      {props.column.label}
      {help ? <Icon name="help" className="adm-editor-help" /> : null}
      {help ? <TipBubble tip={tip} text={help} markdown /> : null}
    </th>
  )
}

export function RowEditor(props: {
  label: string
  columns: readonly EditColumn[]
  rows: readonly Row[]
  onChange: (rows: Row[]) => void
  dynamic?: boolean
  readOnly?: boolean
  height?: number
  name: string
}) {
  const { columns, rows, onChange } = props
  const [picked, setPicked] = useScreenValue<number[]>('admin_area', `${props.name}.picked`, [])
  const pickedSet = useMemo(() => new Set(picked), [picked])
  const edit = (r: number, c: number, raw: string) => {
    const column = columns[c]
    if (!column) return
    const value = raw === '' ? null : column.kind === 'number' ? (Number.isFinite(Number(raw)) ? Number(raw) : raw) : raw
    onChange(rows.map((row, at) => (at === r ? row.map((cell, index) => (index === c ? value : cell)) : row)))
  }
  // 칸 폭 — 지금 glide 자동 폭(머리 글 + 편집 표지 · 보이는 줄 글) + 남는 폭 고루(width="stretch"). 「고르기」 칸(이 화면 몫)은 고정 폭.
  const picking = Boolean(props.dynamic && !props.readOnly)
  const scroll = useRef<HTMLDivElement>(null)
  const glideColumns = useMemo((): GlideColumn[] => {
    const out: GlideColumn[] = picking ? [{ label: '', texts: [], icon: false, fixed: PICK_W }] : []
    columns.forEach((column, c) =>
      out.push({
        label: column.label,
        texts: rows.map((row, r) => column.texts?.[r] ?? (row[c] === null || row[c] === undefined ? '' : String(row[c]))),
        icon: !column.readOnly && !props.readOnly,
      }),
    )
    return out
  }, [columns, rows, picking, props.readOnly])
  const widths = useGlideWidths(scroll, glideColumns)
  const add = () => onChange([...rows, columns.map(() => null)])
  const remove = () => {
    onChange(rows.filter((_row, at) => !pickedSet.has(at)))
    setPicked([])
  }
  return (
    <div className="adm-editor adm-glide" data-key={props.name} data-readonly={props.readOnly || undefined}>
      {props.dynamic && !props.readOnly ? (
        <div className="adm-editor-tools">
          {/* 단추 이름은 지금 glide 막대 단추의 Streamlit 풍선 — 공용 풍선(title 아님). */}
          <Tipped text="줄 더하기">
            <button type="button" className="adm-tool" aria-label="줄 더하기" onClick={add}>
              <Icon name="add" />
            </button>
          </Tipped>
          <Tipped text="고른 줄 지우기" focusable={!picked.length}>
            <button type="button" className="adm-tool" aria-label="고른 줄 지우기" disabled={!picked.length} onClick={remove}>
              <Icon name="delete" />
            </button>
          </Tipped>
        </div>
      ) : null}
      <div className="adm-editor-scroll" ref={scroll} style={props.height ? { maxHeight: props.height } : undefined}>
        <table aria-label={props.label} style={{ width: widths.reduce((sum, width) => sum + width, 0) || undefined }}>
          <colgroup>
            {widths.map((width, index) => (
              <col key={index} style={{ width }} />
            ))}
          </colgroup>
          <thead>
            <tr>
              {props.dynamic && !props.readOnly ? <th className="adm-editor-pick">
                  <span className="capa-sr-only">고르기</span>
                </th> : null}
              {columns.map((column) => (
                <HeadCell key={column.name} column={column} editable={!column.readOnly && !props.readOnly} />
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr key={r} data-picked={pickedSet.has(r) || undefined}>
                {props.dynamic && !props.readOnly ? (
                  <td className="adm-editor-pick">
                    <input
                      type="checkbox"
                      aria-label={`${r + 1}번째 줄 고르기`}
                      checked={pickedSet.has(r)}
                      onChange={(event) =>
                        setPicked(event.target.checked ? [...picked, r] : picked.filter((at) => at !== r))
                      }
                    />
                  </td>
                ) : null}
                {columns.map((column, c) => {
                  const value = row[c]
                  const text = value === null || value === undefined ? '' : String(value)
                  if (column.readOnly || props.readOnly) {
                    return (
                      <td key={column.name} data-locked="">
                        {column.texts?.[r] ?? text}
                      </td>
                    )
                  }
                  if (column.kind === 'select') {
                    return (
                      <td key={column.name}>
                        <select
                          aria-label={`${column.label} ${r + 1}`}
                          value={text}
                          onChange={(event) => edit(r, c, event.target.value)}
                        >
                          {/* 빈 값은 빈 칸으로 보인다(지금 고르기 칸 — 「(비움)」 같은 글이 없다). */}
                          {column.required ? null : <option value="" aria-label="(비움)" />}
                          {(column.options ?? []).map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                          {text && !(column.options ?? []).includes(text) ? <option value={text}>{text}</option> : null}
                        </select>
                      </td>
                    )
                  }
                  return (
                    <td key={column.name} data-align={column.kind === 'number' ? 'right' : undefined}>
                      <input
                        aria-label={`${column.label} ${r + 1}`}
                        inputMode={column.kind === 'number' ? 'numeric' : undefined}
                        value={text}
                        onChange={(event) => edit(r, c, event.target.value)}
                      />
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

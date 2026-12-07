// Purpose: 줄 편집 표 — 지금 `st.data_editor`(글 · 수 · 고르기 칸, 줄 더하기 · 지우기, 잠긴 칸)의 이 화면 몫을 편집 표 바닥의 로컬 편집 꾸러미로.
// 지금 st.data_editor 꼴 그대로 — 줄 표지 칸(눌러 줄 고름) · 머리 편집 표지 · 표 안 끝 줄(눌러 줄 더하기) · 고른 줄 지우기(Delete · 막대) ·
// 표에 올리면 막대(줄 더하기 ↔ 고른 줄 지우기 · 칸 보이기 · CSV · 찾기 · 전체 화면) · 높이(준 높이는 못박음 — 지금 height=, 없으면 상한 350), 줄 수
// 고정 표(라인 그룹)는 줄 표지 · 끝 줄 없이. 고친 값은 화면 값 칸에 두어 탭 · 화면을 다녀와도 남고, 판(version)이 바뀌면 새 저장본으로 다시 선다.
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import type { CellValue, Fmt } from '../../grid/core/format.ts'
import { LocalTable, type LocalColumn } from '../../grid/model/local.ts'
import { EditGrid, type LocalBand } from '../../grid/view/EditGrid.tsx'
import { useScreenValue } from '../../state/screenValues.ts'

export type EditColumn = {
  name: string
  label: string
  kind: 'text' | 'number' | 'select'
  options?: readonly string[] | undefined
  readOnly?: boolean
  /** 잠긴 칸의 보일 글(줄마다 — 서버가 지은 표시명 꼴). */
  texts?: readonly string[] | undefined
  required?: boolean
  /** 수 칸의 가장 작은 값(지금 NumberColumn min_value — 그보다 작은 글은 칸에 남지 않는다). */
  min?: number
  help?: string | null
}

export type Row = (string | number | null)[]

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

/** 칸 형식 — 지금 column_config(글 TextColumn · 수 NumberColumn(정수 칸 — step 1) · 고르기 SelectboxColumn). */
function fmtOf(column: EditColumn): Fmt {
  if (column.kind === 'number') return { kind: 'fixed', digits: 0, int: true, ...(column.min !== undefined ? { min: column.min } : {}) }
  if (column.kind === 'select') return { kind: 'pick', options: column.options ?? [] }
  return { kind: 'text' }
}

/** 저장에 보낼 줄 — 필수 칸(required)을 하나라도 비운 줄은 뺀다. 지금 st.data_editor 는 그런 새 줄을 서버에 보내지 않는다(받은 줄의
 *  필수 칸은 비울 수 없어 — 로컬 보내기 자리 blankRequired — 빈 필수 칸이 있는 줄은 더한 줄뿐이다). 표에는 그 줄이 남는다. */
export function sendableRows(columns: readonly EditColumn[], rows: readonly Row[]): Row[] {
  const required = columns.flatMap((column, at) => (column.required ? [at] : []))
  return rows.filter((row) => required.every((at) => row[at] !== null && row[at] !== undefined && row[at] !== ''))
}

/** 표 칸 값(잠긴 칸은 보일 글 — 줄 수가 고정인 표에서만 잠긴 칸 글을 준다). */
function cellsOf(columns: readonly EditColumn[], rows: readonly Row[]): CellValue[][] {
  return rows.map((row, r) => columns.map((column, c) => (column.readOnly && column.texts ? (column.texts[r] ?? row[c] ?? null) : (row[c] ?? null))))
}

/** 표의 지금 값 → 줄(잠긴 칸은 받은 줄 값 그대로 — 보일 글이 아니라 원본). */
function rowsOf(columns: readonly EditColumn[], values: readonly (readonly CellValue[])[], source: readonly Row[]): Row[] {
  return values.map((line, r) => columns.map((column, c) => (column.readOnly ? (source[r]?.[c] ?? null) : (line[c] ?? null))))
}

export function RowEditor(props: {
  label: string
  columns: readonly EditColumn[]
  rows: readonly Row[]
  onChange: (rows: Row[]) => void
  dynamic?: boolean
  readOnly?: boolean
  /** 표 높이(px — 지금 st.data_editor height=: 내용이 적어도 그 높이). 없으면 내용 높이와 지금 기본 상한 350 가운데 작은 쪽. */
  height?: number
  name: string
  /** 고른 줄 띠를 켠다(views-04 — Proc Rename · 표시순서) — 고른 줄이 바뀔 때마다 띠 상태(없으면 null). 막대 「고른 줄 지우기」 는 띠로. */
  onBand?: (state: LocalBand | null) => void
}) {
  const { columns, rows, onChange } = props
  const readOnly = Boolean(props.readOnly)
  const dynamic = Boolean(props.dynamic) && !readOnly
  const localColumns = useMemo(
    (): LocalColumn[] =>
      columns.map((column) => ({
        name: column.label,
        fmt: fmtOf(column),
        locked: Boolean(column.readOnly),
        required: Boolean(column.required),
        help: column.help ?? null,
      })),
    [columns],
  )
  const signature = JSON.stringify(localColumns)
  // 표는 이름(탭 · 범위) · 칸 꼴마다 한 번 세운다 — 그 뒤 받은 줄은 아래 효과가 견주어 굽는다.
  const table = useMemo(() => {
    void signature
    // oxlint-disable-next-line react/memo-dependencies
    return new LocalTable({ table: props.name, title: props.label, columns: localColumns, rows: cellsOf(columns, rows) })
    // 칸 꼴은 글 열쇠(signature)로 본다 — 부르는 쪽이 칸 목록을 그릴 때마다 새로 짓는다. 받은 줄은 아래 효과가 견주어 굽는다.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [props.name, signature])
  // 받은 줄이 표의 지금 값과 다를 때만(저장 뒤 새 저장본 · 판 바뀜) 다시 굽는다 — 표가 고친 값을 화면 값에 적고 그 값이 되돌아온
  // 때는 그대로(고른 칸 · 굴림 · 되돌리기가 남는다).
  const source = useRef(rows)
  // 표가 화면 값에 적은 줄(그 메아리는 굽지 않는다 — 보내는 동안 미리보기 겹이 걷히는 사이의 알림이 앞 값을 적어도 표가 이긴다).
  const echoed = useRef<readonly Row[] | null>(null)
  useLayoutEffect(() => {
    source.current = rows
    if (rows === echoed.current) return
    if (!same(rowsOf(columns, table.values(), rows), rows as Row[])) table.replace(cellsOf(columns, rows))
  }, [rows, table, columns])
  // 칸을 고치거나 줄을 더하고 지우면 화면 값에 적는다.
  const change = useRef(onChange)
  useEffect(() => {
    change.current = onChange
  }, [onChange])
  useEffect(
    () =>
      table.store.subscribe(() => {
        const next = rowsOf(columns, table.values(), source.current)
        if (same(next, source.current as Row[])) return
        echoed.current = next
        source.current = next
        change.current(next)
      }),
    [table, columns],
  )
  return (
    <div className="adm-editor adm-local" data-key={props.name} data-readonly={readOnly || undefined}>
      <EditGrid
        store={table.store}
        sender={readOnly ? null : table.sender}
        readOnly={readOnly}
        label={props.label}
        local={{
          dynamic,
          onAddRow: () => table.addRow(),
          onDeleteRows: (picked) => table.deleteRows(picked),
          csv: (shown) => table.csv(shown),
          ...(props.height ? { fixedHeight: props.height } : {}),
          name: props.name.replace(/[^\w]+/g, '_'),
          fullscreen: true,
          ...(props.onBand ? { band: props.onBand } : {}),
        }}
      />
    </div>
  )
}

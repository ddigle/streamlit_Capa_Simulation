// Purpose: 줄 편집 표 — 지금 `st.data_editor`(글 · 수 · 고르기 칸, 줄 더하기 · 지우기, 잠긴 칸)와 접속 명단 범용 그리드 꼴(분류 칸 · 줄 잠금 · 못 읽은 칸 · 상태 줄)의 이 화면 몫을 편집 표 바닥의 로컬 편집 꾸러미로.
// 지금 st.data_editor 꼴 그대로 — 줄 표지 칸(눌러 줄 고름) · 머리 편집 표지 · 표 안 끝 줄(눌러 줄 더하기) · 고른 줄 지우기(Delete · 막대) ·
// 표에 올리면 막대(줄 더하기 ↔ 고른 줄 지우기 · 칸 보이기 · CSV · 찾기 · 전체 화면) · 높이(준 높이는 못박음 — 지금 height=, 없으면 상한 350 · fit 이면 그 숫자 대신 창 바닥까지), 줄 수
// 고정 표(라인 그룹)는 줄 표지 · 끝 줄 없이. 고친 값은 화면 값 칸에 두어 탭 · 화면을 다녀와도 남고, 판(version)이 바뀌면 새 저장본으로 다시 선다.
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react'
import { parseInput, type CellValue, type Fmt } from '../../grid/core/format.ts'
import { LocalTable, type LocalColumn, type LocalKeyColumn } from '../../grid/model/local.ts'
import type { GridTexts } from '../../grid/model/store.ts'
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
  /** 글 칸의 꼴(지금 범용 그리드 text 형식 pattern — 전체 맞음) · 글자 수 상한(max_length). */
  pattern?: string | null
  maxLength?: number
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

/** 칸 형식 — 지금 column_config(글 TextColumn · 수 NumberColumn(정수 칸 — step 1) · 고르기 SelectboxColumn), 글 칸 꼴 · 글자 수 상한. */
export function fmtOf(column: EditColumn): Fmt {
  if (column.kind === 'number') return { kind: 'fixed', digits: 0, int: true, ...(column.min !== undefined ? { min: column.min } : {}) }
  if (column.kind === 'select') return { kind: 'pick', options: column.options ?? [] }
  return { kind: 'text', ...(column.pattern ? { pattern: column.pattern } : {}), ...(column.maxLength ? { maxLength: column.maxLength } : {}) }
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

/**
 * 읽지 못한 글을 칸에 남기는 표(keepBad)의 굽기 — 잠기지 않은 칸 가운데 칸 형식으로 읽지 못하는 글은 빈칸으로 굽고 [줄, 칸, 글]로
 * 돌려준다. 구운 뒤 쓰기로 다시 넣어야 빨간 칸 · 까닭으로 선다(양식 값은 읽은 값으로만 서고, 굽기 · 다시 세우기가 못 읽은 칸 겹을 걷는다).
 */
function bakeBad(
  columns: readonly EditColumn[],
  rows: readonly Row[],
  locks: readonly (readonly boolean[] | null)[] | undefined,
): { rows: Row[]; bad: [number, number, string][] } {
  const bad: [number, number, string][] = []
  const baked = rows.map((row, r) =>
    row.map((cell, c) => {
      const column = columns[c]
      if (cell === null || cell === undefined || cell === '' || !column || column.readOnly || locks?.[r]?.[c]) return cell
      if (!parseInput(cell, fmtOf(column), null).error) return cell
      bad.push([r, c, String(cell)])
      return null
    }),
  )
  return { rows: baked, bad }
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
  /**
   * 높이 숫자 대신 창 바닥까지(ui/fitHeight — 아래 틈 24 · 최소 360, 보드 답 D3-FIT 줄 3). `height` 를 준 표는 맞춘 높이로 못박고, 주지 않은
   * 표는 맞춘 높이를 상한으로(줄이 적으면 내용 높이).
   */
  fit?: boolean
  name: string
  /** 고른 줄 띠를 켠다(views-04 — Proc Rename · 표시순서) — 고른 줄이 바뀔 때마다 띠 상태(없으면 null). 막대 「고른 줄 지우기」 는 띠로. */
  onBand?: (state: LocalBand | null) => void
  /** 앞 분류 칸(줄 수가 고정인 표 — 지금 범용 그리드 「No.」 칸) · 줄마다 잠긴 칸과 까닭(지금 줄 규칙 LockKind). */
  keyColumn?: LocalKeyColumn
  rowLocks?: readonly (readonly boolean[] | null)[]
  rowWhy?: readonly (string | null)[]
  /** 읽지 못한 글을 칸에 남겨 빨갛게(지금 범용 그리드 「고칠 칸」 — 기본은 glide 꼴 거절) · 그 까닭 글(errors · colErrors · locked). */
  keepBad?: boolean
  texts?: GridTexts
  /** 표 아래 상태 줄(고른 칸 자리 · 잠긴 칸 · 못 읽은 칸 까닭 — 지금 범용 그리드 꼴 표). */
  status?: boolean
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
  const signature = JSON.stringify([localColumns, Boolean(props.keepBad), props.texts ?? null])
  const decor = {
    ...(props.keyColumn ? { keyColumns: [props.keyColumn] } : {}),
    ...(props.rowLocks ? { rowLocks: props.rowLocks } : {}),
    ...(props.rowWhy ? { rowWhy: props.rowWhy } : {}),
  }
  const decorKey = JSON.stringify(decor)
  // 표는 이름(탭 · 범위) · 칸 꼴마다 한 번 세운다 — 그 뒤 받은 줄은 아래 효과가 견주어 굽는다.
  const table = useMemo(() => {
    void signature
    // oxlint-disable-next-line react/memo-dependencies
    return new LocalTable({
      table: props.name,
      title: props.label,
      columns: localColumns,
      rows: cellsOf(columns, props.keepBad ? bakeBad(columns, rows, props.rowLocks).rows : rows),
      ...(props.keepBad ? { strict: false } : {}),
      ...(props.texts ? { texts: props.texts } : {}),
      ...decor,
    })
    // 칸 꼴은 글 열쇠(signature)로 본다 — 부르는 쪽이 칸 목록을 그릴 때마다 새로 짓는다. 받은 줄은 아래 효과가 견주어 굽는다.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [props.name, signature])
  // 받은 줄이 표의 지금 값과 다를 때만(저장 뒤 새 저장본 · 판 바뀜) 다시 굽는다 — 표가 고친 값을 화면 값에 적고 그 값이 되돌아온
  // 때는 그대로(고른 칸 · 굴림 · 되돌리기가 남는다).
  const source = useRef(rows)
  // 표가 화면 값에 적은 줄(그 메아리는 굽지 않는다 — 보내는 동안 미리보기 겹이 걷히는 사이의 알림이 앞 값을 적어도 표가 이긴다).
  const echoed = useRef<readonly Row[] | null>(null)
  // 못 읽은 칸을 다시 쓴다(keepBad — 새로 세운 표 · 다시 구운 표). 쓰기는 되돌리기 이력에 든다.
  const keepBad = Boolean(props.keepBad)
  const rebake = (next: readonly Row[]) => {
    const { rows: baked, bad } = bakeBad(columns, next, props.rowLocks)
    table.replace(cellsOf(columns, baked))
    for (const [r, c, text] of bad) table.write([r], c, text)
  }
  const built = useRef<LocalTable | null>(null)
  useLayoutEffect(() => {
    source.current = rows
    // 줄마다 붙는 것(분류 칸 글 · 줄 잠금)이 바뀌었으면 다음 굽기가 새 것으로 선다 — 줄이 그대로면 껍데기만 다시 굽는다.
    const decorated = table.decorate(JSON.parse(decorKey) as typeof decor)
    if (keepBad && built.current !== table) {
      built.current = table
      for (const [r, c, text] of bakeBad(columns, rows, props.rowLocks).bad) table.write([r], c, text)
    }
    if (rows === echoed.current && !decorated) return
    if (!same(rowsOf(columns, table.values(), rows), rows as Row[])) {
      if (keepBad) rebake(rows)
      else table.replace(cellsOf(columns, rows))
    } else if (decorated) {
      if (keepBad) rebake(rows)
      else table.refresh()
    }
    // decor 는 글 열쇠(decorKey)로 본다.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, table, columns, decorKey])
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
        fitHeight={Boolean(props.fit)}
        local={{
          dynamic,
          onAddRow: () => table.addRow(),
          onDeleteRows: (picked) => table.deleteRows(picked),
          csv: (shown) => table.csv(shown),
          ...(props.height ? { fixedHeight: props.height } : {}),
          name: props.name.replace(/[^\w]+/g, '_'),
          fullscreen: true,
          ...(props.onBand ? { band: props.onBand } : {}),
          ...(props.status ? { status: true } : {}),
        }}
      />
    </div>
  )
}

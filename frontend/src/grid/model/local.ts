// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미. 서버 편집본 없이 화면 값만으로 도는 st.data_editor 짝(폼 초안 표)의 보내기 자리 · 줄 더하기 · 지우기.
// 이 표들은 계산에 쓰는 편집본이 아니라 폼 초안이라(결정 7 의 서버 편집본 밖 — 지금 Streamlit 폼 · st.data_editor 와 같다) 브라우저 안
// 보내기 자리(LocalTransport)가 고침 · 되돌리기를 받는다. 저장 단추가 표의 지금 값(`LocalTable.values`)을 모아 창구로 보낸다. 바닥 시연
// 쪽 흉내(demo/localTransport)와 같은 규칙(write · clear · undo · redo)에 채우기(fill — 서버와 같은 되풀이 차례)를 더했고, 칸마다 다른 형식(`shell.fmts`)과 glide 꼴 거절(strict —
// 읽지 못한 글은 칸에 남기지 않고 앞 값을 둔다: 지금 NumberColumn 은 「-3」(min 0) · 글자를 받지 않는다)을 더했다.
// 줄을 더하고 지우는 표(지금 num_rows="dynamic")는 `LocalTable` 이 지금 보이는 값을 새 양식으로 구워 줄 수를 바꾼다 — 줄 열쇠는
// 합성 고정 번호라 칸 글(공정 이름 등)을 고쳐도 줄이 바뀌지 않는다.
import '../core/kinds.ts'
import '../core/localKinds.ts'
import { parseInput, type CellValue, type Fmt } from '../core/format.ts'
import type { GridOp } from '../core/outbox.ts'
import { OpSender, type Counts, type OpsBody, type OpsReply, type Transport } from '../history/sender.ts'
import { cellLocked, GridStore, type GridShell, type GridTexts, type PatchCell } from './store.ts'

type Step = { r: number; c: number; before: PatchCell; after: PatchCell }

const NO_COUNTS: Counts = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }

export class LocalTransport implements Transport {
  private draft = new Map<string, PatchCell>()
  private undoStack: Step[][] = []
  private redoStack: Step[][] = []
  private seen = new Map<string, number>()
  private rev = 0
  private rowOf: Map<string, number>
  private colOf: Map<string, number>
  /** 이력 세대 — 구워 바꿀 때마다 새로(옛 세대 op 는 받지 않는다). */
  gen: string

  constructor(
    private shell: GridShell,
    private readonly options: { gen?: string; strict?: boolean } = {},
  ) {
    this.rowOf = new Map(shell.keys.map((key, r) => [key, r]))
    this.colOf = new Map(shell.valueCols.map((name, c) => [name, c]))
    this.gen = options.gen ?? 'form'
  }

  /** 새 양식(줄 더하기 · 지우기로 구운 표)으로 갈아 끼운다 — 초안 · 이력을 비우고 세대를 바꾼다(옛 세대 op 는 받지 않는다). */
  rebase(shell: GridShell, gen: string): void {
    this.shell = shell
    this.rowOf = new Map(shell.keys.map((key, r) => [key, r]))
    this.colOf = new Map(shell.valueCols.map((name, c) => [name, c]))
    this.draft.clear()
    this.undoStack = []
    this.redoStack = []
    this.gen = gen
  }

  private fmtOf(c: number): Fmt {
    return this.shell.fmts?.[c] ?? this.shell.fmt
  }

  private state(r: number, c: number): PatchCell {
    return this.draft.get(`${r},${c}`) ?? { r, c, v: this.shell.values[r]?.[c] ?? null, dirty: false, bad: null }
  }

  private put(cell: PatchCell): void {
    if (cell.dirty) this.draft.set(`${cell.r},${cell.c}`, cell)
    else this.draft.delete(`${cell.r},${cell.c}`)
  }

  private write(op: GridOp, clear: boolean): Step[] {
    const out: Step[] = []
    const values = op.values ?? [['']]
    ;(op.rows ?? []).forEach((key, i) => {
      const r = this.rowOf.get(key)
      ;(op.cols ?? []).forEach((name, j) => {
        const c = this.colOf.get(name)
        if (r === undefined || c === undefined || cellLocked(this.shell, r, c)) return
        const line = values[i % values.length] ?? []
        const raw = clear ? '' : line[j % Math.max(line.length, 1)]
        if (raw === null || raw === undefined) return
        const template = this.shell.values[r]?.[c] ?? null
        const parsed = parseInput(raw, this.fmtOf(c), template)
        // glide 꼴 — 읽지 못한 글은 칸에 남기지 않는다(앞 값 그대로).
        if (parsed.error && this.options.strict) return
        // 필수 칸(지금 required=True)은 값이 든 칸을 비우지 못한다 — glide 는 빈 값을 보내지 않고 앞 값을 둔다.
        if (this.blankRequired(c, parsed.value, template)) return
        const after: PatchCell = parsed.error
          ? { r, c, v: null, dirty: true, bad: [parsed.text ?? String(raw), parsed.error] }
          : { r, c, v: parsed.value, dirty: parsed.value !== template, bad: null }
        if (!after.dirty) after.v = template
        out.push({ r, c, before: this.state(r, c), after })
      })
    })
    return out
  }

  private blankRequired(c: number, value: CellValue, template: CellValue): boolean {
    return Boolean(this.shell.requiredCols?.[c]) && (value === null || value === '') && template !== null && template !== ''
  }

  /** 채우기 — 원본 덩어리를 한 방향으로 되풀이(서버 services/edit_grid `_fill_source` 와 같은 차례 — 원본에서 멀어지는 차례로). */
  private fill(op: GridOp): Step[] {
    const out: Step[] = []
    const rows = (op.rows ?? []).map((key) => this.rowOf.get(key))
    const cols = (op.cols ?? []).map((name) => this.colOf.get(name))
    const src = op.src as { rows?: readonly string[]; cols?: readonly string[] } | undefined
    const srcRows = (src?.rows ?? []).map((key) => this.rowOf.get(key))
    const srcCols = (src?.cols ?? []).map((name) => this.colOf.get(name))
    if (!srcRows.length || !srcCols.length || srcRows.some((r) => r === undefined) || srcCols.some((c) => c === undefined)) return out
    const vertical = op.dir === 'down' || op.dir === 'up'
    const forward = op.dir === 'down' || op.dir === 'right'
    const pick = (k: number, size: number) => (forward ? k % size : size - 1 - (k % size))
    rows.forEach((r, i) => {
      cols.forEach((c, j) => {
        if (r === undefined || c === undefined || cellLocked(this.shell, r, c)) return
        const sr = vertical ? srcRows[pick(i, srcRows.length)] : srcRows[i]
        const sc = vertical ? srcCols[j] : srcCols[pick(j, srcCols.length)]
        if (sr === undefined || sc === undefined) return
        const source = this.state(sr, sc)
        const raw = source.bad ? source.bad[0] : source.v
        const template = this.shell.values[r]?.[c] ?? null
        const parsed = parseInput(raw, this.fmtOf(c), template)
        if (parsed.error && this.options.strict) return
        if (this.blankRequired(c, parsed.value, template)) return
        const after: PatchCell = parsed.error
          ? { r, c, v: null, dirty: true, bad: [parsed.text ?? String(raw), parsed.error] }
          : { r, c, v: parsed.value, dirty: parsed.value !== template, bad: null }
        if (!after.dirty) after.v = template
        out.push({ r, c, before: this.state(r, c), after })
      })
    })
    return out
  }

  async send(body: OpsBody): Promise<OpsReply> {
    const patch = new Map<string, PatchCell>()
    const last = this.seen.get(body.mount) ?? 0
    let changed = false
    for (const op of body.ops) {
      const seq = Number(op.seq)
      if (seq <= last) continue
      this.seen.set(body.mount, Math.max(this.seen.get(body.mount) ?? 0, seq))
      // 구워 바꾼 표 앞의 op(옛 세대)는 받지 않는다 — 줄 자리가 달라졌다.
      if (op.gen !== undefined && op.gen !== this.gen) continue
      let step: Step[] = []
      if (op.op === 'write' || op.op === 'clear' || op.op === 'fill') {
        step = op.op === 'fill' ? this.fill(op) : this.write(op, op.op === 'clear')
        if (step.length) {
          this.undoStack.push(step)
          this.redoStack = []
        }
        for (const cell of step) this.put(cell.after)
      } else if (op.op === 'undo' || op.op === 'redo') {
        const from = op.op === 'undo' ? this.undoStack : this.redoStack
        const to = op.op === 'undo' ? this.redoStack : this.undoStack
        const picked = from.pop()
        if (picked) {
          to.push(picked)
          for (const cell of picked) this.put(op.op === 'undo' ? cell.before : cell.after)
          step = picked.map((cell) => ({ ...cell, after: op.op === 'undo' ? cell.before : cell.after }))
        }
      }
      for (const cell of step) {
        patch.set(`${cell.r},${cell.c}`, cell.after)
        changed = true
      }
    }
    if (changed) this.rev += 1
    let errors = 0
    for (const cell of this.draft.values()) if (cell.bad) errors += 1
    await Promise.resolve()
    return {
      acks: { [body.mount]: this.seen.get(body.mount) ?? 0 },
      rev: this.rev,
      gen: this.gen,
      patch: Array.from(patch.values()),
      full: null,
      counts: { cells: this.draft.size, rows: 0, errors, undo: this.undoStack.length, redo: this.redoStack.length },
      toasts: [],
    }
  }
}

/** 로컬 편집 표의 칸 하나 — 이름(값 칸 열쇠 · CSV 머리) · 머리 글 · 형식 · 머리 풍선(지금 column_config help). */
export interface LocalColumn {
  name: string
  label?: string
  fmt: Fmt
  help?: string | null
  /** 고칠 수 없는 칸(지금 disabled=[칸] · column_config disabled). */
  locked?: boolean
  /** 글을 흐리게(지금 glide 고정 칸 · disabled=[칸] 갈래). */
  faded?: boolean
  /** 칸 폭(지금 column_config width — medium 200 등). 없으면 glide 자동 폭. */
  width?: number
  /** 필수 칸(지금 required=True — 하나라도 비운 새 줄은 부르는 쪽이 보내지 않는다). */
  required?: boolean
}

/** 앞에 붙는 고칠 수 없는 이름 칸(분류 칸 — 줄마다 보일 글). 줄 수가 고정인 표에서만 쓴다. */
export interface LocalKeyColumn {
  name: string
  label?: string
  texts: readonly string[]
  width?: number
}

export interface LocalTableSpec {
  table: string
  title: string
  columns: readonly LocalColumn[]
  rows: readonly (readonly CellValue[])[]
  texts?: GridTexts
  /** glide 꼴 거절 — 읽지 못한 글은 칸에 두지 않는다(기본 켬). */
  strict?: boolean
  /** 앞에서부터 고정할 값 칸 수(지금 pinned). */
  pinned?: number
  /** 앞에 붙는 분류 칸(줄 수가 고정인 표 — 라인 그룹 「공정」 처럼 지금 disabled 칸). */
  keyColumns?: readonly LocalKeyColumn[]
  /** 줄마다 잠긴 값 칸 · 그 까닭(줄 수가 고정인 표 — GridShell.rowLocks · rowWhy). */
  rowLocks?: readonly (readonly boolean[] | null)[]
  rowWhy?: readonly (string | null)[]
}

/** 붙여 넣은 글 · 내려받을 글 — 불 칸은 true/false(지금 CheckboxColumn CSV), 그 밖은 값 그대로. */
function csvValue(value: CellValue, fmt: Fmt): CellValue {
  if (fmt.kind === 'bool') return value === 1 ? 'true' : 'false'
  return value
}

/**
 * 줄 수가 바뀌는 로컬 편집 표(지금 st.data_editor num_rows="dynamic" 짝). 저장소 · 보내기 장치는 한 번 짓고 줄을 더하고 지울 때
 * 지금 보이는 값을 새 양식으로 구워 갈아 끼운다(같은 객체라 표 부품의 고른 칸 · 굴림이 남는다). 지운 줄 · 더한 줄은 되돌리기 이력에
 * 들지 않는다(지금 data_editor 도 줄 지우기를 되돌리지 않는다).
 */
export class LocalTable {
  readonly store: GridStore
  readonly sender: OpSender
  private readonly transport: LocalTransport
  private spec: LocalTableSpec
  private serial = 0
  private generation = 0

  constructor(spec: LocalTableSpec) {
    this.spec = spec
    const shell = this.shellOf(spec.rows.map(() => this.nextKey()), spec.rows)
    this.store = new GridStore(shell)
    this.transport = new LocalTransport(shell, { gen: this.genName(), strict: spec.strict ?? true })
    this.sender = new OpSender(this.store, this.transport, { rev: 0, gen: this.transport.gen, counts: NO_COUNTS })
  }

  private nextKey(): string {
    this.serial += 1
    return `L${this.serial}`
  }

  private genName(): string {
    return `local-${this.generation}`
  }

  private shellOf(keys: readonly string[], rows: readonly (readonly CellValue[])[]): GridShell {
    const { columns } = this.spec
    const keyColumns = this.spec.keyColumns ?? []
    return {
      table: this.spec.table,
      title: this.spec.title,
      keyCols: keyColumns.map((column) => ({ name: column.name, ...(column.label ? { label: column.label } : {}), ...(column.width ? { width: column.width } : {}) })),
      valueCols: columns.map((column) => column.name),
      valueLabels: columns.map((column) => column.label ?? column.name),
      fmt: columns[0]?.fmt ?? { kind: 'text' },
      fmts: columns.map((column) => column.fmt),
      valueHelps: columns.map((column) => column.help ?? null),
      lockedCols: columns.map((column) => Boolean(column.locked)),
      requiredCols: columns.map((column) => Boolean(column.required)),
      valueWidths: columns.map((column) => column.width ?? null),
      fadedCols: columns.map((column) => Boolean(column.faded)),
      pinnedCols: this.spec.pinned ?? 0,
      rows: rows.length,
      keys: [...keys],
      // 분류 칸 글은 칸마다 줄 글 목록(양식 keyText 꼴 — 칸 × 줄).
      keyText: keyColumns.map((column) => rows.map((_row, r) => column.texts[r] ?? '')),
      values: rows.map((row) => columns.map((_column, c) => row[c] ?? null)),
      ...(this.spec.texts ? { texts: this.spec.texts } : {}),
      ...(this.spec.rowLocks ? { rowLocks: rows.map((_row, r) => this.spec.rowLocks?.[r] ?? null) } : {}),
      ...(this.spec.rowWhy ? { rowWhy: rows.map((_row, r) => this.spec.rowWhy?.[r] ?? null) } : {}),
    }
  }

  /**
   * 줄마다 붙는 것(분류 칸 글 · 줄 잠금 · 까닭)을 바꾼다 — 같으면 false. 바뀌면 다음 굽기(replace · refresh)가 새 것으로 선다(부르는 쪽이
   * 줄도 바꾸면 replace 하나로, 줄은 그대로면 refresh 로).
   */
  decorate(next: Pick<LocalTableSpec, 'keyColumns' | 'rowLocks' | 'rowWhy'>): boolean {
    const now = { keyColumns: this.spec.keyColumns, rowLocks: this.spec.rowLocks, rowWhy: this.spec.rowWhy }
    if (JSON.stringify(now) === JSON.stringify({ keyColumns: next.keyColumns, rowLocks: next.rowLocks, rowWhy: next.rowWhy })) return false
    this.spec = { ...this.spec, ...next }
    return true
  }

  /** 지금 보이는 값 그대로 껍데기만 다시 굽는다(같은 줄 열쇠 — decorate 뒤). */
  refresh(): void {
    this.rebuild([...this.store.shell.keys], this.values())
  }

  /** 칸 이름 차례. */
  columns(): readonly LocalColumn[] {
    return this.spec.columns
  }

  /** 지금 보이는 값(미리보기 · 초안 · 양식) — 줄 × 칸. 읽지 못한 칸(strict 를 끈 표만)은 적은 글. */
  values(): CellValue[][] {
    const { store } = this
    const out: CellValue[][] = []
    for (let r = 0; r < store.rows; r += 1) {
      const line: CellValue[] = []
      for (let vc = 0; vc < store.valueCount; vc += 1) {
        const bad = store.badOf(r, vc)
        line.push(bad ? bad.text : store.value(r, vc))
      }
      out.push(line)
    }
    return out
  }

  private rebuild(keys: readonly string[], rows: readonly (readonly CellValue[])[]): void {
    this.generation += 1
    const shell = this.shellOf(keys, rows)
    this.store.replaceShell(shell)
    this.transport.rebase(shell, this.genName())
    this.sender.reset({ rev: 0, gen: this.transport.gen, counts: NO_COUNTS })
  }

  /** 표 끝에 빈 줄 하나 — 더한 줄의 자리(원본 줄 번호). */
  addRow(): number {
    const keys = [...this.store.shell.keys]
    const rows = this.values()
    keys.push(this.nextKey())
    rows.push(this.spec.columns.map(() => null))
    this.rebuild(keys, rows)
    return rows.length - 1
  }

  /** 고른 줄(원본 줄 번호)을 지운다. */
  deleteRows(picked: Iterable<number>): void {
    const drop = new Set(picked)
    if (!drop.size) return
    const keys: string[] = []
    const rows: CellValue[][] = []
    this.values().forEach((row, r) => {
      if (drop.has(r)) return
      keys.push(this.store.shell.keys[r] ?? this.nextKey())
      rows.push(row)
    })
    this.rebuild(keys, rows)
  }

  /** 값 칸 하나(c)의 고른 줄(원본 줄 번호)에 같은 글을 적는다 — 표 밖 단추(「모두 선택」 · 「선택 해제」)가 표처럼 고친다(되돌리기 이력 · 줄 열쇠가 남는다). */
  write(rows: readonly number[], c: number, text: string): void {
    const name = this.spec.columns[c]?.name
    if (name === undefined || !rows.length) return
    const fmt = this.spec.columns[c]?.fmt ?? { kind: 'text' }
    const keys = rows.map((r) => this.store.shell.keys[r] ?? '')
    const preview = rows.map((r) => {
      const parsed = parseInput(text, fmt, this.store.templateValue(r, c))
      return parsed.error ? { r, vc: c, value: null, bad: { text, code: parsed.error } } : { r, vc: c, value: parsed.value, bad: null }
    })
    this.sender.queue({ op: 'write', rows: keys, cols: [name], values: [[text]] }, preview)
  }

  /** 줄을 통째로 갈아 끼운다(채우기 · 저장 뒤 다시 세우기). */
  replace(rows: readonly (readonly CellValue[])[]): void {
    this.rebuild(
      rows.map(() => this.nextKey()),
      rows,
    )
  }

  /** CSV 글(지금 st.data_editor 막대 내려받기 — gridCsv). */
  csv(shown?: readonly number[]): string {
    return gridCsv(this.store, shown)
  }

  /** 필수 칸(required)을 하나라도 비운 줄인가 — 지금 st.data_editor 는 그런 새 줄을 보내지 않는다(부르는 쪽이 저장 때 뺀다). */
  incomplete(row: readonly CellValue[]): boolean {
    return this.spec.columns.some((column, c) => column.required && (row[c] === null || row[c] === undefined || row[c] === ''))
  }
}

/**
 * 표의 CSV 글(지금 st.data_editor 막대 내려받기 — 머리 줄은 칸 이름(분류 칸 · 값 칸), 쉼표 · 따옴표 · 줄바꿈이 든 칸은 따옴표로 싼다,
 * 앞에 BOM, 불 칸은 true/false). `shown` 은 보이는 칸 번호(분류 칸 뒤 값 칸까지 이어 센다 — EditGrid 칸 번호), 없으면 모두.
 */
export function gridCsv(store: GridStore, shown?: readonly number[]): string {
  const { shell } = store
  const picked = shown ?? Array.from({ length: store.colCount }, (_none, c) => c)
  const cell = (value: CellValue): string => {
    if (value === null || value === undefined) return ''
    const text = String(value)
    return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
  }
  const name = (c: number) => (c < store.keyCount ? (shell.keyCols[c]?.name ?? '') : (shell.valueCols[c - store.keyCount] ?? ''))
  const head = picked.map((c) => cell(name(c))).join(',')
  const body: string[] = []
  for (let r = 0; r < store.rows; r += 1) {
    body.push(
      picked
        .map((c) => {
          if (c < store.keyCount) return cell(store.keyText(r, c))
          const vc = c - store.keyCount
          const bad = store.badOf(r, vc)
          return cell(bad ? bad.text : csvValue(store.value(r, vc), store.fmtOf(vc)))
        })
        .join(','),
    )
  }
  return '\ufeff' + [head, ...body].map((line) => line + '\n').join('')
}

/** 폼 초안 보내기 자리를 단 저장소 · 보내기 장치(줄 수가 고정인 표 — HOME 설정 월별 표). */
export function formSender(store: GridStore, shell: GridShell): OpSender {
  return new OpSender(store, new LocalTransport(shell), { rev: 0, gen: 'form', counts: NO_COUNTS })
}

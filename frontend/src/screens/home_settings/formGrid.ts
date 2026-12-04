// Purpose: 팝업 안 월별 표(판정 기준 · 선행 B/O · 선행 입고 실적)를 편집 표 바닥(EditGrid)에 얹는 폼 표.
// 이 표들은 계산에 쓰는 편집본이 아니라
// 폼 초안이라(결정 7 의 서버 편집본 밖 — 지금 Streamlit 폼과 같다) 서버 편집본 대신 브라우저 안 보내기 자리(FormTransport)가 고침 ·
// 되돌리기를 받는다. 저장 단추가 표의 지금 값(`readRows`)을 모아 창구로 보낸다. 바닥 시연 쪽 흉내(grid/demo/localTransport)와 같은
// 규칙(write · clear · undo · redo)을 화면 몫으로 따로 둔다 — 시연 쪽은 화면이 들이지 않는다.
import { useMemo, useRef } from 'react'
import { parseInput, type Fmt } from '../../grid/core/format.ts'
import type { GridOp } from '../../grid/core/outbox.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from '../../grid/history/sender.ts'
import { GridStore, type GridShell, type PatchCell } from '../../grid/model/store.ts'
import { HEAD_H } from '../../grid/view/EditGrid.tsx'

type Step = { r: number; c: number; before: PatchCell; after: PatchCell }

export class FormTransport implements Transport {
  private draft = new Map<string, PatchCell>()
  private undoStack: Step[][] = []
  private redoStack: Step[][] = []
  private seen = new Map<string, number>()
  private rev = 0
  private readonly rowOf: Map<string, number>
  private readonly colOf: Map<string, number>

  constructor(private readonly shell: GridShell) {
    this.rowOf = new Map(shell.keys.map((key, r) => [key, r]))
    this.colOf = new Map(shell.valueCols.map((name, c) => [name, c]))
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
        if (r === undefined || c === undefined) return
        const line = values[i % values.length] ?? []
        const raw = clear ? '' : line[j % Math.max(line.length, 1)]
        if (raw === null || raw === undefined) return
        const template = this.shell.values[r]?.[c] ?? null
        const parsed = parseInput(raw, this.shell.fmt, template)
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
      let step: Step[] = []
      if (op.op === 'write' || op.op === 'clear') {
        step = this.write(op, op.op === 'clear')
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
      gen: 'form',
      patch: Array.from(patch.values()),
      full: null,
      counts: { cells: this.draft.size, rows: 0, errors, undo: this.undoStack.length, redo: this.redoStack.length },
      toasts: [],
    }
  }
}

// 칸 글 — 지금 그리드 글 표(services/edit_grid_texts)의 머리 몇 줄. 표 도구가 없어 요약 · 오류 글만 쓴다.
const TEXTS = {
  summary: '개수 {count} · 합계 {sum} · 평균 {avg}',
  summaryCells: '칸 {n}개',
  summaryCount: '개수 {count}',
  changesButton: '고친 칸',
  errorCount: '못 읽은 칸 {n}',
  errors: { num: '수로 적습니다', finite: '수로 적습니다', min: '범위 밖입니다', max: '범위 밖입니다', int: '정수로 적습니다' },
} as const

export type FormGrid = { store: GridStore; sender: OpSender }

/** 행 이름(구분) × 달 칸 표 하나 — `identity` 가 바뀌면(저장본 version · 달) 표를 저장본으로 다시 세운다. */
export function useFormGrid(args: {
  table: string
  title: string
  dimension: string
  rowLabels: string[]
  months: string[]
  values: (number | null)[][]
  fmt: Fmt
  identity: string
}): FormGrid {
  const made = useRef<{ identity: string; grid: FormGrid } | null>(null)
  return useMemo(() => {
    if (made.current?.identity === args.identity) return made.current.grid
    const shell: GridShell = {
      table: args.table,
      title: args.title,
      keyCols: [{ name: args.dimension, width: 120 }],
      valueCols: args.months,
      fmt: args.fmt,
      rows: args.rowLabels.length,
      keys: args.rowLabels,
      keyText: [args.rowLabels],
      values: args.values,
      texts: TEXTS,
    }
    const store = new GridStore(shell)
    const sender = new OpSender(store, new FormTransport(shell), { rev: 0, gen: 'form', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const grid = { store, sender }
    made.current = { identity: args.identity, grid }
    return grid
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [args.identity])
}

/** 표의 지금 값(못 읽은 칸이 있으면 null 대신 표지). */
export function readRows(grid: FormGrid): { rows: (number | null)[][]; bad: number } {
  const { store } = grid
  let bad = 0
  const rows: (number | null)[][] = []
  for (let r = 0; r < store.rows; r += 1) {
    const line: (number | null)[] = []
    for (let vc = 0; vc < store.valueCount; vc += 1) {
      if (store.badOf(r, vc)) bad += 1
      const value = store.value(r, vc)
      line.push(typeof value === 'number' && Number.isFinite(value) ? value : null)
    }
    rows.push(line)
  }
  return { rows, bad }
}

/** 표 높이 — 머리 줄(HEAD_H — 지금 그리드 32px) + 행(30px) + 가로 막대 자리. */
export function gridHeight(rows: number): number {
  return HEAD_H + 30 * rows + 14
}

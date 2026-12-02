// Purpose: 시연용 서버 흉내 — 서버 없이(개발 PC 미리 보기 · 큰 표 그리기 확인) 편집 표를 굴릴 때만 쓴다.
// 정본 규칙은 서버
// services/edit_grid 다(이 흉내는 write · clear · undo · redo 만 하고 이력도 단순하다 — 화면 동작 확인용).
import { parseInput } from '../core/format.ts'
import type { GridOp } from '../core/outbox.ts'
import type { OpsBody, OpsReply, Transport } from '../history/sender.ts'
import type { GridShell, PatchCell } from '../model/store.ts'

type Cell = { r: number; c: number; before: PatchCell; after: PatchCell }

export function syntheticShell(rows: number, months = 24): GridShell {
  const valueCols = Array.from({ length: months }, (_, k) => {
    const year = 2027 + Math.floor(k / 12)
    return `${year}${String((k % 12) + 1).padStart(2, '0')}`
  })
  const areas = ['Main', 'MI']
  return {
    table: 'DEMO_BIG',
    title: '합성 큰 표',
    keyCols: [{ name: '공정' }, { name: 'Area_Name' }, { name: '제품정보' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows,
    keys: Array.from({ length: rows }, (_row, r) => `DEMO_P${Math.floor(r / 20)}\u001f${areas[r % 2]}\u001fDEMO-${r}`),
    keyText: [
      Array.from({ length: rows }, (_row, r) => `DEMO_P${Math.floor(r / 20)}`),
      Array.from({ length: rows }, (_row, r) => areas[r % 2] ?? 'Main'),
      Array.from({ length: rows }, (_row, r) => `DEMO-${r}`),
    ],
    values: Array.from({ length: rows }, (_row, r) => valueCols.map((_col, c) => Math.round((100 + ((r * 7 + c * 3) % 50) + c / 10) * 1000) / 1000)),
  }
}

export class LocalTransport implements Transport {
  private draft = new Map<string, PatchCell>()
  private undoStack: Cell[][] = []
  private redoStack: Cell[][] = []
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

  private write(op: GridOp, clear: boolean): Cell[] {
    const out: Cell[] = []
    const rows = op.rows ?? []
    const cols = op.cols ?? []
    const values = op.values ?? [['']]
    rows.forEach((key, i) => {
      const r = this.rowOf.get(key)
      cols.forEach((name, j) => {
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
      let step: Cell[] = []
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
      gen: 'local',
      patch: Array.from(patch.values()),
      full: null,
      counts: { cells: this.draft.size, rows: 0, errors, undo: this.undoStack.length, redo: this.redoStack.length },
      toasts: [],
    }
  }
}

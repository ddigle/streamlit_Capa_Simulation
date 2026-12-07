// Purpose: 「적용 전 (n)」 서랍 카드(grid-16 · 12-04 R09) — 6칸 붙여넣기 한 번이 카드 하나 「붙여넣기 6칸」, 펼치면 여섯 줄 앞 → 새, 칸 줄 ✕ 는 그 칸만(카드 5칸), 되돌리기 하면 카드가 빠짐, 막대 (n) 은 칸 수 그대로, 카드를 모르는 운반은 칸 줄 목록.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { GridOp } from '../core/outbox.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from '../history/sender.ts'
import { GridStore, type GridCard, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'
import { drawerCards } from './GridToolbar.tsx'

const TEXTS = {
  changes: '적용 전 변경',
  changesButton: '적용 전',
  changesTitle: '{label} {n}칸',
  'card.paste': '붙여넣기 {n}칸',
  'card.write': '고침 {n}칸',
  'card.clear': '지우기 {n}칸',
  'card.earlier': '앞 고침 {n}칸',
  'card.pending': '보내는 중 {n}칸',
  cardCells: '칸 보기',
  revertHint: '{where} 되돌리기',
}

function shell(): GridShell {
  const valueCols = ['202611', '202612', '202701']
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 3,
    keys: ['DEMO-PKG-A', 'DEMO-PKG-B', 'DEMO-PKG-C'],
    keyText: [['DEMO-PKG-A', 'DEMO-PKG-B', 'DEMO-PKG-C']],
    values: [
      [1, 2, 3],
      [4, 5, 6],
      [7, 8, 9],
    ],
    texts: TEXTS,
  }
}

/** 서버 카드 흉내 — 동작 한 번이 카드 하나(되돌리기는 마지막 카드를 빼고 다시 실행은 되돌림, revert 는 그 칸만 뺌). */
class CardServer implements Transport {
  private local: LocalTransport
  private undo: { kind: string; cells: Set<string> }[] = []
  private redo: { kind: string; cells: Set<string> }[] = []

  constructor(private table: GridShell) {
    this.local = new LocalTransport(table)
  }

  async send(body: OpsBody): Promise<OpsReply> {
    // 데모 운반은 revert 를 모른다 — 양식 값 쓰기로 바꿔 보낸다(서버 revert 와 같은 칸 결과).
    const ops = body.ops.map((op) => {
      if (op.op !== 'revert') return op
      const r = this.table.keys.indexOf(op.rows?.[0] ?? '')
      const c = this.table.valueCols.indexOf(op.cols?.[0] ?? '')
      return { ...op, op: 'write', values: [[String(this.table.values[r]?.[c] ?? '')]] }
    })
    const reply = await this.local.send({ ...body, ops })
    for (const op of body.ops) this.note(op)
    return { ...reply, cards: this.cards() }
  }

  private note(op: GridOp) {
    const at = (key: string, col: string) => `${this.table.keys.indexOf(key)},${this.table.valueCols.indexOf(col)}`
    const cells = new Set<string>()
    for (const key of op.rows ?? []) for (const col of op.cols ?? []) cells.add(at(key, col))
    if (op.op === 'write') {
      const wide = (op.values?.length ?? 0) > 1 || (op.values ?? []).some((line) => line.length > 1)
      this.undo.push({ kind: wide ? 'paste' : 'write', cells })
      this.redo = []
    } else if (op.op === 'clear') {
      this.undo.push({ kind: 'clear', cells })
      this.redo = []
    } else if (op.op === 'revert') {
      for (const card of this.undo) for (const cell of cells) card.cells.delete(cell)
    } else if (op.op === 'undo') {
      const card = this.undo.pop()
      if (card) this.redo.push(card)
    } else if (op.op === 'redo') {
      const card = this.redo.pop()
      if (card) this.undo.push(card)
    }
  }

  private cards(): GridCard[] {
    return [...this.undo]
      .reverse()
      .filter((card) => card.cells.size)
      .map((card) => ({ kind: card.kind, cells: [...card.cells].map((cell) => cell.split(',').map(Number) as [number, number]) }))
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

function setup(withCards = true) {
  const store = new GridStore(shell())
  const transport = withCards ? new CardServer(store.shell) : new LocalTransport(store.shell)
  const sender = new OpSender(store, transport, { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="데모" height={240} toolbar widthHost="demo_cards" />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, sender, view, input }
}

function paste(sender: OpSender, store: GridStore) {
  const values = [
    ['10', '20', '30'],
    ['40', '50', '60'],
  ]
  const cells = values.flatMap((line, r) => line.map((text, vc) => ({ r, vc, value: Number(text), bad: null })))
  act(() => {
    sender.queue({ op: 'write', rows: [store.rowKey(0), store.rowKey(1)], cols: store.shell.valueCols, values }, cells)
  })
}

const titles = (root: HTMLElement) => [...root.querySelectorAll('.cg-card-title')].map((node) => node.textContent)

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('서랍 카드', () => {
  it('6칸 붙여넣기 한 번 → 카드 하나 「붙여넣기 6칸」, 펼치면 여섯 줄 앞 → 새, 칸 줄 ✕ 는 그 칸만(카드 5칸)', async () => {
    const { view, sender, store } = setup()
    paste(sender, store)
    await settle()
    fireEvent.click(view.getByRole('button', { name: '적용 전 (6)', hidden: true }), { detail: 1 })
    const drawer = view.getByTestId('cg-drawer')
    expect(titles(drawer)).toEqual(['붙여넣기 6칸'])
    expect(drawer.querySelectorAll('.cg-chg')).toHaveLength(0)
    fireEvent.click(drawer.querySelector('.cg-card-toggle') as HTMLElement)
    const rows = [...drawer.querySelectorAll('.cg-chg')]
    expect(rows).toHaveLength(6)
    expect(rows[0]?.querySelector('.cg-chg-old')?.textContent).toBe('1')
    expect(rows[0]?.querySelector('.cg-chg-new')?.textContent).toBe('10')
    fireEvent.click(rows[0]?.querySelector('.cg-chg-x') as HTMLElement)
    await settle()
    expect(titles(view.getByTestId('cg-drawer'))).toEqual(['붙여넣기 5칸'])
    // 막대 (n) 은 칸 수 그대로.
    expect(view.getByRole('button', { name: '적용 전 (5)', hidden: true })).toBeTruthy()
  })

  it('되돌리기 하면 그 동작 카드가 빠진다', async () => {
    const { view, sender, store, input } = setup()
    paste(sender, store)
    await settle()
    fireEvent.click(view.getByRole('button', { name: '적용 전 (6)', hidden: true }), { detail: 1 })
    expect(titles(view.getByTestId('cg-drawer'))).toEqual(['붙여넣기 6칸'])
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(titles(view.getByTestId('cg-drawer'))).toEqual([])
  })

  it('두 동작은 카드 둘 — 최근 동작이 위, 같은 칸을 두 동작이 고치면 나중 카드에', async () => {
    const { view, sender, store, input } = setup()
    paste(sender, store)
    await settle()
    fireEvent.input(input, { target: { value: '77' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(view.getByRole('button', { name: '적용 전 (6)', hidden: true }), { detail: 1 })
    expect(titles(view.getByTestId('cg-drawer'))).toEqual(['고침 1칸', '붙여넣기 5칸'])
  })

  it('카드를 모르는 운반(로컬 · 데모)은 칸 줄 목록 그대로', async () => {
    const { view, input } = setup(false)
    fireEvent.input(input, { target: { value: '5' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(view.getByRole('button', { name: '적용 전 (1)', hidden: true }), { detail: 1 })
    const drawer = view.getByTestId('cg-drawer')
    expect(drawer.querySelectorAll('.cg-card')).toHaveLength(0)
    expect(drawer.querySelectorAll('.cg-chg')).toHaveLength(1)
  })

  it('묶음 셈 — 답 전 미리보기는 맨 위 「보내는 중」, 카드에 없는 줄은 끝 「앞 고침」', () => {
    const entry = (row: number, col: number, pending = false) => ({ row, col, before: 0, after: 1, bad: null, pending })
    const grouped = drawerCards([entry(0, 0, true), entry(1, 0), entry(2, 2)], [{ kind: 'fill', cells: [[1, 0]] }], 3)
    expect(grouped?.map((card) => [card.kind, card.entries.length])).toEqual([
      ['pending', 1],
      ['fill', 1],
      ['earlier', 1],
    ])
    expect(drawerCards([entry(0, 0)], null, 3)).toBeNull()
  })
})

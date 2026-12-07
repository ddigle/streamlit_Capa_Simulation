// Purpose: 칸 작은 메뉴 「이 칸 바뀐 것」(grid-18 · 12-04 R09) — 칸 오른쪽 누름 · 메뉴 키 · Shift+F10 → 서랍에 그 칸 카드만(거름 표지 「DEMO-PKG-C · 202612」 ✕ 로 풂), 표 밖 오른쪽 누름은 기본 동작 그대로, 메뉴가 닫히면 초점은 표로, 바뀐 것 없는 칸은 상태 줄 한 마디.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { GridOp } from '../core/outbox.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from '../history/sender.ts'
import { GridStore, type GridCard, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const TEXTS = {
  changes: '적용 전 변경',
  changesButton: '적용 전',
  'card.write': '고침 {n}칸',
  'card.paste': '붙여넣기 {n}칸',
  cardCells: '칸 보기',
  cellMenu: '칸 메뉴',
  cellChanges: '이 칸 바뀐 것',
  cellNoChange: '이 칸은 적용 전 바뀐 것이 없습니다',
  changesFilterClear: '거름 풀기',
}

function shell(): GridShell {
  return {
    table: 'RQ_PKG_PLAN',
    title: 'PKG PLAN',
    keyCols: [{ name: '제품' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 3,
    keys: ['DEMO-PKG-A', 'DEMO-PKG-B', 'DEMO-PKG-C'],
    keyText: [['DEMO-PKG-A', 'DEMO-PKG-B', 'DEMO-PKG-C']],
    values: [
      [1, 2],
      [3, 4],
      [5, 6],
    ],
    texts: TEXTS,
  }
}

/** 칸 고침 한 번마다 카드 하나(서버 카드 흉내). */
class CardServer implements Transport {
  private local: LocalTransport
  private cards: GridCard[] = []
  constructor(private table: GridShell) {
    this.local = new LocalTransport(table)
  }
  async send(body: OpsBody): Promise<OpsReply> {
    const reply = await this.local.send(body)
    for (const op of body.ops as GridOp[]) {
      if (op.op !== 'write') continue
      const cells = (op.rows ?? []).flatMap((key) => (op.cols ?? []).map((col) => [this.table.keys.indexOf(key), this.table.valueCols.indexOf(col)] as [number, number]))
      this.cards.unshift({ kind: 'write', cells })
    }
    return { ...reply, cards: this.cards }
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

function setup() {
  const store = new GridStore(shell())
  const sender = new OpSender(store, new CardServer(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="PKG PLAN" height={240} toolbar widthHost="demo_menu" />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { view, input }
}

const cellNode = (root: HTMLElement, r: number, c: number) => root.querySelector(`[id$="-r${r}-c${c}"]`) as HTMLElement
const titles = (root: HTMLElement) => [...root.querySelectorAll('.cg-card-title')].map((node) => node.textContent)

/** 두 칸을 고친다 — DEMO-PKG-A · 202611 · DEMO-PKG-C · 202612. */
async function editTwo(input: HTMLTextAreaElement) {
  fireEvent.keyDown(input, { key: 'ArrowRight' })
  fireEvent.input(input, { target: { value: '11' } })
  fireEvent.keyDown(input, { key: 'Enter' })
  await settle()
  fireEvent.keyDown(input, { key: 'ArrowDown' })
  fireEvent.keyDown(input, { key: 'ArrowRight' })
  fireEvent.input(input, { target: { value: '66' } })
  fireEvent.keyDown(input, { key: 'Enter' })
  await settle()
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('칸 작은 메뉴', () => {
  it('DEMO-PKG-C · 202612 칸 오른쪽 누름 → 「이 칸 바뀐 것」 → 서랍에 그 칸 카드만, ✕ 로 풀면 전부', async () => {
    const { view, input } = setup()
    await editTwo(input)
    const target = cellNode(view.container, 2, 2)
    const event = fireEvent.contextMenu(target)
    expect(event).toBe(false) // 기본 메뉴를 막음
    const menu = view.getByRole('menu', { name: '칸 메뉴', hidden: true })
    expect(menu.textContent).toBe('이 칸 바뀐 것')
    fireEvent.click(view.getByRole('menuitem', { name: '이 칸 바뀐 것', hidden: true }))
    const drawer = view.getByTestId('cg-drawer')
    expect(view.getByTestId('cg-drawer-filter').textContent).toContain('DEMO-PKG-C · 202612')
    expect(titles(drawer)).toEqual(['고침 1칸'])
    expect(drawer.querySelector('.cg-chg-where')?.textContent).toBe('DEMO-PKG-C · 202612')
    fireEvent.click(view.getByRole('button', { name: '거름 풀기', hidden: true }))
    expect(titles(view.getByTestId('cg-drawer'))).toEqual(['고침 1칸', '고침 1칸'])
    // 메뉴가 닫힌 뒤 초점은 표 입력 칸.
    expect(document.activeElement).toBe(input)
  })

  it('메뉴 키 · Shift+F10 도 고른 칸 기준으로 연다 — Esc 로 닫으면 초점은 표로', async () => {
    const { view, input } = setup()
    fireEvent.keyDown(input, { key: 'ContextMenu' })
    expect(view.getByRole('menu', { name: '칸 메뉴', hidden: true })).toBeTruthy()
    fireEvent.keyDown(view.getByRole('menu', { hidden: true }), { key: 'Escape' })
    expect(view.queryByRole('menu', { hidden: true })).toBeNull()
    expect(document.activeElement).toBe(input)
    fireEvent.keyDown(input, { key: 'F10', shiftKey: true })
    expect(view.getByRole('menu', { name: '칸 메뉴', hidden: true })).toBeTruthy()
  })

  it('바뀐 것 없는 칸은 상태 줄 한 마디(메뉴 줄은 잠그지 않음), 표 밖 · 머리 오른쪽 누름은 기본 동작 그대로', async () => {
    const { view } = setup()
    fireEvent.contextMenu(cellNode(view.container, 1, 1))
    const item = view.getByRole('menuitem', { name: '이 칸 바뀐 것', hidden: true })
    expect(item.hasAttribute('disabled')).toBe(false)
    fireEvent.click(item)
    expect(view.container.querySelector('.cg-status-note')?.textContent).toBe('이 칸은 적용 전 바뀐 것이 없습니다')
    expect(view.queryByTestId('cg-drawer')).toBeNull()
    expect(fireEvent.contextMenu(view.container.querySelector('.cg-head-cell') as HTMLElement)).toBe(true)
    expect(fireEvent.contextMenu(view.getByTestId('cg-toolbar'))).toBe(true)
    expect(view.queryByRole('menu', { hidden: true })).toBeNull()
  })
})

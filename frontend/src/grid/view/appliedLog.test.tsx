// Purpose: 서랍 「적용한 것」(grid-17 1단계) — 적용 뒤에도 서랍에 「적용 n칸 · 시각」 카드가 남고(펼치면 칸마다 앞 → 새, 읽기만), 막대 「적용 전 (n)」 은 0 그대로, 기록이 없으면 묶음 없음.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const TEXTS = { changes: '적용 전 변경', changesButton: '적용 전', appliedTitle: '적용한 것', 'card.applied': '적용 {n}칸 · {at}', cardCells: '칸 보기' }

function shell(log: GridShell['appliedLog']): GridShell {
  return {
    table: 'RQ_PKG_PLAN',
    title: 'PKG PLAN',
    keyCols: [{ name: '제품' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 2,
    keys: ['DEMO-PKG-A', 'DEMO-PKG-B'],
    keyText: [['DEMO-PKG-A', 'DEMO-PKG-B']],
    values: [
      [17, 18],
      [19, 4],
    ],
    texts: TEXTS,
    ...(log ? { appliedLog: log } : {}),
  }
}

function setup(log: GridShell['appliedLog']) {
  const store = new GridStore(shell(log))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="PKG PLAN" height={200} toolbar widthHost="demo_log" />)
  act(() => undefined)
  return view
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('서랍 「적용한 것」', () => {
  it('적용 3칸 카드 · 펼침 앞 → 새 · (n) 0 그대로', () => {
    const view = setup([
      {
        at: '10:05',
        cells: [
          ['DEMO-PKG-A', '202611', 10, 17],
          ['DEMO-PKG-A', '202612', 11, 18],
          ['DEMO-PKG-B', '202611', 12, 19],
        ],
      },
    ])
    const changes = view.getByRole('button', { name: '적용 전 (0)', hidden: true })
    fireEvent.click(changes, { detail: 1 })
    const applied = view.getByTestId('cg-applied')
    expect(applied.getAttribute('aria-label')).toBe('적용한 것')
    expect([...applied.querySelectorAll('.cg-card-title')].map((node) => node.textContent)).toEqual(['적용 3칸 · 10:05'])
    fireEvent.click(applied.querySelector('.cg-card-toggle') as HTMLElement)
    const rows = [...applied.querySelectorAll('.cg-chg')]
    expect(rows).toHaveLength(3)
    expect(rows[0]?.querySelector('.cg-chg-where')?.textContent).toBe('DEMO-PKG-A · 202611')
    expect(rows[0]?.querySelector('.cg-chg-old')?.textContent).toBe('10')
    expect(rows[0]?.querySelector('.cg-chg-new')?.textContent).toBe('17')
    // 읽기만 — 되돌리기 ✕ 없음.
    expect(applied.querySelector('.cg-chg-x')).toBeNull()
    expect(view.getByRole('button', { name: '적용 전 (0)', hidden: true })).toBeTruthy()
  })

  it('두 번 적용하면 카드 둘(최근이 위), 기록이 없으면 묶음 없음', () => {
    const two = setup([
      { at: '10:07', cells: [['DEMO-PKG-B', '202612', 3, 4]] },
      { at: '10:05', cells: [['DEMO-PKG-A', '202611', 10, 17]] },
    ])
    fireEvent.click(two.getByRole('button', { name: '적용 전 (0)', hidden: true }), { detail: 1 })
    expect([...two.getByTestId('cg-applied').querySelectorAll('.cg-card-title')].map((node) => node.textContent)).toEqual(['적용 1칸 · 10:07', '적용 1칸 · 10:05'])
    cleanup()
    const none = setup(undefined)
    fireEvent.click(none.getByRole('button', { name: '적용 전 (0)', hidden: true }), { detail: 1 })
    expect(none.queryByTestId('cg-applied')).toBeNull()
  })
})

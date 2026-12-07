// Purpose: 시험 — 서랍 칸 이름(grid-16 · 17 · 18 뒤 고침 · X9): 거름 표지는 분류 칸이 여럿이어도 첫 분류 칸 + 달로 짧게(「DEMO-공정 A · 202612」), 칸 줄은 지금 꼴 그대로, 「적용한 것」 칸 줄은 같은 줄 글 · 같은 달이 겹쳐도 둘 다 서고 열쇠 겹침 경고가 없으며, 이름 없는 카드(cells)는 칸 수만.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GridStore, type GridShell } from '../model/store.ts'
import { ChangesDrawer, type DrawerEntry } from './GridToolbar.tsx'

const TEXTS = {
  changes: '적용 전 변경',
  'card.write': '고침 {n}칸',
  'card.cells': '{n}칸',
  cardCells: '칸 보기',
  changesFilterClear: '거름 풀기',
  appliedTitle: '적용한 것',
  'card.applied': '적용 {n}칸 · {at}',
}

// 기준 정보 꼴 — 분류 칸 둘(공정 표시명 · 양산구분).
function shell(log?: GridShell['appliedLog']): GridShell {
  return {
    table: 'RQ_RUN_RATE',
    title: '효율',
    keyCols: [{ name: '공정' }, { name: '양산' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'percent', digits: 2, int: false, min: 0, max: 1, blankZero: false },
    rows: 2,
    keys: ['k0', 'k1'],
    keyText: [
      ['DEMO-공정 A', 'DEMO-공정 A'],
      ['양산', '개발'],
    ],
    values: [
      [0.5, 0.6],
      [0.7, 0.8],
    ],
    texts: TEXTS,
    ...(log ? { appliedLog: log } : {}),
  }
}

const fullLabel = (store: GridStore) => (row: number) => [store.keyText(row, 0), store.keyText(row, 1)].join(' · ')

function drawer(store: GridStore, entries: DrawerEntry[], extra: Partial<Parameters<typeof ChangesDrawer>[0]> = {}) {
  return render(
    <ChangesDrawer
      texts={TEXTS}
      store={store}
      entries={entries}
      total={entries.length}
      rowLabel={fullLabel(store)}
      onGo={() => {}}
      onRevert={() => {}}
      onClose={() => {}}
      {...extra}
    />,
  )
}

const ENTRY: DrawerEntry = { row: 1, col: 1, before: 0.8, after: 0.9, bad: null, pending: false }

afterEach(() => {
  cleanup()
})

describe('서랍 칸 이름', () => {
  it('거름 표지는 첫 분류 칸 + 달(둘째 분류 칸을 잇지 않음), 칸 줄은 지금처럼 분류 칸 전부', () => {
    const store = new GridStore(shell())
    const view = drawer(store, [ENTRY], { cards: [{ kind: 'write', cells: [[1, 1]] }], filter: { row: 1, col: 1 } })
    expect(view.getByTestId('cg-drawer-filter').textContent).toContain('DEMO-공정 A · 202612')
    expect(view.getByTestId('cg-drawer-filter').textContent).not.toContain('개발')
    expect(view.container.querySelector('.cg-chg-where')?.textContent).toBe('DEMO-공정 A · 개발 · 202612')
  })

  it('첫 분류 칸이 비면 거름 표지는 줄 이름으로 물러선다', () => {
    const blank = shell()
    blank.keyText = [
      ['DEMO-공정 A', ''],
      ['양산', '개발'],
    ]
    const store = new GridStore(blank)
    const view = drawer(store, [ENTRY], { filter: { row: 1, col: 1 } })
    expect(view.getByTestId('cg-drawer-filter').textContent).toContain(' · 개발 · 202612')
  })

  it('「적용한 것」 칸 줄 — 같은 줄 글 · 같은 달 두 줄도 둘 다 서고 열쇠 겹침 경고가 없다', () => {
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {})
    const store = new GridStore(
      shell([
        {
          at: '10:05',
          cells: [
            ['DEMO-공정 A', '202612', 0.6, 0.65],
            ['DEMO-공정 A', '202612', 0.8, 0.85],
          ],
        },
      ]),
    )
    const view = drawer(store, [])
    const applied = view.getByTestId('cg-applied')
    fireEvent.click(applied.querySelector('.cg-card-toggle') as HTMLElement)
    expect([...applied.querySelectorAll('.cg-chg-where')].map((node) => node.textContent)).toEqual(['DEMO-공정 A · 202612', 'DEMO-공정 A · 202612'])
    expect(errors.mock.calls.filter((call) => String(call[0]).includes('same key'))).toHaveLength(0)
    errors.mockRestore()
  })

  it('이름 없는 카드(cells — 걸음을 지은 op 가 하나로 정해지지 않음)는 칸 수만', () => {
    const store = new GridStore(shell())
    const view = drawer(store, [ENTRY], { cards: [{ kind: 'cells', cells: [[1, 1]] }] })
    expect([...view.container.querySelectorAll('.cg-card-title')].map((node) => node.textContent)).toEqual(['1칸'])
  })
})

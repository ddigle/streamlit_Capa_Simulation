// Purpose: 시험 — 편집 표 줄의 짧은 이름(리드 L21 D8 · 장부 F39): 첫 「식별」 분류 칸(「구분」 으로 끝나는 칸은 건너뜀)을 서랍 거름 표지 · 상태 줄 · 칸 편집기 접근성 이름의 줄 이름이 함께 쓰고, 생산 계획 PKG PLAN 줄이 모두 「양산 · 달」 로 같아지지 않는다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'
import { ChangesDrawer, type DrawerEntry } from './GridToolbar.tsx'
import { idKeyIndex, isKindColumn, shortRowName } from './rowName.ts'

afterEach(() => cleanup())

const TEXTS = {
  changes: '적용 전 변경',
  'card.write': '고침 {n}칸',
  cardCells: '칸 보기',
  changesFilterClear: '거름 풀기',
}

// 생산 계획 PKG PLAN 꼴 — 분류 칸 양산구분(머리 글 「양산」) · 제품정보, 두 줄 다 양산(합성).
function plan(): GridShell {
  return {
    table: 'RQ_PKG_PLAN',
    title: 'PKG PLAN',
    keyCols: [{ name: '양산구분', label: '양산' }, { name: '제품정보' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 2,
    keys: ['양산\u001fDEMO-PKG-C', '양산\u001fDEMO-PKG-D'],
    keyText: [
      ['양산', '양산'],
      ['DEMO-PKG-C', 'DEMO-PKG-D'],
    ],
    values: [
      [10, 11],
      [20, 21],
    ],
    texts: TEXTS,
  }
}

describe('첫 식별 분류 칸', () => {
  it('이름이 「구분」 으로 끝나는 칸(양산구분 · 수율 구분 · WF 구분)을 건너뛰고, 모두 그러면 첫 칸', () => {
    expect(isKindColumn('양산구분')).toBe(true)
    expect(isKindColumn('수율 구분')).toBe(true)
    expect(isKindColumn('제품정보')).toBe(false)
    expect(idKeyIndex(['양산구분', '제품정보', 'Stack', 'CUSTOM'])).toBe(1)
    expect(idKeyIndex(['수율 구분', '제품정보'])).toBe(1)
    expect(idKeyIndex(['공정', '양산구분'])).toBe(0)
    expect(idKeyIndex(['양산구분', 'WF 구분'])).toBe(0)
    expect(idKeyIndex([])).toBe(-1)
  })

  it('PKG PLAN 줄의 짧은 이름은 제품정보 — 머리 글이 「양산」 이어도 원본 칸 이름으로 가른다', () => {
    const store = new GridStore(plan())
    expect([shortRowName(store, 0), shortRowName(store, 1)]).toEqual(['DEMO-PKG-C', 'DEMO-PKG-D'])
  })
})

describe('쓰는 자리', () => {
  it('서랍 거름 표지는 「DEMO-PKG-C · 202612」 — 줄마다 「양산 · 202612」 로 같아지지 않음', () => {
    const store = new GridStore(plan())
    const entry: DrawerEntry = { row: 0, col: 1, before: 11, after: 12, bad: null, pending: false }
    const view = render(
      <ChangesDrawer
        texts={TEXTS}
        store={store}
        entries={[entry]}
        total={1}
        rowLabel={(row) => [store.keyText(row, 0), store.keyText(row, 1)].join(' · ')}
        onGo={() => {}}
        onRevert={() => {}}
        onClose={() => {}}
        cards={[{ kind: 'write', cells: [[0, 1]] }]}
        filter={{ row: 0, col: 1 }}
      />,
    )
    const label = view.getByTestId('cg-drawer-filter').textContent ?? ''
    expect(label).toContain('DEMO-PKG-C · 202612')
    expect(label).not.toContain('양산 · 202612')
  })

  it('편집 표 상태 줄 줄 이름도 같은 짧은 이름 — 「PKG PLAN › DEMO-PKG-C · 202611」', () => {
    const store = new GridStore(plan())
    const view = render(<EditGrid store={store} label="PKG PLAN" height={300} />)
    expect(view.container.querySelector('.cg-status-where')?.textContent).toBe('PKG PLAN › DEMO-PKG-C · 202611')
  })

  it('칸 편집기(textarea) 접근성 이름의 줄 이름도 같은 짧은 이름 — 「PKG PLAN — DEMO-PKG-C · 202611」(장부 F39)', () => {
    const store = new GridStore(plan())
    const view = render(<EditGrid store={store} label="PKG PLAN" height={300} />)
    const name = view.container.querySelector('textarea')?.getAttribute('aria-label') ?? ''
    expect(name).toBe('PKG PLAN — DEMO-PKG-C · 202611')
    expect(name).not.toContain('양산 ·')
  })
})

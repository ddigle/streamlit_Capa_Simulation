// Purpose: 시험 — 편집 표 새 달 뼈대(grid-04 pendingCols)는 달 차례 자리에 선다(L17 X3): 조회기간 시작을 앞당긴 앞 달은 고정 칸 뒤에 끼우고 있던 값 칸을 그만큼 밀며, 뒤 달은 표 끝 그대로. newColumns.test 곁(편집 표 바닥 시험 자리는 다른 갈래 owns 라 이 갈래 owns 안에 둠).
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTransport } from '../../grid/demo/localTransport.ts'
import { OpSender } from '../../grid/history/sender.ts'
import { GridStore, type GridShell } from '../../grid/model/store.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'

const KEY_W = 104
const VALUE_W = 80

function shell(): GridShell {
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }],
    valueCols: ['202611', '202612', '202701'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 3,
    keys: ['DEMO-A', 'DEMO-B', 'DEMO-C'],
    keyText: [['DEMO-A', 'DEMO-B', 'DEMO-C']],
    values: [
      [1, 2, 3],
      [4, 5, 6],
      [7, 8, 9],
    ],
    texts: {},
  }
}

function grid(pendingCols: readonly string[] | undefined) {
  const store = new GridStore(shell())
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="데모" height={240} toolbar pendingCols={pendingCols} keyWidth={KEY_W} valueWidth={VALUE_W} widthHost={`demo_skel_place_${Math.random()}`} />)
  act(() => undefined)
  return view.container
}

const heads = (root: HTMLElement) => [...(root.querySelector('.cg-head') as HTMLElement).children] as HTMLElement[]
/** 그린 칸 폭(px — 머리 칸 style) — 분류 칸 · 값 칸 셋(칸 폭 책이 글에 맞춰 잰 값). */
const widthsOf = (root: HTMLElement) => heads(root).filter((node) => !node.classList.contains('cg-gap')).map((node) => parseFloat(node.style.width))
const groups = (root: HTMLElement) =>
  [...root.querySelectorAll<HTMLElement>('.cg-skeleton-head')].map((node) => [node.style.left, node.style.width, node.querySelectorAll('.cg-skeleton-cell').length])

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('새 달 뼈대 자리 — 달 차례(L17 X3)', () => {
  it('조회기간 시작을 앞당긴 앞 달 둘은 고정(분류) 칸 뒤에 끼우고 있던 값 칸을 그만큼 민다', () => {
    const root = grid(['202609', '202610'])
    const [key = 0, a = 0, b = 0, c = 0] = widthsOf(root)
    expect(groups(root)).toEqual([[`${key}px`, `${2 * VALUE_W}px`, 2]])
    // 머리 흐름 — 분류 칸 · 뼈대 자리 · 있던 값 칸 셋.
    const cells = heads(root)
    expect(cells.map((node) => (node.classList.contains('cg-gap') ? `gap:${node.style.width}` : node.textContent))).toEqual(['공정', `gap:${2 * VALUE_W}px`, '202611', '202612', '202701'])
    // 줄 흐름도 같은 자리를 비운다 — 값 칸 글은 그대로.
    const row = root.querySelector('.cg-row') as HTMLElement
    const rowCells = [...row.children] as HTMLElement[]
    expect(rowCells[1]?.classList.contains('cg-gap')).toBe(true)
    expect(rowCells[1]?.style.width).toBe(`${2 * VALUE_W}px`)
    expect(rowCells.filter((node) => !node.classList.contains('cg-gap')).map((node) => node.textContent)).toEqual(['DEMO-A', '1', '2', '3'])
    // 표 폭은 뼈대만큼 넓어진다.
    expect((root.querySelector('.cg-sizer') as HTMLElement).style.width).toBe(`${key + a + b + c + 2 * VALUE_W}px`)
    // 보이는 줄마다 뼈대 줄.
    expect(root.querySelectorAll('.cg-skeleton-row:not(.cg-skeleton-head)')).toHaveLength(3)
  })

  it('앞 달 · 뒤 달이 섞이면 무리 둘 — 앞은 고정 칸 뒤, 뒤는 표 끝(앞 무리만큼 밀린 끝)', () => {
    const root = grid(['202702', '202610'])
    const [key = 0, a = 0, b = 0, c = 0] = widthsOf(root)
    expect(groups(root)).toEqual([
      [`${key}px`, `${VALUE_W}px`, 1],
      [`${key + a + b + c + VALUE_W}px`, `${VALUE_W}px`, 1],
    ])
    expect(heads(root).filter((node) => node.classList.contains('cg-gap'))).toHaveLength(1)
    expect(root.querySelectorAll('.cg-skeleton-row:not(.cg-skeleton-head)')).toHaveLength(6)
  })

  it('뒤 달만이면 지금처럼 표 끝 — 흐름에 빈 자리 없음 · 뼈대가 없으면 꼴 그대로', () => {
    const root = grid(['202702'])
    const [key = 0, a = 0, b = 0, c = 0] = widthsOf(root)
    expect(groups(root)).toEqual([[`${key + a + b + c}px`, `${VALUE_W}px`, 1]])
    expect(root.querySelectorAll('.cg-gap')).toHaveLength(0)
    cleanup()
    const plain = grid(undefined)
    expect(plain.querySelector('[data-testid="cg-skeleton"]')).toBeNull()
    expect(plain.querySelectorAll('.cg-gap')).toHaveLength(0)
    expect((plain.querySelector('.cg-sizer') as HTMLElement).style.width).toBe(`${widthsOf(plain).reduce((sum, width) => sum + width, 0)}px`)
  })
})

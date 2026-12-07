// Purpose: 시험 — 편집 표 칸 작은 메뉴(grid-18 — EditGrid)가 열린 채 표 안 다른 칸을 누르면 닫히고, Esc 로도 닫히며 초점은 연 칸(표 입력 칸)으로(L17 X1 — 칸 pointerdown 의 preventDefault 로 메뉴 mousedown 바깥 듣기가 오지 않던 버그). cellMenu.test 곁(편집 표 바닥 파일은 a-follow 갈래 몫이라 이 갈래 owns 안에 둠).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTransport } from '../../grid/demo/localTransport.ts'
import { OpSender } from '../../grid/history/sender.ts'
import { GridStore, type GridShell } from '../../grid/model/store.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'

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
    texts: { cellMenu: '칸 메뉴', cellChanges: '이 칸 바뀐 것' },
  }
}

function setup() {
  const store = new GridStore(shell())
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="PKG PLAN" height={240} toolbar widthHost="demo_menu_close" />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { view, input }
}

const cellNode = (root: HTMLElement, r: number, c: number) => root.querySelector(`[id$="-r${r}-c${c}"]`) as HTMLElement
const menuOf = (root: HTMLElement) => root.querySelector('[role="menu"]')

/** 칸 오른쪽 누름 — 브라우저 차례 그대로(pointerdown 버튼 2 → contextmenu). */
function rightClick(node: HTMLElement) {
  fireEvent.pointerDown(node, { button: 2, buttons: 2, pointerId: 1, pointerType: 'mouse' })
  fireEvent.pointerUp(node, { button: 2, pointerId: 1, pointerType: 'mouse' })
  fireEvent.contextMenu(node, { button: 2 })
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('칸 작은 메뉴 닫힘(L17 X1)', () => {
  it('열린 채 표 안 다른 칸을 누르면(pointerdown) 닫히고 그 칸이 골라진다', () => {
    const { view, input } = setup()
    rightClick(cellNode(view.container, 2, 2))
    expect(menuOf(view.container)).toBeTruthy()
    const other = cellNode(view.container, 0, 1)
    fireEvent.pointerDown(other, { button: 0, buttons: 1, pointerId: 1, pointerType: 'mouse' })
    fireEvent.pointerUp(other, { button: 0, pointerId: 1, pointerType: 'mouse' })
    expect(menuOf(view.container)).toBeNull()
    expect(document.activeElement).toBe(input)
  })

  it('Esc 로 닫히고 초점은 연 칸(표 입력 칸)으로 — 초점이 표 입력 칸에 남아 있어도', () => {
    const { view, input } = setup()
    rightClick(cellNode(view.container, 1, 1))
    expect(menuOf(view.container)).toBeTruthy()
    // 오른쪽 누름의 pointerdown 이 표 입력 칸에 초점을 둔 갈래 — Esc 는 표 입력 칸이 받는다.
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(menuOf(view.container)).toBeNull()
    expect(document.activeElement).toBe(input)
    // 메뉴 안 초점의 Esc 도 그대로 닫는다.
    fireEvent.keyDown(input, { key: 'ContextMenu' })
    const menu = menuOf(view.container) as HTMLElement
    expect(menu).toBeTruthy()
    fireEvent.keyDown(document.activeElement ?? menu, { key: 'Escape' })
    expect(menuOf(view.container)).toBeNull()
    expect(document.activeElement).toBe(input)
  })

  it('표 밖을 누르면 닫히고 초점은 누른 곳 그대로(표로 끌어오지 않음)', () => {
    const { view } = setup()
    const outside = document.createElement('button')
    document.body.append(outside)
    try {
      rightClick(cellNode(view.container, 1, 2))
      expect(menuOf(view.container)).toBeTruthy()
      act(() => outside.focus())
      fireEvent.pointerDown(outside, { button: 0, pointerId: 1, pointerType: 'mouse' })
      expect(menuOf(view.container)).toBeNull()
      expect(document.activeElement).toBe(outside)
    } finally {
      outside.remove()
    }
  })
})

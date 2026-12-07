// Purpose: 시험 — 적용 되돌리기 표지(grid-09)가 칸 op 를 보낸 뒤 걷히는지(고침을 되돌려 이력이 비어도 막대 「되돌리기」 꺼짐 · 손잡이 안 부름)와 되돌리는 중 둘째 Ctrl+Z 가 조용한지.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const TEXTS = { undoEmpty: '되돌릴 편집이 없습니다', undo: '되돌리기', changesButton: '적용 전' }

function shell(applyUndo: boolean): GridShell {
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
      [19, 20],
    ],
    texts: TEXTS,
    applyUndo,
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 8; k += 1) await Promise.resolve()
  })
}

function setup(handler: () => Promise<boolean>) {
  const store = new GridStore(shell(true))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const onUndoApply = vi.fn<() => Promise<boolean>>(handler)
  const view = render(<EditGrid store={store} sender={sender} label="PKG PLAN" height={200} toolbar widthHost="demo_undo_stale" onUndoApply={onUndoApply} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, view, input, onUndoApply }
}

const note = (root: HTMLElement) => root.querySelector('.cg-status-note')?.textContent

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('적용 되돌리기 표지 — 칸 op 뒤 걷힘', () => {
  it('적용 뒤 칸을 고치고 되돌려 이력이 비면 「되돌리기」 는 꺼지고, Ctrl+Z 는 손잡이를 부르지 않고 지금처럼 한 마디', async () => {
    const { store, view, input, onUndoApply } = setup(async () => false)
    const button = () => view.getByRole('button', { name: '되돌리기', hidden: true })
    expect(button().getAttribute('aria-disabled')).toBe('false')
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '30' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(store.isDirty(0, 0)).toBe(false)
    expect(button().getAttribute('aria-disabled')).toBe('true')
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(onUndoApply).not.toHaveBeenCalled()
    expect(note(view.container)).toBe('되돌릴 편집이 없습니다')
  })

  it('기준 정보 꼴 — 같은 편집 표에 적용 뒤 새 껍데기(replaceShell · sender.reset)가 오면 그때 판을 다시 잡아 표지가 산다', async () => {
    const store = new GridStore(shell(false))
    const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const onUndoApply = vi.fn<() => Promise<boolean>>(async () => true)
    const view = render(<EditGrid store={store} sender={sender} label="효율" height={200} toolbar widthHost="demo_undo_ref" onUndoApply={onUndoApply} />)
    const input = view.container.querySelector('textarea') as HTMLTextAreaElement
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '30' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    // 「변경사항 적용」 답 — 같은 꼴 양식이라 껍데기만 갈아 끼우고 판을 서버 판으로(reference_data grids.applied).
    act(() => {
      store.replaceShell(shell(true))
      sender.reset({ rev: 7, gen: 'g2', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    })
    await settle()
    const button = view.getByRole('button', { name: '되돌리기', hidden: true })
    expect(button.getAttribute('aria-disabled')).toBe('false')
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(onUndoApply).toHaveBeenCalledTimes(1)
  })

  it('되돌리는 답을 기다리는 동안의 둘째 Ctrl+Z 는 손잡이를 다시 부르지 않고 「되돌릴 편집이 없습니다」 도 띄우지 않는다', async () => {
    let finish: (done: boolean) => void = () => undefined
    const { view, input, onUndoApply } = setup(
      () =>
        new Promise<boolean>((resolve) => {
          finish = resolve
        }),
    )
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(onUndoApply).toHaveBeenCalledTimes(1)
    expect(note(view.container)).not.toBe('되돌릴 편집이 없습니다')
    await act(async () => finish(true))
    await settle()
  })
})

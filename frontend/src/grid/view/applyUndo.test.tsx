// Purpose: 적용 되돌리기(grid-09 apply-undo (가)) 화면 몫 — 적용한 바로 뒤(서버 껍데기 applyUndo) 빈 이력의 Ctrl+Z · 막대 「되돌리기」 는 화면 손잡이를 부르고 칸이 앞 값으로, 거절이면 「되돌릴 편집이 없습니다」, 표지가 없으면 지금처럼 한 마디.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const TEXTS = { undoEmpty: '되돌릴 편집이 없습니다', undo: '되돌리기', changesButton: '적용 전' }

function shell(values: number[], applyUndo: boolean): GridShell {
  return {
    table: 'RQ_PKG_PLAN',
    title: 'PKG PLAN',
    keyCols: [{ name: '제품' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 1,
    keys: ['DEMO-PKG-A'],
    keyText: [['DEMO-PKG-A']],
    values: [values],
    texts: TEXTS,
    applyUndo,
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

function setup(applyUndo: boolean, onUndoApply?: (store: GridStore) => Promise<boolean>) {
  // 적용 뒤 양식 — 적용한 값(17 · 18).
  const store = new GridStore(shell([17, 18], applyUndo))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const handler = onUndoApply ? vi.fn<() => Promise<boolean>>(() => onUndoApply(store)) : undefined
  const view = render(<EditGrid store={store} sender={sender} label="PKG PLAN" height={200} toolbar widthHost="demo_undo" onUndoApply={handler} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, view, input, handler }
}

const note = (root: HTMLElement) => root.querySelector('.cg-status-note')?.textContent

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('적용 되돌리기 — 화면 몫', () => {
  it('적용 뒤 Ctrl+Z 는 화면 손잡이를 부르고 칸이 앞 값(서버가 준 새 양식)으로', async () => {
    const { store, view, input, handler } = setup(true, async (held) => {
      held.replaceShell(shell([10, 11], false))
      return true
    })
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(handler).toHaveBeenCalledTimes(1)
    expect(store.value(0, 0)).toBe(10)
    expect(view.container.querySelector('[id$="-r0-c1"]')?.textContent).toBe('10')
    // 한 번뿐 — 표지가 걷혀 다음 Ctrl+Z 는 지금처럼 한 마디.
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(handler).toHaveBeenCalledTimes(1)
    expect(note(view.container)).toBe('되돌릴 편집이 없습니다')
  })

  it('막대 「되돌리기」 도 같은 길 — 표지가 있으면 켜진 꼴', async () => {
    const { view, handler } = setup(true, async () => true)
    const button = view.getByRole('button', { name: '되돌리기', hidden: true })
    expect(button.getAttribute('aria-disabled')).toBe('false')
    fireEvent.click(button, { detail: 1 })
    await settle()
    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('서버가 거절하면(칸을 고친 뒤 · 다른 적용이 낌) 「되돌릴 편집이 없습니다」', async () => {
    const { view, input, handler } = setup(true, async () => false)
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(handler).toHaveBeenCalledTimes(1)
    expect(note(view.container)).toBe('되돌릴 편집이 없습니다')
  })

  it('표지가 없으면 손잡이를 부르지 않는다(지금 거동 그대로)', async () => {
    const { view, input, handler } = setup(false, async () => true)
    fireEvent.keyDown(input, { key: 'z', code: 'KeyZ', ctrlKey: true })
    await settle()
    expect(handler).not.toHaveBeenCalled()
    expect(note(view.container)).toBe('되돌릴 편집이 없습니다')
  })
})

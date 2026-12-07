// Purpose: 막대 「틀린 값 모두 표시」(grid-14 show-invalid (가)) — 범위 밖 칸 목록을 실은 표에만 단추(aria-pressed), 켜면 두 칸 칠 · 상태 줄 「범위 밖 2칸」, 한 칸을 범위 안으로 고치면 걷힘 · 「1칸」, 끄면 모두 걷힘, 고칠 칸 셈에 들지 않음.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const TEXTS = { changesButton: '적용 전', changes: '적용 전 변경', showInvalid: '틀린 값 모두 표시', outOfRangeCount: '범위 밖 {n}칸', errorCount: '고칠 칸 {n}' }

function shell(withList: boolean): GridShell {
  return {
    table: 'RQ_RUN_RATE',
    title: '효율',
    keyCols: [{ name: '공정' }, { name: '양산' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'percent', digits: 2, int: false, min: 0, max: 1, blankZero: false },
    rows: 3,
    keys: ['DEMO-공정 A\u001f양산', 'DEMO-공정 B\u001f양산', 'DEMO-공정 C\u001f양산'],
    keyText: [['DEMO-공정 A', 'DEMO-공정 B', 'DEMO-공정 C'], ['양산', '양산', '양산']],
    values: [
      [1.04, 0.9],
      [1.2, 0.8],
      [0.95, 0.85],
    ],
    texts: TEXTS,
    ...(withList ? { outOfRange: [[0, 0], [1, 0]] as [number, number][] } : {}),
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 5; k += 1) await Promise.resolve()
  })
}

function setup(withList = true) {
  const store = new GridStore(shell(withList))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="효율" height={240} toolbar widthHost="demo_out" />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, view, input }
}

const painted = (root: HTMLElement) => [...root.querySelectorAll('.cg-cell.is-out')].map((cell) => cell.id.replace(/^.*-r/, 'r'))

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('틀린 값 모두 표시', () => {
  it('켜면 두 칸 칠 · 상태 줄 「범위 밖 2칸」, 한 칸을 90% 로 고치면 걷힘 · 「1칸」, 끄면 모두 걷힘', async () => {
    const { view, input, store } = setup()
    const button = view.getByRole('button', { name: '틀린 값 모두 표시', hidden: true })
    expect(button.getAttribute('aria-pressed')).toBe('false')
    expect(button.getAttribute('title')).toBe('틀린 값 모두 표시')
    // 꺼진 채 — 첫 화면 칸 꼴 그대로.
    expect(painted(view.container)).toEqual([])
    fireEvent.click(button, { detail: 1 })
    expect(button.getAttribute('aria-pressed')).toBe('true')
    expect(painted(view.container)).toEqual(['r0-c2', 'r1-c2'])
    expect(view.getByTestId('cg-status-out').textContent).toBe('범위 밖 2칸')
    // 고칠 칸 셈 밖(보기만).
    expect(store.counts().errors).toBe(0)
    fireEvent.input(input, { target: { value: '90%' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(painted(view.container)).toEqual(['r1-c2'])
    expect(view.getByTestId('cg-status-out').textContent).toBe('범위 밖 1칸')
    fireEvent.click(button, { detail: 1 })
    expect(painted(view.container)).toEqual([])
    expect(view.queryByTestId('cg-status-out')).toBeNull()
  })

  it('범위 밖 칸 목록을 싣지 않는 표(범위 규칙이 없는 표 · 수율)에는 단추가 없다', () => {
    const { view } = setup(false)
    expect(view.queryByRole('button', { name: '틀린 값 모두 표시', hidden: true })).toBeNull()
    const names = [...view.getByTestId('cg-toolbar').querySelectorAll('button')].map((node) => node.getAttribute('aria-label') ?? node.textContent)
    expect(names).not.toContain('틀린 값 모두 표시')
  })

  it('막대 차례 — 칸 폭 맞춤 뒤 · 「적용 전 (n)」 앞', () => {
    const { view } = setup()
    const names = [...view.getByTestId('cg-toolbar').querySelectorAll('button')].map((node) => node.getAttribute('aria-label') ?? node.textContent)
    const at = names.indexOf('틀린 값 모두 표시')
    expect(names[at - 1]).toBe('칸 폭 맞춤')
    expect(names[at + 1]).toBe('적용 전 (0)')
  })
})

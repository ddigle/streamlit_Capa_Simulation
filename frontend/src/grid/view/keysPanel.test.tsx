// Purpose: 표 도구 막대 「단축키」 단추 — 누를 때만 판이 서고 판 줄 수 = 등록부 범용 갈래 줄 수(하는 일 글은 서버 글 표), Esc 로 닫히면 초점은 단추로, 「?」 는 칸 편집을 연다(판 열리지 않음).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { panelRows } from '../core/keys.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const KEY_TEXTS = Object.fromEntries(panelRows('generic').map((row) => [`keyDo.${row.id}`, `DEMO ${row.id}`]))
const TEXTS = { toolbar: '데모 표 도구', changesButton: '적용 전', keys: '단축키', keysTitle: '단축키', ...KEY_TEXTS }

function shell(rows: number): GridShell {
  const valueCols = ['202701', '202702']
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows,
    keys: Array.from({ length: rows }, (_, r) => `DEMO_P${r}`),
    keyText: [Array.from({ length: rows }, (_, r) => `DEMO_P${r}`)],
    values: Array.from({ length: rows }, (_row, r) => valueCols.map((_col, c) => r * 10 + c)),
    texts: TEXTS,
  }
}

function setup(toolbar = true) {
  const store = new GridStore(shell(4))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="데모 표" height={240} toolbar={toolbar} widthHost="demo_keys" />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { view, input }
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('「단축키」 판', () => {
  it('막대 단추(이름 풍선 · aria)를 누를 때만 판이 서고, 줄 수 = 범용 갈래 줄 수 · 줄 글 = 서버 글 표', () => {
    const { view } = setup()
    const button = view.getByRole('button', { name: '단축키', hidden: true })
    expect(button.getAttribute('title')).toBe('단축키')
    expect(view.queryByTestId('cg-keys')).toBeNull()
    fireEvent.click(button)
    const panel = view.getByTestId('cg-keys')
    expect(button.getAttribute('aria-expanded')).toBe('true')
    const rows = panel.querySelectorAll('tr[data-key-row]')
    expect(rows).toHaveLength(panelRows('generic').length)
    expect(rows[0]?.querySelector('td')?.textContent).toBe(`DEMO ${panelRows('generic')[0]?.id}`)
    // 다시 실행 줄은 두 키(Ctrl+Y · Ctrl+Shift+Z)를 한 줄에.
    const redo = panel.querySelector('tr[data-key-row="redo"]')
    expect([...(redo?.querySelectorAll('kbd') ?? [])].map((node) => node.textContent)).toEqual(['Ctrl+Y', 'Ctrl+Shift+Z'])
  })

  it('Esc 로 닫히면 초점은 단추로, 바깥을 누르면 닫힌다', () => {
    const { view } = setup()
    const button = view.getByRole('button', { name: '단축키', hidden: true })
    fireEvent.click(button)
    act(() => (view.getByTestId('cg-keys') as HTMLElement).focus())
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(view.queryByTestId('cg-keys')).toBeNull()
    expect(document.activeElement).toBe(button)
    fireEvent.click(button)
    fireEvent.mouseDown(document.body)
    expect(view.queryByTestId('cg-keys')).toBeNull()
  })

  it('「?」 는 지금처럼 칸에 들어간다 — 칸 편집이 열리고 판은 서지 않는다', () => {
    const { view, input } = setup()
    fireEvent.keyDown(input, { key: '?', shiftKey: true })
    fireEvent.input(input, { target: { value: '?' } })
    expect(input.className).toContain('is-editing')
    expect(input.value).toBe('?')
    expect(view.queryByTestId('cg-keys')).toBeNull()
  })

  it('막대를 끈 표(로컬 · 막대 없는 표)에는 단추가 없다', () => {
    const { view } = setup(false)
    expect(view.queryByRole('button', { name: '단축키', hidden: true })).toBeNull()
  })
})

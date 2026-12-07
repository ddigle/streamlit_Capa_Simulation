// Purpose: 고친 줄 표지(grid-07 row-mark (가)) — 칸 하나 고치면 그 줄 보이는 첫 칸에 막대, 한 줄 두 칸 가운데 하나만 되돌리면 남고 모두 되돌리면 걷힘, 첫 칸은 고정이라 가로로 굴려도 그 칸, 로컬 · editorLook 표에는 없음 · CSS 규칙(::after · 토큰 · editorLook 걷음).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/grid.css`, 'utf8')

function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

function shell(): GridShell {
  const valueCols = ['202611', '202612', '202701', '202702', '202703', '202704', '202705', '202706', '202707', '202708', '202709', '202710']
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }, { name: '양산구분' }],
    valueCols,
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 4,
    keys: ['DEMO-공정 A\u001f양산', 'DEMO-공정 B\u001f양산', 'DEMO-공정 C\u001f양산', 'DEMO-공정 D\u001f양산'],
    keyText: [['DEMO-공정 A', 'DEMO-공정 B', 'DEMO-공정 C', 'DEMO-공정 D'], ['양산', '양산', '양산', '양산']],
    values: Array.from({ length: 4 }, (_row, r) => valueCols.map((_col, c) => r * 10 + c)),
    texts: { changesButton: '적용 전', changes: '적용 전 변경' },
  }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 5; k += 1) await Promise.resolve()
  })
}

function setup(extra: Record<string, unknown> = {}) {
  const store = new GridStore(shell())
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="데모" height={300} toolbar widthHost="demo_mark" {...extra} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  act(() => input.focus())
  return { store, view, input }
}

const marks = (root: HTMLElement) => [...root.querySelectorAll('.cg-cell.has-row-mark')].map((cell) => cell.id.replace(/^.*-r/, 'r'))

function write(input: HTMLTextAreaElement, value: string) {
  fireEvent.input(input, { target: { value } })
  fireEvent.keyDown(input, { key: 'Enter' })
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('고친 줄 표지', () => {
  it('칸 하나를 고치면 그 줄 첫 칸(고정 · 분류 칸)에 표지, 한 칸만 되돌리면 남고 모두 되돌리면 걷힘', async () => {
    const { view, input } = setup()
    expect(marks(view.container)).toEqual([])
    write(input, '7')
    await settle()
    // Enter 확정은 아래 줄로 — 위로 와서 오른쪽 칸도 고친다.
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    write(input, '8')
    await settle()
    expect(marks(view.container)).toEqual(['r0-c0'])
    const first = view.container.querySelector('.cg-cell.has-row-mark') as HTMLElement
    expect(first.className).toContain('cg-frozen')
    expect(first.className).toContain('cg-key')
    fireEvent.click(view.getByRole('button', { name: '적용 전 (2)', hidden: true }), { detail: 1 })
    const drawer = view.getByTestId('cg-drawer')
    fireEvent.click(drawer.querySelector('.cg-chg-x') as HTMLElement)
    expect(marks(view.container)).toEqual(['r0-c0'])
    fireEvent.click(view.getByTestId('cg-drawer').querySelector('.cg-chg-x') as HTMLElement)
    expect(marks(view.container)).toEqual([])
  })

  it('가로로 끝까지 굴려도 표지는 첫 칸(고정 칸)에 남는다', async () => {
    const { view, input } = setup()
    fireEvent.keyDown(input, { key: 'End' })
    write(input, '9')
    await settle()
    const scroll = view.container.querySelector('.cg-scroll') as HTMLElement
    scroll.scrollLeft = 5000
    fireEvent.scroll(scroll)
    await settle()
    expect(marks(view.container)).toEqual(['r0-c0'])
  })

  it('첫 칸을 감추면 보이는 첫 칸에 선다', async () => {
    const { view, input } = setup({ hiddenCols: [0] })
    write(input, '5')
    await settle()
    expect(marks(view.container)).toEqual(['r0-c1'])
  })

  it('로컬 · editorLook 표(glide 꼴)에는 표지가 없다', async () => {
    const { view, input } = setup({ editorLook: 'partial', toolbar: false })
    write(input, '5')
    await settle()
    expect(view.container.querySelectorAll('.cg-cell.is-dirty').length).toBeGreaterThan(0)
    expect(marks(view.container)).toEqual([])
  })

  it('CSS — 막대는 세모(::before)와 다른 ::after · 토큰 --capa-grid-changed-mark · 폭 3px · 높이 60% · editorLook 표에서 걷음', () => {
    const bar = rule(CSS, '.cg-cell.has-row-mark::after')
    expect(bar['background-image']).toBe('linear-gradient(var(--capa-grid-changed-mark), var(--capa-grid-changed-mark))')
    expect(bar['background-size']).toBe('3px 60%')
    expect(bar['background-position']).toBe('left center')
    expect(rule(CSS, '.cg-cell.is-dirty::before')['border-color']).toContain('var(--capa-grid-changed-mark)')
    expect(rule(CSS, '.cg-cell.has-row-mark::before')).toEqual({})
    expect(rule(CSS, '.cg-root.is-editor-look .cg-cell.has-row-mark::after')['content']).toBe('none')
    // 줄 칠 없음 — 표지는 첫 칸 막대뿐.
    expect(CSS).not.toMatch(/\.cg-row\.has-dirty/)
  })
})

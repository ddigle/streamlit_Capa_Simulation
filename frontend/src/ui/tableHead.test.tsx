// Purpose: 표 머리 줄 = 본문 줄(views-02) — 범용 편집 그리드(막대) 머리 30 · 첫 줄 30 아래, glide 꼴 · 막대 없는 바닥 표 32 그대로, 줄 높이를 준 읽기 표(DataTable rowPx — Qual 결과 30) 머리 = rowPx, 기본 읽기 표 32 그대로.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { LocalTransport } from '../grid/demo/localTransport.ts'
import { OpSender } from '../grid/history/sender.ts'
import { GridStore, type GridShell } from '../grid/model/store.ts'
import { EditGrid } from '../grid/view/EditGrid.tsx'
import { DataTable } from './DataTable.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const SCREENS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/'))}/styles/screens.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function rule(css: string, selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

const TABLE: TableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'text', align: 'left' },
    { name: '값', label: '값', kind: 'number', align: 'right' },
  ],
  rows: [
    [
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
      { value: 1, text: '1' },
    ],
  ],
  height: 'content',
}

function shell(): GridShell {
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '공정' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 3,
    keys: ['A', 'B', 'C'],
    keyText: [['A', 'B', 'C']],
    values: [
      [1, 2],
      [3, 4],
      [5, 6],
    ],
    texts: {},
  }
}

function grid(extra: Record<string, unknown>) {
  const store = new GridStore(shell())
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<EditGrid store={store} sender={sender} label="데모" height={240} widthHost="demo_head" {...extra} />)
  act(() => undefined)
  const head = view.container.querySelector('.cg-head') as HTMLElement
  const rows = [...view.container.querySelectorAll('.cg-row')] as HTMLElement[]
  return { head: head.style.height, var: head.style.getPropertyValue('--cg-head-h'), tops: rows.slice(0, 2).map((row) => row.style.top) }
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('표 머리 줄 = 본문 줄', () => {
  it('범용 편집 그리드(막대 — 생산 계획 · 기준 정보) 머리 32 → 30, 본문 첫 줄은 30 아래에서 30 간격', () => {
    expect(grid({ toolbar: true })).toEqual({ head: '30px', var: '30px', tops: ['30px', '60px'] })
  })

  it('glide 꼴 표 · 막대 없는 바닥 표는 머리 32 그대로', () => {
    expect(grid({ toolbar: false }).head).toBe('32px')
    expect(grid({ editorLook: 'partial' }).head).toBe('32px')
  })

  it('줄 높이를 준 읽기 표(rowPx 30 — Qual 결과 표) 머리 = rowPx, 기본 읽기 표 머리 32 그대로', () => {
    const view = render(<DataTable screen="s" name="q" table={TABLE} csv={null} rowPx={30} />)
    const root = view.getByTestId('table-q')
    expect(root.hasAttribute('data-row-px')).toBe(true)
    expect(root.style.getPropertyValue('--capa-table-row')).toBe('30px')
    expect(rule(SCREENS, '.capa-table[data-row-px] thead th').height).toBe('var(--capa-table-row)')
    cleanup()
    const plain = render(<DataTable screen="s" name="p" table={TABLE} csv={null} />)
    expect(plain.getByTestId('table-p').hasAttribute('data-row-px')).toBe(false)
    expect(rule(SCREENS, '.capa-table thead th').height).toBe('32px')
  })
})

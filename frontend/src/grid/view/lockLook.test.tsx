// Purpose: 못 고치는 칸 꼴 한 벌(grid-30 lock-cell-look (가)) — 편집 표 분류 칸 · 설비 마스터 잠긴 칸 · editorLook 열쇠 칸 · 로컬 표 잠긴 칸 · Space 층 목록 잠긴 칸이 같은 칠 토큰, 잠긴 값 칸 글은 흐리고 커서 not-allowed, 분류 칸 글은 보통, 흐린 칸은 칠 없음, 표 전체 잠김은 지금 꼴.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTable } from '../model/local.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { EditGrid } from './EditGrid.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/grid/view/'))
const read = (path: string): string => fs.readFileSync(`${repoRoot}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
const GRID = read('frontend/src/grid/view/grid.css')
const MASTER = read('frontend/src/screens/available_equipment_status/master.css')
const SPACE = read('frontend/src/screens/space_status/space_status.css')

function decls(css: string, selector: string): Record<string, string> {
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

const FILL = 'var(--capa-grid-lock-fill)'
const fillOf = (d: Record<string, string>) => d['background-color'] ?? d['background']

afterEach(() => cleanup())

describe('못 고치는 칸 꼴 한 벌', () => {
  it('칠은 한 토큰 — 편집 표 분류 칸 · editorLook 열쇠 칸 · 잠긴 값 칸 · 설비 마스터 잠긴 칸 · Space 층 목록 잠긴 칸', () => {
    expect(fillOf(decls(GRID, '.cg-cell.cg-key'))).toBe(FILL)
    expect(fillOf(decls(GRID, '.cg-root.is-editor-look:not(.is-readonly) .cg-cell.cg-key'))).toBe(FILL)
    expect(fillOf(decls(GRID, '.cg-root:not(.is-readonly) .cg-cell.is-locked'))).toBe(FILL)
    expect(fillOf(decls(MASTER, '.eqm-grid-table td[data-locked]'))).toBe(FILL)
    expect(fillOf(decls(SPACE, '.st-widgets .st-data-editor td[data-locked]'))).toBe(FILL)
  })

  it('잠긴 값 칸 글은 --capa-text-muted · 커서 not-allowed, 분류(열쇠) 칸 글은 보통(흐림 규칙 없음)', () => {
    for (const d of [decls(GRID, '.cg-root:not(.is-readonly) .cg-cell.is-locked'), decls(SPACE, '.st-widgets .st-data-editor td[data-locked]')]) {
      expect(d['color']).toBe('var(--capa-text-muted)')
      expect(d['cursor']).toBe('not-allowed')
    }
    expect(decls(GRID, '.cg-cell.cg-key')['color']).toBeUndefined()
    expect(decls(GRID, '.cg-root.is-editor-partial .cg-cell.cg-key')['color']).toBeUndefined()
    expect(decls(GRID, '.cg-root.is-editor-look:not(.is-readonly) .cg-cell.cg-key')['color']).toBeUndefined()
  })

  it('흐린 칸(fadedCols)은 칠 없음 · 표 전체 잠김(읽기 전용)의 열쇠 칸은 지금 페이지 바탕 그대로', () => {
    expect(fillOf(decls(GRID, '.cg-root.is-editor-look .cg-cell.is-faded'))).toBeUndefined()
    expect(decls(GRID, '.cg-root.is-editor-look .cg-cell.cg-key')['background-color']).toBe('var(--capa-surface-page)')
  })

  it('로컬 편집 표 locked 칸에 is-locked, 흐린 칸에는 없음 · 읽기 전용 표는 root 표지(is-readonly)로 꼴이 걷힘', () => {
    const table = new LocalTable({
      table: 'DEMO_LOCAL',
      title: '데모',
      columns: [
        { name: '설비명', fmt: { kind: 'text' }, locked: true },
        { name: '비고', fmt: { kind: 'text' }, faded: true },
        { name: '대수', fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false } },
      ],
      rows: [
        ['DEMO-설비 A', '', 1],
        ['DEMO-설비 B', '', 2],
      ],
    } as never)
    const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{}} />)
    const row = view.container.querySelector('.cg-row') as HTMLElement
    const cells = [...row.querySelectorAll('.cg-cell')]
    expect(cells[0]?.className).toContain('is-locked')
    expect(cells[1]?.className).not.toContain('is-locked')
    expect(cells[1]?.className).toContain('is-faded')
    expect(cells[2]?.className).not.toContain('is-locked')
    cleanup()
    const ro = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{}} readOnly />)
    expect((ro.container.querySelector('.cg-root') as HTMLElement).className).toContain('is-readonly')
  })

  it('범용 편집 그리드 잠긴 값 칸(lockedCols)에도 같은 표지', () => {
    const shell: GridShell = {
      table: 'RQ_DEMO',
      title: '데모',
      keyCols: [{ name: '공정' }],
      valueCols: ['202611', '202612'],
      fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
      lockedCols: [true, false],
      rows: 1,
      keys: ['A'],
      keyText: [['A']],
      values: [[1, 2]],
      texts: {},
    }
    const store = new GridStore(shell)
    const sender = new OpSender(store, new LocalTransport(shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const view = render(<EditGrid store={store} sender={sender} label="데모" height={200} toolbar widthHost="demo_lock" />)
    act(() => undefined)
    const cells = [...(view.container.querySelector('.cg-row') as HTMLElement).querySelectorAll('.cg-cell')]
    expect(cells.map((cell) => cell.className.includes('is-locked'))).toEqual([false, true, false])
  })
})

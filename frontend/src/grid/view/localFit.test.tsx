// Purpose: 로컬 편집 꾸러미 꼴 표(EditGrid local · glide 꼴)도 창 끝 맞춤(fitHeight)을 받는지 본다 — 상한 표는 맞춘 높이를 상한으로(줄이 적으면 내용 높이), 못박은 표는 맞춘 높이로 못박음(보드 답 D3-FIT 줄 2 · 3).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTable } from '../model/local.ts'
import { EditGrid, type LocalGridOptions } from './EditGrid.tsx'

const COLUMNS = [
  { name: '공정', fmt: { kind: 'text' } },
  { name: '비고', fmt: { kind: 'text' } },
] as const

function heightOf(rows: number, options: Partial<LocalGridOptions> = {}, fit = true): string {
  const table = new LocalTable({ table: 'DEMO_FIT', title: '데모', columns: COLUMNS, rows: Array.from({ length: rows }, (_row, r) => [`DEMO-P${r}`, '']) })
  const local: LocalGridOptions = { dynamic: true, onAddRow: () => table.addRow(), onDeleteRows: (picked) => table.deleteRows(picked), name: 'demo_fit', ...options }
  const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={local} fitHeight={fit} />)
  return (view.container.querySelector('.cg-scroll') as HTMLElement).style.height
}

afterEach(() => cleanup())

// 화면 칸 밖(시험 문서)의 맞춘 높이 — 창 높이 − 위 끝(0) − 24.
const FIT = () => `${Math.max(window.innerHeight - 24, 360)}px`

describe('로컬 편집 표 창 끝 맞춤', () => {
  it('줄이 많은 상한 표는 350 대신 창 끝까지', () => {
    expect(heightOf(60, {}, false)).toBe('350px')
    expect(heightOf(60)).toBe(FIT())
  })

  it('줄이 적으면 내용 높이 그대로(빈 줄을 채우지 않음)', () => {
    expect(heightOf(3)).toBe(`${31 * 5 + 2}px`)
  })

  it('높이를 못박은 표(지금 height=)는 맞춘 높이로 못박는다', () => {
    expect(heightOf(2, { fixedHeight: 420 }, false)).toBe('420px')
    expect(heightOf(2, { fixedHeight: 420 })).toBe(FIT())
  })
})

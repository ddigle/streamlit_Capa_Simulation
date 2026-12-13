// Purpose: 공용 읽기 표(DataTable) 머리 줄 페이지 붙임 — pageHead 를 켠 내용 높이 표만 머리 줄이 탭 줄 밑에 붙고(Static Capa 두 표 — 보드 답 D3-FIT 줄 3), 높이 상한 표 · 켜지 않은 표는 지금처럼 제 그릇 안에서 붙는지 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

afterEach(() => cleanup())

function block(height: TableBlock['height']): TableBlock {
  return {
    columns: [
      { name: 'month', label: '년월' },
      { name: 'process', label: '공정' },
    ],
    rows: [[{ value: '26.12', text: '26.12' }, { value: 'DEMO 공정 A', text: 'DEMO 공정 A' }]],
    height,
  } as unknown as TableBlock
}

function box(height: TableBlock['height'], pageHead?: boolean): HTMLElement {
  const view = render(<DataTable screen="static_capa" name="demo" table={block(height)} label="데모" {...(pageHead ? { pageHead } : {})} />)
  return view.container.querySelector('.capa-table-scroll') as HTMLElement
}

describe('읽기 표 머리 줄 페이지 붙임', () => {
  it('pageHead 를 켠 내용 높이 표는 그릇 · 머리 줄 표지를 단다', () => {
    const element = box('content', true)
    expect(element.classList.contains('capa-pagehead-box')).toBe(true)
    expect(element.querySelector('thead')?.classList.contains('capa-pagehead-row')).toBe(true)
  })

  it('높이 상한 표 · 켜지 않은 표는 표지가 없다(제 그릇 안 붙박음 그대로)', () => {
    expect(box(300, true).classList.contains('capa-pagehead-box')).toBe(false)
    cleanup()
    expect(box('content').classList.contains('capa-pagehead-box')).toBe(false)
  })

  it('Static Capa 두 표가 켠다', () => {
    expect(fs.readFileSync(`${src}/screens/static_capa/index.tsx`, 'utf8')).toMatch(/<DataTable[\s\S]*?\n\s+pageHead\n\s+\/>/)
  })
})

// Purpose: 공용 읽기 표(DataTable) 머리 줄 페이지 붙임 — pageHead 를 켠 내용 높이 표만 머리 줄이 탭 줄 밑에 붙고 굴림 거리 · 머리 높이를 재며(Static Capa 두 표 — 보드 답 D3-FIT 줄 3 · Admin 원천 품질 — MA-FIT 줄 9), 높이 상한 표 · 켜지 않은 표는 재지 않고 지금처럼 제 그릇 안에서 붙는지 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'
import { PAGEHEAD_HEAD, PAGEHEAD_TRAVEL } from './pageHead.ts'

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
    expect(element.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
    expect(element.style.getPropertyValue(PAGEHEAD_HEAD)).not.toBe('')
  })

  it('높이 상한 표 · 켜지 않은 표는 표지가 없다(제 그릇 안 붙박음 그대로)', () => {
    const capped = box(300, true)
    expect(capped.classList.contains('capa-pagehead-box')).toBe(false)
    expect(capped.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('')
    cleanup()
    const plain = box('content')
    expect(plain.classList.contains('capa-pagehead-box')).toBe(false)
    // 켜지 않은 표는 굴림 거리 · 머리 높이를 재지도 적지도 않는다(b973ac98b).
    expect(plain.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('')
    expect(plain.style.getPropertyValue(PAGEHEAD_HEAD)).toBe('')
  })

  it('Static Capa 두 표 · Admin 원천 품질(내용 높이)이 켠다', () => {
    expect(fs.readFileSync(`${src}/screens/static_capa/index.tsx`, 'utf8')).toMatch(/<DataTable[\s\S]*?\n\s+pageHead\n\s+\/>/)
    const admin = fs.readFileSync(`${src}/screens/admin_area/tabs.tsx`, 'utf8')
    expect(admin).toContain("const shaped = toTable(table, 'content')")
    expect(admin).toContain('<DataTable screen={SCREEN} name="source_quality" table={shaped} label="원천 품질" pageHead />')
  })
})

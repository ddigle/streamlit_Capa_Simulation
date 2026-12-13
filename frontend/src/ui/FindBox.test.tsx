// Purpose: 시험 — 표 찾기 상자(FindBox)가 지금 glide 찾기 꼴(표 오른쪽 위에 뜬 상자 · 입력 · ↑ ↓ × · 아랫줄 안내 · 결과 글)로 읽기 표와 로컬 편집 표에 함께 선다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { LocalTable } from '../grid/model/local.ts'
import { EditGrid } from '../grid/view/EditGrid.tsx'
import { DataTable } from './DataTable.tsx'
import { FIND_TEXT } from './FindBox.tsx'

const TABLE: TableBlock = {
  columns: [
    { name: '이름', label: '이름', kind: 'text', align: 'left' },
    { name: '수', label: '수', kind: 'number', align: 'right' },
  ],
  rows: [
    [
      { value: 'DEMO 가', text: 'DEMO 가' },
      { value: 3, text: '3' },
    ],
    [
      { value: 'DEMO 나', text: 'DEMO 나' },
      { value: 1, text: '1' },
    ],
  ],
  height: 'content',
}

afterEach(() => cleanup())

describe('찾기 상자(지금 glide gdg-search-bar 꼴)', () => {
  it('읽기 표 — 찾기 단추가 막대 밖 표 위 상자를 열고(안내 글 · ↑ ↓ 잠김), 친 뒤 「n results」, × · Esc 로 닫으며 찾기 단추는 여닫는다', () => {
    const view = render(<DataTable screen="s" name="find" table={TABLE} />)
    const toggle = () => view.container.querySelector('.capa-table-tools [aria-label="찾기"]') as HTMLElement
    fireEvent.click(toggle())
    const box = view.container.querySelector('.capa-table > .capa-find-rail > .capa-find') as HTMLElement
    expect(box).not.toBeNull()
    expect(box.closest('.capa-table-tools')).toBeNull()
    expect(box.querySelector('output')?.textContent).toBe(FIND_TEXT.prompt)
    expect((view.getByLabelText(FIND_TEXT.prev) as HTMLButtonElement).disabled).toBe(true)
    const input = box.querySelector('input') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'demo' } })
    expect(box.querySelector('output')?.textContent).toBe('2 results')
    expect(view.container.querySelectorAll('td[data-match]')).toHaveLength(2)
    fireEvent.click(view.getByLabelText(FIND_TEXT.close))
    expect(view.container.querySelector('.capa-find')).toBeNull()
    expect(view.container.querySelectorAll('td[data-match]')).toHaveLength(0)
    fireEvent.click(toggle())
    expect(view.container.querySelector('.capa-find')).not.toBeNull()
    fireEvent.click(toggle())
    expect(view.container.querySelector('.capa-find')).toBeNull()
    fireEvent.click(toggle())
    fireEvent.keyDown(view.container.querySelector('.capa-find input') as HTMLElement, { key: 'Escape' })
    expect(view.container.querySelector('.capa-find')).toBeNull()
  })

  it('로컬 편집 표 — 막대 찾기 단추가 같은 상자(막대 밖)를 열고 결과 글은 「n results」', async () => {
    const table = new LocalTable({
      table: 'DEMO_FIND',
      title: '찾기',
      columns: [{ name: '공정', fmt: { kind: 'text' } }],
      rows: [['DEMO-P0'], ['DEMO-P1'], ['다른 줄']],
    })
    const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{ dynamic: true, onAddRow: () => table.addRow(), name: 'demo' }} />)
    fireEvent.click(view.container.querySelector('[data-key="demo_search"]') as HTMLElement)
    const box = view.container.querySelector('.cg-root > .capa-find') as HTMLElement
    expect(box).not.toBeNull()
    expect(box.querySelector('output')?.textContent).toBe(FIND_TEXT.prompt)
    fireEvent.change(box.querySelector('input') as HTMLInputElement, { target: { value: 'demo' } })
    await new Promise((resolve) => setTimeout(resolve, 400))
    expect(view.container.querySelector('.capa-find output')?.textContent).toBe('2 results')
    fireEvent.click(view.getByLabelText(FIND_TEXT.close))
    expect(view.container.querySelector('.capa-find')).toBeNull()
  })
})

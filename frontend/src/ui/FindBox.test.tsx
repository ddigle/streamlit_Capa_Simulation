// Purpose: 시험 — 표 찾기 상자(FindBox)가 지금 glide 찾기 꼴(표 오른쪽 위에 뜬 상자 · 입력 · ↑ ↓ × · 아랫줄 안내 · 결과 글)로 읽기 표와 로컬 편집 표에 함께 서고, 지금 결과 칸을 덮을 때만 비킨다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { LocalTable } from '../grid/model/local.ts'
import { EditGrid } from '../grid/view/EditGrid.tsx'
import { DataTable } from './DataTable.tsx'
import { FIND_TEXT, FindBox } from './FindBox.tsx'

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

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

/** 시험 판은 배치를 재지 않는다 — 표(0 ~ width) 위 상자와 지금 결과 칸의 자리를 흉내 낸다. 상자: 위 8 · 높이 58 · 폭 boxPx, data-place 를 겉(screens.css)대로 따른다. */
function mockPlaces(width: number, boxPx: number, cellOf: () => [left: number, top: number, right: number, bottom: number]) {
  const original = Element.prototype.getBoundingClientRect
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this.matches('.capa-find')) {
      const box = this as HTMLElement
      const drop = box.dataset.place === 'below' ? Number.parseFloat(box.style.getPropertyValue('--capa-find-drop')) : 0
      return new DOMRect(box.dataset.place === 'left' ? 8 : width - 8 - boxPx, 8 + drop, boxPx, 58)
    }
    if (this.matches('td[data-current], .is-match-now')) {
      const [left, top, right, bottom] = cellOf()
      return new DOMRect(left, top, right - left, bottom - top)
    }
    return original.call(this)
  })
}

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

describe('찾기 상자가 지금 결과 칸을 덮지 않는다', () => {
  const box = () => document.querySelector('.capa-find') as HTMLElement
  const draw = (found = true) => (
    <div>
      <div className="capa-find-rail">
        <FindBox query="d" count={3} onQuery={() => undefined} onStep={() => undefined} onClose={() => undefined} onKeyDown={() => undefined} />
      </div>
      <table>
        <tbody>
          <tr>
            <td data-current={found || undefined}>DEMO</td>
          </tr>
        </tbody>
      </table>
    </div>
  )

  it('덮을 때만 왼쪽 위로 비키고, 다음 결과를 덮지 않는 동안 그대로 있다가 왼쪽이 덮이면 쉬는 자리로 돌아온다', () => {
    let cell: [number, number, number, number] = [100, 33, 300, 64]
    mockPlaces(1000, 304, () => cell)
    const view = render(draw())
    expect(box().dataset.place).toBeUndefined()
    cell = [850, 33, 1000, 64] // 첫 줄 오른쪽 칸 — 쉬는 자리 상자 밑
    view.rerender(draw())
    expect(box().dataset.place).toBe('left')
    cell = [850, 95, 1000, 126] // 아랫줄 — 오른쪽도 비지만 뛰지 않는다
    view.rerender(draw())
    expect(box().dataset.place).toBe('left')
    cell = [100, 33, 300, 64]
    view.rerender(draw())
    expect(box().dataset.place).toBeUndefined()
  })

  it('좁은 표처럼 왼쪽 · 오른쪽 모두 덮으면 그 줄 바로 아래(8px)에 서고, 덮지 않는 칸으로 가면 쉬는 자리로 돌아온다', () => {
    let cell: [number, number, number, number] = [130, 33, 210, 64]
    mockPlaces(332, 266, () => cell)
    const view = render(draw())
    expect([box().dataset.place, box().getBoundingClientRect().top]).toEqual(['below', 72])
    view.rerender(draw()) // 다시 그려도 제자리
    expect([box().dataset.place, box().getBoundingClientRect().top]).toEqual(['below', 72])
    cell = [130, 126, 210, 157]
    view.rerender(draw())
    expect([box().dataset.place, box().getBoundingClientRect().top]).toEqual([undefined, 8])
  })

  it('줄 아래로 내려간 뒤 결과가 없어지면(글을 지우거나 맞는 칸 0) 쉬는 자리로 올라온다', () => {
    mockPlaces(332, 266, () => [130, 33, 210, 64])
    const view = render(draw())
    expect(box().dataset.place).toBe('below')
    view.rerender(draw(false))
    expect([box().dataset.place, box().getBoundingClientRect().top]).toEqual([undefined, 8])
  })

  it('읽기 표와 로컬 편집 표의 지금 결과 칸을 모두 안다', async () => {
    mockPlaces(1000, 304, () => [850, 33, 1000, 64])
    const read = render(<DataTable screen="s" name="aside" table={TABLE} />)
    fireEvent.click(read.container.querySelector('.capa-table-tools [aria-label="찾기"]') as HTMLElement)
    expect(box().dataset.place).toBeUndefined()
    fireEvent.change(box().querySelector('input') as HTMLInputElement, { target: { value: '3' } })
    expect(box().dataset.place).toBe('left')
    read.unmount()
    const table = new LocalTable({ table: 'DEMO_ASIDE', title: '찾기', columns: [{ name: '공정', fmt: { kind: 'text' } }], rows: [['DEMO-P0'], ['다른 줄']] })
    const edit = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{ dynamic: true, onAddRow: () => table.addRow(), name: 'aside' }} />)
    fireEvent.click(edit.container.querySelector('[data-key="aside_search"]') as HTMLElement)
    fireEvent.change(box().querySelector('input') as HTMLInputElement, { target: { value: 'demo' } })
    await vi.waitFor(() => expect(box().dataset.place).toBe('left'))
  })
})

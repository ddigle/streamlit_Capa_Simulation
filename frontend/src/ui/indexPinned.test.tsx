// Purpose: 시험 — 읽기 표 색인 칸(칸 판 「(index)」 켬)은 지금 glide 처럼 붙박이(가로로 밀어도 왼쪽에 남음)이고, 붙박이 값 칸은 색인 칸 뒤에 선다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

const TABLE: TableBlock = {
  columns: [
    { name: '호기', label: '호기', kind: 'text', align: 'left', pinned: true },
    { name: '수', label: '수', kind: 'number', align: 'right' },
  ],
  rows: [
    [
      { value: 'DEMO-01', text: 'DEMO-01' },
      { value: 3, text: '3' },
    ],
  ],
  height: 'content',
}

afterEach(() => cleanup())

describe('읽기 표 색인 칸 붙박이', () => {
  it('「(index)」 를 켜면 색인 머리 · 칸이 붙박이(data-pinned)이고 붙박이 값 칸은 색인 칸 폭만큼 오른쪽(left)에 선다', () => {
    const view = render(<DataTable screen="s" name="pin" table={TABLE} />)
    expect(view.container.querySelector('td[data-pinned]')?.getAttribute('style') ?? '').not.toContain('left')
    fireEvent.click(view.container.querySelector('[data-key="s_pin_columns"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="s_pin_columns_menu"]') as HTMLElement
    const index = [...menu.querySelectorAll('label')].find((label) => label.textContent === '(index)') as HTMLElement
    fireEvent.click(index.querySelector('input') as HTMLInputElement)
    expect(view.container.querySelector('th[data-index]')?.hasAttribute('data-pinned')).toBe(true)
    expect(view.container.querySelector('td[data-index]')?.hasAttribute('data-pinned')).toBe(true)
    const pinned = [...view.container.querySelectorAll<HTMLElement>('td[data-pinned]')].find((cell) => !cell.hasAttribute('data-index')) as HTMLElement
    expect(pinned.style.left).toMatch(/px$/)
  })
})

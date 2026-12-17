// Purpose: 시험 — 읽기 표 그림 칸(cellPicture): 그림을 준 칸만 <img>(객체 주소 · 대체 글 · 늦게 풀기)로 서고 원래 줄 차례를 따르며, null 인 칸 · 주지 않은 표는 칸 글 그대로다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

afterEach(cleanup)

// 합성 개선 카드 목록 — 사진 칸은 글이 비고 그림을 화면이 준다.
const TABLE: TableBlock = {
  columns: [
    { name: 'thumb', label: '사진', kind: 'text', align: 'left', px: 48 },
    { name: 'no', label: '번호', kind: 'number', align: 'right' },
    { name: 'title', label: '제목', kind: 'text', align: 'left' },
  ],
  rows: [
    [
      { value: null, text: '' },
      { value: 7, text: '7' },
      { value: '합성 카드 7', text: '합성 카드 7' },
    ],
    [
      { value: null, text: '' },
      { value: 3, text: '3' },
      { value: '합성 카드 3', text: '합성 카드 3' },
    ],
  ],
  height: 'content',
}

const bodyRows = (container: HTMLElement) => [...container.querySelectorAll<HTMLTableRowElement>('tbody tr:not([aria-hidden])')]

describe('읽기 표 그림 칸', () => {
  it('그림을 준 칸만 그림이 서고(대체 글 · 늦게 풀기), null 인 칸은 칸 글 그대로다', () => {
    const asked: string[] = []
    const view = render(
      <DataTable
        screen="improve_cards"
        name="cards"
        table={TABLE}
        rowPx={34}
        cellPicture={(row, column) => {
          asked.push(`${row}:${column}`)
          return column === 0 && row === 0 ? { src: 'blob:demo-7', alt: '합성 카드 7 사진' } : null
        }}
      />,
    )
    const [first, second] = bodyRows(view.container)
    const picture = first?.querySelector('td img')
    expect(picture?.getAttribute('src')).toBe('blob:demo-7')
    expect(picture?.getAttribute('alt')).toBe('합성 카드 7 사진')
    expect(picture?.getAttribute('loading')).toBe('lazy')
    expect(picture?.className).toBe('capa-cell-picture')
    expect(second?.querySelector('img')).toBeNull()
    expect(second?.querySelectorAll('td')[1]?.textContent).toBe('3')
    // 원래 줄 · 칸 차례로 묻는다 — 모든 그린 칸.
    expect(asked).toEqual(expect.arrayContaining(['0:0', '0:1', '0:2', '1:0', '1:1', '1:2']))
  })

  it('정렬해도 그림은 원래 줄을 따른다', () => {
    const view = render(
      <DataTable
        screen="improve_cards"
        name="cards"
        table={TABLE}
        cellPicture={(row, column) => (column === 0 ? { src: `blob:row-${row}`, alt: `줄 ${row}` } : null)}
      />,
    )
    // 「번호」 머리를 눌러 오름차순 — 3(원래 1번 줄)이 위로 온다.
    fireEvent.click(view.container.querySelectorAll('thead th button')[1] as HTMLElement)
    const [first] = bodyRows(view.container)
    expect(first?.querySelectorAll('td')[1]?.textContent).toBe('3')
    expect(first?.querySelector('img')?.getAttribute('src')).toBe('blob:row-1')
  })

  it('그림 칸을 주지 않은 표는 지금 그대로 — 그림 없이 칸 글', () => {
    const view = render(<DataTable screen="x" name="plain" table={TABLE} />)
    expect(view.container.querySelector('tbody img')).toBeNull()
    const [first] = bodyRows(view.container)
    expect([...(first?.querySelectorAll('td') ?? [])].map((cell) => cell.textContent)).toEqual(['', '7', '합성 카드 7'])
  })
})

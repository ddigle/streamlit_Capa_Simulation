// Purpose: 시험 — 읽기 표 줄 링크(개편 views-23): 줄 링크를 준 표는 줄 누름 · 줄 초점 Enter 로 그 줄(원래 줄 차례)을 열고 Tab 이 닿으며, 정렬해도 그 줄을 따르고, 줄 링크를 받지 않은 표는 누름 · Enter 무반응(지금 꼴).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

afterEach(cleanup)

// 합성 Static Capa 경고 표 — 줄마다 갈 곳(원본 공정 · 년월).
const TABLE: TableBlock = {
  columns: [
    { name: '년월', label: '년월', kind: 'text', align: 'left' },
    { name: '공정', label: '공정', kind: 'process', align: 'left' },
  ],
  rows: [
    [
      { value: '28.02', text: '28.02' },
      { value: 'DEMO-공정 C', text: 'DEMO-공정 C' },
    ],
    [
      { value: '26.12', text: '26.12' },
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
    ],
  ],
  links: [
    { process: 'DEMO-공정 C', month: 202802 },
    { process: 'DEMO-공정 A', month: 202612 },
  ],
  height: 'content',
}

function rows(container: HTMLElement): HTMLTableRowElement[] {
  return [...container.querySelectorAll<HTMLTableRowElement>('tbody tr:not([aria-hidden])')]
}

describe('읽기 표 줄 링크', () => {
  it('줄을 누르거나 줄 초점에서 Enter 면 그 줄을 연다 — 손 모양 표지 · Tab 이 닿음 · 줄 이름', () => {
    const opened: string[] = []
    const view = render(
      <DataTable
        screen="static_capa"
        name="warning_shortfalls"
        table={TABLE}
        rowLink={(row) => () => opened.push(`${TABLE.links?.[row]?.process}:${TABLE.links?.[row]?.month}`)}
        rowLinkLabel={(row) => `${TABLE.rows[row]?.[0]?.text} · ${TABLE.rows[row]?.[1]?.text}`}
      />,
    )
    const [first, second] = rows(view.container)
    expect(first?.hasAttribute('data-link')).toBe(true)
    expect(first?.tabIndex).toBe(0)
    expect(first?.getAttribute('aria-label')).toBe('28.02 · DEMO-공정 C')
    fireEvent.click(first?.querySelector('td') as HTMLElement)
    fireEvent.keyDown(second as HTMLElement, { key: 'Enter' })
    expect(opened).toEqual(['DEMO-공정 C:202802', 'DEMO-공정 A:202612'])
    // 줄 안 다른 요소의 Enter 는 가로채지 않는다(그 줄에 초점이 있을 때만).
    fireEvent.keyDown(first?.querySelector('td') as HTMLElement, { key: 'Enter' })
    fireEvent.keyDown(first as HTMLElement, { key: ' ' })
    expect(opened).toHaveLength(2)
  })

  it('머리를 눌러 정렬해도 줄은 제 갈 곳을 따른다(원래 줄 차례로 묻는다)', () => {
    const open = vi.fn<(row: number) => void>()
    const view = render(<DataTable screen="static_capa" name="warning_shortfalls" table={TABLE} rowLink={(row) => () => open(row)} />)
    fireEvent.click(view.container.querySelector('thead th button') as HTMLElement)
    const [first] = rows(view.container)
    fireEvent.click(first?.querySelector('td') as HTMLElement)
    expect(open).toHaveBeenCalledWith(first?.textContent?.startsWith('26.12') ? 1 : 0)
  })

  it('줄 링크를 받지 않은 표는 누름 · Enter 무반응 — 표지 · Tab 없음(지금 꼴)', () => {
    const view = render(<DataTable screen="x" name="plain" table={TABLE} />)
    const [first] = rows(view.container)
    expect(first?.hasAttribute('data-link')).toBe(false)
    expect(first?.hasAttribute('tabindex')).toBe(false)
    expect(first?.getAttribute('aria-label')).toBeNull()
  })

  it('갈 곳이 없는 줄(null)은 그 줄만 지금 꼴', () => {
    const view = render(<DataTable screen="x" name="half" table={TABLE} rowLink={(row) => (row === 0 ? () => undefined : null)} />)
    const [first, second] = rows(view.container)
    expect(first?.hasAttribute('data-link')).toBe(true)
    expect(second?.hasAttribute('data-link')).toBe(false)
  })
})

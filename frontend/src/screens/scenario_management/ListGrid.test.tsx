// 목록 관리 표 — 줄 옮기기 규칙(파이썬 move_before 와 같은 답) · 줄 누름 · 연 줄 이름 칸 고치기(Enter 확정 · Esc 취소).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ListGrid, moveBefore } from './ListGrid.tsx'

const cell = (text: string) => ({ value: text, text })

afterEach(cleanup)

describe('moveBefore', () => {
  it('matches services.scenario_list_edits.move_before', () => {
    expect(moveBefore(['a', 'b', 'c'], 'c', 'a')).toEqual(['c', 'a', 'b'])
    expect(moveBefore(['a', 'b', 'c'], 'a', null)).toEqual(['b', 'c', 'a'])
    expect(moveBefore(['a', 'b', 'c'], 'a', 'zz')).toEqual(['b', 'c', 'a'])
    expect(moveBefore(['a', 'b'], 'x', 'a')).toEqual(['a', 'b'])
  })
})

describe('ListGrid', () => {
  const rows = [
    { name: cell('첫 시나리오'), latest: cell('r2') },
    { name: cell('둘째 시나리오'), latest: cell('r1') },
  ]
  const columns = [
    { key: 'name', head: '시나리오명', editable: true },
    { key: 'latest', head: '최신' },
  ]

  it('opens a row on click and edits the opened name', () => {
    const onSelect = vi.fn<(id: string) => void>()
    const onRename = vi.fn<(id: string, text: string, shown: string) => void>()
    const { rerender } = render(
      <ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b']} selected="a" readonly={false} onSelect={onSelect} onRename={onRename} />,
    )
    fireEvent.click(screen.getByText('둘째 시나리오'))
    expect(onSelect).toHaveBeenCalledWith('b')
    rerender(<ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b']} selected="a" readonly={false} onSelect={onSelect} onRename={onRename} />)
    fireEvent.click(screen.getByText('첫 시나리오'))
    const input = screen.getByRole('textbox', { name: '시나리오명 고치기' })
    fireEvent.change(input, { target: { value: '고친 이름' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(onRename).toHaveBeenCalledWith('a', '고친 이름', '첫 시나리오')
  })

  it('keeps names read-only for a viewer', () => {
    const onRename = vi.fn<(id: string, text: string, shown: string) => void>()
    render(<ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b']} selected="a" readonly onSelect={() => undefined} onRename={onRename} />)
    fireEvent.click(screen.getByText('첫 시나리오'))
    expect(screen.queryByRole('textbox')).toBeNull()
  })
})

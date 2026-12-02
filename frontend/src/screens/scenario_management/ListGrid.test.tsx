// Purpose: 목록 관리 표 — 줄 옮기기 규칙(파이썬 move_before 와 같은 답) · 줄 누름 · 연 줄 이름 칸 고치기(Enter 확정 · Esc 취소).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { beforeForPlace, beforeForStep, ListGrid, moveBefore } from './ListGrid.tsx'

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

describe('beforeForStep · beforeForPlace', () => {
  it('matches list.js — the ends do not move and a place past the end goes last', () => {
    const order = ['a', 'b', 'c']
    expect(beforeForStep(order, 'a', -1)).toBeUndefined()
    expect(beforeForStep(order, 'c', 1)).toBeUndefined()
    expect(beforeForStep(order, 'a', null)).toBeUndefined()
    expect(beforeForStep(order, 'b', -1)).toBe('a')
    expect(beforeForStep(order, 'b', 1)).toBeNull()
    expect(beforeForStep(order, 'a', 1)).toBe('c')
    expect(beforeForStep(order, 'c', null)).toBe('a')
    expect(beforeForPlace(order, 'a', 9)).toBeNull()
    expect(beforeForPlace(order, 'c', 1)).toBe('a')
    expect(moveBefore(order, 'b', beforeForStep(order, 'b', 1) ?? null)).toEqual(['a', 'c', 'b'])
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

describe('ListGrid tools and foot', () => {
  const rows = [{ name: cell('첫') }, { name: cell('둘') }, { name: cell('셋') }]
  const columns = [
    { key: 'place', head: '순서', align: 'right' as const },
    { key: 'name', head: '시나리오명', editable: true },
  ]

  it('moves the opened row with the tool buttons and locks them at the ends with a reason', () => {
    const onMove = vi.fn<(id: string, before: string | null) => void>()
    render(
      <ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b', 'c']} selected="a" readonly={false} movable tools keysHelp="도움" onSelect={() => undefined} onRename={() => undefined} onMove={onMove} />,
    )
    expect((screen.getByRole('button', { name: '↑ 위로' }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByLabelText('↑ 위로 — 맨 위 줄입니다')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: '↓ 아래로' }))
    expect(onMove).toHaveBeenCalledWith('a', 'c')
    expect(screen.getByText('⌨ 키보드 조작')).toBeTruthy()
    expect(screen.getByText('고친 칸')).toBeTruthy()
  })

  it('moves a row to a typed place and keeps the top row on Alt+ArrowUp', () => {
    const onMove = vi.fn<(id: string, before: string | null) => void>()
    render(
      <ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b', 'c']} selected="c" readonly={false} movable tools keysHelp="도움" onSelect={() => undefined} onRename={() => undefined} onMove={onMove} />,
    )
    fireEvent.click(screen.getByText('3'))
    const input = screen.getByRole('textbox', { name: '순서 고치기' })
    fireEvent.change(input, { target: { value: '1' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(onMove).toHaveBeenCalledWith('c', 'a')
    onMove.mockClear()
    const firstRow = screen.getAllByRole('row')[1] as HTMLElement
    fireEvent.keyDown(firstRow, { key: 'ArrowUp', altKey: true })
    expect(onMove).not.toHaveBeenCalled()
  })

  it('stands an empty tool row and no legend for a viewer', () => {
    render(
      <ListGrid label="목록" name="t" columns={columns} rows={rows} ids={['a', 'b', 'c']} selected="a" readonly movable tools keysHelp="보기" onSelect={() => undefined} onRename={() => undefined} onMove={() => undefined} />,
    )
    expect(screen.queryByRole('button', { name: '↑ 위로' })).toBeNull()
    expect(screen.getByText('⌨ 키보드 조작')).toBeTruthy()
    expect(screen.queryByText('고친 칸')).toBeNull()
  })
})

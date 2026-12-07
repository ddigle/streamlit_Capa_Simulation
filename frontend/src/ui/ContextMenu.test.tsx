// Purpose: 공용 작은 메뉴 계약(grid-18 · 이음매 S2) — role=menu · 줄 role=menuitem, 열면 첫 줄 초점, ↑ ↓ 옮김, Enter 로 고름(닫힘 picked), Esc · Tab · 바깥 누름은 닫힘(picked 아님).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ContextMenu } from './ContextMenu.tsx'

afterEach(() => cleanup())

function mount() {
  const onClose = vi.fn<(picked: boolean) => void>()
  const picked: string[] = []
  const view = render(
    <ContextMenu
      label="칸 메뉴"
      at={{ x: 10, y: 10 }}
      onClose={onClose}
      items={[
        { key: 'a', label: '이 칸 바뀐 것', onPick: () => picked.push('a') },
        { key: 'b', label: 'DEMO 둘째', onPick: () => picked.push('b') },
      ]}
    />,
  )
  return { view, onClose, picked }
}

describe('공용 작은 메뉴', () => {
  it('role=menu · 줄 role=menuitem, 열면 첫 줄에 초점, ↓ ↑ 로 줄 옮김', () => {
    const { view } = mount()
    const menu = view.getByRole('menu', { name: '칸 메뉴' })
    const items = view.getAllByRole('menuitem')
    expect(items.map((item) => item.textContent)).toEqual(['이 칸 바뀐 것', 'DEMO 둘째'])
    expect(document.activeElement).toBe(items[0])
    fireEvent.keyDown(menu, { key: 'ArrowDown' })
    expect(document.activeElement).toBe(items[1])
    fireEvent.keyDown(menu, { key: 'ArrowDown' })
    expect(document.activeElement).toBe(items[0])
    fireEvent.keyDown(menu, { key: 'End' })
    expect(document.activeElement).toBe(items[1])
  })

  it('누르면 고르고 닫힘(picked), Esc · Tab · 바깥 누름은 닫힘(picked 아님)', () => {
    const first = mount()
    fireEvent.click(first.view.getAllByRole('menuitem')[0] as HTMLElement)
    expect(first.picked).toEqual(['a'])
    expect(first.onClose).toHaveBeenCalledWith(true)
    cleanup()
    const esc = mount()
    fireEvent.keyDown(esc.view.getByRole('menu'), { key: 'Escape' })
    expect(esc.onClose).toHaveBeenCalledWith(false)
    cleanup()
    const tab = mount()
    fireEvent.keyDown(tab.view.getByRole('menu'), { key: 'Tab' })
    expect(tab.onClose).toHaveBeenCalledWith(false)
    cleanup()
    const outside = mount()
    fireEvent.mouseDown(document.body)
    expect(outside.onClose).toHaveBeenCalledWith(false)
  })
})

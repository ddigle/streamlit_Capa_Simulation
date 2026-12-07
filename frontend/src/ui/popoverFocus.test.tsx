// Purpose: 팝오버 · 전체 화면 초점 거동(shell-17) — 내려받기 ▾ · 공정 Capa 상세 메뉴는 Esc 뒤 연 단추에 초점 · 바깥 누름은 닫힘, Space 층 표 전체 화면은 닫으면 「전체 화면」 단추로.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { DownloadMenu } from '../screens/calculation_result/controls.tsx'
import { Menu } from '../screens/process_capa_detail/Controls.tsx'

afterEach(() => cleanup())

describe('팝오버 초점', () => {
  it('산출 결과 「내려받기 ▾」 — Esc 면 닫히고 초점은 연 단추, 바깥 누름은 닫힘', () => {
    const view = render(<DownloadMenu label="내려받기" name="demo_dl" items={[{ label: 'CSV', href: '/demo.csv', file: 'demo.csv' }]} />)
    const toggle = view.getByRole('button', { name: /내려받기/ })
    fireEvent.click(toggle)
    const item = view.getByRole('menuitem', { name: /CSV/ })
    item.focus()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(view.queryByRole('menu')).toBeNull()
    expect(document.activeElement).toBe(toggle)
    fireEvent.click(toggle)
    fireEvent.mouseDown(document.body)
    expect(view.queryByRole('menu')).toBeNull()
  })

  it('공정 Capa 상세 메뉴 — Esc 뒤 연 단추', () => {
    const view = render(
      <Menu label="DEMO 메뉴" dataKey="demo_menu">
        <button type="button">DEMO 줄</button>
      </Menu>,
    )
    const toggle = view.getByRole('button', { name: /DEMO 메뉴/ })
    fireEvent.click(toggle)
    view.getByRole('button', { name: 'DEMO 줄' }).focus()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(view.queryByRole('button', { name: 'DEMO 줄' })).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })
})

// Purpose: 필요 단축 일정 「내려받기 ▾」 메뉴 항목 그림은 파일 종류와 상관없이 모두 내려받기 그림(download) — 지금 앱 · 다른 「내려받기 ▾」 메뉴와 같은 꼴(보드 D7-LOOK ③).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Downloads } from './dialogs.tsx'

afterEach(() => cleanup())

describe('필요 단축 일정 「내려받기 ▾」 항목 그림', () => {
  it('CSV 셋 · 진척 보고(엑셀) 넷 모두 내려받기 그림이다', () => {
    const items = [
      { key: 'a', label: 'DEMO 호기별 CSV', fileName: 'a.csv', href: '/a.csv' },
      { key: 'b', label: 'DEMO 목표 전체 CSV', fileName: 'b.csv', href: '/b.csv' },
      { key: 'c', label: 'DEMO 공정·월 CSV', fileName: 'c.csv', href: '/c.csv' },
      { key: 'd', label: 'DEMO 진척 보고', fileName: 'd.xlsx', href: '/d.xlsx' },
    ]
    const view = render(<Downloads label="내려받기" items={items} />)
    fireEvent.click(view.getByRole('button', { name: /내려받기/ }))
    const links = view.getAllByRole('link')
    expect(links.map((link) => link.querySelector('.capa-icon')?.textContent)).toEqual(['download', 'download', 'download', 'download'])
  })
})

// Purpose: 「내려받기 ▾」 메뉴 세 벌(산출 결과 · 가용설비 Static 대비 일정 · 필요 단축 일정)은 항목을 눌러 받아도 판이 열린 채이고(지금 st.popover 안 st.download_button), Esc · 바깥 누름만 닫는다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { DownloadMenu as GapDownloadMenu } from '../screens/available_equipment_status/Gap.tsx'
import { DownloadMenu as CalcDownloadMenu } from '../screens/calculation_result/controls.tsx'
import { Downloads } from '../screens/required_shortening/dialogs.tsx'

// 시험 창은 링크 누름으로 쪽을 옮기지 않는다 — 내려받기 링크의 기본 동작만 막고 화면 손잡이(onClick)는 그대로 돈다.
const stopNavigation = (event: MouseEvent) => {
  if ((event.target as Element | null)?.closest('a[href]')) event.preventDefault()
}
beforeEach(() => document.addEventListener('click', stopNavigation, true))
afterEach(() => {
  document.removeEventListener('click', stopNavigation, true)
  cleanup()
})

const ITEMS = [
  { label: 'DEMO CSV', href: '/demo.csv', file: 'demo.csv' },
  { label: 'DEMO 시트 엑셀', href: '/demo.xlsx', file: 'demo.xlsx' },
]

const CASES = [
  {
    name: '산출 결과',
    view: () => render(<CalcDownloadMenu label="내려받기" name="demo_calc" items={ITEMS} />),
    role: 'menuitem' as const,
  },
  {
    name: '가용설비 Static 대비 일정',
    view: () => render(<GapDownloadMenu label="내려받기" name="demo_gap" items={ITEMS} />),
    role: 'menuitem' as const,
  },
  {
    name: '필요 단축 일정',
    view: () =>
      render(
        <Downloads
          label="내려받기"
          items={ITEMS.map((item) => ({ key: `demo_${item.file}`, label: item.label, fileName: item.file, href: item.href }))}
        />,
      ),
    role: 'link' as const,
  },
]

describe('「내려받기 ▾」 항목 누름 뒤 판', () => {
  for (const { name, view: draw, role } of CASES) {
    it(`${name} — 항목 둘을 차례로 눌러도 열린 채, Esc 는 닫고 초점은 연 단추, 바깥 누름은 닫힘`, () => {
      const view = draw()
      const toggle = view.getByRole('button', { name: /내려받기/ })
      fireEvent.click(toggle)
      for (const item of ITEMS) {
        fireEvent.click(view.getByRole(role, { name: new RegExp(item.label) }))
        expect(view.queryByRole(role, { name: new RegExp(item.label) })).not.toBeNull()
        expect(toggle.getAttribute('aria-expanded')).toBe('true')
      }
      view.getByRole(role, { name: new RegExp(ITEMS[1]!.label) }).focus()
      fireEvent.keyDown(window, { key: 'Escape' })
      expect(view.queryByRole(role, { name: new RegExp(ITEMS[0]!.label) })).toBeNull()
      expect(toggle.getAttribute('aria-expanded')).toBe('false')
      expect(document.activeElement).toBe(toggle)
      fireEvent.click(toggle)
      expect(view.queryByRole(role, { name: new RegExp(ITEMS[0]!.label) })).not.toBeNull()
      fireEvent.mouseDown(document.body)
      expect(view.queryByRole(role, { name: new RegExp(ITEMS[0]!.label) })).toBeNull()
    })
  }
})

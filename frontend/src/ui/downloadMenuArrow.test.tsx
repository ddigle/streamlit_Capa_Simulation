// Purpose: 「내려받기 ▾」 단추 세 벌(산출 결과 · 가용설비 Static 대비 일정 · 필요 단축 일정)은 판이 열린 동안 끝 세모가 ▴(expand_less), 닫히면 ▾(expand_more) — 지금 st.popover · 다른 새 화면 메뉴와 같은 꼴(보드 D7-LOOK ①).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { DownloadMenu as GapDownloadMenu } from '../screens/available_equipment_status/Gap.tsx'
import { DownloadMenu as CalcDownloadMenu } from '../screens/calculation_result/controls.tsx'
import { Downloads } from '../screens/required_shortening/dialogs.tsx'

afterEach(() => cleanup())

const ITEMS = [{ label: 'DEMO CSV', href: '/demo.csv', file: 'demo.csv' }]

const CASES = [
  { name: '산출 결과', view: () => render(<CalcDownloadMenu label="내려받기" name="demo_calc" items={ITEMS} />) },
  { name: '가용설비 Static 대비 일정', view: () => render(<GapDownloadMenu label="내려받기" name="demo_gap" items={ITEMS} />) },
  {
    name: '필요 단축 일정',
    view: () => render(<Downloads label="내려받기" items={ITEMS.map((item) => ({ key: 'demo', label: item.label, fileName: item.file, href: item.href }))} />),
  },
]

/** 단추 끝 아이콘 글(머티리얼 합자 이름). */
const tail = (toggle: HTMLElement) => [...toggle.querySelectorAll('.capa-icon')].at(-1)?.textContent

describe('「내려받기 ▾」 단추 세모', () => {
  for (const { name, view: draw } of CASES) {
    it(`${name} — 닫힘 ▾ · 열린 동안 ▴ · Esc 로 닫히면 다시 ▾`, () => {
      const view = draw()
      const toggle = view.getByRole('button', { name: /내려받기/ })
      expect([toggle.getAttribute('aria-expanded'), tail(toggle)]).toEqual(['false', 'expand_more'])
      fireEvent.click(toggle)
      expect([toggle.getAttribute('aria-expanded'), tail(toggle)]).toEqual(['true', 'expand_less'])
      fireEvent.keyDown(window, { key: 'Escape' })
      expect([toggle.getAttribute('aria-expanded'), tail(toggle)]).toEqual(['false', 'expand_more'])
    })
  }
})

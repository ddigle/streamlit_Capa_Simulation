// Purpose: 시험 — 펼침 상자 머리 한 벌(ExpanderHeadParts · 공용 Expander)이 지금 st.expander 꼴이다: 왼쪽 세모(접힘 오른쪽 · 펼침 아래), 아이콘을 준 펼침은 아이콘이 앞 · 세모는 숨김 표지, 그 뒤 라벨.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Expander } from './controls.tsx'

afterEach(cleanup)

describe('펼침 상자 머리', () => {
  it('아이콘 없는 펼침 — 세모가 라벨 앞(왼쪽)이고 열면 keyboard_arrow_down', () => {
    const view = render(<Expander label="[공지] 합성 글" open={false} onToggle={() => undefined}>본문</Expander>)
    const head = view.getByRole('button', { name: /합성 글/ })
    expect(head.className).toContain('capa-exp-head')
    expect(head.hasAttribute('data-icon')).toBe(false)
    const parts = () => [...head.children].map((child) => (child.classList.contains('capa-exp-label') ? 'label' : child.textContent))
    expect(parts()).toEqual(['keyboard_arrow_right', 'label'])
    view.rerender(<Expander label="[공지] 합성 글" open onToggle={() => undefined}>본문</Expander>)
    expect(parts()).toEqual(['keyboard_arrow_down', 'label'])
  })

  it('아이콘을 준 펼침 — 아이콘 · 세모 · 라벨 차례로 두고 머리에 data-icon(세모는 CSS 가 숨기고 마우스를 올리면 바꿈)', () => {
    let toggled = false
    const view = render(
      <Expander label="공정 진척 보드" icon="view_list" open={false} onToggle={(open) => (toggled = open)}>
        본문
      </Expander>,
    )
    const head = view.getByRole('button', { name: /공정 진척 보드/ })
    expect(head.hasAttribute('data-icon')).toBe(true)
    expect([...head.querySelectorAll('.capa-exp-icon')].map((icon) => [icon.textContent, icon.classList.contains('capa-exp-own')])).toEqual([
      ['view_list', true],
      ['keyboard_arrow_right', false],
    ])
    fireEvent.click(head)
    expect(toggled).toBe(true)
  })
})

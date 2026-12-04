// Purpose: 시험 — stlike 펼침 상자가 지금 st.expander 한 벌(공용 .capa-exp · .capa-exp-head · 왼쪽 세모 · 펼치면 아래 세모)을 쓴다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Expander } from './stlike.tsx'

afterEach(cleanup)

describe('stlike 펼침 상자', () => {
  it('공용 머리 · 왼쪽 세모(접힘 keyboard_arrow_right · 펼침 keyboard_arrow_down) · 본문은 접히면 숨는다', () => {
    const onToggle = vi.fn<(open: boolean) => void>()
    const view = render(
      <Expander label="저장 이력" open={false} onToggle={onToggle} name="history">
        <p>본문</p>
      </Expander>,
    )
    const box = view.container.querySelector('section') as HTMLElement
    expect(box.className).toContain('capa-exp')
    const head = view.getByRole('button', { name: /저장 이력/ })
    expect(head.className).toContain('capa-exp-head')
    expect([...head.querySelectorAll('.capa-icon')].map((icon) => icon.textContent)).toEqual(['keyboard_arrow_right'])
    expect(head.firstElementChild?.className).toContain('capa-exp-arrow')
    expect((view.container.querySelector('.stl-expander-body') as HTMLElement).hidden).toBe(true)
    fireEvent.click(head)
    expect(onToggle).toHaveBeenCalledWith(true)
    view.rerender(
      <Expander label="저장 이력" open onToggle={onToggle} name="history">
        <p>본문</p>
      </Expander>,
    )
    expect(head.getAttribute('aria-expanded')).toBe('true')
    expect([...head.querySelectorAll('.capa-icon')].map((icon) => icon.textContent)).toEqual(['keyboard_arrow_down'])
    expect((view.container.querySelector('.stl-expander-body') as HTMLElement).hidden).toBe(false)
  })
})

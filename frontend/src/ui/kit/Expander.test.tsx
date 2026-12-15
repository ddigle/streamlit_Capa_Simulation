// Purpose: 공용 펼침(규격 K11)의 변형 — 머리 단추의 열림 표지 · 몸 가리킴 · 접힌 속을 그려 두거나(기본) 걷는(lazy) 길 · 열림은 부르는 쪽이 쥔다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Expander } from './Expander.tsx'

afterEach(cleanup)

describe('공용 펼침', () => {
  it('머리가 열림과 몸을 말하고, 누르면 바뀔 열림을 넘긴다', () => {
    const toggle = vi.fn<(open: boolean) => void>()
    const { container, getByRole, rerender } = render(
      <Expander label="요약 공지" icon="campaign" open={false} onToggle={toggle} name="demo">
        <input aria-label="안 칸" />
      </Expander>,
    )
    const head = getByRole('button', { name: /요약 공지/ })
    const bodyBox = container.querySelector<HTMLElement>('.kit-exp-body')
    expect([head.getAttribute('aria-expanded'), head.getAttribute('aria-controls'), bodyBox?.hidden]).toEqual(['false', bodyBox?.id, true])
    expect([...head.querySelectorAll('.capa-icon')].map((icon) => icon.textContent)).toEqual(['keyboard_arrow_right', 'campaign'])
    fireEvent.click(head)
    expect(toggle).toHaveBeenLastCalledWith(true)
    expect(bodyBox?.hidden).toBe(true)
    rerender(
      <Expander label="요약 공지" open onToggle={toggle}>
        <input aria-label="안 칸" />
      </Expander>,
    )
    expect([head.getAttribute('aria-expanded'), bodyBox?.hidden, head.querySelector('.capa-icon')?.textContent]).toEqual(['true', false, 'keyboard_arrow_down'])
    fireEvent.click(head)
    expect(toggle).toHaveBeenLastCalledWith(false)
  })

  it('접힌 속은 그려 두고(안의 글 칸 값을 지킴), lazy 면 접힌 동안 걷는다', () => {
    const draw = (lazy: boolean, open: boolean) => (
      <Expander label="글" lazy={lazy} open={open} onToggle={() => undefined}>
        <input aria-label="안 칸" />
      </Expander>
    )
    const { container, rerender } = render(draw(false, false))
    expect(container.querySelector('input')).not.toBeNull()
    rerender(draw(true, false))
    expect([container.querySelector('input'), container.querySelector('.kit-exp-body') !== null]).toEqual([null, true])
    rerender(draw(true, true))
    expect(container.querySelector('input')).not.toBeNull()
  })
})

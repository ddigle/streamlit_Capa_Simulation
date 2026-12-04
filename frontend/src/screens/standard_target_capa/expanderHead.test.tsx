// Purpose: 시험 — 표준 목표 펼침(「예외 처리 공정」 등)은 펼침 머리 한 벌(지금 st.expander — 33px · 왼쪽 세모 · 바탕 없음)을 쓴다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Expander } from './widgets.tsx'

afterEach(cleanup)

describe('표준 목표 펼침 머리', () => {
  it('상자 .capa-exp · 머리 .capa-exp-head · 닫힘 세모 keyboard_arrow_right → 열림 keyboard_arrow_down', () => {
    const closed = render(
      <Expander label="예외 처리 공정" open={false} onToggle={() => undefined} testId="stc-exceptions">
        <p>표</p>
      </Expander>,
    )
    const box = closed.container.querySelector('[data-testid=stc-exceptions]')
    expect(box?.classList.contains('capa-exp')).toBe(true)
    const head = box?.querySelector('button[aria-expanded]')
    expect(head?.classList.contains('capa-exp-head')).toBe(true)
    expect(head?.querySelector('.capa-exp-arrow')?.textContent).toBe('keyboard_arrow_right')
    expect(head?.querySelector('.capa-exp-label')?.textContent).toBe('예외 처리 공정')
    closed.unmount()
    const opened = render(
      <Expander label="예외 처리 공정" open onToggle={() => undefined} testId="stc-exceptions">
        <p>표</p>
      </Expander>,
    )
    expect(opened.container.querySelector('.capa-exp-arrow')?.textContent).toBe('keyboard_arrow_down')
  })
})

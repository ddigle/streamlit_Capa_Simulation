// Purpose: 시험 — 산출 결과 접는 상자(히트맵 · 제외 목록)는 펼침 머리 한 벌(.capa-exp)이고 머리를 품은 칸(.capa-stale-split · .capa-stale-head)이라 화면이 다시 읽는 동안(calc-body data-stale='parts') 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Expander } from './controls.tsx'

afterEach(cleanup)

describe('산출 결과 접는 상자 흐림 갈래', () => {
  it('상자는 .capa-stale-split, 머리 단추는 .capa-stale-head — 본문은 머리 밖 맏칸', () => {
    const view = render(
      <Expander label="히트맵" name="securement_heatmap_expander" open onToggle={() => undefined}>
        <p>그림</p>
      </Expander>,
    )
    const box = view.container.querySelector('[data-key=securement_heatmap_expander]')
    expect(box?.classList.contains('capa-stale-split')).toBe(true)
    const head = box?.querySelector(':scope > button[aria-expanded]')
    expect(head?.classList.contains('capa-stale-head')).toBe(true)
    // 펼침 머리 한 벌(지금 st.expander — 33px · 왼쪽 세모 · 바탕 없음): 상자 .capa-exp · 머리 .capa-exp-head · 첫 표지가 세모.
    expect(box?.classList.contains('capa-exp')).toBe(true)
    expect(head?.classList.contains('capa-exp-head')).toBe(true)
    expect(head?.querySelector('.capa-exp-icon')?.textContent).toBe('keyboard_arrow_down')
    const body = box?.querySelector(':scope > div')
    expect(body?.classList.contains('capa-stale-head')).toBe(false)
    expect(body?.textContent).toBe('그림')
  })
})

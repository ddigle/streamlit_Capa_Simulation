// Purpose: 시험 — 산출 결과 접는 상자(히트맵 · 제외 목록)는 머리를 품은 칸(.capa-stale-split · .capa-stale-head)이라 화면이 다시 읽는 동안(calc-body data-stale='parts') 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림).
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
    const body = box?.querySelector(':scope > div')
    expect(body?.classList.contains('capa-stale-head')).toBe(false)
    expect(body?.textContent).toBe('그림')
  })
})

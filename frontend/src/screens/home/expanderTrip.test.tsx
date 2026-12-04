// Purpose: 시험 — HOME 펼침(「Capa 요약」 · 「시나리오 비교 · 차이 큰 분류」)은 화면이 숨으면(<Activity hidden> — 다른 화면에 다녀옴) 접힌다(지금 키 없는 st.expander 는 새로 서 접힌 채).
import { act, cleanup, render } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Expander } from './index.tsx'

afterEach(cleanup)

describe('HOME 펼침 다녀오기', () => {
  it('연 펼침이 화면이 숨었다 돌아오면 접혀 있다', async () => {
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <Expander label="Capa 요약" name="home_summary_notice">
          <p>요약</p>
        </Expander>
      </Activity>
    )
    const view = render(tree('visible'))
    const box = view.container.querySelector('[data-key=home_summary_notice]') as HTMLDetailsElement
    box.open = true
    expect(box.open).toBe(true)
    await act(async () => view.rerender(tree('hidden')))
    await act(async () => view.rerender(tree('visible')))
    expect((view.container.querySelector('[data-key=home_summary_notice]') as HTMLDetailsElement).open).toBe(false)
  })

  it('화면이 그대로면(다시 그림만) 연 채 남는다', async () => {
    const view = render(
      <Expander label="Capa 요약" name="home_summary_notice">
        <p>요약</p>
      </Expander>,
    )
    const box = view.container.querySelector('[data-key=home_summary_notice]') as HTMLDetailsElement
    box.open = true
    view.rerender(
      <Expander label="Capa 요약" name="home_summary_notice">
        <p>요약 2</p>
      </Expander>,
    )
    expect(box.open).toBe(true)
  })
})

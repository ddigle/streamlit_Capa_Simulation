// Purpose: Admin 저장 거부 글(InlineMarkdown)이 지금 st.error 마크다운처럼 「`값`」 을 줄 안 코드로, 막은 구두점을 글자로 그리는지 본다.
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { InlineMarkdown } from './parts.tsx'

describe('InlineMarkdown', () => {
  it('겹친 값은 줄 안 코드 — 백틱이 글자로 보이지 않는다', () => {
    const text = '사용자지정 분류값이 같은 페이지·탭·분류컬럼에서 중복됩니다: 부하량 › 계획 › WF 구분: `Top` · `TOP`'
    const view = render(<InlineMarkdown text={text} />)
    expect(view.container.textContent).toBe('사용자지정 분류값이 같은 페이지·탭·분류컬럼에서 중복됩니다: 부하량 › 계획 › WF 구분: Top · TOP')
    expect([...view.container.querySelectorAll('code')].map((node) => node.textContent)).toEqual(['Top', 'TOP'])
  })
  it('막은 구두점은 글자 그대로', () => {
    const view = render(<InlineMarkdown text={'저장본\\(합성\\) 2026\\-12\\-04'} />)
    expect(view.container.textContent).toBe('저장본(합성) 2026-12-04')
  })
})

// Purpose: 시험 — 제약 시뮬레이션 멈춘 갈래 머리 줄(서버 header 덩이 — 지금 render_header 처럼 이름을 literal_markdown 으로 막은 마크다운)을 막음을 푼 글 · 굵게 · 파란 배지로 그린다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { InlineMarkdown } from './widgets.tsx'

afterEach(cleanup)

describe('제약 시뮬레이션 머리 줄', () => {
  it('막은 공정 · 제품 이름은 적은 글자 그대로 — 굵은 공정 · 뒤 제품', () => {
    const view = render(<InlineMarkdown text={'**DEMO\\-P1** · DEMO\\-H8A \\(DEMO\\_CUSTOM\\_A\\)'} />)
    expect(view.container.querySelector('strong')?.textContent).toBe('DEMO-P1')
    expect(view.container.textContent).toBe('DEMO-P1 · DEMO-H8A (DEMO_CUSTOM_A)')
  })

  it('설비 일정 갈래는 공정 뒤 파란 배지', () => {
    const view = render(<InlineMarkdown text={'**WF 입고검사** :blue-badge[설비 일정 없음: 저장본 없음]'} />)
    const badge = view.container.querySelector('.capa-badge')
    expect(badge?.getAttribute('data-color')).toBe('blue')
    expect(badge?.textContent).toBe('설비 일정 없음: 저장본 없음')
    expect(view.container.querySelector('strong')?.textContent).toBe('WF 입고검사')
  })
})

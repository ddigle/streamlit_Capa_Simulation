// Purpose: 시험 — 글 상자(st.text_area 짝)의 높이 N 은 위젯 칸 전체라 글 칸은 N − 30px(라벨 줄 · 그 아래 · 테두리)이고 최소 4.25rem 이다(지금 VOC 「내용」 140 → 110).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { TextArea } from './controls.tsx'

afterEach(cleanup)

describe('글 상자 높이', () => {
  it('height 140 이면 글 칸 110px, 아주 작은 높이도 최소 59.5px', () => {
    const view = render(<TextArea label="내용" value="" onChange={() => undefined} height={140} />)
    expect((view.container.querySelector('textarea') as HTMLTextAreaElement).style.height).toBe('110px')
    view.rerender(<TextArea label="내용" value="" onChange={() => undefined} height={60} />)
    expect((view.container.querySelector('textarea') as HTMLTextAreaElement).style.height).toBe('59.5px')
  })
})

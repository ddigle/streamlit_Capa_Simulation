// Purpose: 시험 — 글 상자(st.text_area 짝)의 높이 N 은 위젯 칸 전체라 테두리 상자는 N − 28px(라벨 줄 · 그 아래)이고 최소 4.25rem + 2px 이다(지금 VOC 「내용」 140 → 테두리 칸 112 · 글 칸 110).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { TextArea } from './controls.tsx'

afterEach(cleanup)

describe('글 상자 높이', () => {
  it('height 140 이면 테두리 상자 112px(글 칸 110), 아주 작은 높이도 최소 61.5px', () => {
    const view = render(<TextArea label="내용" value="" onChange={() => undefined} height={140} />)
    expect((view.container.querySelector('textarea') as HTMLTextAreaElement).style.height).toBe('112px')
    view.rerender(<TextArea label="내용" value="" onChange={() => undefined} height={60} />)
    expect((view.container.querySelector('textarea') as HTMLTextAreaElement).style.height).toBe('61.5px')
  })
})

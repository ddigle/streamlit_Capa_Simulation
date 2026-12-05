// Purpose: 시험 — HOME 풍선 자리가 지금 Streamlit 풍선 자리와 같은 꼴이다: 구획 제목 표지 ⓘ(st.caption help) · 「공정 필터」 팝업 머리 ⓘ(st.markdown help) · 「선택 공정 적용」 · 잠긴 그룹 단추(st.button help)는 공용 풍선, 브라우저 title 없음. 조건 칸 값 글자는 지금처럼 title.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { SectionTitle } from './HomeBoard.tsx'

beforeEach(() => {
  vi.useFakeTimers()
  vi.setSystemTime(Date.now() + 7_200_000)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('HOME 풍선 자리', () => {
  it('구획 제목 줄 끝 표지는 글 + 물음표 ⓘ(공용 풍선) — 표지 칸에 브라우저 title 이 없다', () => {
    const view = render(<SectionTitle text="상세 B/N 공정" band name="bottleneck_title_row" mark={{ caption: '계산 밖 2공정', help: '계산에 들지 않은 공정입니다.' }} />)
    const mark = view.container.querySelector('.capa-home-title-mark') as HTMLElement
    expect(mark.getAttribute('title')).toBeNull()
    expect(mark.textContent).toContain('계산 밖 2공정')
    const button = mark.querySelector('button.capa-home-tip-mark[data-help]') as HTMLButtonElement
    expect(button).not.toBeNull()
    // 지금 st.caption(help=) 은 마크다운 풍선 — 뜬 동안만 짓는다(공용 풍선 markdown 꼴).
    expect(button.getAttribute('aria-describedby')).toBeNull()
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
    })
    const tip = document.getElementById(button.getAttribute('aria-describedby') ?? '')
    expect(tip?.classList.contains('capa-tip')).toBe(true)
    expect(tip?.textContent).toBe('계산에 들지 않은 공정입니다.')
    // 제목 글은 지금처럼 브라우저 title(말줄임 전체 글 — section_title_markup).
    expect(view.container.querySelector('h2.capa-home-title')?.getAttribute('title')).toBe('상세 B/N 공정')
  })
})

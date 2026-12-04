// Purpose: 시험 — Space 현황 입력 부품(단추 풍선 · 잠긴 단추 까닭 풍선 — 지금 st.button(help=) 의 Streamlit 풍선).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { StButton } from './widgets.tsx'

let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const visibleTip = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

function advance(ms: number) {
  act(() => {
    vi.advanceTimersByTime(ms)
  })
}

describe('Space 단추 풍선', () => {
  it('help 는 브라우저 title 이 아니라 공용 풍선이다 — 마우스 1초 뒤 그 글이 선다', () => {
    const view = render(<StButton label="FAB 전체" help="S.PKG FAB 전체 배치로 돌아갑니다." testId="fab" />)
    const button = view.getByTestId('fab')
    expect(button.getAttribute('title')).toBeNull()
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip().map((tip) => tip.textContent)).toEqual(['S.PKG FAB 전체 배치로 돌아갑니다.'])
    expect(button.getAttribute('aria-describedby')).toBe(visibleTip()[0]?.id)
  })

  it('잠긴 단추에도 마우스를 올리면 까닭 풍선이 선다(지금 잠긴 「배치 저장」)', () => {
    const view = render(<StButton label="배치 저장" kind="primary" disabled help="적용한 배치 변경이 없습니다." testId="save" />)
    const button = view.getByTestId('save') as HTMLButtonElement
    expect(button.disabled).toBe(true)
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    expect(visibleTip().map((tip) => tip.textContent)).toEqual(['적용한 배치 변경이 없습니다.'])
  })

  it('help 가 없으면 풍선 칸도 없다', () => {
    const view = render(<StButton label="취소" testId="cancel" />)
    expect(view.getByTestId('cancel').getAttribute('aria-describedby')).toBeNull()
    expect(document.querySelector('[role="tooltip"]')).toBeNull()
  })
})

// Purpose: 시험 — Space 현황 입력 부품(단추 풍선 · 잠긴 단추 까닭 풍선 — 지금 st.button(help=) 의 Streamlit 풍선, 펼침 머리 공용 한 벌 · 펼침 열림이 걷히거나 숨으면 접힘).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { StButton, StExpander } from './widgets.tsx'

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

describe('Space 펼침 머리', () => {
  it('공용 한 벌 — 상자 capa-exp, 머리 capa-exp-head 에 왼쪽 세모(접힘 keyboard_arrow_right · 펼침 keyboard_arrow_down) 뒤 라벨', () => {
    const view = render(
      <StExpander label="비활성 층 2개" open={false} onToggle={() => undefined} testId="exp">
        <p>안</p>
      </StExpander>,
    )
    const box = view.getByTestId('exp')
    expect(box.className).toContain('capa-exp')
    const head = box.querySelector('button.capa-exp-head') as HTMLButtonElement
    expect(head).not.toBeNull()
    const parts = [...head.children].map((node) => node.textContent)
    expect(parts).toEqual(['keyboard_arrow_right', '비활성 층 2개'])
    expect(head.getAttribute('aria-expanded')).toBe('false')
    view.rerender(
      <StExpander label="비활성 층 2개" open onToggle={() => undefined} testId="exp">
        <p>안</p>
      </StExpander>,
    )
    expect([...(view.getByTestId('exp').querySelector('button.capa-exp-head')?.children ?? [])].map((node) => node.textContent)).toEqual([
      'keyboard_arrow_down',
      '비활성 층 2개',
    ])
  })
})

describe('Space 펼침 열림', () => {
  const head = (testId: string) => document.querySelector(`[data-testid=${testId}] button.capa-exp-head`) as HTMLButtonElement

  it('열림은 펼침이 쥐고, 화면이 숨었다(다른 화면 — Activity hidden) 돌아오면 접혀 있다(지금 키 단 st.expander — HOME 다녀옴)', () => {
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <StExpander label="비활성 층 2개" testId="exp">
          <p>안</p>
        </StExpander>
      </Activity>
    )
    const view = render(tree('visible'))
    expect(head('exp').getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(head('exp'))
    expect(head('exp').getAttribute('aria-expanded')).toBe('true')
    expect(view.getByText('안')).toBeTruthy()
    act(() => view.rerender(tree('hidden')))
    act(() => view.rerender(tree('visible')))
    expect(head('exp').getAttribute('aria-expanded')).toBe('false')
  })

  it('걷혔다 다시 서면 접혀 있다(지금 — 층을 열거나 「사용 편집」 · 색 기준을 바꿔 그리지 않은 회차 뒤)', () => {
    const tree = (shown: boolean) => (shown ? <StExpander label="도면에 자리가 없는 추가 호기 6대" testId="exp">
        <p>안</p>
      </StExpander> : <p>다른 것</p>)
    const view = render(tree(true))
    fireEvent.click(head('exp'))
    expect(head('exp').getAttribute('aria-expanded')).toBe('true')
    view.rerender(tree(false))
    view.rerender(tree(true))
    expect(head('exp').getAttribute('aria-expanded')).toBe('false')
  })

  it('같은 자리에 선 채 라벨만 바뀌면 연 채 남는다(지금 키 단 st.expander — 「비활성 층 1개」 → 「2개」)', () => {
    const view = render(<StExpander label="비활성 층 1개" testId="exp">
        <p>안</p>
      </StExpander>)
    fireEvent.click(head('exp'))
    view.rerender(<StExpander label="비활성 층 2개" testId="exp">
        <p>안</p>
      </StExpander>)
    expect(head('exp').getAttribute('aria-expanded')).toBe('true')
  })
})

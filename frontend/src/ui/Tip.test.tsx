// Purpose: 시험 — 풍선 한 부품(마우스 1초 · 초점 0.8초 · 뗀 뒤 0.3초 닫힘 · Esc · 한 번에 하나 · 잠긴 단추 까닭 · 앱 전체 값 하나).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { vi } from 'vitest'
import { Help as ControlsHelp } from './controls.tsx'
import { Help as StlHelp, Popover, StButton } from './stlike/stlike.tsx'
import { TIP_CLOSE_MS, TIP_DELAY_FALLBACK_MS, TIP_FOCUS_LEAD_MS, TipBubble, useTip } from './Tip.tsx'

beforeEach(() => {
  vi.useFakeTimers()
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  document.documentElement.style.removeProperty('--capa-tip-delay')
})

const visibleTip = (root: ParentNode = document) =>
  [...root.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

function advance(ms: number) {
  act(() => {
    vi.advanceTimersByTime(ms)
  })
}

describe('풍선 한 부품', () => {
  it('마우스는 1초 뒤에 뜨고(0.999초엔 없음), 떼면 0.3초 뒤 닫힌다', () => {
    const view = render(<ControlsHelp text="**굵게** 설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    const tips = visibleTip()
    expect(tips).toHaveLength(1)
    expect(tips[0]?.querySelector('strong')?.textContent).toBe('굵게')
    expect(mark.getAttribute('aria-describedby')).toBe(tips[0]?.id)
    fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS - 1)
    expect(visibleTip()).toHaveLength(1)
    advance(1)
    expect(visibleTip()).toHaveLength(0)
  })

  it('지나가기만 한 마우스에는 뜨지 않는다', () => {
    const view = render(<ControlsHelp text="설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(600)
    fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
    advance(2000)
    expect(visibleTip()).toHaveLength(0)
  })

  it('초점은 0.2초 이르게(0.8초) 뜨고 Esc · 초점 잃음이면 곧바로 닫힌다', () => {
    const view = render(<StlHelp text="맨 글 설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    // 맨 글 꼴은 숨긴 채 늘 있어 읽기 도구가 aria-describedby 로 읽는다.
    const bubble = document.getElementById(mark.getAttribute('aria-describedby') ?? '')
    expect(bubble?.hidden).toBe(true)
    expect(bubble?.textContent).toBe('맨 글 설명')
    fireEvent.focus(mark)
    advance(TIP_DELAY_FALLBACK_MS - TIP_FOCUS_LEAD_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Escape' })
    expect(visibleTip()).toHaveLength(0)
    fireEvent.focus(mark)
    advance(TIP_DELAY_FALLBACK_MS)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.blur(mark)
    expect(visibleTip()).toHaveLength(0)
  })

  it('마우스를 올린 뒤 누른 초점은 1초를 0.8초(누른 때부터)로 당긴다 — 늦은 쪽이 이른 쪽을 밀지 않는다', () => {
    const view = render(<ControlsHelp text="설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(100)
    fireEvent.focus(mark)
    advance(800)
    expect(visibleTip()).toHaveLength(1)
  })

  it('한 번에 하나 — 새 풍선이 뜨면 앞 풍선은 닫힌다', () => {
    const view = render(
      <div>
        <ControlsHelp text="첫째" label="첫째 도움말" />
        <StlHelp text="둘째" label="둘째 도움말" />
      </div>,
    )
    fireEvent.focus(view.getByRole('button', { name: '첫째 도움말' }))
    advance(1000)
    expect(visibleTip().map((node) => node.textContent)).toEqual(['첫째'])
    fireEvent.pointerEnter(view.getByRole('button', { name: '둘째 도움말' }), { pointerType: 'mouse' })
    advance(1000)
    expect(visibleTip().map((node) => node.textContent)).toEqual(['둘째'])
  })

  it('지연은 앱 전체 값 하나(--capa-tip-delay)를 읽는다', () => {
    document.documentElement.style.setProperty('--capa-tip-delay', '400ms')
    const view = render(<ControlsHelp text="설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(399)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()).toHaveLength(1)
  })

  it('터치로 들어온 포인터는 마우스 지연을 걸지 않는다', () => {
    const view = render(<ControlsHelp text="설명" />)
    fireEvent.pointerEnter(view.getByRole('button', { name: '도움말' }), { pointerType: 'touch' })
    advance(2000)
    expect(visibleTip()).toHaveLength(0)
  })

  it('잠긴 단추 까닭 — 감싼 칸이 마우스(1초) · 초점(0.8초)을 받는다', () => {
    const view = render(
      <StButton disabled help="아직 저장할 수 없습니다">
        저장
      </StButton>,
    )
    const button = view.getByRole('button', { name: '저장' })
    expect(button.getAttribute('aria-disabled')).toBe('true')
    const wrap = button.parentElement as HTMLElement
    fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
    advance(999)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()[0]?.textContent).toBe('아직 저장할 수 없습니다')
    fireEvent.pointerLeave(wrap, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS)
    expect(visibleTip()).toHaveLength(0)
    fireEvent.focus(button)
    advance(800)
    expect(visibleTip()).toHaveLength(1)
  })

  it('꺼진 단추 자신이 표지여도 마우스 풍선이 선다 — React 는 꺼진 단추의 포인터 사건을 막지 않는다(HOME 칩 · 라인 그룹)', () => {
    function DisabledPill() {
      const tip = useTip('center')
      return (
        <>
          <button type="button" disabled aria-describedby={tip.id} {...tip.handlers}>
            칩
          </button>
          <TipBubble tip={tip} text="이 그룹 공정이 이 화면에 없습니다" />
        </>
      )
    }
    const view = render(<DisabledPill />)
    const pill = view.getByRole('button', { name: '칩' })
    fireEvent.pointerEnter(pill, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    expect(visibleTip()[0]?.textContent).toBe('이 그룹 공정이 이 화면에 없습니다')
  })

  it('팝오버 단추 풍선(help=)도 같은 부품이다 — 브라우저 title 이 아니다', () => {
    const view = render(
      <Popover label="데이터" help="불러오기 · 내보내기">
        <p>안</p>
      </Popover>,
    )
    const button = view.getByRole('button', { name: '데이터' })
    expect(button.getAttribute('title')).toBeNull()
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    advance(1000)
    expect(visibleTip()[0]?.textContent).toBe('불러오기 · 내보내기')
  })
})

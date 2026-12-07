// Purpose: 시험 — 풍선 한 부품(마우스 1초 · 키보드 초점 곧바로 · 누른 초점 0.8초 · 뗀 뒤 0.3초 닫힘 · 이어 가기 0.3초 · 줄 끝 ⓘ 누름 고정 · Esc · 한 번에 하나 · 잠긴 단추 까닭 · 앱 전체 값 하나).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { vi } from 'vitest'
import { Button as ControlsButton, Help as ControlsHelp } from './controls.tsx'
import { Help as StlHelp, Popover, StButton } from './stlike/stlike.tsx'
import { Help as TipHelp, TIP_CHAIN_MS, TIP_CLOSE_MS, TIP_DELAY_FALLBACK_MS, TIP_FOCUS_LEAD_MS, TipBubble, useTip } from './Tip.tsx'

// 이어 가기 창(앞 시험에서 닫힌 시각)이 다음 시험에 새지 않게 시험마다 가짜 시계를 한 시간씩 앞으로 둔다.
let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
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

/** 키보드로 닿은 초점(Tab) — 마지막 입력이 키이고 요소가 정말 초점을 받는다(:focus-visible). */
function keyboardFocus(node: HTMLElement) {
  fireEvent.keyDown(document.body, { key: 'Tab' })
  act(() => node.focus())
}

/** 누른 초점 — 마지막 입력이 누름이다. */
function pressFocus(node: HTMLElement) {
  fireEvent.pointerDown(node, { pointerType: 'mouse' })
  act(() => node.focus())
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

  it('st 꼴 풍선(stlike Help · controls 단추 help=)은 지금 help= 처럼 마크다운 — 굵게 · 막은 이름 역빗금 걷음, 닫힌 동안 풍선 칸 없음', () => {
    const view = render(
      <>
        <StlHelp text={'**Static**: 기준정보 · 공정 Die\\-Attach'} label="첫째 도움말" />
        <ControlsButton label="저장" help="**잠김** — 까닭" />
      </>,
    )
    const mark = view.getByRole('button', { name: '첫째 도움말' })
    expect(mark.hasAttribute('aria-describedby')).toBe(false)
    expect(document.querySelectorAll('[role="tooltip"]')).toHaveLength(0)
    fireEvent.focus(mark)
    advance(TIP_DELAY_FALLBACK_MS)
    const shown = visibleTip()
    expect(shown).toHaveLength(1)
    expect(shown[0]?.querySelector('strong')?.textContent).toBe('Static')
    expect(shown[0]?.textContent).toBe('Static: 기준정보 · 공정 Die-Attach')
    fireEvent.blur(mark)
    // 단추 help= 는 브라우저 title 이 아니라 감싼 칸이 여는 공용 풍선.
    const save = view.getByRole('button', { name: '저장' })
    expect(save.hasAttribute('title')).toBe(false)
    fireEvent.focus(save.parentElement as HTMLElement)
    advance(TIP_DELAY_FALLBACK_MS)
    expect(visibleTip()[0]?.querySelector('strong')?.textContent).toBe('잠김')
    expect(save.getAttribute('aria-describedby')).toBe(visibleTip()[0]?.id)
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

  it('키보드 초점은 곧바로, 누른 초점은 0.2초 이르게(0.8초) 뜨고 Esc · 초점 잃음이면 곧바로 닫힌다', () => {
    const view = render(<TipHelp text="맨 글 설명" markdown={false} />)
    const mark = view.getByRole('button', { name: '도움말' })
    // 맨 글 꼴(화면이 서버 글을 그대로 넘기는 자리)은 숨긴 채 늘 있어 읽기 도구가 aria-describedby 로 읽는다.
    const bubble = document.getElementById(mark.getAttribute('aria-describedby') ?? '')
    expect(bubble?.hidden).toBe(true)
    expect(bubble?.textContent).toBe('맨 글 설명')
    keyboardFocus(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Escape' })
    expect(visibleTip()).toHaveLength(0)
    act(() => mark.blur())
    pressFocus(mark)
    advance(TIP_DELAY_FALLBACK_MS - TIP_FOCUS_LEAD_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()).toHaveLength(1)
    act(() => mark.blur())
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

  it('이어 가기 — ⓘ 셋을 훑으면 첫 풍선은 1초 · 둘째 셋째는 곧바로, 닫힌 뒤 0.3초를 넘기면 다시 1초', () => {
    const view = render(
      <div>
        <ControlsHelp text="첫째" label="첫째 도움말" />
        <StlHelp text="둘째" label="둘째 도움말" />
        <TipHelp text="셋째" label="셋째 도움말" markdown={false} />
      </div>,
    )
    const [first, second, third] = ['첫째 도움말', '둘째 도움말', '셋째 도움말'].map((name) => view.getByRole('button', { name }))
    if (!first || !second || !third) throw new Error('표지 없음')
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip().map((node) => node.textContent)).toEqual(['첫째'])
    // 떠 있는 채 옆 ⓘ 로 — 앞 풍선은 곧바로 걷히고 새 풍선은 기다리지 않는다.
    fireEvent.pointerLeave(first, { pointerType: 'mouse' })
    fireEvent.pointerEnter(second, { pointerType: 'mouse' })
    expect(visibleTip().map((node) => node.textContent)).toEqual(['둘째'])
    fireEvent.pointerLeave(second, { pointerType: 'mouse' })
    fireEvent.pointerEnter(third, { pointerType: 'mouse' })
    expect(visibleTip().map((node) => node.textContent)).toEqual(['셋째'])
    // 떼면 0.3초 뒤 닫히고(그때가 창의 시작), 닫힌 지 0.3초 안이면 아직 곧바로.
    fireEvent.pointerLeave(third, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS)
    expect(visibleTip()).toHaveLength(0)
    advance(TIP_CHAIN_MS)
    fireEvent.pointerEnter(second, { pointerType: 'mouse' })
    expect(visibleTip().map((node) => node.textContent)).toEqual(['둘째'])
    // 닫힌 지 0.3초를 넘기면 다시 처음 마우스 — 1초.
    fireEvent.pointerLeave(second, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS + TIP_CHAIN_MS + 1)
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip().map((node) => node.textContent)).toEqual(['첫째'])
  })

  it('이어 가기 — Esc 로 닫은 뒤 0.3초 안은 곧바로, 그 뒤면 1초 · 처음 지나가는 마우스는 이어 가지 않는다', () => {
    const view = render(
      <div>
        <ControlsHelp text="첫째" label="첫째 도움말" />
        <StlHelp text="둘째" label="둘째 도움말" />
      </div>,
    )
    const first = view.getByRole('button', { name: '첫째 도움말' })
    const second = view.getByRole('button', { name: '둘째 도움말' })
    // 뜨기 전에 떠난 마우스는 창을 열지 않는다.
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    advance(600)
    fireEvent.pointerLeave(first, { pointerType: 'mouse' })
    fireEvent.pointerEnter(second, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip().map((node) => node.textContent)).toEqual(['둘째'])
    // Esc 로 닫고 0.3초 안 — 곧바로.
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(visibleTip()).toHaveLength(0)
    fireEvent.pointerLeave(second, { pointerType: 'mouse' })
    advance(TIP_CHAIN_MS)
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    expect(visibleTip().map((node) => node.textContent)).toEqual(['첫째'])
    // Esc 로 닫고 0.3초 뒤 — 1초.
    fireEvent.keyDown(document, { key: 'Escape' })
    fireEvent.pointerLeave(first, { pointerType: 'mouse' })
    advance(TIP_CHAIN_MS + 1)
    fireEvent.pointerEnter(second, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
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

  it('잠긴 단추 까닭 — 감싼 칸이 마우스(1초) · 키보드 초점(곧바로) · 누른 초점(0.8초)을 받는다', () => {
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
    keyboardFocus(button)
    expect(visibleTip()[0]?.textContent).toBe('아직 저장할 수 없습니다')
    act(() => button.blur())
    expect(visibleTip()).toHaveLength(0)
    pressFocus(button)
    advance(799)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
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

  it('ⓘ 풍선은 오른쪽 끝을 ⓘ 오른쪽 끝에 맞추고, 창 왼쪽으로 넘치면 왼쪽 끝을 ⓘ 왼쪽 끝에 맞춘다 — 지금 위젯 · 캡션 help 풍선', () => {
    const view = render(<TipHelp text="DEMO 도움말" markdown={false} />)
    const button = view.container.querySelector('button') as HTMLElement
    const bubble = view.container.querySelector('[role="tooltip"]') as HTMLElement
    const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect
    button.getBoundingClientRect = () => rect(697.6, 300, 14, 14)
    bubble.getBoundingClientRect = () => rect(0, 0, 680, 40)
    fireEvent.focus(button)
    advance(TIP_DELAY_FALLBACK_MS)
    expect(parseFloat(bubble.style.left)).toBeCloseTo(697.6 + 14 - 680, 3)
    fireEvent.blur(button)
    // 지금 앱 산출 결과 「계산 밖 n공정」 ⓘ 554.9 · 풍선 폭 579 → 풍선 왼쪽 끝 555(12차 통합 probe-ttl-i12c, 1440 창). 시험 창 폭 안의 같은 꼴.
    button.getBoundingClientRect = () => rect(300, 300, 14, 14)
    bubble.getBoundingClientRect = () => rect(0, 0, 579, 63)
    fireEvent.focus(button)
    advance(TIP_DELAY_FALLBACK_MS)
    expect(parseFloat(bubble.style.left)).toBeCloseTo(300, 3)
    fireEvent.blur(button)
    // 뒤집어도 창 오른쪽으로 넘치면 창 가장자리 안으로 당긴다.
    button.getBoundingClientRect = () => rect(20, 300, 14, 14)
    bubble.getBoundingClientRect = () => rect(0, 0, 2000, 63)
    fireEvent.focus(button)
    advance(TIP_DELAY_FALLBACK_MS)
    expect(bubble.style.left).toBe('8px')
  })
})

describe('줄 끝 ⓘ 누름 고정', () => {
  it('누르면 곧바로 열려 마우스가 떠나도 남고, 다시 누르면 닫힌다', () => {
    const view = render(<ControlsHelp text="설명" />)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    fireEvent.pointerDown(mark, { pointerType: 'mouse' })
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
    advance(5000)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.pointerDown(mark, { pointerType: 'mouse' })
    expect(visibleTip()).toHaveLength(1)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(0)
    // 1초를 기다려 뜬 풍선을 누르면 닫지 않고 고정한다.
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    fireEvent.click(mark)
    fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS * 2)
    expect(visibleTip()).toHaveLength(1)
  })

  it('고정한 풍선은 Esc(초점은 ⓘ 에 남음) · 바깥 누름에 닫힌다', () => {
    const view = render(
      <div>
        <ControlsHelp text="설명" />
        <button type="button">바깥</button>
      </div>,
    )
    const mark = view.getByRole('button', { name: '도움말' })
    pressFocus(mark)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Escape' })
    expect(visibleTip()).toHaveLength(0)
    expect(document.activeElement).toBe(mark)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.pointerDown(view.getByRole('button', { name: '바깥' }), { pointerType: 'mouse' })
    expect(visibleTip()).toHaveLength(0)
  })

  it('Tab 으로 닿아 떠 있는 ⓘ 에서 Enter 면 고정 · 다시 Enter 면 닫힘, Tab 으로 떠나면 닫힌다', () => {
    const view = render(<TipHelp text="DEMO 도움말" markdown={false} />)
    const mark = view.getByRole('button', { name: '도움말' })
    keyboardFocus(mark)
    expect(visibleTip()).toHaveLength(1)
    // 단추의 Enter 는 브라우저가 누름(click)으로 잇는다.
    fireEvent.keyDown(mark, { key: 'Enter' })
    fireEvent.click(mark)
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    fireEvent.pointerLeave(mark, { pointerType: 'mouse' })
    advance(TIP_CLOSE_MS * 2)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Enter' })
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(0)
    fireEvent.keyDown(mark, { key: 'Enter' })
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Tab' })
    act(() => mark.blur())
    expect(visibleTip()).toHaveLength(0)
  })

  it('고정은 ⓘ 에만 — 잠긴 단추 까닭은 눌러도 누른 초점 0.8초 그대로 · 마우스만 올리면 ⓘ 도 1초', () => {
    const view = render(
      <div>
        <StButton disabled help="아직 저장할 수 없습니다">
          저장
        </StButton>
        <ControlsHelp text="설명" />
      </div>,
    )
    const button = view.getByRole('button', { name: '저장' })
    pressFocus(button)
    fireEvent.click(button)
    advance(799)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()[0]?.textContent).toBe('아직 저장할 수 없습니다')
    act(() => button.blur())
    advance(1000)
    const mark = view.getByRole('button', { name: '도움말' })
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(visibleTip()).toHaveLength(0)
    advance(1)
    expect(visibleTip()).toHaveLength(1)
  })

  it('고정한 풍선은 굴리면 표지를 따라 다시 선다 — 고정하지 않은 풍선 자리는 연 때 한 번만 잰다', () => {
    const view = render(<TipHelp text="DEMO 도움말" markdown={false} />)
    const button = view.getByRole('button', { name: '도움말' })
    const bubble = view.container.querySelector('[role="tooltip"]') as HTMLElement
    const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect
    bubble.getBoundingClientRect = () => rect(0, 0, 200, 40)
    button.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(button)
    expect(bubble.style.top).toBe(`${300 - 10 - 40}px`)
    button.getBoundingClientRect = () => rect(400, 200, 14, 14)
    act(() => {
      window.dispatchEvent(new Event('scroll'))
    })
    expect(bubble.style.top).toBe(`${200 - 10 - 40}px`)
    expect(bubble.style.left).toBe(`${400 + 14 - 200}px`)
    fireEvent.click(button)
    // 마우스 · 초점 풍선은 굴려도 다시 재지 않는다(지금 그대로 — 떠남으로 닫힘).
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    button.getBoundingClientRect = () => rect(400, 100, 14, 14)
    act(() => {
      window.dispatchEvent(new Event('scroll'))
    })
    expect(bubble.style.top).toBe(`${200 - 10 - 40}px`)
  })
})

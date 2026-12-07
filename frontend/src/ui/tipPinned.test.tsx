// Purpose: 시험 — 고정한 줄 끝 ⓘ 풍선(shell-09 뒤 고침 · X7): Esc 는 풍선만 닫고 멈춰 둘레 팝업(팝오버 · <dialog> 팝업 · 문서 잡기 듣기)은 남고, 고정하지 않은 풍선의 Esc 는 지금처럼 흐르며, 표지가 굴려져 창 밖으로 나가면 고정 풍선이 닫힌다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useEffect } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Popover } from './stlike/stlike.tsx'
import { Help as TipHelp, TIP_DELAY_FALLBACK_MS } from './Tip.tsx'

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
})

const visibleTip = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

const rect = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect

/** 누름 고정 — 누른 초점(마지막 입력이 누름) 뒤 단추 누름. */
function pin(mark: HTMLElement) {
  fireEvent.pointerDown(mark, { pointerType: 'mouse' })
  act(() => mark.focus())
  fireEvent.click(mark)
}

/** 문서 잡기 단계 Esc 듣기(머리 칩 판 · 알림창 · 불러오기 판 꼴) — 풍선보다 먼저 달린다. */
function DocumentEscape(props: { onEscape: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') props.onEscape()
    }
    document.addEventListener('keydown', onKey, true)
    return () => document.removeEventListener('keydown', onKey, true)
  }, [props])
  return null
}

describe('고정한 ⓘ 풍선의 Esc', () => {
  it('팝오버 안 고정 풍선 — 첫 Esc 는 풍선만 닫고 팝오버 · 초점은 남고, 다음 Esc 가 팝오버를 닫는다', () => {
    const view = render(
      <Popover label="DEMO 판">
        <p>
          DEMO 칸 <TipHelp text="DEMO 도움말" markdown={false} />
        </p>
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: /DEMO 판/ }))
    const mark = view.getByRole('button', { name: '도움말' })
    pin(mark)
    expect(visibleTip()).toHaveLength(1)
    fireEvent.keyDown(mark, { key: 'Escape' })
    expect(visibleTip()).toHaveLength(0)
    expect(view.getByRole('region', { name: 'DEMO 판' })).toBeTruthy()
    expect(document.activeElement).toBe(mark)
    fireEvent.keyDown(mark, { key: 'Escape' })
    expect(view.queryByRole('region', { name: 'DEMO 판' })).toBeNull()
  })

  it('고정 풍선의 Esc 는 기본 동작을 막아(<dialog> 팝업 기본 닫기) 문서 잡기 듣기에 닿지 않는다 — 고정하지 않은 풍선은 지금처럼 흐른다', () => {
    const heard = vi.fn<() => void>()
    const view = render(
      <div>
        <DocumentEscape onEscape={heard} />
        <TipHelp text="DEMO 도움말" markdown={false} />
      </div>,
    )
    const mark = view.getByRole('button', { name: '도움말' })
    pin(mark)
    const passed = fireEvent.keyDown(mark, { key: 'Escape' })
    expect(passed).toBe(false)
    expect(heard).not.toHaveBeenCalled()
    expect(visibleTip()).toHaveLength(0)
    // 마우스로 띄운(고정 안 한) 풍선은 Esc 에 닫히고 Esc 는 둘레로 그대로 간다.
    act(() => mark.blur())
    fireEvent.pointerEnter(mark, { pointerType: 'mouse' })
    act(() => {
      vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
    })
    expect(visibleTip()).toHaveLength(1)
    const flowed = fireEvent.keyDown(document.body, { key: 'Escape' })
    expect(flowed).toBe(true)
    expect(heard).toHaveBeenCalledTimes(1)
    expect(visibleTip()).toHaveLength(0)
  })
})

describe('고정한 ⓘ 풍선과 굴림', () => {
  it('표지가 굴려져 창 밖으로 다 나가면 닫히고, 일부라도 창 안이면 따라 선다', () => {
    const view = render(<TipHelp text="DEMO 도움말" markdown={false} />)
    const mark = view.getByRole('button', { name: '도움말' })
    const bubble = view.container.querySelector('[role="tooltip"]') as HTMLElement
    bubble.getBoundingClientRect = () => rect(0, 0, 200, 40)
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    // 위 끝에 걸친 표지(일부 창 안) — 닫지 않고 따라 선다(위에 자리가 없어 아래로).
    mark.getBoundingClientRect = () => rect(400, -6, 14, 14)
    act(() => {
      window.dispatchEvent(new Event('scroll'))
    })
    expect(visibleTip()).toHaveLength(1)
    expect(bubble.style.top).toBe(`${-6 + 14 + 10}px`)
    // 위로 다 나감 — 닫힘(창 가장자리에 붙어 남지 않음).
    mark.getBoundingClientRect = () => rect(400, -40, 14, 14)
    act(() => {
      window.dispatchEvent(new Event('scroll'))
    })
    expect(visibleTip()).toHaveLength(0)
    // 아래로 다 나감도 같다.
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    mark.getBoundingClientRect = () => rect(400, window.innerHeight + 5, 14, 14)
    act(() => {
      window.dispatchEvent(new Event('scroll'))
    })
    expect(visibleTip()).toHaveLength(0)
  })
})

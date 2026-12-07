// Purpose: 알림창 칸 마우스 멈춤(개편 shell-07) — 칸 사각형 안에 마우스가 있는 동안 그 칸 시계가 멈추고 떠나면 남은 시간만큼 더 서며, 칸 자리 누름은 밑의 것에 닿고 그 칸은 곧바로 걷힌다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { AlertToasts, toastAt } from './AlertCenter.tsx'

const RULES = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3, repeat_ms: 60000 }

function note(code: string, level: AlertNote['level']): AlertNote {
  return { code, kind: 'event', level, short: code, full: code }
}

/** 칸마다 사각형을 준다(happy-dom 은 배치를 하지 않아 넓이가 0) — 아래에서 위로 40px 씩 쌓인 꼴. */
function place(root: HTMLElement): void {
  const nodes = [...root.querySelectorAll<HTMLElement>('.capa-toast')]
  nodes.forEach((node, index) => {
    const bottom = 760 - (nodes.length - 1 - index) * 40
    node.getBoundingClientRect = () => ({ left: 900, right: 1260, top: bottom - 36, bottom, width: 360, height: 36, x: 900, y: bottom - 36, toJSON: () => ({}) }) as DOMRect
  })
}

const codes = (root: HTMLElement) => [...root.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))

beforeEach(() => {
  vi.useFakeTimers()
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} }))
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('알림창 칸 마우스 멈춤', () => {
  it('칸 사각형 안에 마우스를 둔 채로는 제 시간이 지나도 남고, 나가면 남은 시간 뒤 걷힌다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('RS-02', 'check')], { title: '', href: '' }))
    place(view.container)
    act(() => vi.advanceTimersByTime(5000))
    act(() => {
      fireEvent.pointerMove(document, { clientX: 1000, clientY: 740 })
    })
    act(() => vi.advanceTimersByTime(20_000))
    expect(codes(view.container)).toEqual(['RS-02'])
    act(() => {
      fireEvent.pointerMove(document, { clientX: 400, clientY: 300 })
    })
    act(() => vi.advanceTimersByTime(9900))
    expect(codes(view.container)).toEqual(['RS-02'])
    act(() => vi.advanceTimersByTime(200))
    expect(codes(view.container)).toEqual([])
  })

  it('멈춤은 마우스가 든 칸만 — 옆 칸은 제 시간에 걷힌다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('A', 'check'), note('B', 'info')], { title: '', href: '' }))
    place(view.container)
    // 위 칸(A)에 마우스.
    act(() => {
      fireEvent.pointerMove(document, { clientX: 1000, clientY: 710 })
    })
    act(() => vi.advanceTimersByTime(9000))
    expect(codes(view.container)).toEqual(['A'])
    act(() => vi.advanceTimersByTime(30_000))
    expect(codes(view.container)).toEqual(['A'])
  })

  it('칸 자리를 누르면 그 누름은 밑의 단추에 그대로 닿고(막지 않음) 그 칸은 곧바로 걷힌다', () => {
    const pressed = vi.fn<() => void>()
    const view = render(
      <>
        <button type="button" onClick={pressed}>
          밑의 단추
        </button>
        <AlertToasts levels={{}} popups={RULES} />
      </>,
    )
    act(() => alertsStore.getState().ingest([note('RS-02', 'check'), note('RS-05', 'check')], { title: '', href: '' }))
    place(view.container)
    const under = view.getByRole('button', { name: '밑의 단추' })
    // 칸은 누름을 받지 않으므로(pointer-events:none) 누름의 대상은 밑의 단추다 — 자리만 아래 칸(RS-05) 사각형 안.
    let prevented = true
    act(() => {
      const down = new PointerEvent('pointerdown', { bubbles: true, cancelable: true, clientX: 1000, clientY: 750 })
      under.dispatchEvent(down)
      prevented = down.defaultPrevented
      fireEvent.click(under, { clientX: 1000, clientY: 750 })
    })
    expect(prevented).toBe(false)
    expect(pressed).toHaveBeenCalledTimes(1)
    expect(codes(view.container)).toEqual(['RS-02'])
    // 남은 칸은 제 시간에 걷힌다.
    act(() => vi.advanceTimersByTime(15_100))
    expect(codes(view.container)).toEqual([])
  })

  it('마우스가 창 밖으로 나가면 멈춘 칸은 남은 시간을 다시 센다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    place(view.container)
    act(() => {
      fireEvent.pointerMove(document, { clientX: 1000, clientY: 740 })
    })
    act(() => vi.advanceTimersByTime(60_000))
    expect(codes(view.container)).toEqual(['FL-01'])
    act(() => {
      document.dispatchEvent(new PointerEvent('pointerout', { bubbles: true, relatedTarget: null }))
    })
    act(() => vi.advanceTimersByTime(7900))
    expect(codes(view.container)).toEqual(['FL-01'])
    act(() => vi.advanceTimersByTime(200))
    expect(codes(view.container)).toEqual([])
  })

  it('반복으로 다시 선 「×n」 칸도 마우스가 든 동안 멈춘다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(10_000))
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    place(view.container)
    act(() => {
      fireEvent.pointerMove(document, { clientX: 1000, clientY: 740 })
    })
    act(() => vi.advanceTimersByTime(40_000))
    expect(view.container.querySelector('.capa-toast-times')?.textContent).toBe('×2')
    act(() => {
      fireEvent.pointerMove(document, { clientX: 10, clientY: 10 })
    })
    act(() => vi.advanceTimersByTime(15_100))
    expect(codes(view.container)).toEqual([])
  })

  it('넓이가 없는 칸(그리기 전)은 마우스 자리로 잡지 않는다', () => {
    const node = document.createElement('div')
    node.getBoundingClientRect = () => ({ left: 0, right: 0, top: 0, bottom: 0, width: 0, height: 0, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect
    expect(toastAt(new Map([['a', node]]), 0, 0)).toBeNull()
  })
})

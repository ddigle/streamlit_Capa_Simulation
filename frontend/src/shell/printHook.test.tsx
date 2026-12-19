// Purpose: 시험 — 머리 띠 Print 와 화면 인쇄의 이음: 보이는 화면이 건 인쇄만 불리고(걷히면 빠짐 · 다른 화면 이름이면 안 불림), 건 것이 없으면 머리 띠 Print 는 브라우저 인쇄 그대로다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { HeaderBand } from './HeaderBand.tsx'
import { currentScreen, runScreenPrint, useScreenPrint } from './printHook.ts'

function Hooked(props: { screen: string; print: (() => void) | null }) {
  useScreenPrint(props.screen, props.print)
  return null
}

function band() {
  const noop = () => undefined
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <HeaderBand lines={undefined} alarm={{ label: 'Alarm', aria: 'Alarm', unread: 0 }} theme="light" guide onGuide={noop} onAlarm={noop} onTheme={noop} onSidebar={noop} />
    </QueryClientProvider>,
  )
}

let browserPrint = vi.fn<() => void>()
beforeEach(() => {
  browserPrint = vi.fn<() => void>()
  vi.stubGlobal('print', browserPrint)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.history.replaceState(null, '', '/')
})

describe('화면 인쇄 갈고리', () => {
  it('건 화면 이름으로만 불리고, 걷히면(숨은 탭 · 떠남) 빠진다', () => {
    const print = vi.fn<() => void>()
    const view = render(<Hooked screen="improve_report" print={print} />)
    expect(runScreenPrint('improve_cards')).toBe(false)
    expect(runScreenPrint(null)).toBe(false)
    expect(runScreenPrint('improve_report')).toBe(true)
    expect(print).toHaveBeenCalledTimes(1)
    view.rerender(<Hooked screen="improve_report" print={null} />)
    expect(runScreenPrint('improve_report')).toBe(false)
    view.rerender(<Hooked screen="improve_report" print={print} />)
    view.unmount()
    expect(runScreenPrint('improve_report')).toBe(false)
  })

  it('지금 주소의 화면 id — 코어 화면이 아니면 null', () => {
    window.history.replaceState(null, '', '/improve_report')
    expect(currentScreen()).toBe('improve_report')
    window.history.replaceState(null, '', '/mod-demo_x/page')
    expect(currentScreen()).toBeNull()
  })

  it('머리 띠 Print — 지금 화면이 건 인쇄가 있으면 그것, 없으면 브라우저 인쇄', () => {
    const report = vi.fn<() => void>()
    render(<Hooked screen="improve_report" print={report} />)
    const view = band()
    const button = view.container.querySelector('[data-key=print_button]') as HTMLElement
    window.history.replaceState(null, '', '/improve_report')
    fireEvent.click(button)
    expect([report.mock.calls.length, browserPrint.mock.calls.length]).toEqual([1, 0])
    window.history.replaceState(null, '', '/improve_cards')
    fireEvent.click(button)
    expect([report.mock.calls.length, browserPrint.mock.calls.length]).toEqual([1, 1])
  })
})

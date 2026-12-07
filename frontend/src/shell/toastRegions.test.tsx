// Purpose: 알림창 읽기 구역 둘(개편 shell-08) — 안내 칸 글은 role=status(polite), 확인 필요 · 조치 필요 · 오류 칸 글은 role=alert 구역에 들고, 보이는 쌓임 · 차례는 한 줄 그대로다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { AlertToasts } from './AlertCenter.tsx'

const LEVELS = { info: '알림', check: '확인 필요', action: '조치 필요', error: '오류' }
const RULES = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3, repeat_ms: 60000 }

function note(code: string, level: AlertNote['level']): AlertNote {
  return { code, kind: 'event', level, short: `${code} 글`, full: `${code} 글` }
}

const said = (region: HTMLElement) => [...region.querySelectorAll('.capa-alert-said')].map((node) => node.textContent)

beforeEach(() => {
  vi.useFakeTimers()
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} }))
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('알림창 읽기 구역', () => {
  it('두 구역은 칸이 없을 때도 서 있다(처음부터 있어야 더한 글이 읽힘) — 차례 구역은 output(role status) · polite, 곧바로 구역은 alert', () => {
    const view = render(<AlertToasts levels={LEVELS} popups={RULES} />)
    const status = view.getByTestId('capa-toasts-status')
    const urgent = view.getByTestId('capa-toasts-alert')
    // <output> 은 암묵 role status(HTML-AAM) — 차례대로(polite) 읽힌다.
    expect([status.tagName, status.getAttribute('aria-live')]).toEqual(['OUTPUT', 'polite'])
    expect(urgent.getAttribute('role')).toBe('alert')
    expect(said(status)).toEqual([])
    expect(said(urgent)).toEqual([])
  })

  it('안내는 차례 구역, 확인 필요 · 조치 필요 · 오류는 곧바로 구역 — 보이는 쌓임은 들어온 차례 그대로 한 줄', () => {
    const view = render(<AlertToasts levels={LEVELS} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('A', 'check'), note('B', 'check'), note('C', 'check')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('D', 'error')], { title: '', href: '' }))
    const stack = view.getByTestId('capa-toasts')
    expect([...stack.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))).toEqual(['B', 'C', 'FL-01', 'D'])
    expect(said(view.getByTestId('capa-toasts-status'))).toEqual(['알림 FL-01 글'])
    expect(said(view.getByTestId('capa-toasts-alert'))).toEqual(['확인 필요 B 글', '확인 필요 C 글', '오류 D 글'])
    // 같은 글이 두 번 읽히지 않게 보이는 쌓임은 읽기에서 빠진다(구역 밖 · 칸 꼴은 그대로).
    expect(stack.getAttribute('aria-hidden')).toBe('true')
    expect(stack.hasAttribute('aria-live')).toBe(false)
  })

  it('칸이 걷히면 구역 글도 걷히고, 「×n」 으로 다시 선 칸은 새 줄로 다시 읽힌다', () => {
    const view = render(<AlertToasts levels={LEVELS} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    const urgent = view.getByTestId('capa-toasts-alert')
    const first = urgent.querySelector('.capa-alert-said')
    act(() => alertsStore.getState().ingest([note('TAB-01', 'action')], { title: '', href: '' }))
    expect(said(urgent)).toEqual(['조치 필요 TAB-01 글 ×2'])
    expect(urgent.querySelector('.capa-alert-said')).not.toBe(first)
    act(() => vi.advanceTimersByTime(15_100))
    expect(said(urgent)).toEqual([])
  })
})

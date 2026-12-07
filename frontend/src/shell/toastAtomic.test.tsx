// Purpose: 알림창 읽기 구역 둘(role status · role alert)이 aria-atomic="false" 라 새 칸이 들 때 구역 글 전체를 다시 읽지 않는다(개편 1차 L17 — shell-08 남은 몫 X6). 보이는 쌓임은 그대로.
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

beforeEach(() => {
  vi.useFakeTimers()
  act(() => alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} }))
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('알림창 읽기 구역 aria-atomic', () => {
  it('두 구역 모두 aria-atomic="false" — 칸이 없을 때도 · 칸이 들어 줄이 늘어도 그대로다', () => {
    const view = render(<AlertToasts levels={LEVELS} popups={RULES} />)
    const status = view.getByTestId('capa-toasts-status')
    const urgent = view.getByTestId('capa-toasts-alert')
    expect([status.getAttribute('aria-atomic'), urgent.getAttribute('aria-atomic')]).toEqual(['false', 'false'])
    act(() => alertsStore.getState().ingest([note('A', 'check')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    act(() => alertsStore.getState().ingest([note('B', 'error')], { title: '', href: '' }))
    expect(urgent.querySelectorAll('.capa-alert-said')).toHaveLength(2)
    expect(status.querySelectorAll('.capa-alert-said')).toHaveLength(1)
    expect([status.getAttribute('aria-atomic'), urgent.getAttribute('aria-atomic')]).toEqual(['false', 'false'])
    // 읽기 구역의 다른 칸(차례 · 곧바로 · 숨김 꼴)은 그대로다.
    expect([status.tagName, status.getAttribute('aria-live'), urgent.getAttribute('role')]).toEqual(['OUTPUT', 'polite', 'alert'])
    expect([status.className, urgent.className]).toEqual(['capa-sr-only', 'capa-sr-only'])
  })
})

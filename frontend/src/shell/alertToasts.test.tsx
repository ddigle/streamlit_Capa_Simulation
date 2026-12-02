// Purpose: 알림창 규칙 — 칸마다 제 단계 시간 뒤 걷히고(새 칸이 앞 칸 시계를 다시 세우지 않음), 상한 3칸을 넘지 않는다(B9).
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { AlertToasts } from './AlertCenter.tsx'

const RULES = { ms: { info: 8000, check: 15000, action: 15000, error: 15000 }, limit: 3 }

function note(code: string, level: AlertNote['level']): AlertNote {
  return { code, kind: 'event', level, short: code, full: code }
}

beforeEach(() => {
  vi.useFakeTimers()
  act(() => {
    for (const id of alertsStore.getState().toasts) alertsStore.getState().dismiss(id)
  })
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('알림창', () => {
  it('새 칸이 와도 앞 칸은 제 시간(안내 8초)에 걷힌다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() => alertsStore.getState().ingest([note('FL-01', 'info')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(5000))
    act(() => alertsStore.getState().ingest([note('FL-02', 'info')], { title: '', href: '' }))
    act(() => vi.advanceTimersByTime(3500))
    const codes = [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    expect(codes).toEqual(['FL-02'])
  })

  it('경고 · 오류는 15초, 상한 3칸을 넘으면 오래된 칸부터 걷는다', () => {
    const view = render(<AlertToasts levels={{}} popups={RULES} />)
    act(() =>
      alertsStore
        .getState()
        .ingest([note('A', 'error'), note('B', 'check'), note('C', 'info'), note('D', 'action')], { title: '', href: '' }),
    )
    const codes = () => [...view.container.querySelectorAll('.capa-toast')].map((node) => node.getAttribute('data-code'))
    expect(codes()).toEqual(['B', 'C', 'D'])
    act(() => vi.advanceTimersByTime(9000))
    expect(codes()).toEqual(['B', 'D'])
    act(() => vi.advanceTimersByTime(7000))
    expect(codes()).toEqual([])
  })
})

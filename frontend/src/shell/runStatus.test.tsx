// Purpose: 회차 표지(RunStatus) — 지금 Streamlit 상태 표지처럼 회차 0.5초 뒤 서고 · 0.2초에 걷히고 · 짧은 회차엔 서지 않으며 · HOME 제 값 받기에는 감추고 · Stop 은 그 화면 질의를 걷는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { writeStore } from '../api/writeWatch.ts'
import { LEAVE_MS, RUN_DELAY_MS, RunStatus, useRunPhase } from './RunStatus.tsx'

beforeEach(() => {
  vi.useFakeTimers()
  writeStore.setState({ pending: 0 })
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('회차 표지 단계(지금 StatusWidget 500ms · 200ms)', () => {
  it('회차가 0.5초를 넘으면 서고, 끝나면 0.2초 흐린 뒤 걷힌다', () => {
    const view = renderHook(({ busy }) => useRunPhase(busy), { initialProps: { busy: true } })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS - 1))
    expect(view.result.current).toBe('hidden')
    act(() => vi.advanceTimersByTime(1))
    expect(view.result.current).toBe('shown')
    view.rerender({ busy: false })
    act(() => vi.advanceTimersByTime(0))
    expect(view.result.current).toBe('leaving')
    act(() => vi.advanceTimersByTime(LEAVE_MS))
    expect(view.result.current).toBe('hidden')
  })

  it('0.5초 안에 끝난 회차는 서지 않는다', () => {
    const view = renderHook(({ busy }) => useRunPhase(busy), { initialProps: { busy: true } })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS - 100))
    view.rerender({ busy: false })
    act(() => vi.advanceTimersByTime(1000))
    expect(view.result.current).toBe('hidden')
  })
})

function withClient(client: QueryClient) {
  return function Wrapper(props: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
  }
}

describe('회차 표지 자리 · Stop', () => {
  it('보이는 화면 몫 질의가 돌면 0.5초 뒤 달리는 사람 · Stop, Stop 은 그 화면 질의만 걷고 표지가 걷힌다', async () => {
    const client = new QueryClient()
    const never = () => new Promise<unknown>(() => undefined)
    void client.prefetchQuery({ queryKey: ['voc', 'view'], queryFn: never })
    void client.prefetchQuery({ queryKey: ['shell', 'status', 'r1'], queryFn: never })
    const cancel = vi.spyOn(client, 'cancelQueries')
    const view = render(<RunStatus active="voc" />, { wrapper: withClient(client) })
    expect(view.queryByTestId('capa-run-status')).toBeNull()
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS))
    const status = view.getByTestId('capa-run-status')
    expect(status.querySelector('svg[aria-label="Running..."]')).not.toBeNull()
    const stop = view.getByRole('button', { name: 'Stop' })
    fireEvent.click(stop)
    expect(cancel).toHaveBeenCalledTimes(1)
    const predicate = cancel.mock.calls[0]?.[0]?.predicate
    expect(predicate?.({ queryKey: ['voc', 'view'] } as never)).toBe(true)
    expect(predicate?.({ queryKey: ['shell', 'status', 'r1'] } as never)).toBe(false)
    // 걷힌 질의는 곧 멈춰 회차가 끝난다 — 표지는 흐리며 걷힌다(지금 Stop 뒤 NOT_RUNNING).
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(view.getByTestId('capa-run-status').getAttribute('data-phase')).toBe('leaving')
    act(() => vi.advanceTimersByTime(LEAVE_MS))
    expect(view.queryByTestId('capa-run-status')).toBeNull()
  })

  it('껍데기 질의만 돌면 서지 않고, 쓰기가 돌면 선다', () => {
    const client = new QueryClient()
    void client.prefetchQuery({ queryKey: ['shell', 'status', 'r1'], queryFn: () => new Promise<unknown>(() => undefined) })
    const view = render(<RunStatus active="voc" />, { wrapper: withClient(client) })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS * 2))
    expect(view.queryByTestId('capa-run-status')).toBeNull()
    act(() => writeStore.setState({ pending: 1 }))
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS))
    expect(view.getByTestId('capa-run-status')).toBeTruthy()
  })

  it('HOME 이 제 값을 받는 동안은 감춘다(지금 HOME 진행 막대 자리)', () => {
    const client = new QueryClient()
    void client.prefetchQuery({ queryKey: ['home', 'view'], queryFn: () => new Promise<unknown>(() => undefined) })
    const view = render(<RunStatus active="home" />, { wrapper: withClient(client) })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS * 2))
    expect(view.queryByTestId('capa-run-status')).toBeNull()
  })
})

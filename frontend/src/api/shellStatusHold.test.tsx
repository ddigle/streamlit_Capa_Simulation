// Purpose: 껍데기 상태 — 리비전 · 조회기간을 바꿔 새 상태를 받는 동안 앞 상태를 둔다(사이드바 조회 조건 패널이 그 사이 사라지지 않게 — 지금 앱 회차).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useShellStatus } from './queries.ts'

afterEach(() => vi.unstubAllGlobals())

function answer(period: string): Response {
  return new Response(JSON.stringify({ data: { period } }), { status: 200, headers: { 'content-type': 'application/json', 'X-Capa-Api': '1' } })
}

describe('껍데기 상태 다시 받기', () => {
  it('조회기간을 바꾸면 새 답이 올 때까지 앞 답을 내준다(빈 패널 없음)', async () => {
    let release: (value: Response) => void = () => {}
    const fetches: string[] = []
    vi.stubGlobal('fetch', (url: string) => {
      fetches.push(url)
      if (fetches.length === 1) return Promise.resolve(answer('앞'))
      return new Promise<Response>((resolve) => {
        release = resolve
      })
    })
    const client = new QueryClient()
    const wrapper = (props: { children: ReactNode }) => <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
    const view = renderHook((source: { revision: string | null; period: [number, number] | null }) => useShellStatus(source), {
      wrapper,
      initialProps: { revision: 'r3', period: [202611, 202710] },
    })
    await waitFor(() => expect(view.result.current.data).toEqual({ period: '앞' }))
    view.rerender({ revision: 'r3', period: [202612, 202711] })
    expect(view.result.current.isFetching).toBe(true)
    expect(view.result.current.data).toEqual({ period: '앞' })
    expect(view.result.current.isPlaceholderData).toBe(true)
    release(answer('새'))
    await waitFor(() => expect(view.result.current.data).toEqual({ period: '새' }))
  })
})

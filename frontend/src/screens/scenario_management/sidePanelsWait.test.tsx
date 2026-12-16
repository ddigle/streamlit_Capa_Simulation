// Purpose: 시험 — 목록 관리 오른쪽 칸 「공식 이력」 이 처음 받는 동안만 뼈대를 세운다 — 답이 왔는데 표가 없으면 뼈대가 남지 않는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HistoryPanel } from './SidePanels.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('공식 이력 칸', () => {
  it('받는 동안은 뼈대, 표가 없는 답이 오면 빈 칸이다', async () => {
    let answer: (response: Response) => void = () => undefined
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>((resolve) => (answer = resolve))),
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const { container } = render(
      <QueryClientProvider client={client}>
        <HistoryPanel />
      </QueryClientProvider>,
    )
    expect(container.querySelector('.kit-loading')).not.toBeNull()
    answer(new Response(JSON.stringify({ data: { blocks: {} }, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } }))
    await waitFor(() => expect(container.querySelector('.kit-loading')).toBeNull())
    expect(container.textContent).toBe('')
  })
})

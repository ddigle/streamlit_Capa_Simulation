// Purpose: 시험 — 그림 창구 받기 — 테마.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useFigureBundle } from './useFigure.ts'

const asked: string[] = []

function answer(url: string): Response {
  asked.push(url)
  const theme = new URL(url, 'http://capa.local').searchParams.get('theme')
  const body = { data: { blocks: {}, meta: { theme } }, alerts: [], versions: {} }
  return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

function Heatmap() {
  const bundle = useFigureBundle('/figures/calculation-result/securement-heatmap', { from: '202601', process: ['A', 'B'] })
  return <output>{String(bundle.data?.meta.theme ?? 'none')}</output>
}

beforeEach(() => {
  asked.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => answer(url)),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  document.documentElement.removeAttribute('data-theme')
})

describe('그림 창구 받기 — 테마', () => {
  it('문서 테마를 질의 · 쿼리 키에 싣고, 바깥 틀이 테마를 바꾸면 그 테마로 다시 받는다', async () => {
    document.documentElement.setAttribute('data-theme', 'light')
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <Heatmap />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe('light'))
    expect(asked).toEqual(['/api/v1/figures/calculation-result/securement-heatmap?from=202601&process=A&process=B&theme=light'])
    await act(async () => {
      document.documentElement.setAttribute('data-theme', 'dark')
      await Promise.resolve()
    })
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe('dark'))
    expect(asked).toHaveLength(2)
    expect(asked[1]).toContain('theme=dark')
    expect(client.getQueryCache().getAll()).toHaveLength(2)
  })
})

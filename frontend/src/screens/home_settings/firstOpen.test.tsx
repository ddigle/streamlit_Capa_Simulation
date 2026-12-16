// Purpose: 「HOME 설정」 팝업 처음 열기 — 답이 오기 전 본문은 받는 중 뼈대뿐이다(스피너 · 글 없음 — UI-PRF-05).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HomeSettingsDialog } from './index.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('「HOME 설정」 처음 열기', () => {
  it('받는 동안 스피너 · 글 없이 받는 중 뼈대만', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <HomeSettingsDialog open source={{ revision: 'r1', period: [202601, 202602] }} toggles={null} />
      </QueryClientProvider>,
    )
    const body = view.container.querySelector('.hs-dialog-body')
    expect(body?.querySelector('.hs-spin')).toBeNull()
    expect(body?.textContent).toBe('')
    expect(body?.querySelector('.kit-loading[aria-busy=true]')).not.toBeNull()
  })
})

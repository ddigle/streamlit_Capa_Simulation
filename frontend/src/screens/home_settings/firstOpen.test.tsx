// Purpose: 「HOME 설정」 팝업 처음 열기 — 답이 오기 전 본문은 스피너 없이 빈 자리다(지금 앱 st.dialog 도 회차가 닿기 전 빈 자리 · 스피너 없음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HomeSettingsDialog } from './index.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('「HOME 설정」 처음 열기', () => {
  it('받는 동안 스피너 아이콘 없이 빈 본문(읽는 중 표지만)', () => {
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
    expect(body?.querySelector('[aria-busy=true]')).not.toBeNull()
  })
})

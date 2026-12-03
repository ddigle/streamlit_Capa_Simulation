// Purpose: 시험 — HOME 주요공정 히트맵 팝업이 열 때마다 공용 프리셋을 다시 받는다(남이 바꾼 이름이 옛 이름으로 남지 않음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createElement } from 'react'
import { homeStore, HOME_TOGGLE_DEFAULTS } from '../../state/home.ts'
import type { HomeView } from './api.ts'
import { KeyProcessDialog } from './HomeDialogs.tsx'

type Item = { name: string; preview: string }

let served: Item[] = []
let calls: string[] = []

function envelope(items: Item[]): Response {
  const body = {
    data: {
      blocks: { 'home/key_process.presets': { title: '주요공정 히트맵', applied: items[0]?.name ?? null, items } },
      meta: { period: [202601, 202612], revision: 'r1', source: 'revision:r1' },
    },
  }
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

const VIEW: HomeView = {
  toggles: { ...HOME_TOGGLE_DEFAULTS },
  basis: null,
  preset: 'A 그룹',
  include: null,
  seen: null,
  comparison: null,
  theme: 'light',
}

beforeEach(() => {
  served = [
    { name: 'A 그룹', preview: '1공정 · DEMO_Chip_Attach' },
    { name: 'B 그룹', preview: '1공정 · DEMO_Final_Test' },
  ]
  calls = []
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      calls.push(String(input))
      return Promise.resolve(envelope(served))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function dialog(client: QueryClient, open: boolean) {
  return createElement(
    QueryClientProvider,
    { client },
    createElement(KeyProcessDialog, { open, source: { revision: 'r1', period: [202601, 202612] }, view: VIEW }),
  )
}

describe('주요공정 히트맵 팝업', () => {
  it('열 때마다 프리셋 창구를 다시 불러 그 사이 바뀐 이름을 싣는다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(dialog(client, true))
    await screen.findByLabelText('B 그룹')
    expect(calls.filter((url) => url.includes('/api/v1/views/home/key-process-presets?'))).toHaveLength(1)
    expect(calls[0]).toContain('preset=A+%EA%B7%B8%EB%A3%B9')

    // 닫힌 동안 다른 세션이 「B 그룹」 을 「B 그룹 새 이름」 으로 바꾸고 「C 그룹」 을 만들었다.
    view.rerender(dialog(client, false))
    served = [
      { name: 'A 그룹', preview: '1공정 · DEMO_Chip_Attach' },
      { name: 'B 그룹 새 이름', preview: '2공정 · DEMO_Final_Test · DEMO_Wafer_Inspect' },
      { name: 'C 그룹', preview: '1공정 · DEMO_Wafer_Inspect' },
    ]
    view.rerender(dialog(client, true))
    await screen.findByLabelText('B 그룹 새 이름')
    expect(screen.queryByLabelText('B 그룹')).toBeNull()
    expect(screen.getByText('2공정 · DEMO_Final_Test · DEMO_Wafer_Inspect')).toBeTruthy()
    expect(calls.filter((url) => url.includes('/key-process-presets?'))).toHaveLength(2)
  })

  it('받기 전에는 옛 목록이 아니라 「불러오는 중…」 이고, 고르면 그 이름으로 적용하고 닫는다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    homeStore.getState().open('key_process')
    render(dialog(client, true))
    expect(screen.getByText('불러오는 중…')).toBeTruthy()
    const second = await screen.findByLabelText('B 그룹')
    await act(async () => {
      fireEvent.click(second)
    })
    await waitFor(() => expect(homeStore.getState().preset).toBe('B 그룹'))
    expect(homeStore.getState().openDialog).toBeNull()
  })
})

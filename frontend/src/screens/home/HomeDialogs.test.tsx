// Purpose: 시험 — HOME 주요공정 히트맵 팝업이 열 때마다 공용 프리셋을 다시 받고(남이 바꾼 이름이 옛 이름으로 남지 않음), 다시 여는 동안 앞 목록을 흐리게 먼저 보인다.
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

  it('처음 열기는 받기 전에 받는 중 뼈대(앞 목록 없음)이고, 고르면 그 이름으로 적용하고 닫는다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    homeStore.getState().open('key_process')
    render(dialog(client, true))
    expect(screen.getByRole('status', { name: '불러오는 중' })).toBeTruthy()
    const second = await screen.findByLabelText('B 그룹')
    await act(async () => {
      fireEvent.click(second)
    })
    await waitFor(() => expect(homeStore.getState().preset).toBe('B 그룹'))
    expect(homeStore.getState().openDialog).toBeNull()
  })

  it('두 번째 열기는 받는 동안 앞 목록을 흐리게(낡음 표지 · aria-busy) 먼저 보이고 고르기를 받지 않으며, 받으면 새 이름으로 갈아 끼운다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    homeStore.getState().open('key_process')
    const view = render(dialog(client, true))
    await screen.findByLabelText('B 그룹')
    expect(screen.getByRole('radiogroup', { name: '프리셋' }).hasAttribute('data-stale')).toBe(false)
    view.rerender(dialog(client, false))
    // 닫힌 동안 다른 세션이 「B 그룹」 을 「B 그룹 새 이름」 으로 바꿨다 — 다시 열 때의 답은 늦게 온다.
    let release: () => void = () => undefined
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        calls.push(String(input))
        const next = envelope([
          { name: 'A 그룹', preview: '1공정 · DEMO_Chip_Attach' },
          { name: 'B 그룹 새 이름', preview: '1공정 · DEMO_Final_Test' },
        ])
        return new Promise<Response>((resolve) => {
          release = () => resolve(next)
        })
      }),
    )
    act(() => homeStore.getState().open('key_process'))
    view.rerender(dialog(client, true))
    expect(screen.queryByRole('status', { name: '불러오는 중' })).toBeNull()
    const group = screen.getByRole('radiogroup', { name: '프리셋' })
    expect(group.getAttribute('data-stale')).toBe('true')
    expect(group.getAttribute('aria-busy')).toBe('true')
    // 흐린 앞 목록의 이름은 고르지 않는다(남이 바꿨을 수 있는 낡은 이름) — 적용도 닫힘도 없다.
    const before = homeStore.getState().preset
    await act(async () => {
      fireEvent.click(screen.getByLabelText(before === 'B 그룹' ? 'A 그룹' : 'B 그룹'))
    })
    expect(homeStore.getState().preset).toBe(before)
    expect(homeStore.getState().openDialog).toBe('key_process')
    await act(async () => {
      release()
    })
    await screen.findByLabelText('B 그룹 새 이름')
    expect(screen.queryByLabelText('B 그룹')).toBeNull()
    const fresh = screen.getByRole('radiogroup', { name: '프리셋' })
    expect(fresh.hasAttribute('data-stale')).toBe(false)
    expect(fresh.hasAttribute('aria-busy')).toBe(false)
    expect(calls.filter((url) => url.includes('/key-process-presets?'))).toHaveLength(2)
    await act(async () => {
      fireEvent.click(screen.getByLabelText('B 그룹 새 이름'))
    })
    await waitFor(() => expect(homeStore.getState().preset).toBe('B 그룹 새 이름'))
    expect(homeStore.getState().openDialog).toBeNull()
  })
})

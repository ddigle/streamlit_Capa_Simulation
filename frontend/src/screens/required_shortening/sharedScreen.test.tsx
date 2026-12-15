// Purpose: 시험 — 필요 단축 일정 화면째: 다른 화면에서 고른 공정 하나를 강조로 묻고(질의 highlight_from=shared) 공정 선택 · 쓰기는 건드리지 않으며, 「강조 끄기」 가 그 강조만 끄는 것(공용 값 그대로) · 화면 탭 표지.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { markOf, sharedProcessStore } from '../../state/sharedProcess.ts'
import RequiredShortening from './index.tsx'

const SCREEN = 'required_shortening'
let asked: { method: string; query: URLSearchParams }[] = []

beforeEach(() => {
  asked = []
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
  screenValues.setState({ values: {} })
  appStore.setState({ revision: 'r1', period: [202611, 202701], resolved: true, screenConditions: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const query = new URL(String(input), 'http://x').searchParams
      asked.push({ method: init?.method ?? 'GET', query })
      const process = query.get('highlight')
      const blocks = {
        [`${SCREEN}/title`]: { items: ['필요 단축 일정'] },
        [`${SCREEN}/shared_process`]: { options: ['Saw', 'DA', 'Mold'] },
        [`${SCREEN}/highlight`]: process
          ? { process, matched: true, inScope: true, icon: null, text: `${query.get('highlight_origin') ?? ''} 에서 고른 공정`, off: '강조 끄기' }
          : null,
      }
      return new Response(JSON.stringify({ data: { blocks, meta: { revision: 'r1', level: 1.1, basis: 'Static', months: [] } }, alerts: [], versions: {} }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      })
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const last = () => {
  const query = asked.at(-1)?.query
  return [query?.get('highlight'), query?.get('highlight_from'), query?.get('highlight_origin'), query?.has('processes')]
}

describe('필요 단축 일정 화면 — 공용 공정 하나', () => {
  it('강조로 다시 묻고, 「강조 끄기」 는 이 화면의 강조만 끈다', async () => {
    act(() => sharedProcessStore.getState().publishFromHome(['Mold'], ['Saw', 'DA', 'Mold', 'PMC']))
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <RequiredShortening />
      </QueryClientProvider>,
    )
    const off = await waitFor(() => screen.getByRole('button', { name: /강조 끄기/ }))
    expect(last()).toEqual(['Mold', 'shared', 'HOME', false])
    expect(markOf(sharedProcessStore.getState(), SCREEN)).toMatchObject({ on: true, inside: ['Mold'] })
    fireEvent.click(off)
    await waitFor(() => expect(screen.queryByRole('button', { name: /강조 끄기/ })).toBeNull())
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['Mold'], origin: 'HOME' })
    expect(markOf(sharedProcessStore.getState(), SCREEN)).toMatchObject({ on: false })
    expect(asked.filter((call) => call.method !== 'GET')).toEqual([])
  })
})

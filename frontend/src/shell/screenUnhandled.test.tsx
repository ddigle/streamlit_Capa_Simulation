// Purpose: 시험 — 그 화면 몫 창구(읽기 · 쓰기)가 처리 못 한 오류(500 unhandled)로 끝나면 그 화면만 멈춤 판(지금 page_failure_card)이 서고, 서버에 종류 · 첫 줄을 적고, 「다시 시도」 가 그 화면 질의를 처음 꼴로 되돌린다.
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, UNHANDLED_CODE } from '../api/client.ts'
import { noteLastFailure, noteScreenFailure, screenFailures } from '../state/screenFailures.ts'
import { ScreenHost, unhandledIn } from './ScreenHost.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenFailures.setState({ notes: {}, last: null, seq: 0 })
})

const PANEL = {
  headline: '이 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다',
  icon: 'error',
  retry: '다시 시도',
  contact: null,
  reference: '참고 ABCD1234 · 2026-12-05 00:00 UTC · ZeroDivisionError',
  ref: 'ABCD1234',
  fold: null,
}

function stubServer() {
  const calls: unknown[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_url: string, init?: RequestInit) => {
      calls.push(JSON.parse(String(init?.body ?? 'null')))
      return new Response(JSON.stringify({ data: PANEL, alerts: [], versions: {} }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      })
    }),
  )
  return calls
}

function Screen(props: { fail: () => boolean }) {
  const query = useQuery({
    queryKey: ['voc', 'view'],
    queryFn: async () => {
      if (props.fail()) throw new ApiError(500, 'http', UNHANDLED_CODE, PANEL.headline, { kind: 'ZeroDivisionError', line: '0 으로 나눔' })
      return '본문'
    },
  })
  return <div>{query.data ?? '받는 중'}</div>
}

function wrap(client: QueryClient, children: ReactNode) {
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

describe('창구가 처리 못 한 오류 → 화면 멈춤 판(T12)', () => {
  it('그 화면 질의만 판으로 바꾸고 종류 · 첫 줄을 적으며, 다시 시도는 그 화면 질의를 처음 꼴로', async () => {
    const calls = stubServer()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    let failing = true
    const view = render(
      wrap(
        client,
        <ScreenHost tabKey="voc" label="VOC" active>
          <Screen fail={() => failing} />
        </ScreenHost>,
      ),
    )
    await waitFor(() => expect(view.getByText(PANEL.reference)).toBeTruthy())
    expect(calls).toEqual([{ screen: 'voc', kind: 'ZeroDivisionError', message: '0 으로 나눔', frames: [] }])
    expect(unhandledIn(client.getQueryCache(), 'voc')?.failure.kind).toBe('ZeroDivisionError')
    expect(unhandledIn(client.getQueryCache(), 'home')).toBeNull()
    failing = false
    fireEvent.click(view.getByRole('button', { name: PANEL.retry }))
    await waitFor(() => expect(view.getByText('본문')).toBeTruthy())
    expect(view.queryByTestId('capa-screen-error')).toBeNull()
  })

  it('거절(4xx · 다른 코드)과 판 밖 질의는 화면이 그린다 — 판을 세우지 않는다', async () => {
    stubServer()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    function Refused() {
      const query = useQuery({
        queryKey: ['voc', 'view', 'refused'],
        queryFn: async (): Promise<string> => {
          throw new ApiError(409, 'http', 'stale', '낡은 판')
        },
      })
      return <div>{query.isError ? '곁 거절' : '받는 중'}</div>
    }
    const view = render(
      wrap(
        client,
        <ScreenHost tabKey="voc" label="VOC" active>
          <Refused />
        </ScreenHost>,
      ),
    )
    await waitFor(() => expect(view.getByText('곁 거절')).toBeTruthy())
    expect(view.queryByTestId('capa-screen-error')).toBeNull()
  })

  it('판은 「다시 시도」 까지 붙든다 — 화면이 내려가 그 질의가 캐시에서 걷혀도(gcTime) 저절로 다시 받지 않는다', async () => {
    const calls = stubServer()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 30 } } })
    let fetches = 0
    function Counted() {
      const query = useQuery({
        queryKey: ['voc', 'view', 'gc'],
        queryFn: async (): Promise<string> => {
          fetches += 1
          throw new ApiError(500, 'http', UNHANDLED_CODE, PANEL.headline, { kind: 'ZeroDivisionError', line: '' })
        },
      })
      return <div>{query.data ?? '받는 중'}</div>
    }
    const view = render(
      wrap(
        client,
        <ScreenHost tabKey="voc" label="VOC" active>
          <Counted />
        </ScreenHost>,
      ),
    )
    await waitFor(() => expect(view.getByText(PANEL.reference)).toBeTruthy())
    await new Promise((done) => setTimeout(done, 200))
    expect(unhandledIn(client.getQueryCache(), 'voc')).toBeNull()
    expect(view.getByText(PANEL.reference)).toBeTruthy()
    expect(fetches).toBe(1)
    expect(calls).toHaveLength(1)
  })

  it('쓰기가 받은 처리 못 한 오류(그 탭 기록)도 그 화면만 판으로 — 종류는 지금 type(exc).__name__, 다시 시도가 기록을 걷는다(b51)', async () => {
    const calls = stubServer()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      wrap(
        client,
        <>
          <ScreenHost tabKey="voc" label="VOC" active>
            <Screen fail={() => false} />
          </ScreenHost>
          <ScreenHost tabKey="home" label="HOME" active={false}>
            <div>홈 본문</div>
          </ScreenHost>
        </>,
      ),
    )
    await waitFor(() => expect(view.getByText('본문')).toBeTruthy())
    noteScreenFailure('voc', { kind: 'CatalogException', line: '표 없음' })
    await waitFor(() => expect(view.getByText(PANEL.reference)).toBeTruthy())
    expect(calls).toEqual([{ screen: 'voc', kind: 'CatalogException', message: '표 없음', frames: [] }])
    expect(view.getAllByTestId('capa-screen-error')).toHaveLength(1)
    fireEvent.click(view.getByRole('button', { name: PANEL.retry }))
    await waitFor(() => expect(view.getByText('본문')).toBeTruthy())
    expect(screenFailures.getState().notes.voc).toBeUndefined()
  })

  it('화면 api 가 봉투의 failure 를 옮기지 않은 ApiError 면 마지막으로 읽은 봉투의 종류를 쓴다(b54 · b55)', async () => {
    stubServer()
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    noteLastFailure({ kind: 'CatalogException', line: '' })
    function Bare() {
      const query = useQuery({
        queryKey: ['voc', 'view', 'bare'],
        queryFn: async (): Promise<string> => {
          throw new ApiError(500, 'http', UNHANDLED_CODE, PANEL.headline)
        },
      })
      return <div>{query.data ?? '받는 중'}</div>
    }
    render(wrap(client, <Bare />))
    await waitFor(() => expect(unhandledIn(client.getQueryCache(), 'voc')?.failure.kind).toBe('CatalogException'))
  })
})

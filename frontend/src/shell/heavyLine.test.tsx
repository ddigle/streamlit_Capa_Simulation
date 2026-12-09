// Purpose: 무거운 계산 문 화면 몫(보드 7 (가)) — 바쁨 거절(503 busy)은 Retry-After 뒤 상한까지 저절로 다시 받고 그동안 띠가 서며, 멈추면 「다시 시도」 띠, 줄에 서면 머리 띠에 「줄 n번째」 가 서는지 본다.
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, BUSY_CODE, BUSY_RETRIES, BUSY_RETRY_FALLBACK_MS, busyRetryDelay, getJson, retryBusy } from '../api/client.ts'
import { bandStore } from '../api/sessionBand.ts'
import { SESSION } from '../text/gen/session.ts'
import { LINE_POLL_MS, QueueMark, forgetLineMissing } from './QueueMark.tsx'
import { RUN_DELAY_MS } from './RunStatus.tsx'
import { SessionBand } from './SessionBand.tsx'

const BUSY_TEXT = '요청이 몰려 기다림이 길어졌습니다 — 잠시 뒤 다시 엽니다.'
const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }

function busy(retryAfter = '0'): Response {
  return new Response(JSON.stringify({ data: null, alerts: [], versions: {}, error: BUSY_CODE, message: BUSY_TEXT }), {
    status: 503,
    headers: { ...API, 'Retry-After': retryAfter },
  })
}

function ok(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: API })
}

function urlOf(input: RequestInfo | URL): string {
  return typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
}

function wrap(client: QueryClient) {
  return function Wrapper(props: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
  }
}

function HomeRead() {
  const query = useQuery({ queryKey: ['home', 'view'], queryFn: () => getJson<string>('/views/home') })
  return <div data-testid="home-value">{query.data ?? ''}</div>
}

function busyClient(retry: boolean): QueryClient {
  return new QueryClient({ defaultOptions: { queries: retry ? { retry: retryBusy, retryDelay: busyRetryDelay } : { retry: false } } })
}

beforeEach(() => {
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null })
  forgetLineMissing()
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('바쁨 거절 다시 받기(api/client)', () => {
  it('바쁨만 상한까지 다시 받고, 다시 받기까지는 서버가 준 Retry-After 를 따른다', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>(async () => busy('7')))
    const error = await getJson('/views/home').catch((caught: unknown) => caught)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe(BUSY_CODE)
    expect((error as ApiError).retryAfterMs).toBe(7000)
    expect(busyRetryDelay(0, error)).toBe(7000)
    expect(busyRetryDelay(0, new ApiError(503, 'http', BUSY_CODE, BUSY_TEXT))).toBe(BUSY_RETRY_FALLBACK_MS)
    expect([0, 1, 2, 3].map((count) => retryBusy(count, error))).toEqual([true, true, true, false])
    expect(BUSY_RETRIES).toBe(3)
    expect(retryBusy(0, new ApiError(500, 'http', 'unhandled'))).toBe(false)
    expect(retryBusy(0, new ApiError(404, 'http'))).toBe(false)
    expect(retryBusy(0, new TypeError('Failed to fetch'))).toBe(false)
  })

  it('다시 받는 동안 바쁨 띠(서버 거절 글)가 서고, 답을 받으면 저절로 걷힌다', async () => {
    const answers = [busy('1'), ok('HOME 값')]
    const fetcher = vi.fn<typeof fetch>(async () => answers.shift() ?? ok('HOME 값'))
    vi.stubGlobal('fetch', fetcher)
    render(
      <>
        <SessionBand />
        <HomeRead />
      </>,
      { wrapper: wrap(busyClient(true)) },
    )
    const band = await screen.findByTestId('capa-session-band')
    expect(band.getAttribute('data-kind')).toBe('busy')
    expect(band.getAttribute('role')).toBe('status')
    expect(band.textContent).toBe(BUSY_TEXT)
    await waitFor(() => expect(screen.getByTestId('home-value').textContent).toBe('HOME 값'), { timeout: 3000 })
    expect(screen.queryByTestId('capa-session-band')).toBeNull()
    expect(fetcher.mock.calls.filter(([input]) => urlOf(input).includes('/views/home'))).toHaveLength(2)
  })

  it('상한을 넘겨 멈추면 멈춤 띠와 「다시 시도」 — 누르면 바쁨으로 멈춘 읽기만 다시 받는다', async () => {
    const answers = [busy(), ok('HOME 값')]
    const fetcher = vi.fn<typeof fetch>(async () => answers.shift() ?? ok('HOME 값'))
    vi.stubGlobal('fetch', fetcher)
    render(
      <>
        <SessionBand />
        <HomeRead />
      </>,
      { wrapper: wrap(busyClient(false)) },
    )
    const band = await screen.findByTestId('capa-session-band')
    expect(band.getAttribute('data-kind')).toBe('busy-stopped')
    expect(band.getAttribute('role')).toBe('alert')
    expect(band.textContent).toBe(`${SESSION.texts.busyStopped}${SESSION.texts.retry}`)
    fireEvent.click(screen.getByText(SESSION.texts.retry))
    await waitFor(() => expect(screen.getByTestId('home-value').textContent).toBe('HOME 값'))
    expect(screen.queryByTestId('capa-session-band')).toBeNull()
    expect(fetcher).toHaveBeenCalledTimes(2)
  })

  it('세션 · 연결 띠가 서 있으면 그 띠가 자리를 쥔다(바쁨 띠는 그 뒤)', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>(async () => busy()))
    bandStore.setState({ band: { kind: 'cut' } })
    render(
      <>
        <SessionBand />
        <HomeRead />
      </>,
      { wrapper: wrap(busyClient(false)) },
    )
    await waitFor(() => expect(screen.getByTestId('capa-session-band').getAttribute('data-kind')).toBe('cut'))
    expect(screen.getByTestId('capa-session-band').textContent).toContain(SESSION.texts.cut)
  })
})

describe('줄 차례 표지(shell/QueueMark)', () => {
  function NeverRead() {
    useQuery({ queryKey: ['home', 'view'], queryFn: () => new Promise<string>(() => undefined) })
    return null
  }

  it('화면 받기가 0.5초를 넘으면 문에 묻고, 줄에 섰으면 서버 글 「줄 n번째」 를 세우며 자리를 얻으면 걷는다', async () => {
    vi.useFakeTimers()
    const places = [2, 1, 0]
    const asked: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(async (input: RequestInfo | URL) => {
        asked.push(urlOf(input))
        const position = places.shift() ?? 0
        return ok({ position, text: position ? `줄 ${position}번째` : null })
      }),
    )
    render(
      <>
        <NeverRead />
        <QueueMark active="home" />
      </>,
      { wrapper: wrap(new QueryClient()) },
    )
    await act(async () => vi.advanceTimersByTimeAsync(RUN_DELAY_MS - 1))
    expect(asked).toEqual([])
    await act(async () => vi.advanceTimersByTimeAsync(1))
    expect(asked).toEqual(['/api/v1/gate/line'])
    expect(screen.getByTestId('capa-queue-mark').textContent).toBe('줄 2번째')
    await act(async () => vi.advanceTimersByTimeAsync(LINE_POLL_MS))
    expect(screen.getByTestId('capa-queue-mark').textContent).toBe('줄 1번째')
    await act(async () => vi.advanceTimersByTimeAsync(LINE_POLL_MS))
    expect(screen.queryByTestId('capa-queue-mark')).toBeNull()
  })

  it('문 없는 서버(404)면 이 문서에서는 더 묻지 않는다', async () => {
    vi.useFakeTimers()
    const asked: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(async (input: RequestInfo | URL) => {
        asked.push(urlOf(input))
        return new Response(JSON.stringify({ data: null, error: 'not_found', message: '' }), { status: 404, headers: API })
      }),
    )
    const client = new QueryClient()
    render(
      <>
        <NeverRead />
        <QueueMark active="home" />
      </>,
      { wrapper: wrap(client) },
    )
    await act(async () => vi.advanceTimersByTimeAsync(RUN_DELAY_MS + LINE_POLL_MS * 5))
    expect(asked).toEqual(['/api/v1/gate/line'])
    expect(screen.queryByTestId('capa-queue-mark')).toBeNull()
  })

  it('다른 화면의 받기에는 묻지 않는다', async () => {
    vi.useFakeTimers()
    const fetcher = vi.fn<typeof fetch>(async () => ok({ position: 1, text: '줄 1번째' }))
    vi.stubGlobal('fetch', fetcher)
    render(
      <>
        <NeverRead />
        <QueueMark active="voc" />
      </>,
      { wrapper: wrap(new QueryClient()) },
    )
    await act(async () => vi.advanceTimersByTimeAsync(RUN_DELAY_MS + LINE_POLL_MS))
    expect(fetcher).not.toHaveBeenCalled()
  })
})

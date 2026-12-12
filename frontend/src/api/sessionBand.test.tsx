// Purpose: 세션 · 연결 띠(장부 D1 · D3)가 창구 답을 세션 끝 · 재시작 · 끊김 · 서버 바뀜으로 가르고, 서버를 다시 물어 걷을 때를 정하는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SessionBand } from '../shell/SessionBand.tsx'
import { loginEndedText } from './lostAnswer.ts'
import { SESSION } from '../text/gen/session.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import {
  bandKind,
  bandStore,
  classify,
  loginHref,
  noteFailure,
  noteResponse,
  noteSignedOut,
  probeOnce,
  probeVerdict,
  restartNotice,
  startBandWatch,
} from './sessionBand.ts'
import { watchFetch } from './writeWatch.ts'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const STAGE_TEXT = '데이터 받는 중\n지난 1분 · 다음 시도 30초\n{"rev": 3, "band": "데이터 받는 중 · 2번째 받기", "now": 0}'

function reply(status: number, body = '', headers: Record<string, string> = {}): Response {
  return new Response(status === 204 ? null : body, { status, headers })
}

/** 주소 → 답 표(없는 주소는 망 끊김). */
function server(routes: Record<string, () => Response>) {
  return vi.fn<typeof fetch>(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const path = url.split('?')[0] ?? url
    const route = routes[path]
    if (!route) throw new TypeError('Failed to fetch')
    return route()
  })
}

function reset(): void {
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 })
}

beforeEach(reset)
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('가르는 규칙(<session-band-rule>)', () => {
  it('창구 답 — 401 · 시작 임시 응답 · 앱의 답 · 표 없는 5xx · 그 밖', () => {
    expect(classify(401, false, false)).toBe('login')
    expect(classify(401, false, true)).toBe('login')
    expect(classify(200, true, false)).toBe('stage')
    expect(classify(500, false, true)).toBeNull()
    expect(classify(404, false, true)).toBeNull()
    expect(classify(504, false, false)).toBe('5xx')
    expect(classify(502, false, false)).toBe('5xx')
    expect(classify(200, false, false)).toBe('other')
    expect(classify(405, false, false)).toBe('other')
  })

  it('까닭 낱말 셋 밖 · 머리 없음은 옛 글', () => {
    expect(bandKind('denied')).toBe('denied')
    expect(bandKind('unread')).toBe('unread')
    expect(bandKind('other')).toBe('other')
    expect(bandKind(null)).toBe('legacy')
    expect(bandKind('weird')).toBe('legacy')
  })

  it('다시 물은 답 — 답 없음 · 세션 끝 · 재시작 · 앱 · 막힘 · 서버 바뀜', () => {
    expect(probeVerdict(null, false, false, false)).toBe('down')
    expect(probeVerdict(401, false, false, false)).toBe('login')
    expect(probeVerdict(200, true, false, false)).toBe('stage')
    expect(probeVerdict(200, false, true, false)).toBe('up')
    expect(probeVerdict(503, false, false, true)).toBe('blocked')
    expect(probeVerdict(502, false, false, false)).toBe('down')
    expect(probeVerdict(200, false, false, false)).toBe('changed')
  })

  it('재시작 띠 글은 상태 줄 셋째 줄 짧은 글 · 없으면 첫 줄 · 그것도 없으면 상태 없이', () => {
    expect(restartNotice(STAGE_TEXT)).toBe(`${SESSION.texts.restartLead} — 데이터 받는 중 · 2번째 받기. ${SESSION.texts.restartTail}`)
    expect(restartNotice('설치 중')).toBe(`${SESSION.texts.restartLead} — 설치 중. ${SESSION.texts.restartTail}`)
    expect(restartNotice('')).toBe(`${SESSION.texts.restartLead}. ${SESSION.texts.restartTail}`)
  })

  it('다시 로그인 주소는 지금 경로 · 질의를 next 로 싣는다', () => {
    expect(loginHref('/process_capa_detail', '?process=Mold')).toBe('/auth/sso/login?next=%2Fprocess_capa_detail%3Fprocess%3DMold')
    expect(loginHref('', '')).toBe('/auth/sso/login?next=%2F')
  })
})

describe('창구 답 적기', () => {
  it('401 은 그 까닭의 세션 끝 띠 — 걷지 않고 그 뒤 끊김 표지에 갈리지 않는다', () => {
    noteResponse('/api/v1/me', reply(401, 'login required', { [SESSION.headers.reason]: 'denied' }))
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: 'denied' })
    noteResponse('/api/v1/home/view', reply(504, '<html>'))
    noteFailure('/api/v1/home/view', new TypeError('Failed to fetch'))
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: 'denied' })
    expect(bandStore.getState().suspect).toBeNull()
    noteSignedOut(null)
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: 'legacy' })
  })

  it('앱의 답 · 창구 밖 주소 · 받기 취소는 표지가 아니다', () => {
    noteResponse('/api/v1/home/view', reply(500, '{}', API))
    noteResponse('/assets/x.js', reply(504))
    noteFailure('/api/v1/home/view', new DOMException('aborted', 'AbortError'))
    expect(bandStore.getState()).toMatchObject({ band: { kind: 'none' }, suspect: null })
    noteFailure('/api/v1/home/view', new TypeError('Failed to fetch'))
    expect(bandStore.getState().suspect).toBe('network')
    noteResponse('/api/v1/home/view', reply(504, '<html>'))
    expect(bandStore.getState().suspect).toBe('5xx')
  })

  it('시작 임시 응답은 곧바로 재시작 띠(상태 글은 물음이 싣는다)', () => {
    noteResponse('/api/v1/shell/status', reply(200, '<html>', { [SESSION.headers.stage]: '1' }))
    expect(bandStore.getState().band).toEqual({ kind: 'stage', text: restartNotice('') })
  })

  it('fetch 감싸개가 창구 401 을 세션 끝으로 적고 받기 취소는 세지 않는다', async () => {
    const wrapped = watchFetch(
      server({
        '/api/v1/me': () => reply(401, 'login required', { [SESSION.headers.reason]: 'other' }),
      }),
    )
    // 부른 쪽에는 코드(「not-api:401」) 대신 띠의 단추를 가리키는 짧은 한 줄을 실은 오류를 던진다(api/lostAnswer).
    await expect(wrapped('/api/v1/me')).rejects.toMatchObject({ status: 401, message: loginEndedText('other') })
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: 'other' })
    reset()
    const aborted = watchFetch(
      vi.fn<typeof fetch>(async () => {
        throw new DOMException('aborted', 'AbortError')
      }),
    )
    await expect(aborted('/api/v1/home/view')).rejects.toThrow('aborted')
    expect(bandStore.getState().suspect).toBeNull()
  })
})

describe('다시 묻기', () => {
  it('표 없는 5xx 뒤 서버가 떠 있으면 앞단 끊김 띠', async () => {
    bandStore.setState({ suspect: '5xx' })
    await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API) }))
    expect(bandStore.getState().band).toEqual({ kind: 'cut' })
  })

  it('그 밖 앱이 아닌 답 뒤 서버가 떠 있으면 띠를 세우지 않는다', async () => {
    bandStore.setState({ suspect: 'other' })
    await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API) }))
    expect(bandStore.getState().band).toEqual({ kind: 'none' })
  })

  it('답이 없으면 기다림, 20초 넘게 이어지면 닿지 않음', async () => {
    let clock = 1_000
    const fetcher = server({})
    bandStore.setState({ suspect: 'network' })
    await probeOnce(fetcher, { now: () => clock })
    expect(bandStore.getState().band).toEqual({ kind: 'waiting' })
    clock += SESSION.times.unreachableAfterMs
    await probeOnce(fetcher, { now: () => clock })
    expect(bandStore.getState().band).toEqual({ kind: 'unreachable' })
  })

  it('창구 주소에 앱이 아닌 200(되돌린 날의 Streamlit) — 서버 바뀜 · 걷지 않음', async () => {
    bandStore.setState({ suspect: 'other' })
    await probeOnce(server({ '/api/v1/me': () => reply(200, '<!doctype html>') }))
    expect(bandStore.getState().band).toEqual({ kind: 'changed' })
    const back = await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API) }))
    expect(back).toBe(false)
    expect(bandStore.getState().band).toEqual({ kind: 'changed' })
  })

  it('표 없는 5xx 인데 상태 검사는 앱의 답 — 설정 막힘, 상태 검사도 안 되면 기다림', async () => {
    bandStore.setState({ suspect: '5xx' })
    await probeOnce(
      server({ '/api/v1/me': () => reply(503, 'sso configuration incomplete'), [SESSION.paths.health]: () => reply(200, 'ok') }),
    )
    expect(bandStore.getState().band).toEqual({ kind: 'blocked' })
    reset()
    bandStore.setState({ suspect: '5xx' })
    await probeOnce(server({ '/api/v1/me': () => reply(502, '<html>bad gateway') }))
    expect(bandStore.getState().band).toEqual({ kind: 'waiting' })
  })

  it('재시작 중이면 상태 줄을 읽어 재시작 띠에 싣는다', async () => {
    bandStore.setState({ suspect: 'other' })
    const staged = { [SESSION.headers.stage]: '1' }
    await probeOnce(
      server({ '/api/v1/me': () => reply(200, '<html>', staged), [SESSION.paths.stage]: () => reply(200, STAGE_TEXT, staged) }),
    )
    expect(bandStore.getState().band).toEqual({ kind: 'stage', text: restartNotice(STAGE_TEXT) })
  })

  it('서버를 기다리던 띠는 앱이 답하면 걷고 화면 값을 다시 받을 때다 — 빌드가 바뀌었으면 새로고침 띠', async () => {
    bandStore.setState({ band: { kind: 'stage', text: 'x' } })
    expect(await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API) }))).toBe(true)
    expect(bandStore.getState().band).toEqual({ kind: 'none' })
    const entry = () => '/assets/index-old.js'
    bandStore.setState({ band: { kind: 'waiting' } })
    expect(await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API), '/assets/index-old.js': () => reply(404, 'Not Found') }), { entry })).toBe(false)
    expect(bandStore.getState().band).toEqual({ kind: 'changed' })
    reset()
    bandStore.setState({ band: { kind: 'waiting' } })
    expect(await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API), '/assets/index-old.js': () => reply(200, '') }), { entry })).toBe(true)
  })

  it('문지기가 IdP 로 옮기면(앞단이 Sec-Fetch-* 를 뗀 길) 따라가지 않고 세션 끝(옛 글)으로 읽는다', async () => {
    bandStore.setState({ suspect: 'network' })
    const redirected = { type: 'opaqueredirect', status: 0, headers: new Headers() } as Response
    const fetcher = vi.fn<typeof fetch>(async () => redirected)
    await probeOnce(fetcher)
    expect(fetcher.mock.calls[0]?.[1]).toMatchObject({ redirect: 'manual' })
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: 'legacy' })
  })

  it('화면 조각을 못 받았는데 서버가 떠 있으면 새로고침 띠', async () => {
    bandStore.setState({ suspect: 'chunk' })
    await probeOnce(server({ '/api/v1/me': () => reply(200, '{}', API) }))
    expect(bandStore.getState().band).toEqual({ kind: 'changed' })
  })
})

describe('지켜보기', () => {
  it('까닭이 적히면 곧 묻고, 서버를 기다리는 동안 10초마다 묻다가 앱이 서면 멈추고 다시 받는다', async () => {
    vi.useFakeTimers()
    let up = false
    const fetcher = server({ '/api/v1/me': () => (up ? reply(200, '{}', API) : reply(502, 'bad gateway')) })
    const asked = () => fetcher.mock.calls.filter(([input]) => input === '/api/v1/me').length
    const onBack = vi.fn<() => void>()
    const stop = startBandWatch({ fetcher, onBack })
    try {
      await vi.advanceTimersByTimeAsync(SESSION.times.probeGapMs * 2)
      expect(fetcher).not.toHaveBeenCalled()
      noteFailure('/api/v1/home/view', new TypeError('Failed to fetch'))
      await vi.advanceTimersByTimeAsync(0)
      expect(asked()).toBe(1)
      expect(bandStore.getState().band.kind).toBe('waiting')
      await vi.advanceTimersByTimeAsync(SESSION.times.probeGapMs)
      expect(asked()).toBe(2)
      up = true
      await vi.advanceTimersByTimeAsync(SESSION.times.probeGapMs)
      expect(bandStore.getState().band.kind).toBe('none')
      expect(onBack).toHaveBeenCalledTimes(1)
      await vi.advanceTimersByTimeAsync(SESSION.times.probeGapMs * 3)
      expect(asked()).toBe(3)
    } finally {
      stop()
    }
  })

  it('화면 조각을 못 받으면(vite:preloadError) 까닭으로 적어 묻는다 · 멈추면 더 듣지 않는다', async () => {
    vi.useFakeTimers()
    const fetcher = server({ '/api/v1/me': () => reply(200, '{}', API) })
    const stop = startBandWatch({ fetcher, onBack: () => undefined })
    try {
      window.dispatchEvent(new Event('vite:preloadError'))
      await vi.advanceTimersByTimeAsync(0)
      expect(bandStore.getState().band).toEqual({ kind: 'changed' })
    } finally {
      stop()
    }
    reset()
    window.dispatchEvent(new Event('vite:preloadError'))
    await vi.advanceTimersByTimeAsync(0)
    expect(bandStore.getState().suspect).toBeNull()
  })
})

describe('띠 그리기', () => {
  function mount() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <SessionBand />
      </QueryClientProvider>,
    )
    return { client, view }
  }

  it('세션 끝은 까닭 글과 같은 탭 「다시 로그인」 링크 · 명단 밖은 「접속 권한 신청」', () => {
    mount()
    act(() => noteSignedOut('other'))
    const band = screen.getByTestId('capa-session-band')
    expect(band.getAttribute('role')).toBe('alert')
    expect(band.textContent).toContain(SESSION.bands.other.notice)
    const link = screen.getByRole('link', { name: SESSION.bands.other.label })
    expect(link.getAttribute('href')).toBe(loginHref(window.location.pathname, window.location.search))
    expect(link.getAttribute('target')).toBe('_self')
    act(() => noteSignedOut('denied'))
    expect(screen.getByRole('link', { name: SESSION.bands.denied.label })).toBeTruthy()
  })

  it('서버 바뀜 · 설정 막힘은 「새로고침」(풍선 — 저장하지 않은 편집은 사라짐), 재시작 · 기다림은 링크 없음', () => {
    mount()
    act(() => bandStore.setState({ band: { kind: 'changed' } }))
    expect(screen.getByTestId('capa-session-band').textContent).toContain(SHELL_TEXT.serverChanged)
    expect(screen.getByRole('link', { name: SESSION.texts.refreshLabel }).getAttribute('title')).toBe(SESSION.texts.refreshTip)
    act(() => bandStore.setState({ band: { kind: 'stage', text: restartNotice(STAGE_TEXT) } }))
    expect(screen.getByTestId('capa-session-band').getAttribute('role')).toBe('status')
    expect(screen.queryByRole('link')).toBeNull()
  })

  it('끊김 띠의 「다시 시도」 는 실패한 읽기만 다시 받고 띠를 걷는다', async () => {
    const { client } = mount()
    const refetch = vi.spyOn(client, 'refetchQueries')
    act(() => bandStore.setState({ band: { kind: 'cut' } }))
    expect(screen.getByTestId('capa-session-band').textContent).toContain(SESSION.texts.cut)
    fireEvent.click(screen.getByRole('button', { name: SESSION.texts.retry }))
    expect(refetch).toHaveBeenCalledTimes(1)
    expect(screen.queryByTestId('capa-session-band')).toBeNull()
  })
})

// Purpose: 개발 로그인은 통합인증 꺼짐에서만 선다 — 켜진 서버는 곧바로 들어가고, 「나」 를 받기 전 · 못 받으면 처음 받기 글 + 세션 띠다(장부 D1).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { bandStore } from '../api/sessionBand.ts'
import { watchFetch } from '../api/writeWatch.ts'
import { SESSION } from '../text/gen/session.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { AppShell } from './AppShell.tsx'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }

function me(sso: 'on' | 'off') {
  return {
    signed_in: sso === 'on',
    loginid: sso === 'on' ? 'demo_user' : null,
    name: sso === 'on' ? '데모 사용자' : null,
    dept: null,
    grade: 'editor',
    grade_label: '실무자',
    unrestricted: sso === 'off',
    sign_in_ended: null,
    sso,
    operational: sso === 'on',
    tab: null,
  }
}

/** 「나」 만 답하는 시험 서버(껍데기 목록 · 상태는 답하지 않아 처음 받기 장면에 머문다). 띠 표지를 적는 감싸개를 씌운다. */
function serve(answerMe: () => Promise<Response>) {
  const raw = vi.fn<typeof fetch>(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    if (url.startsWith('/api/v1/me')) return answerMe()
    return new Promise<Response>(() => undefined)
  })
  vi.stubGlobal('fetch', watchFetch(raw))
  return raw
}

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers: API })
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AppShell />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 })
  window.sessionStorage.clear()
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('들어가는 자리', () => {
  it('통합인증 꺼짐은 지금처럼 개발 로그인 카드 — 「나」 를 받기 전에는 처음 받기 글', async () => {
    let release = (): void => undefined
    const gate = new Promise<void>((done) => {
      release = done
    })
    serve(async () => {
      await gate
      return envelope(me('off'))
    })
    mount()
    expect(screen.getByTestId('capa-boot').textContent).toBe(SHELL_TEXT.loading)
    expect(screen.queryByTestId('capa-login')).toBeNull()
    release()
    await waitFor(() => expect(screen.getByTestId('capa-login')).toBeTruthy())
    expect(screen.queryByTestId('capa-session-band')).toBeNull()
  })

  it('통합인증 켜짐은 개발 로그인 없이 곧바로 들어간다', async () => {
    serve(async () => envelope(me('on')))
    mount()
    await waitFor(() => expect(screen.queryByTestId('capa-boot')).toBeNull())
    expect(screen.queryByTestId('capa-login')).toBeNull()
  })

  it('「나」 가 세션 끝(401)이면 실패 글과 그 까닭의 세션 띠', async () => {
    serve(async () => new Response('login required', { status: 401, headers: { [SESSION.headers.reason]: 'other' } }))
    mount()
    await waitFor(() => expect(screen.getByTestId('capa-boot').textContent).toBe(SHELL_TEXT.failed))
    expect(screen.getByTestId('capa-session-band').textContent).toContain(SESSION.bands.other.notice)
    expect(screen.queryByTestId('capa-login')).toBeNull()
  })
})

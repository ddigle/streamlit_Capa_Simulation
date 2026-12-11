// Purpose: 계정 바뀜 멈춤(지금 sso_identity 계정 바뀜 멈춤의 새 판) — 처음 받은 계정을 창구 요청마다 싣고, 409 account_changed 를 받으면 바깥 틀 대신 서버 글의 멈춤 판이 서는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, renderHook, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { capaHeaders, forgetAccount, noteAccount, useMe } from '../api/client.ts'
import { bandStore, noteSignedOut, type AccountStopText } from '../api/sessionBand.ts'
import { watchFetch } from '../api/writeWatch.ts'
import { AccountStop } from './AccountStop.tsx'
import { AppShell } from './AppShell.tsx'

const STOP: AccountStopText = {
  headline: '「데모 관리자」 계정으로 바뀌었습니다',
  icon: 'switch_account',
  refresh: '새로고침',
  tip: '이 탭에서 저장하지 않은 편집은 사라집니다',
  contact: { prefix: '문의', email: 'demo-help@example.com', desk: '데모 창구' },
  reference: '참고 sso_account_changed · 2026-12-09 03:00 UTC',
}
const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }

function refused(): Response {
  return new Response(JSON.stringify({ data: null, alerts: [], versions: {}, error: 'account_changed', message: STOP.headline, stop: STOP }), {
    status: 409,
    headers: API,
  })
}

beforeEach(() => {
  forgetAccount()
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('처음 받은 계정 싣기(api/client)', () => {
  it('처음 받은 「나」 의 계정만 쥐고 퍼센트 부호화해 모든 창구 요청에 싣는다 — 꺼짐(신원 없음)은 싣지 않는다', async () => {
    expect(capaHeaders()['X-Capa-Account']).toBeUndefined()
    noteAccount(null)
    expect(capaHeaders()['X-Capa-Account']).toBeUndefined()
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ data: { loginid: '데모.user', signed_in: true } }), { status: 200, headers: API })),
    )
    const client = new QueryClient()
    const wrapper = (props: { children: ReactNode }) => <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
    const view = renderHook(() => useMe(), { wrapper })
    await waitFor(() => expect(view.result.current.data?.loginid).toBe('데모.user'))
    expect(capaHeaders()['X-Capa-Account']).toBe(encodeURIComponent('데모.user'))
    noteAccount('demo.other')
    expect(capaHeaders()['X-Capa-Account']).toBe(encodeURIComponent('데모.user'))
  })
})

describe('409 account_changed → 멈춤 판', () => {
  it('창구 답이 계정 바뀜 거절이면 바깥 틀 대신 멈춤 판이 서고, 부른 쪽은 그 답을 그대로 받는다', async () => {
    const fetcher = watchFetch(vi.fn<typeof fetch>(async () => refused()))
    const response = await fetcher('/api/v1/views/home')
    expect(response.status).toBe(409)
    expect(((await response.json()) as { error: string }).error).toBe('account_changed')
    expect(bandStore.getState().band).toEqual({ kind: 'account', stop: STOP })
    render(<AppShell />)
    expect(screen.getByTestId('capa-account-stop')).toBeTruthy()
    expect(screen.queryByTestId('capa-session-band')).toBeNull()
  })

  it('다른 409(판 겨룸 등) · 창구 머리 없는 답은 멈추지 않는다', async () => {
    const conflict = new Response(JSON.stringify({ data: null, error: 'version_conflict', message: '' }), { status: 409, headers: API })
    await watchFetch(vi.fn<typeof fetch>(async () => conflict))('/api/v1/scenarios/x')
    const bare = new Response(JSON.stringify({ error: 'account_changed', stop: STOP }), { status: 409 })
    // 창구 머리 없는 답은 감싸개가 쉬운 글 오류로 던진다(api/lostAnswer) — 멈춤 판은 서지 않는다.
    await expect(watchFetch(vi.fn<typeof fetch>(async () => bare))('/api/v1/views/home')).rejects.toMatchObject({ kind: 'not-api', status: 409 })
    expect(bandStore.getState().band).toEqual({ kind: 'none' })
  })

  it('멈춘 뒤에는 세션 끝 띠만 그 위로 갈 수 있다(다른 띠로 걷히지 않는다)', async () => {
    await watchFetch(vi.fn<typeof fetch>(async () => refused()))('/api/v1/views/home')
    await expect(watchFetch(vi.fn<typeof fetch>(async () => new Response('<html></html>', { status: 200 })))('/api/v1/views/home')).rejects.toMatchObject({ kind: 'not-api' })
    expect(bandStore.getState().band.kind).toBe('account')
    noteSignedOut('other')
    expect(bandStore.getState().band.kind).toBe('login')
  })
})

describe('멈춤 판 꼴(shell/AccountStop — 지금 판 차례)', () => {
  it('경고 띠(아이콘) → 주 단추 링크 「새로고침」(같은 탭 · 풍선) → 문의 줄 → 참고 줄', () => {
    render(<AccountStop stop={STOP} />)
    const panel = screen.getByTestId('capa-account-stop')
    const alert = panel.querySelector('.st-alert')
    expect(alert?.getAttribute('data-kind')).toBe('warning')
    expect(alert?.textContent).toContain(STOP.headline)
    const refresh = screen.getByText(STOP.refresh).closest('a')
    expect(refresh?.getAttribute('target')).toBe('_self')
    expect(refresh?.getAttribute('title')).toBe(STOP.tip)
    expect(refresh?.getAttribute('data-kind')).toBe('primary')
    expect(refresh?.getAttribute('href')).toBe(window.location.href)
    const captions = [...panel.querySelectorAll('.capa-stop-footer .st-caption')].map((node) => node.textContent)
    expect(captions).toEqual(['문의 demo-help@example.com · 데모 창구', STOP.reference])
    expect(panel.querySelector('a.capa-stop-contact')?.getAttribute('href')).toBe('mailto:demo-help@example.com')
  })

  it('문의 메일 · 창구 글이 없으면 문의 줄이 없다', () => {
    render(<AccountStop stop={{ ...STOP, contact: null }} />)
    const captions = [...screen.getByTestId('capa-account-stop').querySelectorAll('.capa-stop-footer .st-caption')]
    expect(captions.map((node) => node.textContent)).toEqual([STOP.reference])
  })
})

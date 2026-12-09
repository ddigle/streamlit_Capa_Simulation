// Purpose: 껍데기 상태(알림 · 최신 리비전 배지)를 다시 묻는 때 — 시계로 묻지 않고 사람 손길(누름 · 키)이 들어온 때만, 마지막 받은 지 30초가 지났으면 다시 받는다(지금 앱 회차와 같은 뜻).
// 지금 앱은 개발자 상태 알림(AD · SY)과 로그인 최대 시간 알림(AD-20)을 회차마다 다시 짓고, 회차는 사람 조작이 있어야 돈다(앱 전체에 run_every 시계가
// 없다 — sso_refresh 「타이머 없음」). 새 화면도 /shell/status 에 주기(refetchInterval)를 두지 않고 손길 확인(useLatestRecheck) 하나가 묻는다 — 오래 둔 탭이
// 시계만으로 서버를 묻지 않는다(세션 끝은 공지 물음 401 이 띠로 알린다).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RECHECK_MS, useShellStatus } from '../api/queries.ts'
import { useLatestRecheck } from './latestRecheck.ts'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function wrapperOf(client: QueryClient) {
  return (props: { children: ReactNode }) => <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
}

function press(): void {
  window.dispatchEvent(new Event('pointerdown'))
}

describe('껍데기 상태 다시 묻기(손길 확인)', () => {
  it('마지막 받은 지 30초 안의 손길은 묻지 않고, 30초가 지난 손길은 껍데기 상태를 다시 받는다', () => {
    const client = new QueryClient()
    const spy = vi.spyOn(client, 'invalidateQueries').mockResolvedValue(undefined)
    let updatedAt = Date.now()
    const view = renderHook(() => useLatestRecheck(updatedAt, false), { wrapper: wrapperOf(client) })
    press()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }))
    expect(spy).not.toHaveBeenCalled()
    updatedAt = Date.now() - RECHECK_MS - 1
    view.rerender()
    press()
    expect(spy).toHaveBeenCalledTimes(1)
    expect(spy).toHaveBeenCalledWith({ queryKey: ['shell', 'status'] })
  })

  it('받는 중이거나 아직 한 번도 받지 않았으면 손길이 와도 묻지 않는다', () => {
    const client = new QueryClient()
    const spy = vi.spyOn(client, 'invalidateQueries').mockResolvedValue(undefined)
    const old = Date.now() - RECHECK_MS * 3
    renderHook(() => useLatestRecheck(old, true), { wrapper: wrapperOf(client) })
    press()
    renderHook(() => useLatestRecheck(0, false), { wrapper: wrapperOf(client) })
    press()
    expect(spy).not.toHaveBeenCalled()
  })

  it('손길이 없으면 시간이 흘러도 묻지 않는다 — 시계 물음이 없다', () => {
    vi.useFakeTimers()
    const client = new QueryClient()
    const spy = vi.spyOn(client, 'invalidateQueries').mockResolvedValue(undefined)
    renderHook(() => useLatestRecheck(Date.now(), false), { wrapper: wrapperOf(client) })
    vi.advanceTimersByTime(RECHECK_MS * 20)
    expect(spy).not.toHaveBeenCalled()
  })

  it('껍데기 상태 질의는 주기를 두지 않는다(refetchInterval 없음)', async () => {
    const fetches: string[] = []
    vi.stubGlobal('fetch', (url: string) => {
      fetches.push(url)
      return Promise.resolve(new Response(JSON.stringify({ data: { ok: true } }), { status: 200, headers: { 'X-Capa-Api': '1' } }))
    })
    const client = new QueryClient()
    const view = renderHook(() => useShellStatus({ revision: 'r1', period: [202611, 202710] }), { wrapper: wrapperOf(client) })
    await waitFor(() => expect(view.result.current.data).toEqual({ ok: true }))
    const query = client.getQueryCache().find({ queryKey: ['shell', 'status', 'r1', [202611, 202710]] })
    if (!query) throw new Error('껍데기 상태 질의가 없다')
    expect((query.options as { refetchInterval?: unknown }).refetchInterval).toBeUndefined()
    expect(fetches).toHaveLength(1)
  })
})

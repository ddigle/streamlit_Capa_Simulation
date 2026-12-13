// Purpose: 시험 — 바깥 틀 커뮤니티 탭 길: /community 로 열면 탭 이름 「커뮤니티」 · 아이콘 · Guide 없음 · 화면 · 다리, 탭을 닫으면 다리를 걷음, 사이드바 상자로 열기, 꺼진 서버면 HOME + FL-02 한 번, 탭 상한 알림 이름.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { forgetAccount } from '../../api/client.ts'
import { bandStore } from '../../api/sessionBand.ts'
import type { Manifest } from '../../api/types.ts'
import { HOME_SCREEN } from '../../router/router.ts'
import { AppShell, isScreen, pathOf, shellOnly, tabOf } from '../../shell/AppShell.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { createShellStore, MAX_TABS } from '../../state/shell.ts'
import { COMMUNITY_ICON, COMMUNITY_LABEL, COMMUNITY_PATH, COMMUNITY_TAB } from './names.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repo = here.slice(0, here.lastIndexOf('/frontend/src/'))

type GenManifest = Omit<Manifest, 'support' | 'hide_unfinished' | 'admin_locked'> & {
  support: { label: string; icon: string; admin_area: string; pages: string[] }
}

function manifest(): Manifest {
  const gen = JSON.parse(fs.readFileSync(`${repo}/src/capa_simulation/api/gen/shell_manifest.json`, 'utf8')) as GenManifest
  return {
    ...gen,
    support: { label: gen.support.label, icon: gen.support.icon, pages: [gen.support.admin_area, ...gen.support.pages] },
    hide_unfinished: false,
    admin_locked: false,
  }
}

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const ME = { signed_in: true, loginid: 'demo_user', name: '데모 사용자', dept: null, grade: 'editor', grade_label: '실무자', sso: 'on' }
const envelope = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers: API })

/** 「나」 · 껍데기 목록 · 커뮤니티 상태만 답하는 시험 서버(그 밖은 답하지 않아 화면은 읽는 중에 머문다). */
function serve(community: 'on' | 'off') {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
      if (url.startsWith('/api/v1/me')) return envelope(ME)
      if (url.startsWith('/api/v1/shell/manifest')) return envelope({ ...manifest(), blocks: {}, meta: {} })
      if (url.endsWith('/api/v1/community/status')) {
        return community === 'on'
          ? envelope({ enabled: true, online: 0, full: false, instance: 'a1' })
          : new Response(JSON.stringify({ data: null, error: 'off', message: '' }), { status: 404, headers: API })
      }
      return new Promise<Response>(() => undefined)
    }),
  )
}

function mount(first: string) {
  const store = createShellStore(first)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <AppShell store={store} />
    </QueryClientProvider>,
  )
  return { store, view }
}

beforeEach(() => {
  forgetAccount()
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 })
  window.sessionStorage.clear()
  window.localStorage.clear()
  window.history.replaceState(null, '', '/')
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete window.capaVillage
})

describe('탭 길 도우미', () => {
  it('커뮤니티는 코어 화면도 모듈도 아닌 바깥 틀 화면 — 주소 · 탭 이름 · 아이콘을 바깥 틀이 쥔다', () => {
    expect(tabOf({ kind: 'community', address: COMMUNITY_TAB })).toBe(COMMUNITY_TAB)
    expect(isScreen(COMMUNITY_TAB)).toBe(false)
    expect(isScreen(HOME_SCREEN)).toBe(true)
    expect(pathOf(COMMUNITY_TAB)).toBe(COMMUNITY_PATH)
    expect(pathOf('mod-demo_a-main')).toBe('/mod-demo_a-main')
    expect(shellOnly(COMMUNITY_TAB)).toEqual({ label: COMMUNITY_LABEL, icon: COMMUNITY_ICON })
    expect(shellOnly(HOME_SCREEN)).toBeNull()
  })
})

describe('바깥 틀 커뮤니티 탭', () => {
  it('/community 로 열면 탭 「커뮤니티」 · 아이콘 · Guide 없음 · 아이디 폼 · 다리 — 탭을 닫으면 다리를 걷고 HOME', async () => {
    serve('on')
    window.history.replaceState(null, '', COMMUNITY_PATH)
    const { store, view } = mount(COMMUNITY_TAB)
    const tab = await waitFor(() => {
      const found = view.container.querySelector(`[data-tab="${COMMUNITY_TAB}"] [role="tab"]`)
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    expect(tab.textContent).toContain(COMMUNITY_LABEL)
    expect(tab.querySelector('.capa-icon')?.textContent).toBe(COMMUNITY_ICON)
    await screen.findByTestId('community-screen')
    await waitFor(() => expect(window.capaVillage).toBeDefined())
    expect(view.container.querySelector('[data-key="page_guide_trigger"]')).toBeNull()
    expect(store.getState().active).toBe(COMMUNITY_TAB)
    const close = view.container.querySelector(`[data-tab="${COMMUNITY_TAB}"] .capa-page-tab-close`) as HTMLElement
    fireEvent.click(close)
    await waitFor(() => expect(store.getState().tabs).not.toContain(COMMUNITY_TAB))
    expect(window.capaVillage).toBeUndefined()
    expect(store.getState().active).toBe(HOME_SCREEN)
  })

  it('사이드바 「커뮤니티」 상자를 누르면 커뮤니티 탭을 열고 주소가 /community 로', async () => {
    serve('on')
    const { store, view } = mount(HOME_SCREEN)
    const box = await waitFor(() => {
      const found = view.container.querySelector('[data-key="community_box"] a')
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    fireEvent.click(box)
    await waitFor(() => expect(store.getState().active).toBe(COMMUNITY_TAB))
    expect(window.location.pathname).toBe(COMMUNITY_PATH)
    await screen.findByTestId('community-screen')
  })

  it('꺼진 서버에서 연 /community 는 HOME 을 열고 「없는 화면 주소」 알림 한 번(FL-02), 커뮤니티 탭은 걷힌다', async () => {
    serve('off')
    window.history.replaceState(null, '', COMMUNITY_PATH)
    const before = alertsStore.getState()
    const { store, view } = mount(COMMUNITY_TAB)
    await waitFor(() => expect(store.getState().tabs).not.toContain(COMMUNITY_TAB))
    expect(store.getState().active).toBe(HOME_SCREEN)
    expect(window.location.pathname).toBe('/')
    expect(view.container.querySelector('[data-key="community_box"]')).toBeNull()
    const after = JSON.stringify(alertsStore.getState())
    expect(after).not.toBe(JSON.stringify(before))
    expect(after).toContain('missing:community')
    expect(after).toContain('FL-02')
  })

  it('탭 상한 알림은 커뮤니티 이름으로 말한다(TAB-01)', async () => {
    serve('on')
    const { store, view } = mount(HOME_SCREEN)
    await waitFor(() => expect(view.container.querySelector('[data-key="community_box"] a')).not.toBeNull())
    for (let index = 1; index < MAX_TABS; index += 1) store.getState().open(`screen_${index}`)
    store.getState().open(HOME_SCREEN)
    fireEvent.click(view.container.querySelector('[data-key="community_box"] a') as HTMLElement)
    await waitFor(() => expect(JSON.stringify(alertsStore.getState())).toContain(COMMUNITY_LABEL))
    expect(store.getState().tabs).not.toContain(COMMUNITY_TAB)
  })
})

// Purpose: 시험 — 사이드바 「커뮤니티」 상자는 상태 창구가 켜짐일 때만 모듈 상자 뒤에 하위 없는 그룹 상자 꼴로 서고(data-nav 없음), 404 · 꺼짐 · 오류 · 앱이 아닌 답이면 없으며, 아이콘은 지금 화면 선언에 없는 이름인지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Manifest } from '../../api/types.ts'
import { Sidebar } from '../../shell/Sidebar.tsx'
import { COMMUNITY_BOX_KEY, COMMUNITY_ICON, COMMUNITY_LABEL, COMMUNITY_PATH, COMMUNITY_TAB } from './names.ts'
import { CommunityStatusUnavailable, fetchCommunityStatus, STATUS_RETRIES, statusOf, statusRetryDelay } from './status.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repo = here.slice(0, here.lastIndexOf('/frontend/src/'))

type GenManifest = Omit<Manifest, 'support' | 'hide_unfinished' | 'admin_locked'> & {
  support: { label: string; icon: string; admin_area: string; pages: string[] }
}

/** 생성물 껍데기 목록(src/capa_simulation/api/gen/shell_manifest.json)을 창구 꼴로(서버 shell_manifest.manifest — Admin 을 Support 앞에). */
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

function serve(status: () => Promise<Response>) {
  const fetcher = vi.fn<typeof fetch>(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    if (url.endsWith('/api/v1/community/status')) return status()
    return new Response(JSON.stringify({ data: null, error: 'not_found', message: '' }), { status: 404, headers: API })
  })
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}

function mount(active = 'home', onGo: (key: string) => void = () => undefined) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const noop = () => undefined
  return render(
    <QueryClientProvider client={client}>
      <Sidebar
        manifest={manifest()}
        active={active}
        conditions={undefined}
        showConditions={false}
        credits={undefined}
        onGo={onGo}
        setCardSlot={noop}
        onCollapse={noop}
      />
    </QueryClientProvider>,
  )
}

const on = () => Promise.resolve(new Response(JSON.stringify({ data: { enabled: true, online: 3, full: false, instance: 'a1' } }), { headers: API }))

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('사이드바 커뮤니티 상자', () => {
  it('켜짐이면 모듈 상자 자리 뒤 · 조회 조건 구역 앞에 하위 없는 그룹 상자 꼴로 선다 — data-nav 없음 · 누르면 커뮤니티 탭', async () => {
    serve(on)
    const go = vi.fn<(key: string) => void>()
    const view = mount('home', go)
    const box = await waitFor(() => {
      const found = view.container.querySelector<HTMLElement>(`[data-key=${COMMUNITY_BOX_KEY}]`)
      expect(found).not.toBeNull()
      return found as HTMLElement
    })
    expect(box.className).toBe('capa-nav-box capa-nav-single')
    const link = box.querySelector('a') as HTMLAnchorElement
    expect(link.className).toBe('capa-nav-box-head')
    expect(link.getAttribute('href')).toBe(COMMUNITY_PATH)
    expect(link.hasAttribute('data-nav')).toBe(false)
    expect(link.getAttribute('aria-current')).toBeNull()
    expect(link.querySelector('.capa-icon')?.textContent).toBe(COMMUNITY_ICON)
    expect(link.textContent).toBe(`${COMMUNITY_ICON}${COMMUNITY_LABEL}`)
    // 그룹 상자 끝 다음(모듈 상자 자리) · 조회 조건 구역 앞.
    const nav = view.container.querySelector('nav') as HTMLElement
    const children = [...nav.children]
    const conditions = nav.querySelector('.capa-sidebar-conditions') as HTMLElement
    expect(children.indexOf(box)).toBe(children.indexOf(conditions) - 1)
    const groupBoxes = children.filter((item) => item !== box && item.classList.contains('capa-nav-box'))
    expect(groupBoxes.every((item) => children.indexOf(item) < children.indexOf(box))).toBe(true)
    fireEvent.click(link)
    expect(go).toHaveBeenCalledWith(COMMUNITY_TAB)
  })

  it('커뮤니티 탭이 지금 탭이면 그 링크가 지금 자리(aria-current)', async () => {
    serve(on)
    const view = mount(COMMUNITY_TAB)
    await waitFor(() => expect(view.container.querySelector(`[data-key=${COMMUNITY_BOX_KEY}] a`)?.getAttribute('aria-current')).toBe('page'))
  })

  it.each([
    ['404(없는 창구 · 꺼짐)', () => Promise.resolve(new Response(JSON.stringify({ error: 'off', message: '' }), { status: 404, headers: API }))],
    ['켜짐 아님', () => Promise.resolve(new Response(JSON.stringify({ data: { enabled: false } }), { headers: API }))],
    ['망 끊김', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['앱이 아닌 답(HTML 200)', () => Promise.resolve(new Response('<!doctype html><html></html>', { headers: { 'Content-Type': 'text/html' } }))],
    ['로그인 끝 옮김', () => Promise.resolve(Response.error())],
  ])('%s 이면 상자가 없다', async (_name, answer) => {
    const fetcher = serve(answer)
    const view = mount()
    await waitFor(() => expect(fetcher.mock.calls.some(([input]) => String(input).endsWith('/community/status'))).toBe(true))
    await new Promise((done) => setTimeout(done, 20))
    expect(view.container.querySelector(`[data-key=${COMMUNITY_BOX_KEY}]`)).toBeNull()
  })

  it('404 · 앱이 아닌 답은 꺼짐(null), 망 오류 · 5xx · 옮김 · 시작 임시 응답은 답하지 못함(던짐 — 꺼짐으로 읽지 않는다)', async () => {
    const answer = (response: () => Promise<Response>) => fetchCommunityStatus(vi.fn<typeof fetch>(response))
    expect(await answer(() => Promise.resolve(new Response('{}', { status: 404, headers: API })))).toBeNull()
    expect(await answer(() => Promise.resolve(new Response('<!doctype html>', { headers: { 'Content-Type': 'text/html' } })))).toBeNull()
    const staged = new Response('<!doctype html>', { headers: { 'Content-Type': 'text/html', 'X-Capa-Stage': '1' } })
    await expect(answer(() => Promise.resolve(staged))).rejects.toBeInstanceOf(CommunityStatusUnavailable)
    await expect(answer(() => Promise.reject(new TypeError('Failed to fetch')))).rejects.toBeInstanceOf(CommunityStatusUnavailable)
    await expect(answer(() => Promise.resolve(new Response('', { status: 502 })))).rejects.toBeInstanceOf(CommunityStatusUnavailable)
    await expect(answer(() => Promise.resolve(Response.error()))).rejects.toBeInstanceOf(CommunityStatusUnavailable)
  })

  it('답하지 못한 상태는 1 · 2 · 4 · 8 · 16초 늦춰 다시 묻는다(서버를 다시 띄우는 30초 남짓을 덮는다)', () => {
    const waits = Array.from({ length: STATUS_RETRIES }, (_, attempt) => statusRetryDelay(attempt))
    expect(waits).toEqual([1000, 2000, 4000, 8000, 16000])
    expect(waits.reduce((sum, wait) => sum + wait, 0)).toBeGreaterThanOrEqual(30_000)
  })

  it('상태는 감싸지 않은 fetch 로 옮김을 따르지 않고 묻는다', async () => {
    const fetcher = vi.fn<typeof fetch>(on)
    expect(await fetchCommunityStatus(fetcher)).toEqual({ enabled: true, online: 3, full: false, instance: 'a1' })
    const init = fetcher.mock.calls[0]?.[1]
    expect(init?.redirect).toBe('manual')
    expect(init?.method ?? 'GET').toBe('GET')
    expect(statusOf({ data: { enabled: 'yes' } })).toBeNull()
    expect(statusOf(null)).toBeNull()
  })

  it('아이콘은 지금 화면 선언 · Support 상자에서 쓰지 않는 이름이다(forum 은 VOC)', () => {
    const shell = manifest()
    const icons = new Set([...shell.screens.map((screen) => screen.icon), shell.support.icon])
    expect(icons.has('forum')).toBe(true)
    expect(icons.has(COMMUNITY_ICON)).toBe(false)
    expect(shell.screens.some((screen) => screen.id === COMMUNITY_TAB || screen.href === COMMUNITY_TAB)).toBe(false)
  })
})

// Purpose: 모듈 화면 창(R1) — 창 주소 · 화면 바꾸기 메시지 · 창 안에서 옮겨 간 화면 따라가기 · 알림 표지 다리 · 꺼진 모듈 주소 알림.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import type { ModulePage } from './api.ts'
import { FrameDriver, frameSrc, freshNotes, hashOf, missingModuleNote, ModuleWindows } from './ModuleWindows.tsx'

const PAGES: ModulePage[] = [
  { module: 'demo_ok', href: 'mod-demo_ok-main', title: '데모 화면 (구현중)', icon: 'extension', implementing: true, wip_title: '구현 중' },
  { module: 'demo_ok', href: 'mod-demo_ok-second', title: '데모 둘째 (구현중)', icon: 'widgets', implementing: true, wip_title: '구현 중' },
  { module: 'demo_keys', href: 'mod-demo_keys-main', title: '키 데모 (구현중)', icon: null, implementing: true, wip_title: '구현 중' },
]
const GUEST = [
  { urlPathname: null, pageScriptHash: 'h-empty' },
  { urlPathname: 'mod-demo_ok-main', pageScriptHash: 'h-main' },
  { urlPathname: 'mod-demo_ok-second', pageScriptHash: 'h-second' },
]

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      envelope({
        window: { base: '/m' },
        off: {},
        box: { slug: 'internal_modules', main: 'internal_modules', title: '모듈', icon: 'extension', label: '현황 요약', pages: PAGES },
      }),
    ),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

/** 창 하나(가짜 — 손님 창 · 창 문서)와 그 창을 모는 것. 손님 쪽 postMessage 는 가로챈다. */
function driven(first = 'mod-demo_ok-main') {
  const posted: unknown[] = []
  const guest = { postMessage: (message: unknown) => posted.push(message) }
  const doc = document.implementation.createHTMLDocument('guest')
  const frame = { contentWindow: guest, contentDocument: doc } as unknown as HTMLIFrameElement
  const driver = new FrameDriver(first)
  driver.frame = frame
  driver.want = first
  driver.visible = true
  driver.pages = new Map(PAGES.map((page) => [page.href, page]))
  const followed: string[] = []
  driver.follow = (address) => followed.push(address)
  const event = (data: unknown, source: unknown) =>
    ({ data, source, origin: window.location.origin }) as unknown as MessageEvent
  const say = (data: unknown) => driver.receive(event(data, guest))
  return { doc, driver, posted, followed, say, event }
}

describe('모듈 화면 창', () => {
  it('창 주소는 손님 뿌리 + 모듈 화면 주소 + 테마(파이썬 색 · 위젯 테마 둘 다)', () => {
    expect(frameSrc('/m', 'mod-demo_ok-main', 'light')).toBe(
      '/m/mod-demo_ok-main?embed=true&theme=light&embed_options=light_theme',
    )
    expect(frameSrc('/m', 'mod-demo_ok-main', 'dark')).toBe(
      '/m/mod-demo_ok-main?embed=true&theme=dark&embed_options=dark_theme',
    )
    expect(hashOf(GUEST, 'mod-demo_ok-second')).toBe('h-second')
    expect(hashOf(GUEST, 'mod-nope-main')).toBeNull()
  })

  it('같은 모듈의 다른 탭을 고르면 창 안 화면만 바꾼다 — 처음 연 화면은 다시 청하지 않는다', () => {
    const { driver, posted, say } = driven()
    say({ type: 'SET_APP_PAGES', appPages: GUEST })
    expect(posted).toEqual([])
    driver.want = 'mod-demo_ok-second'
    driver.ask('mod-demo_ok-second')
    expect(posted).toEqual([{ stCommVersion: 1, type: 'REQUEST_PAGE_CHANGE', pageScriptHash: 'h-second' }])
  })

  it('빨리 두 번 바꾼 탭은 앞 청의 답에 끌려가지 않는다', () => {
    const { driver, posted, followed, say } = driven()
    say({ type: 'SET_APP_PAGES', appPages: GUEST })
    driver.want = 'mod-demo_ok-second'
    driver.ask('mod-demo_ok-second')
    driver.want = 'mod-demo_ok-main'
    driver.ask('mod-demo_ok-main')
    expect(posted).toHaveLength(2)
    say({ type: 'SET_CURRENT_PAGE_NAME', currentPageName: 'mod-demo_ok-second' })
    expect(followed).toEqual([])
    say({ type: 'SET_CURRENT_PAGE_NAME', currentPageName: 'mod-demo_ok-main' })
    expect(followed).toEqual([])
  })

  it('창 안에서 옮겨 간 모듈 화면(st.switch_page)은 그 탭을 연다 — 다른 창 · 다른 출처 메시지는 듣지 않는다', () => {
    const { posted, followed, say, driver, event } = driven()
    say({ type: 'SET_APP_PAGES', appPages: GUEST })
    say({ type: 'SET_CURRENT_PAGE_NAME', currentPageName: 'mod-demo_ok-second' })
    expect(followed).toEqual(['mod-demo_ok-second'])
    driver.receive(event({ type: 'SET_CURRENT_PAGE_NAME', currentPageName: 'mod-demo_ok-main' }, window))
    expect(followed).toEqual(['mod-demo_ok-second'])
    // 모듈 화면이 아닌 곳(빈 자리 화면)으로 가면 고른 탭으로 되돌린다.
    say({ type: 'SET_CURRENT_PAGE_NAME', currentPageName: '' })
    expect(posted.at(-1)).toEqual({ stCommVersion: 1, type: 'REQUEST_PAGE_CHANGE', pageScriptHash: 'h-main' })
  })

  it('알림 표지 — 회차가 끝나면 창 문서의 표지를 읽어 알림 칸에 싣고, 같은 표지는 두 번 싣지 않는다', () => {
    const { doc, say } = driven('mod-demo_keys-main')
    const marker = doc.createElement('style')
    const note = {
      code: 'MO-02',
      kind: 'state',
      level: 'action',
      short: '이 모듈이 접두 없는 세션 키를 건드렸습니다 — ctx.key(...) 로 바꿔 주세요',
      full: '이 모듈이 접두 없는 세션 키를 건드렸습니다 — 새로 1',
      page: '키 데모',
      href: 'mod-demo_keys-main',
      scope: 'k1',
      fp: 'fp1',
      active: true,
    }
    marker.setAttribute('data-capa-alerts', JSON.stringify([note]))
    doc.body.append(marker)
    const before = alertsStore.getState().rows.length
    say({ type: 'SCRIPT_RUN_STATE_CHANGED', scriptRunState: 'notRunning' })
    const rows = alertsStore.getState().rows
    expect(rows.length).toBe(before + 1)
    expect(rows.at(-1)).toMatchObject({ code: 'MO-02', page: '키 데모', href: 'mod-demo_keys-main' })
    say({ type: 'SCRIPT_RUN_STATE_CHANGED', scriptRunState: 'notRunning' })
    expect(alertsStore.getState().rows.length).toBe(before + 1)
    const seen = new WeakMap<Element, string>()
    expect(freshNotes(doc, seen)).toHaveLength(1)
    expect(freshNotes(doc, seen)).toHaveLength(0)
    marker.setAttribute('data-capa-alerts', 'not json')
    expect(freshNotes(doc, seen)).toHaveLength(0)
  })

  it('회차 끝 메시지보다 늦게 그려진 표지도 창 문서가 바뀌면 조금 뒤 싣는다', async () => {
    const { doc, driver } = driven('mod-demo_keys-main')
    driver.watch()
    const before = alertsStore.getState().rows.length
    const marker = doc.createElement('style')
    marker.setAttribute(
      'data-capa-alerts',
      JSON.stringify([{ code: 'MO-02', kind: 'state', level: 'action', short: '늦은 표지', full: '늦은 표지', scope: 'late', fp: 'fp-late', active: true }]),
    )
    doc.body.append(marker)
    await waitFor(() => expect(alertsStore.getState().rows.length).toBe(before + 1))
    driver.stop()
  })

  it('꺼진 모듈 주소는 그 모듈 글, 모르는 주소는 「없는 화면 주소」 글 — 전문에 연 주소', () => {
    const missing = { code: 'FL-02', level: 'info' as const, short: '없는 화면 주소 — HOME 을 열었습니다', full: '없는 화면 주소(/{path})로 들어와 HOME 을 열었습니다.' }
    const off = { demo_off: { short: '「데모 꺼짐」이 꺼져 있습니다 · 담당 데모 담당', full: '「데모 꺼짐」이 꺼져 있습니다 · 담당 데모 담당 — 연 주소 /{path} 대신 HOME 을 열었습니다.' } }
    expect(missingModuleNote('mod-demo_off-main', 'demo_off', off, missing)).toMatchObject({
      code: 'FL-02',
      kind: 'event',
      short: off.demo_off.short,
      full: '「데모 꺼짐」이 꺼져 있습니다 · 담당 데모 담당 — 연 주소 /mod-demo_off-main 대신 HOME 을 열었습니다.',
      scope: 'missing:mod-demo_off-main',
    })
    expect(missingModuleNote('mod-nope-main', 'nope', off, missing).full).toBe('없는 화면 주소(/mod-nope-main)로 들어와 HOME 을 열었습니다.')
  })

  it('열린 모듈 화면 탭이 있는 모듈마다 창 하나 — 지금 탭의 모듈 창만 보이고, 어두우면 창 주소에 위젯 테마', async () => {
    // happy-dom 은 창 주소를 읽지 않는다(창 읽기 꺼짐 — 제 콘솔에 한 줄 남긴다). 이 시험은 창 꼴만 본다.
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <ModuleWindows
          tabs={['home', 'mod-demo_ok-main', 'mod-demo_ok-second', 'mod-demo_keys-main']}
          active="mod-demo_keys-main"
          theme="dark"
          onFollow={() => {}}
        />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(view.container.querySelectorAll('[data-testid=module-frame]')).toHaveLength(2))
    const frames = [...view.container.querySelectorAll<HTMLIFrameElement>('[data-testid=module-frame]')]
    expect(frames.map((frame) => [frame.dataset.module, frame.hidden])).toEqual([
      ['demo_ok', true],
      ['demo_keys', false],
    ])
    expect(frames[1]?.getAttribute('src')).toBe('/m/mod-demo_keys-main?embed=true&theme=dark&embed_options=dark_theme')
    expect(frames[1]?.getAttribute('title')).toBe('키 데모 (구현중)')
  })
})

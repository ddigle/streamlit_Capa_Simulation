// Purpose: 시험 — 커뮤니티 화면: 저장된 아이디가 없으면 폼 → 들어가면 게임 창(/village.html · sandbox 없음)과 아이디 저장 · 다리는 창 전에 · 저장된 아이디면 바로 들어감 · 거절은 폼(입력 곁 글) · <Activity hidden> 이면 leave 와 숨김 알림, 다시 보이면 다시 들어감(숨은 게임 창에 초점을 남기지 않음) · 다른 창 판 · 아이디 바꾸기 · 말 없음 닫기(1008) 뒤 다시 붙는 중.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FakeSocket as PlainSocket } from './fakeSocket.ts'
import { identityOf, NAME_KEY_PREFIX } from './identity.ts'
import { CommunityScreen, VILLAGE_PATH } from './index.tsx'
import { COMMUNITY_TEXT } from './texts.ts'
import { CAPS, type TransportDeps } from './transport.ts'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const ME = {
  signed_in: true,
  loginid: 'demo_user',
  name: '데모 사용자',
  dept: null,
  grade: 'editor',
  grade_label: '실무자',
  sso: 'on',
}

/** 받는 말이 화면을 다시 그리므로 act 안에서 민다. */
class FakeSocket extends PlainSocket {
  override receive(message: Record<string, unknown>): void {
    act(() => super.receive(message))
  }
}

const peer = (id: string, name: string) => ({ peer: id, by: `b-${id}`, name, sid: 1, presence: {} })

function serveMe() {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
      if (url.startsWith('/api/v1/me')) return new Response(JSON.stringify({ data: ME, alerts: [], versions: {} }), { headers: API })
      return new Promise<Response>(() => undefined)
    }),
  )
}

function deps(sockets: FakeSocket[]): Partial<TransportDeps> {
  return {
    socket: () => {
      const made = new FakeSocket()
      sockets.push(made)
      return made
    },
    fetch: vi.fn<typeof fetch>(async () => new Response('', { status: 502 })),
    socketUrl: 'ws://test/api/v1/community/ws',
    random: () => 0,
    // 계정 머리를 빼 웹소켓을 곧바로 연다 — 열기 전 계정 확인(통합인증 켜짐)은 transport.test.ts 가 본다.
    headers: () => ({ 'X-Capa-Tab': 'tab-1' }),
  }
}

/** 저장을 열 때 「이 서버는 브라우저 저장」 으로 답한다 — 서버 저장일 때는 storeScreen.test.tsx 가 본다. */
function browserSaves(fetcher: typeof fetch): typeof fetch {
  return async (input, init) =>
    String(input).endsWith('/community/open') ? new Response(JSON.stringify({ data: { store: false }, alerts: [], versions: {} }), { headers: API }) : fetcher(input, init)
}

function mount(sockets: FakeSocket[], hidden = false, extra: Partial<TransportDeps> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const made = { ...deps(sockets), ...extra }
  made.fetch = browserSaves(made.fetch as typeof fetch)
  const tree = (hide: boolean) => (
    <QueryClientProvider client={client}>
      <Activity mode={hide ? 'hidden' : 'visible'}>
        <CommunityScreen deps={made} />
      </Activity>
    </QueryClientProvider>
  )
  const view = render(tree(hidden))
  return { ...view, hide: (hide: boolean) => view.rerender(tree(hide)) }
}

let sessions = 0

/** 열고 welcome — 허브는 세션마다 새 peer 를 준다. */
function welcome(socket: FakeSocket, name: string) {
  act(() => socket.onopen?.({}))
  sessions += 1
  socket.receive({ t: 'welcome', instance: 'i1', me: peer(`me${sessions}`, name), v: 1, peers: [peer('p1', '고구마')] })
}

/** 게임 창 문서의 창을 가짜로(시험 문서는 창 문서를 읽지 않는다) — 초점 돌리기를 센다. */
function fakeFrameWindow() {
  const focus = vi.fn<() => void>()
  vi.spyOn(HTMLIFrameElement.prototype, 'contentWindow', 'get').mockReturnValue({ focus } as unknown as Window)
  return focus
}

async function saveKey(): Promise<string> {
  return (await identityOf({ sso: 'on', loginid: ME.loginid })).saveKey
}

beforeEach(() => {
  window.localStorage.clear()
  serveMe()
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  delete window.capaVillage
})

describe('커뮤니티 화면', () => {
  it('저장된 아이디가 없으면 폼 — 다리는 먼저 서고, 들어가면 게임 창만(실시간은 게임 머리가 status() 로) · 아이디 저장', async () => {
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    const field = (await screen.findByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)) as HTMLInputElement
    // 다리는 폼이 그려진 바로 뒤 효과에서 선다 — 폼을 찾은 순간과 겹칠 수 있어 설 때까지 본다(들어가기 · 게임 창보다는 앞).
    await waitFor(() => expect(window.capaVillage).toBeDefined())
    expect(sockets).toEqual([])
    expect(view.container.querySelector('iframe')).toBeNull()
    fireEvent.change(field, { target: { value: '감자' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    expect(sockets).toHaveLength(1)
    expect(screen.getByRole('button', { name: COMMUNITY_TEXT.enter }).getAttribute('aria-busy')).toBe('true')
    welcome(sockets[0] as FakeSocket, '감자')
    expect(sockets[0]?.sent[0]).toEqual({ t: 'join', name: '감자', fellback: false, caps: [...CAPS] })
    const frame = screen.getByTestId('community-frame') as HTMLIFrameElement
    expect(frame.getAttribute('src')).toBe(VILLAGE_PATH)
    expect(VILLAGE_PATH).toBe('/village.html')
    expect(frame.hasAttribute('sandbox')).toBe(false)
    expect(frame.title).toBe(COMMUNITY_TEXT.frameTitle)
    expect(frame.hidden).toBe(false)
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    expect(window.capaVillage?.status()).toBe('live')
    // 게임 머리 단추를 가리지 않게 화면은 게임 창 위에 아무것도 겹치지 않는다.
    expect([...(view.container.querySelector('.cm-root')?.children ?? [])].map((node) => node.tagName)).toEqual(['IFRAME'])
    expect(window.localStorage.getItem(`${NAME_KEY_PREFIX}${await saveKey()}`)).toBe('감자')
    expect(window.capaVillage?.me()).toMatchObject({ name: '감자', saveKey: await saveKey() })
  })

  it('저장된 아이디면 폼 없이 바로 들어가고, 거절되면 폼(서버 글을 입력 곁에) — 게임 창은 띄우지 않는다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    act(() => sockets[0]?.onopen?.({}))
    sockets[0]?.receive({ t: 'refuse', code: 'name_taken', message: '이미 쓰는 아이디예요' })
    const field = (await screen.findByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)) as HTMLInputElement
    expect(field.value).toBe('감자')
    expect(view.container.querySelector('.stl-notice[data-kind="error"]')?.textContent).toContain('이미 쓰는 아이디예요')
    expect(view.container.querySelector('iframe')).toBeNull()
    expect(view.container.querySelector('.cm-hold')).toBeNull()
  })

  it('게임을 누른 채 숨으면(브라우저 「뒤로」) 초점이 숨은 게임 창에 남지 않는다 — 다른 자리에 있던 초점은 그대로', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    const frame = screen.getByTestId('community-frame')
    frame.focus()
    expect(document.activeElement).toBe(frame)
    act(() => view.hide(true))
    expect(document.activeElement).toBe(document.body)

    act(() => view.hide(false))
    const other = document.body.appendChild(document.createElement('button'))
    try {
      other.focus()
      act(() => view.hide(true))
      expect(document.activeElement).toBe(other)
    } finally {
      other.remove()
    }
  })

  it('숨으면(<Activity hidden>) 통로를 닫고 게임에 숨김을 알리며, 다시 보이면 그 아이디로 조용히 다시 들어간다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    const hidden: boolean[] = []
    const links: boolean[] = []
    window.capaVillage?.onHidden((value) => hidden.push(value))
    window.capaVillage?.room.onConnection((value) => links.push(value))
    await act(async () => undefined)
    view.hide(true)
    expect(sockets[0]?.closed).toBe(1000)
    expect(hidden).toEqual([true])
    expect(links).toEqual([true, false])
    expect(view.container.querySelector('iframe')).not.toBeNull()
    view.hide(false)
    expect(hidden).toEqual([true, false])
    // 신원 효과도 다시 돌지만 같은 열쇠라 한 번만 다시 들어간다.
    await act(async () => {
      await new Promise((done) => setTimeout(done, 20))
    })
    expect(sockets).toHaveLength(2)
    welcome(sockets[1] as FakeSocket, '감자')
    expect(sockets[1]?.sent[0]).toMatchObject({ t: 'join', name: '감자' })
    expect(links).toEqual([true, false, true])
  })

  it('다른 창에서 들어오면 가운데 판 — 「이 창으로 다시 들어오기」 로 다시 들어간다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    sockets[0]?.receive({ t: 'moved' })
    const hold = view.container.querySelector('.cm-hold')
    expect(hold?.textContent).toContain(COMMUNITY_TEXT.status.moved)
    expect(window.capaVillage?.status()).toBe('moved')
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.back }))
    expect(sockets).toHaveLength(2)
    welcome(sockets[1] as FakeSocket, '감자')
    expect(view.container.querySelector('.cm-hold')).toBeNull()
  })

  it('게임의 「아이디 바꾸기」 → 폼(취소 있음 · 게임 창은 숨김) → 새 아이디로 들어가면 폼이 닫히고 그 아이디를 적는다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    act(() => window.capaVillage?.rename())
    const field = screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder) as HTMLInputElement
    expect(field.value).toBe('감자')
    expect(screen.getByRole('button', { name: COMMUNITY_TEXT.cancel })).toBeTruthy()
    expect((screen.getByTestId('community-frame') as HTMLIFrameElement).hidden).toBe(true)
    fireEvent.change(field, { target: { value: '고구마' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    expect(sockets).toHaveLength(2)
    welcome(sockets[1] as FakeSocket, '고구마')
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    expect((screen.getByTestId('community-frame') as HTMLIFrameElement).hidden).toBe(false)
    expect(window.localStorage.getItem(`${NAME_KEY_PREFIX}${await saveKey()}`)).toBe('고구마')
  })

  it('아이디를 바꾼 뒤 끊기거나 숨었다 보여도 바꾸기 폼이 다시 서지 않는다 — 게임 창 · 표지 그대로', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    act(() => window.capaVillage?.rename())
    const field = screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder) as HTMLInputElement
    fireEvent.change(field, { target: { value: '고구마' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    act(() => sockets[1]?.onopen?.({}))
    sockets[1]?.receive({ t: 'welcome', instance: 'i1', me: peer('me2', '고구마'), v: 1, peers: [] })
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    act(() => sockets[1]?.onclose?.({ code: 1006 }))
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    expect((screen.getByTestId('community-frame') as HTMLIFrameElement).hidden).toBe(false)
    expect(window.capaVillage?.status()).toBe('retry')
    expect(view.container.querySelector('.cm-hold')).toBeNull()
    view.hide(true)
    view.hide(false)
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    expect((screen.getByTestId('community-frame') as HTMLIFrameElement).hidden).toBe(false)
    expect(sockets.at(-1)?.sent).toEqual([])
    act(() => sockets.at(-1)?.onopen?.({}))
    expect(sockets.at(-1)?.sent[0]).toMatchObject({ t: 'join', name: '고구마' })
  })

  it('열린 뒤 1008(말 없음 닫기)에 상태 창구가 켜짐이면 게임 창 · 표지 「다시 붙는 중」 그대로 — 가운데 판 · 폼 · 로그인 끝 없이 다시 붙는다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const ended = vi.fn<(reason: string | null) => void>()
    const on = vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ data: { enabled: true, online: 1, full: false, instance: 'i1' } }), { headers: API }))
    const view = mount(sockets, false, { fetch: on, onLoginEnded: ended })
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    act(() => sockets[0]?.onclose?.({ code: 1008 }))
    await waitFor(() => expect(on).toHaveBeenCalledTimes(1))
    expect(window.capaVillage?.status()).toBe('retry')
    const frame = screen.getByTestId('community-frame') as HTMLIFrameElement
    expect([frame.hidden, frame.hasAttribute('inert')]).toEqual([false, false])
    expect(view.container.querySelector('.cm-hold')).toBeNull()
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    await waitFor(() => expect(sockets).toHaveLength(2), { timeout: 3000 })
    welcome(sockets[1] as FakeSocket, '감자')
    expect(window.capaVillage?.status()).toBe('live')
    expect(ended).not.toHaveBeenCalled()
  })

  it('바꾸려던 아이디가 거절되면 폼에 글, 취소하면 적어 둔 아이디로 다시 들어가 폼이 닫힌다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    act(() => window.capaVillage?.rename())
    const field = screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder) as HTMLInputElement
    fireEvent.change(field, { target: { value: '운영' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    act(() => sockets[1]?.onopen?.({}))
    sockets[1]?.receive({ t: 'refuse', code: 'name_invalid', message: '' })
    expect(view.container.querySelector('.stl-notice[data-kind="error"]')?.textContent).toContain(COMMUNITY_TEXT.refusal.name_invalid)
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.cancel }))
    expect(sockets).toHaveLength(3)
    welcome(sockets[2] as FakeSocket, '감자')
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    expect(sockets[2]?.sent[0]).toMatchObject({ t: 'join', name: '감자' })
  })

  it('저장된 아이디로 들어가는 동안(게임 창 전) 빈 칸이 아니라 가운데 판 「다시 붙는 중」 — 들어가면 걷히고 게임 머리가 표지를 맡는다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const view = mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    const hold = view.container.querySelector('.cm-hold')
    expect(hold?.getAttribute('data-status')).toBe('retry')
    expect(hold?.textContent).toBe(COMMUNITY_TEXT.status.retry)
    expect(view.container.querySelector('iframe')).toBeNull()
    // 열리지도 못하고 끊겨도(서버 없음 — 상태 창구 502) 판은 그대로다.
    act(() => sockets[0]?.onclose?.({ code: 1006 }))
    await act(async () => undefined)
    expect(view.container.querySelector('.cm-hold')?.getAttribute('data-status')).toBe('retry')
    await waitFor(() => expect(sockets).toHaveLength(2), { timeout: 3000 })
    welcome(sockets[1] as FakeSocket, '감자')
    expect(view.container.querySelector('.cm-hold')).toBeNull()
    expect(view.container.querySelector('iframe')).not.toBeNull()
  })

  it('아이디 바꾸기 폼을 보내거나 취소하면 초점을 게임 창으로 돌린다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    const focused = fakeFrameWindow()
    act(() => window.capaVillage?.rename())
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.cancel }))
    expect(focused).toHaveBeenCalledTimes(1)
    act(() => window.capaVillage?.rename())
    const field = screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder) as HTMLInputElement
    fireEvent.change(field, { target: { value: '고구마' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    expect(focused).toHaveBeenCalledTimes(1)
    welcome(sockets[1] as FakeSocket, '고구마')
    expect(focused).toHaveBeenCalledTimes(2)
  })

  it('꽉 참이 저절로 풀릴 때 초점이 바깥 판(이 화면 밖)에 있으면 게임 창으로 옮기지 않는다 — 화면 안이나 빈 곳이면 옮긴다', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    const timers: { run: () => void; ms: number }[] = []
    mount(sockets, false, {
      setTimer: (run, ms) => timers.push({ run, ms }),
      clearTimer: () => undefined,
    })
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    const frame = screen.getByTestId('community-frame') as HTMLIFrameElement
    const focused = fakeFrameWindow()
    /** 꽉 참 거절 뒤 가장 긴 늦춤(다시 묻기)을 돌려 새 소켓을 받는다. */
    const fullThenRelease = (socket: FakeSocket) => {
      const from = timers.length
      act(() => socket.receive({ t: 'refuse', code: 'full', message: '' }))
      expect(frame.hasAttribute('inert')).toBe(true)
      const later = timers.slice(from).sort((a, b) => b.ms - a.ms)[0]
      act(() => later?.run())
    }
    const outside = document.createElement('button')
    document.body.appendChild(outside)
    try {
      fullThenRelease(sockets[0] as FakeSocket)
      outside.focus()
      await waitFor(() => expect(sockets).toHaveLength(2))
      welcome(sockets[1] as FakeSocket, '감자')
      expect(frame.hasAttribute('inert')).toBe(false)
      expect(document.activeElement).toBe(outside)
      expect(focused).not.toHaveBeenCalled()
      fullThenRelease(sockets[1] as FakeSocket)
      outside.blur()
      await waitFor(() => expect(sockets).toHaveLength(3))
      welcome(sockets[2] as FakeSocket, '감자')
      expect(focused).toHaveBeenCalledTimes(1)
    } finally {
      outside.remove()
    }
  })

  it('다른 창 판이 서면 게임 창은 입력을 받지 않고(inert) 초점은 판의 단추로 — 다시 들어가면 게임 창으로', async () => {
    window.localStorage.setItem(`${NAME_KEY_PREFIX}${await saveKey()}`, '감자')
    const sockets: FakeSocket[] = []
    mount(sockets)
    await waitFor(() => expect(sockets).toHaveLength(1))
    welcome(sockets[0] as FakeSocket, '감자')
    const frame = screen.getByTestId('community-frame') as HTMLIFrameElement
    const focused = fakeFrameWindow()
    sockets[0]?.receive({ t: 'moved' })
    expect(frame.hasAttribute('inert')).toBe(true)
    const back = screen.getByRole('button', { name: COMMUNITY_TEXT.back })
    expect(document.activeElement).toBe(back)
    fireEvent.click(back)
    expect(frame.hasAttribute('inert')).toBe(false)
    expect(focused).toHaveBeenCalledTimes(1)
  })

})

// Purpose: 시험 — 커뮤니티 화면이 서버 저장일 때: 서버 별명으로 폼 없이 바로 들어감 · 새 사람만 폼 · 못 읽음(기다림 · 깨짐) 판 · 다른 곳에서 들어옴 판과 「여기서 다시 하기」 · 바꾼 아이디 · 다른 곳에서 바뀐 막은 목록 · 숨김과 문서 닫힘의 마지막 저장 · 다시 보임 · 되살아난 문서 · 서버가 차례표를 모름(답이 올 때까지 게임을 막음) · 다리의 store.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { identityOf, saveName } from './identity.ts'
import { CommunityScreen } from './index.tsx'
import type { VillageStoreBridge } from './store.ts'
import { COMMUNITY_TEXT } from './texts.ts'
import { CAPS, type SocketLike } from './transport.ts'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const ME = { signed_in: true, loginid: 'demo_user', name: '데모 사용자', dept: null, grade: 'editor', grade_label: '실무자', sso: 'on' }
const NOW = 1_765_000_000_000
const game = (mark: unknown) => ({ v: 2, mark })
type Data = Record<string, unknown>
const ok = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers: API })
const refuse = (status: number, error: string) => new Response(JSON.stringify({ data: null, error, message: '' }), { status, headers: API })
const fresh = (turn: string, name: string | null, rev = 0, made: string | null = null, save: unknown = null) =>
  ok({ store: true, turn, same: false, name, rev, made, save, now: NOW })

class FakeSocket implements SocketLike {
  onopen: ((event: unknown) => void) | null = null
  onmessage: ((event: { data: unknown }) => void) | null = null
  onclose: ((event: { code: number }) => void) | null = null
  onerror: ((event: unknown) => void) | null = null
  readonly sent: Data[] = []
  send(data: string): void {
    this.sent.push(JSON.parse(data) as Data)
  }
  close(): void {}
  receive(message: Data): void {
    act(() => this.onmessage?.({ data: JSON.stringify(message) }))
  }
  welcome(name: string): void {
    act(() => this.onopen?.({}))
    this.receive({ t: 'welcome', instance: 'i1', me: { peer: `me${Math.random()}`, by: 'b', name, sid: 1, presence: {} }, v: 1, peers: [] })
  }
}

function mount(open: (body: Data) => Response | Promise<Response>) {
  const sockets: FakeSocket[] = []
  const posts: { path: string; body: Data; keepalive: boolean }[] = []
  const state = { open, save: (body: Data): Response => ok({ rev: body.rev ?? 0, held: false, now: NOW }) }
  const deps = {
    socket: () => {
      const made = new FakeSocket()
      sockets.push(made)
      return made
    },
    fetch: vi.fn<typeof fetch>(async (input, init) => {
      const path = String(input).split('/').at(-1) as string
      const body = JSON.parse(String(init?.body ?? '{}')) as Data
      posts.push({ path, body, keepalive: init?.keepalive === true })
      if (path === 'open') return state.open(body)
      return path === 'save' ? state.save(body) : new Response('', { status: 502 })
    }),
    socketUrl: 'ws://test',
    random: () => 0,
    headers: () => ({}),
  }
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const tree = (hide: boolean) => (
    <QueryClientProvider client={client}>
      <Activity mode={hide ? 'hidden' : 'visible'}>
        <CommunityScreen deps={deps} />
      </Activity>
    </QueryClientProvider>
  )
  const view = render(tree(false))
  const last = () => sockets.at(-1) as FakeSocket
  return { ...view, sockets, posts, state, last, saves: () => posts.filter((post) => post.path === 'save'), hide: (hide: boolean) => view.rerender(tree(hide)) }
}

const hold = () => document.querySelector('.cm-hold')
const bridge = () => window.capaVillage?.store?.() as VillageStoreBridge
/** 게임을 만질 수 없나 · 가운데 판. */
const blocked = () => [screen.getByTestId('community-frame').hasAttribute('inert'), hold()?.getAttribute('data-status') ?? null]
const opens = (r: ReturnType<typeof mount>) => r.posts.filter((post) => post.path === 'open').map((post) => post.body)
/** 답을 손으로 주는 열기. */
function slowOpen(r: ReturnType<typeof mount>): (response: Response) => Promise<void> {
  let answer: (response: Response) => void = () => undefined
  r.state.open = () => new Promise((done) => (answer = done))
  return (response) => act(async () => answer(response))
}
const same = (turn: unknown, rev: number) => ok({ store: true, turn, same: true, name: '고구마', rev, now: NOW })
/** 앞뒤로 가기에 쥐였다가 되살아난 문서의 사건. */
const turnPage = (type: 'pagehide' | 'pageshow', persisted: boolean) => act(() => void window.dispatchEvent(Object.assign(new Event(type), { persisted })))

beforeEach(() => {
  window.localStorage.clear()
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input) => (String(input).startsWith('/api/v1/me') ? ok(ME) : new Promise<Response>(() => undefined))),
  )
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  delete window.capaVillage
})

describe('서버 저장 — 커뮤니티 화면', () => {
  it('서버에 별명이 있으면 이 브라우저에 아무것도 없어도 폼 없이 그 별명으로 들어가고, 게임은 다리에서 서버의 판을 읽는다', async () => {
    const r = mount(() => fresh('t1', '고구마', 3, 'z', game(3)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    r.last().welcome('고구마')
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '고구마', fellback: false, caps: [...CAPS], turn: 't1' })
    expect(screen.getByTestId('community-frame')).toBeTruthy()
    expect(bridge().read()).toEqual(game(3))
    expect(window.capaVillage?.now()).toBeGreaterThanOrEqual(NOW)
  })

  it('이 브라우저에 적어 둔 아이디보다 서버의 별명이 먼저다', async () => {
    saveName((await identityOf({ sso: 'on', loginid: ME.loginid })).saveKey, '감자')
    const r = mount(() => fresh('t1', '고구마'))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    act(() => r.last().onopen?.({}))
    expect(r.last().sent[0]).toMatchObject({ name: '고구마' })
  })

  it('서버에도 이 브라우저에도 별명이 없으면 폼 — 보낸 아이디로 들어간다', async () => {
    const r = mount(() => fresh('t1', null))
    const field = await screen.findByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)
    expect(r.sockets).toHaveLength(0)
    fireEvent.change(field, { target: { value: '감자' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('감자')
    expect(r.last().sent[0]).toMatchObject({ name: '감자', turn: 't1' })
    expect(bridge().read()).toBeNull()
  })

  it('못 읽는 동안 게임도 폼도 띄우지 않고 「불러오는 중」 판 — 읽히면 저절로 들어간다', async () => {
    const r = mount(() => refuse(503, 'unread'))
    await waitFor(() => expect(r.posts.length).toBe(1))
    expect([hold()?.getAttribute('data-status'), hold()?.textContent]).toEqual(['load', COMMUNITY_TEXT.status.load])
    expect([screen.queryByTestId('community-frame'), screen.queryByRole('button'), screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder), r.sockets.length]).toEqual([null, null, null, 0])
    r.state.open = () => fresh('t1', '고구마')
    await waitFor(() => expect(r.sockets).toHaveLength(1), { timeout: 3_000 })
  })

  it('파일이 깨졌으면 「읽지 못했어요」 판 — 저절로 되풀이하지 않고 「지금 다시」 로 다시 연다', async () => {
    const r = mount(() => refuse(409, 'broken'))
    const again = await screen.findByRole('button', { name: COMMUNITY_TEXT.again })
    expect(hold()?.textContent).toContain(COMMUNITY_TEXT.status.broken)
    expect([document.activeElement === again, r.sockets.length, r.posts.length]).toEqual([true, 0, 1])
    r.state.open = () => fresh('t1', '고구마')
    fireEvent.click(again)
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    expect(hold()?.getAttribute('data-status')).not.toBe('broken')
  })

  it('다른 곳에서 들어오면 게임의 마지막 판을 보내고 「다른 곳에서 들어왔어요」 — 「여기서 다시 하기」 는 새 차례표로 열어 그 판을 게임에 넘긴다', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 'z', game(1)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    const loads: unknown[] = []
    bridge().onLast(() => void bridge().write(game('마지막'), true))
    bridge().onLoad((save) => loads.push(save))
    r.last().receive({ t: 'moved' })
    expect(r.saves().at(-1)).toMatchObject({ keepalive: true, body: { turn: 't1', rev: 2, made: 't1', save: game('마지막'), last: true } })
    expect(hold()?.textContent).toBe(`${COMMUNITY_TEXT.status.taken}${COMMUNITY_TEXT.here}`)
    expect(screen.getByTestId('community-frame').hasAttribute('inert')).toBe(true)
    let answer: (response: Response) => void = () => undefined
    r.state.open = () => new Promise((done) => (answer = done))
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.here }))
    expect(r.posts.at(-1)).toMatchObject({ path: 'open', body: {} })
    // 판을 받기 전에는 게임을 만지지 못한다 — 만져도 저장되지 않는다.
    expect([hold()?.getAttribute('data-status'), screen.getByTestId('community-frame').hasAttribute('inert')]).toEqual(['load', true])
    await act(async () => answer(fresh('t3', '고구마', 9, 't2', game('다른 곳'))))
    expect(loads).toEqual([game('다른 곳')])
    r.last().welcome('고구마')
    expect(r.last().sent[0]).toMatchObject({ turn: 't3' })
    expect([hold(), screen.getByTestId('community-frame').hasAttribute('inert')]).toEqual([null, false])
  })

  it('다른 곳에서 막고 푼 목록이 온 판을 게임이 prefs 로 건네면 그 들어가기(join)부터 새 목록이 실린다 — 쥐고 있던 옛 목록으로 푼 사람을 다시 막지 않는다', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 'z', { ...game(1), blk: ['무'] }))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    const tell = (save: unknown) => window.capaVillage?.room.prefs({ blk: (save as { blk: string[] }).blk, off: {} })
    tell(bridge().read())
    bridge().onLoad(tell)
    r.last().receive({ t: 'moved' })
    r.state.open = () => fresh('t3', '고구마', 9, 't2', { ...game(9), blk: ['감자'] })
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.here }))
    await waitFor(() => expect(r.sockets).toHaveLength(2))
    r.last().welcome('고구마')
    expect(r.last().sent[0]).toMatchObject({ turn: 't3', blk: ['감자'], off: { dm: false, play: false } })
  })

  it('아이디 바꾸기 폼을 연 채, 또는 아이디가 거절된 채 닫혀도 폼이 걷히고 판이 선다', async () => {
    const r = mount(() => fresh('t1', '고구마'))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    act(() => window.capaVillage?.rename())
    expect(screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeTruthy()
    r.last().receive({ t: 'moved' })
    expect([screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder), hold()?.getAttribute('data-status')]).toEqual([null, 'taken'])
    // 「여기서 다시 하기」 뒤에는 닫히기 앞의 폼이 다시 서지 않는다 — 그 폼에 남은 앞 별명이 다른 곳에서 바꾼 별명을 되돌린다.
    r.state.open = () => fresh('t2', '새고구마')
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.here }))
    await waitFor(() => expect(r.sockets).toHaveLength(2))
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
    r.last().welcome('새고구마')
    expect(r.last().sent[0]).toMatchObject({ name: '새고구마' })
    act(() => window.capaVillage?.rename())
    const field = screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)
    expect((field as HTMLInputElement).value).toBe('새고구마')
    fireEvent.change(field, { target: { value: '감자' } })
    fireEvent.submit(field.closest('form') as HTMLFormElement)
    await waitFor(() => expect(r.sockets).toHaveLength(3))
    act(() => r.last().onopen?.({}))
    expect(r.last().sent[0]).toMatchObject({ name: '감자' })
    r.last().receive({ t: 'refuse', code: 'name_taken', message: '' })
    expect(screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeTruthy()
    r.state.save = () => refuse(409, 'moved')
    expect(bridge().write(game(1), true)).toBe(true)
    await waitFor(() => expect(hold()?.getAttribute('data-status')).toBe('taken'), { timeout: 3_000 })
    expect(screen.queryByPlaceholderText(COMMUNITY_TEXT.namePlaceholder)).toBeNull()
  })

  it('숨으면 마지막 판을 먼저 보내고 통로를 닫으며, 다시 보이면 쥔 차례표로 다시 열어 들어간다 · 문서가 닫힐 때도 보낸다', async () => {
    const r = mount(() => fresh('t1', '고구마'))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    let mark = 'a'
    bridge().onLast(() => void bridge().write(game(mark), true))
    r.hide(true)
    expect(r.saves().at(-1)?.body).toMatchObject({ turn: 't1', save: game('a'), last: true })
    r.state.open = (body) => ok({ store: true, turn: body.turn, same: true, name: '고구마', rev: 1, now: NOW })
    r.hide(false)
    await waitFor(() => expect(r.sockets).toHaveLength(2))
    expect(r.posts.filter((post) => post.path === 'open').at(-1)?.body).toEqual({ turn: 't1' })
    r.last().welcome('고구마')
    mark = 'b'
    act(() => void window.dispatchEvent(new Event('pagehide')))
    expect(r.saves().at(-1)).toMatchObject({ keepalive: true, body: { save: game('b'), last: true } })
  })

  it('다시 보이면 쥔 판이 낡았을 수 있어 문이 답할 때까지 게임을 막는다 — 서버가 아직 못 읽는다고 하면 풀어 준다', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 'z', game(1)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    expect(blocked()).toEqual([false, null])
    for (const response of [refuse(503, 'unread'), same('t1', 1)]) {
      r.hide(true)
      const answer = slowOpen(r)
      r.hide(false)
      await waitFor(() => expect(blocked()).toEqual([true, 'load']))
      await answer(response)
      expect(blocked()).toEqual([false, null])
    }
    expect(opens(r)).toEqual([{}, { turn: 't1' }, { turn: 't1' }, { turn: 't1' }])
  })

  it('다시 보이는 순간 게임이 적은 판(날 넘김)은 마지막 저장으로 나가지 않는다 — 다른 곳에서 열 때 이 창을 기다리게', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 't1', game(1)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    window.capaVillage?.onHidden((hidden) => {
      if (!hidden) bridge().write(game('새 날'), true)
    })
    r.hide(true)
    const before = r.saves().length
    r.state.open = (body) => same(body.turn, 1)
    r.hide(false)
    await waitFor(() => expect(r.saves().slice(before).map((post) => post.body)).toEqual([{ turn: 't1', rev: 2, made: 't1', save: game('새 날') }]))
  })

  it('앞뒤로 가기로 되살아난 문서는 다시 보인 것과 같다 — 문을 새로 지나며 서버의 판을 받고, 그동안 게임을 막는다', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 'z', game(1)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    const loads: unknown[] = []
    bridge().onLoad((save) => loads.push(save))
    turnPage('pageshow', false)
    expect(opens(r)).toHaveLength(2)
    const answer = slowOpen(r)
    turnPage('pagehide', true)
    expect(r.saves().at(-1)?.body).toMatchObject({ last: true })
    turnPage('pageshow', true)
    await waitFor(() => expect(blocked()).toEqual([true, 'load']))
    expect(opens(r).at(-1)).toEqual({ turn: 't1' })
    await answer(fresh('t3', '고구마', 9, 't2', game('다른 곳')))
    expect([loads, r.sockets.length]).toEqual([[game('다른 곳')], 2])
    r.last().welcome('고구마')
    expect(blocked()).toEqual([false, null])
    // 되살아난 뒤의 저장은 떠나는 저장이 아니다.
    act(() => void bridge().write(game('이어서'), true))
    await waitFor(() => expect(r.saves().at(-1)?.body).toEqual({ turn: 't3', rev: 10, made: 't3', save: game('이어서') }), { timeout: 3_000 })
  })

  it('이어져 있는 줄 알던 창의 저장을 서버가 모르면(다시 뜸) 곧바로 문을 새로 지난다 — 판을 받을 때까지 게임을 막는다', async () => {
    const r = mount(() => fresh('t1', '고구마', 1, 'z', game(1)))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('고구마')
    const loads: unknown[] = []
    bridge().onLoad((save) => loads.push(save))
    r.state.save = () => refuse(410, 'reopen')
    const answer = slowOpen(r)
    act(() => void bridge().write(game('낡은 손'), true))
    await waitFor(() => expect(blocked()).toEqual([true, 'load']), { timeout: 3_000 })
    await waitFor(() => expect(opens(r)).toHaveLength(3), { timeout: 3_000 })
    r.state.save = (body) => ok({ rev: body.rev ?? 0, held: false, now: NOW })
    await answer(fresh('t3', '고구마', 9, 't2', game('다른 곳')))
    expect(loads).toEqual([game('다른 곳')])
    r.last().welcome('고구마')
    expect(blocked()).toEqual([false, null])
  })

  it('브라우저 저장 서버면 다리의 store 는 null 이고 서버 시각도 없다 — 저장 창구를 부르지 않는다', async () => {
    saveName((await identityOf({ sso: 'on', loginid: ME.loginid })).saveKey, '감자')
    const r = mount(() => ok({ store: false }))
    await waitFor(() => expect(r.sockets).toHaveLength(1))
    r.last().welcome('감자')
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '감자', fellback: false, caps: [...CAPS] })
    expect([window.capaVillage?.store(), window.capaVillage?.now(), r.saves().length]).toEqual([null, null, 0])
    r.last().receive({ t: 'moved' })
    expect(hold()?.textContent).toBe(`${COMMUNITY_TEXT.status.moved}${COMMUNITY_TEXT.back}`)
  })
})

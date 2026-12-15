// Purpose: 시험 — 커뮤니티 통로를 가짜 웹소켓 · 가짜 fetch · 가짜 시계로 몬다: 웹소켓 길 · 기능 이름표 · 바뀐 칸 합침 · 전부 다시 청함 · 봉투(보내기 · 받기 · 되돌림 · 겹침 거름) · 물러섬 넷 · 늦춤 · instance 바뀜 · 아이디 거절 · moved · full · 꺼짐 · 시작 임시 응답 · 로그인 끝 · 숨김 leave 와 다시 들어감 · 서버 저장의 문(차례표).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SESSION } from '../../text/gen/session.ts'
import { FakeSocket } from './fakeSocket.ts'
import type { Gate } from './store.ts'
import {
  backoffMs,
  CAPS,
  CommunityTransport,
  OUT_KEEP_MS,
  OUT_LIMIT,
  PING_MS,
  REQUEST_TIMEOUT_MS,
  SYNC_BYTES,
  peerOf,
  socketUrlOf,
  writeHeaders,
  type Mail,
  type PeerDiff,
  type TransportDeps,
} from './transport.ts'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const DEVICE = 'devkey0123456789abcd'

type Call = { path: string; body: Record<string, unknown> | null; init: RequestInit | undefined }
type Answer = (path: string, body: Record<string, unknown> | null) => Response | Promise<Response>

const ok = (data: unknown) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers: API })
const refuse = (status: number, error: string, message = '') => new Response(JSON.stringify({ data: null, error, message }), { status, headers: API })
const peer = (id: string, extra: Record<string, unknown> = {}) => ({ peer: id, by: `b-${id}`, name: `이름${id}`, sid: 1, presence: {}, ...extra })
const ME = peer('me', { name: '감자' })

function rig(overrides: Partial<TransportDeps> = {}) {
  const sockets: FakeSocket[] = []
  const calls: Call[] = []
  let answer: Answer = (path) => (path === 'status' ? ok({ enabled: true, online: 1, full: false, instance: 'i1' }) : new Response('', { status: 502 }))
  const fetcher = vi.fn<typeof fetch>(async (input, init) => {
    const path = String(input).replace('/api/v1/community/', '')
    const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as Record<string, unknown>) : null
    calls.push({ path, body, init })
    return answer(path, body)
  })
  const loginEnded = vi.fn<(reason: string | null) => void>()
  const accountChanged = vi.fn<TransportDeps['onAccountChanged']>()
  const offed = vi.fn<() => void>()
  const transport = new CommunityTransport({
    socket: (url) => {
      const made = new FakeSocket(url)
      sockets.push(made)
      return made
    },
    fetch: fetcher,
    socketUrl: 'ws://test/api/v1/community/ws',
    random: () => 0,
    key: () => DEVICE,
    headers: () => ({ 'X-Capa-Tab': 'tab-1', 'X-Capa-Account': 'demo%20user' }),
    onLoginEnded: loginEnded,
    onAccountChanged: accountChanged,
    onOff: offed,
    ...overrides,
  })
  const diffs: PeerDiff[] = []
  const links: boolean[] = []
  transport.onPeers((diff) => diffs.push(diff))
  transport.onConnection((connected) => links.push(connected))
  return {
    transport,
    sockets,
    calls,
    diffs,
    links,
    loginEnded,
    accountChanged,
    offed,
    answer: (next: Answer) => {
      answer = next
    },
    last: () => sockets.at(-1) as FakeSocket,
    posts: (path: string) => calls.filter((call) => call.path === path),
  }
}

/** 웹소켓을 열고 welcome 까지. */
function welcome(socket: FakeSocket, extra: Record<string, unknown> = {}) {
  socket.open()
  socket.receive({ t: 'welcome', instance: 'i1', me: ME, v: 1, peers: [ME, peer('p1')], ...extra })
}

const tick = (ms: number) => vi.advanceTimersByTimeAsync(ms)

/** 폴링 허브 — join 은 세션을 주고 sync 는 차례를 올린다(instance 를 바꿔 끼울 수 있다). */
function pollHub(r: ReturnType<typeof rig>, options: { instance?: () => string; peers?: () => unknown[] } = {}) {
  let v = 1
  r.answer((path) => {
    if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
    if (path === 'join') return ok({ session: `s${r.posts('join').length}`, instance: options.instance?.() ?? 'i1', me: ME, v, peers: options.peers?.() ?? [peer('p1')] })
    if (path === 'sync') return ok({ instance: options.instance?.() ?? 'i1', v: (v += 1), joined: [], updated: [], left: [] })
    return ok({})
  })
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('웹소켓 길', () => {
  it('열면 join(아이디 · 기기 열쇠 · fellback 거짓)을 보내고 welcome 에 실시간 · 나 · 다른 사람(나 뺌)을 든다', async () => {
    const r = rig()
    r.transport.enter('감자')
    expect(r.last().url).toBe('ws://test/api/v1/community/ws')
    welcome(r.last())
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '감자', key: DEVICE, fellback: false, caps: [...CAPS] })
    const state = r.transport.getState()
    expect([state.status, state.connected, state.me?.peer, state.fellback]).toEqual(['live', true, 'me', false])
    expect(r.diffs).toEqual([{ joined: [peerOf(peer('p1'))], updated: [], left: [] }])
    expect(r.links).toEqual([true])
    await tick(60_000)
    expect(r.sockets).toHaveLength(1)
    expect(r.calls).toEqual([])
  })

  it('presence 는 100ms 사이로 합쳐 보내고(null 은 지움으로 남김) 20초마다 ping', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    r.transport.presence({ x: 1, sy: '안녕' })
    r.transport.presence({ y: 2, sy: null })
    await tick(0)
    expect(r.last().sent.slice(1)).toEqual([{ t: 'p', patch: { x: 1, y: 2, sy: null } }])
    r.transport.presence({ x: 3 })
    await tick(99)
    expect(r.last().sent).toHaveLength(2)
    await tick(1)
    expect(r.last().sent.at(-1)).toEqual({ t: 'p', patch: { x: 3 } })
    await tick(20_000)
    expect(r.last().sent.at(-1)).toEqual({ t: 'ping' })
  })

  it('welcome 전 presence 는 모았다가 welcome 뒤에 보낸다', async () => {
    const r = rig()
    r.transport.enter('감자')
    r.transport.presence({ x: 1 })
    welcome(r.last())
    expect(r.last().sent).toEqual([
      { t: 'join', name: '감자', key: DEVICE, fellback: false, caps: [...CAPS] },
      { t: 'p', patch: { x: 1 } },
    ])
  })

  it('peers 말을 고침으로 옮기고 떠난 사람은 아는 Peer 꼴 그대로 left 로 준다', () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    r.last().receive({ t: 'peers', v: 2, joined: [peer('p2')], updated: [peer('p1', { presence: { x: 5 } })], left: [] })
    r.last().receive({ t: 'peers', v: 3, joined: [], updated: [], left: ['p2'] })
    expect(r.diffs.slice(1)).toEqual([
      { joined: [peerOf(peer('p2'))], updated: [peerOf(peer('p1', { presence: { x: 5 } }))], left: [] },
      { joined: [], updated: [], left: [peerOf(peer('p2'))] },
    ])
    expect(r.transport.peers().map((item) => item.peer)).toEqual(['p1'])
  })

  it('끊기면(30초 넘게 산 뒤) 1 · 2 · 4 초 늦춤으로 다시 붙고 다시 붙으면 이어짐을 다시 알린다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    await tick(40_000)
    r.last().drop(1006)
    expect(r.transport.getState()).toMatchObject({ status: 'retry', connected: false })
    expect(r.links).toEqual([true, false])
    await tick(999)
    expect(r.sockets).toHaveLength(1)
    await tick(1)
    expect(r.sockets).toHaveLength(2)
    welcome(r.last())
    expect(r.links).toEqual([true, false, true])
    expect(r.transport.getState().status).toBe('live')
  })
})

describe('기능 이름표 — caps · features · cp', () => {
  it('join 에 이 화면의 caps 를 싣고, features 는 둘 다 아는 기능만 참 · build 는 허브가 준 값(들어가기 전에는 모두 거짓 · null)', () => {
    const r = rig({ caps: ['delta', 'dm'] })
    expect(r.transport.features()).toEqual({ delta: false, dm: false, play: false, build: null })
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta', 'play', 3], build: 'village-Demo_1.js' })
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '감자', key: DEVICE, fellback: false, caps: ['delta', 'dm'] })
    expect(r.transport.features()).toEqual({ delta: true, dm: false, play: false, build: 'village-Demo_1.js' })
  })

  it('옛 허브(caps · build 칸 없음)로 다시 붙으면 모두 거짓 · build null — 이어짐 참을 들을 때는 이미 새 값이다', async () => {
    const r = rig({ caps: ['delta'] })
    const heard: unknown[] = []
    r.transport.onConnection((connected) => {
      if (connected) heard.push(r.transport.features())
    })
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'], build: 'village-A.js' })
    await tick(40_000)
    r.last().drop(1006)
    await tick(1_000)
    welcome(r.last(), { instance: 'i2' })
    expect(heard).toEqual([
      { delta: true, dm: false, play: false, build: 'village-A.js' },
      { delta: false, dm: false, play: false, build: null },
    ])
  })

  it('폴링 join 도 caps 를 싣고 join 답의 caps · build 를 쥔다 · Peer 의 cp 는 글만 남겨 싣고, 없으면 칸을 두지 않는다', async () => {
    const r = rig({ caps: ['dm'] })
    r.answer((path) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') {
        const peers = [peer('p1', { cp: ['dm', 4] }), peer('p2')]
        return ok({ session: 's1', instance: 'i1', me: { ...ME, cp: ['dm'] }, v: 1, peers, caps: ['dm'], build: 'village-B.js' })
      }
      return ok({ instance: 'i1', v: 2, joined: [], updated: [], left: [] })
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('join')[0]?.body).toMatchObject({ via: 'poll', caps: ['dm'] })
    expect(r.transport.features()).toEqual({ delta: false, dm: true, play: false, build: 'village-B.js' })
    expect(r.transport.peers()).toEqual([{ ...peerOf(peer('p1')), cp: ['dm'] }, peerOf(peer('p2'))])
    expect(Object.keys(r.transport.peers()[1] ?? {})).not.toContain('cp')
    expect(r.transport.getState().me?.cp).toEqual(['dm'])
  })

  it('기본 caps 는 CAPS(바뀐 칸 · 1:1 · 놀이) — 놀이를 모르는 허브(① 판)와 이어지면 놀이만 거짓, 다시 붙은 허브가 알면 참', () => {
    expect(CAPS).toEqual(['delta', 'dm', 'play'])
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta', 'dm'], build: 'village-C.js' })
    expect(r.last().sent[0]).toMatchObject({ t: 'join', caps: ['delta', 'dm', 'play'] })
    expect(r.transport.features()).toEqual({ delta: true, dm: true, play: false, build: 'village-C.js' })
    r.transport.leave()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta', 'dm', 'play'], build: 'village-D.js' })
    expect(r.transport.features()).toEqual({ delta: true, dm: true, play: true, build: 'village-D.js' })
  })
})

describe('바뀐 칸 — 합치기 · 전부 다시 청함', () => {
  const SAID = [{ i: 1, m: '안녕', t: 0 }]
  const held = (presence: Record<string, unknown>) => peer('p1', { cp: ['delta'], presence })

  it('delta 를 함께 아는 허브의 updated 는 쥔 presence 에 합치고(null 은 그 칸 지움) joined 는 갈아 끼운다 — 듣는 쪽에는 합친 전체', () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'], peers: [ME, held({ v: 1, x: 1, y: 2, sy: SAID })] })
    r.last().receive({ t: 'peers', v: 2, joined: [], updated: [{ peer: 'p1', presence: { x: 5, sy: null } }], left: [] })
    const merged = { ...peerOf(held({})), presence: { v: 1, x: 5, y: 2 } }
    expect(r.diffs.at(-1)).toEqual({ joined: [], updated: [merged], left: [] })
    expect(r.transport.peers()).toEqual([merged])
    r.last().receive({ t: 'peers', v: 3, joined: [held({ v: 1, x: 9 })], updated: [], left: [] })
    expect(r.transport.peers()[0]?.presence).toEqual({ v: 1, x: 9 })
    expect(r.last().sent.filter((m) => m.t === 'x')).toEqual([])
  })

  it('delta 를 모르는 허브(옛 허브 · 이름표 없는 허브)의 updated 는 전부라 갈아 끼운다 — 지운 칸이 남지 않는다', () => {
    for (const extra of [{}, { caps: [] }]) {
      const r = rig()
      r.transport.enter('감자')
      welcome(r.last(), { ...extra, peers: [ME, peer('p1', { presence: { x: 1, sy: SAID } })] })
      r.last().receive({ t: 'peers', v: 2, joined: [], updated: [peer('p1', { presence: { x: 5 } })], left: [] })
      expect(r.transport.peers()[0]?.presence).toEqual({ x: 5 })
    }
  })

  it('이 화면이 delta 를 모르면(caps 빈 목록) 허브가 알아도 갈아 끼운다', () => {
    const r = rig({ caps: [] })
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'], peers: [ME, peer('p1', { presence: { x: 1, sy: SAID } })] })
    r.last().receive({ t: 'peers', v: 2, joined: [], updated: [peer('p1', { presence: { x: 5 } })], left: [] })
    expect(r.transport.peers()[0]?.presence).toEqual({ x: 5 })
  })

  it('바뀐 칸 원소에 by · name · sid · cp 가 실려 오면 그 칸만 고치고, 없으면 쥔 값 그대로 · __proto__ 칸은 건너뛴다', () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'], peers: [ME, held({ x: 1 })] })
    r.last().receive({ t: 'peers', v: 2, joined: [], updated: [{ peer: 'p1', presence: { y: 3 } }], left: [] })
    expect(r.transport.peers()[0]).toEqual({ ...peerOf(held({})), presence: { x: 1, y: 3 } })
    r.last().onmessage?.({ data: '{"t":"peers","v":3,"joined":[],"updated":[{"peer":"p1","name":"새이름","sid":4,"cp":["delta",2],"presence":{"__proto__":{"x":9},"y":4}}],"left":[]}' })
    const now = r.transport.peers()[0]
    expect(now).toEqual({ ...peerOf(held({})), name: '새이름', sid: 4, cp: ['delta'], presence: { x: 1, y: 4 } })
    expect(Object.getPrototypeOf(now?.presence)).toBe(Object.prototype)
  })

  it('제 바뀐 칸은 버린다 — 나(me)를 건드리지 않고 상태 알림 · 사람 바뀜도 없다', () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'] })
    const me = r.transport.getState().me
    const heard = vi.fn<() => void>()
    r.transport.subscribe(heard)
    r.last().receive({ t: 'peers', v: 2, joined: [], updated: [{ peer: 'me', presence: { x: 3 } }], left: [] })
    expect(r.transport.getState().me).toBe(me)
    expect(heard).not.toHaveBeenCalled()
    expect(r.diffs).toHaveLength(1)
  })

  it('웹소켓: 모르는 사람의 바뀐 칸은 버리고 x full 을 10초에 한 번 청한다 — 허브가 준 전부(joined)로 메운다', () => {
    let at = 0
    const r = rig({ now: () => at })
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta'] })
    const ghost = { t: 'peers', v: 2, joined: [], updated: [{ peer: 'ghost', presence: { x: 1 } }, { peer: 'p1', presence: { x: 2 } }], left: [] }
    const asks = () => r.last().sent.filter((m) => m.t === 'x')
    r.last().receive(ghost)
    expect(r.transport.peers().map((item) => [item.peer, item.presence])).toEqual([['p1', { x: 2 }]])
    expect(asks()).toEqual([{ t: 'x', k: 'full' }])
    at += 9_999
    r.last().receive(ghost)
    expect(asks()).toHaveLength(1)
    at += 1
    r.last().receive(ghost)
    expect(asks()).toHaveLength(2)
    r.last().receive({ t: 'peers', v: 3, joined: [ME, peer('p1', { presence: { x: 2 } }), peer('ghost', { presence: { x: 1, y: 1 } })], updated: [], left: [] })
    expect(r.transport.peers().map((item) => [item.peer, item.presence])).toEqual([
      ['p1', { x: 2 }],
      ['ghost', { x: 1, y: 1 }],
    ])
  })

  it('전체 목록 표지(whole)가 붙은 joined 에 없는 사람은 떠남으로 걷는다 — 표지가 없으면 그대로 둔다', () => {
    const r = rig()
    r.transport.enter('감자')
    const gone = peer('gone', { presence: { x: 7 } })
    welcome(r.last(), { caps: ['delta'], peers: [ME, held({ x: 1 }), gone] })
    r.last().receive({ t: 'peers', v: 2, joined: [ME, held({ x: 2 })], updated: [], left: [] })
    expect(r.transport.peers().map((item) => item.peer)).toEqual(['p1', 'gone'])
    r.last().receive({ t: 'peers', v: 3, joined: [ME, held({ x: 3 }), peer('p2')], updated: [], left: [], whole: true })
    expect(r.diffs.at(-1)).toEqual({ joined: [peerOf(peer('p2'))], updated: [{ ...peerOf(held({})), presence: { x: 3 } }], left: [peerOf(gone)] })
    expect(r.transport.peers().map((item) => item.peer)).toEqual(['p1', 'p2'])
  })

  it('폴링 sync 답의 전체 목록 표지도 같다 — 모두 떠났으면 빈 목록으로 걷는다', async () => {
    const r = rig()
    r.answer((path) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') return ok({ session: 's1', instance: 'i1', me: ME, v: 1, peers: [held({ x: 0 })], caps: ['delta'], build: null })
      if (path === 'sync') return ok({ instance: 'i1', v: 9, joined: [], updated: [], left: [], whole: true })
      return ok({})
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.transport.peers()).toHaveLength(1)
    await tick(1000)
    expect(r.transport.peers()).toEqual([])
    expect(r.diffs.at(-1)?.left.map((item) => item.peer)).toEqual(['p1'])
  })

  it('폴링: 모르는 사람의 바뀐 칸을 받으면 다음 sync 의 since 를 0 으로(10초에 한 번) — 그다음은 다시 받은 차례', async () => {
    let at = 0
    const r = rig({ now: () => at })
    let v = 1
    const updates: unknown[][] = [[{ peer: 'ghost', presence: { x: 1 } }]]
    r.answer((path) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') return ok({ session: 's1', instance: 'i1', me: ME, v, peers: [held({ x: 0 })], caps: ['delta'], build: null })
      if (path === 'sync') return ok({ instance: 'i1', v: (v += 1), joined: [], updated: updates.shift() ?? [], left: [] })
      return ok({})
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    await tick(1000)
    expect(r.posts('sync').map((call) => call.body?.since)).toEqual([1])
    await tick(1000)
    expect(r.posts('sync').map((call) => call.body?.since)).toEqual([1, 0])
    await tick(1000)
    expect(r.posts('sync').map((call) => call.body?.since)).toEqual([1, 0, 3])
    updates.push([{ peer: 'ghost2', presence: {} }])
    await tick(1000)
    await tick(1000)
    expect(r.posts('sync').map((call) => call.body?.since).slice(-2)).toEqual([4, 5])
    expect(r.sockets.at(-1)?.sent.filter((m) => m.t === 'x')).toEqual([])
  })
})

describe('늦춤 · 흔들림', () => {
  it('1 · 2 · 4 · 8 … 최대 30초에 흔들림(그 값의 25% 안)', () => {
    expect([0, 1, 2, 3, 4, 5, 9].map((attempt) => backoffMs(attempt, () => 0))).toEqual([1000, 2000, 4000, 8000, 16000, 30000, 30000])
    expect(backoffMs(0, () => 1)).toBe(1250)
    expect(backoffMs(8, () => 0.5)).toBe(33750)
  })

  it('서버가 닿지 않으면(열리기 전 닫힘 · 상태도 답 없음) 물러서지 않고 늦춤을 늘려 웹소켓으로 다시', async () => {
    const r = rig()
    r.answer(() => Promise.reject(new TypeError('Failed to fetch')))
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    await tick(1000)
    expect(r.sockets).toHaveLength(2)
    r.last().drop(1006)
    await tick(0)
    await tick(1999)
    expect(r.sockets).toHaveLength(2)
    await tick(1)
    expect(r.sockets).toHaveLength(3)
    expect(r.transport.getState()).toMatchObject({ fellback: false, status: 'retry' })
    expect(r.posts('join')).toEqual([])
  })
})

describe('폴링으로 물러섬 — 넷', () => {
  it('거절: 열리기 전에 닫혔는데 상태 창구는 답하면 폴링 join(fellback 참 · via poll) → 1초마다 sync', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('status')).toHaveLength(1)
    expect(r.posts('join')[0]?.body).toEqual({ name: '감자', key: DEVICE, via: 'poll', fellback: true, caps: [...CAPS] })
    expect(r.transport.getState()).toMatchObject({ status: 'slow', connected: true, fellback: true })
    r.transport.presence({ x: 1 })
    r.transport.presence({ y: 2 })
    await tick(1000)
    expect(r.posts('sync')[0]?.body).toEqual({ session: 's1', since: 1, patch: { x: 1, y: 2 } })
    await tick(1000)
    expect(r.posts('sync')[1]?.body).toEqual({ session: 's1', since: 2 })
    expect(r.sockets).toHaveLength(1)
  })

  it('걸림: 5초 안에 열리지 않으면 그 웹소켓을 닫고 폴링', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    await tick(4999)
    expect(r.posts('join')).toEqual([])
    await tick(1)
    expect(r.sockets[0]?.closed).toBe(1000)
    expect(r.posts('join')).toHaveLength(1)
    expect(r.transport.getState().status).toBe('slow')
  })

  it('welcome 없음: 열린 뒤 5초 안에 welcome 이 없으면 폴링', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    r.last().open()
    await tick(4999)
    expect(r.posts('join')).toEqual([])
    await tick(1)
    expect(r.posts('join')).toHaveLength(1)
    expect(r.transport.getState().fellback).toBe(true)
  })

  it('잦은 끊김: 2분 안에 30초를 못 간 끊김 세 번이면 폴링 — 두 번 · 긴 연결 뒤 끊김은 아니다', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    for (let round = 0; round < 2; round += 1) {
      welcome(r.last())
      await tick(5_000)
      r.last().drop(1006)
      await tick(backoffMs(round, () => 0))
    }
    expect(r.transport.getState().fellback).toBe(false)
    welcome(r.last())
    await tick(5_000)
    r.last().drop(1011)
    await tick(0)
    expect(r.transport.getState().fellback).toBe(true)
    expect(r.posts('join')).toHaveLength(1)
  })

  it('짧은 끊김도 2분이 지난 것은 세지 않는다(긴 연결을 사이에 둔 짧은 끊김 셋)', async () => {
    const r = rig()
    r.transport.enter('감자')
    for (const lived of [25_000, 130_000, 5_000, 5_000]) {
      welcome(r.last())
      await tick(lived)
      r.last().drop(1006)
      await tick(1_000)
    }
    expect(r.transport.getState().fellback).toBe(false)
    expect(r.sockets).toHaveLength(5)
  })

  it('물러선 화면은 숨었다 다시 들어가도 폴링에 머문다(그 화면 수명 동안)', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    r.transport.leave()
    await tick(0)
    expect(r.posts('leave')[0]?.body).toEqual({ session: 's1' })
    expect(r.posts('leave')[0]?.init?.keepalive).toBe(true)
    r.transport.enter('감자')
    await tick(0)
    expect(r.sockets).toHaveLength(1)
    expect(r.posts('join')).toHaveLength(2)
  })
})

describe('폴링 갈래', () => {
  it('join 답을 기다리는 사이 멈추면(숨음) 늦게 온 세션에 leave 를 보내 남기지 않는다', async () => {
    const r = rig()
    let release = (): void => undefined
    const gate = new Promise<void>((done) => {
      release = done
    })
    r.answer(async (path) => {
      if (path === 'status') return ok({ enabled: true })
      if (path === 'join') {
        await gate
        return ok({ session: 'late1', instance: 'i1', me: ME, v: 1, peers: [] })
      }
      return ok({})
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('join')).toHaveLength(1)
    r.transport.leave()
    release()
    await tick(0)
    expect(r.posts('leave').map((call) => call.body)).toEqual([{ session: 'late1' }])
    expect(r.transport.getState().connected).toBe(false)
    await tick(5_000)
    expect(r.posts('sync')).toEqual([])
  })

  it('instance 가 바뀌면 세션을 버리고 늦춤 + 흔들림 뒤 다시 join — 그 사이 떠난 사람은 left', async () => {
    const r = rig()
    let instance = 'i1'
    let others = [peer('p1'), peer('p2')]
    pollHub(r, { instance: () => instance, peers: () => others })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.transport.peers().map((item) => item.peer)).toEqual(['p1', 'p2'])
    instance = 'i2'
    others = [peer('p2'), peer('p3')]
    await tick(1000)
    expect(r.transport.getState()).toMatchObject({ connected: false, status: 'retry' })
    await tick(999)
    expect(r.posts('join')).toHaveLength(1)
    await tick(1)
    expect(r.posts('join')).toHaveLength(2)
    expect(r.diffs.at(-1)).toEqual({ joined: [peerOf(peer('p3'))], updated: [peerOf(peer('p2'))], left: [peerOf(peer('p1'))] })
    expect(r.links).toEqual([true, false, true])
  })

  it('sync 가 망 끊김이면 보낸 patch 를 되돌려 다음 sync 에 싣고, no_session 이면 다시 join', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    r.answer((path) => (path === 'sync' ? Promise.reject(new TypeError('Failed to fetch')) : ok({})))
    r.transport.presence({ x: 1 })
    await tick(1000)
    expect(r.transport.getState()).toMatchObject({ connected: false, status: 'retry' })
    r.transport.presence({ y: 2 })
    r.answer((path) => (path === 'sync' ? refuse(404, 'no_session') : ok({ session: 's9', instance: 'i1', me: ME, v: 4, peers: [] })))
    await tick(1000)
    expect(r.posts('sync').at(-1)?.body).toEqual({ session: 's1', since: 1, patch: { x: 1, y: 2 } })
    await tick(0)
    expect(r.posts('join')).toHaveLength(2)
    expect(r.transport.getState()).toMatchObject({ connected: true, status: 'slow' })
  })

  it('POST 는 바깥 틀 쓰기 머리 둘(탭 표지 · 계정)과 JSON 을 싣고 옮김을 따르지 않는다', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    const init = r.posts('join')[0]?.init
    expect(init?.method).toBe('POST')
    expect(init?.redirect).toBe('manual')
    expect(init?.headers).toEqual({
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Capa-Tab': 'tab-1',
      'X-Capa-Account': 'demo%20user',
    })
    expect(writeHeaders({ 'X-Capa-Tab': 't', 'X-Capa-Account': 'a', 'X-Capa-Eq': 's:r', 'X-Capa-Preview': 'viewer' })).toEqual({
      'X-Capa-Tab': 't',
      'X-Capa-Account': 'a',
    })
  })
})

describe('거절 · 옮김 · 꽉 참 · 꺼짐', () => {
  it('웹소켓 refuse(아이디)는 다시 붙지 않고 거절 글을 든다 — 다시 들어가면 걷힌다', async () => {
    const r = rig()
    r.transport.enter('감자')
    r.last().open()
    r.last().receive({ t: 'refuse', code: 'name_taken', message: '이미 쓰는 아이디예요' })
    r.last().drop(4001)
    expect(r.transport.getState().refusal).toEqual({ code: 'name_taken', message: '이미 쓰는 아이디예요' })
    await tick(120_000)
    expect(r.sockets).toHaveLength(1)
    r.transport.enter('고구마')
    expect(r.transport.getState().refusal).toBeNull()
    expect(r.sockets).toHaveLength(2)
  })

  it('폴링 join 의 아이디 거절도 같은 갈래(name_invalid)', async () => {
    const r = rig()
    r.answer((path) => (path === 'status' ? ok({ enabled: true }) : refuse(400, 'name_invalid', '쓸 수 없는 글자예요')))
    r.transport.enter('<감자>')
    r.last().drop(1006)
    await tick(0)
    expect(r.transport.getState().refusal).toEqual({ code: 'name_invalid', message: '쓸 수 없는 글자예요' })
    await tick(60_000)
    expect(r.posts('join')).toHaveLength(1)
  })

  it('moved(웹소켓 말 · sync 거절)는 그 창을 멈추고 다시 붙지 않는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    r.last().receive({ t: 'moved' })
    r.last().drop(4002)
    expect(r.transport.getState()).toMatchObject({ status: 'moved', connected: false })
    await tick(120_000)
    expect(r.sockets).toHaveLength(1)

    const p = rig()
    pollHub(p)
    p.transport.enter('감자')
    p.last().drop(1006)
    await tick(0)
    p.answer((path) => (path === 'sync' ? refuse(409, 'moved') : ok({})))
    await tick(1000)
    expect(p.transport.getState().status).toBe('moved')
    await tick(60_000)
    expect(p.posts('sync')).toHaveLength(1)
    expect(p.posts('leave')).toEqual([])
  })

  it('full 은 「꽉 참」 표지로 두고 30초 늦춤 뒤에 다시 묻는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    r.last().open()
    r.last().receive({ t: 'refuse', code: 'full', message: '' })
    r.last().drop(4001)
    expect(r.transport.getState()).toMatchObject({ status: 'full', refusal: null })
    await tick(29_999)
    expect(r.sockets).toHaveLength(1)
    await tick(1)
    expect(r.sockets).toHaveLength(2)
    welcome(r.last())
    expect(r.transport.getState().status).toBe('live')
  })

  it('off(창구 404 · refuse off)는 멈추고 바깥 틀에 알린다', async () => {
    const r = rig()
    r.answer((path) => (path === 'status' ? ok({ enabled: true }) : refuse(404, 'off')))
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.transport.getState().status).toBe('off')
    expect(r.offed).toHaveBeenCalledTimes(1)
    await tick(60_000)
    expect(r.posts('join')).toHaveLength(1)
  })

  it('시작 임시 응답(재시작 중 — X-Capa-Stage 200 안내 쪽)은 꺼짐이 아니다 — 다시 붙는 중으로 기다렸다가 앱이 다시 서면 실시간', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    await tick(40_000)
    r.answer(() => new Response('<!doctype html><title>점검 중</title>', { headers: { 'Content-Type': 'text/html', [SESSION.headers.stage]: '1' } }))
    r.last().drop(1012)
    await tick(1_000)
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('status')).toHaveLength(1)
    expect(r.transport.getState()).toMatchObject({ status: 'retry', connected: false, fellback: false, ended: false })
    expect([r.offed.mock.calls.length, r.loginEnded.mock.calls.length]).toEqual([0, 0])
    r.answer((path) => (path === 'status' ? ok({ enabled: true, online: 0, full: false, instance: 'i2' }) : new Response('', { status: 502 })))
    await tick(2_000)
    expect(r.sockets).toHaveLength(3)
    welcome(r.last(), { instance: 'i2' })
    expect(r.transport.getState()).toMatchObject({ status: 'live', connected: true, fellback: false })
  })
})

describe('로그인 끝 · 계정 바뀜', () => {
  it('POST 401 은 바깥 틀 로그인 끝 길로(까닭 머리) 넘기고 다시 붙지 않는다', async () => {
    const r = rig()
    r.answer((path) => (path === 'status' ? ok({ enabled: true }) : new Response('login required', { status: 401, headers: { [SESSION.headers.reason]: 'other' } })))
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.loginEnded).toHaveBeenCalledWith('other')
    expect(r.transport.getState().ended).toBe(true)
    r.transport.enter('감자')
    await tick(60_000)
    expect(r.sockets).toHaveLength(1)
  })

  it('열린 뒤 1008 은 상태 창구로 가른다 — 401 이면 로그인 끝, 404 면 꺼짐, 켜짐이면 다시 붙기', async () => {
    const a = rig()
    a.transport.enter('감자')
    welcome(a.last())
    a.answer(() => new Response('', { status: 401 }))
    a.last().drop(1008)
    await tick(0)
    expect(a.loginEnded).toHaveBeenCalledWith(null)

    const b = rig()
    b.transport.enter('감자')
    welcome(b.last())
    b.answer(() => refuse(404, 'off'))
    b.last().drop(1008)
    await tick(0)
    expect([b.transport.getState().status, b.offed.mock.calls.length, b.loginEnded.mock.calls.length]).toEqual(['off', 1, 0])

    // 허브의 말 없음 닫기(얼었다 깨어난 탭) — 상태 창구가 켜짐이면 로그인 끝 · 꺼짐 없이 「다시 붙는 중」 뒤 새 웹소켓으로 실시간.
    const c = rig()
    c.transport.enter('감자')
    welcome(c.last())
    await tick(40_000)
    c.last().drop(1008)
    await tick(0)
    expect(c.posts('status')).toHaveLength(1)
    expect(c.transport.getState()).toMatchObject({ status: 'retry', connected: false, ended: false, fellback: false })
    await tick(1000)
    expect(c.sockets).toHaveLength(2)
    welcome(c.last())
    expect(c.transport.getState()).toMatchObject({ status: 'live', connected: true, ended: false, fellback: false })
    expect([c.loginEnded.mock.calls.length, c.offed.mock.calls.length, c.accountChanged.mock.calls.length]).toEqual([0, 0, 0])
  })

  it('409 계정 바뀜은 바깥 틀 멈춤 판 길로', async () => {
    const stop = { headline: '다른 계정', icon: 'block', refresh: '새로고침', tip: '', contact: null, reference: '' }
    const r = rig()
    r.answer((path) => (path === 'status' ? ok({ enabled: true }) : new Response(JSON.stringify({ error: 'account_changed', stop }), { status: 409, headers: API })))
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.accountChanged).toHaveBeenCalledWith(stop)
    expect(r.transport.getState().ended).toBe(true)
  })
})

describe('통합인증 켜짐 — 웹소켓을 열기 전 계정 확인', () => {
  const STOP = { headline: '다른 계정', icon: 'block', refresh: '새로고침', tip: '', contact: null, reference: '' }
  const signedIn = () => rig({ key: () => null })

  it('기기 열쇠가 없고 계정 머리가 있으면 상태 창구에 쓰기 머리를 실어 묻고, 답이 오면 연다(join 에 key 없음)', async () => {
    const r = signedIn()
    r.transport.enter('감자')
    expect(r.sockets).toHaveLength(0)
    await tick(0)
    expect(r.posts('status')).toHaveLength(1)
    expect(r.posts('status')[0]?.init?.headers).toMatchObject({ 'X-Capa-Tab': 'tab-1', 'X-Capa-Account': 'demo%20user' })
    expect(r.posts('status')[0]?.init?.redirect).toBe('manual')
    expect(r.sockets).toHaveLength(1)
    r.last().open()
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '감자', fellback: false, caps: [...CAPS] })
  })

  it('다시 붙을 때마다 다시 묻는다 — 같은 브라우저에서 다른 사람이 로그인했으면(409) 웹소켓을 열지 않고 멈춤 판 길로', async () => {
    const r = signedIn()
    r.transport.enter('감자')
    await tick(0)
    welcome(r.last())
    await tick(40_000)
    r.answer((path) => (path === 'status' ? new Response(JSON.stringify({ error: 'account_changed', stop: STOP }), { status: 409, headers: API }) : ok({})))
    r.last().drop(1006)
    await tick(1_000)
    expect(r.posts('status')).toHaveLength(2)
    expect(r.sockets).toHaveLength(1)
    expect(r.accountChanged).toHaveBeenCalledWith(STOP)
    expect(r.transport.getState()).toMatchObject({ ended: true, connected: false })
    await tick(60_000)
    expect(r.sockets).toHaveLength(1)
  })

  it('그 물음이 401 이면 로그인 끝 길로(까닭 머리) — 웹소켓을 열지 않는다', async () => {
    const r = signedIn()
    r.answer(() => new Response('', { status: 401, headers: { ...API, [SESSION.headers.reason]: 'other' } }))
    r.transport.enter('감자')
    await tick(0)
    expect(r.loginEnded).toHaveBeenCalledWith('other')
    expect(r.sockets).toHaveLength(0)
  })

  it('그 물음이 답하지 못하면(망 오류) 그대로 연다 — 닫힘 갈래가 가른다', async () => {
    const r = signedIn()
    r.answer(() => Promise.reject(new TypeError('network')))
    r.transport.enter('감자')
    await tick(0)
    expect(r.sockets).toHaveLength(1)
  })

  it('묻는 사이 멈추면(숨음) 열지 않는다', async () => {
    const r = signedIn()
    r.transport.enter('감자')
    r.transport.leave()
    await tick(0)
    expect(r.sockets).toHaveLength(0)
  })

  it('꺼짐(기기 열쇠 있음)은 묻지 않고 곧바로 연다', () => {
    const r = rig()
    r.transport.enter('감자')
    expect(r.sockets).toHaveLength(1)
    expect(r.posts('status')).toHaveLength(0)
  })
})

describe('서버 저장의 문 — 차례표', () => {
  const go = (turn: string, name: string | null = null) => ({ kind: 'go', turn, name }) as const

  /** 문이 부를 때마다 차례대로 답한다(마지막 것을 되풀이). */
  function gated(answers: Gate[], overrides: Partial<TransportDeps> = {}) {
    const gate = vi.fn<() => Promise<Gate>>(async () => (answers.length > 1 ? answers.shift() : answers[0]) as Gate)
    const onMoved = vi.fn<() => void>()
    return { ...rig({ gate, onMoved, key: () => null, ...overrides }), gate, onMoved }
  }

  it('문을 지난 뒤에 웹소켓을 열고 join 에 차례표를 싣는다 — 서버 별명이 적어 둔 아이디를 이기고, 계정 확인은 문이 겸한다', async () => {
    const r = gated([go('t1', '고구마')])
    r.transport.enter('감자')
    expect(r.sockets).toHaveLength(0)
    await tick(0)
    r.last().open()
    expect(r.last().sent[0]).toEqual({ t: 'join', name: '고구마', fellback: false, caps: [...CAPS], turn: 't1' })
    expect([r.calls.length, r.transport.getState().name]).toEqual([0, '고구마'])
  })

  it('폼에서 온 아이디는 들어갈 때까지 서버 별명을 이긴다 — 중간에 끊기거나 숨었다 보여도, 들어간 뒤에는 다시 서버 별명', async () => {
    const r = gated([go('t1', '고구마')])
    r.transport.enter('감자', true)
    await tick(0)
    r.last().open()
    expect(r.last().sent[0]).toMatchObject({ name: '감자' })
    r.transport.leave()
    r.transport.enter('감자')
    await tick(0)
    welcome(r.last())
    expect(r.last().sent[0]).toMatchObject({ name: '감자' })
    r.transport.enter('감자')
    await tick(0)
    r.last().open()
    expect(r.last().sent[0]).toMatchObject({ name: '고구마' })
  })

  it('폼에서 온 아이디가 거절되면 그 뒤는 서버 별명이다(취소하면 앞 아이디로)', async () => {
    const r = gated([go('t1', '고구마')])
    r.transport.enter('감자', true)
    await tick(0)
    r.last().open()
    r.last().receive({ t: 'refuse', code: 'name_taken', message: '쓰는 아이디예요' })
    expect(r.transport.getState().refusal?.code).toBe('name_taken')
    r.transport.enter('감자')
    await tick(0)
    r.last().open()
    expect(r.last().sent[0]).toMatchObject({ name: '고구마' })
  })

  it('기다림이면 늦춤 뒤 문부터 다시, 닫힘 · 꺼짐이면 그 갈래, 로그인 끝이면 멈춘다 — 어느 것도 웹소켓을 열지 않는다', async () => {
    const wait = gated([{ kind: 'wait' }, go('t1')])
    wait.transport.enter('감자')
    await tick(0)
    expect([wait.sockets.length, wait.transport.getState().status]).toEqual([0, 'retry'])
    await tick(1_000)
    expect([wait.sockets.length, wait.gate.mock.calls.length]).toEqual([1, 2])
    for (const kind of ['moved', 'off', 'ended'] as const) {
      const r = gated([{ kind }])
      r.transport.enter('감자')
      await tick(60_000)
      expect([r.sockets.length, r.gate.mock.calls.length, r.transport.getState().status]).toEqual([0, 1, kind === 'ended' ? 'retry' : kind])
      expect([r.onMoved.mock.calls.length, r.offed.mock.calls.length]).toEqual([kind === 'moved' ? 1 : 0, kind === 'off' ? 1 : 0])
    }
  })

  it('문을 기다리는 사이 숨거나 다시 들어가면 낡은 답은 버린다', async () => {
    const answers: ((gate: Gate) => void)[] = []
    const r = rig({ key: () => null, gate: () => new Promise((done) => void answers.push(done)) })
    r.transport.enter('감자')
    r.transport.leave()
    answers[0]?.(go('t1'))
    await tick(0)
    expect(r.sockets).toHaveLength(0)
    r.transport.enter('감자')
    r.transport.enter('감자')
    answers[1]?.(go('t2'))
    await tick(0)
    expect(r.sockets).toHaveLength(0)
    answers[2]?.(go('t3'))
    await tick(0)
    expect(r.sockets).toHaveLength(1)
  })

  it('join 의 reopen 거절은 다시 붙기라 문부터 새로 — 새 차례표로 들어간다', async () => {
    const r = gated([go('t1'), go('t2')])
    r.transport.enter('감자')
    await tick(0)
    r.last().open()
    r.last().receive({ t: 'refuse', code: 'reopen', message: '' })
    await tick(1_000)
    r.last().open()
    expect(r.last().sent[0]).toMatchObject({ turn: 't2' })
    expect(r.onMoved).not.toHaveBeenCalled()
  })

  it('다시 이으라 하면(서버가 차례표를 모름) 웹소켓을 버리고 1초 뒤 문부터 — 짧은 끊김으로 세지 않아 몇 번이어도 물러서지 않는다', async () => {
    const r = gated([go('t1'), go('t2'), go('t3'), go('t4'), go('t5')])
    r.transport.enter('감자')
    await tick(0)
    for (const turn of ['t1', 't2', 't3', 't4']) {
      welcome(r.last())
      expect(r.last().sent[0]).toMatchObject({ turn })
      const old = r.last()
      r.transport.reconnect()
      expect([old.closed, r.transport.getState().status, r.transport.getState().connected]).toEqual([1000, 'retry', false])
      await tick(999)
      expect(r.last()).toBe(old)
      await tick(1)
    }
    expect([r.sockets.length, r.gate.mock.calls.length, r.transport.getState().fellback]).toEqual([5, 5, false])
  })

  it('다시 이으라 하면 폴링은 세션을 버리고 문부터, 늦춰 기다리던 중이면 처음 사이(1초)로 당긴다 · 멈춘 통로(숨음 · 닫힘)는 깨우지 않는다', async () => {
    const r = gated([go('t1'), go('t2')], { socket: () => { throw new Error('막힘') } })
    pollHub(r)
    r.transport.enter('감자')
    await tick(0)
    expect(r.transport.getState().status).toBe('slow')
    r.transport.reconnect()
    await tick(1_000)
    expect([r.gate.mock.calls.length, r.posts('join').map((call) => call.body?.turn), r.posts('leave').length]).toEqual([2, ['t1', 't2'], 0])

    const late = gated([{ kind: 'wait' }, { kind: 'wait' }, { kind: 'wait' }, { kind: 'wait' }, go('t1')])
    late.transport.enter('감자')
    await tick(7_000)
    expect(late.gate).toHaveBeenCalledTimes(4)
    late.transport.reconnect()
    await tick(1_000)
    expect([late.gate.mock.calls.length, late.sockets.length]).toEqual([5, 1])

    for (const stop of ['leave', 'moved'] as const) {
      const s = gated([go('t1')])
      s.transport.enter('감자')
      await tick(0)
      welcome(s.last())
      if (stop === 'leave') s.transport.leave()
      else s.transport.stepAside('moved')
      const { status } = s.transport.getState()
      s.transport.reconnect()
      await tick(60_000)
      expect([s.gate.mock.calls.length, s.transport.getState().status]).toEqual([1, status])
    }
  })

  it('폴링 join 에도 차례표를 싣는다 — 쥔 세션을 잇거나 세션만 잃었으면 문을 지나지 않고 쥔 차례표로, 허브가 그 차례표를 모르면(reopen) 문부터 새로', async () => {
    const r = gated([go('t1', '감자'), go('t2', '감자')])
    r.answer((path, body) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') {
        if (r.posts('join').length === 2) return refuse(410, 'reopen')
        return ok({ session: `s${String(body?.turn)}`, instance: 'i1', me: ME, v: 1, peers: [] })
      }
      if (r.posts('sync').length === 2) return new Response('', { status: 502 })
      if (r.posts('sync').length === 4) return refuse(409, 'no_session')
      return ok({ instance: 'i1', v: 1, joined: [], updated: [], left: [] })
    })
    r.transport.enter('감자')
    await tick(0)
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('join')[0]?.body).toEqual({ name: '감자', via: 'poll', fellback: true, caps: [...CAPS], turn: 't1' })
    await tick(10_000)
    expect(r.posts('join').map((call) => call.body?.turn)).toEqual(['t1', 't1', 't2'])
    expect([r.gate.mock.calls.length, r.transport.getState().status]).toEqual([2, 'slow'])
  })

  it('닫히기 바로 앞에 알린다 — 그때는 아직 이어져 있다(마지막 판을 보낼 때)', async () => {
    const r = gated([go('t1')], { onMoved: () => void seen.push(r.transport.getState().connected) })
    const seen: boolean[] = []
    r.transport.enter('감자')
    await tick(0)
    welcome(r.last())
    r.last().receive({ t: 'moved' })
    expect([seen, r.transport.getState().status]).toEqual([[true], 'moved'])
  })

  it('저장의 창구(open · save)도 같은 쓰기 머리로 부르고, 거절 코드를 돌려주며, 401 은 로그인 끝 길로', async () => {
    const r = rig({ key: () => null })
    r.answer((path) => (path === 'open' ? ok({ store: false }) : refuse(409, 'moved', '다른 곳에서 들어왔어요')))
    expect(await r.transport.post('open', {})).toEqual({ kind: 'ok', data: { store: false } })
    expect(await r.transport.post('save', { turn: 't1' }, true)).toMatchObject({ kind: 'refused', code: 'moved' })
    expect(r.calls.at(-1)?.init).toMatchObject({ method: 'POST', keepalive: true, headers: { 'X-Capa-Tab': 'tab-1' } })
    // 앱의 404 는 봉투의 코드 그대로(이 창구가 없는 옛 서버 · 꺼짐), 앱이 아닌 404 와 시작 안내 쪽은 실패 — 저장이 되풀이할지 브라우저 저장으로 갈지를 여기서 가른다.
    for (const code of ['not_found', 'off']) {
      r.answer(() => refuse(404, code))
      expect(await r.transport.post('open', {})).toMatchObject({ kind: 'refused', code })
    }
    for (const page of [new Response('<html>없음</html>', { status: 404 }), new Response('<html>준비 중</html>', { headers: { 'Content-Type': 'text/html' } })]) {
      r.answer(() => page)
      expect(await r.transport.post('open', {})).toEqual({ kind: 'fail' })
    }
    r.answer(() => refuse(401, 'login_required'))
    expect(await r.transport.post('save', { turn: 't1' })).toEqual({ kind: 'ended' })
    expect(r.loginEnded).toHaveBeenCalledTimes(1)
  })
})

describe('숨김 · 다시 들어감', () => {
  it('leave 는 웹소켓을 닫고(닫힘 갈래를 타지 않음) 이어짐 거짓을 알리며, 다시 enter 하면 새로 붙는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    r.transport.leave()
    expect(r.sockets[0]?.closed).toBe(1000)
    expect(r.links).toEqual([true, false])
    await tick(60_000)
    expect(r.sockets).toHaveLength(1)
    expect(r.calls).toEqual([])
    r.transport.enter('감자')
    expect(r.sockets).toHaveLength(2)
    r.last().open()
    r.last().receive({ t: 'welcome', instance: 'i1', me: ME, v: 9, peers: [peer('p2')] })
    expect(r.diffs.at(-1)).toEqual({ joined: [peerOf(peer('p2'))], updated: [], left: [peerOf(peer('p1'))] })
  })

  it('늦게 듣기 시작한 쪽은 지금 아는 사람 · 이어짐을 다음 차례에 한 번 받는다 · 듣는 쪽이 던져도 통로는 선다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    const late: PeerDiff[] = []
    const linked: boolean[] = []
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    r.transport.onPeers(() => {
      throw new Error('game')
    })
    r.transport.onPeers((diff) => late.push(diff))
    r.transport.onConnection((connected) => linked.push(connected))
    await tick(0)
    expect(late).toEqual([{ joined: [peerOf(peer('p1'))], updated: [], left: [] }])
    expect(linked).toEqual([true])
    r.last().receive({ t: 'peers', v: 2, joined: [peer('p4')], updated: [], left: [] })
    expect(late).toHaveLength(2)
  })
})

describe('주소', () => {
  it('같은 출처 웹소켓 주소 — 질의 없음', () => {
    expect(socketUrlOf({ protocol: 'https:', host: 'capa.example:8443' })).toBe('wss://capa.example:8443/api/v1/community/ws')
    expect(socketUrlOf({ protocol: 'http:', host: 'localhost:8760' })).toBe('ws://localhost:8760/api/v1/community/ws')
  })
})

describe('다시 붙기 · 기다림 상한 · 시계', () => {
  it('실시간이던 화면이 다시 붙다 걸리면(5초 안에 열리지 않음) 곧바로 물러서지 않고 짧은 끊김으로 세어 다시 붙는다', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    welcome(r.last())
    await tick(60_000)
    r.last().drop(1012)
    await tick(1_000)
    expect(r.sockets).toHaveLength(2)
    await tick(5_000)
    expect(r.sockets[1]?.closed).toBe(1000)
    expect(r.transport.getState()).toMatchObject({ fellback: false, status: 'retry' })
    expect(r.posts('join')).toEqual([])
    await tick(2_000)
    expect(r.sockets).toHaveLength(3)
    welcome(r.last())
    expect(r.transport.getState()).toMatchObject({ fellback: false, status: 'live' })
  })

  it('실시간이던 화면도 그런 걸림이 2분 안에 셋이면 물러선다', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    welcome(r.last())
    await tick(60_000)
    r.last().drop(1012)
    for (const wait of [1_000, 2_000, 4_000]) {
      await tick(wait)
      await tick(5_000)
    }
    expect(r.transport.getState().fellback).toBe(true)
    expect(r.posts('join')).toHaveLength(1)
  })

  it('실시간이던 화면의 다시 붙기가 열리기 전 닫히고 상태 창구가 답해도 곧바로 물러서지 않는다', async () => {
    const r = rig()
    pollHub(r)
    r.transport.enter('감자')
    welcome(r.last())
    await tick(60_000)
    r.last().drop(1006)
    await tick(1_000)
    r.last().drop(1006)
    await tick(0)
    expect(r.posts('status')).toHaveLength(1)
    expect(r.transport.getState()).toMatchObject({ fellback: false, status: 'retry' })
    await tick(2_000)
    expect(r.sockets).toHaveLength(3)
  })

  it('웹소켓이 앞 ping 뒤로 아무것도 받지 못한 채 다음 ping 때가 되면 스스로 닫고 다시 붙는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    await tick(PING_MS * 3)
    expect(r.sockets).toHaveLength(1)
    r.last().silent = true
    await tick(PING_MS)
    expect(r.sockets).toHaveLength(1)
    await tick(PING_MS)
    expect(r.sockets[0]?.closed).toBe(1000)
    expect(r.transport.getState()).toMatchObject({ status: 'retry', connected: false })
    await tick(1_000)
    expect(r.sockets).toHaveLength(2)
  })

  it('매달린 sync 는 10초에 끊어 실패로 읽고 다시 붙는다(답을 기다리며 「느린 연결」 로 멈추지 않는다)', async () => {
    const r = rig()
    let hang = false
    let v = 1
    r.answer((path, _body) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') return ok({ session: 's1', instance: 'i1', me: ME, v, peers: [] })
      if (path === 'sync' && hang) {
        const signal = r.calls.at(-1)?.init?.signal
        return new Promise<Response>((_resolve, reject) => signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError'))))
      }
      return ok({ instance: 'i1', v: (v += 1), joined: [], updated: [], left: [] })
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    expect(r.transport.getState().status).toBe('slow')
    hang = true
    await tick(1_000)
    const hung = r.posts('sync').length
    await tick(REQUEST_TIMEOUT_MS - 1)
    expect(r.transport.getState()).toMatchObject({ status: 'slow', connected: true })
    await tick(1)
    expect(r.transport.getState()).toMatchObject({ status: 'retry', connected: false })
    hang = false
    await tick(1_000)
    expect(r.posts('sync').length).toBe(hung + 1)
    expect(r.transport.getState()).toMatchObject({ status: 'slow', connected: true })
  })

  it('보내기 사이는 단조 시계로 잰다 — 벽시계가 뒤로 맞춰져도 presence 가 멈추지 않는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    welcome(r.last())
    r.transport.presence({ x: 1 })
    await tick(0)
    vi.setSystemTime(Date.now() - 5_000)
    r.transport.presence({ x: 2 })
    await tick(100)
    expect(r.last().sent.at(-1)).toEqual({ t: 'p', patch: { x: 2 } })
  })
})

describe('봉투 — 한 사람에게 가는 말', () => {
  /** 벽시계를 못박은 자리 — 번호가 1_000_001 부터 선다. */
  const START_AT = 1_000
  const FIRST = START_AT * 1_000 + 1
  const dm = (by: string, i: number, m = '안녕') => ({ k: 'dm', from: { by, name: `이름${by}` }, i, m })
  const lost = (i: number) => ({ k: 'ack', i, ok: false, code: 'lost' })
  const bytes = (value: unknown) => new TextEncoder().encode(JSON.stringify(value)).length
  const numbers = (out: unknown) => (Array.isArray(out) ? (out as { i: number }[]).map((item) => item.i) : [])

  function mailRig(overrides: Partial<TransportDeps> = {}) {
    const r = rig({ wall: () => START_AT, ...overrides })
    const mail: Mail[] = []
    r.transport.onMessage((items) => mail.push(...items))
    return { ...r, mail, outs: () => r.posts('sync').map((call) => call.body?.out) }
  }

  type Reply = (body: Record<string, unknown> | null) => Response | Promise<Response>

  /** 폴링으로 물러선 자리 — sync 답은 `hub.reply` 가 정한다(기본은 실린 말마다 ok 받음 확인). */
  async function polling(overrides: Partial<TransportDeps> = {}) {
    const r = mailRig(overrides)
    let v = 1
    const ackAll: Reply = (body) => {
      const mail = numbers(body?.out).map((i) => ({ k: 'ack', i, ok: true }))
      return ok({ instance: 'i1', v: (v += 1), joined: [], updated: [], left: [], ...(mail.length ? { in: mail } : {}) })
    }
    const hub = { reply: ackAll, ackAll }
    r.answer((path, body) => {
      if (path === 'status') return ok({ enabled: true, online: 1, full: false, instance: 'i1' })
      if (path === 'join') return ok({ session: `s${r.posts('join').length}`, instance: 'i1', me: ME, v, peers: [], caps: ['delta', 'dm'], build: null })
      return path === 'sync' ? hub.reply(body) : ok({})
    })
    r.transport.enter('감자')
    r.last().drop(1006)
    await tick(0)
    return { ...r, hub }
  }

  const cutOff: Reply = () => Promise.reject(new TypeError('Failed to fetch'))

  it('웹소켓이면 곧바로 보내고 번호를 돌려준다 — 번호는 벽시계 바탕에서 늘기만, 이어지지 않았으면 null', () => {
    const r = mailRig()
    expect(r.transport.send('dm', 'b-p1', { m: '안녕' })).toBeNull()
    r.transport.enter('감자')
    expect(r.transport.send('dm', 'b-p1', { m: '안녕' })).toBeNull()
    welcome(r.last(), { caps: ['delta', 'dm'] })
    expect(r.transport.send('dm', 'b-p1', { m: '안녕' })).toBe(FIRST)
    expect(r.transport.send('set', null, { dm: true })).toBe(FIRST + 1)
    expect(r.transport.send('look')).toBe(FIRST + 2)
    expect(r.last().sent.slice(1)).toEqual([
      { t: 'x', i: FIRST, k: 'dm', to: 'b-p1', b: { m: '안녕' } },
      { t: 'x', i: FIRST + 1, k: 'set', b: { dm: true } },
      { t: 'x', i: FIRST + 2, k: 'look' },
    ])
    r.last().drop(1006)
    expect(r.transport.send('look')).toBeNull()
  })

  it('번호는 다시 붙어도 이어지고, 새로 고친 화면(나중 벽시계)은 앞 화면보다 큰 수에서 선다 — 받는 쪽 겹침 거름에 걸리지 않게', () => {
    const r = mailRig()
    r.transport.enter('감자')
    welcome(r.last())
    const first = r.transport.send('look') ?? 0
    r.transport.leave()
    r.transport.enter('감자')
    welcome(r.last())
    expect(r.transport.send('look')).toBe(first + 1)
    const again = mailRig({ wall: () => START_AT + 1.5 })
    again.transport.enter('감자')
    welcome(again.last())
    const later = again.transport.send('look') ?? 0
    expect(later).toBeGreaterThan(first + 1)
    expect(Number.isSafeInteger(later)).toBe(true)
  })

  it('peers 틀의 in 을 듣는 쪽에 준다 — in 만 실린 틀도 · 사람 바뀜이 먼저 · 꼴이 아닌 원소는 버림', () => {
    const r = mailRig()
    r.transport.enter('감자')
    welcome(r.last(), { caps: ['delta', 'dm'] })
    const order: string[] = []
    r.transport.onPeers(() => order.push('peers'))
    r.transport.onMessage(() => order.push('mail'))
    r.last().receive({ t: 'peers', v: 2, joined: [peer('p2')], updated: [], left: [], in: [dm('b-p2', 5)] })
    expect(order).toEqual(['peers', 'mail'])
    r.last().receive({ t: 'peers', v: 2, in: [{ k: 'ack', i: 1, ok: true }, null, 3, { i: 4 }, { k: 'asked', ask: 'a1', from: { by: 'b-p2' } }] })
    expect(r.mail).toEqual([dm('b-p2', 5), { k: 'ack', i: 1, ok: true }, { k: 'asked', ask: 'a1', from: { by: 'b-p2' } }])
    expect(r.diffs).toHaveLength(2)
    r.last().receive({ t: 'peers', v: 3, in: 'x' })
    expect(r.mail).toHaveLength(3)
  })

  it('(보낸 사람, 번호)가 같은 말은 한 번만 — 다시 붙은 뒤에도 거르고, 다른 사람의 같은 번호 · 받음 확인은 그대로', async () => {
    const r = mailRig()
    r.transport.enter('감자')
    welcome(r.last())
    r.last().receive({ t: 'peers', v: 2, in: [dm('b-p1', 7), dm('b-p1', 7), dm('b-p2', 7)] })
    expect(r.mail).toEqual([dm('b-p1', 7), dm('b-p2', 7)])
    await tick(40_000)
    r.last().drop(1006)
    await tick(1_000)
    welcome(r.last())
    r.last().receive({ t: 'peers', v: 3, in: [dm('b-p1', 7), dm('b-p1', 8), { k: 'ack', i: 7, ok: true }, { k: 'ack', i: 7, ok: true }] })
    expect(r.mail.slice(2)).toEqual([dm('b-p1', 8), { k: 'ack', i: 7, ok: true }, { k: 'ack', i: 7, ok: true }])
  })

  it('겹침 거름은 최근 200개 — 그보다 오래된 것은 잊는다', () => {
    const r = mailRig()
    r.transport.enter('감자')
    welcome(r.last())
    r.last().receive({ t: 'peers', v: 2, in: Array.from({ length: 201 }, (_, i) => dm('b-p1', i)) })
    expect(r.mail).toHaveLength(201)
    r.last().receive({ t: 'peers', v: 3, in: [dm('b-p1', 1), dm('b-p1', 200), dm('b-p1', 0)] })
    expect(r.mail.slice(201)).toEqual([dm('b-p1', 0)])
  })

  it('폴링이면 다음 sync 의 out 으로 — 한 번에 여덟까지 차례대로, 빌 때는 칸이 없고 받음 확인은 그 답의 in 으로', async () => {
    const r = await polling()
    await tick(1_000)
    expect(r.posts('sync')[0]?.body).toEqual({ session: 's1', since: 1 })
    const sent = Array.from({ length: OUT_LIMIT + 2 }, (_, n) => r.transport.send('mv', null, { n }))
    expect(sent).toEqual(sent.map((_, n) => FIRST + n))
    expect(r.posts('sync')).toHaveLength(1)
    await tick(1_000)
    expect(numbers(r.outs()[1])).toEqual(sent.slice(0, OUT_LIMIT))
    expect((r.outs()[1] as unknown[])[0]).toEqual({ t: 'x', i: FIRST, k: 'mv', b: { n: 0 } })
    await tick(1_000)
    expect(numbers(r.outs()[2])).toEqual(sent.slice(OUT_LIMIT))
    expect(r.mail).toEqual(sent.map((i) => ({ k: 'ack', i, ok: true })))
    await tick(1_000)
    expect(Object.keys(r.posts('sync')[3]?.body ?? {})).toEqual(['session', 'since'])
  })

  it('1:1 은 허브가 받는 빠르기로 싣는다 — 왕복 2.5초인 연결에서 0.9초에 한 줄씩 스무 줄을 써도 너무 빠르다(rate)로 잃지 않는다', async () => {
    const r = await polling()
    // 허브의 1:1 통 — 셋, 0.7초마다 하나(community_relay DM_BURST · DM_REFILL_SECONDS). 닿은 때로 센다
    let tokens = 3
    let at = Date.now()
    const seen: { i: number; code?: string }[] = []
    r.hub.reply = (body) => {
      tokens = Math.min(3, tokens + (Date.now() - at) / 700)
      at = Date.now()
      const mail = numbers(body?.out).map((i) => {
        if (tokens < 1) return { k: 'ack', i, ok: false, code: 'rate' }
        tokens -= 1
        return { k: 'ack', i, ok: true }
      })
      seen.push(...mail)
      const answer = ok({ instance: 'i1', v: 1, joined: [], updated: [], left: [], ...(mail.length ? { in: mail } : {}) })
      return new Promise((done) => setTimeout(() => done(answer), 2_500))
    }
    const sent: (number | null)[] = []
    for (let n = 0; n < 20; n += 1) {
      sent.push(r.transport.send('dm', 'b-p1', { m: `말${n}` }))
      await tick(900)
    }
    await tick(20_000)
    expect(seen).toEqual(sent.map((i) => ({ k: 'ack', i, ok: true })))
  })

  it('1:1 이 밀려도 차례를 바꾸지 않는다 — 뒤의 다른 말이 앞질러 가면 허브가 밀린 1:1 을 겹친 말로 버린다', async () => {
    const r = await polling()
    const sent = [0, 1, 2, 3].map((n) => r.transport.send('dm', 'b-p1', { m: `말${n}` }))
    sent.push(r.transport.send('blk', 'b-p2', { n: '고구마', on: true }))
    await tick(1_000)
    expect(numbers(r.outs()[0])).toEqual(sent.slice(0, 3))
    await tick(1_000)
    expect(numbers(r.outs()[1])).toEqual(sent.slice(3))
  })

  it('sync 본문은 7,800 바이트 안 — patch 를 먼저 싣고 남은 자리만큼 앞에서부터, 못 실은 말부터는 모두 다음 sync 로(작은 말이 앞질러 가지 않는다)', async () => {
    const r = await polling()
    const patch = { fa: '가'.repeat(2_200) }
    r.transport.presence(patch)
    const large = { m: '나'.repeat(160) }
    const sent = [large, large, large, { m: '끝' }].map((body) => r.transport.send('dm', 'b-p1', body))
    await tick(1_000)
    const body = r.posts('sync')[0]?.body ?? {}
    expect(body.patch).toEqual(patch)
    expect(numbers(body.out)).toEqual(sent.slice(0, 2))
    expect(bytes(body)).toBeLessThanOrEqual(SYNC_BYTES)
    expect(bytes({ ...body, out: [...(body.out as unknown[]), { t: 'x', i: sent[2], k: 'dm', to: 'b-p1', b: large }] })).toBeGreaterThan(SYNC_BYTES)
    await tick(1_000)
    expect(numbers(r.outs()[1])).toEqual(sent.slice(2))
  })

  it('크기를 넘는 말(말 640 · 몸 512 바이트)은 보내지 않고 까닭 big 으로 알린다 — 줄을 막지 않는다', async () => {
    const r = await polling()
    const i = r.transport.send('dm', 'b-p1', { m: '가'.repeat(171) })
    expect(i).toBe(FIRST)
    expect(r.mail).toEqual([])
    const next = r.transport.send('dm', 'b-p1', { m: '안녕' })
    await tick(0)
    expect(r.mail).toEqual([{ k: 'ack', i, ok: false, code: 'big' }])
    await tick(1_000)
    expect(numbers(r.outs()[0])).toEqual([next])

    const w = mailRig()
    w.transport.enter('감자')
    welcome(w.last())
    w.transport.send('dm', 'b'.repeat(600), { m: '안녕' })
    await tick(0)
    expect(w.mail).toEqual([{ k: 'ack', i: FIRST, ok: false, code: 'big' }])
    expect(w.last().sent.filter((item) => item.t === 'x')).toEqual([])
  })

  it('sync 가 망 끊김이면 같은 번호로 되돌려 그사이 생긴 새 말 앞에 다시 싣는다 — 세션이 사라졌으면 새 세션에서', async () => {
    const r = await polling()
    const first = r.transport.send('dm', 'b-p1', { m: '하나' })
    let cut = (): void => undefined
    r.hub.reply = () =>
      new Promise((_done, fail) => {
        cut = () => fail(new TypeError('Failed to fetch'))
      })
    await tick(1_000)
    const second = r.transport.send('dm', 'b-p1', { m: '답을 기다리는 사이' })
    cut()
    await tick(0)
    expect(r.transport.getState()).toMatchObject({ connected: false, status: 'retry' })
    expect(r.transport.send('dm', 'b-p1', { m: '끊긴 사이' })).toBeNull()
    r.hub.reply = () => refuse(410, 'no_session')
    await tick(1_000)
    expect(numbers(r.outs().at(-1))).toEqual([first, second])
    expect(r.posts('join')).toHaveLength(2)
    expect(r.mail).toEqual([])
    const third = r.transport.send('dm', 'b-p1', { m: '셋' })
    r.hub.reply = r.hub.ackAll
    await tick(1_000)
    expect(r.posts('sync').at(-1)?.body).toMatchObject({ session: 's2', out: [{ i: first, b: { m: '하나' } }, { i: second }, { i: third }] })
    expect(r.mail).toEqual([first, second, third].map((i) => ({ k: 'ack', i, ok: true })))
    await tick(1_000)
    expect(r.outs().at(-1)).toBeUndefined()
  })

  it('보낸 지 30초가 지난 말은 다시 이어져도 싣지 않는다(옛 말이 뒤늦게 닿지 않게)', async () => {
    const r = await polling()
    r.transport.send('dm', 'b-p1', { m: '옛 말' })
    r.hub.reply = cutOff
    await tick(OUT_KEEP_MS + 2_000)
    r.hub.reply = r.hub.ackAll
    const before = r.posts('sync').length
    await tick(40_000)
    expect(r.transport.getState().connected).toBe(true)
    expect(r.posts('sync').length).toBeGreaterThan(before)
    expect(r.outs().slice(before).filter((out) => out !== undefined)).toEqual([])
    const fresh = r.transport.send('dm', 'b-p1', { m: '새 말' })
    await tick(1_000)
    expect(numbers(r.outs().at(-1))).toEqual([fresh])
    expect(r.mail).toEqual([{ k: 'ack', i: fresh, ok: true }])
  })

  it('멈추면(숨음 · 다른 창) 줄에 남은 말을 lost 로 알린다 — 다시 들어가도 보내지 않는다', async () => {
    const r = await polling()
    const left = [r.transport.send('dm', 'b-p1', { m: '하나' }), r.transport.send('dm', 'b-p1', { m: '둘' })] as number[]
    r.transport.leave()
    expect(r.links).toEqual([true, false])
    expect(r.mail).toEqual(left.map(lost))
    r.transport.enter('감자')
    await tick(2_000)
    expect(r.posts('join')).toHaveLength(2)
    expect(r.posts('sync').length).toBeGreaterThan(0)
    expect(r.outs().filter((out) => out !== undefined)).toEqual([])

    const m = await polling()
    const i = m.transport.send('dm', 'b-p1', { m: '하나' }) as number
    m.hub.reply = () => refuse(409, 'moved')
    await tick(1_000)
    expect(m.transport.getState().status).toBe('moved')
    expect(m.mail).toEqual([lost(i)])
  })

  it('보냈지만 답을 잃은 말은 lost 라 하지 않는다(닿았는지 모른다) — 멈춘 뒤 늦게 온 답의 in 은 그대로 준다', async () => {
    const r = await polling()
    r.transport.send('dm', 'b-p1', { m: '하나' })
    r.hub.reply = cutOff
    await tick(1_000)
    expect(numbers(r.outs()[0])).toEqual([FIRST])
    r.transport.leave()
    await tick(0)
    expect(r.mail).toEqual([])

    const p = await polling()
    const sent = p.transport.send('dm', 'b-p1', { m: '하나' })
    let release = (): void => undefined
    const gate = new Promise<void>((done) => {
      release = done
    })
    p.hub.reply = async () => {
      await gate
      return ok({ instance: 'i1', v: 9, joined: [peer('p9')], updated: [], left: [], in: [{ k: 'ack', i: sent, ok: true }, dm('b-p1', 3)] })
    }
    await tick(1_000)
    p.transport.leave()
    expect(p.mail).toEqual([])
    release()
    await tick(0)
    expect(p.mail).toEqual([{ k: 'ack', i: sent, ok: true }, dm('b-p1', 3)])
    expect(p.transport.peers()).toEqual([])
  })

  it('말을 실은 sync 가 문 앞에서 물리면(로그인 끝) 그 말은 lost 다', async () => {
    const r = await polling()
    const i = r.transport.send('dm', 'b-p1', { m: '하나' }) as number
    r.hub.reply = () => new Response('', { status: 401 })
    await tick(1_000)
    expect(r.transport.getState().ended).toBe(true)
    expect(r.mail).toEqual([lost(i)])
  })

  it('막은 아이디 · 받지 않기는 건넨 뒤의 join 부터 싣는다(웹소켓 · 폴링) — 건네기 전에는 칸이 없다', async () => {
    const r = mailRig()
    r.transport.enter('감자')
    welcome(r.last())
    expect(Object.keys(r.last().sent[0] ?? {})).toEqual(['t', 'name', 'key', 'fellback', 'caps'])
    r.transport.prefs({ blk: ['고구마', 3, '옥수수'] as string[], off: { dm: true } })
    await tick(40_000)
    r.last().drop(1006)
    await tick(1_000)
    welcome(r.last())
    expect(r.last().sent[0]).toEqual({
      t: 'join',
      name: '감자',
      key: DEVICE,
      fellback: false,
      caps: [...CAPS],
      blk: ['고구마', '옥수수'],
      off: { dm: true, play: false },
    })
    r.transport.prefs({ blk: Array.from({ length: 60 }, (_, n) => `이름${n}`) })
    r.transport.leave()
    r.transport.enter('감자')
    r.last().open()
    const join = r.last().sent[0] ?? {}
    expect(join.blk).toHaveLength(50)
    expect(Object.keys(join)).not.toContain('off')

    const p = await polling()
    p.transport.prefs({ blk: [], off: { dm: false, play: true } })
    p.hub.reply = () => refuse(410, 'no_session')
    await tick(1_000)
    expect(p.posts('join')[0]?.body).not.toHaveProperty('off')
    expect(p.posts('join')[1]?.body).toMatchObject({ via: 'poll', blk: [], off: { dm: false, play: true } })
  })

  it('듣는 쪽이 던져도 통로 · 다른 쪽은 서고, 남의 글은 콘솔에 남기지 않는다 · 끊으면 더 받지 않는다', () => {
    const r = rig()
    const logged = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    r.transport.onMessage((items) => {
      throw new TypeError(`bad ${String(items[0]?.m)}`)
    })
    const got: Mail[] = []
    const stop = r.transport.onMessage((items) => got.push(...items))
    r.transport.enter('감자')
    welcome(r.last())
    r.last().receive({ t: 'peers', v: 2, in: [dm('b-p1', 1, '비밀 이야기')] })
    expect(got).toHaveLength(1)
    expect(logged).toHaveBeenCalledTimes(1)
    expect(logged.mock.calls.flat().map(String).join(' ')).not.toContain('비밀')
    stop()
    r.last().receive({ t: 'peers', v: 3, in: [dm('b-p1', 2)] })
    expect(got).toHaveLength(1)
  })
})

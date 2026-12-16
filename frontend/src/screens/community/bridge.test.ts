// Purpose: 시험 — 게임 다리 window.capaVillage(me · presence · onPeers · onConnection · send · onMessage · prefs · onHidden · activity · rename · status · features)와 저장 열쇠(saveKey · 기기 열쇠 · 사람별 아이디).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MODULE_INPUT_EVENT } from '../../state/moduleEvents.ts'
import { createVillageBridge, dropVillageBridge, HOLD_LIMIT, HOLD_MS, installVillageBridge, type VillageDiff } from './bridge.ts'
import { FakeSocket } from './fakeSocket.ts'
import { DEVICE_KEY, deviceKey, fnv64, identityOf, NAME_KEY_PREFIX, saveKeyOf, saveName, savedName } from './identity.ts'
import { CommunityTransport, type Mail } from './transport.ts'

const peer = (id: string, extra: Record<string, unknown> = {}) => ({ peer: id, by: `b-${id}`, name: `이름${id}`, sid: 2, presence: {}, ...extra })

function rig() {
  const sockets: FakeSocket[] = []
  const transport = new CommunityTransport({
    socket: () => {
      const made = new FakeSocket()
      sockets.push(made)
      return made
    },
    fetch: vi.fn<typeof fetch>(async () => new Response('', { status: 502 })),
    socketUrl: 'ws://test/api/v1/community/ws',
    random: () => 0,
  })
  const renamed = vi.fn<() => void>()
  let clock = 0
  const village = createVillageBridge({ transport, saveKey: () => 'abcd0123abcd0123', onRename: renamed, now: () => clock })
  return {
    transport,
    village,
    renamed,
    sockets,
    advance: (ms: number) => {
      clock += ms
    },
    welcome: () => {
      const socket = sockets.at(-1) as FakeSocket
      socket.onopen?.({})
      socket.receive({ t: 'welcome', instance: 'i1', me: peer('me', { name: '감자', sid: 3 }), v: 1, peers: [peer('me'), peer('p1')] })
      return socket
    },
  }
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  delete window.capaVillage
  window.localStorage.clear()
})

describe('다리 — window.capaVillage 꼴', () => {
  it('me() 는 들어가기 전 null, 들어간 뒤 허브가 찍은 나 + saveKey(presence 는 싣지 않는다)', () => {
    const r = rig()
    expect(r.village.bridge.me()).toBeNull()
    r.transport.enter('감자')
    r.welcome()
    expect(r.village.bridge.me()).toEqual({ peer: 'me', by: 'b-me', name: '감자', sid: 3, saveKey: 'abcd0123abcd0123' })
    expect(r.village.bridge.status()).toBe('live')
  })

  it('room — presence 는 통로로(던지지 않음), onPeers 원소는 Peer + isMe 거짓, onConnection 은 다시 붙으면 참', async () => {
    const r = rig()
    const diffs: VillageDiff[] = []
    const links: boolean[] = []
    r.village.bridge.room.onPeers((diff) => diffs.push(diff))
    r.village.bridge.room.onConnection((connected) => links.push(connected))
    r.transport.enter('감자')
    const socket = r.welcome()
    expect(diffs).toEqual([{ joined: [{ ...peer('p1'), isMe: false }], updated: [], left: [] }])
    expect(links).toEqual([true])
    r.village.bridge.room.presence({ x: 4 })
    expect(() => r.village.bridge.room.presence(null as unknown as Record<string, unknown>)).not.toThrow()
    await vi.advanceTimersByTimeAsync(0)
    expect(socket.sent.at(-1)).toEqual({ t: 'p', patch: { x: 4 } })
    socket.receive({ t: 'peers', v: 2, joined: [], updated: [], left: ['p1'] })
    expect(diffs.at(-1)).toEqual({ joined: [], updated: [], left: [{ ...peer('p1'), isMe: false }] })
  })

  it('게임 쪽 콜백이 던져도 통로 · 다른 콜백은 선다 · 끊은 콜백은 더 받지 않는다', () => {
    const r = rig()
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    const got: VillageDiff[] = []
    r.village.bridge.room.onPeers(() => {
      throw new Error('game')
    })
    const stop = r.village.bridge.room.onPeers((diff) => got.push(diff))
    r.transport.enter('감자')
    const socket = r.welcome()
    expect(got).toHaveLength(1)
    stop()
    socket.receive({ t: 'peers', v: 2, joined: [peer('p2')], updated: [], left: [] })
    expect(got).toHaveLength(1)
    expect(r.transport.getState().status).toBe('live')
  })

  it('onHidden 은 바뀔 때만 · activity 는 1초 사이로 모듈 창 입력 사건을 낸다 · rename 은 화면 폼으로', () => {
    const r = rig()
    const hidden: boolean[] = []
    r.village.bridge.onHidden((value) => hidden.push(value))
    r.village.setHidden(false)
    r.village.setHidden(true)
    r.village.setHidden(true)
    r.village.setHidden(false)
    expect(hidden).toEqual([true, false])
    const inputs: unknown[] = []
    const listen = (event: Event) => inputs.push((event as CustomEvent).detail)
    window.addEventListener(MODULE_INPUT_EVENT, listen)
    r.village.bridge.activity()
    r.village.bridge.activity()
    r.advance(999)
    r.village.bridge.activity()
    r.advance(1)
    r.village.bridge.activity()
    window.removeEventListener(MODULE_INPUT_EVENT, listen)
    expect(inputs).toEqual([{ module: 'community' }, { module: 'community' }])
    r.village.bridge.rename()
    expect(r.renamed).toHaveBeenCalledTimes(1)
  })

  it('features() 는 통로의 기능 이름표를 옮긴다 — 들어가기 전 · 옛 허브는 모두 거짓 · null, 통로가 던져도 던지지 않는다', () => {
    const r = rig()
    expect(r.village.bridge.features()).toEqual({ delta: false, dm: false, play: false, build: null })
    r.transport.enter('감자')
    const socket = r.sockets.at(-1) as FakeSocket
    socket.onopen?.({})
    socket.receive({ t: 'welcome', instance: 'i1', me: peer('me'), v: 1, peers: [], caps: ['delta', 'dm'], build: 'village-Demo_1.js' })
    expect(r.village.bridge.features()).toEqual({ delta: true, dm: true, play: false, build: 'village-Demo_1.js' })
    // 놀이는 이 화면도 이름표를 낸다(CAPS) — 허브도 알 때만 참
    r.transport.leave()
    r.transport.enter('감자')
    const next = r.sockets.at(-1) as FakeSocket
    next.onopen?.({})
    next.receive({ t: 'welcome', instance: 'i1', me: peer('me'), v: 1, peers: [], caps: ['delta', 'dm', 'play'], build: 'village-Demo_1.js' })
    expect(r.village.bridge.features()).toEqual({ delta: true, dm: true, play: true, build: 'village-Demo_1.js' })
    const held = r.village.bridge.features()
    held.build = 'changed'
    expect(r.village.bridge.features().build).toBe('village-Demo_1.js')
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    vi.spyOn(r.transport, 'features').mockImplementation(() => {
      throw new Error('transport')
    })
    expect(r.village.bridge.features()).toEqual({ delta: false, dm: false, play: false, build: null })
  })

  it('room.send 는 통로로 넘기고 번호를 돌려준다 — 끊겼거나 글로 못 쓰는 몸이면 null(던지지 않음)', () => {
    const r = rig()
    vi.spyOn(console, 'error').mockImplementation(() => undefined)
    const { room } = r.village.bridge
    expect(room.send('dm', 'b-p1', { m: '안녕' })).toBeNull()
    r.transport.enter('감자')
    const socket = r.welcome()
    const i = room.send('dm', 'b-p1', { m: '안녕' })
    expect(i).toEqual(expect.any(Number))
    expect(socket.sent.at(-1)).toEqual({ t: 'x', i, k: 'dm', to: 'b-p1', b: { m: '안녕' } })
    const loop: Record<string, unknown> = {}
    loop.self = loop
    expect(room.send('dm', 'b-p1', loop)).toBeNull()
    expect(room.send('set', null, { dm: true })).toBeGreaterThan(i ?? 0)
  })

  it('room.onMessage — 듣기 전에 온 말은 담았다가 처음 듣는 쪽에 한 번, 그 뒤는 곧바로 모두에게', async () => {
    const r = rig()
    r.transport.enter('감자')
    const socket = r.welcome()
    const dm = (i: number) => ({ k: 'dm', from: { by: 'b-p1', name: '이름p1' }, i, m: `말${i}` })
    socket.receive({ t: 'peers', v: 2, in: [dm(1), dm(2)] })
    const first: Mail[] = []
    const second: Mail[] = []
    const stop = r.village.bridge.room.onMessage((items) => first.push(...items))
    r.village.bridge.room.onMessage((items) => second.push(...items))
    expect(first).toEqual([])
    await vi.advanceTimersByTimeAsync(0)
    expect(first).toEqual([dm(1), dm(2)])
    expect(second).toEqual([])
    socket.receive({ t: 'peers', v: 3, in: [dm(3)] })
    expect([first.at(-1), second]).toEqual([dm(3), [dm(3)]])
    stop()
    socket.receive({ t: 'peers', v: 4, in: [dm(4)] })
    expect([first.length, second.length]).toEqual([3, 2])
  })

  it('담는 것은 마지막 32개 · 30초까지 — 듣자마자 끊은 쪽은 받지 않고 다음 쪽이 받는다', async () => {
    const r = rig()
    r.transport.enter('감자')
    const socket = r.welcome()
    const ack = (i: number) => ({ k: 'ack', i, ok: true })
    socket.receive({ t: 'peers', v: 2, in: [ack(0)] })
    r.advance(HOLD_MS)
    socket.receive({ t: 'peers', v: 3, in: [ack(1), ack(2)] })
    r.advance(1)
    const got: Mail[] = []
    r.village.bridge.room.onMessage((items) => got.push(...items))()
    await vi.advanceTimersByTimeAsync(0)
    expect(got).toEqual([])
    const stop = r.village.bridge.room.onMessage((items) => got.push(...items))
    await vi.advanceTimersByTimeAsync(0)
    expect(got.map((item) => item.i)).toEqual([1, 2])
    stop()
    got.length = 0
    socket.receive({ t: 'peers', v: 4, in: Array.from({ length: HOLD_LIMIT + 5 }, (_, n) => ack(100 + n)) })
    r.village.bridge.room.onMessage((items) => got.push(...items))
    await vi.advanceTimersByTimeAsync(0)
    expect(got.map((item) => item.i)).toEqual(Array.from({ length: HOLD_LIMIT }, (_, n) => 105 + n))
  })

  it('받은 말을 듣는 쪽이 던져도 다른 쪽은 받고, 그 글은 콘솔에 남지 않는다 · 받은 말을 고쳐도 다른 쪽은 그대로', () => {
    const r = rig()
    const logged = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    r.village.bridge.room.onMessage((items) => {
      for (const item of items) item.m = '고침'
      throw new Error('비밀 이야기')
    })
    const got: Mail[] = []
    r.village.bridge.room.onMessage((items) => got.push(...items))
    r.transport.enter('감자')
    r.welcome().receive({ t: 'peers', v: 2, in: [{ k: 'dm', from: { by: 'b-p1', name: 'a' }, i: 1, m: '비밀 이야기' }] })
    expect(got.map((item) => item.m)).toEqual(['비밀 이야기'])
    expect(logged).toHaveBeenCalledTimes(1)
    expect(logged.mock.calls.flat().map(String).join(' ')).not.toContain('비밀')
  })

  it('room.prefs 는 막은 아이디 · 받지 않기를 통로에 건넨다 — 다음 join 부터 실리고, 꼴이 아니어도 던지지 않는다', () => {
    const r = rig()
    r.transport.enter('감자')
    r.welcome()
    expect(() => r.village.bridge.room.prefs(null as unknown as { blk: string[] })).not.toThrow()
    r.village.bridge.room.prefs({ blk: ['고구마'], off: { dm: true, play: false } })
    r.transport.leave()
    r.transport.enter('감자')
    const socket = r.welcome()
    expect(socket.sent[0]).toMatchObject({ t: 'join', blk: ['고구마'], off: { dm: true, play: false } })
  })

  it('창이 숨어 그리기(rAF)가 서도 presence 는 100ms 안에 나간다 — 자리 비움(aw)은 이 길로 낸다', async () => {
    const frames = vi.fn<(run: FrameRequestCallback) => number>(() => 0)
    vi.stubGlobal('requestAnimationFrame', frames)
    try {
      const r = rig()
      r.transport.enter('감자')
      const socket = r.welcome()
      r.village.bridge.room.presence({ x: 1 })
      await vi.advanceTimersByTimeAsync(0)
      r.village.bridge.room.presence({ aw: 1 })
      await vi.advanceTimersByTimeAsync(100)
      expect(socket.sent.at(-1)).toEqual({ t: 'p', patch: { aw: 1 } })
      expect(frames).not.toHaveBeenCalled()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('세우고 걷기 — 물건을 주면 그 다리일 때만 걷는다', () => {
    const a = rig().village.bridge
    const b = rig().village.bridge
    installVillageBridge(window, a)
    expect(window.capaVillage).toBe(a)
    dropVillageBridge(window, b)
    expect(window.capaVillage).toBe(a)
    dropVillageBridge(window)
    expect(window.capaVillage).toBeUndefined()
  })
})

describe('저장 열쇠 — saveKey · 사람별 아이디', () => {
  it('saveKey 는 SHA-256 앞 16자(소문자 16진)', async () => {
    // 빈 글의 SHA-256 은 e3b0c442 98fc1c14 … 로 알려져 있다.
    expect(await saveKeyOf('')).toBe('e3b0c44298fc1c14')
    expect(await saveKeyOf('demo_user')).toMatch(/^[0-9a-f]{16}$/)
  })

  it('보안 맥락이 아니라 crypto.subtle · randomUUID 가 없어도 열쇠를 짓는다 — 지문은 FNV-1a 64비트, 기기 열쇠는 getRandomValues', async () => {
    // FNV-1a 64비트의 알려진 값: 빈 글 cbf29ce484222325 · 'a' af63dc4c8601ec8c.
    expect(fnv64(new TextEncoder().encode(''))).toBe('cbf29ce484222325')
    expect(fnv64(new TextEncoder().encode('a'))).toBe('af63dc4c8601ec8c')
    const real = globalThis.crypto
    vi.stubGlobal('crypto', { getRandomValues: <T extends Uint8Array<ArrayBuffer>>(array: T) => real.getRandomValues(array) })
    try {
      expect(await saveKeyOf('demo_user')).toBe(fnv64(new TextEncoder().encode('demo_user')))
      window.localStorage.removeItem(DEVICE_KEY)
      const off = await identityOf({ sso: 'off', loginid: null })
      expect(off.deviceKey).toMatch(/^[0-9a-f]{32}$/)
      expect(off.saveKey).toBe(fnv64(new TextEncoder().encode(off.deviceKey ?? '')))
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('통합인증 켜짐 · 신원 있음은 신원에서(기기 열쇠를 싣지 않음), 꺼짐은 기기 열쇠에서 — 기기 열쇠는 지어 두고 다시 쓴다', async () => {
    const on = await identityOf({ sso: 'on', loginid: 'demo_user' })
    expect(on).toEqual({ saveKey: await saveKeyOf('demo_user'), deviceKey: null, boxKey: await saveKeyOf('demo_user') })
    const off = await identityOf({ sso: 'off', loginid: null })
    const held = window.localStorage.getItem(DEVICE_KEY)
    expect(held).toMatch(/^[A-Za-z0-9_-]{16,64}$/)
    expect(off).toEqual({ saveKey: await saveKeyOf(held ?? ''), deviceKey: held, boxKey: off.saveKey })
    expect(deviceKey()).toBe(held)
    window.localStorage.setItem(DEVICE_KEY, 'bad key!')
    expect(deviceKey()).not.toBe('bad key!')
  })

  it('아이디는 사람별 열쇠로 — 다른 saveKey 에는 뜨지 않는다 · 저장소가 던지면 메모리로', () => {
    saveName('aaaa', '감자')
    expect(window.localStorage.getItem(`${NAME_KEY_PREFIX}aaaa`)).toBe('감자')
    expect(savedName('aaaa')).toBe('감자')
    expect(savedName('bbbb')).toBeNull()
    const broken = {
      getItem: () => {
        throw new Error('blocked')
      },
      setItem: () => {
        throw new Error('blocked')
      },
    }
    saveName('cccc', '고구마', broken)
    expect(savedName('cccc', broken)).toBe('고구마')
  })
})

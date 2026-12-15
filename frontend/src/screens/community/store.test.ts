// Purpose: 시험 — 서버 저장의 손님(store.ts)을 손으로 답하는 창구 · 가짜 시계로 몬다: 열기와 되풀이 · 보내는 사이 · 실패와 다시 보내기 · 마지막 저장 · 열기와 저장의 겹침 · 닫힘과 다시 하기 · 같은 브라우저의 탭 둘 · 저장 대기 · 낡았을 수 있는 판을 잠깐 막기 · 브라우저 저장으로 떨어지지 않기 · 서버 시각.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { identityOf } from './identity.ts'
import { VillageStore, type StoreDeps, type VillageStoreBridge } from './store.ts'
import { BOX_KEY_PREFIX, copyOf, copyText, HELD_CHECK_MS, KEEPALIVE_MAX } from './storeRules.ts'
import type { Answer } from './transport.ts'

const WHO = { boxKey: 'demo0000demo0000', deviceKey: null }
const KEY = `${BOX_KEY_PREFIX}${WHO.boxKey}`
const NOW = 1_765_000_000_000
const game = (mark: unknown) => ({ v: 2, mark })
const ok = (data: Record<string, unknown>): Answer => ({ kind: 'ok', data: { now: NOW, ...data } })
const no = (code: string): Answer => ({ kind: 'refused', code, message: null })
const FAIL: Answer = { kind: 'fail' }
const fresh = (turn: string, rev = 0, made: string | null = null, save: unknown = null, name: string | null = null) =>
  ok({ store: true, turn, same: false, name, rev, made, save })
const same = (turn: string, rev: number, name: string | null = null) => ok({ store: true, turn, same: true, name, rev })

type Post = { path: 'open' | 'save'; body: Record<string, unknown>; keepalive: boolean | undefined; reply: (answer: Answer) => Promise<void> }
const settle = () => vi.advanceTimersByTimeAsync(0)
const tick = (ms: number) => vi.advanceTimersByTimeAsync(ms)

function rig(options: { shelf?: Map<string, string>; storage?: StoreDeps['storage'] } = {}) {
  const shelf = options.shelf ?? new Map<string, string>()
  const posts: Post[] = []
  const aside = vi.fn<StoreDeps['stepAside']>()
  const reconnect = vi.fn<StoreDeps['reconnect']>()
  const store = new VillageStore({
    post: (path, body, keepalive) =>
      new Promise<Answer>((done) => {
        posts.push({
          path,
          body: JSON.parse(JSON.stringify(body)) as Record<string, unknown>,
          keepalive,
          reply: async (answer) => {
            done(answer)
            await settle()
          },
        })
      }),
    stepAside: aside,
    reconnect,
    storage: options.storage ?? (() => ({ getItem: (name) => shelf.get(name) ?? null, setItem: (name, value) => void shelf.set(name, value) })),
    random: () => 0,
  })
  const of = (path: Post['path']) => posts.filter((post) => post.path === path)
  return {
    store,
    posts,
    aside,
    reconnect,
    shelf,
    of,
    last: () => posts.at(-1) as Post,
    copy: () => copyOf(shelf.get(KEY) ?? null),
    face: () => store.bridge() as VillageStoreBridge,
  }
}

/** 열고 답까지 — 기본은 서버에 판이 없는 새 사람. */
async function opened(r: ReturnType<typeof rig>, answer: Answer = fresh('a')) {
  r.store.start(WHO)
  await r.last().reply(answer)
  expect(r.store.getPhase()).toBe('ready')
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('열기', () => {
  it('기기 열쇠가 있으면(통합인증 꺼짐) 아무것도 묻지 않고 브라우저 저장 — 문 · 다리 · 서버 시각 없음', () => {
    const r = rig()
    r.store.start({ ...WHO, deviceKey: 'devkey0123456789abcd' })
    expect([r.store.getPhase(), r.posts.length, r.store.gate(), r.store.bridge(), r.store.serverNow()]).toEqual(['off', 0, null, null, null])
  })

  it('차례표 없이 열고, 서버의 판과 별명을 쥔다 — 사본은 새 차례표가 주인', async () => {
    const r = rig()
    await opened(r, fresh('a', 7, 'z', game('서버'), '감자'))
    expect(r.posts.map(({ path, body }) => [path, body])).toEqual([['open', {}]])
    expect(r.store.name).toBe('감자')
    expect(r.face().read()).toEqual(game('서버'))
    expect(r.copy()).toEqual({ own: 'a', rev: 7, turns: ['z'], save: game('서버') })
    expect(r.face().state()).toBe('ok')
    await tick(120_000)
    expect(r.posts).toHaveLength(1)
  })

  it('서버에도 사본에도 없으면 read() 는 null 이고, 손대지 않은 바뀜은 어디에도 남지 않는다', async () => {
    const r = rig()
    await opened(r)
    expect(r.face().read()).toBeNull()
    expect(r.face().write(game('자람'), false)).toBe(true)
    await tick(60_000)
    expect([r.posts.length, r.shelf.size, r.face().read()]).toEqual([1, 0, null])
  })

  it('사본이 이어 쓴 판이면 사본으로 시작하고 곧바로 올린다 — 만든 이는 사본의 것', async () => {
    const r = rig({ shelf: new Map([[KEY, copyText({ own: 'old', rev: 13, turns: ['z', 'old'], save: game('사본') })]]) })
    await opened(r, fresh('a', 10, 'z', game('서버')))
    expect(r.face().read()).toEqual(game('사본'))
    expect(r.last()).toMatchObject({ path: 'save', body: { turn: 'a', rev: 13, made: 'old', save: game('사본') } })
  })

  it.each([
    ['unread', no('unread')],
    ['빈도 넘음', no('rate_limited')],
    ['닿지 않음', FAIL],
    ['앱이 아닌 404(봉투 없음)', FAIL],
    ['꼴이 어긋난 답', ok({ store: true })],
    ['만든 이가 없는 판', fresh('a', 3, null, game(1))],
  ])('%s 이면 기다리며 1 · 2 · 4초 …로 되풀이한다 — 옛 농장으로도 새 판으로도 시작하지 않는다', async (_why, answer) => {
    const r = rig()
    r.store.start(WHO)
    await r.last().reply(answer)
    expect([r.store.getPhase(), r.store.bridge()]).toEqual(['waiting', null])
    await tick(999)
    expect(r.posts).toHaveLength(1)
    await tick(1)
    expect(r.posts).toHaveLength(2)
    await r.last().reply(answer)
    await tick(2_000)
    expect(r.posts).toHaveLength(3)
    await r.last().reply(fresh('a', 1, 'z', game(1)))
    expect(r.store.getPhase()).toBe('ready')
  })

  it('이 브라우저에 사본이 없던 사람이 서버의 판으로 시작하면 게임에 한 번만 알린다 — 사본이 있었거나 새 사람이면 아니다', async () => {
    const r = rig()
    await opened(r, fresh('a', 7, 'z', game('서버')))
    void r.store.gate()
    await r.last().reply(same('a', 7))
    expect([r.face().first(), r.face().first()]).toEqual([true, false])
    const again = rig({ shelf: r.shelf })
    await opened(again, fresh('b', 9, 'y', game('서버')))
    const newcomer = rig()
    await opened(newcomer)
    expect([again.face().first(), newcomer.face().first()]).toEqual([false, false])
  })

  it('파일이 깨졌으면 멈추고 저절로 되풀이하지 않는다 — 「지금 다시」(start)면 다시 연다', async () => {
    const r = rig()
    r.store.start(WHO)
    await r.last().reply(no('broken'))
    expect(r.store.getPhase()).toBe('broken')
    await tick(300_000)
    expect(r.posts).toHaveLength(1)
    r.store.start(WHO)
    await r.last().reply(fresh('a'))
    expect(r.store.getPhase()).toBe('ready')
  })

  it('꺼짐은 통로의 꺼짐 갈래로 보내고, 로그인 끝은 멈춘다', async () => {
    const r = rig()
    r.store.start(WHO)
    await r.last().reply(no('off'))
    expect(r.aside.mock.calls).toEqual([['off']])
    const s = rig()
    s.store.start(WHO)
    await s.last().reply({ kind: 'ended' })
    await tick(300_000)
    expect(s.posts).toHaveLength(1)
  })

  it('기다리는 동안 화면이 숨으면 되풀이를 멈추고, 다시 보이면 곧바로 묻는다', async () => {
    const r = rig()
    r.store.start(WHO)
    await r.last().reply(FAIL)
    r.store.leave()
    await tick(60_000)
    expect(r.posts).toHaveLength(1)
    r.store.start(WHO)
    expect(r.posts).toHaveLength(2)
  })
})

describe('브라우저 저장으로 물러서지 않기', () => {
  it.each([
    ['store:false', ok({ store: false })],
    ['이 창구가 없는 옛 서버', no('not_found')],
  ])('%s — 사본이 없으면 브라우저 저장, 사본이 있으면(꼴이 어긋났어도) 기다린다', async (_why, answer) => {
    const off = rig()
    off.store.start(WHO)
    await off.last().reply(answer)
    expect([off.store.getPhase(), off.store.gate()]).toEqual(['off', null])
    for (const text of [copyText({ own: 'old', rev: 1, turns: ['old'], save: game(1) }), '{']) {
      const held = rig({ shelf: new Map([[KEY, text]]) })
      held.store.start(WHO)
      await held.last().reply(answer)
      expect(held.store.getPhase()).toBe('waiting')
      await tick(1_000)
      expect(held.posts).toHaveLength(2)
    }
  })

  it('한 번 열린 뒤에는 어느 답도 브라우저 저장으로 떨어뜨리지 않는다 — 문은 기다림', async () => {
    for (const answer of [ok({ store: false }), no('not_found'), no('unread'), no('broken'), no('rate_limited'), FAIL]) {
      const r = rig()
      await opened(r)
      const gate = r.store.gate()
      await r.last().reply(answer)
      expect(await gate).toEqual({ kind: 'wait' })
      expect(r.store.getPhase()).toBe('ready')
    }
  })

  it('사본 자리는 loginid 의 대소문자 · 앞뒤 공백이 달라도 같고, 다른 사람이면 다르다', async () => {
    const of = async (loginid: string) => (await identityOf({ sso: 'on', loginid })).boxKey
    expect(await of(' Demo_User ')).toBe(await of('demo_user'))
    expect(await of('demo_user2')).not.toBe(await of('demo_user'))
  })
})

describe('자동 저장', () => {
  it('처음 바뀌면 1초 뒤, 이어지는 동안은 5초 사이로 가장 새 판만 — 한 번에 하나', async () => {
    const r = rig()
    await opened(r)
    for (let i = 1; i <= 3; i += 1) expect(r.face().write(game(i), true)).toBe(true)
    await tick(999)
    expect(r.of('save')).toHaveLength(0)
    await tick(1)
    expect(r.of('save').map((post) => post.body)).toEqual([{ turn: 'a', rev: 3, made: 'a', save: game(3) }])
    r.face().write(game(4), true)
    await tick(9_000)
    expect(r.of('save')).toHaveLength(1)
    await r.last().reply(ok({ rev: 3, held: false }))
    await tick(1_000)
    expect(r.of('save').map((post) => post.body.rev)).toEqual([3, 4])
    await r.last().reply(ok({ rev: 4, held: false }))
    r.face().write(game(5), true)
    await tick(3_999)
    expect(r.of('save')).toHaveLength(2)
    await tick(1_001)
    expect(r.last().body.rev).toBe(5)
  })

  it('게임이 준 뒤 그 물건을 고쳐도 보내는 판은 적은 때의 것이고, 돌려준 판을 고쳐도 사본은 그대로다', async () => {
    const r = rig()
    await opened(r)
    const live = { v: 2, list: [1] }
    r.face().write(live, true)
    live.list.push(2)
    ;(r.face().read() as typeof live).list.push(3)
    await tick(1_000)
    expect(r.last().body.save).toEqual({ v: 2, list: [1] })
  })

  it('답이 끊기거나 5xx 면 2 · 4 · 8초로 늘려 같은 번호를 다시 보내고, 서버가 이미 받았으면 그것으로 닿은 것이다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply(FAIL)
    await tick(1_999)
    expect(r.of('save')).toHaveLength(1)
    await tick(1)
    expect(r.last().body.rev).toBe(1)
    await r.last().reply(no('unavailable'))
    await tick(4_000)
    expect(r.of('save')).toHaveLength(3)
    await r.last().reply(ok({ rev: 1, held: false }))
    await tick(60_000)
    expect(r.of('save')).toHaveLength(3)
  })

  it.each(['bad_request', 'too_large'])('%s 이면 그 판으로는 되풀이하지 않고 다음 바뀐 판을 보낸다 — 그동안 「저장 대기」', async (code) => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply(no(code))
    await tick(60_000)
    expect(r.of('save')).toHaveLength(1)
    expect(r.face().state()).toBe('wait')
    r.face().write(game(2), true)
    await tick(1_000)
    expect(r.last().body.rev).toBe(2)
    await r.last().reply(ok({ rev: 2, held: false }))
    expect(r.face().state()).toBe('ok')
  })

  it('localStorage 가 던져도 서버에는 저장된다', async () => {
    const r = rig({
      storage: () => {
        throw new Error('막힘')
      },
    })
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    expect(r.last().body).toMatchObject({ rev: 1, save: game(1) })
  })

  it('v2 물건이 아닌 것은 적지 않는다', async () => {
    const r = rig()
    await opened(r)
    expect([r.face().write({ v: 1 }, true), r.face().write([], true)]).toEqual([false, false])
  })
})

describe('「저장 대기」', () => {
  it('안 닿은 판이 10초 남으면 서고, 닿으면 걷힌다 — 이어 쓰는 보통 때는 서지 않는다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(9_999)
    expect(r.face().state()).toBe('ok')
    await tick(1)
    expect(r.face().state()).toBe('wait')
    await r.last().reply(ok({ rev: 1, held: false }))
    expect(r.face().state()).toBe('ok')
    for (let i = 2; i < 20; i += 1) {
      r.face().write(game(i), true)
      await tick(2_000)
      if (r.of('save').length && r.last().path === 'save') await r.last().reply(ok({ rev: r.last().body.rev as number, held: false }))
      expect(r.face().state()).toBe('ok')
    }
  })

  it('저장소가 쉬는 동안(held)만 조용해진 뒤 20초마다 확인하고, 풀리면 그친다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply(ok({ rev: 1, held: true }))
    expect(r.face().state()).toBe('wait')
    await tick(HELD_CHECK_MS - 1)
    expect(r.of('save')).toHaveLength(1)
    await tick(1)
    expect(r.last().body).toEqual({ turn: 'a' })
    await r.last().reply(FAIL)
    await tick(HELD_CHECK_MS)
    expect(r.of('save')).toHaveLength(3)
    await r.last().reply(ok({ rev: 1, held: false }))
    expect(r.face().state()).toBe('ok')
    await tick(300_000)
    expect(r.of('save')).toHaveLength(3)
  })
})

describe('떠남 · 닫힘', () => {
  it('떠날 때 게임의 마지막 판을 동기로 받아 줄을 기다리지 않고 keepalive 로 보낸다 — 앞 저장이 도는 중이어도', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    const off = r.face().onLast(() => void r.face().write(game('마지막'), true))
    r.store.leave()
    expect(r.last()).toMatchObject({ path: 'save', keepalive: true, body: { turn: 'a', rev: 2, made: 'a', save: game('마지막'), last: true } })
    expect(r.copy()?.save).toEqual(game('마지막'))
    off()
    await r.posts.at(-2)?.reply(ok({ rev: 1, held: false }))
    await r.last().reply(FAIL)
    await tick(120_000)
    expect(r.of('save')).toHaveLength(2)
  })

  it('안 닿은 것이 없으면 차례표와 마지막 표지만 보낸다', async () => {
    const r = rig()
    await opened(r, fresh('a', 3, 'z', game(3)))
    r.store.leave()
    expect(r.last().body).toEqual({ turn: 'a', last: true })
  })

  it('안쪽 문서가 나중에 닫히며 준 판도 곧바로 나간다', async () => {
    const r = rig()
    await opened(r)
    r.store.leave()
    r.face().write(game('늦음'), true)
    expect(r.last()).toMatchObject({ keepalive: true, body: { rev: 1, save: game('늦음'), last: true } })
  })

  it('본문이 60,000바이트를 넘으면 keepalive 없이 보낸다(한글은 3바이트로 센다)', async () => {
    for (const [text, small] of [
      ['가'.repeat(KEEPALIVE_MAX / 3), false],
      ['가'.repeat(KEEPALIVE_MAX / 3 - 100), true],
    ] as const) {
      const r = rig()
      await opened(r)
      r.face().write(game(text), true)
      r.store.leave()
      expect(r.last().keepalive).toBe(small)
    }
  })

  it('다른 곳에서 들어오면 마지막 판을 보내고, 그 뒤 쓰기 · 사본 · 보내기가 모두 막힌다', async () => {
    const r = rig()
    await opened(r)
    let dirty = true
    r.face().onLast(() => {
      if (dirty) r.face().write(game('마지막'), true)
      dirty = false
    })
    r.store.stop()
    expect(r.last().body).toEqual({ turn: 'a', rev: 1, made: 'a', save: game('마지막'), last: true })
    expect([r.store.getShut(), r.face().state()]).toEqual([true, 'closed'])
    const before = r.shelf.get(KEY)
    expect(r.face().write(game('닫힌 뒤'), true)).toBe(false)
    r.store.stop()
    r.store.leave()
    await tick(120_000)
    expect([r.shelf.get(KEY), r.of('save').length]).toEqual([before, 1])
  })

  it('「여기서 다시 하기」 — 차례표 없이 열고, 다른 곳의 판이면 게임에 넘기며 쓰기가 풀린다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    const loads: unknown[] = []
    r.face().onLoad((save) => loads.push(save))
    r.store.stop()
    r.store.takeOver()
    const gate = r.store.gate()
    expect(r.last()).toMatchObject({ path: 'open', body: {} })
    await r.last().reply(fresh('c', 9, 'b', game('다른 곳'), '고구마'))
    expect(await gate).toEqual({ kind: 'go', turn: 'c', name: '고구마' })
    expect(loads).toEqual([game('다른 곳')])
    expect([r.store.getShut(), r.face().write(game(2), true), r.copy()?.turns]).toEqual([false, true, ['b', 'c']])
  })

  it('저장이 먼저 moved 를 받으면 통로의 닫힘 갈래로 보낸다 — 그 차례표로 다시 보내지 않는다. 숨은 동안이면 다시 보일 때의 문에 맡긴다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    r.aside.mockImplementation(() => r.store.stop())
    await r.last().reply(no('moved'))
    expect(r.aside.mock.calls).toEqual([['moved']])
    expect([r.of('save').length, r.store.getShut()]).toEqual([1, true])
    const s = rig()
    await opened(s)
    s.face().write(game(1), true)
    s.store.leave()
    await s.last().reply(no('moved'))
    expect([s.aside.mock.calls.length, s.store.getShut()]).toEqual([0, false])
  })

  it('로그인이 끝나거나 계정이 바뀌면 보내지 않는다 — 사본에는 남는다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply({ kind: 'ended' })
    expect(r.face().write(game(2), true)).toBe(true)
    await tick(120_000)
    r.store.leave()
    expect([r.of('save').length, r.copy()?.save]).toEqual([1, game(2)])
  })

  it('사람이 바뀌면 앞사람의 판 · 차례표 · 별명을 잇지 않는다', async () => {
    const r = rig()
    await opened(r, fresh('a', 3, 'z', game('앞사람'), '감자'))
    const before = r.face()
    before.onLast(() => void before.write(game('앞사람의 늦은 손'), true))
    r.store.start({ boxKey: 'other000other000', deviceKey: null })
    expect([r.store.getPhase(), r.store.name, r.last().body]).toEqual(['opening', null, {}])
    await r.last().reply(fresh('b'))
    expect(r.face().read()).toBeNull()
    expect([before.write(game('앞사람의 손'), true), before.read(), before.state()]).toEqual([false, null, 'closed'])
    r.store.leave()
    expect(r.last().body).toEqual({ turn: 'b', last: true })
  })
})

describe('다시 이어짐 — 문', () => {
  it('같은 차례표면 판을 바꾸지 않고, 내 번호가 크면 곧바로 보낸다', async () => {
    const r = rig()
    await opened(r)
    const loads: unknown[] = []
    r.face().onLoad((save) => loads.push(save))
    r.face().write(game(1), true)
    const gate = r.store.gate()
    expect(r.last()).toMatchObject({ path: 'open', body: { turn: 'a' } })
    await r.last().reply(same('a', 0, '감자'))
    expect(await gate).toEqual({ kind: 'go', turn: 'a', name: '감자' })
    expect(r.last()).toMatchObject({ path: 'save', body: { turn: 'a', rev: 1 } })
    expect(loads).toEqual([])
  })

  it('새 차례표 — 돌던 판이 이어 쓴 것이면 게임은 그대로이고 새 차례표로 올린다, 서버 판이 이기면 게임에 넘긴다', async () => {
    const r = rig()
    await opened(r, fresh('a', 10, 'a0', game(10)))
    const loads: unknown[] = []
    r.face().onLoad((save) => loads.push(save))
    r.face().write(game(11), true)
    let gate = r.store.gate()
    await r.last().reply(fresh('b', 10, 'a0', game(10)))
    await gate
    expect([loads, r.last().body]).toEqual([[], { turn: 'b', rev: 11, made: 'a', save: game(11) }])
    await r.last().reply(ok({ rev: 11, held: false }))
    gate = r.store.gate()
    await r.last().reply(fresh('c', 12, 'other', game('다른 곳')))
    await gate
    expect(loads).toEqual([game('다른 곳')])
  })

  it('판을 읽은 게임이 새 판을 듣지 않으면 그 게임의 쓰기는 받지 않는다 — 낡은 판이 서버의 새 판을 덮지 않게. 다시 읽으면 풀린다', async () => {
    const r = rig()
    await opened(r, fresh('a', 10, 'a0', game(10)))
    expect(r.face().read()).toEqual(game(10))
    const gate = r.store.gate()
    await r.last().reply(fresh('b', 12, 'other', game('다른 곳')))
    await gate
    void r.store.gate()
    await r.last().reply(same('b', 12))
    expect([r.face().write(game('낡은 판'), true), r.face().state(), r.copy()?.save]).toEqual([false, 'closed', game('다른 곳')])
    expect([r.face().read(), r.face().write(game(13), true)]).toEqual([game('다른 곳'), true])
  })

  it('새 사람이 손대기 전에 다시 이어지면 하던 판을 그대로 둔다. 그사이 이 브라우저의 다른 탭이 남긴 사본이 있으면 그것을 넘긴다', async () => {
    const r = rig()
    await opened(r)
    const loads: unknown[] = []
    r.face().onLoad((save) => loads.push(save))
    let gate = r.store.gate()
    await r.last().reply(fresh('b'))
    await gate
    expect(loads).toEqual([])
    r.shelf.set(KEY, copyText({ own: 't', rev: 4, turns: ['t'], save: game('다른 탭') }))
    gate = r.store.gate()
    await r.last().reply(fresh('c', 4, 't', game('다른 탭')))
    await gate
    expect(loads).toEqual([game('다른 탭')])
  })

  it('문이 닫힘을 받으면 moved, 로그인 끝 · 꺼짐도 그대로 통로에', async () => {
    for (const [answer, kind] of [
      [no('moved'), 'moved'],
      [no('off'), 'off'],
      [{ kind: 'ended' } as Answer, 'ended'],
    ] as const) {
      const r = rig()
      await opened(r)
      const gate = r.store.gate()
      await r.last().reply(answer)
      expect(await gate).toEqual({ kind })
    }
  })

  it('문이 moved 였으면 닫으며 그 차례표로 마지막 저장을 보내지 않는다 — 사본에는 남는다', async () => {
    const r = rig()
    await opened(r)
    r.face().onLast(() => void r.face().write(game('마지막'), true))
    const gate = r.store.gate()
    await r.last().reply(no('moved'))
    await gate
    r.store.stop()
    expect([r.of('save').length, r.copy()?.save]).toEqual([0, game('마지막')])
  })
})

describe('열기와 저장의 겹침', () => {
  it('열기는 한 번에 하나 — 도는 중에 문이 또 불리면 같은 답을 나눈다', async () => {
    const r = rig()
    await opened(r)
    const gates = [r.store.gate(), r.store.gate()]
    expect(r.of('open')).toHaveLength(2)
    await r.last().reply(same('a', 0))
    expect(await Promise.all(gates)).toEqual([
      { kind: 'go', turn: 'a', name: null },
      { kind: 'go', turn: 'a', name: null },
    ])
  })

  it.each([
    ['이어 씀', same('a', 0)],
    ['아직 못 읽음', no('unread')],
    ['닿지 않음', FAIL],
  ])('저장이 reopen 이면 통로에 문부터 다시 지나게 하고(열기를 부르지 않음), 문이 답할 때까지 게임을 막고 보내지 않는다 — %s', async (_why, answer) => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply(no('reopen'))
    r.face().write(game(2), true)
    await tick(60_000)
    expect([r.reconnect.mock.calls.length, r.of('open').length, r.of('save').length, r.store.getShut()]).toEqual([1, 1, 1, true])
    void r.store.gate()
    expect(r.store.getShut()).toBe(true)
    await r.last().reply(answer)
    expect([r.store.getShut(), r.aside.mock.calls.length, r.copy()?.save]).toEqual([false, 0, game(2)])
  })

  it('떠나며 보낸 마지막 저장이 reopen 이면 통로를 건드리지 않는다 — 다시 보일 때의 문이 가린다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    r.store.leave()
    await r.last().reply(no('reopen'))
    expect([r.reconnect.mock.calls.length, r.store.getShut()]).toEqual([0, false])
  })

  it.each([
    ['이어 씀', same('a', 0)],
    ['아직 못 읽음', no('unread')],
  ])('숨었다 다시 보이면 첫 문이 답할 때까지 게임을 막는다 — 쥔 판이 낡았을 수 있다: %s', async (_why, answer) => {
    const r = rig()
    await opened(r)
    expect(r.store.getShut()).toBe(false)
    r.store.leave()
    r.store.start(WHO)
    void r.store.gate()
    expect(r.store.getShut()).toBe(true)
    await r.last().reply(answer)
    expect(r.store.getShut()).toBe(false)
  })

  it.each(['moved', 'reopen'])('열기가 도는 동안 온 %s 는 버린다 — 그동안 저장을 보내지 않고, 끝나면 가장 새 판부터', async (code) => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    const old = r.last()
    void r.store.gate()
    const open = r.last()
    await old.reply(no(code))
    r.face().write(game(2), true)
    await tick(60_000)
    expect([r.of('save').length, r.of('open').length]).toEqual([1, 2])
    expect(r.aside).not.toHaveBeenCalled()
    await open.reply(fresh('b'))
    expect(r.last()).toMatchObject({ path: 'save', body: { turn: 'b', rev: 2, made: 'a' } })
  })

  it('열기의 답이 끊기면 서버가 이미 새 차례표를 주었을 수 있다 — 다음 열기가 답할 때까지 저장을 보내지 않고, 그 앞에 보낸 저장의 moved 도 버린다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    const old = r.last()
    const gate = r.store.gate()
    await r.last().reply(FAIL)
    expect(await gate).toEqual({ kind: 'wait' })
    await old.reply(no('moved'))
    r.face().write(game(2), true)
    await tick(60_000)
    expect([r.of('save').length, r.aside.mock.calls.length, r.store.getShut()]).toEqual([1, 0, false])
    void r.store.gate()
    await r.last().reply(fresh('c'))
    expect(r.last()).toMatchObject({ path: 'save', body: { turn: 'c', rev: 2 } })
  })

  it('새 차례표를 받은 뒤 온 옛 차례표의 moved 는 버린다 — 마지막 저장의 답도', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    await tick(1_000)
    const old = r.last()
    const gate = r.store.gate()
    r.store.leave()
    const last = r.last()
    r.store.start(WHO)
    await r.of('open').at(-1)?.reply(fresh('b'))
    await gate
    await old.reply(no('moved'))
    await last.reply(no('moved'))
    expect([r.aside.mock.calls.length, r.store.getShut()]).toEqual([0, false])
  })

  it('열기가 도는 동안에도 마지막 저장은 나간다', async () => {
    const r = rig()
    await opened(r)
    r.face().write(game(1), true)
    void r.store.gate()
    r.store.leave()
    expect(r.last().body).toMatchObject({ rev: 1, last: true })
  })
})

describe('같은 브라우저의 탭 둘', () => {
  it('밀린 탭은 새 탭의 사본을 덮지 않는다 — 서버로는 보내고 그 답이 닫는다', async () => {
    const shelf = new Map<string, string>()
    const old = rig({ shelf })
    await opened(old)
    old.face().write(game('앞 탭'), true)
    const next = rig({ shelf })
    await opened(next, fresh('b', 1, 'a', game('앞 탭')))
    expect(next.copy()?.own).toBe('b')
    old.face().write(game('늦은 손'), true)
    expect(next.copy()).toMatchObject({ own: 'b', rev: 1 })
    await tick(1_000)
    expect(old.last().body).toMatchObject({ turn: 'a', rev: 2 })
    next.face().write(game('새 탭'), true)
    expect(next.copy()).toEqual({ own: 'b', rev: 2, turns: ['a', 'b'], save: game('새 탭') })
  })
})

describe('서버 시각', () => {
  it('받은 시각에 그 뒤 흐른 시간을 더한다 — PC 시계를 앞으로 돌려도 따라가지 않고, 다음 답에서 다시 맞춘다', async () => {
    const r = rig()
    expect(r.store.serverNow()).toBeNull()
    await opened(r)
    await tick(1_500)
    expect(r.store.serverNow()).toBe(NOW + 1_500)
    vi.setSystemTime(Date.now() + 86_400_000)
    expect(r.store.serverNow()).toBe(NOW + 1_500)
    r.face().write(game(1), true)
    await tick(1_000)
    await r.last().reply({ kind: 'ok', data: { rev: 1, held: false, now: NOW + 9_000 } })
    expect(r.store.serverNow()).toBe(NOW + 9_000)
  })
})

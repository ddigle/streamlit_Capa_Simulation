// Purpose: 시험 — 서버 저장을 차례 섞기로 본다: 실제 통로(transport.ts) · 저장(store.ts) 위에 작은 가짜 허브 · 가짜 게임을 얹고 씨앗마다 늦음 · 답 끊김 · 서버 꺼짐 · 숨김을 섞어, 사람이 손댄 것이 남고 혼자 쓰던 창이 저절로 닫히지 않는지.
// 가짜 허브는 api/community_store.py · community.py 의 판정 차례를 옮긴 것이다(한 사람 · 별명 하나 · 빈도 통 · 웹소켓만). 시계와 망은 한 줄의 사건 목록이라
// 같은 씨앗이면 늘 같은 차례다. 게임은 2초 저장 · 날 넘김(여기서는 7초마다) · onLoad · onLast 만 흉내 낸다.
import { describe, expect, it } from 'vitest'
import { VillageStore, type VillageStoreBridge } from './store.ts'
import { CommunityTransport, type SocketLike } from './transport.ts'

const SEEDS = 300
const WHO = { boxKey: 'demo', deviceKey: null }
type Data = Record<string, unknown>
type GameSave = { v: 2; marks: string[]; grown: number }

function randomOf(seed: number): () => number {
  let a = seed
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** 시각 순서 사건 목록 — 사건 하나마다 밀린 약속을 모두 흘린다. */
class World {
  now = 0
  private serial = 0
  private queue: { at: number; id: number; run: () => void }[] = []
  readonly random: () => number
  constructor(seed: number) {
    this.random = randomOf(seed)
  }
  after(ms: number, run: () => void): number {
    this.serial += 1
    this.queue.push({ at: this.now + Math.max(0, ms), id: this.serial, run })
    return this.serial
  }
  cancel(id: unknown): void {
    this.queue = this.queue.filter((item) => item.id !== id)
  }
  async runTo(end: number): Promise<void> {
    await this.flush()
    for (;;) {
      let next: (typeof this.queue)[number] | undefined
      for (const item of this.queue) if (item.at <= end && (!next || item.at < next.at || (item.at === next.at && item.id < next.id))) next = item
      if (!next) break
      const { id, at, run } = next
      this.cancel(id)
      this.now = at
      run()
      await this.flush()
    }
    this.now = end
  }
  private async flush(): Promise<void> {
    for (let i = 0; i < 24; i += 1) await Promise.resolve()
  }
}

type Held = { rev: number; made: string | null; save: unknown }
type Session = { socket: FakeSocket; turn: string | null }
class Box {
  turn: string | null = null
  loaded = false
  head: Held = { rev: 0, made: null, save: null }
  dirty = false
  urgent = false
  triedAt = Number.NEGATIVE_INFINITY
  released = false
  wake: (() => void) | null = null
  lock: Promise<void> = Promise.resolve()
  touched = 0
  opens = { tokens: 6, at: 0 }
}

/** 허브 하나(한 사람) — 꺼지면 상자와 세션이 사라지고 저장소만 남는다. */
class Hub {
  up = true
  life = 0
  box: Box | null = null
  session: Session | null = null
  drive: Held = { rev: 0, made: null, save: null }
  turns = 0
  readonly world: World
  constructor(world: World) {
    this.world = world
    const step = () => {
      this.step()
      world.after(1_000, step)
    }
    world.after(1_000, step)
  }
  private wait(ms: number): Promise<void> {
    return new Promise((done) => void this.world.after(ms, done))
  }
  crash(forMs: number): void {
    this.up = false
    this.life += 1
    this.session?.socket.cut()
    this.session = null
    this.box = null
    this.world.after(forMs, () => {
      this.up = true
    })
  }
  private step(): void {
    const { box } = this
    if (!box) return
    const { now } = this.world
    if (box.dirty && (box.urgent || now - box.triedAt >= 15_000)) {
      const { head } = box
      box.dirty = false
      box.urgent = false
      box.triedAt = now
      this.drive = head
    }
    if (this.session || box.dirty) box.touched = now
    else if (now - box.touched >= 60_000) this.box = null
  }
  private heldBySession(box: Box): boolean {
    return this.session !== null && box.turn !== null && this.session.turn === box.turn
  }
  private replace(): void {
    const old = this.session
    this.session = null
    old?.socket.deliver({ t: 'moved' }, 4002)
  }
  async open(turn: string | null): Promise<Data | string> {
    const { life } = this
    const box = (this.box ??= new Box())
    const { opens } = box
    opens.tokens = Math.min(6, opens.tokens + ((this.world.now - opens.at) / 1_000) * 0.5)
    opens.at = this.world.now
    if (opens.tokens < 1) return 'rate_limited'
    opens.tokens -= 1
    const before = box.lock
    let free = () => {}
    box.lock = new Promise((done) => (free = done))
    await before
    try {
      if (life !== this.life) return 'dead'
      box.touched = this.world.now
      if (turn !== null && turn === box.turn) {
        box.released = false
        return { store: true, turn, same: true, name: '감자', rev: box.head.rev }
      }
      if (turn !== null && this.heldBySession(box)) return 'moved'
      if (!box.loaded) {
        const found = this.drive
        await this.wait(this.world.random() * 400)
        if (life !== this.life) return 'dead'
        if (this.world.random() < 0.1) return 'unread'
        box.head = found
        box.loaded = true
      }
      if (turn === null && this.session) {
        const wait = this.heldBySession(box) && !box.released
        this.replace()
        if (wait) {
          await Promise.race([this.wait(2_000), new Promise<void>((done) => (box.wake = done))])
          if (life !== this.life) return 'dead'
        }
      }
      this.turns += 1
      box.turn = `t${this.turns}`
      box.released = false
      box.touched = this.world.now
      return { store: true, turn: box.turn, same: false, name: '감자', ...box.head }
    } finally {
      free()
    }
  }
  save(body: Data): Data | string {
    const { box } = this
    if (!box || box.turn === null) return 'reopen'
    if (body.turn !== box.turn) return 'moved'
    if (body.save && (body.rev as number) > box.head.rev) {
      box.urgent ||= this.drive.rev === 0
      box.head = { rev: body.rev as number, made: body.made as string, save: body.save }
      box.dirty = true
    }
    if (body.last === true) {
      box.released = true
      box.wake?.()
      box.urgent ||= box.dirty
    } else box.released = false
    box.touched = this.world.now
    return { rev: box.head.rev, held: false }
  }
  join(socket: FakeSocket, turn: unknown): void {
    const held = this.box?.turn ?? null
    if (typeof turn === 'string' && held === null) return socket.deliver({ t: 'refuse', code: 'reopen' }, 4001)
    if (typeof turn === 'string' && turn !== held) return socket.deliver({ t: 'refuse', code: 'moved' }, 4001)
    if (this.box && typeof turn === 'string') this.box.released = false
    this.replace()
    this.session = { socket, turn: typeof turn === 'string' ? turn : null }
    const me = { peer: `p${this.world.now}-${this.world.random()}`, by: 'b', name: '감자', sid: 1, presence: {} }
    socket.deliver({ t: 'welcome', instance: `i${this.life}`, me, v: 1, peers: [] })
  }
}

/** 브라우저 탭 하나의 망 — 꺼 두면 요청은 답이 없고 웹소켓은 끊긴다. */
class Net {
  up = true
  readonly world: World
  readonly hub: Hub
  readonly sockets = new Set<FakeSocket>()
  constructor(world: World, hub: Hub) {
    this.world = world
    this.hub = hub
  }
  cut(): void {
    this.up = false
    for (const socket of this.sockets) socket.cut()
  }
  readonly fetch: typeof fetch = (input, init) =>
    new Promise((done, fail) => {
      const path = String(input).split('/').at(-1)
      const body = JSON.parse(String(init?.body ?? '{}')) as Data
      const { world, hub } = this
      const lost = () => void world.after(world.random() * 300, () => fail(new TypeError('망')))
      init?.signal?.addEventListener('abort', () => fail(new DOMException('끊음', 'AbortError')))
      if (!this.up) return lost()
      world.after(world.random() * 300, () => {
        if (!hub.up) return lost()
        const work = path === 'open' ? hub.open((body.turn as string | undefined) ?? null) : Promise.resolve(path === 'save' ? hub.save(body) : { enabled: true })
        void work.then((answer) => {
          if (answer === 'dead' || !this.up || world.random() < 0.03) return lost()
          const refused = typeof answer === 'string'
          const envelope = refused ? { data: null, error: answer, message: '' } : { data: answer }
          const response = { ok: !refused, status: refused ? 400 : 200, type: 'basic', headers: new Headers({ 'X-Capa-Api': '1' }), json: async () => envelope }
          world.after(world.random() * 300, () => done(response as unknown as Response))
          return undefined
        })
      })
    })
}

class FakeSocket implements SocketLike {
  onopen: ((event: unknown) => void) | null = null
  onmessage: ((event: { data: unknown }) => void) | null = null
  onclose: ((event: { code: number }) => void) | null = null
  onerror: ((event: unknown) => void) | null = null
  private dead = false
  private lag = 0
  readonly net: Net
  constructor(net: Net) {
    this.net = net
    net.sockets.add(this)
    net.world.after(20 + net.world.random() * 200, () => {
      if (this.dead) return
      if (net.up && net.hub.up) this.onopen?.({})
      else this.cut()
    })
  }
  send(data: string): void {
    const message = JSON.parse(data) as Data
    const { world, hub } = this.net
    const { life } = hub
    // 보낸 차례대로 닿는다.
    this.lag = Math.max(this.lag, world.now + world.random() * 150)
    world.after(this.lag - world.now, () => {
      if (this.dead || life !== hub.life) return
      if (message.t === 'join') hub.join(this, message.turn)
      else if (message.t === 'ping') this.deliver({ t: 'pong' })
    })
  }
  deliver(message: Data, close?: number): void {
    const { world } = this.net
    this.lag = Math.max(this.lag, world.now + world.random() * 150)
    world.after(this.lag - world.now, () => {
      if (this.dead) return
      this.onmessage?.({ data: JSON.stringify(message) })
      if (close !== undefined) this.cut(close)
    })
  }
  cut(code = 1006): void {
    if (this.dead) return
    this.dead = true
    this.net.sockets.delete(this)
    this.net.world.after(0, () => this.onclose?.({ code }))
  }
  close(): void {
    this.dead = true
    this.net.sockets.delete(this)
    const { hub } = this.net
    if (hub.session?.socket === this) hub.session = null
  }
}

/** 화면(index.tsx 의 이음) + 게임(2초 저장 · 날 넘김)을 옮긴 탭 하나. */
class Tab {
  readonly store: VillageStore
  readonly transport: CommunityTransport
  readonly net: Net
  game: GameSave | null = null
  shown = false
  private face: VillageStoreBridge | null = null
  private dirty = false
  private hand = false
  private savedAt = 0
  readonly world: World
  constructor(world: World, hub: Hub, disk: Map<string, string>) {
    this.world = world
    this.net = new Net(world, hub)
    const clock = {
      now: () => world.now,
      random: world.random,
      setTimer: (run: () => void, ms: number) => world.after(ms, run),
      clearTimer: (handle: unknown) => world.cancel(handle),
    }
    this.store = new VillageStore({
      ...clock,
      post: (path, body, keepalive) => this.transport.post(path, body, keepalive),
      stepAside: (kind) => this.transport.stepAside(kind),
      reconnect: () => this.transport.reconnect(),
      storage: () => ({ getItem: (name) => disk.get(name) ?? null, setItem: (name, value) => void disk.set(name, value) }),
    })
    this.transport = new CommunityTransport({
      ...clock,
      socket: () => new FakeSocket(this.net),
      fetch: this.net.fetch,
      socketUrl: 'ws://test',
      headers: () => ({}),
      gate: () => this.store.gate(),
      onMoved: () => this.store.stop(),
    })
    this.store.subscribe(() => this.enter())
    this.transport.subscribe(() => this.boot())
    const tick = () => {
      this.tick()
      world.after(500, tick)
    }
    tick()
  }
  show(): void {
    if (this.shown) return
    this.shown = true
    this.store.start(WHO)
    this.enter(true)
  }
  hide(): void {
    if (!this.shown) return
    this.store.leave()
    this.transport.leave()
    this.shown = false
    if (this.dirty) this.write()
  }
  private entered = false
  private enter(again = false): void {
    if (!this.shown || this.store.getPhase() !== 'ready' || (this.entered && !again)) return
    this.entered = true
    if (!this.moved()) this.transport.enter('감자')
  }
  moved(): boolean {
    return this.transport.getState().status === 'moved'
  }
  takeOver(): void {
    this.store.takeOver()
    this.transport.enter('감자')
  }
  private boot(): void {
    if (this.game || !this.transport.getState().me) return
    const face = (this.face = this.store.bridge())
    if (!face) throw new Error('판을 받기 전에 게임이 떴다')
    this.game = (face.read() as GameSave | null) ?? { v: 2, marks: [], grown: 0 }
    face.onLoad((save) => {
      this.game = save as GameSave
      this.dirty = false
      this.hand = false
    })
    face.onLast(() => {
      if (this.dirty) this.write()
    })
  }
  private write(): void {
    if (!this.face?.write(this.game, this.hand)) return
    this.dirty = false
    this.hand = false
  }
  private tick(): void {
    const { now } = this.world
    if (!this.game || !this.shown) return
    if (Math.floor(now / 7_000) !== Math.floor((now - 500) / 7_000)) {
      this.game.grown += 1
      this.dirty = true
    }
    if (this.dirty && now - this.savedAt > 2_000) {
      this.savedAt = now
      this.write()
    }
  }
  /** 사람이 무언가 한다 — 판이 막혀 있으면 할 수 없다. */
  touch(mark: string): boolean {
    if (!this.game || !this.shown || this.moved() || this.store.getShut()) return false
    this.game.marks.push(mark)
    this.dirty = true
    this.hand = true
    return true
  }
}

/** 다 이어지고 올라갈 때까지 기다린 뒤 그 탭의 게임과 저장소에 든 손댄 것. */
async function finish(world: World, hub: Hub, tab: Tab): Promise<{ game: string[]; drive: string[] }> {
  tab.net.up = true
  tab.show()
  await world.runTo(world.now + 90_000)
  if (tab.moved()) tab.takeOver()
  await world.runTo(world.now + 90_000)
  return { game: tab.game?.marks ?? [], drive: (hub.drive.save as GameSave | null)?.marks ?? [] }
}

describe(`차례 섞기 — 씨앗 ${SEEDS}개씩`, () => {
  it('창 하나 — 서버가 꺼지고 망이 끊기고 화면이 숨어도 손댄 것이 모두 남고, 저절로 닫히지 않는다', async () => {
    const bad: string[] = []
    let touched = 0
    for (let seed = 1; seed <= SEEDS; seed += 1) {
      const world = new World(seed)
      const hub = new Hub(world)
      const tab = new Tab(world, hub, new Map())
      const done: string[] = []
      tab.show()
      for (let i = 0; i < 25; i += 1) {
        await world.runTo(world.now + world.random() * 4_000)
        const roll = world.random()
        if (roll < 0.55) {
          if (tab.touch(`m${i}`)) done.push(`m${i}`)
        } else if (roll < 0.65 && hub.up) hub.crash(500 + world.random() * 6_000)
        else if (roll < 0.75) tab.net.cut()
        else if (roll < 0.85) tab.net.up = true
        else if (tab.shown) tab.hide()
        else tab.show()
        if (tab.moved()) bad.push(`${seed}: 닫힘`)
      }
      const last = await finish(world, hub, tab)
      touched += done.length
      if (JSON.stringify(last) !== JSON.stringify({ game: done, drive: done })) bad.push(`${seed}: ${JSON.stringify({ done, ...last })}`)
    }
    expect(bad).toEqual([])
    expect(touched).toBeGreaterThan(SEEDS)
  }, 60_000)

  it('손댄 PC 하나 + 열어만 둔 PC 하나 — 어느 쪽이 이어받든 손댄 것이 모두 남는다', async () => {
    const bad: string[] = []
    let touched = 0
    let closed = 0
    for (let seed = 1; seed <= SEEDS; seed += 1) {
      const world = new World(seed * 7_919)
      const hub = new Hub(world)
      const tab = new Tab(world, hub, new Map())
      const idle = new Tab(world, hub, new Map())
      const done: string[] = []
      tab.show()
      for (let i = 0; i < 30; i += 1) {
        await world.runTo(world.now + world.random() * 4_000)
        const roll = world.random()
        const either = world.random() < 0.5 ? tab : idle
        if (roll < 0.5) {
          if (tab.touch(`m${i}`)) done.push(`m${i}`)
        } else if (roll < 0.58 && hub.up) hub.crash(500 + world.random() * 6_000)
        else if (roll < 0.66) either.net.cut()
        else if (roll < 0.76) either.net.up = true
        else if (roll < 0.9) {
          if (either.moved()) {
            closed += 1
            either.takeOver()
          } else if (either.shown) either.hide()
          else either.show()
        } else if (!idle.shown) idle.show()
      }
      const last = await finish(world, hub, tab)
      touched += done.length
      if (JSON.stringify(last) !== JSON.stringify({ game: done, drive: done })) bad.push(`${seed}: ${JSON.stringify({ done, ...last })}`)
    }
    expect(bad).toEqual([])
    expect([touched > SEEDS, closed > SEEDS / 4]).toEqual([true, true])
  }, 60_000)

  it('PC 둘을 오가며 둘 다 손댐 — 새 창이 선 뒤에 만지는 한, 숨겼다 곧바로 다시 보며 놀아도 손댄 것이 모두 남는다', async () => {
    const bad: string[] = []
    let touched = 0
    let closed = 0
    for (let seed = 1; seed <= SEEDS; seed += 1) {
      const world = new World(seed * 104_729)
      const hub = new Hub(world)
      const pcs = [new Tab(world, hub, new Map()), new Tab(world, hub, new Map())]
      let at = pcs[0] as Tab
      const done: string[] = []
      at.show()
      for (let i = 0; i < 25; i += 1) {
        await world.runTo(world.now + world.random() * 3_000)
        const roll = world.random()
        if (roll < 0.5) {
          if (at.touch(`m${i}`)) done.push(`m${i}`)
        } else if (roll < 0.75) {
          at.hide()
          await world.runTo(world.now + world.random() * 200)
          at.show()
        } else {
          at = pcs.find((pc) => pc !== at) as Tab
          if (at.moved()) {
            closed += 1
            at.takeOver()
          } else at.show()
          await world.runTo(world.now + 6_000)
        }
      }
      const last = await finish(world, hub, at)
      touched += done.length
      if (JSON.stringify(last) !== JSON.stringify({ game: done, drive: done })) bad.push(`${seed}: ${JSON.stringify({ done, ...last })}`)
    }
    expect(bad).toEqual([])
    expect([touched > SEEDS, closed > SEEDS / 4]).toEqual([true, true])
  }, 60_000)
})

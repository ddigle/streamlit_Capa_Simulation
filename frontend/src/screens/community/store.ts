// Purpose: 텃밭마을 서버 저장의 손님 — 들어올 때 판 · 별명을 열고(open), 게임이 준 판을 사본에 적어 저절로 올리며(save), 다른 곳에서 들어오면 마지막 판을 보내고 쓰기를 막는다.
// 셈은 storeRules.ts, 망은 통로의 창구 부르기(transport.post — 로그인 끝 · 계정 바뀜 갈래를 함께 쓴다), 서버 쪽 규칙은 api/community_store.py 머리 글이다.
// 여는 자리는 둘 — 화면이 설 때(start)와 통로가 새로 들어가기 바로 앞(gate). 열기는 한 번에 하나이고, 도는 동안 저장을 보내지 않는다(마지막 저장은
// 예외). 저장의 답은 실어 보낸 차례표가 지금 것이고 열기가 돌지 않을 때만 읽는다 — 배포 재시작 때 옛 차례표의 거절이 혼자 쓰던 창을 닫지 않게.
// 열기의 답을 못 받았으면 서버가 이미 새 차례표를 주었을 수 있다(unsure) — 다음 열기가 답할 때까지 저장을 보내지도 그 답을 읽지도 않는다.
// 저장의 reopen(서버가 이 차례표를 모름)은 열기를 부르지 않고 통로에 문부터 다시 지나라고 한다(reconnect) — 통로는 웹소켓이 죽은 줄을 늦게 안다.
// 쥔 판이 낡았을 수 있는 동안(숨었다 돌아옴 · reopen)은 다음 열기가 무엇이든 답할 때까지 게임을 만지지 못하게 둔다(getShut). 서버를 못 읽은 것은
// 「없음」 이 아니다 — 기다리며 되풀이하고, 이미 서버 저장으로 쓴 사람(사본이 있거나 열린 적 있음)을 브라우저 저장으로 되돌리지 않는다.
// 사본은 저장소에 적을 때 지금 주인이 나인지 본다 — 같은 브라우저의 새 탭이 쥔 사본을 밀린 탭이 덮지 않게. 저장소가 막혀도 메모리 사본으로 돈다.
import type { Identity } from './identity.ts'
import {
  begin,
  BOX_KEY_PREFIX,
  copyOf,
  copyText,
  headOf,
  HELD_CHECK_MS,
  KEEPALIVE_MAX,
  LATE_MS,
  savedGame,
  sendWait,
  written,
  type Copy,
  type Save,
} from './storeRules.ts'
import { backoffMs, type Answer } from './transport.ts'

/** opening 여는 중 · waiting 아직 못 읽어 되풀이 · broken 파일이 깨짐(멈춤) · ready 서버 저장 · off 이 서버는 브라우저 저장. */
export type Phase = 'opening' | 'waiting' | 'broken' | 'ready' | 'off'
/** 통로가 새로 들어가기 앞에 받는 답 — go 면 그 차례표(와 서버 별명)로 들어간다. */
export type Gate = { kind: 'go'; turn: string; name: string | null } | { kind: 'wait' | 'moved' | 'off' | 'ended' }

/** 게임이 보는 것. */
export type VillageStoreBridge = {
  /** 지금 쥔 판(v2) — 서버에도 사본에도 없으면 null(게임이 이 브라우저의 옛 판을 찾거나 새로 시작한다). */
  read(): unknown
  /** 판을 적는다. hand 는 사람이 손댔나. 거짓이 돌아오면 닫혀서 안 적은 것이다(손댄 표시를 남긴다). */
  write(save: unknown, hand: boolean): boolean
  state(): 'ok' | 'wait' | 'closed'
  /** 이 브라우저에서 처음 서버의 판으로 시작했나 — 한 번만 참(이 브라우저의 옛 판이 가려졌음을 게임이 알린다). */
  first(): boolean
  /** 돌던 게임에 다른 곳의 판이 왔다. */
  onLoad(listener: (save: unknown) => void): () => void
  /** 떠나거나 닫히기 앞 — 바뀐 것이 있으면 동기로 write 를 부른다. */
  onLast(listener: () => void): () => void
}

export type StoreDeps = {
  post: (path: 'open' | 'save', body: Record<string, unknown>, keepalive?: boolean) => Promise<Answer>
  /** 통로가 이음을 버리고 문부터 다시 지난다. */
  reconnect: () => void
  /** 저장이 먼저 안 것을 통로의 그 갈래로 보낸다. */
  stepAside: (kind: 'moved' | 'off') => void
  storage: () => Pick<Storage, 'getItem' | 'setItem'>
  now: () => number
  random: () => number
  setTimer: (run: () => void, ms: number) => unknown
  clearTimer: (handle: unknown) => void
}

type Opened = 'go' | 'wait' | 'local' | 'broken' | 'moved' | 'off' | 'ended'
type TimerName = 'retry' | 'send' | 'check'

/** 열기의 거절 코드 → 갈래(그 밖은 모두 기다림). not_found 는 이 창구가 없는 옛 서버다. */
const REFUSALS: ReadonlyMap<string, Opened> = new Map([
  ['not_found', 'local'],
  ['broken', 'broken'],
  ['moved', 'moved'],
  ['off', 'off'],
])

function copied(value: unknown): unknown {
  return JSON.parse(JSON.stringify(value)) as unknown
}

const revOf = (value: unknown): number | null => (Number.isSafeInteger(value) && (value as number) >= 0 ? (value as number) : null)

export class VillageStore {
  private readonly deps: StoreDeps
  private at: Phase = 'opening'
  private readonly listeners = new Set<() => void>()
  private readonly loadListeners = new Set<(save: unknown) => void>()
  private readonly lastListeners = new Set<() => void>()
  private boxKey: string | null = null
  private nick: string | null = null
  /** 지금 차례표 — 이 문서 메모리에만 둔다(탭 복제가 물려받으면 두 탭이 한 창이 된다). */
  private turn: string | null = null
  private copy: Copy | null = null
  /** 서버가 안다고 답한 판 번호 · 이대로는 받지 않는다고 답한 판 번호. */
  private known = 0
  private refusedRev = 0
  /** 다른 곳에서 들어와 쓰기를 막음 · 서버가 이미 이 차례표를 버렸음 · 쥔 판이 낡았을 수 있음(머리 설명). */
  private closed = false
  private lost = false
  private doubted = false
  /** 이 브라우저에서 처음 서버의 판으로 시작함 · 게임이 판을 읽어 감 · 읽어 간 뒤 온 새 판을 듣는 게임이 없었음. */
  private landed = false
  private fed = false
  private deaf = false
  /** 마지막 열기가 차례표를 확인해 주지 못함(머리 설명). */
  private unsure = false
  /** 화면이 숨었거나 닫힘 · 로그인 끝이나 계정 바뀜. */
  private away = false
  private ended = false
  private opening: Promise<Opened> | null = null
  private tries = 0
  private sending = false
  private sentAt: number | null = null
  private fails = 0
  /** 서버가 저장소에 못 올리는 중이라고 답함 · 안 닿은 판이 생긴 때. */
  private held = false
  private unsentAt: number | null = null
  private clock: { server: number; at: number } | null = null
  private readonly timers = new Map<TimerName, unknown>()
  private face = this.faceOf()

  constructor(deps: Pick<StoreDeps, 'post' | 'stepAside' | 'reconnect'> & Partial<StoreDeps>) {
    this.deps = {
      storage: () => window.localStorage,
      now: () => performance.now(),
      random: () => Math.random(),
      setTimer: (run, ms) => setTimeout(run, ms),
      clearTimer: (handle) => clearTimeout(handle as ReturnType<typeof setTimeout>),
      ...deps,
    }
  }

  // ------------------------------------------------------------ 화면이 부르는 것
  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  readonly getPhase = (): Phase => this.at

  /** 게임을 만지지 못하게 둘 때인가 — 다른 곳에서 들어와 쓰기가 막혔거나(다시 열리면 풀린다) 쥔 판이 낡았을 수 있다. */
  readonly getShut = (): boolean => this.closed || this.doubted

  /** 서버에 적힌 별명 — 모르면 null. */
  get name(): string | null {
    return this.nick
  }

  /** 화면이 보인다 — 아직 안 열렸으면 (다시) 연다. 기기 열쇠가 있으면(통합인증 꺼짐) 묻지 않고 브라우저 저장이다. */
  start(identity: Pick<Identity, 'boxKey' | 'deviceKey'>): void {
    if (this.boxKey !== identity.boxKey) this.forget(identity.boxKey)
    const back = this.away
    this.away = false
    if (this.at === 'ready' && back) this.doubt(true)
    if (this.at === 'ready' || this.at === 'off') return
    if (identity.deviceKey !== null) {
      this.set('off')
      return
    }
    this.tries = 0
    this.set('opening')
    void this.tryStart()
  }

  /** 통로가 새로 들어가기 앞의 문 — 브라우저 저장 서버면 null(통로는 문 없이 들어간다). */
  gate(): Promise<Gate> | null {
    if (this.at === 'off') return null
    this.away = false
    return this.open().then((found) => {
      if (found === 'go' && this.turn !== null) return { kind: 'go', turn: this.turn, name: this.nick }
      if (found === 'moved') this.lost = true
      return { kind: found === 'moved' || found === 'off' || found === 'ended' ? found : 'wait' }
    })
  }

  /** 차례표를 버린다(「여기서 다시 하기」) — 다음 문이 여기서 새로 연다. */
  takeOver(): void {
    this.turn = null
  }

  /** 떠난다(화면 숨김 · 탭 닫기 · 문서 닫힘) — 게임의 마지막 판을 받아 곧바로 보내고 되풀이를 멈춘다. */
  leave(): void {
    if (this.writable()) this.pull()
    this.away = true
    this.clearAll()
    if (this.writable()) this.sendLast()
  }

  /** 다른 곳에서 들어왔다 — 마지막 판을 받아 보내고 쓰기를 막는다. 다시 열리면 풀린다. */
  stop(): void {
    if (!this.writable()) return
    this.pull()
    if (!this.lost) this.sendLast()
    this.closed = true
    this.clearAll()
    this.notify()
  }

  /** 서버 저장일 때만 게임에 주는 다리. */
  bridge(): VillageStoreBridge | null {
    return this.at === 'ready' ? this.face : null
  }

  /** 서버 시각(UTC 밀리초) — 마지막 답의 시각에 그 뒤 흐른 시간을 더한다(단조 시계라 PC 시계를 돌려도 따라가지 않는다). 받은 적이 없으면 null. */
  serverNow(): number | null {
    return this.clock === null ? null : Math.round(this.clock.server + this.deps.now() - this.clock.at)
  }

  // ------------------------------------------------------------ 열기
  private async tryStart(): Promise<void> {
    const found = await this.open()
    if (this.at === 'ready' || this.at === 'off' || found === 'ended') return
    if (found === 'local' && !this.movedBefore()) this.set('off')
    else if (found === 'broken') this.set('broken')
    else if (found === 'off') this.deps.stepAside('off')
    else {
      this.set('waiting')
      if (this.away) return
      const wait = backoffMs(this.tries, this.deps.random)
      this.tries += 1
      this.later('retry', wait, () => void this.tryStart())
    }
  }

  /** 열기 하나 — 도는 중이면 같은 약속을 돌려준다. */
  private open(): Promise<Opened> {
    this.clear('retry')
    this.opening ??= this.ask().then((found) => {
      this.opening = null
      this.unsure = found !== 'go'
      this.doubt(false)
      if (found === 'go') this.set('ready')
      this.schedule(found === 'go')
      return found
    })
    return this.opening
  }

  private async ask(): Promise<Opened> {
    for (;;) {
      const { turn, boxKey } = this
      const answer = await this.deps.post('open', turn === null ? {} : { turn })
      // 기다리는 사이 차례표를 버렸거나 사람이 바뀌었으면 그 답은 낡았다 — 다시 묻는다.
      if (turn === this.turn && boxKey === this.boxKey) return this.heardOpen(answer, turn)
    }
  }

  private heardOpen(answer: Answer, sent: string | null): Opened {
    if (answer.kind === 'ended') {
      this.ended = true
      return 'ended'
    }
    if (answer.kind === 'fail') return 'wait'
    if (answer.kind === 'refused') return REFUSALS.get(answer.code) ?? 'wait'
    const { data } = answer
    if (data.store === false) return 'local'
    if (data.store !== true || typeof data.turn !== 'string' || !data.turn) return 'wait'
    let loaded: Save | null = null
    if (data.same === true) {
      const rev = revOf(data.rev)
      if (rev === null || data.turn !== sent) return 'wait'
      this.known = rev
    } else {
      const head = headOf(data)
      if (!head) return 'wait'
      const memory = this.copy !== null && this.copy.rev > 0 ? this.copy : null
      const { pick, copy } = begin(data.turn, head, memory ?? this.stored())
      if (pick === 'server' && !this.movedBefore()) this.landed = true
      this.turn = data.turn
      this.copy = copy
      this.known = head.rev
      this.refusedRev = 0
      this.held = false
      if (copy.rev > 0) this.keep(true)
      // 메모리의 사본이 이겼으면 돌던 게임이 이미 그 판이다. 옮기기면 하던 판을 그대로 둔다.
      if (pick === 'server' || (pick === 'copy' && memory === null)) loaded = copy.save
    }
    this.nick = typeof data.name === 'string' && data.name ? data.name : null
    this.lost = false
    if (this.closed) {
      this.closed = false
      this.notify()
    }
    this.fails = 0
    this.unsentAt = this.unsent() ? (this.unsentAt ?? this.deps.now()) : null
    this.hear(data.now)
    if (loaded && this.fed && !this.loadListeners.size) this.deaf = true
    if (loaded) for (const listener of [...this.loadListeners]) this.call(() => listener(copied(loaded)))
    return 'go'
  }

  // ------------------------------------------------------------ 적기 · 보내기
  private writable(): boolean {
    return this.at === 'ready' && !this.closed && !this.deaf && this.turn !== null && this.copy !== null
  }

  private unsent(): boolean {
    return this.copy !== null && this.copy.rev > this.known
  }

  private write(save: unknown, hand: boolean): boolean {
    if (!this.writable() || this.copy === null) return false
    const clean = copied(save)
    if (!savedGame(clean)) return false
    this.copy = written(this.copy, clean, hand)
    if (this.copy.rev === 0) return true
    this.keep(false)
    if (this.unsent()) this.unsentAt ??= this.deps.now()
    // 떠난 뒤에 온 판(안쪽 문서가 나중에 닫힘) — 기다릴 다음 차례가 없어 곧바로 보낸다.
    if (!this.away) this.schedule()
    else if (this.unsent()) this.sendLast()
    return true
  }

  /** 다음에 보낼 때를 잡는다 — 보낼 것이 없고 저장소가 쉬는 중이면 풀렸는지 볼 때를 잡는다. */
  private schedule(soon = false): void {
    if (!this.writable() || this.away || this.ended || this.sending || this.opening || this.unsure) return
    if (this.unsent() && this.copy?.rev !== this.refusedRev) {
      if (soon) void this.send()
      else if (!this.timers.has('send')) this.later('send', sendWait(this.deps.now(), this.sentAt, this.fails), () => void this.send())
    } else if (this.held && !this.timers.has('check')) this.later('check', HELD_CHECK_MS, () => void this.send())
  }

  /** 지금 판을 보낸다(안 닿은 것이 없으면 확인만). */
  private async send(): Promise<void> {
    this.clear('send')
    this.clear('check')
    const { turn } = this
    if (turn === null || this.sending || this.opening || this.unsure) return
    const body = this.cargo(turn)
    const at = this.deps.now()
    if ('rev' in body) this.sentAt = at
    this.sending = true
    const answer = await this.deps.post('save', body)
    this.sending = false
    this.heardSave(answer, body, at)
    this.schedule()
  }

  /** 마지막 저장 — 줄을 기다리지 않고 나간다. 문서가 닫혀도 나가게 keepalive 로(너무 크면 브라우저가 거절해 그냥 보낸다). */
  private sendLast(): void {
    if (this.turn === null || this.ended) return
    const body = { ...this.cargo(this.turn), last: true }
    const at = this.deps.now()
    if ('rev' in body) this.sentAt = at
    const small = new TextEncoder().encode(JSON.stringify(body)).length <= KEEPALIVE_MAX
    void this.deps.post('save', body, small).then((answer) => this.heardSave(answer, body, at))
  }

  private cargo(turn: string): { turn: string } | { turn: string; rev: number; made: string; save: Save } {
    const { copy } = this
    const made = copy?.turns.at(-1)
    if (!copy?.save || !made || !this.unsent() || copy.rev === this.refusedRev) return { turn }
    return { turn, rev: copy.rev, made, save: copy.save }
  }

  private heardSave(answer: Answer, sent: { turn: string; rev?: number }, at: number): void {
    if (answer.kind === 'ended') {
      this.ended = true
      return
    }
    if (sent.turn !== this.turn || this.opening || this.unsure || this.closed) return
    const rev = answer.kind === 'ok' ? revOf(answer.data.rev) : null
    if (answer.kind === 'ok' && rev !== null) {
      this.fails = 0
      this.known = Math.max(this.known, rev)
      this.held = answer.data.held === true
      this.unsentAt = this.unsent() ? at : null
      this.hear(answer.data.now)
      return
    }
    const code = answer.kind === 'refused' ? answer.code : null
    if (code === 'moved' || code === 'reopen') {
      // 숨은 동안이면 다시 보일 때의 문이 가린다.
      if (this.away) return
      if (code === 'moved') {
        this.lost = true
        this.deps.stepAside('moved')
      } else {
        this.unsure = true
        this.doubt(true)
        this.deps.reconnect()
      }
    } else if (sent.rev !== undefined && (code === 'bad_request' || code === 'too_large')) this.refusedRev = sent.rev
    else this.fails += 1
  }

  private state(): 'ok' | 'wait' | 'closed' {
    if (!this.writable()) return 'closed'
    return this.held || (this.unsentAt !== null && this.deps.now() - this.unsentAt >= LATE_MS) ? 'wait' : 'ok'
  }

  private hear(server: unknown): void {
    if (Number.isSafeInteger(server)) this.clock = { server: server as number, at: this.deps.now() }
  }

  // ------------------------------------------------------------ 브라우저 사본
  private stored(): Copy | null {
    try {
      return copyOf(this.deps.storage().getItem(`${BOX_KEY_PREFIX}${this.boxKey}`))
    } catch {
      return null
    }
  }

  /** 이 브라우저에 그 사람의 사본 자리가 있나(꼴이 어긋난 것도) — 이미 서버 저장으로 쓴 사람이다. */
  private movedBefore(): boolean {
    try {
      return this.deps.storage().getItem(`${BOX_KEY_PREFIX}${this.boxKey}`) !== null
    } catch {
      return false
    }
  }

  /** 사본을 적는다 — 저장소의 주인이 다른 창이면 적지 않는다(새 차례표를 막 받았을 때만 묻지 않는다). */
  private keep(fresh: boolean): void {
    const { copy } = this
    if (copy === null) return
    const held = fresh ? null : this.stored()
    if (held !== null && held.own !== copy.own) return
    try {
      this.deps.storage().setItem(`${BOX_KEY_PREFIX}${this.boxKey}`, copyText(copy))
    } catch {
      // 저장소가 막혔거나 가득 참 — 메모리 사본과 서버로 이어 간다.
    }
  }

  // ------------------------------------------------------------ 작은 것
  /** 게임에 주는 다리 — 사람마다 새로 지어, 사람이 바뀐 뒤 남은 앞사람의 게임이 새 사람의 자리를 읽거나 적지 못한다. */
  private faceOf(): VillageStoreBridge {
    const face: VillageStoreBridge = {
      read: () => {
        if (this.face !== face) return null
        this.fed = true
        this.deaf = false
        return this.copy?.save ? copied(this.copy.save) : null
      },
      write: (save, hand) => this.face === face && this.write(save, hand),
      state: () => (this.face === face ? this.state() : 'closed'),
      first: () => {
        const was = this.face === face && this.landed
        if (was) this.landed = false
        return was
      },
      onLoad: (listener) => {
        if (this.face === face) this.loadListeners.add(listener)
        return () => this.loadListeners.delete(listener)
      },
      onLast: (listener) => {
        if (this.face === face) this.lastListeners.add(listener)
        return () => this.lastListeners.delete(listener)
      },
    }
    return face
  }

  private pull(): void {
    for (const listener of [...this.lastListeners]) this.call(listener)
  }

  private call(run: () => void): void {
    try {
      run()
    } catch (error) {
      console.error('village store listener failed', error)
    }
  }

  private set(next: Phase): void {
    if (this.at === next) return
    this.at = next
    this.notify()
  }

  private doubt(next: boolean): void {
    if (this.doubted === next) return
    this.doubted = next
    this.notify()
  }

  private notify(): void {
    for (const listener of [...this.listeners]) listener()
  }

  /** 사람이 바뀌었다 — 앞사람 것을 하나도 잇지 않는다. */
  private forget(boxKey: string): void {
    this.clearAll()
    this.loadListeners.clear()
    this.lastListeners.clear()
    this.face = this.faceOf()
    this.boxKey = boxKey
    this.nick = null
    this.turn = null
    this.copy = null
    this.known = 0
    this.refusedRev = 0
    this.closed = false
    this.lost = false
    this.doubted = false
    this.landed = false
    this.fed = false
    this.deaf = false
    this.held = false
    this.unsentAt = null
    this.unsure = false
    this.ended = false
    this.set('opening')
  }

  private later(name: TimerName, ms: number, run: () => void): void {
    this.clear(name)
    const handle = this.deps.setTimer(() => {
      this.timers.delete(name)
      run()
    }, ms)
    this.timers.set(name, handle)
  }

  private clear(name: TimerName): void {
    const handle = this.timers.get(name)
    if (handle === undefined) return
    this.deps.clearTimer(handle)
    this.timers.delete(name)
  }

  private clearAll(): void {
    for (const name of ['retry', 'send', 'check'] as const) this.clear(name)
  }
}

// Purpose: 커뮤니티 손님 통로 — 웹소켓을 먼저 열고, 막히면 HTTP 폴링으로 물러서 그 화면 수명 동안 머문다. 다시 붙기는 늦춤 + 흔들림이다.
// 물러서는 조건 넷: 거절(열리기 전 닫힘인데 상태 창구는 답함) · 5초 안에 열리지 않음 · 열린 뒤 5초 안에 welcome 없음 · 2분 안에 30초를 못 간 끊김 세 번.
// 앞 셋은 한 번도 welcome 을 받지 못한 화면만 곧바로 물러선다 — 실시간이던 화면이 다시 붙다 걸리면(서버를 다시 띄우는 사이) 짧은 끊김 하나로
// 세어 늦춤 다시 붙기로 가고, 그런 끊김이 2분 안에 셋이면 물러선다.
// 기다림 상한: 창구 · 상태 요청은 10초에 끊어 실패로 읽고, 웹소켓은 앞 ping 뒤로 아무것도 받지 못한 채 다음 ping 때가 되면(FIN/RST 없이 끊긴 연결)
// 스스로 닫고 다시 붙는다. 시계는 단조 시계(performance.now — 벽시계를 맞춰도 보내기 사이 · 산 시간이 어긋나지 않게)다.
// 갈래: instance 가 바뀌면 다시 join, 아이디 거절(refuse)은 다시 붙지 않고 폼으로, 다른 창이 들어오면 moved, 꽉 차면 full(30초 늦춤으로 다시),
// 꺼짐은 off, 401 · 열린 뒤 1008(상태 창구로 갈라 봄)은 바깥 틀의 로그인 끝 길(세션 띠)로 넘긴다. 통합인증 켜짐은 웹소켓을 열 때마다 먼저 상태 창구에
// 쓰기 머리를 실어 계정을 본다(409 계정 바뀜은 바깥 틀 멈춤 판 — 폴링은 POST 마다 같은 머리를 싣는다). 시작 임시 응답(재시작 중 새 컨테이너가 모든
// 경로에 200 안내 쪽 — X-Capa-Stage)은 꺼짐이 아니라 닿지 않음으로 읽어 늦춤 다시 붙기로 간다.
// 창구 쓰기(POST)는 감싸지 않은 fetch 로 보낸다 — 1초마다 도는 sync 가 바깥 틀 쓰기 셈(변경 칩 다시 묻기) · 회차 표지 · 쓰기 문을 건드리지 않게
// (api/writeWatch rawFetch). 머리는 바깥 틀 쓰기 머리 둘(탭 표지 · 처음 받은 계정)만 싣는다.
// 기능 이름표: join 에 이 화면이 아는 기능 이름(caps)을 싣고, welcome · join 답의 허브 caps · build(게임 파일 이름)를 쥐어 features() 로 낸다 —
// 기능은 둘 다 아는 것만 참, 옛 허브(caps 칸 없음)면 모두 거짓 · build null. 허브가 Peer 에 찍은 그 사람의 이름표 cp 는 Peer 에 그대로 싣는다.
// 바뀐 칸: 허브와 함께 delta 를 알면 updated 원소는 바뀐 칸만 온다 — 쥔 Peer 에 합쳐(presence 의 null 은 그 칸 지움) 듣는 쪽(게임)에는 합친
// 전체를 넘긴다. joined 는 전부라 갈아 끼운다. 제 바뀐 칸은 버리고, 모르는 사람의 바뀐 칸이면 전부를 다시 청한다(웹소켓 x full · 폴링 다음
// sync since 0 — 10초에 한 번). delta 를 함께 모르면(옛 허브) updated 도 전부라 갈아 끼운다. 허브가 떠남 기록을 걷은 뒤의 전부에는 whole 표지가
// 붙는다 — joined 가 전체 목록이니 거기 없는 사람은 그 사이 떠난 것으로 걷는다.
// 서버 저장의 문(gate — store.ts): 이어 붙기(connect)가 새로 들어가기 바로 앞마다 문을 지나 차례표를 받고 join 에 싣는다 — 그 자리에서 폴링으로 물러서거나
// 폴링 세션만 잃었을 때는 쥔 차례표로 들어가고, 허브가 모르면 reopen 거절 → 다시 붙기가 문을 지난다. 문이 없으면
// (null — 브라우저 저장 서버) 위 계정 확인까지 앞과 같다. 들어가는 아이디는 서버 별명이 먼저이고, 폼에서 온 아이디(typed)만 들어가거나 거절될 때까지 그것을 이긴다.
// 봉투(한 사람에게 가는 말 — 꼴 · 까닭 코드의 정본은 허브 api/community_relay.py 머리 글): send 는 웹소켓이면 곧바로, 폴링이면 다음 sync 의 out 으로
// 보내고 번호 i 를 돌려준다(이어지지 않았으면 null). sync 한 번에 OUT_LIMIT 개 · 본문 SYNC_BYTES 안에서 patch 다음 남은 자리만큼 앞에서부터 싣는다 —
// 허브는 받은 가장 큰 i 이하를 답 없이 버리니 차례를 바꾸지 않는다. 1:1(dm)은 허브가 받는 빠르기만큼만 싣고 나머지는 그 뒤 말과 함께 다음 sync 로
// 넘긴다(느린 연결에서 여러 줄이 한 sync 에 몰려 rate 로 사라지지 않게). sync 가 실패하면 같은 i 로 맨 앞에 되돌려 다시 싣고(세션이 새로 서도 — 허브의 가장
// 큰 i 도 세션마다 새로 선다), 보낸 지 OUT_KEEP_MS 가 지난 것은 버린다. i 는 벽시계 바탕에서 늘기만 한다 — 사람 열쇠 by 가 세션 · 새로 고침을 넘어
// 남아, 받는 쪽이 (from.by, i) 로 겹침을 거르기(최근 HEARD_LIMIT 개) 때문이다. 허브가 준 in(받음 확인 · 남의 말)은 사람 바뀜을 준 뒤 듣는 쪽에 준다.
// 통로가 스스로 짓는 받음 확인은 둘 — 크기를 넘어 보내지 않은 것 big, 멈출 때(halt) 줄에 남아 보내지 못한 것 lost. 보냈지만 답을 잃은 것은 닿았는지
// 알 수 없어 아무 확인도 내지 않는다. 막은 아이디 · 받지 않기(prefs)는 쥐어 두었다가 다음 join 부터 싣는다. 남의 글 · 이름은 콘솔에 적지 않는다.
import { capaHeaders } from '../../api/client.ts'
import { accountStopOf, noteAccountChanged, noteSignedOut, type AccountStopText } from '../../api/sessionBand.ts'
import { rawFetch } from '../../api/writeWatch.ts'
import { SESSION } from '../../text/gen/session.ts'
import { COMMUNITY_API } from './status.ts'
import type { Gate } from './store.ts'

/** 연결 표지 — live 실시간 · slow 느린 연결(폴링) · retry 다시 붙는 중 · moved 다른 창에서 들어왔어요 · full 마을이 꽉 찼어요 · off 꺼짐. */
export type Status = 'live' | 'slow' | 'retry' | 'moved' | 'full' | 'off'
export type Presence = Record<string, unknown>
/** 허브가 찍은 사람 한 명(loginid · 실명은 오지 않는다 — api/community.py). cp 는 허브가 이름표 손님에게만 싣는 그 사람의 기능 이름표. */
export type Peer = { peer: string; by: string; name: string; sid: number; presence: Presence; cp?: string[] }
/** 이 화면과 허브가 함께 아는 기능(둘 다 알아야 참)과 허브가 아는 게임 파일 이름(새 판 알림 — 개발 · 옛 허브는 null). */
export type Features = { delta: boolean; dm: boolean; play: boolean; build: string | null }
export type PeerDiff = { joined: Peer[]; updated: Peer[]; left: Peer[] }
export type Refusal = { code: string; message: string | null }
/** 허브가 이 사람에게만 준 말 하나(받음 확인 ack · 1:1 dm …). */
export type Mail = { k: string; [name: string]: unknown }
/** 막은 아이디 · 받지 않기(참이면 그 기능의 말을 받지 않는다) — 준 칸만 join 에 싣는다. */
export type Prefs = { blk?: readonly string[]; off?: { dm?: boolean; play?: boolean } }
/** 폴링으로 보낼 말 하나 — tried 는 실어 보냈지만 답을 잃은 적이 있음(닿았는지 모름). */
type Letter = { i: number; at: number; say: Record<string, unknown>; size: number; tried: boolean }
const isDm = (letter: Letter): boolean => letter.say.k === 'dm'

export type TransportState = {
  status: Status
  /** 허브와 이어져 있나(welcome · join 성공 뒤 참, 끊기면 거짓). */
  connected: boolean
  /** 마지막으로 받은 나(한 번 들어간 뒤로는 끊겨도 둔다 — 게임 문서가 부팅 때 읽는다). */
  me: Peer | null
  /** 아이디 거절(name_invalid · name_taken) — 화면이 폼을 띄우고 입력 곁에 글을 단다. */
  refusal: Refusal | null
  /** 폴링으로 물러섰나(그 화면 수명 동안 참으로 머문다). */
  fellback: boolean
  /** 들어가는(들어간) 아이디. */
  name: string | null
  /** 로그인 끝 · 계정 바뀜 — 다시 붙지 않는다(바깥 틀이 띠 · 멈춤 판으로 말한다). */
  ended: boolean
}

/** 웹소켓 가운데 통로가 쓰는 몫(시험이 가짜를 끼운다). */
export type SocketLike = {
  onopen: ((event: unknown) => void) | null
  onmessage: ((event: { data: unknown }) => void) | null
  onclose: ((event: { code: number }) => void) | null
  onerror: ((event: unknown) => void) | null
  send(data: string): void
  close(code?: number, reason?: string): void
}

export type TransportDeps = {
  socket: (url: string) => SocketLike
  fetch: typeof fetch
  socketUrl: string
  now: () => number
  /** 벽시계(ms) — 봉투 번호의 바탕으로만 쓴다(새로 고친 화면이 앞 화면보다 큰 수에서 서게). */
  wall: () => number
  random: () => number
  setTimer: (run: () => void, ms: number) => unknown
  clearTimer: (handle: unknown) => void
  /** 기기 열쇠(통합인증 꺼짐 — 허브가 사람 열쇠로 쓴다). 켜짐이면 null(싣지 않는다). */
  key: () => string | null
  /** 바깥 틀 쓰기 머리(X-Capa-Tab · X-Capa-Account). */
  headers: () => Record<string, string>
  onLoginEnded: (reason: string | null) => void
  onAccountChanged: (stop: AccountStopText) => void
  /** 허브가 꺼짐을 알렸다(바깥 틀이 상태를 다시 묻는다). */
  onOff: () => void
  /** 이 화면이 아는 기능 이름표(join 에 싣는다 — 기본 CAPS). */
  caps: readonly string[]
  /** 새로 들어가기 앞의 문(머리 설명) — null 이면 문 없이. */
  gate: () => Promise<Gate> | null
  /** 다른 창이 들어와 닫히기 바로 앞(저장이 마지막 판을 보낸다). */
  onMoved: () => void
}

/** 이 화면이 아는 기능 이름표 — 그 기능을 짓는 단계가 이름을 더한다(허브 api/community.py CAPS 와 같은 이름). */
export const CAPS: readonly string[] = ['delta', 'dm', 'play']
/** 모르는 사람의 바뀐 칸을 받았을 때 전부를 다시 청하는 사이(허브도 사람마다 이 사이로 받는다). */
export const FULL_GAP_MS = 10_000

/** 봉투 크기(빈칸 없는 JSON 의 UTF-8 바이트) — 말 하나 · 몸 b. 허브와 같은 값이다. */
export const MESSAGE_BYTES = 640
export const BODY_BYTES = 512
/** sync 하나에 싣는 말 수 · 본문 전체 바이트(허브 본문 상한 8,192 에서 여유를 뺀 것). */
export const OUT_LIMIT = 8
export const SYNC_BYTES = 7_800
/** 폴링에서 1:1 을 싣는 통 — 잇달아 셋, 그 뒤 하나씩. 채움은 허브(community_relay DM_REFILL_SECONDS 0.7초)보다 조금 느리게 센다. */
export const DM_BURST = 3
export const DM_REFILL_MS = 750
/** 폴링에서 못 보낸 말을 쥐는 시간 — 넘으면 버린다(한참 끊겼다 이어진 뒤 옛 말이 닿지 않게). */
export const OUT_KEEP_MS = 30_000
/** 받은 말 겹침을 거르는 기억 수. */
export const HEARD_LIMIT = 200
/** join 에 싣는 막은 아이디 수 · 아이디 길이(허브 규칙과 같은 값 — join 이 틀 상한을 넘지 않게). */
const BLOCK_LIMIT = 50
const NAME_CHARS = 12

export const OPEN_TIMEOUT_MS = 5_000
export const WELCOME_TIMEOUT_MS = 5_000
/** 이보다 짧게 산 연결의 끊김을 「짧은 끊김」 으로 센다. */
export const SHORT_LIFE_MS = 30_000
export const DROP_WINDOW_MS = 120_000
export const DROP_LIMIT = 3
export const POLL_MS = 1_000
export const PING_MS = 20_000
export const RETRY_MAX_MS = 30_000
/** 웹소켓 presence 보내기 사이(허브 상한 12/초 아래 — 그 사이에 온 고침은 합쳐 한 번에). */
export const SEND_GAP_MS = 100
/** 창구 · 상태 요청 하나를 기다리는 상한 — 넘으면 끊고 실패로 읽는다(폴링 세션은 허브가 15초에 걷는다). */
export const REQUEST_TIMEOUT_MS = 10_000
/** 꽉 참은 늦춤 끝(30초)부터 다시 묻는다. */
const FULL_ATTEMPT = 5
const NAME_CODES: ReadonlySet<string> = new Set(['name_invalid', 'name_taken'])
const TAB_HEADER = 'X-Capa-Tab'
const ACCOUNT_HEADER = 'X-Capa-Account'

/** 다시 붙기까지(ms) — 1 · 2 · 4 · 8 … 최대 30초에 흔들림(그 값의 25% 안)을 더한다. */
export function backoffMs(attempt: number, random: () => number): number {
  const base = Math.min(RETRY_MAX_MS, 1_000 * 2 ** Math.max(0, attempt))
  return base + Math.round(random() * base * 0.25)
}

/** 바깥 틀 쓰기 머리 둘만(공용 머리에서 고른다 — 설비 쌍 · 미리 보기 등급은 싣지 않는다). */
export function writeHeaders(all: Record<string, string> = capaHeaders()): Record<string, string> {
  const picked: Record<string, string> = {}
  for (const name of [TAB_HEADER, ACCOUNT_HEADER]) {
    const value = all[name]
    if (value) picked[name] = value
  }
  return picked
}

/** 같은 출처 웹소켓 주소 — 질의 없음(서버가 ws 주소를 로그에 찍는다). */
export function socketUrlOf(location: Pick<Location, 'protocol' | 'host'>): string {
  return `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}${COMMUNITY_API}/ws`
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
}

function sizeOf(text: string): number {
  return new TextEncoder().encode(text).length
}

/** 던져진 것의 종류 이름만 — 오류 글은 남의 말을 품을 수 있다. */
export function errorName(error: unknown): string {
  const name = record(error)?.name
  return typeof name === 'string' ? name : typeof error
}

/** 허브가 보낸 사람 하나 — peer 가 없으면 버린다. */
export function peerOf(value: unknown): Peer | null {
  const raw = record(value)
  if (!raw || typeof raw.peer !== 'string' || !raw.peer) return null
  return {
    peer: raw.peer,
    by: typeof raw.by === 'string' ? raw.by : '',
    name: typeof raw.name === 'string' ? raw.name : '',
    sid: typeof raw.sid === 'number' ? raw.sid : -1,
    presence: record(raw.presence) ?? {},
    ...(Array.isArray(raw.cp) ? { cp: names(raw.cp) } : {}),
  }
}

/** 글 목록만 — 그 밖의 원소는 버린다. */
function names(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
}

/** 쥔 presence 에 바뀐 칸을 합친 새 물건 — 값 null 은 그 칸을 지운다(__proto__ 칸은 건너뛴다). */
export function mergePresence(held: Presence, changed: Presence | null): Presence {
  const next: Presence = { ...held }
  for (const [key, value] of Object.entries(changed ?? {})) {
    if (key === '__proto__') continue
    if (value === null) delete next[key]
    else next[key] = value
  }
  return next
}

/** 바뀐 칸 원소에 실려 온 사람 칸만(by · name · sid · cp — 허브는 한 세션 동안 바뀌지 않아 보통 싣지 않는다). */
function namedOf(raw: Record<string, unknown>): Partial<Peer> {
  return {
    ...(typeof raw.by === 'string' ? { by: raw.by } : {}),
    ...(typeof raw.name === 'string' ? { name: raw.name } : {}),
    ...(typeof raw.sid === 'number' ? { sid: raw.sid } : {}),
    ...(Array.isArray(raw.cp) ? { cp: names(raw.cp) } : {}),
  }
}

function peersIn(value: unknown): Peer[] {
  return Array.isArray(value) ? value.map(peerOf).filter((peer): peer is Peer => peer !== null) : []
}

/** 떠난 사람 열쇠들 — peer 글이나 Peer 꼴 둘 다 받는다. */
function leftIds(value: unknown): string[] {
  if (!Array.isArray(value)) return []
  return value.flatMap((item) => {
    const id = typeof item === 'string' ? item : peerOf(item)?.peer
    return id ? [id] : []
  })
}

export type Answer =
  | { kind: 'ok'; data: Record<string, unknown> }
  | { kind: 'refused'; code: string; message: string | null }
  | { kind: 'ended' }
  | { kind: 'fail' }

type Path = 'join' | 'sync' | 'leave' | 'open' | 'save'

type TimerName = 'open' | 'welcome' | 'ping' | 'retry' | 'poll' | 'flush'

const START: TransportState = { status: 'retry', connected: false, me: null, refusal: null, fellback: false, name: null, ended: false }

export function defaultDeps(): TransportDeps {
  return {
    socket: (url) => new WebSocket(url) as unknown as SocketLike,
    fetch: rawFetch(),
    socketUrl: socketUrlOf(window.location),
    now: () => performance.now(),
    wall: () => Date.now(),
    random: () => Math.random(),
    setTimer: (run, ms) => setTimeout(run, ms),
    clearTimer: (handle) => clearTimeout(handle as ReturnType<typeof setTimeout>),
    key: () => null,
    headers: () => writeHeaders(),
    onLoginEnded: (reason) => noteSignedOut(reason),
    onAccountChanged: (stop) => noteAccountChanged(stop),
    onOff: () => undefined,
    caps: CAPS,
    gate: () => null,
    onMoved: () => undefined,
  }
}

export class CommunityTransport {
  private readonly deps: TransportDeps
  private state: TransportState = START
  private readonly listeners = new Set<() => void>()
  private readonly peerListeners = new Set<(diff: PeerDiff) => void>()
  private readonly connectionListeners = new Set<(connected: boolean) => void>()
  private readonly mailListeners = new Set<(items: Mail[]) => void>()
  private known = new Map<string, Peer>()
  /** 들어감 한 번의 세대 — 멈추면 올라 낡은 답 · 타이머를 버린다. */
  private run = 0
  private active = false
  private attempt = 0
  private drops: number[] = []
  private socket: SocketLike | null = null
  private openedAt: number | null = null
  private welcomed = false
  /** 이 화면이 한 번이라도 welcome 을 받았나(물러섬 조건 앞 셋은 처음 붙을 때만 곧바로 — 머리 설명). */
  private everWelcomed = false
  /** 지금 웹소켓에서 마지막으로 무엇이든 받은 때 · 마지막 ping 을 보낸 때. */
  private heardAt = Number.NEGATIVE_INFINITY
  private pingAt: number | null = null
  private session: string | null = null
  private instance: string | null = null
  private version = 0
  private pending: Presence | null = null
  private lastSent = Number.NEGATIVE_INFINITY
  /** 마지막 welcome · join 답의 허브 기능 이름표 · 게임 파일 이름(옛 허브면 빈 목록 · null). */
  private hubCaps: readonly string[] = []
  private build: string | null = null
  /** 전부 다시 청함 — 마지막으로 청한 때 · 폴링이면 다음 sync 를 since 0 으로. */
  private fullAskedAt = Number.NEGATIVE_INFINITY
  private wantFull = false
  /** 봉투 — 마지막에 쓴 번호 · 폴링으로 보낼 말(앞이 먼저) · 들은 말의 (보낸 사람, 번호) · join 에 실을 막은 아이디 · 받지 않기. */
  private lastI: number
  private outbox: Letter[] = []
  private dmTokens = DM_BURST
  private dmAt = Number.NEGATIVE_INFINITY
  private readonly heard = new Set<string>()
  private carried: Prefs = {}
  /** 문에서 받은 차례표(문 없는 서버는 null) · 들어가는 아이디가 폼에서 왔나. */
  private turn: string | null = null
  private typed = false
  private readonly timers = new Map<TimerName, unknown>()

  constructor(deps: Partial<TransportDeps> = {}) {
    this.deps = { ...defaultDeps(), ...deps }
    this.lastI = Math.floor(this.deps.wall()) * 1_000
  }

  // ------------------------------------------------------------ 바깥에서 부르는 것
  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  readonly getState = (): TransportState => this.state

  /** 지금 아는 다른 사람들. */
  peers(): Peer[] {
    return [...this.known.values()]
  }

  /** 사람 바뀜을 듣는다 — 이미 아는 사람이 있으면 다음 차례에 joined 로 한 번 준다(늦게 부팅한 게임도 같은 판에서 시작). */
  onPeers(listener: (diff: PeerDiff) => void): () => void {
    this.peerListeners.add(listener)
    if (this.known.size) {
      queueMicrotask(() => {
        if (this.peerListeners.has(listener) && this.known.size) this.call(listener, { joined: this.peers(), updated: [], left: [] })
      })
    }
    return () => this.peerListeners.delete(listener)
  }

  /** 이어짐 바뀜을 듣는다 — 이미 이어져 있으면 다음 차례에 참을 한 번 준다(게임이 presence 를 모두 보낸다). */
  onConnection(listener: (connected: boolean) => void): () => void {
    this.connectionListeners.add(listener)
    if (this.state.connected) {
      queueMicrotask(() => {
        if (this.connectionListeners.has(listener) && this.state.connected) this.call(listener, true)
      })
    }
    return () => this.connectionListeners.delete(listener)
  }

  /** 허브가 이 사람에게만 준 말(과 통로가 지은 받음 확인)을 듣는다 — 담아 두지 않는다(듣기 전 것을 담는 것은 다리). */
  onMessage(listener: (items: Mail[]) => void): () => void {
    this.mailListeners.add(listener)
    return () => this.mailListeners.delete(listener)
  }

  /** 한 사람에게 가는 말(봉투) — 받음 확인과 짝짓는 번호를 돌려준다. 이어지지 않았으면 null(보내지 않음). 크기를 넘으면 보내지 않고 다음 차례에 까닭 big 을
   *  준다. 몸을 글로 쓰지 못하면 던진다(다리가 삼킨다). */
  send(k: string, to: string | null = null, body: Record<string, unknown> | null = null): number | null {
    if (!this.state.connected) return null
    const i = this.lastI + 1
    const b = record(body)
    const text = JSON.stringify({ t: 'x', i, k, ...(to ? { to } : {}), ...(b ? { b } : {}) })
    this.lastI = i
    const size = sizeOf(text)
    if (size > MESSAGE_BYTES || (b && sizeOf(JSON.stringify(b)) > BODY_BYTES)) {
      queueMicrotask(() => this.unsent([i], 'big'))
      return i
    }
    if (this.state.fellback) {
      this.outbox.push({ i, at: this.deps.now(), say: JSON.parse(text) as Record<string, unknown>, size, tried: false })
      return i
    }
    try {
      this.socket?.send(text)
    } catch {
      return null
    }
    return i
  }

  /** 막은 아이디 · 받지 않기 — 지금 값을 통째로 쥐어 두고 다음 join 부터 싣는다(지금 세션에는 듣지 않는다 — 세션 중 바뀜은 send 의 blk · set). */
  prefs(next: Prefs): void {
    const raw = record(next)
    const off = record(raw?.off)
    this.carried = {
      ...(Array.isArray(raw?.blk) ? { blk: names(raw.blk).filter((name) => name.length <= NAME_CHARS).slice(0, BLOCK_LIMIT) } : {}),
      ...(off ? { off: { dm: off.dm === true, play: off.play === true } } : {}),
    }
  }

  /** 이 화면과 허브가 함께 아는 기능 · 허브가 아는 게임 파일 이름 — 마지막 welcome · join 답에서(이어질 때마다 새로). */
  features(): Features {
    const both = (name: string) => this.deps.caps.includes(name) && this.hubCaps.includes(name)
    return { delta: both('delta'), dm: both('dm'), play: both('play'), build: this.build }
  }

  /** 그 아이디로 들어간다(들어가 있으면 끊고 다시). 물러선 화면은 폴링으로 바로 간다. typed 는 폼에서 온 아이디 — 다시 보이며 부르는 들어가기는
   *  켜진 표지를 끄지 않는다(바꾸기를 보내고 곧바로 숨겨도 이어지게). */
  enter(name: string, typed = false): void {
    if (this.state.ended) return
    if (typed) this.typed = true
    this.halt(true)
    this.active = true
    this.attempt = 0
    this.drops = []
    this.set({ name, refusal: null, status: 'retry' })
    this.connect()
  }

  /** 통로를 닫는다(숨음 · 탭 닫기) — 웹소켓은 닫고 폴링 세션은 leave 를 보낸다. 물러섬 · 아이디는 둔다. */
  leave(): void {
    this.active = false
    this.halt(true)
  }

  /** 저장이 먼저 안 것 — 서버가 다시 떠 이 이음을 모른다. 이음을 버리고 처음 사이(약 1초) 뒤 문부터 다시 지난다(짧은 끊김으로 세지 않는다). */
  reconnect(): void {
    if (!this.active) return
    this.halt(false)
    this.attempt = 0
    this.retry()
  }

  /** presence 고침 — 최상위 합침(null 은 그 칸 지움). 웹소켓은 100ms 사이로 묶어, 폴링은 다음 sync 에 싣는다. */
  presence(patch: Presence): void {
    if (!record(patch)) return
    this.pending = { ...(this.pending ?? {}), ...patch }
    if (!this.state.fellback) this.scheduleFlush()
  }

  // ------------------------------------------------------------ 갈래
  private connect(): void {
    if (!this.active) return
    if (this.state.fellback && this.session) {
      void this.sync()
      return
    }
    const gate = this.deps.gate()
    if (gate) void this.passGate(gate)
    else if (this.state.fellback) void this.pollJoin()
    else if (this.accountKnown()) void this.checkAccountThenOpen()
    else this.openSocket()
  }

  /** 서버 저장의 문 — 계정 확인을 겸한다(같은 쓰기 머리 · 쿠키로 묻는다). */
  private async passGate(gate: Promise<Gate>): Promise<void> {
    const run = this.run
    const pass = await gate
    if (run !== this.run || !this.active) return
    if (pass.kind === 'go') {
      this.turn = pass.turn
      if (pass.name !== null && !this.typed) this.set({ name: pass.name })
      if (this.state.fellback) void this.pollJoin()
      else this.openSocket()
    } else if (pass.kind === 'wait') this.retry()
    else if (pass.kind !== 'ended') this.stepAside(pass.kind)
  }

  /** 통합인증 켜짐(기기 열쇠 없음)이고 바깥 틀이 처음 받은 계정이 있다 — 웹소켓을 열기 전에 계정을 본다. */
  private accountKnown(): boolean {
    return this.deps.key() === null && Boolean(this.deps.headers()[ACCOUNT_HEADER])
  }

  /** 웹소켓을 열기 전 계정 확인 — 상태 창구에 쓰기 머리(탭 표지 · 처음 받은 계정)를 실어 묻는다. 웹소켓은 손잡기 때의 쿠키로 사람을 정하고
   *  계정 머리를 싣지 못해, 같은 브라우저에서 다른 사람이 로그인한 뒤 열면 그 사람이 앞사람 아이디 · 저장 열쇠로 들어간다(앞사람 저장 아이디를
   *  덮고 그 사람의 다른 창을 민다). 409 계정 바뀜 · 401 은 그 길로, 그 밖(답 없음 포함)은 연다 — 닫힘 갈래가 가른다. */
  private async checkAccountThenOpen(): Promise<void> {
    const run = this.run
    const url = `${COMMUNITY_API}/status`
    const limit = this.limit()
    let response: Response | null = null
    try {
      response = await this.deps.fetch(url, {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'manual',
        headers: { Accept: 'application/json', ...this.deps.headers() },
        signal: limit.signal,
      })
    } catch {
      response = null
    } finally {
      limit.done()
    }
    if (run !== this.run || !this.active) return
    if (response && (response.type === 'opaqueredirect' || response.status === 401)) {
      this.loginEnded(response.headers.get(SESSION.headers.reason))
      return
    }
    const stop = response ? await accountStopOf(url, response) : null
    if (run !== this.run || !this.active) return
    if (stop) {
      this.accountChanged(stop)
      return
    }
    this.openSocket()
  }

  private openSocket(): void {
    let socket: SocketLike
    try {
      socket = this.deps.socket(this.deps.socketUrl)
    } catch {
      this.fallBack()
      return
    }
    this.socket = socket
    this.openedAt = null
    this.welcomed = false
    this.later('open', OPEN_TIMEOUT_MS, () => {
      if (this.socket === socket && this.openedAt === null) this.stuck()
    })
    socket.onopen = () => {
      if (this.socket !== socket) return
      this.openedAt = this.deps.now()
      this.heardAt = this.openedAt
      this.clear('open')
      this.put(socket, { t: 'join', name: this.state.name, ...this.keyField(), fellback: false, caps: [...this.deps.caps], ...this.carried, ...this.turnField() })
      this.later('welcome', WELCOME_TIMEOUT_MS, () => {
        if (this.socket === socket && !this.welcomed) this.stuck()
      })
    }
    socket.onmessage = (event) => {
      if (this.socket !== socket) return
      this.heardAt = this.deps.now()
      this.onSocketMessage(socket, event.data)
    }
    socket.onclose = (event) => {
      if (this.socket === socket) this.onSocketClose(event.code)
    }
    socket.onerror = () => undefined
  }

  private onSocketMessage(socket: SocketLike, data: unknown): void {
    let message: Record<string, unknown> | null = null
    try {
      message = record(JSON.parse(String(data)))
    } catch {
      return
    }
    if (!message) return
    switch (message.t) {
      case 'welcome':
        this.clear('welcome')
        this.welcomed = true
        this.everWelcomed = true
        this.typed = false
        this.attempt = 0
        this.adopt(message)
        this.set({ status: 'live' })
        this.connectedNow()
        this.keepAlive(socket)
        this.flush()
        return
      case 'peers':
        this.applyDiff(message)
        this.takeMail(message.in)
        return
      case 'refuse':
        this.refused(typeof message.code === 'string' ? message.code : '', typeof message.message === 'string' ? message.message : null)
        return
      case 'moved':
        this.moved()
        return
      default:
        return
    }
  }

  private onSocketClose(code: number): void {
    const opened = this.openedAt !== null
    const lived = opened ? this.deps.now() - (this.openedAt ?? 0) : 0
    this.dropSocket()
    this.disconnected()
    if (!this.active) return
    if (code === 4002) {
      this.moved()
      return
    }
    if (!opened) {
      // 열리기 전 닫힘 — 서버가 없는지(다시 붙기) 웹소켓만 막혔는지(물러섬) 상태 창구로 가른다.
      void this.probe(true)
      return
    }
    if (code === 1008) {
      // 열린 뒤 1008 — 로그인 끝인지 꺼짐인지 상태 창구로 가른다.
      void this.probe(false)
      return
    }
    if (lived < SHORT_LIFE_MS) {
      this.shortDrop()
      return
    }
    this.retry()
  }

  /** 짧은 끊김 하나를 센다 — 2분 안에 셋이면 물러서고, 아니면 늦춤 다시 붙기. */
  private shortDrop(): void {
    const now = this.deps.now()
    this.drops = [...this.drops.filter((at) => now - at < DROP_WINDOW_MS), now]
    if (this.drops.length >= DROP_LIMIT) this.fallBack()
    else this.retry()
  }

  /** 걸림 · 거절 · welcome 없음 — 처음 붙는 화면은 곧바로 물러서고, 실시간이던 화면은 짧은 끊김으로 센다(머리 설명). */
  private stuck(): void {
    if (!this.everWelcomed) {
      this.fallBack()
      return
    }
    this.dropSocket()
    this.disconnected()
    this.shortDrop()
  }

  /** 상태 창구로 끊김을 가른다 — 로그인 끝 · 꺼짐 · 서버 있음(웹소켓만 막힘이면 물러섬) · 닿지 않음(다시 붙기 — 시작 임시 응답 포함). */
  private async probe(beforeOpen: boolean): Promise<void> {
    const run = this.run
    this.set({ status: 'retry' })
    let verdict: 'up' | 'off' | 'login' | 'down' = 'down'
    let reason: string | null = null
    const limit = this.limit()
    try {
      const response = await this.deps.fetch(`${COMMUNITY_API}/status`, {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'manual',
        headers: { Accept: 'application/json' },
        signal: limit.signal,
      })
      if (response.headers.has(SESSION.headers.stage)) verdict = 'down'
      else if (response.type === 'opaqueredirect' || response.status === 401) {
        verdict = 'login'
        reason = response.headers.get(SESSION.headers.reason)
      } else if (response.status === 404) verdict = 'off'
      else if (response.ok) {
        const body = record(await response.json().catch(() => null))
        verdict = record(body?.data)?.enabled === true ? 'up' : 'off'
      }
    } catch {
      verdict = 'down'
    } finally {
      limit.done()
    }
    if (run !== this.run || !this.active) return
    if (verdict === 'login') this.loginEnded(reason)
    else if (verdict === 'off') this.off()
    else if (verdict === 'up' && beforeOpen) this.stuck()
    else this.retry()
  }

  /** 요청 하나의 기다림 상한(REQUEST_TIMEOUT_MS) — 끝나면 done 으로 타이머를 걷는다. 이름 붙은 타이머 칸은 하나씩이라 겹치는 요청마다 따로 쥔다. */
  private limit(): { signal: AbortSignal; done: () => void } {
    const abort = new AbortController()
    const handle = this.deps.setTimer(() => abort.abort(), REQUEST_TIMEOUT_MS)
    return { signal: abort.signal, done: () => this.deps.clearTimer(handle) }
  }

  private fallBack(): void {
    this.dropSocket()
    this.disconnected()
    this.attempt = 0
    this.set({ fellback: true, status: 'retry' })
    if (this.active) void this.pollJoin()
  }

  private retry(status: Status = 'retry'): void {
    if (!this.active) return
    const delay = backoffMs(this.attempt, this.deps.random)
    this.attempt += 1
    this.set({ status })
    this.later('retry', delay, () => this.connect())
  }

  private async pollJoin(): Promise<void> {
    const run = this.run
    const answer = await this.post('join', { name: this.state.name, ...this.keyField(), via: 'poll', fellback: true, caps: [...this.deps.caps], ...this.carried, ...this.turnField() })
    if (run !== this.run || !this.active) {
      // 답을 기다리는 사이 멈췄다(숨음 · 다시 들어감) — 그 사이 생긴 세션은 남기지 않는다.
      const late = answer.kind === 'ok' ? answer.data.session : null
      if (typeof late === 'string' && late) void this.post('leave', { session: late }, true)
      return
    }
    if (answer.kind === 'ok') {
      const session = answer.data.session
      if (typeof session !== 'string' || !session) {
        this.retry()
        return
      }
      this.session = session
      this.typed = false
      this.attempt = 0
      this.adopt(answer.data)
      this.set({ status: 'slow' })
      this.connectedNow()
      this.later('poll', POLL_MS, () => void this.sync())
      return
    }
    if (answer.kind === 'refused') this.refused(answer.code, answer.message)
    else if (answer.kind === 'fail') this.retry()
  }

  private async sync(): Promise<void> {
    const run = this.run
    const session = this.session
    if (!session) {
      void this.pollJoin()
      return
    }
    const patch = this.pending
    this.pending = null
    const full = this.wantFull
    const body = { session, since: full ? 0 : this.version, ...(patch ? { patch } : {}) }
    const letters = this.takeOut(sizeOf(JSON.stringify(body)))
    const answer = await this.post('sync', { ...body, ...(letters.length ? { out: letters.map((letter) => letter.say) } : {}) })
    if (run !== this.run || !this.active) {
      this.restore(patch)
      // 멈춘 뒤 온 답 — 실은 말의 받음 확인 · 남의 말은 다시 오지 않으니 준다. 물렸으면 허브가 out 을 읽지 않았고, 실패면 닿았는지 모른다.
      if (answer.kind === 'ok') this.takeMail(answer.data.in)
      else if (answer.kind !== 'fail') this.lose(letters)
      return
    }
    if (answer.kind === 'ok') {
      const instance = typeof answer.data.instance === 'string' ? answer.data.instance : null
      if (instance && this.instance && instance !== this.instance) {
        // 허브가 다시 섰다 — 세션을 버리고 늦춤 + 흔들림 뒤 다시 join.
        this.session = null
        this.disconnected()
        this.retry()
        this.takeMail(answer.data.in)
        return
      }
      this.attempt = 0
      if (full) this.wantFull = false
      this.applyDiff(answer.data)
      this.set({ status: 'slow' })
      this.connectedNow()
      this.later('poll', POLL_MS, () => void this.sync())
      this.takeMail(answer.data.in)
      return
    }
    this.restore(patch)
    if (answer.kind === 'fail') for (const letter of letters) letter.tried = true
    this.outbox = [...letters, ...this.outbox]
    this.dmTokens += letters.filter(isDm).length
    if (answer.kind === 'refused') this.refused(answer.code, answer.message)
    else if (answer.kind === 'fail') {
      this.disconnected()
      this.retry()
    }
  }

  /** 거절 갈래 — 웹소켓 refuse · 창구 거절 봉투가 함께 쓴다. */
  private refused(code: string, message: string | null): void {
    if (NAME_CODES.has(code)) {
      this.active = false
      this.typed = false
      this.halt(false)
      this.set({ refusal: { code, message }, status: 'retry' })
      return
    }
    if (code === 'moved') return this.moved()
    if (code === 'off') return this.off()
    this.dropSocket()
    this.disconnected()
    if (code === 'no_session') {
      this.session = null
      void this.pollJoin()
      return
    }
    if (code === 'full') {
      this.session = null
      this.attempt = Math.max(this.attempt, FULL_ATTEMPT)
      this.retry('full')
      return
    }
    this.retry()
  }

  /** 저장이 먼저 안 것(다른 곳에서 들어옴 · 꺼짐)을 통로의 그 갈래로 보낸다. */
  stepAside(kind: 'moved' | 'off'): void {
    if (kind === 'moved') this.moved()
    else this.off()
  }

  private moved(): void {
    this.deps.onMoved()
    this.active = false
    this.halt(false)
    this.set({ status: 'moved' })
  }

  private off(): void {
    this.active = false
    this.halt(false)
    this.set({ status: 'off' })
    this.deps.onOff()
  }

  private loginEnded(reason: string | null): void {
    this.active = false
    this.halt(false)
    this.set({ ended: true })
    this.deps.onLoginEnded(reason)
  }

  private accountChanged(stop: AccountStopText): void {
    this.active = false
    this.halt(false)
    this.set({ ended: true })
    this.deps.onAccountChanged(stop)
  }

  // ------------------------------------------------------------ 창구
  /** 창구 하나를 부른다 — 로그인 끝 · 계정 바뀜은 여기서 그 갈래로 간다(저장의 open · save 도 이것으로 부른다). */
  async post(path: Path, body: Record<string, unknown>, keepalive = false): Promise<Answer> {
    const limit = this.limit()
    try {
      return await this.postWithin(path, body, keepalive, limit.signal)
    } finally {
      limit.done()
    }
  }

  private async postWithin(path: Path, body: Record<string, unknown>, keepalive: boolean, signal: AbortSignal): Promise<Answer> {
    const url = `${COMMUNITY_API}/${path}`
    let response: Response
    try {
      response = await this.deps.fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'manual',
        keepalive,
        headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...this.deps.headers() },
        body: JSON.stringify(body),
        signal,
      })
    } catch {
      return { kind: 'fail' }
    }
    if (path === 'leave') return { kind: 'ok', data: {} }
    if (response.type === 'opaqueredirect' || response.status === 401) {
      this.loginEnded(response.headers.get(SESSION.headers.reason))
      return { kind: 'ended' }
    }
    const stop = await accountStopOf(url, response)
    if (stop) {
      this.accountChanged(stop)
      return { kind: 'ended' }
    }
    const parsed = record(await response.json().catch(() => null))
    if (response.ok) {
      const data = record(parsed?.data)
      return data ? { kind: 'ok', data } : { kind: 'fail' }
    }
    if (typeof parsed?.error === 'string') {
      return { kind: 'refused', code: parsed.error, message: typeof parsed.message === 'string' ? parsed.message : null }
    }
    return { kind: 'fail' }
  }

  // ------------------------------------------------------------ 사람 장부
  /** welcome · join 답 — 나 · 차례 · instance · 허브 기능 이름표 · 게임 파일 이름을 들고, 아는 사람과 견줘 떠남 · 새로 옴 · 고침을 가른다(숨은 사이
   *  떠난 사람이 남지 않게). 이름표 칸이 없으면(옛 허브) 기능은 모두 거짓 · build null. */
  private adopt(data: Record<string, unknown>): void {
    const me = peerOf(data.me)
    this.instance = typeof data.instance === 'string' ? data.instance : null
    this.version = typeof data.v === 'number' ? data.v : 0
    this.hubCaps = names(data.caps)
    this.build = typeof data.build === 'string' && data.build ? data.build : null
    this.wantFull = false
    const list = peersIn(data.peers).filter((peer) => peer.peer !== me?.peer)
    const next = new Map(list.map((peer) => [peer.peer, peer]))
    const left = [...this.known.values()].filter((peer) => !next.has(peer.peer))
    const joined = list.filter((peer) => !this.known.has(peer.peer))
    const updated = list.filter((peer) => this.known.has(peer.peer))
    this.known = next
    if (me) this.set({ me })
    this.emitPeers({ joined, updated, left })
  }

  /** peers 말 · sync 답 — 고침만 든다. 아는 사람의 joined 는 고침으로 읽는다. updated 는 허브와 함께 delta 를 알면 바뀐 칸 합침(머리 설명),
   *  아니면 전부라 joined 와 같이(모르는 사람이면 새로 옴). whole 이면 joined 에 없는 사람도 떠남이다. */
  private applyDiff(data: Record<string, unknown>): void {
    if (typeof data.v === 'number') this.version = data.v
    const mine = this.state.me?.peer ?? null
    const diff: PeerDiff = { joined: [], updated: [], left: [] }
    const delta = this.features().delta
    const joined = peersIn(data.joined)
    for (const peer of [...joined, ...(delta ? [] : peersIn(data.updated))]) this.takeWhole(peer, mine, diff)
    const missing = delta && this.mergeChanged(data.updated, mine, diff)
    const listed = new Set(joined.map((peer) => peer.peer))
    const unlisted = data.whole === true ? [...this.known.keys()].filter((id) => !listed.has(id)) : []
    for (const id of [...leftIds(data.left), ...unlisted]) {
      const held = this.known.get(id)
      if (!held) continue
      this.known.delete(id)
      diff.left.push(held)
    }
    this.emitPeers(diff)
    if (missing) this.askFull()
  }

  /** 전부 꼴 Peer 하나 — 나면 me 로, 아는 사람이면 고침(presence 갈아 끼움), 모르면 새로 옴. */
  private takeWhole(peer: Peer, mine: string | null, diff: PeerDiff): void {
    if (peer.peer === mine) {
      this.set({ me: { ...peer } })
      return
    }
    const held = this.known.get(peer.peer)
    const merged = held ? { ...held, ...peer, presence: peer.presence } : peer
    this.known.set(peer.peer, merged)
    ;(held ? diff.updated : diff.joined).push(merged)
  }

  /** 바뀐 칸 원소들 — 쥔 Peer 에 합친다. 제 것은 버리고(나는 presence 를 쥐지 않는다), 모르는 사람이면 버리고 참(전부 다시 청할 까닭)을 낸다. */
  private mergeChanged(value: unknown, mine: string | null, diff: PeerDiff): boolean {
    let missing = false
    for (const item of Array.isArray(value) ? value : []) {
      const raw = record(item)
      if (!raw || typeof raw.peer !== 'string' || !raw.peer || raw.peer === mine) continue
      const held = this.known.get(raw.peer)
      if (!held) {
        missing = true
        continue
      }
      const merged: Peer = { ...held, ...namedOf(raw), presence: mergePresence(held.presence, record(raw.presence)) }
      this.known.set(raw.peer, merged)
      diff.updated.push(merged)
    }
    return missing
  }

  /** 허브에 전부를 다시 청한다(FULL_GAP_MS 에 한 번) — 웹소켓은 x full, 폴링은 다음 sync 의 since 0. */
  private askFull(): void {
    const now = this.deps.now()
    if (now - this.fullAskedAt < FULL_GAP_MS) return
    this.fullAskedAt = now
    if (this.socket && this.welcomed) this.put(this.socket, { t: 'x', k: 'full' })
    else if (this.session) this.wantFull = true
  }

  // ------------------------------------------------------------ 봉투
  /** 허브가 준 in — 꼴이 아닌 원소는 버리고, 남이 보낸 말은 (보낸 사람, 번호)로 겹침을 거른다(보낸 쪽이 새 세션에서 같은 번호로 다시 보낼 수 있다). */
  private takeMail(value: unknown): void {
    const items: Mail[] = []
    for (const raw of Array.isArray(value) ? value : []) {
      const item = record(raw)
      if (!item || typeof item.k !== 'string') continue
      const by = record(item.from)?.by
      if (typeof by === 'string' && typeof item.i === 'number') {
        const mark = `${by}:${item.i}`
        if (this.heard.has(mark)) continue
        this.heard.add(mark)
        if (this.heard.size > HEARD_LIMIT) this.heard.delete(this.heard.values().next().value as string)
      }
      items.push({ ...item, k: item.k })
    }
    this.emitMail(items)
  }

  private emitMail(items: Mail[]): void {
    if (!items.length) return
    for (const listener of [...this.mailListeners]) {
      try {
        listener(items)
      } catch (error) {
        console.error('community mail listener failed', errorName(error))
      }
    }
  }

  /** 보내지 않은 말에 통로가 짓는 받음 확인. */
  private unsent(numbers: number[], code: 'big' | 'lost'): void {
    this.emitMail(numbers.map((i) => ({ k: 'ack', i, ok: false, code })))
  }

  /** 줄에서 걷는 말들 — 한 번도 나가지 않은 것만 lost 로 알린다. */
  private lose(letters: readonly Letter[]): void {
    this.unsent(
      letters.filter((letter) => !letter.tried).map((letter) => letter.i),
      'lost',
    )
  }

  /** 이번 sync 에 실을 말 — 앞에서부터 OUT_LIMIT 개, 본문이 SYNC_BYTES 를 넘거나 1:1 통이 비기 전까지. `used` 는 out 칸을 뺀 본문 크기다. */
  private takeOut(used: number): Letter[] {
    if (!this.outbox.length) return []
    const now = this.deps.now()
    const old = this.outbox.filter((letter) => now - letter.at >= OUT_KEEP_MS)
    this.outbox = this.outbox.filter((letter) => now - letter.at < OUT_KEEP_MS)
    this.lose(old)
    this.dmTokens = Math.min(DM_BURST, this.dmTokens + (now - this.dmAt) / DM_REFILL_MS)
    this.dmAt = now
    let size = used + sizeOf(',"out":[]')
    let count = 0
    for (const letter of this.outbox.slice(0, OUT_LIMIT)) {
      size += letter.size + (count ? 1 : 0)
      if (size > SYNC_BYTES || (isDm(letter) && this.dmTokens < 1)) break
      if (isDm(letter)) this.dmTokens -= 1
      count += 1
    }
    return this.outbox.splice(0, count)
  }

  // ------------------------------------------------------------ 웹소켓 보내기
  private turnField(): { turn?: string } {
    return this.turn === null ? {} : { turn: this.turn }
  }

  private keyField(): { key?: string } {
    const key = this.deps.key()
    return key ? { key } : {}
  }

  private put(socket: SocketLike, message: Record<string, unknown>): void {
    try {
      socket.send(JSON.stringify(message))
    } catch {
      // 닫히는 중 — 닫힘 사건이 갈래를 맡는다.
    }
  }

  private keepAlive(socket: SocketLike): void {
    this.later('ping', PING_MS, () => {
      if (this.socket !== socket) return
      if (this.pingAt !== null && this.heardAt < this.pingAt) {
        // 앞 ping 뒤로 아무것도 받지 못했다(pong 도) — FIN/RST 없이 끊긴 연결. 닫고 끊김 갈래로.
        this.onSocketClose(1006)
        return
      }
      this.pingAt = this.deps.now()
      this.put(socket, { t: 'ping' })
      this.keepAlive(socket)
    })
  }

  private scheduleFlush(): void {
    if (this.timers.has('flush') || !this.socket || !this.welcomed) return
    const wait = Math.max(0, this.lastSent + SEND_GAP_MS - this.deps.now())
    this.later('flush', wait, () => this.flush())
  }

  private flush(): void {
    this.clear('flush')
    const socket = this.socket
    if (!socket || !this.welcomed || !this.pending) return
    const patch = this.pending
    this.pending = null
    this.lastSent = this.deps.now()
    this.put(socket, { t: 'p', patch })
  }

  private restore(patch: Presence | null): void {
    if (patch) this.pending = { ...patch, ...(this.pending ?? {}) }
  }

  // ------------------------------------------------------------ 멈춤 · 알림
  /** 지금 통로를 모두 멈춘다 — 웹소켓을 닫고(닫힘 갈래는 타지 않음), 폴링 세션은 sendLeave 면 leave 를 보내고, 못 보낸 봉투 말은 lost 로 알린다. */
  private halt(sendLeave: boolean): void {
    this.run += 1
    for (const handle of this.timers.values()) this.deps.clearTimer(handle)
    this.timers.clear()
    this.dropSocket()
    const session = this.session
    this.session = null
    if (session && sendLeave) void this.post('leave', { session }, true)
    this.disconnected()
    const left = this.outbox
    this.outbox = []
    this.lose(left)
  }

  private dropSocket(): void {
    for (const name of ['open', 'welcome', 'ping', 'flush'] as const) this.clear(name)
    const socket = this.socket
    this.socket = null
    this.openedAt = null
    this.welcomed = false
    this.pingAt = null
    this.heardAt = Number.NEGATIVE_INFINITY
    if (!socket) return
    socket.onopen = null
    socket.onmessage = null
    socket.onclose = null
    socket.onerror = null
    try {
      socket.close(1000)
    } catch {
      // 이미 닫힘.
    }
  }

  private connectedNow(): void {
    if (this.state.connected) return
    this.set({ connected: true })
    for (const listener of [...this.connectionListeners]) this.call(listener, true)
  }

  private disconnected(): void {
    if (!this.state.connected) return
    this.set({ connected: false })
    for (const listener of [...this.connectionListeners]) this.call(listener, false)
  }

  private emitPeers(diff: PeerDiff): void {
    if (!diff.joined.length && !diff.updated.length && !diff.left.length) return
    for (const listener of [...this.peerListeners]) this.call(listener, diff)
  }

  private call<T>(listener: (value: T) => void, value: T): void {
    try {
      listener(value)
    } catch (error) {
      console.error('community listener failed', error)
    }
  }

  private set(patch: Partial<TransportState>): void {
    const next = { ...this.state, ...patch }
    if ((Object.keys(patch) as (keyof TransportState)[]).every((name) => Object.is(this.state[name], next[name]))) return
    this.state = next
    for (const listener of [...this.listeners]) listener()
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
}

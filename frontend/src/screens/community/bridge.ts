// Purpose: 게임 문서 ↔ 화면 다리 window.capaVillage(me · room · onHidden · activity · rename · status · features · store · now) — 화면이 게임 창(iframe)을 띄우기 전에 세우고, 커뮤니티 탭을 닫으면 바깥 틀이 걷는다.
// 게임은 부팅 때 window.parent.capaVillage 를 한 번 읽어 쥔다 — 그래서 다리 물건은 화면 수명 동안 하나이고, 통로(transport)에 일을 넘긴다.
// 게임이 부르는 것은 던지지 않는다(presence 실패 · 듣는 쪽 오류는 삼킨다). 게임 안 입력은 이 문서에 닿지 않아 activity() 를 모듈 창 입력 다리와
// 같은 사건(MODULE_INPUT_EVENT)으로 알린다 — 바깥 틀 로그인 늘리기가 사람 입력으로 센다. features() 는 통로의 기능 이름표(둘 다 아는 기능 ·
// 허브가 아는 게임 파일 이름)를 옮긴다 — 게임은 이어질 때마다 다시 읽고, 옛 바깥 틀(이 칸 없음)이면 기능이 없는 것으로 본다.
// store() 는 서버 저장(store.ts) — 부팅 때 한 번 읽고, 이 칸이 없거나 null 이면 게임이 이 브라우저에 저장한다. now() 는 서버 시각(없으면 null).
// 한 사람에게 가는 말은 room.send(k, to, body) → 번호 | null 과 room.onMessage(cb(items)) 다 — 듣는 쪽이 없는 동안 온 것은 여기서 HOLD_LIMIT 개 ·
// HOLD_MS 까지 담았다가 처음 듣는 쪽에 다음 차례에 한 번 준다. 남의 글은 콘솔에 적지 않는다(오류는 종류 이름만). room.prefs({blk, off}) 는 게임이
// 저장에서 읽은 막은 아이디 · 받지 않기다 — 통로가 쥐어 다음 join 부터 싣는다. 첫 join 은 게임 창이 서기 전이라 이 값이 실리지 않는다 — 지금 세션은
// 게임이 send 의 set · blk 로 맞춘다.
import { INPUT_FORWARD_GAP_MS } from '../internal_modules/ModuleWindows.tsx'
import { MODULE_INPUT_EVENT } from '../../state/moduleEvents.ts'
import { COMMUNITY_TAB } from './names.ts'
import type { VillageStore, VillageStoreBridge } from './store.ts'
import { errorName, type CommunityTransport, type Features, type Mail, type Peer, type PeerDiff, type Prefs, type Presence, type Status } from './transport.ts'

export type VillagePeer = Peer & { isMe: false }
export type VillageDiff = { joined: VillagePeer[]; updated: VillagePeer[]; left: VillagePeer[] }
export type VillageMe = { peer: string; by: string; name: string; sid: number; saveKey: string }

export type CapaVillage = {
  me(): VillageMe | null
  room: {
    presence(patch: Presence): void
    onPeers(listener: (diff: VillageDiff) => void): () => void
    onConnection(listener: (connected: boolean) => void): () => void
    send(k: string, to?: string | null, body?: Record<string, unknown> | null): number | null
    onMessage(listener: (items: Mail[]) => void): () => void
    prefs(next: Prefs): void
  }
  onHidden(listener: (hidden: boolean) => void): () => void
  activity(): void
  rename(): void
  status(): Status
  features(): Features
  /** 서버 저장 — 브라우저 저장 서버면 null. */
  store(): VillageStoreBridge | null
  /** 서버 시각(UTC 밀리초) — 받은 적이 없거나 브라우저 저장 서버면 null. */
  now(): number | null
}

/** 듣는 쪽이 없는 동안 담는 말 수 · 시간. */
export const HOLD_LIMIT = 32
export const HOLD_MS = 30_000

declare global {
  interface Window {
    capaVillage?: CapaVillage
  }
}

function othersOf(peers: readonly Peer[]): VillagePeer[] {
  return peers.map((peer) => ({ ...peer, presence: { ...peer.presence }, isMe: false }))
}

function villageDiff(diff: PeerDiff): VillageDiff {
  return { joined: othersOf(diff.joined), updated: othersOf(diff.updated), left: othersOf(diff.left) }
}

/** 통로가 던져도 게임에는 「아는 기능 없음」 으로. */
const NO_FEATURES: Features = { delta: false, dm: false, play: false, build: null }

function guarded<T>(listener: (value: T) => void): (value: T) => void {
  return (value) => {
    try {
      listener(value)
    } catch (error) {
      console.error('village listener failed', error)
    }
  }
}

export type VillageBridge = {
  bridge: CapaVillage
  /** 화면이 숨으면 참 · 보이면 거짓 — 바뀔 때만 게임에 알린다. */
  setHidden(hidden: boolean): void
}

export function createVillageBridge(options: {
  transport: CommunityTransport
  saveKey: () => string
  onRename: () => void
  store?: Pick<VillageStore, 'bridge' | 'serverNow'>
  target?: Window
  now?: () => number
}): VillageBridge {
  const { transport } = options
  const target = options.target ?? window
  // 단조 시계 — 벽시계를 맞춰도 입력 알림 쓰로틀이 멈추지 않게.
  const now = options.now ?? (() => performance.now())
  const hiddenListeners = new Set<(hidden: boolean) => void>()
  let hidden = false
  let lastActivity = Number.NEGATIVE_INFINITY
  const mailListeners = new Set<(items: Mail[]) => void>()
  let held: { at: number; item: Mail }[] = []
  transport.onMessage((items) => {
    if (mailListeners.size) {
      for (const listener of [...mailListeners]) listener(items)
      return
    }
    const at = now()
    held = [...held, ...items.map((item) => ({ at, item }))].slice(-HOLD_LIMIT)
  })
  const bridge: CapaVillage = {
    me: () => {
      const me = transport.getState().me
      return me ? { peer: me.peer, by: me.by, name: me.name, sid: me.sid, saveKey: options.saveKey() } : null
    },
    room: {
      presence: (patch) => {
        try {
          transport.presence(patch)
        } catch (error) {
          console.error('village presence failed', error)
        }
      },
      onPeers: (listener) => {
        const safe = guarded(listener)
        return transport.onPeers((diff) => safe(villageDiff(diff)))
      },
      onConnection: (listener) => transport.onConnection(guarded(listener)),
      send: (k, to, body) => {
        try {
          return transport.send(k, to, body)
        } catch (error) {
          console.error('village send failed', errorName(error))
          return null
        }
      },
      onMessage: (listener) => {
        const safe = (items: Mail[]) => {
          try {
            listener(items.map((item) => ({ ...item })))
          } catch (error) {
            console.error('village mail listener failed', errorName(error))
          }
        }
        mailListeners.add(safe)
        queueMicrotask(() => {
          if (!mailListeners.has(safe) || !held.length) return
          const fresh = held.filter((one) => now() - one.at <= HOLD_MS).map((one) => one.item)
          held = []
          if (fresh.length) safe(fresh)
        })
        return () => mailListeners.delete(safe)
      },
      prefs: (next) => transport.prefs(next),
    },
    onHidden: (listener) => {
      const safe = guarded(listener)
      hiddenListeners.add(safe)
      return () => hiddenListeners.delete(safe)
    },
    activity: () => {
      const at = now()
      if (at - lastActivity < INPUT_FORWARD_GAP_MS) return
      lastActivity = at
      target.dispatchEvent(new CustomEvent(MODULE_INPUT_EVENT, { detail: { module: COMMUNITY_TAB } }))
    },
    rename: () => options.onRename(),
    status: () => transport.getState().status,
    features: () => {
      try {
        return { ...transport.features() }
      } catch (error) {
        console.error('village features failed', error)
        return { ...NO_FEATURES }
      }
    },
    store: () => options.store?.bridge() ?? null,
    now: () => options.store?.serverNow() ?? null,
  }
  return {
    bridge,
    setHidden: (next) => {
      if (next === hidden) return
      hidden = next
      for (const listener of [...hiddenListeners]) listener(next)
    },
  }
}

/** 부모 문서에 다리를 세운다(게임 창을 띄우기 전). */
export function installVillageBridge(target: Window, bridge: CapaVillage): void {
  target.capaVillage = bridge
}

/** 다리를 걷는다 — 커뮤니티 탭을 닫으면 바깥 틀이 부른다. 물건을 주면 그 다리일 때만. */
export function dropVillageBridge(target: Window, bridge?: CapaVillage): void {
  if (bridge && target.capaVillage !== bridge) return
  delete target.capaVillage
}

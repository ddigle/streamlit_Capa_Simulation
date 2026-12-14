// Purpose: 커뮤니티 저장 열쇠 — saveKey(통합인증 켜짐은 /me 신원, 꺼짐은 이 브라우저 기기 열쇠의 SHA-256 앞 16자)와 사람별 아이디 저장(tbm.name.v1:<saveKey>).
// saveKey 는 허브 id 와 무관하다(재시작 · 배포를 넘어 같은 사람의 농장 · 아이디가 남는다). 공용 PC 에서 앞사람 아이디가 뜨지 않게 사람별로 가른다.
// 브라우저 저장소가 없거나 던지면 이 문서 메모리로 물러선다.
import type { Me } from '../../api/client.ts'

export const DEVICE_KEY = 'tbm.device.v1'
export const NAME_KEY_PREFIX = 'tbm.name.v1:'
/** 허브가 받는 기기 열쇠 꼴(허브 community_rules.device_key 와 같은 꼴 — 16~64자 [A-Za-z0-9_-]). */
const DEVICE_SHAPE = /^[A-Za-z0-9_-]{16,64}$/

type Store = Pick<Storage, 'getItem' | 'setItem'>

const memory = new Map<string, string>()
const memoryStore: Store = {
  getItem: (name) => memory.get(name) ?? null,
  setItem: (name, value) => {
    memory.set(name, value)
  },
}

function browserStore(): Store {
  try {
    return window.localStorage
  } catch {
    return memoryStore
  }
}

function read(store: Store, name: string): string | null {
  try {
    return store.getItem(name)
  } catch {
    return memoryStore.getItem(name)
  }
}

function write(store: Store, name: string, value: string): void {
  try {
    store.setItem(name, value)
  } catch {
    memoryStore.setItem(name, value)
  }
}

/** 이 브라우저의 기기 열쇠 — 없거나 꼴이 틀리면 무작위로 지어 둔다. */
export function deviceKey(store: Store = browserStore()): string {
  const held = read(store, DEVICE_KEY)
  if (held && DEVICE_SHAPE.test(held)) return held
  const made = crypto.randomUUID().replaceAll('-', '')
  write(store, DEVICE_KEY, made)
  return made
}

/** 글의 SHA-256 앞 16자(소문자 16진). */
export async function saveKeyOf(source: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(source))
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')
    .slice(0, 16)
}

export type Identity = {
  saveKey: string
  /** 허브에 실을 기기 열쇠 — 통합인증 켜짐(신원 있음)이면 null(허브가 문지기 신원을 쓴다). */
  deviceKey: string | null
}

/** /me 로 저장 열쇠를 짓는다 — 켜짐 · 신원 있음은 loginid, 그 밖은 기기 열쇠. */
export async function identityOf(me: Pick<Me, 'sso' | 'loginid'>, store: Store = browserStore()): Promise<Identity> {
  if (me.sso === 'on' && me.loginid) return { saveKey: await saveKeyOf(me.loginid), deviceKey: null }
  const key = deviceKey(store)
  return { saveKey: await saveKeyOf(key), deviceKey: key }
}

/** 그 사람의 저장된 아이디(없으면 null). */
export function savedName(saveKey: string, store: Store = browserStore()): string | null {
  const held = read(store, `${NAME_KEY_PREFIX}${saveKey}`)
  return held?.trim() ? held : null
}

export function saveName(saveKey: string, name: string, store: Store = browserStore()): void {
  write(store, `${NAME_KEY_PREFIX}${saveKey}`, name)
}

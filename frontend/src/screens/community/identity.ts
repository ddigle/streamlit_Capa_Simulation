// Purpose: 커뮤니티 저장 열쇠 — saveKey(통합인증 켜짐은 /me 신원, 꺼짐은 이 브라우저 기기 열쇠의 SHA-256 앞 16자)와 사람별 아이디 저장(tbm.name.v1:<saveKey>).
// boxKey 는 서버 저장의 브라우저 사본 자리 — 앞뒤 공백을 떼고 소문자로 접은 loginid 의 지문이라(서버 파일 열쇠와 같은 접기) 대소문자가 다르게 온 날에도 같다.
// saveKey 는 허브 id 와 무관하다(재시작 · 배포를 넘어 같은 사람의 농장 · 아이디가 남는다). 공용 PC 에서 앞사람 아이디가 뜨지 않게 사람별로 가른다.
// 브라우저 저장소가 없거나 던지면 이 문서 메모리로 물러선다. 보안 맥락(https)이 아니라 crypto.subtle · randomUUID 가 없으면
// 지문은 64비트 FNV-1a, 기기 열쇠는 getRandomValues 로 짓는다 — 한 배포 주소는 늘 같은 갈래라 같은 사람의 열쇠가 바뀌지 않는다.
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
  const made = [...crypto.getRandomValues(new Uint8Array(16))].map((byte) => byte.toString(16).padStart(2, '0')).join('')
  write(store, DEVICE_KEY, made)
  return made
}

/** 바이트의 64비트 FNV-1a(소문자 16진 16자) — crypto.subtle 이 없는 맥락의 지문. */
export function fnv64(bytes: Uint8Array): string {
  let hash = 0xcbf29ce484222325n
  for (const byte of bytes) {
    hash ^= BigInt(byte)
    hash = (hash * 0x100000001b3n) & 0xffffffffffffffffn
  }
  return hash.toString(16).padStart(16, '0')
}

/** 글의 SHA-256 앞 16자(소문자 16진). crypto.subtle 이 없거나 실패하면 FNV-1a 64비트. */
export async function saveKeyOf(source: string): Promise<string> {
  const bytes = new TextEncoder().encode(source)
  const subtle = globalThis.crypto?.subtle
  if (!subtle) return fnv64(bytes)
  let digest: ArrayBuffer
  try {
    digest = await subtle.digest('SHA-256', bytes)
  } catch {
    return fnv64(bytes)
  }
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')
    .slice(0, 16)
}

export type Identity = {
  saveKey: string
  /** 허브에 실을 기기 열쇠 — 통합인증 켜짐(신원 있음)이면 null(허브가 문지기 신원을 쓴다). */
  deviceKey: string | null
  /** 서버 저장의 브라우저 사본 자리(store.ts). 기기 열쇠로 들어가면 saveKey 와 같고 쓰지 않는다. */
  boxKey: string
}

/** /me 로 저장 열쇠를 짓는다 — 켜짐 · 신원 있음은 loginid, 그 밖은 기기 열쇠. */
export async function identityOf(me: Pick<Me, 'sso' | 'loginid'>, store: Store = browserStore()): Promise<Identity> {
  if (me.sso === 'on' && me.loginid) {
    return { saveKey: await saveKeyOf(me.loginid), deviceKey: null, boxKey: await saveKeyOf(me.loginid.trim().toLowerCase()) }
  }
  const key = deviceKey(store)
  const saveKey = await saveKeyOf(key)
  return { saveKey, deviceKey: key, boxKey: saveKey }
}

/** 그 사람의 저장된 아이디(없으면 null). */
export function savedName(saveKey: string, store: Store = browserStore()): string | null {
  const held = read(store, `${NAME_KEY_PREFIX}${saveKey}`)
  return held?.trim() ? held : null
}

export function saveName(saveKey: string, name: string, store: Store = browserStore()): void {
  write(store, `${NAME_KEY_PREFIX}${saveKey}`, name)
}

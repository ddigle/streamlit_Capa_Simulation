// Purpose: 주소 ↔ 화면 — 작은 라우터를 직접 짓는다(살려 두기 때문에 화면 하나만 그리는 라우터 라이브러리를 쓰지 않는다).
// 주소 낱말은 지금 앱 그대로다(links.gen.ts — 파이썬 표 capa_simulation/screen_links.py 에서 뽑음).
import {
  DROPPED_PARAMS,
  LINK_PARAMS,
  MODULE_ADDRESS,
  SCREENS,
  type LinkParamsOf,
  type LinkScreen,
  type ScreenId,
} from './links.gen.ts'
import { COMMUNITY_TAB } from '../screens/community/names.ts'

export type Screen = (typeof SCREENS)[number]

export type Route =
  | { kind: 'screen'; screen: ScreenId; params: Readonly<Record<string, string>> }
  | { kind: 'module'; moduleId: string; slug: string; address: string }
  // 커뮤니티 — 껍데기 목록 밖 바깥 틀 전용 화면(계약 0절 · 화면 표 links.gen.ts 에 없음).
  | { kind: 'community'; address: typeof COMMUNITY_TAB }
  | { kind: 'unknown'; address: string }

const BY_HREF: ReadonlyMap<string, Screen> = new Map(SCREENS.map((screen) => [screen.href, screen]))
const BY_ID: ReadonlyMap<string, Screen> = new Map(SCREENS.map((screen) => [screen.id, screen]))
const HOME = SCREENS.find((screen) => screen.default) ?? SCREENS[0]

export const HOME_SCREEN: ScreenId = HOME.id

export function screenOf(id: ScreenId): Screen {
  const found = BY_ID.get(id)
  if (!found) throw new Error(`모르는 화면: ${id}`)
  return found
}

function isLinkScreen(id: string): id is LinkScreen {
  return Object.hasOwn(LINK_PARAMS, id)
}

/** 그 화면이 받는 인자만 남긴다(지울 낱말 · 모르는 낱말은 버림). */
function linkParams(screen: ScreenId, search: URLSearchParams): Record<string, string> {
  if (!isLinkScreen(screen)) return {}
  const allowed: readonly string[] = LINK_PARAMS[screen]
  const kept: Record<string, string> = {}
  for (const name of allowed) {
    const value = search.get(name)
    if (value !== null) kept[name] = value
  }
  return kept
}

export function parseLocation(pathname: string, search: string): Route {
  const word = pathname.replace(/^\/+|\/+$/g, '')
  const query = new URLSearchParams(search)
  if (word === '') return { kind: 'screen', screen: HOME.id, params: linkParams(HOME.id, query) }
  const screen = BY_HREF.get(word)
  if (screen) return { kind: 'screen', screen: screen.id, params: linkParams(screen.id, query) }
  if (word === COMMUNITY_TAB) return { kind: 'community', address: COMMUNITY_TAB }
  const module = MODULE_ADDRESS.exec(word)
  if (module?.[1] && module[2]) return { kind: 'module', moduleId: module[1], slug: module[2], address: word }
  return { kind: 'unknown', address: word }
}

/** 화면 주소(타입 있는 인자만 받는다). */
export function hrefFor<S extends ScreenId>(
  screen: S,
  params?: S extends LinkScreen ? LinkParamsOf<S> : never,
): string {
  const base = screenOf(screen).path
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params ?? {})) {
    if (typeof value === 'string') query.set(name, value)
  }
  const text = query.toString()
  return text ? `${base}?${text}` : base
}

/** 주소에서 읽지 않고 지우는 낱말(테마 사본)을 뺀 질의. */
export function cleanSearch(search: string): string {
  const query = new URLSearchParams(search)
  for (const name of DROPPED_PARAMS) query.delete(name)
  const text = query.toString()
  return text ? `?${text}` : ''
}

/** 끝 빗금을 뗀 주소 경로(뿌리는 그대로) — 옛 즐겨찾기 `/static_capa/` 가 `/static_capa` 로 선다. 화면 안 상대 주소(입장 화면 영상 ·
 *  지금 intro_overlay 의 `app/static/intro/…`)가 빗금 밑(`/static_capa/app/static/…` — 404)으로 풀리지 않게 그리기 전에 뗀다(main.tsx). */
export function trimmedPath(pathname: string): string {
  if (pathname.length <= 1) return pathname
  return pathname.replace(/\/+$/, '') || '/'
}

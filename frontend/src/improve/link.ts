// Purpose: 카드 목록 줄 ↔ 개선 지도 주소 — 목록 줄 → 지도(층 · 카드), 지도 가장자리 → 목록(번호 찾기). 짓는 쪽이 짓고 받는 쪽이 읽은 뒤 주소에서 걷는다. 낱말은 링크 낱말 표(links.gen LINK_PARAMS).
// 분류는 쉼표로 잇는 한 낱말이다(주소 한 칸 — 창구 질의는 되풀이 꼴, query.ts). 꼴이 틀린 칸은 칸째 버린다.
import { LINK_PARAMS } from '../router/links.gen.ts'
import { hrefFor } from '../router/router.ts'
import { dayIndex, type DayRange } from '../ui/stlike/dateRange.ts'
import { catWord, NO_CATEGORY } from './query.ts'

export type MapLink = { floor: string | null; card: number | null; range: DayRange | null; cats: (number | null)[] }
/** 개선 지도 가장자리(도면 밖 카드) → 카드 목록 — 그 번호로 찾은 꼴 · 지도가 보던 층 · 범위. */
export type CardsLink = { find: number; floor: string | null; range: DayRange | null }

const SCREEN = 'improve_map'
const CARDS_SCREEN = 'improve_cards'
const FLOOR = /^C\d-\d+F$/
const NUMBER = /^[1-9]\d{0,5}$/
/** 카드 번호 · 분류 id 상한(서버 improve_store.NUMBER_MAX). */
const NUMBER_MAX = 999_999

function numberOf(word: string): number | null {
  if (!NUMBER.test(word)) return null
  const value = Number(word)
  return value >= 1 && value <= NUMBER_MAX ? value : null
}

/** 목록 줄 → 개선 지도 주소(hrefFor('improve_map', …)). 범위는 양 끝이 다 있을 때만, 분류는 쉼표로 잇는다(none 포함). */
export function mapHref(link: MapLink): string {
  const params: { floor?: string; card?: string; from?: string; to?: string; cats?: string } = {}
  if (link.floor) params.floor = link.floor
  if (link.card !== null) params.card = String(link.card)
  if (link.range?.start && link.range.end) {
    params.from = link.range.start
    params.to = link.range.end
  }
  if (link.cats.length) params.cats = link.cats.map(catWord).join(',')
  return hrefFor(SCREEN, params)
}

function readCats(word: string | null): (number | null)[] | null {
  if (word === null || word === '') return null
  const cats: (number | null)[] = []
  for (const part of word.split(',')) {
    const cat = part === NO_CATEGORY ? null : numberOf(part)
    if (cat === null && part !== NO_CATEGORY) return null
    if (!cats.includes(cat)) cats.push(cat)
  }
  return cats
}

function readRange(from: string | null, to: string | null): DayRange | null {
  const start = dayIndex(from)
  const end = dayIndex(to)
  if (start === null || end === null || start > end) return null
  return { start: from, end: to }
}

/** 주소 질의 → 넘어온 값(꼴이 틀린 칸은 버림 — 층 /^C\d-\d+F$/, 카드 1 ~ 999999 정수, 날짜 YYYY-MM-DD, from ≤ to).
 *  쓸 칸이 하나도 없으면 null. */
export function readMapLink(search: string): MapLink | null {
  const query = new URLSearchParams(search)
  const floorWord = query.get('floor')
  const floor = floorWord !== null && FLOOR.test(floorWord) ? floorWord : null
  const cardWord = query.get('card')
  const card = cardWord === null ? null : numberOf(cardWord)
  const range = readRange(query.get('from'), query.get('to'))
  const cats = readCats(query.get('cats'))
  if (floor === null && card === null && range === null && cats === null) return null
  return { floor, card, range, cats: cats ?? [] }
}

/** 읽은 뒤 주소에서 다섯 낱말을 걷는다(history.replaceState — Space 현황 index.tsx 꼴). 개선 지도 주소일 때만 — 숨은 탭이 남의 주소
 *  낱말(from · floor 는 다른 화면도 씀)을 걷지 않게. */
export function dropMapLink(): void {
  dropWords(SCREEN)
}

/** 지도 가장자리 → 카드 목록 주소(hrefFor('improve_cards', …)). 층은 있을 때만, 범위는 양 끝이 다 있을 때만. */
export function cardsHref(link: CardsLink): string {
  const params: { find: string; floor?: string; from?: string; to?: string } = { find: String(link.find) }
  if (link.floor) params.floor = link.floor
  if (link.range?.start && link.range.end) {
    params.from = link.range.start
    params.to = link.range.end
  }
  return hrefFor(CARDS_SCREEN, params)
}

/** 카드 목록 주소 질의 → 넘어온 값. 번호(1 ~ 999999 정수)가 없거나 틀리면 null, 층 · 범위는 꼴이 틀리면 칸째 버린다. */
export function readCardsLink(search: string): CardsLink | null {
  const query = new URLSearchParams(search)
  const findWord = query.get('find')
  const find = findWord === null ? null : numberOf(findWord)
  if (find === null) return null
  const floorWord = query.get('floor')
  const floor = floorWord !== null && FLOOR.test(floorWord) ? floorWord : null
  return { find, floor, range: readRange(query.get('from'), query.get('to')) }
}

/** 읽은 뒤 카드 목록 주소에서 네 낱말을 걷는다 — 카드 목록 주소일 때만(dropMapLink 꼴). */
export function dropCardsLink(): void {
  dropWords(CARDS_SCREEN)
}

function dropWords(screen: typeof SCREEN | typeof CARDS_SCREEN): void {
  const url = new URL(window.location.href)
  if (url.pathname !== hrefFor(screen)) return
  let dropped = false
  for (const name of LINK_PARAMS[screen]) {
    if (!url.searchParams.has(name)) continue
    url.searchParams.delete(name)
    dropped = true
  }
  if (dropped) window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}${url.hash}`)
}

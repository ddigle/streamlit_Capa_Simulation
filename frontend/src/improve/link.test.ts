// Purpose: 시험 — 카드 목록 → 개선 지도 주소를 짓고 읽고 걷는지, 꼴이 틀린 칸은 칸째 버리는지 본다.
import { afterEach, describe, expect, it } from 'vitest'
import { LINK_PARAMS } from '../router/links.gen.ts'
import { hrefFor } from '../router/router.ts'
import { dropMapLink, mapHref, readMapLink } from './link.ts'

afterEach(() => window.history.replaceState(null, '', '/'))

describe('지도 주소 짓기', () => {
  it('층 · 카드 · 범위 · 분류(쉼표 · none)를 싣는다', () => {
    const href = mapHref({ floor: 'C1-2F', card: 12, range: { start: '2026-01-01', end: '2026-01-31' }, cats: [3, null] })
    const url = new URL(href, 'http://demo.invalid')
    expect(url.pathname).toBe(hrefFor('improve_map'))
    expect(Object.fromEntries(url.searchParams)).toEqual({ floor: 'C1-2F', card: '12', from: '2026-01-01', to: '2026-01-31', cats: '3,none' })
  })

  it('범위는 양 끝이 다 있을 때만 싣고, 빈 값은 칸을 싣지 않는다', () => {
    expect(mapHref({ floor: null, card: null, range: { start: '2026-01-01', end: null }, cats: [] })).toBe(hrefFor('improve_map'))
  })

  it('지은 주소를 읽으면 같은 값이다', () => {
    const link = { floor: 'C3-10F', card: 999_999, range: { start: '2026-02-01', end: '2026-02-01' }, cats: [null, 5] }
    expect(readMapLink(new URL(mapHref(link), 'http://demo.invalid').search)).toEqual(link)
  })
})

describe('지도 주소 읽기', () => {
  it('꼴이 틀린 칸은 칸째 버리고 남은 칸만 읽는다', () => {
    expect(readMapLink('?floor=C1-2&card=7')).toEqual({ floor: null, card: 7, range: null, cats: [] })
    expect(readMapLink('?floor=C1-2F&card=0')).toEqual({ floor: 'C1-2F', card: null, range: null, cats: [] })
    expect(readMapLink('?floor=C1-2F&card=1000000')?.card).toBeNull()
    expect(readMapLink('?floor=C1-2F&card=07')?.card).toBeNull()
    expect(readMapLink('?floor=C1-2F&from=2026-02-02&to=2026-02-01')?.range).toBeNull()
    expect(readMapLink('?floor=C1-2F&from=2026-02-30&to=2026-03-01')?.range).toBeNull()
    expect(readMapLink('?floor=C1-2F&from=2026-02-01')?.range).toBeNull()
  })

  it('분류는 틀린 토큰이 하나라도 있으면 칸째 버리고, 겹침은 걷는다', () => {
    expect(readMapLink('?cats=1,x')).toBeNull()
    expect(readMapLink('?card=3&cats=1,x')?.cats).toEqual([])
    expect(readMapLink('?cats=2,none,2,none')?.cats).toEqual([2, null])
  })

  it('쓸 칸이 하나도 없으면 null 이다', () => {
    expect(readMapLink('')).toBeNull()
    expect(readMapLink('?tab=1&floor=')).toBeNull()
  })
})

describe('읽은 뒤 걷기', () => {
  it('개선 지도 주소에서 다섯 낱말만 걷고 나머지와 history.state 는 둔다', () => {
    const state = { demo: 1 }
    window.history.replaceState(state, '', `${hrefFor('improve_map')}?floor=C1-2F&card=3&from=2026-01-01&to=2026-01-02&cats=1&tab=x#h`)
    dropMapLink()
    expect(window.location.pathname).toBe(hrefFor('improve_map'))
    expect(window.location.search).toBe('?tab=x')
    expect(window.location.hash).toBe('#h')
    expect(window.history.state).toEqual(state)
    expect([...LINK_PARAMS.improve_map]).toEqual(['floor', 'card', 'from', 'to', 'cats'])
  })

  it('다른 화면 주소의 같은 낱말은 걷지 않는다', () => {
    window.history.replaceState(null, '', '/static_capa?from=2026-01-01&floor=C1-2F')
    dropMapLink()
    expect(window.location.search).toBe('?from=2026-01-01&floor=C1-2F')
  })
})

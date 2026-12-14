// Purpose: 시험 — 주소 풀기.
import { describe, expect, it } from 'vitest'
import { cleanSearch, hrefFor, HOME_SCREEN, parseLocation } from './router.ts'

describe('주소 풀기', () => {
  it('지금 앱 주소 낱말을 그대로 푼다', () => {
    expect(parseLocation('/', '')).toEqual({ kind: 'screen', screen: HOME_SCREEN, params: {} })
    expect(parseLocation('/static_capa', '')).toMatchObject({ kind: 'screen', screen: 'static_capa' })
    expect(parseLocation('/dynamic_capa/', '')).toMatchObject({ kind: 'screen', screen: 'reference_integrity' })
    expect(parseLocation('/mod-demo_tool-first_page', '')).toEqual({
      kind: 'module',
      moduleId: 'demo_tool',
      slug: 'first_page',
      address: 'mod-demo_tool-first_page',
    })
    expect(parseLocation('/reference_integrity', '')).toEqual({ kind: 'unknown', address: 'reference_integrity' })
  })

  it('커뮤니티 주소는 껍데기 목록 밖 바깥 틀 화면 꼴(질의 · 끝 빗금은 떼고, 비슷한 낱말은 모르는 주소)', () => {
    expect(parseLocation('/community', '')).toEqual({ kind: 'community', address: 'community' })
    expect(parseLocation('/community/', '?x=1')).toEqual({ kind: 'community', address: 'community' })
    expect(parseLocation('/communityx', '')).toEqual({ kind: 'unknown', address: 'communityx' })
    expect(parseLocation('/village.html', '')).toMatchObject({ kind: 'unknown' })
  })

  it('그 화면이 받는 인자만 남기고 테마 사본은 버린다', () => {
    const route = parseLocation('/space_status', '?layer=short&proc=W%2FB&theme=Dark&process=X')
    expect(route).toEqual({ kind: 'screen', screen: 'space_status', params: { layer: 'short', proc: 'W/B' } })
    expect(cleanSearch('?process=A&theme=Dark')).toBe('?process=A')
    expect(cleanSearch('?theme=Light')).toBe('')
  })

  it('타입 있는 링크 함수가 지금 주소 꼴을 짓는다', () => {
    expect(hrefFor('process_capa_detail', { process: 'W/B', month: '202612' })).toBe(
      '/process_capa_detail?process=W%2FB&month=202612',
    )
    expect(hrefFor('home')).toBe('/')
  })
})

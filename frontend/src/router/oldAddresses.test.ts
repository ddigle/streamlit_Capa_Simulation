// Purpose: 옛 화면 주소(지금 Streamlit 앱의 즐겨찾기 · 메일 속 링크 · 가이드 링크)가 새 라우터에서 같은 화면 · 같은 인자로 서는지 걷는다(장부 L8).
// 지금 앱 주소는 `st.navigation` url_path(`/<화면 낱말>` — HOME 은 뿌리)이고 `?page=` 꼴은 없다. 새 라우터는 같은 낱말 표(links.gen.ts —
// screen_links.py)를 쓰므로 옛 주소 = 새 주소다(옮김 표 없음). 첫 배포(deploy/202609151052)에만 있던 두 주소(capacity_standards ·
// process_securement)는 지금 앱에서도 「없는 화면 주소」(HOME + 알림)이고 새 라우터도 같다.
import { describe, expect, it } from 'vitest'
import { DROPPED_PARAMS, LINK_PARAMS, SCREENS } from './links.gen.ts'
import { cleanSearch, HOME_SCREEN, parseLocation, trimmedPath } from './router.ts'

describe('옛 화면 주소 걷기', () => {
  it('지금 앱의 화면 주소마다 같은 화면에 선다 — 끝 빗금 · 대문자 아닌 그대로', () => {
    for (const screen of SCREENS) {
      for (const path of [screen.path, `${screen.path}/`.replace('//', '/')]) {
        const route = parseLocation(path, '')
        expect({ path, ...route }).toMatchObject({ path, kind: 'screen', screen: screen.id })
      }
      // HOME 은 뿌리 말고도 화면 낱말(`/home`)로 선다.
      expect({ href: screen.href, ...parseLocation(`/${screen.href}`, '') }).toMatchObject({ kind: 'screen', screen: screen.id })
    }
  })

  it('끝 빗금 주소는 그리기 전에 빗금을 뗀다(뿌리는 그대로)', () => {
    expect(trimmedPath('/static_capa/')).toBe('/static_capa')
    expect(trimmedPath('/static_capa//')).toBe('/static_capa')
    expect(trimmedPath('/static_capa')).toBe('/static_capa')
    expect(trimmedPath('/')).toBe('/')
    expect(trimmedPath('//')).toBe('/')
  })

  it('화면 사이 링크 인자는 그대로 받고(질의 그대로) 모르는 낱말은 화면이 읽지 않는다', () => {
    for (const [screen, names] of Object.entries(LINK_PARAMS)) {
      const path = SCREENS.find((item) => item.id === screen)?.path ?? ''
      const query = new URLSearchParams(names.map((name, index) => [name, `v${index}`]))
      query.set('embed', 'true')
      const route = parseLocation(path, `?${query.toString()}`)
      expect(route.kind).toBe('screen')
      if (route.kind !== 'screen') continue
      expect(route.params).toEqual(Object.fromEntries(names.map((name, index) => [name, `v${index}`])))
    }
  })

  it('테마 사본 낱말만 주소에서 지운다 — 나머지 질의는 주소창에 그대로', () => {
    expect(DROPPED_PARAMS).toEqual(['theme'])
    expect(cleanSearch('?process=Mold&theme=Dark&month=2026-12')).toBe('?process=Mold&month=2026-12')
  })

  it('모듈 화면 주소는 그 모듈 탭으로 선다', () => {
    expect(parseLocation('/mod-demo_tool-first_page', '')).toMatchObject({ kind: 'module', moduleId: 'demo_tool', slug: 'first_page' })
  })

  it('첫 배포에만 있던 두 주소는 지금 앱처럼 없는 화면 주소(HOME + 알림)', () => {
    for (const word of ['capacity_standards', 'process_securement']) {
      expect(parseLocation(`/${word}`, '')).toEqual({ kind: 'unknown', address: word })
    }
    expect(HOME_SCREEN).toBe('home')
  })
})

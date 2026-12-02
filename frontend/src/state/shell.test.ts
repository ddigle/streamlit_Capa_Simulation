// Purpose: 시험 — 화면 탭 규칙.
import { describe, expect, it } from 'vitest'
import { HOME_SCREEN } from '../router/router.ts'
import { createShellStore, MAX_TABS } from './shell.ts'

describe('화면 탭 규칙', () => {
  // 지금 앱 page_tabs_state.closed 와 같은 표 — (탭들, 지금 탭, 닫을 탭) → 옮겨 갈 탭.
  it.each([
    [['a', 'b', 'c'], 'b', 'b', 'c'],
    [['a', 'b', 'c'], 'c', 'c', 'b'],
    [['a', 'b', 'c'], 'a', 'a', 'b'],
    [['a', 'b', 'c'], 'a', 'b', 'a'],
  ])('지금 탭을 닫으면 오른쪽 이웃, 없으면 왼쪽 이웃 — %j 지금 %s 닫기 %s → %s', (opened, active, closing, expected) => {
    const store = createShellStore(HOME_SCREEN)
    for (const key of opened) store.getState().open(key)
    store.getState().open(active)
    store.getState().close(closing)
    expect(store.getState().active).toBe(expected)
  })

  it('HOME 은 고정으로 시작하고 닫히지 않는다', () => {
    const store = createShellStore('static_capa')
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'static_capa'])
    store.getState().close(HOME_SCREEN)
    expect(store.getState().tabs).toContain(HOME_SCREEN)
  })

  it('상한을 넘는 새 화면은 열지 않고 아무것도 바꾸지 않는다', () => {
    const store = createShellStore(HOME_SCREEN)
    for (let index = 1; index < MAX_TABS; index += 1) expect(store.getState().open(`screen_${index}`)).toBe(true)
    const before = store.getState()
    expect(store.getState().open('one_more')).toBe(false)
    expect(store.getState().tabs).toBe(before.tabs)
    expect(store.getState().active).toBe(before.active)
    expect(store.getState().refused).toBe('one_more')
    expect(store.getState().open('screen_3')).toBe(true)
  })

  it('고정하지 않은 탭만 옮기고 고정 묶음 앞으로는 가지 못한다', () => {
    const store = createShellStore('a')
    store.getState().open('b')
    store.getState().open('c')
    expect(store.getState().move('c', 1)).toBe(1)
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'c', 'a', 'b'])
    expect(store.getState().move('b', 0)).toBe(1)
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'b', 'c', 'a'])
    expect(store.getState().move(HOME_SCREEN, 3)).toBeNull()
    expect(store.getState().move('a', 99)).toBe(3)
    store.getState().togglePin('a')
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'a', 'b', 'c'])
    expect(store.getState().move('c', 0)).toBe(2)
  })

  it('지금 탭을 닫으면 이웃 탭이 지금 탭이 되고 마지막 탭은 닫지 않는다', () => {
    const store = createShellStore('static_capa')
    store.getState().open('voc')
    store.getState().close('voc')
    expect(store.getState().active).toBe('static_capa')
    store.getState().togglePin(HOME_SCREEN)
    store.getState().close('static_capa')
    expect(store.getState().tabs).toEqual([HOME_SCREEN])
    store.getState().close(HOME_SCREEN)
    expect(store.getState().tabs).toEqual([HOME_SCREEN])
  })
})

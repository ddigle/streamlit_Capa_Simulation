import { describe, expect, it } from 'vitest'
import { HOME_SCREEN } from '../router/router.ts'
import { createShellStore, MAX_TABS } from './shell.ts'

describe('화면 탭 규칙', () => {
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
    expect(store.getState().open('screen_3')).toBe(true)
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

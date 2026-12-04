// Purpose: 시험 — 화면 링크는 옮기기 전에 탭 상한을 본다(지금 page_tabs — 상한이면 TAB-01 만, 주소를 쌓지 않음 · HOME 칸 → 공정 Capa 상세).
import { afterEach, describe, expect, it } from 'vitest'
import { createShellStore, MAX_TABS } from '../state/shell.ts'
import { mayOpen, navigateTo, setTabGate } from './navigate.ts'

let release: (() => void) | null = null
afterEach(() => {
  release?.()
  release = null
  window.history.replaceState(null, '', '/')
})

function gateOn(store: ReturnType<typeof createShellStore>) {
  release = setTabGate((key) => {
    const state = store.getState()
    if (state.tabs.includes(key) || state.tabs.length < MAX_TABS) return true
    return state.open(key)
  })
}

describe('탭 상한 문', () => {
  it('상한이면 거짓 · refused 를 적고(TAB-01) 브라우저 기록을 쌓지 않는다', () => {
    const store = createShellStore('home')
    for (let index = 1; index < MAX_TABS; index += 1) store.getState().open(`screen_${index}`)
    gateOn(store)
    const before = window.history.length
    expect(mayOpen('process_capa_detail')).toBe(false)
    expect(store.getState().refused).toBe('process_capa_detail')
    navigateTo('process_capa_detail')
    expect(window.history.length).toBe(before)
    expect(window.location.pathname).toBe('/')
  })

  it('이미 연 탭 · 자리가 있으면 참 — 문이 없으면(바깥 틀 밖) 늘 참', () => {
    expect(mayOpen('process_capa_detail')).toBe(true)
    const store = createShellStore('home')
    gateOn(store)
    expect(mayOpen('process_capa_detail')).toBe(true)
    expect(store.getState().refused).toBeNull()
  })
})

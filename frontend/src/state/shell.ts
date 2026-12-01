// 바깥 틀 전역 상태 — 열린 화면 탭 · 고정 · 지금 탭. 지금 앱 규칙 그대로(page_tabs_state.py):
// HOME 은 고정으로 시작 · 고정 탭은 왼쪽에 모이고 닫기가 없음 · 마지막 탭은 닫지 않음 · 상한 10 은 옮기기 전에 막는다.
// 탭 목록은 메모리에만 둔다 — 새로고침하면 HOME 과 주소의 화면만 남는다(받은 답 2026-10-24 · 10-26).
import { createStore, useStore } from 'zustand'
import { HOME_SCREEN } from '../router/router.ts'

export const MAX_TABS = 10

/** 탭 열쇠 — 코어 화면은 화면 id, 모듈 화면은 주소 낱말(mod-<id>-<slug>). */
export type TabKey = string

export type ShellState = {
  tabs: readonly TabKey[]
  pinned: readonly TabKey[]
  active: TabKey
  /** 열거나 고른다. 상한에 걸려 못 열면 거짓(아무것도 바꾸지 않음). */
  open: (key: TabKey) => boolean
  /** 닫는다. 고정 탭 · 마지막 탭은 닫지 않는다. 지금 탭을 닫으면 이웃 탭이 지금 탭이 된다. */
  close: (key: TabKey) => void
  togglePin: (key: TabKey) => void
}

function arranged(tabs: readonly TabKey[], pinned: readonly TabKey[]): TabKey[] {
  return [...tabs.filter((key) => pinned.includes(key)), ...tabs.filter((key) => !pinned.includes(key))]
}

export function createShellStore(first: TabKey) {
  const startTabs = first === HOME_SCREEN ? [HOME_SCREEN] : [HOME_SCREEN, first]
  return createStore<ShellState>()((set, get) => ({
    tabs: startTabs,
    pinned: [HOME_SCREEN],
    active: first,
    open: (key) => {
      const state = get()
      if (state.tabs.includes(key)) {
        if (state.active !== key) set({ active: key })
        return true
      }
      if (state.tabs.length >= MAX_TABS) return false
      set({ tabs: [...state.tabs, key], active: key })
      return true
    },
    close: (key) => {
      const state = get()
      const index = state.tabs.indexOf(key)
      if (index < 0 || state.pinned.includes(key) || state.tabs.length <= 1) return
      const tabs = state.tabs.filter((item) => item !== key)
      const active = state.active === key ? (tabs[Math.max(0, index - 1)] ?? HOME_SCREEN) : state.active
      set({ tabs, active })
    },
    togglePin: (key) => {
      const state = get()
      if (!state.tabs.includes(key)) return
      const pinned = state.pinned.includes(key)
        ? state.pinned.filter((item) => item !== key)
        : [...state.pinned, key]
      set({ pinned, tabs: arranged(state.tabs, pinned) })
    },
  }))
}

export type ShellStore = ReturnType<typeof createShellStore>

export function useShell<T>(store: ShellStore, pick: (state: ShellState) => T): T {
  return useStore(store, pick)
}

// Purpose: 바깥 틀 전역 상태 — 열린 화면 탭 · 고정 · 지금 탭.
// 지금 앱 규칙 그대로(page_tabs_state.py):
// HOME 은 고정으로 시작 · 고정 탭은 왼쪽에 모이고 닫기가 없음 · 마지막 탭은 닫지 않음 · 상한 10 은 옮기기 전에 막는다.
// 고정하지 않은 탭만 끌어서(키보드 Ctrl+Shift+←/→) 차례를 바꾸고, 고정 묶음 앞으로 가지 못한다.
// 탭 목록은 메모리에만 둔다 — 새로고침하면 HOME 과 주소의 화면만 남는다(받은 답 2026-10-24 · 10-26).
// 탭마다 마지막으로 본 차례도 메모리에 — 상한 알림이 닫을 후보(가장 오래 안 본 탭)를 짚는다(개편 shell-01 · tab-limit (가)).
import { createStore, useStore } from 'zustand'
import { HOME_SCREEN } from '../router/router.ts'

export const MAX_TABS = 10

/** 탭 열쇠 — 코어 화면은 화면 id, 모듈 화면은 주소 낱말(mod-<id>-<slug>). */
export type TabKey = string

export type ShellState = {
  tabs: readonly TabKey[]
  pinned: readonly TabKey[]
  active: TabKey
  /** 상한에 걸려 열지 못한 화면(탭 줄이 알림 한 줄을 띄운다). */
  refused: TabKey | null
  /** 탭마다 마지막으로 지금 탭이 된 차례(클수록 최근, 한 번도 안 본 탭은 없음 = 0). 지금 탭이 바뀔 때만 오른다(메모리만). */
  seen: Readonly<Record<TabKey, number>>
  /** 열거나 고른다. 상한에 걸려 못 열면 거짓(목록은 그대로 두고 refused 만 적음). */
  open: (key: TabKey) => boolean
  /** 닫는다. 고정 탭 · 마지막 탭은 닫지 않는다. 지금 탭을 닫으면 오른쪽(없으면 왼쪽) 이웃이 지금 탭. */
  close: (key: TabKey) => void
  /** 여럿을 한 번에 닫는다(탭 메뉴 「다른 탭 모두 닫기」 · 「모두 닫기」 — 개편 shell-03). 고정 탭은 남고, 다 닫히면 지금 탭 하나를
   *  남긴다(마지막 탭은 닫지 않음). 지금 탭이 닫히면 `keep`(누른 탭 — 남으면), 없으면 옛 자리 왼쪽에 남은 탭(없으면 첫 탭)이 지금 탭. */
  closeMany: (keys: readonly TabKey[], keep?: TabKey | null) => void
  togglePin: (key: TabKey) => void
  /** 고정하지 않은 탭을 보이는 차례 `index`(0부터)로 옮긴다 — 고정 묶음 안으로는 못 간다. */
  move: (key: TabKey, index: number) => number | null
  clearRefused: () => void
}

export function arranged(tabs: readonly TabKey[], pinned: readonly TabKey[]): TabKey[] {
  return [...tabs.filter((key) => pinned.includes(key)), ...tabs.filter((key) => !pinned.includes(key))]
}

/** 옮길 수 있는 차례로 끼운 자리(고정 묶음 뒤 ~ 끝). 고정 탭 · 없는 탭이면 null. */
export function movedIndex(
  tabs: readonly TabKey[],
  pinned: readonly TabKey[],
  key: TabKey,
  index: number,
): number | null {
  if (pinned.includes(key) || !tabs.includes(key)) return null
  const first = tabs.filter((item) => pinned.includes(item)).length
  return Math.min(Math.max(index, first), tabs.length - 1)
}

/** 본 차례에 `key` 를 가장 최근으로 적는다(닫힌 탭은 `tabs` 밖이라 걷는다). */
function viewed(seen: Readonly<Record<TabKey, number>>, key: TabKey, tabs: readonly TabKey[]): Record<TabKey, number> {
  const next: Record<TabKey, number> = {}
  let top = 0
  for (const item of tabs) {
    const at = seen[item]
    if (at === undefined) continue
    next[item] = at
    top = Math.max(top, at)
  }
  for (const at of Object.values(seen)) top = Math.max(top, at)
  next[key] = top + 1
  return next
}

/** 탭 상한에서 닫을 후보(개편 shell-01 · tab-limit (가)) — 고정 · 지금 탭 · 주황 점(저장 · 적용하지 않은 것 — `marked`) 탭을 뺀 가장
 *  오래 안 본 탭(같으면 왼쪽). 모두 빠지면 null — 알림은 지금 글 그대로. */
export function limitPick(state: Pick<ShellState, 'tabs' | 'pinned' | 'active' | 'seen'>, marked: (key: TabKey) => boolean): TabKey | null {
  let pick: TabKey | null = null
  let oldest = Infinity
  for (const key of state.tabs) {
    if (state.pinned.includes(key) || key === state.active || marked(key)) continue
    const at = state.seen[key] ?? 0
    if (at < oldest) {
      pick = key
      oldest = at
    }
  }
  return pick
}

export function createShellStore(first: TabKey) {
  const startTabs = first === HOME_SCREEN ? [HOME_SCREEN] : [HOME_SCREEN, first]
  return createStore<ShellState>()((set, get) => ({
    tabs: startTabs,
    pinned: [HOME_SCREEN],
    active: first,
    refused: null,
    seen: { [first]: 1 },
    open: (key) => {
      const state = get()
      if (state.tabs.includes(key)) {
        if (state.active !== key) set({ active: key, seen: viewed(state.seen, key, state.tabs) })
        return true
      }
      if (state.tabs.length >= MAX_TABS) {
        set({ refused: key })
        return false
      }
      const tabs = [...state.tabs, key]
      set({ tabs, active: key, refused: null, seen: viewed(state.seen, key, tabs) })
      return true
    },
    close: (key) => {
      const state = get()
      const index = state.tabs.indexOf(key)
      if (index < 0 || state.pinned.includes(key) || state.tabs.length <= 1) return
      const tabs = state.tabs.filter((item) => item !== key)
      // 지금 탭을 닫으면 오른쪽 이웃, 없으면 왼쪽 이웃(지금 앱 page_tabs_state.closed — rest[min(index, len-1)]).
      const active = state.active === key ? (tabs[Math.min(index, tabs.length - 1)] ?? HOME_SCREEN) : state.active
      // 닫은 탭의 본 차례는 걷고, 지금 탭이 바뀌었으면 새 지금 탭을 가장 최근으로 적는다.
      const seen =
        active !== state.active
          ? viewed(state.seen, active, tabs)
          : Object.fromEntries(tabs.flatMap((item) => (item in state.seen ? [[item, state.seen[item] ?? 0]] : [])))
      set({ tabs, active, seen })
    },
    closeMany: (keys, keep = null) => {
      const state = get()
      const closing = new Set(keys.filter((key) => state.tabs.includes(key) && !state.pinned.includes(key)))
      if (!closing.size) return
      let tabs = state.tabs.filter((key) => !closing.has(key))
      if (!tabs.length) tabs = [state.active]
      let active = state.active
      if (!tabs.includes(active)) {
        const at = state.tabs.indexOf(active)
        const left = state.tabs.slice(0, at).filter((key) => tabs.includes(key))
        active = keep !== null && tabs.includes(keep) ? keep : (left.at(-1) ?? tabs[0] ?? HOME_SCREEN)
      }
      const seen =
        active !== state.active
          ? viewed(state.seen, active, tabs)
          : Object.fromEntries(tabs.flatMap((item) => (item in state.seen ? [[item, state.seen[item] ?? 0]] : [])))
      set({ tabs, active, seen })
    },
    togglePin: (key) => {
      const state = get()
      if (!state.tabs.includes(key)) return
      const pinned = state.pinned.includes(key)
        ? state.pinned.filter((item) => item !== key)
        : [...state.pinned, key]
      set({ pinned, tabs: arranged(state.tabs, pinned) })
    },
    move: (key, index) => {
      const state = get()
      const target = movedIndex(state.tabs, state.pinned, key, index)
      if (target === null) return null
      const rest = state.tabs.filter((item) => item !== key)
      const tabs = [...rest.slice(0, target), key, ...rest.slice(target)]
      if (tabs.join('\u0000') !== state.tabs.join('\u0000')) set({ tabs })
      return target
    },
    clearRefused: () => set({ refused: null }),
  }))
}

export type ShellStore = ReturnType<typeof createShellStore>

export function useShell<T>(store: ShellStore, pick: (state: ShellState) => T): T {
  return useStore(store, pick)
}

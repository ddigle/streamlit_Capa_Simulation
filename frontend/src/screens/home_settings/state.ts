// Purpose: 「HOME 설정」 팝업 열림 · 안쪽 탭 — 브라우저 값(지금 세션 `home_open_dialog` · `home_settings_tab`).
// 닫았다 다시 열면 그 탭으로
// 선다(지금 `stateful_tabs`). 주요 Case 미지정 칩(HOME 보기 갈래)이 `openHomeSettings(CASES_TAB, case)` 로 `비교 · 주요 Case` 탭을
// 열고 그 Case 칸을 잠깐 강조한다.
import { createStore, useStore } from 'zustand'

export const CASES_TAB = 0
export const PAST_TAB = 4

type DialogState = {
  open: boolean
  tab: number
  focusCase: number | null
}

export const homeSettingsStore = createStore<DialogState>()(() => ({ open: false, tab: CASES_TAB, focusCase: null }))

export function openHomeSettings(tab?: number, focusCase?: number): void {
  const state = homeSettingsStore.getState()
  homeSettingsStore.setState({ open: true, tab: tab ?? state.tab, focusCase: focusCase ?? null })
}

export function closeHomeSettings(): void {
  homeSettingsStore.setState({ open: false, focusCase: null })
}

export function setHomeSettingsTab(tab: number): void {
  homeSettingsStore.setState({ tab })
}

export function useHomeSettingsDialog<T>(pick: (state: DialogState) => T): T {
  return useStore(homeSettingsStore, pick)
}

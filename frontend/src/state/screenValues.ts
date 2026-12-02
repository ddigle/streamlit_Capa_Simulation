// Purpose: 화면 값 칸(화면 id × 칸 이름) — 검색어 · 정렬 · 펼침 · 스크롤처럼 「탭을 다녀와도 남아야 하는 것」.
// 화면 밖 저장소라 화면을 내려놓아도(unmount) 남고, 탭을 닫아도 지우지 않는다(지금 「닫아도 보기
// 조건은 지우지 않는다」 — page_tabs_state). 메모리에만 둔다 — 새로고침이면 사라진다(받은 답 10-24).
import { useCallback } from 'react'
import { createStore, useStore } from 'zustand'

type Values = Readonly<Record<string, unknown>>

type ScreenValuesState = {
  values: Values
  set: (key: string, value: unknown) => void
}

export const screenValues = createStore<ScreenValuesState>()((set, get) => ({
  values: {},
  set: (key, value) => {
    if (Object.is(get().values[key], value)) return
    set({ values: { ...get().values, [key]: value } })
  },
}))

export function screenValueKey(screen: string, name: string): string {
  return `${screen}::${name}`
}

/** 화면 값 하나 — `useState` 꼴. 값은 화면 밖 저장소에 있다. */
export function useScreenValue<T>(screen: string, name: string, initial: T): [T, (value: T) => void] {
  const key = screenValueKey(screen, name)
  const value = useStore(screenValues, (state) => (key in state.values ? (state.values[key] as T) : initial))
  const update = useCallback((next: T) => screenValues.getState().set(key, next), [key])
  return [value, update]
}

/** 렌더 없이 읽고 쓰기(스크롤처럼 자주 바뀌어 다시 그릴 까닭이 없는 값). */
export function readScreenValue<T>(screen: string, name: string, initial: T): T {
  const key = screenValueKey(screen, name)
  const values = screenValues.getState().values
  return key in values ? (values[key] as T) : initial
}

export function writeScreenValue(screen: string, name: string, value: unknown): void {
  screenValues.getState().set(screenValueKey(screen, name), value)
}

// 공용 공정 값(공정 공유 1차 — 지금 shared_process.py). 원본 공정명의 차례 있는 목록 하나를 앱 전체가 같이 쓴다 —
// 빈 목록이면 「고르지 않음」(화면은 전체). 이 브라우저 탭 동안만 산다(지금 「앱을 연 동안만」 · 결정 7 브라우저 값).
// 화면은 「그 화면 선택지에 있는 공정」 만 건다(서버가 질의 process 로 받아 같은 규칙으로 가른다). 여러 개 따라감
// 화면의 팝업 「적용」 은 이 화면에 없는 값을 남기고, 이 화면 공정을 모두 켜면 이 화면 몫은 전체다(apply_from_screen).
// 조회 조건 패널 「공정」 칸 · 고르는 판은 바깥 틀 몫이라, 지금은 화면이 그 칸을 누를 때 제 판을 연다.
import { createStore, useStore } from 'zustand'

export type SharedProcessState = {
  values: readonly string[]
  /** `values` 와 같은 값 — 기준 정보 화면이 읽는 이름. */
  selected: readonly string[]
  /** 값을 보낸 화면의 출처 이름(「HOME」 · 「산출 결과」 …) — 다른 화면에서 온 값이면 이름 줄에 「… 에서」. 비면 ''. */
  origin: string
  version: number
  applyFromScreen: (chosen: readonly string[], options: readonly string[], screen: string) => void
  /** 고른 값을 그대로 둔다(기준 정보 판의 「적용」). */
  set: (values: readonly string[], origin: string) => void
  clear: () => void
}

/** 지금 shared_process.apply_from_screen 과 같은 규칙. */
export function nextValues(values: readonly string[], chosen: readonly string[], options: readonly string[]): string[] {
  const allowed = new Set(options)
  let picked = chosen.filter((value) => allowed.has(value))
  if (allowed.size > 0 && [...allowed].every((value) => picked.includes(value))) picked = []
  const missing = values.filter((value) => !allowed.has(value))
  return [...new Set([...picked, ...missing])]
}

function sameList(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index])
}

export const sharedProcessStore = createStore<SharedProcessState>()((set, get) => ({
  values: [],
  selected: [],
  origin: '',
  version: 0,
  applyFromScreen: (chosen, options, screen) => {
    const values = nextValues(get().values, chosen, options)
    if (sameList(values, get().values)) return
    set({ values, selected: values, origin: values.length ? screen : '', version: get().version + 1 })
  },
  set: (next, origin) => {
    const values = [...next]
    if (sameList(values, get().values) && (values.length ? origin : '') === get().origin) return
    set({ values, selected: values, origin: values.length ? origin : '', version: get().version + 1 })
  },
  clear: () => set({ values: [], selected: [], origin: '', version: get().version + 1 }),
}))

/** 기준 정보 화면이 부르는 이름 — 같은 저장소. */
export const sharedProcess = sharedProcessStore

export function useSharedProcess<T>(pick: (state: SharedProcessState) => T): T {
  return useStore(sharedProcessStore, pick)
}

/** 이 화면에 거는 공정 — 공용 값 가운데 이 화면 선택지에 있는 것(선택지 차례). 하나도 없으면 전체(빈 목록 — shared_process.applied). */
export function appliedProcesses(selected: readonly string[], options: readonly string[]): string[] {
  const chosen = new Set(selected)
  return options.filter((option) => chosen.has(option))
}

// Purpose: 공용 공정 값과 따라가는 화면 선언(공정 공유 — 1차는 지금 shared_process.py 와 같은 규칙, 2차 화면은 새 화면에만).
// 원본 공정명의 차례 있는 목록 하나를 앱 전체가 같이 쓴다 —
// 빈 목록이면 「고르지 않음」(화면은 전체). 이 브라우저 탭 동안만 산다(지금 「앱을 연 동안만」 · 결정 7 브라우저 값).
// 화면은 「그 화면 선택지에 있는 공정」 만 건다(서버가 질의 process 로 받아 같은 규칙으로 가른다). 여러 개 따라감
// 화면의 팝업 「적용」 은 이 화면에 없는 값을 남기고, 이 화면 공정을 모두 켜면 이 화면 몫은 전체다(apply_from_screen).
//
// 바깥 틀이 읽는 표지(지금 process_field 머리 칩 · 탭 표지)를 위해 화면마다 마지막으로 그린 선택지(drawn)와 하나 따라감
// 화면의 「본 판 · 따라 연 공정」(seen · followed)을 함께 든다 — 규칙은 지금 shared_process 의 같은 이름 함수 그대로다.
import { createStore, useStore } from 'zustand'

export type Mode = 'multi' | 'single'

/** 한 화면이 마지막으로 그린 공정 칸 — 갈래 · 선택지(원본) · 하나 고름이면 지금 공정. */
export type Drawn = { mode: Mode; options: readonly string[]; selected: string | null }

/** 지금 공용 값이 한 화면에 어떻게 걸리나 — 화면 탭 표지 · 머리 칩 · 조건 칸 강조의 근거(지금 shared_process.ScreenMark). */
export type ScreenMark = {
  screen: string
  /** 이 탭에서 그 화면을 그린 적이 있나(없으면 아래는 짐작 — 탭 표지는 청록). */
  drawn: boolean
  /** 지금 값이 그 화면이 따르는 꼴인가(여러 개는 늘, 하나는 값이 하나일 때). */
  follows: boolean
  /** 그 화면에 실제로 걸리나. */
  on: boolean
  inside: readonly string[]
  missing: readonly string[]
}

/** 공용 값을 따라가는 화면 — 화면 id → (출처 이름, 갈래). 앞 여섯은 지금 shared_process.FOLLOWERS 와 같다. 출처 이름은 그 화면이 값을 보낼 때 쓰는
 *  이름과 같다(Space 는 서버 space_editor.SHARED_PROCESS_SCREEN 「Space」). */
export const FOLLOWERS: Readonly<Record<string, { name: string; mode: Mode }>> = {
  reference_data: { name: '기준 정보', mode: 'multi' },
  calculation_result: { name: '산출 결과', mode: 'multi' },
  available_equipment_status: { name: '가용설비', mode: 'multi' },
  space_status: { name: 'Space', mode: 'multi' },
  process_capa_detail: { name: '공정 Capa 상세', mode: 'single' },
  constraint_simulation: { name: '제약 시뮬레이션', mode: 'single' },
  // 공정 공유 2차 — 모두의 기본이 저장되는 화면이라 저장값은 건드리지 않는다. 필요 단축 일정은 받기만 하고 강조로만 걸고(공정 칸이 없다),
  // 표준 목표는 주차 표 · CSV 만 좁힌다.
  required_shortening: { name: '필요 단축 일정', mode: 'single' },
  standard_target_capa: { name: '표준 목표', mode: 'multi' },
}

/** HOME 이 보낸 값의 출처 이름(지금 shared_process.HOME). */
export const HOME_ORIGIN = 'HOME'

export type SharedProcessState = {
  values: readonly string[]
  /** `values` 와 같은 값 — 기준 정보 화면이 읽는 이름. */
  selected: readonly string[]
  /** 값을 보낸 화면의 출처 이름(「HOME」 · 「산출 결과」 …) — 다른 화면에서 온 값이면 이름 줄에 「… 에서」. 비면 ''. */
  origin: string
  version: number
  /** 보낸 화면이 함께 준 보이는 글자(원본 → 글자 — 지금 값의 것만). 머리 칩 · 판 · 탭 풍선이 읽는다. */
  labels: Readonly<Record<string, string>>
  drawn: Readonly<Record<string, Drawn>>
  seen: Readonly<Record<string, number>>
  followed: Readonly<Record<string, string>>
  applyFromScreen: (
    chosen: readonly string[],
    options: readonly string[],
    screen: string,
    labels?: Readonly<Record<string, string>>,
    whole?: readonly string[],
  ) => void
  /** 고른 값을 그대로 둔다(기준 정보 판의 「적용」). */
  set: (values: readonly string[], origin: string, labels?: Readonly<Record<string, string>>) => void
  clear: () => void
  /** HOME 공정 필터 「적용」 · 「전체」 · 「라인 그룹」 뒤 — 이번 선택지 가운데 켠 공정을 복사한다(모두 켰으면 지움). */
  publishFromHome: (included: Iterable<string>, options: readonly string[], labels?: Readonly<Record<string, string>>) => void
  /** 따라가는 화면이 공정 칸을 그린 때 그 선택지를 적는다(같으면 쓰지 않는다). */
  noteDrawn: (screen: string, mode: Mode, options: readonly string[], selected?: string | null) => void
  /** 하나 고름 화면이 공정을 정하기 전에 부른다 — 따라 열 공정이면 그 공정, 아니면 null(지금 follow_single). */
  followSingle: (screen: string, options: readonly string[], entered: boolean) => string | null
  /** 하나 고름 화면의 「공정」 칸 판에서 사용자가 직접 고른 공정을 보낸다(지금 pick_single). */
  pickSingle: (screen: string, process: string, labels?: Readonly<Record<string, string>>) => void
}

/** 지금 shared_process.apply_from_screen 과 같은 규칙. `whole` 은 이 화면의 전체 공정이다(주지 않으면 판 선택지) — 판이 그 일부만 보이는
 *  화면(표준 목표 — 카드 「공정 필터」 가 고른 공정)에서 보이는 공정을 모두 켠 것은 「전체」 가 아니라 그 공정을 고른 것이다. */
export function nextValues(
  values: readonly string[],
  chosen: readonly string[],
  options: readonly string[],
  whole: readonly string[] = options,
): string[] {
  const allowed = new Set(options)
  let picked = chosen.filter((value) => allowed.has(value))
  if (whole.length > 0 && whole.every((value) => picked.includes(value))) picked = []
  const missing = values.filter((value) => !allowed.has(value))
  return [...new Set([...picked, ...missing])]
}

function sameList(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index])
}

/** 공용 값 가운데 이 화면 목록에 있는 것(목록 차례 — 지금 inside). */
export function insideOf(values: readonly string[], options: readonly string[]): string[] {
  const held = new Set(values)
  return [...new Set(options)].filter((option) => held.has(option))
}

/** 공용 값 가운데 이 화면 목록에 없는 것(고른 차례 — 지금 missing). */
export function missingOf(values: readonly string[], options: readonly string[]): string[] {
  const allowed = new Set(options)
  return values.filter((value) => !allowed.has(value))
}

/** 하나 고름 화면에서 지금 공정이 공용 값을 따라 연(또는 여기서 보낸) 공정인가(지금 single_applied). */
export function singleApplied(
  state: Pick<SharedProcessState, 'values' | 'followed'>,
  screen: string,
  selected: string | null | undefined,
): boolean {
  if (selected === null || selected === undefined) return false
  return state.followed[screen] === selected && state.values.includes(selected)
}

/** 하나 고름 화면의 「공정」 줄 표지(지금 render_process_choice) — 강조 · 다른 화면에서 온 출처 · 공용 값이 이 화면 목록에 하나도 없음. */
export function singleMarks(
  state: Pick<SharedProcessState, 'values' | 'origin' | 'followed'>,
  screen: string,
  options: readonly string[],
  selected: string | null,
): { on: boolean; origin: string; gone: boolean } {
  const on = singleApplied(state, screen, selected)
  return {
    on,
    origin: on && state.origin && state.origin !== screen ? state.origin : '',
    gone: insideOf(state.values, options).length === 0 && missingOf(state.values, options).length > 0,
  }
}

/** 지금 공용 값이 이 화면에 어떻게 걸리나 — 값이 없으면 null(지금 screen_mark). */
export function screenMark(
  state: Pick<SharedProcessState, 'values' | 'drawn' | 'seen' | 'followed' | 'version'>,
  screen: string,
  mode: Mode,
): ScreenMark | null {
  const held = state.values
  if (!held.length) return null
  const follows = mode === 'multi' || held.length === 1
  const saved = state.drawn[screen]
  if (!saved) return { screen, drawn: false, follows, on: follows, inside: follows ? [...held] : [], missing: [] }
  const allowed = new Set(saved.options)
  const absent = held.filter((value) => !allowed.has(value))
  if (mode === 'multi') {
    const hits = insideOf(held, saved.options)
    return { screen, drawn: true, follows: true, on: hits.length > 0, inside: hits, missing: absent }
  }
  if (!follows) return { screen, drawn: true, follows: false, on: false, inside: [], missing: absent }
  const first = held[0] ?? ''
  const on = state.seen[screen] === state.version ? singleApplied(state, screen, saved.selected) : allowed.has(first)
  return { screen, drawn: true, follows: true, on, inside: on ? [first] : [], missing: absent }
}

/** 화면 id 의 따라가기 표지(따라가지 않는 화면 · 값이 없으면 null). */
export function markOf(
  state: Pick<SharedProcessState, 'values' | 'drawn' | 'seen' | 'followed' | 'version'>,
  screenId: string,
): ScreenMark | null {
  const follower = FOLLOWERS[screenId]
  return follower ? screenMark(state, follower.name, follower.mode) : null
}

/** 머리 칩 · 판의 공정 차례 — 따라가는 화면이면 이 화면 선택지 차례로 걸린 공정을 앞에, 나머지를 뒤에(지금 screen_order). */
export function screenOrder(held: readonly string[], mark: ScreenMark | null): string[] {
  if (!mark || !mark.follows) return [...held]
  const first = mark.inside.filter((value) => held.includes(value))
  return [...first, ...held.filter((value) => !first.includes(value))]
}

function cleaned(chosen: Iterable<string>): string[] {
  return [...new Set([...chosen].map((value) => String(value).trim()).filter(Boolean))]
}

export const sharedProcessStore = createStore<SharedProcessState>()((set, get) => {
  /** 지금 shared_process.publish — 값을 바꾸고 바뀌었으면 판을 올린다. 글자는 지금 값의 것만 남긴다. */
  const publish = (chosen: Iterable<string>, screen: string, labels?: Readonly<Record<string, string>>) => {
    const values = cleaned(chosen)
    const known: Record<string, string> = { ...get().labels }
    for (const [key, text] of Object.entries(labels ?? {})) if (text) known[key] = text
    const kept = Object.fromEntries(values.filter((value) => value in known).map((value) => [value, known[value] ?? value]))
    const state = get()
    if (sameList(values, state.values) && (!values.length || state.origin === screen)) {
      if (JSON.stringify(kept) !== JSON.stringify(state.labels)) set({ labels: kept })
      return
    }
    set({ values, selected: values, origin: values.length ? screen : '', version: state.version + 1, labels: kept })
  }
  return {
    values: [],
    selected: [],
    origin: '',
    version: 0,
    labels: {},
    drawn: {},
    seen: {},
    followed: {},
    applyFromScreen: (chosen, options, screen, labels, whole) => publish(nextValues(get().values, chosen, options, whole), screen, labels),
    set: (next, origin, labels) => publish(next, origin, labels),
    clear: () => publish([], ''),
    publishFromHome: (included, options, labels) => {
      const picked = new Set(included)
      const chosen = options.filter((option) => picked.has(option))
      publish(chosen.length >= options.length ? [] : chosen, HOME_ORIGIN, labels)
    },
    noteDrawn: (screen, mode, options, selected = null) => {
      const before = get().drawn[screen]
      const unique = [...new Set(options)]
      if (before && before.mode === mode && before.selected === selected && sameList(before.options, unique)) return
      set({ drawn: { ...get().drawn, [screen]: { mode, options: unique, selected } } })
    },
    followSingle: (screen, options, entered) => {
      const state = get()
      const current = state.version
      if (entered) {
        const followed = { ...state.followed }
        delete followed[screen]
        if (state.seen[screen] !== current || screen in state.followed) set({ seen: { ...state.seen, [screen]: current }, followed })
        return null
      }
      if (state.seen[screen] === current) return null
      if (state.values.length !== 1) return null
      const only = state.values[0] ?? ''
      if (!options.includes(only)) return null
      set({ seen: { ...state.seen, [screen]: current }, followed: { ...state.followed, [screen]: only } })
      return only
    },
    pickSingle: (screen, process, labels) => {
      publish([process], screen, labels)
      const state = get()
      set({ seen: { ...state.seen, [screen]: state.version }, followed: { ...state.followed, [screen]: process } })
    },
  }
})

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

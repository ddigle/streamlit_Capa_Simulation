// Purpose: HOME 보는 조건(결정 7 — 브라우저 · 이 탭) — 토글 여섯 · 표 보기 둘 · 계획 세부수량 거르기 · 생산계획 LOB 그림 보기 · 제품별 비중 단위 · 볼 히트맵 프리셋 · 공정 필터 판정 대상(포함 목록 + 본 공정) · 비교 짝 · 「라인 그룹」 기준값.
// HOME 지역 값이 아니다 — 공정 Capa 상세 · 필요 단축 일정이 토글을 읽으므로 화면 밖 저장소에 둔다.
// 토글 키는 파이썬 세션 계약 이름 그대로다(home_state.py — 다른 화면이 같은 이름으로 읽는다).
// 리비전을 불러오면(칩 · 사이드바 불러오기) 토글 여섯 · 표 보기 둘 · 거르기를 기본값으로 · 판정 대상 · 본 공정 · 기준값을 비운다(scenario_activation 의
// 「활성 시나리오 바뀜」 규칙 — 제품별 비중 단위 · 프리셋 · 비교 짝 · LOB 그림 보기는 남는다). 「HOME 설정」 팝업 열림 · 탭은 설정 갈래가 읽는 이음매다.
// 지금 카드 GAP 토글(home_show_comparison)은 걷었다 — 「Capa LOB 현황」 · 「계획 세부수량」 제목 줄의 표 보기(값 · 차이 · % 차이)가
// 표마다 따로 맡고, 지금 GAP 토글과 같은 기억이다(화면 왕복 남음 · 리비전 불러오기에 풀림 — 개편 views-11 · home-diff-view (나)).
import { createStore, useStore } from 'zustand'
import { appStore } from './app.ts'

export const HOME_TOGGLE_DEFAULTS = {
  home_show_advance: false,
  home_show_advance_shipment: false,
  home_show_execution: false,
  home_preference_plan_detail_customer: false,
  home_preference_include_edp: false,
  home_preference_include_past: true,
} as const

export type HomeToggleKey = keyof typeof HOME_TOGGLE_DEFAULTS
export type HomeToggles = Record<HomeToggleKey, boolean>

/** 표 보기 — 질의 값(api/home_view.py TABLE_VIEWS): 값 · 차이 · % 차이. */
export type TableView = 'value' | 'diff' | 'pct'
/** 표마다 따로(「Capa LOB 현황」 · 「계획 세부수량」). */
export type TableViews = { lob: TableView; plan: TableView }
export const TABLE_VIEW_DEFAULTS: TableViews = { lob: 'value', plan: 'value' }

/** 「생산계획 LOB」 그림 보기 — 질의 값(api/home_view.py LOB_CHARTS): 확보 현황(지금 LOB) · 과부족(확보율 − 100% 위 · 아래 막대). */
export type LobChart = 'cover' | 'gap'
export const LOB_CHART_DEFAULT: LobChart = 'cover'

/** 계획 세부수량 거르기(개편 views-12 — 「바뀐 줄만」 · 「차이 n K 넘는 것만」, 사이드바 「LOB 표시 조건」 카드). 질의 값
 *  (api/home_view.py changed · over · k) — k 는 칸 글과 같은 K 단위 문턱. */
export type PlanFilters = { changed: boolean; over: boolean; k: number }
export const PLAN_FILTER_DEFAULTS: PlanFilters = { changed: false, over: false, k: 5 }

/** 「HOME 설정」 팝업 · 공정 필터 · 주요공정 히트맵 — 지금 앱 열림 칸(home_open_dialog) 하나처럼 한 번에 하나. */
export type HomeDialog = 'settings' | 'process_filter' | 'key_process' | null

export type HomeState = {
  toggles: HomeToggles
  /** 두 표 제목 줄의 보기(지금 GAP 토글 자리). */
  views: TableViews
  /** 계획 세부수량 거르기 — 이 탭 값, 리비전 불러오기에 카드 토글과 같이 풀린다. */
  filters: PlanFilters
  /** 「생산계획 LOB」 그림 보기 — 보는 꼴이라 리비전 불러오기에도 남는다(이 탭 값). */
  lobChart: LobChart
  /** 제품별 비중 단위(Wafer · PKG) — null 이면 서버 기본. */
  basis: string | null
  /** 볼 히트맵 프리셋 — null 이면 서버가 첫 프리셋(기본)으로 푼다. */
  preset: string | null
  /** 판정 대상 포함 목록(보이지 않는 공정도 든다) — null 이면 리비전 프리셋(막 불러온 세션). */
  include: readonly string[] | null
  /** 이 탭이 이미 본 공정 — 거기 없던 공정만 새 공정으로 포함한다. */
  seen: readonly string[] | null
  /** 비교 짝 [시나리오, 리비전] — null 이면 서버가 공용 프로필에서 심는다(첫 값만), [] 이면 고르지 않음. */
  comparison: readonly string[] | null
  /** 「라인 그룹」 기준값(눌린 단추가 없을 때 그룹을 누른 순간의 판정 대상) — 이 탭 전용. */
  lineClassBase: readonly string[] | null
  openDialog: HomeDialog
  /** 「HOME 설정」 팝업의 탭(설정 갈래 몫) — 칩 「지정 안 함」 이 'cases' 로 연다. */
  settingsTab: string | null
  setToggle: (key: HomeToggleKey, value: boolean) => void
  /** 한 표의 보기를 바꾼다. */
  setView: (table: keyof TableViews, view: TableView) => void
  /** 두 표의 보기를 함께(비교 때문에 멈춘 화면의 단추 줄). */
  setViews: (view: TableView) => void
  /** 거르기 한 칸을 바꾼다(같으면 그대로). */
  setFilter: (patch: Partial<PlanFilters>) => void
  /** 「생산계획 LOB」 그림 보기를 바꾼다(같으면 그대로). */
  setLobChart: (chart: LobChart) => void
  setBasis: (basis: string) => void
  setPreset: (preset: string) => void
  /** 서버가 고친 값(새 공정 포함 · 본 공정 · 풀린 프리셋 · 심은 비교 짝)으로 덮는다. 같으면 그대로. */
  absorb: (resolved: HomeResolved) => void
  applyProcesses: (include: readonly string[]) => void
  setLineClassBase: (base: readonly string[] | null) => void
  open: (dialog: HomeDialog, tab?: string | null) => void
  close: () => void
  resetForScenario: () => void
}

export type HomeResolved = {
  include: string[] | null
  seen: string[] | null
  preset: string | null
  comparison: string[]
}

function same(a: readonly string[] | null, b: readonly string[] | null): boolean {
  if (a === b) return true
  if (!a || !b || a.length !== b.length) return false
  return a.every((value, index) => value === b[index])
}

export function createHomeStore() {
  return createStore<HomeState>()((set, get) => ({
    toggles: { ...HOME_TOGGLE_DEFAULTS },
    views: { ...TABLE_VIEW_DEFAULTS },
    filters: { ...PLAN_FILTER_DEFAULTS },
    lobChart: LOB_CHART_DEFAULT,
    basis: null,
    preset: null,
    include: null,
    seen: null,
    comparison: null,
    lineClassBase: null,
    openDialog: null,
    settingsTab: null,
    setToggle: (key, value) => {
      if (get().toggles[key] === value) return
      set({ toggles: { ...get().toggles, [key]: value } })
    },
    setView: (table, view) => {
      if (get().views[table] === view) return
      set({ views: { ...get().views, [table]: view } })
    },
    setViews: (view) => {
      const held = get().views
      if (held.lob === view && held.plan === view) return
      set({ views: { lob: view, plan: view } })
    },
    setFilter: (patch) => {
      const held = get().filters
      const next = { ...held, ...patch }
      if (next.changed === held.changed && next.over === held.over && next.k === held.k) return
      set({ filters: next })
    },
    setLobChart: (chart) => {
      if (get().lobChart === chart) return
      set({ lobChart: chart })
    },
    setBasis: (basis) => set({ basis }),
    setPreset: (preset) => set({ preset }),
    absorb: (resolved) => {
      const state = get()
      const next: Partial<HomeState> = {}
      if (resolved.include && !same(state.include, resolved.include)) next.include = resolved.include
      if (resolved.seen && !same(state.seen, resolved.seen)) next.seen = resolved.seen
      if (resolved.preset !== null && state.preset !== resolved.preset) next.preset = resolved.preset
      // 서버가 심거나 걷은 비교 짝. 빈 짝은 「없음」(null)으로 둔다 — 지금 앱은 공용 프로필이 비면 세션 칸을 두지 않아
      // 나중에 누가 비교 대상을 정하면 그때 심는다.
      const pair = resolved.comparison.length ? resolved.comparison : null
      if (!same(state.comparison, pair)) next.comparison = pair
      if (Object.keys(next).length) set(next)
    },
    applyProcesses: (include) => set({ include: [...include] }),
    setLineClassBase: (base) => {
      if (same(get().lineClassBase, base)) return
      set({ lineClassBase: base ? [...base] : null })
    },
    open: (dialog, tab = null) => set({ openDialog: dialog, settingsTab: tab ?? get().settingsTab }),
    close: () => set({ openDialog: null }),
    resetForScenario: () =>
      set({
        toggles: { ...HOME_TOGGLE_DEFAULTS },
        views: { ...TABLE_VIEW_DEFAULTS },
        filters: { ...PLAN_FILTER_DEFAULTS },
        include: null,
        seen: null,
        lineClassBase: null,
      }),
  }))
}

export type HomeStore = ReturnType<typeof createHomeStore>

export const homeStore = createHomeStore()

export function useHome<T>(pick: (state: HomeState) => T): T {
  return useStore(homeStore, pick)
}

// 리비전을 불러오면(칩 · 사이드바 · 시나리오 관리 · 복제 — 같은 리비전을 다시 불러와도) 시나리오 활성화 규칙대로 되돌린다.
// 같은 시나리오의 새 리비전 저장은 방금 보던 내용을 적은 것이라 토글 · 판정 대상 · 기준값을 그대로 둔다(지금
// _release_stale_ui_state(release_toggles=False)).
appStore.subscribe((state, previous) => {
  if (state.loads !== previous.loads) homeStore.getState().resetForScenario()
})

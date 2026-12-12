// Purpose: 앱 전체 값(결정 7 — 브라우저 · 이 탭).
// 연 리비전 · 고른 조회기간 · 테마 · 들어갔음 · 화면이 알린 조회 조건.
// 리비전 · 조회기간은 첫 껍데기 상태 응답(최신 공식버전 + 리비전 프리셋)으로 세우고, 그 뒤 모든 창구
// 요청에 싣는다 — 서버가 30초마다 공식버전을 다시 봐도 고른 리비전은 바뀌지 않는다(spike 5-4).
import { createStore, useStore } from 'zustand'
import { setEquipmentPairHeader } from '../api/client.ts'
import type { Conditions } from '../api/types.ts'
import type { CommonRows, NotedConditions } from '../shell/shownConditions.ts'
import { releaseOnLoad } from './scenarioRelease.ts'

export type Theme = 'light' | 'dark'

/** HOME 계산 단계(새 서버 단계 창구 — 지금 HOME 진행 막대의 단계 글 · 그 단계에 든 때의 누적 퍼센트). */
export type HomeStage = { label: string; percent: number }

const THEME_KEY = 'capa-theme' // 지금 앱 키(theme_toggle.THEME_APP_KEY) — 값은 Light · Dark
const ENTERED_KEY = 'capa-dev-entered' // 개발 로그인을 지난 이 브라우저 탭(sessionStorage)

function readTheme(): Theme {
  try {
    return window.localStorage.getItem(THEME_KEY) === 'Dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

function readEntered(): boolean {
  try {
    return window.sessionStorage.getItem(ENTERED_KEY) === '1'
  } catch {
    return false
  }
}

export type AppState = {
  revision: string | null
  period: readonly [number, number] | null
  /** 첫 껍데기 상태 응답으로 리비전 · 조회기간을 세웠나 — 공식버전이 없으면 리비전은 null 인 채 참. */
  resolved: boolean
  theme: Theme
  entered: boolean
  /** 화면이 그 계산에 쓴 조회 조건 줄(조회기간 「✓ 적용 · …」 표지가 화면 계산 결과라서) — 알린 때의 리비전 · 조회기간과 함께
   *  든다(바뀐 뒤 다시 알리지 않은 숨은 탭의 줄을 사이드바가 쓰지 않게 — shell/shownConditions.ts). */
  screenConditions: Readonly<Record<string, NotedConditions>>
  /** 화면이 지금 탭 · 보기에서 공통 줄을 읽는가(지금 ConditionTabs) — 알리지 않은 화면은 화면 표 선언 그대로. */
  screenCommon: Readonly<Record<string, CommonRows>>
  noteCommonRows: (screen: string, common: CommonRows) => void
  /** 서버 설비 편집본을 버린(또는 저장으로 비운) 횟수 — 설비 마스터 · 기준 정보 편집 표처럼 편집본 번호를 쥔 부품이 같은 쌍 · 같은
   *  리비전으로 다시 불러와도 새 번호로 다시 열게 키에 싣는다(가용설비 현황 적용 전 편집은 이것이 오르면 사라진다). */
  editsGen: number
  bumpEdits: () => void
  /** 시나리오 편집본(생산 계획 · 기준 정보)만 버리거나 저장으로 비운 횟수 — 「변경을 버리고 불러오기」 · 「편집 되돌리기」 · 「새 리비전
   *  저장」 · 편집본을 버린 등록(api/scenarioEdits forgetEditCopies). 기준 정보 편집 표만 키에 싣는다(설비 편집본은 그대로라 설비
   *  마스터 · 가용설비 현황 적용 전 편집은 보통 불러오기처럼 남는다). */
  bookGen: number
  bumpBooks: () => void
  /** 서버가 이 탭 편집본을 모두 잃은 횟수(서버 재시작 · 수명이 버림 — state/draftExpiry) — editsGen 을 듣지 않는 편집 표(입력 비가동)도
   *  저장된 값으로 새로 열게 키에 싣는다. */
  lostGen: number
  bumpLost: () => void
  resolve: (revision: string | null, period: readonly [number, number]) => void
  /** 리비전 불러오기 — 고른 리비전과 그 프리셋 조회기간으로 바꾼다(지금 활성화 + 프리셋 적용). 불러오기 횟수(loads)를 올리고
   *  불러오면 풀 값(UPEH 가정 % — state/scenarioRelease.ts)을 푼다. */
  activate: (revision: string, period: readonly [number, number]) => void
  /** 불러오기 횟수 — HOME 토글처럼 「보는 내용이 바뀌는 경로」 에서만 푸는 값이 듣는다. 새 리비전 저장(saved)은 올리지 않는다. */
  loads: number
  /** 「새 리비전 저장」 — 방금 보던 내용을 그대로 적은 리비전으로 옮긴다(토글 · UPEH 가정을 풀지 않는다 — 지금
   *  activate_saved_revision(release_toggles=False)). */
  saved: (revision: string, period: readonly [number, number]) => void
  /** 조회기간 팝업 「적용」. */
  setPeriod: (period: readonly [number, number]) => void
  /** 고른 설비 시나리오 쌍(결정 7 — id 둘). null 이면 새 세션 기본값(최신 공식 발행). 고르면 모든 창구 요청의 머리
   *  X-Capa-Eq 에 실린다(api/client.ts). */
  equipment: { scenario: string; revision: string | null } | null
  setEquipment: (pair: { scenario: string; revision: string | null }) => void
  setTheme: (theme: Theme) => void
  /** HOME 이 제 값을 받는 동안의 계산 단계 — 머리 띠 단계 막대(개편 progress-stop). 받기가 끝나면 null. */
  homeStage: HomeStage | null
  setHomeStage: (stage: HomeStage | null) => void
  /** 화면마다 「Stop」 을 누른 때의 리비전 · 조회기간 — 그 값 그대로인 동안 사이드바는 화면에 남은 앞 결과의 조회 조건 줄(「✓ 적용」 기간 ·
   *  리비전)을 보인다(개편 progress-stop (가) ⑥). 그 화면이 지금 값으로 새 줄을 알리면 걷힌다. */
  stopped: Readonly<Record<string, { revision: string | null; period: readonly [number, number] | null }>>
  noteStopped: (screen: string) => void
  enter: () => void
  noteConditions: (screen: string, conditions: Conditions) => void
  /** 화면이 알린 조회 조건 줄을 걷는다 — 껍데기 상태 줄(화면 표 선언)로 돌아간다(가용설비 현황: 공용 공정 줄은 Summary › Main 을
   *  볼 때만 — 지금 render_process_filter 가 Main 탭 안에서만 돈다). */
  forgetConditions: (screen: string) => void
}

export function createAppStore() {
  return createStore<AppState>()((set, get) => ({
    revision: null,
    period: null,
    resolved: false,
    theme: readTheme(),
    entered: readEntered(),
    screenConditions: {},
    screenCommon: {},
    editsGen: 0,
    bumpEdits: () => set({ editsGen: get().editsGen + 1 }),
    bookGen: 0,
    bumpBooks: () => set({ bookGen: get().bookGen + 1 }),
    lostGen: 0,
    bumpLost: () => set({ lostGen: get().lostGen + 1 }),
    equipment: null,
    loads: 0,
    stopped: {},
    noteStopped: (screen) => {
      const { revision, period } = get()
      set({ stopped: { ...get().stopped, [screen]: { revision, period: period ? [period[0], period[1]] : null } } })
    },
    homeStage: null,
    setHomeStage: (stage) => {
      const held = get().homeStage
      if (held === stage || (held && stage && held.label === stage.label && held.percent === stage.percent)) return
      set({ homeStage: stage })
    },
    activate: (revision, period) => {
      set({ revision, period: [period[0], period[1]], resolved: true, loads: get().loads + 1 })
      releaseOnLoad()
    },
    saved: (revision, period) => set({ revision, period: [period[0], period[1]], resolved: true }),
    setPeriod: (period) => set({ period: [period[0], period[1]] }),
    setEquipment: (pair) => {
      // 모든 창구 요청이 이 쌍을 싣는다(설비 화면 · 계산 · 저장이 고른 쌍을 따른다 — 지금 앱 사이드바 쌍과 같은 몫).
      setEquipmentPairHeader(pair)
      set({ equipment: { scenario: pair.scenario, revision: pair.revision } })
    },
    resolve: (revision, period) => {
      const state = get()
      const same = state.revision === revision && state.period?.[0] === period[0] && state.period?.[1] === period[1]
      if (same && state.resolved) return
      set({ revision, period: [period[0], period[1]], resolved: true })
    },
    setTheme: (theme) => {
      try {
        window.localStorage.setItem(THEME_KEY, theme === 'dark' ? 'Dark' : 'Light')
      } catch {
        // 저장소가 막혀도 이 문서의 테마는 바꾼다.
      }
      document.documentElement.setAttribute('data-theme', theme)
      set({ theme })
    },
    enter: () => {
      try {
        window.sessionStorage.setItem(ENTERED_KEY, '1')
      } catch {
        // 막힌 저장소 — 새로고침하면 다시 묻는다.
      }
      set({ entered: true })
    },
    noteCommonRows: (screen, common) => {
      const held = get().screenCommon[screen]
      if (held && held.scenario === common.scenario && held.period === common.period) return
      set({ screenCommon: { ...get().screenCommon, [screen]: { scenario: common.scenario, period: common.period } } })
    },
    noteConditions: (screen, conditions) => {
      const state = get()
      const noted: NotedConditions = { conditions, revision: state.revision, period: state.period }
      // 지금 값으로 새 줄을 알렸으면 「Stop」 표지는 할 일을 마쳤다.
      if (screen in state.stopped) {
        const stopped = { ...state.stopped }
        delete stopped[screen]
        set({ stopped })
      }
      const held = state.screenConditions[screen]
      if (held && JSON.stringify(held) === JSON.stringify(noted)) return
      set({ screenConditions: { ...state.screenConditions, [screen]: noted } })
    },
    forgetConditions: (screen) => {
      const held = get().screenConditions
      if (!(screen in held)) return
      const next = { ...held }
      delete next[screen]
      set({ screenConditions: next })
    },
  }))
}

export type AppStore = ReturnType<typeof createAppStore>

export const appStore = createAppStore()

export function useApp<T>(pick: (state: AppState) => T): T {
  return useStore(appStore, pick)
}

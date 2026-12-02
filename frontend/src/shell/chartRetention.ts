// Purpose: 그림 살려 두기 예산(L05 — 2026-12-03 아침 보드 Q1 가 「최근 몇 개는 그림까지 살리고, 나머지 숨은 화면은 그림만 걷고 화면 값은 남긴다」).
// 그린 그림이 있는 화면을 숨기면
// 최근 숨긴 차례 앞에 서고, 앞 CHART_KEEP 개(지금 탭 밖)만 그림까지 통째로 산다. 그 뒤 화면은 그림(plotly · Altair)만 걷고 화면 자체 ·
// 화면 값 · DOM 은 그대로다 — 다시 보이면 그림만 같은 값으로 다시 그린다(charts/PlotlyFigure 의 releaseDrawing).
// 수는 frontend 4-3 의 「무거운 화면 3개」 처음 값이다(합성 표본으로 잰 값은 갈래 기록 — 사내 메모리 답 뒤 다시 본다).
import { createStore } from 'zustand'

export const CHART_KEEP = 3

type RetentionState = {
  /** 그린 그림을 든 채 숨은 화면 — 최근 숨긴 것이 앞. */
  hidden: readonly string[]
  /** 그 화면이 그림을 든 채 숨었다(이미 있으면 맨 앞으로). */
  hide: (key: string) => void
  /** 그 화면이 다시 보이거나 탭이 닫혔다. */
  forget: (key: string) => void
}

export const chartRetention = createStore<RetentionState>()((set, get) => ({
  hidden: [],
  hide: (key) => set({ hidden: [key, ...get().hidden.filter((item) => item !== key)] }),
  forget: (key) => {
    if (get().hidden.includes(key)) set({ hidden: get().hidden.filter((item) => item !== key) })
  },
}))

/** 그림을 걷을 화면인가 — 최근 숨긴 차례가 CHART_KEEP 밖이면. */
export function released(hidden: readonly string[], key: string, keep: number = CHART_KEEP): boolean {
  const at = hidden.indexOf(key)
  return at >= keep
}

/** 그림 칸(DOM) → 걷기(걷었으면 참). PlotlyFigure · VegaFigure 가 단다 — 숨은 동안에는 ref 가 떨어져도 칸은 문서에 남아 칸으로 찾는다. */
export const chartReleases = new WeakMap<Element, () => boolean>()

/** 화면 칸 안의 그림을 모두 걷는다. 걷은 그림 수. */
export function releaseCharts(section: HTMLElement): number {
  let count = 0
  for (const element of section.querySelectorAll('.capa-chart-plot, .capa-vega-plot')) {
    if (chartReleases.get(element)?.()) count += 1
  }
  return count
}

/** 화면 칸에 그린 그림이 있나(숨길 때 예산 줄에 설지 가른다). 엔진이 그린 판(.main-svg)도 본다 — 그리는 사이에 숨으면 감싸개는
 *  「그림 됨」 표지를 세우지 않고 끝난다(PlotlyFigure step). */
export function holdsCharts(section: HTMLElement): boolean {
  return section.querySelector('.capa-chart[data-state="drawn"], .capa-chart-plot .main-svg') !== null
}

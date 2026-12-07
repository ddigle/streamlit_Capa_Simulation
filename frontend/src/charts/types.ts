// Purpose: 서버 그림 꼴(api/figures.py figure_payload) — Plotly.react 가 읽는 data · layout · config 에 chart(꼴 판 · 테마 · trace 종류 · 누름 꼴)를 더한 것.
export type Theme = 'light' | 'dark'

export type PlotlyData = Record<string, unknown> & { type?: string }
export type PlotlyLayout = Record<string, unknown> & {
  clickmode?: unknown
  hovermode?: unknown
  dragmode?: unknown
  width?: number
  height?: number
  title?: unknown
  template?: unknown
}
export type PlotlyConfig = Record<string, unknown>

export type ClickSpec = {
  kind: string
  fields: readonly string[]
  from: 'customdata-tail'
}

export type FigurePayload = {
  data: PlotlyData[]
  layout: PlotlyLayout
  config: PlotlyConfig
  chart: {
    schema: string
    theme: Theme
    traces: string[]
    click: ClickSpec | null
  }
}

/** 그림 자리(api/figures.py figure_slot — views-25) — 서버가 그림 덩이와 따로 먼저 싣는 높이(px) · 빈 글 · 못 그림 마크 두 칸 글.
 *  그림 그릇이 처음 열기 · 빈 · 못 그림 · 채움 넷을 이 높이 하나로 세운다. */
export type FigureSlot = {
  height: number
  empty: string | null
  /** 못 그림 마크의 알림 코드(data-code — 그 화면 마크와 같은 코드). */
  code: string
  mark: string
  next: string
}

/** 그림이 없는 동안 자리의 상태 — 받는 중(처음 열기) · 받은 답에 그림이 없음 · 받지 못함. */
export type SlotPhase = 'loading' | 'empty' | 'error'

/** plotly_click 의 점 하나에서 감싸개가 넘기는 값. */
export type ChartPoint = {
  curveNumber: number
  pointNumber: number | readonly number[] | null
  x: unknown
  y: unknown
  customdata: unknown
}

/** 감싸개가 쓰는 엔진의 겉 — plotly.js 3.7.0 의 쓰는 몫만. */
export type PlotlyEngine = {
  version: string
  react: (root: HTMLElement, data: PlotlyData[], layout: PlotlyLayout, config: PlotlyConfig) => Promise<unknown>
  relayout: (root: HTMLElement, update: Record<string, unknown>) => Promise<unknown>
  purge: (root: HTMLElement) => void
  Plots: { resize: (root: HTMLElement) => Promise<unknown> | void }
}

/** 엔진이 그린 뒤 그림 상자(div)에 다는 사건 고리. */
export type PlotlyRoot = HTMLDivElement & {
  on?: (name: string, handler: (event: unknown) => void) => void
  removeListener?: (name: string, handler: (event: unknown) => void) => void
}

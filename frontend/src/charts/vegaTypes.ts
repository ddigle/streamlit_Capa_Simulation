// Purpose: 서버 Altair 그림 꼴(api/vega_charts.py altair_payload) — 지금 앱 그림 칸과 같은 Vega-Lite 명세 · 자료(이름 → 행) · 그 테마의 Streamlit 그림 설정 · 표지.
// 감싸개(VegaFigure)는 Streamlit 브라우저 쪽 손질(폭 · 아래 여백 · 설정 깔기)만 하고 그린다.
import type { Theme } from './types.ts'

export type VegaSpec = Record<string, unknown> & {
  width?: unknown
  height?: unknown
  title?: unknown
  padding?: unknown
  config?: unknown
  datasets?: unknown
  vconcat?: unknown
}

export type VegaRow = Record<string, unknown>

/** vega-embed 부름 꼴 — Streamlit 1.63 ArrowVegaLiteChart 가 넘기는 것과 같은 몫만. */
export type VegaEmbedOptions = {
  ast?: boolean
  tooltip?: { disableDefaultStyle?: boolean }
  defaultStyle?: boolean
  actions?: boolean
}

export type VegaPayload = {
  spec: VegaSpec
  datasets: Record<string, VegaRow[]>
  config: Record<string, unknown>
  chart: {
    schema: string
    theme: Theme
    embed: VegaEmbedOptions
    padding_bottom: number
  }
}

/** 감싸개가 쓰는 vega View 의 몫. */
export type VegaView = {
  insert: (name: string, rows: readonly VegaRow[]) => VegaView
  width: (value: number) => VegaView
  resize: () => VegaView
  runAsync: () => Promise<VegaView>
}

export type VegaResult = { view: VegaView; finalize: () => void }

/** 감싸개가 쓰는 엔진의 겉 — vega-embed 7.1.0(vega 6.4.0 · vega-lite 6.4.3)의 쓰는 몫만. */
export type VegaEngine = {
  versions: { vega: string; vegaLite: string; vegaEmbed: string }
  embed: (root: HTMLElement, spec: VegaSpec, options: VegaEmbedOptions) => Promise<VegaResult>
}

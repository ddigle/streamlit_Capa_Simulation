// Purpose: 그림 바닥의 겉 — 화면은 여기서만 들인다. 그림 그릇(PlotlyFigure · VegaFigure · SlotState)은 공용 그림 틀(ui/kit/FigureFrame)만 부른다.
// 이 파일과 여기서 내보내는 모듈은 엔진(plotly.ts · vega.ts)을 정적으로 들이지 않는다
// (엔진은 loader.ts · vegaLoader.ts 의 import() 로만 — 첫 화면 묶음에 싣지 않는다).
export { PlotlyFigure, CHART_TEXT, type ChartDrawn, type ChartPress, type PlotlyFigureProps } from './PlotlyFigure.tsx'
export { firstHomeCellLink, homeCellLink, processDetailHref, HOME_CELL_LINK_FIELDS, type HomeCellLink } from './click.ts'
export { figureBlock, figureKey, figureSearch, useFigureBundle, useHeldFigure, type FigureBundle, type FigureQuery } from './useFigure.ts'
export { documentTheme, useDocumentTheme } from './theme.ts'
export { figureHeadStyle, useFigureHeadStyle } from './figureHead.ts'
export { REGISTERED_TRACES } from './traces.ts'
export { PLOTLY_JS_VERSION } from './version.ts'
export { loadPlotly } from './loader.ts'
export { VegaFigure, type VegaFigureProps } from './VegaFigure.tsx'
export { loadVega, VEGA_VERSIONS } from './vegaLoader.ts'
export type { ChartPoint, FigurePayload, FigureSlot, SlotPhase, Theme } from './types.ts'
export { SlotState } from './SlotState.tsx'
export type { VegaPayload } from './vegaTypes.ts'

/** 서버 그림 창구(api/figures.py ROUTES)와 덩이 id. */
export const FIGURE_ROUTES = {
  securementHeatmap: {
    path: '/figures/calculation-result/securement-heatmap',
    block: 'calculation_result@확보율/heatmap',
    empty: 'calculation_result@확보율/heatmap.empty',
  },
} as const

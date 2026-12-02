// Purpose: 서버 그림을 엔진에 넘길 꼴로 — 등록 밖 trace 를 막고, 엔진이 고쳐 쓰는 객체를 사본으로 떼고, 지금 앱의 Streamlit 그림 부품이 하던 손질을 더한다.
// 제목 굵게 · 폭(그림이 폭을 정했으면 그 폭 — width="content", 아니면 상자 폭 · 최소 150 — width="stretch") ·
// 높이(그림 값, 없으면 450) · 누름 그림이면 hovermode 'closest' · dragmode 'pan'(그림이 정하지 않았을 때).
// 누름은 고르기(점 흐리기) 없이 사건만 받는다(clickmode 'event' — 누르면 이동하므로). 테마 견본은 서버가 이미 구웠다.
import { isRegisteredTrace } from './traces.ts'
import type { FigurePayload, PlotlyConfig, PlotlyData, PlotlyLayout } from './types.ts'

/** Streamlit 이 높이 없는 그림에 주는 높이(px) · 상자 폭으로 그릴 때 가장 좁은 폭(px). */
export const DEFAULT_HEIGHT = 450
export const MIN_STRETCH_WIDTH = 150

/** 그릴 폭 — 그림이 폭을 정했으면 그 폭(가로 스크롤 그림), 아니면 상자 폭. */
export function figureWidth(payload: Pick<FigurePayload, 'layout'>, boxWidth: number): number {
  const fixed = payload.layout.width
  if (typeof fixed === 'number' && fixed > 0) return fixed
  return Math.max(Math.round(boxWidth), MIN_STRETCH_WIDTH)
}

export function figureHeight(payload: Pick<FigurePayload, 'layout'>): number {
  const height = payload.layout.height
  return typeof height === 'number' && height > 0 ? height : DEFAULT_HEIGHT
}

export type Prepared =
  | { ok: true; data: PlotlyData[]; layout: PlotlyLayout; config: PlotlyConfig; height: number }
  | { ok: false; unknown: string[] }

export function traceKinds(payload: Pick<FigurePayload, 'data'>): string[] {
  return [...new Set(payload.data.map((trace) => (typeof trace.type === 'string' ? trace.type : 'scatter')))].sort()
}

export function unknownTraces(payload: Pick<FigurePayload, 'data'>): string[] {
  return traceKinds(payload).filter((kind) => !isRegisteredTrace(kind))
}

function boldTitle(title: unknown): unknown {
  if (typeof title === 'string') return { text: `<b>${title}</b>` }
  if (title && typeof title === 'object') {
    const text = (title as { text?: unknown }).text
    return { ...(title as Record<string, unknown>), text: `<b>${String(text)}</b>` }
  }
  return title
}

/** 상자 폭(px)을 받는다. 0 이면 부르지 않는다(숨은 상자 — 글자 폭이 0 으로 재진다). */
export function prepareFigure(payload: FigurePayload, boxWidth: number): Prepared {
  const unknown = unknownTraces(payload)
  if (unknown.length > 0) return { ok: false, unknown }
  const layout = structuredClone(payload.layout)
  if ('title' in layout) layout.title = boldTitle(layout.title)
  const height = figureHeight(payload)
  layout.width = figureWidth(payload, boxWidth)
  layout.height = height
  if (payload.chart.click) {
    layout.clickmode = 'event'
    layout.hovermode ??= 'closest'
    layout.dragmode ??= 'pan'
  }
  return {
    ok: true,
    data: structuredClone(payload.data),
    layout,
    config: structuredClone(payload.config),
    height,
  }
}

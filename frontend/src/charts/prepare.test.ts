// Purpose: 시험 — 그림 준비.
import { describe, expect, it } from 'vitest'
import { DEFAULT_HEIGHT, MIN_STRETCH_WIDTH, figureWidth, prepareFigure, traceKinds, unknownTraces } from './prepare.ts'
import type { FigurePayload } from './types.ts'

function payload(extra: Partial<FigurePayload> = {}): FigurePayload {
  return {
    data: [{ type: 'heatmap', z: [[1, 2]] }],
    layout: { height: 300, template: { layout: { margin: { pad: 7 } } } },
    config: { displayModeBar: false },
    chart: { schema: 'capa-figure/1', theme: 'light', traces: ['heatmap'], click: null },
    ...extra,
  }
}

describe('그림 준비', () => {
  it('등록 밖 trace 는 그리지 않는다(엔진이 산점도로 조용히 바꿔 그리는 것을 막음)', () => {
    const bad = payload({ data: [{ type: 'sunburst' }, { type: 'bar' }, {}] })
    expect(traceKinds(bad)).toEqual(['bar', 'scatter', 'sunburst'])
    expect(unknownTraces(bad)).toEqual(['sunburst'])
    expect(prepareFigure(bad, 800)).toEqual({ ok: false, unknown: ['sunburst'] })
  })

  it('폭은 상자 폭, 높이는 그림 값(없으면 Streamlit 기본 450), 원본은 그대로 둔다', () => {
    const source = payload()
    const prepared = prepareFigure(source, 812.6)
    expect(prepared.ok).toBe(true)
    if (!prepared.ok) return
    expect(prepared.layout.width).toBe(813)
    expect(prepared.layout.height).toBe(300)
    prepared.layout.height = 1
    ;(prepared.data[0] as { z: number[][] }).z[0]![0] = 9
    expect(source.layout.height).toBe(300)
    expect((source.data[0] as { z: number[][] }).z[0]![0]).toBe(1)
    const noHeight = prepareFigure(payload({ layout: {} }), 100)
    expect(noHeight.ok && noHeight.layout.height).toBe(DEFAULT_HEIGHT)
  })

  it('제목은 Streamlit 처럼 굵게, 제목이 없으면 칸을 만들지 않는다', () => {
    const titled = prepareFigure(payload({ layout: { title: { text: '확보율', x: 0.1 } } }), 100)
    expect(titled.ok && titled.layout.title).toEqual({ text: '<b>확보율</b>', x: 0.1 })
    const plain = prepareFigure(payload(), 100)
    expect(plain.ok && 'title' in plain.layout).toBe(false)
  })

  it('그림이 폭을 정했으면 그 폭(가로 스크롤 그림 — width="content"), 아니면 상자 폭 · 최소 150', () => {
    expect(figureWidth(payload({ layout: { width: 3900 } }), 800)).toBe(3900)
    expect(figureWidth(payload(), 80)).toBe(MIN_STRETCH_WIDTH)
    const fixed = prepareFigure(payload({ layout: { width: 3900, height: 239 } }), 800)
    expect(fixed.ok && fixed.layout.width).toBe(3900)
  })

  it('누름 그림은 고르기 없이 사건만 받고(clickmode event), 그림이 안 정한 hover · drag 는 Streamlit 처럼 채운다', () => {
    const click = { kind: 'home_cell', fields: [], from: 'customdata-tail' as const }
    const chart = { schema: 's', theme: 'light' as const, traces: ['bar'], click }
    const linked = prepareFigure(payload({ chart, layout: { hovermode: 'x' } }), 500)
    expect(linked.ok && [linked.layout.clickmode, linked.layout.hovermode, linked.layout.dragmode]).toEqual(['event', 'x', 'pan'])
    const plain = prepareFigure(payload(), 500)
    expect(plain.ok && 'clickmode' in plain.layout).toBe(false)
  })
})

// Purpose: 시험 — 새 그림을 기다리는 동안 · 받지 못했을 때 앞 그림 남기기(T12).
import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { FigurePayload } from './types.ts'
import { useHeldFigure } from './useFigure.ts'

function figure(height: number): FigurePayload {
  return {
    data: [],
    layout: { height },
    config: {},
    chart: { schema: 'capa-figure/1', theme: 'light', traces: [], click: null },
  }
}

describe('앞 그림 남기기', () => {
  it('처음 열기(앞 그림 없음)는 받는 동안에도 빈 자리다', () => {
    const view = renderHook(() => useHeldFigure(null, true))
    expect(view.result.current).toEqual({ figure: null, stale: false })
  })

  it('받는 동안 · 받지 못한 동안 앞 그림을 흐림 표지와 함께 남긴다', () => {
    const first = figure(320)
    const view = renderHook(({ shown, waiting }) => useHeldFigure(shown, waiting), {
      initialProps: { shown: first as FigurePayload | null, waiting: false },
    })
    expect(view.result.current).toEqual({ figure: first, stale: false })
    // 앞 답을 둔 채 다시 받기(keepPreviousData) — 같은 그림이 흐림 표지와 선다.
    view.rerender({ shown: first, waiting: true })
    expect(view.result.current).toEqual({ figure: first, stale: true })
    // 새 키를 받지 못함 — 답은 비었지만 앞 그림을 남긴다.
    view.rerender({ shown: null, waiting: true })
    expect(view.result.current).toEqual({ figure: first, stale: true })
    const next = figure(300)
    view.rerender({ shown: next, waiting: false })
    expect(view.result.current).toEqual({ figure: next, stale: false })
  })

  it('받은 답에 그림이 정말 없으면 앞 그림도 놓고, 그 뒤 다시 받는 동안에도 되살리지 않는다', () => {
    const first = figure(320)
    const view = renderHook(({ shown, waiting }) => useHeldFigure(shown, waiting), {
      initialProps: { shown: first as FigurePayload | null, waiting: false },
    })
    view.rerender({ shown: null, waiting: false })
    expect(view.result.current).toEqual({ figure: null, stale: false })
    view.rerender({ shown: null, waiting: true })
    expect(view.result.current).toEqual({ figure: null, stale: false })
  })
})

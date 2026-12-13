// Purpose: 시험 — 그림 감싸개.
import { act, cleanup, render, screen } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CHART_TEXT, PlotlyFigure, type ChartPress } from './PlotlyFigure.tsx'
import type { ChartPoint, FigurePayload, PlotlyEngine } from './types.ts'
import { chartReleases } from '../shell/chartRetention.ts'

type Observed = { callback: ResizeObserverCallback; target: Element | null }
const observers: Observed[] = []

class FakeResizeObserver {
  private readonly item: Observed
  constructor(callback: ResizeObserverCallback) {
    this.item = { callback, target: null }
    observers.push(this.item)
  }
  observe(target: Element) {
    this.item.target = target
  }
  unobserve() {}
  disconnect() {
    this.item.target = null
  }
}

/** 상자 폭이 바뀐 것처럼 관찰자를 부른다(0 = 숨은 탭). */
async function resize(width: number) {
  await act(async () => {
    for (const item of observers) {
      if (!item.target) continue
      const entry = { contentRect: { width, height: 300 }, target: item.target } as unknown as ResizeObserverEntry
      item.callback([entry], {} as ResizeObserver)
    }
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

type Layout = Record<string, unknown>

function fakeEngine() {
  const handlers: Record<string, (event: unknown) => void> = {}
  const engine = {
    version: '3.7.0',
    react: vi.fn<(root: HTMLElement & { on?: unknown; removeListener?: unknown }, data: unknown, layout: Layout) => Promise<void>>(
      async (root) => {
        root.on = (name: string, handler: (event: unknown) => void) => {
          handlers[name] = handler
        }
        root.removeListener = (name: string, handler: (event: unknown) => void) => {
          if (handlers[name] === handler) delete handlers[name]
        }
      },
    ),
    relayout: vi.fn<(root: HTMLElement, update: Layout) => Promise<void>>(async () => undefined),
    purge: vi.fn<(root: HTMLElement) => void>(),
    Plots: { resize: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined) },
  }
  return { engine: engine as unknown as PlotlyEngine & typeof engine, handlers }
}

function figure(theme: 'light' | 'dark', extra: Partial<FigurePayload> = {}): FigurePayload {
  return {
    data: [{ type: 'heatmap', z: [[1]] }],
    layout: { height: 320, paper_bgcolor: theme === 'dark' ? 'dark-canvas' : 'light-canvas' },
    config: { displayModeBar: false },
    chart: { schema: 'capa-figure/1', theme, traces: ['heatmap'], click: null },
    ...extra,
  }
}

beforeEach(() => {
  observers.length = 0
  vi.stubGlobal('ResizeObserver', FakeResizeObserver)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('그림 감싸개', () => {
  it('숨은 상자(폭 0)에서는 엔진도 받지 않고, 보이면 상자 폭으로 그린다', async () => {
    const { engine } = fakeEngine()
    const load = vi.fn<() => Promise<PlotlyEngine>>(async () => engine)
    const view = render(<PlotlyFigure figure={figure('light')} label="확보율 히트맵" loadEngine={load} />)
    await resize(0)
    expect(load).not.toHaveBeenCalled()
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('waiting')
    await resize(900)
    expect(load).toHaveBeenCalledTimes(1)
    expect(engine.react).toHaveBeenCalledTimes(1)
    const layout = engine.react.mock.calls[0]![2]
    expect(layout.width).toBe(900)
    expect(layout.height).toBe(320)
    expect(screen.getByRole('figure', { name: '확보율 히트맵' })).toBeTruthy()
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('drawn')
  })

  it('폭이 바뀌면 다시 짓지 않고 폭만 고치고, 숨었다 같은 폭으로 보이면 한 번 다시 맞춘다', async () => {
    const { engine } = fakeEngine()
    render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={async () => engine} />)
    await resize(900)
    await resize(700)
    expect(engine.react).toHaveBeenCalledTimes(1)
    expect(engine.relayout).toHaveBeenCalledWith(expect.anything(), { width: 700 })
    await resize(0)
    await resize(700)
    expect(engine.Plots.resize).toHaveBeenCalledTimes(1)
    expect(engine.react).toHaveBeenCalledTimes(1)
  })

  it('테마가 바뀐 그림이 오면 다시 그리고, 숨은 동안 온 그림은 보일 때 그린다', async () => {
    const { engine } = fakeEngine()
    const view = render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={async () => engine} />)
    await resize(800)
    view.rerender(<PlotlyFigure figure={figure('dark')} label="그림" loadEngine={async () => engine} />)
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(2)
    expect(engine.react.mock.calls[1]![2].paper_bgcolor).toBe('dark-canvas')
    await resize(0)
    view.rerender(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={async () => engine} />)
    await resize(0)
    expect(engine.react).toHaveBeenCalledTimes(2)
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(3)
  })

  it('그림이 폭을 정했으면(가로 스크롤 그림) 그림 상자도 그 폭이고 상자 폭과 상관없이 그 폭으로 그린다', async () => {
    const { engine } = fakeEngine()
    const wide = figure('light', { layout: { height: 300, width: 3900 } })
    const view = render(<PlotlyFigure figure={wide} label="HOME 월 그림" loadEngine={async () => engine} />)
    await resize(800)
    const plot = view.container.querySelector<HTMLElement>('.capa-chart-plot')
    expect(plot?.style.width).toBe('3900px')
    expect(plot?.style.maxWidth).toBe('')
    expect(engine.react.mock.calls[0]![2].width).toBe(3900)
    await resize(600)
    expect(engine.relayout).not.toHaveBeenCalled()
    view.rerender(<PlotlyFigure figure={figure('light')} label="HOME 월 그림" loadEngine={async () => engine} />)
    expect(view.container.querySelector<HTMLElement>('.capa-chart-plot')?.style.width).toBe('')
  })

  it('등록 밖 trace 는 오류 칸으로 알리고 엔진을 받지 않는다', async () => {
    const { engine } = fakeEngine()
    const load = vi.fn<() => Promise<PlotlyEngine>>(async () => engine)
    render(<PlotlyFigure figure={figure('light', { data: [{ type: 'sunburst' }] })} label="그림" loadEngine={load} />)
    await resize(800)
    expect(screen.getByRole('alert').textContent).toContain('sunburst')
    expect(load).not.toHaveBeenCalled()
  })

  it('엔진을 못 받으면 오류 칸', async () => {
    render(
      <PlotlyFigure
        figure={figure('light')}
        label="그림"
        loadEngine={async () => {
          throw new Error('offline')
        }}
      />,
    )
    await resize(800)
    expect(screen.getByRole('alert').textContent).toContain('그림 엔진')
  })

  it('그린 뒤 그림이 없어지면(빈 덩이) 앞 그림을 걷고 기다림으로 돌아가며, 다시 오면 새로 그린다', async () => {
    const { engine } = fakeEngine()
    const load = async () => engine
    const view = render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={load} />)
    await resize(800)
    view.rerender(<PlotlyFigure figure={null} label="그림" loadEngine={load} />)
    await resize(800)
    expect(engine.purge).toHaveBeenCalledTimes(1)
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('waiting')
    view.rerender(<PlotlyFigure figure={figure('dark')} label="그림" loadEngine={load} />)
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(2)
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('drawn')
  })

  it('엔진이 그림을 거절하면 오류 칸을 내고, 다음 그림이 그려지면 걷는다', async () => {
    const { engine } = fakeEngine()
    const draw = engine.react.getMockImplementation()!
    engine.react.mockImplementationOnce(async () => {
      throw new Error('bad figure')
    })
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {})
    const load = async () => engine
    const view = render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={load} />)
    await resize(800)
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('alert').textContent).toBe(CHART_TEXT.drawFailed)
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('error')
    engine.react.mockImplementation(draw)
    view.rerender(<PlotlyFigure figure={figure('dark')} label="그림" loadEngine={load} />)
    await resize(800)
    expect(screen.queryByRole('alert')).toBeNull()
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('drawn')
    errors.mockRestore()
  })

  it('누름을 넘기고 HOME 칸이면 이동 정보를 같이 읽는다', async () => {
    const { engine, handlers } = fakeEngine()
    const presses: ChartPress[] = []
    const click = { kind: 'home_cell', fields: [], from: 'customdata-tail' as const }
    render(
      <PlotlyFigure
        figure={figure('light', { chart: { schema: 's', theme: 'light', traces: ['bar'], click }, data: [{ type: 'bar' }] })}
        label="그림"
        loadEngine={async () => engine}
        onPress={(press) => presses.push(press)}
      />,
    )
    await resize(800)
    handlers.plotly_click?.({
      points: [{ curveNumber: 2, pointNumber: 5, x: '27.03', y: 1, customdata: ['hover', 'Mold', 202703, 1, 1, 1, 1, 0] }],
    })
    expect(presses).toHaveLength(1)
    expect(presses[0]!.points[0]).toMatchObject({ curveNumber: 2, pointNumber: 5, x: '27.03' })
    expect(presses[0]!.link).toMatchObject({ process: 'Mold', month: 202703 })
  })

  it('올림 · 떠남을 넘긴다(올림은 점 꼴 그대로)', async () => {
    const { engine, handlers } = fakeEngine()
    const hovered: ChartPoint[][] = []
    let left = 0
    render(
      <PlotlyFigure
        figure={figure('light')}
        label="그림"
        loadEngine={async () => engine}
        onHover={(points) => hovered.push(points)}
        onUnhover={() => (left += 1)}
      />,
    )
    await resize(800)
    handlers.plotly_hover?.({ points: [{ curveNumber: 0, pointIndex: 4, x: 1, y: 72.5, customdata: ['26.12', 'DEMO-공정 A'] }] })
    expect(hovered).toEqual([[{ curveNumber: 0, pointNumber: 4, x: 1, y: 72.5, customdata: ['26.12', 'DEMO-공정 A'] }]])
    handlers.plotly_unhover?.({ points: [] })
    expect(left).toBe(1)
  })

  it('누름 · 올림 · 떠남 귀는 다시 그린 뒤에도 · 숨겼다 보인 뒤에도 하나씩만 붙는다', async () => {
    const active: Record<string, ((event: unknown) => void)[]> = {}
    const engine = {
      version: '3.7.0',
      react: vi.fn<(root: HTMLElement & { on?: unknown; removeListener?: unknown }) => Promise<void>>(async (root) => {
        root.on = (name: string, handler: (event: unknown) => void) => {
          ;(active[name] ??= []).push(handler)
        }
        root.removeListener = (name: string, handler: (event: unknown) => void) => {
          active[name] = (active[name] ?? []).filter((item) => item !== handler)
        }
      }),
      relayout: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined),
      purge: vi.fn<(root: HTMLElement) => void>(),
      Plots: { resize: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined) },
    } as unknown as PlotlyEngine & { react: ReturnType<typeof vi.fn> }
    const hovered: number[] = []
    const ui = (shown: FigurePayload, mode: 'visible' | 'hidden' = 'visible') => (
      <Activity mode={mode}>
        <PlotlyFigure figure={shown} label="그림" loadEngine={async () => engine} onHover={() => hovered.push(1)} onUnhover={() => undefined} />
      </Activity>
    )
    const view = render(ui(figure('light')))
    await resize(800)
    view.rerender(ui(figure('dark')))
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(2)
    const counts = () => Object.fromEntries(['plotly_click', 'plotly_hover', 'plotly_unhover'].map((name) => [name, active[name]?.length ?? 0]))
    expect(counts()).toEqual({ plotly_click: 1, plotly_hover: 1, plotly_unhover: 1 })
    view.rerender(ui(figure('dark'), 'hidden'))
    await resize(0)
    expect(counts()).toEqual({ plotly_click: 0, plotly_hover: 0, plotly_unhover: 0 })
    view.rerender(ui(figure('dark')))
    await resize(800)
    expect(counts()).toEqual({ plotly_click: 1, plotly_hover: 1, plotly_unhover: 1 })
    active.plotly_hover?.[0]?.({ points: [] })
    expect(hovered).toEqual([1])
  })

  it('바깥 틀이 탭을 숨겼다(<Activity hidden>) 다시 보이면 걷지도 다시 짓지도 않고 한 번만 맞추며, 숨은 동안 귀를 뗀다', async () => {
    const { engine, handlers } = fakeEngine()
    const presses: ChartPress[] = []
    // 쿼리 캐시가 주는 그림처럼 같은 객체 하나(숨겼다 보여도 그대로다).
    const shown = figure('light')
    const ui = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <PlotlyFigure figure={shown} label="그림" loadEngine={async () => engine} onPress={(press) => presses.push(press)} />
      </Activity>
    )
    const view = render(ui('visible'))
    await resize(800)
    expect(handlers.plotly_click).toBeTypeOf('function')
    view.rerender(ui('hidden'))
    await resize(0)
    expect(engine.purge).not.toHaveBeenCalled()
    expect(handlers.plotly_click).toBeUndefined()
    view.rerender(ui('visible'))
    await resize(800)
    expect({ react: engine.react.mock.calls.length, purge: engine.purge.mock.calls.length, resize: engine.Plots.resize.mock.calls.length }).toEqual({
      react: 1,
      purge: 0,
      resize: 1,
    })
    handlers.plotly_click?.({ points: [{ curveNumber: 0, pointNumber: 0, x: 'a', y: 'b' }] })
    expect(presses).toHaveLength(1)
    view.unmount()
    expect(engine.purge).toHaveBeenCalledTimes(1)
  })

  it('그림 예산이 숨은 그림을 걷으면(칸의 걷기) 엔진 그림만 걷고, 다시 보이면 같은 그림 값으로 처음부터 다시 그린다', async () => {
    const { engine, handlers } = fakeEngine()
    const shown = figure('light')
    const ui = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <PlotlyFigure figure={shown} label="그림" loadEngine={async () => engine} />
      </Activity>
    )
    const view = render(ui('visible'))
    await resize(800)
    const plot = view.container.querySelector('.capa-chart-plot')
    view.rerender(ui('hidden'))
    await resize(0)
    expect(plot && chartReleases.get(plot)?.()).toBe(true)
    expect(engine.purge).toHaveBeenCalledTimes(1)
    expect(plot && chartReleases.get(plot)?.()).toBe(false)
    view.rerender(ui('visible'))
    await resize(800)
    expect(engine.react).toHaveBeenCalledTimes(2)
    expect(handlers.plotly_click).toBeTypeOf('function')
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('drawn')
  })

  it('숨긴 채 닫힌 탭은 감싸개가 알 길이 없다 — 걷기는 바깥 틀의 닫힘 알림 몫(effect 는 숨길 때 이미 정리됨)', async () => {
    const { engine } = fakeEngine()
    const shown = figure('light')
    const ui = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <PlotlyFigure figure={shown} label="그림" loadEngine={async () => engine} />
      </Activity>
    )
    const view = render(ui('visible'))
    await resize(800)
    view.rerender(ui('hidden'))
    view.unmount()
    expect(engine.purge).not.toHaveBeenCalled()
  })

  it('그리지 못해도 그림 칸 높이는 그림 값 높이 그대로 — 남은 그림은 흐리고 까닭은 그 위에 얹는다(T12)', async () => {
    const { engine } = fakeEngine()
    const draw = engine.react.getMockImplementation()!
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {})
    const load = async () => engine
    const view = render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={load} />)
    await resize(800)
    const box = view.container.querySelector<HTMLElement>('.capa-chart')!
    const plot = view.container.querySelector<HTMLElement>('.capa-chart-plot')!
    expect(box.style.minHeight).toBe('320px')
    engine.react.mockImplementationOnce(async () => {
      throw new Error('bad figure')
    })
    view.rerender(<PlotlyFigure figure={figure('dark')} label="그림" loadEngine={load} />)
    await resize(800)
    expect(box.getAttribute('data-state')).toBe('error')
    expect(box.style.minHeight).toBe('320px')
    expect(plot.hidden).toBe(false)
    expect(plot.getAttribute('data-stale')).toBe('true')
    expect(screen.getByRole('alert').textContent).toBe(CHART_TEXT.drawFailed)
    engine.react.mockImplementation(draw)
    view.rerender(<PlotlyFigure figure={figure('light', { layout: { height: 300 } })} label="그림" loadEngine={load} />)
    await resize(800)
    expect(plot.getAttribute('data-stale')).toBeNull()
    expect(box.style.minHeight).toBe('300px')
    errors.mockRestore()
  })

  it('엔진을 못 받아도 칸 높이를 지킨다(까닭 한 줄은 얹힘)', async () => {
    const view = render(
      <PlotlyFigure
        figure={figure('light')}
        label="그림"
        loadEngine={async () => {
          throw new Error('offline')
        }}
      />,
    )
    await resize(800)
    expect(view.container.querySelector<HTMLElement>('.capa-chart')?.style.minHeight).toBe('320px')
    expect(screen.getByRole('alert').textContent).toBe(CHART_TEXT.engineFailed)
  })

  it('앞 그림이면(stale) 그린 그림을 흐리고 다시 그리지 않으며, 바깥이 알린 문제는 칸 위에 얹는다', async () => {
    const { engine } = fakeEngine()
    const load = async () => engine
    const shown = figure('light')
    const view = render(<PlotlyFigure figure={shown} label="그림" loadEngine={load} />)
    await resize(800)
    const plot = view.container.querySelector<HTMLElement>('.capa-chart-plot')!
    expect(plot.getAttribute('data-stale')).toBeNull()
    view.rerender(<PlotlyFigure figure={shown} stale problem="그림을 받지 못했습니다" label="그림" loadEngine={load} />)
    await resize(800)
    expect(plot.getAttribute('data-stale')).toBe('true')
    expect(screen.getByRole('alert').textContent).toBe('그림을 받지 못했습니다')
    expect(view.container.querySelector<HTMLElement>('.capa-chart')?.style.minHeight).toBe('320px')
    expect(engine.react).toHaveBeenCalledTimes(1)
    view.rerender(<PlotlyFigure figure={shown} label="그림" loadEngine={load} />)
    expect(plot.getAttribute('data-stale')).toBeNull()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('떠나면 엔진 그림을 걷는다', async () => {
    const { engine } = fakeEngine()
    const view = render(<PlotlyFigure figure={figure('light')} label="그림" loadEngine={async () => engine} />)
    await resize(800)
    view.unmount()
    expect(engine.purge).toHaveBeenCalledTimes(1)
  })
})

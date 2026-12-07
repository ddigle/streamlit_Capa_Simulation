// Purpose: 시험 — 그림 자리(views-25): 서버가 먼저 실은 높이로 처음 열기 · 빈 · 못 그림 · 채움 넷이 같은 높이이고, 자리를 주지 않으면 지금 꼴 그대로이며, 자리 그릇이 선 동안에도 그리기 상자가 붙어 있어 그림이 오면 그린다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PlotlyFigure } from './PlotlyFigure.tsx'
import type { FigurePayload, FigureSlot, PlotlyEngine, SlotPhase } from './types.ts'
import { VegaFigure } from './VegaFigure.tsx'
import type { VegaPayload } from './vegaTypes.ts'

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

function fakeEngine() {
  const engine = {
    version: '3.7.0',
    react: vi.fn<(root: HTMLElement, data: unknown, layout: Record<string, unknown>) => Promise<void>>(async () => undefined),
    relayout: vi.fn<(root: HTMLElement, update: Record<string, unknown>) => Promise<void>>(async () => undefined),
    purge: vi.fn<(root: HTMLElement) => void>(),
    Plots: { resize: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined) },
  }
  return engine as unknown as PlotlyEngine & typeof engine
}

// 서버 figure_slot 꼴 — 「주차별」 그림 높이 340 · 지금 앱 빈 글 · 마크 두 칸 글(합성).
const SLOT: FigureSlot = { height: 340, empty: '기록이 없습니다.', code: 'RS-01', mark: '데이터 Error', next: 'Alarm 확인 필요' }

function weekly(): FigurePayload {
  return {
    data: [{ type: 'scatter', x: [0, 1], y: [826, 838] }],
    layout: { height: 340 },
    config: {},
    chart: { schema: 'capa-figure/1', theme: 'light', traces: ['scatter'], click: null },
  }
}

/** 그림 상자와 그 안 상태 그릇의 최소 높이 — 둘 다 같은 자리 높이를 지킨다. */
function heights(container: HTMLElement): { box: string; inner: string | null } {
  const box = container.querySelector('figure.capa-chart') as HTMLElement
  const inner = box.querySelector(':scope > .capa-state-box, :scope > .st-slot') as HTMLElement | null
  return { box: box.style.minHeight, inner: inner ? inner.style.minHeight : null }
}

beforeEach(() => {
  observers.length = 0
  vi.stubGlobal('ResizeObserver', FakeResizeObserver)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('그림 자리 — Plotly 그림 그릇', () => {
  it('자리를 주지 않으면 지금 꼴 그대로 — 그림이 없으면 높이 없음 · 그리기 상자 하나', () => {
    const view = render(<PlotlyFigure figure={null} label="주차별 누적 진척" />)
    expect(view.container.innerHTML).toBe(
      '<figure class="capa-chart" aria-label="주차별 누적 진척" data-state="waiting"><div class="capa-chart-plot"></div></figure>',
    )
  })

  it('처음 열기 · 빈 · 못 그림 셋이 서버가 먼저 실은 같은 높이(340px)로 선다', () => {
    const phases: SlotPhase[] = ['loading', 'empty', 'error']
    const seen = phases.map((phase) => {
      const view = render(<PlotlyFigure figure={null} slot={SLOT} phase={phase} label="주차별 누적 진척" />)
      const out = heights(view.container)
      cleanup()
      return out
    })
    expect(seen).toEqual([
      { box: '340px', inner: '340px' },
      { box: '340px', inner: '340px' },
      { box: '340px', inner: '340px' },
    ])
  })

  it('받는 중은 빈 자리(스피너 없음) · 빈은 점선 자리 + 지금 앱 빈 글 한 줄 · 못 그림은 마크 둘뿐(까닭 글 없음)', () => {
    const loading = render(<PlotlyFigure figure={null} slot={SLOT} label="그림" />).container
    const busy = loading.querySelector('.capa-state-box') as HTMLElement
    expect(busy.dataset['state']).toBe('loading')
    expect(busy.textContent).toBe('')
    cleanup()
    const empty = render(<PlotlyFigure figure={null} slot={SLOT} phase="empty" label="그림" />).container
    const dotted = empty.querySelector('section.st-slot') as HTMLElement
    expect(dotted.textContent).toBe('기록이 없습니다.')
    expect(empty.querySelector('.capa-data-error-mark')).toBeNull()
    cleanup()
    const failed = render(<PlotlyFigure figure={null} slot={SLOT} phase="error" label="그림" />).container
    const box = failed.querySelector('.capa-state-box') as HTMLElement
    expect(box.dataset['state']).toBe('error')
    expect(box.textContent).toBe('!데이터 ErrorAlarm 확인 필요')
    expect((failed.querySelector('.capa-data-error-mark') as HTMLElement).dataset['code']).toBe('RS-01')
    expect(failed.querySelector('.capa-chart-problem')).toBeNull()
  })

  it('자리 그릇이 선 동안에도 그리기 상자는 붙어 있어 그림이 오면 그리고 그릇은 걷힌다 — 채움 높이도 같다', async () => {
    const engine = fakeEngine()
    const view = render(<PlotlyFigure figure={null} slot={SLOT} label="주차별 누적 진척" loadEngine={async () => engine} />)
    await resize(900)
    expect(engine.react).not.toHaveBeenCalled()
    const shown = weekly()
    view.rerender(<PlotlyFigure figure={shown} slot={SLOT} label="주차별 누적 진척" loadEngine={async () => engine} />)
    await resize(900)
    expect(engine.react).toHaveBeenCalledTimes(1)
    expect(engine.react.mock.calls[0]?.[0]).toBe(view.container.querySelector('.capa-chart-plot'))
    expect(heights(view.container)).toEqual({ box: '340px', inner: null })
    expect(view.container.querySelector('.capa-chart')?.getAttribute('data-state')).toBe('drawn')
  })
})

describe('그림 자리 — Altair 그림 그릇', () => {
  it('자리를 주지 않으면 지금 꼴 그대로 · 주면 그림 없는 세 상태가 같은 높이', () => {
    const plain = render(<VegaFigure payload={null} label="주차별 가용" />)
    expect(plain.container.innerHTML).toBe(
      '<figure class="capa-chart capa-vega" aria-label="주차별 가용" data-state="waiting"><div class="capa-vega-plot"></div></figure>',
    )
    cleanup()
    const seen = (['loading', 'empty', 'error'] as const).map((phase) => {
      const view = render(<VegaFigure payload={null} slot={{ ...SLOT, height: 260 }} phase={phase} label="주차별 가용" />)
      const out = heights(view.container)
      cleanup()
      return out
    })
    expect(seen.every((item) => item.box === '260px' && item.inner === '260px')).toBe(true)
  })

  it('그림이 있으면 그림 값 높이 · 자리 그릇 없음', () => {
    const payload = {
      spec: { height: 260 },
      datasets: {},
      config: {},
      chart: { schema: 'capa-vega/1', theme: 'light' },
    } as unknown as VegaPayload
    const view = render(<VegaFigure payload={payload} slot={{ ...SLOT, height: 260 }} label="주차별 가용" />)
    expect(heights(view.container)).toEqual({ box: '260px', inner: null })
  })
})

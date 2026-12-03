// Purpose: 시험 — Altair 그림 감싸개.
import { act, cleanup, render, screen } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { holdsCharts, releaseCharts } from '../shell/chartRetention.ts'
import { CHART_TEXT } from './PlotlyFigure.tsx'
import { VegaFigure, vegaFontsReady } from './VegaFigure.tsx'
import type { VegaEmbedOptions, VegaEngine, VegaPayload, VegaRow, VegaSpec, VegaView } from './vegaTypes.ts'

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
  const calls: string[] = []
  const inserted: [string, readonly VegaRow[]][] = []
  const widths: number[] = []
  const view: VegaView = {
    insert: (name, rows) => {
      calls.push('insert')
      inserted.push([name, rows])
      return view
    },
    width: (value) => {
      widths.push(value)
      return view
    },
    resize: () => {
      calls.push('resize')
      return view
    },
    runAsync: async () => {
      calls.push('run')
      return view
    },
  }
  const finalize = vi.fn<() => void>()
  const embed = vi.fn<(root: HTMLElement, spec: VegaSpec, options: VegaEmbedOptions) => Promise<{ view: VegaView; finalize: () => void }>>(
    async (root) => {
      calls.push('embed')
      root.classList.add('vega-embed')
      return { view, finalize }
    },
  )
  const engine: VegaEngine = { versions: { vega: '6.4.0', vegaLite: '6.4.3', vegaEmbed: '7.1.0' }, embed }
  return { engine, embed, finalize, calls, inserted, widths }
}

function payload(theme: 'light' | 'dark'): VegaPayload {
  return {
    spec: { data: { name: 'abc' }, mark: { type: 'bar' }, height: 300 },
    datasets: { abc: [{ Weeknum: '26-W45', 상태: '가용대수', 대수: 10.5 }] },
    config: { background: theme === 'dark' ? 'dark-bg' : 'light-bg' },
    chart: {
      schema: 'capa-vega/1',
      theme,
      embed: { ast: true, tooltip: { disableDefaultStyle: true }, defaultStyle: false, actions: false },
      padding_bottom: 20,
    },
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

describe('Altair 그림 감싸개', () => {
  it('숨은 상자(폭 0)에서는 엔진도 받지 않고, 보이면 칸 폭 명세로 그린 뒤 자료를 넣고 크기를 맞춘다(Streamlit 과 같은 차례)', async () => {
    const fake = fakeEngine()
    const load = vi.fn<() => Promise<VegaEngine>>(async () => fake.engine)
    const view = render(<VegaFigure payload={payload('light')} label="주차별 설비 현황" loadEngine={load} />)
    await resize(0)
    expect(load).not.toHaveBeenCalled()
    expect(view.container.querySelector('.capa-vega')?.getAttribute('data-state')).toBe('waiting')
    await resize(900)
    expect(load).toHaveBeenCalledTimes(1)
    const [, spec, options] = fake.embed.mock.calls[0]!
    expect(spec.width).toBe(900)
    expect(spec.padding).toEqual({ bottom: 20 })
    expect(spec.config).toEqual({ background: 'light-bg' })
    expect(options).toEqual({ ast: true, tooltip: { disableDefaultStyle: true }, defaultStyle: false, actions: false })
    expect(fake.inserted).toEqual([['abc', [{ Weeknum: '26-W45', 상태: '가용대수', 대수: 10.5 }]]])
    expect(fake.calls).toEqual(['embed', 'insert', 'run', 'resize', 'run'])
    expect(screen.getByRole('figure', { name: '주차별 설비 현황' })).toBeTruthy()
    expect(view.container.querySelector('.capa-vega')?.getAttribute('data-state')).toBe('drawn')
    // 그리기 전 자리 높이는 명세 높이.
    expect((view.container.querySelector('.capa-vega') as HTMLElement).style.minHeight).toBe('300px')
  })

  it('폭이 바뀌면 다시 그리지 않고 view 폭만 고치고, 숨었다 같은 폭으로 보이면 한 번 다시 맞춘다', async () => {
    const fake = fakeEngine()
    render(<VegaFigure payload={payload('light')} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    await resize(700)
    expect(fake.embed).toHaveBeenCalledTimes(1)
    expect(fake.widths).toEqual([700])
    const before = fake.calls.length
    await resize(0)
    await resize(700)
    expect(fake.embed).toHaveBeenCalledTimes(1)
    expect(fake.calls.slice(before)).toEqual(['resize', 'run'])
  })

  it('테마가 바뀐 그림이 오면 앞 그림을 걷고 다시 그린다', async () => {
    const fake = fakeEngine()
    const view = render(<VegaFigure payload={payload('light')} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    view.rerender(<VegaFigure payload={payload('dark')} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    expect(fake.embed).toHaveBeenCalledTimes(2)
    expect(fake.finalize).toHaveBeenCalledTimes(1)
    expect(fake.embed.mock.calls[1]![1].config).toEqual({ background: 'dark-bg' })
    expect(view.container.querySelector('.capa-vega')?.getAttribute('data-theme')).toBe('dark')
  })

  it('떠난 탭(<Activity hidden>)은 그림을 살려 두고, 진짜로 빠지면 걷는다', async () => {
    const fake = fakeEngine()
    const same = payload('light')
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <VegaFigure payload={same} label="그림" loadEngine={async () => fake.engine} />
      </Activity>
    )
    const view = render(tree('visible'))
    await resize(900)
    view.rerender(tree('hidden'))
    await resize(0)
    expect(fake.finalize).not.toHaveBeenCalled()
    view.rerender(tree('visible'))
    await resize(900)
    expect(fake.embed).toHaveBeenCalledTimes(1)
    view.unmount()
    expect(fake.finalize).toHaveBeenCalledTimes(1)
  })

  it('그림 예산(L05)이 숨은 화면의 그림만 걷으면 엔진 view 를 걷고, 다시 보이면 같은 그림을 처음부터 다시 그린다', async () => {
    const fake = fakeEngine()
    const same = payload('light')
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <section data-testid="screen">
          <VegaFigure payload={same} label="그림" loadEngine={async () => fake.engine} />
        </section>
      </Activity>
    )
    const view = render(tree('visible'))
    await resize(900)
    view.rerender(tree('hidden'))
    await resize(0)
    const section = view.container.querySelector('section') as HTMLElement
    expect(holdsCharts(section)).toBe(true)
    expect(releaseCharts(section)).toBe(1)
    expect(fake.finalize).toHaveBeenCalledTimes(1)
    expect(section.querySelector('.capa-vega-plot')?.childElementCount).toBe(0)
    // 이미 걷은 그림은 다시 걷지 않는다.
    expect(releaseCharts(section)).toBe(0)
    view.rerender(tree('visible'))
    await resize(900)
    expect(fake.embed).toHaveBeenCalledTimes(2)
    expect(view.container.querySelector('.capa-vega')?.getAttribute('data-state')).toBe('drawn')
  })

  it('엔진을 못 받거나 그리기가 넘어지면 까닭 한 줄을 보이고 같은 그림은 다시 그리지 않는다', async () => {
    const errors = vi.spyOn(console, 'error').mockImplementation(() => {})
    const failing = render(<VegaFigure payload={payload('light')} label="그림" loadEngine={async () => Promise.reject(new Error('x'))} />)
    await resize(900)
    expect(failing.getByRole('alert').textContent).toBe(CHART_TEXT.engineFailed)
    failing.unmount()
    observers.length = 0
    const fake = fakeEngine()
    fake.embed.mockRejectedValueOnce(new Error('bad spec'))
    const view = render(<VegaFigure payload={payload('light')} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    await resize(800)
    expect(view.getByRole('alert').textContent).toBe(CHART_TEXT.drawFailed)
    expect(fake.embed).toHaveBeenCalledTimes(1)
    // 그리지 못해도 칸 높이는 그림 값 높이 그대로(T12) — 그림 칸은 숨기지 않고 흐린다.
    expect((view.container.querySelector('.capa-vega') as HTMLElement).style.minHeight).toBe('300px')
    expect(view.container.querySelector<HTMLElement>('.capa-vega-plot')?.hidden).toBe(false)
    expect(view.container.querySelector('.capa-vega-plot')?.getAttribute('data-stale')).toBe('true')
    errors.mockRestore()
  })

  it('그림 덩이가 없어지면 앞 그림을 걷고 기다림으로 돌아간다', async () => {
    const fake = fakeEngine()
    const view = render(<VegaFigure payload={payload('light')} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    view.rerender(<VegaFigure payload={null} label="그림" loadEngine={async () => fake.engine} />)
    await resize(900)
    expect(fake.finalize).toHaveBeenCalledTimes(1)
    expect(view.container.querySelector('.capa-vega')?.getAttribute('data-state')).toBe('waiting')
  })

  it('그리기 전에 그림 글꼴(설정 font)을 받고, 글꼴 받기가 넘어져도 그린다', async () => {
    const order: string[] = []
    const load = vi.fn<(font: string) => Promise<FontFace[]>>(async (font) => {
      order.push(`font:${font}`)
      throw new Error('no font')
    })
    Object.defineProperty(document, 'fonts', { value: { load }, configurable: true })
    try {
      const fake = fakeEngine()
      const given = payload('light')
      given.config.font = '"Source Sans", sans-serif'
      fake.embed.mockImplementation(async (root) => {
        order.push('embed')
        root.classList.add('vega-embed')
        return { view: { insert: () => ({}) as VegaView, width: () => ({}) as VegaView, resize: () => ({ runAsync: async () => ({}) as VegaView }) as VegaView, runAsync: async () => ({}) as VegaView }, finalize: () => {} }
      })
      render(<VegaFigure payload={given} label="그림" loadEngine={async () => fake.engine} />)
      await resize(900)
      expect(order).toEqual(['font:12px "Source Sans", sans-serif', 'embed'])
      // 설정에 글꼴이 없으면 받지 않는다.
      await vegaFontsReady(payload('light'))
      expect(load).toHaveBeenCalledTimes(1)
    } finally {
      Reflect.deleteProperty(document, 'fonts')
    }
  })
})

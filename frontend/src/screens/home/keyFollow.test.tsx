// Purpose: 시험 — HOME 주요공정 줄 · 열 따라 보기: 히트맵 칸 올림(그림 plotly_hover) → 그 줄(라벨 칸 + 월 칸 전체 폭) · 그 달 열(그림 높이) 띠 둘이 marks 칸 자리에 서고, 떠나면 걷히며, 인쇄에서는 숨는다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChartPoint, FigurePayload } from '../../charts/index.ts'
import { homeStore } from '../../state/home.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { KEY_FOLLOW, cellOfPoint } from './follow.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { markCells } from './overlay/marks.ts'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL3 } from './slotsL3.tsx'
import { SCREEN, type BoardLayout, type HomeMarks, type MarkRow } from './types.ts'

type Handler = (event: unknown) => void
type Root = HTMLElement & { on?: unknown; removeListener?: unknown; handlers?: Record<string, Handler> }

const engine = vi.hoisted(() => ({
  version: '3.7.0',
  react: async (target: Root) => {
    target.handlers = {}
    target.on = (name: string, handler: Handler) => {
      target.handlers![name] = handler
    }
    target.removeListener = (name: string, handler: Handler) => {
      if (target.handlers?.[name] === handler) delete target.handlers[name]
    }
  },
  relayout: async () => undefined,
  purge: () => undefined,
  Plots: { resize: async () => undefined },
}))
vi.mock('../../charts/loader.ts', async (original) => ({ ...(await original<object>()), loadPlotly: async () => engine }))

const LAYOUT: BoardLayout = {
  label_width: 200,
  month_width: 100,
  title_band: 40,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const MONTHS = ['26.11', '26.12', '26년', '27.01']
const HEAD = 36
const ROW = 29
const PROCESSES = ['DEMO-A', 'DEMO-B', 'DEMO-C']
const HEIGHT = HEAD + PROCESSES.length * ROW
// 서버 marks key 꼴 — 연 합계(26년 · m 2)에는 칸이 없다. 자리 셈은 서버 시험이 지키고 여기는 겹층이 그 자리를 그대로 옮기는지만 본다.
const KEY: MarkRow[] = [0, 1, 3].flatMap((m) =>
  PROCESSES.map((process, row): MarkRow => [m, process, m === 0 ? null : 'secure', '110%', m * 100, HEAD + row * ROW, 100, ROW, null]),
)
const MARKS: HomeMarks = { cols: [], lob: [], top5: [], key: KEY, bn: [], now: null, lob_label: null }

function payload(height: number): FigurePayload {
  return { data: [{ type: 'bar' }], layout: { height }, config: {}, chart: { schema: 'capa-figure/1', theme: 'light', traces: ['bar'], click: null } }
}
const FIGURES = { keyLabels: payload(HEIGHT), keyMonths: payload(HEIGHT) }

function context(marks: HomeMarks | undefined): SlotContext {
  return {
    block: <T,>(name: string) => (name === 'marks' ? marks : undefined) as T | undefined,
    layout: LAYOUT,
    monthLabels: MONTHS,
    figures: FIGURES,
    home: homeStore,
  }
}

function board(marks: HomeMarks | undefined = MARKS) {
  return render(
    <HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={FIGURES} toggles={{}} sheet={null} slots={mergeSlots(slotsL3(context(marks)))} />,
  )
}

const observers: { callback: ResizeObserverCallback; target: Element | null }[] = []
class FakeResizeObserver {
  private readonly item: { callback: ResizeObserverCallback; target: Element | null }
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

async function drawAll() {
  await act(async () => {
    for (const item of observers) {
      if (!item.target) continue
      item.callback([{ contentRect: { width: 400, height: HEIGHT }, target: item.target } as unknown as ResizeObserverEntry], {} as ResizeObserver)
    }
    for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

function plotOf(container: HTMLElement, label: string): Root {
  return container.querySelector(`figure[aria-label="${label}"] .capa-chart-plot`) as Root
}

/** 표적 점 — 서버 그림 그대로(누운 막대 · y 는 줄 가운데 데이터 값 · customdata 첫 칸 달 글). */
function point(m: number, row: number): ChartPoint {
  return { curveNumber: 0, pointNumber: row, x: m + 1, y: HEIGHT - (HEAD + (row + 0.5) * ROW), customdata: [MONTHS[m], PROCESSES[row], '110%'] }
}

function bands(container: HTMLElement, fig: string): number[][] {
  return [...container.querySelectorAll(`.capa-home-fig[data-fig=${fig}] .capa-home-band`)].map((band) => {
    const style = (band as HTMLElement).style
    return [style.left, style.top, style.width, style.height].map((value) => Number.parseFloat(value))
  })
}

beforeEach(() => {
  observers.length = 0
  vi.stubGlobal('ResizeObserver', FakeResizeObserver)
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue(SCREEN, KEY_FOLLOW, null)
})

describe('주요공정 줄 · 열 따라 보기', () => {
  it('올린 점은 달 글 · y 로 marks 칸을 찾는다 — 축에 없는 달 · 칸 밖 y 는 없음', () => {
    const cells = markCells(MARKS, 'key')
    const at = cellOfPoint([point(3, 2)], cells, MONTHS, HEIGHT)
    expect(at).not.toBeNull()
    expect([cells[at!]!.m, cells[at!]!.process]).toEqual([3, 'DEMO-C'])
    expect(cellOfPoint([{ ...point(1, 0), customdata: ['28.01'] }], cells, MONTHS, HEIGHT)).toBeNull()
    expect(cellOfPoint([{ ...point(1, 0), y: HEIGHT + 50 }], cells, MONTHS, HEIGHT)).toBeNull()
    expect(cellOfPoint([point(1, 0)], cells, MONTHS, undefined)).toBeNull()
  })

  it('칸에 올리면 그 줄은 라벨 칸 + 월 칸 전체 폭, 그 달 열은 그림 높이 — 떠나면 띠가 걷힌다', async () => {
    const view = board()
    await drawAll()
    const months = plotOf(view.container, '주요공정 월')
    expect(months.handlers?.plotly_hover).toBeTypeOf('function')
    act(() => months.handlers!.plotly_hover!({ points: [point(1, 1)] }))
    expect(bands(view.container, 'key-label')).toEqual([[0, HEAD + ROW, 200, ROW]])
    expect(bands(view.container, 'key')).toEqual([
      [0, HEAD + ROW, MONTHS.length * 100, ROW],
      [100, 0, 100, HEIGHT],
    ])
    act(() => months.handlers!.plotly_hover!({ points: [point(3, 0)] }))
    expect(bands(view.container, 'key')).toEqual([
      [0, HEAD, MONTHS.length * 100, ROW],
      [300, 0, 100, HEIGHT],
    ])
    act(() => months.handlers!.plotly_unhover!({ points: [] }))
    expect(view.container.querySelectorAll('.capa-home-band')).toHaveLength(0)
    expect(readScreenValue(SCREEN, KEY_FOLLOW, 'unset')).toBeNull()
  })

  it('과거 실적 칸(판정 없음)에 올려도 같은 길로 따라 본다 — 풍선은 그림이 그대로 띄운다(겹층은 누름 · 풍선을 막지 않음)', async () => {
    const view = board()
    await drawAll()
    act(() => plotOf(view.container, '주요공정 월').handlers!.plotly_hover!({ points: [point(0, 2)] }))
    expect(bands(view.container, 'key')[1]).toEqual([0, 0, 100, HEIGHT])
    for (const plate of view.container.querySelectorAll('.capa-home-layer[data-layer=key-follow]')) {
      expect((plate as HTMLElement).dataset.print).toBe('hide')
      expect(plate.getAttribute('aria-hidden')).toBe('true')
    }
  })

  it('화면을 내려놓으면 따라 보기를 걷고, marks 가 없거나 주요공정 칸이 없으면 자리 · 올림 귀를 내지 않는다', async () => {
    const view = board()
    await drawAll()
    act(() => plotOf(view.container, '주요공정 월').handlers!.plotly_hover!({ points: [point(1, 1)] }))
    expect(readScreenValue(SCREEN, KEY_FOLLOW, null)).not.toBeNull()
    view.unmount()
    expect(readScreenValue(SCREEN, KEY_FOLLOW, 'unset')).toBeNull()
    expect(slotsL3(context(undefined))).toEqual({})
    const empty = slotsL3(context({ ...MARKS, key: [] }))
    expect([empty.keyLabel, empty.keyMonths, empty.keyHover]).toEqual([undefined, undefined, undefined])
  })

  it('올림 귀는 하나만 — 짓개 둘이 내면 멈춘다', () => {
    const hover = { onHover: () => undefined, onUnhover: () => undefined }
    expect(() => mergeSlots({ keyHover: hover }, { keyHover: hover })).toThrow(/올림 귀/)
    expect(mergeSlots({ keyHover: hover }).keyHover).toBe(hover)
  })
})

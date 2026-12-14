// Purpose: 시험 — HOME 상세 B/N 같은 공정 따라 보기: 칸 올림(그림 plotly_hover) · 키보드 한 칸(Tab 한 번 · 화살표 · Enter · Esc)으로 그 공정 칸마다 테 · 나머지 막 · 경고 · 부족 칸에만 확보율 칩을 얹고, 칸 누름은 지금처럼 공정 Capa 상세를 연다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChartPoint, FigurePayload } from '../../charts/index.ts'
import { homeStore } from '../../state/home.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { CHIP_VERDICTS, followParts } from './BottleneckFollow.tsx'
import { cellName, hitNames, step } from './BottleneckKeys.tsx'
import { BN_FOLLOW } from './follow.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { markCells } from './overlay/marks.ts'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL3 } from './slotsL3.tsx'
import { SCREEN, type BoardLayout, type HomeMarks, type MarkRow, type MarkVerdict } from './types.ts'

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

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/follow.css`, 'utf8')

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
// 26.11 은 과거 실적(판정 · 이동 없음), 26년 은 연 합계(칸 없음).
const MONTHS = ['26.11', '26.12', '26년', '27.01', '27.02']
const YYYYMM = [202611, 202612, null, 202701, 202702]
const HEAD = 36
const ROW = 29
const RANKS = 4
const HEIGHT = HEAD + RANKS * ROW
// 달마다 순위 차례 공정 · 판정 — DEMO-Mold 는 네 달 모두 서고(과거 · 부족 · 경고 · 확보), 27.02 는 3위까지만.
const ORDER: Record<number, [string, MarkVerdict | null, string][]> = {
  0: [['DEMO-Mold', null, '90%'], ['DEMO-Saw', null, '101%'], ['DEMO-AVI', null, '110%'], ['DEMO-Clean', null, '120%']],
  1: [['DEMO-Saw', 'shortage', '95%'], ['DEMO-Mold', 'shortage', '98%'], ['DEMO-AVI', 'warning', '104%'], ['DEMO-Clean', 'secure', '121%']],
  3: [['DEMO-AVI', 'shortage', '97%'], ['DEMO-Clean', 'warning', '105%'], ['DEMO-Saw', 'secure', '112%'], ['DEMO-Mold', 'warning', '106%']],
  4: [['DEMO-Mold', 'secure', '111%'], ['DEMO-Saw', 'secure', '115%'], ['DEMO-Clean', 'secure', '118%']],
}
const BN: MarkRow[] = Object.entries(ORDER).flatMap(([key, rows]) => {
  const m = Number(key)
  return rows.map(([process, verdict, rate], index): MarkRow => {
    const link = YYYYMM[m] && m > 0 ? [process, YYYYMM[m], 1, 1, 3, 4, 0] : null
    return [m, process, verdict, rate, m * 100, HEAD + index * ROW, 100, ROW, link, index + 1]
  })
})
const MARKS: HomeMarks = { cols: [], lob: [], top5: [], key: [], bn: BN, now: null, lob_label: null }
const CELLS = markCells(MARKS, 'bn')

/** 서버 표적 trace 꼴 — 누운 막대 · y 는 줄 가운데 데이터 값 · customdata 는 달 글 · 표시명 … 끝 일곱 칸 이동 정보. */
function payload(): FigurePayload {
  return {
    data: [
      {
        type: 'bar',
        orientation: 'h',
        y: CELLS.map((cell) => HEIGHT - (cell.y + cell.h / 2)),
        customdata: CELLS.map((cell) => [MONTHS[cell.m], `${cell.process} 표시명 &amp; 1`, cell.rate, ...(cell.link ?? ['', 0, 0, 0, 0, 0, 0])]),
      },
      { type: 'bar', hoverinfo: 'skip' },
    ],
    layout: { height: HEIGHT },
    config: {},
    chart: { schema: 'capa-figure/1', theme: 'light', traces: ['bar'], click: { kind: 'home_cell', fields: [], from: 'customdata-tail' } },
  }
}
const FIGURES = { bnLabels: { ...payload(), data: [] }, bnMonths: payload() }

function context(marks: HomeMarks | undefined): SlotContext {
  return {
    block: <T,>(name: string) => (name === 'marks' ? marks : name === 'sections' ? SECTIONS : undefined) as T | undefined,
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
      item.callback([{ contentRect: { width: 500, height: HEIGHT }, target: item.target } as unknown as ResizeObserverEntry], {} as ResizeObserver)
    }
    for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

function plotOf(container: HTMLElement): Root {
  return container.querySelector('figure[aria-label="상세 B/N 공정 월"] .capa-chart-plot') as Root
}

function pointAt(m: number, rank: number): ChartPoint {
  const cell = CELLS.find((item) => item.m === m && item.rank === rank)!
  return { curveNumber: 0, pointNumber: CELLS.indexOf(cell), x: m + 1, y: HEIGHT - (cell.y + cell.h / 2), customdata: [MONTHS[m], cell.process, cell.rate, ...(cell.link ?? [])] }
}

function drawn(container: HTMLElement) {
  const boxes = (name: string) =>
    [...container.querySelectorAll(`.capa-home-fig[data-fig=bn] .capa-home-${name}`)].map((node) => {
      const style = (node as HTMLElement).style
      return [Number.parseFloat(style.left), Number.parseFloat(style.top)]
    })
  return {
    rings: boxes('ring'),
    veils: boxes('veil').length,
    chips: [...container.querySelectorAll('.capa-home-fig[data-fig=bn] .capa-home-chip')].map((chip) => chip.textContent),
  }
}

beforeEach(() => {
  observers.length = 0
  vi.stubGlobal('ResizeObserver', FakeResizeObserver)
  vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => {
    run(0)
    return 0
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue(SCREEN, BN_FOLLOW, null)
  window.history.replaceState(null, '', '/')
})

describe('상세 B/N 같은 공정 따라 보기 — 올림', () => {
  it('칸에 올리면 그 공정이 선 달마다 테 · 나머지 칸에 막 · 그 공정의 경고 · 부족 칸에만 확보율 칩(확보 · 과거 칸 0) — 떠나면 모두 걷힌다', async () => {
    const view = board()
    await drawAll()
    const plot = plotOf(view.container)
    expect(plot.handlers?.plotly_hover).toBeTypeOf('function')
    act(() => plot.handlers!.plotly_hover!({ points: [pointAt(3, 4)] }))
    const mold = CELLS.filter((cell) => cell.process === 'DEMO-Mold')
    const after = drawn(view.container)
    expect(after.rings).toEqual(mold.map((cell) => [cell.x, cell.y]))
    expect(after.rings).toHaveLength(4)
    expect(after.veils).toBe(CELLS.length - mold.length)
    expect(after.chips).toEqual(['98%', '106%'])
    act(() => plot.handlers!.plotly_unhover!({ points: [] }))
    expect(drawn(view.container)).toEqual({ rings: [], veils: 0, chips: [] })
  })

  it('칸 누름은 지금처럼 그 칸 공정 Capa 상세를 연다(따라 보기는 올림 · 키보드로만 — 보드 답 MB-CHART2 ① 다)', async () => {
    const view = board()
    await drawAll()
    const plot = plotOf(view.container)
    act(() => plot.handlers!.plotly_hover!({ points: [pointAt(1, 1)] }))
    act(() => plot.handlers!.plotly_click!({ points: [pointAt(1, 1)] }))
    expect(new URLSearchParams(window.location.search).get('process')).toBe('DEMO-Saw')
    expect((window.history.state as { homeSection: string }).homeSection).toBe('bottleneck')
  })

  it('따라 보기 셈 — 칩은 경고 · 부족만, 접힌 순위(limit 넘음)는 테 · 막 · 칩 모두에서 뺀다', () => {
    expect([...CHIP_VERDICTS].sort()).toEqual(['shortage', 'warning'])
    const all = followParts(CELLS, 'DEMO-Mold')
    const top2 = followParts(CELLS, 'DEMO-Mold', 2)
    expect(all.rings).toHaveLength(4)
    expect(top2.rings.map((cell) => [cell.m, cell.rank])).toEqual([
      [0, 1],
      [1, 2],
      [4, 1],
    ])
    expect(top2.veils.every((cell) => (cell.rank ?? 0) <= 2)).toBe(true)
    expect(top2.chips.map((cell) => cell.rate)).toEqual(['98%'])
    expect(followParts(CELLS, null)).toEqual({ rings: [], veils: [], chips: [] })
  })
})

describe('상세 B/N 키보드 한 칸', () => {
  it('Tab 이 닿는 자리는 하나 — 닿으면 보이는 첫 달 1위 칸을 따라 보고, 화살표로 옮기며, Esc 는 걷고, 빠지면 걷는다', async () => {
    const view = board()
    await drawAll()
    const fig = view.container.querySelector('.capa-home-fig[data-fig=bn]') as HTMLElement
    expect(fig.querySelectorAll('[tabindex]')).toHaveLength(1)
    const grid = fig.querySelector('[data-key=home_bn_keys]') as HTMLElement
    expect([grid.getAttribute('role'), grid.tabIndex, grid.getAttribute('aria-rowcount'), grid.getAttribute('aria-colcount')]).toEqual(['grid', 0, '4', '5'])
    act(() => grid.focus())
    const active = () => document.getElementById(grid.getAttribute('aria-activedescendant') ?? '') as HTMLElement
    expect(active().getAttribute('aria-label')).toBe('26.11 · 1위 · DEMO-Mold 표시명 & 1 · 확보율 90%')
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-Mold')
    expect(drawn(view.container).rings).toHaveLength(4)
    fireEvent.keyDown(grid, { key: 'ArrowRight' })
    expect(active().getAttribute('aria-label')).toBe('26.12 · 1위 · DEMO-Saw 표시명 & 1 · 확보율 95% · 부족')
    expect([active().style.left, active().style.top]).toEqual(['100px', `${HEAD}px`])
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-Saw')
    fireEvent.keyDown(grid, { key: 'ArrowDown' })
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-Mold')
    expect(active().parentElement?.getAttribute('aria-rowindex')).toBe('2')
    fireEvent.keyDown(grid, { key: 'Escape' })
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBeNull()
    expect(drawn(view.container).rings).toHaveLength(0)
    expect(document.activeElement).toBe(grid)
    fireEvent.keyDown(grid, { key: 'ArrowRight' })
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-Clean')
    act(() => grid.blur())
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBeNull()
  })

  it('처음 닿는 칸은 가로로 굴린 월 칸에 보이는 첫 달의 1위 — 칸 없는 연 합계 열은 건너뛴다', async () => {
    const view = board()
    await drawAll()
    const grid = view.container.querySelector('[data-key=home_bn_keys]') as HTMLElement
    const scroller = grid.closest('.capa-home-month-scroll') as HTMLElement
    // 월 칸을 두 달 굴린 자리 — 보이는 첫 열은 연 합계(26년, 칸 없음)라 그 다음 달 27.01 의 1위.
    Object.defineProperty(scroller, 'scrollLeft', { configurable: true, writable: true, value: 2 * LAYOUT.month_width })
    act(() => grid.focus())
    const active = document.getElementById(grid.getAttribute('aria-activedescendant') ?? '') as HTMLElement
    expect(active.getAttribute('aria-colindex')).toBe(String(MONTHS.indexOf('27.01') + 1))
    expect(active.parentElement?.getAttribute('aria-rowindex')).toBe('1')
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-AVI')
  })

  it('Enter · Space 는 그 칸 공정 Capa 상세 — 누름과 같은 이동, 과거 실적 칸(이동 없음)은 그대로', async () => {
    const view = board()
    await drawAll()
    const grid = view.container.querySelector('[data-key=home_bn_keys]') as HTMLElement
    act(() => grid.focus())
    fireEvent.keyDown(grid, { key: 'Enter' })
    expect(window.location.search).toBe('')
    fireEvent.keyDown(grid, { key: 'ArrowRight' })
    fireEvent.keyDown(grid, { key: 'ArrowDown' })
    fireEvent.keyDown(grid, { key: ' ' })
    const query = new URLSearchParams(window.location.search)
    expect([query.get('process'), query.get('month')]).toEqual(['DEMO-Mold', '202612'])
    const state = window.history.state as { homeSection: string; from: string }
    expect([state.homeSection, state.from]).toEqual(['bottleneck', 'home'])
  })

  it('화살표 셈 — 끝에서는 그 자리, 옆 달에 같은 순위가 없으면 가장 가까운 순위, 연 합계(칸 없음)는 건너뛴다', () => {
    const at = (m: number, rank: number) => CELLS.findIndex((cell) => cell.m === m && cell.rank === rank)
    const to = (from: number, key: string) => {
      const cell = CELLS[step(CELLS, from, key)]!
      return [cell.m, cell.rank]
    }
    expect(to(at(0, 1), 'ArrowUp')).toEqual([0, 1])
    expect(to(at(0, 1), 'ArrowLeft')).toEqual([0, 1])
    expect(to(at(1, 4), 'ArrowRight')).toEqual([3, 4])
    expect(to(at(3, 4), 'ArrowRight')).toEqual([4, 3])
    expect(to(at(4, 3), 'ArrowRight')).toEqual([4, 3])
    expect(to(at(3, 1), 'ArrowLeft')).toEqual([1, 1])
    expect(to(at(1, 2), 'ArrowDown')).toEqual([1, 3])
  })

  it('칸 이름은 풍선 표시명(HTML 풀어서) · 순위 · 확보율 · 판정 낱말, 인쇄에서는 키보드 판 · 따라 보기 판이 숨는다', () => {
    const names = hitNames(FIGURES.bnMonths, CELLS, MONTHS)
    expect(names.size).toBe(CELLS.length)
    expect(cellName(CELLS[5]!, MONTHS, names)).toBe('26.12 · 2위 · DEMO-Mold 표시명 & 1 · 확보율 98% · 부족')
    expect(cellName(CELLS[5]!, MONTHS, new Map())).toBe('26.12 · 2위 · DEMO-Mold · 확보율 98% · 부족')
    const print = css.slice(css.indexOf('@media print {'))
    expect(print).toContain('.capa-home-bn-keys {\n    display: none;')
    const view = board()
    expect((view.container.querySelector('.capa-home-layer[data-layer=bn-follow]') as HTMLElement).dataset.print).toBe('hide')
    expect(css).toMatch(/\.capa-home-bn-keys:focus-visible \.capa-home-bn-key \{\s*outline: 2px solid var\(--capa-accent\);/)
  })

  it('marks 상세 B/N 칸이 없으면 따라 보기 · 키보드 자리 · 올림 귀를 내지 않는다', () => {
    const empty = slotsL3(context({ ...MARKS, bn: [] }))
    expect([empty.bnMonths, empty.bnHover]).toEqual([undefined, undefined])
  })
})

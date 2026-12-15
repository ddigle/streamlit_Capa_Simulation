// Purpose: 시험 — HOME 상세 B/N 10위까지 + 펼치기: 접힘이면 두 그릇을 서버 접은 높이로 자르고 서버 10줄 짝 그림을 얹으며, 끝 짝 줄 단추로 펼치고 접고(화면 값 기억), 순위가 10 이하면 단추가 없고, 인쇄는 펼친 꼴이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChartPoint, FigurePayload } from '../../charts/index.ts'
import { homeStore } from '../../state/home.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { BN_UNFOLD, FOLD_TEXT, bnFoldSlot, type FoldBlock } from './BottleneckFold.tsx'
import { BN_FOLLOW } from './follow.ts'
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
const MONTHS = ['26.12', '27.01']
const HEAD = 36
const ROW = 29
const RANKS = 12
const FOLD: FoldBlock = { head: HEAD, row: ROW, fold_rank: 10, ranks: RANKS, height: HEAD + 10 * ROW }
// DEMO-Mold 는 26.12 1위 · 11위, 27.01 12위(접힌 순위 두 칸).
function process(m: number, rank: number): string {
  if ((m === 0 && (rank === 1 || rank === 11)) || (m === 1 && rank === 12)) return 'DEMO-Mold'
  return `DEMO-P${m}${rank}`
}
const BN: MarkRow[] = [0, 1].flatMap((m) =>
  Array.from({ length: RANKS }, (_, index): MarkRow => {
    const rank = index + 1
    return [m, process(m, rank), 'shortage', '96%', m * 100, HEAD + index * ROW, 100, ROW, [process(m, rank), 202612 + m * 89, 1, 1, 3, 4, 0], rank]
  }),
)
const MARKS: HomeMarks = { cols: [], lob: [], top5: [], key: [], bn: BN, now: null, lob_label: null }

function payload(height: number, rows: number): FigurePayload {
  const cells = markCells(MARKS, 'bn').filter((cell) => (cell.rank ?? 0) <= rows)
  return {
    data: [
      {
        type: 'bar',
        orientation: 'h',
        y: cells.map((cell) => height - (cell.y + cell.h / 2)),
        customdata: cells.map((cell) => [MONTHS[cell.m], cell.process, cell.rate, ...(cell.link ?? [])]),
      },
    ],
    layout: { height },
    config: {},
    chart: { schema: 'capa-figure/1', theme: 'light', traces: ['bar'], click: { kind: 'home_cell', fields: [], from: 'customdata-tail' } },
  }
}
const FULL = HEAD + RANKS * ROW
const FIGURES = { bnLabels: payload(FULL, RANKS), bnMonths: payload(FULL, RANKS) }
const PAIR = { 'bottleneck.labels.fold': payload(FOLD.height, 10), 'bottleneck.months.fold': payload(FOLD.height, 10) }

function context(blocks: Record<string, unknown>): SlotContext {
  return {
    block: <T,>(name: string) => blocks[name] as T | undefined,
    layout: LAYOUT,
    monthLabels: MONTHS,
    figures: FIGURES,
    home: homeStore,
  }
}
const BLOCKS = { marks: MARKS, sections: SECTIONS, 'bottleneck.fold': FOLD, ...PAIR }

function board(blocks: Record<string, unknown> = BLOCKS) {
  return render(
    <HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={FIGURES} toggles={{}} sheet={null} slots={mergeSlots(slotsL3(context(blocks)))} />,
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
      item.callback([{ contentRect: { width: 200, height: FULL }, target: item.target } as unknown as ResizeObserverEntry], {} as ResizeObserver)
    }
    for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

function folds(container: HTMLElement) {
  return [...container.querySelectorAll('.capa-home-bn-fold')] as HTMLElement[]
}

function unfoldKey(container: HTMLElement): HTMLButtonElement {
  return container.querySelector('[data-key=home_bn_unfold]') as HTMLButtonElement
}

/** css 글에서 그 선택자 혼자 선 규칙 몸통. */
function rule(selector: string, source: string = css): string {
  const at = source.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return source.slice(at, source.indexOf('}', at))
}

beforeEach(() => {
  observers.length = 0
  vi.stubGlobal('ResizeObserver', FakeResizeObserver)
  vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => {
    run(0)
    return 0
  })
})
/** 라벨 칸 줄 — 구획 칸(.capa-home-label-part)은 풀어 월 칸 줄과 하나씩 맞댄다. */
function labelRows(container: HTMLElement): Element[] {
  const column = container.querySelector('[data-key=production_lob_label_canvas]') as HTMLElement
  return [...column.children].flatMap((child) => (child.matches('.capa-home-label-part') ? [...child.children] : [child]))
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue(SCREEN, BN_UNFOLD, false)
  writeScreenValue(SCREEN, BN_FOLLOW, null)
})

describe('상세 B/N 접기', () => {
  it('처음에는 접힘 — 두 그릇 높이 = 서버 접은 높이, 그 위에 서버 10줄 짝 그림(그림 높이 = 접은 높이), 받은 그림은 밑에 그대로', () => {
    const view = board()
    const [labels, months] = folds(view.container)
    for (const [box, side] of [
      [labels, 'labels'],
      [months, 'months'],
    ] as const) {
      expect(box!.dataset.side).toBe(side)
      expect(box!.hasAttribute('data-folded')).toBe(true)
      expect(box!.style.getPropertyValue('--home-bn-fold')).toBe(`${FOLD.height}px`)
      const pair = box!.querySelector(':scope > .capa-home-bn-fold-pair > figure.capa-chart') as HTMLElement
      expect(pair.style.minHeight).toBe(`${FOLD.height}px`)
    }
    // 받은 그림 — 그릇 바로 밑, 또는 화면 자리 감싸개(따라 보기 · 키보드 칸이 있으면) 밑.
    expect(months!.querySelector(':scope > figure.capa-chart, :scope > .capa-home-fig > figure.capa-chart')?.getAttribute('style')).toContain(`min-height: ${FULL}px`)
    expect(rule('.capa-home-bn-fold[data-folded]')).toContain('height: var(--home-bn-fold);')
    expect(rule('.capa-home-bn-fold[data-folded]')).toContain('overflow: clip;')
    // 짝은 받은 그림 뒤에 선 자리 잡힌 칸이라 그 위에 · 겹층(2) 아래에 그려진다(z-index 없음 — 짝 그림 풍선이 겹층 위로 나온다).
    expect(rule('.capa-home-bn-fold-pair')).toContain('position: absolute;')
    expect(rule('.capa-home-bn-fold-pair')).not.toContain('z-index')
  })

  it('접힘 동안 읽기 도구에 드는 같은 이름 그림은 하나 — 짝 밑에 가려진 받은 그림만 숨기고(키보드 칸 판은 그대로), 펼치면 풀린다', () => {
    const exposed = (container: HTMLElement, side: string) =>
      [...container.querySelectorAll(`figure[aria-label="${SECTIONS.bottleneck} ${side}"]`)].filter((figure) => !figure.closest('[aria-hidden="true"]'))
    const view = board()
    for (const side of ['라벨', '월']) {
      const [shown] = exposed(view.container, side)
      expect(exposed(view.container, side)).toHaveLength(1)
      expect(shown!.closest('.capa-home-bn-fold-pair')).not.toBeNull()
    }
    expect(view.container.querySelectorAll(`figure[aria-label="${SECTIONS.bottleneck} 월"]`)).toHaveLength(2)
    // 숨긴 자리 안에 초점이 닿는 것은 없다(월 칸 감싸개의 키보드 칸 판 · 단추는 숨김 밖).
    expect(view.container.querySelectorAll('[aria-hidden="true"] [tabindex], [aria-hidden="true"] button')).toHaveLength(0)
    fireEvent.click(unfoldKey(view.container))
    for (const side of ['라벨', '월']) expect(exposed(view.container, side)).toHaveLength(1)
    expect(view.container.querySelector('figure[aria-hidden]')).toBeNull()
    fireEvent.click(unfoldKey(view.container))
    expect(view.container.querySelectorAll('figure[aria-hidden="true"]')).toHaveLength(2)
    view.unmount()
    // 짝 덩이가 없는 응답(옛 응답)은 받은 그림이 보이는 그림이라 숨기지 않는다.
    const old = board({ marks: MARKS, sections: SECTIONS, 'bottleneck.fold': FOLD })
    expect(old.container.querySelector('figure[aria-hidden]')).toBeNull()
  })

  it('짝 줄 단추로 펼치고 접는다 — 펼침은 화면 값으로 기억하고(다시 그려도 펼친 채), 두 칸 자식 수는 같다', () => {
    const view = board()
    const key = unfoldKey(view.container)
    expect([key.textContent, key.getAttribute('aria-expanded'), key.type]).toEqual(['11 – 12위 펼치기 ▾', 'false', 'button'])
    fireEvent.click(key)
    expect(readScreenValue(SCREEN, BN_UNFOLD, false)).toBe(true)
    expect(folds(view.container).every((box) => !box.hasAttribute('data-folded'))).toBe(true)
    expect(view.container.querySelector('.capa-home-bn-fold-pair')).toBeNull()
    expect([unfoldKey(view.container).textContent, unfoldKey(view.container).getAttribute('aria-expanded')]).toEqual([FOLD_TEXT.close, 'true'])
    view.unmount()
    const again = board()
    expect(unfoldKey(again.container).textContent).toBe(FOLD_TEXT.close)
    const labels = labelRows(again.container)
    const canvas = again.container.querySelector('.capa-home-month-canvas') as HTMLElement
    expect(labels.at(-1)?.getAttribute('data-side')).toBe('labels')
    expect(canvas.lastElementChild?.getAttribute('data-side')).toBe('months')
    expect(canvas.lastElementChild?.getAttribute('aria-hidden')).toBe('true')
    expect(canvas.children.length).toBe(labels.length)
    fireEvent.click(unfoldKey(again.container))
    expect(folds(again.container).every((box) => box.hasAttribute('data-folded'))).toBe(true)
  })

  it('순위가 접는 순위 이하면 단추 · 짝 줄 · 감싸개 없이 지금 판 그대로', () => {
    expect(bnFoldSlot({ ...FOLD, ranks: 10 }, markCells(MARKS, 'bn'), {})).toBeUndefined()
    expect(bnFoldSlot(undefined, markCells(MARKS, 'bn'), {})).toBeUndefined()
    const view = board({ ...BLOCKS, 'bottleneck.fold': { ...FOLD, ranks: 10 } })
    expect(view.container.querySelector('.capa-home-bn-fold, .capa-home-bn-foot, [data-key=home_bn_unfold]')).toBeNull()
  })

  it('짝 덩이가 없는 응답(옛 응답)은 그릇만 자른다', () => {
    const view = board({ marks: MARKS, sections: SECTIONS, 'bottleneck.fold': FOLD })
    expect(folds(view.container).every((box) => box.hasAttribute('data-folded'))).toBe(true)
    expect(view.container.querySelector('.capa-home-bn-fold-pair')).toBeNull()
  })

  it('인쇄는 펼친 꼴 — 자르기를 풀고 짝 그림 · 단추 줄을 숨겨 받은 그림(전 순위)을 찍는다', () => {
    const print = css.slice(css.indexOf('@media print {', css.indexOf('.capa-home-bn-fold')))
    expect(rule('.capa-home-bn-fold[data-folded]', print)).toContain('height: auto;')
    expect(rule('.capa-home-bn-fold[data-folded]', print)).toContain('overflow: visible;')
    expect(rule('.capa-home-bn-fold-pair,\n  .capa-home-bn-foot', print)).toContain('display: none;')
  })
})

describe('접기 × 따라 보기', () => {
  function hover(container: HTMLElement, m: number, rank: number, height: number) {
    const plot = container.querySelector('.capa-home-bn-fold[data-side=months] .capa-home-bn-fold-pair figure .capa-chart-plot') as Root
    const cell = markCells(MARKS, 'bn').find((item) => item.m === m && item.rank === rank)!
    const point: ChartPoint = { curveNumber: 0, pointNumber: 0, x: 1, y: height - (cell.y + cell.h / 2), customdata: [MONTHS[m], cell.process] }
    act(() => plot.handlers!.plotly_hover!({ points: [point] }))
  }

  it('접힘이면 짝 그림이 올림 · 누름을 받고, 테 · 막 · 키보드 칸은 접힌 순위를 뺀다', async () => {
    const view = board()
    await drawAll()
    hover(view.container, 0, 1, FOLD.height)
    expect(readScreenValue(SCREEN, BN_FOLLOW, null)).toBe('DEMO-Mold')
    expect(view.container.querySelectorAll('.capa-home-fig[data-fig=bn] .capa-home-ring')).toHaveLength(1)
    expect(view.container.querySelectorAll('.capa-home-fig[data-fig=bn] .capa-home-veil')).toHaveLength(2 * 10 - 1)
    const grid = view.container.querySelector('[data-key=home_bn_keys]') as HTMLElement
    expect(grid.getAttribute('aria-rowcount')).toBe('10')
    const plot = view.container.querySelector('.capa-home-bn-fold[data-side=months] .capa-home-bn-fold-pair figure .capa-chart-plot') as Root
    const cell = markCells(MARKS, 'bn')[1]!
    act(() => plot.handlers!.plotly_click!({ points: [{ curveNumber: 0, pointNumber: 1, x: 1, y: 0, customdata: [MONTHS[0], cell.process, cell.rate, ...(cell.link ?? [])] }] }))
    expect(new URLSearchParams(window.location.search).get('process')).toBe(cell.process)
    window.history.replaceState(null, '', '/')
    act(() => plot.handlers!.plotly_unhover!({ points: [] }))
    fireEvent.click(unfoldKey(view.container))
    await drawAll()
    expect((view.container.querySelector('[data-key=home_bn_keys]') as HTMLElement).getAttribute('aria-rowcount')).toBe(String(RANKS))
  })

  it('따라 본 공정이 접힌 순위에도 있으면 펼치기 단추 공용 풍선에만 「접힌 순위에 같은 공정 n칸」 — 손을 단추로 옮겨도(떠남) 그 공정을 쥐고, 다른 그림에 올리면 놓는다', async () => {
    const view = board()
    await drawAll()
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')).toBeNull()
    hover(view.container, 0, 1, FOLD.height)
    const plot = view.container.querySelector('.capa-home-bn-fold[data-side=months] .capa-home-bn-fold-pair figure .capa-chart-plot') as Root
    act(() => plot.handlers!.plotly_unhover!({ points: [] }))
    const tip = view.container.querySelector('.capa-home-bn-foot [role=tooltip]') as HTMLElement
    expect(tip.textContent).toBe(FOLD_TEXT.hidden(2))
    expect(view.container.querySelector('.capa-home-bn-foot')?.textContent).toBe(`${FOLD_TEXT.open(FOLD)}${FOLD_TEXT.hidden(2)}`)
    // 상세 B/N 그릇 안(라벨 그림 · 단추 줄)을 지나도 쥔 채, 다른 그림에 올리면 놓는다.
    fireEvent.pointerOver(view.container.querySelector(`figure[aria-label="${SECTIONS.bottleneck} 라벨"]`)!)
    fireEvent.pointerOver(view.container.querySelector('.capa-home-bn-foot[data-side=months]')!)
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')?.textContent).toBe(FOLD_TEXT.hidden(2))
    fireEvent.pointerOver(view.container.querySelector(`figure[aria-label="${SECTIONS.key_process} 월"]`)!)
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')).toBeNull()
    hover(view.container, 0, 1, FOLD.height)
    act(() => plot.handlers!.plotly_unhover!({ points: [] }))
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')?.textContent).toBe(FOLD_TEXT.hidden(2))
    hover(view.container, 1, 1, FOLD.height)
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')).toBeNull()
    // 펼치면 접힌 칸이 보이므로 풍선을 더하지 않는다.
    hover(view.container, 0, 1, FOLD.height)
    fireEvent.click(unfoldKey(view.container))
    expect(view.container.querySelector('.capa-home-bn-foot [role=tooltip]')).toBeNull()
  })
})

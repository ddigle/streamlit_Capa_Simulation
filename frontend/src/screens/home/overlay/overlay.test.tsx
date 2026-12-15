// Purpose: 시험 — HOME 겹층(Layer · Veil · Ring · Band · Chip · overlay.css): 판은 그림 자리 감싸개 안에서 그림 그릇 크기를 덮고, 그림을 걷고 다시 그려도 남으며, 누름 · 풍선을 막지 않고, 인쇄에서는 올림 · 따라 보기 판만 숨는다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PlotlyFigure } from '../../../charts/PlotlyFigure.tsx'
import type { FigurePayload, PlotlyEngine } from '../../../charts/types.ts'
import { chartReleases } from '../../../shell/chartRetention.ts'
import { homeStore } from '../../../state/home.ts'
import { HomeBoard } from '../HomeBoard.tsx'
import { mergeSlots, type SlotContext } from '../slots.tsx'
import { slotsL0a } from '../slotsL0a.tsx'
import type { BoardLayout, HomeMarks } from '../types.ts'
import { Band } from './Band.tsx'
import { Chip } from './Chip.tsx'
import { Layer } from './Layer.tsx'
import { MonthBand, MonthHeadLine } from './MonthBand.tsx'
import { Ring } from './Ring.tsx'
import { Veil } from './Veil.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/../overlay.css`, 'utf8')

const LAYOUT: BoardLayout = {
  label_width: 260,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
  head: { label: '구분', height: 45, font: 21 },
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const BOX = { x: 100, y: 36, w: 100, h: 29 }

/** css 글에서 그 선택자 혼자 선 규칙 몸통(묶음 선택자의 끝 줄은 건너뜀). */
function rule(selector: string, source: string = css): string {
  let at = source.indexOf(`${selector} {`)
  while (at > 0 && source.slice(0, at).trimEnd().endsWith(',')) at = source.indexOf(`${selector} {`, at + 1)
  expect(at).toBeGreaterThanOrEqual(0)
  return source.slice(at, source.indexOf('}', at))
}

/** 바탕색 칸이 브라우저 인쇄 기본(배경 그래픽 끔)에서도 찍히는 규칙 — 두 꼴 모두(물려받는 값이라 판 하나에 두면 안 칸이 따름). */
function expectExactPrint(body: string) {
  expect(body).toMatch(/(^|\s)print-color-adjust: exact;/)
  expect(body).toContain('-webkit-print-color-adjust: exact;')
}

function printBlock(): string {
  const at = css.indexOf('@media print {')
  expect(at).toBeGreaterThanOrEqual(0)
  return css.slice(at)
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

async function resize(width: number) {
  await act(async () => {
    for (const item of observers) {
      if (!item.target) continue
      item.callback([{ contentRect: { width, height: 65 }, target: item.target } as unknown as ResizeObserverEntry], {} as ResizeObserver)
    }
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

function engine() {
  return {
    version: '3.7.0',
    react: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined),
    relayout: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined),
    purge: vi.fn<(root: HTMLElement) => void>(),
    Plots: { resize: vi.fn<(root: HTMLElement) => Promise<void>>(async () => undefined) },
  } as unknown as PlotlyEngine & { react: ReturnType<typeof vi.fn>; purge: ReturnType<typeof vi.fn> }
}

function figure(theme: 'light' | 'dark'): FigurePayload {
  return {
    data: [{ type: 'bar' }],
    layout: { height: 65, width: 1300 },
    config: {},
    chart: { schema: 'capa-figure/1', theme, traces: ['bar'], click: null },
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

describe('겹층 판', () => {
  it('그림 자리에 두면 그 그림과 한 감싸개(위치 기준)에 들어 그림 그릇 크기를 덮고, 읽기 도구에는 숨는다', () => {
    const layer = (
      <Layer name="probe">
        <Veil boxes={[BOX]} />
      </Layer>
    )
    const view = render(
      <HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={['26.01', '26.02']} leadingPast={0} figures={{}} toggles={{}} sheet={null} slots={{ keyMonths: layer }} />,
    )
    const wrap = view.container.querySelector('.capa-home-fig[data-fig=key]') as HTMLElement
    expect(wrap.firstElementChild?.matches('figure.capa-chart')).toBe(true)
    const plate = wrap.lastElementChild as HTMLElement
    expect(plate.className).toBe('capa-home-layer')
    expect([plate.dataset.layer, plate.dataset.print, plate.getAttribute('aria-hidden')]).toEqual(['probe', 'hide', 'true'])
    const veil = plate.querySelector('.capa-home-veil') as HTMLElement
    expect([veil.style.left, veil.style.top, veil.style.width, veil.style.height]).toEqual(['100px', '36px', '100px', '29px'])
    // 감싸개가 위치 기준이고 판은 그 안을 꽉 채운다(그림 그릇 = 감싸개 — 그림 하나 + 판 하나).
    expect(rule('.capa-home-fig')).toContain('position: relative;')
    const plateRule = rule('.capa-home-layer')
    expect(plateRule).toContain('position: absolute;')
    expect(plateRule).toContain('inset: 0;')
  })

  it('그림을 걷고(그림 예산 purge) 다시 그려도 판은 같은 마디로 남는다', async () => {
    const drawing = engine()
    const ui = (shown: FigurePayload) => (
      <div className="capa-home-fig" data-fig="key">
        <PlotlyFigure figure={shown} label="그림" loadEngine={async () => drawing} />
        <Layer name="probe" print="keep">
          <Ring boxes={[BOX]} />
        </Layer>
      </div>
    )
    const view = render(ui(figure('light')))
    await resize(1300)
    const plate = view.container.querySelector('.capa-home-layer') as HTMLElement
    const plot = view.container.querySelector('.capa-chart-plot') as HTMLElement
    expect(chartReleases.get(plot)?.()).toBe(true)
    expect(drawing.purge).toHaveBeenCalledTimes(1)
    view.rerender(ui(figure('dark')))
    await resize(1300)
    expect(drawing.react).toHaveBeenCalledTimes(2)
    expect(view.container.querySelector('.capa-home-layer')).toBe(plate)
    expect(plate.isConnected).toBe(true)
    expect(plate.querySelectorAll('.capa-home-ring')).toHaveLength(1)
  })

  it('누름 · 풍선은 그림이 받는다 — 판과 칸 모두 pointer-events 없음, 붙는 띠(5 ~ 7)보다 아래 층', () => {
    expect(rule('.capa-home-layer')).toContain('pointer-events: none;')
    expect(rule('.capa-home-veil,\n.capa-home-ring,\n.capa-home-band,\n.capa-home-chip')).toContain('pointer-events: none;')
    const layers = [...css.matchAll(/z-index:\s*(\d+)/g)].map((match) => Number(match[1]))
    expect(layers.length).toBeGreaterThan(0)
    expect(layers.every((value) => value >= 1 && value <= 3)).toBe(true)
  })

  it('그림 풍선 판은 겹층 · 이번 달 띠 위, 붙는 띠 아래에 뜨고 그 사이에 쌓임 칸이 없다 — 따라 보기 막이 풍선 글을 덮지 않는다', () => {
    const z = (body: string) => Number(/z-index:\s*(\d+)/.exec(body)?.[1] ?? Number.NaN)
    const bubble = z(rule('.capa-home-month-canvas .main-svg:has(> .hoverlayer)'))
    expect(bubble).toBeGreaterThan(z(rule('.capa-home-layer')))
    expect(bubble).toBeGreaterThan(z(rule('.capa-home-month-band')))
    expect(bubble).toBeLessThan(5)
    // 그림을 감싼 칸에 z-index 가 있으면 풍선 판이 그 안에 갇힌다.
    const follow = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/../follow.css`, 'utf8')
    for (const body of [rule('.capa-home-fig'), rule('.capa-home-bn-fold', follow), rule('.capa-home-bn-fold-pair', follow)]) {
      expect(body).not.toContain('z-index')
    }
  })

  it('색은 토큰 변수와 그 비침뿐 — 막 · 테 · 띠 · 값 글', () => {
    expect(rule('.capa-home-veil')).toContain('background: color-mix(in srgb, var(--capa-surface-page) 72%, transparent);')
    expect(rule('.capa-home-ring')).toContain('border: 2px solid var(--capa-text);')
    expect(rule('.capa-home-band')).toContain('background: color-mix(in srgb, var(--capa-accent) 10%, transparent);')
    const chip = rule('.capa-home-chip')
    expect(chip).toContain('background: var(--capa-surface);')
    expect(chip).toContain('border: 1px solid var(--capa-border);')
    expect(chip).toContain('color: var(--capa-text);')
    expect(chip).toContain('12px')
  })

  it('인쇄 — 올림 · 따라 보기 판(print=hide)만 숨기고 남길 판(print=keep)은 그대로 · 배경 그래픽을 끈 인쇄에서도 막 바탕이 찍힌다', () => {
    const block = printBlock()
    expect(rule(".capa-home-layer[data-print='hide'],\n  .capa-home-month-step", block)).toContain('display: none;')
    expect(block).not.toContain("data-print='keep'")
    expectExactPrint(rule('.capa-home-layer'))
    const view = render(
      <>
        <Layer name="follow" />
        <Layer name="verdict-off" print="keep" />
      </>,
    )
    expect([...view.container.querySelectorAll('.capa-home-layer')].map((plate) => (plate as HTMLElement).dataset.print)).toEqual(['hide', 'keep'])
  })

  it('띠 · 값 글 — 띠는 상자 그대로, 값 글은 칸 오른쪽 끝 안쪽 2px · 세로 가운데', () => {
    const view = render(
      <Layer name="probe">
        <Band boxes={[BOX, { x: 0, y: 65, w: 1300, h: 29 }]} />
        <Chip box={BOX} text="104%" />
      </Layer>,
    )
    const bands = [...view.container.querySelectorAll('.capa-home-band')] as HTMLElement[]
    expect(bands.map((band) => band.style.width)).toEqual(['100px', '1300px'])
    const chip = view.container.querySelector('.capa-home-chip') as HTMLElement
    expect([chip.textContent, chip.style.left, chip.style.top]).toEqual(['104%', '198px', '50.5px'])
    expect(rule('.capa-home-chip')).toContain('transform: translate(-100%, -50%);')
  })
})

const MONTHS = ['26.11', '26.12', '26년', '27.01']
function marksWith(now: HomeMarks['now']): HomeMarks {
  return { cols: [], lob: [], top5: [], key: [], bn: [], now, lob_label: null }
}
function contextWith(marks: HomeMarks | undefined): SlotContext {
  return {
    block: <T,>(name: string) => (name === 'marks' ? marks : undefined) as T | undefined,
    layout: LAYOUT,
    monthLabels: MONTHS,
    figures: {},
    home: homeStore,
  }
}
function boardWith(marks: HomeMarks | undefined) {
  const slots = mergeSlots(slotsL0a(contextWith(marks)))
  return render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} slots={slots} />)
}

describe('이번 달 세로 띠', () => {
  it('띠 왼쪽 = 칸 번호 × 칸 폭 · 폭 = 칸 폭, 이번 달이 축에 없으면 그리지 않는다', () => {
    const view = render(
      <>
        <MonthBand now={{ m: 3, label: '27.01' }} monthWidth={100} />
        <MonthBand now={null} monthWidth={100} />
        <MonthHeadLine now={{ m: 3, label: '27.01' }} monthWidth={100} />
        <MonthHeadLine now={null} monthWidth={100} />
      </>,
    )
    const band = view.container.querySelector('.capa-home-month-band') as HTMLElement
    expect([band.style.transform, band.style.width, band.dataset.m, band.textContent]).toEqual(['translateX(300px)', '100px', '3', ''])
    expect(band.style.left).toBe('')
    expect(view.container.querySelectorAll('.capa-home-month-band')).toHaveLength(1)
    const line = view.container.querySelector('.capa-home-month-head-line') as HTMLElement
    expect([line.style.transform, line.style.width, line.style.left]).toEqual(['translateX(300px)', '100px', ''])
    expect(view.container.querySelectorAll('.capa-home-month-head-line')).toHaveLength(1)
  })

  it('짓개는 marks.now 로 월 칸 맨 끝에 띠, 다시 세운 달 머리 줄 strip 맨 끝에 같은 칸 줄을 둔다', () => {
    const view = boardWith(marksWith({ m: 1, label: '26.12' }))
    const canvas = view.container.querySelector('.capa-home-month-canvas') as HTMLElement
    const band = canvas.lastElementChild as HTMLElement
    expect(band.className).toBe('capa-home-month-band')
    expect(band.style.transform).toBe('translateX(100px)')
    const strip = view.container.querySelector('.capa-home-head-strip') as HTMLElement
    const line = strip.lastElementChild as HTMLElement
    expect(line.className).toBe('capa-home-month-head-line')
    expect(line.style.transform).toBe(band.style.transform)
    // 머리 줄 칸 글은 그대로(달 넷) — 줄은 글을 더하지 않는다.
    expect([...strip.querySelectorAll('.capa-home-head-cell')].map((cell) => cell.textContent)).toEqual(MONTHS)
  })

  it('marks 가 없으면(옛 응답) 자리를 내지 않고(판 DOM 그대로), 이번 달이 축 밖이면 띠 · 머리 줄 자리만 없다', () => {
    expect(slotsL0a(contextWith(undefined))).toEqual({})
    const outside = slotsL0a(contextWith(marksWith(null)))
    expect([outside.canvas, outside.head]).toEqual([undefined, undefined])
    const plain = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const html = plain.container.innerHTML.replace(/_r_[0-9a-z]+_/g, 'ID')
    plain.unmount()
    expect(boardWith(undefined).container.innerHTML.replace(/_r_[0-9a-z]+_/g, 'ID')).toBe(html)
    cleanup()
    const view = boardWith(marksWith(null))
    expect(view.container.querySelector('.capa-home-month-band, .capa-home-month-head-line')).toBeNull()
  })

  it('상세 B/N 끝 짝 줄이 있으면 띠는 그 줄 위(시트 아래 테)에서 끝난다 — 빼는 높이는 짝 줄 높이와 같고 인쇄에는 걸지 않는다', () => {
    const follow = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/../follow.css`, 'utf8')
    const foot = /height:\s*(\d+px)/.exec(rule('.capa-home-bn-foot', follow))?.[1]
    const selector = '.capa-home-month-canvas:has(> .capa-home-bn-foot) > .capa-home-month-band'
    expect(rule(selector)).toContain(`bottom: ${foot};`)
    expect(css.slice(0, css.indexOf(selector)).trimEnd().endsWith('@media screen {')).toBe(true)
  })

  it('띠 색은 중립 테두리색 비침 · 위 줄은 흐린 글자색, 밑 글자를 흐리지 않게 섞어 칠하고 인쇄에서도(배경 그래픽 끔 포함) 남는다', () => {
    expect(rule('.capa-home-month-canvas,\n.capa-home-head-strip')).toContain('position: relative;')
    // 자리는 왼쪽 0 + 가로 옮김(인쇄 배치가 left 를 문서 폭에 넣어 쪽을 줄이지 않게), 바탕은 배경 그래픽을 끈 인쇄에서도 찍힌다.
    const both = rule('.capa-home-month-band,\n.capa-home-month-head-line')
    expect(both).toContain('left: 0;')
    expectExactPrint(both)
    expect(rule('.capa-home-month-band::before')).toContain("content: '';")
    const band = rule('.capa-home-month-band')
    expect(band).toContain('background: color-mix(in srgb, var(--capa-border) 50%, transparent);')
    expect(band).toContain('mix-blend-mode: multiply;')
    expect(band).toContain('pointer-events: none;')
    expect(rule(":root[data-theme='dark'] .capa-home-month-band")).toContain('mix-blend-mode: screen;')
    const line = rule('.capa-home-month-band::before,\n.capa-home-month-head-line')
    expect(line).toContain('height: 3px;')
    expect(line).toContain('background: var(--capa-text-muted);')
    expect(printBlock()).not.toContain('month-band')
    expect(printBlock()).not.toContain('month-head-line')
  })
})

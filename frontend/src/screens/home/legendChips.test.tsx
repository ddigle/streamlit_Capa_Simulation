// Purpose: 시험 — HOME 판정 범례 칩(서버 home/legend): 확보 · 경고 · 부족 셋이 제목 줄의 바로 아래 자식(capa-status-legend)으로 서고 경고 · 부족 뒤에만 달 수를 적으며, 누르면 네 그림의 그 판정 칸(과부족 보기 LOB 칸은 막대 끝 밖 글 자리까지)을 막으로 덮고(다시 누름 · 화면 숨김에 걷힘) 인쇄에 남긴다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { createHomeStore } from '../../state/home.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { legendOffStore, type LegendBlock } from './LegendChips.tsx'
import type { LobChartBlock, LobTextBox } from './LobChartSwitch.tsx'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL1 } from './slotsL1.tsx'
import type { BoardLayout, HomeMarks, MarkRow, Sections } from './types.ts'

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
const SECTIONS: Sections = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const LEGEND: LegendBlock = {
  items: [
    { verdict: 'secure', label: '확보', count: null },
    { verdict: 'warning', label: '경고', count: 4 },
    { verdict: 'shortage', label: '부족', count: 0 },
  ],
}

const LINK = ['DEMO-공정 A', 202601, 0.9, 0.9, 3, 4, 0]
function cell(m: number, verdict: MarkRow[2], rank?: number): MarkRow {
  return rank === undefined ? [m, 'DEMO-공정 A', verdict, '96%', m * 100 + 15, 200, 70, 40, LINK] : [m, 'DEMO-공정 A', verdict, '96%', m * 100 + 15, 200, 70, 40, LINK, rank]
}
// 그림마다 판정이 섞인 칸 — 과거 실적 칸(판정 없음)도 하나.
const MARKS: HomeMarks = {
  cols: ['m', 'process', 'verdict', 'rate', 'x', 'y', 'w', 'h', 'link'],
  lob: [cell(0, 'secure'), cell(1, 'warning'), cell(2, null)],
  top5: [cell(0, 'secure', 1), cell(0, 'secure', 2), cell(1, 'shortage', 1)],
  key: [cell(0, 'warning'), cell(1, 'secure')],
  bn: [cell(0, 'shortage', 1), cell(1, 'secure', 1), cell(1, 'secure', 2)],
  now: null,
  lob_label: { x: 0, y: 171, w: 200, h: 150 },
}

beforeEach(() => legendOffStore.getState().clear())
afterEach(() => cleanup())

function context(blocks: Record<string, unknown>): SlotContext {
  return { block: <T,>(name: string) => blocks[name] as T | undefined, layout: LAYOUT, monthLabels: ['26.01'], figures: {}, home: createHomeStore() }
}

function tree(blocks: Record<string, unknown>) {
  return <HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={['26.01']} leadingPast={0} figures={{}} toggles={{}} sheet={null} slots={mergeSlots(slotsL1(context(blocks)))} />
}

function board(blocks: Record<string, unknown>) {
  return render(tree(blocks))
}

function chip(container: HTMLElement, verdict: string): HTMLButtonElement {
  return container.querySelector(`[data-key=home_status_legend] button[data-verdict=${verdict}]`) as HTMLButtonElement
}

/** 그림 자리마다 막 수(LOB 월 그림 — Top 5 포함 · 주요공정 · 상세 B/N). */
function veils(container: HTMLElement): Record<string, number> {
  const count = (fig: string) => container.querySelectorAll(`[data-fig=${fig}] .capa-home-veil`).length
  return { lob: count('lob'), key: count('key'), bn: count('bn') }
}

function expected(verdicts: string[]): Record<string, number> {
  const hit = (rows: MarkRow[]) => rows.filter((one) => one[2] !== null && verdicts.includes(one[2])).length
  return { lob: hit(MARKS.lob) + hit(MARKS.top5), key: hit(MARKS.key), bn: hit(MARKS.bn) }
}

describe('판정 범례 칩', () => {
  it('제목 줄의 바로 아래 자식으로 칩 셋 — 경고 · 부족 뒤에만 달 수(0 도 적음), 확보는 이름만', () => {
    const view = board({ legend: LEGEND })
    const row = view.container.querySelector('[data-key=lob_title_row]') as HTMLElement
    const legend = row.querySelector(':scope > .capa-status-legend') as HTMLElement
    expect(legend).not.toBeNull()
    expect(row.querySelectorAll('.capa-status-legend')).toHaveLength(1)
    const items = [...legend.querySelectorAll<HTMLElement>('.capa-status-legend-item')]
    expect(items.every((item) => item.tagName === 'BUTTON' && (item as HTMLButtonElement).type === 'button')).toBe(true)
    expect(items.map((item) => item.getAttribute('data-verdict'))).toEqual(['secure', 'warning', 'shortage'])
    expect(items.map((item) => item.textContent)).toEqual(['확보', '경고4', '부족0'])
    expect(items[0]?.querySelector('.capa-home-legend-count')).toBeNull()
    const swatches = items.map((item) => (item.querySelector('.capa-status-legend-chip') as HTMLElement).style.background)
    expect(swatches).toEqual(['var(--capa-status-secure)', 'var(--capa-status-warning)', 'var(--capa-status-shortage)'])
  })

  it('덩이가 없으면(옛 응답) 지금 범례(이름 셋 · 수 없음) 그대로', () => {
    const view = board({})
    const legend = view.container.querySelector('[data-key=lob_title_row] > .capa-status-legend') as HTMLElement
    expect(legend.textContent).toBe('확보경고부족')
  })
})

describe('판정 끄기(칩 누름)', () => {
  it('누르면 네 그림에서 그 판정 칸만 막으로 덮고 칩은 aria-pressed — 다시 누르면 걷는다', () => {
    const view = board({ legend: LEGEND, marks: MARKS })
    expect(veils(view.container)).toEqual({ lob: 0, key: 0, bn: 0 })
    const secure = chip(view.container, 'secure')
    expect(secure.getAttribute('aria-pressed')).toBe('false')
    secure.focus()
    expect(document.activeElement).toBe(secure)
    fireEvent.click(secure)
    expect(secure.getAttribute('aria-pressed')).toBe('true')
    expect(veils(view.container)).toEqual(expected(['secure']))
    expect(expected(['secure'])).toEqual({ lob: 3, key: 1, bn: 2 })
    fireEvent.click(chip(view.container, 'shortage'))
    expect(veils(view.container)).toEqual(expected(['secure', 'shortage']))
    fireEvent.click(secure)
    fireEvent.click(chip(view.container, 'shortage'))
    expect(veils(view.container)).toEqual({ lob: 0, key: 0, bn: 0 })
    expect(secure.getAttribute('aria-pressed')).toBe('false')
  })

  it('막은 서버 칸 자리 그대로 · 인쇄에 남는 판 · 판정 없는 칸(과거 실적)은 덮지 않는다', () => {
    const view = board({ legend: LEGEND, marks: MARKS })
    fireEvent.click(chip(view.container, 'warning'))
    const layer = view.container.querySelector('[data-fig=lob] .capa-home-layer') as HTMLElement
    expect(layer.getAttribute('data-print')).toBe('keep')
    expect(layer.getAttribute('aria-hidden')).toBe('true')
    const [veil] = [...layer.querySelectorAll<HTMLElement>('.capa-home-veil')]
    expect([veil?.style.left, veil?.style.top, veil?.style.width, veil?.style.height]).toEqual(['115px', '200px', '70px', '40px'])
    expect(veils(view.container)).toEqual(expected(['warning']))
  })

  it('과부족 보기 LOB 칸은 그 달 막대 끝 밖 글 자리(서버 lob_chart texts)까지 덮는다 — Top 5 · 다른 달 · 다른 그림 칸은 칸 상자 그대로', () => {
    // 확보 달(0) 막대 위 글 자리 · 경고 달(1) 막대 아래 글 자리(경고는 켜 둔 판정).
    const texts: LobTextBox[] = [
      [0, 15, 170, 70, 28],
      [1, 115, 240, 70, 28],
    ]
    const chart: LobChartBlock = { options: [{ value: 'cover', label: '확보 현황' }, { value: 'gap', label: '과부족' }], value: 'gap', locked: false, texts }
    const place = (veil: HTMLElement) => [veil.style.left, veil.style.top, veil.style.width, veil.style.height]
    const view = board({ legend: LEGEND, marks: MARKS, lob_chart: chart })
    fireEvent.click(chip(view.container, 'secure'))
    const lob = [...view.container.querySelectorAll<HTMLElement>('[data-fig=lob] .capa-home-veil')].map(place)
    // LOB 확보 칸(15 · 200 · 70 · 40) ∪ 글 자리(15 · 170 · 70 · 28) — 뒤 둘은 Top 5 확보 칸(글 자리 없음).
    expect(lob).toEqual([
      ['15px', '170px', '70px', '70px'],
      ['15px', '200px', '70px', '40px'],
      ['15px', '200px', '70px', '40px'],
    ])
    fireEvent.click(chip(view.container, 'secure'))
    fireEvent.click(chip(view.container, 'warning'))
    const warned = [...view.container.querySelectorAll<HTMLElement>('[data-fig=lob] .capa-home-veil')].map(place)
    expect(warned).toEqual([['115px', '200px', '70px', '68px']])
    const key = [...view.container.querySelectorAll<HTMLElement>('[data-fig=key] .capa-home-veil')].map(place)
    expect(key).toEqual([['15px', '200px', '70px', '40px']])
  })

  it('화면이 숨으면(<Activity hidden>) 끔이 풀린다 · 범례는 제목 줄의 바로 아래 자식 그대로', () => {
    const wrap = (mode: 'visible' | 'hidden') => <Activity mode={mode}>{tree({ legend: LEGEND, marks: MARKS })}</Activity>
    const view = render(wrap('visible'))
    fireEvent.click(chip(view.container, 'secure'))
    expect(legendOffStore.getState().off).toEqual(['secure'])
    view.rerender(wrap('hidden'))
    expect(legendOffStore.getState().off).toEqual([])
    view.rerender(wrap('visible'))
    expect(veils(view.container)).toEqual({ lob: 0, key: 0, bn: 0 })
    expect(view.container.querySelector('[data-key=lob_title_row] > .capa-status-legend')).not.toBeNull()
  })
})

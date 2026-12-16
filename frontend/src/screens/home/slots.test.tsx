// Purpose: 시험 — HOME 판 화면 자리(slots): 자리가 없거나 빈 짓개를 이은 판은 DOM 이 바이트까지 지금과 같고, 자리를 주면 그 그림만 감싸이며, mergeSlots 가 같은 키를 차례대로 잇고 하나만 둘 자리(범례 · 상세 B/N 접기)는 둘이면 멈추는지.
import { cleanup, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { homeStore } from '../../state/home.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL0a } from './slotsL0a.tsx'
import { slotsL1 } from './slotsL1.tsx'
import { slotsL3 } from './slotsL3.tsx'
import type { BoardLayout, BoardSlots, Sections, TableViewsBlock, Top5Key } from './types.ts'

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
const SECTIONS: Sections = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정 확보율', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const MONTHS = ['26.01', '26.02']
const VIEWS: TableViewsBlock = {
  options: [
    { value: 'value', label: '값' },
    { value: 'diff', label: '차이' },
  ],
  lob: 'value',
  plan: 'value',
  locked: false,
  help: null,
  stopped: false,
}
const KEYS: Top5Key[] = [{ label: '26.01 · DEMO-공정 A · 확보율 90%', left: 10, top: 300, width: 15, height: 280, link: ['DEMO-공정 A', 202601, 0.9, 0.9, 3, 4, 0] }]
const CONTEXT: SlotContext = { block: () => undefined, layout: LAYOUT, monthLabels: MONTHS, figures: {}, home: homeStore }

/** 라벨 칸 줄 — 구획 칸(.capa-home-label-part)은 풀어 월 칸 줄과 하나씩 맞댄다. */
function labelRows(container: HTMLElement): Element[] {
  const column = container.querySelector('[data-key=production_lob_label_canvas]') as HTMLElement
  return [...column.children].flatMap((child) => (child.matches('.capa-home-label-part') ? [...child.children] : [child]))
}

afterEach(() => cleanup())

function board(options: { slots?: BoardSlots | undefined; pass?: boolean; keys?: Top5Key[] | undefined } = {}) {
  const common = {
    layout: LAYOUT,
    sections: SECTIONS,
    monthLabels: MONTHS,
    leadingPast: 0,
    figures: {},
    toggles: { home_show_advance: false },
    sheet: <button type="button" data-key="home_summary_make">요약 엑셀 만들기</button>,
    top5Keys: options.keys,
    views: { block: VIEWS, lob: 'value' as const, plan: 'value' as const, onChange: () => undefined },
  }
  return render(options.pass ? <HomeBoard {...common} slots={options.slots} /> : <HomeBoard {...common} />)
}

/** 판 DOM 글 — useId 값(마운트 차례로 오르는 `_r_n_`)은 판마다 달라 한 글자로 접는다. */
function html(options: Parameters<typeof board>[0] = {}): string {
  const view = board(options)
  const out = view.container.innerHTML.replace(/_r_[0-9a-z]+_/g, 'ID')
  view.unmount()
  return out
}

const probe = (name: string): ReactNode => <span data-probe={name} />

describe('자리 없는 판은 지금 그대로', () => {
  it.each([false, true])('자리 prop 을 넘기지 않은 판 = 빈 자리 · 빈 짓개를 이은 판(Top 5 단추 줄 %s)', (withKeys) => {
    const keys = withKeys ? KEYS : undefined
    const plain = html({ keys })
    expect(plain).toContain('capa-status-legend')
    expect(html({ keys, pass: true, slots: undefined })).toBe(plain)
    expect(html({ keys, pass: true, slots: {} })).toBe(plain)
    const empty = mergeSlots(slotsL0a(CONTEXT), slotsL1(CONTEXT), slotsL3(CONTEXT))
    expect(Object.keys(empty)).toEqual([])
    expect(html({ keys, pass: true, slots: empty })).toBe(plain)
    expect(html({ keys, pass: true, slots: { legend: null, keyMonths: undefined, canvas: false } })).toBe(plain)
    expect(plain).not.toContain('capa-home-fig')
  })
})

describe('자리를 주면 그 그림만 감싼다', () => {
  it.each([
    ['lobLabel', 'lob-label', 'production_lob_label_canvas'],
    ['keyLabel', 'key-label', 'production_lob_label_canvas'],
    ['bnLabel', 'bn-label', 'production_lob_label_canvas'],
    ['lobMonths', 'lob', 'production_lob_month_scroll'],
    ['planMonths', 'plan', 'production_lob_month_scroll'],
    ['keyMonths', 'key', 'production_lob_month_scroll'],
    ['bnMonths', 'bn', 'production_lob_month_scroll'],
  ] as const)('%s → capa-home-fig[data-fig=%s] 하나', (key, fig, column) => {
    const view = board({ pass: true, slots: { [key]: probe(key) } })
    const wraps = view.container.querySelectorAll('.capa-home-fig')
    expect(wraps).toHaveLength(1)
    const wrap = wraps[0] as HTMLElement
    expect(wrap.dataset.fig).toBe(fig)
    expect(wrap.closest(`[data-key=${column}]`)).not.toBeNull()
    // 감싸개 안은 그림 하나 + 자리 하나 차례.
    expect(wrap.children).toHaveLength(2)
    expect(wrap.lastElementChild?.getAttribute('data-probe')).toBe(key)
  })

  it('Top 5 감싸개가 있는 LOB 월 그림은 그 감싸개 안에 자리를 넣는다(새 감싸개 없음)', () => {
    const view = board({ pass: true, keys: KEYS, slots: { lobMonths: probe('lobMonths') } })
    expect(view.container.querySelector('.capa-home-fig')).toBeNull()
    const wrap = view.container.querySelector('.capa-home-top5-wrap') as HTMLElement
    expect(wrap.lastElementChild?.getAttribute('data-probe')).toBe('lobMonths')
  })

  it('범례 자리는 StatusLegend 대신 제목 줄 바로 아래 자식', () => {
    const legend = <div className="capa-status-legend" data-key="home_legend_slot" />
    const view = board({ pass: true, slots: { legend } })
    const row = view.container.querySelector('[data-key=lob_title_row]') as HTMLElement
    expect(row.querySelector(':scope > .capa-status-legend')?.getAttribute('data-key')).toBe('home_legend_slot')
    expect(view.container.querySelector('[data-key=home_status_legend]')).toBeNull()
  })

  it('월 칸 전체 겹층은 capa-home-month-canvas 맨 끝 · 손잡이 줄 끝 자리는 capa-home-scrollbar 맨 끝', () => {
    const view = board({ pass: true, slots: { canvas: probe('canvas'), scrollEnd: probe('scrollEnd') } })
    const canvas = view.container.querySelector('.capa-home-month-canvas') as HTMLElement
    expect(canvas.lastElementChild?.getAttribute('data-probe')).toBe('canvas')
    const bar = view.container.querySelector('[data-key=production_lob_custom_scrollbar]') as HTMLElement
    expect(bar.lastElementChild?.getAttribute('data-probe')).toBe('scrollEnd')
  })

  it('상세 B/N 접기는 라벨 · 월 그림을 감싸고 끝 짝을 두 칸 끝에 하나씩 둔다(두 칸 자식 수 같음)', () => {
    const seen: string[] = []
    const bnFold: NonNullable<BoardSlots['bnFold']> = {
      labels: (figure) => {
        seen.push('labels')
        return <div data-fold="labels">{figure}</div>
      },
      months: (figure) => {
        seen.push('months')
        return <div data-fold="months">{figure}</div>
      },
      foot: [probe('foot-labels'), probe('foot-months')],
    }
    const view = board({ pass: true, slots: { bnFold, bnMonths: probe('bnMonths'), canvas: probe('canvas') } })
    expect(seen).toEqual(['labels', 'months'])
    const labels = labelRows(view.container)
    const canvas = view.container.querySelector('.capa-home-month-canvas') as HTMLElement
    expect(labels.at(-1)?.getAttribute('data-probe')).toBe('foot-labels')
    const flow = [...canvas.children].filter((child) => child.getAttribute('data-probe') !== 'canvas')
    expect(flow.at(-1)?.getAttribute('data-probe')).toBe('foot-months')
    expect(flow).toHaveLength(labels.length)
    // 월 칸 그림 자리(bnMonths)는 접기 감싸개 안의 그림 감싸개에 든다.
    const months = canvas.querySelector('[data-fold=months]') as HTMLElement
    expect(months.querySelector(':scope > .capa-home-fig[data-fig=bn] > [data-probe=bnMonths]')).not.toBeNull()
  })
})

describe('mergeSlots', () => {
  it('같은 키는 짓개 차례대로 한 묶음으로 잇고 빈 자리는 키를 두지 않는다', () => {
    const merged = mergeSlots({ keyMonths: probe('a'), canvas: null }, {}, { keyMonths: probe('b'), scrollEnd: probe('c') })
    expect(Object.keys(merged).sort()).toEqual(['keyMonths', 'scrollEnd'])
    const view = render(<div data-key="host">{merged.keyMonths}</div>)
    const host = view.container.querySelector('[data-key=host]') as HTMLElement
    expect([...host.children].map((child) => child.getAttribute('data-probe'))).toEqual(['a', 'b'])
  })

  it('범례 · 상세 B/N 접기를 둘이 내면 멈춘다', () => {
    const fold: NonNullable<BoardSlots['bnFold']> = { labels: (figure) => figure, months: (figure) => figure }
    expect(() => mergeSlots({ legend: probe('a') }, { legend: probe('b') })).toThrow(/범례/)
    expect(() => mergeSlots({ bnFold: fold }, { bnFold: fold })).toThrow(/접기/)
    expect(mergeSlots({ legend: probe('a') }, { bnFold: fold })).toEqual({ legend: probe('a'), bnFold: fold })
  })
})

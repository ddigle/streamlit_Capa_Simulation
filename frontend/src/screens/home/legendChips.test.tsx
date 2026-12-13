// Purpose: 시험 — HOME 판정 범례 칩(서버 home/legend): 확보 · 경고 · 부족 셋이 제목 줄의 바로 아래 자식(capa-status-legend)으로 서고, 경고 · 부족 뒤에만 달 수를 적는다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { createHomeStore } from '../../state/home.ts'
import { HomeBoard } from './HomeBoard.tsx'
import type { LegendBlock } from './LegendChips.tsx'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL1 } from './slotsL1.tsx'
import type { BoardLayout, Sections } from './types.ts'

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

afterEach(() => cleanup())

function context(blocks: Record<string, unknown>): SlotContext {
  return { block: <T,>(name: string) => blocks[name] as T | undefined, layout: LAYOUT, monthLabels: ['26.01'], figures: {}, home: createHomeStore() }
}

function board(blocks: Record<string, unknown>) {
  return render(
    <HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={['26.01']} leadingPast={0} figures={{}} toggles={{}} sheet={null} slots={mergeSlots(slotsL1(context(blocks)))} />,
  )
}

describe('판정 범례 칩', () => {
  it('제목 줄의 바로 아래 자식으로 칩 셋 — 경고 · 부족 뒤에만 달 수(0 도 적음), 확보는 이름만', () => {
    const view = board({ legend: LEGEND })
    const row = view.container.querySelector('[data-key=lob_title_row]') as HTMLElement
    const legend = row.querySelector(':scope > .capa-status-legend') as HTMLElement
    expect(legend).not.toBeNull()
    expect(row.querySelectorAll('.capa-status-legend')).toHaveLength(1)
    const items = [...legend.querySelectorAll<HTMLElement>('.capa-status-legend-item')]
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

// Purpose: 시험 — 가용설비 「조회일」(Main · Static 대비 일정 카드)과 저장 이력 「비가동 일정 기간」 이 지금 date_range_field 꼴(범위 날짜 판 하나 · 「전체」 칩 없음 · 거꾸로 서지 않음)인지.
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ExploreQuery } from './api.ts'
import { PeriodField } from './SummaryMore.tsx'

afterEach(cleanup)

const EXPLORE: ExploreQuery = { processes: [], filters: {}, start: null, end: null, asOf: null } as unknown as ExploreQuery

describe('조회일 — 지금 render_equipment_period(date_range_field 「조회일」)', () => {
  it('맨 날짜 칸 둘이 아니라 범위 판 값 칸 하나 — 처음 값은 서버 기본 기간', () => {
    const { container } = render(
      <PeriodField
        card={{ default_period: ['2026-12-01', '2027-02-26'], period_limits: ['2016-12-04', '2036-12-04'] }}
        today="2026-12-04"
        explore={EXPLORE}
        setExplore={() => undefined}
        testId="equipment_dashboard_period"
      />,
    )
    expect(container.querySelectorAll('input[type=date]')).toHaveLength(0)
    const root = screen.getByTestId('equipment_dashboard_period')
    expect(root.getAttribute('data-mode')).toBe('range')
    expect(root.getAttribute('data-key')).toBe('equipment_dashboard_start_date_date_panel')
    expect(within(root).getAllByText('조회일').length).toBeGreaterThan(0)
    expect(root.querySelector('.capa-date-field-text')?.textContent).toBe('26.12.01 → 27.02.26')
    // min · max 를 주지 않은 지금 칸 — 「전체」 · 「비움」 칩이 없다.
    const chips = [...root.querySelectorAll('.capa-date-chip')].map((chip) => chip.textContent)
    expect(chips.length).toBeGreaterThan(0)
    expect(chips.join(' ')).not.toContain('전체')
    expect(chips.join(' ')).not.toContain('비움')
  })

  it('판에서 두 날을 골라 「적용」 하면 시작 · 끝을 함께 싣는다(먼저 누른 날이 늦으면 바꿔 잇는다)', () => {
    const setExplore = vi.fn<(next: ExploreQuery) => void>()
    render(
      <PeriodField
        card={{ default_period: ['2026-12-01', '2027-02-26'], period_limits: ['2016-12-04', '2036-12-04'] }}
        today="2026-12-04"
        explore={EXPLORE}
        setExplore={setExplore}
        testId="equipment_gap_period"
      />,
    )
    const root = screen.getByTestId('equipment_gap_period')
    fireEvent.click(root.querySelector('.capa-date-field') as Element)
    fireEvent.click(root.querySelector('[data-day="2026-12-20"]') as Element)
    fireEvent.click(root.querySelector('[data-day="2026-12-10"]') as Element)
    fireEvent.click(root.querySelector('.capa-date-apply') as Element)
    expect(setExplore).toHaveBeenCalledWith(expect.objectContaining({ start: '2026-12-10', end: '2026-12-20' }))
  })
})

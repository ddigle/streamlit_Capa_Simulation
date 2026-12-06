// Purpose: 시험 — 호기 없는 설비 DB 의 Summary › Main 이 지금 「샘플 데이터」 끈 모습인지(카드 값 한 마디 + 풍선 · 본문 빈 줄 한 줄 · 볼 내용 줄 없음).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { screenValues } from '../../state/screenValues.ts'
import type { ExploreQuery, ViewData } from './api.ts'
import { noUnitsOf, SummaryConditions, SummaryMain } from './Summary.tsx'

vi.mock('../../charts/VegaFigure.tsx', () => ({
  VegaFigure: (props: { label: string }) => <div data-testid="vega">{props.label}</div>,
}))

beforeEach(() => {
  screenValues.setState({ values: {} })
})
afterEach(cleanup)

const S = 'available_equipment_status@Summary'
const HELP = '가용설비 현황 「설비 마스터」 탭에서 호기를 입력하거나 「샘플 데이터」 스위치를 켜면 화면을 살펴볼 수 있습니다.'

function data(blocks: Record<string, unknown>): ViewData {
  return { blocks, meta: { today: '2026-11-02' } } as unknown as ViewData
}

const NO_FLEET = data({
  [`${S}/no_units`]: { text: '조회할 호기 없음', help: HELP },
  [`${S}/empty`]: { items: ['등록된 호기가 없습니다.'] },
})

describe('호기 없는 Summary › Main (12-06 물음 1 (가))', () => {
  it('본문은 빈 줄 한 줄만 — 볼 내용 · 보기 · 표현 줄과 결과 상자가 없다', () => {
    render(<SummaryMain data={NO_FLEET} loading={false} theme="light" />)
    const main = screen.getByTestId('equipment-summary-main')
    expect(main.textContent).toBe('등록된 호기가 없습니다.')
    expect(screen.queryByTestId('equipment_explorer_question')).toBeNull()
    expect(main.querySelector('.eq-result')).toBeNull()
    expect(main.querySelector('[data-key="equipment_explorer_row"]')).toBeNull()
  })

  it('카드는 값 한 마디 + 풍선만 — 조회일 · 거름 칸이 없다', () => {
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    const explore: ExploreQuery = { start: null, end: null, processes: [], filters: {} }
    render(
      <CardSlotContext.Provider value={slot}>
        <SummaryConditions data={NO_FLEET} explore={explore} setExplore={vi.fn<(next: ExploreQuery) => void>()} />
      </CardSlotContext.Provider>,
    )
    const head = screen.getByRole('button', { name: /설비 조회 조건/ })
    if (head.getAttribute('aria-expanded') === 'false') fireEvent.click(head)
    expect(slot.querySelector('[data-key="equipment_no_units"]')?.textContent).toBe('조회할 호기 없음')
    expect(slot.querySelector('.eq-no-units button[data-help]')).not.toBeNull()
    expect(screen.queryByTestId('equipment_dashboard_period')).toBeNull()
    expect(slot.querySelectorAll('input, select').length).toBe(0)
    slot.remove()
  })

  it('호기가 있는 묶음에는 표지가 없다', () => {
    expect(noUnitsOf(NO_FLEET)).toEqual({ text: '조회할 호기 없음', help: HELP })
    expect(noUnitsOf(data({ [`${S}/empty`]: { items: ['조건에 맞는 설비가 없습니다.'] } }))).toBeUndefined()
    expect(noUnitsOf(undefined)).toBeUndefined()
  })
})

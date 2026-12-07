// Purpose: 시험 — 가용대수 「보기」 셋째 「가용 대 필요」(views-17): 선택지 셋 · 공정 하나면 그림 · 아니면 그 선택지를 잠그고 까닭(고른 채 잠기면 결과 자리에 까닭 풍선).
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import type { ViewData } from './api.ts'
import { SummaryMain } from './Summary.tsx'
import { TEXT } from './text.ts'

vi.mock('../../charts/VegaFigure.tsx', () => ({
  VegaFigure: (props: { label: string }) => <div data-testid="vega">{props.label}</div>,
}))

beforeEach(() => {
  screenValues.setState({ values: {} })
})
afterEach(cleanup)

const SCREEN = 'available_equipment_status'
const S = `${SCREEN}@Summary`
const LOCK = '공정을 하나만 고르면 가용 대 필요를 봅니다 — 필요 대수는 공정마다 다릅니다.'

function data(blocks: Record<string, unknown>): ViewData {
  return {
    blocks: {
      [`${S}/weekly.heading`]: { items: ['#### 주차별 설비 현황'] },
      [`${S}/weekly.value`]: { items: ['마지막 주 27-W05'] },
      [`${S}/weekly.figure`]: { spec: {}, datasets: {} },
      ...blocks,
    },
    meta: { today: '2026-11-02' },
  } as unknown as ViewData
}

const select = () => screen.getByTestId('equipment_explorer_availability_view') as HTMLSelectElement

describe('가용대수 보기 「가용 대 필요」(views-17)', () => {
  it('보기 선택지는 셋 — 주차별 추이 · 공정별 내역 · 가용 대 필요', () => {
    render(<SummaryMain data={data({ [`${S}/need.lock`]: { text: LOCK } })} loading={false} theme="light" />)
    expect([...select().options].map((option) => option.value)).toEqual(['주차별 추이', '공정별 내역', '가용 대 필요'])
    expect(TEXT.availabilityViews).toHaveLength(3)
  })

  it('공정이 하나가 아니면(need.lock) 그 선택지를 잠그고 까닭을 단다 — 다른 둘은 열림', () => {
    render(<SummaryMain data={data({ [`${S}/need.lock`]: { text: LOCK } })} loading={false} theme="light" />)
    const options = [...select().options]
    const need = options.find((option) => option.value === '가용 대 필요') as HTMLOptionElement
    expect(need.disabled).toBe(true)
    expect(need.title).toBe(LOCK)
    expect(options.filter((option) => option.disabled)).toHaveLength(1)
  })

  it('공정 하나면 그 보기에서 새 그림(need.figure) — 「주차별 추이」 그림 덩이와 따로', () => {
    writeScreenValue(SCREEN, 'availabilityView', '가용 대 필요')
    render(<SummaryMain data={data({ [`${S}/need.figure`]: { spec: {}, datasets: {} }, [`${S}/need.short`]: { items: ['26-W49'] } })} loading={false} theme="light" />)
    const options = [...select().options]
    expect(options.every((option) => !option.disabled)).toBe(true)
    expect(screen.getByTestId('vega').textContent).toBe('가용 대 필요')
    expect(screen.queryByTestId('equipment_explorer_need_lock')).toBeNull()
  })

  it('고른 채 잠기면(공정을 둘로 바꿈) 결과 자리에 잠김 표지 + 까닭 풍선 — 그림 없음', () => {
    writeScreenValue(SCREEN, 'availabilityView', '가용 대 필요')
    render(<SummaryMain data={data({ [`${S}/need.lock`]: { text: LOCK } })} loading={false} theme="light" />)
    const mark = screen.getByTestId('equipment_explorer_need_lock')
    expect(mark.textContent).toContain('가용 대 필요')
    expect(mark.querySelector('[data-help]')).toBeTruthy()
    expect(screen.queryByTestId('vega')).toBeNull()
  })
})

// Purpose: 시험 — Summary › Main 「Qual 일정」 · 「단계 전환」(볼 내용 단추 · 보기 · 표현 · 결과 상자 · 카드 칸 갈래 · 숨긴 칸).
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../../api/types.ts'
import { screenValues } from '../../state/screenValues.ts'
import type { ViewData } from './api.ts'
import { SummaryMain } from './Summary.tsx'
import { MainResult, mainUses } from './MainUnits.tsx'
import { MoreResult, shownTable } from './SummaryMore.tsx'

const S = 'available_equipment_status@Summary'

function table(columns: { name: string; hidden?: boolean; pinned?: boolean }[], rows: string[][]): TableBlock {
  return {
    columns: columns.map((column) => ({ label: column.name, kind: 'text', align: 'left', ...column })),
    rows: rows.map((row) => row.map((text) => ({ value: text, text }))),
    height: 'content',
  }
}

function data(): ViewData {
  return {
    blocks: {
      [`${S}/qual.heading`]: { items: ['#### Qual 일정 · 2026-11-02'] },
      [`${S}/qual.table`]: table([{ name: '설비명' }, { name: '공정소분류' }, { name: 'Qual일정' }], [['EQ-1', '표시-DA', '2026-11-10']]),
      [`${S}/qual.counts`]: table([{ name: 'Qual상태' }, { name: '설비대수' }], [['계획', '1']]),
      [`${S}/transition.heading`]: { items: ['#### 단계 전환 · 2026-11-01 ~ 2027-01-25 · 기준일 2026-11-02'] },
      [`${S}/transition.metrics`]: {
        items: [
          { label: '전환 일정', value: '2건' },
          { label: '대상 설비', value: '1대' },
        ],
      },
      [`${S}/transition.summary`]: table([{ name: '전환단계' }, { name: '일정상태' }, { name: '전환건수' }], [['입고', '완료', '1']]),
      [`${S}/transition.list`]: table(
        [{ name: '설비명', pinned: true }, { name: '전환단계' }, { name: '설비키', hidden: true }],
        [['EQ-1', '입고', 'EQ-1']],
      ),
    },
    meta: { today: '2026-11-02' },
  } as unknown as ViewData
}

beforeEach(() => screenValues.setState({ values: {} }))
afterEach(cleanup)

describe('카드 칸 갈래(지금 탐색기 판정)', () => {
  it('조회일은 가용대수 · 단계 전환 · 생애주기 일정, 기준일은 그 밖과 단계 전환', () => {
    expect(mainUses('가용대수', '주차별 추이')).toEqual({ period: true, asOf: false })
    expect(mainUses('Qual 일정', '호기 목록')).toEqual({ period: false, asOf: true })
    expect(mainUses('단계 전환', '단계별 건수')).toEqual({ period: true, asOf: true })
    expect(mainUses('호기 현황', '생애주기 일정')).toEqual({ period: true, asOf: false })
  })
})

describe('숨긴 칸', () => {
  it('서버가 hidden 으로 표지한 칸은 머리와 줄에서 걷는다', () => {
    const shown = shownTable(data().blocks[`${S}/transition.list`] as TableBlock)
    expect(shown.columns.map((column) => column.name)).toEqual(['설비명', '전환단계'])
    expect(shown.rows[0]?.map((cell) => cell.text)).toEqual(['EQ-1', '입고'])
  })
})

describe('MoreResult', () => {
  it('Qual 일정 — 호기 목록은 제목과 표, 분포 「표」 는 Qual상태 표', () => {
    const { rerender } = render(<MoreResult data={data()} question="Qual 일정" view="호기 목록" expression="차트" />)
    expect(screen.getByRole('heading', { level: 4 }).textContent).toContain('Qual 일정 · 2026-11-02')
    expect(screen.getByRole('table', { hidden: true, name: 'Qual 일정 · 2026-11-02' }).textContent).toContain('표시-DA')
    rerender(<MoreResult data={data()} question="Qual 일정" view="Qual상태 분포" expression="표" />)
    expect(screen.getByRole('table', { hidden: true }).textContent).toContain('계획')
  })

  it('단계 전환 — 단계별 건수는 지표 다섯 줄과 표현, 목록은 고정 칸이 선 표(숨긴 설비키 없음)', () => {
    const { container, rerender } = render(<MoreResult data={data()} question="단계 전환" view="단계별 건수" expression="표" />)
    const metrics = container.querySelector('[data-key=equipment_transition_metrics]')
    expect(metrics?.textContent).toContain('전환 일정2건')
    expect(screen.getByRole('table', { hidden: true }).textContent).toContain('입고')
    rerender(<MoreResult data={data()} question="단계 전환" view="전환 일정 목록" expression="표" />)
    const grid = screen.getByRole('table', { hidden: true })
    expect(within(grid).queryByText('설비키')).toBeNull()
    expect(grid.querySelector('th[data-pinned]')?.textContent).toContain('설비명')
    expect(grid.querySelector('td[data-pinned]')?.textContent).toBe('EQ-1')
  })

  it('맞는 전환이 없으면 제목 뒤 회색 한 줄만', () => {
    const value = data()
    value.blocks[`${S}/transition.empty`] = { items: ['조건에 맞는 설비 단계 전환 일정이 없습니다.'] }
    const { container } = render(<MoreResult data={value} question="단계 전환" view="단계별 건수" expression="차트" />)
    expect(container.querySelector('.capa-caption')?.textContent).toBe('조건에 맞는 설비 단계 전환 일정이 없습니다.')
    expect(container.querySelector('[data-key=equipment_transition_metrics]')).toBeNull()
  })
})

describe('MainResult 갈래', () => {
  it('따로 창구 덩이가 Qual 일정 · 단계 전환이면 그 결과 상자를 — 앞 볼 내용 덩이가 남은 동안은 그 볼 내용의 첫 보기로', () => {
    const qual = data()
    delete qual.blocks[`${S}/transition.heading`]
    const { rerender } = render(<MainResult data={qual} question="Qual 일정" view="Qual상태 분포" expression="표" />)
    expect(screen.getByRole('table', { hidden: true }).textContent).toContain('계획')
    rerender(<MainResult data={qual} question="단계 전환" view="전환 일정 목록" expression="표" />)
    expect(screen.getByRole('table', { hidden: true, name: 'Qual 일정 · 2026-11-02' }).textContent).toContain('표시-DA')
  })
})

describe('SummaryMain 머리 줄', () => {
  it('Qual 일정 · 단계 전환은 연결 대기 표지가 없고 고르면 그 보기 고르기 · 결과가 선다', () => {
    render(<SummaryMain data={{ blocks: {}, meta: { today: '2026-11-02' } } as unknown as ViewData} loading={false} theme="light" main={data()} />)
    const row = screen.getByTestId('equipment_explorer_question')
    expect(within(row).getByRole('button', { name: 'Qual 일정' }).hasAttribute('data-pending')).toBe(false)
    expect(within(row).getByRole('button', { name: '단계 전환' }).hasAttribute('data-pending')).toBe(false)
    expect(within(row).getByRole('button', { name: '호기 현황' }).hasAttribute('data-pending')).toBe(false)
    fireEvent.click(within(row).getByRole('button', { name: '단계 전환' }))
    const views = screen.getByTestId('equipment_explorer_transition_view') as HTMLSelectElement
    expect(views.value).toBe('단계별 건수')
    // 「단계별 건수」 는 표현(차트 · 표)이 선다 — 목록 보기는 표현이 없다.
    expect(screen.getByTestId('equipment_explorer_expression')).toBeTruthy()
    fireEvent.change(views, { target: { value: '전환 일정 목록' } })
    expect(screen.queryByTestId('equipment_explorer_expression')).toBeNull()
    expect(screen.queryByText('이 볼 내용은 다음 판에서 옮깁니다 — 연결 대기')).toBeNull()
    fireEvent.click(within(row).getByRole('button', { name: 'Qual 일정' }))
    expect((screen.getByTestId('equipment_explorer_qual_view') as HTMLSelectElement).value).toBe('호기 목록')
  })
})

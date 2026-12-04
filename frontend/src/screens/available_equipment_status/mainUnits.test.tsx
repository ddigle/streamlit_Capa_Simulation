// Purpose: 시험 — Main 「호기 현황」 · 「비가동 호기」 고르기 · 보기 · 표현, 카드 조회일 ↔ 기준일, 따로 창구 질의 꼴(볼 내용 넷), 결과 상자 덩이 그리기.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { screenValues } from '../../state/screenValues.ts'
import type { ExploreQuery, ViewData } from './api.ts'
import { MainResult, mainSearch, mainUses } from './MainUnits.tsx'
import { SummaryConditions, SummaryMain } from './Summary.tsx'

vi.mock('../../charts/PlotlyFigure.tsx', () => ({
  PlotlyFigure: (props: { label: string }) => <div data-testid="plotly">{props.label}</div>,
}))
vi.mock('../../charts/VegaFigure.tsx', () => ({
  VegaFigure: (props: { label: string }) => <div data-testid="vega">{props.label}</div>,
}))

beforeEach(() => {
  screenValues.setState({ values: {} })
})
afterEach(cleanup)

const S = 'available_equipment_status@Summary'

function data(blocks: Record<string, unknown>): ViewData {
  return { blocks, meta: { today: '2026-11-02' } } as unknown as ViewData
}

function table(columns: string[], rows: string[][]) {
  return {
    columns: columns.map((name) => ({ name, label: name, kind: 'text', align: 'left' })),
    rows: rows.map((row) => row.map((text) => ({ value: text, text }))),
    height: 'content',
  }
}

const CARD = {
  [`${S}/card`]: {
    processes: [{ value: 'Mold', label: 'Mold' }],
    filters: [],
    period: ['2026-11-01', '2027-01-25'],
    default_period: ['2026-11-01', '2027-01-25'],
    // 기준일 칸 재료(서버 — 지금 date_panel._limits 범위).
    as_of: { label: '기준일', default: '2026-11-02', min: '2016-11-02', max: '2036-11-02' },
  },
}

describe('mainUses', () => {
  it('지금 uses_period · uses_as_of — 생애주기 일정만 조회일, 단계 전환은 둘 다', () => {
    expect(mainUses('가용대수', '주차별 추이')).toEqual({ period: true, asOf: false })
    expect(mainUses('호기 현황', '상태 분포')).toEqual({ period: false, asOf: true })
    expect(mainUses('호기 현황', '생애주기 일정')).toEqual({ period: true, asOf: false })
    expect(mainUses('비가동 호기', '그 달 전체')).toEqual({ period: false, asOf: true })
    expect(mainUses('단계 전환', '단계별 건수')).toEqual({ period: true, asOf: true })
  })
})

describe('mainSearch', () => {
  it('볼 내용 · 보기 · 기준일 · 거름 · 테마를 싣고 빈 값은 싣지 않는다', () => {
    const query = new URLSearchParams(
      mainSearch(
        { revision: null, period: [202611, 202701] },
        { start: null, end: null, processes: ['Mold'], filters: { 공정구분: ['L~A'] } },
        { question: '비가동 호기', view: '그 달 전체', asOf: '2026-10-11' },
        'dark',
      ),
    )
    expect(query.get('question')).toBe('비가동 호기')
    expect(query.get('view')).toBe('그 달 전체')
    expect(query.get('as_of')).toBe('2026-10-11')
    expect(query.get('processes')).toBe('["Mold"]')
    expect(query.get('f.공정구분')).toBe('["L~A"]')
    expect(query.get('from')).toBe('202611')
    expect(query.get('start')).toBeNull()
    expect(query.get('theme')).toBe('dark')
    const plain = new URLSearchParams(
      mainSearch({ revision: null, period: null }, { start: null, end: null, processes: [], filters: {} }, { question: '호기 현황', view: '상태 분포', asOf: null }, 'light'),
    )
    expect(plain.get('as_of')).toBeNull()
    // 단계 전환 — 보기는 싣지 않고(두 보기를 함께 받음) 거름 셋은 고른 것만, 일정상태 「전체」 는 싣지 않는다.
    const transition = new URLSearchParams(
      mainSearch(
        { revision: null, period: null },
        { start: null, end: null, processes: [], filters: {} },
        { question: '단계 전환', view: '', asOf: '2026-11-02', stages: ['Qual'], schedule: '전체', confirmations: [] },
        'light',
      ),
    )
    expect(transition.get('view')).toBeNull()
    expect(transition.get('stages')).toBe('["Qual"]')
    expect(transition.get('schedule')).toBeNull()
    expect(transition.get('confirmations')).toBeNull()
  })
})

describe('SummaryMain', () => {
  it('호기 현황 · 비가동 호기를 고르면 그 볼 내용의 보기가 서고(볼 내용마다 따로 남음) 결과는 따로 창구 덩이다', () => {
    render(<SummaryMain data={data({})} loading={false} theme="light" main={undefined} />)
    const unit = screen.getByRole('button', { name: '호기 현황' })
    expect(unit.getAttribute('data-pending')).toBeNull()
    expect(screen.getByRole('button', { name: '비가동 호기' }).getAttribute('data-pending')).toBeNull()
    expect(screen.getByRole('button', { name: 'Qual 일정' }).getAttribute('data-pending')).toBeNull()
    fireEvent.click(unit)
    const select = screen.getByTestId('equipment_explorer_unit_view') as HTMLSelectElement
    expect([...select.options].map((option) => option.value)).toEqual(['상태 분포', '호기 목록', '생애주기 일정'])
    // 상태 분포는 「표현」(차트 · 표)이 선다.
    expect(screen.getByRole('group', { name: '표현' })).toBeTruthy()
    fireEvent.change(select, { target: { value: '호기 목록' } })
    expect(screen.queryByRole('group', { name: '표현' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '비가동 호기' }))
    const inactive = screen.getByTestId('equipment_explorer_inactive_view') as HTMLSelectElement
    expect(inactive.value).toBe('기준일 시점')
    fireEvent.click(screen.getByRole('button', { name: '호기 현황' }))
    expect((screen.getByTestId('equipment_explorer_unit_view') as HTMLSelectElement).value).toBe('호기 목록')
    expect(screen.queryByText('이 볼 내용은 다음 판에서 옮깁니다 — 연결 대기')).toBeNull()
  })

  it('조건 카드는 고른 보기가 쓰는 칸만 — 가용대수 · 생애주기 일정은 조회일, 호기 현황 · 비가동 호기는 기준일(비면 오늘)', () => {
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    const setExplore = vi.fn<(next: ExploreQuery) => void>()
    const explore: ExploreQuery = { start: null, end: null, processes: [], filters: {} }
    render(
      <CardSlotContext.Provider value={slot}>
        <SummaryConditions data={data(CARD)} explore={explore} setExplore={setExplore} />
        <SummaryMain data={data({})} loading={false} theme="light" />
      </CardSlotContext.Provider>,
    )
    fireEvent.click(screen.getByRole('button', { name: /설비 조회 조건/ }))
    // 카드 아이콘은 지금 condition_card 기본(:material/tune:).
    expect(screen.getByRole('button', { name: /설비 조회 조건/ }).querySelector('.capa-icon')?.textContent).toBe('tune')
    expect(screen.queryByTestId('equipment_dashboard_period')).not.toBeNull()
    expect(screen.queryByTestId('equipment_explorer_as_of')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '비가동 호기' }))
    expect(screen.queryByTestId('equipment_dashboard_period')).toBeNull()
    // 기준일은 지금 date_field 와 같은 날짜 판(한 날) — 비면 오늘, 「적용」 이 값을 넘긴다.
    const asOf = screen.getByTestId('equipment_explorer_as_of')
    expect(asOf.querySelector('.capa-date-field-text')?.textContent).toBe('26.11.02')
    fireEvent.click(asOf.querySelector('.capa-date-field') as Element)
    fireEvent.click(screen.getByLabelText('이전 달'))
    fireEvent.click(asOf.querySelector('[data-day="2026-10-11"]') as Element)
    fireEvent.click(asOf.querySelector('.capa-date-apply') as Element)
    expect(setExplore).toHaveBeenLastCalledWith({ ...explore, asOf: '2026-10-11' })
    fireEvent.click(screen.getByRole('button', { name: '호기 현황' }))
    fireEvent.change(screen.getByTestId('equipment_explorer_unit_view'), { target: { value: '생애주기 일정' } })
    expect(screen.queryByTestId('equipment_dashboard_period')).not.toBeNull()
    expect(screen.queryByTestId('equipment_explorer_as_of')).toBeNull()
  })
})

describe('MainResult', () => {
  it('그리다 난 오류는 지금 render_data_error — 자리에는 「데이터 Error」 마크 + 둘째 칸만(글은 알림 EQ-09), 빈 상태 글이면 회색 한 줄', () => {
    const { container } = render(
      <MainResult
        data={data({ [`${S}/main.data_error`]: { code: 'EQ-09', mark: '데이터 Error', next: 'Alarm 확인 필요', line: null } })}
        question="호기 현황"
        view="상태 분포"
        expression="차트"
      />,
    )
    const mark = screen.getByTestId('equipment_main_data_error')
    expect(mark.getAttribute('data-code')).toBe('EQ-09')
    expect(mark.parentElement?.querySelector('.capa-data-error-mark-next')?.textContent).toBe('Alarm 확인 필요')
    expect(container.querySelector('.eq-error')).toBeNull()
    cleanup()
    render(
      <MainResult
        data={data({ [`${S}/main.data_error`]: { code: 'EQ-09', mark: null, next: null, line: '불러온 리비전이 없습니다' } })}
        question="호기 현황"
        view="상태 분포"
        expression="차트"
      />,
    )
    expect(screen.queryByTestId('equipment_main_data_error')).toBeNull()
    expect(screen.getByText('불러온 리비전이 없습니다').className).toBe('capa-caption')
  })

  it('상태 분포 — 제목 줄(제목 · 센 호기 수 + 풍선) 아래 표현이 차트면 그림, 표면 표', () => {
    const blocks = data({
      [`${S}/unit.heading`]: { items: ['#### 호기 생애주기 상태 · 2026-11-02'] },
      [`${S}/unit.value`]: { items: ['설비 마스터 12대'], help: '설비 마스터의 호기만 셉니다.' },
      [`${S}/unit.counts`]: table(['상태', '설비대수'], [['가용', '10']]),
      [`${S}/unit.figure`]: { spec: {}, datasets: {}, config: {}, chart: {} },
    })
    const { rerender } = render(<MainResult data={blocks} question="호기 현황" view="상태 분포" expression="차트" />)
    expect(screen.getByRole('heading', { level: 4 }).textContent).toBe('호기 생애주기 상태 · 2026-11-02')
    expect(screen.getByText('설비 마스터 12대')).toBeTruthy()
    expect(screen.getByRole('button', { name: '도움말' })).toBeTruthy()
    expect(screen.getByTestId('vega').textContent).toBe('호기 생애주기 상태 · 2026-11-02')
    rerender(<MainResult data={blocks} question="호기 현황" view="상태 분포" expression="표" />)
    expect(screen.queryByTestId('vega')).toBeNull()
    expect(screen.getByRole('table', { hidden: true })).toBeTruthy()
  })

  it('생애주기 일정 — Gantt 와 자른 줄(풍선), 비가동 호기 — 제목 풍선 · 빈 결과 한 줄, 오류는 경고 칸', () => {
    const { rerender } = render(
      <MainResult
        data={data({
          [`${S}/lifecycle.heading`]: { items: ['#### 호기별 생애주기 일정'] },
          [`${S}/lifecycle.figure`]: { data: [], layout: {}, config: {}, chart: {} },
          [`${S}/lifecycle.more`]: { items: ['40행까지 · 3행 더 있음'], help: '호기 이름 순으로 40행만 그렸습니다.' },
        })}
        question="호기 현황"
        view="생애주기 일정"
        expression="차트"
      />,
    )
    expect(screen.getByTestId('plotly').textContent).toBe('호기별 생애주기 일정')
    expect(screen.getByText('40행까지 · 3행 더 있음')).toBeTruthy()
    rerender(
      <MainResult
        data={data({
          [`${S}/inactive.heading`]: { items: ['#### 비가동 호기 · 2026-10 달 전체 · 0대'], help: '기준일이 든 달 안에서 …' },
          [`${S}/inactive.empty`]: { items: ['기준일이 든 달과 조건에 비가동 호기가 없습니다.'] },
        })}
        question="비가동 호기"
        view="그 달 전체"
        expression="차트"
      />,
    )
    expect(screen.getByRole('heading', { level: 4 }).firstElementChild?.textContent).toBe('비가동 호기 · 2026-10 달 전체 · 0대')
    expect(screen.getByRole('button', { name: '도움말' })).toBeTruthy()
    expect(screen.queryByRole('table', { hidden: true })).toBeNull()
    expect(screen.getByText('기준일이 든 달과 조건에 비가동 호기가 없습니다.')).toBeTruthy()
    rerender(
      <MainResult data={data({ [`${S}/main.error`]: { items: ['시작일은 종료일보다 늦을 수 없습니다.'] } })} question="단계 전환" view="단계별 건수" expression="차트" />,
    )
    expect(screen.getByRole('alert').textContent).toBe('시작일은 종료일보다 늦을 수 없습니다.')
  })
})

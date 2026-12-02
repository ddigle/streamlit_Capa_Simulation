// 「Static 대비 일정」 — 질의 꼴 · 칸 누름(같은 칸 다시 = 닫기) · 호기 필터 컬럼을 빼면 그 값도 풀림 · 줄 끝 표지 · 근거 카드 빈 자리.
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChartPress } from '../../charts/index.ts'
import { CardSlotContext } from '../../shell/slots.tsx'
import { GAP_EMPTY, gapFileHref, gapSearch, type GapPicks, type ViewData } from './api.ts'
import { GapConditions, GapMain } from './Gap.tsx'

vi.mock('../../charts/PlotlyFigure.tsx', () => ({
  PlotlyFigure: (props: { label: string; onPress?: (press: ChartPress) => void }) => (
    <div>
      <span>{props.label}</span>
      {props.onPress ? (
        <>
          <button type="button" onClick={() => props.onPress?.({ points: [{ curveNumber: 0, pointNumber: 0, x: 0, y: 0, customdata: [202612, 'sched:available', '풍선'] }], link: null })}>
            칸 26.12 가용
          </button>
          <button type="button" onClick={() => props.onPress?.({ points: [{ curveNumber: 0, pointNumber: 0, x: 0, y: 0, customdata: ['머리'] }], link: null })}>
            머리 칸
          </button>
        </>
      ) : null}
    </div>
  ),
}))

afterEach(cleanup)

const G = 'available_equipment_status@Summary/gap'

function data(blocks: Record<string, unknown>): ViewData {
  return { blocks, meta: { today: '2026-11-02' } } as unknown as ViewData
}

const SHEET = {
  [`${G}.row`]: { result: '분류별 내역', detail: '시트', help: '조회 결과 — …', marks: [{ text: '호기 필터', icon: 'filter_alt', help: '공정구분: L~A~X — 호기 2개만 더합니다.' }], files: { csv: 'a.csv', xlsx: 'a.xlsx' } },
  [`${G}.sheet.frame`]: { fingerprint: 'fp1', months: [202612, 202701], label_px: 260, narrow_label_px: 150, narrow_max: 640, month_px: 100, visible: 2, height: 425, scrollbar_px: 10, cell: null },
  [`${G}.sheet.labels`]: { data: [], layout: {}, config: {}, chart: { schema: '1', theme: 'light', traces: [], click: null } },
  [`${G}.sheet.months`]: { data: [], layout: {}, config: {}, chart: { schema: '1', theme: 'light', traces: [], click: null } },
  [`${G}.evidence`]: { label: '근거', help: '시트의 칸을 누르면 …', empty: '고른 칸이 없습니다.' },
}

describe('gapSearch', () => {
  it('고른 값을 질의에 싣고 빈 값은 싣지 않는다', () => {
    const picks: GapPicks = { ...GAP_EMPTY, process: 'Mold', result: '분류별 내역', ucols: ['공정구분'], uvals: { 공정구분: ['L~A~X'] }, cell: ['fp1', 202612, 'sched:available'] }
    const query = new URLSearchParams(gapSearch({ revision: null, period: null }, { start: null, end: null, processes: [], filters: {} }, picks, 'dark'))
    expect(query.get('process')).toBe('Mold')
    expect(query.get('result')).toBe('분류별 내역')
    expect(query.get('ucols')).toBe('["공정구분"]')
    expect(query.get('u.공정구분')).toBe('["L~A~X"]')
    expect(query.get('cell')).toBe('fp1|202612|sched:available')
    expect(query.get('cats')).toBeNull()
    expect(query.get('theme')).toBe('dark')
  })

  it('내려받기 주소는 그림 테마 · 고른 칸을 뺀다', () => {
    const href = gapFileHref('sheet.xlsx', '?result=%EB%B6%84&theme=dark&cell=fp1%7C202612%7Cx')
    expect(href).toContain('/views/available-equipment/gap/sheet.xlsx?')
    expect(href).not.toContain('theme=')
    expect(href).not.toContain('cell=')
  })
})

describe('GapMain', () => {
  it('칸을 누르면 (범위 지문, 달, 행)을 적고 같은 칸을 다시 누르면 닫는다 — 머리 칸은 무시', () => {
    const setPicks = vi.fn<(next: GapPicks) => void>()
    const picks: GapPicks = { ...GAP_EMPTY, result: '분류별 내역' }
    const { rerender } = render(<GapMain data={data(SHEET)} picks={picks} setPicks={setPicks} loading={false} search="?x=1" />)
    fireEvent.click(screen.getByRole('button', { name: '머리 칸' }))
    expect(setPicks).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: '칸 26.12 가용' }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...picks, cell: ['fp1', 202612, 'sched:available'] })
    const opened: GapPicks = { ...picks, cell: ['fp1', 202612, 'sched:available'] }
    rerender(<GapMain data={data(SHEET)} picks={opened} setPicks={setPicks} loading={false} search="?x=1" />)
    fireEvent.click(screen.getByRole('button', { name: '칸 26.12 가용' }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...opened, cell: null })
  })

  it('전환 줄 끝에 표지와 「내려받기 ▾」 가 서고, 근거 카드는 빈 자리 이름 · 한 줄이다', () => {
    render(<GapMain data={data(SHEET)} picks={{ ...GAP_EMPTY, result: '분류별 내역' }} setPicks={vi.fn<(next: GapPicks) => void>()} loading={false} search="?x=1" />)
    expect(screen.getByRole('group', { name: '조회 결과' })).toBeTruthy()
    expect(screen.getByRole('group', { name: '표시' })).toBeTruthy()
    expect(screen.getByText('호기 필터')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: '내려받기' }))
    expect(screen.getByRole('menuitem', { name: '시트 CSV' }).getAttribute('download')).toBe('a.csv')
    expect(screen.getByRole('menuitem', { name: '시트 엑셀' }).getAttribute('download')).toBe('a.xlsx')
    expect(screen.getByText('근거')).toBeTruthy()
    expect(screen.getByText('고른 칸이 없습니다.')).toBeTruthy()
  })

  it('조회 결과를 바꾸면 고른 칸을 걷는다', () => {
    const setPicks = vi.fn<(next: GapPicks) => void>()
    const picks: GapPicks = { ...GAP_EMPTY, result: '분류별 내역', cell: ['fp1', 202612, 'sched:available'] }
    render(<GapMain data={data(SHEET)} picks={picks} setPicks={setPicks} loading={false} search="?x=1" />)
    fireEvent.click(within(screen.getByRole('group', { name: '조회 결과' })).getByRole('button', { name: '확보율 교차검증' }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...picks, result: '확보율 교차검증', cell: null })
  })

  it('멈춘 회차는 회색 한 줄과 풍선이다(공정별 Cut-off 가 없음)', () => {
    render(
      <GapMain
        data={data({ [`${G}.lines`]: { items: [{ text: '공정별 Cut-off 가 없습니다.', help: '공정별 Cut-off 를 먼저 적어야 …' }] } })}
        picks={GAP_EMPTY}
        setPicks={vi.fn<(next: GapPicks) => void>()}
        loading={false}
        search=""
      />,
    )
    expect(screen.getByText('공정별 Cut-off 가 없습니다.')).toBeTruthy()
    expect(screen.queryByRole('group', { name: '조회 결과' })).toBeNull()
  })
})

describe('GapMain 조회일 거꾸로', () => {
  it('시작이 끝보다 늦으면 Main 과 같은 거절 글 한 칸(경고 칸)만 선다', () => {
    render(
      <GapMain
        data={data({ [`${G}.period_error`]: { items: ['시작일은 종료일보다 늦을 수 없습니다.'] } })}
        picks={GAP_EMPTY}
        setPicks={vi.fn<(next: GapPicks) => void>()}
        loading={false}
        search=""
      />,
    )
    expect(screen.getByRole('alert').textContent).toBe('시작일은 종료일보다 늦을 수 없습니다.')
  })
})

describe('GapConditions', () => {
  function withSlot(node: React.ReactNode) {
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    return { slot, node: <CardSlotContext.Provider value={slot}>{node}</CardSlotContext.Provider> }
  }

  it('호기 필터 컬럼을 빼면 그 컬럼의 값 선택도 풀리고, 초기화는 모두 비운다', () => {
    const setPicks = vi.fn<(next: GapPicks) => void>()
    const picks: GapPicks = { ...GAP_EMPTY, result: '분류별 내역', ucols: ['공정구분', 'Model'], uvals: { 공정구분: ['Line-A'], Model: ['M-1'] } }
    const card = {
      period: ['2026-11-01', '2027-01-25'],
      default_period: ['2026-11-01', '2027-01-25'],
      process: { label: '공정', options: [{ value: '전체 합계', label: '전체 합계' }], value: '전체 합계' },
      units: {
        label: '호기 필터',
        columns_label: '필터할 컬럼',
        placeholder: '컬럼 선택',
        reset: '호기 필터 초기화',
        columns: ['공정구분', 'Model'],
        chosen: ['공정구분', 'Model'],
        values: [
          { column: '공정구분', options: ['Line-A'], picked: ['Line-A'] },
          { column: 'Model', options: ['M-1', 'M-2'], picked: ['M-1'] },
        ],
      },
    }
    const { node } = withSlot(
      <GapConditions
        data={data({ [`${G}.card`]: card })}
        explore={{ start: null, end: null, processes: [], filters: {} }}
        setExplore={vi.fn<(next: unknown) => void>()}
        picks={picks}
        setPicks={setPicks}
      />,
    )
    render(node)
    fireEvent.click(screen.getByRole('button', { name: /설비 조회 조건/ }))
    const columns = screen.getByTestId('equipment_gap_unit_filter_columns_v1')
    fireEvent.click(within(columns).getByRole('button', { expanded: false }))
    fireEvent.click(within(columns).getByRole('checkbox', { name: 'Model' }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...picks, ucols: ['공정구분'], uvals: { 공정구분: ['Line-A'] }, cell: null })
    fireEvent.click(screen.getByRole('button', { name: '모두 고르기' }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...picks, uvals: { ...picks.uvals, Model: ['M-1', 'M-2'] }, cell: null })
    fireEvent.click(screen.getByRole('button', { name: /호기 필터 초기화/ }))
    expect(setPicks).toHaveBeenLastCalledWith({ ...picks, ucols: [], uvals: {}, cell: null })
  })
})

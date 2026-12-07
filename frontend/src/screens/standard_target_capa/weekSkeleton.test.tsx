// Purpose: 시험 — 표준 목표 주차 표 새 주 뼈대(grid-04 · 리드 L21 D9)를 화면 조회일로 판정한다: 앞쪽 새 주는 분류 칸 뒤 · 주차 앞에 서고, 고른 조회일 밖(앱 조회기간 끝까지)의 뒤쪽 뼈대는 서지 않으며, 받은 뒤 걷힌다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { appStore } from '../../state/app.ts'
import { newRangeColumns, rangeWeeks, type DayRange } from '../../ui/newColumns.ts'
import { weekDates } from './conditions.ts'
import { WeekTable } from './WeekTable.tsx'

afterEach(() => {
  cleanup()
  appStore.setState({ period: null })
})

// 26년 11월 조회일(2026-11-01 ~ 2026-11-30)의 주차 26-W44 ~ 26-W49 표 — 합성 표본 꼴.
const NOVEMBER = ['26-W44', '26-W45', '26-W46', '26-W47', '26-W48', '26-W49']
const SHOWN: DayRange = ['2026-11-01', '2026-11-30']
const TABLE = {
  columns: [{ name: '공정', label: '공정' }],
  weeks: NOVEMBER.map((name) => ({ name, label: name })),
  rows: [{ cells: ['DEMO-공정 A'], values: NOVEMBER.map((_name, index) => String(index + 1)), group: 0, boundary: null }],
  widths: [120],
  page: null,
}

function fetchingClient(screen: string): { client: QueryClient; finish: () => void } {
  const client = new QueryClient()
  let finish = () => {}
  void client.fetchQuery({ queryKey: [screen, 'view'], queryFn: () => new Promise<number>((resolve) => (finish = () => resolve(1))) })
  return { client, finish: () => finish() }
}

function draw(asked: DayRange, period: [number, number], table = TABLE) {
  // 앱 조회기간은 조회일보다 넓다(26.10 ~ 28.12) — 옛 판정(앱 조회기간)이면 뒤쪽에 화면 밖 뼈대가 섰다.
  appStore.setState({ period })
  const { client, finish } = fetchingClient('w')
  const view = render(
    <QueryClientProvider client={client}>
      <WeekTable screen="w" name="w" table={table as never} label="주차별" dates={{ asked, shown: SHOWN }} />
    </QueryClientProvider>,
  )
  return { view, finish }
}

/** 머리 줄 차례 — 뼈대는 「[열 이름]」, 서버 칸은 글. */
function headOrder(root: HTMLElement): string[] {
  return [...root.querySelectorAll('thead th')].map((cell) => (cell.hasAttribute('data-skeleton') ? `[${cell.getAttribute('aria-label')}]` : (cell.textContent ?? '')))
}

/** 몸 줄 차례 — 뼈대 칸은 「·」. */
function rowOrder(root: HTMLElement): string[] {
  return [...root.querySelectorAll('tbody tr:first-child > *')].map((cell) => (cell.hasAttribute('data-skeleton') ? '·' : (cell.textContent ?? '')))
}

describe('주차 표 새 주 뼈대 — 화면 조회일 판정', () => {
  it('조회일 시작을 26.10.01 로 앞당기면 앞쪽 새 주(26-W40 ~ 26-W43)만 분류 칸 뒤 · 26-W44 앞에 서고 뒤쪽 뼈대는 없다', async () => {
    const { view, finish } = draw(['2026-10-01', '2026-11-30'], [202610, 202812])
    expect(headOrder(view.container)).toEqual(['공정', '[26-W40]', '[26-W41]', '[26-W42]', '[26-W43]', ...NOVEMBER])
    expect(rowOrder(view.container)).toEqual(['DEMO-공정 A', '·', '·', '·', '·', '1', '2', '3', '4', '5', '6'])
    // 열 폭 칸도 같은 수(분류 1 + 뼈대 4 + 주차 6) · 표 폭은 늘어난 열까지.
    expect(view.container.querySelectorAll('col')).toHaveLength(11)
    expect((view.container.querySelector('table') as HTMLElement).style.width).toBe(`${120 + 10 * 100}px`)
    await act(async () => {
      finish()
      await Promise.resolve()
    })
    expect(view.container.querySelectorAll('[data-skeleton]')).toHaveLength(0)
  })

  it('조회일 끝을 26.12.31 로 늘리면 뒤쪽 새 주(26-W50 ~ 26-W53)만 끝에 선다 — 앱 조회기간 끝(28.12)까지 늘지 않는다', () => {
    const { view } = draw(['2026-11-01', '2026-12-31'], [202610, 202812])
    expect(headOrder(view.container)).toEqual(['공정', ...NOVEMBER, '[26-W50]', '[26-W51]', '[26-W52]', '[26-W53]'])
  })

  it('조회일이 그대로면(앱 조회기간만 넓어도) 뼈대가 서지 않는다 — 옛 판정의 화면 밖 뒤쪽 뼈대가 사라짐', () => {
    const { view } = draw(SHOWN, [202610, 202812])
    expect(view.container.querySelectorAll('[data-skeleton]')).toHaveLength(0)
    expect(headOrder(view.container)).toEqual(['공정', ...NOVEMBER])
  })

  it('앞 답 열에 자료 없는 빈 주가 있어도(앞 답 조회일 안) 그 주는 뼈대가 되지 않는다', () => {
    const sparse = { ...TABLE, weeks: TABLE.weeks.filter((week) => week.name !== '26-W46'), rows: [{ ...TABLE.rows[0], values: ['1', '2', '4', '5', '6'] }] }
    const { view } = draw(SHOWN, [202610, 202812], sparse as never)
    expect(view.container.querySelectorAll('[data-skeleton]')).toHaveLength(0)
  })
})

describe('화면 조회일 판정 도우미', () => {
  it('날 범위의 주차는 첫날 ~ 끝날과 겹치는 월요일 시작 주(서버 iso_week_calendar 와 같은 셈)', () => {
    expect(rangeWeeks('2026-11-01', '2026-11-30')).toEqual(NOVEMBER)
    expect(rangeWeeks('2026-12-01', '2026-11-01')).toEqual([])
  })

  it('범위 끝(자료 달)을 주면 귀속 달이 그 밖인 주는 뼈대가 아니다 — 26-W44(10.26 ~ 11.01, 목요일 10.29 → 10월)는 11월부터인 범위에서 빠짐', () => {
    const shown: DayRange = ['2026-12-01', '2027-03-31']
    const asked: DayRange = ['2026-11-01', '2027-03-31']
    const present = rangeWeeks(shown[0], shown[1])
    expect(newRangeColumns(present, asked, shown, true).before).toEqual(['26-W44', '26-W45', '26-W46', '26-W47', '26-W48'])
    expect(newRangeColumns(present, asked, shown, true, ['2026-11-01', '2028-12-31']).before).toEqual(['26-W45', '26-W46', '26-W47', '26-W48'])
  })

  it('받는 중이 아니면 · 답이 없으면 빈 판정', () => {
    expect(newRangeColumns(NOVEMBER, ['2026-10-01', '2026-11-30'], SHOWN, false)).toEqual({ before: [], after: [] })
    expect(newRangeColumns(NOVEMBER, ['2026-10-01', '2026-11-30'], null, true)).toEqual({ before: [], after: [] })
  })

  it('고른 조회일은 답의 조회일 범위 끝(min · max)으로 자른다 — 서버가 조회기간 안으로 맞추는 몫', () => {
    const dates = { start: '2026-11-01', end: '2026-11-30', min: '2026-10-15', max: '2026-12-10' }
    expect(weekDates({ start: '2026-09-01', end: '2027-03-31' }, dates)).toEqual({ asked: ['2026-10-15', '2026-12-10'], shown: SHOWN, bounds: ['2026-10-15', '2026-12-10'] })
    expect(weekDates({ start: null, end: null }, dates)).toEqual({ asked: SHOWN, shown: SHOWN, bounds: ['2026-10-15', '2026-12-10'] })
    expect(weekDates({ start: null, end: null }, undefined)).toBeUndefined()
  })
})

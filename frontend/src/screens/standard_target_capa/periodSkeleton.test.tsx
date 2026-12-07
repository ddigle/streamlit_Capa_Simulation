// Purpose: 시험 — 표준 목표 주차 표에서 앱 조회기간을 늘려 다시 받는 동안 새 주 뼈대가 선다(grid-04 · D9 뒤 Δ1-1): 조회일을 고르지 않은 탭 · 고른 끝날이 앞 조회기간에 잘려 있던 탭 모두, 화면(index → WeeklyBody → WeekTable)이 이번 요청의 조회일로 판정한다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { rangeWeekMonths } from '../../ui/newColumns.ts'
import { weekDates } from './conditions.ts'
import StandardTarget from './index.tsx'

// 앞 답 — 조회기간 26.11 ~ 27.01, 조회일을 고르지 않아 서버 기본(조회기간 첫날 ~ 끝날 = 범위 끝 min · max). 합성 DEMO 표.
const JAN = { start: '2026-11-01', end: '2027-01-31', min: '2026-11-01', max: '2027-01-31' }
const NO_PRESET = { start: null, end: null }
// 27.02 의 주(서버 iso_week_calendar — 귀속 달 = 목요일이 든 달 27.02): 27-W05(02.01 ~ 02.07) ~ 27-W08(02.22 ~ 02.28).
const FEBRUARY_WEEKS = ['27-W05', '27-W06', '27-W07', '27-W08']

describe('이번 요청의 조회일 가늠(weekDates 의 context)', () => {
  it('조회일을 고르지 않은 탭 — 조회기간을 27.02 로 늘리면 이번 요청은 27.02.28 까지(서버 기본 = 새 조회기간 끝)', () => {
    const dates = weekDates({ start: null, end: null }, JAN, { period: [202611, 202702], answered: [202611, 202701], preset: NO_PRESET })
    expect(dates).toEqual({ asked: ['2026-11-01', '2027-02-28'], shown: ['2026-11-01', '2027-01-31'], bounds: ['2026-11-01', '2027-02-28'] })
  })

  it('고른 끝날(27.03.31)이 앞 조회기간 끝에 잘려 있던 탭 — 늘린 조회기간 끝(27.02.28)까지 돌아온다(서버 fit_dates 와 같음)', () => {
    const dates = weekDates({ start: null, end: '2027-03-31' }, JAN, { period: [202611, 202702], answered: [202611, 202701], preset: NO_PRESET })
    expect(dates?.asked).toEqual(['2026-11-01', '2027-02-28'])
  })

  it('조회기간이 바뀌면 고르지 않은 칸은 프리셋 조회일에서 출발한다(서버 wanted = 고른 값 → 프리셋 → 범위 끝)', () => {
    const dates = weekDates({ start: null, end: null }, JAN, { period: [202610, 202702], answered: [202611, 202701], preset: { start: '2026-12-07', end: null } })
    expect(dates?.asked).toEqual(['2026-12-07', '2027-02-28'])
    expect(dates?.bounds).toEqual(['2026-10-01', '2027-02-28'])
  })

  it('앞 답이 자료 달로 잘려 있던 쪽(답 max 27.01.31 < 그 답 조회기간 끝 27.03)은 조회기간을 늘려도 자료 끝을 넘지 않는다 — 뼈대 없음', () => {
    const dates = weekDates({ start: null, end: null }, JAN, { period: [202611, 202704], answered: [202611, 202703], preset: NO_PRESET })
    expect(dates).toEqual({ asked: ['2026-11-01', '2027-01-31'], shown: ['2026-11-01', '2027-01-31'], bounds: ['2026-11-01', '2027-01-31'] })
  })

  it('조회기간이 그대로면(앞 답 조회기간 = 지금) context 없는 판정과 같다 — 답의 조회일 · min · max', () => {
    const values = { start: '2026-09-01', end: '2027-03-31' }
    const kept = weekDates(values, JAN, { period: [202611, 202701], answered: [202611, 202701], preset: { start: '2026-12-07', end: null } })
    expect(kept).toEqual(weekDates(values, JAN))
    expect(weekDates({ start: null, end: null }, JAN, { period: [202611, 202701], answered: null })).toEqual(weekDates({ start: null, end: null }, JAN))
  })

  it('답이 자료 달 범위(data_months)를 실으면 새 범위 끝 = 새 조회기간 ∩ 자료 달 — 자료가 27.01 에서 끝나면 27.02 로 늘려도 뼈대 없음', () => {
    const ends = weekDates({ start: null, end: null }, JAN, { period: [202611, 202702], answered: [202611, 202701], preset: NO_PRESET, data: [202601, 202701] })
    expect(ends).toEqual({ asked: ['2026-11-01', '2027-01-31'], shown: ['2026-11-01', '2027-01-31'], bounds: ['2026-11-01', '2027-01-31'] })
    const covers = weekDates({ start: null, end: null }, JAN, { period: [202610, 202702], answered: [202611, 202701], preset: NO_PRESET, data: [202611, 202812] })
    // 앞쪽(26.10)은 자료 밖이라 26.11.01 에서, 뒤쪽은 27.02.28 까지.
    expect(covers?.bounds).toEqual(['2026-11-01', '2027-02-28'])
    expect(covers?.asked).toEqual(['2026-11-01', '2027-02-28'])
  })

  it('늘린 쪽이 자료 밖이라 범위가 비면 판정하지 않는다(서버도 표를 짓지 않음)', () => {
    const shown = { start: '2027-01-01', end: '2027-01-31', min: '2027-01-01', max: '2027-01-31' }
    // 앞 답은 조회기간 26.11 ~ 27.03 에서 자료가 27.01 한 달 — 조회기간을 26.11 ~ 26.12 로 옮기면 자료 달과 겹치지 않음.
    expect(weekDates({ start: null, end: null }, shown, { period: [202611, 202612], answered: [202611, 202703] })?.asked).toBeNull()
  })
})

// ---------------------------------------------------------------------------- 화면 장면(index → WeeklyBody → WeekTable)
const TEXTS = Object.fromEntries(
  [
    'paste_title',
    'paste_opening',
    'paste_text_label',
    'paste_apply',
    'template',
    'paste_empty_why',
    'clear_title',
    'clear_opening',
    'clear_confirm',
    'clear_confirm_help',
    'csv',
    'missing_title',
    'missing_help',
  ].map((key) => [key, key]),
)

/** 조회일 범위의 주차 표 — 귀속 달이 조회기간 달 안인 주만(서버 표 열과 같은 셈). */
function weekly(start: string, end: string, period: [number, number]) {
  const weeks = rangeWeekMonths(start, end)
    .filter((item) => Number(item.month) >= period[0] && Number(item.month) <= period[1])
    .map((item) => item.week)
  return {
    kind: 'weekly',
    heading: '주차별',
    csv: { name: 'weekly.csv' },
    missing: null,
    table: {
      columns: [{ name: '공정', label: '공정' }],
      weeks: weeks.map((name) => ({ name, label: name })),
      rows: [{ cells: ['DEMO-공정 A'], values: weeks.map(() => '1'), group: 0, boundary: null }],
      widths: [120],
      page: null,
    },
  }
}

function reply(period: [number, number], dates: typeof JAN, preset: { start: string | null; end: string | null }, data: [number, number] | null = null): Response {
  const body = {
    blocks: { 'standard_target_capa/alerts': { items: [] } },
    view: { texts: TEXTS, preset: { ...preset, processes: [], show_detail: false, detail_level: '공정', output_metric: '대당 일 Capa' }, dates: { label: '조회일', ...dates }, ...(data ? { data_months: data } : {}), body: weekly(dates.start, dates.end, period) },
    meta: { today: '2026-11-02', period, revision: 'r1', source: null },
  }
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let preset: { start: string | null; end: string | null } = NO_PRESET
let dataMonths: [number, number] | null = null

beforeEach(() => {
  preset = NO_PRESET
  dataMonths = null
  appStore.setState({ revision: 'r1', period: [202611, 202701], resolved: true })
  // 앞 조회기간(…to=202701)만 답하고, 늘린 조회기간 · 표시 항목을 바꾼 다시 받기는 끝나지 않는다 — 받는 동안의 화면을 본다.
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input), 'http://capa.test')
      if (url.searchParams.get('to') === '202701' && !url.searchParams.has('metric')) {
        const end = url.searchParams.get('end')
        // 서버 fit_dates — 고른 끝날(27.03.31)은 조회기간 끝 27.01.31 로 맞춰 답한다.
        return reply([202611, 202701], end ? { ...JAN, end: end > JAN.max ? JAN.max : end } : JAN, preset, dataMonths)
      }
      return new Promise<Response>(() => undefined)
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenValues.setState({ values: {} })
})

function skeletonHeads(root: HTMLElement): string[] {
  return [...root.querySelectorAll('thead th[data-skeleton]')].map((cell) => cell.getAttribute('aria-label') ?? '')
}

async function mountAndWiden(values?: Record<string, unknown>) {
  if (values) screenValues.setState({ values: { 'standard_target_capa::conditions': { revision: 'r1', values, resolved: null } } })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <StandardTarget />
    </QueryClientProvider>,
  )
  await waitFor(() => expect(view.container.querySelector('tbody td')).not.toBeNull())
  expect(skeletonHeads(view.container)).toEqual([])
  await act(async () => appStore.setState({ period: [202611, 202702] }))
  return view
}

describe('화면 — 조회기간을 늘린 다시 받기 동안 늘어난 주가 회색 뼈대로 먼저 선다', () => {
  it('조회일을 고르지 않은 탭: 27.02 의 주 넷이 끝에 뼈대로 선다(D9 뒤 0 이던 회귀)', async () => {
    const view = await mountAndWiden()
    await waitFor(() => expect(skeletonHeads(view.container)).toEqual(FEBRUARY_WEEKS))
  })

  it('고른 끝날이 앞 조회기간에 잘려 있던 탭(27.03.31 → 27.01.31): 늘린 조회기간 끝까지 뼈대가 선다', async () => {
    const view = await mountAndWiden({ start: null, end: '2027-03-31', processes: null, metric: null, detail: null, level: null, pkg: false, page: 0, logic: [] })
    await waitFor(() => expect(skeletonHeads(view.container)).toEqual(FEBRUARY_WEEKS))
  })

  it('자료 달이 27.01 에서 끝나는 답(data_months)이면 조회기간을 27.02 로 늘려도 자료 밖 주는 뼈대로 서지 않는다 — 자료 안이면 선다', async () => {
    dataMonths = [202601, 202701]
    const ended = await mountAndWiden()
    await act(async () => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(skeletonHeads(ended.container)).toEqual([])
    cleanup()
    appStore.setState({ period: [202611, 202701] })
    dataMonths = [202601, 202812]
    const covered = await mountAndWiden()
    await waitFor(() => expect(skeletonHeads(covered.container)).toEqual(FEBRUARY_WEEKS))
  })

  it('조회기간이 그대로인 다시 받기(표시 항목만 바꿈)는 뼈대를 세우지 않는다 — 고른 조회일(~26.12.31)이 조회기간(~27.01)보다 좁아도 화면 밖 뒤쪽 뼈대 없음(D9)', async () => {
    const picked = { start: null, end: '2026-12-31', processes: null, metric: null, detail: null, level: null, pkg: false, page: 0, logic: [] }
    screenValues.setState({ values: { 'standard_target_capa::conditions': { revision: 'r1', values: picked, resolved: null } } })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <StandardTarget />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(view.container.querySelector('tbody td')).not.toBeNull())
    expect([...view.container.querySelectorAll('thead th')].at(-1)?.textContent).toBe('26-W53')
    await act(async () =>
      screenValues.getState().set('standard_target_capa::conditions', { revision: 'r1', values: { ...picked, metric: '가용대수' }, resolved: null }),
    )
    await waitFor(() => expect(client.isFetching({ queryKey: ['standard_target_capa'] })).toBeGreaterThan(0))
    expect(view.container.querySelector('tbody td')).not.toBeNull()
    expect(skeletonHeads(view.container)).toEqual([])
  })
})

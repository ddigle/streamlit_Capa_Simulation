// Purpose: 시험 — 「월 머지」 패널이 막힌 미리보기에는 잠긴 저장 단추만(이름 칸 없음 — UI-INP-07), 저장 칸이 서면 고른 원본 · 범위 · 처리 · 이름 · 메모를 저장 창구에 보낸다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { screenValueKey, screenValues } from '../../state/screenValues.ts'
import { SCREEN } from './common.ts'
import { MergePanel } from './MergePanel.tsx'

const TEXTS: Record<string, string> = {
  merge_base_scenario: '베이스 시나리오',
  merge_base_revision: '베이스 리비전',
  merge_donor_scenario: '덧붙일 시나리오',
  merge_donor_revision: '덧붙일 리비전',
  merge_comparison: '월 없는 기준정보 4표',
  merge_range: '덧붙일 월 범위',
  merge_overlap: '겹치는 월 처리',
  merge_overlap_help: '겹침 풍선',
  merge_overlap_count: '겹침',
  merge_sources: '저장 전 월별 출처',
  merge_preview: '12개 월표 미리보기',
  merge_locked_help: '잠긴 까닭 풍선',
  derived_name: '새 시나리오 이름',
  derived_note: '추가 메모',
  derived_submit: '새 시나리오로 저장',
  derived_help: '저장 풍선',
  derived_provenance: '저장될 출처 메모',
  derived_spinner: '검사 중',
  source_placeholder: '저장된 시나리오 선택',
  source_revision_help: '리비전 풍선',
}

const table = { columns: [{ name: '표', label: '표' }], rows: [[{ value: 'RQ_CHIP_EQ', text: 'RQ_CHIP_EQ' }]] }
const BASE = {
  locked: false,
  error: null,
  comparison: table,
  months: [
    { value: 202801, label: '2028-01' },
    { value: 202802, label: '2028-02' },
  ],
  today: '2026-12-15',
  start: 202801,
  end: 202802,
  policy: 'reject',
  sources: table,
  axis: '12개 표의 월 축 일치 · 2027-01~2028-02',
  preview: table,
  blocking: [],
  lines: [],
}

type Call = { method: string; path: string; query: string; body: Record<string, unknown> | null }
const calls: Call[] = []
let preview: Record<string, unknown> = BASE

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function route(path: string, query: URLSearchParams): Response {
  if (path.endsWith('/scenario-mgmt/shift/sources')) {
    const scenario = query.get('scenario')
    const revisions = scenario === 's1' ? [{ id: 'r1', label: 'r1 초기' }] : scenario === 's2' ? [{ id: 'r2', label: 'r2 초기' }] : []
    return envelope({
      scenarios: [
        { id: 's1', name: '베이스 2027' },
        { id: 's2', name: '덧붙일 2028' },
      ],
      revisions,
      seed: revisions[0]?.id ?? null,
    })
  }
  if (path.endsWith('/scenario-mgmt/merge/preview')) return envelope(preview)
  if (path.endsWith('/scenario-mgmt/merge')) return envelope({ scenario_id: 's3', revision_id: 'r3', saved_help: '이미 저장함', notices: [] })
  return envelope({})
}

beforeEach(() => {
  calls.length = 0
  preview = BASE
  screenValues.setState({
    values: { [screenValueKey(SCREEN, 'merge_base_scenario')]: 's1', [screenValueKey(SCREEN, 'merge_donor_scenario')]: 's2' },
  })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, init?: RequestInit) => {
      const [path = '', search = ''] = String(input).split('?')
      const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as Record<string, unknown>) : null
      calls.push({ method: init?.method ?? 'GET', path, query: search, body })
      return route(path, new URLSearchParams(search))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MergePanel texts={TEXTS} canCreate />
    </QueryClientProvider>,
  )
}

describe('「월 머지」 패널', () => {
  it('막힌 미리보기 — 거부 글과 잠긴 저장 단추만, 이름 칸 없음', async () => {
    preview = { ...BASE, locked: true, merge_error: '겹친 월이 있어 겹쳐 저장할 수 없습니다.', overlap: { count: 1, options: [{ value: 'reject', label: '겹치면 저장 차단' }, { value: 'base', label: '베이스' }] } }
    const view = mount()
    expect(await view.findByText('겹친 월이 있어 겹쳐 저장할 수 없습니다.')).toBeTruthy()
    const locked = view.container.querySelector('[data-key="scenario_merge_save_locked"]') as HTMLButtonElement
    expect(locked).not.toBeNull()
    expect(locked.getAttribute('aria-disabled')).toBe('true')
    expect(view.container.querySelector('[data-key="scenario_merge_name"]')).toBeNull()
    expect(calls.find((call) => call.path.endsWith('/merge/preview'))?.query).toContain('base=r1&donor=r2&policy=reject')
  })

  it('저장 칸 — 기본 이름 · 메모를 고른 원본 · 범위 · 처리와 함께 보낸다', async () => {
    preview = { ...BASE, save: { provenance: '월 머지\n베이스: …', default_name: '베이스 2027 · 월 머지', virtual: null } }
    const view = mount()
    const name = (await waitFor(() => {
      const input = view.container.querySelector('[data-key="scenario_merge_name"] input') as HTMLInputElement | null
      if (!input) throw new Error('이름 칸 없음')
      return input
    })) as HTMLInputElement
    expect(name.value).toBe('베이스 2027 · 월 머지')
    expect(view.container.querySelector('[data-key="scenario_merge_save_locked"]')).toBeNull()
    fireEvent.change(view.container.querySelector('[data-key="scenario_merge_note"] textarea') as HTMLTextAreaElement, { target: { value: '메모' } })
    fireEvent.click(view.container.querySelector('[data-key="scenario_merge_save"]') as HTMLButtonElement)
    await waitFor(() => expect(calls.some((call) => call.method === 'POST')).toBe(true))
    const posted = calls.find((call) => call.method === 'POST')
    expect(posted?.path).toBe('/api/v1/scenario-mgmt/merge')
    expect(posted?.body).toEqual({ base: 'r1', donor: 'r2', start: 202801, end: 202802, policy: 'reject', name: '베이스 2027 · 월 머지', note: '메모' })
  })

  it('덧붙일 월 범위 — 값 칸 하나에서 골라 「적용」 하면 두 달을 함께 묻고 저장에도 그 범위를 보낸다(소제목 없음 · 빠진 달은 잠김)', async () => {
    const save = { provenance: '월 머지', default_name: '새 이름', virtual: null }
    preview = { ...BASE, months: [202801, 202802, 202804].map((value) => ({ value, label: String(value) })), end: 202804, save }
    const view = mount()
    const cell = () => view.container.querySelector<HTMLButtonElement>('[data-key="scenario_merge_months"] .capa-date-field')
    await waitFor(() => expect(cell()?.textContent).toBe('28.01 → 28.04'))
    expect([...view.container.querySelectorAll('h4')].map((item) => item.textContent)).not.toContain('덧붙일 월 범위')
    expect(view.container.querySelector('[data-key="scenario_merge_months"] .capa-date-label')?.textContent).toBe('덧붙일 월 범위')
    const month = (text: string) => view.container.querySelector(`[data-month-text="${text}"]`) as HTMLButtonElement
    fireEvent.click(cell() as HTMLButtonElement)
    expect(month('2028-03').disabled).toBe(true)
    fireEvent.click(month('2028-02'))
    fireEvent.click(month('2028-04'))
    const before = calls.filter((call) => call.path.endsWith('/merge/preview')).length
    expect(before).toBe(1)
    preview = { ...preview, start: 202802, end: 202804 }
    fireEvent.click(view.container.querySelector('.capa-month-apply') as HTMLButtonElement)
    await waitFor(() => expect(calls.filter((call) => call.path.endsWith('/merge/preview'))).toHaveLength(2))
    // 한 번에 두 달 — 한쪽만 바뀐 미리보기를 묻지 않는다.
    expect(calls.filter((call) => call.path.endsWith('/merge/preview')).at(-1)?.query).toContain('start=202802&end=202804')
    await waitFor(() => expect(cell()?.textContent).toBe('28.02 → 28.04'))
    await waitFor(() => expect((view.container.querySelector('[data-key="scenario_merge_save"]') as HTMLButtonElement).disabled).toBe(false))
    fireEvent.click(view.container.querySelector('[data-key="scenario_merge_save"]') as HTMLButtonElement)
    await waitFor(() => expect(calls.some((call) => call.method === 'POST')).toBe(true))
    expect(calls.find((call) => call.method === 'POST')?.body).toMatchObject({ start: 202802, end: 202804, policy: 'reject' })
  })
})

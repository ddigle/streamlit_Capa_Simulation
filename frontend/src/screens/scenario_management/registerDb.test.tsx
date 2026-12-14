// Purpose: 시험 — 「DB 등록」 DB 조회 길(조회 → 찾기 · 표시 범위 → 행 고르기 → 처음 값 · 기간 → 저장 · 거부 · 입력 지우기, 편집본을 버린 등록 뒤 가용설비 현황 적용 전 편집)과 저장 중 기간 글.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { localEditsStore } from '../../state/localEdits.ts'
import { screenValues } from '../../state/screenValues.ts'
import { RegisterTab, savingWindow } from './RegisterTab.tsx'

const FIELDS = {
  code: '조회할 시뮬레이션 코드',
  source_name: '원천 시뮬레이션명',
  scenario_name: '저장할 시나리오명',
  revision_name: '초기 리비전명',
  registered_at: '원천 DB 등록시점 (선택)',
  note: '등록 메모',
}

const TEXTS = {
  route_label: '원천',
  routes: ['DB 조회', 'CSV 파일'],
  db: {
    date_label: '조회일',
    default_window: ['2026-08-01', '2026-09-30'],
    query: '시뮬레이션 코드 조회',
    query_locked: null,
    query_spinner: 'DB에서 {label} 구간의 시뮬레이션 코드를 조회하는 중입니다...',
    empty: '조회한 시뮬레이션 코드 목록이 없습니다.',
    search_label: '검색',
    search_help: '찾기 풍선',
    scope_label: '표시 범위',
    scopes: ['전체', '미등록만', '등록됨만'],
    busy_label: '표시 행',
    hidden_label: '선택한 행',
    hidden_value: '검색 결과 밖',
    hidden_help: '숨은 고름 풍선',
    list_height: 390,
    row_height: 30,
    reset: '선택 해제 · 입력 지우기',
    detail_label: '상세 조회 기간',
    detail_help: '기간 풍선',
    detail_empty: '비어 있음',
    detail_days: [7, 3],
    fields: FIELDS,
    save: 'DB 조회 후 시나리오 저장',
    save_locked: null,
    unsavable: '저장할 수 없는 코드 풍선',
    spinner: 'DB에서 Core Data를 조회하고 검증하는 중입니다 — 상세 조회 {label}({days}일)...',
  },
  csv: {
    upload_label: '원천 CSV',
    limit_mb: 50,
    limit_text: '50MB per file • CSV',
    fields: FIELDS,
    save: 'CSV 파일로 시나리오 저장',
    no_file: '파일',
    unreadable: '못 읽음',
    no_pick: '고르기',
    unsavable: '불가',
    too_large: '큼',
    spinner: '읽는 중 {rows}',
  },
  revision_default: '초기 리비전',
  registered_at_placeholder: '2026-08-29 14:30:00',
  registered_at_pattern: '^\\s*\\d{4}-\\d{2}-\\d{2}([ T]\\d{2}:\\d{2}(:\\d{2})?)?\\s*$',
  registered_at_error: '꼴',
}

const cell = (text: string) => ({ value: text, text })
const ROWS = [
  ['미등록', '불가', 'DEMO SIM 43', 'DEMO 깨진 코드', 'PLAN-A', 'PLAN A', '2026-09-06 09:00:00'],
  ['미등록', '가능', 'DEMO-SIM-41', 'DEMO 시뮬 41', 'PLAN-A', 'PLAN A', '2026-09-02 03:04:05'],
]

function listing(extra: Record<string, unknown> = {}) {
  return {
    caption: '2026-08-01 ~ 2026-09-30 · 10:00:00 조회 · 코드·PLAN 기준 2건',
    window: ['2026-08-01', '2026-09-30'],
    keyword: '',
    scope: '전체',
    searchable: true,
    empty: null,
    table: {
      columns: ['등록여부', '저장가능', '시뮬레이션 코드', '시뮬레이션명', 'PLAN 코드', 'PLAN명', '원천 등록시각'].map((name) => ({ name, label: name })),
      rows: ROWS.map((row) => row.map(cell)),
    },
    signatures: ['DEMO SIM 43|PLAN-A|2026-09-06 09:00:00', 'DEMO-SIM-41|PLAN-A|2026-09-02 03:04:05'],
    savable: [false, true],
    busy: null,
    picked: null,
    hidden: false,
    ...extra,
  }
}

const PREFILL = {
  simulation_code: 'DEMO-SIM-41',
  source_name: 'DEMO 시뮬 41',
  scenario_name: 'DEMO 시뮬 41 (DEMO-SIM-41)',
  revision_name: '초기 리비전',
  registered_at: '2026-09-02 03:04:05',
  note: '원천 PLAN PLAN A(PLAN-A) · 목록 조회기간 2026-08-01 ~ 2026-09-30',
}

type Call = { method: string; path: string; body: Record<string, unknown> | null }
const calls: Call[] = []
let saveAnswer: () => Response

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let serverListed = false

function route(path: string, body: Record<string, unknown> | null): Response {
  if (path === '/api/v1/scenario-mgmt/register') return envelope({ blocks: {}, texts: TEXTS, extra_chip: null, held: null, listed: serverListed })
  if (path.endsWith('/catalog/drop')) return envelope({ dropped: true })
  if (path.endsWith('/register/catalog')) return envelope({ listing: listing() })
  if (path.endsWith('/catalog/view')) {
    const keyword = String(body?.keyword ?? '')
    return envelope({ listing: keyword === 'zzz' ? listing({ table: null, signatures: [], savable: [], empty: '검색 조건에 맞는 코드가 없습니다.', keyword }) : listing({ keyword }) })
  }
  if (path.endsWith('/catalog/pick')) {
    const signature = String(body?.signature ?? '')
    if (!signature) return envelope({ pick: null })
    const savable = !signature.startsWith('DEMO SIM')
    return envelope({
      pick: savable
        ? { signature, savable, fresh: true, prefill: PREFILL, detail: ['2026-08-23', '2026-09-05'], span_line: '고른 코드의 원천 등록일 · 2026-08-30 ~ 2026-09-02' }
        : { signature, savable, fresh: true, prefill: { ...PREFILL, simulation_code: 'DEMO SIM 43' }, detail: ['2026-08-30', '2026-09-09'], span_line: '고른 코드의 원천 등록일 · 2026-09-06' },
    })
  }
  if (path.endsWith('/catalog/reset')) return envelope({ reset: true })
  if (path.endsWith('/db/save')) return saveAnswer()
  return envelope({})
}

beforeEach(() => {
  calls.length = 0
  serverListed = false
  // 목록 · 등록 칸은 화면 값 칸(화면 밖 저장소)에 있다 — 시험마다 비운다.
  screenValues.setState({ values: {} })
  saveAnswer = () => envelope({ refused: { code: 'same_name', message: '같은 이름의 시나리오가 이미 있습니다. 이름을 바꿔 저장하세요.', status: 409 } })
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((run) => {
    run(0)
    return 1
  })
  Element.prototype.scrollIntoView = function () {} as typeof Element.prototype.scrollIntoView
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, init?: RequestInit) => {
      const path = String(input).split('?')[0] ?? ''
      const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as Record<string, unknown>) : null
      calls.push({ method: init?.method ?? 'GET', path, body })
      return route(path, body)
    }),
  )
})

afterEach(() => {
  cleanup()
  localEditsStore.setState({ edits: {} })
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <RegisterTab active={false} />
    </QueryClientProvider>,
  )
}

function field(view: ReturnType<typeof mount>, name: string): HTMLInputElement {
  return view.container.querySelector(`[data-key="bigdataquery_registration_form_${name}"] input, [data-key="bigdataquery_registration_form_${name}"] textarea`) as HTMLInputElement
}

function posted(suffix: string): Call[] {
  return calls.filter((call) => call.method === 'POST' && call.path.endsWith(suffix))
}

async function queried(view: ReturnType<typeof mount>) {
  fireEvent.click(await view.findByText('시뮬레이션 코드 조회'))
  await view.findByText('2026-08-01 ~ 2026-09-30 · 10:00:00 조회 · 코드·PLAN 기준 2건')
}

describe('「DB 등록」 DB 조회 길', () => {
  it('조회 뒤 작업 줄에 찾기 칸 · 표시 범위, 목록 표 — 조회 전에는 빈 목록 글', async () => {
    const view = mount()
    expect(await view.findByText('조회한 시뮬레이션 코드 목록이 없습니다.')).toBeTruthy()
    expect(view.container.querySelector('[data-key="bigdataquery_catalog_keyword"]')).toBeNull()
    await queried(view)
    expect(posted('/register/catalog')[0]?.body).toMatchObject({ start: '2026-08-01', end: '2026-09-30' })
    const toolbar = view.container.querySelector('[data-key="bigdataquery_catalog_toolbar"]') as HTMLElement
    expect(toolbar.querySelector('[data-key="bigdataquery_catalog_keyword"] input[type="search"]')).not.toBeNull()
    expect(toolbar.querySelector('[data-key="bigdataquery_catalog_scope"]')?.textContent).toContain('미등록만')
    const rows = view.container.querySelectorAll('[data-key="bigdataquery_catalog_rows"] tbody tr')
    expect(rows).toHaveLength(2)
    expect((view.container.querySelector('[data-key="bigdataquery_catalog_rows"]') as HTMLElement).style.maxHeight).toBe('390px')
  })

  it('찾기 칸은 Enter 때 서버에 묻고, 맞는 것이 없으면 그 글을 표 대신', async () => {
    const view = mount()
    await queried(view)
    const input = view.container.querySelector('[data-key="bigdataquery_catalog_keyword"] input') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'zzz' } })
    expect(posted('/catalog/view')).toHaveLength(0)
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(await view.findByText('검색 조건에 맞는 코드가 없습니다.')).toBeTruthy()
    expect(posted('/catalog/view')[0]?.body).toEqual({ keyword: 'zzz', scope: '' })
    fireEvent.click(view.getByText('등록됨만'))
    await waitFor(() => expect(posted('/catalog/view')).toHaveLength(2))
    expect(posted('/catalog/view')[1]?.body).toEqual({ keyword: 'zzz', scope: '등록됨만' })
  })

  it('행을 고르면 등록 칸 · 상세 조회 기간 · 등록일 줄이 그 행의 처음 값 — 저장은 그 값으로 묻고 거부는 저장 단추 아래', async () => {
    const view = mount()
    await queried(view)
    fireEvent.click(view.getByText('DEMO-SIM-41'))
    await waitFor(() => expect(field(view, 'code').value).toBe('DEMO-SIM-41'))
    expect(posted('/catalog/pick')[0]?.body).toEqual({ signature: 'DEMO-SIM-41|PLAN-A|2026-09-02 03:04:05' })
    expect(field(view, 'scenario_name').value).toBe('DEMO 시뮬 41 (DEMO-SIM-41)')
    expect(view.container.querySelector('[data-key="bigdataquery_form_detail"] .capa-date-field-text')?.textContent).toBe('26.08.23 → 26.09.05')
    expect(view.container.querySelector('.smg-reg-value strong')?.textContent).toBe('고른 코드의 원천 등록일')
    const save = view.container.querySelector('[data-key="bigdataquery_registration_form_submit"]') as HTMLButtonElement
    expect(save.disabled).toBe(false)
    fireEvent.click(save)
    expect(await view.findByText('같은 이름의 시나리오가 이미 있습니다. 이름을 바꿔 저장하세요.')).toBeTruthy()
    expect(posted('/db/save')[0]?.body).toMatchObject({
      code: 'DEMO-SIM-41',
      source_name: 'DEMO 시뮬 41',
      registered_at: '2026-09-02 03:04:05',
      detail_start: '2026-08-23',
      detail_end: '2026-09-05',
    })
    expect(view.container.querySelector('[data-key="bigdataquery_registration_result"] .stl-notice')).not.toBeNull()
  })

  it('저장할 수 없는 행을 고르면 저장 단추가 그 까닭 풍선으로 잠기고, 「선택 해제 · 입력 지우기」 는 등록 칸 · 기간 · 등록일 줄을 비운다', async () => {
    const view = mount()
    await queried(view)
    fireEvent.click(view.getByText('DEMO SIM 43'))
    await waitFor(() => expect(field(view, 'code').value).toBe('DEMO SIM 43'))
    const save = view.container.querySelector('[data-key="bigdataquery_registration_form_submit"]') as HTMLButtonElement
    expect(save.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(save)
    expect(posted('/db/save')).toHaveLength(0)
    fireEvent.click(view.getByText('선택 해제 · 입력 지우기'))
    await waitFor(() => expect(field(view, 'code').value).toBe(''))
    expect(posted('/catalog/reset')).toHaveLength(1)
    expect(view.container.querySelector('.smg-reg-value')).toBeNull()
    expect(view.container.querySelector('[data-key="bigdataquery_form_detail"] .capa-date-field-text')?.textContent).toBe('비어 있음')
    expect((view.container.querySelector('[data-key="bigdataquery_registration_form_submit"]') as HTMLButtonElement).getAttribute('aria-disabled')).toBeNull()
  })

  it('탭이 내려놓였다 다시 서도(새 리비전을 받는 동안) 목록 · 고름 · 등록 칸이 남는다', async () => {
    const view = mount()
    await queried(view)
    fireEvent.click(view.getByText('DEMO-SIM-41'))
    await waitFor(() => expect(field(view, 'code').value).toBe('DEMO-SIM-41'))
    view.unmount()
    const again = mount()
    expect(await again.findByText('2026-08-01 ~ 2026-09-30 · 10:00:00 조회 · 코드·PLAN 기준 2건')).toBeTruthy()
    expect(field(again, 'code').value).toBe('DEMO-SIM-41')
    expect(again.container.querySelector('[data-key="bigdataquery_catalog_rows"] tr[data-picked]')?.textContent).toContain('DEMO-SIM-41')
    expect(again.container.querySelector('[data-key="bigdataquery_form_detail"] .capa-date-field-text')?.textContent).toBe('26.08.23 → 26.09.05')
  })

  it('새로고침 뒤(화면 값 칸이 빔) 서버가 옛 목록을 쥐었으면 놓는다 — 화면에 목록이 있으면 놓지 않는다', async () => {
    serverListed = true
    const view = mount()
    expect(await view.findByText('조회한 시뮬레이션 코드 목록이 없습니다.')).toBeTruthy()
    await waitFor(() => expect(posted('/catalog/drop')).toHaveLength(1))
    await queried(view)
    view.unmount()
    const again = mount()
    await again.findByText('2026-08-01 ~ 2026-09-30 · 10:00:00 조회 · 코드·PLAN 기준 2건')
    expect(posted('/catalog/drop')).toHaveLength(1)
  })

  it('고른 행을 다시 누르면 고름만 풀린다 — 등록 칸은 그대로', async () => {
    const view = mount()
    await queried(view)
    fireEvent.click(view.getByText('DEMO-SIM-41'))
    await waitFor(() => expect(field(view, 'code').value).toBe('DEMO-SIM-41'))
    fireEvent.click(view.getByText('DEMO-SIM-41'))
    await waitFor(() => expect(posted('/catalog/pick')).toHaveLength(2))
    expect(posted('/catalog/pick')[1]?.body).toEqual({ signature: '' })
    await waitFor(() => expect(view.container.querySelector('[data-key="bigdataquery_catalog_rows"] tr[data-picked]')).toBeNull())
    expect(field(view, 'code').value).toBe('DEMO-SIM-41')
  })

  it('편집본을 버린 등록은 새 시나리오로 서도 설비 편집 세대를 올리지 않아 가용설비 현황의 적용 전 편집이 남는다', async () => {
    appStore.setState({ revision: 'r3', period: [202701, 202712], resolved: true, editsGen: 0, bookGen: 0, loads: 0, equipment: { scenario: 'ops', revision: 'ops-r2' } })
    const edit = { page: '가용설비 현황', names: ['기존 보유대수'], top: '가용설비 적용 전' }
    localEditsStore.getState().set('available_equipment_status', edit)
    saveAnswer = () => envelope({ scenario_id: 's9', revision_id: 'r9', period: [202701, 202712], notices: [], discarded_edit: true })
    const view = mount()
    await queried(view)
    fireEvent.click(view.getByText('DEMO-SIM-41'))
    await waitFor(() => expect(field(view, 'code').value).toBe('DEMO-SIM-41'))
    fireEvent.click(view.container.querySelector('[data-key="bigdataquery_registration_form_submit"]') as HTMLButtonElement)
    await waitFor(() => expect(appStore.getState().revision).toBe('r9'))
    expect(appStore.getState()).toMatchObject({ loads: 1, editsGen: 0, bookGen: 1 })
    expect(localEditsStore.getState().edits.available_equipment_status).toEqual(edit)
  })
})

describe('저장 중 글의 상세 조회 기간(savingWindow)', () => {
  it('기간 칸이 차 있으면 그 기간 · 날 수', () => {
    expect(savingWindow(['2026-08-23', '2026-09-05'], '', [7, 3], '2026-12-09')).toEqual({ label: '2026-08-23 ~ 2026-09-05', days: 14 })
  })
  it('비었으면 원천 DB 등록시점 7일 전 ~ 3일 뒤(끝은 오늘까지), 정할 수 없으면 null', () => {
    expect(savingWindow(['', ''], '2026-09-02 10:00:00', [7, 3], '2026-12-09')).toEqual({ label: '2026-08-26 ~ 2026-09-05', days: 11 })
    expect(savingWindow(['', ''], '2026-12-08', [7, 3], '2026-12-09')).toEqual({ label: '2026-12-01 ~ 2026-12-09', days: 9 })
    expect(savingWindow(['', ''], '', [7, 3], '2026-12-09')).toBeNull()
    expect(savingWindow(['2026-08-23', ''], '2026-09-02', [7, 3], '2026-12-09')).toBeNull()
  })
})

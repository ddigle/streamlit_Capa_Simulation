// Purpose: 시험 — 「HOME 설정」 팝업.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SettingsData } from './api.ts'
import { HomeSettingsDialog } from './index.tsx'
import { gridHeight } from './formGrid.ts'
import { executionRowsToSend, executionTable, OUTSIDE_CHOICE } from './MonthlyTabs.tsx'
import { pastDraft } from './pending.ts'
import { homeSettingsStore } from './state.ts'

const MONTHS = [202601, 202602]

function fixture(readOnly = false): SettingsData {
  const caption = '공용 버전 v3 · 웹 직접 편집 · 2026-12-01 09:00'
  return {
    read_only: readOnly,
    stopped: null,
    texts: {
      title: 'HOME 설정',
      box_help: '상자 풍선',
      pending_help: '대기 풍선',
      stopped_help: '멈춤 풍선',
      tabs: [
        { icon: 'compare_arrows', label: '비교 · 주요 Case' },
        { icon: 'rule', label: '판정 기준' },
        { icon: 'edit_calendar', label: '선행 · 보정' },
        { icon: 'summarize', label: 'Capa 요약 · 표시' },
        { icon: 'history', label: 'Past Data' },
      ],
      shared_save_help: '공용 저장 풍선',
      note_label: '변경 메모',
      grid_bad: '못 읽은 칸',
      dimension: '구분',
      monthly_no_months: '달 없음',
      threshold: { title: '확보율 판정 기준', icon: 'rule', save: '판정 기준 저장', note_placeholder: '메모', secure_label: '기본 확보 기준(%)', warning_label: '기본 경고 기준(%)', secure_help: 'a', warning_help: 'b', month_help: 'c', rows: ['확보 기준', '경고 기준'], no_months: '없음', clear_outside_help: 'd' },
      advance_load: { title: '선행 B/O', icon: 'fast_forward', save: '선행 B/O 저장', note_placeholder: '메모', row_label: '선행 B/O' },
      advance_shipment: { title: '선행 입고 실적', icon: 'local_shipping', save: '선행 입고 저장', note_placeholder: '메모', row_label: '선행 입고 실적' },
      execution: { title: '확보율 보정', icon: 'exposure', save: '확보율 보정 저장', note_placeholder: '메모', columns: ['년월', '공정', '증감 확보율(%)', '비고'], no_rows: '없음', add_row: '줄 더하기', remove_row: '줄 지우기' },
      summary: { title: 'Capa 요약', icon: 'summarize', save: 'Capa 요약 저장', placeholder: '예' },
      top5: { title: 'B/N Top5 확보율 구간', icon: 'straighten', save: '확보율 구간 저장', min_label: '하한(%)', max_label: '상한(%)' },
      key_process: { title: '주요공정 히트맵 프리셋', icon: 'dataset', target_label: '고칠 프리셋', new_preset: '＋ 새 프리셋', default_label: '기본 프리셋', default_help: 'e', save: '프리셋 저장', name_label: '프리셋 이름', name_placeholder: '예', name_limit: 30, processes_label: '공정', processes_placeholder: '공정을 고르세요', process_limit: 15, absent_help: 'f', make_default: '기본으로', make_default_help: 'g', make_default_locked: 'h', delete: '프리셋 삭제', delete_locked: 'i', delete_confirm: '{name} 삭제 확인' },
      process_group: { title: '라인 그룹', icon: 'category', save: '라인 그룹 저장', note_placeholder: '메모', columns: ['공정', '라인 그룹'], absent_mark: ' · 이 화면에 없음', absent_help: 'j', no_rows: '없음' },
      comparison: { title: '비교 시나리오', icon: 'compare_arrows', scenario_label: '비교 시나리오', revision_label: '비교 리비전', unset: '선택 안 함', no_scenarios: '없음', no_revisions: '없음' },
      main_cases: { title: '주요 Case', icon: 'star', official_help: 'k', scenario_label: '시나리오', revision_label: '리비전', idle_revision: '시나리오를 먼저 고르세요', no_revisions: '없음', overlap_label: '같은 리비전', overlap_help: 'l' },
      past: { title: '과거 구간', icon: 'history', save: '과거 구간 저장', note_placeholder: '메모', save_help: 'm', save_locked: 'n', paste: 'Excel 붙여넣기', read: '붙여넣기 읽기', close: '닫기', template: '양식', replace_notice: 'o', saved: '저장' },
    },
    inputs: { months: MONTHS, month_labels: ['26.01', '26.02'], processes: [{ value: 'DEMO_A', label: 'DEMO A' }], notices: [] },
    threshold: { version: 3, caption, secure: 110, warning: 100, monthly: [[null, null], [120, 105]], outside: null },
    advance_load: { version: 1, caption, values: [0, 1.5], hidden: null },
    advance_shipment: { version: 1, caption, values: [0, 0], hidden: null },
    execution: { version: 1, caption, rows: [] },
    summary: { version: 3, caption, note: 'DEMO 요약' },
    top5: { version: 2, caption, min: 50, max: 100 },
    key_process: { version: 1, caption, presets: [{ name: 'A 그룹', processes: ['DEMO_A'] }], default: 'A 그룹', options: [{ value: 'DEMO_A', label: 'DEMO A', absent: false }], values: [{ name: 'A 그룹', text: 'DEMO A' }] },
    process_group: { version: 0, caption, groups: ['FRONT', 'PKG'], rows: [{ process: 'DEMO_A', label: 'DEMO A', group: null, absent: false }], has_absent: false },
    comparison: { version: 1, scenarios: [{ id: 's1', name: 'DEMO 시나리오' }], scenario_id: null, revision_id: null, revisions: [], filled: false, note: null },
    main_cases: { version: 1, caption, official: '슬롯 1 · 공식버전: 공식 v1', scenarios: [{ id: 's1', name: 'DEMO 시나리오' }], unset: '지정 안 함', cases: [1, 2].map((n) => ({ case_no: n, head: `슬롯 ${n + 1} · Case${n}`, seen: [null, null], scenario_id: null, revision_id: null, revisions: [], filled: false, vanished: false, error: null })), overlaps: [] },
    past: { version: 1, caption, tables: [{ name: '월별', title: '월별 Density · Wafer Total', icon: 'calendar_month', columns: ['생산계획년월', 'Density', 'Wafer Total'], caption: 'p', opening: { code: 'PA-01', kind: 'event', level: 'check', short: 's', full: 'f' }, count: 0, rows: [] }] },
    toggles: { past: true, edp: false, execution: false },
    blocks: {},
    meta: { today: '2026-12-02', period: [202601, 202602], revision: null },
  } as SettingsData
}

function envelope(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let calls: { method: string; url: string; body: unknown }[] = []
let data = fixture()
let answer: () => Response = () => envelope({ status: 'saved', message: 'Capa 요약을 저장했습니다.', version: 4 })

beforeEach(() => {
  calls = []
  data = fixture()
  answer = () => envelope({ status: 'saved', message: 'Capa 요약을 저장했습니다.', version: 4 })
  pastDraft.clear()
  homeSettingsStore.setState({ open: true, tab: 3, focusCase: null })
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      calls.push({ method: init?.method ?? 'GET', url, body: init?.body ? JSON.parse(String(init.body)) : null })
      if ((init?.method ?? 'GET') === 'GET') return Promise.resolve(envelope(data))
      return Promise.resolve(answer())
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <HomeSettingsDialog open source={{ revision: 'r1', period: [202601, 202602] }} toggles={null} />
    </QueryClientProvider>,
  )
}

describe('「HOME 설정」 월별 표 높이', () => {
  it('머리 줄 32px(편집 표 HEAD_H) + 줄 31px × n + 둘레 2px 이다 — 지금 glide 월별 표(잰 상자 95 ~ 96px)', () => {
    expect(gridHeight(1)).toBe(32 + 31 + 2)
    expect(gridHeight(2)).toBe(32 + 62 + 2)
  })
})

describe('「HOME 설정」 팝업', () => {
  it('다섯 탭을 서버 글로 세우고 고른 탭만 보인다', async () => {
    mount()
    await screen.findByRole('tab', { name: /Capa 요약 · 표시/ })
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent?.replace(/^[a-z_]+/, ''))).toEqual([
      '비교 · 주요 Case',
      '판정 기준',
      '선행 · 보정',
      'Capa 요약 · 표시',
      'Past Data',
    ])
    expect(screen.getByRole('tab', { selected: true }).textContent).toContain('Capa 요약 · 표시')
    expect(calls[0]?.url).toContain('/api/v1/home/settings?source=revision%3Ar1&from=202601&to=202602')
  })

  it('Capa 요약 저장은 고친 글과 본 version 을 보내고 누른 단추 밑에 결과 글을 둔다', async () => {
    mount()
    const area = await screen.findByLabelText('Capa 요약')
    fireEvent.change(area, { target: { value: 'DEMO 새 요약' } })
    data = { ...data, summary: { ...data.summary, version: 4, note: 'DEMO 새 요약' } }
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Capa 요약 저장/ }))
    })
    await waitFor(() => expect(screen.getByText('Capa 요약을 저장했습니다.')).toBeTruthy())
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.url).toBe('/api/v1/profiles/summary-note')
    expect(put?.body).toEqual({ note: 'DEMO 새 요약', expected_version: 3 })
  })

  it('「＋ 새 프리셋」 을 고르면 빈 칸으로 서고 저장은 새 프리셋(target 없음)으로 간다', async () => {
    answer = () => envelope({ status: 'saved', message: '프리셋 「B 그룹」을 저장했습니다.', version: 2, target: 'B 그룹' })
    mount()
    const target = (await screen.findByLabelText('고칠 프리셋')) as HTMLSelectElement
    fireEvent.change(target, { target: { value: '＋ 새 프리셋' } })
    const name = screen.getByLabelText('프리셋 이름') as HTMLInputElement
    expect(target.value).toBe('＋ 새 프리셋')
    expect(name.value).toBe('')
    fireEvent.change(name, { target: { value: 'B 그룹' } })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /프리셋 저장/ }))
    })
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.url).toBe('/api/v1/profiles/key-process-presets')
    expect(put?.body).toMatchObject({ action: 'save', target: null, name: 'B 그룹', seen: { version: 1, target: '＋ 새 프리셋' } })
  })

  it('겹침 거절(409)은 서버 글을 알림 칸에 그린다', async () => {
    answer = () => envelope(null, 409, { error: 'conflict', message: '다른 사용자가 먼저 Capa 요약을 저장해 이번 저장은 반영하지 않았습니다.' })
    mount()
    await screen.findByLabelText('Capa 요약')
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Capa 요약 저장/ }))
    })
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('다른 사용자가 먼저'))
  })

  it('겹침 거절 뒤 새 저장본으로 다시 서도 적은 변경 메모는 남고, 저장되면 빈다', async () => {
    answer = () => envelope(null, 409, { error: 'conflict', message: '다른 사용자가 먼저 라인 그룹을 저장해 이번 저장은 반영하지 않았습니다.' })
    mount()
    await screen.findByRole('button', { name: /라인 그룹 저장/ })
    const groupNote = () => within(document.querySelector('[data-key="home_process_group"]') as HTMLElement).getByLabelText('변경 메모') as HTMLInputElement
    fireEvent.change(groupNote(), { target: { value: 'DEMO 메모' } })
    data = { ...data, process_group: { ...data.process_group, version: 1 } }
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /라인 그룹 저장/ }))
    })
    await waitFor(() => expect(screen.getByText(/다른 사용자가 먼저 라인 그룹을/)).toBeTruthy())
    await waitFor(() => expect(calls.filter((call) => call.method === 'GET').length).toBeGreaterThan(1))
    expect(groupNote().value).toBe('DEMO 메모')
    expect(calls.find((call) => call.method === 'PUT')?.body).toMatchObject({ note: 'DEMO 메모' })
    answer = () => envelope({ status: 'saved', message: '라인 그룹을 저장했습니다.', version: 2 })
    data = { ...data, process_group: { ...data.process_group, version: 2 } }
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /라인 그룹 저장/ }))
    })
    await waitFor(() => expect(screen.getByText('라인 그룹을 저장했습니다.')).toBeTruthy())
    expect(groupNote().value).toBe('')
  })

  it('등급 밖(읽기 전용)이면 저장 줄 없이 값만 선다', async () => {
    data = fixture(true)
    mount()
    await screen.findByLabelText('Capa 요약')
    expect(screen.queryByRole('button', { name: /Capa 요약 저장/ })).toBeNull()
    expect((screen.getByLabelText('Capa 요약') as HTMLTextAreaElement).disabled).toBe(true)
  })

  it('읽어 둔 Past Data 가 있으면 Past Data 탭에 점이 선다', async () => {
    pastDraft.put('월별', { columns: ['생산계획년월', 'Density', 'Wafer Total'], rows: [[202312, 1, 2]] })
    mount()
    await screen.findByRole('tab', { name: /Past Data/ })
    expect(screen.getByLabelText('저장 안 함')).toBeTruthy()
  })

  it('「현재 n행 확인」 펼침은 머리 바로 뒤 몸 칸 안에 표 상자를 둔다 — 펼침 한 벌 몸 안쪽이 테 두른 표 상자가 아니라 몸에 든다', async () => {
    homeSettingsStore.setState({ open: true, tab: 4, focusCase: null })
    pastDraft.put('월별', { columns: ['생산계획년월', 'Density', 'Wafer Total'], rows: [[202312, 1, 2]] })
    mount()
    const head = (await screen.findByText('현재 1행 확인')).closest('button') as HTMLButtonElement
    fireEvent.click(head)
    const body = head.nextElementSibling as HTMLElement
    expect(body.className).toBe('hs-expander-body')
    expect(body.querySelector(':scope > .hs-table-scroll.hs-table-tall table')).toBeTruthy()
  })
})

describe('「HOME 설정」 읽기 실패 · 계산 멈춤 · 붙여넣기 칸 알림', () => {
  it('공용 프로필을 읽지 못하면 「데이터 Error」 마크와 HM-01 알림(500 글 한 줄이 아니다)', async () => {
    const { alertsStore } = await import('../../state/alerts.ts')
    const before = alertsStore.getState().rows.length
    data = {
      error: {
        code: 'HM-01',
        mark: '데이터 Error',
        message: 'IO Error',
        note: { code: 'HM-01', kind: 'event', level: 'error', short: 'HOME 설정을 읽지 못했습니다', full: 'IO Error' },
      },
    } as unknown as SettingsData
    const view = mount()
    await waitFor(() => expect(view.container.querySelector('[data-key=capa-data-error-mark]')?.textContent).toContain('데이터 Error'))
    expect(screen.queryAllByRole('tab')).toEqual([])
    const added = alertsStore.getState().rows.slice(before)
    expect(added.map((row) => row.code)).toEqual(['HM-01'])
  })

  it('팝업 재료가 계산 멈춤을 말하면 상자를 잠그고 팝업을 닫는다(까닭 풍선)', async () => {
    const { HomeSettingsBox } = await import('./index.tsx')
    data = { ...fixture(), stopped: '계산이 멈춰 HOME 설정을 열 수 없습니다' }
    homeSettingsStore.setState({ open: true, tab: 0, focusCase: null })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const slot = document.createElement('div')
    document.body.append(slot)
    render(
      <QueryClientProvider client={client}>
        <HomeSettingsBox source={{ revision: 'r1', period: [202601, 202602] }} slot={slot} />
      </QueryClientProvider>,
    )
    const button = within(slot).getByTestId('home-settings-open') as HTMLButtonElement
    await waitFor(() => expect(button.disabled).toBe(true))
    // 까닭은 브라우저 title 이 아니라 공용 풍선 부품(지금 st.button(help=) 풍선) — 단추가 그 풍선을 aria-describedby 로 가리킨다.
    expect(button.title).toBe('')
    expect(document.getElementById(button.getAttribute('aria-describedby') ?? '')?.textContent).toBe('계산이 멈춰 HOME 설정을 열 수 없습니다')
    await waitFor(() => expect(homeSettingsStore.getState().open).toBe(false))
    // 멈춤이 풀린 재료를 다시 받으면(잠긴 동안 물음을 살려 둠) 상자가 풀린다.
    data = fixture()
    await act(async () => {
      await client.refetchQueries()
    })
    await waitFor(() => expect(button.disabled).toBe(false))
    slot.remove()
  })

  it('붙여넣기 칸을 펴면 PA-01 을 한 번 — 재료를 다시 받아도 다시 알리지 않는다', async () => {
    const { alertsStore } = await import('../../state/alerts.ts')
    homeSettingsStore.setState({ open: true, tab: 4, focusCase: null })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <HomeSettingsDialog open source={{ revision: 'r1', period: [202601, 202602] }} toggles={null} />
      </QueryClientProvider>,
    )
    const before = alertsStore.getState().rows.length
    fireEvent.click(await screen.findByText('Excel 붙여넣기'))
    await waitFor(() => expect(alertsStore.getState().rows.slice(before).map((row) => row.code)).toEqual(['PA-01']))
    await act(async () => {
      await client.refetchQueries()
    })
    expect(alertsStore.getState().rows.slice(before).map((row) => row.code)).toEqual(['PA-01'])
    expect(document.querySelector('[data-key="home_past_download_월별"]')?.getAttribute('href')).toContain('/api/v1/profiles/past-data/template.csv?table=')
  })
})

describe('「HOME 설정」 작은 편집표 — 로컬 편집 꾸러미(지금 st.data_editor 짝, B13)', () => {
  it('확보율 보정 표는 줄 표지 · 끝 줄 · 막대(줄 더하기 · 칸 보이기 · CSV · 찾기 — 팝업 안이라 전체 화면 없음), 필수 칸을 비운 줄은 보내지 않고 년월 · 공정은 값으로 되돌려 보낸다', async () => {
    data = fixture()
    data = {
      ...data,
      inputs: { ...data.inputs, months: [202601, 202602], month_labels: ['26.01', '26.02'], processes: [{ value: 'DEMO_A', label: 'DEMO A' }] },
      execution: { version: 3, caption: 'c', rows: [{ month: 202602, process: 'DEMO_A', delta: -8, note: 'DEMO 비가동' }] },
    }
    homeSettingsStore.setState({ open: true, tab: 2, focusCase: null })
    mount()
    const box = (await screen.findByText('확보율 보정 저장')).closest('[data-key="home_execution"]') as HTMLElement
    const grid = box.querySelector('[data-testid="cg-local"]') as HTMLElement
    expect(grid).not.toBeNull()
    expect([...grid.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['년월', '공정', '증감 확보율(%)', '비고'])
    expect([...grid.querySelectorAll('.cg-row:not(.cg-append) [role="gridcell"]')].map((cell) => cell.textContent)).toEqual(['26.02', 'DEMO A', '-8.0', 'DEMO 비가동'])
    expect(grid.querySelectorAll('.cg-row .cg-marker').length).toBeGreaterThan(0)
    expect(grid.querySelector('[data-testid="cg-append"]')).not.toBeNull()
    expect([...grid.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기'])
    // 끝 줄로 줄을 더하고 년월만 적은 줄 — 필수 칸(공정 · 증감)이 비어 저장에서 빠진다.
    fireEvent.pointerDown(grid.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    const input = grid.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.input(input, { target: { value: '26.01' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await act(async () => {
      for (let k = 0; k < 6; k += 1) await Promise.resolve()
    })
    await act(async () => {
      fireEvent.click(screen.getByText('확보율 보정 저장'))
      for (let k = 0; k < 10; k += 1) await Promise.resolve()
    })
    const sent = calls.find((call) => call.url.includes('/profiles/execution-capacity'))
    expect(sent?.body).toMatchObject({ rows: [{ month: 202602, process: 'DEMO_A', delta: -8, note: 'DEMO 비가동' }], expected_version: 3 })
  })

  it('라인 그룹 표는 공정 칸이 잠긴 줄 수 고정 표(줄 표지 · 끝 줄 없음) — 라인 그룹 칸은 선택지 판으로 고른다', async () => {
    mount()
    const box = (await screen.findByText('라인 그룹 저장')).closest('[data-key="home_process_group"]') as HTMLElement
    const grid = box.querySelector('[data-testid="cg-local"]') as HTMLElement
    expect([...grid.querySelectorAll('[role="columnheader"]')].map((head) => Boolean(head.querySelector('.cg-edit-mark')))).toEqual([false, true])
    expect(grid.querySelector('.cg-marker')).toBeNull()
    expect(grid.querySelector('[data-testid="cg-append"]')).toBeNull()
    const input = grid.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect([...document.querySelectorAll('[data-testid="cg-pick-menu"] [role="option"]')].map((node) => node.textContent)).toEqual(['FRONT', 'PKG'])
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })
    await act(async () => {
      for (let k = 0; k < 6; k += 1) await Promise.resolve()
    })
    await act(async () => {
      fireEvent.click(screen.getByText('라인 그룹 저장'))
      for (let k = 0; k < 10; k += 1) await Promise.resolve()
    })
    const sent = calls.find((call) => call.url.includes('/profiles/process-group'))
    expect(sent?.body).toMatchObject({ rows: [{ process: 'DEMO_A', group: 'PKG' }] })
  })
})

describe('「HOME 설정」 상자 · 폼 상자 · 표 앞 띄움(지금 st.container(border) · st.form · toolbar_clearance — 12차 a24 · c01)', () => {
  it('선행 · 보정 세 편집기는 상자 안 폼 상자(저장 줄 · 표)이고 저장 줄 오른쪽 끝을 표 도구 막대 자리로 비운다', async () => {
    homeSettingsStore.setState({ open: true, tab: 2, focusCase: null })
    mount()
    await screen.findByText('확보율 보정 저장')
    for (const name of ['home_advance_load', 'home_advance_shipment', 'home_execution']) {
      const box = document.querySelector(`section.hs-box[data-key="${name}"]`) as HTMLElement
      const form = box.querySelector(`:scope > .hs-form[data-key="${name}_form"]`) as HTMLElement
      expect(form).not.toBeNull()
      expect(form.classList.contains('hs-form-plain')).toBe(false)
      expect(form.querySelector(`[data-key="${name}_save_row"]`)?.getAttribute('data-room')).toBe('true')
      expect(form.querySelector(':scope > .hs-grid')).not.toBeNull()
    }
  })

  it('판정 기준 월별 표 앞에 24px 띄움 칸(표 도구 막대가 기본 경고 기준 칸 아래 따로 줄), 저장 줄은 비우지 않는다', async () => {
    homeSettingsStore.setState({ open: true, tab: 1, focusCase: null })
    mount()
    await screen.findByText('판정 기준 저장')
    const form = document.querySelector('[data-key="home_threshold_form"]') as HTMLElement
    const room = form.querySelector(':scope > [data-key="home_threshold_table_room"]') as HTMLElement
    expect(room?.classList.contains('hs-table-room')).toBe(true)
    expect(room.nextElementSibling?.getAttribute('data-key')).toBe('home_threshold_table')
    expect(room.previousElementSibling?.classList.contains('hs-columns-small')).toBe(true)
    expect(form.querySelector('[data-key="home_threshold_save_row"]')?.hasAttribute('data-room')).toBe(false)
  })

  it('읽기 전용이면 폼 상자는 테 없는 칸(지금 st.container())', async () => {
    data = fixture(true)
    homeSettingsStore.setState({ open: true, tab: 3, focusCase: null })
    mount()
    await screen.findByLabelText('Capa 요약')
    expect(document.querySelector('[data-key="home_summary_form"]')?.classList.contains('hs-form-plain')).toBe(true)
  })
})

describe('「HOME 설정」 확보율 보정 — 고르기 목록 밖 저장값(지금 SelectboxColumn — 12차 a23)', () => {
  it('목록 밖 공정 · 년월은 빈칸(필수 세모 없음)으로 그리고, 손대지 않고 저장하면 그 값 그대로 보낸다', async () => {
    data = fixture()
    data = {
      ...data,
      inputs: { ...data.inputs, months: [202601, 202602], month_labels: ['26.01', '26.02'], processes: [{ value: 'DEMO_A', label: 'DEMO A' }] },
      execution: {
        version: 5,
        caption: 'c',
        rows: [
          { month: 202602, process: 'DEMO_A', delta: -8, note: 'DEMO 비가동' },
          { month: 202602, process: 'DEMO_GONE', delta: 10, note: 'DEMO 목록 밖 공정' },
          { month: 202912, process: 'DEMO_A', delta: 2, note: 'DEMO 목록 밖 달' },
        ],
      },
    }
    homeSettingsStore.setState({ open: true, tab: 2, focusCase: null })
    mount()
    const box = (await screen.findByText('확보율 보정 저장')).closest('[data-key="home_execution"]') as HTMLElement
    const grid = box.querySelector('[data-testid="cg-local"]') as HTMLElement
    const rows = [...grid.querySelectorAll('.cg-row:not(.cg-append)')]
    const cells = (row: Element) => [...row.querySelectorAll('[role="gridcell"]')]
    expect(cells(rows[1] as Element).map((cell) => (cell.textContent ?? '').trim())).toEqual(['26.02', '', '10.0', 'DEMO 목록 밖 공정'])
    expect(cells(rows[2] as Element).map((cell) => (cell.textContent ?? '').trim())).toEqual(['', 'DEMO A', '2.0', 'DEMO 목록 밖 달'])
    expect(grid.querySelectorAll('.is-missing')).toHaveLength(0)
    // 쥔 값 없는 표지는 빈칸 — executionTable 이 쥔 줄 열쇠 밖 줄의 공백 표지는 저장에서 빈 필수 칸으로 빠진다.
    const built = executionTable(data, data.execution)
    expect([...built.outside.values()]).toEqual([{ process: 'DEMO_GONE' }, { month: 202912 }])
    expect(OUTSIDE_CHOICE).toBe(' ')
    const keys = built.table.store.shell.keys
    const incomplete = (row: readonly (string | number | null)[]) => built.table.incomplete(row)
    // 빈칸으로 그린 칸에서 목록 값을 고르면 고른 값이 간다.
    const picked = built.table.values().map((row, at) => (at === 1 ? row.map((cell, c) => (c === 1 ? 'DEMO A' : cell)) : row))
    expect(executionRowsToSend(data, picked, keys, built.outside, incomplete)[1]).toMatchObject({ month: 202602, process: 'DEMO_A' })
    // 쥔 값이 없는 줄로 옮겨진 표지(채우기 등)는 빈칸 — 필수 칸이 빈 그 줄은 보내지 않는다.
    const filled = [...built.table.values(), [OUTSIDE_CHOICE, OUTSIDE_CHOICE, 3, 'DEMO 채움']]
    const kept = executionRowsToSend(data, filled, [...keys, 'DEMO-새-줄'], built.outside, incomplete)
    expect(kept).toHaveLength(3)
    expect(kept.some((row) => row.note === 'DEMO 채움')).toBe(false)
    await act(async () => {
      fireEvent.click(screen.getByText('확보율 보정 저장'))
      for (let k = 0; k < 10; k += 1) await Promise.resolve()
    })
    const sent = calls.find((call) => call.url.includes('/profiles/execution-capacity'))
    expect(sent?.body).toMatchObject({
      rows: [
        { month: 202602, process: 'DEMO_A', delta: -8, note: 'DEMO 비가동' },
        { month: 202602, process: 'DEMO_GONE', delta: 10, note: 'DEMO 목록 밖 공정' },
        { month: 202912, process: 'DEMO_A', delta: 2, note: 'DEMO 목록 밖 달' },
      ],
      expected_version: 5,
    })
  })
})

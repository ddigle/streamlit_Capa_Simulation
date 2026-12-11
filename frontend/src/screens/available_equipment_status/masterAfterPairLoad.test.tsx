// Purpose: 시험 — 사이드바 설비 시나리오 팝업으로 같은 쌍을 버릴 편집 없이 다시 불러오면 열린 설비 마스터가 편집본을 다시 연다(서버가 다시 서 쥔 번호를 모르면 새 번호로), 그 쌍의 편집본이 살아 있으면 적용 전 편집은 남는다.
// 가짜 서버가 설비 편집본 번호 하나를 들고, restart() 가 그 번호를 바꾼다(브라우저 상태는 그대로 — 열린 탭).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { EquipmentPopup } from '../../shell/EquipmentPopup.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { Master } from './Master.tsx'

const PAIR = { scenario: 'ops', revision: 'ops-r2' }

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function opened(draftId: string) {
  return {
    draft_id: draftId,
    rev: 1,
    base: `base-${draftId}`,
    session: {},
    grid: {
      base: `base-${draftId}`,
      columns: [],
      colSets: [],
      lockSets: {},
      lockReasons: {},
      rows: [],
      counts: { loaded: 0, total: 0, limit: 500 },
      newRowsLocked: false,
      deleteLock: null,
      scenario: { name: 'DEMO', official: true },
    },
    loader: {
      names: [],
      ids: {},
      processes: [],
      conditions: { columns: [], values: [], codes: [], widths: [] },
      loaded: [],
      loadedCount: 0,
      alertIds: [],
      total: 0,
      limit: 500,
      missing: [],
      firstData: false,
      newEnabled: true,
      newRowsLocked: false,
    },
    changes: { counts: { cells: 0, new: 0, deleted: 0, errors: 0 }, errors: [], moreErrors: 0, units: [], moreLines: 0, others: '' },
    summary: { cells: 0, new: 0, deleted: 0, errors: 0, total: 0, undo: 0, overlay: 0 },
  }
}

const DOWNTIME = {
  target: '비가동 일정',
  rev: 0,
  version: 'v0',
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'text', required: true, pinned: true },
    { name: '비가동유형', kind: 'choice', required: true, options: ['고장', '공사'] },
    { name: '시작일', kind: 'date', required: true },
    { name: '종료일', kind: 'date', required: false },
    { name: '상세사유', kind: 'text', required: false },
    { name: '비고', kind: 'text', required: false },
  ],
  rows: [['DEMO-01', '고장', '2026-11-03', '', '', '']],
  keys: [['DEMO-01', '고장', '2026-11-03']],
  readOnly: null,
  stale: false,
  staleLock: null,
  deleteLock: null,
  filters: { 설비명: ['DEMO-01'], 비가동유형: ['고장'] },
  texts: {
    applyHelp: '새 줄은 필수 칸을 모두 채워야 들어갑니다',
    deleteHelp: '확정해도 저장해야 반영됩니다',
    selectHelp: '일괄 삭제할 행을 고릅니다',
    matchingHelp: '필터에 맞는 행을 모두 고릅니다',
    nothingChosen: '선택한 행이 없습니다',
    deletionValue: '비가동 일정 {count:,}건 지움',
  },
}

const POPUP = {
  title: '설비 시나리오',
  icon: 'account_tree',
  empty: null,
  head: { text: '올라와 있음 · 운영 일정 · r2', badge: null },
  modes: ['불러오기'],
  open_mode: '불러오기',
  unsaved: false,
  load: {
    scenarios: [{ id: PAIR.scenario, label: '운영 일정' }],
    picked: PAIR.scenario,
    revisions: [{ id: PAIR.revision, label: 'r2', caption: '' }],
    seed: PAIR.revision,
    count_line: null,
    no_revisions: null,
    discard: null,
    official_scenario: PAIR.scenario,
    discard_help: null,
    no_revisions_help: null,
    texts: { scenario: '설비 시나리오', revision: '리비전', load: '불러오기' },
  },
}

// 서버가 지금 쥔 설비 편집본 번호 · 부른 창구 기록.
let live = 'd1'
let calls: { method: string; path: string }[] = []
const count = (method: string, tail: string) => calls.filter((call) => call.method === method && call.path.endsWith(tail)).length

beforeEach(() => {
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  appStore.setState({ equipment: { ...PAIR }, editsGen: 0, loads: 0 })
  live = 'd1'
  calls = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      calls.push({ method, path })
      if (method === 'POST' && path === '/equipment/drafts') return reply(opened(live))
      if (method === 'GET' && path.endsWith('/tables/downtime')) return reply({ table: DOWNTIME })
      if (path === '/equipment-scenarios/popup') return reply(POPUP)
      if (path === '/equipment-scenarios/activation') return reply({ scenario_id: PAIR.scenario, schedule_revision_id: PAIR.revision, notices: [] })
      return reply({})
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function settle() {
  await act(async () => {
    for (let k = 0; k < 10; k += 1) await Promise.resolve()
  })
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Master data={undefined} onDirty={vi.fn<(dirty: boolean) => void>()} />
      <EquipmentPopup activeScreen={SCREEN} onClose={() => {}} />
    </QueryClientProvider>,
  )
}

async function loadSamePair() {
  const button = await waitFor(() => {
    const found = document.querySelector<HTMLButtonElement>('[data-key=sidebar_equipment_load_revision]')
    expect(found?.disabled).toBe(false)
    return found!
  })
  await act(async () => fireEvent.click(button))
  await waitFor(() => expect(count('GET', '/equipment-scenarios/activation')).toBe(1))
  await settle()
}

describe('같은 설비 쌍을 버릴 편집 없이 다시 불러온 뒤 설비 마스터', () => {
  it('서버가 다시 서 쥔 번호를 모르면 새 번호로 다시 연다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
    live = 'd2'
    await loadSamePair()
    expect(appStore.getState()).toMatchObject({ equipment: PAIR, editsGen: 0 })
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(2))
    await waitFor(() => expect(count('GET', '/d2/tables/downtime')).toBe(1))
  })

  it('편집본이 살아 있으면(같은 번호 · 판) 비가동 일정 표를 다시 읽지 않는다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    await loadSamePair()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(2))
    await settle()
    expect(count('GET', '/tables/downtime')).toBe(1)
  })
})

// Purpose: 시험 — 가용설비 현황 기존 보유대수에서 고치고 「편집본에 적용」 을 누르지 않은 칸은 시나리오 팝업 「변경을 버리고 불러오기」 · 「편집 되돌리기」 · 「새 리비전 저장」 뒤에도 남는다(보통 불러오기와 같다 — 시나리오 편집본을 버리거나 저장해도 설비 편집본은 그대로다).
// 진짜 화면(가용설비 현황 · 사이드바 시나리오 팝업)과 가짜 서버 — 서버는 설비 편집본 하나 · 그 탭 시나리오 편집본의 미저장 · 새 리비전 저장만 흉내 낸다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ConditionPopups } from '../../shell/ConditionPopups.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { localEditsStore } from '../../state/localEdits.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import AvailableEquipmentStatus from './index.tsx'

const PERIOD: [number, number] = [202701, 202712]

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

const OPENED = {
  draft_id: 'd1',
  rev: 1,
  base: 'base-d1',
  session: {},
  grid: {
    base: 'base-d1',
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

const BASELINE = {
  rev: 1,
  columns: ['공정', '분류', '기존보유대수', '비고'],
  rows: [['DEMO-BURN', '기존 (대장 외)', 6, '']],
  examples: 0,
  examplesWarning: null,
  readOnly: null,
  applyHelp: '새 줄은 필수 칸(공정·분류·기존 보유대수)을 모두 채워야 들어갑니다',
  notice: null,
}

let unsaved = true
let canSave = false
const EDITS = {
  unsaved: true,
  pending: [],
  can_save: false,
  texts: {
    modes: ['불러오기', '새 리비전 저장'],
    discard: '변경을 버리고 불러오기',
    discard_lock: '「변경을 버리고 불러오기」를 체크해야 불러옵니다.',
    pending_notice: '',
    saveTitle: '새 리비전 저장',
    saveName: '새 리비전명',
    saveNamePlaceholder: '',
    saveNote: '변경 메모',
    saveButton: { label: '새 리비전 저장', icon: 'save' },
    saveHelp: '',
    saveDiscardLabel: '',
    saveDiscardHelp: '',
    savePendingBadge: '적용 전',
    reset: '편집 되돌리기',
    reset_help: '',
    reset_done: '저장하지 않은 편집을 버렸습니다.',
  },
}

const PICKER = {
  title: '시나리오·리비전',
  mode: '',
  head: null,
  head_empty: '',
  empty: null,
  scenarios: [{ id: 's1', label: '데모' }],
  picked: 's1',
  revisions: [{ id: 'r3', label: 'r3', caption: '' }],
  seed: 'r3',
  no_revisions: null,
  texts: { load: '불러오기' },
}

let calls: { method: string; path: string }[] = []
const count = (method: string, path: string) => calls.filter((call) => call.method === method && call.path === path).length

beforeEach(() => {
  calls = []
  unsaved = true
  canSave = false
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  localEditsStore.setState({ edits: {} })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, bookGen: 0, loads: 0, equipment: { scenario: 'ops', revision: 'ops-r2' } })
  writeScreenValue(SCREEN, 'tab', 'master')
  writeScreenValue(SCREEN, 'master.table', '기존 보유대수')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = new URL(String(input), 'http://capa.test').pathname.replace('/api/v1', '')
      calls.push({ method, path })
      if (path === '/views/available-equipment') return reply({ blocks: {}, meta: {} })
      if (method === 'POST' && path === '/equipment/drafts') return reply(OPENED)
      if (method === 'GET' && path === '/equipment/drafts/d1/tables/baseline') return reply(BASELINE)
      if (path === '/scenario-edits/state') return reply({ ...EDITS, unsaved, can_save: canSave })
      if (path === '/scenario-edits/discard') return reply({ discarded: true })
      if (path === '/scenario-edits/revision') return reply({ saved: true, revision_id: 'r4', notice: null, warning: null })
      if (path === '/shell/scenario-picker') return reply(PICKER)
      if (path === '/scenario-mgmt/activation') return reply({ scenario_id: 's1', revision_id: 'r3', period: PERIOD, notices: [] })
      return reply({})
    }),
  )
})

afterEach(() => {
  cleanup()
  localEditsStore.setState({ edits: {} })
  vi.unstubAllGlobals()
})

async function settle() {
  await act(async () => {
    for (let k = 0; k < 10; k += 1) await Promise.resolve()
  })
}

function show() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AvailableEquipmentStatus />
      <ConditionPopups open="scenario" activeScreen={SCREEN} onClose={() => {}} onGo={() => {}} />
    </QueryClientProvider>,
  )
}

const small = () => document.querySelector<HTMLElement>('[data-testid=equipment_small_baseline]')
const units = () => small()?.querySelectorAll('.cg-row:not(.cg-append)')[0]?.querySelectorAll<HTMLElement>('[role="gridcell"]')[3]?.textContent

/** 기존 보유대수 6.00 → 7 — 「편집본에 적용」 은 누르지 않는다. */
async function editUnits() {
  await waitFor(() => expect(units()).toBe('6.00 대'))
  const input = small()!.querySelector('textarea') as HTMLTextAreaElement
  for (let k = 0; k < 3; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
  fireEvent.input(input, { target: { value: '7' } })
  fireEvent.keyDown(input, { key: 'Enter' })
  await settle()
  expect(units()).toBe('7.00 대')
  await waitFor(() => expect(localEditsStore.getState().edits[SCREEN]?.names).toEqual(['기존 보유대수']))
}

describe('시나리오 편집본만 버리는 길 뒤 가용설비 현황 적용 전 칸', () => {
  it('보통 불러오기(버릴 시나리오 편집 없음 — 확인 칸 없음)는 기존 보유대수 7 을 남긴다', async () => {
    unsaved = false
    show()
    await editUnits()
    const load = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('[data-key=sidebar_load_revision]')
      expect(found?.disabled).toBe(false)
      return found!
    })
    expect(document.querySelector('[data-key=sidebar_discard_unsaved_changes]')).toBeNull()
    await act(async () => fireEvent.click(load))
    await waitFor(() => expect(appStore.getState().loads).toBe(1))
    await settle()
    expect(count('POST', '/scenario-edits/discard')).toBe(0)
    expect(units()).toBe('7.00 대')
    expect(localEditsStore.getState().edits[SCREEN]?.names).toEqual(['기존 보유대수'])
  })

  it('「변경을 버리고 불러오기」 뒤에도 기존 보유대수 7 이 남는다(설비 편집본을 다시 열지 않음)', async () => {
    show()
    await editUnits()
    const box = await waitFor(() => {
      const found = document.querySelector('[data-key=sidebar_discard_unsaved_changes] input')
      expect(found).not.toBeNull()
      return found as HTMLInputElement
    })
    await act(async () => fireEvent.click(box))
    const load = document.querySelector<HTMLButtonElement>('[data-key=sidebar_load_revision]')!
    await waitFor(() => expect(load.disabled).toBe(false))
    await act(async () => fireEvent.click(load))
    await waitFor(() => expect(appStore.getState().loads).toBe(1))
    await settle()
    expect(count('POST', '/scenario-edits/discard')).toBe(1)
    expect(units()).toBe('7.00 대')
    expect(localEditsStore.getState().edits[SCREEN]?.names).toEqual(['기존 보유대수'])
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(appStore.getState().editsGen).toBe(0)
  })

  it('「편집 되돌리기」 뒤에도 남는다', async () => {
    show()
    await editUnits()
    const reset = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('[data-key=sidebar_reset_active_scenario]')
      expect(found).not.toBeNull()
      return found!
    })
    await act(async () => fireEvent.click(reset))
    await waitFor(() => expect(count('POST', '/scenario-edits/discard')).toBe(1))
    await settle()
    expect(units()).toBe('7.00 대')
    expect(localEditsStore.getState().edits[SCREEN]?.names).toEqual(['기존 보유대수'])
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(appStore.getState().editsGen).toBe(0)
  })

  it('「새 리비전 저장」 뒤에도 남는다(저장한 리비전으로 서고 설비 편집본은 다시 열지 않음)', async () => {
    canSave = true
    show()
    await editUnits()
    const save = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('button[data-key=sidebar_revision_save_submit]')
      expect(found?.disabled).toBe(false)
      return found!
    })
    await act(async () => fireEvent.click(save))
    await waitFor(() => expect(appStore.getState().revision).toBe('r4'))
    await settle()
    expect(count('POST', '/scenario-edits/revision')).toBe(1)
    expect(units()).toBe('7.00 대')
    expect(localEditsStore.getState().edits[SCREEN]?.names).toEqual(['기존 보유대수'])
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(appStore.getState()).toMatchObject({ editsGen: 0, bookGen: 1 })
  })
})

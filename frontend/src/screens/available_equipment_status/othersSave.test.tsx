// Purpose: 시험 — 남의 설비 저장 뒤 첫 조작의 답(200 draftReopened — 다시 연 편집본)을 설비 마스터가 다시 묻지 않고 들여 표를 갈고 알림은 하나(버림 EQ-05 — Space 와 한 id · 없으면 「다시 열었습니다」), 작은 편집표는 지금 거절 글(others-save (나)).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { DraftReopenedError, isDraftMoved, reopenedRefusal, SCREEN, send } from './api.ts'
import { Master } from './Master.tsx'

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function opened(draftId: string, extra: Record<string, unknown> = {}) {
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
    ...extra,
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
  rows: [['DEMO-EQ-07', '고장', '2026-11-03', '', '', '']],
  keys: [['DEMO-EQ-07', '고장', '2026-11-03']],
  readOnly: null,
  stale: false,
  staleLock: null,
  deleteLock: null,
  filters: { 설비명: ['DEMO-EQ-07'], 비가동유형: ['고장'] },
  texts: {
    applyHelp: '새 줄은 필수 칸을 모두 채워야 들어갑니다',
    deleteHelp: '확정해도 저장해야 반영됩니다',
    selectHelp: '일괄 삭제할 행을 고릅니다',
    matchingHelp: '필터에 맞는 행을 모두 고릅니다',
    nothingChosen: '선택한 행이 없습니다',
    deletionValue: '비가동 일정 {count:,}건 지움',
  },
}

const NOTICE = '다른 사용자가 공통 대장 r5를 저장해, 이 화면에서 저장하지 않은 설비 편집(설비 마스터·Space 배치)을 버리고 최신 저장본으로 다시 열었습니다.'
const SHORT = '다른 사용자가 공통 대장 r5를 저장해 내 설비 편집을 버렸습니다'
const REFUSAL = '다른 사용자가 먼저 저장해 이번 제출은 반영하지 않았습니다. 최신 저장본으로 다시 열었으니 확인한 뒤 다시 고치세요.'

let calls: { method: string; path: string }[] = []
let answers: Record<string, unknown> = {}

const count = (method: string, tail: string) => calls.filter((call) => call.method === method && call.path.endsWith(tail)).length

beforeEach(() => {
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  calls = []
  answers = {}
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      calls.push({ method, path })
      if (method === 'POST' && path === '/equipment/drafts') return reply(opened('d1'))
      const key = `${method} ${path}`
      if (key in answers) return reply(answers[key])
      if (method === 'GET' && path.endsWith('/tables/downtime')) return reply({ table: DOWNTIME })
      return reply({})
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
      <Master data={undefined} onDirty={vi.fn<(dirty: boolean) => void>()} />
    </QueryClientProvider>,
  )
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 10; k += 1) await Promise.resolve()
  })
}

const eq05 = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-05')

describe('남의 저장 뒤 첫 조작 — 다시 연 편집본 답(others-save (나))', () => {
  it('op 답이 다시 연 편집본이면 다시 묻지 않고 들여 새 번호로 표를 갈고, 버림 알림은 Space 와 같은 id 로 한 번만', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-EQ-07')
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
    answers['POST /equipment/drafts/d1/ops'] = { draftReopened: opened('d2', { notice: NOTICE, noticeShort: SHORT, noticeId: 'sp-1' }) }
    let caught: unknown = null
    await act(async () => {
      caught = await send('POST', '/equipment/drafts/d1/ops', { ops: [] }).catch((error: unknown) => error)
    })
    await settle()
    // 부른 자리는 옛 번호 답처럼 그친다(오류 알림 없음) — 거절 글은 작은 편집표에만.
    expect(caught).toBeInstanceOf(DraftReopenedError)
    expect(isDraftMoved(caught)).toBe(true)
    expect(reopenedRefusal(caught)).toBeNull()
    await waitFor(() => expect(count('GET', '/d2/tables/downtime')).toBe(1))
    // 다시 열기 창구를 따로 부르지 않는다(답이 편집본을 실었다).
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(eq05().map((row) => [row.short, row.full])).toEqual([[SHORT, NOTICE]])
    expect(alertsStore.getState().seen['id:EQ-05:sp-1']).toBe('told')
    // 같은 편집본의 알림이 다시 와도(Space 가 같은 번호로 받음) 하나.
    alertsStore.getState().ingest([{ id: 'EQ-05:sp-1', code: 'EQ-05', kind: 'event', level: 'check', short: SHORT, full: NOTICE }], { title: 'Space', href: 'space_status' })
    expect(eq05().map((row) => row.n)).toEqual([1])
    expect(alertsStore.getState().rows.filter((row) => row.level === 'error')).toEqual([])
  })

  it('버린 편집이 없던 답(결과 글)은 「… 다시 열었습니다」 한 번 — EQ-05 없음', async () => {
    const view = mount()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(1))
    await settle()
    const text = '다른 사용자가 공통 대장 r5를 저장해 최신 저장본으로 다시 열었습니다'
    answers['POST /equipment/drafts/d1/load'] = { draftReopened: opened('d3', { result: { kind: 'info', text } }) }
    await act(async () => {
      await send('POST', '/equipment/drafts/d1/load', { kind: 'all' }).catch(() => null)
    })
    await settle()
    expect(eq05()).toEqual([])
    expect(alertsStore.getState().rows.filter((row) => row.short === text)).toHaveLength(1)
    view.unmount()
  })

  it('비가동 일정 「편집본에 적용」 이 남의 저장을 처음 알아채면 지금 거절 글을 알리고 새 번호로 표를 다시 읽는다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-EQ-07')
    answers['PUT /equipment/drafts/d1/tables/downtime'] = { draftReopened: opened('d2', { notice: NOTICE, noticeShort: SHORT, noticeId: 'sp-2' }), refusal: REFUSAL }
    const apply = view.container.querySelector('[data-key="equipment_downtime_apply_v1"]') as HTMLButtonElement
    fireEvent.click(apply)
    await waitFor(() => expect(count('PUT', '/d1/tables/downtime')).toBe(1))
    await waitFor(() => expect(count('GET', '/d2/tables/downtime')).toBe(1))
    const errors = alertsStore.getState().rows.filter((row) => row.level === 'error')
    expect(errors.map((row) => row.short)).toEqual([REFUSAL])
    expect(eq05()).toHaveLength(1)
    expect(alertsStore.getState().seen['id:EQ-05:sp-2']).toBe('told')
  })
})

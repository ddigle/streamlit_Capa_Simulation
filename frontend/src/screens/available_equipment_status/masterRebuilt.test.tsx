// Purpose: 시험 — 설비 마스터가 남의 저장으로 다시 세운 편집본(EQ-05)을 받으면 Space 와 같은 알림 id(「EQ-05:<그 탭 설비 편집본 번호>」)로 한 번만 세운다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { rebuiltNoticeId } from '../space_status/SpaceStatusScreen.tsx'
import { Master } from './Master.tsx'

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

const OPENED = {
  draft_id: 'd9',
  rev: 1,
  base: 'base-d9',
  session: {},
  grid: {
    base: 'base-d9',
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
  notice: '다른 사용자가 저장해 설비 편집본을 새 저장본에서 다시 세웠습니다 — 적용 전 편집은 버렸습니다.',
  noticeShort: '설비 편집본을 다시 세움',
  // 표 손잡이(draft_id 'd9')와 다른 그 탭 설비 편집본 번호 — Space 도면 답 meta.draftId 가 싣는 값.
  noticeId: 'space-draft-7',
}

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      if ((init?.method ?? 'GET') === 'POST' && path === '/equipment/drafts') return reply(OPENED)
      return reply({})
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('다시 세운 편집본 알림(EQ-05)', () => {
  it('설비 마스터 알림 id 는 Space 와 같다 — 같은 편집본을 Space 가 또 알려도 Alarm 줄 하나', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <Master data={undefined} onDirty={vi.fn<(dirty: boolean) => void>()} />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(alertsStore.getState().rows.some((row) => row.code === 'EQ-05')).toBe(true))
    expect(alertsStore.getState().seen[`id:${rebuiltNoticeId('space-draft-7')}`]).toBe('told')
    expect(alertsStore.getState().seen[`id:${rebuiltNoticeId('d9')}`]).toBeUndefined()
    // Space 가 같은 편집본의 알림을 그 탭 설비 편집본 번호(meta.draftId)로 다시 실어도 줄이 늘지 않는다.
    alertsStore
      .getState()
      .ingest([{ id: rebuiltNoticeId('space-draft-7'), code: 'EQ-05', kind: 'event', level: 'check', short: OPENED.noticeShort, full: OPENED.notice }], {
        title: 'Space 현황',
        href: 'space_status',
      })
    const rows = alertsStore.getState().rows.filter((row) => row.code === 'EQ-05')
    expect(rows.map((row) => row.n)).toEqual([1])
  })
})

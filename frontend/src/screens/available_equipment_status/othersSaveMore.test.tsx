// Purpose: 시험 — 남의 설비 저장 뒤 다시 여는 때를 편집본을 쓰는 조작 전부로(others-save (나) · 리드 L21 D3): 엑셀 · CSV 「편집본에 넣기」 는 넣지 않고 새 번호로 같은 입력의 미리보기를 새로 지어 「미리보기를 갱신했습니다」 를 한 번, 삭제 확정 · 모두 버리기 · 호기 상세의 다시 연 답도 다시 열기 창구를 따로 부르지 않고 알림 하나.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { screenValues } from '../../state/screenValues.ts'
import { DraftReopenedError, reopenedRefusal, send } from './api.ts'
import { ImportDialog } from './ImportDialog.tsx'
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

const NOTICE = '다른 사용자가 공통 대장 r5를 저장해, 이 화면에서 저장하지 않은 설비 편집(설비 마스터·Space 배치)을 버리고 최신 저장본으로 다시 열었습니다.'
const SHORT = '다른 사용자가 공통 대장 r5를 저장해 내 설비 편집을 버렸습니다'
const REFUSAL = '다른 사용자가 먼저 저장해 이번 제출은 반영하지 않았습니다. 최신 저장본으로 다시 열었으니 확인한 뒤 다시 고치세요.'
const REFRESHED = '입력 또는 편집본이 바뀌어 미리보기를 갱신했습니다. 변경 내용을 확인한 뒤 다시 넣으세요.'

const CONTEXT = {
  targets: ['설비 마스터'],
  layout: false,
  texts: { title: '엑셀·CSV로 한꺼번에', opening: '', applyLabel: '편집본에 넣기', lockedHelp: '먼저 미리보세요', layoutLabel: '', layoutHelp: '', csvLimitMb: 50, templateLabel: 'CSV 양식 다운로드' },
}

function review(token: string) {
  return {
    applied: false,
    review: { token, target: '설비 마스터', head: '바뀔 행 1', split: null, metrics: [], changes: { columns: ['설비명'], rows: [['DEMO-EQ-07']] }, notices: [] },
  }
}

let calls: { method: string; path: string; body: unknown }[] = []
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
      calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : null })
      if (method === 'POST' && path === '/equipment/drafts') return reply(opened('d1'))
      const key = `${method} ${path}`
      if (key in answers) return reply(answers[key])
      if (method === 'GET' && path.endsWith('/import')) return reply(CONTEXT)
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

const rows = (code: string) => alertsStore.getState().rows.filter((row) => row.code === code)
const errors = () => alertsStore.getState().rows.filter((row) => row.level === 'error')

describe('엑셀 · CSV 「편집본에 넣기」 — 남의 저장 뒤', () => {
  it('넣지 않고, 새 번호가 오면 같은 입력으로 미리보기를 새로 지어 「미리보기를 갱신했습니다」 를 한 번 알린다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const draw = (draftId: string) => (
      <QueryClientProvider client={client}>
        <ImportDialog open draftId={draftId} onClose={() => {}} onApplied={() => {}} />
      </QueryClientProvider>
    )
    answers['POST /equipment/drafts/d1/import/preview'] = review('t1')
    answers['POST /equipment/drafts/d1/import/apply'] = { draftReopened: opened('d2', { notice: NOTICE, noticeShort: SHORT, noticeId: 'sp-9' }), refusal: REFRESHED }
    answers['POST /equipment/drafts/d2/import/preview'] = review('t2')
    const view = render(draw('d1'))
    await waitFor(() => expect(count('GET', '/d1/import')).toBe(1))
    const area = view.container.querySelector('[data-key="equipment_import_clipboard_v1"] textarea') as HTMLTextAreaElement
    fireEvent.change(area, { target: { value: '설비명\tModel\nDEMO-EQ-07\tDEMO-MDL-1' } })
    fireEvent.click(view.container.querySelector('[data-key="equipment_import_preview_v1"]') as HTMLButtonElement)
    await waitFor(() => expect(view.container.querySelector('[data-testid="equipment_import_review"]')).not.toBeNull())
    fireEvent.click(view.container.querySelector('[data-key="equipment_import_apply_v1"]') as HTMLButtonElement)
    await waitFor(() => expect(count('POST', '/d1/import/apply')).toBe(1))
    await settle()
    // 넣지 않았다 — 오류 알림 없음 · 미리보기는 걷힘(새 번호가 오기 전).
    expect(errors()).toEqual([])
    expect(view.container.querySelector('[data-testid="equipment_import_review"]')).toBeNull()
    // 설비 마스터가 새 편집본을 들인 뒤(번호 d2) — 같은 입력으로 미리보기를 새로 짓는다.
    view.rerender(draw('d2'))
    await waitFor(() => expect(count('POST', '/d2/import/preview')).toBe(1))
    const again = calls.filter((call) => call.method === 'POST' && call.path.endsWith('/d2/import/preview'))[0]
    expect((again?.body as { text: string }).text).toBe('설비명\tModel\nDEMO-EQ-07\tDEMO-MDL-1')
    await waitFor(() => expect(view.container.querySelector('[data-testid="equipment_import_review"]')).not.toBeNull())
    expect(rows('FL-02').map((row) => row.short)).toEqual([REFRESHED])
    // 넣기는 다시 부르지 않았다(사용자가 새 미리보기를 보고 다시 누른다).
    expect(count('POST', '/import/apply')).toBe(1)
    view.rerender(draw('d2'))
    await settle()
    expect(rows('FL-02')).toHaveLength(1)
  })
})

describe('삭제 확정 · 모두 버리기 · 호기 상세 — 다시 연 편집본 답', () => {
  function mount() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    return render(
      <QueryClientProvider client={client}>
        <Master data={undefined} onDirty={vi.fn<(dirty: boolean) => void>()} />
      </QueryClientProvider>,
    )
  }

  it('삭제 확정 답은 지금 거절 글을 싣고, 설비 마스터가 다시 묻지 않고 들인다', async () => {
    mount()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(1))
    await settle()
    answers['POST /equipment/drafts/d1/tables/downtime/delete'] = { draftReopened: opened('d2', { notice: NOTICE, noticeShort: SHORT, noticeId: 'sp-3' }), refusal: REFUSAL }
    let caught: unknown = null
    await act(async () => {
      caught = await send('POST', '/equipment/drafts/d1/tables/downtime/delete', { keys: [] }).catch((error: unknown) => error)
    })
    await settle()
    expect(caught).toBeInstanceOf(DraftReopenedError)
    expect(reopenedRefusal(caught)).toBe(REFUSAL)
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(rows('EQ-05')).toHaveLength(1)
  })

  it('모두 버리기 · 호기 상세 답은 거절 글 없이 다시 연 편집본 — 다시 열기 창구를 부르지 않고 알림 하나', async () => {
    mount()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(1))
    await settle()
    const text = '다른 사용자가 공통 대장 r5를 저장해 최신 저장본으로 다시 열었습니다'
    answers['POST /equipment/drafts/d1/discard'] = { draftReopened: opened('d4', { result: { kind: 'info', text } }) }
    let caught: unknown = null
    await act(async () => {
      caught = await send('POST', '/equipment/drafts/d1/discard').catch((error: unknown) => error)
    })
    await settle()
    expect(reopenedRefusal(caught)).toBeNull()
    expect(alertsStore.getState().rows.filter((row) => row.short === text)).toHaveLength(1)
    answers['GET /equipment/drafts/d4/units/s:DEMO-EQ-07'] = { draftReopened: opened('d5', { notice: NOTICE, noticeShort: SHORT, noticeId: 'sp-4' }) }
    await act(async () => {
      caught = await send('GET', '/equipment/drafts/d4/units/s:DEMO-EQ-07').catch((error: unknown) => error)
    })
    await settle()
    expect(caught).toBeInstanceOf(DraftReopenedError)
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(rows('EQ-05')).toHaveLength(1)
    expect(errors()).toEqual([])
  })
})

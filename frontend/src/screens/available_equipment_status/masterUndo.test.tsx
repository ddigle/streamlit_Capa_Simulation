// Purpose: 시험 — 「한 단계 되돌리기」 가 같은 줄(queue)에서 옛 번호 답(200 draftMoved)을 받은 편집본을 만나 보내지 않고 그쳐도, 다시 연 표의 되돌리기가 선다(D1).
// 칸 op 답을 받기 전에 누른 되돌리기는 op 뒤에 줄을 선다 — op 답이 옛 번호 답이면 그 되돌리기는 보내지 않고 그친다. 그 이른 끝이 누름
// 표지를 풀지 않으면 같은 Master(같은 쌍을 다시 세움 — key 그대로)의 되돌리기가 화면 탭을 닫을 때까지 모두 버려진다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { Master } from './Master.tsx'

type Call = { method: string; path: string }

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function opened(id: string) {
  return {
    draft_id: id,
    rev: 1,
    base: `base-${id}`,
    session: {},
    grid: {
      base: `base-${id}`,
      columns: [],
      colSets: [],
      lockSets: {},
      lockReasons: {},
      rows: [],
      counts: { loaded: 0, total: 1, limit: 500 },
      newRowsLocked: false,
      deleteLock: null,
      scenario: { name: 'DEMO', official: true },
    },
    loader: {
      names: ['DEMO-EQ-01'],
      ids: {},
      processes: [],
      conditions: { columns: [], values: [], codes: [], widths: [] },
      loaded: [],
      loadedCount: 0,
      alertIds: [],
      total: 1,
      limit: 500,
      missing: [],
      firstData: false,
      newEnabled: true,
      newRowsLocked: false,
    },
    changes: {
      counts: { cells: 1, new: 0, deleted: 0, errors: 0 },
      errors: [],
      moreErrors: 0,
      units: [{ id: 's:DEMO-EQ-01', name: 'DEMO-EQ-01', lines: [['담당자', '', '', '담당Z']] }],
      moreLines: 0,
      others: '',
    },
    summary: { cells: 1, new: 0, deleted: 0, errors: 0, total: 1, undo: 1, overlay: 0 },
    notice: null,
  }
}

const STEP = {
  rev: 2,
  base: 'base-d2',
  rows: [],
  gone: [],
  order: [],
  moved: {},
  added: [],
  toast: null,
  toastAt: null,
  changes: opened('d2').changes,
  summary: opened('d2').summary,
}

let calls: Call[] = []
let opens = 0
let releaseOps: (() => void) | null = null

beforeEach(() => {
  calls = []
  opens = 0
  releaseOps = null
  writeScreenValue(SCREEN, 'master.side', '저장 전 변경')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      const method = init?.method ?? 'GET'
      calls.push({ method, path })
      if (method === 'POST' && path === '/equipment/drafts') {
        opens += 1
        return reply(opened(opens === 1 ? 'd1' : 'd2'))
      }
      if (path === '/equipment/drafts/d1/ops') {
        // 칸 op 답은 시험이 풀 때까지 기다린다 — 그 사이 누른 되돌리기가 같은 줄 뒤에 선다. 답은 옛 번호 답이다(남의 저장 뒤
        // 같은 쌍을 다른 요청이 먼저 다시 세움).
        await new Promise<void>((resolve) => {
          releaseOps = resolve
        })
        return reply({ draftMoved: true })
      }
      if (path.endsWith('/undo')) return reply(STEP)
      return reply({})
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function view() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Master data={undefined} onDirty={vi.fn<(dirty: boolean) => void>()} />
    </QueryClientProvider>,
  )
}

describe('되돌리기 — 줄에 선 채 옛 번호 편집본을 만남(D1)', () => {
  it('op 답(draftMoved)이 오기 전 누른 되돌리기는 보내지 않고, 다시 연 표에서 누른 되돌리기는 새 번호로 보낸다', async () => {
    view()
    const revert = await screen.findByText('이 호기 되돌리기')
    fireEvent.click(revert)
    await waitFor(() => expect(releaseOps).not.toBeNull())
    fireEvent.click(screen.getByTestId('equipment_master_undo_v1'))
    await act(async () => {
      releaseOps?.()
    })
    // 옛 번호 답 → 다시 열라는 신호 → 같은 Master 가 새 번호(d2)로 다시 연다.
    await waitFor(() => expect(opens).toBe(2))
    await act(async () => {})
    expect(calls.some((call) => call.path === '/equipment/drafts/d1/undo')).toBe(false)
    fireEvent.click(screen.getByTestId('equipment_master_undo_v1'))
    await waitFor(() => expect(calls.some((call) => call.method === 'POST' && call.path === '/equipment/drafts/d2/undo')).toBe(true))
  })
})

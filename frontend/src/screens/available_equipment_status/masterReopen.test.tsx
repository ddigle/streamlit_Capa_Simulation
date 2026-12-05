// Purpose: 시험 — 설비 마스터(Master 전체) 다시 열기 규칙: 처음 열기는 비가동 일정 표를 한 번 읽고, 다시 열어(옛 번호 답 DRAFT_MOVED_EVENT · 배치 판정이 바뀐 답 layoutMoved) 같은 편집본 번호 · 판이면 다시 읽지 않아 적용 전 편집이 남으며, 번호나 판이 다르면 다시 읽고, 설비 DB 를 못 읽은 답(unreadable)은 받지 않는다 — 같은 틀로 머리 표 고르기 곁 ⓘ 풍선이 마크다운인지도 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { DRAFT_MOVED_EVENT, SCREEN } from './api.ts'
import { Master } from './Master.tsx'

function reply(body: unknown): Response {
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function opened(draftId = 'd1', rev = 1, extra: Record<string, unknown> = {}) {
  return {
    draft_id: draftId,
    rev,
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

// 열기 답 차례(다 쓰면 끝 답을 되풀이) · 부른 창구 기록.
let opens: unknown[] = []
let calls: { method: string; path: string }[] = []
let undoReply: unknown = null

const count = (method: string, tail: string) => calls.filter((call) => call.method === method && call.path.endsWith(tail)).length

beforeEach(() => {
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  opens = [opened()]
  calls = []
  undoReply = null
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      calls.push({ method, path })
      if (method === 'POST' && path === '/equipment/drafts') {
        const next = opens.length > 1 ? opens.shift() : opens[0]
        return reply(next)
      }
      if (method === 'GET' && path.endsWith('/tables/downtime')) return reply({ table: DOWNTIME })
      if (method === 'POST' && path.endsWith('/undo')) return reply(undoReply)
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

/** 비가동 일정 표 첫 줄 상세사유에 적용 전 편집을 친다(지금 칸에서 오른쪽 5칸 — 「선택」 · 설비명 · 유형 · 시작 · 종료 다음). */
async function editReason(root: HTMLElement, text: string) {
  const input = root.querySelector('[data-testid="equipment_downtime_table"] textarea') as HTMLTextAreaElement
  for (let k = 0; k < 5; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
  fireEvent.input(input, { target: { value: text } })
  fireEvent.keyDown(input, { key: 'Enter' })
  await settle()
}

async function moved() {
  await act(async () => {
    window.dispatchEvent(new Event(DRAFT_MOVED_EVENT))
  })
  await settle()
}

describe('설비 마스터 다시 열기 규칙', () => {
  it('처음 열기는 비가동 일정 표를 한 번 읽고, 다시 연 답이 같은 번호 · 판이면 다시 읽지 않아 적용 전 편집이 남는다(R8)', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    expect(count('POST', '/equipment/drafts')).toBe(1)
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
    await editReason(view.container, '적용 전 사유')
    expect(view.getByText('적용 전 사유')).toBeTruthy()
    opens = [opened('d1', 1)]
    await moved()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(2))
    await settle()
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
    expect(view.getByText('적용 전 사유')).toBeTruthy()
  })

  it('다시 연 답의 판이 다르면(표 밖 — Space 이름 바꿈 · 버리기 · 다시 세움) 비가동 일정 표도 다시 읽는다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    await editReason(view.container, '버려질 사유')
    opens = [opened('d1', 2)]
    await moved()
    await waitFor(() => expect(count('GET', '/d1/tables/downtime')).toBe(2))
    await waitFor(() => expect(view.queryByText('버려질 사유')).toBeNull())
  })

  it('다시 연 답의 편집본 번호가 다르면(새 저장본에서 다시 섬) 새 번호로 비가동 일정 표를 읽는다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    opens = [opened('d2', 1)]
    await moved()
    await waitFor(() => expect(count('GET', '/d2/tables/downtime')).toBe(1))
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
  })

  it('설비 DB 를 못 읽은 답(unreadable)은 받지 않는다 — 판을 적지 않아 다음 같은 판 답도 다시 읽지 않는다', async () => {
    writeScreenValue(SCREEN, 'master.table', '비가동 일정')
    const view = mount()
    await view.findByText('DEMO-01')
    opens = [opened('d1', 5, { unreadable: true })]
    await moved()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(2))
    await settle()
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
    opens = [opened('d1', 1)]
    await moved()
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(3))
    await settle()
    expect(count('GET', '/d1/tables/downtime')).toBe(1)
  })

  it('「한 단계 되돌리기」 답이 배치 판정이 바뀌었다고 하면(layoutMoved) 편집본 전체를 다시 받는다', async () => {
    writeScreenValue(SCREEN, 'master.side', '저장 전 변경')
    const view = mount()
    const undo = await view.findByTestId('equipment_master_undo_v1')
    expect(count('POST', '/equipment/drafts')).toBe(1)
    undoReply = {
      rev: 2,
      base: 'base-d1',
      rows: [],
      gone: [],
      order: [],
      moved: {},
      inserted: [],
      added: [],
      toast: '되돌림: 메모1 고침',
      toastKind: 'success',
      dropped: 0,
      refused: 0,
      summary: opened().summary,
      changes: opened().changes,
      layoutMoved: true,
    }
    opens = [opened('d1', 2)]
    fireEvent.click(undo)
    await waitFor(() => expect(count('POST', '/d1/undo')).toBe(1))
    await waitFor(() => expect(count('POST', '/equipment/drafts')).toBe(2))
  })
})

describe('설비 마스터 머리 ⓘ 풍선', () => {
  it('표 고르기 곁 ⓘ 풍선은 마크다운으로 그린다(<p>) — 지금 st.caption("", help=head_help(...)) 의 Streamlit 풍선(b62c)', async () => {
    opens = [opened('d1', 1, { layout: { mode: 'official', headHelp: '표 — **설비 마스터** 를 고릅니다.', mark: null, lock: null } })]
    const view = mount()
    const head = await view.findByTestId('equipment_master_head_help')
    const button = head.querySelector('button') as HTMLButtonElement
    fireEvent.pointerEnter(button, { pointerType: 'mouse' })
    // ⓘ 곁 풍선만 본다 — 표 부품 잠긴 단추 풍선(GridTip .eqm-tip)은 늘 role="tooltip" 으로 서 있고 CSS 로만 숨는다.
    const tip = await waitFor(
      () => {
        const shown = [...head.querySelectorAll<HTMLElement>('[role="tooltip"]')].find((node) => !node.hidden)
        expect(shown).toBeTruthy()
        return shown as HTMLElement
      },
      { timeout: 3000 },
    )
    expect(tip.querySelector('p')?.textContent).toBe('표 — 설비 마스터 를 고릅니다.')
    expect(tip.querySelector('strong')?.textContent).toBe('설비 마스터')
  })
})

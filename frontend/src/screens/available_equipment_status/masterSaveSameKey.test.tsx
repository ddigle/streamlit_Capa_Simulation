// Purpose: 시험 — 설비 마스터 「저장 전 변경」 「리비전 저장」 의 답이 끊긴 뒤 같은 내용(편집본 번호 · 판 · 변경 메모 · 저장자)으로 다시 누르면 같은 겹침 막는 열쇠로 보내 첫 저장의 답(다시 연 편집본 · 새 리비전)을 받고 탭이 그 리비전으로 옮긴다. 내용이 바뀌었거나 서버가 답한 뒤에는 새 열쇠다.
// 가짜 서버는 설비 저장 창구의 같은 요청 거름(api/write_gate — 같은 경로 · 열쇠의 쓴 답을 남김)과 그 탭 설비 편집본 하나(저장하면 닫고 새
// 번호로 다시 엶 — 옛 번호는 404)를 흉내 낸다. 「끊김」 은 서버가 쓴 뒤 답만 브라우저에 오지 않은 것이다(fetch 감싸개가 내는 LostAnswerError).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LostAnswerError } from '../../api/lostAnswer.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { DRAFT_MOVED_EVENT, SCREEN } from './api.ts'
import { Master } from './Master.tsx'

const PAIR = { scenario: 'demo-ops', revision: 'demo-ops-r2' }
const NEXT = 'demo-ops-r3'
const GONE = '그 편집본을 찾지 못했습니다.'
const NOTHING = '고친 것이 없습니다.'

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(status === 200 ? { data, alerts: [], versions: {} } : data), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function opened(draftId: string, rev = 1) {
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
    changes: { counts: { cells: 1, new: 0, deleted: 0, errors: 0 }, errors: [], moreErrors: 0, units: [], moreLines: 0, others: '' },
    summary: { cells: 1, new: 0, deleted: 0, errors: 0, total: 1, undo: 0, overlay: 0 },
  }
}

/** 그 탭 설비 편집본 하나 · (경로, 열쇠) → 쓴 답 장부. `cut` 이면 서버는 처리하고 답만 끊긴다. `nothing` 이면 「고친 것이 없습니다」
 *  (쓰지 않았지만 거절 칸이 없는 답 — 서버가 열쇠에 남긴다). */
class FakeServer {
  live = 'd1'
  rev = 1
  opens = 0
  revisions = 0
  cut = false
  nothing = false
  keys: string[] = []
  bodies: unknown[] = []
  written = new Map<string, unknown>()

  save(draftId: string, key: string, body: unknown): [number, unknown] {
    this.keys.push(key)
    this.bodies.push(body)
    const slot = `${draftId}|${key}`
    const held = this.written.get(slot)
    if (held) return [200, held]
    if (draftId !== this.live) return [404, { error: 'draft_not_found', message: GONE }]
    if (this.nothing) {
      const answer = { saved: false, kind: 'info', message: NOTHING }
      this.written.set(slot, answer)
      return [200, answer]
    }
    this.revisions += 1
    this.live = `d${1 + this.revisions}`
    this.rev = 1
    const done = {
      saved: true,
      message: `설비 데이터를 저장했습니다 — r${2 + this.revisions}`,
      draft: opened(this.live),
      follow: { scenario_id: PAIR.scenario, schedule_revision_id: NEXT },
    }
    this.written.set(slot, done)
    return [200, done]
  }
}

let server: FakeServer

beforeEach(() => {
  server = new FakeServer()
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
  appStore.setState({ equipment: { ...PAIR }, editsGen: 0, loads: 0 })
  writeScreenValue(SCREEN, 'master.side', '저장 전 변경')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      const path = String(input).replace('/api/v1', '').split('?')[0] ?? ''
      if (method === 'POST' && path === '/equipment/drafts') {
        server.opens += 1
        return envelope(opened(server.live, server.rev))
      }
      const saving = /^\/equipment\/drafts\/([^/]+)\/save$/.exec(path)
      if (method === 'POST' && saving) {
        const key = new Headers(init?.headers).get('Idempotency-Key') ?? ''
        const [status, data] = server.save(saving[1] ?? '', key, JSON.parse(String(init?.body ?? '{}')))
        if (server.cut) {
          server.cut = false
          throw new LostAnswerError(0, 'DEMO 답 끊김')
        }
        return envelope(data, status)
      }
      return envelope({})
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

async function pressSave(view: ReturnType<typeof mount>, times: number) {
  const button = await view.findByTestId('equipment_master_save')
  await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false))
  await act(async () => fireEvent.click(button))
  await waitFor(() => expect(server.keys).toHaveLength(times))
  await waitFor(() => expect((view.getByTestId('equipment_master_save') as HTMLButtonElement).disabled).toBe(false))
}

const texts = () => alertsStore.getState().rows.map((row) => row.full ?? row.short)

describe('설비 마스터 「리비전 저장」 — 답이 끊긴 뒤 다시 누름', () => {
  it('같은 내용이면 같은 열쇠로 보내 첫 저장의 답을 받고 탭이 새 리비전으로 옮긴다(한 번만 저장)', async () => {
    const view = mount()
    server.cut = true
    await pressSave(view, 1)
    expect(server.revisions).toBe(1)
    expect(appStore.getState().equipment).toEqual(PAIR)
    await pressSave(view, 2)
    expect(server.keys[1]).toBe(server.keys[0])
    expect(server.revisions).toBe(1)
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: PAIR.scenario, revision: NEXT }))
    expect(texts()).not.toContain(GONE)
  })

  it('변경 메모를 바꾸면 새 열쇠 — 첫 저장이 편집본을 닫았으면 404 이고 탭은 그대로', async () => {
    const view = mount()
    server.cut = true
    await pressSave(view, 1)
    fireEvent.change(view.getByTestId('equipment_master_note'), { target: { value: 'DEMO 메모' } })
    await pressSave(view, 2)
    expect(server.keys[1]).not.toBe(server.keys[0])
    expect(server.bodies[1]).toMatchObject({ note: 'DEMO 메모' })
    expect(server.revisions).toBe(1)
    await waitFor(() => expect(texts()).toContain(GONE))
    expect(appStore.getState().equipment).toEqual(PAIR)
  })

  it('편집본 판이 바뀌었으면(그 사이 다시 연 편집본) 같은 메모여도 새 열쇠다', async () => {
    server.nothing = true
    const view = mount()
    server.cut = true
    await pressSave(view, 1)
    server.rev = 2
    await act(async () => {
      window.dispatchEvent(new Event(DRAFT_MOVED_EVENT))
    })
    await waitFor(() => expect(server.opens).toBe(2))
    await pressSave(view, 2)
    expect(server.keys[1]).not.toBe(server.keys[0])
  })

  it('서버가 답한 뒤에는 같은 내용이어도 새 열쇠다', async () => {
    server.nothing = true
    const view = mount()
    await pressSave(view, 1)
    await waitFor(() => expect(texts()).toContain(NOTHING))
    await pressSave(view, 2)
    expect(server.keys[1]).not.toBe(server.keys[0])
  })
})

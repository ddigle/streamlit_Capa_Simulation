// Purpose: 시험 — 생산 계획을 먼저 연 탭에서 다른 화면(기준 정보)이 같은 편집본에 적용(또는 적용 되돌리기)해 판이 올라도, 생산 계획 「변경사항 적용」 이 화면이 다시 보일 때 · 거절을 받은 뒤 새 판으로 선다.
// 가짜 서버가 탭 편집본 하나(판 epoch)를 들고, 다른 화면 적용은 판을 올리고 응답 머리 표지(X-Capa-Draft)를 단다. 적용을 되돌려 편집본이 리비전과
// 같아지면 판은 오르고 표지는 「-」 다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity, type ReactElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { OpSender } from '../../grid/index.ts'
import { appStore } from '../../state/app.ts'
import { draftStore, draftTicket, noteDraftHeader } from '../../state/draftSource.ts'
import { writeScreenValue } from '../../state/screenValues.ts'

vi.mock('../../grid/view/EditGrid.tsx', () => ({
  EditGrid: (props: { sender: OpSender }) => (
    <button
      type="button"
      data-testid="edit-grid"
      aria-label="칸 하나 고치기"
      onClick={() => props.sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [[2]] }, [])}
    />
  ),
}))

const { default: LoadConversion } = await import('./index.tsx')

const PERIOD: [number, number] = [202701, 202712]
const COUNTS = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }
const TEXTS = {
  title: '생산 계획',
  tabs: [
    ['', '환산'],
    ['', 'PKG PLAN'],
    ['', '수율'],
  ],
  apply: { label: '변경사항 적용' },
  paste: { label: '붙여넣기' },
  virtual: { label: '가상 제품' },
  discard: { label: '편집 취소' },
  more: { help: '', icon: 'more_horiz' },
  applyHelp: {},
  discardHelp: {},
  errors: '{n}',
}

/** 탭 편집본 하나와 그 위 PKG PLAN 표 초안만 흉내 낸 서버. */
class FakeServer {
  epoch = 0
  rev = 0
  applies: number[] = []
  opens = 0
  /** 편집본이 리비전과 같은가(적용한 편집 없음 — 처음 · 적용 되돌리기 뒤). */
  pristine = true

  /** 다른 화면(기준 정보)의 적용 — 같은 편집본의 판이 오른다. */
  otherScreenApplied(): void {
    this.epoch += 1
    this.pristine = false
  }

  /** 다른 화면의 적용 되돌리기 — 판이 오르고 편집본이 리비전과 같아진다(표지 「-」). */
  otherScreenUndid(): void {
    this.epoch += 1
    this.pristine = true
  }

  mark(): string {
    return this.pristine ? '-' : `e1.${this.epoch}.r3`
  }

  private summary(): Record<string, unknown> {
    return {
      ws: 'e1',
      epoch: this.epoch,
      content_token: `t${this.epoch}`,
      revision_id: 'r3',
      revision_no: 3,
      scenario_id: 's1',
      scenario_name: '데모',
      unsaved: !this.pristine,
      staged: false,
      virtual_products: 0,
      pending: [],
      pending_cells: {},
    }
  }

  private grid(): Record<string, unknown> {
    return {
      draft_id: 'g1',
      rev: this.rev,
      gen: 'g',
      applied: 0,
      draft: { cells: [], bad: [] },
      counts: COUNTS,
      period: PERIOD,
      revision_id: 'r3',
      table: 'RQ_PKG_PLAN',
      stamp: 'same-shape',
      shell: { table: 'RQ_PKG_PLAN', title: 'PKG PLAN', keyCols: [{ name: '제품' }], valueCols: ['202701'], fmt: { kind: 'sig', digits: 6 }, rows: 1, keys: ['A'], keyText: [['A']], values: [[1]] },
    }
  }

  answer(method: string, path: string, body: Record<string, unknown>): [number, unknown] {
    if (method === 'POST' && path === '/plan/workspaces') return [200, { ...this.summary(), texts: TEXTS }]
    if (method === 'POST' && path === '/plan/workspaces/e1/grids/pkg') {
      this.opens += 1
      return [200, { ws: this.summary(), grid: this.grid() }]
    }
    if (method === 'POST' && path === '/grid-drafts/g1/ops') {
      this.rev += 1
      const sent = body.ops as { seq: number }[]
      return [200, { acks: { [String(body.mount)]: sent.at(-1)!.seq }, rev: this.rev, gen: 'g', patch: [], full: null, counts: { ...COUNTS, cells: 1 }, toasts: [] }]
    }
    if (method === 'POST' && path === '/plan/workspaces/e1/grids/pkg/apply') {
      if (body.expected_epoch !== this.epoch) {
        this.applies.push(409)
        return [409, { error: 'stale_ws', message: '다른 곳에서 이 편집본이 바뀌었습니다 — 표를 다시 받은 뒤 누르세요.' }]
      }
      this.applies.push(200)
      this.epoch += 1
      this.pristine = false
      return [200, { ws: this.summary(), grid: this.grid(), notice: { text: '적용했습니다.', kind: 'success', icon: null } }]
    }
    if (path === '/plan/workspaces/e1/uncounted-demand') return [200, { alerts: [] }]
    return [200, { blocks: {}, meta: {} }]
  }
}

let server: FakeServer
let client: QueryClient

beforeEach(() => {
  server = new FakeServer()
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const url = new URL(input, 'http://capa.test')
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {}
    const [status, data] = server.answer(init?.method ?? 'GET', url.pathname.replace('/api/v1', ''), body)
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': server.mark(), 'Content-Type': 'application/json' }
    return new Response(JSON.stringify(status === 200 ? { data, alerts: [], versions: {} } : data), { status, headers })
  })
  draftStore.setState({ mark: null, seq: 0, held: null })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, loads: 0 })
  writeScreenValue('load_conversion', 'tab', 'plan')
  writeScreenValue('load_conversion', 'mounted', ['plan'])
})

afterEach(() => {
  cleanup()
  client.clear()
  vi.unstubAllGlobals()
})

function screen(mode: 'visible' | 'hidden'): ReactElement {
  return (
    <QueryClientProvider client={client}>
      <Activity mode={mode}>
        <LoadConversion />
      </Activity>
    </QueryClientProvider>
  )
}

/** 한 칸을 고치고 「변경사항 적용」 을 누른다 — 그 누름이 받은 답(상태). */
async function editAndApply(view: ReturnType<typeof render>): Promise<number> {
  const before = server.applies.length
  await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
  await act(async () => fireEvent.click(document.querySelector<HTMLButtonElement>('[data-key=apply_pkg_plan_changes]')!))
  await waitFor(() => expect(server.applies.length).toBe(before + 1))
  return server.applies.at(-1)!
}

describe('다른 화면이 편집본 판을 올린 뒤 생산 계획 「변경사항 적용」', () => {
  it('다른 화면에 다녀오면(다시 보임) 새 판을 받아 첫 누름에 선다', async () => {
    const view = render(screen('visible'))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    view.rerender(screen('hidden'))
    // 기준 정보 화면의 적용 — 판이 오르고, 그 응답 머리가 표지를 단다.
    server.otherScreenApplied()
    noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
    view.rerender(screen('visible'))
    await waitFor(() => expect(document.querySelector('[data-key=pkg_plan_scope]')?.getAttribute('aria-busy') ?? null).toBeNull())
    expect(await editAndApply(view)).toBe(200)
  })

  it('다른 화면이 적용을 되돌려 표지가 「-」 가 돼도 다시 보일 때 새 판을 받아 첫 누름에 선다', async () => {
    server.otherScreenApplied()
    noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
    const view = render(screen('visible'))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    view.rerender(screen('hidden'))
    server.otherScreenUndid()
    noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
    expect(draftStore.getState().mark).toBeNull()
    view.rerender(screen('visible'))
    await waitFor(() => expect(document.querySelector('[data-key=pkg_plan_scope]')?.getAttribute('aria-busy') ?? null).toBeNull())
    expect(await editAndApply(view)).toBe(200)
  })

  it('리비전 그대로 연 생산 계획을 숨긴 사이 다른 화면이 적용하고 되돌려도(표지 「-」) 다시 보일 때 새 판을 받아 첫 누름에 선다', async () => {
    const view = render(screen('visible'))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    view.rerender(screen('hidden'))
    server.otherScreenApplied()
    noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
    server.otherScreenUndid()
    noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
    expect(draftStore.getState().mark).toBeNull()
    view.rerender(screen('visible'))
    await waitFor(() => expect(document.querySelector('[data-key=pkg_plan_scope]')?.getAttribute('aria-busy') ?? null).toBeNull())
    expect(await editAndApply(view)).toBe(200)
  })

  it('표지 없이 판이 올라 거절을 받으면 판을 새로 받아 다시 누름에 선다', async () => {
    const view = render(screen('visible'))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    server.otherScreenApplied()
    const opened = server.opens
    expect(await editAndApply(view)).toBe(409)
    await waitFor(() => expect(server.opens).toBeGreaterThan(opened))
    await waitFor(() => expect(document.querySelector('[data-key=pkg_plan_scope]')?.getAttribute('aria-busy') ?? null).toBeNull())
    expect(await editAndApply(view)).toBe(200)
  })
})

// Purpose: 시험 — 칸 고침 요청이 서버에 닿기 전에 같은 리비전을 다시 불러오면, 불러오기가 그 고침이 닿기를 기다린 뒤 판정해 확인 없이는 서지 않는다(표에 안 보이는 편집이 서버에 남지 않게). 기다리는 동안 누른 자리를 걷으면(팝업 닫음 · 칸 숨음) 그만둔다.
// 가짜 서버는 칸 고침(op)의 답을 시험이 풀 때까지 붙든다. 서버가 그 고침을 받으면 「적용 전 편집」 이 생기고, 확인 없는 불러오기를 거절한다(api/scenario_mgmt
// activation_route — unsaved_edits).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { OpSender } from '../grid/index.ts'
import { loadRevision } from '../screens/scenario_management/common.ts'
import { appStore } from '../state/app.ts'

vi.mock('../grid/view/EditGrid.tsx', () => ({
  EditGrid: (props: { sender: OpSender }) => (
    <button
      type="button"
      data-testid="edit-grid"
      aria-label="칸 하나 고치기"
      onClick={() => props.sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [[2]] }, [])}
    />
  ),
}))

const { default: ReferenceData } = await import('../screens/reference_data/index.tsx')
const { ConditionPopups } = await import('./ConditionPopups.tsx')

const PERIOD: [number, number] = [202701, 202712]
const COUNTS = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }
const REFUSAL = '저장하지 않은 편집이 있습니다 — 「변경을 버리고 불러오기」를 체크해야 불러옵니다.'

/** 기준 정보 편집 표 하나 · 그 위 적용 전 편집 수 · 불러오기 확인 창구만 흉내 낸 서버. 칸 고침 답은 `release()` 까지 붙든다. */
class FakeServer {
  drafts = 0
  /** 서버가 받은 적용 전 칸 수. */
  pending = 0
  discards = 0
  activations: { discard: boolean; status: number; pendingSeen: number }[] = []
  private held: (() => void)[] = []

  release(): void {
    for (const go of this.held.splice(0)) go()
  }

  holding(): number {
    return this.held.length
  }

  async answer(method: string, url: URL, body: Record<string, unknown>): Promise<[number, unknown]> {
    const path = url.pathname.replace('/api/v1', '')
    if (path === '/views/reference-data/RQ_UPEH') {
      const table = { name: 'RQ_UPEH', title: 'UPEH', editorKey: 'capa_upeh_editor', dims: ['공정'], months: ['202701'], rows: 1, cells: 1, cardColumns: [], process: null, scope: null, renamed: false, valueHelp: null, texts: {}, cap: { cells: 9, bytes: 9, rows: 9, over: false } }
      return [200, { blocks: {}, meta: {}, table, step: null, edit: { edit_id: 'e1', content_token: 'pristine-r3', epoch: 0, changed: [] } }]
    }
    if (method === 'POST' && path === '/reference-data/grids') {
      this.drafts += 1
      return [200, { draft_id: 'g1', rev: 0, gen: 'g', applied: 0, draft: { cells: [], bad: [] }, counts: { ...COUNTS, cells: this.pending }, period: PERIOD, revision_id: 'r3', edit_id: 'e1', content_token: 'pristine-r3', shell: { table: 'RQ_UPEH', title: 'UPEH', keyCols: [{ name: '공정' }], valueCols: ['202701'], fmt: { kind: 'sig', digits: 6 }, rows: 1, keys: ['A'], keyText: [['A']], values: [[1]] } }]
    }
    if (method === 'POST' && path === '/grid-drafts/g1/ops') {
      await new Promise<void>((go) => this.held.push(go))
      this.pending += 1
      const sent = body.ops as { seq: number }[]
      return [200, { acks: { [String(body.mount)]: sent.at(-1)!.seq }, rev: this.pending, gen: 'g', patch: [], full: null, counts: { ...COUNTS, cells: this.pending }, toasts: [] }]
    }
    if (path === '/scenario-edits/state') {
      return [200, { unsaved: false, pending: this.pending ? [`기준 정보 · UPEH ${this.pending}칸`] : [], can_save: false, texts: { modes: ['불러오기', '새 리비전 저장'], discard: '변경을 버리고 불러오기', discard_lock: '체크하세요', pending_notice: '' } }]
    }
    if (method === 'POST' && path === '/scenario-edits/discard') {
      this.discards += 1
      this.pending = 0
      return [200, { discarded: true }]
    }
    if (path === '/scenario-mgmt/activation') {
      const discard = url.searchParams.get('discard') === '1'
      const refused = this.pending > 0 && !discard
      this.activations.push({ discard, status: refused ? 409 : 200, pendingSeen: this.pending })
      if (refused) return [409, { error: 'unsaved_edits', message: REFUSAL }]
      return [200, { scenario_id: 's1', revision_id: url.searchParams.get('revision'), period: PERIOD, notices: [] }]
    }
    if (path === '/shell/scenario-picker') {
      return [200, { title: '시나리오·리비전', mode: '', head: null, head_empty: '', empty: null, scenarios: [{ id: 's1', label: '데모' }], picked: 's1', revisions: [{ id: 'r3', label: 'r3', caption: '' }], seed: 'r3', no_revisions: null, texts: { load: '불러오기' } }]
    }
    return [200, {}]
  }
}

let server: FakeServer
let client: QueryClient

function show(screen: ReactElement) {
  return render(<QueryClientProvider client={client}>{screen}</QueryClientProvider>)
}

beforeEach(() => {
  server = new FakeServer()
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const [status, data] = await server.answer(init?.method ?? 'GET', new URL(input, 'http://capa.test'), init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {})
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': '-', 'Content-Type': 'application/json' }
    return new Response(JSON.stringify(status === 200 ? { data, alerts: [], versions: {} } : data), { status, headers })
  })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, loads: 0 })
})

afterEach(() => {
  server.release()
  cleanup()
  client.clear()
  vi.unstubAllGlobals()
})

const loadButton = () => document.querySelector<HTMLButtonElement>('[data-key=sidebar_load_revision]')
const discardBox = () => document.querySelector('[data-key=sidebar_discard_unsaved_changes]')

describe('칸 고침이 서버에 닿기 전에 누른 불러오기', () => {
  it('사이드바 팝업 — 고침이 닿기를 기다린 뒤 확인을 묻고, 확인하면 버리고 불러온다', async () => {
    const view = show(
      <>
        <ReferenceData />
        <ConditionPopups open="scenario" activeScreen="reference_data" onClose={() => {}} onGo={() => {}} />
      </>,
    )
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await waitFor(() => expect(loadButton()?.disabled).toBe(false))
    // 서버는 아직 그 고침을 모른다 — 팝업은 확인 칸 없이 「불러오기」 를 연다.
    await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
    await waitFor(() => expect(server.holding()).toBe(1))
    expect(discardBox()).toBeNull()

    await act(async () => fireEvent.click(loadButton()!))
    // 닿기 전에는 불러오기 확인을 묻지 않는다.
    expect(server.activations).toEqual([])
    await act(async () => server.release())
    // 닿은 뒤 묻고 — 서버가 그 고침을 버릴 편집으로 보아 거절한다. 리비전은 그대로, 표도 다시 열지 않는다.
    await waitFor(() => expect(server.activations).toEqual([{ discard: false, status: 409, pendingSeen: 1 }]))
    await waitFor(() => expect(document.body.textContent).toContain(REFUSAL))
    expect(appStore.getState().loads).toBe(0)
    expect(server.drafts).toBe(1)
    // 편집 상태를 다시 받아 확인 칸이 선다 — 체크하고 누르면 버리고 불러온다.
    await waitFor(() => expect(discardBox()).not.toBeNull())
    await act(async () => fireEvent.click(discardBox()!.querySelector('input')!))
    await act(async () => fireEvent.click(loadButton()!))
    await waitFor(() => expect(appStore.getState().loads).toBe(1))
    expect(server.activations.at(-1)).toEqual({ discard: true, status: 200, pendingSeen: 1 })
  })

  it('시나리오 관리 「불러오기」 도 고침이 닿은 뒤 판정해 거절 글을 돌려준다', async () => {
    const view = show(<ReferenceData />)
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
    await waitFor(() => expect(server.holding()).toBe(1))
    let failed: string | null | undefined
    const done = loadRevision(client, 's1', 'r3').then((text) => {
      failed = text
    })
    await act(async () => {
      for (let k = 0; k < 10; k += 1) await Promise.resolve()
    })
    expect(server.activations).toEqual([])
    await act(async () => server.release())
    await act(async () => done)
    expect(failed).toBe(REFUSAL)
    expect(appStore.getState().loads).toBe(0)
  })

  it('기다리다 팝업을 닫으면 그 「변경을 버리고 불러오기」 는 서지 않는다 — 닫은 뒤 고친 칸이 남는다', async () => {
    server.pending = 1
    const popup = (open: 'scenario' | null) => (
      <QueryClientProvider client={client}>
        <ReferenceData />
        <ConditionPopups open={open} activeScreen="reference_data" onClose={() => {}} onGo={() => {}} />
      </QueryClientProvider>
    )
    const view = render(popup('scenario'))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await waitFor(() => expect(discardBox()).not.toBeNull())
    await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
    await waitFor(() => expect(server.holding()).toBe(1))
    await act(async () => fireEvent.click(discardBox()!.querySelector('input')!))
    await act(async () => fireEvent.click(loadButton()!))
    // 기다리다 팝업을 닫고 칸을 하나 더 고친다(같은 보내기 장치 — 앞 요청의 답 뒤에 간다).
    view.rerender(popup(null))
    await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
    await act(async () => server.release())
    await waitFor(() => expect(server.holding()).toBe(1))
    await act(async () => server.release())
    await waitFor(() => expect(server.pending).toBe(3))
    await act(async () => {
      for (let k = 0; k < 10; k += 1) await Promise.resolve()
    })
    expect(server.activations).toEqual([])
    expect(server.discards).toBe(0)
    expect(appStore.getState().loads).toBe(0)
  })

  it('시나리오 관리 「불러오기」 도 기다리는 동안 그 칸이 숨으면 묻지도 버리지도 않는다', async () => {
    server.pending = 1
    const view = show(<ReferenceData />)
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
    await waitFor(() => expect(server.holding()).toBe(1))
    let shown = true
    const done = loadRevision(client, 's1', 'r3', true, () => shown)
    shown = false
    await act(async () => server.release())
    expect(await done).toBeNull()
    expect(server.activations).toEqual([])
    expect(server.discards).toBe(0)
    expect(appStore.getState().loads).toBe(0)
  })
})

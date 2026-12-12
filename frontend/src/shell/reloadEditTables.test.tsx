// Purpose: 시험 — 시나리오를 다시 불러오거나(서버에 버릴 편집이 없어 확인 없이 불러온 때도) 「편집 되돌리기」 로 편집본을 버리면 이미 열린 편집 표(기준 정보 · 생산 계획)가 새 편집본 번호로 서고 바로 고쳐진다.
// 서버가 다시 서면 화면이 쥔 번호를 모른다(404 draft_not_found). 가짜 서버가 편집본 장부를 들고, restart() 가 그 장부만 비운다 — 브라우저
// 상태는 그대로다(열린 탭).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { activateLoaded } from '../api/scenarioEdits.ts'
import type { OpSender } from '../grid/index.ts'
import { loadRevision } from '../screens/scenario_management/common.ts'
import { appStore } from '../state/app.ts'
import { localEditsStore } from '../state/localEdits.ts'
import { writeScreenValue } from '../state/screenValues.ts'

// 편집 표 바닥은 칸 하나를 고치는 단추로 — 보내기 장치(OpSender) · 표 저장소는 진짜다.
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
const { default: LoadConversion } = await import('../screens/load_conversion/index.tsx')
const { ConditionPopups } = await import('./ConditionPopups.tsx')

const PERIOD: [number, number] = [202701, 202712]
const COUNTS = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }

/** 탭마다 하나인 편집본 · 그 위 표 초안 장부(api/scenario_edits · grid_drafts)만 흉내 낸 서버. */
class FakeServer {
  made = 0
  edit: { id: string; revision: string } | null = null
  drafts = new Set<string>()
  /** 서버가 받은 칸 고침 — 편집본 번호. */
  written: string[] = []
  refused: string[] = []
  posts: string[] = []
  /** 그 탭 시나리오 편집본에 저장하지 않은 편집이 있다(팝업 「편집 되돌리기」 가 선다). */
  unsaved = false

  restart(): void {
    this.edit = null
    this.drafts.clear()
  }

  private open(revision: string): string {
    if (this.edit?.revision !== revision) {
      this.restart()
      this.made += 1
      this.edit = { id: `e${this.made}`, revision }
    }
    return this.edit!.id
  }

  private draft(table: string): Record<string, unknown> {
    const id = `${this.edit!.id}-${table}`
    this.drafts.add(id)
    return {
      draft_id: id,
      rev: 0,
      gen: 'g',
      applied: 0,
      draft: { cells: [], bad: [] },
      counts: COUNTS,
      period: PERIOD,
      revision_id: this.edit!.revision,
      edit_id: this.edit!.id,
      content_token: `pristine-${this.edit!.revision}`,
      shell: { table, title: table, keyCols: [{ name: '공정' }], valueCols: ['202701'], fmt: { kind: 'sig', digits: 6 }, rows: 1, keys: ['A'], keyText: [['A']], values: [[1]] },
    }
  }

  private workspace(): Record<string, unknown> {
    const edit = this.edit!
    return {
      ws: edit.id,
      epoch: 0,
      content_token: `pristine-${edit.revision}`,
      revision_id: edit.revision,
      revision_no: 3,
      scenario_id: 's1',
      scenario_name: '데모',
      unsaved: false,
      staged: false,
      virtual_products: 0,
      pending: [],
      pending_cells: {},
    }
  }

  answer(method: string, url: URL, body: Record<string, unknown>): [number, unknown] {
    const path = url.pathname.replace('/api/v1', '')
    const lost: [number, unknown] = [404, { error: 'draft_not_found', message: '그 편집본을 찾지 못했습니다.' }]
    if (method === 'POST') this.posts.push(path)
    const source = String(body.source ?? url.searchParams.get('source') ?? '').replace('revision:', '')
    if (path === '/views/reference-data/RQ_UPEH') {
      const id = this.open(source)
      const table = { name: 'RQ_UPEH', title: 'UPEH', editorKey: 'capa_upeh_editor', dims: ['공정'], months: ['202701'], rows: 1, cells: 1, cardColumns: [], process: null, scope: null, renamed: false, valueHelp: null, texts: {}, cap: { cells: 9, bytes: 9, rows: 9, over: false } }
      return [200, { blocks: {}, meta: {}, table, step: null, edit: { edit_id: id, content_token: `pristine-${source}`, epoch: 0, changed: [] } }]
    }
    if (path === '/reference-data/grids') {
      this.open(source)
      return [200, this.draft('RQ_UPEH')]
    }
    if (path === '/plan/workspaces') {
      this.open(source)
      const label = { label: '단추' }
      return [200, { ...this.workspace(), texts: { title: '생산 계획', tabs: [['', '환산'], ['', 'PKG PLAN'], ['', '수율']], apply: label, paste: label, virtual: label, discard: label, more: { help: '', icon: 'more_horiz' }, applyHelp: {}, discardHelp: {}, errors: '{n}' } }]
    }
    const plan = /^\/plan\/workspaces\/([^/]+)\/grids\/pkg$/.exec(path)
    if (plan) return plan[1] === this.edit?.id ? [200, { ws: this.workspace(), grid: { ...this.draft('RQ_PKG_PLAN'), table: 'RQ_PKG_PLAN' } }] : lost
    const ops = /^\/grid-drafts\/([^/]+)\/ops$/.exec(path)
    if (ops) {
      const id = ops[1]!
      if (!this.drafts.has(id)) {
        this.refused.push(id)
        return lost
      }
      this.written.push(id)
      const sent = body.ops as { seq: number }[]
      return [200, { acks: { [String(body.mount)]: sent.at(-1)!.seq }, rev: 1, gen: 'g', patch: [], full: null, counts: { ...COUNTS, cells: 1 }, toasts: [] }]
    }
    if (path === '/scenario-mgmt/activation') {
      return [200, { scenario_id: 's1', revision_id: url.searchParams.get('revision'), period: PERIOD, notices: [] }]
    }
    if (path === '/scenario-edits/state') {
      return [200, { unsaved: this.unsaved, pending: [], can_save: false, texts: { modes: ['불러오기', '새 리비전 저장'], reset: '편집 되돌리기', reset_help: '', reset_done: '' } }]
    }
    if (path === '/scenario-edits/discard') {
      this.restart()
      this.unsaved = false
      return [200, { discarded: true }]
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
    const [status, data] = server.answer(init?.method ?? 'GET', new URL(input, 'http://capa.test'), init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {})
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': '-', 'Content-Type': 'application/json' }
    return new Response(JSON.stringify(status === 200 ? { data, alerts: [], versions: {} } : data), { status, headers })
  })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, bookGen: 0, loads: 0 })
  writeScreenValue('load_conversion', 'tab', 'plan')
  writeScreenValue('load_conversion', 'mounted', ['plan'])
})

afterEach(() => {
  cleanup()
  client.clear()
  localEditsStore.setState({ edits: {} })
  vi.unstubAllGlobals()
})

/** 연 표에 한 칸을 고쳐 그 고침이 서버에 닿았는지(받은 · 거절한 편집본 번호). */
async function editCell(view: ReturnType<typeof show>): Promise<void> {
  const before = server.written.length + server.refused.length
  await act(async () => fireEvent.click(view.getByTestId('edit-grid')))
  await waitFor(() => expect(server.written.length + server.refused.length).toBe(before + 1))
}

describe.each([
  ['기준 정보', <ReferenceData key="r" />, 'RQ_UPEH'],
  ['생산 계획', <LoadConversion key="p" />, 'RQ_PKG_PLAN'],
] as const)('서버가 다시 선 뒤 열린 %s 편집 표', (_name, screen, table) => {
  it('같은 리비전 · 조회기간을 확인 없이 다시 불러와도 새 편집본으로 서고 바로 고쳐진다', async () => {
    const view = show(screen)
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await editCell(view)
    expect(server.written).toEqual([`e1-${table}`])

    server.restart()
    await editCell(view)
    expect(server.refused).toEqual([`e1-${table}`])

    await act(async () => {
      expect(await loadRevision(client, 's1', 'r3')).toBeNull()
    })
    await waitFor(() => expect(server.drafts.has(`e2-${table}`)).toBe(true))
    await waitFor(() => expect(view.queryByTestId('edit-grid')?.closest('[inert]') ?? null).toBeNull())
    await editCell(view)
    expect(server.written.at(-1)).toBe(`e2-${table}`)
    expect(server.refused).toHaveLength(1)
    // 서버에 버릴 편집이 없었다 — 버리기는 부르지 않는다.
    expect(server.posts).not.toContain('/scenario-edits/discard')
  })

  it('사이드바 팝업 「불러오기」 도 같다', async () => {
    const view = show(
      <>
        {screen}
        <ConditionPopups open="scenario" activeScreen="home" onClose={() => {}} onGo={() => {}} />
      </>,
    )
    await waitFor(() => expect(server.drafts.has(`e1-${table}`)).toBe(true))
    const load = () => document.querySelector<HTMLButtonElement>('[data-key=sidebar_load_revision]')
    await waitFor(() => expect(load()?.disabled).toBe(false))
    server.restart()
    await act(async () => fireEvent.click(load()!))
    await waitFor(() => expect(server.drafts.has(`e2-${table}`)).toBe(true))
    expect(appStore.getState().loads).toBe(1)
    await waitFor(() => expect(view.queryByTestId('edit-grid')?.closest('[inert]') ?? null).toBeNull())
    await editCell(view)
    expect(server.written).toEqual([`e2-${table}`])
    expect(server.refused).toEqual([])
  })
})

describe('시나리오 편집본만 버리는 길', () => {
  it('「편집 되돌리기」 — 불러오기 없이도 열린 기준 정보 편집 표가 새 편집본으로 서고 바로 고쳐진다(설비 편집 세대는 올리지 않음)', async () => {
    server.unsaved = true
    const view = show(
      <>
        <ReferenceData />
        <ConditionPopups open="scenario" activeScreen="reference_data" onClose={() => {}} onGo={() => {}} />
      </>,
    )
    await waitFor(() => expect(server.drafts.has('e1-RQ_UPEH')).toBe(true))
    const reset = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('[data-key=sidebar_reset_active_scenario]')
      expect(found).not.toBeNull()
      return found!
    })
    await act(async () => fireEvent.click(reset))
    await waitFor(() => expect(server.drafts.has('e2-RQ_UPEH')).toBe(true))
    expect(appStore.getState()).toMatchObject({ loads: 0, editsGen: 0 })
    await waitFor(() => expect(view.queryByTestId('edit-grid')?.closest('[inert]') ?? null).toBeNull())
    await editCell(view)
    expect(server.written).toEqual(['e2-RQ_UPEH'])
    expect(server.refused).toEqual([])
  })

  it('시나리오 관리 「불러오기」(버림 확인)도 설비 편집 세대를 올리지 않아 가용설비 현황의 적용 전 편집이 남는다', async () => {
    server.unsaved = true
    const edit = { page: '가용설비 현황', names: ['기존 보유대수'], top: '적용 전' }
    localEditsStore.getState().set('available_equipment_status', edit)
    await act(async () => {
      expect(await loadRevision(client, 's1', 'r3', true)).toBeNull()
    })
    expect(server.posts).toContain('/scenario-edits/discard')
    expect(appStore.getState()).toMatchObject({ loads: 1, editsGen: 0, bookGen: 1 })
    expect(localEditsStore.getState().edits.available_equipment_status).toEqual(edit)
  })
})

describe('불러온 리비전으로 서기', () => {
  it('다른 리비전을 보는 사이 서버가 닫은 편집본 번호를 되살려 쓰지 않는다(생산 계획 — 서버 재시작 없이)', async () => {
    const view = show(<LoadConversion />)
    await waitFor(() => expect(server.drafts.has('e1-RQ_PKG_PLAN')).toBe(true))
    await act(async () => activateLoaded(client, { revision_id: 'r1', period: PERIOD }))
    await waitFor(() => expect(server.drafts.has('e2-RQ_PKG_PLAN')).toBe(true))
    await act(async () => activateLoaded(client, { revision_id: 'r3', period: PERIOD }))
    await waitFor(() => expect(server.drafts.has('e3-RQ_PKG_PLAN')).toBe(true))
    await waitFor(() => expect(view.queryByTestId('edit-grid')).not.toBeNull())
    await editCell(view)
    expect(server.written).toEqual(['e3-RQ_PKG_PLAN'])
  })

  it('설비 화면의 적용 전 편집은 건드리지 않는다(설비 편집 세대를 올리지 않음)', () => {
    const edit = { page: '가용설비 현황', names: ['비가동 일정'], top: '적용 전' }
    localEditsStore.getState().set('available_equipment_status', edit)
    activateLoaded(client, { revision_id: 'r3', period: PERIOD })
    expect(appStore.getState()).toMatchObject({ loads: 1, editsGen: 0 })
    expect(localEditsStore.getState().edits.available_equipment_status).toEqual(edit)
  })

  it('이미 있는 리비전을 불러오는 길은 모두 이 길로 선다 — activate 를 바로 부르는 곳은 새 시나리오를 만든 복제 · 등록뿐이다', async () => {
    const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
      readFileSync(path: string, encoding: 'utf8'): string
      readdirSync(path: string, options: { recursive: true }): string[]
    }
    const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
    const src = here.slice(0, here.lastIndexOf('/shell/'))
    const direct = fs
      .readdirSync(src, { recursive: true })
      .map((name) => String(name).replace(/\\/g, '/'))
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name))
      .filter((name) => /\.activate\(/.test(fs.readFileSync(`${src}/${name}`, 'utf8')))
      .sort()
    expect(direct).toEqual(['api/scenarioEdits.ts', 'screens/scenario_management/ClonePanel.tsx', 'screens/scenario_management/RegisterTab.tsx'])
  })
})

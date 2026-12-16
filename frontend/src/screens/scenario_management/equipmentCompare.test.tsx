// Purpose: 시험 — 설비 시나리오 「견주기」 칸이 접힌 동안 부르지 않고, 펴면 위에서 고른 리비전을 기준으로 서버가 고른 견줄 쪽 · 요약 · 표 셋을 보이며, 고른 값 · 조회기간을 싣고, 엑셀 주소가 보이는 두 리비전 그대로인지 본다.
// 기준이 사라진 때(남이 보관 · 제 손으로 보관) 목록을 다시 받고 사라진 기준으로 부르지 않는지도 본다.
// 견줄 수 없을 때 · 다른 것이 없을 때 · 내려받기 등급 밖의 꼴도 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EquipmentCompare as Compared } from '../../api/equipmentCompare.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { EquipmentCompare } from './EquipmentCompare.tsx'
import { EquipmentTab } from './EquipmentTab.tsx'

const BASE = { scenario: 'demo-ops', revision: 'ops-r2' }
const calls: string[] = []
let answer: (query: URLSearchParams) => Compared

const cell = (text: string) => ({ value: text, text })
const table = (rows: string[][]) => ({
  columns: ['설비명', '차이'].map((name) => ({ name, label: name, kind: 'text', align: 'left' as const })),
  rows: rows.map((row) => row.map(cell)),
  height: 'content' as const,
})

function compared(extra: Partial<Compared> = {}): Compared {
  return {
    base: 'DEMO 운영 일정 r2 · 공식 v1',
    empty: null,
    texts: { base: '기준', scenario: '견줄 설비 시나리오', revision: '견줄 리비전', file: '엑셀로 받기' },
    scenarios: [
      { id: 'demo-ops', name: 'DEMO 운영 일정' },
      { id: 'demo-plan', name: 'DEMO 셋업' },
    ],
    revisions: [
      { id: 'plan-r4', label: 'r4' },
      { id: 'plan-r3', label: 'r3' },
    ],
    picked: { scenario: 'demo-plan', revision: 'plan-r4' },
    summary: '날짜가 다른 호기 1대 · 한쪽에만 있는 호기 0대 · 가용이 다른 공정·달 1칸',
    marks: [],
    tables: [
      { key: 'changes', label: '호기별 날짜 차이', empty: '날짜가 다른 호기가 없습니다.', table: table([['EQ-1', '44일 늦음']]) },
      { key: 'one_sided', label: '한쪽에만 있는 호기', empty: '한쪽에만 있는 호기가 없습니다.', table: table([]) },
      { key: 'availability', label: '공정×월 가용 차이', empty: '가용이 다른 공정·달이 없습니다.', table: table([['DEMO_TCB', '−1.50']]) },
    ],
    file: '설비_시나리오_견주기.xlsx',
    ...extra,
  }
}

async function open() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const panel = (base: typeof BASE, newest = true) => (
    <QueryClientProvider client={client}>
      <EquipmentCompare base={base} newest={newest} active version={0} onGone={vi.fn<() => void>()} />
    </QueryClientProvider>
  )
  const view = render(panel(BASE))
  const head = view.getByRole('button', { name: /견주기/ })
  expect(calls).toEqual([])
  await act(async () => fireEvent.click(head))
  return { ...view, rebase: (base: typeof BASE, newest?: boolean) => act(async () => view.rerender(panel(base, newest))) }
}

const asked = (index: number) => new URLSearchParams((calls[index] ?? '').split('?')[1])

beforeEach(() => {
  calls.length = 0
  answer = () => compared()
  appStore.setState({ revision: 'cap-r9', period: [202701, 202712] })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      calls.push(String(input))
      return new Response(JSON.stringify({ data: answer(asked(calls.length - 1)), alerts: [], versions: {} }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      })
    }),
  )
})

afterEach(() => {
  cleanup()
  screenValues.setState({ values: {} })
  vi.unstubAllGlobals()
})

describe('설비 시나리오 견주기 칸', () => {
  it('펴면 위에서 고른 리비전을 기준으로, 견줄 쪽은 서버 기본으로 부른다', async () => {
    const view = await open()
    await waitFor(() => expect(view.getByText('44일 늦음')).toBeTruthy())
    expect(calls).toHaveLength(1)
    expect(Object.fromEntries(asked(0))).toEqual({ source: 'revision:cap-r9', from: '202701', to: '202712', a: 'demo-ops:ops-r2' })
    expect(view.getByText('DEMO 운영 일정 r2 · 공식 v1')).toBeTruthy()
    expect((view.getByLabelText('견줄 설비 시나리오') as HTMLSelectElement).value).toBe('demo-plan')
    expect((view.getByLabelText('견줄 리비전') as HTMLSelectElement).value).toBe('plan-r4')
  })

  it('리비전을 고르면 그 리비전으로, 시나리오를 바꾸면 리비전을 비워 부른다', async () => {
    const view = await open()
    await waitFor(() => expect(view.getByLabelText('견줄 리비전')).toBeTruthy())
    await act(async () => fireEvent.change(view.getByLabelText('견줄 리비전'), { target: { value: 'plan-r3' } }))
    await waitFor(() => expect(asked(1).get('b')).toBe('demo-plan:plan-r3'))
    await act(async () => fireEvent.change(view.getByLabelText('견줄 설비 시나리오'), { target: { value: 'demo-ops' } }))
    await waitFor(() => expect(asked(2).get('b')).toBe('demo-ops:'))
  })

  it('최신으로 골라 둔 시나리오가 기준이 되면 고른 것 없이 부르고, 그 기준에서 다시 고른 것은 그대로 부른다', async () => {
    const PLAN = { scenario: 'demo-plan', revision: 'plan-r4' }
    answer = (query) => compared({ picked: { scenario: query.get('b')?.split(':')[0] ?? 'demo-ops', revision: 'r' } })
    const view = await open()
    const scenario = () => view.getByLabelText('견줄 설비 시나리오') as HTMLSelectElement
    const last = () => ['a', 'b'].map((name) => asked(calls.length - 1).get(name))
    await waitFor(() => expect(scenario().value).toBe('demo-ops'))
    await act(async () => fireEvent.change(scenario(), { target: { value: 'demo-plan' } }))
    await waitFor(() => expect(last()).toEqual(['demo-ops:ops-r2', 'demo-plan:']))
    await view.rebase(PLAN)
    await waitFor(() => expect(last()).toEqual(['demo-plan:plan-r4', null]))
    // 그 시나리오의 앞 리비전이 기준이면 골라 둔 최신이 기준이 아니다 — 그대로 견준다.
    await view.rebase({ scenario: 'demo-plan', revision: 'plan-r3' }, false)
    await waitFor(() => expect(last()).toEqual(['demo-plan:plan-r3', 'demo-plan:']))
    // 기준을 되돌리면 골라 둔 것이 그대로 있다.
    await view.rebase(BASE)
    await waitFor(() => expect(scenario().value).toBe('demo-plan'))
    await view.rebase(PLAN)
    await waitFor(() => expect(scenario().value).toBe('demo-ops'))
    // 같은 시나리오의 두 리비전을 견주려고 다시 고른 것이다.
    await act(async () => fireEvent.change(scenario(), { target: { value: 'demo-plan' } }))
    await waitFor(() => expect(last()).toEqual(['demo-plan:plan-r4', 'demo-plan:']))
  })

  it('표는 탭으로 하나씩 보이고, 다른 것이 없는 표는 한 줄이다', async () => {
    const view = await open()
    await waitFor(() => expect(view.getAllByRole('tab').map((tab) => tab.textContent)).toEqual(['호기별 날짜 차이', '한쪽에만 있는 호기', '공정×월 가용 차이']))
    await act(async () => fireEvent.click(view.getByRole('tab', { name: '한쪽에만 있는 호기' })))
    expect(view.getByText('한쪽에만 있는 호기가 없습니다.')).toBeTruthy()
    expect(view.container.querySelector('table')).toBeNull()
    await act(async () => fireEvent.click(view.getByRole('tab', { name: '공정×월 가용 차이' })))
    expect(view.getByText('−1.50')).toBeTruthy()
    expect(calls).toHaveLength(1)
  })

  it('엑셀은 보이는 두 리비전 그대로 받고, 내려받기 등급 밖이면 단추가 없다', async () => {
    const view = await open()
    const saved: string[] = []
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(this.download)
    })
    await waitFor(() => expect(view.getByRole('button', { name: /엑셀로 받기/ })).toBeTruthy())
    await act(async () => fireEvent.click(view.getByRole('button', { name: /엑셀로 받기/ })))
    await waitFor(() => expect(saved).toEqual(['설비_시나리오_견주기.xlsx']))
    click.mockRestore()
    expect(calls.at(-1)).toMatch(/^\/api\/v1\/equipment-scenarios\/compare\.xlsx\?/)
    const query = asked(calls.length - 1)
    expect([query.get('a'), query.get('b'), query.get('from')]).toEqual(['demo-ops:ops-r2', 'demo-plan:plan-r4', '202701'])
    cleanup()
    screenValues.setState({ values: {} })
    calls.length = 0
    answer = () => compared({ file: null })
    const below = await open()
    await waitFor(() => expect(below.getByText('44일 늦음')).toBeTruthy())
    expect(below.queryByRole('button', { name: /엑셀로 받기/ })).toBeNull()
  })

  it('지금 대장과 합쳐지지 않으면 표 대신 까닭을 적고 고르기는 남는다', async () => {
    const { tables: _tables, summary: _summary, ...rest } = compared({ error: '견줄 수 없습니다: 까닭', file: null })
    answer = () => rest
    const view = await open()
    await waitFor(() => expect(view.getByRole('alert').textContent).toContain('견줄 수 없습니다: 까닭'))
    expect(view.queryAllByRole('tab')).toEqual([])
    expect(view.getByLabelText('견줄 리비전')).toBeTruthy()
  })

  it('견줄 리비전이 없으면 한 줄만, 셈에 들지 못한 것이 있으면 표지가 선다', async () => {
    answer = () => ({ base: 'DEMO 운영 일정 r1', empty: '견줄 다른 리비전이 없습니다.', texts: compared().texts })
    const view = await open()
    await waitFor(() => expect(view.getByText('견줄 다른 리비전이 없습니다.')).toBeTruthy())
    expect(view.container.querySelector('select')).toBeNull()
    cleanup()
    screenValues.setState({ values: {} })
    calls.length = 0
    answer = () => compared({ marks: [{ text: 'Cut-off 없는 공정 1개', help: 'DEMO_X' }] })
    const marked = await open()
    await waitFor(() => expect(marked.getByText('Cut-off 없는 공정 1개')).toBeTruthy())
  })
})

describe('설비 시나리오 탭 안의 견주기 칸', () => {
  const VIEW = 'scenario_management@설비 시나리오'
  const listed = {
    blocks: { [`${VIEW}/scenarios`]: table([]), [`${VIEW}/revisions`]: table([]) },
    scenarios: [{ id: 'demo-ops', name: 'DEMO 운영 일정' }],
    picked: 'demo-ops',
    revisions: [
      { id: 'ops-r2', label: 'r2', no: 2 },
      { id: 'ops-r1', label: 'r1', no: 1 },
    ],
    revision_default: 'ops-r2',
    texts: {},
  }

  const compares = () => calls.filter((url) => url.includes('/equipment-scenarios/compare?'))

  /** 탭을 세운다 — `list` 는 고른 시나리오(없으면 null)의 탭 값. */
  async function openTab(list: (scenario: string | null) => object, compare: () => Compared = compared) {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input)
        calls.push(url)
        const query = new URLSearchParams(url.split('?')[1])
        const data = url.includes('/views/scenario-management/equipment') ? list(query.get('scenario')) : url.includes('/equipment-scenarios/compare?') ? compare() : {}
        return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        })
      }),
    )
    const view = render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <EquipmentTab active />
      </QueryClientProvider>,
    )
    const select = (key: string) =>
      waitFor(() => {
        const found = view.container.querySelector<HTMLSelectElement>(`[data-key=${key}] select`)
        expect(found).not.toBeNull()
        return found!
      })
    const picker = await select('equipment_scenario_manage_revision')
    return { select, picker, panel: view.container.querySelector('[data-key=equipment_scenario_compare]')! }
  }

  it('「리비전」 고르기 아래에 서고, 거기서 고른 리비전이 기준이다', async () => {
    const { picker, panel } = await openTab(() => listed)
    expect(picker.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(compares()).toEqual([])
    await act(async () => fireEvent.click(panel.querySelector('button')!))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r2'))
    await act(async () => fireEvent.change(picker, { target: { value: 'ops-r1' } }))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r1'))
  })

  const PLAN = { picked: 'demo-plan', revisions: [{ id: 'plan-r4', label: 'r4', no: 4 }], revision_default: 'plan-r4' }
  const GONE = '그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요.'

  /** 「DEMO 셋업」 을 고르고 견주기를 편 탭 — `world.gone` 을 켜면 그 시나리오가 목록에서 빠지고 그 기준의 견주기 · 엑셀이 404 다. */
  async function openGone(world: { gone: boolean }) {
    const both = [...listed.scenarios, { id: 'demo-plan', name: 'DEMO 셋업' }]
    alertsStore.setState({ rows: [], toasts: [], seen: {}, live: {} })
    appStore.setState({ equipment: { scenario: 'demo-ops', revision: 'ops-r2' }, editsGen: 0 })
    const tab = await openTab((scenario) => (world.gone ? listed : { ...listed, scenarios: both, ...(scenario === 'demo-plan' ? PLAN : {}) }))
    const plain = globalThis.fetch
    const archive = { kind: 'ready', confirm: 'DEMO 보관합니다', button: '보관 실행', help: '', help_locked: '' }
    const reply = (data: unknown, status = 200, extra: object = {}) =>
      new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input)
        if (url.includes('/equipment-scenarios/archived')) {
          const scenario = new URLSearchParams(url.split('?')[1]).get('scenario')
          return reply({ can_change: true, scenario, archive, box: null, texts: {} })
        }
        if (init?.method === 'POST' && url.endsWith('/equipment-scenarios/archive')) {
          world.gone = true
          const follow = { scenario_id: 'demo-ops', schedule_revision_id: 'ops-r2' }
          return reply({ notices: [{ kind: 'success', text: 'DEMO 보관했습니다' }], follow, pick_revision: null })
        }
        if (world.gone && url.includes('/equipment-scenarios/compare') && url.includes('a=demo-plan')) {
          calls.push(url)
          return reply(null, 404, { error: 'no_scenario', message: GONE })
        }
        return plain(input, init)
      }),
    )
    await act(async () => fireEvent.change(await tab.select('equipment_scenario_manage_scenario'), { target: { value: 'demo-plan' } }))
    await act(async () => fireEvent.click(tab.panel.querySelector('button')!))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-plan%3Aplan-r4'))
    const base = () => document.querySelector<HTMLSelectElement>('[data-key=equipment_scenario_manage_scenario] select')!
    return { ...tab, base }
  }

  it('견주던 기준을 남이 보관했으면 엑셀이 실패한 까닭을 알리고, 목록을 다시 받아 남은 시나리오로 선다', async () => {
    const world = { gone: false }
    const { base } = await openGone(world)
    const file = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('button[data-key=equipment_scenario_compare_file]')
      expect(found).not.toBeNull()
      return found!
    })
    world.gone = true
    await act(async () => fireEvent.click(file))
    await waitFor(() => expect(alertsStore.getState().rows.map((row) => row.full)).toContain(GONE))
    await waitFor(() => expect([...base().options].map((item) => item.value)).toEqual(['demo-ops']))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r2'))
  })

  it('견주기가 사라진 기준을 만나면 목록을 한 번 다시 받는다', async () => {
    const world = { gone: false }
    const { base, select } = await openGone(world)
    world.gone = true
    const lists = () => calls.filter((url) => url.includes('/views/scenario-management/equipment')).length
    const before = lists()
    await act(async () => fireEvent.change(await select('equipment_scenario_compare_revision'), { target: { value: 'plan-r3' } }))
    await waitFor(() => expect([...base().options].map((item) => item.value)).toEqual(['demo-ops']))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r2'))
    expect(lists()).toBe(before + 1)
  })

  it('견주기를 편 채 그 기준을 보관하면 사라진 기준으로 다시 부르지 않는다', async () => {
    const world = { gone: false }
    const { base } = await openGone(world)
    const before = calls.filter((url) => url.includes('a=demo-plan')).length
    const opener = await waitFor(() => {
      const found = document.querySelector<HTMLButtonElement>('[data-key=equipment_scenario_manage_archive_popover] > button')
      expect(found).not.toBeNull()
      return found!
    })
    await act(async () => fireEvent.click(opener))
    await act(async () => fireEvent.click(document.querySelector('[data-key=equipment_scenario_manage_archive_popover] input[type=checkbox]')!))
    await act(async () => fireEvent.click(document.querySelector('button[data-key=equipment_scenario_manage_archive]')!))
    await waitFor(() => expect([...base().options].map((item) => item.value)).toEqual(['demo-ops']))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r2'))
    expect(calls.filter((url) => url.includes('a=demo-plan'))).toHaveLength(before)
  })

  it('견줄 쪽으로 골라 둔 시나리오의 최신이 기준이 된 동안에만 고른 것을 싣지 않는다', async () => {
    const scenarios = [...listed.scenarios, { id: 'demo-plan', name: 'DEMO 셋업' }]
    const plan = { picked: 'demo-plan', revisions: [{ id: 'plan-r4', label: 'r4', no: 4 }, { id: 'plan-r3', label: 'r3', no: 3 }], revision_default: 'plan-r4' }
    const { select, panel } = await openTab(
      (scenario) => ({ ...listed, scenarios, ...(scenario === 'demo-plan' ? plan : {}) }),
      () => compared({ picked: { scenario: 'demo-ops', revision: 'ops-r1' } }),
    )
    await act(async () => fireEvent.click(panel.querySelector('button')!))
    const other = await select('equipment_scenario_compare_scenario')
    await act(async () => fireEvent.change(other, { target: { value: 'demo-plan' } }))
    await waitFor(() => expect(compares().at(-1)).toContain('b=demo-plan%3A'))
    const base = await select('equipment_scenario_manage_scenario')
    await act(async () => fireEvent.change(base, { target: { value: 'demo-plan' } }))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-plan%3Aplan-r4'))
    expect(compares().at(-1)).not.toContain('b=')
    await act(async () => fireEvent.change(await select('equipment_scenario_manage_revision'), { target: { value: 'plan-r3' } }))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-plan%3Aplan-r3&b=demo-plan%3A'))
  })
})

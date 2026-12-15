// Purpose: 시험 — 설비 시나리오 「견주기」 칸이 접힌 동안 부르지 않고, 펴면 위에서 고른 리비전을 기준으로 서버가 고른 견줄 쪽 · 요약 · 표 셋을 보이며, 고른 값 · 조회기간을 싣고, 엑셀 주소가 보이는 두 리비전 그대로인지 본다.
// 견줄 수 없을 때 · 다른 것이 없을 때 · 내려받기 등급 밖의 꼴도 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EquipmentCompare as Compared } from '../../api/equipmentCompare.ts'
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
  const view = render(
    <QueryClientProvider client={client}>
      <EquipmentCompare base={BASE} active version={0} />
    </QueryClientProvider>,
  )
  const head = view.getByRole('button', { name: /견주기/ })
  expect(calls).toEqual([])
  await act(async () => fireEvent.click(head))
  return view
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
    await waitFor(() => expect(view.getByRole('link', { name: /엑셀로 받기/ })).toBeTruthy())
    const link = view.getByRole('link', { name: /엑셀로 받기/ }) as HTMLAnchorElement
    expect(link.getAttribute('href')).toMatch(/^\/api\/v1\/equipment-scenarios\/compare\.xlsx\?/)
    const query = new URLSearchParams((link.getAttribute('href') ?? '').split('?')[1])
    expect([query.get('a'), query.get('b'), query.get('from')]).toEqual(['demo-ops:ops-r2', 'demo-plan:plan-r4', '202701'])
    expect(link.getAttribute('download')).toBe('설비_시나리오_견주기.xlsx')
    cleanup()
    screenValues.setState({ values: {} })
    calls.length = 0
    answer = () => compared({ file: null })
    const below = await open()
    await waitFor(() => expect(below.getByText('44일 늦음')).toBeTruthy())
    expect(below.queryByRole('link', { name: /엑셀로 받기/ })).toBeNull()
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

  it('「리비전」 고르기 아래에 서고, 거기서 고른 리비전이 기준이다', async () => {
    const compares = () => calls.filter((url) => url.includes('/equipment-scenarios/compare?'))
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input)
        calls.push(url)
        const data = url.includes('/views/scenario-management/equipment') ? listed : url.includes('/equipment-scenarios/compare?') ? compared() : {}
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
    const picker = await waitFor(() => {
      const found = view.container.querySelector<HTMLSelectElement>('[data-key=equipment_scenario_manage_revision] select')
      expect(found).not.toBeNull()
      return found!
    })
    const panel = view.container.querySelector('[data-key=equipment_scenario_compare]')!
    expect(picker.compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(compares()).toEqual([])
    await act(async () => fireEvent.click(panel.querySelector('button')!))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r2'))
    await act(async () => fireEvent.change(picker, { target: { value: 'ops-r1' } }))
    await waitFor(() => expect(compares().at(-1)).toContain('a=demo-ops%3Aops-r1'))
  })
})

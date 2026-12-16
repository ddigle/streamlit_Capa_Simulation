// Purpose: 시험 — 일정 없음 호기: 표 · 상세 · 변경 칸의 표지, 고른 줄 띠와 호기 상세의 「이 시나리오에 넣기」, 불러오기 줄 「일정 없음 n대」, 낡은 세션 잠금.
// 무엇을 복사하고 무엇이 잠기는지는 서버가 정한다(tests/test_equipment_scenario_include.py) — 여기서는 받은 표지대로 그리고 고른 줄만 보내는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Loader, type LoadBody } from './Loader.tsx'
import { MasterChanges } from './MasterChanges.tsx'
import { MasterGrid } from './MasterGrid.tsx'
import type { ChangesPayload, DetailPayload, GridPayload, LoaderPayload, MasterRow } from './masterTypes.ts'
import { UnitDetail } from './UnitDetail.tsx'

type Ops = Record<string, unknown>[]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '반입일정', kind: 'date', scope: 'scenario', width: 'date', help: '시나리오' },
  ],
  colSets: [['basic', '일정', '일정', [1]]],
  lockSets: { stale: [1] },
  lockReasons: {},
  rows: [],
  counts: { loaded: 3, total: 3, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '셋업 실무', official: false },
}
const ROWS: MasterRow[] = [
  { id: 's:DEMO-A', values: ['DEMO-A', '2027-03-02'] },
  { id: 's:DEMO-B', values: ['DEMO-B', ''], schedule: 'none' },
  { id: 's:DEMO-C', values: ['DEMO-C', ''], schedule: 'included' },
]

function showGrid(over: { grid?: Partial<GridPayload>; readOnly?: boolean; rows?: MasterRow[] } = {}) {
  const onOps = vi.fn<(ops: Ops) => void>()
  render(
    <MasterGrid
      grid={{ ...GRID, ...over.grid }}
      rows={over.rows ?? ROWS}
      onOps={onOps}
      readOnly={over.readOnly ?? false}
      openId={null}
      onOpen={vi.fn<(id: string) => void>()}
      onUnload={vi.fn<(ids: string[]) => void>()}
      onRefuse={vi.fn<(text: string) => void>()}
      orderGen={0}
    />,
  )
  return onOps
}

const pick = (name: string) => fireEvent.click(screen.getByRole('checkbox', { name: `${name} 고르기` }))
const tagOf = (id: string) => document.querySelector<HTMLElement>(`tr[data-row='${id}'] .eqm-tag`)

describe('설비 마스터 표 — 일정 없음', () => {
  it('일정 없음 줄과 넣은 줄에만 표지가 선다', () => {
    showGrid()
    expect(tagOf('s:DEMO-A')).toBeNull()
    expect([tagOf('s:DEMO-B')?.dataset.tag, tagOf('s:DEMO-C')?.textContent]).toEqual(['unscheduled', '넣음'])
    // 이름 칸 표지는 그림뿐이라 말은 풍선과 표 아래 범례가 맡는다.
    expect(screen.getByRole('button', { name: 'DEMO-B 상세 열기' }).title).toContain('일정이 없는 호기')
    expect(screen.getByTestId('equipment_grid_unscheduled_legend').textContent).toContain('일정 없음')
  })

  it('일정 없음 줄이 없으면 범례도 그대로다', () => {
    showGrid({ rows: ROWS.slice(0, 1) })
    expect(screen.queryByTestId('equipment_grid_unscheduled_legend')).toBeNull()
  })

  it('고른 줄에 일정 없음이 있을 때만 띠에 단추가 서고, 그 줄만 보낸다', () => {
    const onOps = showGrid()
    pick('DEMO-A')
    expect(screen.queryByTestId('equipment_grid_include')).toBeNull()
    pick('DEMO-B')
    pick('DEMO-C')
    const button = screen.getByTestId('equipment_grid_include')
    expect(button.textContent).toBe('이 시나리오에 넣기 (1대)')
    fireEvent.click(button)
    expect(onOps).toHaveBeenCalledWith([{ op: 'include', ids: ['s:DEMO-B'] }])
  })

  it('넣은 뒤에도 단추는 잠긴 채 그 자리에 남아, 이어진 누름이 「지우기」 로 가지 않는다', () => {
    showGrid()
    pick('DEMO-B')
    const before = screen.getByTestId('equipment_grid_include')
    const places = () => [...screen.getByTestId('equipment_grid_selection').querySelectorAll('button')].map((item) => item.textContent)
    const order = places()
    cleanup()
    // 답이 와 고른 줄이 「넣음」 이 된 띠.
    const onOps = showGrid({ rows: ROWS.map((row) => (row.id === 's:DEMO-B' ? { ...row, schedule: 'included' as const } : row)) })
    pick('DEMO-B')
    const after = screen.getByTestId<HTMLButtonElement>('equipment_grid_include')
    expect(places()).toEqual(order)
    expect([after.disabled, after.textContent]).toEqual([true, before.textContent])
    expect(after.title).toContain('저장하면')
    fireEvent.click(after)
    expect(onOps).not.toHaveBeenCalled()
  })

  it('낡은 세션이면 그 까닭으로 잠그고, 열람 등급에는 서지 않는다', () => {
    showGrid({ grid: { lockReasons: { stale: 'DEMO 더 새 리비전' } } })
    pick('DEMO-B')
    expect(screen.getByTestId<HTMLButtonElement>('equipment_grid_include').disabled).toBe(true)
    expect(screen.getByTestId('equipment_grid_include').title).toBe('DEMO 더 새 리비전')
    cleanup()
    showGrid({ readOnly: true })
    pick('DEMO-B')
    expect(screen.queryByTestId('equipment_grid_include')).toBeNull()
  })
})

describe('호기 상세 · 저장 전 변경', () => {
  function showDetail(include: { done: boolean; tip: string; lock: string | null }, readOnly: string | null = null) {
    const unit: DetailPayload['unit'] = {
      id: 's:DEMO-B',
      values: ['DEMO-B', ''],
      meta: '',
      downtime: [],
      deletable: true,
      deleteLock: null,
      schedule: include.done ? 'included' : 'none',
      include,
    }
    const data: DetailPayload = {
      base: 'b#1',
      columns: GRID.columns,
      groups: [['schedule', '일정', 'scenario', '', [1]]],
      lockSets: {},
      lockReasons: {},
      sharedCols: [],
      unit,
      newRowsLocked: false,
      readOnly,
      rev: 1,
    }
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })),
    )
    const onOps = vi.fn<(ops: Ops) => void>()
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <UnitDetail draftId="d1" rev={1} rowId="s:DEMO-B" onOps={onOps} onCopy={vi.fn<(id: string) => void>()} onGoto={vi.fn<(unit: string) => void>()} />
      </QueryClientProvider>,
    )
    return onOps
  }

  it('일정 묶음 끝의 단추가 그 호기 하나를 넣고, 풍선은 무엇이 들어가는지 말한다', async () => {
    const onOps = showDetail({ done: false, tip: 'DEMO 공식 일정을 복사', lock: null })
    const button = await screen.findByTestId('equipment_detail_include')
    expect(button.title).toBe('DEMO 공식 일정을 복사')
    expect(document.querySelector('.eqm-side-head .eqm-tag')?.textContent).toBe('일정 없음')
    fireEvent.click(button)
    expect(onOps).toHaveBeenCalledWith([{ op: 'include', ids: ['s:DEMO-B'] }])
  })

  it('이미 넣었거나 열람 등급이면 단추가 없고, 낡은 세션이면 까닭으로 잠근다', async () => {
    showDetail({ done: true, tip: '', lock: null })
    await screen.findByTestId('equipment_detail')
    expect(screen.queryByTestId('equipment_detail_include')).toBeNull()
    expect(document.querySelector('.eqm-side-head .eqm-tag')?.textContent).toBe('넣음')
    cleanup()
    showDetail({ done: false, tip: '', lock: null }, 'DEMO 열람')
    await screen.findByTestId('equipment_detail')
    expect(screen.queryByTestId('equipment_detail_include')).toBeNull()
    cleanup()
    showDetail({ done: false, tip: 'DEMO', lock: 'DEMO 낡음' })
    const button = await screen.findByTestId<HTMLButtonElement>('equipment_detail_include')
    expect([button.disabled, button.title]).toEqual([true, 'DEMO 낡음'])
  })

  function showChanges(counts: ChangesPayload['counts']) {
    const changes: ChangesPayload = {
      counts,
      errors: [],
      moreErrors: 0,
      units: counts.included ? [{ id: 's:DEMO-B', name: 'DEMO-B', tag: 'included', lines: [] }] : [],
      moreLines: 0,
      others: '',
    }
    render(
      <MasterChanges
        changes={changes}
        onOps={vi.fn<(ops: Ops) => void>()}
        onOpen={vi.fn<(id: string) => void>()}
        canSave={false}
        note=""
        setNote={vi.fn<(value: string) => void>()}
        savedBy=""
        setSavedBy={vi.fn<(value: string) => void>()}
        busy={false}
        saveHelp=""
        onUndo={vi.fn<() => void>()}
        onDiscard={vi.fn<() => void>()}
        onSave={vi.fn<() => void>()}
        result={null}
      />,
    )
    return [...screen.getByTestId('equipment_master_change_counts').children].map((item) => item.textContent)
  }

  it('넣을 호기가 있을 때만 수 칸이 하나 늘고, 바뀐 칸이 없어도 그 호기 줄이 선다', () => {
    expect(showChanges({ cells: 1, new: 0, deleted: 0, errors: 0 })).toEqual(['1고친 칸', '0새 호기', '0지울 호기', '0오류'])
    cleanup()
    expect(showChanges({ cells: 0, new: 0, deleted: 0, errors: 0, included: 2 })).toEqual(['0고친 칸', '0새 호기', '2넣을 호기', '0지울 호기', '0오류'])
    expect(document.querySelector('.eqm-unit .eqm-tag')?.textContent).toBe('넣음')
  })
})

describe('불러오기 줄 「일정 없음 n대」', () => {
  const LOADER: LoaderPayload = {
    names: ['DEMO-A', 'DEMO-B'],
    ids: {},
    processes: [],
    conditions: { columns: [], values: [], codes: [], widths: [] },
    loaded: [],
    loadedCount: 0,
    alertIds: [],
    total: 2,
    limit: 1000,
    missing: [],
    firstData: false,
    newEnabled: true,
    newRowsLocked: false,
  }

  function showLoader(unscheduledIds: string[] | undefined, readOnly = false) {
    const onLoad = vi.fn<(body: LoadBody) => void>()
    render(
      <Loader
        loader={{ ...LOADER, ...(unscheduledIds ? { unscheduledIds } : {}) }}
        ready
        readOnly={readOnly}
        onLoad={onLoad}
        onClear={vi.fn<() => void>()}
        onImport={vi.fn<() => void>()}
        onNew={vi.fn<() => void>()}
        menu={null}
      />,
    )
    return onLoad
  }

  it('있을 때만 서고 그 호기를 한 번에 불러온다', () => {
    showLoader([])
    expect(screen.queryByTestId('equipment_loader_unscheduled')).toBeNull()
    cleanup()
    const onLoad = showLoader(['s:DEMO-B'])
    const button = screen.getByTestId('equipment_loader_unscheduled')
    expect(button.textContent).toBe('일정 없음 1대')
    fireEvent.click(button)
    expect(onLoad).toHaveBeenCalledWith({ kind: 'conditions', ids: ['s:DEMO-B'], missing: [], label: '일정 없음' })
  })

  it('넣는 단추가 서지 않는 등급에는 풍선이 그 단추를 대지 않는다', () => {
    showLoader(['s:DEMO-B'])
    expect(screen.getByTestId('equipment_loader_unscheduled').title).toContain('이 시나리오에 넣기')
    cleanup()
    showLoader(['s:DEMO-B'], true)
    expect(screen.getByTestId('equipment_loader_unscheduled').title).toBe('이 설비 시나리오에 일정이 없는 호기를 불러옵니다')
  })
})

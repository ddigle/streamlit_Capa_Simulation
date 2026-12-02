// Purpose: 비가동 일정 작은 편집표 — 적용 전 편집 표지 · 「편집본에 적용」 이 필수 칸 빈 새 줄을 빼고 보냄 · 고른 행 삭제 확인 줄 · 열람 잠금.
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { createRef, type MutableRefObject } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DowntimeTable } from './DowntimeTable.tsx'
import type { DowntimePayload, SentRow, Unapplied } from './tables.ts'

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function table(extra: Partial<DowntimePayload> = {}): DowntimePayload {
  return {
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
    rows: [
      ['DEMO-01', '고장', '2026-11-03', '', '', ''],
      ['DEMO-02', '공사', '2026-11-05', '2026-11-06', 'DEMO', ''],
    ],
    keys: [
      ['DEMO-01', '고장', '2026-11-03'],
      ['DEMO-02', '공사', '2026-11-05'],
    ],
    readOnly: null,
    stale: false,
    staleLock: null,
    deleteLock: null,
    filters: { 설비명: ['DEMO-01', 'DEMO-02'], 비가동유형: ['고장', '공사'] },
    texts: {
      applyHelp: '새 줄은 필수 칸을 모두 채워야 들어갑니다',
      deleteHelp: '확정해도 저장해야 반영됩니다',
      selectHelp: '일괄 삭제할 행을 고릅니다',
      matchingHelp: '필터에 맞는 행을 모두 고릅니다',
      nothingChosen: '선택한 행이 없습니다',
      deletionValue: '비가동 일정 {count:,}건 지움',
    },
    ...extra,
  }
}

const side = { rev: 0, base: 'b#1', summary: { total: 0 }, changes: {} }
let calls: { method: string; url: string; body: unknown }[] = []
let reply: (method: string, url: string) => Response = () => envelope({ table: table(), ...side })

beforeEach(() => {
  calls = []
  reply = () => envelope({ table: table(), ...side })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : null })
      return reply(method, url)
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount(onDirty = vi.fn<(dirty: boolean) => void>()) {
  const flushRef = createRef<(() => Unapplied | null) | null>() as MutableRefObject<(() => Unapplied | null) | null>
  const view = render(<DowntimeTable draftId="d1" epoch={0} onSide={() => {}} onDirty={onDirty} flushRef={flushRef} />)
  return { view, flushRef, onDirty }
}

describe('DowntimeTable', () => {
  it('칸을 고치면 적용 전 편집이 되고, 적용은 필수 칸 빈 새 줄을 빼고 표 통째로 보낸다', async () => {
    const { view, flushRef, onDirty } = mount()
    const cell = await view.findByLabelText('상세사유 DEMO-01')
    fireEvent.change(cell, { target: { value: 'DEMO 고침' } })
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
    fireEvent.click(view.getByTestId('equipment_downtime_add_row'))
    expect(flushRef.current?.()).toEqual({
      rows: [
        { at: 0, cells: ['DEMO-01', '고장', '2026-11-03', '', 'DEMO 고침', ''] },
        { at: 1, cells: ['DEMO-02', '공사', '2026-11-05', '2026-11-06', 'DEMO', ''] },
      ],
      version: 'v0',
    })
    fireEvent.click(view.getByText('편집본에 적용'))
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    const put = calls.find((call) => call.method === 'PUT')
    expect(put?.url).toBe('/api/v1/equipment/drafts/d1/tables/downtime')
    expect((put?.body as { rows: SentRow[] } | undefined)?.rows).toHaveLength(2)
    expect((put?.body as { version: string } | undefined)?.version).toBe('v0')
  })

  it('적용 전 편집이 나온 표가 그 사이 바뀌어 거절되면(stale_table) 표를 다시 읽고 적용 전 편집을 걷는다', async () => {
    let reads = 0
    reply = (method) => {
      if (method === 'PUT') {
        return new Response(JSON.stringify({ error: 'stale_table', message: '비가동 일정 표가 그 사이 편집본에서 바뀌어' }), {
          status: 409,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        })
      }
      reads += 1
      const renamed = reads > 1 ? { rows: [['DEMO-01-R', '고장', '2026-11-03', '', '', ''], table().rows[1]!], version: 'v1' } : {}
      return envelope({ table: table(renamed), ...side })
    }
    const { view, onDirty } = mount()
    fireEvent.change(await view.findByLabelText('상세사유 DEMO-01'), { target: { value: '늦은 고침' } })
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
    fireEvent.click(view.getByText('편집본에 적용'))
    expect(await view.findByLabelText('상세사유 DEMO-01-R')).toBeTruthy()
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(false))
    expect(reads).toBe(2)
  })

  it('고른 행 삭제는 확인 줄을 세우고 「삭제 확정」 이 업무 키로 보낸다', async () => {
    const { view } = mount()
    fireEvent.click(await view.findByLabelText('선택 DEMO-02'))
    fireEvent.click(view.getByRole('button', { name: /선택/, expanded: false }))
    fireEvent.click(view.getByText('선택 행 삭제'))
    expect(view.getByText('비가동 일정 1건 지움')).toBeTruthy()
    fireEvent.click(view.getByText('삭제 확정'))
    await waitFor(() => expect(calls.some((call) => call.url.endsWith('/delete'))).toBe(true))
    const sent = calls.find((call) => call.url.endsWith('/delete'))?.body as { keys: string[][] } | undefined
    expect(sent?.keys).toEqual([['DEMO-02', '공사', '2026-11-05']])
  })

  it('열람 등급은 같은 표를 잠근 채 — 작업 줄 · 고르기 칸 · 줄 더하기 없이 「표 보기」 만', async () => {
    reply = () => envelope({ table: table({ readOnly: '실무자부터 비가동 일정을 저장할 수 있습니다' }), ...side })
    const { view } = mount()
    expect(await view.findByText('DEMO-01')).toBeTruthy()
    expect(view.queryByText('편집본에 적용')).toBeNull()
    expect(view.queryByLabelText('선택 DEMO-01')).toBeNull()
    expect(view.queryByTestId('equipment_downtime_add_row')).toBeNull()
    expect(view.getByText('표 보기')).toBeTruthy()
  })
})

// Purpose: 시험 — Preference 입력 비가동 편집본을 열 때 남의 저장이 버린 초안 글(서버 `dropped`)은 저장 줄 아래 곁 칸이 아니라 알림창 · Alarm(FL-03)에만 한 번 서는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { GridShell } from '../../grid/model/store.ts'
import { alertsStore } from '../../state/alerts.ts'
import type { ViewData } from './api.ts'
import { Preference } from './Preference.tsx'

const SHELL = {
  table: 'MANUAL_DOWNTIME',
  title: '월별 비가동대수(입력)',
  keyCols: [{ name: '공정' }],
  valueCols: ['202603'],
  valueLabels: ['26.03'],
  fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
  rows: 1,
  keys: ['DEMO-공정 A'],
  keyText: [['DEMO-공정 A']],
  values: [[1.5]],
  texts: {},
} as GridShell

const DROPPED = '다른 사용자가 입력 비가동을 저장해 저장하지 않은 칸 2개를 버렸습니다 — 최신 저장본을 다시 그렸습니다.'

const sendMock = vi.hoisted(() => vi.fn<(method: string, path: string) => Promise<unknown>>())

vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  send: sendMock,
}))

const P = 'available_equipment_status@Preference'

function data(): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['공용 버전 v1'] },
      [`${P}/downtime.meta`]: { value: 'operations/v1', official: true, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked: null, no_cells: null },
      'available_equipment_status/texts': { note_placeholder: '변경 메모', saved_by_placeholder: '저장자', manual_locked_mark: '입력 비가동 잠김' },
      'available_equipment_status/grades': { manual_downtime: true },
      [`${P}/history.label`]: { items: ['저장 이력 0건'] },
      [`${P}/history.table`]: { columns: [], rows: [], height: 'content' },
    },
    meta: { today: '2026-11-02' },
  } as unknown as ViewData
}

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [] })
  sendMock.mockReset()
  sendMock.mockImplementation(async () => ({
    shell: SHELL,
    draft: { cells: [], bad: [] },
    draft_id: 'md-1',
    rev: 0,
    gen: 'g',
    applied: 0,
    counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 },
    period: [202603, 202603],
    revision_id: 'r1',
    value: 'operations/v2',
    dropped: DROPPED,
  }))
})

afterEach(cleanup)

describe('Preference 버린 초안 알림', () => {
  it('남의 저장이 버린 칸 수는 알림창 · Alarm(FL-03)에만 한 번 — 저장 줄 아래 곁 칸에는 서지 않는다', async () => {
    const view = render(
      <QueryClientProvider client={new QueryClient()}>
        <Preference data={data()} source={{ revision: null, period: null }} onDirty={vi.fn<(dirty: boolean) => void>()} />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(alertsStore.getState().rows.map((row) => [row.code, row.full])).toEqual([['FL-03', DROPPED]]))
    expect(view.container.querySelector('.eq-flash')).toBeNull()
    expect(view.container.textContent).not.toContain(DROPPED)
  })
})

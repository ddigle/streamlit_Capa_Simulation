// Purpose: 시험 — 서버가 이 탭 편집본을 모두 잃은 때(재시작 GL-07 · 수명) 열어 둔 Preference 입력 비가동 표가 저장된 값으로 새로 열리는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { GridShell } from '../../grid/model/store.ts'
import { appStore } from '../../state/app.ts'
import { BOOT_MARK_KEY } from '../../state/bootMark.ts'
import { noteRestart } from '../../state/draftExpiry.ts'
import type { ViewData } from './api.ts'
import { Preference } from './Preference.tsx'

const sendMock = vi.hoisted(() => vi.fn<(method: string, path: string) => Promise<unknown>>())

vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  send: sendMock,
}))

const P = 'available_equipment_status@Preference'
const NOTICE = { code: 'GL-07', kind: 'event', level: 'check', short: '서버가 다시 시작돼 화면을 처음으로 돌렸습니다.', full: '' } as const

function shell(value: number): GridShell {
  return {
    table: 'MANUAL_DOWNTIME',
    title: '월별 비가동대수(입력)',
    keyCols: [{ name: '공정' }],
    valueCols: ['202603'],
    valueLabels: ['26.03'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 1,
    keys: ['DEMO-공정 A'],
    keyText: [['DEMO-공정 A']],
    values: [[value]],
    texts: {},
  } as GridShell
}

function opened(draftId: string, value: number, cells: number) {
  return {
    shell: shell(value),
    draft: { cells: [], bad: [] },
    draft_id: draftId,
    rev: 0,
    gen: 'g',
    applied: 0,
    counts: { cells, rows: cells, errors: 0, undo: 0, redo: 0 },
    period: [202603, 202603],
    revision_id: 'r1',
    value: 'operations/v2',
  }
}

function data(): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['공용 버전 v2'] },
      [`${P}/downtime.meta`]: { value: 'operations/v2', official: true, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked: null, no_cells: null },
      'available_equipment_status/texts': { note_placeholder: '변경 메모', saved_by_placeholder: '저장자', manual_locked_mark: '입력 비가동 잠김' },
      'available_equipment_status/grades': { manual_downtime: true },
      [`${P}/history.label`]: { items: ['저장 이력 0건'] },
      [`${P}/history.table`]: { columns: [], rows: [], height: 'content' },
    },
    meta: { today: '2026-11-02' },
  } as unknown as ViewData
}

function opens(): number {
  return sendMock.mock.calls.filter(([method, path]) => method === 'POST' && path === '/equipment/manual-downtime/draft').length
}

beforeEach(() => {
  sendMock.mockReset()
  // 처음 연 편집본은 고친 칸이 하나 있는 옛 프로세스의 것, 다시 연 것은 새 프로세스가 지은 저장본 그대로다.
  sendMock.mockResolvedValueOnce(opened('md-old', 2.5, 1)).mockResolvedValue(opened('md-new', 1.5, 0))
  appStore.setState({ revision: 'r1', period: [202603, 202603], resolved: true })
  window.sessionStorage.setItem(BOOT_MARK_KEY, 'boot-a')
})

afterEach(() => {
  cleanup()
  window.sessionStorage.removeItem(BOOT_MARK_KEY)
})

describe('Preference — 서버 재시작', () => {
  it('재시작을 알아채면 열어 둔 입력 비가동 표를 새로 열어 고치던 값 대신 저장된 값을 보인다', async () => {
    const client = new QueryClient()
    const dirty = vi.fn<(dirty: boolean) => void>()
    render(
      <QueryClientProvider client={client}>
        <Preference data={data()} source={{ revision: 'r1', period: [202603, 202603] }} onDirty={dirty} />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(dirty).toHaveBeenLastCalledWith(true))
    expect(opens()).toBe(1)
    act(() => {
      noteRestart(client, { mark: 'boot-b', notice: NOTICE })
    })
    await waitFor(() => expect(opens()).toBe(2))
    await waitFor(() => expect(dirty).toHaveBeenLastCalledWith(false))
  })
})

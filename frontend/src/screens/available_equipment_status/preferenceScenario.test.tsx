// Purpose: 시험 — Preference 입력 비가동이 고른 설비 시나리오의 새 리비전으로 저장된 뒤 이 탭의 쌍을 옮기고, 보는 값이 바뀔 때만 편집본을 다시 여는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { GridShell } from '../../grid/model/store.ts'
import { ApiError } from '../../api/client.ts'
import { appStore } from '../../state/app.ts'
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

const sendMock = vi.hoisted(() => vi.fn<(method: string, path: string, body?: unknown) => Promise<unknown>>())
const saveMock = vi.hoisted(() => vi.fn<(source: unknown, body: Record<string, unknown>) => Promise<unknown>>())

vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  send: sendMock,
  saveManual: saveMock,
}))

const P = 'available_equipment_status@Preference'
const SAVED = '「셋업 가속안」 새 리비전 r4로 저장했습니다.'
const MOVED = { scenario_id: 'assumed', schedule_revision_id: 'rev-4' }

function data(value: string, official = false): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['「셋업 가속안」 r3 · 담당 A · 2026-12-15 17:59'] },
      [`${P}/downtime.meta`]: { value, official, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked: null, no_cells: null },
      'available_equipment_status/texts': { note_placeholder: '변경 메모', saved_by_placeholder: '저장자', manual_locked_mark: '입력 비가동 잠김' },
      'available_equipment_status/grades': { manual_downtime: true },
      [`${P}/history.label`]: { items: ['저장 이력 0건'] },
      [`${P}/history.table`]: { columns: [], rows: [], height: 'content' },
    },
    meta: { today: '2026-12-15' },
  } as unknown as ViewData
}

function opened(value: string) {
  return {
    shell: SHELL,
    draft: { cells: [], bad: [] },
    draft_id: `md-${value}`,
    rev: 0,
    gen: 'g',
    applied: 0,
    counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 },
    period: [202603, 202603],
    revision_id: 'r',
    value,
    dropped: null,
  }
}

function tree(client: QueryClient, value: string, official = false) {
  return (
    <QueryClientProvider client={client}>
      <Preference data={data(value, official)} source={{ revision: null, period: null }} onDirty={vi.fn<(dirty: boolean) => void>()} />
    </QueryClientProvider>
  )
}

async function settle(): Promise<void> {
  await act(async () => {
    for (let k = 0; k < 12; k += 1) await Promise.resolve()
  })
}

const saveButton = () => screen.getByTestId('equipment_manual_downtime_save') as HTMLButtonElement

// 풍선이 있는 잠긴 단추는 aria-disabled 로 잠긴다(stlike StButton) — 편집본이 열려 풀릴 때까지 기다린다.
const ready = () => waitFor(() => expect(saveButton().getAttribute('aria-disabled')).toBeNull())

async function pressSave(): Promise<void> {
  await act(async () => {
    fireEvent.click(saveButton())
  })
  await waitFor(() => expect(saveMock).toHaveBeenCalled())
  await settle()
}

beforeEach(() => {
  sendMock.mockReset()
  saveMock.mockReset()
  appStore.setState({ equipment: { scenario: 'assumed', revision: 'rev-3' } })
})

afterEach(() => {
  cleanup()
  appStore.setState({ equipment: null })
})

describe('Preference — 설비 시나리오마다 따로', () => {
  it('저장은 화면이 본 역할을 싣고, 답이 옮길 쌍을 주면 이 탭이 새 리비전으로 옮긴다', async () => {
    sendMock.mockImplementation(async () => opened('assumed/a'))
    saveMock.mockImplementation(async () => ({ saved: true, message: SAVED, follow: MOVED }))
    const view = render(tree(new QueryClient(), 'assumed/a'))
    await ready()

    await pressSave()

    expect(saveMock.mock.calls[0]?.[1]).toMatchObject({ draft_id: 'md-assumed/a', expected_rev: 0, official: false })
    expect(appStore.getState().equipment).toEqual({ scenario: 'assumed', revision: 'rev-4' })
    expect(view.container.querySelector('.eq-flash')?.textContent).toBe(SAVED)

    // 저장이 값을 바꿔 화면 값이 새로 와도 알림은 남고, 다른 설비 시나리오를 열면 걷힌다.
    view.rerender(tree(new QueryClient(), 'assumed/b'))
    await settle()
    expect(view.container.querySelector('.eq-flash')?.textContent).toBe(SAVED)
    view.rerender(tree(new QueryClient(), 'operations/a', true))
    await settle()
    expect(view.container.querySelector('.eq-flash')).toBeNull()
  })

  it('적던 설비 시나리오가 사라져 저장하지 못한 까닭은 공식으로 바뀐 뒤에도 남고, 그다음 바꿈에 걷힌다', async () => {
    const GONE = '저장하지 않았습니다 — 「셋업 가속안」은 보관한 설비 시나리오라 「운영 일정」 r3으로 열었습니다.'
    sendMock.mockImplementation(async () => opened('assumed/a'))
    saveMock.mockImplementation(async () => {
      throw new ApiError(409, 'http', 'draft_gone', GONE)
    })
    const view = render(tree(new QueryClient(), 'assumed/a'))
    await ready()
    const shown = () => view.container.querySelector('.eq-flash')?.textContent ?? null

    await pressSave()
    expect(shown()).toBe(GONE)
    view.rerender(tree(new QueryClient(), 'operations/a', true))
    await settle()
    expect(shown()).toBe(GONE)
    view.rerender(tree(new QueryClient(), 'other/a'))
    await settle()
    expect(shown()).toBeNull()
  })

  it('옮길 쌍이 없는 답(새 세션 기본값 — 공식을 저절로 따라감)이면 쌍을 세우지 않는다', async () => {
    appStore.setState({ equipment: null })
    sendMock.mockImplementation(async () => opened('operations/a'))
    saveMock.mockImplementation(async () => ({ saved: true, message: SAVED, follow: null }))
    render(tree(new QueryClient(), 'operations/a', true))
    await ready()

    await pressSave()

    expect(saveMock.mock.calls[0]?.[1]).toMatchObject({ official: true })
    expect(appStore.getState().equipment).toBeNull()
  })

  it('보는 값이 바뀌면 편집본을 다시 열고, 이미 그 값의 편집본이면 다시 열지 않는다', async () => {
    const client = new QueryClient()
    sendMock.mockImplementation(async () => opened('assumed/a'))
    const view = render(tree(client, 'assumed/a'))
    await waitFor(() => expect(sendMock).toHaveBeenCalledTimes(1))
    await settle()

    // 같은 값의 새 답(남이 일정만 저장) — 그대로.
    view.rerender(tree(client, 'assumed/a'))
    await settle()
    expect(sendMock).toHaveBeenCalledTimes(1)

    // 다른 설비 시나리오 — 다시 연다.
    sendMock.mockImplementation(async () => opened('operations/b'))
    view.rerender(tree(client, 'operations/b'))
    await waitFor(() => expect(sendMock).toHaveBeenCalledTimes(2))
    await settle()
    view.rerender(tree(client, 'operations/b', true))
    await settle()
    expect(sendMock).toHaveBeenCalledTimes(2)
  })

  it('저장이 잠김 · 겹침으로 거절되면 까닭을 저장 줄 아래에 적고 화면 값을 다시 받아 잠금이 선다', async () => {
    for (const code of ['locked', 'conflict']) {
      cleanup()
      sendMock.mockImplementation(async () => opened('assumed/a'))
      saveMock.mockImplementation(async () => {
        throw new ApiError(409, 'http', code, '최신이 아닙니다.')
      })
      const client = new QueryClient()
      const again = vi.spyOn(client, 'invalidateQueries')
      const view = render(tree(client, 'assumed/a'))
      await ready()
      again.mockClear()
      saveMock.mockClear()

      await pressSave()

      expect(view.container.querySelector('.eq-flash')?.textContent).toBe('최신이 아닙니다.')
      expect(again.mock.calls.map(([filter]) => filter?.queryKey)).toEqual([['shell'], ['available_equipment_status']])
    }
  })
})

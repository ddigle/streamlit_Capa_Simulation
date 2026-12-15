// Purpose: 시험 — Preference 「월별 비가동대수(입력)」 를 지금 앱처럼(preference-like-now (가)): 고친 칸이 없어도 「되돌리기」 가 서고, 서버 편집본 표에 올리면 표 위 막대(칸 보이기 · CSV · 찾기 · 전체 화면 — 줄 더하기 없음, 열람 등급은 CSV 없음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { gridCsv } from '../../grid/model/local.ts'
import { GridStore, type GridShell } from '../../grid/model/store.ts'
import { LocalTransport } from '../../grid/demo/localTransport.ts'
import { OpSender } from '../../grid/history/sender.ts'
import { EditGrid, type EditorBarOptions } from '../../grid/view/EditGrid.tsx'
import type { ViewData } from './api.ts'
import { Preference } from './Preference.tsx'

const SHELL: GridShell = {
  table: 'MANUAL_DOWNTIME',
  title: '월별 비가동대수(입력)',
  keyCols: [{ name: '공정' }],
  valueCols: ['202603', '202604'],
  valueLabels: ['26.03', '26.04'],
  fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
  rows: 2,
  keys: ['DEMO-공정 A', 'DEMO-공정 B'],
  keyText: [['DEMO-공정 A', 'DEMO-공정 B']],
  values: [
    [null, 1.5],
    [2, null],
  ],
  texts: {},
} as GridShell

const sendMock = vi.hoisted(() => vi.fn<(method: string, path: string) => Promise<unknown>>())

vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  send: sendMock,
}))

beforeEach(() => {
  sendMock.mockReset()
  sendMock.mockImplementation(async () => ({ shell: SHELL, draft: { cells: [], bad: [] }, draft_id: 'md-1', rev: 0, gen: 'g', applied: 0, counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }, period: [202603, 202604], revision_id: 'r1', value: 'operations/v1', dropped: null }))
})

afterEach(cleanup)

const P = 'available_equipment_status@Preference'

function data(options: { noCells?: { text: string; help: string } | null; locked?: string | null; editable?: boolean } = {}): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['공용 버전 v1'] },
      [`${P}/downtime.meta`]: { value: 'operations/v1', official: true, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked: options.locked ?? null, no_cells: options.noCells ?? null },
      'available_equipment_status/texts': { note_placeholder: '변경 메모', saved_by_placeholder: '저장자', manual_locked_mark: '입력 비가동 잠김' },
      'available_equipment_status/grades': { manual_downtime: options.editable ?? true },
      [`${P}/history.label`]: { items: ['저장 이력 0건'] },
      [`${P}/history.table`]: { columns: [], rows: [], height: 'content' },
    },
    meta: { today: '2026-11-02' },
  } as unknown as ViewData
}

function view(value: ViewData) {
  const client = new QueryClient()
  return render(
    <QueryClientProvider client={client}>
      <Preference data={value} source={{ revision: null, period: null }} onDirty={vi.fn<(dirty: boolean) => void>()} />
    </QueryClientProvider>,
  )
}

const barKeys = (root: HTMLElement) => [...root.querySelectorAll<HTMLButtonElement>('[data-testid="cg-local-bar"] button')].map((button) => button.dataset['key'])

describe('Preference 「되돌리기」 — 지금 앱처럼 늘', () => {
  it('고친 칸이 없어도 저장 줄에 「되돌리기」 가 선다 — 누르면 빈 초안을 버리고 알림은 없다', async () => {
    const root = view(data())
    const revert = screen.getByTestId('equipment_manual_downtime_revert')
    expect(revert.textContent).toContain('되돌리기')
    await waitFor(() => expect(root.container.querySelector('[data-testid="cg-local-bar"]')).toBeTruthy())
    // 「되돌리기」 는 편집 표 바닥 초안 창구(…/discard)로 간다 — 빈 초안을 버린 답.
    const asked: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        asked.push(String(input))
        const state = { draft_id: 'md-1', rev: 0, gen: 'g', applied: 0, draft: { cells: [], bad: [] }, counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }, period: [202603, 202604], revision_id: 'r1', patch: [] }
        return new Response(JSON.stringify({ data: state, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
      }),
    )
    try {
      await act(async () => {
        fireEvent.click(revert)
        for (let k = 0; k < 10; k += 1) await Promise.resolve()
      })
      await waitFor(() => expect(asked.some((url) => url.endsWith('/grid-drafts/md-1/discard'))).toBe(true))
      expect(root.container.querySelector('.eq-flash')).toBeNull()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('잠긴 설비 시나리오에서도 「되돌리기」 는 선다(지금 앱 — 저장 단추만 잠김)', () => {
    view(data({ locked: '가정 설비 시나리오에서는 입력 비가동을 고치지 않습니다.' }))
    expect(screen.getByTestId('equipment_manual_downtime_revert')).toBeTruthy()
  })

  it('넣을 칸이 없는 화면은 지금 앱 갈래 그대로 — 남은 초안이 없으면 「되돌리기」 없음', () => {
    view(data({ noCells: { text: '넣을 칸이 없습니다.', help: '풍선' } }))
    expect(screen.queryByTestId('equipment_manual_downtime_revert')).toBeNull()
  })
})

describe('Preference 표 위 막대 — 지금 st.data_editor 막대', () => {
  it('막대 넷(칸 보이기 · CSV · 찾기 · 전체 화면) · 줄 더하기 없음 · 표에 올리면 서는 꼴(capa-table)', async () => {
    const root = view(data())
    await waitFor(() => expect(root.container.querySelector('[data-testid="cg-local-bar"]')).toBeTruthy())
    expect(barKeys(root.container)).toEqual([
      'equipment_manual_downtime_columns',
      'equipment_manual_downtime_csv',
      'equipment_manual_downtime_search',
      'equipment_manual_downtime_full',
    ])
    const grid = root.container.querySelector('.cg-root') as HTMLElement
    expect(grid.classList.contains('capa-table')).toBe(true)
    // 로컬 편집 표 꼴로 바뀌지 않는다(머리 · 칸 폭 · 높이는 editorLook 그대로).
    expect(grid.classList.contains('is-local')).toBe(false)
    expect(grid.classList.contains('is-editor-partial')).toBe(true)
  })

  it('잠긴(가정 설비 시나리오) 표도 같은 막대 넷, 열람 등급 표는 CSV 없음(지금 toolbar_scope)', async () => {
    const locked = view(data({ locked: '가정 설비 시나리오에서는 입력 비가동을 고치지 않습니다.' }))
    await waitFor(() => expect(locked.container.querySelector('[data-testid="cg-local-bar"]')).toBeTruthy())
    expect(barKeys(locked.container)).toHaveLength(4)
    cleanup()
    const viewer = view(data({ editable: false }))
    await waitFor(() => expect(viewer.container.querySelector('[data-testid="cg-local-bar"]')).toBeTruthy())
    expect(barKeys(viewer.container)).toEqual(['equipment_manual_downtime_columns', 'equipment_manual_downtime_search', 'equipment_manual_downtime_full'])
  })
})

describe('편집 표 바닥 갈고리 — 서버 편집본 표 막대(bar)', () => {
  function editor(bar: EditorBarOptions | null) {
    const store = new GridStore(SHELL)
    const sender = new OpSender(store, new LocalTransport(SHELL), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    return { store, view: render(<EditGrid store={store} sender={sender} label="데모" editorLook="partial" bar={bar} />) }
  }

  it('bar 가 없으면 막대 없음(지금 꼴 그대로)', () => {
    const { view: root } = editor(null)
    expect(root.container.querySelector('[data-testid="cg-local-bar"]')).toBeNull()
    expect((root.container.querySelector('.cg-root') as HTMLElement).classList.contains('capa-table')).toBe(false)
  })

  it('칸을 숨기면 CSV 는 보이는 칸 원본 — 첫 고정(분류) 칸은 판에서 잠김', async () => {
    const { store, view: root } = editor({ name: 'demo_bar', csv: true, fullscreen: true })
    fireEvent.click(root.container.querySelector('[data-key="demo_bar_columns"]') as HTMLButtonElement)
    const menu = await waitFor(() => root.container.querySelector('[data-key="demo_bar_columns_menu"]') as HTMLElement)
    expect(menu.textContent).toContain('26.03')
    expect(gridCsv(store, [0, 2])).toBe('﻿공정,202604\nDEMO-공정 A,1.5\nDEMO-공정 B,\n')
  })

  it('찾기 단추는 찾기 칸을 연다 · 전체 화면 단추는 대화 상자로 감싼다', async () => {
    const { view: root } = editor({ name: 'demo_bar', csv: false, fullscreen: true })
    expect(root.container.querySelector('dialog.cg-dialog')).toBeTruthy()
    expect(root.container.querySelector('[data-key="demo_bar_csv"]')).toBeNull()
    fireEvent.click(root.container.querySelector('[data-key="demo_bar_search"]') as HTMLButtonElement)
    await waitFor(() => expect(root.container.querySelector('[data-key="demo_bar_find"]')).toBeTruthy())
  })
})

// Purpose: 시험 — Preference 넣을 칸이 없는 화면의 갈래.
// Preference — 넣을 칸이 없는 화면(공정 없는 설비 시나리오 · 달 없음)은 표 · 저장 줄 · 이력 대신 평문 한 줄과 풍선만 선다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ViewData } from './api.ts'
import { Preference } from './Preference.tsx'

vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  // 편집본 열기는 답을 기다리는 채로 둔다(이 시험은 갈래 꼴만 본다).
  send: vi.fn<() => Promise<never>>(() => new Promise<never>(() => {})),
}))

afterEach(cleanup)

const P = 'available_equipment_status@Preference'

function data(noCells: { text: string; help: string } | null): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['아직 넣은 입력 비가동이 없습니다'] },
      [`${P}/downtime.meta`]: { version: 0, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked: null, no_cells: noCells },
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

describe('Preference 넣을 칸이 없는 화면', () => {
  it('평문 한 줄과 풍선만 — 저장 줄 · 이력은 서지 않는다', () => {
    view(data({ text: '넣을 칸이 없습니다.', help: '설비 마스터에 공정이 있으면 칸이 섭니다.' }))
    expect(screen.getByText('넣을 칸이 없습니다.')).toBeTruthy()
    expect(screen.queryByTestId('equipment_manual_downtime_save')).toBeNull()
    expect(screen.queryByText('저장 이력 0건')).toBeNull()
    expect(screen.queryByTestId('equipment_manual_downtime_revert')).toBeNull()
  })

  it('칸이 있으면 지금처럼 저장 줄과 이력이 선다', () => {
    view(data(null))
    expect(screen.queryByText('넣을 칸이 없습니다.')).toBeNull()
    expect(screen.getByTestId('equipment_manual_downtime_save')).toBeTruthy()
    expect(screen.getByText('저장 이력 0건')).toBeTruthy()
  })
})

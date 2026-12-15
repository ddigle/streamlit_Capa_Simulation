// Purpose: 시험 — Preference 넣을 칸이 없는 화면의 갈래와 지금 manual_downtime_tab 꼴(제목 곁 ⓘ · 테두리 상자 저장 줄 · 잠김 표지 · 저장 이력 펼침).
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

function data(noCells: { text: string; help: string } | null, locked: string | null = null): ViewData {
  return {
    blocks: {
      [`${P}/downtime.heading`]: { items: ['#### :material/event_busy: 월별 비가동대수(입력)'] },
      [`${P}/downtime.caption`]: { items: ['아직 넣은 입력 비가동이 없습니다'] },
      [`${P}/downtime.meta`]: { value: 'operations/v0', official: true, help: '도움말', save_help: '저장', revert_help: '되돌리기', locked, no_cells: noCells },
      'available_equipment_status/texts': { note_placeholder: '변경 메모 · 예: 26.07 PM 1.5대', saved_by_placeholder: '저장자 · 예: 홍길동', manual_locked_mark: '입력 비가동 잠김' },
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

describe('Preference 꼴 — 지금 manual_downtime_tab', () => {
  it('제목 곁은 title 이 아니라 ⓘ 풍선 표지이고 버전 글이 제목 바로 뒤에 선다', () => {
    const { container } = view(data(null))
    const heading = container.querySelector('h4.eq-heading')
    expect(heading?.getAttribute('title')).toBeNull()
    expect(heading?.querySelector('[data-help]')).toBeTruthy()
    const value = container.querySelector('.eq-heading-value')
    expect(value?.textContent).toBe('아직 넣은 입력 비가동이 없습니다')
    expect(value?.classList.contains('eq-heading-push')).toBe(false)
  })

  it('테두리 상자 안 저장 줄 — [입력 비가동 저장] 뒤 라벨 없는 저장자 · 변경 메모 칸(자리 글이 이름), 이력은 history 아이콘 펼침', () => {
    const { container } = view(data(null))
    const box = container.querySelector('[data-key=equipment_manual_downtime_box]')
    expect(box?.classList.contains('st-box')).toBe(true)
    const row = box?.querySelector('[data-key=equipment_manual_downtime_save_row]')
    expect(row).toBeTruthy()
    const save = screen.getByTestId('equipment_manual_downtime_save')
    expect(row?.firstElementChild?.contains(save)).toBe(true)
    expect(save.textContent).toContain('입력 비가동 저장')
    const inputs = [...(row?.querySelectorAll('input') ?? [])]
    expect(inputs.map((input) => input.placeholder)).toEqual(['저장자 · 예: 홍길동', '변경 메모 · 예: 26.07 PM 1.5대'])
    expect(inputs.map((input) => input.getAttribute('aria-label'))).toEqual(['저장자(선택)', '변경 메모'])
    expect(row?.querySelectorAll('label:not(.capa-sr-only label)').length ?? 0).toBe(0)
    const history = container.querySelector('[data-key=equipment_manual_downtime_history]')
    expect(history?.classList.contains('capa-exp')).toBe(true)
    expect(history?.querySelector('button')?.getAttribute('aria-expanded')).toBe('false')
    expect(history?.textContent).toContain('저장 이력 0건')
  })

  it('잠긴 설비 시나리오 — 자물쇠 표지 「입력 비가동 잠김」 + ⓘ(까닭), 상자는 남고 저장 단추 · 칸이 잠김', () => {
    const { container } = view(data(null, '가정 설비 시나리오에서는 입력 비가동을 고치지 않습니다.'))
    const mark = container.querySelector('[data-key=equipment_manual_downtime_locked]')
    expect(mark?.textContent).toContain('입력 비가동 잠김')
    expect(mark?.querySelector('[data-help]')).toBeTruthy()
    expect(mark?.getAttribute('title')).toBeNull()
    const save = screen.getByTestId('equipment_manual_downtime_save')
    expect(save.getAttribute('aria-disabled') === 'true' || (save as HTMLButtonElement).disabled).toBe(true)
    const inputs = [...container.querySelectorAll<HTMLInputElement>('[data-key=equipment_manual_downtime_save_row] input')]
    expect(inputs.every((input) => input.disabled)).toBe(true)
  })
})

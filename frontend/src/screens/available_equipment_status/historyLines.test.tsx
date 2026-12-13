// Purpose: 시험 — 가용설비 오른쪽 칸 「저장 이력」(보드 답 D3-Q7 가): 칸 안에는 저장 줄 목록(시각 · 리비전 · 리비전명 · 저장자)과 「공통 대장 저장 이력 n건」 한 줄뿐(표 없음)이고 그때 그대로 세 표는 받지도 그리지도 않으며, 줄 · ⤢ 를 누르면 그 리비전으로 전체 화면을 열어 받고, 공통 대장 줄은 전체 화면의 그 구획을 펼친다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { SaveHistory, saveLines } from './SaveHistory.tsx'

const cell = (text: string) => ({ value: text, text })
const REVISIONS = {
  columns: ['리비전', '리비전명', '저장시각', '저장자', '출처', '공통', '호기행', '비가동행', '변경메모'].map((name) => ({ name, label: name })),
  rows: [
    ['r3', '11월 1주 일정', '2026-11-02 17:59', 'DEMO 설비담당', '저장', 'r3', '641', '37', 'DEMO 메모'].map(cell),
    ['r2', '10월 3주 일정', '2026-11-02 17:58', 'DEMO 설비담당', '저장', 'r2', '638', '30', 'DEMO 메모'].map(cell),
  ],
  height: 'content',
}
const COMMONS = {
  columns: ['공통', '저장시각', '저장자', '변경메모', '호기행', '이 시나리오 일정'].map((name) => ({ name, label: name })),
  rows: [['r3', '2026-11-02 17:59', 'DEMO 설비담당', 'DEMO 공통 메모', '641', 'r3'].map(cell)],
  height: 'content',
}
const HISTORY = {
  blocks: { [`${SCREEN}/history.revisions`]: REVISIONS, [`${SCREEN}/history.commons`]: COMMONS },
  commonLabel: '공통 대장 저장 이력 1건',
  empty: null,
  scenario: '운영 일정',
  caption: '「운영 일정」 의 일정 리비전',
  captionHelp: '',
  choices: [
    ['rev-3', 'r3 · 11월 1주 일정'],
    ['rev-2', 'r2 · 10월 3주 일정'],
  ],
}
const SNAPSHOT = { empty: null, options: {}, tables: [{ label: '설비 마스터', table: { columns: [{ name: '설비명', label: '설비명' }], rows: [[cell('DEMO-E-001')]], height: 'content' } }] }

let asked: string[] = []

beforeEach(() => {
  asked = []
  writeScreenValue(SCREEN, 'history.revision', '')
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      asked.push(url)
      const data = url.includes('/equipment/revisions/') ? SNAPSHOT : HISTORY
      return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <SaveHistory draftId="d1" />
    </QueryClientProvider>,
  )
  await waitFor(() => expect(view.container.querySelector('[data-key=equipment_history_lines]')).not.toBeNull())
  return view
}

describe('저장 이력 줄 목록 + 전체 화면', () => {
  it('리비전 표 줄을 시각 · 리비전 · 리비전명 · 저장자 줄로 옮기고 고르기 차례의 리비전을 잇는다', () => {
    expect(saveLines(REVISIONS as never, HISTORY.choices as [string, string][])).toEqual([
      { id: 'rev-3', cells: ['2026-11-02 17:59', 'r3', '11월 1주 일정', 'DEMO 설비담당'] },
      { id: 'rev-2', cells: ['2026-11-02 17:58', 'r2', '10월 3주 일정', 'DEMO 설비담당'] },
    ])
  })

  it('칸 안에는 줄 목록과 공통 대장 한 줄뿐 — 그때 그대로 세 표 · 리비전 표 · 공통 대장 표 · 조회 리비전은 없고 받지도 않는다', async () => {
    const view = await mount()
    const lines = view.container.querySelectorAll('[data-key=equipment_history_lines] .eqm-history-line')
    expect(lines).toHaveLength(2)
    expect(lines[0]?.textContent).toContain('r3')
    const side = view.container.querySelector('[data-testid=equipment_history]') as HTMLElement
    const dialog = side.querySelector('[data-key=equipment_history_full_dialog]')
    // 칸 안(팝업 밖)에는 표도 펼침도 없다 — 공통 대장은 한 줄 단추.
    const outside = [...side.querySelectorAll('table, [data-key=equipment_common_history_v1]')].filter((node) => !dialog?.contains(node))
    expect(outside).toHaveLength(0)
    expect(side.querySelector('[data-key=equipment_common_history_open]')?.textContent).toBe('공통 대장 저장 이력 1건')
    expect(asked.some((url) => url.includes('/equipment/revisions/'))).toBe(false)
  })

  it('공통 대장 줄을 누르면 전체 화면을 열고 그 안 「공통 대장 저장 이력」 펼침을 편 채 표를 보인다(리비전 표 바로 뒤 — 지금 _render_history 차례)', async () => {
    const view = await mount()
    act(() => {
      fireEvent.click(view.container.querySelector('[data-key=equipment_common_history_open]') as HTMLElement)
    })
    const dialog = document.querySelector('[data-key=equipment_history_full_dialog]') as HTMLElement
    await waitFor(() => expect(dialog.textContent).toContain('DEMO 공통 메모'))
    const common = dialog.querySelector('[data-key=equipment_common_history_v1]') as HTMLElement
    expect(common).not.toBeNull()
    const order = [...dialog.querySelectorAll('[data-key=equipment_common_history_v1], [data-key=equipment_history_revision_id_v4]')].map((node) => node.getAttribute('data-key'))
    expect(order).toEqual(['equipment_common_history_v1', 'equipment_history_revision_id_v4'])
  })

  it('줄을 누르면 그 리비전으로 전체 화면을 열고 그때 그대로 표를 받는다', async () => {
    const view = await mount()
    const second = view.container.querySelectorAll('[data-key=equipment_history_lines] .eqm-history-line')[1] as HTMLElement
    act(() => {
      fireEvent.click(second)
    })
    await waitFor(() => expect(asked.some((url) => url.includes('/equipment/revisions/rev-2'))).toBe(true))
    expect(document.querySelector('[data-key=equipment_history_full_dialog]')).not.toBeNull()
    await waitFor(() => expect(screen.getAllByText('DEMO-E-001').length).toBeGreaterThan(0))
  })

  it('머리 줄 오른쪽 전체 화면 단추가 있다', async () => {
    const view = await mount()
    expect(view.container.querySelector('[data-key=equipment_history_full]')).not.toBeNull()
  })
})

// Purpose: 기존 보유대수 작은 편집표(로컬 편집 꾸러미 — 지금 st.data_editor 꼴) — 칸 꼴(「선택」 · 공정 고정 · 「%.2f 대」) · 막대 · 필수 칸 빈 줄 뺌 · 빈 필수 칸 표지 · 빈 필수 새 줄만이면 적용 전 아님 · 제 적용 뒤 다시 섬 · 선택 행 삭제(되살리기 단계 없음 — AE2) · 열람 잠금.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Baseline } from './Baseline.tsx'

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

function payload(extra: Record<string, unknown> = {}) {
  return {
    rev: 1,
    columns: ['공정', '분류', '기존보유대수', '비고'],
    rows: [
      ['DEMO-P1', '기존 (대장 외)', 6, 'DEMO 합성'],
      ['DEMO-P2', '물류 위탁', 1 / 3, ''],
    ],
    examples: 0,
    examplesWarning: null,
    readOnly: null,
    applyHelp: '새 줄은 필수 칸(공정·분류·기존 보유대수)을 모두 채워야 들어갑니다',
    notice: null,
    ...extra,
  }
}

let calls: { method: string; url: string; body: unknown }[] = []
let data = payload()

beforeEach(() => {
  calls = []
  data = payload()
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? 'GET'
      calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : null })
      if (method === 'GET') return envelope(data)
      return envelope({ results: [], baseline: { ...data, rev: 2 }, summary: {}, changes: {}, rev: 2 })
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount(onDirty = vi.fn<(dirty: boolean) => void>()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <Baseline draftId="d1" rev={1} onApplied={() => {}} onDirty={onDirty} />
    </QueryClientProvider>,
  )
  return { view, onDirty }
}

const cell = (root: HTMLElement, r: number, c: number) => root.querySelectorAll('.cg-row:not(.cg-append)')[r]?.querySelectorAll<HTMLElement>('[role="gridcell"]')[c] as HTMLElement

async function settle() {
  await act(async () => {
    for (let k = 0; k < 8; k += 1) await Promise.resolve()
  })
}

describe('Baseline — 로컬 편집 꾸러미(B13)', () => {
  it('칸 꼴 — 「선택」 · 공정(고정 · 흐린 글) · 분류 · 기존 보유대수(「%.2f 대」) · 비고, 줄 표지 · 끝 줄, 막대(CSV 는 내려받기 등급만 · 전체 화면)', async () => {
    const { view } = mount()
    await view.findByText('DEMO-P1')
    const root = view.container
    expect([...root.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['선택', '공정', '분류', '기존 보유대수', '비고'])
    expect(cell(root, 1, 3).textContent).toBe('0.33 대')
    expect(cell(root, 0, 1).className).toContain('is-faded')
    expect(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')).toHaveLength(2)
    expect(root.querySelector('[data-testid="cg-append"]')).not.toBeNull()
    expect([...root.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))).toEqual(['줄 더하기', '칸 보이기 · 숨기기', '찾기', '전체 화면'])
    cleanup()
    data = payload({ csv: true })
    const again = mount()
    await again.view.findByText('DEMO-P1')
    expect(again.view.container.querySelector('[data-key="equipment_baseline_editor_csv"]')).not.toBeNull()
  })

  it('「편집본에 적용」 은 필수 칸을 비운 새 줄을 보내지 않는다(지금 st.data_editor 와 같음), 칸 고침은 적용 전 편집', async () => {
    const { view, onDirty } = mount()
    await view.findByText('DEMO-P1')
    const root = view.container
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    for (let k = 0; k < 4; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: 'DEMO 고침' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    fireEvent.input(input, { target: { value: 'DEMO-P3' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(view.getByTestId('equipment_baseline_apply'))
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    expect((calls.find((call) => call.method === 'PUT')?.body as { rows: unknown[] } | undefined)?.rows).toEqual([
      ['DEMO-P1', '기존 (대장 외)', 6, 'DEMO 고침'],
      ['DEMO-P2', '물류 위탁', 1 / 3, ''],
    ])
  })

  it('필수 칸이 빈 새 줄 — 빈 필수 칸(분류 · 기존 보유대수)에 표지(지금 glide 세모), 「편집본에 적용」 답의 줄이 같아도 편집표가 다시 서 그 줄이 걷힌다(11차 반박 B2)', async () => {
    const { view, onDirty } = mount()
    await view.findByText('DEMO-P1')
    const root = view.container
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    // 끝 줄 누름은 새 줄 첫 칸(「선택」)을 고른다 — 편집을 닫고 공정 칸으로 옮겨 친다.
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    fireEvent.keyDown(input, { key: 'Escape' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: 'DEMO-P3' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')).toHaveLength(3)
    expect(cell(root, 2, 1).textContent).toBe('DEMO-P3')
    // 「선택」 · 공정(친 글) · 분류 · 기존 보유대수 · 비고 — 빈 필수 칸 둘만 표지, 받은 줄 · 필수 아닌 비고는 없음.
    expect([0, 1, 2, 3, 4].map((c) => cell(root, 2, c).classList.contains('is-missing'))).toEqual([false, false, true, true, false])
    expect(root.querySelectorAll('.is-missing')).toHaveLength(2)
    fireEvent.click(view.getByTestId('equipment_baseline_apply'))
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    await waitFor(() => expect(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')).toHaveLength(2))
    expect(root.querySelectorAll('.is-missing')).toHaveLength(0)
    expect(onDirty).toHaveBeenLastCalledWith(false)
  })

  it('필수 칸이 빈 새 줄만 더한 것은 적용 전 편집이 아니다 — 탭 점 · 떠나기 확인 · 「적용 전」 표지가 서지 않는다(지금 st.data_editor 는 그 줄을 보내지 않음, 11차 반박 D6)', async () => {
    const { view, onDirty } = mount()
    await view.findByText('DEMO-P1')
    const root = view.container
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    fireEvent.keyDown(input, { key: 'Escape' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: 'DEMO-P3' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(cell(root, 2, 1).textContent).toBe('DEMO-P3')
    expect(onDirty).not.toHaveBeenCalledWith(true)
    // 필수 칸을 다 채우면 그때 적용 전 편집이다.
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '기존 (대장 외)' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '2' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
  })

  it('「선택」 으로 고른 줄의 「선택 행 삭제 → 삭제 확정」 은 남은 줄로 적용을 한 번 부른다(되살리기 단계 없음 — AE2 그대로)', async () => {
    const { view } = mount()
    await view.findByText('DEMO-P2')
    const root = view.container
    fireEvent.pointerDown(cell(root, 0, 0).querySelector('.cg-bool-box') as HTMLElement, { button: 0, clientX: 33 + 10, clientY: 32 + 10 })
    await settle()
    fireEvent.click(view.getByRole('button', { name: /선택/, expanded: false }))
    fireEvent.click(view.getByText('선택 행 삭제'))
    expect(view.getByText('기존 보유대수 1행 지움')).toBeTruthy()
    fireEvent.click(view.getByText('삭제 확정'))
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    expect((calls.find((call) => call.method === 'PUT')?.body as { rows: unknown[] } | undefined)?.rows).toEqual([['DEMO-P2', '물류 위탁', 1 / 3, '']])
  })

  it('다른 표 고침으로 판(rev)만 오르고 받은 줄이 같으면 적용 전 편집이 남는다(지금 st.data_editor 는 받은 표가 같으면 편집 상태를 지킨다)', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const onDirty = vi.fn<(dirty: boolean) => void>()
    const view = render(
      <QueryClientProvider client={client}>
        <Baseline draftId="d1" rev={1} onApplied={() => {}} onDirty={onDirty} />
      </QueryClientProvider>,
    )
    await view.findByText('DEMO-P1')
    const input = view.container.querySelector('textarea') as HTMLTextAreaElement
    for (let k = 0; k < 4; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: 'DEMO 남김' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    view.rerender(
      <QueryClientProvider client={client}>
        <Baseline draftId="d1" rev={2} onApplied={() => {}} onDirty={onDirty} />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(calls.filter((call) => call.method === 'GET')).toHaveLength(2))
    await settle()
    expect(cell(view.container, 0, 4).textContent).toBe('DEMO 남김')
    expect(onDirty).toHaveBeenLastCalledWith(true)
  })

  it('열람 등급은 같은 표를 잠근 꼴 — 작업 줄 · 「선택」 칸 · 줄 표지 · 끝 줄 없이', async () => {
    data = payload({ readOnly: '관리자부터 기존 보유대수를 고칩니다' })
    const { view } = mount()
    await view.findByText('DEMO-P1')
    const root = view.container
    expect(view.queryByTestId('equipment_baseline_apply')).toBeNull()
    expect([...root.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['공정', '분류', '기존 보유대수', '비고'])
    expect(root.querySelector('.cg-marker')).toBeNull()
    expect(root.querySelector('[data-testid="cg-append"]')).toBeNull()
    expect(root.querySelector('.cg-edit-mark')).toBeNull()
  })
})

// Purpose: 시험 — 「가용설비 설정」 Cut-off 편집표 「표 보기 ▾」(볼 컬럼 · 공정 거름 · 「보기 적용」)와 거름 동안의 잠금, st.data_editor 꼴 표(줄 표지 · 끝 줄 · 고른 줄 지우기 · 막대 · 저장 줄).
// 지금 cutoff_management 의 폼 안 render_table_view_controls 꼴 — 거름은 제출 때 표로 판정하고, 거른 동안 줄 표지 · 줄 더하기 · 지우기가 없다(num_rows fixed).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import type { CutoffPayload, CutoffRow } from './api.ts'
import { CutoffDialog, StrongWord } from './CutoffDialog.tsx'

const PAYLOAD: CutoffPayload = {
  title: '가용설비 설정',
  help: '도움말',
  heading: '#### :material/schedule: 공정별 Cut-off',
  save_help: '저장 풍선',
  fill_help: '채우기 풍선',
  rows: [
    { 공정: 'AVI', Cutoff일수: 20.8, 비고: 'DEMO 기준' },
    { 공정: 'Mold', Cutoff일수: 12.5, 비고: 'DEMO 기준' },
    { 공정: 'Packing', Cutoff일수: 5, 비고: '' },
  ],
  fingerprint: 'fp',
  missing: [],
  processes: ['AVI', 'Mold', 'Packing'],
  locked: null,
  can_save: true,
  labels: {},
  filter_labels: { Mold: '몰드' },
  missing_text: null,
  csv: { label: 'CSV 다운로드', href: '/api/v1/equipment/cutoff/process_cutoff.csv' },
}

const saved: { rows: CutoffRow[]; fingerprint: string }[] = []
// 장면마다 바꿔 끼우는 창구 답(잠김 장면 — 가정 설비 시나리오).
let payload: CutoffPayload = PAYLOAD
vi.mock('./api.ts', async (original) => ({
  ...(await original<typeof import('./api.ts')>()),
  useCutoff: () => ({ data: payload, isError: false }),
  saveCutoff: (sent: CutoffRow[], fingerprint: string) => {
    saved.push({ rows: sent, fingerprint })
    return Promise.resolve({ saved: true, message: '저장했습니다.' })
  },
}))

beforeAll(() => {
  // happy-dom 의 <dialog> 는 showModal 이 없을 수 있다 — 열림 표지만 세운다.
  const proto = HTMLDialogElement.prototype as unknown as { showModal?: () => void; close?: () => void }
  if (!proto.showModal) proto.showModal = function (this: HTMLDialogElement) { this.setAttribute('open', '') }
  if (!proto.close) proto.close = function (this: HTMLDialogElement) { this.removeAttribute('open') }
})
afterEach(cleanup)

function view() {
  const client = new QueryClient()
  return render(
    <QueryClientProvider client={client}>
      <CutoffDialog open onClose={vi.fn<() => void>()} />
    </QueryClientProvider>,
  )
}

function viewButton(): HTMLButtonElement {
  return document.querySelector('[data-key="equipment_cutoff_view_v1_view_popover"] > button') as HTMLButtonElement
}

function rows(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>('[data-testid="equipment_cutoff_table"] .cg-row:not(.cg-append)')]
}

function cells(row: HTMLElement | undefined): string[] {
  return [...(row?.querySelectorAll('[role="gridcell"]') ?? [])].map((cell) => cell.textContent ?? '')
}

function grid(): HTMLTextAreaElement {
  return document.querySelector('[data-testid="equipment_cutoff_table"] textarea') as HTMLTextAreaElement
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

function pick(testId: string, label: string, checked: boolean) {
  const box = screen.getByTestId(testId)
  fireEvent.click(box.querySelector('.eq-multi-field') as HTMLElement)
  const option = [...box.querySelectorAll('.eq-multi-option')].find((node) => node.textContent === label) as HTMLElement
  const input = option.querySelector('input') as HTMLInputElement
  if (input.checked !== checked) fireEvent.click(input)
}

describe('Cut-off 「표 보기 ▾」', () => {
  it('제출 줄 끝에 서고 볼 컬럼(비고) · 공정 거름(표시명 글자 — 보이는 글자순) · 「보기 적용」 을 싣는다', () => {
    view()
    expect(viewButton().textContent).toContain('표 보기')
    // 잠김 풍선은 브라우저 title 이 아니라 공용 풍선 부품(지금 st.popover(help=) 풍선 — aria-describedby 로 가리킴) — 거름 전에는 없다.
    expect(viewButton().getAttribute('aria-describedby')).toBeNull()
    fireEvent.click(viewButton())
    const columns = screen.getByTestId('equipment_cutoff_view_v1_columns')
    expect(columns.textContent).toContain('볼 컬럼')
    expect(columns.textContent).toContain('비고')
    const filter = screen.getByTestId('equipment_cutoff_view_v1_filter_공정')
    expect(filter.textContent).toContain('전체')
    fireEvent.click(filter.querySelector('.eq-multi-field') as HTMLElement)
    expect([...filter.querySelectorAll('.eq-multi-option')].map((node) => node.textContent)).toEqual(['AVI', 'Packing', '몰드'])
  })

  it('거름을 고르기만 하면 표는 그대로, 「보기 적용」 뒤에 줄을 거르고 줄 더하기 · 지우기를 잠근다', () => {
    view()
    fireEvent.click(viewButton())
    pick('equipment_cutoff_view_v1_filter_공정', '몰드', true)
    expect(rows()).toHaveLength(3)
    fireEvent.click(screen.getByTestId('equipment_cutoff_view_apply_v1'))
    expect(rows()).toHaveLength(1)
    expect(viewButton().textContent).toContain('표 보기 · 필터')
    expect(document.getElementById(viewButton().getAttribute('aria-describedby') ?? '')?.textContent).toContain(
      '필터가 걸려 있어 행 추가·삭제를 잠갔습니다',
    )
    // 거른 동안은 지금 num_rows fixed — 줄 표지 칸 · 끝 줄 · 막대 「줄 더하기」 가 없다.
    expect(document.querySelectorAll('[data-testid="equipment_cutoff_table"] .cg-marker')).toHaveLength(0)
    expect(document.querySelector('[data-testid="cg-append"]')).toBeNull()
    expect(document.querySelector('[data-key="equipment_cutoff_editor_add"]')).toBeNull()
  })

  it('거른 줄의 공정을 고쳐 쳐도 다음 제출 전에는 그 줄이 남는다(지금 폼 안 — 회차가 돌지 않음)', async () => {
    view()
    fireEvent.click(viewButton())
    pick('equipment_cutoff_view_v1_filter_공정', 'AVI', true)
    fireEvent.click(screen.getByTestId('equipment_cutoff_view_apply_v1'))
    const input = grid()
    act(() => input.focus())
    fireEvent.input(input, { target: { value: 'AVI-2' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(rows()).toHaveLength(1)
    expect(cells(rows()[0])[0]).toBe('AVI-2')
  })

  it('비고를 감추면 그 칸이 빠지고 공정 · Cutoff일수는 남는다', () => {
    view()
    fireEvent.click(viewButton())
    pick('equipment_cutoff_view_v1_columns', '비고', false)
    fireEvent.click(screen.getByTestId('equipment_cutoff_view_apply_v1'))
    const heads = [...document.querySelectorAll('[data-testid="equipment_cutoff_table"] [role="columnheader"]')].map((node) => node.textContent ?? '')
    expect(heads.some((text) => text.includes('비고'))).toBe(false)
    expect(heads[0]).toBe('공정')
    expect(heads[1]).toContain('Cutoff일수')
    // 감춘 칸의 값은 그대로 저장된다(보기만 좁힘).
    expect(cells(rows()[0])).toEqual(['AVI', '20.8'])
  })
})

describe('폼 꼴(지금 st.form(border=True) · 왕복 양식 CSV · NumberColumn %.1f)', () => {
  it('제출 줄 · 표가 테두리 폼 안, CSV 단추는 폼 오른쪽 위, 일수는 소수 첫째 자리 · 오른쪽 맞춤', () => {
    view()
    const form = document.querySelector('[data-key="equipment_cutoff_actions_v1"]') as HTMLElement
    expect(form.className).toBe('eq-cutoff-form')
    expect(form.querySelector('[data-key="equipment_cutoff_submit_row_v1"]')).not.toBeNull()
    expect(form.querySelector('[data-testid="equipment_cutoff_table"]')).not.toBeNull()
    const csv = form.querySelector('[data-key="equipment_cutoff_csv_v1"]') as HTMLAnchorElement
    expect(csv.getAttribute('href')).toBe('/api/v1/equipment/cutoff/process_cutoff.csv')
    expect(csv.getAttribute('download')).toBe('process_cutoff.csv')
    expect(csv.textContent).toContain('CSV 다운로드')
    expect(rows().map((row) => cells(row)[1])).toEqual(['20.8', '12.5', '5.0'])
    expect(rows()[0]?.querySelectorAll('[role="gridcell"]')[1]?.className).toContain('cg-num')
    expect(rows()[0]?.querySelectorAll('[role="gridcell"]')[0]?.className).toContain('cg-text')
    // 「표 보기 ▾」 는 제출 줄 끝(지금 equipment_cutoff_submit_row_v1 의 마지막 칸).
    const row = form.querySelector('[data-key="equipment_cutoff_submit_row_v1"]') as HTMLElement
    expect(row.lastElementChild?.getAttribute('data-key')).toBe('equipment_cutoff_view_v1_view_popover')
  })
})

describe('st.data_editor 꼴 표(지금 num_rows="dynamic" — 로컬 편집 꾸러미)', () => {
  it('줄 표지 칸 · 머리 편집 표지 · 끝 줄 · 표 위 막대(줄 더하기 · 칸 보이기 · CSV · 찾기)가 선다 — 「행 추가」 단추 · 줄 끝 휴지통은 없다', () => {
    view()
    const table = document.querySelector('[data-testid="equipment_cutoff_table"]') as HTMLElement
    expect(table.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')).toHaveLength(3)
    expect(table.querySelectorAll('[role="columnheader"] .cg-edit-mark')).toHaveLength(3)
    expect(table.querySelector('[data-testid="cg-append"]')).not.toBeNull()
    const bar = table.querySelector('[data-testid="cg-local-bar"]') as HTMLElement
    expect([...bar.querySelectorAll('button')].map((button) => button.getAttribute('aria-label'))).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기'])
    // 단추 이름은 공용 풍선(title 아님).
    expect(bar.querySelector('button[title]')).toBeNull()
    expect(document.querySelector('.eq-add-row')).toBeNull()
    expect(table.querySelector('.eq-icon-button')).toBeNull()
  })

  it('끝 줄을 누르면 빈 줄이 붙고 그 줄 첫 칸 편집기가 열린다 — 친 글이 새 줄에 든다', async () => {
    view()
    fireEvent.pointerDown(document.querySelector('[data-testid="cg-append"] .cg-append-cell') as HTMLElement, { button: 0 })
    expect(rows()).toHaveLength(4)
    const input = grid()
    expect(input.className).toContain('is-editing')
    fireEvent.input(input, { target: { value: 'DEMO 새공정' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(cells(rows()[3])).toEqual(['DEMO 새공정', '', ''])
  })

  it('줄 표지를 눌러 고른 줄은 Delete 글쇠로 지워지고, 막대 첫 단추는 그 동안 「고른 줄 지우기」 다', async () => {
    view()
    const marker = rows()[1]?.querySelector('.cg-marker') as HTMLElement
    fireEvent.pointerDown(marker, { button: 0, clientX: 5, clientY: 70 })
    const marked = rows().filter((row) => row.classList.contains('is-marked'))
    expect(marked).toHaveLength(1)
    expect(document.querySelector('[data-testid="cg-local-bar"] button')?.getAttribute('aria-label')).toBe('고른 줄 지우기')
    fireEvent.keyDown(grid(), { key: 'Delete' })
    expect(rows().map((row) => cells(row)[0])).toEqual(['AVI', 'Packing'])
    expect(document.querySelector('[data-testid="cg-local-bar"] button')?.getAttribute('aria-label')).toBe('줄 더하기')
  })

  it('「Cut-off 저장」 은 표의 지금 값(고친 칸 · 더한 줄)을 초안을 세운 저장본 지문과 함께 보낸다', async () => {
    saved.length = 0
    view()
    const input = grid()
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'Tab' })
    fireEvent.input(input, { target: { value: '21.5' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(screen.getByTestId('equipment_cutoff_save'))
    await settle()
    expect(saved).toHaveLength(1)
    expect(saved[0]?.fingerprint).toBe('fp')
    expect(saved[0]?.rows[0]).toEqual({ 공정: 'AVI', Cutoff일수: 21.5, 비고: 'DEMO 기준' })
    expect(saved[0]?.rows).toHaveLength(3)
  })
})

describe('거른 채 저장(지금 폼 안 보기 — 보이지 않는 행도 저장에 든다)', () => {
  it('공정 거름을 건 채 거른 줄만 고쳐 저장해도 세 줄을 모두 보낸다', async () => {
    saved.length = 0
    view()
    fireEvent.click(viewButton())
    pick('equipment_cutoff_view_v1_filter_공정', 'AVI', true)
    fireEvent.click(screen.getByTestId('equipment_cutoff_view_apply_v1'))
    expect(rows()).toHaveLength(1)
    const input = grid()
    act(() => input.focus())
    fireEvent.keyDown(input, { key: 'Tab' })
    fireEvent.input(input, { target: { value: '30' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    fireEvent.click(screen.getByTestId('equipment_cutoff_save'))
    await settle()
    expect(saved).toHaveLength(1)
    expect(saved[0]?.rows.map((row) => [row.공정, row.Cutoff일수])).toEqual([
      ['AVI', 30],
      ['Mold', 12.5],
      ['Packing', 5],
    ])
  })
})

describe('잠긴 Cut-off 창 맨 표(지금 st.dataframe — 가정 설비 시나리오)', () => {
  it('읽기 꼴 — 줄 표지 · 끝 줄 · 편집 표지 없이 막대는 칸 보이기 · CSV · 찾기, 잠김 까닭은 ⓘ 공용 풍선', () => {
    payload = { ...PAYLOAD, locked: '가정 설비 시나리오에서는 Cut-off 를 고치지 않습니다.' }
    try {
      view()
      const table = document.querySelector('[data-testid="equipment_cutoff_table"]') as HTMLElement
      expect(table.querySelector('.cg-marker')).toBeNull()
      expect(table.querySelector('[data-testid="cg-append"]')).toBeNull()
      expect(table.querySelector('.cg-edit-mark')).toBeNull()
      const bar = table.querySelector('[data-testid="cg-local-bar"]') as HTMLElement
      expect([...bar.querySelectorAll('button')].map((button) => button.getAttribute('aria-label'))).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기'])
      const caption = document.querySelector('.capa-caption') as HTMLElement
      expect(caption.getAttribute('title')).toBeNull()
      // 표지 한 마디와 왕복 양식 CSV 는 한 줄(지금 가로 칸 — 표지 왼쪽 · CSV 오른쪽 끝)이고 표는 그 아래다.
      const row = caption.parentElement as HTMLElement
      expect(row.className).toBe('eq-cutoff-lockrow')
      expect(row.nextElementSibling).toBe(table)
      expect(caption.querySelector('button[data-help]')).not.toBeNull()
      // 까닭 글은 지금 st.caption(help=) 처럼 마크다운 풍선이다 — 맨 글 풍선(markdown={false})은 닫힌 동안에도 숨은 글 상자를 둔다.
      expect(caption.querySelector('[role="tooltip"]')).toBeNull()
      expect(caption.querySelector('button[data-help]')?.getAttribute('aria-describedby')).toBeNull()
      expect(document.querySelector('[data-key="equipment_cutoff_submit_row_v1"]')).toBeNull()
    } finally {
      payload = PAYLOAD
    }
  })
})

describe('Cut-off 를 적지 않은 공정 글', () => {
  it('「빠집니다」 만 굵게 — 이름 목록의 물결표 · 별표는 글자 그대로(지금 st.warning 「**빠집니다**」 · literal_names)', () => {
    const drawn = render(<StrongWord text="공정 1개는 산출에서 빠집니다 — A~B*C" word="빠집니다" />)
    expect(drawn.container.querySelector('strong')?.textContent).toBe('빠집니다')
    expect(drawn.container.textContent).toBe('공정 1개는 산출에서 빠집니다 — A~B*C')
    cleanup()
    expect(render(<StrongWord text="그대로" word={null} />).container.innerHTML).toBe('그대로')
  })
})

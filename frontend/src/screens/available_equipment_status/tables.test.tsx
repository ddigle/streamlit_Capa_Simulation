// Purpose: 비가동 일정 작은 편집표(로컬 편집 꾸러미 — 지금 st.data_editor 꼴) — 적용 전 편집 표지(필수 칸 빈 새 줄만이면 서지 않음) · 「편집본에 적용」 이 필수 칸 빈 새 줄을 빼고 보냄 · 고른 행 삭제 확인 줄 · 거름(요청 · 적용 보기)이 남는 때와 요청 보기가 적용 보기가 되는 때 · 열람 · 낡은 세션 잠금 · 막대.
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { createRef, type MutableRefObject } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { screenValues } from '../../state/screenValues.ts'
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
  // 거름(요청 · 적용 보기)은 화면 값이라 시험마다 비운다.
  screenValues.setState({ values: {} })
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

/** 편집표 칸 — 보기 줄 r · 칸 c(「선택」 칸 0 부터). */
function cell(root: HTMLElement, r: number, c: number): HTMLElement {
  return root.querySelectorAll('.cg-row:not(.cg-append)')[r]?.querySelectorAll<HTMLElement>('[role="gridcell"]')[c] as HTMLElement
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 8; k += 1) await Promise.resolve()
  })
}

/** 지금 칸에서 오른쪽으로 n 칸 옮겨 글을 적고 Enter. */
async function typeAt(root: HTMLElement, right: number, text: string) {
  const input = root.querySelector('[data-testid="equipment_downtime_table"] textarea') as HTMLTextAreaElement
  for (let k = 0; k < right; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
  fireEvent.input(input, { target: { value: text } })
  fireEvent.keyDown(input, { key: 'Enter' })
  await settle()
  return input
}

/** 보이는 표 줄 수(끝 줄 빼고). */
function shownRows(root: HTMLElement): string[] {
  return [...root.querySelectorAll('[data-testid="equipment_downtime_table"] .cg-row:not(.cg-append)')].map(
    (row) => row.querySelectorAll('[role="gridcell"]')[1]?.textContent ?? '',
  )
}

/** 「표 보기 ▾」 를 열어 설비명 거름에 그 이름을 켠다(「보기 적용」 없이 — 요청 보기만). */
function chooseName(view: ReturnType<typeof render>, name: string) {
  fireEvent.click(view.getByRole('button', { name: /표 보기/ }))
  const box = view.getByTestId('equipment_downtime_view_filter_설비명')
  fireEvent.click(box.querySelector('.eq-multi-field') as HTMLElement)
  const option = [...box.querySelectorAll('.eq-multi-option')].find((node) => node.textContent === name)
  fireEvent.click(option?.querySelector('input') as HTMLInputElement)
}

describe('DowntimeTable', () => {
  it('칸을 고치면 적용 전 편집이 되고, 적용은 필수 칸 빈 새 줄을 빼고 표 통째로 보낸다', async () => {
    const { view, flushRef, onDirty } = mount()
    await view.findByText('DEMO-01')
    const root = view.container
    await typeAt(root, 5, 'DEMO 고침')
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
    // 표 안 끝 줄로 빈 줄을 더한다(지금 trailing row) — 필수 칸이 비어 보내지 않는다.
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    fireEvent.keyDown(root.querySelector('textarea') as HTMLTextAreaElement, { key: 'Escape' })
    await settle()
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

  it('필수 칸이 빈 새 줄만 더한 것은 적용 전 편집이 아니다 — 탭 점 · 떠나기 확인이 서지 않는다(지금 st.data_editor 는 그 줄을 보내지 않음, 11차 반박 D6)', async () => {
    const { view, flushRef, onDirty } = mount()
    await view.findByText('DEMO-01')
    const root = view.container
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    fireEvent.keyDown(root.querySelector('textarea') as HTMLTextAreaElement, { key: 'Escape' })
    await typeAt(root, 3, '2026-11-20')
    await settle()
    expect(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')).toHaveLength(3)
    expect(onDirty).not.toHaveBeenCalledWith(true)
    expect(flushRef.current?.()).toBeNull()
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
    await view.findByText('DEMO-01')
    await typeAt(view.container, 5, '늦은 고침')
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true))
    fireEvent.click(view.getByText('편집본에 적용'))
    expect(await view.findByText('DEMO-01-R')).toBeTruthy()
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(false))
    expect(reads).toBe(2)
  })

  it('고른 행 삭제는 「선택」 불 칸으로 고르고 확인 줄을 세우며 「삭제 확정」 이 업무 키로 보낸다 — 「선택」 만 고른 것은 적용 전 편집이 아니다', async () => {
    const { view, onDirty } = mount()
    await view.findByText('DEMO-02')
    const root = view.container
    fireEvent.pointerDown(cell(root, 1, 0).querySelector('.cg-bool-box') as HTMLElement, { button: 0, clientX: 33 + 10, clientY: 32 + 31 + 10 })
    await settle()
    expect(cell(root, 1, 0).querySelector('.cg-bool-box')?.hasAttribute('data-on')).toBe(true)
    expect(onDirty).not.toHaveBeenLastCalledWith(true)
    fireEvent.click(view.getByRole('button', { name: /선택/, expanded: false }))
    fireEvent.click(view.getByText('선택 행 삭제'))
    expect(view.getByText('비가동 일정 1건 지움')).toBeTruthy()
    fireEvent.click(view.getByText('삭제 확정'))
    await waitFor(() => expect(calls.some((call) => call.url.endsWith('/delete'))).toBe(true))
    const sent = calls.find((call) => call.url.endsWith('/delete'))?.body as { keys: string[][] } | undefined
    expect(sent?.keys).toEqual([['DEMO-02', '공사', '2026-11-05']])
  })

  it('표는 지금 st.data_editor 꼴 — 줄 표지 · 끝 줄 · 머리 편집 표지, 「선택」 · 설비명 고정 칸(설비명 흐린 글), 막대(줄 더하기 · 칸 보이기 · 찾기 · 전체 화면 — CSV 는 등급 판 csv 가 켤 때만)', async () => {
    const { view } = mount()
    await view.findByText('DEMO-01')
    const root = view.container
    expect([...root.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['선택', '설비명', '비가동유형', '시작일', '종료일', '상세사유', '비고'])
    expect(root.querySelectorAll('[role="columnheader"] .cg-edit-mark')).toHaveLength(7)
    expect(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker').length).toBe(2)
    expect(root.querySelector('[data-testid="cg-append"]')).not.toBeNull()
    expect(cell(root, 0, 1).className).toContain('is-faded')
    expect(cell(root, 0, 1).className).toContain('cg-frozen-last')
    const labels = () => [...root.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))
    expect(labels()).toEqual(['줄 더하기', '칸 보이기 · 숨기기', '찾기', '전체 화면'])
    cleanup()
    reply = () => envelope({ table: table({ csv: true }), ...side })
    const withCsv = mount()
    await withCsv.view.findByText('DEMO-01')
    expect([...withCsv.view.container.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))).toContain('CSV 내려받기')
  })

  it('「모두 선택」 은 요청 보기에 맞는 줄의 「선택」 칸을 켜고 「보기 적용」 이면 풀린다, 거른 동안은 줄 표지 · 끝 줄이 없다', async () => {
    const { view } = mount()
    await view.findByText('DEMO-01')
    const root = view.container
    fireEvent.click(view.getByText('모두 선택'))
    await settle()
    expect([0, 1].map((r) => cell(root, r, 0).querySelector('.cg-bool-box')?.hasAttribute('data-on'))).toEqual([true, true])
    fireEvent.click(view.getByRole('button', { name: /표 보기/ }))
    fireEvent.click(view.getByText('보기 적용'))
    await settle()
    expect([0, 1].map((r) => cell(root, r, 0).querySelector('.cg-bool-box')?.hasAttribute('data-on'))).toEqual([false, false])
  })

  it('「편집본에 적용」 으로 표가 새로 서도 고른 줄(「선택」)은 업무 키로 남는다 — 「삭제 확정」 이면 풀린다', async () => {
    reply = (method) => envelope({ table: table(method === 'PUT' ? { version: 'v1', rows: [['DEMO-01', '고장', '2026-11-03', '', 'DEMO 고침', ''], table().rows[1]!] } : {}), ...side })
    const { view } = mount()
    await view.findByText('DEMO-02')
    const root = view.container
    fireEvent.pointerDown(cell(root, 1, 0).querySelector('.cg-bool-box') as HTMLElement, { button: 0, clientX: 33 + 10, clientY: 32 + 31 + 10 })
    await settle()
    await typeAt(root, 5, 'DEMO 고침')
    fireEvent.click(view.getByText('편집본에 적용'))
    await view.findByText('DEMO 고침')
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    await settle()
    expect([0, 1].map((r) => cell(root, r, 0).querySelector('.cg-bool-box')?.hasAttribute('data-on'))).toEqual([false, true])
  })

  it('거름(요청 보기)은 표 고르기를 다녀와도(부품이 내려갔다 다시 섬) 남고, 다녀온 것만으로는 표가 거르지 않는다 — 지금 거름 칸 값 · 적용 보기 세션 칸(두 앱 장면 w12-avail-undo legs L1)', async () => {
    const first = mount()
    await first.view.findByText('DEMO-02')
    chooseName(first.view, 'DEMO-01')
    await settle()
    expect(shownRows(first.view.container)).toEqual(['DEMO-01', 'DEMO-02'])
    first.view.unmount()
    const again = mount()
    await again.view.findByText('DEMO-02')
    await settle()
    expect(shownRows(again.view.container)).toEqual(['DEMO-01', 'DEMO-02'])
    const button = again.view.getByRole('button', { name: /표 보기/ })
    expect(button.textContent).not.toContain('필터')
    fireEvent.click(button)
    expect(again.view.getByTestId('equipment_downtime_view_filter_설비명').querySelector('.eq-chip')?.textContent).toBe('DEMO-01')
  })

  it('「편집본에 적용」 뒤에는 요청 보기가 적용 보기가 된다 — 표가 거르고 단추가 「표 보기 · 필터」(지금 _remember_edits → _clear_editors, legs L2)', async () => {
    reply = (method) => envelope({ table: table(method === 'PUT' ? { version: 'v1' } : {}), ...side })
    const { view } = mount()
    await view.findByText('DEMO-02')
    chooseName(view, 'DEMO-01')
    await settle()
    expect(shownRows(view.container)).toEqual(['DEMO-01', 'DEMO-02'])
    fireEvent.click(view.getByText('편집본에 적용'))
    await waitFor(() => expect(calls.some((call) => call.method === 'PUT')).toBe(true))
    await settle()
    expect(shownRows(view.container)).toEqual(['DEMO-01'])
    expect(view.getByRole('button', { name: /표 보기/ }).textContent).toContain('필터')
  })

  it('「삭제 확정」 은 적용 보기를 그대로 두고, 표 밖에서 편집본이 바뀐 뒤(epoch) 다시 읽으면 요청 보기가 적용 보기가 된다(지금 일괄 삭제는 _store_changed_buffer 만 · 되살리기는 _drop_changed_editors — legs L3)', async () => {
    reply = (_method, url) =>
      url.endsWith('/delete')
        ? envelope({ table: table({ version: 'v1', rows: [table().rows[1]!], keys: [table().keys[1]!] }), ...side, deleted: 1, notices: [] })
        : envelope({ table: table(), ...side })
    const flushRef = createRef<(() => Unapplied | null) | null>() as MutableRefObject<(() => Unapplied | null) | null>
    const view = render(<DowntimeTable draftId="d1" epoch={0} onSide={() => {}} onDirty={() => {}} flushRef={flushRef} />)
    await view.findByText('DEMO-02')
    chooseName(view, 'DEMO-01')
    fireEvent.click(view.getByText('모두 선택'))
    await settle()
    fireEvent.click(view.getByRole('button', { name: /선택/, expanded: false }))
    fireEvent.click(view.getByText('선택 행 삭제'))
    fireEvent.click(view.getByText('삭제 확정'))
    await waitFor(() => expect(calls.some((call) => call.url.endsWith('/delete'))).toBe(true))
    await settle()
    expect(shownRows(view.container)).toEqual(['DEMO-02'])
    view.rerender(<DowntimeTable draftId="d1" epoch={1} onSide={() => {}} onDirty={() => {}} flushRef={flushRef} />)
    await waitFor(() => expect(shownRows(view.container)).toEqual(['DEMO-01']))
    expect(view.getByRole('button', { name: /표 보기/ }).textContent).toContain('필터')
  })

  it('낡은 세션은 표 칸을 모두 잠근 흐린 글 · 줄 수 고정(줄 표지 · 끝 줄 없음) — 「선택」 칸만 고친다', async () => {
    reply = () => envelope({ table: table({ stale: true, staleLock: '낡은 세션', deleteLock: '낡은 세션' }), ...side })
    const { view } = mount()
    await view.findByText('DEMO-01')
    const root = view.container
    expect(root.querySelector('.cg-marker')).toBeNull()
    expect(root.querySelector('[data-testid="cg-append"]')).toBeNull()
    expect([...root.querySelectorAll('[role="columnheader"]')].map((head) => Boolean(head.querySelector('.cg-edit-mark')))).toEqual([true, false, false, false, false, false, false])
    expect(cell(root, 0, 4).className).toContain('is-faded')
    const input = await typeAt(root, 5, '안 들어감')
    expect(input.className).not.toContain('is-editing')
    expect(cell(root, 0, 5).textContent).toBe('')
  })

  it('열람 등급은 같은 표를 잠근 채 — 작업 줄 · 「선택」 칸 · 줄 더하기 없이 「표 보기」 만', async () => {
    reply = () => envelope({ table: table({ readOnly: '실무자부터 비가동 일정을 저장할 수 있습니다' }), ...side })
    const { view } = mount()
    expect(await view.findByText('DEMO-01')).toBeTruthy()
    expect(view.queryByText('편집본에 적용')).toBeNull()
    expect([...view.container.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).not.toContain('선택')
    expect(view.container.querySelector('.cg-marker')).toBeNull()
    expect(view.container.querySelector('[data-testid="cg-append"]')).toBeNull()
    expect(view.getByText('표 보기')).toBeTruthy()
  })
})

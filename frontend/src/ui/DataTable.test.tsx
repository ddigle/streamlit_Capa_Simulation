// Purpose: 시험 — 읽기 표 도구 막대(지금 st.dataframe 막대 차례 · 빈 표 · 팝오버 안 표 · 칸 판 여는 초점 · 서버 CSV 를 정렬 차례로 잇기 · 전체 화면).
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { markTableCsv } from '../api/client.ts'
import type { TableBlock } from '../api/types.ts'
import { blockPointer, DataTable } from './DataTable.tsx'
import { Popover } from './stlike/stlike.tsx'

const TABLE: TableBlock = {
  columns: [
    { name: '이름', label: '이름', kind: 'text', align: 'left' },
    { name: '수', label: '수', kind: 'number', align: 'right' },
  ],
  rows: [
    [
      { value: '나', text: '나' },
      { value: 3, text: '3' },
    ],
    [
      { value: '가', text: '가' },
      { value: 1, text: '1' },
    ],
    [
      { value: '다', text: '다' },
      { value: 2, text: '2' },
    ],
  ],
  height: 'content',
}
const EMPTY: TableBlock = { ...TABLE, rows: [] }
const CSV = { src: '/views/scenario-management/equipment?eq=a%3Ab', ptr: blockPointer('scenario_management@설비 시나리오/scenarios') }

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let saved: Blob[] = []
let names: string[] = []
const lines = { name: '2026-12-04T01-02_export.csv', head: '﻿이름,수\n', rows: ['나,3\n', '가,1\n', '다,2\n'] }

beforeEach(() => {
  saved = []
  names = []
  vi.stubGlobal('fetch', vi.fn(async () => envelope(lines)))
  vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => {
    saved.push(blob as Blob)
    return 'blob:capa-test'
  })
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined)
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    names.push(this.download)
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function tools(container: HTMLElement): string[] {
  return [...container.querySelectorAll('.capa-table-tools .capa-tool')].map((item) => item.getAttribute('aria-label') ?? '')
}

describe('읽기 표 도구 막대', () => {
  it('지금 막대 차례 — 칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면, CSV 자리가 없으면 내려받기가 없다', () => {
    const view = render(<DataTable screen="s" name="t" table={TABLE} csv={CSV} />)
    expect(tools(view.container)).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    cleanup()
    const plain = render(<DataTable screen="s" name="t" table={TABLE} csv={null} />)
    expect(tools(plain.container)).toEqual(['칸 보이기 · 숨기기', '찾기', '전체 화면'])
  })

  it('빈 표는 전체 화면만, 팝오버 · 창 안 표는 전체 화면이 없다', () => {
    const view = render(<DataTable screen="s" name="t" table={EMPTY} csv={CSV} />)
    expect(tools(view.container)).toEqual(['전체 화면'])
    cleanup()
    const inside = render(<DataTable screen="s" name="t" table={TABLE} csv={CSV} fullscreen={false} />)
    expect(tools(inside.container)).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기'])
    expect(inside.container.querySelector('dialog')).toBeNull()
  })

  it('칸 보이기 · 숨기기 — 「모두 고르기」 · 칸마다 체크, 끈 칸은 표 · 찾기에서 빠지고 내려받기에 hide 로 실린다(지금 Show/hide columns)', async () => {
    const view = render(<DataTable screen="s" name="pick" table={TABLE} csv={CSV} />)
    fireEvent.click(view.getByLabelText('칸 보이기 · 숨기기'))
    // 판이 열린 동안 막대는 마우스가 떠나도 선다(찾기 · 전체 화면처럼).
    expect(view.container.querySelector('.capa-table-tools')?.hasAttribute('data-open')).toBe(true)
    const menu = view.container.querySelector('.capa-table-pick-menu') as HTMLElement
    expect([...menu.querySelectorAll('label')].map((row) => row.textContent)).toEqual(['모두 고르기', '(index)', '이름', '수'])
    fireEvent.click(view.getByRole('checkbox', { name: '수', hidden: true }))
    expect([...view.container.querySelectorAll('thead th')].map((th) => th.textContent)).toEqual(['이름'])
    expect((view.getByRole('checkbox', { name: '모두 고르기', hidden: true }) as HTMLInputElement).indeterminate).toBe(true)
    fireEvent.mouseDown(document.body)
    expect(view.container.querySelector('.capa-table-pick-menu')).toBeNull()
    // 판 안 Esc 는 판만 닫고 기본 동작을 막는다(전체 화면 cancel 로 번지지 않게) — 초점은 칸 단추로.
    fireEvent.click(view.getByLabelText('칸 보이기 · 숨기기'))
    const box = view.getByRole('checkbox', { name: '이름', hidden: true })
    box.focus()
    expect(fireEvent.keyDown(box, { key: 'Escape' })).toBe(false)
    expect(view.container.querySelector('.capa-table-pick-menu')).toBeNull()
    expect(document.activeElement).toBe(view.getByLabelText('칸 보이기 · 숨기기'))
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())
    const url = new URL(vi.mocked(fetch).mock.calls[0]?.[0] as string, 'http://capa.test')
    expect(url.searchParams.getAll('hide')).toEqual(['수'])
  })

  it('칸 판을 열면 초점이 판 자체에 서고(지금 st.dataframe 칸 판), 판에서 Tab 은 첫 칸 · Shift+Tab 은 끝 칸, Esc 는 판만 닫고 칸 단추로 — 전체 화면 안에서도 전체 화면은 남는다', () => {
    HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
      this.setAttribute('open', '')
    }
    const view = render(<DataTable screen="s" name="focus" table={TABLE} csv={CSV} />)
    const toggle = view.getByLabelText('칸 보이기 · 숨기기')
    for (const full of [false, true]) {
      if (full) fireEvent.click(view.getByLabelText('전체 화면'))
      toggle.focus()
      fireEvent.click(toggle)
      const menu = view.container.querySelector('.capa-table-pick-menu') as HTMLElement
      expect([full, document.activeElement === menu]).toEqual([full, true])
      const boxes = [...menu.querySelectorAll<HTMLInputElement>('input')]
      // 막았으면 false — 판 자체에서 Shift+Tab 은 끝 칸, Tab 은 첫 칸(판 밖으로 나가지 않음).
      expect(fireEvent.keyDown(menu, { key: 'Tab', shiftKey: true })).toBe(false)
      expect(document.activeElement).toBe(boxes[boxes.length - 1])
      menu.focus()
      expect(fireEvent.keyDown(menu, { key: 'Tab' })).toBe(false)
      expect(document.activeElement).toBe(boxes[0])
      menu.focus()
      expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
      expect(view.container.querySelector('.capa-table-pick-menu')).toBeNull()
      expect(document.activeElement).toBe(toggle)
      // 전체 화면 안이면 전체 화면은 남는다(판 Esc 가 전체 화면 닫기로 번지지 않음).
      expect([full, Boolean(view.queryByLabelText('전체 화면 닫기'))]).toEqual([full, full])
    }
  })

  it('팝오버 판 안 읽기 표(전체 화면 없음) — 칸 판을 열고 판 자체에서 누른 Esc 는 칸 판만 닫고 둘레 판은 남는다', () => {
    const view = render(
      <Popover label="보유 공정">
        <DataTable screen="s" name="host" table={TABLE} csv={null} fullscreen={false} />
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: '보유 공정' }))
    const toggle = view.getByLabelText('칸 보이기 · 숨기기')
    toggle.focus()
    fireEvent.click(toggle)
    const menu = view.container.querySelector('.capa-table-pick-menu') as HTMLElement
    expect(document.activeElement).toBe(menu)
    expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
    expect(view.container.querySelector('.capa-table-pick-menu')).toBeNull()
    expect(document.activeElement).toBe(toggle)
    // 둘레 판(보유 공정)은 열린 채 — 읽기 표가 남아 있다.
    expect(view.getByLabelText('칸 보이기 · 숨기기')).toBe(toggle)
  })

  it('「(index)」 — 처음은 꺼져 「모두 고르기」 가 일부, 켜면 앞에 색인 칸(줄 차례 · 덩이가 실은 색인)이 서고 정렬 · 내려받기(index=1)에 든다(지금 판)', async () => {
    const view = render(<DataTable screen="s" name="idx" table={TABLE} csv={CSV} />)
    fireEvent.click(view.getByLabelText('칸 보이기 · 숨기기'))
    const all = view.getByRole('checkbox', { name: '모두 고르기', hidden: true }) as HTMLInputElement
    const index = view.getByRole('checkbox', { name: '(index)', hidden: true }) as HTMLInputElement
    expect([all.checked, all.indeterminate, index.checked]).toEqual([false, true, false])
    fireEvent.click(index)
    expect([...view.container.querySelectorAll('tbody tr')].map((row) => row.textContent)).toEqual(['0나3', '1가1', '2다2'])
    expect([all.checked, all.indeterminate]).toEqual([true, false])
    // 색인 머리를 두 번 누르면 색인 내림차순.
    const head = view.container.querySelector('thead th[data-index] button') as HTMLElement
    fireEvent.click(head)
    fireEvent.click(head)
    expect([...view.container.querySelectorAll('tbody td[data-index]')].map((cell) => cell.textContent)).toEqual(['2', '1', '0'])
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())
    const url = new URL(vi.mocked(fetch).mock.calls[0]?.[0] as string, 'http://capa.test')
    expect(url.searchParams.get('index')).toBe('1')
    cleanup()
    const given: TableBlock = { ...TABLE, frame_index: [{ value: 7, text: '7' }, { value: 3, text: '3' }, { value: 11, text: '11' }] }
    const named = render(<DataTable screen="s" name="idx2" table={given} />)
    fireEvent.click(named.getByLabelText('칸 보이기 · 숨기기'))
    fireEvent.click(named.getByRole('checkbox', { name: '(index)', hidden: true }))
    expect([...named.container.querySelectorAll('tbody td[data-index]')].map((cell) => cell.textContent)).toEqual(['7', '3', '11'])
  })

  it('칸 판은 창에 고정해 단추 오른쪽 끝 아래 5px 에 서고, 아래 자리가 판보다 좁고 위가 더 넓으면 단추 위로 뒤집힌다(지금 판)', () => {
    const rect = (top: number, right: number, width: number, height: number) =>
      ({ top, bottom: top + height, left: right - width, right, width, height, x: right - width, y: top, toJSON: () => ({}) }) as DOMRect
    vi.stubGlobal('innerHeight', 900)
    vi.spyOn(HTMLButtonElement.prototype, 'getBoundingClientRect').mockImplementation(() => rect(240, 1316, 28, 26))
    vi.spyOn(HTMLFieldSetElement.prototype, 'getBoundingClientRect').mockImplementation(() => rect(0, 114, 114, 264))
    const view = render(<DataTable screen="s" name="flip" table={TABLE} csv={CSV} />)
    fireEvent.click(view.getByLabelText('칸 보이기 · 숨기기'))
    const menu = view.container.querySelector('.capa-table-pick-menu') as HTMLElement
    expect([menu.style.top, menu.style.left, menu.hasAttribute('data-up')]).toEqual(['271px', '1202px', false])
    const toggle = view.container.querySelector('[data-key="s_flip_columns"]') as HTMLElement
    fireEvent.click(toggle)
    vi.stubGlobal('innerHeight', 415)
    fireEvent.click(toggle)
    const up = view.container.querySelector('.capa-table-pick-menu') as HTMLElement
    expect([up.style.top, up.hasAttribute('data-up')]).toEqual(['-29px', true])
  })

  it('CSV 는 서버 줄을 지금 정렬 차례로 잇고 서버가 준 이름으로 내려받는다', async () => {
    const view = render(<DataTable screen="s" name="sorted" table={TABLE} csv={CSV} />)
    // 「수」 머리를 한 번 — 오름차순(1 · 2 · 3).
    fireEvent.click(view.getByText('수'))
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(saved).toHaveLength(1))
    const fetched = vi.mocked(fetch).mock.calls[0]?.[0] as string
    const url = new URL(fetched, 'http://capa.test')
    expect(url.pathname).toBe('/api/v1/tables/csv')
    expect(url.searchParams.get('src')).toBe(CSV.src)
    expect(url.searchParams.get('ptr')).toBe('/blocks/scenario_management@설비 시나리오~1scenarios')
    expect(await saved[0]?.text()).toBe('﻿이름,수\n가,1\n다,2\n나,3\n')
    expect(names).toEqual(['2026-12-04T01-02_export.csv'])
  })

  it('화면이 든 표 지문을 함께 보내고, 그 사이 표가 바뀌어 거절(409 table_moved)되면 알림(FL-03)을 띄우고 그 화면 값을 다시 받는다', async () => {
    const { QueryClient, QueryClientProvider } = await import('@tanstack/react-query')
    const { alertsStore, notePage, visibleRows, NO_FILTER } = await import('../state/alerts.ts')
    // 바깥 틀(표 도구 막대)이 넣는 알림도 지금 보는 화면에 달린다(지금 alerts.note_page — D3).
    notePage({ title: '가용설비 현황', href: 'available_equipment_status' })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const marked = { src: CSV.src, ptr: CSV.ptr, sum: 'a1b2' }
    const other = { blocks: { x: 1 } }
    client.setQueryData(['view', 'held'], { blocks: { t: { ...TABLE, csv: marked } } })
    client.setQueryData(['view', 'other'], other)
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const before = alertsStore.getState().rows.length
    vi.mocked(fetch).mockImplementation(
      async () =>
        new Response(JSON.stringify({ data: null, error: 'table_moved', message: '표가 그 사이 바뀌었습니다.' }), {
          status: 409,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        }),
    )
    const view = render(
      <QueryClientProvider client={client}>
        <DataTable screen="s" name="moved" table={{ ...TABLE, csv: marked }} />
      </QueryClientProvider>,
    )
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(invalidate).toHaveBeenCalled())
    const fetched = vi.mocked(fetch).mock.calls[0]?.[0] as string
    expect(new URL(fetched, 'http://capa.test').searchParams.get('sum')).toBe('a1b2')
    expect(saved).toHaveLength(0)
    const added = alertsStore.getState().rows.slice(before)
    expect(added.map((row) => [row.code, row.level, row.short])).toEqual([['FL-03', 'check', '표가 그 사이 바뀌었습니다.']])
    expect(added.map((row) => [row.page, row.href])).toEqual([['가용설비 현황', 'available_equipment_status']])
    const shown = visibleRows(alertsStore.getState().rows, { ...NO_FILTER, page: '가용설비 현황' })
    expect(shown.map((row) => row.id)).toContain(added[0]?.id)
    notePage({ title: '', href: '' })
    const predicate = invalidate.mock.calls[0]?.[0]?.predicate
    const queries = client.getQueryCache().getAll()
    expect(queries.filter((query) => predicate?.(query)).map((query) => query.queryKey)).toEqual([['view', 'held']])
  })

  it('CSV 자리를 따로 준 표도 그 표가 실은 지문(csv_sum)을 함께 보낸다', async () => {
    const view = render(<DataTable screen="s" name="given" table={{ ...TABLE, csv_sum: 'beef' }} csv={CSV} />)
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(saved).toHaveLength(1))
    const fetched = vi.mocked(fetch).mock.calls[0]?.[0] as string
    expect(new URL(fetched, 'http://capa.test').searchParams.get('sum')).toBe('beef')
  })

  it('거절(403)이면 내려받지 않는다', async () => {
    vi.mocked(fetch).mockImplementation(async () => envelope(null, 403))
    const view = render(<DataTable screen="s" name="refused" table={TABLE} csv={CSV} />)
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled())
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(saved).toHaveLength(0)
  })

  it('전체 화면 단추는 누를 때마다 닫기 단추로 바뀌고 표는 제자리다', () => {
    const view = render(<DataTable screen="s" name="full" table={TABLE} csv={CSV} label="표" />)
    fireEvent.click(view.getByLabelText('전체 화면'))
    expect(view.getByLabelText('전체 화면 닫기')).toBeTruthy()
    expect(view.container.querySelector('[data-testid=table-full]')?.getAttribute('data-full')).toBe('true')
    fireEvent.click(view.getByLabelText('전체 화면 닫기'))
    expect(view.getByLabelText('전체 화면')).toBeTruthy()
    expect(view.container.querySelector('[data-testid=table-full]')?.hasAttribute('data-full')).toBe(false)
  })

  // shell-17 fullscreen-trap (나)가 뒤집음 — 결정 9(지금 Streamlit — 초점이 문서로 빠짐)에서 벗어나 열면 팝업 칸 · 닫으면 「전체 화면」 단추.
  it('전체 화면을 열면 초점은 팝업 칸(dialog), 닫으면 「전체 화면」 단추로 돌아온다(shell-17)', () => {
    // 브라우저처럼 showModal 은 첫 단추에, close 는 연 단추에 초점을 둔다.
    const opened = new WeakMap<HTMLDialogElement, Element | null>()
    const showModal = vi.spyOn(HTMLDialogElement.prototype, 'showModal').mockImplementation(function (this: HTMLDialogElement) {
      opened.set(this, document.activeElement)
      this.setAttribute('open', '')
      this.querySelector<HTMLElement>('button')?.focus()
    })
    const close = vi.spyOn(HTMLDialogElement.prototype, 'close').mockImplementation(function (this: HTMLDialogElement) {
      this.removeAttribute('open')
      ;(opened.get(this) as HTMLElement | null)?.focus()
    })
    const view = render(<DataTable screen="s" name="full" table={TABLE} csv={CSV} label="표" />)
    const button = view.getByLabelText('전체 화면')
    button.focus()
    fireEvent.click(button)
    expect(document.activeElement).toBe(view.container.querySelector('dialog.capa-table-dialog'))
    fireEvent.click(view.getByLabelText('전체 화면 닫기'))
    expect(document.activeElement).toBe(view.getByLabelText('전체 화면'))
    showModal.mockRestore()
    close.mockRestore()
  })
})

describe('서버 칸 글 CSV · 줄 표지(Qual 계산기 결과처럼 POST 로 받는 표)', () => {
  it('csv_cells 표는 보이는 칸 · 정렬 차례로 이어 Streamlit 이름으로 내려받고, 색인을 켜면 앞 칸이 색인이다', async () => {
    const cells = { head: ['이름', '수'], rows: [['나', '3'], ['가', '1'], ['"다,라"', '2']] }
    const view = render(<DataTable screen="s" name="cells" table={{ ...TABLE, csv_cells: cells }} />)
    expect(tools(view.container)).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    fireEvent.click(view.getByText('수'))
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    expect(await saved[0]?.text()).toBe('\uFEFF이름,수\n가,1\n"다,라",2\n나,3\n')
    expect(names[0]).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}_export\.csv$/)
    fireEvent.click(view.getByLabelText('칸 보이기 · 숨기기'))
    fireEvent.click(view.getByRole('checkbox', { name: '이름', hidden: true }))
    fireEvent.click(view.getByRole('checkbox', { name: '(index)', hidden: true }))
    fireEvent.click(view.getByLabelText('CSV 내려받기'))
    expect(await saved[1]?.text()).toBe('\uFEFF,수\n1,1\n2,2\n0,3\n')
    expect(vi.mocked(fetch)).not.toHaveBeenCalled()
  })

  it('줄 · 칸 표지는 원래 줄 차례로 묻고 정렬해도 그 줄을 따른다 · 줄 높이를 준 표는 --capa-table-row 를 싣는다', () => {
    const view = render(
      <DataTable
        screen="s"
        name="marks"
        table={TABLE}
        rowPx={30}
        rowMarks={(row) => ({ 'data-mark': row === 1 ? 'leftover' : undefined })}
        cellMarks={(row, column) => (column === 1 && row === 0 ? { 'data-tone': 'bad' } : {})}
      />,
    )
    expect((view.container.querySelector('.capa-table') as HTMLElement).style.getPropertyValue('--capa-table-row')).toBe('30px')
    fireEvent.click(view.getByText('수'))
    const rows = [...view.container.querySelectorAll('tbody tr')]
    expect(rows.map((row) => [row.textContent, row.getAttribute('data-mark'), row.querySelector('[data-tone]')?.textContent ?? null])).toEqual([
      ['가1', 'leftover', null],
      ['다2', null, null],
      ['나3', null, '3'],
    ])
  })
})

describe('표 CSV 자리 바꿈(markTableCsv)', () => {
  it('서버가 내려받기를 세운 읽기 표만 응답 주소 · 자리로 바꾸고, 알림 표 · 거짓은 그대로', () => {
    const data = {
      blocks: {
        'a/table': { columns: [{ name: 'x', label: 'x' }], rows: [], csv: true },
        'a/off': { columns: [{ name: 'x', label: 'x' }], rows: [], csv: false },
        'a/plain': { columns: [{ name: 'x', label: 'x' }], rows: [] },
        'a/alerts': { items: [{ tables: [{ columns: ['공정'], rows: [['A']], csv: true }] }] },
      },
      nested: { lists: { items: [{ columns: [{ name: 'y', label: 'y' }], rows: [[{ value: 1, text: '1' }]], csv: true }] } },
    }
    markTableCsv(data, '/views/x?a=1')
    expect(data.blocks['a/table'].csv).toEqual({ src: '/views/x?a=1', ptr: '/blocks/a~1table' })
    // 서버가 실은 지문(csv_sum)은 자리와 함께 옮긴다.
    const summed = { blocks: { t: { columns: [{ name: 'x', label: 'x' }], rows: [], csv: true, csv_sum: 'f00d' } } }
    markTableCsv(summed, '/views/y')
    expect(summed.blocks.t.csv).toEqual({ src: '/views/y', ptr: '/blocks/t', sum: 'f00d' })
    expect(data.blocks['a/off'].csv).toBe(false)
    expect('csv' in data.blocks['a/plain']).toBe(false)
    expect(data.blocks['a/alerts'].items[0]?.tables[0]?.csv).toBe(true)
    expect(data.nested.lists.items[0]?.csv).toEqual({ src: '/views/x?a=1', ptr: '/nested/lists/items/0' })
  })

  it('표가 들고 온 CSV 자리로 내려받기 단추가 선다(따로 주지 않아도)', () => {
    const carried: TableBlock = { ...TABLE, csv: CSV }
    const view = render(<DataTable screen="s" name="carried" table={carried} />)
    expect(tools(view.container)).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    cleanup()
    const refused = render(<DataTable screen="s" name="carried" table={{ ...TABLE, csv: false }} />)
    expect(tools(refused.container)).toEqual(['칸 보이기 · 숨기기', '찾기', '전체 화면'])
  })
})

describe('읽기 표 풍선(지금 막대 단추 · glide 머리 풍선)', () => {
  let clock = Date.now()
  beforeEach(() => {
    vi.useFakeTimers()
    clock += 3_600_000
    vi.setSystemTime(clock)
  })
  afterEach(() => {
    vi.useRealTimers()
  })
  const shown = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden).map((node) => node.textContent)
  const wait = (ms: number) =>
    act(() => {
      vi.advanceTimersByTime(ms)
    })

  it('막대 단추는 브라우저 title 없이 공용 풍선(마우스 1초)으로 이름을 보이고, 찾기 위아래 단추는 풍선이 없다', () => {
    const view = render(<DataTable screen="s" name="tip" table={{ ...TABLE, columns: [{ ...TABLE.columns[0]!, help: '**뜻** 글' }, TABLE.columns[1]!] }} csv={CSV} />)
    expect(view.container.querySelectorAll('[title]')).toHaveLength(0)
    const csv = view.getByLabelText('CSV 내려받기')
    fireEvent.pointerEnter(csv, { pointerType: 'mouse' })
    wait(999)
    expect(shown()).toEqual([])
    wait(1)
    expect(shown()).toEqual(['CSV 내려받기'])
    fireEvent.pointerLeave(csv, { pointerType: 'mouse' })
    wait(400)
    fireEvent.click(view.getByLabelText('찾기'))
    fireEvent.change(view.container.querySelector('input.capa-find-input') as HTMLElement, { target: { value: '가' } })
    const next = view.getByLabelText('다음 찾은 칸')
    fireEvent.pointerEnter(next, { pointerType: 'mouse' })
    wait(2000)
    expect(shown()).toEqual([])
    expect(view.container.querySelectorAll('[title]')).toHaveLength(0)
  })

  it('칸 머리 풍선은 아이콘 없이 머리 칸에 마우스를 0.53초 올리면 서고(글은 Markdown · 줄 높이 1rem 꼴), 떠나면 곧바로 걷힌다', () => {
    const view = render(<DataTable screen="s" name="head" table={{ ...TABLE, columns: [{ ...TABLE.columns[0]!, help: '**뜻** 글' }, TABLE.columns[1]!] }} />)
    const head = view.container.querySelector('thead th[data-help]') as HTMLElement
    expect(head.querySelector('.capa-icon')).toBeNull()
    expect(head.textContent).toBe('이름')
    fireEvent.pointerEnter(head, { pointerType: 'mouse' })
    wait(529)
    expect(view.container.querySelector('[data-key="s_head_head_tip"]')).toBeNull()
    wait(1)
    const tip = view.container.querySelector('[data-key="s_head_head_tip"]') as HTMLElement
    expect([tip.textContent, tip.querySelector('strong')?.textContent]).toEqual(['뜻 글', '뜻'])
    expect(tip.classList.contains('capa-table-head-tip')).toBe(true)
    fireEvent.pointerLeave(head, { pointerType: 'mouse' })
    expect(view.container.querySelector('[data-key="s_head_head_tip"]')).toBeNull()
    // 읽기 도구는 머리 단추 설명으로 글을 읽는다.
    const described = head.querySelector('button')?.getAttribute('aria-describedby') ?? ''
    expect(document.getElementById(described)?.textContent).toBe('**뜻** 글')
  })
})

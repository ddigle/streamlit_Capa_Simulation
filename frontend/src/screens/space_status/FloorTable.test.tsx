// Purpose: 시험 — Space 층 목록 표 도구 막대(칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면 — 지금 st.dataframe 막대 차례 · 칸 판 여는 초점 · 둘레 판 안에서 칸 판 자체 Esc 는 칸 판만)와 줄 누름.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { FloorTable } from './api.ts'
import { FloorTableView } from './FloorTable.tsx'
import { StPopover } from './widgets.tsx'

const TABLE: FloorTable = {
  columns: [
    { name: '동', kind: 'text', help: null },
    { name: '층', kind: 'text', help: null },
    { name: '사용', kind: 'checkbox', help: '끈 층' },
    { name: '배치대수', kind: 'number', help: '도면에 그린 설비입니다.' },
    { name: '점유율', kind: 'percent', help: null },
  ],
  rows: [
    ['C1', '1F', true, 74, 0.111],
    ['C2', '1F', true, 0, 0],
    ['C2', '2F', true, 104, 0.1038],
  ],
  floors: ['C1-1F', 'C2-1F', 'C2-2F'],
  csv: { src: '/views/space-status?theme=light', ptr: '/screen/floorList/active', sum: 'abc' },
}

let asked: string[] = []
beforeEach(() => {
  asked = []
  vi.stubGlobal(
    'fetch',
    vi.fn<(url: string) => Promise<Response>>(async (url: string) => {
      asked.push(String(url))
      return new Response(JSON.stringify({ data: { name: '2026-12-04T15-38_export.csv', head: '﻿동,층\n', rows: ['C1,1F\n'] }, meta: {} }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      })
    }),
  )
  URL.createObjectURL = vi.fn<(blob: Blob) => string>(() => 'blob:x')
  URL.revokeObjectURL = vi.fn<(url: string) => void>()
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function setup(onOpen = vi.fn<(floor: string) => void>()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <FloorTableView table={TABLE} onOpen={onOpen} testId="tbl" />
    </QueryClientProvider>,
  )
  return { view, onOpen }
}

const tool = (name: string) => document.querySelector(`.capa-table-tools [aria-label="${name}"]`) as HTMLButtonElement

describe('Space 층 목록 표 도구 막대', () => {
  it('막대 단추는 지금 st.dataframe 막대 차례 — 칸 보이기 · 숨기기, CSV 내려받기, 찾기, 전체 화면', () => {
    setup()
    const names = [...document.querySelectorAll('.capa-table-tools button')].map((button) => button.getAttribute('aria-label'))
    expect(names).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    // 막대는 표 상자 안 — 표에 올리면 선다(.capa-space-tablebox:hover).
    expect(document.querySelector('.capa-space-tablebox > .capa-table-tools')).not.toBeNull()
  })

  it('칸 보이기 · 숨기기 — 끈 칸은 표에서 빠지고 CSV 요청에도 hide 로 실린다', async () => {
    setup()
    fireEvent.click(tool('칸 보이기 · 숨기기'))
    const rows = [...document.querySelectorAll('.capa-table-pick-menu label')].map((label) => label.textContent)
    // 지금 칸 판 차례 — Select all · (index) · 칸들(두 앱 잼 w12-space geo-before).
    expect(rows).toEqual(['모두 고르기', '(index)', '동', '층', '사용', '배치대수', '점유율'])
    const share = [...document.querySelectorAll<HTMLInputElement>('.capa-table-pick-menu input')][6] as HTMLInputElement
    fireEvent.click(share)
    const heads = [...document.querySelectorAll('[data-testid=tbl] thead th')].map((cell) => cell.textContent)
    expect(heads).toEqual(['', '동', '층', '사용', '배치대수'])
    fireEvent.click(tool('CSV 내려받기'))
    await waitFor(() => expect(asked.some((url) => url.includes('/tables/csv?'))).toBe(true))
    const url = new URL(asked.find((line) => line.includes('/tables/csv?')) ?? '', 'http://x')
    expect(url.searchParams.get('ptr')).toBe('/screen/floorList/active')
    expect(url.searchParams.get('sum')).toBe('abc')
    expect(url.searchParams.getAll('hide')).toEqual(['점유율'])
  })

  it('칸 판 · 막대 단추는 공용 읽기 표(ui/DataTable) 것 — 숨은 입력 + 체크 상자 줄, 창에 고정한 자리를 받고, 단추 풍선은 title 이 아니다', () => {
    setup()
    expect([...document.querySelectorAll('.capa-table-tools button')].some((button) => button.hasAttribute('title'))).toBe(false)
    fireEvent.click(tool('칸 보이기 · 숨기기'))
    const menu = document.querySelector('.capa-table-pick-menu') as HTMLElement
    // 판 꼴(.capa-table-pick-menu)은 창에 고정(position fixed)이라 자리를 받지 않으면 창 왼쪽 위에 선다 — 공용 자리 셈이 top · left 를 준다.
    expect(menu.style.top).not.toBe('')
    expect(menu.style.left).not.toBe('')
    // 모두 고르기 · (index) · 칸 다섯 — 색인 칸은 처음 꺼져 있어 「모두 고르기」 는 반(가로줄 — 칠한 상자)이다(지금 Select all 과 같은 꼴).
    expect(menu.querySelectorAll('.capa-table-pick-list .capa-table-pick-input')).toHaveLength(7)
    expect(menu.querySelectorAll('.capa-table-pick-box[data-on]')).toHaveLength(6)
    expect(menu.querySelectorAll('.capa-table-pick-box[data-on] line')).toHaveLength(1)
  })

  it('칸 판을 열면 초점이 판 자체에 서고(지금 st.dataframe 칸 판 — 공용 읽기 표와 같은 걸음), 판에서 Shift+Tab 은 끝 칸 · Tab 은 첫 칸', () => {
    setup()
    const toggle = tool('칸 보이기 · 숨기기')
    toggle.focus()
    fireEvent.click(toggle)
    const menu = document.querySelector('.capa-table-pick-menu') as HTMLElement
    expect(document.activeElement).toBe(menu)
    const boxes = [...menu.querySelectorAll<HTMLInputElement>('input')]
    expect(fireEvent.keyDown(menu, { key: 'Tab', shiftKey: true })).toBe(false)
    expect(document.activeElement).toBe(boxes[boxes.length - 1])
    menu.focus()
    expect(fireEvent.keyDown(menu, { key: 'Tab' })).toBe(false)
    expect(document.activeElement).toBe(boxes[0])
  })

  it('「변경 내용」 판 안 층 표(전체 화면 없음) — 칸 판을 열고 판 자체에서 누른 Esc 는 칸 판만 닫고 둘레 판은 남는다', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <StPopover label="변경 내용">
          <FloorTableView table={TABLE} fullscreen={false} testId="tbl" />
        </StPopover>
      </QueryClientProvider>,
    )
    fireEvent.click(view.getByRole('button', { name: /변경 내용/ }))
    const toggle = tool('칸 보이기 · 숨기기')
    toggle.focus()
    fireEvent.click(toggle)
    const menu = document.querySelector('.capa-table-pick-menu') as HTMLElement
    expect(document.activeElement).toBe(menu)
    expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
    expect(document.querySelector('.capa-table-pick-menu')).toBeNull()
    expect(document.activeElement).toBe(toggle)
    // 둘레 판(변경 내용)은 열린 채 — 층 표 막대가 남아 있다.
    expect(tool('칸 보이기 · 숨기기')).toBe(toggle)
  })

  it('칸 판 「(index)」 를 켜면 앞에 색인 칸(머리 빈칸 · 0 부터)이 서고 CSV 요청에 index 가 실린다 — 「모두 고르기」 도 색인을 함께 켠다', async () => {
    setup()
    fireEvent.click(tool('칸 보이기 · 숨기기'))
    const inputs = () => [...document.querySelectorAll<HTMLInputElement>('.capa-table-pick-menu input')]
    fireEvent.click(inputs()[1] as HTMLInputElement)
    const heads = [...document.querySelectorAll('[data-testid=tbl] thead th')].map((cell) => cell.getAttribute('aria-label') ?? cell.textContent)
    expect(heads).toEqual(['', '(index)', '동', '층', '사용', '배치대수', '점유율'])
    const first = [...document.querySelectorAll('[data-testid=tbl] tbody tr')].map((row) => row.querySelectorAll('td')[1]?.textContent)
    expect(first).toEqual(['0', '1', '2'])
    expect(document.querySelector('.capa-table-pick-menu .capa-table-pick-box[data-on]')).not.toBeNull()
    fireEvent.click(tool('CSV 내려받기'))
    await waitFor(() => expect(asked.some((url) => url.includes('/tables/csv?'))).toBe(true))
    expect(new URL(asked.find((line) => line.includes('/tables/csv?')) ?? '', 'http://x').searchParams.get('index')).toBe('1')
  })

  it('머리를 누르면 공용 읽기 표처럼 오름 → 내림 → 처음 차례로 정렬하고, 정렬한 줄을 눌러도 그 줄의 층을 연다', () => {
    const { onOpen } = setup()
    const head = () => document.querySelector('[data-testid=tbl] thead th[aria-label], [data-testid=tbl] thead th:nth-child(5)') as HTMLElement
    const column = () => [...document.querySelectorAll('[data-testid=tbl] tbody tr')].map((row) => row.querySelectorAll('td')[4]?.textContent)
    const button = () => head().querySelector('button') as HTMLButtonElement
    expect(head().textContent).toBe('배치대수')
    fireEvent.click(button())
    expect(column()).toEqual(['0', '74', '104'])
    expect(head().getAttribute('aria-sort')).toBe('ascending')
    fireEvent.click(button())
    expect(column()).toEqual(['104', '74', '0'])
    expect(head().getAttribute('aria-sort')).toBe('descending')
    fireEvent.click(document.querySelectorAll('[data-testid=tbl] tbody tr')[0] as HTMLElement)
    expect(onOpen).toHaveBeenCalledWith('C2-2F')
    fireEvent.click(button())
    expect(column()).toEqual(['74', '0', '104'])
    expect(head().getAttribute('aria-sort')).toBe('none')
  })

  it('칸 폭은 colgroup(선택 칸 + 칸마다 자동 폭에 남는 폭을 같게) — 표 최소 폭은 그 합이라 좁은 창은 표 안에서 민다', () => {
    setup()
    const cols = [...document.querySelectorAll('[data-testid=tbl] colgroup col')] as HTMLElement[]
    expect(cols).toHaveLength(6)
    const table = document.querySelector('[data-testid=tbl] table') as HTMLElement
    // 시험 판은 캔버스를 쓸 수 없어 칸마다 최소 자동 폭(44px, 체크 칸 50) — 선택 칸 33 + 44 × 4 + 50.
    expect(table.style.minWidth).toBe('259px')
    const total = cols.reduce((sum, col) => sum + parseFloat(col.style.width), 0)
    expect(Math.round(total)).toBe(100)
  })

  it('찾기 — 공용 찾기 상자로 줄을 거르지 않고 맞는 칸을 밝히며 건수를 「n results」 로 말한다', () => {
    setup()
    fireEvent.click(tool('찾기'))
    // 공용 읽기 표와 같은 찾기 상자(표 오른쪽 위에 뜬 상자) — 막대 안에 칸을 따로 두지 않는다.
    // 표를 싼 <dialog> 는 전체 화면 동안만 열린다 — 닫힌 동안의 자리라 hidden 으로 찾는다.
    const find = screen.getByRole('search', { hidden: true })
    expect(document.querySelector('.capa-table-tools')?.contains(find)).toBe(false)
    const box = within(find).getByRole('textbox', { name: '찾기', hidden: true }) as HTMLInputElement
    expect(within(find).getByRole('status', { hidden: true }).textContent).toBe('검색어를 입력하세요')
    fireEvent.change(box, { target: { value: 'C2' } })
    expect(within(find).getByRole('status', { hidden: true }).textContent).toBe('2 results')
    expect(document.querySelectorAll('[data-testid=tbl] tbody tr')).toHaveLength(3)
    expect(document.querySelectorAll('[data-testid=tbl] td[data-match]')).toHaveLength(2)
    fireEvent.keyDown(box, { key: 'Escape' })
    expect(screen.queryByRole('search', { hidden: true })).toBeNull()
    expect(document.querySelectorAll('[data-testid=tbl] td[data-match]')).toHaveLength(0)
    // 찾기 단추는 여닫는다 — 닫으면 찾은 글도 걷힌다(공용 읽기 표와 같음).
    fireEvent.click(tool('찾기'))
    fireEvent.change(screen.getByRole('textbox', { name: '찾기', hidden: true }), { target: { value: 'C2' } })
    fireEvent.click(tool('찾기'))
    expect([screen.queryByRole('search', { hidden: true }), document.querySelectorAll('[data-testid=tbl] td[data-match]').length]).toEqual([null, 0])
  })

  it('찾기 — 지금 결과 칸이 찾기 상자 밑에 들면 상자가 왼쪽으로 비킨다', () => {
    setup()
    const original = Element.prototype.getBoundingClientRect
    // 시험 판은 배치를 재지 않는다 — 첫 줄 오른쪽 끝 칸과 표 오른쪽 위 상자(비키면 왼쪽 위)의 자리를 흉내 낸다.
    const places = vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      if (this.matches('.capa-find')) return new DOMRect((this as HTMLElement).dataset.place === 'left' ? 8 : 688, 8, 304, 58)
      if (this.matches('td[data-current]')) return new DOMRect(850, 33, 150, 31)
      return original.call(this)
    })
    fireEvent.click(tool('찾기'))
    const find = screen.getByRole('search', { hidden: true })
    expect(find.dataset.place).toBeUndefined()
    fireEvent.change(within(find).getByRole('textbox', { name: '찾기', hidden: true }), { target: { value: 'C1' } })
    expect(find.dataset.place).toBe('left')
    places.mockRestore()
  })

  it('줄을 누르면 그 층을 연다', () => {
    const { onOpen } = setup()
    fireEvent.click(document.querySelectorAll('[data-testid=tbl] tbody tr')[2] as HTMLElement)
    expect(onOpen).toHaveBeenCalledWith('C2-2F')
  })

  it('CSV 자리가 없는 표(서버가 프레임을 건네지 않음)는 내려받기 단추가 없다', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <FloorTableView table={{ ...TABLE, csv: null }} onOpen={() => undefined} testId="tbl" />
      </QueryClientProvider>,
    )
    expect(tool('CSV 내려받기')).toBeNull()
  })

  it('「사용」 불 칸은 glide booleanCell 꼴 — 켜짐은 채운 14px 둥근 네모 + 체크, 꺼짐은 테만(머티리얼 아이콘 글이 아님)', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <FloorTableView table={{ ...TABLE, rows: [['C1', '1F', true, 74, 0.111], ['C2', '1F', false, 0, 0]] }} onOpen={() => undefined} testId="tbl" />
      </QueryClientProvider>,
    )
    const marks = [...document.querySelectorAll('[data-testid=tbl] tbody td[data-kind=checkbox] svg.st-df-bool')]
    expect(marks.map((mark) => [mark.getAttribute('width'), mark.getAttribute('data-on'), mark.querySelectorAll('polyline').length, mark.getAttribute('aria-label')])).toEqual([
      ['14', 'true', 1, 'true'],
      ['14', null, 0, 'false'],
    ])
    expect(document.querySelector('[data-testid=tbl] tbody td[data-kind=checkbox]')?.textContent).toBe('')
  })
})

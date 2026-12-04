// Purpose: 시험 — Space 층 목록 표 도구 막대(칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면 — 지금 st.dataframe 막대 차례)와 줄 누름.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { FloorTable } from './api.ts'
import { FloorTableView } from './FloorTable.tsx'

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
    expect(rows).toEqual(['모두 고르기', '동', '층', '사용', '배치대수', '점유율'])
    const share = [...document.querySelectorAll<HTMLInputElement>('.capa-table-pick-menu input')][5] as HTMLInputElement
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
    expect(menu.querySelectorAll('.capa-table-pick-list .capa-table-pick-input')).toHaveLength(6)
    expect(menu.querySelectorAll('.capa-table-pick-box[data-on]')).toHaveLength(6)
  })

  it('찾기 — 줄을 거르지 않고 맞는 칸을 밝히며 건수를 「n results」 로 말한다(지금 막대 찾기 「C2」 → 6 results 꼴)', () => {
    setup()
    fireEvent.click(tool('찾기'))
    const box = document.querySelector('.capa-table-search') as HTMLInputElement
    fireEvent.change(box, { target: { value: 'C2' } })
    expect(document.querySelector('.capa-table-results')?.textContent).toBe('2 results')
    expect(document.querySelectorAll('[data-testid=tbl] tbody tr')).toHaveLength(3)
    expect(document.querySelectorAll('[data-testid=tbl] td[data-match]')).toHaveLength(2)
    fireEvent.keyDown(box, { key: 'Escape' })
    expect(document.querySelector('.capa-table-search')).toBeNull()
    expect(document.querySelectorAll('[data-testid=tbl] td[data-match]')).toHaveLength(0)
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
})

// Purpose: 시험 — Space 층 목록 표 눈 단추 「칸 보이기 · 숨기기」 에 숨긴 칸 수가 서는지(grid-21 — 공용 읽기 표와 같은 셈, 색인 칸 뺌).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { FloorTable } from './api.ts'
import { FloorTableView } from './FloorTable.tsx'

const TABLE: FloorTable = {
  columns: [
    { name: '동', kind: 'text', help: null },
    { name: '층', kind: 'text', help: null },
    { name: '사용', kind: 'checkbox', help: null },
    { name: '배치대수', kind: 'number', help: null },
    { name: '점유율', kind: 'percent', help: null },
  ],
  rows: [
    ['C1', '1F', true, 74, 0.111],
    ['C2', '2F', true, 104, 0.1038],
  ],
  floors: ['C1-1F', 'C2-2F'],
  csv: null,
}

afterEach(() => cleanup())

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <FloorTableView table={TABLE} onOpen={() => {}} testId="tbl" />
    </QueryClientProvider>,
  )
}

const eye = () => document.querySelector('.capa-table-tools [aria-label="칸 보이기 · 숨기기"]') as HTMLButtonElement
const count = () => eye().querySelector('.capa-tool-count')?.textContent ?? null
const boxes = () => [...document.querySelectorAll<HTMLInputElement>('.capa-table-pick-menu input')]

describe('Space 층 목록 표 눈 단추 숨긴 수(grid-21)', () => {
  it('숨긴 칸이 없으면 수가 없고, 칸을 숨기면 그 수가 단추에 선다 — 다시 켜면 걷힘', () => {
    setup()
    expect(count()).toBeNull()
    fireEvent.click(eye())
    // 판 차례 — 모두 고르기 · (index) · 동 · 층 · 사용 · 배치대수 · 점유율.
    fireEvent.click(boxes()[6] as HTMLInputElement)
    expect(count()).toBe('1')
    fireEvent.click(boxes()[5] as HTMLInputElement)
    expect(count()).toBe('2')
    fireEvent.click(boxes()[6] as HTMLInputElement)
    fireEvent.click(boxes()[5] as HTMLInputElement)
    expect(count()).toBeNull()
  })

  it('색인 칸 「(index)」 은 수에 들지 않는다 — 공용 읽기 표 off.size 와 같은 셈', () => {
    setup()
    fireEvent.click(eye())
    fireEvent.click(boxes()[1] as HTMLInputElement)
    expect(count()).toBeNull()
    // 색인을 켜 모두 보이는 판에서 「모두 고르기」 를 끄면 칸 다섯이 모두 숨음(색인도 꺼지지만 수에는 칸만).
    fireEvent.click(boxes()[0] as HTMLInputElement)
    expect(count()).toBe('5')
  })
})

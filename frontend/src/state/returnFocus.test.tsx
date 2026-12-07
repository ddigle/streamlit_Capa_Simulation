// Purpose: 시험 — 줄 · 칸 링크로 공정 Capa 상세에 갔다가 「← 그 화면」 으로 돌아오면 떠난 줄(Static Capa 읽기 표) · 칸(산출 결과 「미달 첫 달」 단추)에 키보드 초점이 한 번 돌아온다(개편 views-23 · 장부 F38 — W6). 다른 길로 돌아오면 초점을 옮기지 않는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { MonthTable, type MonthTableBlock } from '../screens/calculation_result/MonthTable.tsx'
import { ScreenHost } from '../shell/ScreenHost.tsx'
import { DataTable } from '../ui/DataTable.tsx'
import { askReturn, noteLeft, takeReturn } from './returnFocus.ts'

// 합성 Static Capa 경고 표 — 줄마다 갈 곳(원본 공정 · 년월).
const TABLE: TableBlock = {
  columns: [
    { name: '년월', label: '년월', kind: 'text', align: 'left' },
    { name: '공정', label: '공정', kind: 'process', align: 'left' },
  ],
  rows: [
    [
      { value: '28.02', text: '28.02' },
      { value: 'DEMO-공정 C', text: 'DEMO-공정 C' },
    ],
    [
      { value: '26.12', text: '26.12' },
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
    ],
  ],
  links: [
    { process: 'DEMO-공정 C', month: 202802 },
    { process: 'DEMO-공정 A', month: 202612 },
  ],
  height: 'content',
}

// 합성 확보율 표 — DEMO-공정 B 는 27.01 이 첫 미달(링크).
const MONTHS: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202701', label: '27.01', kind: 'month' },
  ],
  rows: [
    [
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
      { value: 1.15, text: '115.00%' },
    ],
    [
      { value: 'DEMO-공정 B', text: '표시 B' },
      { value: 0.98, text: '98.00%' },
    ],
  ],
  classes: 1,
  widths: [120],
  groups: [0, 1],
  bounds: [],
  format: { decimals: 2, kind: 'percent' },
  page: null,
  tail: {
    label: '미달 첫 달',
    kind: 'first_short',
    px: 84,
    cells: [
      { value: null, text: '' },
      { value: 202701, text: '27.01' },
    ],
    links: [null, { process: 'DEMO-공정 B', month: 202701 }],
  },
}

beforeEach(() => {
  window.history.replaceState(null, '', '/static_capa')
})

afterEach(() => {
  cleanup()
  // 남은 기록 · 청을 걷는다(모듈 밖 저장소).
  for (const screen of ['static_capa', 'calculation_result']) {
    askReturn(screen)
    takeReturn(screen)
  }
})

function host(screen: string, child: ReactNode) {
  const client = new QueryClient()
  const tree = (active: boolean) => (
    <QueryClientProvider client={client}>
      <ScreenHost tabKey={screen} label={screen} active={active}>
        {child}
      </ScreenHost>
    </QueryClientProvider>
  )
  const view = render(tree(true))
  return { view, show: (active: boolean) => act(() => view.rerender(tree(active))) }
}

function staticTable(opened: number[]) {
  return <DataTable screen="static_capa" name="warning_shortfalls" table={TABLE} rowLink={(row) => () => opened.push(row)} rowLinkLabel={(row) => TABLE.rows[row]?.[1]?.text ?? ''} />
}

function rows(container: HTMLElement): HTMLTableRowElement[] {
  return [...container.querySelectorAll<HTMLTableRowElement>('tbody tr:not([aria-hidden])')]
}

describe('「← 그 화면」 으로 돌아오면 떠난 줄 · 칸에 초점', () => {
  it('Static Capa 둘째 줄을 Enter 로 열고 「← Static Capa」 로 돌아오면 그 줄에 초점이 돌아온다 — 한 번만', async () => {
    const opened: number[] = []
    const { view, show } = host('static_capa', staticTable(opened))
    const second = rows(view.container)[1] as HTMLTableRowElement
    expect(second.dataset.returnKey).toBe('warning_shortfalls:1')
    second.focus()
    fireEvent.keyDown(second, { key: 'Enter' })
    expect(opened).toEqual([1])
    // 상세 화면으로 — 이 화면은 숨고(살아 있음) 초점은 상세의 「←」 단추로 간다.
    await show(false)
    const elsewhere = document.createElement('button')
    document.body.append(elsewhere)
    elsewhere.focus()
    // 「← Static Capa」(공정 Capa 상세 route 띠 단추)가 돌아가기를 청하고 그 화면을 보인다.
    askReturn('static_capa')
    await show(true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    // 한 번 쓰면 걷힌다 — 다시 숨겼다 보여도 초점을 옮기지 않는다.
    elsewhere.focus()
    await show(false)
    await show(true)
    expect(document.activeElement).toBe(elsewhere)
    elsewhere.remove()
  })

  it('줄을 눌러 떠났어도 탭 줄 등 다른 길로 돌아오면(청 없음) 초점을 옮기지 않는다', async () => {
    const { view, show } = host('static_capa', staticTable([]))
    fireEvent.click(rows(view.container)[0]?.querySelector('td') as HTMLElement)
    await show(false)
    const tab = document.createElement('button')
    document.body.append(tab)
    tab.focus()
    await show(true)
    expect(document.activeElement).toBe(tab)
    tab.remove()
  })

  it('산출 결과 「미달 첫 달」 단추로 떠났다가 「← 산출 결과」 로 돌아오면 그 단추에 초점', async () => {
    window.history.replaceState(null, '', '/calculation_result')
    const { view, show } = host('calculation_result', <MonthTable screen="calculation_result" name="확보율_monthly_table" table={MONTHS} />)
    const link = view.container.querySelector<HTMLButtonElement>('button[data-key=calc_first_short_link]') as HTMLButtonElement
    expect(link.dataset.returnKey).toBe('확보율_monthly_table:1')
    fireEvent.click(link)
    expect(new URL(window.location.href).searchParams.get('from')).toBe('calc')
    await show(false)
    askReturn('calculation_result')
    await show(true)
    expect(document.activeElement).toBe(view.container.querySelector('button[data-key=calc_first_short_link]'))
  })

  it('떠난 기록이 없으면 청해도 아무것도 하지 않고, 다른 화면의 청은 그 화면만 받는다', () => {
    askReturn('static_capa')
    expect(takeReturn('static_capa')).toBeNull()
    noteLeft('static_capa', 'warning_shortfalls:0')
    askReturn('calculation_result')
    expect(takeReturn('static_capa')).toBeNull()
    askReturn('static_capa')
    expect(takeReturn('static_capa')).toBe('warning_shortfalls:0')
    expect(takeReturn('static_capa')).toBeNull()
  })
})

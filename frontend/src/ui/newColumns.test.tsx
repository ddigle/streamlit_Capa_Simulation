// Purpose: 다시 읽는 동안 새 열 뼈대(grid-04 reload-look (가)) — 조회기간 26.11~27.01 → 27.02 로 늘린 다시 받기 동안 있던 세 달 칸은 그대로(흐림은 부르는 쪽), 27.02 열만 움직이지 않는 뼈대 칸, 받은 뒤 걷힘. 주차(YY-W##) · 편집 표 뼈대도 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { MonthTable, type MonthTableBlock } from '../screens/calculation_result/MonthTable.tsx'
import { WeekTable } from '../screens/standard_target_capa/WeekTable.tsx'
import { LocalTransport } from '../grid/demo/localTransport.ts'
import { OpSender } from '../grid/history/sender.ts'
import { GridStore, type GridShell } from '../grid/model/store.ts'
import { EditGrid } from '../grid/view/EditGrid.tsx'
import { appStore } from '../state/app.ts'
import { isoWeekLabel, newMonthColumns, newWeekColumns, periodMonths, periodWeeks } from './newColumns.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

afterEach(() => {
  cleanup()
  appStore.setState({ period: null })
})

const TABLE: MonthTableBlock = {
  columns: [
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202611', label: '26.11', kind: 'month' },
    { name: '202612', label: '26.12', kind: 'month' },
    { name: '202701', label: '27.01', kind: 'month' },
  ],
  rows: [
    [
      { value: 'DEMO-공정 A', text: 'DEMO-공정 A' },
      { value: 1, text: '1.00' },
      { value: 2, text: '2.00' },
      { value: 3, text: '3.00' },
    ],
  ],
  classes: 1,
  widths: [120],
  groups: [0],
  bounds: [],
  format: { decimals: 2, kind: 'number' },
  page: null,
}

function fetchingClient(screen: string): { client: QueryClient; finish: () => void } {
  const client = new QueryClient()
  let finish = () => {}
  void client.fetchQuery({ queryKey: [screen, 'view'], queryFn: () => new Promise<number>((resolve) => (finish = () => resolve(1))) })
  return { client, finish: () => finish() }
}

describe('새 열 판정', () => {
  it('조회기간 → 달 목록, 앞 답 달 범위 밖으로 늘어난 달만(받는 중일 때만 · 범위 안 빈 달은 아님)', () => {
    expect(periodMonths([202611, 202702])).toEqual(['202611', '202612', '202701', '202702'])
    expect(newMonthColumns(['202611', '202612', '202701'], [202611, 202702], true)).toEqual(['202702'])
    expect(newMonthColumns(['202611', '202612', '202701'], [202611, 202702], false)).toEqual([])
    expect(newMonthColumns(['202611', '202701'], [202611, 202701], true)).toEqual([])
    expect(newMonthColumns(['합계'], [202611, 202702], true)).toEqual([])
  })

  it('주차는 월요일 시작 ISO 주(YY-W## — services/iso_week_calendar 와 같은 셈)', () => {
    expect(isoWeekLabel(new Date(Date.UTC(2026, 9, 26)))).toBe('26-W44')
    expect(periodWeeks([202611, 202611])).toEqual(['26-W44', '26-W45', '26-W46', '26-W47', '26-W48', '26-W49'])
    expect(newWeekColumns(['26-W44', '26-W45'], [202611, 202611], true)).toEqual(['26-W46', '26-W47', '26-W48', '26-W49'])
  })
})

describe('뼈대 칸', () => {
  it('산출 결과 월 표 — 다시 받는 동안 27.02 열만 뼈대(있던 세 달 칸 · 줄 그대로), 받은 뒤 걷힘', async () => {
    appStore.setState({ period: [202611, 202702] })
    const { client, finish } = fetchingClient('t')
    const view = render(
      <QueryClientProvider client={client}>
        <MonthTable screen="t" name="m" table={TABLE} />
      </QueryClientProvider>,
    )
    const heads = [...view.container.querySelectorAll('.calc-mt-mtable thead th')]
    expect(heads.map((cell) => cell.textContent)).toEqual(['26.11', '26.12', '27.01', ''])
    expect(heads[3]?.getAttribute('aria-label')).toBe('27.02')
    expect(heads[3]?.hasAttribute('data-skeleton')).toBe(true)
    const cells = [...view.container.querySelectorAll('.calc-mt-mtable tbody td')]
    expect(cells.map((cell) => cell.textContent)).toEqual(['1.00', '2.00', '3.00', ''])
    expect(view.container.querySelectorAll('.calc-mt-mtable col')).toHaveLength(4)
    await act(async () => {
      finish()
      await Promise.resolve()
    })
    expect(view.container.querySelectorAll('[data-skeleton]')).toHaveLength(0)
  })

  it('공급자 없는 자리 · 받는 중이 아니면 뼈대 없음(지금 꼴 그대로)', () => {
    appStore.setState({ period: [202611, 202702] })
    const view = render(<MonthTable screen="t" name="m" table={TABLE} />)
    expect(view.container.querySelectorAll('[data-skeleton]')).toHaveLength(0)
  })

  it('표준 목표 주차 표 — 늘어난 주차 열만 뒤에 뼈대', () => {
    appStore.setState({ period: [202611, 202611] })
    const { client } = fetchingClient('w')
    const table = {
      columns: [{ name: '공정', label: '공정' }],
      weeks: [
        { name: '26-W44', label: '26-W44' },
        { name: '26-W45', label: '26-W45' },
      ],
      rows: [{ cells: ['DEMO-공정 A'], values: ['1', '2'], group: 0, boundary: null }],
      widths: [120],
      page: null,
    }
    const view = render(
      <QueryClientProvider client={client}>
        <WeekTable screen="w" name="w" table={table as never} label="주차별" />
      </QueryClientProvider>,
    )
    expect([...view.container.querySelectorAll('thead th[data-skeleton]')].map((cell) => cell.getAttribute('aria-label'))).toEqual(['26-W46', '26-W47', '26-W48', '26-W49'])
  })

  it('편집 표 — pendingCols 만큼 표 끝 뒤에 뼈대 칸(머리 · 보이는 줄), 없으면 없음', () => {
    const shell: GridShell = {
      table: 'RQ_DEMO',
      title: '데모',
      keyCols: [{ name: '공정' }],
      valueCols: ['202611', '202612', '202701'],
      fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
      rows: 3,
      keys: ['A', 'B', 'C'],
      keyText: [['A', 'B', 'C']],
      values: [
        [1, 2, 3],
        [4, 5, 6],
        [7, 8, 9],
      ],
      texts: {},
    }
    const store = new GridStore(shell)
    const sender = new OpSender(store, new LocalTransport(shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const view = render(<EditGrid store={store} sender={sender} label="데모" height={240} toolbar pendingCols={['202702']} widthHost="demo_skel" />)
    const skeleton = view.getByTestId('cg-skeleton')
    expect(skeleton.querySelectorAll('.cg-skeleton-head .cg-skeleton-cell')).toHaveLength(1)
    expect(skeleton.querySelectorAll('.cg-skeleton-row:not(.cg-skeleton-head)')).toHaveLength(3)
    // 있던 칸은 그대로 — 값 칸 셋 · 줄 셋.
    expect(view.container.querySelectorAll('.cg-row')).toHaveLength(3)
    cleanup()
    const plain = render(<EditGrid store={store} sender={sender} label="데모" height={240} toolbar widthHost="demo_skel" />)
    expect(plain.queryByTestId('cg-skeleton')).toBeNull()
  })

  it('뼈대 꼴은 움직임 없음 — 칸 · 막대 규칙이 animation none(반짝임 없음)이고 기존 토큰만', () => {
    const css = fs.readFileSync(`${src}/styles/screens.css`, 'utf8')
    const bar = /\.capa-skeleton-bar \{([^}]*)\}/.exec(css)?.[1] ?? ''
    expect(bar).toMatch(/animation: none;/)
    expect(bar).toMatch(/background: var\(--capa-[a-z-]+\);/)
    expect(/\.capa-skeleton-cell \{([^}]*)\}/.exec(css)?.[1]).toMatch(/animation: none;/)
    expect(css).not.toMatch(/@keyframes capa-skeleton/)
  })
})

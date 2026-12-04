// Purpose: 시험 — 탭 창구 질의.
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { nextValues, sharedProcessStore } from '../../state/sharedProcess.ts'
import { tabFileHref, tabKey, tabParams, type TabConditions } from './api.ts'
import { boundaryWidth, classificationFloorPx, LABEL_SCROLL_LABEL, labelColumnCss, MonthTable, quarterKey, type MonthTableBlock } from './MonthTable.tsx'
import { applyState, countText, ProcessPicker, stepIndex } from './ProcessPicker.tsx'

afterEach(() => cleanup())

const SOURCE = { revision: 'r1', period: [202601, 202812] as const }
const BASE: TabConditions = {
  process: ['P-B', 'P-A'],
  origin: 'HOME',
  view: 'STEP별',
  level: '',
  detail: true,
  filters: { 양산구분: ['ER'], Area_Name: ['MI', 'Main'] },
  page: 2,
}

describe('탭 창구 질의', () => {
  it('그 탭이 쓰는 조건만 싣는다 — 다른 탭 조건이 바뀌어도 키가 그대로다', () => {
    const unit = tabParams(SOURCE, 'unit-capacity', BASE)
    expect(unit.getAll('process')).toEqual(['P-B', 'P-A'])
    expect(unit.get('view')).toBe('STEP별')
    expect(unit.has('level')).toBe(false)
    expect(unit.has('detail')).toBe(false)
    expect(tabKey(SOURCE, 'unit-capacity', BASE)).toEqual(tabKey(SOURCE, 'unit-capacity', { ...BASE, detail: false, page: 0 }))
    const required = tabParams(SOURCE, 'required', BASE)
    expect(required.get('detail')).toBe('1')
    expect([...required.keys()].filter((key) => key.startsWith('f.'))).toEqual(['f.Area_Name', 'f.Area_Name', 'f.양산구분'])
    expect(required.get('page')).toBe('2')
    const secure = tabParams(SOURCE, 'securement', BASE)
    expect(secure.has('view')).toBe(false)
    expect(secure.has('detail')).toBe(false)
  })

  it('파일 주소에는 표시 범위 · 출처를 싣지 않는다(파일은 거른 줄 전부)', () => {
    const href = tabFileHref(SOURCE, 'required', BASE, 'xlsx')
    expect(href.startsWith('/api/v1/views/calculation-result/required.xlsx?')).toBe(true)
    const params = new URLSearchParams(href.split('?')[1])
    expect(params.has('page')).toBe(false)
    expect(params.has('origin')).toBe(false)
    expect(params.get('source')).toBe('revision:r1')
  })
})

const TEXTS = {
  title: '공정',
  icon: 'filter_alt',
  search: '찾기',
  search_label: '공정 찾기',
  all: '전체',
  apply: '적용',
  none: '찾는 공정이 없습니다',
  count: '선택 {n} / {total}',
}

const TABLE: MonthTableBlock = {
  columns: [
    { name: 'Area_Name', label: 'Area', kind: 'class' },
    { name: '공정', label: '공정', kind: 'class' },
    { name: '202603', label: '26.03', kind: 'month' },
    { name: '202604', label: '26.04', kind: 'month' },
    { name: '202605', label: '26.05', kind: 'month' },
  ],
  rows: [
    [
      { value: 'MI', text: 'MI' },
      { value: 'P-A', text: '표시 A' },
      { value: 1.5, text: '1.50' },
      { value: null, text: '' },
      { value: 2, text: '2.00' },
    ],
    [
      { value: 'MI', text: '' },
      { value: 'P-B', text: 'P-B' },
      { value: 3, text: '3.00' },
      { value: 4, text: '4.00' },
      { value: 5, text: '5.00' },
    ],
    [
      { value: 'Main', text: 'Main' },
      { value: 'P-A', text: '표시 A' },
      { value: 6, text: '6.00' },
      { value: 7, text: '7.00' },
      { value: 8, text: '8.00' },
    ],
  ],
  classes: 2,
  widths: [84, 120],
  groups: [0, 0, 1],
  bounds: [
    [1, 1],
    [2, 0],
  ],
  format: { decimals: 2, kind: 'number' },
  page: null,
}

describe('계층 월 표', () => {
  it('서버 글 그대로 · 분류 칸 표와 달 칸 표가 나란하고 · 줄무늬 · 묶음 경계 · 분기 경계를 지금 표처럼 긋는다', () => {
    const view = render(<MonthTable screen="t" name="m" table={TABLE} />)
    const heads = [...view.container.querySelectorAll('thead th')].map((cell) => cell.textContent)
    expect(heads).toEqual(['Area', '공정', '26.03', '26.04', '26.05'])
    const labelRows = [...view.container.querySelectorAll('.calc-mt-ltable tbody tr')]
    const monthRows = [...view.container.querySelectorAll('.calc-mt-mtable tbody tr')]
    const texts = labelRows.map((row, index) =>
      [...row.querySelectorAll('td'), ...(monthRows[index]?.querySelectorAll('td') ?? [])].map((cell) => cell.textContent),
    )
    expect(texts).toEqual([
      ['MI', '표시 A', '1.50', '', '2.00'],
      ['', 'P-B', '3.00', '4.00', '5.00'],
      ['Main', '표시 A', '6.00', '7.00', '8.00'],
    ])
    expect(labelRows.map((row) => row.hasAttribute('data-odd'))).toEqual([false, false, true])
    expect(monthRows.map((row) => row.hasAttribute('data-odd'))).toEqual([false, false, true])
    // 둘째 줄은 둘째 분류 칸부터(달 칸은 모두), 셋째 줄은 맨 앞 칸부터 경계선(깊을수록 가늘다).
    expect([...(labelRows[1]?.querySelectorAll('td') ?? [])].map((cell) => cell.hasAttribute('data-bound'))).toEqual([false, true])
    expect([...(monthRows[1]?.querySelectorAll('td') ?? [])].map((cell) => cell.hasAttribute('data-bound'))).toEqual([true, true, true])
    expect((labelRows[1] as HTMLElement).style.getPropertyValue('--calc-bw')).toBe(`${boundaryWidth(1)}px`)
    expect((monthRows[2] as HTMLElement).style.getPropertyValue('--calc-bw')).toBe('1.8px')
    // 26.03 | 26.04 는 1분기 → 2분기 경계라 굵다.
    const monthHeads = [...view.container.querySelectorAll('thead th.calc-mt-m')]
    expect(monthHeads.map((cell) => cell.hasAttribute('data-quarter'))).toEqual([false, true, false])
  })

  it('칸마다 위 손수 가로 막대(지금 horizontal_scrollbar — 분류 칸 · 달 칸 둘, 높이 10px)를 얹고 상자 자체 막대는 숨긴다', () => {
    const view = render(<MonthTable screen="t" name="m" table={TABLE} />)
    const bars = [...view.container.querySelectorAll('.capa-hscroll')]
    expect(bars.map((bar) => bar.getAttribute('data-key'))).toEqual(['m_label_scrollbar', 'm_scrollbar'])
    expect(bars.map((bar) => (bar as HTMLElement).style.height)).toEqual(['10px', '10px'])
    expect([...view.container.querySelectorAll('[role=scrollbar]')].map((bar) => bar.getAttribute('aria-label'))).toEqual([
      LABEL_SCROLL_LABEL,
      '월별 데이터 가로 스크롤',
    ])
    expect(view.container.querySelectorAll('.capa-hscroll-target')).toHaveLength(2)
    // 달 칸 표는 달 수 × 100px(넓은 칸이어도 늘이지 않는다 — 지금 그림 폭).
    expect((view.container.querySelector('.calc-mt-mtable') as HTMLElement).style.width).toBe('300px')
  })

  it('분류 칸 폭은 px 로 못박되 본문이 좁으면 같은 비율로 · 바닥 아래로는 달 칸 80px 를 남긴다(split_scroll_columns_style)', () => {
    // 가장 넓은 칸 120 이 좌우 여백 36 을 다 내준 비율 84/120 × 합 204 = 142.8 → 143.
    expect(classificationFloorPx([84, 120])).toBe(143)
    expect(labelColumnCss([84, 120])).toBe('min(clamp(143px, 50.495%, 204px), calc(100% - 80px))')
  })

  it('분기 열쇠 · 경계 굵기는 지금 표의 셈과 같다', () => {
    expect(quarterKey('202603')).toBe('26:0')
    expect(quarterKey('202604')).toBe('26:1')
    expect(quarterKey('Total')).toBeNull()
    expect(boundaryWidth(0)).toBe(1.8)
    expect(boundaryWidth(10)).toBe(1)
  })
})

describe('공용 공정', () => {
  it('이 화면에 없는 값은 남기고, 이 화면 공정을 다 켜면 이 화면 몫은 전체다(apply_from_screen)', () => {
    expect(nextValues(['X', 'P-A'], ['P-B'], ['P-A', 'P-B'])).toEqual(['P-B', 'X'])
    expect(nextValues(['X'], ['P-A', 'P-B'], ['P-A', 'P-B'])).toEqual(['X'])
    expect(nextValues([], [], ['P-A'])).toEqual([])
    sharedProcessStore.getState().applyFromScreen(['P-A'], ['P-A', 'P-B'], '산출 결과')
    expect(sharedProcessStore.getState().values).toEqual(['P-A'])
    expect(sharedProcessStore.getState().origin).toBe('산출 결과')
    sharedProcessStore.getState().clear()
    expect(sharedProcessStore.getState().values).toEqual([])
  })

  it('판은 초안만 바꾸고 「적용」 이 고른 것을 선택지 차례로 보낸다 · 초안이 지금 값 그대로면 「적용」 잠김(지금 applyState)', () => {
    let applied: string[] | null = null
    const view = render(
      <ProcessPicker
        texts={TEXTS}
        options={['P-A', 'P-B', 'P-C']}
        labels={['표시 A', 'P-B', 'P-C']}
        selected={['P-C']}
        onApply={(chosen) => {
          applied = chosen
        }}
        onClose={() => {}}
      />,
    )
    expect(view.container.querySelector('.calc-picker-count')?.textContent).toBe(countText(TEXTS.count, 1, 3))
    const apply = view.container.querySelector('.calc-button-primary') as HTMLButtonElement
    expect(apply.disabled).toBe(true)
    const tiles = [...view.container.querySelectorAll('.calc-picker-tile')]
    // 표식 아이콘이 앞 · 표시명이 원본과 다르면 풍선에 원본(지금 판 타일).
    expect(tiles[0]?.textContent).toBe('remove표시 A')
    expect(tiles[0]?.getAttribute('title')).toBe('표시 A\n원본 공정: P-A')
    fireEvent.click(tiles[0] as Element)
    expect(view.container.querySelector('.calc-picker-count')?.textContent).toBe('선택 2 / 3')
    expect(tiles.map((tile) => tile.getAttribute('aria-selected'))).toEqual(['true', 'false', 'true'])
    fireEvent.change(view.container.querySelector('.calc-picker-search') as Element, { target: { value: '표시' } })
    expect(tiles.map((tile) => (tile as HTMLElement).hidden)).toEqual([false, true, true])
    fireEvent.click(apply)
    expect(applied).toEqual(['P-A', 'P-C'])
  })

  it('판을 열면 찾기 칸에 초점이 선다(지금 공용 공정 판 process_field.js — 그림 한 장 뒤)', async () => {
    const texts = { title: '공정', icon: 'filter_alt', search: '찾기', search_label: '공정 찾기', all: '전체', apply: '적용', none: '없음', count: '선택 {n} / {total}' }
    const view = render(<ProcessPicker texts={texts} options={['P-A']} labels={['P-A']} selected={[]} onApply={() => {}} onClose={() => {}} />)
    await waitFor(() => expect(document.activeElement).toBe(view.container.querySelector('.calc-picker-search')))
  })

  it('「전체」 는 공용 값을 지우고 닫는다 — 지울 값이 없으면 잠김(지금 shared_process.clear)', () => {
    let cleared = 0
    let closed = 0
    const view = render(
      <ProcessPicker
        texts={TEXTS}
        options={['P-A', 'P-B']}
        labels={['P-A', 'P-B']}
        selected={['P-A']}
        hasShared
        onClear={() => (cleared += 1)}
        onApply={() => {}}
        onClose={() => (closed += 1)}
      />,
    )
    const all = view.container.querySelector('.calc-picker-all') as HTMLButtonElement
    expect(all.disabled).toBe(false)
    fireEvent.click(all)
    expect([cleared, closed]).toEqual([1, 1])
    cleanup()
    const empty = render(
      <ProcessPicker texts={TEXTS} options={['P-A']} labels={['P-A']} selected={[]} hasShared={false} onClear={() => {}} onApply={() => {}} onClose={() => {}} />,
    )
    expect((empty.container.querySelector('.calc-picker-all') as HTMLButtonElement).disabled).toBe(true)
  })

  it('하나 고름 — 「N개 공정」 · 「전체」 · 「적용」 줄 없음 · 다른 타일 누름이 곧 적용 · 지금 공정 누름은 보내지 않음(지금 single 갈래)', () => {
    const sent: string[][] = []
    let closed = 0
    const view = render(
      <ProcessPicker
        mode="single"
        texts={{ ...TEXTS, count: '{total}개 공정' }}
        options={['P-A', 'P-B', 'P-C']}
        labels={['P-A', 'P-B', 'P-C']}
        selected={['P-B']}
        onApply={(chosen) => sent.push(chosen)}
        onClose={() => (closed += 1)}
      />,
    )
    expect(view.container.querySelector('.calc-picker-count')?.textContent).toBe('3개 공정')
    expect((view.container.querySelector('.calc-picker-actions') as HTMLElement).hidden).toBe(true)
    const tiles = [...view.container.querySelectorAll('.calc-picker-tile')]
    fireEvent.click(tiles[1] as Element)
    expect([sent, closed]).toEqual([[], 0])
    fireEvent.click(tiles[2] as Element)
    expect([sent, closed]).toEqual([[['P-C']], 1])
  })

  it('판 키 — 방향 한 칸 · 줄 단위 · 끝에서 멈춤(지금 stepIndex) · 「적용」 상태(모두 켬 = 고르지 않음)', () => {
    expect(stepIndex(0, 'ArrowRight', 5, 3)).toBe(1)
    expect(stepIndex(1, 'ArrowDown', 5, 3)).toBe(4)
    expect(stepIndex(4, 'ArrowDown', 5, 3)).toBe(4)
    expect(stepIndex(2, 'End', 5, 3)).toBe(4)
    expect(stepIndex(2, 'a', 5, 3)).toBeNull()
    expect(applyState(false, ['A', 'B'], [], 2)).toBe('same')
    expect(applyState(false, ['A'], [], 2)).toBe('ready')
    expect(applyState(true, ['A'], [], 2)).toBe('none')
  })
})

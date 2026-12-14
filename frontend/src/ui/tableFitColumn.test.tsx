// Purpose: 시험 — 줄이는 칸을 준 읽기 표(Static Capa 두 표 — 보드 답 NB-FIT-STATIC 다)는 칸보다 넓으면 그 칸만 줄여 표 칸 폭에 맞추고, 바닥까지 줄여도 넘치면 옆으로 밀며, 주지 않은 표는 지금 그대로 민다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

// Static Capa 경고 표 꼴 — 년월 · 공정(large 400) · 숫자 칸 여섯(small 75), 기준 폭 합 925px.
const NAMES = ['년월', '공정', '확보율', '가용대수', '소요대수', '경고까지 필요', '확보까지 추가', '총 추가 필요']
const TABLE: TableBlock = {
  columns: NAMES.map((name) => ({ name, label: name, kind: 'text' as const, align: 'left' as const, width: name === '공정' ? ('large' as const) : ('small' as const) })),
  rows: [NAMES.map((name) => ({ value: name, text: name }))],
  height: 'content',
}
const FIT = { name: '공정', floor: 'medium' } as const

function drawn(inner: number, screen: string, fit: boolean): { minWidth: string; cols: number[] } {
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.classList.contains('capa-table-scroll') ? inner : 0
  })
  const view = render(fit ? <DataTable screen={screen} name="t" table={TABLE} csv={null} fitColumn={FIT} /> : <DataTable screen={screen} name="t" table={TABLE} csv={null} />)
  const table = view.container.querySelector<HTMLTableElement>('table')
  const cols = [...(table?.querySelectorAll('col') ?? [])].map((col) => Number.parseFloat(col.style.width))
  return { minWidth: table?.style.minWidth ?? '', cols }
}

/** 칸 % 를 표 폭(px)으로. */
const px = (cols: number[], width: number) => cols.map((share) => Math.round((share * width) / 100))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('읽기 표 — 줄이는 칸(fitColumn)', () => {
  it('1280 차례 접힘(칸 899)은 공정 칸만 374 로 줄여 여덟 칸이 표 칸에 다 든다 — 숫자 칸 75 그대로', () => {
    const { minWidth, cols } = drawn(899, 'fit_a', true)
    expect(minWidth).toBe('899px')
    expect(px(cols, 899)).toEqual([75, 374, 75, 75, 75, 75, 75, 75])
  })

  it('1280 차례 펼침(칸 760)도 공정 칸 235 로 다 든다', () => {
    const { minWidth, cols } = drawn(760, 'fit_b', true)
    expect(minWidth).toBe('760px')
    expect(px(cols, 760)).toEqual([75, 235, 75, 75, 75, 75, 75, 75])
  })

  it('바닥(medium 200)까지 줄여도 넘치면 바닥 폭으로 옆으로 민다', () => {
    expect(drawn(600, 'fit_c', true).minWidth).toBe('725px')
  })

  it('넉넉하면 지금처럼 남는 폭을 칸마다 같은 몫으로 더한다', () => {
    const { minWidth, cols } = drawn(1074, 'fit_d', true)
    expect(minWidth).toBe('925px')
    expect(px(cols, 1074)).toEqual([94, 419, 94, 94, 94, 94, 94, 94])
  })

  it('주지 않은 표는 지금 그대로 기준 폭 925 로 옆으로 민다', () => {
    expect(drawn(899, 'fit_e', false).minWidth).toBe('925px')
  })
})

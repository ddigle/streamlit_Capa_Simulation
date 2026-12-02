// Purpose: 시험 — 읽기 표 — 찾기 · 정렬.
import { describe, expect, it } from 'vitest'
import type { Cell } from '../api/types.ts'
import { autoColumnPx, barFill, cellMatches, matches, nextSort, resultLabel, rowWindow, searchHits, stepHit, visibleOrder } from './table.ts'

const row = (process: string, label: string, rate: number | null): Cell[] => [
  { value: process, text: label },
  { value: rate, text: rate === null ? '' : `${(rate * 100).toFixed(2)}%` },
]

const rows = [row('PROC-B', '표시 B', 0.9), row('PROC-A', '표시 A', null), row('PROC-C', '표시 C', 0.8)]

describe('읽기 표 — 찾기 · 정렬', () => {
  it('보일 글과 원래 값 둘 다에서 찾는다(대소문자 무시)', () => {
    expect(matches(rows[0] ?? [], 'proc-b')).toBe(true)
    expect(matches(rows[0] ?? [], '표시 B')).toBe(true)
    expect(matches(rows[0] ?? [], '90.00')).toBe(true)
    expect(matches(rows[0] ?? [], 'zzz')).toBe(false)
    expect(matches(rows[0] ?? [], '   ')).toBe(true)
  })

  it('머리 누름은 오름 → 내림 → 처음 차례로 돈다', () => {
    expect(nextSort(null, 1)).toEqual({ column: 1, dir: 'asc' })
    expect(nextSort({ column: 1, dir: 'asc' }, 1)).toEqual({ column: 1, dir: 'desc' })
    expect(nextSort({ column: 1, dir: 'desc' }, 1)).toBeNull()
    expect(nextSort({ column: 1, dir: 'desc' }, 0)).toEqual({ column: 0, dir: 'asc' })
  })

  it('원래 값으로 정렬하고 빈 칸은 늘 끝에 둔다', () => {
    expect(visibleOrder(rows, { column: 1, dir: 'asc' })).toEqual([2, 0, 1])
    expect(visibleOrder(rows, { column: 1, dir: 'desc' })).toEqual([0, 2, 1])
    expect(visibleOrder(rows, { column: 0, dir: 'asc' })).toEqual([1, 0, 2])
    expect(visibleOrder(rows, null)).toEqual([0, 1, 2])
  })

  it('찾기는 줄을 거르지 않고 맞는 칸을 보이는 차례로 짚는다(지금 표 도구 막대 찾기)', () => {
    const order = visibleOrder(rows, { column: 1, dir: 'asc' })
    expect(order).toHaveLength(3)
    expect(searchHits(rows, order, 'proc-c')).toEqual([{ position: 0, column: 0 }])
    expect(searchHits(rows, order, '표시')).toEqual([
      { position: 0, column: 0 },
      { position: 1, column: 0 },
      { position: 2, column: 0 },
    ])
    expect(searchHits(rows, order, '  ')).toEqual([])
    expect(cellMatches({ value: 0.9, text: '90.00%' }, '90.00')).toBe(true)
    expect(resultLabel(1)).toBe('1 result')
    expect(resultLabel(3)).toBe('3 results')
    expect(resultLabel(0)).toBe('0 results')
  })

  it('위아래 이동은 끝에서 처음으로 돈다', () => {
    expect(stepHit(-1, 3, 1)).toBe(0)
    expect(stepHit(2, 3, 1)).toBe(0)
    expect(stepHit(0, 3, -1)).toBe(2)
    expect(stepHit(-1, 3, -1)).toBe(2)
    expect(stepHit(0, 0, 1)).toBe(-1)
  })
})

describe('읽기 표 — 보이는 줄 · 막대', () => {
  it('스크롤 자리에서 보이는 줄과 위아래 여유만 고른다', () => {
    expect(rowWindow(10_000, 0, 560, 31)).toEqual({ start: 0, end: 35 })
    expect(rowWindow(10_000, 3100, 560, 31)).toEqual({ start: 92, end: 127 })
    expect(rowWindow(20, 3100, 560, 31)).toEqual({ start: 20, end: 20 })
    expect(rowWindow(0, 0, 560, 31)).toEqual({ start: 0, end: 0 })
  })

  it('막대는 끝을 넘지 않고 빈 값은 비운다', () => {
    expect(barFill(0.55, 0, 1.1)).toBeCloseTo(0.5)
    expect(barFill(2, 0, 1.1)).toBe(1)
    expect(barFill(null, 0, 1.1)).toBe(0)
    expect(barFill(Number.POSITIVE_INFINITY, 0, 1.1)).toBe(0)
  })
})

describe('읽기 표 — 자동 폭(지금 glide)', () => {
  it('가장 넓은 글 + 여백 14 를 올림하고 44 ~ 438 에 가둔다', () => {
    expect(autoColumnPx([34.2, 20])).toBe(49)
    expect(autoColumnPx([256.4])).toBe(271)
    expect(autoColumnPx([3])).toBe(44)
    expect(autoColumnPx([])).toBe(44)
    expect(autoColumnPx([900])).toBe(438)
  })
})

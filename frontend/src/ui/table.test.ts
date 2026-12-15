// Purpose: 시험 — 읽기 표 — 찾기 · 정렬.
import { describe, expect, it } from 'vitest'
import type { Cell } from '../api/types.ts'
import {
  autoColumnPx,
  barFill,
  cellMatches,
  columnShares,
  fitColumnPx,
  glideAutoPx,
  glideSampleRows,
  headFloorPx,
  matches,
  nextSort,
  resultLabel,
  rowWindow,
  searchHits,
  stepHit,
  visibleOrder,
} from './table.ts'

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

describe('읽기 표 — 칸 폭 나눔(지금 glide grow)', () => {
  it('남는 폭은 칸마다 같은 몫이다 — 폭 비가 아니다(Static Capa 확보율 표: small 다섯 · large 하나)', () => {
    const base = [75, 400, 75, 75, 75, 75]
    const shares = columnShares(base, 1076)
    const px = shares.map((share) => (share / 100) * 1076)
    // 지금 앱 실측(머리 없는 Chrome, 표 폭 1076): 126 · 450 · 125 · 125 · 125 · 126 — 칸마다 (1076 − 775) / 6 ≈ 50.2 를 더한 값.
    expect(px.map((width) => Math.round(width))).toEqual([125, 450, 125, 125, 125, 125])
    expect(shares.reduce((sum, share) => sum + share, 0)).toBeCloseTo(100, 6)
  })
  it('표 칸이 기준 폭 합보다 좁거나 아직 재지 않았으면 기준 폭 비 그대로다(표 안에서 가로로 민다)', () => {
    expect(columnShares([75, 400], 300).map((share) => share.toFixed(2))).toEqual(['15.79', '84.21'])
    expect(columnShares([75, 400], 0).map((share) => share.toFixed(2))).toEqual(['15.79', '84.21'])
    expect(columnShares([], 500)).toEqual([])
    // 붙박이 칸은 늘지 않는다 — 지금 Qual 「호기별」 표(874px 칸: 붙박이 80 + 다섯 칸이 187px 를 고루 → 109.4 · 117.4 · 145.4 · 133.4 · 287.4).
    const pinned = columnShares([80, 72, 80, 108, 96, 250], 873, [false, true, true, true, true, true]).map((share) => ((share * 873) / 100).toFixed(1))
    expect(pinned).toEqual(['80.0', '109.4', '117.4', '145.4', '133.4', '287.4'])
  })
})

describe('읽기 표 — 줄이는 칸 하나(보드 답 NB-FIT-STATIC 다)', () => {
  // Static Capa 경고 표 — 년월 75 · 공정 large 400 · 숫자 칸 75 여섯(기준 폭 합 925).
  const base = [75, 400, 75, 75, 75, 75, 75, 75]
  it('넘치면 그 칸만 모자란 만큼 줄이고 다른 칸은 그대로다(1280 차례 접힘 899 · 펼침 760 — 막대 보임 칸)', () => {
    expect(fitColumnPx(base, 899, 1, 200)).toEqual([75, 374, 75, 75, 75, 75, 75, 75])
    expect(fitColumnPx(base, 760, 1, 200)).toEqual([75, 235, 75, 75, 75, 75, 75, 75])
  })
  it('바닥 아래로는 줄이지 않는다 — 그래도 넘치면 표 안에서 가로로 민다', () => {
    expect(fitColumnPx(base, 600, 1, 200)).toEqual([75, 200, 75, 75, 75, 75, 75, 75])
  })
  it('넉넉하거나 아직 재지 않았으면(0) · 칸이 없거나 숨겼으면(0) 기준 폭 그대로다', () => {
    expect(fitColumnPx(base, 1074, 1, 200)).toEqual(base)
    expect(fitColumnPx(base, 925, 1, 200)).toEqual(base)
    expect(fitColumnPx(base, 0, 1, 200)).toEqual(base)
    expect(fitColumnPx(base, 899, -1, 200)).toEqual(base)
    expect(fitColumnPx([75, 0, 75], 100, 1, 0)).toEqual([75, 0, 75])
  })
  it('앞 몫(색인 칸)도 넘침에 든다', () => {
    expect(fitColumnPx(base, 899, 1, 200, 45)).toEqual([75, 329, 75, 75, 75, 75, 75, 75])
  })
})

describe('읽기 표 — 줄이는 칸을 준 표의 머리 글 바닥', () => {
  // Static Capa 경고 표 — 머리 글이 84.1px 를 쓰는 두 칸(「경고까지 필요」 · 「확보까지 추가」)만 75 로 모자란다.
  const base = [75, 400, 75, 75, 75, 75, 75, 75]
  const heads = [44, 44, 48, 60, 60, 85, 85, 76]
  const fitted = (box: number) => fitColumnPx(headFloorPx(base, heads, box, 1, 200), box, 1, 200)
  it('모자란 머리 글만 다 들게 올리고 그 몫은 줄이는 칸이 더 내준다 — 합은 칸 안 폭 그대로(1280 접힘 · 펼침)', () => {
    expect(fitted(914)).toEqual([75, 368, 75, 75, 75, 85, 85, 76])
    expect(fitted(760)).toEqual([75, 214, 75, 75, 75, 85, 85, 76])
  })
  it('줄이는 칸이 바닥에 닿으면 내줄 수 있는 만큼만 올린다 — 없던 가로 굴림이 서지 않는다', () => {
    const squeezed = fitted(735.5)
    expect(squeezed[1]).toBe(200)
    expect(squeezed.reduce((sum, px) => sum + px, 0)).toBeCloseTo(735.5)
    expect(squeezed[5]).toBe(80)
    expect(fitted(725)).toEqual([75, 200, 75, 75, 75, 75, 75, 75])
  })
  it('이미 가로로 미는 좁은 표는 머리 글을 다 들인다', () => {
    expect(fitted(390)).toEqual([75, 200, 75, 75, 75, 85, 85, 76])
  })
  it('남는 폭을 받아 이미 다 들면 · 아직 재지 못했으면 · 줄이는 칸이 없으면 기준 폭 그대로다', () => {
    expect(headFloorPx(base, heads, 1010, 1, 200)).toEqual(base)
    expect(headFloorPx(base, heads, 0, 1, 200)).toEqual(base)
    expect(headFloorPx(base, [], 914, 1, 200)).toEqual(base)
    expect(headFloorPx(base, heads, 914, -1, 200)).toEqual(base)
  })
})

describe('glide 자동 폭 표본 · 튀는 값(지금 Streamlit 번들 glide measureColumn)', () => {
  it('열 줄까지는 모두, 넘으면 첫 아홉 줄과 끝 줄만 잰다', () => {
    const ten = Array.from({ length: 10 }, (_, index) => index)
    expect(glideSampleRows(ten)).toEqual(ten)
    const many = Array.from({ length: 28 }, (_, index) => index)
    expect(glideSampleRows(many)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 27])
  })

  it('표본이 다섯을 넘으면 평균(글 + 여백)의 두 배 이상인 칸은 빼고 머리 폭과 견준다', () => {
    // 빈 칸 다섯 + 긴 글 하나(평균 (14×5 + 114)/6 ≈ 30.7 — 114 ≥ 61 → 뺌): 머리 「Main 설비」 51px → 65px(지금 앱 390 창 칸 폭).
    expect(glideAutoPx(51, [0, 0, 0, 0, 0, 100])).toBe(65)
    // 다섯 이하는 빼지 않는다.
    expect(glideAutoPx(51, [0, 0, 0, 0, 100])).toBe(114)
    // 머리만 · 최소 · 최대는 autoColumnPx 그대로.
    expect(glideAutoPx(3, [])).toBe(autoColumnPx([3]))
    expect(glideAutoPx(900, [])).toBe(438)
  })
})

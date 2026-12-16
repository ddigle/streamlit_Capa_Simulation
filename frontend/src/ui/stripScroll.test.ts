// Purpose: 넘치는 줄의 굴림 셈 — 고른 칸이 보이게 할 가로 위치(지금 탭 줄 revealScroll 과 같은 셈 — B1)와 칸이 더 있는 쪽(지금 overflowEdges).
import { describe, expect, it } from 'vitest'
import { EDGE_PX, revealScroll, stripMore } from './stripScroll.ts'

describe('지금 탭 보이게 굴리기', () => {
  it('보이면 그대로, 오른쪽 밖이면 끝을 가장자리 폭만큼 들이고, 왼쪽 밖이면 앞을 들인다', () => {
    expect(revealScroll(100, 200, 0, 1000)).toBe(0)
    expect(revealScroll(1702 - 324, 1883 - 324, 0, 1092)).toBe(1883 - 324 - 1092 + EDGE_PX)
    expect(revealScroll(10, 120, 400, 1000)).toBe(0)
    expect(revealScroll(500, 600, 400, 1000)).toBe(400)
  })
})

describe('칸이 더 있는 쪽', () => {
  it('넘치지 않으면 없고, 처음 · 가운데 · 끝을 가른다 — 1px 안쪽은 끝', () => {
    expect([stripMore(0, 300, 300), stripMore(0, 301, 300)]).toEqual(['', ''])
    expect([0, 1, 1.5, 100, 198.5, 199, 200].map((left) => stripMore(left, 500, 300))).toEqual(['end', 'end', 'both', 'both', 'both', 'start', 'start'])
  })
})

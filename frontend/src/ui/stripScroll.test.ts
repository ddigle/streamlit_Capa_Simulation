// Purpose: 넘치는 줄의 굴림 셈 — 고른 칸이 보이게 할 가로 위치(지금 탭 줄 revealScroll 과 같은 셈 — B1).
import { describe, expect, it } from 'vitest'
import { EDGE_PX, revealScroll } from './stripScroll.ts'

describe('지금 탭 보이게 굴리기', () => {
  it('보이면 그대로, 오른쪽 밖이면 끝을 가장자리 폭만큼 들이고, 왼쪽 밖이면 앞을 들인다', () => {
    expect(revealScroll(100, 200, 0, 1000)).toBe(0)
    expect(revealScroll(1702 - 324, 1883 - 324, 0, 1092)).toBe(1883 - 324 - 1092 + EDGE_PX)
    expect(revealScroll(10, 120, 400, 1000)).toBe(0)
    expect(revealScroll(500, 600, 400, 1000)).toBe(400)
  })
})

// Purpose: 넘치는 줄의 굴림 셈 — 고른 칸이 보이게 할 가로 위치(지금 탭 줄 revealScroll 과 같은 셈 — B1)와 칸이 더 있는 쪽(지금 overflowEdges — 몇 px 넘침은 없음, 시작 쪽 문턱은 줄이 따로 줄 수 있음).
import { describe, expect, it } from 'vitest'
import { EDGE_PX, revealScroll, STRIP_SLACK_PX, stripMore } from './stripScroll.ts'

describe('지금 탭 보이게 굴리기', () => {
  it('보이면 그대로, 오른쪽 밖이면 끝을 가장자리 폭만큼 들이고, 왼쪽 밖이면 앞을 들인다', () => {
    expect(revealScroll(100, 200, 0, 1000)).toBe(0)
    expect(revealScroll(1702 - 324, 1883 - 324, 0, 1092)).toBe(1883 - 324 - 1092 + EDGE_PX)
    expect(revealScroll(10, 120, 400, 1000)).toBe(0)
    expect(revealScroll(500, 600, 400, 1000)).toBe(400)
  })
})

describe('칸이 더 있는 쪽', () => {
  it('넘치지 않으면 없고, 처음 · 가운데 · 끝을 가른다 — 가린 폭이 문턱 안쪽인 쪽은 끝', () => {
    expect(STRIP_SLACK_PX).toBe(4)
    expect([stripMore(0, 300, 300), stripMore(0, 301, 300)]).toEqual(['', ''])
    expect([0, 4, 4.5, 100, 195.5, 196, 200].map((left) => stripMore(left, 500, 300))).toEqual(['end', 'end', 'both', 'both', 'both', 'start', 'start'])
  })

  it('몇 px 만 넘친 줄은 어느 쪽에 굴려 두어도 표지가 없다 — 문턱을 넘으면 선다', () => {
    expect([0, 1, 2].map((left) => stripMore(left, 1002, 1000))).toEqual(['', '', ''])
    expect([0, 4].map((left) => stripMore(left, 1004, 1000))).toEqual(['', ''])
    expect([0, 5].map((left) => stripMore(left, 1005, 1000))).toEqual(['end', 'start'])
  })

  it('시작 쪽 문턱을 따로 받으면 그 쪽만 넓어진다 — 끝 쪽 문턱은 그대로', () => {
    expect([10, 10.4, 11].map((left) => stripMore(left, 984 + left, 984, 11))).toEqual(['', '', ''])
    expect([11.5, 12].map((left) => stripMore(left, 984 + left, 984, 11))).toEqual(['start', 'start'])
    expect(stripMore(10, 994, 984)).toBe('start')
    expect([0, 5].map((left) => stripMore(left, 989, 984, 11))).toEqual(['end', ''])
  })

  it('칸 하나(앱 탭 최소 5.5rem — 14px 글자에서 77px)라도 가려졌으면 어디에 굴려 두어도 표지가 선다 — 시작 쪽 문턱을 넓혀도', () => {
    for (const slack of [STRIP_SLACK_PX, 11]) {
      for (const hidden of [77, 88, 400]) {
        for (let left = 0; left <= hidden; left += 0.5) expect(stripMore(left, 1000 + hidden, 1000, slack)).not.toBe('')
      }
    }
  })
})

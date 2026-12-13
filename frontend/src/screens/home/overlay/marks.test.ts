// Purpose: 시험 — HOME 겹층 재료 읽기(markCells · homeMarks): 서버 배열 줄을 칸 이름 사전으로 풀고, 덩이가 없으면 빈 목록이다.
import { describe, expect, it } from 'vitest'
import type { HomeMarks } from '../types.ts'
import { homeMarks, markCells } from './marks.ts'

const LINK = ['DEMO-공정 A', 202601, 0.9, 0.9, 3, 4, 0]
const MARKS: HomeMarks = {
  cols: ['m', 'process', 'verdict', 'rate', 'x', 'y', 'w', 'h', 'link'],
  lob: [[0, 'DEMO-공정 A', 'warning', '96%', 15, 210, 70, 111, LINK]],
  top5: [[0, 'DEMO-공정 A', 'warning', '96%', 6.5, 321, 15, 280, LINK, 1]],
  key: [[1, 'DEMO-공정 B', null, '110%', 100, 36, 100, 29, null]],
  bn: [[2, null, null, null, 200, 65, 100, 29, null, 2]],
  now: { m: 2, label: '26.03' },
  lob_label: { x: 0, y: 171, w: 260, h: 150 },
}

describe('markCells', () => {
  it('줄을 cols 차례의 이름으로 풀고 top5 · bn 은 끝 칸을 순위로 읽는다', () => {
    expect(markCells(MARKS, 'lob')).toEqual([
      { m: 0, process: 'DEMO-공정 A', verdict: 'warning', rate: '96%', x: 15, y: 210, w: 70, h: 111, link: LINK, rank: null },
    ])
    expect(markCells(MARKS, 'top5')[0]).toMatchObject({ x: 6.5, rank: 1, link: LINK })
    expect(markCells(MARKS, 'key')[0]).toMatchObject({ process: 'DEMO-공정 B', verdict: null, link: null, rank: null })
    expect(markCells(MARKS, 'bn')[0]).toMatchObject({ m: 2, process: null, rank: 2 })
    expect(MARKS.cols).toEqual(Object.keys(markCells(MARKS, 'lob')[0]!).slice(0, MARKS.cols.length))
  })

  it('덩이가 없으면(옛 응답) 빈 목록 · homeMarks 는 맥락의 marks 덩이를 꺼낸다', () => {
    expect(markCells(undefined, 'bn')).toEqual([])
    const seen: string[] = []
    const block = <T,>(name: string): T | undefined => {
      seen.push(name)
      return (name === 'marks' ? MARKS : undefined) as T | undefined
    }
    expect(homeMarks({ block })).toBe(MARKS)
    expect(seen).toEqual(['marks'])
  })
})

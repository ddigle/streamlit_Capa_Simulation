// Purpose: 시험 — HOME 칸 누름 읽기(parse_home_cell_link 와 같은 규칙).
import { describe, expect, it } from 'vitest'
import { finite, firstHomeCellLink, homeCellLink, monthOf, processDetailHref } from './click.ts'

describe('HOME 칸 누름 읽기(parse_home_cell_link 와 같은 규칙)', () => {
  it('앞의 hover 칸 수와 무관하게 끝 일곱 칸을 읽는다', () => {
    const tail = ['Mold', 202703, 0.92, 0.95, 19, 20, -3]
    expect(homeCellLink(['hover a', 'hover b', ...tail])).toEqual({
      process: 'Mold',
      month: 202703,
      displayedRate: 0.92,
      rawRate: 0.95,
      available: 19,
      required: 20,
      executionDelta: -3,
    })
    expect(homeCellLink(tail)?.process).toBe('Mold')
  })

  it('공정이 비거나 달이 꼴 밖이면 이동하지 않는다(과거 실적 칸)', () => {
    expect(homeCellLink([null, null, null, null, null, null, null])).toBeNull()
    expect(homeCellLink(['  ', 202703, 1, 1, 1, 1, 0])).toBeNull()
    expect(homeCellLink(['Mold', 202713, 1, 1, 1, 1, 0])).toBeNull()
    expect(homeCellLink(['Mold', 2027031, 1, 1, 1, 1, 0])).toBeNull()
    expect(homeCellLink(['Mold', 202703.5, 1, 1, 1, 1, 0])).toBeNull()
    expect(homeCellLink(['Mold', 202703, 1])).toBeNull()
    expect(homeCellLink('Mold')).toBeNull()
  })

  it('빈 값 · NaN · 참거짓은 null, 보정 증감 빈 값은 0, 공정은 다듬는다', () => {
    expect(homeCellLink([' Mold ', '202703', 'x', null, true, Number.NaN, null])).toEqual({
      process: 'Mold',
      month: 202703,
      displayedRate: null,
      rawRate: null,
      available: null,
      required: null,
      executionDelta: 0,
    })
    expect(finite('')).toBeNull()
    expect(finite(' 1.5 ')).toBe(1.5)
    expect(finite(Number.POSITIVE_INFINITY)).toBeNull()
    expect(monthOf(100001)).toBe(100001)
    expect(monthOf(100000)).toBeNull()
  })

  it('누른 점들 가운데 이동할 첫 칸, 공정 Capa 상세 주소', () => {
    const link = firstHomeCellLink([
      { curveNumber: 0, pointNumber: 1, x: 'a', y: 'b', customdata: [null, null, null, null, null, null, null] },
      { curveNumber: 1, pointNumber: 2, x: 'c', y: 'd', customdata: ['Mold', 202703, 1, 1, 1, 1, 0] },
    ])
    expect(link?.process).toBe('Mold')
    expect(link && processDetailHref(link)).toBe('/process_capa_detail?process=Mold&month=202703&from=home')
    expect(firstHomeCellLink([])).toBeNull()
  })
})

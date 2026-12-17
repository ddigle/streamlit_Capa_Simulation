// Purpose: 시험 — 카드 목록 표 짓기: 칸 차례 · 글(분류 「글자 이름」 · 분류 없음 · 상태 · 빈 날짜 · 「도면 밖」 표지와 머리 풍선), 숨긴 카드 줄 표지, 분류 색 칸 표지, 층 고르기 판의 층 모으기.
import { describe, expect, it } from 'vitest'
import type { ImproveCategory, ImproveListRow } from '../../improve/types.ts'
import { CAT_COLUMN, catText, cardsTable, cellMarks, floorChoices, floorsText, rowMarks, seenFloors, THUMB_COLUMN } from './table.ts'

const CATS: ImproveCategory[] = [
  { id: 1, name: '분류 1', letter: '1', order: 0, retired: false, color: 'blue' },
  { id: 2, name: '분류 2', letter: '', order: 1, retired: true, color: 'rose' },
]

function row(no: number, over: Partial<ImproveListRow> = {}): ImproveListRow {
  return {
    no,
    title: `합성 카드 ${no}`,
    floor: 'C1-2F',
    floor_label: 'C1 2F',
    place: 'DEMO 영역 A · DEMO-EQP-01',
    cat: 1,
    state: 'doing',
    before: '2026-12-01',
    after: null,
    author: 'DEMO 사용자 A',
    thumb: `/improve/photos/${no}/1.t.jpg`,
    off_plan: null,
    hidden: false,
    mine: false,
    ...over,
  }
}

describe('카드 목록 표', () => {
  it('칸 차례와 머리 — 사진 · 번호 · 제목 · 층 · 자리 · 분류 · 상태 · 전/후 날짜 · 쓴 사람 · 도면 밖', () => {
    const table = cardsTable([row(3)], CATS)
    expect(table.columns.map((column) => column.label)).toEqual(['사진', '번호', '제목', '층', '자리', '분류', '상태', '전 날짜', '후 날짜', '쓴 사람', '도면 밖'])
    expect(table.columns[THUMB_COLUMN]?.name).toBe('thumb')
    expect(table.columns[CAT_COLUMN]?.name).toBe('cat')
    expect(table.columns.find((column) => column.name === 'off_plan')?.help).toBeTruthy()
    expect(table.columns.find((column) => column.name === 'no')?.align).toBe('right')
    expect(table.rows[0]?.map((cell) => cell.text)).toEqual(['', '3', '합성 카드 3', 'C1 2F', 'DEMO 영역 A · DEMO-EQP-01', '1 분류 1', '진행 중', '2026-12-01', '', 'DEMO 사용자 A', ''])
  })

  it('분류 없음 · 글자 없는 분류 · 목록에 없는 분류, 완료 · 오늘 상태 없음, 도면 밖 표지', () => {
    const table = cardsTable(
      [row(4, { cat: null, state: 'done', after: '2026-12-10' }), row(5, { cat: 2, state: null, off_plan: 'canvas' }), row(6, { cat: 9 })],
      CATS,
    )
    const texts = table.rows.map((cells) => cells.map((cell) => cell.text))
    expect(texts[0]?.slice(5, 9)).toEqual(['분류 없음', '완료', '2026-12-01', '2026-12-10'])
    expect(texts[1]?.[5]).toBe('분류 2')
    expect(texts[1]?.[6]).toBe('')
    expect(texts[1]?.[10]).toBe('도면 밖')
    expect(texts[2]?.[5]).toBe('#9')
    // 빈 값은 빈 글(「None」 · 0 아님 — UI-DAT-06).
    expect(table.rows[0]?.[8]?.value).toBe('2026-12-10')
    expect(table.rows[1]?.[8]?.value).toBeNull()
  })

  it('숨긴 카드 줄은 흐림 표지, 분류 칸만 색 낱말', () => {
    const rows = [row(1, { hidden: true }), row(2, { cat: null })]
    expect(rowMarks(rows[0])).toEqual({ 'data-hidden': 'true' })
    expect(rowMarks(rows[1])).toEqual({ 'data-hidden': undefined })
    expect(cellMarks(rows[0], CAT_COLUMN, CATS)).toEqual({ 'data-cat-color': 'blue' })
    expect(cellMarks(rows[0], CAT_COLUMN + 1, CATS)).toEqual({})
    expect(cellMarks(rows[1], CAT_COLUMN, CATS)).toEqual({})
    expect(catText(null, CATS)).toBe('분류 없음')
  })

  it('층 고르기 판 — 본 답들의 층을 모으고(같으면 같은 Map), 고른 층을 더해 층 낱말 차례', () => {
    const first = seenFloors(new Map(), [row(1), row(2, { floor: 'C1-10F', floor_label: 'C1 10F' })])
    expect([...first]).toEqual([
      ['C1-2F', 'C1 2F'],
      ['C1-10F', 'C1 10F'],
    ])
    expect(seenFloors(first, [row(3)])).toBe(first)
    expect(floorChoices(first, ['C2-1F'])).toEqual([
      { floor: 'C1-2F', label: 'C1 2F' },
      { floor: 'C1-10F', label: 'C1 10F' },
      { floor: 'C2-1F', label: 'C2-1F' },
    ])
    const count = (n: number) => `${n}개`
    expect(floorsText([], first, '전체', count)).toBe('전체')
    expect(floorsText(['C1-10F'], first, '전체', count)).toBe('C1 10F')
    expect(floorsText(['C1-2F', 'C1-10F'], first, '전체', count)).toBe('2개')
  })
})

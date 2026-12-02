// Purpose: 시험 — 표 보기 팝오버.
import { describe, expect, it } from 'vitest'
import { TABLE_VIEW, filterChoices, narrowed, viewButton, viewRows } from './tableView.ts'

describe('표 보기 팝오버', () => {
  it('적용 보기가 행을 줄였을 때만 표지 · 거름 아이콘 · 잠김 풍선', () => {
    expect(viewButton(false)).toEqual({ label: '표 보기', icon: 'view_column', help: null })
    expect(viewButton(true)).toEqual({ label: '표 보기 · 필터', icon: 'filter_alt', help: TABLE_VIEW.notice })
    // 모든 값을 고른 거름은 행을 줄이지 않는다 — 표지가 없다(지금 view_of).
    expect(narrowed(3, 3)).toBe(false)
    expect(narrowed(1, 3)).toBe(true)
  })

  it('선택지가 상한을 넘는 칸은 적어 둔 값만으로 서고, 그 값이 없으면 칸이 없다', () => {
    const many = Array.from({ length: 201 }, (_, i) => `EQ-${String(i).padStart(3, '0')}`)
    expect(filterChoices(many.slice(0, 200), [])).toHaveLength(200)
    expect(filterChoices(many, [])).toBeNull()
    expect(filterChoices(many, ['EQ-007'])).toEqual(['EQ-007'])
  })
})

describe('보이는 행', () => {
  type R = { name: string; read: boolean }
  const read = [
    { name: '고장', read: true },
    { name: 'PM', read: true },
  ]
  const added = { name: '', read: false }
  it('모든 값을 고른 거름은 새로 더한 빈 행까지 그대로 보이고 표지가 없다', () => {
    const keeps = (row: R) => ['고장', 'PM'].includes(row.name)
    expect(viewRows([...read, added], read, keeps)).toEqual({ filtered: false, visible: [...read, added] })
  })
  it('행을 줄이는 거름만 거르고 표지를 단다', () => {
    const keeps = (row: R) => row.name === '고장'
    expect(viewRows([...read, added], read, keeps)).toEqual({ filtered: true, visible: [read[0]] })
  })
})

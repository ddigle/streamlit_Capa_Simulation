import { describe, expect, it } from 'vitest'
import { TABLE_VIEW, filterChoices, narrowed, viewButton } from './tableView.ts'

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

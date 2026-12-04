// Purpose: 시험 — 빈 설비 DB 의 Main 머리 첫 데이터 안내(지금 first_action · _render_first_data_checklist): 단추 · 건수 줄 · 줄 단추가 모두 「엑셀·CSV로 한꺼번에」 길을 부른다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { FirstData, type FirstDataBlock } from './FirstData.tsx'

afterEach(cleanup)

const BLOCK: FirstDataBlock = {
  button: { label: '설비 데이터 입력', icon: 'add', help: '처음 쓰는 화면입니다 — …' },
  rows: [
    { mark: '✗', title: '설비 마스터', count: '0건', action: '설비 마스터 탭에서 붙여넣기' },
    { mark: '✗', title: '비가동 일정', count: '0건', action: '설비 마스터 탭에서 붙여넣기' },
    { mark: '✗', title: '공정별 Cut-off', count: '0건', action: null },
  ],
}

describe('첫 데이터 안내', () => {
  it('primary 단추(풍선) + 건수 줄 셋 — 앞 둘에만 줄 단추, 모두 같은 길', () => {
    const onImport = vi.fn<() => void>()
    render(<FirstData block={BLOCK} onImport={onImport} />)
    const main = screen.getByRole('button', { name: /설비 데이터 입력/ })
    expect(main.className).toContain('stl-button-primary')
    expect(main.getAttribute('aria-describedby')).toBeTruthy()
    const rows = screen.getAllByRole('button', { name: /설비 마스터 탭에서 붙여넣기/ })
    expect(rows).toHaveLength(2)
    expect(screen.getByText('공정별 Cut-off')).toBeTruthy()
    fireEvent.click(main)
    for (const row of rows) fireEvent.click(row)
    expect(onImport).toHaveBeenCalledTimes(3)
  })

  it('저장 등급 밖이면 단추 없이 건수 줄만', () => {
    render(<FirstData block={{ button: null, rows: BLOCK.rows.map((row) => ({ ...row, action: null })) }} onImport={() => undefined} />)
    expect(screen.queryAllByRole('button')).toHaveLength(0)
    expect(screen.getByText('설비 마스터')).toBeTruthy()
  })
})

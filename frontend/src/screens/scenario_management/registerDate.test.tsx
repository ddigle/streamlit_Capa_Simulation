// Purpose: 「DB 등록」 탭 날짜 칸이 지금 bigdataquery_registration 처럼 공용 기간 판(date_panel — 달력 · 빠른 선택 · 「적용」)이고, 상세 조회 기간은 비울 수 있는 칸인지 본다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RegisterDateField } from './RegisterTab.tsx'

afterEach(() => cleanup())

describe('DB 등록 날짜 칸', () => {
  it('조회일 — 기간 판(달력 · 빠른 선택), 비움 칩 없음, 고를 수 있는 범위는 오늘 앞뒤 십 년', () => {
    const view = render(<RegisterDateField label="조회일" start="2026-10-06" end="2026-11-05" today="2026-11-05" name="bigdataquery_catalog_dates" onApply={() => {}} />)
    expect(view.container.querySelector('[data-key="bigdataquery_catalog_dates"] .capa-date-field-text')?.textContent).toBe('26.10.06 → 26.11.05')
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    expect(view.container.querySelector('dialog.capa-date-dialog')).not.toBeNull()
    expect([...view.container.querySelectorAll('.capa-date-chip')].map((chip) => chip.textContent)).not.toContain('비움')
    expect([...view.container.querySelectorAll('.capa-date-chip')].map((chip) => chip.textContent)).not.toContain('전체')
  })

  it('상세 조회 기간 — 비어 있으면 「비어 있음」, 「비움」 칩, 끝은 오늘까지', () => {
    const onApply = vi.fn<(start: string, end: string) => void>()
    const view = render(
      <RegisterDateField label="상세 조회 기간" start="" end="" empty="비어 있음" help="도움" today="2026-11-05" max="2026-11-05" name="bigdataquery_form_detail" onApply={onApply} />,
    )
    expect(view.container.querySelector('.capa-date-field-text')?.textContent).toBe('비어 있음')
    fireEvent.click(view.container.querySelector('.capa-date-field') as Element)
    expect([...view.container.querySelectorAll('.capa-date-chip')].map((chip) => chip.textContent)).toContain('비움')
    expect((view.container.querySelector('[data-day="2026-11-06"]') as HTMLButtonElement | null)?.disabled ?? true).toBe(true)
  })
})

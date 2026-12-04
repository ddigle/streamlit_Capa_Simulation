// Purpose: 시험 — 필요 단축 일정 조건 카드 「공정」 고르기 판(「적용」 뒤에도 팝오버가 열린 채 · 적용한 고름 · 잠긴 「적용」).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { ProcessPicker } from './dialogs.tsx'

afterEach(cleanup)

const OPTIONS = [
  { value: 'WF', label: 'WF 입고검사' },
  { value: 'SAW', label: 'Wafer Saw' },
  { value: 'MOLD', label: 'Mold' },
]

function Host() {
  const [selected, setSelected] = useState<string[]>(['WF', 'SAW', 'MOLD'])
  return <ProcessPicker name="공정" empty="공정 없음" clearLabel="선택 해제" options={OPTIONS} selected={selected} onApply={setSelected} />
}

describe('ProcessPicker', () => {
  it('「적용」 뒤에도 팝오버가 열린 채 적용한 고름을 보이고 「적용」 은 잠긴다(지금 st.popover)', () => {
    const view = render(<Host />)
    fireEvent.click(view.getByRole('button', { name: /WF 입고검사 외 2개/ }))
    fireEvent.click(view.getByRole('button', { name: 'WF 입고검사' }))
    const apply = view.getByRole('button', { name: '적용' })
    expect((apply as HTMLButtonElement).disabled).toBe(false)
    fireEvent.click(apply)
    expect(view.container.querySelector('.shk-popover-panel')).not.toBeNull()
    expect(view.getByRole('button', { name: /Wafer Saw 외 1개/ }).getAttribute('aria-expanded')).toBe('true')
    expect((view.getByRole('button', { name: '적용' }) as HTMLButtonElement).disabled).toBe(true)
    expect(view.getByRole('button', { name: 'WF 입고검사' }).getAttribute('aria-pressed')).toBe('false')
  })
})

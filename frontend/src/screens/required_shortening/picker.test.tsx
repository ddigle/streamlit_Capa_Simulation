// Purpose: 시험 — 조건 카드 공정 고르기 판(필요 단축 일정 · 표준 목표 — 열 때 「적용」 줄까지 굴림 · 「적용」 뒤에도 팝오버가 열린 채 · 적용한 고름 · 잠긴 「적용」 · 키보드 적용 뒤 초점).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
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

  it('판을 열면 「적용」 줄이 보이게 굴린다 — 사이드바 아래 끝에서 열어도 「적용」 을 찾지 않는다', () => {
    // 새 Chrome 은 굴림이 끝날 때 풀리는 약속을 돌려준다 — 효과가 그 값을 걷는 함수로 넘기면 판을 닫을 때 화면이 멈춘다.
    const scrolled = vi.fn<(this: Element, options: unknown) => Promise<void>>(() => Promise.resolve())
    const before = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = scrolled as unknown as typeof before
    try {
      const view = render(<Host />)
      fireEvent.click(view.getByRole('button', { name: /WF 입고검사 외 2개/ }))
      expect(scrolled.mock.calls).toEqual([[{ block: 'nearest' }]])
      expect(scrolled.mock.contexts[0]).toBe(view.container.querySelector('.shk-picker-actions'))
      // 타일을 켜고 끄는 동안은 다시 굴리지 않는다.
      fireEvent.click(view.getByRole('button', { name: 'Mold' }))
      expect(scrolled).toHaveBeenCalledTimes(1)
      fireEvent.keyDown(window, { key: 'Escape' })
      expect(view.container.querySelector('.shk-popover-panel')).toBeNull()
    } finally {
      Element.prototype.scrollIntoView = before
    }
  })

  it('키보드로 적용하면 잠긴 「적용」 대신 값 칸 단추에 초점이 선다 — 마우스 누름은 초점을 옮기지 않는다', () => {
    const view = render(<Host />)
    fireEvent.click(view.getByRole('button', { name: /WF 입고검사 외 2개/ }))
    const toggle = view.container.querySelector('.shk-popover > button')
    const apply = () => view.getByRole('button', { name: '적용' })
    fireEvent.click(view.getByRole('button', { name: 'Mold' }))
    fireEvent.click(apply(), { detail: 1 })
    expect(document.activeElement).not.toBe(toggle)
    fireEvent.click(view.getByRole('button', { name: 'Mold' }))
    apply().focus()
    fireEvent.click(apply(), { detail: 0 })
    expect(document.activeElement).toBe(toggle)
  })
})

// Purpose: 시험 — 조건 카드 공정 고르기 판(필요 단축 일정 · 표준 목표 — 열 때 판이 다 보이게 굴림 · 「적용」 뒤에도 팝오버가 열린 채 · 적용한 고름 · 잠긴 「적용」 · 키보드 적용 뒤 초점).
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
    fireEvent.click(view.getByRole('option', { name: /WF 입고검사/ }))
    const apply = view.getByRole('button', { name: /적용/ })
    expect((apply as HTMLButtonElement).disabled).toBe(false)
    fireEvent.click(apply)
    expect(view.container.querySelector('.shk-popover-panel')).not.toBeNull()
    expect(view.getByRole('button', { name: /Wafer Saw 외 1개/ }).getAttribute('aria-expanded')).toBe('true')
    expect((view.getByRole('button', { name: /적용/ }) as HTMLButtonElement).disabled).toBe(true)
    expect(view.getByRole('option', { name: /WF 입고검사/ }).getAttribute('aria-selected')).toBe('false')
  })

  it('판을 열면 판이 다 보이게 한 번 굴린다 — 사이드바 아래 끝에서 열어도 공정 타일을 찾지 않는다', () => {
    // 새 Chrome 은 굴림이 끝날 때 풀리는 약속을 돌려준다 — 효과가 그 값을 걷는 함수로 넘기면 판을 닫을 때 화면이 멈춘다.
    const scrolled = vi.fn<(this: Element, options: unknown) => Promise<void>>(() => Promise.resolve())
    const before = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = scrolled as unknown as typeof before
    try {
      const view = render(<Host />)
      fireEvent.click(view.getByRole('button', { name: /WF 입고검사 외 2개/ }))
      expect(scrolled.mock.calls).toEqual([[{ block: 'nearest' }]])
      expect(scrolled.mock.contexts[0]).toBe(view.container.querySelector('.kit-proc'))
      // 타일을 켜고 끄는 동안은 다시 굴리지 않는다.
      fireEvent.click(view.getByRole('option', { name: /Mold/ }))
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
    const apply = () => view.getByRole('button', { name: /적용/ })
    fireEvent.click(view.getByRole('option', { name: /Mold/ }))
    fireEvent.pointerDown(apply())
    fireEvent.click(apply())
    expect(document.activeElement).not.toBe(toggle)
    fireEvent.click(view.getByRole('option', { name: /Mold/ }))
    apply().focus()
    fireEvent.keyDown(apply(), { key: 'Enter' })
    fireEvent.click(apply())
    expect(document.activeElement).toBe(toggle)
    // Ctrl+Enter 로 적용해도 같다.
    fireEvent.click(view.getByRole('option', { name: /Mold/ }))
    apply().focus()
    fireEvent.keyDown(apply(), { key: 'Enter', ctrlKey: true })
    expect([(apply() as HTMLButtonElement).disabled, document.activeElement === toggle]).toEqual([true, true])
  })

  it('고른 차례를 지켜 보낸다 — 값 칸에는 처음 고른 공정이 서고, 모두 켠 것도 고른 것이다', () => {
    const sent: string[][] = []
    const view = render(<ProcessPicker name="공정" empty="공정 없음" clearLabel="선택 해제" options={OPTIONS} selected={['MOLD']} onApply={(values) => sent.push(values)} />)
    fireEvent.click(view.getByRole('button', { name: /Mold/ }))
    const bar = view.container.querySelector('.kit-proc-bar')
    expect([...(bar?.querySelectorAll('input, button') ?? [])].map((node) => node.getAttribute('aria-label') ?? node.textContent)).toEqual(['공정 찾기', '선택 해제', 'check적용'])
    fireEvent.click(view.getByRole('option', { name: /Wafer Saw/ }))
    fireEvent.click(view.getByRole('option', { name: /WF 입고검사/ }))
    fireEvent.click(view.getByRole('button', { name: /적용/ }))
    expect(sent).toEqual([['MOLD', 'SAW', 'WF']])
  })

  it('고르지 않음에서 모두 켜도 「적용」 이 열리고 켠 공정을 모두 보낸다 — 이 카드의 고르지 않음은 「전체」 가 아니다', () => {
    const onApply = vi.fn<(values: string[]) => void>()
    const view = render(<ProcessPicker name="공정" empty="공정 없음" clearLabel="선택 해제" options={OPTIONS} selected={[]} onApply={onApply} />)
    fireEvent.click(view.getByRole('button', { name: /공정 없음/ }))
    const apply = () => view.getByRole('button', { name: /적용/ }) as HTMLButtonElement
    expect(apply().disabled).toBe(true)
    for (const label of [/WF 입고검사/, /Wafer Saw/, /Mold/]) fireEvent.click(view.getByRole('option', { name: label }))
    expect(apply().disabled).toBe(false)
    fireEvent.click(apply())
    expect(onApply.mock.calls).toEqual([[['WF', 'SAW', 'MOLD']]])
  })

  it('찾기 글이 있을 때 첫 Esc 는 글만 지우고 팝오버를 둔다 — 다음 Esc 가 닫고 초점을 값 칸으로 돌린다', () => {
    const view = render(<Host />)
    const toggle = view.getByRole('button', { name: /WF 입고검사 외 2개/ })
    fireEvent.click(toggle)
    const search = view.getByLabelText('공정 찾기') as HTMLInputElement
    search.focus()
    fireEvent.change(search, { target: { value: 'saw' } })
    fireEvent.keyDown(search, { key: 'Escape' })
    expect([search.value, view.container.querySelector('.shk-popover-panel') !== null]).toEqual(['', true])
    fireEvent.keyDown(search, { key: 'Escape', repeat: true })
    expect(view.container.querySelector('.shk-popover-panel')).not.toBeNull()
    fireEvent.keyDown(search, { key: 'Escape' })
    expect(view.container.querySelector('.shk-popover-panel')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })
})

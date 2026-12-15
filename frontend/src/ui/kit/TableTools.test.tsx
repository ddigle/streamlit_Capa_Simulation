// Purpose: 공용 표 도구 막대(규격 K2 · K3) 시험 — 단추 차례(줄 더하기 ↔ 지우기 → 칸 → CSV → 찾기 → 전체 화면)와 켬/끔, 막대 이름, 칸 판의 「모두 고르기」 · 잠근 칸 · Esc(판만 닫힘 · 닫힌 동안은 둘레로) · 바깥 누름.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ColumnPicker, FIRST_PINNED_LOCKED, type ColumnChoice } from './ColumnPicker.tsx'
import { TableTools, type TableToolsLook } from './TableTools.tsx'

afterEach(cleanup)

const press = () => undefined
const NAMES = ['공정', '26.11', '26.12']
const CHOICE: ColumnChoice = { items: NAMES.map((name) => ({ key: name, label: name, shown: true })), onItem: press, onAll: press }

/** 숨긴 칸 · 색인 칸을 쥔 표 흉내 — 첫 칸은 잠김. */
function Columns(props: { index?: boolean }) {
  const [hidden, setHidden] = useState<string[]>([])
  const [index, setIndex] = useState(false)
  return (
    <>
      <ColumnPicker
        look="tool"
        name="demo_columns"
        items={NAMES.map((name, at) => ({ key: name, label: name, shown: !hidden.includes(name), locked: at === 0 ? FIRST_PINNED_LOCKED : undefined }))}
        onItem={(name, shown) => setHidden(shown ? hidden.filter((item) => item !== name) : [...hidden, name])}
        onAll={(shown) => {
          setHidden(shown ? [] : NAMES.slice(1))
          setIndex(shown)
        }}
        index={props.index ? { shown: index, onChange: setIndex } : undefined}
      />
      <output>{hidden.join(' ')}</output>
    </>
  )
}

describe('공용 표 도구 막대', () => {
  it.each(['kit', 'tool', 'bar'] as TableToolsLook[])('%s 겉 — 막대 이름 「표 도구」, 단추는 정한 차례', (look) => {
    const view = render(<TableTools look={look} name="demo" rows={{ marked: false, onAdd: press, onRemove: press }} columns={CHOICE} onCsv={press} onFind={press} full={{ on: false, onToggle: press }} />)
    const bar = view.getByRole('toolbar', { name: '표 도구' })
    expect([...bar.querySelectorAll('button')].map((button) => [button.getAttribute('aria-label'), button.dataset.key])).toEqual([
      ['줄 더하기', 'demo_add'],
      ['칸 보이기 · 숨기기', 'demo_columns'],
      ['CSV 내려받기', 'demo_csv'],
      ['찾기', 'demo_search'],
      ['전체 화면', 'demo_full'],
    ])
  })

  it('할 일을 주지 않은 단추는 서지 않는다 — 고른 줄이 있으면 「고른 줄 지우기」, 전체 화면 동안은 「전체 화면 닫기」', () => {
    const remove = vi.fn<() => void>()
    const view = render(<TableTools look="bar" rows={{ marked: true, onAdd: press, onRemove: remove }} full={{ on: true, onToggle: press }} />)
    expect(view.getAllByRole('button').map((button) => button.getAttribute('aria-label'))).toEqual(['고른 줄 지우기', '전체 화면 닫기'])
    fireEvent.click(view.getByRole('button', { name: '고른 줄 지우기' }))
    expect(remove).toHaveBeenCalledTimes(1)
  })

  it('칸 판이 열린 동안 막대가 남는다(data-open) — 찾기 · 전체 화면은 부르는 쪽이 말한다', () => {
    const view = render(<TableTools look="tool" columns={CHOICE} />)
    const bar = view.getByRole('toolbar')
    expect(bar.dataset.open).toBeUndefined()
    fireEvent.click(view.getByRole('button', { name: '칸 보이기 · 숨기기' }))
    expect(bar.dataset.open).toBe('true')
    // 판을 연 채 표가 비어 칸 단추가 걷히면 막대도 닫히고, 돌아온 단추는 닫힌 채다.
    view.rerender(<TableTools look="tool" columns={null} onFind={press} />)
    expect(view.getByRole('toolbar').dataset.open).toBeUndefined()
    view.rerender(<TableTools look="tool" columns={CHOICE} />)
    expect([view.getByRole('toolbar').dataset.open, view.queryByRole('group')]).toEqual([undefined, null])
    view.rerender(<TableTools look="tool" open />)
    expect(view.getByRole('toolbar').dataset.open).toBe('true')
  })
})

describe('공용 칸 보이기 · 숨기기', () => {
  it('열면 초점이 판에 서고, 칸을 끄면 숨긴 수가 단추에, 「모두 고르기」 를 꺼도 잠근 칸은 남는다', () => {
    const view = render(<Columns index />)
    const toggle = view.getByRole('button', { name: '칸 보이기 · 숨기기' })
    fireEvent.click(toggle)
    const panel = view.getByRole('group', { name: '칸 보이기 · 숨기기' })
    expect([document.activeElement, panel.dataset.key]).toEqual([panel, 'demo_columns_menu'])
    const row = (name: string) => view.getByRole('checkbox', { name }) as HTMLInputElement
    // 색인 칸이 꺼져 있으면 「모두 고르기」 는 일부만.
    expect([row('모두 고르기').indeterminate, row('공정').disabled, row('(index)').checked]).toEqual([true, true, false])
    fireEvent.click(row('26.11'))
    expect(toggle.textContent).toContain('1')
    fireEvent.click(row('모두 고르기'))
    expect([view.container.querySelector('output')?.textContent, row('모두 고르기').checked]).toEqual(['', true])
    fireEvent.click(row('모두 고르기'))
    expect([view.container.querySelector('output')?.textContent, row('공정').checked, row('모두 고르기').indeterminate]).toEqual(['26.11 26.12', true, false])
  })

  it('판 안 Esc 는 판만 닫고 초점을 단추로 — 둘레로 번지지 않는다. 판이 닫힌 단추의 Esc 는 둘레(팝업 · 전체 화면) 몫이다', () => {
    const outside = vi.fn<(event: React.KeyboardEvent) => void>()
    const view = render(
      // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- 둘레 팝업 흉내
      <div onKeyDown={outside}>
        <Columns />
      </div>,
    )
    const toggle = view.getByRole('button', { name: '칸 보이기 · 숨기기' })
    fireEvent.click(toggle)
    expect(fireEvent.keyDown(view.getByRole('checkbox', { name: '26.11' }), { key: 'Escape' })).toBe(false)
    expect([view.queryByRole('group'), document.activeElement, outside.mock.calls.length]).toEqual([null, toggle, 0])
    expect(fireEvent.keyDown(toggle, { key: 'Escape' })).toBe(true)
    expect(outside).toHaveBeenCalledTimes(1)
  })

  it('바깥 누름에 닫힌다 — 마우스 사건이 막힌 편집 표 칸 누름(pointerdown 만 옴)도', () => {
    const view = render(<Columns />)
    const toggle = view.getByRole('button', { name: '칸 보이기 · 숨기기' })
    fireEvent.click(toggle)
    fireEvent.pointerDown(document.body)
    expect(view.queryByRole('group')).toBeNull()
  })
})

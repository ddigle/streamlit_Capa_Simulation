// Purpose: 공용 배지 · 칩(규격 K13)의 변형 — 배지는 중립 + 판정 셋과 늘 있는 글, 칩은 켠 표지 · 「<글> 빼기」 단추(이름 · 잠김)를 그린다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Badge } from './Badge.tsx'
import { Chip } from './Chip.tsx'

afterEach(cleanup)

describe('공용 배지', () => {
  it('색은 중립(기본)과 판정 셋이고 글이 늘 함께 선다', () => {
    const { container } = render(
      <>
        <Badge>숨김</Badge>
        <Badge tone="secure">확보</Badge>
        <Badge tone="warning" icon="edit_note" name="demo">
          적용 전
        </Badge>
        <Badge tone="shortage">부족</Badge>
      </>,
    )
    const badges = [...container.querySelectorAll<HTMLElement>('.kit-badge')]
    expect(badges.map((badge) => [badge.dataset.tone, badge.textContent])).toEqual([
      ['neutral', '숨김'],
      ['secure', '확보'],
      ['warning', 'edit_note적용 전'],
      ['shortage', '부족'],
    ])
    expect(badges[2]?.dataset.key).toBe('demo')
    expect(badges[2]?.querySelector('.capa-icon')?.getAttribute('aria-hidden')).toBe('true')
  })
})

describe('공용 칩', () => {
  it('켠 칩만 표지를 달고, 빼기가 없으면 누를 것이 없다', () => {
    const { container } = render(
      <>
        <Chip text="공식 v4" on />
        <Chip text="Case1" />
      </>,
    )
    expect([...container.querySelectorAll<HTMLElement>('.kit-chip')].map((chip) => chip.hasAttribute('data-on'))).toEqual([true, false])
    expect(container.querySelector('button')).toBeNull()
  })

  it('「×」 는 「<글> 빼기」 라는 이름으로 그 값만 빼고, 잠기면 누르지 못한다', () => {
    const remove = vi.fn<() => void>()
    const { getByRole, rerender } = render(<Chip text="DEMO_P01" onRemove={remove} />)
    fireEvent.click(getByRole('button', { name: 'DEMO_P01 빼기' }))
    expect(remove).toHaveBeenCalledTimes(1)
    rerender(<Chip text="DEMO_P01" disabled onRemove={remove} />)
    fireEvent.click(getByRole('button', { name: 'DEMO_P01 빼기' }))
    expect(remove).toHaveBeenCalledTimes(1)
  })
})

// Purpose: 공용 토글(규격 K6)의 변형 — 밀이 단추 표지(role=switch) · 이름 글 누름 · 잠김 · ⓘ 풍선 자리 · 숨긴 이름.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Toggle } from './Toggle.tsx'

afterEach(cleanup)

describe('공용 토글', () => {
  it('이름 글을 눌러도 바뀐 값을 넘기고, 밀이 단추라고 말한다', () => {
    const change = vi.fn<(checked: boolean) => void>()
    const { getByRole, getByText, rerender } = render(<Toggle label="Past 포함" checked={false} onChange={change} name="demo" />)
    const box = getByRole('switch', { name: 'Past 포함' })
    expect([box.getAttribute('aria-checked'), box.closest('label')?.dataset.key]).toEqual(['false', 'demo'])
    fireEvent.click(getByText('Past 포함'))
    rerender(<Toggle label="Past 포함" checked onChange={change} />)
    expect(getByRole('switch').getAttribute('aria-checked')).toBe('true')
    fireEvent.click(getByRole('switch'))
    expect(change.mock.calls.map(([value]) => value)).toEqual([true, false])
  })

  it('잠기면 체크 칸이 잠기고, 까닭은 이름 곁 ⓘ 가 말한다', () => {
    const { container, getByRole } = render(<Toggle label="비교" checked disabled help="비교 시나리오가 없습니다" onChange={() => undefined} />)
    expect((getByRole('switch') as HTMLInputElement).disabled).toBe(true)
    expect(container.querySelector('.kit-toggle')?.hasAttribute('data-disabled')).toBe(true)
    expect(container.querySelector('.kit-toggle [data-help]')?.getAttribute('aria-label')).toBe('도움말')
  })

  it('숨긴 이름은 접근성 이름으로만 남는다', () => {
    const { getByRole, getByText } = render(<Toggle label="미해결만" labelHidden checked={false} onChange={() => undefined} />)
    expect(getByText('미해결만').className).toBe('capa-sr-only')
    expect(getByRole('switch', { name: '미해결만' })).toBeTruthy()
  })
})

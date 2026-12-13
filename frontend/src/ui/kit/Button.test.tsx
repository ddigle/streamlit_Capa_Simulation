// Purpose: 공용 단추 부품(K5) — 종류 · 크기 표지, 까닭 있는 잠김은 aria-disabled(초점 · 풍선), 까닭 없는 잠김 · 일하는 중은 disabled, 고리 단추 · 그림만 단추의 이름을 본다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Button } from './Button.tsx'

afterEach(cleanup)

describe('공용 단추', () => {
  it('종류 · 크기 표지와 누름', () => {
    const onClick = vi.fn<() => void>()
    render(<Button label="적용" kind="primary" size="sm" icon="check" onClick={onClick} name="demo_apply" />)
    const button = screen.getByRole('button', { name: /적용/ })
    expect([button.className, button.dataset.kind, button.dataset.size, button.dataset.key]).toEqual(['kit-btn', 'primary', 'sm', 'demo_apply'])
    fireEvent.click(button)
    expect(onClick).toHaveBeenCalledTimes(1)
  })

  it('까닭 있는 잠김은 aria-disabled 로 초점을 받고 누름을 막는다 — 까닭 없는 잠김 · 일하는 중은 disabled', () => {
    const onClick = vi.fn<() => void>()
    const { unmount } = render(<Button label="저장" disabled why="바뀐 값이 없습니다" onClick={onClick} />)
    const soft = screen.getByRole('button', { name: /저장/ })
    expect([soft.getAttribute('aria-disabled'), soft.hasAttribute('disabled')]).toEqual(['true', false])
    fireEvent.click(soft)
    expect(onClick).not.toHaveBeenCalled()
    unmount()
    render(<Button label="보내기" busy />)
    const busy = screen.getByRole('button', { name: /보내기/ })
    expect([busy.hasAttribute('disabled'), busy.dataset.busy, busy.querySelector('.stl-spinner')]).toEqual([true, 'true', null])
  })

  it('고리 단추는 <a download>, 그림만 단추는 이름을 접근성 이름으로 갖는다', () => {
    render(
      <>
        <Button label="CSV 양식 다운로드" icon="download" href="/demo.csv" download />
        <Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />
      </>,
    )
    const link = screen.getByRole('link', { name: /CSV 양식 다운로드/ })
    expect([link.getAttribute('href'), link.hasAttribute('download')]).toEqual(['/demo.csv', true])
    expect(screen.getByRole('button', { name: '전체 화면' }).dataset.iconOnly).toBe('true')
  })
})

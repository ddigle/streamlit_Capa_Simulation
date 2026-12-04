// Purpose: 저장 결과 칸 까닭 보이기(useRevealNotice)가 지금 REVEAL_NOTICE_SCRIPT 처럼 칸의 마지막 알림만 block nearest 로 옮기는지 본다.
import { render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Notice } from '../../ui/stlike/stlike.tsx'
import { useRevealNotice } from './revealNotice.ts'

function Slot(props: { notice: string | null; stamp?: number }) {
  const slot = useRevealNotice<HTMLDivElement>(props.notice, props.stamp ?? 0)
  return <div ref={slot}>{props.notice ? <Notice kind="error">{props.notice}</Notice> : null}</div>
}

describe('useRevealNotice', () => {
  const calls: { text: string | null; options: unknown }[] = []
  beforeEach(() => {
    calls.length = 0
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((run) => {
      run(0)
      return 1
    })
    Element.prototype.scrollIntoView = function (this: Element, options?: unknown) {
      calls.push({ text: this.textContent, options })
    } as typeof Element.prototype.scrollIntoView
  })
  afterEach(() => vi.restoreAllMocks())

  it('까닭이 서면 그 알림을 block nearest 로 보인다 — 없으면 움직이지 않는다', () => {
    const view = render(<Slot notice={null} />)
    expect(calls).toEqual([])
    view.rerender(<Slot notice="필수 칸이 비어 있습니다: 저장할 시나리오명" />)
    expect(calls).toHaveLength(1)
    expect(calls[0]?.options).toEqual({ block: 'nearest' })
    expect(calls[0]?.text).toContain('필수 칸이 비어 있습니다')
  })

  it('같은 까닭이 다시 서면(누름마다 새 표지) 다시 보인다', () => {
    const view = render(<Slot notice="저장하지 못했습니다" stamp={1} />)
    view.rerender(<Slot notice="저장하지 못했습니다" stamp={2} />)
    expect(calls).toHaveLength(2)
  })
})

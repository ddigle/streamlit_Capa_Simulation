// Purpose: 시험 — 아이디 폼: 칸이 서면 초점 · Enter(폼 제출)로 앞뒤 공백 뺀 아이디를 보냄 · 빈 칸은 단추 잠금 · 거절 글은 입력 곁 한 줄(초점 다시) · 취소는 바꿀 때만.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { IdForm } from './IdForm.tsx'
import { COMMUNITY_TEXT } from './texts.ts'

afterEach(cleanup)

function input(): HTMLInputElement {
  return screen.getByPlaceholderText(COMMUNITY_TEXT.namePlaceholder) as HTMLInputElement
}

describe('아이디 폼', () => {
  it('칸 하나(이름 줄 없음 · 읽기 이름은 남김)에 초점, Enter 로 앞뒤 공백 뺀 아이디를 보낸다', () => {
    const sent = vi.fn<(name: string) => void>()
    const view = render(<IdForm initial="" refusal={null} busy={false} onSubmit={sent} />)
    expect(document.activeElement).toBe(input())
    expect(view.container.querySelector('.stl-label')).toBeNull()
    expect(screen.getByLabelText(COMMUNITY_TEXT.nameLabel)).toBe(input())
    const enter = screen.getByRole('button', { name: COMMUNITY_TEXT.enter }) as HTMLButtonElement
    expect(enter.disabled).toBe(true)
    fireEvent.change(input(), { target: { value: '  감자  ' } })
    expect(enter.disabled).toBe(false)
    expect(enter.type).toBe('submit')
    fireEvent.submit(input().closest('form') as HTMLFormElement)
    expect(sent).toHaveBeenCalledWith('감자')
    expect(screen.queryByRole('button', { name: COMMUNITY_TEXT.cancel })).toBeNull()
  })

  it('공백뿐이거나 기다리는 중이면 보내지 않는다', () => {
    const sent = vi.fn<(name: string) => void>()
    const view = render(<IdForm initial="   " refusal={null} busy={false} onSubmit={sent} />)
    fireEvent.submit(input().closest('form') as HTMLFormElement)
    view.rerender(<IdForm initial="감자" refusal={null} busy onSubmit={sent} />)
    fireEvent.change(input(), { target: { value: '감자' } })
    fireEvent.submit(input().closest('form') as HTMLFormElement)
    expect(sent).not.toHaveBeenCalled()
  })

  it('거절 글은 입력 곁 오류 한 줄 — 칸에 초점을 다시 두고 글을 고른다', () => {
    const view = render(<IdForm initial="감자" refusal={null} busy={false} onSubmit={() => undefined} />)
    expect(view.container.querySelector('.stl-notice')).toBeNull()
    ;(document.activeElement as HTMLElement | null)?.blur()
    view.rerender(<IdForm initial="감자" refusal="다른 사람이 쓰는 아이디예요" busy={false} onSubmit={() => undefined} />)
    const notice = view.container.querySelector('.stl-notice[data-kind="error"]')
    expect(notice?.textContent).toContain('다른 사람이 쓰는 아이디예요')
    expect(notice?.closest('form')).toBe(input().closest('form'))
    expect(document.activeElement).toBe(input())
  })

  it('아이디 바꾸기에서만 취소 단추', () => {
    const cancel = vi.fn<() => void>()
    render(<IdForm initial="감자" refusal={null} busy={false} onSubmit={() => undefined} onCancel={cancel} />)
    expect(input().value).toBe('감자')
    fireEvent.click(screen.getByRole('button', { name: COMMUNITY_TEXT.cancel }))
    expect(cancel).toHaveBeenCalledTimes(1)
  })
})

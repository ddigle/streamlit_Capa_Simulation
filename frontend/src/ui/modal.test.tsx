// Purpose: 시험 — 팝업 · 팝오버 공용 거동(열면 팝업 칸 초점 · Tab 은 안에서만 · 가림막 누름 닫기 · 닫거나 걷히면 연 자리로 초점 · 팝오버 Esc 뒤 연 단추로 초점).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { useModal, MODAL_PROPS } from './modal.ts'
import { Dialog, Popover } from './stlike/stlike.tsx'

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
})
afterEach(() => cleanup())

function Host(props: { onClose?: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button type="button" onClick={() => setOpen(true)}>
        열기
      </button>
      <Dialog
        title="팝업"
        open={open}
        onClose={() => {
          setOpen(false)
          props.onClose?.()
        }}
      >
        <button type="button">첫째</button>
        <input aria-label="칸" />
        <button type="button">끝</button>
      </Dialog>
    </div>
  )
}

describe('팝업 공용 거동', () => {
  it('열면 초점이 팝업 칸 자신에 서고, Tab 은 끝에서 처음(닫기 ✕)으로 · Shift+Tab 은 처음에서 끝으로 돈다', () => {
    const view = render(<Host />)
    const opener = view.getByRole('button', { name: '열기' })
    opener.focus()
    fireEvent.click(opener)
    const dialog = view.container.querySelector('dialog') as HTMLDialogElement
    expect(document.activeElement).toBe(dialog)
    const last = view.getByRole('button', { name: '끝' })
    last.focus()
    fireEvent.keyDown(last, { key: 'Tab' })
    expect(document.activeElement).toBe(view.getByRole('button', { name: '닫기' }))
    fireEvent.keyDown(document.activeElement as Element, { key: 'Tab', shiftKey: true })
    expect(document.activeElement).toBe(last)
  })

  it('가림막 누름 · ✕ 로 닫히면 연 단추로 초점이 돌아간다', () => {
    const onClose = vi.fn<() => void>()
    const view = render(<Host onClose={onClose} />)
    const opener = view.getByRole('button', { name: '열기' })
    opener.focus()
    fireEvent.click(opener)
    const dialog = view.container.querySelector('dialog') as HTMLDialogElement
    view.getByRole('button', { name: '첫째' }).focus()
    // 안에서 누른 채 가림막으로 끌어 뗀 누름(글 고르기 끌기)은 닫지 않는다 — 지금 st.dialog.
    fireEvent.mouseDown(view.getByRole('button', { name: '첫째' }))
    fireEvent.click(dialog, { clientX: 1, clientY: 1 })
    expect(dialog.open).toBe(true)
    // 가림막 누름 — 모달 <dialog> 는 가림막 누름도 자신이 받는다(상자 밖 자리에서 누르고 뗌).
    fireEvent.mouseDown(dialog, { clientX: 1, clientY: 1 })
    fireEvent.click(dialog, { clientX: 1, clientY: 1 })
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(dialog.open).toBe(false)
    expect(document.activeElement).toBe(opener)
    opener.focus()
    fireEvent.click(opener)
    fireEvent.click(view.getByRole('button', { name: '닫기' }))
    expect(dialog.open).toBe(false)
    expect(document.activeElement).toBe(opener)
  })

  it('연 채로 통째로 걷혀도 연 자리로 초점이 돌아간다', () => {
    function Mounted() {
      const ref = useModal(true)
      return (
        <dialog ref={ref} {...MODAL_PROPS}>
          <button type="button">안</button>
        </dialog>
      )
    }
    function Outer() {
      const [shown, setShown] = useState(false)
      return (
        <div>
          <button type="button" onClick={() => setShown(!shown)}>
            여닫기
          </button>
          {shown ? <Mounted /> : null}
        </div>
      )
    }
    const view = render(<Outer />)
    const opener = view.getByRole('button', { name: '여닫기' })
    opener.focus()
    fireEvent.click(opener)
    view.getByRole('button', { name: '안' }).focus()
    act(() => {
      opener.click()
    })
    expect(view.container.querySelector('dialog')).toBeNull()
    expect(document.activeElement).toBe(opener)
  })
})

describe('팝오버 공용 거동', () => {
  it('안으로 Tab 한 뒤 Esc 면 닫히고 연 단추로 초점이 돌아간다(지금 st.popover)', () => {
    const view = render(
      <Popover label="데이터">
        <button type="button">불러오기</button>
      </Popover>,
    )
    const toggle = view.getByRole('button', { name: '데이터' })
    fireEvent.click(toggle)
    const inner = view.getByRole('button', { name: '불러오기' })
    inner.focus()
    fireEvent.keyDown(inner, { key: 'Escape' })
    expect(view.queryByRole('button', { name: '불러오기' })).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })

  it('바깥 누름은 닫기만 하고 초점을 단추로 끌어오지 않는다(누른 곳 — 브라우저 기본)', () => {
    const view = render(
      <div>
        <input aria-label="바깥 칸" />
        <Popover label="데이터">
          <button type="button">불러오기</button>
        </Popover>
      </div>,
    )
    const toggle = view.getByRole('button', { name: '데이터' })
    fireEvent.click(toggle)
    const outside = view.getByLabelText('바깥 칸')
    fireEvent.mouseDown(outside)
    outside.focus()
    expect(view.queryByRole('button', { name: '불러오기' })).toBeNull()
    expect(document.activeElement).toBe(outside)
  })
})

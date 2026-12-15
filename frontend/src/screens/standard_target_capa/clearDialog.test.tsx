// Purpose: 시험 — 「입력 지우기」 는 공용 확인창이다: 확인 체크를 켜야 위험 단추가 풀리고(잠긴 동안 까닭 풍선), 누르면 한 번 지우며, 취소 · × · Esc 로 닫으면 지우지 않고 다시 열 때 체크가 꺼져 있다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ClearDialog } from './dialogs.tsx'

afterEach(cleanup)

const TEXTS = { clear_title: '입력 지우기', clear_confirm: '지우는 것을 확인합니다.', clear_confirm_help: '지우는 것을 확인하면 누를 수 있습니다.' } as Parameters<typeof ClearDialog>[0]['texts']

function Host(props: { onClear: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        열기
      </button>
      <ClearDialog
        open={open}
        texts={TEXTS}
        busy={false}
        onClear={() => {
          props.onClear()
          setOpen(false)
        }}
        onClose={() => setOpen(false)}
      />
    </>
  )
}

const box = () => screen.getByTestId('stc-clear-dialog') as HTMLDialogElement
const apply = () => screen.getByTestId('stc-clear-apply') as HTMLButtonElement
const check = () => screen.getByTestId('stc-clear-confirm').querySelector('input') as HTMLInputElement

describe('표준 목표 「입력 지우기」', () => {
  it('체크 전에는 잠긴 위험 단추가 까닭을 말하고, 체크한 뒤 누르면 한 번 지운다', () => {
    const onClear = vi.fn<() => void>()
    render(<Host onClear={onClear} />)
    fireEvent.click(screen.getByText('열기'))
    expect([box().className, box().dataset.kind, box().querySelector('h2')?.textContent]).toEqual(['kit-dialog', 'confirm', '입력 지우기'])
    expect([apply().dataset.kind, apply().getAttribute('aria-disabled')]).toEqual(['danger', 'true'])
    const tip = document.getElementById(apply().getAttribute('aria-describedby') ?? '')
    expect(tip?.textContent).toBe(TEXTS.clear_confirm_help)
    fireEvent.click(apply())
    expect(onClear).not.toHaveBeenCalled()
    fireEvent.click(check())
    expect(apply().getAttribute('aria-disabled')).toBeNull()
    fireEvent.click(apply())
    expect(onClear).toHaveBeenCalledTimes(1)
    expect(box().open).toBe(false)
  })

  it('취소 · × · Esc 는 지우지 않고, 다시 열면 체크가 꺼져 있다', () => {
    const onClear = vi.fn<() => void>()
    render(<Host onClear={onClear} />)
    const opener = screen.getByText('열기')
    for (const way of [
      () => fireEvent.click(screen.getByText('취소')),
      () => fireEvent.click(screen.getByRole('button', { name: '닫기' })),
      () => fireEvent(box(), new Event('cancel', { cancelable: true })),
    ]) {
      opener.focus()
      fireEvent.click(opener)
      expect(check().checked).toBe(false)
      fireEvent.click(check())
      way()
      expect(box().open).toBe(false)
      expect(document.activeElement).toBe(opener)
    }
    expect(onClear).not.toHaveBeenCalled()
  })
})

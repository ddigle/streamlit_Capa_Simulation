// Purpose: 시험 — 공용 확인창(K1 confirm): 폭은 작은 단계 · 단추는 결과 → 취소 차례 · Enter 로는 확정하지 않음 · 취소 · × · Esc 는 모두 같은 닫기, 잠긴 까닭은 초점을 받는 잠김(aria-disabled)과 풍선, 일하는 중은 눌리지 않음, 닫으면 연 자리로 초점.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ConfirmDialog } from './ConfirmDialog.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/dialog.css`, 'utf8')

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const box = () => document.querySelector('dialog') as HTMLDialogElement
const foot = () => [...box().querySelectorAll<HTMLButtonElement>('.kit-dialog-foot button')]

function show(props: Partial<Parameters<typeof ConfirmDialog>[0]> = {}) {
  const onConfirm = vi.fn<() => void>()
  const onClose = vi.fn<() => void>()
  render(
    <ConfirmDialog open title="DEMO 지우기" confirmLabel="지우기" confirmIcon="delete" danger onConfirm={onConfirm} onClose={onClose} name="demo_clear" testId="demo" confirmTestId="demo-apply" {...props}>
      {props.children ?? <p>DEMO 12칸을 지웁니다.</p>}
    </ConfirmDialog>,
  )
  return { onConfirm, onClose }
}

describe('공용 확인창', () => {
  it('작은 폭 · 종류 confirm 이고, 단추는 결과를 말하는 주 단추 → 취소 차례 · 이름표를 단다', () => {
    show()
    expect([box().dataset.size, box().dataset.kind, box().dataset.key, box().dataset.testid]).toEqual(['sm', 'confirm', 'demo_clear', 'demo'])
    expect(foot().map((node) => [node.textContent?.includes('지우기') ? '지우기' : node.textContent, node.dataset.kind, node.dataset.key])).toEqual([
      ['지우기', 'danger', 'demo_clear_confirm'],
      ['취소', 'secondary', 'demo_clear_cancel'],
    ])
    expect(foot()[0]?.dataset.testid).toBe('demo-apply')
  })

  it('확인은 onConfirm 만, 취소 · × · Esc 는 모두 onClose 만 부르고, 칸에서 누른 Enter 로는 확정하지 않는다', () => {
    const { onConfirm, onClose } = show({ children: <input aria-label="DEMO 칸" /> })
    fireEvent.keyDown(screen.getByLabelText('DEMO 칸'), { key: 'Enter' })
    expect(onConfirm).not.toHaveBeenCalled()
    fireEvent.click(foot()[1]!)
    fireEvent.click(screen.getByRole('button', { name: '닫기' }))
    fireEvent(box(), new Event('cancel', { cancelable: true }))
    expect([onConfirm.mock.calls.length, onClose.mock.calls.length]).toEqual([0, 3])
    fireEvent.click(foot()[0]!)
    expect([onConfirm.mock.calls.length, onClose.mock.calls.length]).toEqual([1, 3])
  })

  it('잠긴 까닭을 주면 주 단추가 눌리지 않고 초점을 받아 풍선으로 까닭을 말한다(UI-INP-07) — 취소는 그대로', async () => {
    vi.useFakeTimers()
    const { onConfirm, onClose } = show({ locked: '지우는 것을 확인하면 누를 수 있습니다.', help: '되돌릴 수 없습니다.' })
    const confirm = foot()[0]!
    expect([confirm.disabled, confirm.getAttribute('aria-disabled')]).toEqual([false, 'true'])
    fireEvent.click(confirm)
    expect(onConfirm).not.toHaveBeenCalled()
    fireEvent.focus(confirm)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1500)
    })
    expect(document.body.textContent).toContain('지우는 것을 확인하면 누를 수 있습니다.')
    expect(document.body.textContent).not.toContain('되돌릴 수 없습니다.')
    fireEvent.click(foot()[1]!)
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('일하는 중이면 주 단추를 다시 누를 수 없다(스피너 없음)', () => {
    const { onConfirm } = show({ busy: true })
    expect(foot()[0]?.getAttribute('aria-busy')).toBe('true')
    fireEvent.click(foot()[0]!)
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('열면 팝업 칸에 초점이 서고, 닫으면 연 단추로 돌아간다', () => {
    function Host() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>
            묻기
          </button>
          <ConfirmDialog open={open} title="DEMO 보내기" confirmLabel="보내기" onConfirm={() => setOpen(false)} onClose={() => setOpen(false)}>
            <p>DEMO 한 줄</p>
          </ConfirmDialog>
        </>
      )
    }
    render(<Host />)
    const opener = screen.getByText('묻기')
    for (const at of [0, 1]) {
      opener.focus()
      fireEvent.click(opener)
      expect(document.activeElement).toBe(box())
      expect(foot()[0]?.dataset.kind).toBe('primary')
      foot()[at]?.focus()
      fireEvent.click(foot()[at]!)
      expect(box().open).toBe(false)
      expect(document.activeElement).toBe(opener)
    }
  })

  it('누른 단추가 묻기 전 확인을 기다리며 잠겨 초점을 잃었으면 닫은 뒤 준 자리(returnTo)로 간다 — 사용자가 다른 곳에 둔 초점은 그대로', () => {
    const shown = (open: boolean) => (
      <>
        <button type="button">보내기 단추</button>
        <button type="button">다른 단추</button>
        <ConfirmDialog open={open} title="DEMO 보내기" confirmLabel="보내기" onConfirm={() => undefined} onClose={() => undefined} returnTo={() => screen.getByText('보내기 단추')}>
          <p>DEMO 한 줄</p>
        </ConfirmDialog>
      </>
    )
    // 문서에 떨어진 초점에서 열린다(단추가 잠겨 초점을 잃음).
    const { rerender } = render(shown(false))
    ;(document.activeElement as HTMLElement | null)?.blur()
    rerender(shown(true))
    expect(document.activeElement).toBe(box())
    rerender(shown(false))
    expect(document.activeElement).toBe(screen.getByText('보내기 단추'))
    screen.getByText('다른 단추').focus()
    rerender(shown(true))
    rerender(shown(false))
    expect(document.activeElement).toBe(screen.getByText('다른 단추'))
  })

  it('몸의 글 문단은 브라우저 바깥 여백을 걷는다 — 틈은 팝업 몸의 한 값(--c-dialog-gap)', () => {
    expect(CSS).toMatch(/\.kit-dialog-body > p \{\s*margin: 0;\s*\}/)
  })
})

// Purpose: 공용 팝업 부품(K1) — 규격 겉 짜임(머리 · 작업 줄 · 몸 · 아래 줄 · 닫기 그림), 칸 하나짜리 Enter(한글 조합 · 여러 칸 · 글 상자 · 확인창은 아님), 옛 겉의 Esc · 닫기 길 · 그리는 때를 본다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Button } from './Button.tsx'
import { ConfirmDialog } from './ConfirmDialog.tsx'
import { Dialog, DIALOG_LOOKS } from './Dialog.tsx'

afterEach(cleanup)

function box(): HTMLDialogElement {
  const node = document.querySelector('dialog')
  if (!node) throw new Error('no dialog')
  return node
}

describe('공용 팝업 — 규격 겉', () => {
  it('머리(제목 · 작업 줄 · 닫기 그림) · 몸 · 아래 줄 차례이고, 이름은 제목에서 읽는다', () => {
    render(
      <Dialog open title="DEMO 팝업" icon="layers" size="sm" onClose={() => undefined} actions={<span>작업</span>} footer={<Button label="적용" kind="primary" />}>
        <p>몸</p>
      </Dialog>,
    )
    const dialog = box()
    expect(dialog.className).toBe('kit-dialog')
    expect(dialog.dataset.size).toBe('sm')
    expect(dialog.dataset.kind).toBe('form')
    expect([...dialog.children].map((node) => node.className)).toEqual(['kit-dialog-head', 'kit-dialog-body', 'kit-dialog-foot'])
    const head = dialog.querySelector('.kit-dialog-head')
    expect([...(head?.children ?? [])].map((node) => node.tagName + '.' + node.className)).toEqual([
      'H2.kit-dialog-title',
      'DIV.kit-dialog-actions',
      'BUTTON.kit-dialog-close',
    ])
    const title = dialog.querySelector('h2')
    expect(dialog.getAttribute('aria-labelledby')).toBe(title?.id)
    expect(dialog.hasAttribute('aria-label')).toBe(false)
    const close = screen.getByRole('button', { name: '닫기' })
    expect(close.querySelector('svg.kit-dialog-x')).not.toBeNull()
    expect(close.textContent).toBe('')
  })

  it('닫힌 규격 팝업은 속을 그리지 않고, Esc 는 브라우저 닫기를 막고 onClose 를 부른다', () => {
    const onClose = vi.fn<() => void>()
    const { rerender } = render(
      <Dialog open={false} title="DEMO" onClose={onClose}>
        <p>몸</p>
      </Dialog>,
    )
    expect(box().children.length).toBe(0)
    rerender(
      <Dialog open title="DEMO" onClose={onClose}>
        <p>몸</p>
      </Dialog>,
    )
    const cancel = new Event('cancel', { cancelable: true })
    box().dispatchEvent(cancel)
    expect(cancel.defaultPrevented).toBe(true)
    expect(onClose).toHaveBeenCalledTimes(1)
  })
})

describe('공용 팝업 — 칸 하나짜리 Enter(보드 답 D2-BULK Q5)', () => {
  const one = (onEnter: () => void, kind?: 'confirm') => (
    <Dialog open title="이름 바꾸기" kind={kind} onClose={() => undefined} onEnter={onEnter}>
      <input aria-label="이름" defaultValue="DEMO" />
    </Dialog>
  )

  it('칸 하나에서 Enter 면 주 동작', () => {
    const onEnter = vi.fn<() => void>()
    render(one(onEnter))
    fireEvent.keyDown(screen.getByLabelText('이름'), { key: 'Enter' })
    expect(onEnter).toHaveBeenCalledTimes(1)
  })

  it('한글 조합 중 · 덧쇠 Enter · 확인창은 주 동작이 아니다', () => {
    const onEnter = vi.fn<() => void>()
    const { unmount } = render(one(onEnter))
    fireEvent.keyDown(screen.getByLabelText('이름'), { key: 'Enter', isComposing: true })
    fireEvent.keyDown(screen.getByLabelText('이름'), { key: 'Enter', shiftKey: true })
    unmount()
    render(one(onEnter, 'confirm'))
    fireEvent.keyDown(screen.getByLabelText('이름'), { key: 'Enter' })
    expect(onEnter).not.toHaveBeenCalled()
  })

  it('칸이 둘이면 · 글 상자면 Enter 는 칸 몫이다', () => {
    const onEnter = vi.fn<() => void>()
    render(
      <Dialog open title="새 리비전 저장" onClose={() => undefined} onEnter={onEnter}>
        <input aria-label="이름" />
        <textarea aria-label="메모" />
      </Dialog>,
    )
    fireEvent.keyDown(screen.getByLabelText('이름'), { key: 'Enter' })
    fireEvent.keyDown(screen.getByLabelText('메모'), { key: 'Enter' })
    expect(onEnter).not.toHaveBeenCalled()
  })

  it('확인창은 결과를 말하는 주 단추 · 취소가 아래 줄에 서고 Enter 를 받지 않는다', () => {
    render(
      <ConfirmDialog open title="입력 초기화" confirmLabel="초기화" danger onConfirm={() => undefined} onClose={() => undefined}>
        <p>DEMO 12칸을 비웁니다.</p>
      </ConfirmDialog>,
    )
    const foot = box().querySelector('.kit-dialog-foot')
    expect([...(foot?.querySelectorAll('button') ?? [])].map((node) => [node.textContent, node.dataset.kind])).toEqual([
      ['초기화', 'danger'],
      ['취소', 'secondary'],
    ])
    expect(box().dataset.kind).toBe('confirm')
  })
})

describe('공용 팝업 — 옛 겉(옮기는 동안만)', () => {
  it('옛 겉 이름은 장부 일곱 + 규격 겉 하나다', () => {
    expect([...DIALOG_LOOKS].sort()).toEqual(['adm', 'home', 'kit', 'paste', 'shk', 'st', 'stc', 'stl'])
  })

  it('stl · adm 은 Esc 를 부르는 쪽에 넘기고, st 는 닫기 단추가 브라우저 닫기(close 사건으로 onClose)다', () => {
    const onClose = vi.fn<() => void>()
    const { unmount } = render(
      <Dialog look="adm" open title="DEMO" onClose={onClose}>
        <p>몸</p>
      </Dialog>,
    )
    const cancel = new Event('cancel', { cancelable: true })
    box().dispatchEvent(cancel)
    expect(cancel.defaultPrevented).toBe(true)
    expect(onClose).toHaveBeenCalledTimes(1)
    unmount()
    const closeSpy = vi.fn<() => void>()
    render(
      <Dialog look="st" open title="DEMO" onClose={() => undefined} closeLabel="닫기">
        <p>몸</p>
      </Dialog>,
    )
    box().close = closeSpy
    fireEvent.click(screen.getByRole('button', { name: '닫기' }))
    expect(closeSpy).toHaveBeenCalledTimes(1)
  })

  it('home · shk 는 닫힌 동안도 머리 · 몸 칸을 두고 몸 내용만 열린 동안 그린다', () => {
    render(
      <Dialog look="home" open={false} title="공정 필터" icon="filter_alt" onClose={() => undefined}>
        <p>몸</p>
      </Dialog>,
    )
    expect([...box().children].map((node) => node.className)).toEqual(['capa-dialog-head', 'capa-dialog-body'])
    expect(box().querySelector('.capa-dialog-body')?.textContent).toBe('')
  })
})

// Purpose: 공용 팝업 부품(K1) — 규격 겉 짜임(머리 · 작업 줄 · 몸 · 아래 줄 · 닫기 그림), 칸 하나짜리 Enter(한글 조합 · 여러 칸 · 고르기 상자 · 글 상자 · 확인창은 아님), 겉마다(규격 겉 + 옛 겉 일곱) Esc · 닫기 길 · 그리는 때를 표 그대로 보고, 옛 겉이 Esc 를 먼저 받는 길은 keydown 막음 하나다. 팝업은 늘 촘촘 표지를 달고, 최소 폭 80 은 확인창 짝 단추만이다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Button } from './Button.tsx'
import { ConfirmDialog } from './ConfirmDialog.tsx'
import { Dialog, DialogBox, DIALOG_LOOKS, type DialogLook, type LegacyDialogProps } from './Dialog.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const DIALOG_CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/dialog.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자 → 선언(공백 한 칸으로 줄임). */
function declarations(selector: string): string[] {
  const found: string[] = []
  for (const match of DIALOG_CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if ((match[1] ?? '').trim() === selector) found.push((match[2] ?? '').replace(/\s+/g, ' ').trim())
  }
  return found
}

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

  it('글 칸 하나 + 고르기 상자 하나도 칸 둘이다 — Enter 는 주 동작이 아니다', () => {
    const onEnter = vi.fn<() => void>()
    render(
      <Dialog open title="DEMO 이름 · 갈래" onClose={() => undefined} onEnter={onEnter}>
        <input aria-label="이름" />
        <select aria-label="갈래">
          <option>DEMO-A</option>
        </select>
      </Dialog>,
    )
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

  it('팝업은 늘 촘촘 표지(data-density="work")를 단다 — 보는 화면 안에서 열려도(보드 MA-NUM ① 가)', () => {
    render(
      <Dialog open title="DEMO 팝업" onClose={() => undefined}>
        <p>몸</p>
      </Dialog>,
    )
    expect(box().dataset.density).toBe('work')
  })

  it('최소 폭 80 은 확인창 짝 단추(결과 단추 · 취소)만 — 다른 팝업 아래 줄 단추는 글 폭 그대로(보드 MA-NUM ② 가)', () => {
    expect(declarations('.kit-dialog').join(' ')).toContain('--c-dialog-confirm-btn-min-w: 80px;')
    expect(declarations(".kit-dialog[data-kind='confirm'] .kit-dialog-foot > .kit-btn")).toEqual(['min-width: var(--c-dialog-confirm-btn-min-w);'])
    const readers = [...DIALOG_CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((match) => /min-width:\s*var\(--c-dialog-confirm-btn-min-w\)/.test(match[2] ?? ''))
    expect(readers.map((match) => (match[1] ?? '').trim())).toEqual([".kit-dialog[data-kind='confirm'] .kit-dialog-foot > .kit-btn"])
  })
})

describe('공용 팝업 — 옛 겉(옮기는 동안만)', () => {
  it('옛 겉 이름은 장부 일곱 + 규격 겉 하나다', () => {
    expect([...DIALOG_LOOKS].sort()).toEqual(['adm', 'home', 'kit', 'paste', 'shk', 'st', 'stc', 'stl'])
  })

  // 겉마다 Esc(own: 브라우저 닫기를 막고 onClose · native: 브라우저가 닫고 close 사건으로 onClose) · 닫기 단추(call: onClose · dialog: 브라우저
  // close()) · 그리는 때(open: 열린 동안만 머리 · 몸 · frame: 머리 · 몸 칸은 늘) — 지금 그 자리 꼴을 옮겨 적은 표(부품 표를 읽지 않는다).
  const SKIN_TABLE: [DialogLook, 'own' | 'native', 'call' | 'dialog', 'open' | 'frame'][] = [
    ['kit', 'own', 'call', 'open'],
    ['stl', 'own', 'call', 'open'],
    ['stc', 'native', 'call', 'open'],
    ['st', 'native', 'dialog', 'frame'],
    ['adm', 'own', 'call', 'frame'],
    ['home', 'native', 'call', 'frame'],
    ['shk', 'native', 'call', 'frame'],
    ['paste', 'native', 'call', 'frame'],
  ]

  it('표는 겉 이름 모두를 한 줄씩 덮는다', () => {
    expect(SKIN_TABLE.map(([look]) => look).sort()).toEqual([...DIALOG_LOOKS].sort())
  })

  it.each(SKIN_TABLE)('%s — Esc %s · 닫기 단추 %s · 그리는 때 %s', (look, escape, closeVia, mount) => {
    const onClose = vi.fn<() => void>()
    const view = render(
      <DialogBox look={look} open title="DEMO" onClose={onClose}>
        <p>몸</p>
      </DialogBox>,
    )
    const cancel = new Event('cancel', { cancelable: true })
    box().dispatchEvent(cancel)
    expect([cancel.defaultPrevented, onClose.mock.calls.length]).toEqual(escape === 'own' ? [true, 1] : [false, 0])
    onClose.mockClear()
    const closeSpy = vi.fn<() => void>()
    box().close = closeSpy
    fireEvent.click(screen.getByRole('button', { name: '닫기' }))
    expect([onClose.mock.calls.length, closeSpy.mock.calls.length]).toEqual(closeVia === 'call' ? [1, 0] : [0, 1])
    view.unmount()
    render(
      <DialogBox look={look} open={false} title="DEMO" onClose={() => undefined}>
        <p>몸</p>
      </DialogBox>,
    )
    expect([box().children.length > 0, box().textContent?.includes('몸')]).toEqual(mount === 'frame' ? [true, false] : [false, false])
  })

  it('옛 겉 onKeyDown 이 Esc 를 먼저 받아 막으면 닫기 요청이 서지 않아 팝업이 남고, 다음 Esc 에 닫힌다 — 눌러 둔 Esc 되풀이는 그대로 막힌다', () => {
    // cancel 을 막는 탈출구는 없다 — Chrome 은 막은 cancel 을 거듭 받지 않아 둘째나 셋째 Esc 에 팝업까지 닫힌다(다시 열면 tsc 가 빨강).
    const noCancelHatch: 'onCancel' extends keyof LegacyDialogProps ? never : true = true
    expect(noCancelHatch).toBe(true)
    const onClose = vi.fn<() => void>()
    let query = 'DEMO'
    render(
      <Dialog
        look="stl"
        open
        title="DEMO"
        onClose={onClose}
        onKeyDown={(event) => {
          if (event.key !== 'Escape' || !query) return
          event.preventDefault()
          query = ''
        }}
      >
        <input type="search" aria-label="찾기" />
      </Dialog>,
    )
    const field = screen.getByRole('searchbox')
    // 브라우저처럼 — 막히지 않은 Esc keydown 만 모달 <dialog> 에 닫기 요청(cancel)을 세운다(시험 문서는 세우지 않는다).
    const press = (repeat = false) => {
      if (fireEvent.keyDown(field, { key: 'Escape', repeat })) box().dispatchEvent(new Event('cancel', { cancelable: true }))
    }
    press()
    expect([query, onClose.mock.calls.length]).toEqual(['', 0])
    press(true)
    expect(onClose).not.toHaveBeenCalled()
    press()
    expect(onClose).toHaveBeenCalledTimes(1)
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

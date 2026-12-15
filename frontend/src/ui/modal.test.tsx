// Purpose: 시험 — 팝업 · 팝오버 공용 거동(열면 팝업 칸 초점 · Tab 은 안에서만 · 가림막 누름 닫기 · 닫거나 걷히면 연 자리로 초점 · 팝오버 Esc 뒤 연 단추로 초점 · 판을 닫은 Esc 막음(팝업 뒤 판은 막지 않음) · 판은 늘 하나만 · 팝오버 판 끝 Tab).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { Activity, useCallback, useRef, useState } from 'react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { useModal, usePopoverDismiss, MODAL_PROPS, type PopoverTab } from './modal.ts'
import { Dialog } from './kit/Dialog.tsx'
import { Popover } from './stlike/stlike.tsx'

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
        look="stl"
        size="md"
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

describe('팝오버는 늘 하나만 — 판을 연 채 다른 판을 열면 첫째 판이 닫힌다(지금 st.popover · 보드 D7-KEYS ⑤)', () => {
  it('키보드 길(바깥 누름 없이 둘째 단추로 가 엶) — 첫째 판이 닫히고 둘째만 열리며, Esc 한 번에 둘째가 닫혀 초점은 둘째 단추', () => {
    const view = render(
      <div>
        <Popover label="하나">
          <button type="button">하나 칸</button>
        </Popover>
        <Popover label="둘">
          <button type="button">둘 칸</button>
        </Popover>
      </div>,
    )
    const first = view.getByRole('button', { name: '하나' })
    first.focus()
    fireEvent.click(first)
    expect(view.getByRole('button', { name: '하나 칸' })).toBeTruthy()
    const second = view.getByRole('button', { name: '둘' })
    second.focus()
    fireEvent.click(second)
    expect(view.queryByRole('button', { name: '하나 칸' })).toBeNull()
    expect(view.getByRole('button', { name: '둘 칸' })).toBeTruthy()
    expect(first.getAttribute('aria-expanded')).toBe('false')
    expect(document.activeElement).toBe(second)
    fireEvent.keyDown(second, { key: 'Escape' })
    expect(view.queryByRole('button', { name: '둘 칸' })).toBeNull()
    expect(document.activeElement).toBe(second)
    // 다시 첫째를 열면 첫째만.
    first.focus()
    fireEvent.click(first)
    expect(view.getByRole('button', { name: '하나 칸' })).toBeTruthy()
    expect(view.queryByRole('button', { name: '둘 칸' })).toBeNull()
  })

  it('판을 연 채 판 밖 단추로 연 팝업 안 판을 열면 뒤 판이 닫히고, 팝업 안 판 Esc 는 판만 닫는다(팝업 남음)', () => {
    function Behind() {
      const [open, setOpen] = useState(false)
      return (
        <div>
          <button type="button" onClick={() => setOpen(true)}>
            붙여넣기
          </button>
          <Popover label="더 보기">
            <button type="button">판 칸</button>
          </Popover>
          <Dialog look="stl" size="md" title="팝업" open={open} onClose={() => setOpen(false)}>
            <Popover label="보기">
              <button type="button">팝업 판 칸</button>
            </Popover>
          </Dialog>
        </div>
      )
    }
    const view = render(<Behind />)
    fireEvent.click(view.getByRole('button', { name: '더 보기' }))
    const paste = view.getByRole('button', { name: '붙여넣기' })
    paste.focus()
    fireEvent.click(paste)
    const look = view.getByRole('button', { name: '보기' })
    look.focus()
    fireEvent.click(look)
    expect(view.queryByRole('button', { name: '판 칸' })).toBeNull()
    const cell = view.getByRole('button', { name: '팝업 판 칸' })
    cell.focus()
    expect(esc(cell)).toBe(false)
    expect(view.queryByRole('button', { name: '팝업 판 칸' })).toBeNull()
    expect(view.getByRole('button', { name: '보기' })).toBe(look)
  })
})

/** Esc 를 누른다 — 브라우저 기본 동작(둘레 <dialog> 닫기 요청)을 막았으면 false. */
const esc = (node: Element) => fireEvent.keyDown(node, { key: 'Escape' })

describe('팝오버 Esc — 키를 막아 둘레 팝업으로 번지지 않는다(지금 st.popover defaultPrevented)', () => {
  it('팝업 안 판: 판 안 칸 · 연 단추 어디서 누른 Esc 든 판만 닫고 키를 막는다 — 몇 번을 거듭해도 같다', () => {
    const view = render(
      <Dialog look="stl" size="md" title="팝업" open onClose={() => {}}>
        <Popover label="보기">
          <button type="button">첫째</button>
        </Popover>
      </Dialog>,
    )
    const toggle = view.getByRole('button', { name: '보기' })
    for (let round = 0; round < 4; round += 1) {
      toggle.focus()
      fireEvent.click(toggle)
      const inner = view.getByRole('button', { name: '첫째' })
      const from = round % 2 ? toggle : inner
      from.focus()
      expect([round, esc(from)]).toEqual([round, false])
      expect(view.queryByRole('button', { name: '첫째' })).toBeNull()
      expect(document.activeElement).toBe(toggle)
    }
    // 판이 닫힌 뒤의 Esc 는 막지 않는다 — 브라우저가 팝업을 닫는다(지금 st.dialog 와 같다).
    expect(esc(toggle)).toBe(true)
  })

  it('판 안에서 연 판(바깥 판이 품은 판)은 바깥 판을 닫지 않고, 한 Esc 로 둘 다 닫는다', () => {
    const view = render(
      <Popover label="바깥">
        <Popover label="안">
          <button type="button">안 칸</button>
        </Popover>
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: '바깥' }))
    const inner = view.getByRole('button', { name: '안' })
    inner.focus()
    fireEvent.click(inner)
    expect(view.getByRole('button', { name: '안 칸' })).toBeTruthy()
    expect(view.getByRole('button', { name: '안' })).toBe(inner)
    const cell = view.getByRole('button', { name: '안 칸' })
    cell.focus()
    expect(esc(cell)).toBe(false)
    expect(view.queryByRole('button', { name: '안' })).toBeNull()
    expect(view.queryByRole('button', { name: '안 칸' })).toBeNull()
  })

  it('바깥 · 안 판을 연 채 화면이 숨었다(<Activity hidden>) 다시 보이면 둘 다 열린 채 — 효과가 안 판부터 다시 돌아 바깥 판이 품은 판을 장부에서 만난다', () => {
    function Tabbed(props: { mode: 'visible' | 'hidden' }) {
      return (
        <Activity mode={props.mode}>
          <Popover label="바깥">
            <Popover label="안">
              <button type="button">안 칸</button>
            </Popover>
          </Popover>
        </Activity>
      )
    }
    const view = render(<Tabbed mode="visible" />)
    fireEvent.click(view.getByRole('button', { name: '바깥' }))
    fireEvent.click(view.getByRole('button', { name: '안' }))
    expect(view.getByRole('button', { name: '안 칸' })).toBeTruthy()
    view.rerender(<Tabbed mode="hidden" />)
    view.rerender(<Tabbed mode="visible" />)
    expect(view.getByRole('button', { name: '바깥' }).getAttribute('aria-expanded')).toBe('true')
    expect(view.getByRole('button', { name: '안' }).getAttribute('aria-expanded')).toBe('true')
    expect(view.getByRole('button', { name: '안 칸' })).toBeTruthy()
  })

  it('팝업 안 판: 초점이 판 밖(같은 팝업 안 다른 칸)이어도 판을 닫은 Esc 는 막는다 — 팝업은 남고 초점은 그 칸에 둔다', () => {
    const view = render(
      <Dialog look="stl" size="md" title="팝업" open onClose={() => {}}>
        <button type="button">팝업 칸</button>
        <Popover label="보기">
          <button type="button">첫째</button>
        </Popover>
      </Dialog>,
    )
    fireEvent.click(view.getByRole('button', { name: '보기' }))
    const outside = view.getByRole('button', { name: '팝업 칸' })
    outside.focus()
    expect(esc(outside)).toBe(false)
    expect(view.queryByRole('button', { name: '첫째' })).toBeNull()
    expect(document.activeElement).toBe(outside)
  })

  it('판을 연 채 판 밖 단추로 연 팝업 안 Esc 는 막지 않는다 — 뒤에 남은 판은 닫고 팝업이 닫기 요청을 받는다', () => {
    function Behind() {
      const [open, setOpen] = useState(false)
      return (
        <div>
          <button type="button" onClick={() => setOpen(true)}>
            붙여넣기
          </button>
          <Popover label="더 보기">
            <button type="button">판 칸</button>
          </Popover>
          <Dialog look="stl" size="md" title="팝업" open={open} onClose={() => setOpen(false)}>
            <button type="button">팝업 칸</button>
          </Dialog>
        </div>
      )
    }
    const view = render(<Behind />)
    fireEvent.click(view.getByRole('button', { name: '더 보기' }))
    // 키보드 길 — Shift+Tab 으로 판 밖 단추에 가 Enter(바깥 누름이 없어 판은 열린 채 팝업이 뜬다).
    const paste = view.getByRole('button', { name: '붙여넣기' })
    paste.focus()
    fireEvent.click(paste)
    const inner = view.getByRole('button', { name: '팝업 칸' })
    inner.focus()
    expect(esc(inner)).toBe(true)
    expect(view.queryByRole('button', { name: '판 칸' })).toBeNull()
    expect(document.activeElement).toBe(inner)
  })

  it('팝업 안 닫힌 채 표를 싼 <dialog> 의 칸에서 누른 Esc 도 팝업 몫이다 — 뒤 판은 닫고 키는 막지 않는다', () => {
    function Behind() {
      const [open, setOpen] = useState(false)
      return (
        <div>
          <button type="button" onClick={() => setOpen(true)}>
            붙여넣기
          </button>
          <Popover label="더 보기">
            <button type="button">판 칸</button>
          </Popover>
          <Dialog look="stl" size="md" title="팝업" open={open} onClose={() => setOpen(false)}>
            <dialog data-testid="wrap">
              <button type="button">표 칸</button>
            </dialog>
          </Dialog>
        </div>
      )
    }
    const view = render(<Behind />)
    fireEvent.click(view.getByRole('button', { name: '더 보기' }))
    fireEvent.click(view.getByRole('button', { name: '붙여넣기' }))
    const cell = view.getByTestId('wrap').querySelector('button') as HTMLButtonElement
    expect(esc(cell)).toBe(true)
    expect(view.queryByRole('button', { name: '판 칸' })).toBeNull()
  })

  it('눌러 둔 Esc — 판을 닫은 첫 Esc 뒤 되풀이(repeat) keydown 도 막아 팝업이 남는다(지금 st.dialog) · 되풀이 아닌 다음 Esc 는 막지 않는다', () => {
    const view = render(
      <Dialog look="stl" size="md" title="팝업" open onClose={() => {}}>
        <Popover label="보기">
          <button type="button">첫째</button>
        </Popover>
      </Dialog>,
    )
    const toggle = view.getByRole('button', { name: '보기' })
    fireEvent.click(toggle)
    const inner = view.getByRole('button', { name: '첫째' })
    inner.focus()
    expect(esc(inner)).toBe(false)
    expect(view.queryByRole('button', { name: '첫째' })).toBeNull()
    expect(document.activeElement).toBe(toggle)
    for (let round = 0; round < 3; round += 1) {
      expect([round, fireEvent.keyDown(toggle, { key: 'Escape', repeat: true })]).toEqual([round, false])
    }
    expect(esc(toggle)).toBe(true)
  })

  it('팝업 안에서 연 전체 화면 표(열린 제 <dialog>)의 되풀이 Esc 는 그 표 몫으로 두고, 닫힌 채 표를 싼 <dialog> 안이면 팝업이 막는다', () => {
    const view = render(
      <Dialog look="stl" size="md" title="팝업" open onClose={() => {}}>
        <dialog data-testid="full" open>
          <button type="button">전체 화면 칸</button>
        </dialog>
        <dialog data-testid="wrap">
          <button type="button">표 칸</button>
        </dialog>
      </Dialog>,
    )
    const full = view.getByTestId('full').querySelector('button') as HTMLButtonElement
    const wrapped = view.getByTestId('wrap').querySelector('button') as HTMLButtonElement
    expect(fireEvent.keyDown(full, { key: 'Escape', repeat: true })).toBe(true)
    expect(fireEvent.keyDown(wrapped, { key: 'Escape', repeat: true })).toBe(false)
  })

  it('판 안 다른 손잡이가 먼저 막은 Esc 는 판을 닫지 않는다', () => {
    const view = render(
      <Popover label="보기">
        <input aria-label="찾기" onKeyDown={(event) => event.key === 'Escape' && event.preventDefault()} />
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: '보기' }))
    const input = view.getByLabelText('찾기')
    input.focus()
    expect(esc(input)).toBe(false)
    expect(view.getByLabelText('찾기')).toBe(input)
  })
})

/** 공용 손잡이를 바로 쓰는 팝오버 — 단추 · 판(칸 셋 또는 없음). */
function Picker(props: { tab?: PopoverTab; empty?: boolean }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const close = useCallback(() => setOpen(false), [])
  usePopoverDismiss(open, close, box, toggle, props.tab)
  return (
    <div>
      <span ref={box}>
        <button ref={toggle} type="button" onClick={() => setOpen(!open)}>
          칸
        </button>
        {open ? (
          <fieldset aria-label="판">
            {props.empty ? (
              <span>글</span>
            ) : (
              <>
                <input type="checkbox" aria-label="하나" />
                <input type="checkbox" aria-label="둘" />
                <input type="checkbox" aria-label="셋" />
              </>
            )}
          </fieldset>
        ) : null}
      </span>
      <button type="button">다음</button>
    </div>
  )
}

/** Tab 을 누른다 — 브라우저 기본 옮김을 막았으면 false(happy-dom 은 Tab 으로 초점을 옮기지 않으므로 막음 여부로 잰다). */
const tab = (node: Element, shiftKey = false) => fireEvent.keyDown(node, { key: 'Tab', shiftKey })

describe('팝오버 판 끝 Tab', () => {
  it('지금 st.popover — 끝 칸 너머 Tab 은 초점이 끝 칸에 남고(판을 나가지 않음), 첫 칸 앞 Shift+Tab · 가운데 · 연 단추는 브라우저 차례 그대로', () => {
    const view = render(
      <div>
        <Popover label="데이터">
          <button type="button">첫째</button>
          <button type="button">둘째</button>
          <button type="button">끝</button>
        </Popover>
        <button type="button">아래</button>
      </div>,
    )
    const toggle = view.getByRole('button', { name: '데이터' })
    toggle.focus()
    fireEvent.click(toggle)
    expect(tab(toggle)).toBe(true)
    const first = view.getByRole('button', { name: '첫째' })
    const middle = view.getByRole('button', { name: '둘째' })
    const last = view.getByRole('button', { name: '끝' })
    middle.focus()
    expect(tab(middle)).toBe(true)
    last.focus()
    expect(tab(last)).toBe(false)
    expect(document.activeElement).toBe(last)
    expect(tab(last, true)).toBe(true)
    first.focus()
    expect(tab(first, true)).toBe(true)
    // 판이 닫히면 손잡이가 걷힌다.
    fireEvent.click(toggle)
    expect(view.queryByRole('button', { name: '끝' })).toBeNull()
    const below = view.getByRole('button', { name: '아래' })
    below.focus()
    expect(tab(below)).toBe(true)
  })

  it('팝업 안 st.popover — 끝 칸 너머 Tab 은 팝업 첫 칸(닫기)으로 가고 판은 열린 채(지금 st.dialog 안 st.popover)', () => {
    for (const below of [true, false]) {
      const view = render(
        <Dialog look="stl" size="md" title="팝업" open onClose={() => {}}>
          <Popover label="보기">
            <button type="button">첫째</button>
            <button type="button">끝</button>
          </Popover>
          {below ? <button type="button">아래</button> : null}
        </Dialog>,
      )
      fireEvent.click(view.getByRole('button', { name: '보기' }))
      const first = view.getByRole('button', { name: '첫째' })
      const last = view.getByRole('button', { name: '끝' })
      last.focus()
      expect(tab(last)).toBe(false)
      expect(document.activeElement).toBe(view.getByRole('button', { name: '닫기' }))
      expect(view.getByRole('button', { name: '끝' })).toBe(last)
      first.focus()
      expect(tab(first, true)).toBe(true)
      cleanup()
    }
  })

  it('판에 Tab 자리가 없으면 연 단추의 Tab 을 막지 않는다', () => {
    const view = render(<Picker empty />)
    const toggle = view.getByRole('button', { name: '칸' })
    toggle.focus()
    fireEvent.click(toggle)
    expect(tab(toggle)).toBe(true)
    expect(tab(toggle, true)).toBe(true)
  })

  it('지금 st.dataframe 칸 보이기 · 숨기기 판(cycle) — 끝 칸 너머 Tab 은 첫 칸으로, 첫 칸 앞 Shift+Tab 은 끝 칸으로 돈다', () => {
    const view = render(<Picker tab="cycle" />)
    const toggle = view.getByRole('button', { name: '칸' })
    toggle.focus()
    fireEvent.click(toggle)
    expect(tab(toggle)).toBe(true)
    const first = view.getByRole('checkbox', { name: '하나' })
    const middle = view.getByRole('checkbox', { name: '둘' })
    const last = view.getByRole('checkbox', { name: '셋' })
    middle.focus()
    expect(tab(middle)).toBe(true)
    expect(tab(middle, true)).toBe(true)
    last.focus()
    expect(tab(last)).toBe(false)
    expect(document.activeElement).toBe(first)
    expect(tab(first, true)).toBe(false)
    expect(document.activeElement).toBe(last)
  })

  it('free — 맞댈 지금 판이 없는 손 팝오버는 브라우저 차례 그대로', () => {
    const view = render(<Picker tab="free" />)
    const toggle = view.getByRole('button', { name: '칸' })
    toggle.focus()
    fireEvent.click(toggle)
    const first = view.getByRole('checkbox', { name: '하나' })
    const last = view.getByRole('checkbox', { name: '셋' })
    last.focus()
    expect(tab(last)).toBe(true)
    first.focus()
    expect(tab(first, true)).toBe(true)
  })

  it('다른 손잡이가 이미 막은 Tab 은 건드리지 않는다', () => {
    const view = render(<Picker tab="cycle" />)
    const toggle = view.getByRole('button', { name: '칸' })
    toggle.focus()
    fireEvent.click(toggle)
    const last = view.getByRole('checkbox', { name: '셋' })
    last.focus()
    const stop = (event: Event) => event.preventDefault()
    last.addEventListener('keydown', stop)
    tab(last)
    last.removeEventListener('keydown', stop)
    expect(document.activeElement).toBe(last)
  })
})

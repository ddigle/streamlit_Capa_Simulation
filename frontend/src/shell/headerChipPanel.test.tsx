// Purpose: 머리 칩 판의 Esc · × · 판 끝을 넘는 Tab · 바깥 누름 거동이 지금 alert_center 머리 띠 판과 같은지 본다(모달 아님 — 칩으로 초점).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ProcessChip, panelTabExit, processChipOf, underChipLeft } from './HeaderChips.tsx'

afterEach(cleanup)

const TEXTS = {
  process_word: '공정',
  process_rest: '{first} 외 {n}개',
  process_aria: '공정 거름 {n}개',
  process_names: '공정 {names}',
  process_from: '{origin} 에서',
  process_absent: '{n}개 이 화면 없음',
  process_absent_row: '이 화면에 없음',
  process_off: '이 화면엔 안 걸림',
  process_panel: '공정 거름 {n}개',
  process_pick: '공정 고르기',
  process_clear: '모든 화면에서 해제',
  close: '닫기',
}

function setup() {
  const chip = processChipOf({ ordered: ['Mold', 'Saw'], labelOf: String, origin: 'HOME', on: true, follows: false, missing: [], rest: TEXTS.process_rest })
  const view = render(
    <div>
      <ProcessChip chip={chip} texts={TEXTS} onClear={() => undefined} />
      <button type="button">다음 툴바 단추</button>
    </div>,
  )
  const button = view.getByRole('button', { name: /공정 거름 2개/ })
  return { view, button, panel: () => view.container.querySelector('.capa-chip-panel') as HTMLElement | null }
}

beforeEach(() => {
  // jsdom 은 배치를 하지 않는다 — 판 안 단추를 「보이는 칸」 으로 세게 한다.
  vi.spyOn(HTMLElement.prototype, 'getClientRects').mockImplementation(() => [{}] as unknown as DOMRectList)
})

describe('머리 칩 판 초점(지금 alert_center togglePanel · closePanel · leavePanelByTab)', () => {
  it('판 끝 셈 — 마지막 칸 다음 Tab 은 next, 첫 칸 · 판 자체 앞 Shift+Tab 은 back, 칸이 없으면 Tab 은 next', () => {
    expect(panelTabExit(3, 2, false)).toBe('next')
    expect(panelTabExit(3, 1, false)).toBeNull()
    expect(panelTabExit(3, 0, true)).toBe('back')
    expect(panelTabExit(3, -1, true)).toBe('back')
    expect(panelTabExit(3, 1, true)).toBeNull()
    expect(panelTabExit(0, -1, false)).toBe('next')
  })

  it('열면 판 자신에 초점 · Esc 는 닫고 칩으로', () => {
    const { button, panel } = setup()
    fireEvent.click(button)
    expect(document.activeElement).toBe(panel())
    act(() => {
      fireEvent.keyDown(document.activeElement as Element, { key: 'Escape' })
    })
    expect(panel()).toBeNull()
    expect(document.activeElement).toBe(button)
  })

  it('× 는 닫고 칩으로', () => {
    const { view, button, panel } = setup()
    fireEvent.click(button)
    fireEvent.click(view.getByRole('button', { name: '닫기' }))
    expect(panel()).toBeNull()
    expect(document.activeElement).toBe(button)
  })

  it('마지막 칸 다음 Tab 은 판을 닫고 칩에 초점을 둔 뒤 막지 않는다(브라우저 기본이 칩 다음 차례로)', () => {
    const { view, button, panel } = setup()
    fireEvent.click(button)
    const last = view.getByRole('button', { name: '모든 화면에서 해제' })
    last.focus()
    let prevented = true
    act(() => {
      prevented = !fireEvent.keyDown(last, { key: 'Tab' })
    })
    expect(panel()).toBeNull()
    expect(document.activeElement).toBe(button)
    expect(prevented).toBe(false)
  })

  it('판 자체 앞 Shift+Tab 은 판을 닫고 칩에 선다(기본 막음)', () => {
    const { button, panel } = setup()
    fireEvent.click(button)
    let prevented = false
    act(() => {
      prevented = !fireEvent.keyDown(panel() as Element, { key: 'Tab', shiftKey: true })
    })
    expect(panel()).toBeNull()
    expect(document.activeElement).toBe(button)
    expect(prevented).toBe(true)
  })

  it('판 안 칸 사이 Tab 은 판을 두고, 바깥 누름은 닫기만(초점은 누른 곳)', () => {
    const { view, button, panel } = setup()
    fireEvent.click(button)
    const first = view.getByRole('button', { name: '닫기' })
    first.focus()
    act(() => {
      fireEvent.keyDown(first, { key: 'Tab' })
    })
    expect(panel()).not.toBeNull()
    const outside = view.getByRole('button', { name: '다음 툴바 단추' })
    act(() => {
      fireEvent.pointerDown(outside)
    })
    expect(panel()).toBeNull()
    expect(document.activeElement).not.toBe(button)
  })
})

describe('공정 판 자리(지금 placeUnderChip — 10차)', () => {
  it('칩 왼쪽 끝에 맞추되 화면 양 끝 12px 안으로 당긴다(폭을 모르면 336)', () => {
    expect(underChipLeft(789, 294, 1440)).toBe(789)
    expect(underChipLeft(1300.4, 294, 1440)).toBe(1134)
    expect(underChipLeft(4, 294, 1440)).toBe(12)
    expect(underChipLeft(900, 0, 1000)).toBe(652)
  })

  it('열면 판 왼쪽을 칩 자리(그 집 왼쪽)로 달고 오른쪽은 풀어 둔다', () => {
    const { button, panel } = setup()
    const host = button.parentElement as HTMLElement
    vi.spyOn(host, 'getBoundingClientRect').mockReturnValue({ left: 300.6 } as DOMRect)
    act(() => {
      fireEvent.click(button)
    })
    const box = panel() as HTMLElement
    expect(box.style.left).toBe('301px')
    expect(box.style.right).toBe('auto')
  })
})

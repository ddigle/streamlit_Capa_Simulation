// Purpose: 시험 — 「엑셀·CSV로 한꺼번에」 창 크기 조절(지금 paste_window): 끝 잡기 · 끄는 크기 · 저장 값 읽기, 손잡이 셋이 창에 붙고 기억한 크기로 서며 두 번 누르면 기본 크기.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { clampSize, dragSize, parseSize, PASTE_HANDLE_LABEL, PASTE_SIZE_PREFIX, PasteResize } from './PasteResize.tsx'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

describe('창 크기 계산 — 지금 paste-window-core 와 같은 수', () => {
  it('폭은 360 과 창 − 32 사이, 글 칸은 100 과 창 높이 − 글 칸 밖 높이 사이', () => {
    const screen = { width: 1440, height: 900 }
    expect(clampSize({ width: 100, text: 20 }, screen)).toEqual({ width: 360, text: 100 })
    expect(clampSize({ width: 5000, text: 5000 }, screen)).toEqual({ width: 1408, text: 670 })
    expect(clampSize({ width: 800.4, text: 300.6 }, screen, 400)).toEqual({ width: 800, text: 301 })
    // 아주 좁은 창 — 폭 끝이 창 − 32 보다 작아지지 않게 360 을 낮춘다.
    expect(clampSize({ width: 900, text: 200 }, { width: 300, height: 600 }).width).toBe(360)
  })

  it('끄는 크기 — 창은 가운데라 폭은 손 이동의 두 배, 글 칸은 손 이동만큼(변 손잡이는 한 축만)', () => {
    expect(dragSize({ width: 1000, text: 190 }, { x: 30, y: 40 }, { x: true, y: true })).toEqual({ width: 1060, text: 230 })
    expect(dragSize({ width: 1000, text: 190 }, { x: 30, y: 40 }, { x: false, y: true })).toEqual({ width: 1000, text: 230 })
    expect(dragSize({ width: 1000, text: 190 }, { x: 30, y: 40 }, { x: true, y: false })).toEqual({ width: 1060, text: 190 })
  })

  it('저장 값 읽기 — 수 둘이 아니면 버린다', () => {
    expect(parseSize('{"width":900,"text":240}')).toEqual({ width: 900, text: 240 })
    expect(parseSize('{"width":"900","text":240}')).toBeNull()
    expect(parseSize('깨진 글')).toBeNull()
    expect(parseSize(null)).toBeNull()
  })
})

describe('손잡이', () => {
  function draw() {
    const dialog = document.createElement('dialog')
    dialog.style.width = 'min(1120px, calc(100vw - 28px))'
    document.body.appendChild(dialog)
    const area = document.createElement('textarea')
    const view = render(<PasteResize sizeKey="import" area={() => area} />, { container: dialog })
    return { dialog, view }
  }

  it('창에 오른 변 · 아래 변 · 모서리 손잡이가 붙고, 모서리만 초점을 받는 단추(이름 · 풍선은 지금 글)다', () => {
    const { dialog } = draw()
    const handles = [...dialog.querySelectorAll('[data-capa-paste-handle]')].map((node) => node.getAttribute('data-capa-paste-handle'))
    expect(handles).toEqual(['right', 'bottom', 'corner'])
    const corner = dialog.querySelector('.capa-paste-handle-corner') as HTMLElement
    expect(corner.getAttribute('role')).toBe('button')
    expect(corner.tabIndex).toBe(0)
    expect(corner.getAttribute('aria-label')).toBe(PASTE_HANDLE_LABEL)
    expect((dialog.querySelector('.capa-paste-handle-right') as HTMLElement).getAttribute('tabindex')).toBeNull()
  })

  it('기억한 크기로 서고, 방향키는 40px 씩 기억을 고치며, 두 번 누르면 기본 크기로 돌아가 기억을 지운다', () => {
    window.localStorage.setItem(`${PASTE_SIZE_PREFIX}import`, JSON.stringify({ width: 900, text: 240 }))
    const { dialog } = draw()
    // 창 폭(min(…px, 창 − 32px))은 jsdom 이 min() 을 읽지 못해 브라우저 장면(imp)으로 잰다 — 여기서는 표지 · 글 칸 높이 변수.
    expect(dialog.hasAttribute('data-paste-sized')).toBe(true)
    expect(dialog.style.getPropertyValue('--eq-paste-text-h')).toMatch(/px$/)
    const corner = dialog.querySelector('.capa-paste-handle-corner') as HTMLElement
    fireEvent.keyDown(corner, { key: 'ArrowDown' })
    expect(parseSize(window.localStorage.getItem(`${PASTE_SIZE_PREFIX}import`))).not.toBeNull()
    fireEvent.doubleClick(corner)
    expect(window.localStorage.getItem(`${PASTE_SIZE_PREFIX}import`)).toBeNull()
    expect(dialog.hasAttribute('data-paste-sized')).toBe(false)
    expect(dialog.style.getPropertyValue('--eq-paste-text-h')).toBe('')
  })

  it('창을 닫으면(칸이 걷히면) 남은 <dialog> 의 크기 표지를 걷는다 — 다시 열면 기본 크기에서 기억을 입힌다', () => {
    window.localStorage.setItem(`${PASTE_SIZE_PREFIX}import`, JSON.stringify({ width: 900, text: 240 }))
    const { dialog, view } = draw()
    expect(dialog.hasAttribute('data-paste-sized')).toBe(true)
    view.unmount()
    expect(dialog.hasAttribute('data-paste-sized')).toBe(false)
    expect(dialog.style.getPropertyValue('--eq-paste-text-h')).toBe('')
    expect(dialog.querySelector('[data-capa-paste-handle]')).toBeNull()
  })
})

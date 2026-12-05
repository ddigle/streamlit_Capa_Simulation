// Purpose: 시험 — 붙여넣기 창 크기 손잡이 · 크기 기억(지금 paste_window 잣대: 폭 · 글 칸 끝 맞춤 · 끈 크기 · 기억 칸 · 방향키 · 두 번 누름 기본 크기).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { clampSize, dragSize, PASTE_HANDLE_LABEL, PASTE_SIZE_STORAGE, parseSize, usePasteWindow } from './pasteWindow.tsx'

function Harness(props: { open?: boolean }) {
  const area = useRef<HTMLTextAreaElement>(null)
  const frame = useRef<HTMLDivElement>(null)
  const sizer = usePasteWindow(area, frame, props.open ?? true)
  return (
    // 창 폭 서식(min(…px, 100vw − 32px))은 시험 DOM 이 읽지 못해 기억한 폭을 표지로 함께 단다.
    <div ref={frame} data-testid="frame" data-width={sizer.size?.width} style={sizer.dialogStyle}>
      <textarea ref={area} data-testid="text" style={sizer.textStyle} />
      {sizer.handles}
    </div>
  )
}

beforeEach(() => window.localStorage.clear())
afterEach(cleanup)

describe('붙여넣기 창 크기(지금 paste_window)', () => {
  it('폭은 [min(360, 창 − 32), 창 − 32] · 글 칸은 [100, 창 높이 − 글 칸 밖 높이] 로 맞춘다', () => {
    expect(clampSize({ width: 2000, text: 50 }, { width: 1440, height: 900 })).toEqual({ width: 1408, text: 100 })
    expect(clampSize({ width: 242, text: 178 }, { width: 390, height: 844 })).toEqual({ width: 360, text: 178 })
    expect(clampSize({ width: 900, text: 900 }, { width: 1440, height: 900 }, 300)).toEqual({ width: 900, text: 600 })
  })

  it('끈 크기 — 폭은 손 이동의 두 배(가운데 놓인 창), 글 칸은 손 이동만큼, 변 손잡이는 한 축만', () => {
    const start = { width: 1120, text: 220 }
    expect(dragSize(start, { x: -60, y: -40 }, { x: true, y: true })).toEqual({ width: 1000, text: 180 })
    expect(dragSize(start, { x: -60, y: -40 }, { x: true, y: false })).toEqual({ width: 1000, text: 220 })
    expect(dragSize(start, { x: -60, y: -40 }, { x: false, y: true })).toEqual({ width: 1120, text: 180 })
  })

  it('기억 칸 글은 수 둘일 때만 읽는다', () => {
    expect(parseSize('{"width":1000,"text":180}')).toEqual({ width: 1000, text: 180 })
    expect(parseSize('{"width":"a"}')).toBeNull()
    expect(parseSize('not json')).toBeNull()
    expect(parseSize(null)).toBeNull()
  })

  it('손잡이 셋 — 모서리는 탭 자리 · 이름(지금 PASTE_HANDLE_LABEL) · 방향키로 크기를 바꾸고 기억, 두 번 누르면 기본 크기로 돌아가 기억을 지운다', () => {
    const view = render(<Harness />)
    expect(view.container.querySelectorAll('[data-capa-paste-handle]')).toHaveLength(3)
    const corner = view.getByRole('button', { name: PASTE_HANDLE_LABEL })
    expect(corner.getAttribute('title')).toBe(PASTE_HANDLE_LABEL)
    expect(view.getByTestId('frame').hasAttribute('data-width')).toBe(false)
    fireEvent.keyDown(corner, { key: 'ArrowDown' })
    const saved = parseSize(window.localStorage.getItem(PASTE_SIZE_STORAGE))
    expect(saved).not.toBeNull()
    expect(view.getByTestId('text').style.height).toBe(`${saved?.text}px`)
    expect(view.getByTestId('frame').getAttribute('data-width')).toBe(String(saved?.width))
    fireEvent.doubleClick(corner)
    expect(window.localStorage.getItem(PASTE_SIZE_STORAGE)).toBeNull()
    expect(view.getByTestId('frame').hasAttribute('data-width')).toBe(false)
    expect(view.getByTestId('text').style.height).toBe('')
  })

  it('기억한 크기가 있으면 연 순간 그 크기로 선다', () => {
    window.localStorage.setItem(PASTE_SIZE_STORAGE, JSON.stringify({ width: 900, text: 180 }))
    const view = render(<Harness />)
    expect(view.getByTestId('frame').getAttribute('data-width')).toBe('900')
    expect(view.getByTestId('text').style.height).toBe('180px')
  })

  it('늘 붙어 있는 창은 열 때마다 기억 칸을 다시 읽는다(다른 화면 창이 바꾼 크기 · 지운 기억)', () => {
    const view = render(<Harness open={false} />)
    window.localStorage.setItem(PASTE_SIZE_STORAGE, JSON.stringify({ width: 800, text: 200 }))
    view.rerender(<Harness open />)
    expect(view.getByTestId('frame').getAttribute('data-width')).toBe('800')
    view.rerender(<Harness open={false} />)
    window.localStorage.removeItem(PASTE_SIZE_STORAGE)
    view.rerender(<Harness open />)
    expect(view.getByTestId('frame').hasAttribute('data-width')).toBe(false)
  })
})

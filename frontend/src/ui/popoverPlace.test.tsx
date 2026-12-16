// Purpose: 시험 — 단추 아래로 펴지는 판의 가로 자리(들면 CSS 자리 그대로 · 넘치면 단추 오른쪽 끝 맞춤 · 모자라면 보이는 칸 끝까지 밀고 왼쪽 끝에서 멈춤 · 자르는 그릇 안)와 세 팝오버 부품(stlike · 필요 단축 일정 · Admin)이 그 길을 쓰는지 본다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Popover as AdminPopover } from '../screens/admin_area/parts.tsx'
import { Popover as ShorteningPopover } from '../screens/required_shortening/parts.tsx'
import { POPOVER_EDGE_PX, placePanel } from './popoverPlace.ts'
import { Popover as StlikePopover } from './stlike/stlike.tsx'

function rectAt(left: number, width: number): DOMRect {
  return { left, right: left + width, x: left, y: 0, top: 0, bottom: 10, width, height: 10, toJSON: () => ({}) } as DOMRect
}

/** 창 폭 `view` 안에서 단추(왼쪽 끝 `at` · 폭 `button`)에 왼쪽을 맞춘 판(폭 `width`). happy-dom 은 자리를 재지 않아 left 값만큼 옮겨지는 자리를 흉내 낸다. */
function scene(view: number, at: number, button: number, width: number, clip?: { left: number; width: number }) {
  vi.spyOn(document.documentElement, 'clientWidth', 'get').mockReturnValue(view)
  const box = document.createElement('div')
  const panel = document.createElement('section')
  const toggle = document.createElement('button')
  if (clip) {
    box.style.overflowX = 'auto'
    Object.defineProperty(box, 'clientWidth', { value: clip.width })
    box.getBoundingClientRect = () => rectAt(clip.left, clip.width)
  }
  box.append(toggle, panel)
  document.body.append(box)
  toggle.getBoundingClientRect = () => rectAt(at, button)
  panel.getBoundingClientRect = () => rectAt(at + (Number.parseFloat(panel.style.left) || 0), width)
  placePanel(panel, toggle)
  return { left: panel.getBoundingClientRect().left, right: panel.getBoundingClientRect().right, style: panel.style.left }
}

afterEach(() => {
  cleanup()
  document.body.replaceChildren()
  vi.restoreAllMocks()
})

describe('아래로 펴지는 판의 가로 자리', () => {
  it('보이는 칸에 들면 CSS 자리(단추 왼쪽 끝) 그대로 — left 를 적지 않는다', () => {
    expect(scene(1280, 16, 120, 260)).toEqual({ left: 16, right: 276, style: '' })
  })

  it('오른쪽을 넘으면 판 오른쪽 끝을 단추 오른쪽 끝에 맞춘다', () => {
    expect(scene(1280, 1107, 114, 260)).toMatchObject({ left: 961, right: 1221 })
  })

  it('단추 오른쪽 끝에 맞추면 왼쪽이 모자라는 좁은 창은 창 오른쪽 8px 안까지 민다(Admin 390 창 102 ~ 382 꼴)', () => {
    expect(scene(390, 118, 150, 280)).toMatchObject({ left: 102, right: 390 - POPOVER_EDGE_PX })
  })

  it('판이 창보다 넓으면 왼쪽 끝을 지킨다', () => {
    expect(scene(390, 200, 150, 420).left).toBe(POPOVER_EDGE_PX)
  })

  it('판을 자르는 그릇(옆 칸)이 창보다 좁으면 그 안에 든다', () => {
    const at = scene(1280, 1041, 124, 260, { left: 908, width: 345 })
    expect(at).toMatchObject({ left: 985, right: 1253 - POPOVER_EDGE_PX })
  })
})

describe('팝오버 부품 셋', () => {
  const cases: [string, string, (body: ReactNode) => ReactNode][] = [
    ['stlike', '.stl-popover-panel', (body) => <StlikePopover label="DEMO 판" name="demo">{body}</StlikePopover>],
    ['필요 단축 일정', '.shk-popover-panel', (body) => <ShorteningPopover label="DEMO 판" name="demo">{() => body}</ShorteningPopover>],
    ['Admin', '.adm-popover-body', (body) => <AdminPopover label="DEMO 판" name="demo">{body}</AdminPopover>],
  ]
  it.each(cases)('%s — 열면 자리를 잡고, 창이 좁아지면 다시 잡는다', (_, selector, draw) => {
    const width = vi.spyOn(document.documentElement, 'clientWidth', 'get').mockReturnValue(1280)
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.tagName === 'BUTTON') return rectAt(1000, 120)
      return rectAt(1000 + (Number.parseFloat(this.style.left) || 0), 260)
    })
    const view = render(<>{draw(<p>DEMO 줄</p>)}</>)
    fireEvent.click(view.getByRole('button', { name: /DEMO 판/ }))
    const panel = view.container.querySelector<HTMLElement>(selector)
    expect(panel?.style.left).toBe('')
    width.mockReturnValue(1180)
    fireEvent(window, new Event('resize'))
    expect(panel?.style.left).toBe('-140px')
  })
})

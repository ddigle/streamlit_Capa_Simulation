// Purpose: Admin 팝오버 몸 자리 — 지금 st.popover 처럼 단추 왼쪽 끝에 맞추고 창 오른쪽을 넘으면 창 안으로 밀며 창 왼쪽 가장자리에서 멈춘다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { placePopoverBody, Popover } from './parts.tsx'

function rectAt(left: number, width: number): DOMRect {
  return { left, right: left + width, x: left, y: 0, top: 0, bottom: 10, width, height: 10, toJSON: () => ({}) } as DOMRect
}

/** 몸이 left 0 일 때 rest 에 서고, left 값만큼 옮겨진다(happy-dom 은 자리를 재지 않음 — 자리 셈만 본다). */
function panelAt(rest: number, width: number): HTMLElement {
  const panel = document.createElement('section')
  panel.getBoundingClientRect = () => rectAt(rest + (Number.parseFloat(panel.style.left) || 0), width)
  return panel
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Admin 팝오버 몸 자리', () => {
  it('창 안에 들면 단추 왼쪽 끝 그대로(left 0)', () => {
    const panel = panelAt(16, 351)
    expect(placePopoverBody(panel, 390)).toBe(0)
    expect(panel.style.left).toBe('0px')
  })

  it('창 오른쪽을 넘으면 넘친 만큼 왼쪽으로 — 몸 오른쪽 끝이 창 가장자리 8px 안(지금 390 창 102 ~ 382 꼴)', () => {
    const panel = panelAt(118, 280)
    expect(placePopoverBody(panel, 390)).toBe(-16)
    expect(panel.getBoundingClientRect().right).toBe(382)
  })

  it('밀어도 창 왼쪽 가장자리 밖으로는 나가지 않는다(몸이 창보다 넓으면 왼쪽 끝을 지킨다)', () => {
    const panel = panelAt(200, 420)
    placePopoverBody(panel, 390)
    expect(panel.getBoundingClientRect().left).toBe(8)
  })

  it('열면 몸이 자리(left)를 받는다 — 오른쪽 맞춤(right 0)으로 창 왼쪽 밖에 서지 않게', () => {
    const view = render(
      <Popover label="보유 공정 3개" icon="list" name="demo_popover">
        <p>DEMO-P1</p>
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: /보유 공정/ }))
    const body = view.container.querySelector('.adm-popover-body') as HTMLElement
    expect(body.style.left).toMatch(/^-?[0-9.]+px$/)
  })
})

// Purpose: 시험 — 고정한 줄 끝 ⓘ 풍선은 표지가 가장 가까운 스크롤 조상 사각 밖으로 다 나가면(칸이 굴러 칸 위 머리 띠 밑으로 들어감 — 창 안이어도) 닫히고, 일부라도 그 안이면 따라 서며, 창에 붙박은 조상(팝업) 안 표지 · 크기를 재지 못한 조상은 창 경계만 본다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Help as TipHelp } from './Tip.tsx'

let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const visibleTip = () => [...document.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

const rect = (left: number, top: number, width: number, height: number) =>
  ({ left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) }) as DOMRect

/** 화면 칸 — 창 위 88px 머리 띠 아래에서 굴러가는 상자(overflow auto) 안에 ⓘ. */
function scrollBox(inner?: 'fixed') {
  const view = render(
    <section data-testid="box" style={{ overflow: 'auto' }}>
      <div data-testid="inner" style={inner === 'fixed' ? { position: 'fixed' } : undefined}>
        <p>
          DEMO 칸 <TipHelp text="DEMO 도움말" markdown={false} />
        </p>
      </div>
    </section>,
  )
  const box = view.getByTestId('box')
  box.getBoundingClientRect = () => rect(300, 88, 900, 600)
  const mark = view.getByRole('button', { name: '도움말' })
  const bubble = view.container.querySelector('[role="tooltip"]') as HTMLElement
  bubble.getBoundingClientRect = () => rect(0, 0, 200, 40)
  return { view, box, mark }
}

/** 칸 굴림 — scroll 은 거품이 없어도 창의 잡기 단계 듣기에 닿는다. */
function scrollTo(target: HTMLElement | Window, mark: HTMLElement, top: number) {
  mark.getBoundingClientRect = () => rect(400, top, 14, 14)
  act(() => {
    target.dispatchEvent(new Event('scroll'))
  })
}

describe('고정한 ⓘ 풍선과 스크롤 상자', () => {
  it('칸이 굴러 표지가 칸 위 머리 띠 밑(창 안 · 칸 사각 밖)으로 다 들어가면 닫히고, 일부라도 칸 안이면 따라 선다', () => {
    const { box, mark } = scrollBox()
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    // 칸 위 끝에 걸침(80 ~ 94 — 칸 88 부터) — 닫지 않는다.
    scrollTo(box, mark, 80)
    expect(visibleTip()).toHaveLength(1)
    // 머리 띠 밑으로 다 들어감(60 ~ 74 — 창 안이지만 칸 밖) — 닫힘.
    scrollTo(box, mark, 60)
    expect(visibleTip()).toHaveLength(0)
  })

  it('칸 아래 끝 밖으로 다 나가도 닫히고(창 안이어도), 창 굴림으로 오는 scroll 에도 같은 판정이다', () => {
    const { mark } = scrollBox()
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    scrollTo(window, mark, 88 + 600 + 4)
    expect(window.innerHeight).toBeGreaterThan(88 + 600 + 4 + 14)
    expect(visibleTip()).toHaveLength(0)
  })

  it('창에 붙박은 조상(팝업) 안 표지는 그 바깥 스크롤 상자에 잘리지 않으므로 칸 사각 밖이어도 창 안이면 남는다', () => {
    const { box, mark } = scrollBox('fixed')
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    scrollTo(box, mark, 40)
    expect(visibleTip()).toHaveLength(1)
    scrollTo(box, mark, -40)
    expect(visibleTip()).toHaveLength(0)
  })

  it('크기를 재지 못한 스크롤 조상(크기 0)은 보지 않고 창 경계만 본다', () => {
    const { box, mark } = scrollBox()
    box.getBoundingClientRect = () => rect(0, 0, 0, 0)
    mark.getBoundingClientRect = () => rect(400, 300, 14, 14)
    fireEvent.click(mark)
    expect(visibleTip()).toHaveLength(1)
    scrollTo(box, mark, 40)
    expect(visibleTip()).toHaveLength(1)
    scrollTo(box, mark, -40)
    expect(visibleTip()).toHaveLength(0)
  })
})

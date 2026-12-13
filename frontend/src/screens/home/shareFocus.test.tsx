// Purpose: 시험 — HOME 제품 비중 범례 따라 보기: 범례 칸마다 단추(서버 자리 · 온전한 이름 aria · 풍선)가 서고, 누르면 모든 달 도넛에서 그 제품 조각만 색 · % 글을 남긴 덩이로, 다시 누름 · Esc · 화면 숨김이면 받은 덩이 객체 그대로로 돌아간다.
import { act, cleanup, fireEvent, render, renderHook } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { FigurePayload } from '../../charts/index.ts'
import { TIP_DELAY_FALLBACK_MS } from '../../ui/Tip.tsx'
import { focusShare, ShareFocus, shareFocusStore, useShareFocused, type ShareLegend } from './ShareFocus.tsx'

const A = 'DEMO PRODUCT A'
const B = 'DEMO PRODUCT B'
const OTHER = '기타'
const MUTED = 'var-muted'
const LEGEND: ShareLegend = {
  items: [
    { product: A, slot: 0, box: { x: 12, y: 636, w: 88, h: 18 } },
    { product: B, slot: 1, box: { x: 106, y: 636, w: 88, h: 18 } },
    { product: OTHER, slot: null, box: { x: 12, y: 654, w: 88, h: 18 } },
  ],
  muted: MUTED,
}

function pie(month: string, labels: string[], colors: string[], text: string[]): Record<string, unknown> {
  return { type: 'pie', name: month, labels, values: labels.map(() => 1 / labels.length), text, marker: { colors, line: { width: 2 } }, hovertext: labels }
}

const FIGURE: FigurePayload = {
  data: [
    { type: 'bar', name: 'B/N 공정', y: [1, 2] },
    pie('26.01', [A, B], ['c-a', 'c-b'], ['46%', '54%']),
    pie('26.02', [A, B, OTHER], ['c-a', 'c-b', 'c-o'], ['', '62%', '21%']),
    pie('26.03', [B], ['c-b'], ['100%']),
  ],
  layout: { height: 701 },
  config: {},
  chart: { schema: 'plotly', theme: 'light', traces: ['bar', 'pie'], click: null },
}

beforeEach(() => shareFocusStore.getState().clear())
afterEach(() => cleanup())

function keys(container: HTMLElement): HTMLButtonElement[] {
  return [...container.querySelectorAll<HTMLButtonElement>('[data-key=home_share_focus] .capa-home-share-key')]
}

function pies(figure: FigurePayload | undefined) {
  return (figure?.data ?? []).filter((trace) => trace.type === 'pie') as { labels: string[]; marker: { colors: string[] }; text: string[]; values: number[] }[]
}

describe('focusShare', () => {
  it('모든 도넛에서 그 제품 조각만 색을 남기고 나머지는 흐린 색 · % 글은 그 제품 조각 것만 · 값은 그대로', () => {
    const out = focusShare(FIGURE, B, MUTED)
    expect(pies(out).map((item) => item.marker.colors)).toEqual([[MUTED, 'c-b'], [MUTED, 'c-b', MUTED], ['c-b']])
    expect(pies(out).map((item) => item.text)).toEqual([['', '54%'], ['', '62%', ''], ['100%']])
    expect(pies(out).map((item) => item.values)).toEqual(pies(FIGURE).map((item) => item.values))
    expect(out?.data[0]).toBe(FIGURE.data[0])
    // 받은 덩이는 고치지 않는다 · 같은 덩이 · 제품 · 색이면 같은 객체(다시 그리지 않음).
    expect(pies(FIGURE)[0]?.marker.colors).toEqual(['c-a', 'c-b'])
    expect(focusShare(FIGURE, B, MUTED)).toBe(out)
    // % 글이 원래 없던 조각(20% 문턱 아래)은 눌러도 글이 서지 않는다.
    expect(pies(focusShare(FIGURE, A, MUTED))[1]?.text).toEqual(['', '', ''])
  })

  it('제품을 풀거나 도넛에 없는 제품이면 받은 덩이 객체 그대로', () => {
    expect(focusShare(FIGURE, null, MUTED)).toBe(FIGURE)
    expect(focusShare(FIGURE, 'DEMO 없음', MUTED)).toBe(FIGURE)
    expect(focusShare(undefined, A, MUTED)).toBeUndefined()
  })
})

describe('범례 따라 보기 단추', () => {
  it('단추 수 = 범례 항목 수 · 서버 자리 그대로 · aria-label 과 풍선은 온전한 이름', () => {
    vi.useFakeTimers()
    try {
      const view = render(<ShareFocus legend={LEGEND} />)
      const buttons = keys(view.container)
      expect(buttons).toHaveLength(LEGEND.items.length)
      buttons.forEach((button, index) => {
        const { box, product } = LEGEND.items[index] as ShareLegend['items'][number]
        expect(button.type).toBe('button')
        expect(button.getAttribute('aria-label')).toBe(product)
        expect(button.getAttribute('aria-pressed')).toBe('false')
        expect([button.style.left, button.style.top, button.style.width, button.style.height]).toEqual([`${box.x}px`, `${box.y}px`, `${box.w}px`, `${box.h}px`])
      })
      const first = buttons[0] as HTMLButtonElement
      fireEvent.pointerEnter(first, { pointerType: 'mouse' })
      act(() => {
        vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS)
      })
      const tip = document.getElementById(first.getAttribute('aria-describedby') ?? '')
      expect(tip?.textContent).toBe(A)
    } finally {
      vi.useRealTimers()
    }
  })

  it('누름(Enter · Space 와 같음) → 그 제품만 남은 덩이, 다시 누름 → 받은 덩이 객체 그대로', () => {
    const view = render(<ShareFocus legend={LEGEND} />)
    const hook = renderHook(() => useShareFocused(FIGURE, LEGEND))
    expect(hook.result.current).toBe(FIGURE)
    const second = keys(view.container)[1] as HTMLButtonElement
    second.focus()
    expect(document.activeElement).toBe(second)
    fireEvent.click(second)
    expect(second.getAttribute('aria-pressed')).toBe('true')
    hook.rerender()
    expect(pies(hook.result.current).map((item) => item.marker.colors)).toEqual([[MUTED, 'c-b'], [MUTED, 'c-b', MUTED], ['c-b']])
    fireEvent.click(second)
    expect(second.getAttribute('aria-pressed')).toBe('false')
    hook.rerender()
    expect(hook.result.current).toBe(FIGURE)
  })

  it('Esc 로 풀고, 다른 제품을 누르면 그 제품으로 옮긴다', () => {
    const view = render(<ShareFocus legend={LEGEND} />)
    const [first, second] = keys(view.container)
    fireEvent.click(first as HTMLButtonElement)
    expect(shareFocusStore.getState().product).toBe(A)
    fireEvent.click(second as HTMLButtonElement)
    expect(shareFocusStore.getState().product).toBe(B)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(shareFocusStore.getState().product).toBeNull()
  })

  it('화면이 숨으면(<Activity hidden>) 푼다 · 범례에 없는 제품은 따라 보지 않는다', () => {
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <ShareFocus legend={LEGEND} />
      </Activity>
    )
    const view = render(tree('visible'))
    fireEvent.click(keys(view.container)[0] as HTMLButtonElement)
    expect(shareFocusStore.getState().product).toBe(A)
    view.rerender(tree('hidden'))
    expect(shareFocusStore.getState().product).toBeNull()
    shareFocusStore.getState().toggle('DEMO 없음')
    const hook = renderHook(() => useShareFocused(FIGURE, LEGEND))
    expect(hook.result.current).toBe(FIGURE)
  })
})

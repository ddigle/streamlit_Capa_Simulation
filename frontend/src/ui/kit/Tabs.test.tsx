// Purpose: 공용 탭 줄(규격 K7) — 줄에 한 번 닿고 ← → · Home · End 로 옮기며(끝에서 돎), 고른 탭 · 몸 · 적용 전 점을 말하고, 밑줄이 줄 아래 선 위에 겹치고(세로로 구를 몫 없음), 넘치면 고른 탭이 다 보이게 밀리고 탭이 더 있는 쪽을 말한다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { EDGE_PX } from '../stripScroll.ts'
import { PICK_SETTLE_MS } from './roving.ts'
import { Tabs } from './Tabs.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')

const CSS = fs.readFileSync(here.replace('Tabs.test.tsx', 'tabs.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

afterEach(cleanup)

const ITEMS = [
  { key: 'a', label: 'UPEH', icon: 'speed', id: 'tab-a', panel: 'panel-a', name: 'demo_a' },
  { key: 'b', label: '보유대수', pending: '적용 전 편집 있음' },
  { key: 'c', label: '효율' },
]
function Demo() {
  const [value, setValue] = useState('a')
  return <Tabs label="견본" items={ITEMS} value={value} onChange={setValue} name="demo" testId="demo-id" />
}

describe('공용 탭 줄', () => {
  it('줄 이름 · 고른 탭 · 몸 · 점의 말을 단다', () => {
    const { getByRole, getAllByRole } = render(<Demo />)
    const list = getByRole('tablist', { name: '견본' })
    expect([list.className, list.dataset.key, list.dataset.testid]).toEqual(['kit-tabs', 'demo', 'demo-id'])
    const tabs = getAllByRole('tab')
    expect(tabs.map((tab) => [tab.getAttribute('aria-selected'), tab.tabIndex])).toEqual([
      ['true', 0],
      ['false', -1],
      ['false', -1],
    ])
    expect([tabs[0]?.id, tabs[0]?.getAttribute('aria-controls'), tabs[0]?.dataset.key]).toEqual(['tab-a', 'panel-a', 'demo_a'])
    expect(tabs.map((tab) => tab.querySelector('.kit-tab-dot')?.getAttribute('aria-label') ?? null)).toEqual([null, '적용 전 편집 있음', null])
    // 알림 「그 화면으로」 는 탭 글로 탭을 찾는다 — 점의 말이 글에 섞이지 않는다.
    expect(tabs[1]?.textContent).toBe('보유대수')
  })

  it('붙박은 줄은 표지를 달고 바탕을 깐다 — 줄 요소를 재는 쪽에 넘긴다', () => {
    let held: HTMLDivElement | null = null
    render(
      <Tabs
        label="견본"
        items={ITEMS}
        value="a"
        onChange={() => undefined}
        sticky
        listRef={(element) => {
          held = element
        }}
      />,
    )
    const list = held as HTMLDivElement | null
    expect([list?.getAttribute('role'), list?.parentElement?.className, list?.parentElement?.hasAttribute('data-sticky')]).toEqual(['tablist', 'kit-tabs-row', true])
    expect(CSS).toMatch(/\.kit-tabs-row\[data-sticky\] \{[^}]*position: sticky;[^}]*background: var\(--t-layer-1\);/)
  })

  it('← → 는 끝에서 돌고 Home · End 는 양 끝으로 간다 — 초점이 고른 탭을 따라간다', () => {
    const { getAllByRole } = render(<Demo />)
    const at = () => getAllByRole('tab').findIndex((tab) => tab === document.activeElement && tab.getAttribute('aria-selected') === 'true')
    getAllByRole('tab')[0]?.focus()
    const walked = ['ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowLeft', 'Home', 'End'].map((key) => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key })
      return at()
    })
    expect(walked).toEqual([1, 2, 0, 2, 0, 2])
  })

  it('잇달아 옮기면 지나간 탭은 알리지 않고 멈춘 뒤 마지막 탭만 한 번 알린다 — 탭마다 다시 받거나 셈하지 않게', () => {
    vi.useFakeTimers()
    const pick = vi.fn<(key: string) => void>()
    const { getAllByRole } = render(<Tabs label="견본" items={ITEMS} value="a" onChange={pick} />)
    const tabs = getAllByRole('tab')
    act(() => tabs[0]?.focus())
    for (const at of [0, 1]) fireEvent.keyDown(tabs[at] as HTMLElement, { key: 'ArrowRight' })
    expect([tabs.map((tab) => tab.getAttribute('aria-selected')), pick.mock.calls.length]).toEqual([['false', 'false', 'true'], 0])
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect(pick.mock.calls).toEqual([['c']])
    vi.useRealTimers()
  })

  describe('넘친 줄은 옆으로 밀려 고른 탭이 다 보이고, 탭이 더 있는 쪽을 말한다', () => {
    // 탭 폭 150 씩, 줄 폭은 시험이 정한다 — 줄이 밀린 만큼 탭이 왼쪽으로 간다.
    const size = { width: 200 }
    const watched: { fire: () => void; parts: Element[] }[] = []
    class FakeResizeObserver {
      private readonly own: { fire: () => void; parts: Element[] }
      constructor(callback: ResizeObserverCallback) {
        this.own = { fire: () => callback([], this as unknown as ResizeObserver), parts: [] }
        watched.push(this.own)
      }
      observe(part: Element) {
        this.own.parts.push(part)
      }
      unobserve() {}
      disconnect() {
        watched.splice(watched.indexOf(this.own), 1)
      }
    }
    const resize = (width: number) => {
      size.width = width
      act(() => watched.forEach((item) => item.fire()))
    }
    beforeEach(() => {
      size.width = 200
      watched.length = 0
      vi.stubGlobal('ResizeObserver', FakeResizeObserver)
      vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
        const list = this.closest('[role=tablist]') as HTMLElement | null
        if (!list || this === list) return new DOMRect(0, 0, size.width, 40)
        return size.width ? new DOMRect([...list.children].indexOf(this) * 150 - list.scrollLeft, 0, 150, 40) : new DOMRect()
      })
      vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => size.width)
      vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: HTMLElement) {
        return size.width ? this.children.length * 150 : 0
      })
    })
    afterEach(() => {
      vi.restoreAllMocks()
      vi.unstubAllGlobals()
    })
    const draw = (value: string, items: typeof ITEMS = ITEMS) => <Tabs label="견본" items={items} value={value} onChange={() => undefined} />

    const more = (list: HTMLElement) => list.parentElement?.dataset.more

    it('탭을 옮기면 이웃 탭이 비칠 폭을 남기고 밀린다', () => {
      size.width = 300
      const items = [...ITEMS, { key: 'd', label: '일수' }]
      const { getByRole, rerender } = render(draw('a', items))
      const list = getByRole('tablist')
      const walked = ['a', 'b', 'c', 'b', 'a'].map((value) => {
        rerender(draw(value, items))
        return list.scrollLeft
      })
      // 흐림 32 + 탭 안 여백 24 = 56 을 남긴다 — 오른쪽 끝 300 · 450, 왼쪽 앞 150.
      expect(walked).toEqual([0, 56, 206, 94, 0])
    })

    it('줄이 탭보다 조금만 넓으면 양쪽을 같은 폭으로 남긴다 — 거듭 재도 흔들리지 않는다', () => {
      const list = render(draw('b')).getByRole('tablist')
      expect(list.scrollLeft).toBe(125)
      resize(200)
      expect(list.scrollLeft).toBe(125)
    })

    it('탭이 더 있는 쪽 표지를 단다 — 다 보이면 없고, 사람이 밀거나 폭이 바뀌면 다시 본다', () => {
      size.width = 450
      const list = render(draw('a')).getByRole('tablist')
      expect(more(list)).toBeUndefined()
      resize(300)
      expect(more(list)).toBe('end')
      const seen = [80, 150].map((left) => {
        list.scrollLeft = left
        fireEvent.scroll(list)
        return more(list)
      })
      expect(seen).toEqual(['both', 'start'])
      resize(450)
      expect(more(list)).toBeUndefined()
    })

    it('표지는 그쪽 가장자리를 흐리고 화살표를 단다 — 누름은 받지 않고, 줄 선은 흐리지 않는다', () => {
      const kit = JSON.parse(fs.readFileSync(here.replace('ui/kit/Tabs.test.tsx', 'tokens/kit/ix.json'), 'utf8')) as { base: Record<string, string> }
      expect([CSS.match(/--c-tab-fade: var\((--t-[\w-]+)\);/)?.[1], kit.base['--t-sp-7']]).toEqual(['--t-sp-7', `${EDGE_PX}px`])
      for (const side of ['start', 'end', 'both']) expect(CSS).toMatch(new RegExp(`\\.kit-tabs-row\\[data-more='${side}'\\] > \\.kit-tabs \\{\\s*mask-image: linear-gradient`))
      expect(CSS).toMatch(/\[data-more='start'\], \[data-more='both'\]\)::before,\s*\.kit-tabs-row:is\(\[data-more='end'\], \[data-more='both'\]\)::after \{[^}]*pointer-events: none;/)
    })

    it('줄 폭이 바뀌어도 다시 민다 — 좁아진 창, 폭 0 이던 닫힌 팝업이 열릴 때', () => {
      size.width = 0
      const list = render(draw('c')).getByRole('tablist')
      expect([list.scrollLeft, more(list)]).toEqual([0, undefined])
      resize(200)
      expect(list.scrollLeft).toBe(275)
      resize(190)
      expect(list.scrollLeft).toBe(280)
    })

    it('줄과 탭을 모두 지켜본다 — 탭이 늘거나 점이 서 탭 폭이 바뀌어도 다시 민다, 걷히면 놓는다', () => {
      const { getByRole, rerender, unmount } = render(draw('c', ITEMS.slice(0, 2)))
      const parts = () => watched.flatMap((item) => item.parts)
      expect(parts()).toEqual([getByRole('tablist'), ...getByRole('tablist').children])
      rerender(draw('c'))
      expect(parts()).toEqual([getByRole('tablist'), ...getByRole('tablist').children])
      expect(getByRole('tablist').scrollLeft).toBe(275)
      unmount()
      expect(watched).toEqual([])
    })

    it('글쇠로 초점이 간 탭도 다 보인다 — 마우스로 누르는 사이에는 밀리지 않는다', () => {
      const { getAllByRole, getByRole } = render(draw('a'))
      const tab = getAllByRole('tab')[2] as HTMLElement
      const shown = vi.spyOn(tab, 'matches').mockReturnValue(false)
      tab.focus()
      expect(getByRole('tablist').scrollLeft).toBe(0)
      tab.blur()
      shown.mockReturnValue(true)
      tab.focus()
      expect(shown).toHaveBeenCalledWith(':focus-visible')
      expect(getByRole('tablist').scrollLeft).toBe(275)
    })
  })

  it('밑줄은 줄 아래 선 위에 겹친다 — 둘 다 안쪽 그림자이고 탭이 칸 밖으로 넘치지 않는다(UI-PRF-03)', () => {
    const rule = (selector: string) => {
      const at = CSS.indexOf(`${selector} {`)
      return CSS.slice(at, CSS.indexOf('}', at))
    }
    expect(rule('.kit-tabs-row')).toContain('box-shadow: inset 0 calc(-1 * var(--t-border-w)) 0 var(--t-tab-box-border);')
    expect(rule(".kit-tab[aria-selected='true']")).toContain('box-shadow: inset 0 calc(-1 * var(--t-tab-underline-h)) 0 var(--t-tab-indicator);')
    expect(rule('.kit-tab')).toContain('height: var(--c-tab-h);')
    expect(CSS).not.toMatch(/margin-bottom|overflow-y|border-bottom/)
    // 초점 테두리는 2px 을 안쪽에(줄이 넘친 것을 자른다 — UI-ACC-05).
    expect(rule('.kit-tab:focus-visible')).toContain('outline: var(--t-border-w-strong) solid var(--t-focus);')
    expect(rule('.kit-tab:focus-visible')).toContain('outline-offset: calc(-1 * var(--t-border-w-strong));')
  })
})

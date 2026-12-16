// Purpose: 공용 탭 줄(규격 K7) — 줄에 한 번 닿고 ← → · Home · End 로 옮기며(끝에서 돎), 고른 탭 · 몸 · 적용 전 점을 말하고, 밑줄이 줄 아래 선 위에 겹친다(세로로 구를 몫 없음).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Tabs } from './Tabs.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')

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
    expect((held as HTMLDivElement | null)?.hasAttribute('data-sticky')).toBe(true)
    expect(fs.readFileSync(here.replace('Tabs.test.tsx', 'tabs.css'), 'utf8')).toMatch(/\.kit-tabs\[data-sticky\] \{[^}]*background: var\(--t-layer-1\);/)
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

  describe('넘친 줄은 옆으로 밀려 고른 탭이 다 보인다', () => {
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
      watched.forEach((item) => item.fire())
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
    })
    afterEach(() => {
      vi.restoreAllMocks()
      vi.unstubAllGlobals()
    })
    const draw = (value: string, items: typeof ITEMS = ITEMS) => <Tabs label="견본" items={items} value={value} onChange={() => undefined} />

    it('탭을 옮기면 다 보일 만큼만 밀린다 — 다 보이면 그대로', () => {
      const { getByRole, rerender } = render(draw('a'))
      const list = getByRole('tablist')
      const walked = ['a', 'b', 'c', 'b', 'a'].map((value) => {
        rerender(draw(value))
        return list.scrollLeft
      })
      expect(walked).toEqual([0, 100, 250, 150, 0])
    })

    it('줄 폭이 바뀌어도 다시 민다 — 좁아진 창, 폭 0 이던 닫힌 팝업이 열릴 때', () => {
      size.width = 0
      const list = render(draw('c')).getByRole('tablist')
      expect(list.scrollLeft).toBe(0)
      resize(200)
      expect(list.scrollLeft).toBe(250)
      resize(185)
      expect(list.scrollLeft).toBe(265)
    })

    it('줄과 탭을 모두 지켜본다 — 탭이 늘거나 점이 서 탭 폭이 바뀌어도 다시 민다, 걷히면 놓는다', () => {
      const { getByRole, rerender, unmount } = render(draw('c', ITEMS.slice(0, 2)))
      const parts = () => watched.flatMap((item) => item.parts)
      expect(parts()).toEqual([getByRole('tablist'), ...getByRole('tablist').children])
      rerender(draw('c'))
      expect(parts()).toEqual([getByRole('tablist'), ...getByRole('tablist').children])
      expect(getByRole('tablist').scrollLeft).toBe(250)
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
      expect(getByRole('tablist').scrollLeft).toBe(250)
    })
  })

  it('밑줄은 줄 아래 선 위에 겹친다 — 둘 다 안쪽 그림자이고 탭이 칸 밖으로 넘치지 않는다(UI-PRF-03)', () => {
    const css = fs.readFileSync(here.replace('Tabs.test.tsx', 'tabs.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    const rule = (selector: string) => {
      const at = css.indexOf(`${selector} {`)
      return css.slice(at, css.indexOf('}', at))
    }
    expect(rule('.kit-tabs')).toContain('box-shadow: inset 0 calc(-1 * var(--t-border-w)) 0 var(--t-tab-box-border);')
    expect(rule(".kit-tab[aria-selected='true']")).toContain('box-shadow: inset 0 calc(-1 * var(--t-tab-underline-h)) 0 var(--t-tab-indicator);')
    expect(rule('.kit-tab')).toContain('height: var(--c-tab-h);')
    expect(css).not.toMatch(/margin-bottom|overflow-y|border-bottom/)
    // 초점 테두리는 2px 을 안쪽에(줄이 넘친 것을 자른다 — UI-ACC-05).
    expect(rule('.kit-tab:focus-visible')).toContain('outline: var(--t-border-w-strong) solid var(--t-focus);')
    expect(rule('.kit-tab:focus-visible')).toContain('outline-offset: calc(-1 * var(--t-border-w-strong));')
  })
})

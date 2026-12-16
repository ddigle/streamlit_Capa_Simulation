// Purpose: 앱 탭 줄 넘침 표지 — 탭이 더 있는 쪽을 화면 안 탭 줄과 같은 흐림 · 화살표로 말하고(누름은 받지 않음), 굴리거나 폭이 바뀌면 다시 보며, 넘쳐 선 얇은 손잡이의 두께만큼 탭을 낮춰 둘이 겹치지 않는다. 글쇠로 초점이 간 탭은 흐림 밖에 선다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PAGE_TAB_START_SLACK_PX, PageTabs, type TabTexts, type TabView } from './PageTabs.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = (file: string) =>
  fs
    .readFileSync(`${here.slice(0, here.lastIndexOf('/shell/'))}/${file}`, 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/\s+/g, ' ')

const TEXTS: TabTexts = { nav: '열린 화면', close: '{label} 닫기', pin: '{label} 고정', limit: '', moved: '', wip: '', dirty: '', leave: '' }
const tabs = (count: number): TabView[] => Array.from({ length: count }, (_, index) => ({ key: `t${index}`, label: `화면 ${index}`, icon: null, pinned: false, implementing: false }))
const draw = (active: string, count = 4) => <PageTabs tabs={tabs(count)} active={active} texts={TEXTS} onGo={() => undefined} onClose={() => undefined} onPin={() => undefined} onMove={() => null} />

const WIDE = 150
const size = { width: 300 }
let watched: { run: () => void; parts: Element[] }[] = []

beforeEach(() => {
  size.width = 300
  watched = []
  class Watch {
    readonly held: { run: () => void; parts: Element[] }
    constructor(run: () => void) {
      this.held = { run, parts: [] }
      watched.push(this.held)
    }
    observe(part: Element) {
      this.held.parts.push(part)
    }
    disconnect() {
      watched = watched.filter((item) => item !== this.held)
    }
  }
  vi.stubGlobal('ResizeObserver', Watch)
  const at = (element: HTMLElement) => [...(element.parentElement?.children ?? [])].indexOf(element)
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => size.width)
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.children.length * WIDE
  })
  vi.spyOn(HTMLElement.prototype, 'offsetLeft', 'get').mockImplementation(function (this: HTMLElement) {
    return this.dataset['tab'] ? 10 + at(this) * WIDE : 10
  })
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(() => WIDE)
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const resize = (width: number) =>
  act(() => {
    size.width = width
    for (const item of watched) item.run()
  })

describe('앱 탭 줄 넘침 표지', () => {
  it('탭이 더 있는 쪽 표지를 단다 — 다 보이면 없고, 굴리거나 폭이 바뀌거나 탭이 늘면 다시 본다', () => {
    const view = render(draw('t0'))
    const strip = view.getByTestId('capa-shell-tabs')
    const list = view.getByRole('tablist')
    const more = () => strip.dataset['more']
    expect(more()).toBe('end')
    const seen = [80, 300].map((left) => {
      list.scrollLeft = left
      fireEvent.scroll(list)
      return more()
    })
    expect(seen).toEqual(['both', 'start'])
    resize(600)
    expect(more()).toBeUndefined()
    view.rerender(draw('t0', 5))
    expect(more()).toBe('end')
  })

  it('몇 px 만 넘치면 표지를 세우지 않아 첫 탭(HOME)이 흐려지지 않는다 — 탭이 가려질 만큼 넘치면 선다', () => {
    const view = render(draw('t0'))
    const strip = view.getByTestId('capa-shell-tabs')
    const list = view.getByRole('tablist')
    resize(4 * WIDE - 2)
    expect(strip.dataset['more']).toBeUndefined()
    list.scrollLeft = 2
    fireEvent.scroll(list)
    expect(strip.dataset['more']).toBeUndefined()
    resize(3 * WIDE)
    expect(strip.dataset['more']).toBe('end')
  })

  it('마지막 탭이 지금 탭이면 — 줄 끝까지 굴려 첫 탭 왼 여백만 가린 넘침(10px)에는 표지가 없고, 탭이 가려질 만큼(88px) 넘치면 선다', () => {
    // 브라우저처럼 굴린 위치는 0 ~ 넘친 폭 안이다(목록이 넓어지면 줄어든다).
    const held = new WeakMap<HTMLElement, number>()
    const clamp = (list: HTMLElement, value: number) => Math.max(0, Math.min(value, list.scrollWidth - list.clientWidth))
    Object.defineProperty(HTMLElement.prototype, 'scrollLeft', {
      configurable: true,
      get(this: HTMLElement) {
        return clamp(this, held.get(this) ?? 0)
      },
      set(this: HTMLElement, value: number) {
        held.set(this, clamp(this, value))
      },
    })
    try {
      const view = render(draw('t3'))
      const strip = view.getByTestId('capa-shell-tabs')
      const list = view.getByRole('tablist')
      resize(4 * WIDE - 10)
      expect([list.scrollLeft, strip.dataset['more']]).toEqual([10, undefined])
      expect(PAGE_TAB_START_SLACK_PX).toBeLessThan(5.5 * 14)
      resize(4 * WIDE - 88)
      expect([list.scrollLeft, strip.dataset['more']]).toEqual([88, 'start'])
    } finally {
      cleanup()
      Reflect.deleteProperty(HTMLElement.prototype, 'scrollLeft')
    }
  })

  it('목록 폭이 바뀌면 지금 탭까지 다시 굴리고, 탭 폭만 바뀌면 굴리지 않는다', () => {
    const view = render(draw('t0'))
    const list = view.getByRole('tablist')
    const [row, items] = watched
    expect([row?.parts, items?.parts]).toEqual([[list], [...list.children]])
    list.scrollLeft = 200
    act(() => items?.run())
    expect(list.scrollLeft).toBe(200)
    act(() => row?.run())
    expect(list.scrollLeft).toBe(0)
  })

  it('넘쳐 선 손잡이의 두께를 재어 탭 높이 · 표지 자리에 넘긴다 — 손잡이가 없으면 넘기지 않는다', () => {
    const thick = { px: 0 }
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(() => 35)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(() => 35 - thick.px)
    const strip = render(draw('t0')).getByTestId('capa-shell-tabs')
    expect(strip.style.getPropertyValue('--page-tab-bar')).toBe('')
    thick.px = 10
    resize(280)
    expect(strip.style.getPropertyValue('--page-tab-bar')).toBe('10px')
    const shell = css('styles/shell.css')
    expect(shell).toContain('--page-tab-in: min(2.25rem, calc(var(--shell-tabs-height) - 2 * var(--capa-bar-outline-width) - var(--page-tab-bar, 0px)));')
    expect(shell).toMatch(/\.capa-page-tab \{[^}]*height: var\(--page-tab-in\);/)
  })

  it('글쇠로 초점이 간 탭은 흐림 밖에 다 보인다 — 마우스로 누르는 사이에는 밀지 않는다', () => {
    const view = render(draw('t0'))
    const list = view.getByRole('tablist')
    const label = view.getAllByRole('tab')[2] as HTMLElement
    const shown = vi.spyOn(label, 'matches').mockReturnValue(false)
    label.focus()
    expect(list.scrollLeft).toBe(0)
    label.blur()
    shown.mockReturnValue(true)
    label.focus()
    expect(list.scrollLeft).toBe(182)
  })

  it('흐림 · 화살표는 화면 안 탭 줄과 같은 값이고, 흐림은 손잡이 위까지만 — 얇은 손잡이는 그대로 보인다', () => {
    const shell = css('styles/shell.css')
    const kit = css('ui/kit/tabs.css').replaceAll('var(--c-tab-fade)', 'var(--t-sp-7)').replaceAll('var(--c-tab-mark)', 'var(--t-sp-3)')
    for (const side of ['start', 'end', 'both']) {
      const fade = new RegExp(`\\.kit-tabs-row\\[data-more='${side}'\\] > \\.kit-tabs \\{ mask-image: (linear-gradient\\(.*?\\)); \\}`).exec(kit)?.[1]
      expect(fade).toBeTruthy()
      expect(shell).toContain(`.capa-page-tabs[data-more='${side}'] { --page-tab-fade: ${fade}; }`)
    }
    expect(shell).toContain('mask: var(--page-tab-fade) 0 0 / 100% calc(100% - var(--page-tab-bar, 0px)) no-repeat, linear-gradient(black, black) 0 100% / 100% var(--page-tab-bar, 0px) no-repeat;')
    const mark = (text: string, row: string) => new RegExp(`\\${row}:is\\(\\[data-more='end'\\], \\[data-more='both'\\]\\)::after \\{ (.*?) \\}`).exec(text)?.[1]?.replace(/ (?:top|bottom): [^;]+;/, '')
    expect(mark(shell, '.capa-page-tabs')).toBe(mark(kit, '.kit-tabs-row'))
    expect(mark(shell, '.capa-page-tabs')).toContain('pointer-events: none;')
    for (const end of ['::before', '::after']) {
      const rule = (text: string, row: string) => text.split(` ${row}${end} { `)[1]?.split(' }')[0]
      expect(rule(shell, '.capa-page-tabs')).toBe(rule(kit, '.kit-tabs-row'))
    }
  })
})

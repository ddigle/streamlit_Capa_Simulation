// Purpose: 시험 — 공용 구획 차례 레일(ui/SectionRail — D3-Q4 가 · MA-RAIL 나 · UI-NAV-05 가칭 · UI-LAY-09 · UI-PRF-04): 본문 오른쪽 차례(줄마다 이름 · 점 · 값), 지금 보는 구획 짚음(aria-current — 끝까지 굴리면 마지막 구획), 누르면 그 구획 머리로(움직임 줄이기면 곧바로 · 붙는 머리는 붙지 않는 짝을 재 붙는 선에), 처음엔 접힌 채이고 펴고 접은 뜻은 이 브라우저에 기억, 좁은 창 · 인쇄에서는 서지 않는다.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { currentIndex, landing, RailFrame, readRailFolded, type RailItem } from './SectionRail.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/sectionRail.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function rule(selector: string, text = CSS): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

// 차례 줄을 보는 시험은 편 차례에서 — 처음(기억 없음)은 접힌 채다(아래 「처음엔 접힌 채」 시험).
beforeEach(() => {
  for (const name of ['demo', 'sticky']) window.localStorage.setItem(`capa-rail-${name}-v1`, JSON.stringify({ folded: false }))
})

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.restoreAllMocks()
})

const ITEMS: RailItem[] = [
  { key: 'lob', label: '계획 · LOB 요약', target: '[data-key="lob"]', section: true },
  { key: 'a', label: 'DEMO 공정 A', target: '[data-key="a"]', dot: 'shortage', value: '−12일' },
  { key: 'b', label: 'DEMO 공정 B', target: '[data-key="b"]', dot: 'secure', value: '충족' },
]

function Page() {
  return (
    <div className="capa-screen">
      <RailFrame name="demo" title="공정 2" label="DEMO 차례" items={ITEMS}>
        <section data-key="lob">LOB</section>
        <section data-key="a">A</section>
        <section data-key="b">B</section>
      </RailFrame>
    </div>
  )
}

describe('구획 차례 레일', () => {
  it('지금 구획 — 창 위에서 문턱 안으로 들어온 마지막 구획, 아무것도 들지 않았으면 첫 구획', () => {
    expect(currentIndex([0, 600, 1200], 48)).toBe(0)
    expect(currentIndex([-700, -100, 500], 48)).toBe(1)
    expect(currentIndex([-1300, -700, 30], 48)).toBe(2)
    expect(currentIndex([null, 300, 900], 48)).toBe(1)
    expect(currentIndex([], 48)).toBe(-1)
    // 끝까지 굴렸으면 머리가 문턱에 닿지 못하는 끝 구획(짧은 마지막 카드)도 마지막 구획을 짚는다.
    expect(currentIndex([-2000, 200, 500], 48, true)).toBe(2)
    expect(currentIndex([-2000, 200, null], 48, true)).toBe(1)
  })

  it('줄을 눌러 데려가는 동안 · 데려간 뒤에는 누른 줄을 짚고(굴림이 멎은 뒤 사람이 다시 굴리면 다시 잰다)', () => {
    vi.useFakeTimers()
    const at: Record<string, number> = { lob: 20, a: 600, b: 1200 }
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const top = at[this.dataset.key ?? ''] ?? 0
      return { top, bottom: top + 10, left: 0, right: 0, width: 0, height: 10, x: 0, y: top, toJSON: () => ({}) }
    })
    Object.defineProperty(HTMLElement.prototype, 'scrollTo', { configurable: true, value: () => {} })
    const view = render(<Page />)
    const box = view.container.querySelector('.capa-screen') as HTMLElement
    const rows = () => [...view.container.querySelectorAll('.capa-rail-item')].map((row) => row.getAttribute('aria-current'))
    fireEvent.click(screen.getByRole('button', { name: /DEMO 공정 A/ }))
    // 데려가는 굴림 — 끝에 막혀 A 머리가 문턱에 닿지 못해도 A 를 짚는다.
    Object.assign(at, { lob: -500, a: 100, b: 400 })
    fireEvent.scroll(box)
    expect(rows()).toEqual([null, 'true', null])
    act(() => vi.advanceTimersByTime(400))
    expect(rows()).toEqual([null, 'true', null])
    // 굴림이 멎은 뒤 사람이 굴리면 다시 잰다.
    Object.assign(at, { lob: -900, a: -300, b: 30 })
    fireEvent.scroll(box)
    expect(rows()).toEqual([null, null, 'true'])
    vi.useRealTimers()
  })

  it('줄마다 이름 · 점 · 값(서버 글 그대로) — 첫 줄은 구획 머리 꼴, 지금 구획을 짚고 굴리면 따라간다', () => {
    const at: Record<string, number> = { lob: 20, a: 600, b: 1200 }
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const top = at[this.dataset.key ?? ''] ?? 0
      return { top, bottom: top + 10, left: 0, right: 0, width: 0, height: 10, x: 0, y: top, toJSON: () => ({}) }
    })
    const view = render(<Page />)
    const rail = screen.getByRole('navigation', { name: 'DEMO 차례' })
    expect(rail.querySelector('.capa-rail-title')?.textContent).toBe('공정 2')
    const rows = [...rail.querySelectorAll('.capa-rail-item')]
    expect(rows.map((row) => row.querySelector('.capa-rail-name')?.textContent)).toEqual(['계획 · LOB 요약', 'DEMO 공정 A', 'DEMO 공정 B'])
    expect(rows.map((row) => row.querySelector('.capa-rail-value')?.textContent ?? null)).toEqual([null, '−12일', '충족'])
    expect(rows.map((row) => row.querySelector('.capa-rail-dot')?.getAttribute('data-status') ?? null)).toEqual([null, 'shortage', 'secure'])
    expect(rows[0]?.hasAttribute('data-section')).toBe(true)
    expect(rows[0]?.getAttribute('aria-current')).toBe('true')
    expect(view.container.querySelector('.capa-rail-main')?.textContent).toBe('LOBAB')
    Object.assign(at, { lob: -900, a: -300, b: 300 })
    fireEvent.scroll(view.container.querySelector('.capa-screen') as HTMLElement)
    expect(rows.map((row) => row.getAttribute('aria-current'))).toEqual([null, 'true', null])
  })

  it('끝까지 굴리면 머리가 문턱에 닿지 못하는 짧은 마지막 구획을 짚는다 — 굴림 처리기가 끝을 잰다', () => {
    const at: Record<string, number> = { lob: -1300, a: -400, b: 300 }
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const top = at[this.dataset.key ?? ''] ?? 0
      return { top, bottom: top + 10, left: 0, right: 0, width: 0, height: 10, x: 0, y: top, toJSON: () => ({}) }
    })
    const view = render(<Page />)
    const box = view.container.querySelector('.capa-screen') as HTMLElement
    const rows = () => [...view.container.querySelectorAll('.capa-rail-item')].map((row) => row.getAttribute('aria-current'))
    const sizes = { scrollHeight: 2400, clientHeight: 800, scrollTop: 1000 }
    for (const [name, value] of Object.entries(sizes)) Object.defineProperty(box, name, { configurable: true, get: () => value })
    // 끝 앞(1000 + 800 < 2400) — 마지막 머리(300)는 문턱 48 밖이라 앞 구획.
    fireEvent.scroll(box)
    expect(rows()).toEqual([null, 'true', null])
    // 끝(1600 + 800 = 2400) — 머리는 그대로 문턱 밖이어도 마지막 구획.
    Object.defineProperty(box, 'scrollTop', { configurable: true, get: () => 1600 })
    fireEvent.scroll(box)
    expect(rows()).toEqual([null, null, 'true'])
  })

  it('머리가 붙는(sticky) 꼴이면 붙은 자리 대신 붙지 않는 짝을 재고, 붙는 선(그릇 위 안 여백 + 머리 top)에 놓으며 짚음 문턱도 그만큼 내린다', () => {
    // HOME 구획 제목 띠 꼴 — 띠는 붙어 늘 55(16 + 39)에 서 있고, 같은 높이의 월 칸 쪽 빈 칸(짝)만 굴림을 따라 움직인다.
    const at: Record<string, number> = { head: 20, 'band-a': 55, 'band-b': 55, 'spacer-a': 700, 'spacer-b': 1300 }
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const top = at[this.dataset.key ?? ''] ?? 0
      return { top, bottom: top + 10, left: 0, right: 0, width: 0, height: 10, x: 0, y: top, toJSON: () => ({}) }
    })
    const scrollTo = vi.fn<(options: ScrollToOptions) => void>()
    Object.defineProperty(HTMLElement.prototype, 'scrollTo', { configurable: true, value: scrollTo })
    vi.useFakeTimers()
    const items: RailItem[] = [
      { key: 'head', label: '머리', target: '[data-key="head"]', section: true },
      { key: 'a', label: '구획 A', target: '[data-key="band-a"]', anchor: '[data-key="spacer-a"]', section: true },
      { key: 'b', label: '구획 B', target: '[data-key="band-b"]', anchor: '[data-key="spacer-b"]', section: true },
    ]
    const sticky = { position: 'sticky', top: '39px' } as const
    const view = render(
      <div className="capa-screen" style={{ paddingTop: '16px' }}>
        <RailFrame name="sticky" title="구획 3" label="붙는 차례" items={items}>
          <section data-key="head">머리</section>
          <div data-key="band-a" style={sticky}>A</div>
          <div data-key="spacer-a" />
          <div data-key="band-b" style={sticky}>B</div>
          <div data-key="spacer-b" />
        </RailFrame>
      </div>,
    )
    const box = view.container.querySelector('.capa-screen') as HTMLElement
    expect(landing(box, view.container.querySelector('[data-key="band-a"]'))).toBe(55)
    expect(landing(box, view.container.querySelector('[data-key="head"]'))).toBe(8)
    const rows = () => [...view.container.querySelectorAll('.capa-rail-item')].map((row) => row.getAttribute('aria-current'))
    // 붙은 띠(55)는 문턱 48 안이지만 짝(700 · 1300)은 아직 멀다 — 첫 구획.
    expect(rows()).toEqual(['true', null, null])
    // B 를 누르면 짝(1300)이 붙는 선(55)에 오게 굴린다 — 붙은 띠 자리(55)로 재면 0 만큼만 굴러 제자리다.
    fireEvent.click(screen.getByRole('button', { name: /구획 B/ }))
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect(scrollTo.mock.calls[0]?.[0]).toMatchObject({ top: 1300 - 55 })
    // 데려가는 굴림이 멎은 뒤 — 붙는 머리 문턱은 붙는 선 + 40(= 95): 짝이 90 이면 A, 100 이면 아직 머리.
    act(() => vi.advanceTimersByTime(400))
    Object.assign(at, { 'spacer-a': 90, 'spacer-b': 690 })
    fireEvent.scroll(box)
    expect(rows()).toEqual([null, 'true', null])
    Object.assign(at, { 'spacer-a': 100, 'spacer-b': 700 })
    fireEvent.scroll(box)
    expect(rows()).toEqual(['true', null, null])
    vi.useRealTimers()
  })

  it('줄을 누르면 그 구획 머리가 본문 위로 — 움직임 줄이기면 곧바로', () => {
    const scrollTo = vi.fn<(options: ScrollToOptions) => void>()
    Object.defineProperty(HTMLElement.prototype, 'scrollTo', { configurable: true, value: scrollTo })
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query, addEventListener: () => {}, removeEventListener: () => {} }))
    render(<Page />)
    fireEvent.click(screen.getByRole('button', { name: /DEMO 공정 B/ }))
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect(scrollTo.mock.calls[0]?.[0]).toMatchObject({ behavior: 'auto' })
    vi.unstubAllGlobals()
  })

  it('접으면 이름 줄이 걷히고 펴기 단추 하나(28px) — 접힘은 이 브라우저에 남는다', () => {
    const view = render(<Page />)
    fireEvent.click(screen.getByRole('button', { name: '차례 접기' }))
    expect(view.container.querySelector('.capa-rail-frame')?.hasAttribute('data-rail-folded')).toBe(true)
    expect(view.container.querySelector('.capa-rail-item')).toBeNull()
    expect(readRailFolded('demo')).toBe(true)
    expect(rule('.capa-rail-frame[data-rail-folded] .capa-rail').flex).toBe('0 0 28px')
    cleanup()
    const again = render(<Page />)
    expect(again.container.querySelector('.capa-rail-frame')?.hasAttribute('data-rail-folded')).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: '차례 펼치기' }))
    expect(readRailFolded('demo')).toBe(false)
  })

  it('처음(기억 없음)에는 접힌 채(28px — 펴기 단추 하나) 서고, 펴면 그 뜻을 기억해 다음에도 편 채로 선다 · 깨진 값 · 막힌 저장소도 접힘', () => {
    window.localStorage.clear()
    expect(readRailFolded('demo')).toBe(true)
    const view = render(<Page />)
    expect(view.container.querySelector('.capa-rail-frame')?.hasAttribute('data-rail-folded')).toBe(true)
    expect(view.container.querySelector('.capa-rail-item')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '차례 펼치기' }))
    expect(readRailFolded('demo')).toBe(false)
    cleanup()
    const again = render(<Page />)
    expect(again.container.querySelector('.capa-rail-frame')?.hasAttribute('data-rail-folded')).toBe(false)
    expect(again.container.querySelectorAll('.capa-rail-item')).toHaveLength(3)
    window.localStorage.setItem('capa-rail-broken-v1', '{')
    expect(readRailFolded('broken')).toBe(true)
    vi.spyOn(window.localStorage, 'getItem').mockImplementation(() => {
      throw new Error('막힘')
    })
    expect(readRailFolded('demo')).toBe(true)
  })

  it('펼침 폭 152px · 창 위에 붙어 안에서만 굴림 · 좁은 창과 인쇄에서는 서지 않는다', () => {
    expect(rule('.capa-rail').flex).toBe('0 0 152px')
    expect(rule('.capa-rail').position).toBe('sticky')
    expect(rule('.capa-rail').top).toBe('0')
    expect(rule('.capa-rail')['overflow-y']).toBe('auto')
    expect(rule('.capa-rail')['overscroll-behavior']).toBe('contain')
    const narrow = /@media \(max-width: 960px\) \{([\s\S]*?\})\s*\}/.exec(CSS)?.[1] ?? ''
    expect(rule('.capa-rail', narrow).display).toBe('none')
    const print = /@media print \{([\s\S]*?\})\s*\}/.exec(CSS)?.[1] ?? ''
    expect(rule('.capa-rail', print).display).toBe('none')
  })

  it('차례 줄이 없으면 레일이 서지 않는다(본문만)', () => {
    const view = render(
      <RailFrame name="empty" title="구획 0" label="빈 차례" items={[]}>
        <p>본문</p>
      </RailFrame>,
    )
    expect(view.container.querySelector('nav')).toBeNull()
    expect(view.container.textContent).toBe('본문')
  })
})

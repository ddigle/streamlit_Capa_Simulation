// Purpose: 시험 — HOME 「생산계획 LOB」 그림 보기 고르기(확보 현황 · 과부족): 고르면 보는 조건 저장소가 바뀌어 질의 글 · 질의 키에 lob_chart=gap 이 실리고, 잠긴 판은 서버 값을 보이며 과부족을 잠그고, 칸은 초점이 서는 type=button 이다(Enter · Space 키 누름은 브라우저 기본 동작 — jsdom 은 키를 누름으로 바꾸지 않아 브라우저에서 본다).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { createHomeStore, HOME_TOGGLE_DEFAULTS } from '../../state/home.ts'
import { homeSearch, homeViewKey, summaryHref, type HomeView } from './api.ts'
import { LobChartSwitch, type LobChartBlock } from './LobChartSwitch.tsx'
import { slotsL1 } from './slotsL1.tsx'
import type { SlotContext } from './slots.tsx'
import type { BoardLayout, HomeMarks } from './types.ts'

const OPTIONS: LobChartBlock['options'] = [
  { value: 'cover', label: '확보 현황' },
  { value: 'gap', label: '과부족' },
]
const OPEN: LobChartBlock = { options: OPTIONS, value: 'cover', locked: false }
const BOX = { x: 0, y: 171, w: 200, h: 150 }
const SOURCE = { revision: 'r1', period: [202601, 202612] as [number, number] }
const VIEW: HomeView = { toggles: { ...HOME_TOGGLE_DEFAULTS }, basis: null, preset: null, include: null, seen: null, comparison: null, theme: 'light' }

afterEach(() => cleanup())

function buttons(container: HTMLElement): HTMLButtonElement[] {
  return [...container.querySelectorAll<HTMLButtonElement>('[data-key=home_lob_chart] button')]
}

describe('생산계획 LOB 보기 고르기', () => {
  it('두 칸(확보 현황 · 과부족)을 「생산계획 LOB」 행 아래 절반에 세우고 지금 보기를 누른 칸으로 보인다', () => {
    const store = createHomeStore()
    const view = render(<LobChartSwitch block={OPEN} box={BOX} store={store} />)
    const [cover, gap] = buttons(view.container)
    expect([cover?.textContent, gap?.textContent]).toEqual(['확보 현황', '과부족'])
    expect(cover?.getAttribute('aria-pressed')).toBe('true')
    expect(gap?.getAttribute('aria-pressed')).toBe('false')
    const holder = view.container.querySelector('.capa-home-lob-chart') as HTMLElement
    expect([holder.style.left, holder.style.top, holder.style.width, holder.style.height]).toEqual(['0px', '246px', '200px', '75px'])
  })

  it('고르면 저장소 값이 바뀌고 질의 글 · 질의 키에 lob_chart=gap 이 실린다(확보 현황은 질의 글 그대로)', () => {
    const store = createHomeStore()
    const view = render(<LobChartSwitch block={OPEN} box={BOX} store={store} />)
    const plain = homeSearch(SOURCE, { ...VIEW, lobChart: store.getState().lobChart })
    expect(new URLSearchParams(plain).has('lob_chart')).toBe(false)
    expect(plain).toBe(homeSearch(SOURCE, VIEW))
    const before = homeViewKey(SOURCE, { ...VIEW, lobChart: store.getState().lobChart })
    const gap = buttons(view.container)[1] as HTMLButtonElement
    gap.focus()
    expect(document.activeElement).toBe(gap)
    expect(gap.type).toBe('button')
    fireEvent.click(gap)
    expect(store.getState().lobChart).toBe('gap')
    expect(gap.getAttribute('aria-pressed')).toBe('true')
    const asked = new URLSearchParams(homeSearch(SOURCE, { ...VIEW, lobChart: store.getState().lobChart }))
    expect(asked.get('lob_chart')).toBe('gap')
    const after = homeViewKey(SOURCE, { ...VIEW, lobChart: store.getState().lobChart })
    expect(after).not.toEqual(before)
    expect(after.at(-1)).toBe('gap')
  })

  it('요약 엑셀 주소는 그림 보기를 싣지 않는다(보기를 바꿔도 지은 「요약 엑셀」 이 그대로)', () => {
    expect(summaryHref(SOURCE, { ...VIEW, lobChart: 'gap' })).toBe(summaryHref(SOURCE, { ...VIEW, lobChart: 'cover' }))
    expect(summaryHref(SOURCE, { ...VIEW, lobChart: 'gap' })).not.toContain('lob_chart')
  })

  it('리비전을 불러와도(resetForScenario) 보기는 남는다 — 보는 꼴이지 계산 조건이 아니다', () => {
    const store = createHomeStore()
    store.getState().setLobChart('gap')
    store.getState().resetForScenario()
    expect(store.getState().lobChart).toBe('gap')
  })

  it('잠긴 판은 서버 값(확보 현황)을 보이고 과부족을 잠근다', () => {
    const store = createHomeStore()
    store.getState().setLobChart('gap')
    const view = render(<LobChartSwitch block={{ ...OPEN, locked: true }} box={BOX} store={store} />)
    const [cover, gap] = buttons(view.container)
    expect(cover?.getAttribute('aria-pressed')).toBe('true')
    expect(cover?.disabled).toBe(false)
    expect(gap?.disabled).toBe(true)
  })

  it('짓개는 고르기 덩이와 LOB 행 자리(marks)가 있을 때만 라벨 칸 자리에 세운다', () => {
    const marks = { lob_label: BOX } as unknown as HomeMarks
    const context = (blocks: Record<string, unknown>): SlotContext => ({
      block: <T,>(name: string) => blocks[name] as T | undefined,
      layout: {} as BoardLayout,
      monthLabels: [],
      figures: {},
      home: createHomeStore(),
    })
    expect(slotsL1(context({ marks })).lobLabel).toBeUndefined()
    expect(slotsL1(context({ lob_chart: OPEN })).lobLabel).toBeUndefined()
    const view = render(<>{slotsL1(context({ marks, lob_chart: OPEN })).lobLabel}</>)
    expect(buttons(view.container)).toHaveLength(2)
  })
})

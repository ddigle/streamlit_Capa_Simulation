// Purpose: 시험 — HOME 계획 세부수량 거르기(개편 views-12): 이 탭 기억 · 리비전 불러오기에 풀림 · 질의 · 카드 두 줄(켜고 끄기 + 숫자 칸) · 잠김 · 빈 결과 한 줄.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { appStore } from '../../state/app.ts'
import { createHomeStore, HOME_TOGGLE_DEFAULTS, homeStore, PLAN_FILTER_DEFAULTS } from '../../state/home.ts'
import { homeSearch, homeViewKey } from './api.ts'
import { HomeBoard } from './HomeBoard.tsx'
import { HomeViewCard } from './HomeSidebar.tsx'
import type { BoardLayout, PlanFiltersBlock, ViewCard } from './types.ts'

const OPEN: PlanFiltersBlock = {
  changed: { key: 'changed', label: '바뀐 줄만', value: false, disabled: false, help: null },
  over: { key: 'over', label: '차이', unit: 'K 넘는 것만', value: false, k: 5, disabled: false, help: null },
}

function card(filters: PlanFiltersBlock): ViewCard {
  return {
    items: ['LOB 표시 조건'],
    label: 'LOB 표시 조건',
    icon: 'tune',
    chips: null,
    line_class: null,
    toggles: { items: [], filters, basis: { label: '제품별 비중 단위', options: ['Wafer'], value: 'Wafer' } },
  }
}

function mountCard(filters: PlanFiltersBlock) {
  const slot = document.createElement('div')
  document.body.appendChild(slot)
  render(createElement(CardSlotContext.Provider, { value: slot }, createElement(HomeViewCard, { card: card(filters), onCase: () => undefined })))
  return slot
}

beforeEach(() => {
  homeStore.setState({ filters: { ...PLAN_FILTER_DEFAULTS } })
})

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
})

describe('거르기 저장소', () => {
  it('켜고 끄기 · 문턱을 기억하고 리비전 불러오기(resetForScenario)에 풀린다', () => {
    const store = createHomeStore()
    store.getState().setFilter({ changed: true })
    store.getState().setFilter({ over: true, k: 12 })
    expect(store.getState().filters).toEqual({ changed: true, over: true, k: 12 })
    const held = store.getState().filters
    store.getState().setFilter({ k: 12 })
    expect(store.getState().filters).toBe(held)
    store.getState().resetForScenario()
    expect(store.getState().filters).toEqual(PLAN_FILTER_DEFAULTS)
  })

  it('불러오기 횟수가 늘면 풀리고 · 다른 화면을 다녀와도(저장소 그대로) 남는다', () => {
    homeStore.getState().setFilter({ changed: true })
    appStore.setState({ revision: 'r9' })
    expect(homeStore.getState().filters.changed).toBe(true)
    appStore.setState({ loads: appStore.getState().loads + 1 })
    expect(homeStore.getState().filters).toEqual(PLAN_FILTER_DEFAULTS)
  })
})

describe('거르기 질의', () => {
  const base = {
    toggles: { ...HOME_TOGGLE_DEFAULTS },
    basis: null,
    preset: null,
    include: null,
    seen: null,
    comparison: null,
    theme: 'light' as const,
  }
  it('켜고 끄기 둘은 늘 싣고 문턱은 「차이 n K」 를 켰을 때만 싣는다', () => {
    const off = new URLSearchParams(homeSearch({ revision: 'r1', period: null }, { ...base, filters: { changed: true, over: false, k: 7 } }))
    expect([off.get('changed'), off.get('over'), off.has('k')]).toEqual(['1', '0', false])
    const on = new URLSearchParams(homeSearch({ revision: 'r1', period: null }, { ...base, filters: { changed: false, over: true, k: 7 } }))
    expect([on.get('changed'), on.get('over'), on.get('k')]).toEqual(['0', '1', '7'])
  })
  it('끈 문턱만 고치면 질의 키가 같다(다시 받지 않음)', () => {
    const one = homeViewKey({ revision: 'r1', period: null }, { ...base, filters: { changed: false, over: false, k: 5 } })
    const two = homeViewKey({ revision: 'r1', period: null }, { ...base, filters: { changed: false, over: false, k: 9 } })
    expect(JSON.stringify(one)).toBe(JSON.stringify(two))
  })
})

describe('카드 두 줄', () => {
  it('「바뀐 줄만」 토글 · 「차이 [n] K 넘는 것만」 토글과 숫자 칸 — 숫자는 Enter(폼 보내기)에 걸린다', () => {
    const slot = mountCard(OPEN)
    const changed = slot.querySelector('[data-key=home_plan_changed_only] input') as HTMLInputElement
    fireEvent.click(changed)
    expect(homeStore.getState().filters.changed).toBe(true)
    const over = slot.querySelector('[data-key=home_plan_over] input') as HTMLInputElement
    fireEvent.click(over)
    expect(homeStore.getState().filters.over).toBe(true)
    const k = slot.querySelector('[data-key=home_plan_over_k]') as HTMLInputElement
    expect(k.value).toBe('5')
    fireEvent.change(k, { target: { value: '12' } })
    expect(homeStore.getState().filters.k).toBe(5)
    fireEvent.submit(slot.querySelector('form[data-key=home_plan_over_row]') as HTMLFormElement)
    expect(homeStore.getState().filters.k).toBe(12)
    expect(slot.querySelector('[data-key=home_plan_over_row]')?.textContent).toContain('K 넘는 것만')
  })

  it('틀린 숫자는 걸지 않고 걸린 값으로 돌아간다', () => {
    const slot = mountCard(OPEN)
    const k = slot.querySelector('[data-key=home_plan_over_k]') as HTMLInputElement
    fireEvent.change(k, { target: { value: '-3' } })
    fireEvent.blur(k)
    expect(homeStore.getState().filters.k).toBe(5)
    expect(k.value).toBe('5')
  })

  it('비교 시나리오가 없으면 두 줄이 잠긴다', () => {
    const help = '비교 시나리오를 먼저 고르세요.'
    const slot = mountCard({
      changed: { ...OPEN.changed, disabled: true, help },
      over: { ...OPEN.over, disabled: true, help },
    })
    expect((slot.querySelector('[data-key=home_plan_changed_only] input') as HTMLInputElement).disabled).toBe(true)
    expect((slot.querySelector('[data-key=home_plan_over] input') as HTMLInputElement).disabled).toBe(true)
    expect((slot.querySelector('[data-key=home_plan_over_k]') as HTMLInputElement).disabled).toBe(true)
  })
})

describe('빈 결과 한 줄', () => {
  it('거른 결과가 비면 계획 세부수량 라벨 칸 머리 아래 빈 줄 자리에 한 줄이 선다', () => {
    const layout: BoardLayout = {
      label_width: 260,
      month_width: 100,
      title_band: 58,
      title_line: 24,
      scrollbar: 10,
      panel_gap: 16,
      section_gap: 24,
      title_sheet_gap: 10,
      scroll_threshold: 12,
    }
    const view = render(
      <HomeBoard
        layout={layout}
        sections={{ lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }}
        monthLabels={['26.01']}
        leadingPast={0}
        figures={{}}
        toggles={{}}
        sheet={null}
        planEmpty={{ items: ['조건에 맞는 줄이 없습니다.'], top: 38, height: 37 }}
      />,
    )
    const line = view.container.querySelector('[data-key=home_plan_detail_empty]') as HTMLElement
    expect(line.textContent).toBe('조건에 맞는 줄이 없습니다.')
    expect(line.style.top).toBe('38px')
    expect(line.style.height).toBe('37px')
  })
})

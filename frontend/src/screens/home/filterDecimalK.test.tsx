// Purpose: 시험 — HOME 「차이 n K 넘는 것만」 문턱 칸에 소수(예 2.5)를 치고 Enter(폼 보내기)를 눌러도 칸을 떠날 때처럼 걸리는지(views-12 — 브라우저 step 검증이 막지 않음).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { homeStore, PLAN_FILTER_DEFAULTS } from '../../state/home.ts'
import { HomeViewCard } from './HomeSidebar.tsx'
import type { PlanFiltersBlock, ViewCard } from './types.ts'

const OPEN: PlanFiltersBlock = {
  changed: { key: 'changed', label: '바뀐 줄만', value: false, disabled: false, help: null },
  over: { key: 'over', label: '차이', unit: 'K 넘는 것만', value: false, k: 5, disabled: false, help: null },
}

function mountCard(): HTMLElement {
  const card: ViewCard = {
    items: ['LOB 표시 조건'],
    label: 'LOB 표시 조건',
    icon: 'tune',
    chips: null,
    line_class: null,
    toggles: { items: [], filters: OPEN, basis: { label: '제품별 비중 단위', options: ['Wafer'], value: 'Wafer' } },
  }
  const slot = document.createElement('div')
  document.body.appendChild(slot)
  render(createElement(CardSlotContext.Provider, { value: slot }, createElement(HomeViewCard, { card, onCase: () => undefined })))
  return slot
}

beforeEach(() => {
  homeStore.setState({ filters: { ...PLAN_FILTER_DEFAULTS } })
})

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
})

describe('문턱 칸 소수 — Enter 와 떠남이 같은 길', () => {
  it('2.5 를 치고 Enter(requestSubmit — 브라우저 검증을 거치는 보내기)면 2.5 가 걸린다', () => {
    const slot = mountCard()
    const form = slot.querySelector('form[data-key=home_plan_over_row]') as HTMLFormElement
    const k = slot.querySelector('[data-key=home_plan_over_k]') as HTMLInputElement
    fireEvent.change(k, { target: { value: '2.5' } })
    form.requestSubmit()
    expect(homeStore.getState().filters.k).toBe(2.5)
  })

  it('떠남(blur)도 같은 값 — 음수는 지금처럼 걸지 않음', () => {
    const slot = mountCard()
    const k = slot.querySelector('[data-key=home_plan_over_k]') as HTMLInputElement
    fireEvent.change(k, { target: { value: '7.25' } })
    fireEvent.blur(k)
    expect(homeStore.getState().filters.k).toBe(7.25)
    const form = slot.querySelector('form[data-key=home_plan_over_row]') as HTMLFormElement
    fireEvent.change(k, { target: { value: '-1.5' } })
    form.requestSubmit()
    expect(homeStore.getState().filters.k).toBe(7.25)
  })
})

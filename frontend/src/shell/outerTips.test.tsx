// Purpose: 바깥 틀 풍선 꼴 — 지금 앱 자리마다 브라우저 title 인지 앱 풍선인지(조회 조건 값 칸 · 화면 탭 고정 · 닫기 · Alarm · Guide 닫기).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { ConditionRow } from '../api/types.ts'
import { ConditionPanel, overflowTitle } from './Sidebar.tsx'

afterEach(cleanup)

function row(patch: Partial<ConditionRow>): ConditionRow {
  return { slug: 'scenario', name: '시나리오', status: null, value: '26년 11월 정기 Capa 검토 · r3', pending: false, ...patch }
}

describe('조회 조건 값 칸 풍선(지금 condition_field st.button)', () => {
  it('help 가 없으면 title 을 늘 달지 않고, 말줄임일 때만 전체 글(지금 Streamlit addTitleTooltip)', () => {
    const view = render(<ConditionPanel conditions={{ items: [], rows: [row({})], selected: [202601, 202812] }} />)
    const button = view.container.querySelector<HTMLButtonElement>('[data-key=sidebar_scenario_field]') as HTMLButtonElement
    expect(button.getAttribute('title')).toBeNull()
    const text = button.querySelector('.capa-condition-value') as HTMLElement
    Object.defineProperty(text, 'scrollWidth', { configurable: true, value: 240 })
    Object.defineProperty(text, 'clientWidth', { configurable: true, value: 180 })
    overflowTitle(button, '26년 11월 정기 Capa 검토 · r3')
    expect(button.getAttribute('title')).toBe('26년 11월 정기 Capa 검토 · r3')
    Object.defineProperty(text, 'scrollWidth', { configurable: true, value: 180 })
    fireEvent.pointerEnter(button)
    expect(button.getAttribute('title')).toBeNull()
  })

  it('help 가 있으면 브라우저 title 이 아니라 앱 풍선(지금 Streamlit 풍선) — 감싼 칸이 값 칸 폭', () => {
    const view = render(
      <ConditionPanel conditions={{ items: [], rows: [row({ slug: 'process', value: 'Mold 외 2개', help: 'Mold · Saw · Wire Bond' })], selected: [202601, 202812] }} />,
    )
    const button = view.container.querySelector<HTMLButtonElement>('[data-key=sidebar_process_field]') as HTMLButtonElement
    expect(button.getAttribute('title')).toBeNull()
    const wrap = button.parentElement as HTMLElement
    expect(wrap.className).toBe('capa-condition-tip')
    expect(wrap.getAttribute('data-stretch')).toBe('true')
    expect(wrap.querySelector('[role=tooltip]')?.textContent).toBe('Mold · Saw · Wire Bond')
  })
})

// Purpose: 시험 — 판정 글자 부품(VerdictMark)이 KPI 칸이 그리던 판정 글자와 DOM 까지 같다(KpiCard 는 부르기만 — 겉 바뀜 0), 네모만 판정 색.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { KpiCard } from './KpiCard.tsx'
import { VerdictMark } from './VerdictMark.tsx'

afterEach(cleanup)

// 떼기 전 KpiCard 가 그리던 판정 글자 그대로.
const BEFORE = '<span class="capa-metric-verdict" data-verdict="shortage"><span class="capa-metric-verdict-mark" aria-hidden="true">■</span>부족</span>'

describe('판정 글자 부품', () => {
  it('VerdictMark 는 KPI 칸 판정 글자와 같은 DOM', () => {
    expect(render(<VerdictMark tone="shortage" text="부족" />).container.innerHTML).toBe(BEFORE)
  })

  it('KpiCard 판정 줄은 떼기 전 DOM 그대로', () => {
    const view = render(<KpiCard item={{ label: '최저 확보율', value: '93.8%', tone: 'critical', verdict: { text: '부족', tone: 'shortage' } }} dataKey="kpi_0" />)
    const row = view.container.querySelector('[data-verdict-row]') as HTMLElement
    expect(row.innerHTML).toBe(`<span class="capa-metric-number">93.8%</span>${BEFORE}`)
  })
})

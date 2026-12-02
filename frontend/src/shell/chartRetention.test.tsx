// Purpose: 그림 예산 시험 — 그린 그림을 든 채 숨은 화면은 최근 CHART_KEEP 개만 그림까지 살고, 그 밖은 그림만 걷히며 화면 상태는 남는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { CHART_KEEP, chartReleases, chartRetention, holdsCharts, released } from './chartRetention.ts'
import { ScreenHost } from './ScreenHost.tsx'

const releases: string[] = []

/** 그린 그림 하나를 든 화면(PlotlyFigure 대역 — 칸에 걷기 함수를 단다) + 누름 수(화면 상태). */
function ChartScreen(props: { name: string }) {
  const [count, setCount] = useState(0)
  const plot = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const root = plot.current
    if (root) chartReleases.set(root, () => (releases.push(props.name), true))
  }, [props.name])
  return (
    <div>
      <button type="button" onClick={() => setCount((value) => value + 1)}>
        {props.name}:{count}
      </button>
      <figure className="capa-chart" data-state="drawn">
        <div ref={plot} className="capa-chart-plot" />
      </figure>
    </div>
  )
}

const client = new QueryClient()
const KEYS = ['a', 'b', 'c', 'd', 'e']

function Tabs(props: { active: string; light?: string }) {
  const keys: ReactNode[] = KEYS.map((key) => (
    <ScreenHost key={key} tabKey={key} label={key} active={props.active === key}>
      <ChartScreen name={key} />
    </ScreenHost>
  ))
  return (
    <QueryClientProvider client={client}>
      {keys}
      <ScreenHost tabKey="light" label="light" active={props.active === 'light'}>
        <p>그림 없음</p>
      </ScreenHost>
    </QueryClientProvider>
  )
}

afterEach(() => {
  releases.length = 0
  act(() => chartRetention.setState({ hidden: [] }))
})

describe('그림 예산', () => {
  it('최근 숨긴 차례가 예산 밖일 때만 걷는다', () => {
    expect(CHART_KEEP).toBe(3)
    expect(released(['d', 'c', 'b', 'a'], 'a')).toBe(true)
    expect(released(['d', 'c', 'b', 'a'], 'b')).toBe(false)
    expect(released(['d'], 'z')).toBe(false)
  })

  it('다섯 그림 화면을 차례로 보면 가장 오래 숨은 하나만 그림이 걷히고, 화면 상태는 남는다', () => {
    const view = render(<Tabs active="a" />)
    fireEvent.click(screen.getByText('a:0'))
    for (const key of ['b', 'c', 'd', 'e']) view.rerender(<Tabs active={key} />)
    // 숨은 그림 화면은 a · b · c · d 넷 — 가장 오래 숨은 a 만 걷힌다.
    expect(chartRetention.getState().hidden).toEqual(['d', 'c', 'b', 'a'])
    expect(releases).toEqual(['a'])
    // 그림 없는 화면은 줄에 서지 않는다.
    view.rerender(<Tabs active="light" />)
    expect(chartRetention.getState().hidden).toEqual(['e', 'd', 'c', 'b', 'a'])
    expect(releases).toEqual(['a', 'b'])
    // 걷힌 화면으로 돌아오면 줄에서 빠지고 화면 상태(누름 수)는 그대로다.
    view.rerender(<Tabs active="a" />)
    expect(screen.getByText('a:1')).toBeTruthy()
    expect(chartRetention.getState().hidden).toEqual(['e', 'd', 'c', 'b'])
  })

  it('그리는 사이에 숨어 「그림 됨」 표지가 없어도 엔진이 그린 판이 있으면 줄에 선다', () => {
    const section = document.createElement('section')
    section.innerHTML = '<figure class="capa-chart" data-state="waiting"><div class="capa-chart-plot"></div></figure>'
    expect(holdsCharts(section)).toBe(false)
    section.querySelector('.capa-chart-plot')?.insertAdjacentHTML('beforeend', '<svg class="main-svg"></svg>')
    expect(holdsCharts(section)).toBe(true)
  })

  it('탭을 닫으면(집이 내려가면) 줄에서 빠진다', () => {
    const view = render(<Tabs active="a" />)
    view.rerender(<Tabs active="b" />)
    expect(chartRetention.getState().hidden).toEqual(['a'])
    view.unmount()
    expect(chartRetention.getState().hidden).toEqual([])
  })
})

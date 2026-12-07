// Purpose: HOME 계산 단계 막대(개편 progress-stop (가)) — HOME 이 받는 동안 단계 창구를 거듭 물어 단계 글 · 퍼센트 막대를 세우고, 막대 동안 Stop 은 서지 않으며, 받기가 끝나면 걷힌다. 띠 위 끝없는 줄은 그 밖 읽기 몫.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { writeStore } from '../api/writeWatch.ts'
import { useHomeStages, STAGE_POLL_MS } from '../screens/home/stages.ts'
import { appStore } from '../state/app.ts'
import { HeaderBand } from './HeaderBand.tsx'
import { HomeProgress } from './HomeProgress.tsx'
import { RUN_DELAY_MS, RunStatus } from './RunStatus.tsx'

// 지금 HOME_LOADING_STAGES 다섯 — 그 단계에 든 때의 누적 퍼센트(서버 home_view.stages 가 주는 값).
const STAGES = [
  ['기준정보와 활성 시나리오를 확인하는 중', 0],
  ['Capa 를 계산하는 중', 5],
  ['B/N 순위를 집계하는 중', 25],
  ['차트를 그리는 중', 32],
  ['화면에 전달하는 중', 95],
] as const

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

function withClient(client: QueryClient) {
  return function Wrapper(props: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
  }
}

beforeEach(() => {
  vi.useFakeTimers()
  writeStore.setState({ pending: 0 })
  appStore.setState({ homeStage: null })
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  appStore.setState({ homeStage: null })
})

describe('HOME 계산 단계 막대', () => {
  it('HOME 이 받는 동안 단계 창구(같은 질의)를 거듭 물어 단계를 차례로 세우고, 받기가 끝나면 걷는다', async () => {
    let at = 0
    const asked: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        asked.push(url)
        const [label, percent] = STAGES[Math.min(at, STAGES.length - 1)] ?? STAGES[0]
        at += 1
        return envelope({ stage: { index: at - 1, label, percent } })
      }),
    )
    const view = renderHook(({ fetching }) => useHomeStages('?theme=light&edp=0', fetching), { initialProps: { fetching: true } })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(appStore.getState().homeStage).toEqual({ label: '기준정보와 활성 시나리오를 확인하는 중', percent: 0 })
    const seen: (number | undefined)[] = [appStore.getState().homeStage?.percent]
    for (let step = 1; step < STAGES.length; step += 1) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(STAGE_POLL_MS)
      })
      seen.push(appStore.getState().homeStage?.percent)
    }
    expect(seen).toEqual([0, 5, 25, 32, 95])
    expect(asked[0]).toBe('/api/v1/views/home/progress?theme=light&edp=0')
    view.rerender({ fetching: false })
    expect(appStore.getState().homeStage).toBeNull()
    const before = asked.length
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STAGE_POLL_MS * 3)
    })
    expect(asked).toHaveLength(before)
  })

  it('단계 창구가 막혀도 막대만 서지 않는다(화면 받기는 그대로)', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('no', { status: 500 })))
    renderHook(() => useHomeStages('', true))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STAGE_POLL_MS * 2)
    })
    expect(appStore.getState().homeStage).toBeNull()
  })

  it('막대는 HOME 에서만 단계 글 · 퍼센트로 선다(머리 띠 툴바 맨 앞 — 지금 막대 자리)', () => {
    act(() => appStore.getState().setHomeStage({ label: 'Capa 를 계산하는 중', percent: 5 }))
    const view = render(<HomeProgress active="home" />)
    const bar = view.getByTestId('capa-home-progress')
    expect(bar.querySelector('.capa-home-progress-text')?.textContent).toBe('Capa 를 계산하는 중 · 5%')
    const track = bar.querySelector('progress') as HTMLProgressElement
    expect([track.max, track.value]).toEqual([100, 5])
    view.rerender(<HomeProgress active="static_capa" />)
    expect(view.queryByTestId('capa-home-progress')).toBeNull()
    act(() => appStore.getState().setHomeStage(null))
    view.rerender(<HomeProgress active="home" />)
    expect(view.queryByTestId('capa-home-progress')).toBeNull()
  })

  it('막대가 선 동안 HOME 의 Stop(회차 표지)은 서지 않는다 — 쓰기가 돌아도 함께 서지 않음', () => {
    const client = new QueryClient()
    act(() => appStore.getState().setHomeStage({ label: '차트를 그리는 중', percent: 32 }))
    act(() => writeStore.setState({ pending: 1 }))
    const view = render(<RunStatus active="home" />, { wrapper: withClient(client) })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS * 2))
    expect(view.queryByTestId('capa-run-status')).toBeNull()
    // 막대가 걷히면 지금처럼(쓰기가 돌면 선다).
    act(() => appStore.getState().setHomeStage(null))
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS))
    expect(view.getByTestId('capa-run-status')).toBeTruthy()
  })

  it('띠 위 끝없는 줄은 그 밖 읽기 몫 — 막대가 선 동안의 HOME 값 받기는 세지 않는다', () => {
    const client = new QueryClient()
    const never = () => new Promise<unknown>(() => undefined)
    void client.prefetchQuery({ queryKey: ['home', 'view', 'r1'], queryFn: never })
    const band = () => (
      <HeaderBand lines={undefined} alarm={{ label: 'Alarm', aria: 'Alarm', unread: 0 }} theme="light" guide={false} onGuide={() => {}} onAlarm={() => {}} onTheme={() => {}} onSidebar={() => {}} />
    )
    const view = render(band(), { wrapper: withClient(client) })
    const line = () => view.container.querySelector('.capa-progress')?.hasAttribute('data-active')
    // 막대가 없으면 지금처럼 HOME 받기도 끝없는 줄.
    expect(line()).toBe(true)
    act(() => appStore.getState().setHomeStage({ label: 'Capa 를 계산하는 중', percent: 5 }))
    expect(line()).toBe(false)
    act(() => {
      void client.prefetchQuery({ queryKey: ['shell', 'status', 'r1'], queryFn: never })
    })
    act(() => vi.advanceTimersByTime(0))
    expect(line()).toBe(true)
  })
})

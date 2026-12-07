// Purpose: Stop 뒤 사이드바 표지(개편 progress-stop (가) ⑥) — 「Stop」 은 누른 때의 리비전 · 조회기간을 적고, 그 값 그대로인 동안 사이드바는 화면에 남은 앞 결과의 「✓ 적용」 기간 · 리비전 줄을 보이며, 새 줄이 오면 걷힌다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ConditionRow, Conditions } from '../api/types.ts'
import { writeStore } from '../api/writeWatch.ts'
import { appStore } from '../state/app.ts'
import { RUN_DELAY_MS, RunStatus } from './RunStatus.tsx'
import { shownConditions, type NotedConditions } from './shownConditions.ts'

const DECL = { reads_scenario: true, reads_period: true }

function conditions(revision: string, period: string, mark: string): Conditions {
  const rows = [
    { slug: 'scenario', label: '시나리오', value: `DEMO 계획 · ${revision}` },
    { slug: 'period', label: '조회기간', value: period, status: { text: mark } },
  ] as unknown as ConditionRow[]
  return { items: [], rows, selected: [0, 0] } as unknown as Conditions
}

// 화면이 앞 계산(r3 · 26.01–28.12)으로 알린 줄, 껍데기 상태는 새 값(r4 · 26.03–28.12).
const NOTED: NotedConditions = { conditions: conditions('r3', '26.01–28.12', '✓ 적용'), revision: 'r3', period: [202601, 202812] }
const BASE = conditions('r4', '26.03–28.12', '선택')
const values = (shown: Conditions | undefined) => shown?.rows.map((row) => (row as unknown as { value: string }).value)

beforeEach(() => {
  vi.useFakeTimers()
  writeStore.setState({ pending: 0 })
  appStore.setState({ stopped: {}, screenConditions: {}, homeStage: null, revision: 'r4', period: [202603, 202812] })
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('Stop 뒤 사이드바 표지', () => {
  it('멈춘 화면은 앞 결과의 줄(시나리오 · 「✓ 적용」 기간)을 그대로 보이고, 멈추지 않았으면 지금처럼 새 값 줄', () => {
    expect(values(shownConditions(NOTED, BASE, DECL, 'r4', [202603, 202812]))).toEqual(['DEMO 계획 · r4', '26.03–28.12'])
    const stopped = shownConditions(NOTED, BASE, DECL, 'r4', [202603, 202812], null, undefined, null, undefined, true)
    expect(values(stopped)).toEqual(['DEMO 계획 · r3', '26.01–28.12'])
    const periodRow = stopped?.rows[1] as unknown as { status?: { text: string } } | undefined
    expect(periodRow?.status?.text).toBe('✓ 적용')
    // 다시 읽는 동안은 지금처럼(시나리오 · 조회기간은 새 값).
    const reading = shownConditions(NOTED, BASE, DECL, 'r4', [202603, 202812], null, undefined, 'keep', undefined, true)
    expect(values(reading)).toEqual(['DEMO 계획 · r4', '26.03–28.12'])
    // 화면이 지금 값으로 알린 줄이 있으면 그것(멈춤 표지와 무관).
    const fresh: NotedConditions = { conditions: conditions('r4', '26.03–28.12', '✓ 적용'), revision: 'r4', period: [202603, 202812] }
    expect(values(shownConditions(fresh, BASE, DECL, 'r4', [202603, 202812], null, undefined, null, undefined, true))).toEqual(['DEMO 계획 · r4', '26.03–28.12'])
  })

  it('「Stop」 은 그 화면에 누른 때의 리비전 · 조회기간을 적고, 그 화면이 지금 값으로 새 줄을 알리면 걷힌다', () => {
    const client = new QueryClient()
    void client.prefetchQuery({ queryKey: ['static_capa', 'view', 'r4'], queryFn: () => new Promise<unknown>(() => undefined) })
    const wrapper = (props: { children: ReactNode }) => <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
    const view = render(<RunStatus active="static_capa" />, { wrapper })
    act(() => vi.advanceTimersByTime(RUN_DELAY_MS))
    act(() => {
      fireEvent.click(view.getByRole('button', { name: 'Stop' }))
    })
    expect(appStore.getState().stopped.static_capa).toEqual({ revision: 'r4', period: [202603, 202812] })
    act(() => appStore.getState().noteConditions('static_capa', conditions('r4', '26.03–28.12', '✓ 적용')))
    expect(appStore.getState().stopped.static_capa).toBeUndefined()
  })
})

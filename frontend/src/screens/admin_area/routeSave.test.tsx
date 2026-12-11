// Purpose: 시험 — Admin 「부하 예외」 열린 판(C-DEP 의 개발자)에서 저장이 고른 공정 · 본 판을 보내고, 새 판을 다시 받을 때까지 단추가 잠기며, 답을 받지 못한 저장은 알림창에 쉬운 한 문장을 내는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { watchFetch } from '../../api/writeWatch.ts'
import { alertsStore } from '../../state/alerts.ts'
import { writeScreenValue } from '../../state/screenValues.ts'
import { SESSION } from '../../text/gen/session.ts'
import { RouteExceptionsTab } from './tabs.tsx'

const FORMULA = 'buffer_x_core_chip'

function blocks(seq: number, picked: string[]): Blocks {
  return {
    'admin_area/route_exceptions': {
      status: `부하 예외 · 판 ${seq}`,
      seq,
      lock: null,
      pick_help: '고른 공정의 부하를 이 산식으로 냅니다',
      save: '부하 예외 저장',
      save_help: '저장 풍선',
      formulas: [{ id: FORMULA, label: 'DEMO 산식', options: [{ value: 'DEMO-A', text: 'DEMO-A' }], picked }],
    },
  }
}

function mount(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(<QueryClientProvider client={client}>{node}</QueryClientProvider>)
  return { ...view, rerenderWith: (next: React.ReactNode) => view.rerender(<QueryClientProvider client={client}>{next}</QueryClientProvider>) }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  writeScreenValue('admin_area', 'route_exceptions.picks', null)
})

describe('부하 예외 열린 판', () => {
  it('저장은 고른 공정 · 본 판을 보내고, 새 판을 받을 때까지 단추가 잠긴다', async () => {
    const sent: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        sent.push(JSON.parse(String(init.body)))
        const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
        return new Response(JSON.stringify({ data: { saved: true, seq: 1, message: '부하 예외 판 1 저장' }, alerts: [], versions: {} }), { status: 200, headers })
      }),
    )
    const view = mount(<RouteExceptionsTab blocks={blocks(0, [])} />)
    const select = view.container.querySelector('select') as HTMLSelectElement
    ;(select.options[0] as HTMLOptionElement).selected = true
    fireEvent.change(select)
    const button = () => view.container.querySelector('[data-key="admin_route_exception_save"]') as HTMLButtonElement
    expect(button().disabled).toBe(false)
    await act(async () => {
      fireEvent.click(button())
    })
    expect(sent).toEqual([{ picks: { [FORMULA]: ['DEMO-A'] }, expected_seq: 0 }])
    expect(button().disabled).toBe(true)
    view.rerenderWith(<RouteExceptionsTab blocks={blocks(1, ['DEMO-A'])} />)
    expect(button().disabled).toBe(false)
  })

  it('답을 받지 못한 저장은 알림창(FL-04)에 쓰기 글을 내고 단추를 다시 켠다 — 세션 띠만 남지 않는다', async () => {
    alertsStore.setState({ rows: [], toasts: [] })
    vi.stubGlobal('fetch', watchFetch(vi.fn<typeof fetch>(async () => Promise.reject(new TypeError('Failed to fetch')))))
    const view = mount(<RouteExceptionsTab blocks={blocks(0, [])} />)
    const button = () => view.container.querySelector('[data-key="admin_route_exception_save"]') as HTMLButtonElement
    await act(async () => {
      fireEvent.click(button())
    })
    expect(alertsStore.getState().rows.map((row) => [row.code, row.full])).toEqual([['FL-04', SESSION.texts.lostWrite]])
    expect(button().disabled).toBe(false)
  })
})

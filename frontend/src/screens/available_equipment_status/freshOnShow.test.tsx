// Purpose: 시험 — 가용설비 숨은 탭 몫은 다시 보일 때 늘 한 번 다시 묻는다(avail-split (가)): 20초 뒤 돌아와도 · 숨은 동안은 묻지 않음 · 「볼 내용」 바꿈엔 다시 묻지 않음.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Source } from '../../api/queries.ts'
import { useEquipmentView, useGapView, type BundleTab, type ExploreQuery, type ViewData } from './api.ts'
import { useMainView, type MainAsk } from './MainUnits.tsx'

const SOURCE: Source = { revision: 'r-demo', period: [202601, 202612] }
const EXPLORE: ExploreQuery = { start: '2026-11-02', end: '2027-01-31', processes: [], filters: {} }

function answer(): Response {
  const data = { blocks: {}, meta: { today: '2026-11-02' } } as unknown as ViewData
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

let asked: string[] = []

beforeEach(() => {
  asked = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input), 'http://demo')
      const tab = url.searchParams.get('tab')
      const question = url.searchParams.get('question')
      if (url.pathname.endsWith('/main')) asked.push(`main:${question ?? ''}`)
      else if (url.pathname.endsWith('/gap')) asked.push(`gap:${url.searchParams.get('process') ?? ''}`)
      else asked.push(tab ?? '')
      return answer()
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

/** 화면 index 와 같은 꼴 — 바깥 탭 · 안쪽 탭(Main · 「Static 대비 일정」) · 「볼 내용」(Main 따로 창구) · gap 고른 공정. */
type Scene = { showing: BundleTab; ask: MainAsk | null; process: string }

function Probe(props: Scene) {
  const { showing, ask, process } = props
  useEquipmentView('master', SOURCE, EXPLORE, 'light', showing === 'master')
  useEquipmentView('summary', SOURCE, EXPLORE, 'light', showing === 'summary')
  useEquipmentView('gap', SOURCE, EXPLORE, 'light', showing === 'gap')
  useEquipmentView('preference', SOURCE, EXPLORE, 'light', showing === 'preference')
  useGapView(`?process=${process}`, showing === 'gap')
  const mainVisible = showing === 'summary'
  useMainView(SOURCE, EXPLORE, ask, 'light', mainVisible && ask !== null, mainVisible)
  return null
}

async function settle(): Promise<void> {
  for (let step = 0; step < 3; step += 1) {
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0))
    })
  }
}

function harness() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const mount = (scene: Scene) => (
    <QueryClientProvider client={client}>
      <Probe {...scene} />
    </QueryClientProvider>
  )
  return { client, mount }
}

const UNITS: MainAsk = { question: '호기 현황', view: '표', asOf: null }
const DOWN: MainAsk = { question: '비가동 호기', view: '표', asOf: null }

describe('숨은 탭 몫은 다시 보일 때 늘 한 번 다시 묻는다(avail-split (가))', () => {
  it('20초 뒤 돌아와도 다시 묻는다(30초 문턱 없음) — 앞 답을 든 채', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const { mount } = harness()
    const view = render(mount({ showing: 'summary', ask: null, process: 'A' }))
    await settle()
    view.rerender(mount({ showing: 'master', ask: null, process: 'A' }))
    await settle()
    expect(asked).toEqual(['summary', 'master'])
    vi.setSystemTime(Date.now() + 20_000)
    asked = []
    view.rerender(mount({ showing: 'summary', ask: null, process: 'A' }))
    await settle()
    expect(asked).toEqual(['summary'])
  })

  it('숨은 동안은 묻지 않는다 — 다시 보일 때 한 번만', async () => {
    const { mount } = harness()
    const view = render(mount({ showing: 'gap', ask: null, process: 'A' }))
    await settle()
    expect(asked.sort()).toEqual(['gap', 'gap:A'])
    asked = []
    view.rerender(mount({ showing: 'master', ask: null, process: 'A' }))
    await settle()
    view.rerender(mount({ showing: 'preference', ask: null, process: 'A' }))
    await settle()
    view.rerender(mount({ showing: 'master', ask: null, process: 'A' }))
    await settle()
    // 숨은 gap 몫 · gap 덩이는 그동안 한 번도 묻지 않는다(설비 마스터는 다시 보일 때 한 번).
    expect(asked).toEqual(['master', 'preference', 'master'])
    asked = []
    view.rerender(mount({ showing: 'gap', ask: null, process: 'A' }))
    await settle()
    expect(asked.sort()).toEqual(['gap', 'gap:A'])
    // 보이는 동안 다시 그려도 더 묻지 않는다.
    view.rerender(mount({ showing: 'gap', ask: null, process: 'A' }))
    await settle()
    expect(asked.sort()).toEqual(['gap', 'gap:A'])
  })

  it('「볼 내용」 바꿈엔 다시 묻지 않는다 — 묶음 몫은 그대로 · 볼 내용 결과는 그 볼 내용 몫(30초 안 왕복은 앞 답)', async () => {
    const { mount } = harness()
    const view = render(mount({ showing: 'summary', ask: UNITS, process: 'A' }))
    await settle()
    expect(asked.sort()).toEqual(['main:호기 현황', 'summary'])
    asked = []
    view.rerender(mount({ showing: 'summary', ask: DOWN, process: 'A' }))
    await settle()
    expect(asked).toEqual(['main:비가동 호기'])
    asked = []
    // 가용대수로(따로 창구가 쉼 — 탭은 보임) → 다시 호기 현황: 묶음 몫도 볼 내용 결과도 묻지 않는다.
    view.rerender(mount({ showing: 'summary', ask: null, process: 'A' }))
    await settle()
    view.rerender(mount({ showing: 'summary', ask: UNITS, process: 'A' }))
    await settle()
    expect(asked).toEqual([])
    // 탭을 다녀오면 묶음 몫과 그 볼 내용 결과를 한 번씩 다시 묻는다 — 앞서 본 다른 볼 내용 결과도 낡혀(돌아가면 다시 받음).
    view.rerender(mount({ showing: 'master', ask: UNITS, process: 'A' }))
    await settle()
    asked = []
    view.rerender(mount({ showing: 'summary', ask: UNITS, process: 'A' }))
    await settle()
    expect(asked.sort()).toEqual(['main:호기 현황', 'summary'])
    asked = []
    view.rerender(mount({ showing: 'summary', ask: DOWN, process: 'A' }))
    await settle()
    expect(asked).toEqual(['main:비가동 호기'])
  })

  it('「Static 대비 일정」 고른 값을 바꾸는 동안의 거동은 그대로 — 앞서 고른 값으로 30초 안에 돌아오면 묻지 않는다', async () => {
    const { mount } = harness()
    const view = render(mount({ showing: 'gap', ask: null, process: 'A' }))
    await settle()
    view.rerender(mount({ showing: 'gap', ask: null, process: 'B' }))
    await settle()
    asked = []
    view.rerender(mount({ showing: 'gap', ask: null, process: 'A' }))
    await settle()
    expect(asked).toEqual([])
  })
})

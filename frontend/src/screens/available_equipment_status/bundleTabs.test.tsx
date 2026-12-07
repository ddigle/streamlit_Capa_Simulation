// Purpose: 시험 — 가용설비 화면 값 묶음을 보는 탭 몫으로 나눠 묻는다(AE15 (가)): 탭마다 키 · 질의, 숨은 몫은 묻지 않고 마지막 답을 들며, 다시 보일 때 늘 한 번(avail-split (가)).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import { useEffect } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Source } from '../../api/queries.ts'
import { BUNDLE_TABS, bundleTab, SCREEN, useEquipmentView, viewKey, viewSearch, type BundleTab, type ExploreQuery, type ViewData } from './api.ts'

const SOURCE: Source = { revision: 'r-demo', period: [202601, 202612] }
const EXPLORE: ExploreQuery = { start: '2026-11-02', end: '2027-01-31', processes: ['DEMO_P1'], filters: { 공정구분: ['DEMO_A'] }, origin: 'HOME', asOf: '2026-12-01' }

function tabOf(url: string): string | null {
  return new URL(url, 'http://demo').searchParams.get('tab')
}

describe('묶음 몫 고르기 · 키 · 질의', () => {
  it('바깥 탭 · Summary 안쪽 탭 → 몫(Summary › 「Static 대비 일정」 은 머리 덩이만인 gap)', () => {
    expect(bundleTab('master', 'main')).toBe('master')
    expect(bundleTab('master', 'gap')).toBe('master')
    expect(bundleTab('summary', 'main')).toBe('summary')
    expect(bundleTab('summary', 'gap')).toBe('gap')
    expect(bundleTab('preference', 'gap')).toBe('preference')
  })

  it('키는 모두 [화면, view, …] 앞머리(저장 뒤 비움 · 쌍 옮김이 그대로 잡음) — 조회일 · 거름 · 테마는 Summary 몫 키에만', () => {
    const keys = BUNDLE_TABS.map((tab) => viewKey(tab, SOURCE, EXPLORE, 'dark'))
    expect(keys.map((key) => key.slice(0, 2))).toEqual(BUNDLE_TABS.map(() => [SCREEN, 'view']))
    expect(keys.map((key) => [key[2].tab, key[2].revision, key[2].period])).toEqual(BUNDLE_TABS.map((tab) => [tab, SOURCE.revision, SOURCE.period]))
    const plain = ['period', 'revision', 'tab']
    expect(Object.fromEntries(keys.map((key) => [key[2].tab, Object.keys(key[2]).sort()]))).toEqual({
      master: plain,
      summary: ['explore', 'period', 'revision', 'tab', 'theme'],
      gap: plain,
      preference: plain,
    })
    // 기준일 · 단계 전환 거름은 Main 따로 창구 몫 — 바꿔도 Summary 몫 키는 그대로.
    expect(viewKey('summary', SOURCE, { ...EXPLORE, asOf: '2027-01-01', stages: ['Qual'] }, 'light')).toEqual(viewKey('summary', SOURCE, EXPLORE, 'light'))
    // 조회일 · 거름 · 테마를 바꿔도 설비 마스터 · Preference 몫 키는 그대로(그 몫이 쓰지 않음).
    for (const tab of ['master', 'gap', 'preference'] as const) {
      expect(viewKey(tab, SOURCE, { ...EXPLORE, filters: {} }, 'light')).toEqual(viewKey(tab, SOURCE, EXPLORE, 'dark'))
    }
  })

  it('질의는 tab 을 싣고, 조회일 · 공정 · 거름 · 테마는 Summary 몫만 싣는다', () => {
    const summary = new URLSearchParams(viewSearch('summary', SOURCE, EXPLORE, 'dark'))
    expect(summary.get('tab')).toBe('summary')
    expect(summary.get('start')).toBe('2026-11-02')
    expect(summary.get('processes')).toBe('["DEMO_P1"]')
    expect(summary.get('porigin')).toBe('HOME')
    expect(summary.get('f.공정구분')).toBe('["DEMO_A"]')
    expect(summary.get('theme')).toBe('dark')
    for (const tab of ['master', 'gap', 'preference'] as const) {
      const params = new URLSearchParams(viewSearch(tab, SOURCE, EXPLORE, 'dark'))
      expect(params.get('tab')).toBe(tab)
      expect(params.get('from')).toBe('202601')
      expect([...params.keys()].sort()).toEqual(['from', 'source', 'tab', 'to'])
    }
  })
})

// ---------------------------------------------------------------- 보는 몫만 묻고 숨은 몫은 마지막 답을 든다
function envelope(tab: string | null, serial: number): Response {
  const data: ViewData = { blocks: { [`${SCREEN}/title`]: { items: [`${tab}#${serial}`] } }, meta: { today: '2026-11-02' } } as unknown as ViewData
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

let asked: string[] = []
let served = 0

beforeEach(() => {
  asked = []
  served = 0
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      const tab = tabOf(url)
      asked.push(tab ?? '')
      served += 1
      return envelope(tab, served)
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const seen: Partial<Record<BundleTab, string | undefined>> = {}

function report(values: Partial<Record<BundleTab, string | undefined>>): void {
  Object.assign(seen, values)
}

/** 화면 index 와 같은 꼴 — 몫마다 질의 하나, 보는 몫만 enabled. 몫마다 든 답(제목 덩이 글)을 그리기마다 적는다. */
function Probe(props: { showing: BundleTab }) {
  const views = {
    master: useEquipmentView('master', SOURCE, EXPLORE, 'light', props.showing === 'master'),
    summary: useEquipmentView('summary', SOURCE, EXPLORE, 'light', props.showing === 'summary'),
    gap: useEquipmentView('gap', SOURCE, EXPLORE, 'light', props.showing === 'gap'),
    preference: useEquipmentView('preference', SOURCE, EXPLORE, 'light', props.showing === 'preference'),
  }
  const titles = Object.fromEntries(BUNDLE_TABS.map((tab) => [tab, (views[tab].data?.blocks[`${SCREEN}/title`] as { items: string[] } | undefined)?.items[0]]))
  useEffect(() => report(titles))
  return null
}

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0))
  })
}

describe('보는 탭 몫만 묻는다', () => {
  it('설비 마스터 회차에는 Summary 몫을 묻지 않고, 돌아오면 한 번 다시 물으며, 숨은 몫은 마지막 답을 든다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <Probe showing="master" />
      </QueryClientProvider>,
    )
    await settle()
    expect(asked).toEqual(['master'])
    // Summary(Main) → 「Static 대비 일정」 → 설비 마스터(지금 앱 R23 시험의 차례).
    view.rerender(
      <QueryClientProvider client={client}>
        <Probe showing="summary" />
      </QueryClientProvider>,
    )
    await settle()
    view.rerender(
      <QueryClientProvider client={client}>
        <Probe showing="gap" />
      </QueryClientProvider>,
    )
    await settle()
    expect(asked).toEqual(['master', 'summary', 'gap'])
    asked = []
    view.rerender(
      <QueryClientProvider client={client}>
        <Probe showing="master" />
      </QueryClientProvider>,
    )
    await settle()
    // 30초 안이어도 다시 보인 몫은 한 번 다시 묻는다(avail-split (가)). 숨은 Summary · gap 몫은 받은 답 그대로(살려 둔 탭이 그 값으로 남음).
    expect(asked).toEqual(['master'])
    expect(seen.master).toBe('master#4')
    expect(seen.summary).toBe('summary#2')
    expect(seen.gap).toBe('gap#3')
    expect(seen.preference).toBeUndefined()
  })

  it('저장 뒤 비움(화면 키 앞머리)은 보이는 몫만 곧 다시 묻고, 숨은 몫은 다시 보일 때 한 번 묻는다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const mount = (showing: BundleTab) => (
      <QueryClientProvider client={client}>
        <Probe showing={showing} />
      </QueryClientProvider>
    )
    const view = render(mount('summary'))
    await settle()
    view.rerender(mount('preference'))
    await settle()
    view.rerender(mount('master'))
    await settle()
    expect(asked).toEqual(['summary', 'preference', 'master'])
    asked = []
    await act(async () => {
      await client.invalidateQueries({ queryKey: [SCREEN] })
    })
    await settle()
    expect(asked).toEqual(['master'])
    asked = []
    view.rerender(mount('summary'))
    await settle()
    expect(asked).toEqual(['summary'])
    view.rerender(mount('master'))
    await settle()
    view.rerender(mount('summary'))
    await settle()
    // 다시 받은 뒤 30초 안 왕복도 다시 보일 때마다 한 번 묻는다(avail-split (가)).
    expect(asked).toEqual(['summary', 'master', 'summary'])
    view.rerender(mount('preference'))
    await settle()
    expect(asked).toEqual(['summary', 'master', 'summary', 'preference'])
  })

  it('30초가 지나 다시 보이는 몫은 앞 답을 든 채 한 번 다시 묻는다', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
      const mount = (showing: BundleTab) => (
        <QueryClientProvider client={client}>
          <Probe showing={showing} />
        </QueryClientProvider>
      )
      const view = render(mount('summary'))
      await settle()
      view.rerender(mount('master'))
      await settle()
      expect(asked).toEqual(['summary', 'master'])
      vi.setSystemTime(Date.now() + 31_000)
      asked = []
      view.rerender(mount('summary'))
      expect(seen.summary).toBe('summary#1')
      await settle()
      expect(asked).toEqual(['summary'])
      expect(seen.summary).toBe('summary#3')
    } finally {
      vi.useRealTimers()
    }
  })
})

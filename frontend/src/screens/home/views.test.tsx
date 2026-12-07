// Purpose: 시험 — HOME 표 보기 「값 · 차이 · % 차이」(개편 views-11): 이 탭 기억 · 리비전 불러오기에 풀림 · 질의 · 제목 줄 안 단추 줄 · 잠김 · 비교 때문에 멈춘 화면의 단추 줄.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { createHomeStore, HOME_TOGGLE_DEFAULTS, homeStore, TABLE_VIEW_DEFAULTS, type TableView } from '../../state/home.ts'
import { homeSearch, homeViewKey } from './api.ts'
import { HomeBoard, ViewSwitch } from './HomeBoard.tsx'
import Home from './index.tsx'
import type { BoardLayout, Sections, TableViewsBlock } from './types.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const folder = here.slice(0, here.lastIndexOf('/'))

const OPTIONS: TableViewsBlock['options'] = [
  { value: 'value', label: '값' },
  { value: 'diff', label: '차이' },
  { value: 'pct', label: '% 차이' },
]
const OPEN: TableViewsBlock = { options: OPTIONS, lob: 'value', plan: 'value', locked: false, help: null, stopped: false }
const LAYOUT: BoardLayout = {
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
const SECTIONS: Sections = {
  lob: 'Capa LOB 현황',
  plan_detail: '계획 세부수량',
  key_process: '주요공정 확보율',
  bottleneck: '상세 B/N 공정',
  bottleneck_mark: null,
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('표 보기 저장소', () => {
  it('표마다 따로 고르고 · 리비전 불러오기(resetForScenario)에 둘 다 「값」 으로 풀린다', () => {
    const store = createHomeStore()
    expect(store.getState().views).toEqual(TABLE_VIEW_DEFAULTS)
    store.getState().setView('plan', 'pct')
    expect(store.getState().views).toEqual({ lob: 'value', plan: 'pct' })
    store.getState().setView('lob', 'diff')
    expect(store.getState().views).toEqual({ lob: 'diff', plan: 'pct' })
    store.getState().resetForScenario()
    expect(store.getState().views).toEqual({ lob: 'value', plan: 'value' })
  })

  it('같은 값이면 상태를 갈지 않고(다시 받기 없음) · 멈춘 화면 단추 줄은 두 표를 함께 바꾼다', () => {
    const store = createHomeStore()
    const before = store.getState().views
    store.getState().setView('lob', 'value')
    expect(store.getState().views).toBe(before)
    store.getState().setViews('diff')
    expect(store.getState().views).toEqual({ lob: 'diff', plan: 'diff' })
  })

  it('카드 토글에 GAP(home_show_comparison)이 없다 — 표 보기가 맡는다', () => {
    expect(Object.keys(HOME_TOGGLE_DEFAULTS)).not.toContain('home_show_comparison')
    expect(Object.keys(HOME_TOGGLE_DEFAULTS)).toHaveLength(6)
  })

  it('불러오기 횟수가 늘면(화면 밖 저장소 구독) 표 보기가 풀리고 · 같은 시나리오 저장은 그대로', () => {
    homeStore.getState().setView('plan', 'diff')
    appStore.setState({ revision: 'r2' })
    expect(homeStore.getState().views.plan).toBe('diff')
    appStore.setState({ loads: appStore.getState().loads + 1 })
    expect(homeStore.getState().views).toEqual(TABLE_VIEW_DEFAULTS)
  })
})

describe('표 보기 질의', () => {
  const base = {
    toggles: { ...HOME_TOGGLE_DEFAULTS },
    basis: null,
    preset: null,
    include: null,
    seen: null,
    comparison: null,
    theme: 'light' as const,
  }
  it('표 보기 둘을 늘 싣고 GAP(gap) 은 싣지 않는다', () => {
    const params = new URLSearchParams(homeSearch({ revision: 'r1', period: null }, { ...base, views: { lob: 'pct', plan: 'value' } }))
    expect(params.get('lob_view')).toBe('pct')
    expect(params.get('plan_view')).toBe('value')
    expect(params.has('gap')).toBe(false)
  })
  it('보기를 비우면(팝업 재료) 둘 다 「값」 · 질의 키에 보기가 든다', () => {
    const params = new URLSearchParams(homeSearch({ revision: 'r1', period: null }, base))
    expect([params.get('lob_view'), params.get('plan_view')]).toEqual(['value', 'value'])
    const one = homeViewKey({ revision: 'r1', period: null }, { ...base, views: { lob: 'diff', plan: 'value' } })
    const two = homeViewKey({ revision: 'r1', period: null }, { ...base, views: { lob: 'value', plan: 'value' } })
    expect(JSON.stringify(one)).not.toBe(JSON.stringify(two))
  })
})

function board(views: TableViewsBlock, onChange = vi.fn<(table: 'lob' | 'plan', view: TableView) => void>()) {
  return render(
    <HomeBoard
      layout={LAYOUT}
      sections={SECTIONS}
      monthLabels={['26.01', '26.02']}
      leadingPast={0}
      figures={{}}
      toggles={{}}
      sheet={null}
      views={{ block: views, lob: views.lob, plan: views.plan, onChange }}
    />,
  )
}

describe('제목 줄의 단추 줄', () => {
  it('「Capa LOB 현황」 · 「계획 세부수량」 제목 줄 안에 같은 세 칸이 서고 누르면 그 표만 바꾼다', () => {
    const onChange = vi.fn<(table: 'lob' | 'plan', view: TableView) => void>()
    const view = board({ ...OPEN, plan: 'pct' }, onChange)
    const lob = view.container.querySelector('[data-key=lob_title_row] [data-key=home_lob_view]')
    const plan = view.container.querySelector('[data-key=plan_detail_title_row] [data-key=home_plan_detail_view]')
    expect(lob).not.toBeNull()
    expect(plan).not.toBeNull()
    expect([...(plan as HTMLElement).querySelectorAll('button')].map((button) => button.textContent)).toEqual(['값', '차이', '% 차이'])
    expect((plan as HTMLElement).querySelector('[aria-pressed=true]')?.textContent).toBe('% 차이')
    fireEvent.click([...(lob as HTMLElement).querySelectorAll('button')][1] as HTMLButtonElement)
    expect(onChange).toHaveBeenCalledWith('lob', 'diff')
  })

  it('비교 시나리오가 없으면 「차이 · % 차이」 가 잠기고 단추 줄에 까닭 풍선이 걸린다', () => {
    const view = render(
      <ViewSwitch block={{ ...OPEN, locked: true, help: '비교 시나리오를 먼저 고르세요.' }} value="value" name="x" label="보기" onChange={() => undefined} />,
    )
    const buttons = [...view.container.querySelectorAll('button')]
    expect(buttons.map((button) => button.disabled)).toEqual([false, true, true])
    expect(view.container.querySelector('.capa-home-view-switch-tip')).not.toBeNull()
  })

  it('단추 줄 높이는 제목 줄(title_line 24px) 안이다 — 구획 제목 줄 높이(title_band)가 그대로', () => {
    const css = fs.readFileSync(`${folder}/home.css`, 'utf8')
    const rule = /\.capa-home-view-switch\.capa-segmented > \.capa-segment \{([^}]*)\}/.exec(css)?.[1] ?? ''
    const height = Number(/\bheight:\s*(\d+)px/.exec(rule.replace(/min-height[^;]*;/, ''))?.[1])
    expect(height).toBeGreaterThan(0)
    expect(height).toBeLessThanOrEqual(LAYOUT.title_line)
    expect(css).toMatch(/\.capa-home-title-row\[data-band\] \{[^}]*height: var\(--home-title-band/)
  })
})

describe('비교 때문에 멈춘 HOME', () => {
  const STOP = {
    'home/title': { items: ['Capa LOB Summary'] },
    'home/error': { code: 'HM-01', message: '비교 계획에 제품타입이 비어 있습니다.', mark: '데이터 Error', next: 'Alarm 확인 필요', line: null },
    'home/alerts': { items: [] },
    'home/table_views': { ...OPEN, lob: 'diff', plan: 'diff', stopped: true },
  }

  beforeEach(() => {
    appStore.setState({ revision: 'r1', period: [202601, 202612], resolved: true })
    homeStore.setState({ views: { lob: 'diff', plan: 'diff' } })
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input)
        const blocks = /\/views\/home\?/.test(url) ? STOP : {}
        return new Response(JSON.stringify({ data: { blocks, meta: {}, resolved: { include: null, seen: null, preset: null, comparison: [] }, stage: null }, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        })
      }),
    )
  })

  it('멈춘 마크 위에 표 보기 단추 줄 하나가 서고 「값」 을 누르면 두 표가 「값」 으로 돌아간다', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <Home />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(view.container.querySelector('[data-key=home_stopped_view]')).not.toBeNull())
    const row = view.container.querySelector('.capa-home-stopped-views') as HTMLElement
    const mark = view.container.querySelector('[data-key="capa-data-error-mark"]') as HTMLElement
    expect(mark).not.toBeNull()
    // 단추 줄이 마크보다 앞(위)에 선다.
    expect(row.compareDocumentPosition(mark) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(row.querySelector('[aria-pressed=true]')?.textContent).toBe('차이')
    await act(async () => {
      fireEvent.click([...row.querySelectorAll('button')][0] as HTMLButtonElement)
    })
    expect(homeStore.getState().views).toEqual({ lob: 'value', plan: 'value' })
  })
})

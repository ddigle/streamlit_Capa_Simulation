// Purpose: HOME 창구 부르기 — 질의 키는 여기 한 곳에서 짓는다(빠뜨리면 낡은 결과가 조용히 보인다 — state 9-3).
// 키 꼴은 frontend 5장: [화면, 묶음, 리비전, 조회기간, 보는 조건…]. 보는 조건이 바뀌어 다시 받는 동안 앞 그림을 그대로 둔다
// (placeholderData — 그림 자리가 비었다 차는 깜빡임이 없게, 지금 앱 그림 캐시처럼).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, getJson } from '../../api/client.ts'
import type { Source, ViewData } from '../../api/queries.ts'
import { RECHECK_MS } from '../../api/queries.ts'
import {
  LOB_CHART_DEFAULT,
  PLAN_FILTER_DEFAULTS,
  TABLE_VIEW_DEFAULTS,
  type HomeResolved,
  type HomeState,
  type HomeToggleKey,
  type LobChart,
  type PlanFilters,
  type TableViews,
} from '../../state/home.ts'
import { sourceText } from '../../state/draftSource.ts'

/** 질의 이름 → 토글 키(api/home_view.py TOGGLE_PARAMS 와 같은 짝 — GAP 은 표 보기 질의로 옮겨 싣지 않는다). */
export const TOGGLE_PARAMS: Readonly<Record<HomeToggleKey, string>> = {
  home_show_advance: 'advance',
  home_show_advance_shipment: 'shipment',
  home_show_execution: 'execution',
  home_preference_plan_detail_customer: 'customer',
  home_preference_include_edp: 'edp',
  home_preference_include_past: 'past',
}

export type HomeView = Pick<HomeState, 'toggles' | 'basis' | 'preset' | 'include' | 'seen' | 'comparison'> & {
  /** 표 보기 둘 — 비우면 둘 다 「값」(팝업 재료 질의처럼 보기가 상관없는 부름). */
  views?: TableViews | undefined
  /** 계획 세부수량 거르기 — 비우면 끔. */
  filters?: PlanFilters | undefined
  /** 「생산계획 LOB」 그림 보기 — 비우면 확보 현황(팝업 재료 질의처럼 그림이 상관없는 부름). */
  lobChart?: LobChart | undefined
  theme: 'light' | 'dark'
}

export type HomeData = ViewData & { resolved: HomeResolved; meta: ViewData['meta'] & { theme?: string; applied?: [number, number] | null } }

export function homeSearch(source: Source, view: HomeView): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const [key, name] of Object.entries(TOGGLE_PARAMS) as [HomeToggleKey, string][]) {
    params.set(name, view.toggles[key] ? '1' : '0')
  }
  // 표 보기 둘(api/home_view.py TABLE_VIEW_PARAMS) — 늘 싣는다(서버는 「값」 이 아닐 때만 비교 계획을 읽는다).
  const views = view.views ?? TABLE_VIEW_DEFAULTS
  params.set('lob_view', views.lob)
  params.set('plan_view', views.plan)
  // 거르기 둘(api/home_view.py changed · over · k) — 문턱은 「차이 n K」 를 켰을 때만 싣는다.
  const filters = view.filters ?? PLAN_FILTER_DEFAULTS
  params.set('changed', filters.changed ? '1' : '0')
  params.set('over', filters.over ? '1' : '0')
  if (filters.over) params.set('k', String(filters.k))
  // 「생산계획 LOB」 그림 보기(api/home_view.py lob_chart) — 과부족일 때만 싣는다(확보 현황 질의 글은 지금 그대로).
  if (view.lobChart === 'gap') params.set('lob_chart', 'gap')
  if (view.basis) params.set('basis', view.basis)
  if (view.preset) params.set('preset', view.preset)
  if (view.include) params.set('include', JSON.stringify(view.include))
  if (view.seen) params.set('seen', JSON.stringify(view.seen))
  if (view.comparison) params.set('cmp', JSON.stringify(view.comparison))
  params.set('theme', view.theme)
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** 질의 키의 거르기 몫 — 문턱은 「차이 n K」 를 켰을 때만 든다(끈 채 숫자만 고쳐 다시 받지 않게). */
function filterKey(filters: PlanFilters): unknown {
  return { changed: filters.changed, over: filters.over, k: filters.over ? filters.k : null }
}

function viewKey(source: Source, view: HomeView): unknown[] {
  return [
    source.revision,
    source.period,
    view.toggles,
    view.views ?? TABLE_VIEW_DEFAULTS,
    filterKey(view.filters ?? PLAN_FILTER_DEFAULTS),
    view.basis,
    view.preset,
    view.include,
    view.seen,
    view.comparison,
    view.theme,
  ]
}

/** 화면 값 묶음 질의 키 — 받은 답을 서버가 고친 보는 조건의 키에도 심을 때 같은 꼴로 짓는다. 그림 보기(lobChart)는 이 묶음만
 *  싣는다(팝업 재료 질의는 그림과 상관없다). */
export function homeViewKey(source: Source, view: HomeView): unknown[] {
  return ['home', 'view', ...viewKey(source, view), view.lobChart ?? LOB_CHART_DEFAULT]
}

export function useHomeView(source: Source, view: HomeView, enabled: boolean) {
  return useQuery({
    queryKey: homeViewKey(source, view),
    queryFn: () => getJson<HomeData>(`/views/home${homeSearch(source, view)}`),
    staleTime: RECHECK_MS,
    placeholderData: keepPreviousData,
    enabled,
  })
}

/** 공정 필터 팝업 재료 — 여는 동안만 받는다(지금 앱 「여는 회차에만」). */
export function useProcessFilter(source: Source, view: HomeView, enabled: boolean) {
  return useQuery({
    queryKey: ['home', 'process-filter', ...viewKey(source, view)],
    queryFn: () => getJson<ViewData>(`/views/home/process-filter${homeSearch(source, view)}`),
    staleTime: RECHECK_MS,
    enabled,
  })
}

/** 주요공정 히트맵 팝업 프리셋 — 열 때마다(`opened` 가 늘 때마다) 다시 받는다. 지금 팝업이 열 때 공용 프리셋을 다시 읽는 것과
 *  같다 — 화면 값 묶음의 프리셋 덩이는 그 묶음을 받은 때의 것이라 남이 바꾼 이름이 남는다. 칸 글은 다음 화면 값 묶음에 바뀐다.
 *  다시 여는 동안은 앞서 받은 목록을 남겨(placeholderData — isPlaceholderData) 팝업이 흐리게 먼저 보인다(개편 reload-look (가)). */
export function useKeyProcessPresets(source: Source, view: HomeView, opened: number, enabled: boolean) {
  return useQuery({
    queryKey: ['home', 'key-process-presets', opened, ...viewKey(source, view)],
    queryFn: () => getJson<ViewData>(`/views/home/key-process-presets${homeSearch(source, view)}`),
    staleTime: Infinity,
    gcTime: 0,
    placeholderData: keepPreviousData,
    enabled: enabled && opened > 0,
  })
}

/** 요약 엑셀 주소 — 서버가 누를 때 짓는다(밝은 테마로 못박음). 엑셀은 그림 보기(lobChart)와 상관없어 싣지 않는다 — 보기를 바꿔도 지은
 *  「요약 엑셀」 이 「만들기」 로 돌아가지 않게. */
export function summaryHref(source: Source, view: HomeView): string {
  return `${API_PREFIX}/views/home/summary.xlsx${homeSearch(source, { ...view, lobChart: undefined, theme: 'light' })}`
}

/** 칩 누름 확인 답(api/home_chips.py) — load 면 사이드바 불러오기와 같은 확인을 지난 리비전 · 프리셋 조회기간 · 성공 글(FL-01). */
export type ChipCheck = {
  action: 'load' | 'settings' | 'none'
  case?: number
  scenario_id?: string
  revision_id?: string
  period?: [number, number]
  notices?: { kind: 'success' | 'info' | 'warning' | 'error'; text: string }[]
}

/** 누르는 순간 그린 짝을 지금 짝과 다시 견준다(지금 칩 콜백 `_open_slot` — 쓰기 없음). */
export function checkChip(index: number, target: readonly [string, string] | null): Promise<ChipCheck> {
  const params = new URLSearchParams({ index: String(index), scenario: target?.[0] ?? '', revision: target?.[1] ?? '' })
  return getJson<ChipCheck>(`/views/home/chip-check?${params.toString()}`)
}

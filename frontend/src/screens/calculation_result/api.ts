// Purpose: 산출 결과 창구 부르기 — 탭마다 창구 하나(api/calculation_result_view.py).
// 질의 키는 [화면, 탭, 조건] 꼴(frontend 5-2)이고
// 화면은 열린 탭의 몫만 묻는다(지금 화면도 열린 탭만 짓는다). 조건을 바꾸는 동안 앞 답을 두어 표가 깜빡이지 않게 한다.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, getJson } from '../../api/client.ts'
import { RECHECK_MS, type Source, type ViewData } from '../../api/queries.ts'
import { sourceText } from '../../state/draftSource.ts'

export type TabSlug = 'unit-capacity' | 'required' | 'securement'

/** 탭 창구에 싣는 보기 조건 — 공용 공정 · 대당 Capa 보기 · 소요대수 상세 · 거름 · 표시 범위. */
export type TabConditions = {
  process: readonly string[]
  origin: string
  view: string
  level: string
  detail: boolean
  filters: Readonly<Record<string, readonly string[]>>
  page: number
}

/** 그 탭이 실제로 쓰는 조건만 남긴다 — 다른 탭 조건이 바뀌어도 이 탭 키는 그대로(다시 묻지 않음). */
export function tabParams(source: Source, tab: TabSlug, conditions: TabConditions, file = false): URLSearchParams {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const value of conditions.process) params.append('process', value)
  if (conditions.origin && !file) params.set('origin', conditions.origin)
  if (tab === 'unit-capacity') {
    // 비우면 서버 기본값(공정별 · 공정 — 지금 위젯 default) — 고른 적이 없는 화면은 키에 싣지 않는다.
    if (conditions.view) params.set('view', conditions.view)
    if (conditions.level) params.set('level', conditions.level)
  }
  if (tab === 'required') {
    params.set('detail', conditions.detail ? '1' : '0')
    for (const column of Object.keys(conditions.filters).sort()) {
      for (const value of conditions.filters[column] ?? []) params.append(`f.${column}`, value)
    }
    if (conditions.detail && !file) params.set('page', String(conditions.page))
  }
  return params
}

export function tabKey(source: Source, tab: TabSlug, conditions: TabConditions) {
  return ['calculation_result', tab, tabParams(source, tab, conditions).toString()] as const
}

export function useCalculationTab(source: Source, tab: TabSlug, conditions: TabConditions, enabled: boolean) {
  return useQuery({
    queryKey: tabKey(source, tab, conditions),
    queryFn: () => getJson<ViewData>(`/views/calculation-result/${tab}?${tabParams(source, tab, conditions).toString()}`),
    staleTime: RECHECK_MS,
    enabled,
    placeholderData: keepPreviousData,
  })
}

/** 알림에 싣기 큰 제외 목록 하나의 원본 CSV 주소(본문 펼침 「CSV 다운로드」 — 화면은 표시명, 파일은 원본). 목록은 조회기간
 * 전체라 계산 대상 · 조회기간만 싣는다. */
export function listFileHref(source: Source, tab: string, index: number): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  return `${API_PREFIX}/views/calculation-result/${tab}/lists/${index}?${params.toString()}`
}

/** 그 탭 표의 파일 주소 — 서버가 누를 때 짓는다(화면은 표시명, 파일은 원본 · 거른 줄 전부). */
export function tabFileHref(source: Source, tab: TabSlug, conditions: TabConditions, kind: 'csv' | 'xlsx'): string {
  return `${API_PREFIX}/views/calculation-result/${tab}.${kind}?${tabParams(source, tab, conditions, true).toString()}`
}

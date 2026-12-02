// Purpose: 그림 창구 받기 — 쿼리 키에 테마가 든다(색이 그림에 구워짐).
// 테마를 바꾸면 보이는 그림만 다시 받고, 숨은 화면은 돌아올 때 받는다
// (enabled 로 부르는 쪽이 정한다). 응답 봉투는 화면 값 묶음과 같은 {blocks, meta}.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getJson } from '../api/client.ts'
import { useDocumentTheme } from './theme.ts'
import type { FigurePayload, Theme } from './types.ts'

export type FigureBundle = {
  blocks: Record<string, unknown>
  meta: Record<string, unknown>
}

export type FigureQuery = Readonly<Record<string, string | readonly string[] | undefined>>

/** 창구 경로(`/figures/...` — API_PREFIX 뒤)와 질의. 테마는 여기서 더한다. */
export function figureSearch(query: FigureQuery, theme: Theme): string {
  const search = new URLSearchParams()
  for (const [name, value] of Object.entries(query)) {
    if (value === undefined) continue
    if (typeof value === 'string') {
      if (value !== '') search.set(name, value)
    } else for (const item of value) search.append(name, item)
  }
  search.set('theme', theme)
  return search.toString()
}

export function figureKey(path: string, query: FigureQuery, theme: Theme) {
  return ['figure', path, figureSearch(query, theme)] as const
}

export function useFigureBundle(path: string, query: FigureQuery, options: { enabled?: boolean; theme?: Theme } = {}) {
  const documentMode = useDocumentTheme()
  const theme = options.theme ?? documentMode
  return useQuery({
    queryKey: figureKey(path, query, theme),
    queryFn: () => getJson<FigureBundle>(`${path}?${figureSearch(query, theme)}`),
    enabled: options.enabled ?? true,
    staleTime: 60_000,
    // 테마 · 조건을 바꾸는 동안 앞 그림을 두고(빈 상자로 깜빡이지 않게) 새 그림이 오면 바꾼다.
    placeholderData: keepPreviousData,
  })
}

export function isFigurePayload(value: unknown): value is FigurePayload {
  if (!value || typeof value !== 'object') return false
  const item = value as Partial<FigurePayload>
  return Array.isArray(item.data) && !!item.layout && typeof item.layout === 'object' && !!item.chart
}

/** 묶음에서 그림 덩이 하나(없거나 그림 꼴이 아니면 null). */
export function figureBlock(bundle: FigureBundle | undefined, id: string): FigurePayload | null {
  const value = bundle?.blocks[id]
  return isFigurePayload(value) ? value : null
}

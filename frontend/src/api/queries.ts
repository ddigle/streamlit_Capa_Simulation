// 창구 부르기 — 질의 키는 여기 한 곳에서 짓는다(빠뜨리면 낡은 결과가 조용히 보인다 — state 9-3).
// 화면 값 묶음은 「쓴 조건(리비전 · 조회기간)」 을 키에 싣고, 숨긴 화면이 돌아올 때 다시 묻지 않게
// staleTime 을 지금 앱의 30초 확인 주기와 같게 둔다(<Activity> 가 effect 를 걷어 돌아오면 다시 구독한다).
import { useQuery } from '@tanstack/react-query'
import { getJson } from './client.ts'
import type { Blocks, Conditions, Manifest, Meta } from './types.ts'

export const RECHECK_MS = 30_000

export type Source = { revision: string | null; period: readonly [number, number] | null }

function query(source: Source, extra?: Record<string, string>): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', `revision:${source.revision}`)
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const [name, value] of Object.entries(extra ?? {})) params.set(name, value)
  const text = params.toString()
  return text ? `?${text}` : ''
}

export type ViewData = { blocks: Blocks; meta: Meta }

export function useManifest() {
  return useQuery({
    queryKey: ['shell', 'manifest'],
    queryFn: () => getJson<Manifest & ViewData>('/shell/manifest'),
    staleTime: Infinity,
  })
}

export type ShellStatus = ViewData & {
  header: { top: string; bottom: string }
  /** 머리 띠 아래 줄 끝 설비 시나리오 꼬리(「설비 시나리오 · 운영 일정 · r3 · 공식 v3」) — 설비 시나리오를 읽는 화면만 붙인다. */
  equipment?: string | null
  conditions: Conditions
  credits: string[]
}

export function useShellStatus(source: Source) {
  return useQuery({
    queryKey: ['shell', 'status', source.revision, source.period],
    queryFn: () => getJson<ShellStatus>(`/shell/status${query(source)}`),
    staleTime: RECHECK_MS,
  })
}

export function useStaticCapa(source: Source, enabled: boolean) {
  return useQuery({
    queryKey: ['static_capa', 'view', source.revision, source.period],
    queryFn: () => getJson<ViewData>(`/views/static-capa${query(source)}`),
    staleTime: RECHECK_MS,
    enabled,
  })
}

/** Static Capa 부족 표 CSV 주소 — 서버가 누를 때 짓는다(화면은 표시명, 파일은 원본). */
export function staticCapaCsvHref(source: Source, section: 'warning' | 'secure'): string {
  return `/api/v1/views/static-capa/shortfalls.csv${query(source, { section })}`
}

export type Guide = { screen: string; title: string; markdown: string }

export function useGuide(screen: string | null) {
  return useQuery({
    queryKey: ['guide', screen],
    queryFn: () => getJson<Guide>(`/guides/${screen ?? ''}`),
    staleTime: Infinity,
    enabled: screen !== null,
  })
}

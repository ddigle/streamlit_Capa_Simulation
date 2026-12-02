// 가용설비 현황 창구 — 화면 값 묶음(세 탭 덩이 한 번에) · Cut-off 팝업 재료 · 저장 · 입력 비가동 서버 편집본 · 저장.
// 질의 키는 [화면, 무엇, 인자](frontend 5-2). 화면 값 묶음 키에는 쓴 조건(리비전 · 조회기간 · 조회일 · 거름 · 테마)을 싣는다 —
// 그림 색이 테마마다 구워져 오므로 테마도 키에 든다(8-3). 저장 뒤에는 이 화면 키 앞머리를 비운다(남의 화면 공용 값도 이 키다).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { Blocks, Meta } from '../../api/types.ts'
import { sourceText } from '../../state/draftSource.ts'

export const SCREEN = 'available_equipment_status'
export const RECHECK_MS = 30_000

export type ExploreQuery = {
  start: string | null
  end: string | null
  processes: readonly string[]
  filters: Readonly<Record<string, readonly string[]>>
}

export type ViewData = { blocks: Blocks; meta: Meta & { equipment?: Record<string, unknown> } }

function search(source: Source, explore: ExploreQuery, theme: string): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (explore.start) params.set('start', explore.start)
  if (explore.end) params.set('end', explore.end)
  if (explore.processes.length) params.set('processes', JSON.stringify(explore.processes))
  for (const [column, values] of Object.entries(explore.filters)) {
    if (values.length) params.set(`f.${column}`, JSON.stringify(values))
  }
  params.set('theme', theme)
  return `?${params.toString()}`
}

export function viewKey(source: Source, explore: ExploreQuery, theme: string) {
  return [SCREEN, 'view', { revision: source.revision, period: source.period, explore, theme }] as const
}

export function useEquipmentView(source: Source, explore: ExploreQuery, theme: string, enabled: boolean) {
  return useQuery({
    queryKey: viewKey(source, explore, theme),
    queryFn: () => getJson<ViewData>(`/views/available-equipment${search(source, explore, theme)}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

export type CutoffRow = { 공정: string; Cutoff일수: number | null; 비고: string }

export type CutoffPayload = {
  title: string
  help: string
  heading: string
  save_help: string
  fill_help: string
  rows: CutoffRow[]
  /** 표 머리 풍선(열 이름 → 글) — 지금 편집 표 칸 설정의 help(「Cutoff일수」). */
  column_help?: Record<string, string>
  fingerprint: string
  missing: string[]
  processes: string[]
  locked: string | null
  can_save: boolean
  labels: Record<string, string>
  missing_text: string | null
}

export function useCutoff(open: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'cutoff'],
    queryFn: () => getJson<CutoffPayload>('/equipment/cutoff'),
    staleTime: 0,
    enabled: open,
  })
}

/** 쓰기 창구 — 봉투를 풀고, 거절이면 서버가 지은 글을 실은 ApiError. */
// 같은 탭의 다른 요청(Space 화면 · 확인한 불러오기)이 설비 편집본을 새 저장본에서 다시 세워 옛 번호의 요청이 거절됐다(409
// draft_moved) — 설비 마스터가 편집본을 다시 연다(작은 편집표 · 상세 · 가져오기 창구의 거절도 이 한 줄로 모은다).
export const DRAFT_MOVED_EVENT = 'capa-equipment-draft-moved'

export async function send<T>(method: string, path: string, body?: unknown, query = '', extra: Record<string, string> = {}): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}${query}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders(), ...extra },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) {
    if (response.status === 409 && payload.error === 'draft_moved') window.dispatchEvent(new Event(DRAFT_MOVED_EVENT))
    throw new ApiError(response.status, 'http', payload.error ?? null, payload.message ?? null)
  }
  return payload.data
}

export type SaveAnswer = { saved: boolean; message: string; version?: number }

export function saveCutoff(rows: CutoffRow[], fingerprint: string): Promise<SaveAnswer> {
  return send<SaveAnswer>('PUT', '/equipment/cutoff', { rows, fingerprint })
}

export function periodQuery(source: Source): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}

export function saveManual(source: Source, body: { draft_id: string; expected_rev: number; saved_by: string; note: string }) {
  return send<SaveAnswer>('PUT', '/equipment/manual-downtime', body, periodQuery(source))
}

export function block<T>(data: ViewData | undefined, name: string): T | undefined {
  return data?.blocks[name] as T | undefined
}

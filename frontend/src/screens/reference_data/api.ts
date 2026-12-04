// Purpose: 기준 정보 창구 손잡이 — 화면 값 묶음(종류마다) · 편집 표 열기 · 적용 · 붙여넣기 · 양식 CSV · STEP 추가 · 삭제.
// 질의 키는 frontend 5-2 꼴 [영역, 무엇, 인자] — 화면 값 묶음은 쓴 조건(리비전 · 조회기간 · 종류 · 공용 공정)을 싣는다.
import type { OneLineLayout } from '../../ui/oneLine.ts'
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import { draftTicket, noteDraftHeader } from '../../state/draftSource.ts'
import { RECHECK_MS, type Source, type ViewData } from '../../api/queries.ts'
import type { AlertNote } from '../../api/types.ts'
import type { DraftState } from '../../grid/index.ts'

export const SCREEN = 'reference_data'

export type Option = { value: string | number | null; text: string }

export type TableInfo = {
  name: string
  title: string
  editorKey: string
  dims: string[]
  months: string[]
  rows: number
  cells: number
  cardColumns: { column: string; label: string; options: Option[] }[]
  process: Option[] | null
  scope: string | null
  renamed: boolean
  valueHelp: string | null
  /** 작업 줄과 표 도구 막대를 한 줄로 세우는 창 폭 · 왼쪽 비움(지금 edit_grid.one_line_style 인자). */
  oneLine?: OneLineLayout
  texts: Record<string, string>
  cap: { cells: number; bytes: number; rows: number; over: boolean }
}

export type RouteChoice = { id: string; text: string; variants: number }

export type ReferenceView = ViewData & {
  table: TableInfo | null
  step: { texts: Record<string, string> } | null
  edit: { edit_id: string; content_token: string; order_digest?: string; epoch: number; changed: string[] } | null
}

function sourceParams(source: Source): URLSearchParams {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', `revision:${source.revision}`)
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  return params
}

function sourceBody(source: Source): Record<string, string> {
  return Object.fromEntries(sourceParams(source).entries())
}

export function viewKey(source: Source, dataset: string, process: readonly string[], epoch: number) {
  return [SCREEN, 'view', source.revision, source.period, dataset, process.join('\u001f'), epoch] as const
}

/** 화면 값 묶음 — epoch 는 이 화면이 편집본을 바꾼 수(적용 · 붙여넣기 · STEP 뒤 다시 받는다). */
export function useReferenceView(
  source: Source,
  dataset: string,
  process: readonly string[],
  origin: string | null,
  epoch: number,
  enabled: boolean,
) {
  return useQuery({
    queryKey: [...viewKey(source, dataset, process, epoch), origin],
    queryFn: () => {
      const params = sourceParams(source)
      for (const value of process) params.append('process', value)
      if (process.length && origin) params.set('origin', origin)
      const text = params.toString()
      return getJson<ReferenceView>(`/views/reference-data/${encodeURIComponent(dataset)}${text ? `?${text}` : ''}`)
    },
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const ticket = draftTicket()
  const response = await fetch(`${API_PREFIX}${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  noteDraftHeader(response, ticket)
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', payload.error ?? null, payload.message ?? null)
  return payload.data
}

export type ReferenceDraft = DraftState & { edit_id: string; content_token: string; applied_now?: boolean; notes?: AlertNote[] }

export function openReferenceGrid(table: string, source: Source): Promise<ReferenceDraft> {
  return post<ReferenceDraft>('/reference-data/grids', { table, ...sourceBody(source) })
}

export function applyReferenceGrid(draftId: string, expectedRev: number): Promise<ReferenceDraft> {
  return post<ReferenceDraft>(`/reference-data/grids/${draftId}/apply`, { expected_rev: expectedRev })
}

export type WriteReply = { notes: AlertNote[]; content_token: string; dropped?: string[] }

export function pasteReference(table: string, text: string, source: Source): Promise<WriteReply> {
  return post<WriteReply>(`/reference-data/paste/${encodeURIComponent(table)}`, { text, ...sourceBody(source) })
}

export function changeStep(
  body: { action: 'clone' | 'delete'; route_id: string; new_mcp?: string; new_step?: string; confirmed?: boolean },
  source: Source,
): Promise<WriteReply> {
  return post<WriteReply>('/reference-data/steps', { ...body, ...sourceBody(source) })
}

/** 양식 CSV 주소 — 서버가 누를 때 짓는다(화면은 표시명이어도 파일은 원본 · 전체 표). */
export function templateHref(table: string, source: Source, editId: string | null): string {
  const params = sourceParams(source)
  // <a download> 는 탭 머리(X-Capa-Tab)를 싣지 못한다 — 서버가 이 탭 편집본을 고르도록 번호를 싣는다.
  if (editId) params.set('edit', editId)
  const text = params.toString()
  return `${API_PREFIX}/reference-data/template/${encodeURIComponent(table)}.csv${text ? `?${text}` : ''}`
}

export function errorText(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.detail ?? fallback
  if (error instanceof Error && 'message' in error && error.message) return error.message
  return fallback
}

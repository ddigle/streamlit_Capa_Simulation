// Purpose: Space 편집기 섬 창구 받기 — 등록 글 · 층 보기 · FAB 보기 · 편집기 · 적용(편집본 꼴만) · 「호기 정보」 창 칸 확인 · 레이아웃 인쇄 알림 글.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../api/client.ts'
import type { EditorAssets, EditorCall } from './bridge.ts'

/** 층 하나 — selectable 은 「층 바로 가기」 에 서는가(사용 층과 지금 연 층). */
export type FloorEntry = { label: string; param: string; inactive: boolean; selectable: boolean }

/** 도면 상자 토글 하나 — 잠기면(lock — 빈 글이면 까닭 없이) 끈 채 꺼진 칸이고 풍선이 까닭이다. visible 거짓이면
 *  세우지 않는다(「배치 편집」 — 저장 등급이 아님). 지금 화면과 같다. */
export type ToggleMeta = { label: string; help: string; lock: string | null; visible?: boolean }

export type SpaceMeta = {
  today: string
  asOf: string
  asOfRange: [string, string]
  basis: string
  scenario: Record<string, unknown>
  floors: FloorEntry[]
  floorJump: string
  toggles: { edit: ToggleMeta; compare: ToggleMeta; arrival: ToggleMeta }
}

export type SpaceView = { editor: EditorCall; meta: SpaceMeta }

export type SpaceTarget = { scope: 'fab' } | { scope: 'floor'; floor: string }

export type SpaceQuery = {
  target: SpaceTarget
  mode: 'view' | 'edit'
  asOf: string | null
  basis: string | null
  compare: boolean
  arrival: boolean
}

export function viewPath(query: SpaceQuery): string {
  const params = new URLSearchParams()
  if (query.asOf) params.set('asOf', query.asOf)
  if (query.basis) params.set('basis', query.basis)
  if (query.compare) params.set('compare', '1')
  if (query.arrival) params.set('arrival', '1')
  const tail = query.mode === 'edit' ? 'editor' : 'view'
  const base =
    query.target.scope === 'fab'
      ? `/space/fab/${tail}`
      : `/space/floors/${encodeURIComponent(query.target.floor)}/${tail}`
  const text = params.toString()
  return text ? `${base}?${text}` : base
}

export function useEditorAssets() {
  return useQuery({
    queryKey: ['space', 'assets'],
    queryFn: () => getJson<EditorAssets>('/space/editor/assets'),
    staleTime: Infinity,
  })
}

export function useSpaceView(query: SpaceQuery) {
  return useQuery({
    queryKey: ['space', 'view', viewPath(query)],
    queryFn: () => getJson<SpaceView>(viewPath(query)),
    // 기준일 · 색 기준만 바뀐 다시 묻기 동안 앞 data 를 쥔다 — 섬을 내리지 않고 같은 epoch 로 바뀐 것만 다시 칠한다.
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
}

/** 알림 표지(서버 `alerts` 칸 — 덮개는 코드 · 짧은 글만 알림으로 넘긴다). */
export type IslandAlert = { code: string; short?: string; text?: string; level?: string }

export type ApplyAnswer = {
  accepted: boolean
  message: string
  draft: Record<string, unknown> | null
  /** 「호기 정보」 창 칸이 막혀 받지 않은 적용 — 같은 epoch 편집기 data `sheetRefused`(막힌 칸) · 새로 막힌 칸 알림(EQ-25). */
  sheetRefused?: Record<string, unknown> | null
  alerts?: IslandAlert[]
}

/** 「호기 정보」 창 칸 「확인만」 답 — 판정(편집기 data `sheetVerdict` 꼴, 버린 요청이면 null)과 새로 막힌 칸 알림(EQ-25). */
export type SheetCheckAnswer = { verdict: Record<string, unknown> | null; alerts?: IslandAlert[] }

/** 「호기 정보」 창 칸 「확인만」 — 편집본은 그대로, 판정만 받는다(지금 화면 `on_sheetCheck_change`). 적용과 같은 조건 칸을 싣는다. */
export async function postSheetCheck(query: SpaceQuery, floor: string, payload: unknown): Promise<SheetCheckAnswer> {
  const params = new URLSearchParams()
  if (query.asOf) params.set('asOf', query.asOf)
  if (query.basis) params.set('basis', query.basis)
  const text = params.toString()
  const response = await fetch(`${API_PREFIX}/space/floors/${encodeURIComponent(floor)}/sheet-check${text ? `?${text}` : ''}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(payload),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const body = (await response.json()) as Envelope<SheetCheckAnswer> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', body.error ?? null, body.message ?? null)
  return body.data
}

/** 적용 — 지금 검증만 돌려 편집본 꼴을 받는다(서버는 아무 데도 쓰지 않는다). */
export async function postApply(query: SpaceQuery, payload: unknown): Promise<ApplyAnswer> {
  const base =
    query.target.scope === 'fab'
      ? '/space/fab/apply'
      : `/space/floors/${encodeURIComponent(query.target.floor)}/apply`
  const params = new URLSearchParams()
  if (query.asOf) params.set('asOf', query.asOf)
  if (query.basis) params.set('basis', query.basis)
  const text = params.toString()
  const response = await fetch(`${API_PREFIX}${base}${text ? `?${text}` : ''}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(payload),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const body = (await response.json()) as Envelope<ApplyAnswer> & { message?: string }
  if (!response.ok) return { accepted: false, message: body.message ?? `HTTP ${response.status}`, draft: null }
  return body.data
}

/** 「레이아웃 인쇄」 알림 — 글 · 종류 · 알림 코드는 서버가 짓는다(지금 화면 `print_note_text` · `queue_flash` 종류별 기본).
 *  알릴 것이 없으면 글 · 코드가 null. */
export type PrintNoteAnswer = { text: string | null; kind: 'info' | 'error'; code: string | null }

/** 편집기가 보낸 `printNote` 값(빠진 설비명 수 · 최소 글자, 또는 인쇄 문서 실패)을 그대로 보내 알림 글을 받는다(쓰기 없음).
 *  옛 epoch 값은 부르는 화면이 먼저 버린다(지금 `_dispatch_print_note`). */
export async function postPrintNote(floor: string, value: unknown): Promise<PrintNoteAnswer> {
  const response = await fetch(`${API_PREFIX}/space/floors/${encodeURIComponent(floor)}/print-note`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(value),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const body = (await response.json()) as Envelope<PrintNoteAnswer> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', body.error ?? null, body.message ?? null)
  return body.data
}

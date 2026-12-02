// Space 현황 화면 창구 받기 — 화면 묶음(층 목록 · 설비 찾기 · 조건 카드) · 도면 data(층 · FAB 보기 · 편집기) · 저장 안 한 배치
// 상자 · 층 사용 편집표, 그리고 쓰기(적용 · 배치 저장 · 버리기 · 층 사용 저장). 키 꼴은 ['space', 무엇, 인자](frontend 5-2).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import type { ConditionRow } from '../../api/types.ts'
import type { EditorAssets, EditorCall } from '../../space/bridge.ts'
import type { FloorEntry, ToggleMeta } from '../../space/api.ts'

export type SpaceTarget = { scope: 'fab' } | { scope: 'floor'; floor: string }

/** 도면 · 화면 묶음이 함께 쓰는 보기 조건. */
export type SpaceConditions = {
  /** 문서 테마 — 편집기 팔레트 · 범례 · 상자 색은 서버가 굽는다(그림 창구와 같은 `theme` 질의). */
  theme?: 'light' | 'dark' | undefined
  asOf: string | null
  basis: string | null
  off: readonly string[]
  compare: boolean
  arrival: boolean
  /** 공용 공정 값(B7 — 이 화면 선택지에 있는 것만 서버가 건다)과 그 값을 보낸 화면 이름(「… 에서」). */
  processes?: readonly string[] | undefined
  origin?: string | undefined
}

export type DrawingQuery = SpaceConditions & {
  target: SpaceTarget
  mode: 'view' | 'edit'
  openConfirm: boolean
}

export type DrawingMeta = {
  today: string
  asOf: string
  asOfRange: [string, string]
  basis: string
  floors: FloorEntry[]
  floorJump: string
  toggles: { edit: ToggleMeta; compare: ToggleMeta; arrival: ToggleMeta }
  pending: boolean
  draftId: string | null
  generation: number
  rebuilt: string | null
  inactive?: { mark: string; reason: string; help: string } | null
  focusHidden?: { where: string; covered: string; hidden: string }
}

export type Drawing = { editor: EditorCall; meta: DrawingMeta }

export type TableColumn = { name: string; kind: 'text' | 'number' | 'percent' | 'checkbox'; help: string | null }
export type FloorTable = { columns: TableColumn[]; rows: unknown[][]; floors: string[] }

export type SearchTarget = { floor: string; place: string; focus: string | null; message: string | null }

export type ColorGroup = { name: string; on: boolean; fill: string | null }

export type ScreenData = {
  floorList: {
    label: string
    help: string
    toggle: { label: string; visible: boolean; lock: string | null; help: string }
    active: FloorTable
    inactive: FloorTable | null
    inactiveLabel: string | null
  }
  search: { label: string; targets: Record<string, SearchTarget> }
  card: {
    label: string
    help: string
    options: string[]
    locked: Record<string, string>
    value: string
    groups: ColorGroup[]
    capaEmpty: { text: string; help: string } | null
  }
  fabButton: { label: string; help: string }
  exited: { icon: string; text: string; help: string } | null
}

/** 조회 조건 패널의 공용 공정 줄(서버 `space_editor.process_condition` — 지금 render_process_filter 글). */
export type ProcessRow = ConditionRow & {
  screen: string
  accent: boolean
  disabled: boolean
  help: string | null
  options: string[]
  texts: string[]
  selected: string[]
  missing: string[]
  picker: { title: string; icon: string; search: string; search_label: string; all: string; apply: string; none: string; count: string }
}

export type ScreenView = {
  blocks: Record<string, unknown>
  screen: ScreenData
  process?: ProcessRow
  meta: { today: string; asOf: string; basis: string }
}

export type TableRows = { columns: string[]; rows: unknown[][] }

export type DraftSummary = {
  pending: boolean
  idle: { mark: string; detailsHelp: string; saveHelp: string; discardHelp: string }
  notePlaceholder: string
  noteLabel: string
  savedByLabel: string
  savedByPlaceholder: string
  draftId: string | null
  generation: number
  rebuilt: string | null
  parts?: string[]
  title?: string
  fabOnly?: boolean
  detailsHelp?: string
  saveHelp?: string
  saveDisabled?: boolean
  layoutLocked?: boolean
  discardAllHelp?: string
  discardFab?: boolean
  discardFabHelp?: string
  changes?: TableRows | null
  changesLabel?: string | null
  names?: TableRows | null
  namesLabel?: string | null
}

export type FloorStateRow = {
  floor: string
  동: string
  층: string
  use: boolean
  reason: string | null
  units: number
  placed: number
  unplaced: number
}

export type FloorStateEditor = {
  version: number
  rows: FloorStateRow[]
  reasonMax: number
  buildings: string[]
  bulk: { value: string; label: string }[]
  help: Record<'save' | 'use' | 'reason' | 'units' | 'placed' | 'unplaced' | 'confirm', string>
  openConfirm: string
  openDiscardLabel: string
}

export type FloorStateAnswer = {
  saved: boolean
  message?: string
  kind?: 'warning' | 'error' | 'info'
  restart?: boolean
  version?: number
  confirm?: { floors: [string, number][]; line: string; overlays: string[]; help: string }
}

export type ApplyAnswer = {
  accepted: boolean
  message: string
  draft: Record<string, unknown> | null
  draftId?: string
  generation?: number
  rebuilt?: string | null
}

export type SaveAnswer = { saved: boolean; message: string }

function conditionParams(conditions: SpaceConditions): URLSearchParams {
  const params = new URLSearchParams()
  if (conditions.theme === 'dark') params.set('theme', 'dark')
  if (conditions.asOf) params.set('asOf', conditions.asOf)
  if (conditions.basis) params.set('basis', conditions.basis)
  for (const group of conditions.off) params.append('off', group)
  for (const value of conditions.processes ?? []) params.append('process', value)
  if (conditions.processes?.length && conditions.origin) params.set('origin', conditions.origin)
  return params
}

function withQuery(path: string, params: URLSearchParams): string {
  const text = params.toString()
  return text ? `${path}?${text}` : path
}

export type Focus = { id: string; token: string } | null

export function drawingPath(query: DrawingQuery, focus: Focus = null): string {
  const params = conditionParams(query)
  if (query.compare) params.set('compare', '1')
  if (query.arrival) params.set('arrival', '1')
  if (query.openConfirm && query.target.scope === 'fab') params.set('openConfirm', '1')
  if (focus && query.target.scope === 'floor' && query.mode === 'view') {
    params.set('focus', focus.id)
    params.set('focusToken', focus.token)
  }
  const tail = query.mode === 'edit' ? 'editor' : 'view'
  const base =
    query.target.scope === 'fab'
      ? `/space/fab/${tail}`
      : `/space/floors/${encodeURIComponent(query.target.floor)}/${tail}`
  return withQuery(base, params)
}

export function screenPath(conditions: SpaceConditions): string {
  const params = conditionParams(conditions)
  if (conditions.compare) params.set('compare', '1')
  return withQuery('/views/space-status', params)
}

export function useEditorAssets() {
  return useQuery({
    queryKey: ['space', 'assets'],
    queryFn: () => getJson<EditorAssets>('/space/editor/assets'),
    staleTime: Infinity,
  })
}

export function useDrawing(query: DrawingQuery, focus: Focus = null) {
  const path = drawingPath(query, focus)
  return useQuery({
    queryKey: ['space', 'drawing', path],
    queryFn: () => getJson<Drawing>(path),
    // 기준일 · 색 기준만 바뀐 다시 묻기 동안 앞 data 를 쥔다 — 섬을 내리지 않고 같은 epoch 로 바뀐 것만 다시 칠한다.
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
}

export function useScreenView(conditions: SpaceConditions, enabled: boolean) {
  const path = screenPath(conditions)
  return useQuery({
    queryKey: ['space', 'screen', path],
    queryFn: () => getJson<ScreenView>(path),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    enabled,
  })
}

export function useDraftSummary(enabled: boolean) {
  return useQuery({
    queryKey: ['space', 'draft'],
    queryFn: () => getJson<DraftSummary>('/space/draft'),
    staleTime: 10_000,
    enabled,
  })
}

export function useFloorStateEditor(enabled: boolean) {
  return useQuery({
    queryKey: ['space', 'floor-states'],
    queryFn: () => getJson<FloorStateEditor>('/space/floor-states'),
    staleTime: 0,
    enabled,
  })
}

/** 쓰기 하나 — 봉투를 풀고, 거절(4xx)이면 글을 담은 ApiError 다. */
export async function sendJson<T>(method: 'POST' | 'PUT', path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', parsed.error ?? null, parsed.message ?? null)
  return parsed.data
}

export function applyPath(query: DrawingQuery): string {
  const base =
    query.target.scope === 'fab' ? '/space/fab/apply' : `/space/floors/${encodeURIComponent(query.target.floor)}/apply`
  return withQuery(base, conditionParams(query))
}

/** 거절 글 — ApiError 면 서버 글, 아니면 그 오류 글. */
export function refusalText(error: unknown): string {
  if (error instanceof ApiError) return error.detail ?? error.message
  return error instanceof Error ? error.message : String(error)
}

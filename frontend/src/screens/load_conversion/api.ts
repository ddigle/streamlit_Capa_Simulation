// Purpose: 생산 계획 창구 손잡이 — 편집본 열기 · 화면 값 묶음 · 편집 표 · 적용 · 붙여넣기 · 가상 제품 · 리비전 저장(api/production_plan.py).
// 질의 키는 frontend 5-2 꼴 [화면, 무엇, 인자]. 편집본 판(epoch)이 키에 들어 적용 뒤 환산이 저절로 다시 받는다.
import type { OneLineLayout } from '../../ui/oneLine.ts'
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import { draftTicket, noteDraftHeader } from '../../state/draftSource.ts'
import type { AlertNote, Blocks, Meta } from '../../api/types.ts'
import type { DraftState } from '../../grid/index.ts'

export const SCREEN = 'load_conversion'
export const PLAN = 'RQ_PKG_PLAN'
export const YIELD = 'RQ_YLD'
export type TableId = typeof PLAN | typeof YIELD
export const TABLE_PATH: Readonly<Record<TableId, string>> = { [PLAN]: 'pkg', [YIELD]: 'yield' }

export type Labelled = { label: string; icon?: string }

/** 화면 고정 글(서버 `production_plan_view.screen_texts`) — 화면은 이 글만 그린다(결정 4). */
export type ScreenTexts = {
  title: string
  tabs: [string, string][]
  apply: Labelled
  applyHelp: Record<TableId, string>
  paste: Labelled
  more: { help: string; icon: string }
  virtual: Labelled
  discard: Labelled
  discardHelp: Record<TableId, string>
  errors: string
  undo: string
  redo: string
  /** 작업 줄과 표 도구 막대를 한 줄로 세우는 창 폭 · 왼쪽 비움 — 표마다(지금 plan_grid.LAYOUTS). */
  oneLine?: Partial<Record<TableId, OneLineLayout>>
  pasteTitle: Record<TableId, string>
  pasteLabel: Record<TableId, string>
  pasteApply: Record<TableId, string>
  pasteEmptyWhy: string
  pasteHeight: number
  pasteDropsEdits: string
  csvTemplate: string
  csv: string
  virtualTitle: string
  virtualSource: string
  virtualProduct: string
  virtualStack: string
  virtualEmpty: string
  virtualEmptyHelp: string
  virtualRegistered: string
  saveTitle: string
  saveName: string
  saveNamePlaceholder: string
  saveNote: string
  saveButton: Labelled
  saveHelp: string
  savePendingBadge: string
  saveDiscardLabel: string
  saveDiscardHelp: string
  close: string
  card: string
  excludedCsv: string
  lockedCsv: string
  counting: string
}

export type WsSummary = {
  ws: string
  epoch: number
  content_token: string
  revision_id: string
  revision_no: number
  scenario_id: string
  scenario_name: string
  unsaved: boolean
  staged: boolean
  virtual_products: number
  /** 공용 표시순서 지문 — 바뀌면 열린 편집 표를 다시 열어 새 차례로 세운다(초안은 업무 키라 제 줄에 남는다). */
  order_digest?: string
  pending: string[]
  pending_cells: Record<string, number>
  texts?: ScreenTexts | undefined
}

export type Notice = { text: string; kind: 'success' | 'info' | 'warning' | 'error'; icon: string | null }

/** 업무 규칙 거절 — 200 답의 칸(HTTP 오류가 아니다). 글은 서버가 짓는다. */
export type Refusal = { code: string; text: string }

export type GridReply = {
  refusal?: Refusal
  grid?: DraftState & { table: TableId; stamp?: string }
  stopped?: string
  /** 멈춘 자리 마크 두 칸 글(서버 MARK_LABEL · MARK_NEXT — 멈춤 글은 ST-20 알림으로만). */
  stopMark?: { mark: string | null; next: string | null; line: string | null }
  alerts?: AlertNote[]
  staged?: boolean
  locked_csv?: { label: string }
  notice?: Notice
  noop?: boolean
  period?: [number, number]
  ws: WsSummary
}

export type ViewData = { blocks: Blocks; meta: Meta }

export class PlanApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

async function call<T>(method: 'POST' | 'GET', path: string, body?: unknown): Promise<T> {
  const ticket = draftTicket()
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new PlanApiError(response.status, 'not_api', String(response.status))
  noteDraftHeader(response, ticket)
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new PlanApiError(response.status, payload.error ?? 'http', payload.message ?? String(response.status))
  return payload.data
}

export type Period = readonly [number, number] | null

/** 편집 표를 다시 열 표지 — 편집본 · 그 판 · 기간 · 공용 표시순서 지문(바뀌면 표를 다시 연다). */
export function gridStamp(ws: Pick<WsSummary, 'ws' | 'epoch' | 'order_digest'>, period: Period): string {
  return `${ws.ws}:${ws.epoch}:${period?.[0] ?? ''}-${period?.[1] ?? ''}:${ws.order_digest ?? ''}`
}

function periodBody(period: Period): { from?: string; to?: string } {
  return period ? { from: String(period[0]), to: String(period[1]) } : {}
}

export function openWorkspace(revision: string | null): Promise<WsSummary> {
  return call<WsSummary>('POST', '/plan/workspaces', revision ? { source: `revision:${revision}` } : {})
}

export function useWorkspace(revision: string | null, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'ws', revision],
    queryFn: () => openWorkspace(revision),
    enabled,
    staleTime: Infinity,
  })
}

export type Choice = { basis: string; aggregation: string; detail: boolean; edp: boolean }

export function conversionQuery(ws: string, period: Period, choice: Choice, theme?: string): string {
  const params = new URLSearchParams({ source: `draft:${ws}`, basis: choice.basis, aggregation: choice.aggregation })
  if (choice.detail) params.set('detail', '1')
  if (choice.edp) params.set('edp', '1')
  if (period) {
    params.set('from', String(period[0]))
    params.set('to', String(period[1]))
  }
  if (theme) params.set('theme', theme)
  return params.toString()
}

export function useConversion(ws: string | null, epoch: number, period: Period, choice: Choice, theme: string, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'conversion', ws, epoch, period, choice, theme],
    queryFn: () => getJson<ViewData>(`/views/load-conversion?${conversionQuery(ws ?? '', period, choice, theme)}`),
    enabled: enabled && ws !== null,
    staleTime: 30_000,
    placeholderData: (previous) => previous,
  })
}

/** 편집본을 못 연 까닭이 「공식버전 없음」 인가 — 서버 calc_entry.NoRevision(404 no_official). */
export function isNoOfficial(error: unknown): boolean {
  return error instanceof PlanApiError && error.code === 'no_official'
}

/** 공식버전이 없어 편집본을 못 연 회차의 장면 덩이(제목 · 조건 · 회색 줄 · SC-01) — 계산 대상 없이(최신 공식버전) 환산 창구에 묻는다
 *  (지금 화면은 머리 문맥 load_page_context 가 멈춰 탭 · 카드 없이 그 자리만 그린다). */
export function useNoRevisionView(period: Period, enabled: boolean) {
  const params = new URLSearchParams()
  if (period) {
    params.set('from', String(period[0]))
    params.set('to', String(period[1]))
  }
  return useQuery({
    queryKey: [SCREEN, 'no-revision', period],
    queryFn: () => getJson<ViewData>(`/views/load-conversion?${params.toString()}`),
    enabled,
    staleTime: 30_000,
  })
}

export function csvHref(path: string, ws: string, period: Period, choice: Choice): string {
  return `${API_PREFIX}/views/load-conversion/${path}?${conversionQuery(ws, period, choice)}`
}

export function openGrid(ws: string, table: TableId, period: Period): Promise<GridReply> {
  return call<GridReply>('POST', `/plan/workspaces/${ws}/grids/${TABLE_PATH[table]}`, periodBody(period))
}

export function applyGrid(ws: string, table: TableId, body: { draft_id: string; expected_rev: number; expected_epoch: number }, period: Period) {
  return call<GridReply>('POST', `/plan/workspaces/${ws}/grids/${TABLE_PATH[table]}/apply`, { ...body, ...periodBody(period) })
}

export function discardGrid(ws: string, table: TableId, body: { draft_id: string; expected_epoch: number }, period: Period) {
  return call<GridReply>('POST', `/plan/workspaces/${ws}/grids/${TABLE_PATH[table]}/discard`, { ...body, ...periodBody(period) })
}

export function pasteTable(ws: string, table: TableId, body: { text: string; expected_epoch: number }, period: Period) {
  return call<GridReply>('POST', `/plan/workspaces/${ws}/paste/${TABLE_PATH[table]}`, { ...body, ...periodBody(period) })
}

export function templateHref(ws: string, table: TableId, period: Period): string {
  const params = new URLSearchParams(periodBody(period))
  return `${API_PREFIX}/plan/workspaces/${ws}/paste/${TABLE_PATH[table]}/template.csv?${params.toString()}`
}

export type VirtualOptions = {
  options: { product: string; stack: string }[]
  labels: string[]
  dropped: string | null
  drop_help: string | null
  registered: { columns: string[]; rows: (string | null)[][] } | null
  ws: WsSummary
}

export function virtualOptions(ws: string, period: Period): Promise<VirtualOptions> {
  const params = new URLSearchParams(periodBody(period))
  return call<VirtualOptions>('GET', `/plan/workspaces/${ws}/virtual-product?${params.toString()}`)
}

export function registerVirtual(
  ws: string,
  body: { source_product: string; source_stack: string; product: string; stack: string; expected_epoch: number },
  period: Period,
) {
  return call<GridReply>('POST', `/plan/workspaces/${ws}/virtual-product`, { ...body, ...periodBody(period) })
}

export type SaveReply = {
  refusal?: Refusal
  saved?: boolean
  revision_id?: string
  revision_no?: number
  notice?: Notice
  warning?: Notice | null
  ws: WsSummary
}

export function saveRevision(
  ws: string,
  body: { name: string; note: string; discard_confirmed: boolean; expected_epoch: number },
  period: Period,
): Promise<SaveReply> {
  return call<SaveReply>('POST', `/plan/workspaces/${ws}/revision`, { ...body, ...periodBody(period) })
}

/** PKG PLAN 적용 뒤 소요대수에 들지 않은 수요(ST-04) — 적용 응답 뒤 따로 부른다(시나리오 전체 기간 계산). */
export function uncountedDemand(ws: string): Promise<{ alerts: AlertNote[] }> {
  return call<{ alerts: AlertNote[] }>('GET', `/plan/workspaces/${ws}/uncounted-demand`)
}

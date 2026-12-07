// Purpose: 서버 편집본 창구 손잡이(/api/v1/grid-drafts) — 만들기 · 칸 고침 · 되돌리기 · 버리기 · 적용.
// 브라우저는 편집본 번호와 op 만 보낸다(결정 7).
import { API_PREFIX, capaHeaders, type Envelope } from '../../api/client.ts'
import { draftTicket, noteDraftHeader } from '../../state/draftSource.ts'
import type { Counts, OpsBody, OpsReply, Transport } from '../history/sender.ts'
import type { DraftCells, GridShell, PatchCell } from './store.ts'

export interface DraftState {
  draft_id: string
  rev: number
  gen: string
  applied: number
  draft: DraftCells
  counts: Counts
  period: [number, number]
  revision_id: string
  shell?: GridShell
  created?: boolean
  patch?: PatchCell[]
  applied_cells?: number
}

export class GridServerError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new GridServerError(response.status, 'not_api', '서버 답이 창구 꼴이 아닙니다.')
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new GridServerError(response.status, payload.error ?? 'http', payload.message ?? String(response.status))
  return payload.data
}

export function openDraft(table: string, source?: string): Promise<DraftState> {
  return call<DraftState>('POST', '/grid-drafts', { table, ...(source ? { source } : {}) })
}

export function readDraft(draftId: string): Promise<DraftState> {
  return call<DraftState>('GET', `/grid-drafts/${draftId}`)
}

export function discardDraft(draftId: string): Promise<DraftState> {
  return call<DraftState>('POST', `/grid-drafts/${draftId}/discard`, {})
}

export function applyDraft(draftId: string, expectedRev: number): Promise<DraftState> {
  return call<DraftState>('POST', `/grid-drafts/${draftId}/apply`, { expected_rev: expectedRev })
}

export function closeDraft(draftId: string): Promise<{ closed: boolean }> {
  return call<{ closed: boolean }>('DELETE', `/grid-drafts/${draftId}`)
}

/**
 * 화면 창구 POST(편집본을 바꾸는 쓰기 — 적용 되돌리기 등, grid-09). 편집본 표지 머리(draftSource)를 받아 다른 화면이 다시 셈하게 하고,
 * 거절은 GridServerError(상태 · 코드 · 서버 글)로 던진다.
 */
export async function postScreen<T>(path: string, body: unknown): Promise<T> {
  const ticket = draftTicket()
  const response = await fetch(`${API_PREFIX}${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new GridServerError(response.status, 'not_api', '서버 답이 창구 꼴이 아닙니다.')
  noteDraftHeader(response, ticket)
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new GridServerError(response.status, payload.error ?? 'http', payload.message ?? String(response.status))
  return payload.data
}

/** 보내기 장치가 쓰는 길 — 그 편집본의 /ops. */
export function draftTransport(draftId: string): Transport {
  return { send: (body: OpsBody) => call<OpsReply>('POST', `/grid-drafts/${draftId}/ops`, body) }
}

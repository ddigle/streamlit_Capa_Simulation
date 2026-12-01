// 사이드바 시나리오 팝업의 편집본 창구 — 이 탭의 저장하지 않은 편집 · 적용 전 편집(서버가 두 책을 함께 본다 — api/scenario_save.py),
// 「변경을 버리고 불러오기」 의 버리기, 「새 리비전 저장」(두 화면 편집을 한 리비전에). 글은 서버가 짓는다(결정 4).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { API_PREFIX, ApiError, getJson, tabMark, type Envelope } from './client.ts'

export type ScenarioEditsState = {
  unsaved: boolean
  pending: string[]
  can_save: boolean
  texts: {
    modes: [string, string]
    discard: string
    discard_lock: string
    pending_notice: string
    saveTitle: string
    saveName: string
    saveNamePlaceholder: string
    saveNote: string
    saveButton: { label: string; icon: string }
    saveHelp: string
    savePendingBadge: string
    saveDiscardLabel: string
    saveDiscardHelp: string
  }
}

export type SaveNotice = { text: string; kind: 'success' | 'info' | 'warning' | 'error'; icon?: string }

export type SaveReply = {
  saved?: boolean
  revision_id?: string
  revision_no?: number
  notice?: SaveNotice | null
  warning?: SaveNotice | null
  refusal?: { code: string; text: string }
}

export const EDITS_KEY = 'scenario-edits'

export function useScenarioEdits(revision: string | null, enabled: boolean) {
  return useQuery({
    queryKey: [EDITS_KEY, revision],
    queryFn: () => getJson<ScenarioEditsState>(`/scenario-edits/state${revision ? `?source=revision:${revision}` : ''}`),
    staleTime: 0,
    enabled,
  })
}

/** 불러오기 앞 확인이 필요한가 — 저장하지 않은 편집이나 적용 전 편집이 있으면(지금 `unsaved or pending_edits`). */
export function needsDiscard(state: ScenarioEditsState | undefined): boolean {
  return state ? state.unsaved || state.pending.length > 0 : false
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', 'X-Capa-Tab': tabMark() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json().catch(() => null)) as (Envelope<T> & { error?: string; message?: string }) | null
  if (!response.ok || !parsed) throw new ApiError(response.status, 'http', parsed?.error ?? null, parsed?.message ?? null)
  return parsed.data
}

/** 그 탭의 두 책 편집본을 버린다 — 확인 칸을 체크한 불러오기가 리비전을 바꾸기 전에. 편집 화면 질의를 다시 열게 비운다. */
export async function discardScenarioEdits(queryClient: QueryClient): Promise<void> {
  await post<{ discarded: boolean }>('/scenario-edits/discard', {})
  forgetEditCopies(queryClient)
}

export function saveScenarioRevision(
  revision: string | null,
  period: readonly [number, number] | null,
  fields: { name: string; note: string; discard_confirmed: boolean },
): Promise<SaveReply> {
  return post<SaveReply>('/scenario-edits/revision', {
    ...fields,
    ...(revision ? { source: `revision:${revision}` } : {}),
    ...(period ? { from: String(period[0]), to: String(period[1]) } : {}),
  })
}

/** 서버 편집본 번호를 쥔 질의(생산 계획 편집본 · 기준 정보 화면 값)를 버린다 — 다음에 그 화면이 새 번호로 다시 연다. */
export function forgetEditCopies(queryClient: QueryClient): void {
  void queryClient.resetQueries({ queryKey: ['load_conversion', 'ws'] })
  void queryClient.invalidateQueries({ queryKey: ['load_conversion'] })
  void queryClient.invalidateQueries({ queryKey: ['reference_data'] })
  void queryClient.invalidateQueries({ queryKey: [EDITS_KEY] })
}

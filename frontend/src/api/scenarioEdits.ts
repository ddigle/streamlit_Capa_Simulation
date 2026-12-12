// Purpose: 사이드바 시나리오 팝업의 편집본 창구 — 이 탭의 저장하지 않은 편집 · 적용 전 편집(서버가 두 책을 함께 본다 — api/scenario_save.py), 「변경을 버리고 불러오기」 의 버리기, 불러오기 확인(보내는 중인 칸 고침이 닿은 뒤) · 불러온 리비전으로 서기(열린 편집 표가 새 바탕을 받는다), 「새 리비전 저장」(두 화면 편집을 한 리비전에).
// 글은 서버가 짓는다(결정 4).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { settleAllSenders } from '../grid/history/sender.ts'
import { appStore } from '../state/app.ts'
import { draftTicket, noteDraftHeader } from '../state/draftSource.ts'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from './client.ts'
import { fetchActivation, type Activation } from './scenarioMgmt.ts'
import { newIdempotencyKey } from './write.ts'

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
    /** 「편집 되돌리기」 단추 글 · 풍선 · 끝낸 알림(저장하지 않은 편집이 있을 때만). */
    reset?: string
    reset_help?: string
    reset_done?: string
  }
}

export type SaveNotice = { text: string; kind: 'success' | 'info' | 'warning' | 'error'; icon?: string; goto?: string[] | null; target?: string[] | null }

export type SaveReply = {
  /** 저장한 리비전 위에 서버가 새로 연 생산 계획 편집본 꼬리(글 표 없음). */
  ws?: Record<string, unknown>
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
  const ticket = draftTicket()
  const response = await fetch(`${API_PREFIX}${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    // 요청 하나에 열쇠 하나 — 같은 열쇠로 다시 오면 서버가 쓰지 않고 첫 답을 준다(write_gate.idempotent).
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders(), 'Idempotency-Key': newIdempotencyKey() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  noteDraftHeader(response, ticket)
  const parsed = (await response.json().catch(() => null)) as (Envelope<T> & { error?: string; message?: string }) | null
  if (!response.ok || !parsed) throw new ApiError(response.status, 'http', parsed?.error ?? null, parsed?.message ?? null)
  return parsed.data
}

/** 그 탭의 두 책 편집본을 버린다 — 확인 칸을 체크한 불러오기가 리비전을 바꾸기 전에 · 「편집 되돌리기」. 편집 화면 질의를 다시 열게
 *  비운다(forgetEditCopies). */
export async function discardScenarioEdits(queryClient: QueryClient): Promise<void> {
  await post<{ discarded: boolean }>('/scenario-edits/discard', {})
  forgetEditCopies(queryClient)
}

/** 리비전 프리셋에 실을 표준 목표 여섯 칸(B04 — 그 탭이 표준 목표 화면에서 푼 값, 열지 않았으면 null = 불러온 프리셋 그대로). */
export type StandardTargetPreset = {
  start: string | null
  end: string | null
  processes: string[]
  show_detail: boolean
  detail_level: string
  output_metric: string
}

export function saveScenarioRevision(
  revision: string | null,
  period: readonly [number, number] | null,
  fields: {
    name: string
    note: string
    discard_confirmed: boolean
    standard_target?: StandardTargetPreset | null
    /** HOME 판정 대상 포함 목록(이 탭 값 — 새 리비전 프리셋 공정 필터). null 이면 불러온 프리셋 그대로. */
    include?: readonly string[] | null
  },
): Promise<SaveReply> {
  return post<SaveReply>('/scenario-edits/revision', {
    ...fields,
    ...(revision ? { source: `revision:${revision}` } : {}),
    ...(period ? { from: String(period[0]), to: String(period[1]) } : {}),
  })
}

/** 불러오기 확인 창구를 부른다 — 열린 편집 표가 보내는 중인 칸 고침이 서버에 닿은 뒤에 묻는다(닿기 전이면 서버가 그 고침을 버릴 편집으로
 *  보지 못해 확인 없이 불러오고, 늦게 닿은 고침이 다시 연 표에는 없는 적용 전 편집으로 남는다). 그 사이 닿은 고침으로 서버가 확인 없는
 *  불러오기를 거절하면(unsaved_edits) 편집 상태를 다시 받아 「변경을 버리고 불러오기」 확인 칸이 서게 하고 거절을 그대로 던진다.
 *  기다리는 동안 누른 자리가 걷혔으면(팝업을 닫음 · 화면을 옮김 — `wanted` 가 거짓) 묻지 않고 null 이다 — 걷은 뒤 고친 칸까지 늦은
 *  「변경을 버리고 불러오기」 가 버리지 않게. */
export async function confirmLoad(
  queryClient: QueryClient,
  scenario: string | null,
  revision: string,
  discard: boolean,
  wanted: () => boolean = () => true,
): Promise<Activation | null> {
  await settleAllSenders()
  if (!wanted()) return null
  try {
    return await fetchActivation(scenario, revision, discard)
  } catch (error) {
    if (error instanceof ApiError && error.code === 'unsaved_edits') void queryClient.invalidateQueries({ queryKey: [EDITS_KEY] })
    throw error
  }
}

/** 불러오기(확인 창구 통과)가 탭을 그 리비전에 세운다 — 리비전 · 조회기간을 바꾸고, 열린 편집 표(기준 정보 · 생산 계획)가 쥔 편집본
 *  번호를 버려 새 바탕으로 다시 열게 한다(기준 정보 표는 불러오기 횟수 loads 를 듣는다). 버리기를 부르지 않은 불러오기도 같다 — 서버에
 *  버릴 편집이 없다는 답은 화면이 쥔 번호가 살아 있다는 뜻이 아니다(서버가 다시 섰다 · 다른 리비전을 보는 사이 서버가 그 편집본을
 *  닫았다). 설비 편집 세대(editsGen)는 올리지 않는다 — 설비 화면의 적용 전 편집은 시나리오 불러오기가 버릴 것이 아니다. */
export function activateLoaded(queryClient: QueryClient, loaded: { revision_id: string; period: readonly [number, number] }): void {
  appStore.getState().activate(loaded.revision_id, loaded.period)
  dropEditQueries(queryClient)
}

/** 서버가 그 탭의 시나리오 편집본을 버렸거나 저장으로 비웠다(버리기 · 「새 리비전 저장」 · 편집본을 버린 등록 · 편집본 수명) — 그 번호를
 *  쥔 질의(생산 계획 편집본 · 기준 정보 화면 값)를 버려 다음에 그 화면이 새 번호로 다시 연다. `keep` 리비전의 생산 계획 편집본(저장이
 *  서버에서 새로 연 것)은 남긴다. 다시 받기(reset)로 옛 리비전 편집본을 서버에 다시 열게 하지 않는다 — 그 사이 그 번호로 나간 화면 요청이
 *  404 를 받는다. 설비 편집 세대(editsGen)는 올리지 않는다 — 이 길들은 설비 편집본을 건드리지 않으므로 가용설비 현황의 적용 전
 *  칸(설비 마스터)이 보통 불러오기처럼 남는다. 설비 편집본도 버린 길(편집본 수명)은 따로 올린다. */
export function forgetEditCopies(queryClient: QueryClient, keep?: string | null): void {
  // 기준 정보 편집 표는 편집본 번호를 쥐고 있다 — 같은 리비전으로 다시 불러와도 새 번호로 다시 열게 한다.
  appStore.getState().bumpBooks()
  dropEditQueries(queryClient, keep)
}

function dropEditQueries(queryClient: QueryClient, keep?: string | null): void {
  // 생산 계획 질의는 편집본 번호가 키에 들어 있다 — 낡은 번호로 다시 받지 않게 버리기만 한다(다음 그리기가 새 번호로 연다).
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] === 'load_conversion' && !(query.queryKey[1] === 'ws' && query.queryKey[2] === keep),
  })
  // 기준 정보 화면 값은 그 리비전 편집본을 연다 — 지금 리비전(저장이면 새 리비전) 것만 다시 받는다. 옛 리비전 키로 다시 받으면
  // 탭마다 하나인 편집본에서 저장이 새로 연 편집본을 버린다.
  const current = keep ?? appStore.getState().revision
  void queryClient.invalidateQueries({
    predicate: (query) => query.queryKey[0] === 'reference_data' && (query.queryKey[1] !== 'view' || query.queryKey[2] === current),
  })
  void queryClient.invalidateQueries({ queryKey: [EDITS_KEY] })
}

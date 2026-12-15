// Purpose: 설비 시나리오 쓰기 · 사이드바 설비 시나리오 팝업 · 미저장 표지 창구 부르기(서버 api/equipment_scenario_tools.py).
// 확인 글 · 값 줄 · 풍선 · 잠금 까닭은 서버가 짓고(결정 4), 쓰기는 그 확인 글을 정한 값(token)을 돌려보낸다 — 그 사이 바뀌면
// 서버가 쓰지 않고 「확인한 뒤 … 바뀌어」 글로 거절한다. 쓰기마다 누름 하나에 Idempotency-Key 하나(같은 누름 거름).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { alertsStore, currentPage } from '../state/alerts.ts'
import { appStore } from '../state/app.ts'
import { ApiError, getJson } from './client.ts'
import { discardEquipmentEdits, fetchEquipmentActivation, noticeAlert, type Notice } from './scenarioMgmt.ts'
import { lostAnswer, newIdempotencyKey, sendJson } from './write.ts'

export type Pair = { scenario: string; revision: string | null } | null
export type IconLine = { icon?: string; text: string }

export type LegacyLocked = { kind: 'legacy'; mark: IconLine; button: string; icon: string; help: string }
export type ErrorTool = { kind: 'error'; text: string }

export type RestoreTool =
  | { kind: 'latest'; captions: string[] }
  | { kind: 'nothing'; captions: string[] }
  | LegacyLocked
  | ErrorTool
  | {
      kind: 'ready'
      value_line: string
      confirm: string
      help: string
      help_locked: string
      token: string
      fields: { name: string; name_placeholder: string; name_max: number; note: string; saved_by: string }
      button: string
    }

export type BranchTool =
  | ErrorTool
  | { kind: 'ready'; value_line: string; help: string; fields: { name: string; name_placeholder: string; created_by: string }; button: string }

export type PublishToken = { revision: string; release_no: number; latest: string | null; latest_no: number | null }
export type PublishTool =
  | ErrorTool
  | {
      kind: 'ready'
      lines: IconLine[]
      disabled: boolean
      help: string
      token: PublishToken
      fields: { released_by: string; note: string }
      button: string
    }

export type ClearToken = { scenario: string; latest: string | null; latest_no: number | null }
export type ClearTool =
  | LegacyLocked
  | {
      kind: 'ready'
      value_line: string
      confirm: string
      help: string
      help_locked: string
      token: ClearToken
      fields: { note: string; saved_by: string }
      button: string
    }

export type LegacyToken = { count: number; trace_no: number; dropped: number }
export type LegacyTool =
  | { kind: 'view'; line: IconLine }
  | { kind: 'error'; line: IconLine; text: string }
  | { kind: 'blocked'; line: IconLine; mark: IconLine; button: string; help: string }
  | { kind: 'ready'; line: IconLine; confirm: string; button: string; help: string; help_locked: string; token: LegacyToken }

export type EquipmentTools = {
  can_change: boolean
  can_publish: boolean
  legacy: LegacyTool | null
  scenario: {
    id: string
    name: string
    latest: string | null
    latest_no: number | null
    clear: ClearTool | null
    clearable: boolean
    /** 확인 체크를 켠 채 쥔 값(clear_seen)을 실어 물었고 그 사이 최신이 바뀌었으면 체크가 풀린 까닭 한 줄(지금 clear_layout_unchecked_notice). */
    clear_unchecked?: string | null
  } | null
  revision: {
    id: string
    no: number
    name: string
    name_help: string
    name_max: number
    restore: RestoreTool | null
    branch: BranchTool | null
    publish: PublishTool | null
  } | null
  texts: Record<string, string>
}

function pairText(pair: Pair): string | null {
  return pair ? `${pair.scenario}:${pair.revision ?? ''}` : null
}

export const TOOLS_KEY = ['scenario_management', 'equipment-tools'] as const

/** 탭 쓰기 팝오버의 확인 글. `clearSeen` 은 다시 받는 순간에 읽는다(질의 키 밖) — 「배치 차이 모두 지우기」 확인 체크를 켠 채
 *  쥔 값이 있으면 실어, 그 사이 최신이 바뀌었으면 체크가 풀린 까닭을 받는다(지금 회차가 앞 회차 체크 값으로 짓는 한 줄).
 *  `onAnswer` 는 새로 받은 답마다(캐시에서 다시 꺼낸 답이 아니라) 부른다 — 실어 보낸 체크 값과 함께. */
export function useEquipmentTools(
  pair: Pair,
  scenario: string | null,
  revision: string | null,
  enabled: boolean,
  version: number,
  clearSeen: () => ClearToken | null = () => null,
  onAnswer?: (answer: EquipmentTools, sent: ClearToken | null) => void,
) {
  return useQuery({
    queryKey: [...TOOLS_KEY, pairText(pair), scenario, revision, version],
    queryFn: async () => {
      const params = new URLSearchParams()
      if (scenario) params.set('scenario', scenario)
      if (revision) params.set('revision', revision)
      const seen = clearSeen()
      if (seen) params.set('clear_seen', JSON.stringify(seen))
      const answer = await getJson<EquipmentTools>(`/equipment-scenarios/tools?${params.toString()}`)
      onAnswer?.(answer, seen)
      return answer
    },
    enabled: enabled && Boolean(scenario),
    staleTime: 0,
    // 같은 시나리오의 앞 답은 새 답이 올 때까지 쥔다 — 남의 저장으로 리비전 기본값(최신)이 바뀌어 질의 키가 바뀌어도 고른 시나리오 줄
    // 팝오버(배치 차이 모두 지우기)가 걷혔다 다시 서지 않고 연 채 남는다(지금 st.popover 는 회차를 지나도 열린 채).
    placeholderData: (previous) => (previous?.scenario?.id === scenario ? previous : undefined),
  })
}

export type WriteReply = {
  notices: Notice[]
  follow: { scenario_id: string; schedule_revision_id: string } | null
  pick_revision: string | null
  /** 탭의 고르기에 둘 설비 시나리오(되살리기). */
  pick_scenario?: string
  gone?: boolean
  name?: string
  created?: string
}

/** 실패의 `lost` 는 서버 답을 받지 못한 것이다(api/lostAnswer — 서버가 받아 썼는지 모름). 서버가 답한 거절이면 없다. */
export type WriteOutcome = { ok: true; reply: WriteReply } | { ok: false; message: string; code: string | null; lost?: boolean }

/** 쓰기 하나 — 고칠 수 있는 거절(200 + refused)과 4xx 봉투 거절을 모두 { ok: false, message } 로 돌려준다. */
export async function sendEquipmentWrite(path: string, body: unknown, key: string = newIdempotencyKey()): Promise<WriteOutcome> {
  try {
    const answer = await sendJson<WriteReply & { refused?: { code: string; message: string; status: number } }>('POST', path, body, key)
    if (!answer.ok) return { ok: false, message: answer.message ?? '요청이 실패했습니다.', code: answer.code }
    if (answer.data.refused) return { ok: false, message: answer.data.refused.message, code: answer.data.refused.code }
    return { ok: true, reply: answer.data }
  } catch (error) {
    const message = error instanceof ApiError ? (error.detail ?? '요청이 실패했습니다.') : '요청이 실패했습니다.'
    return { ok: false, message, code: null, lost: lostAnswer(error) }
  }
}

// --------------------------------------------------------------------------- 사이드바 팝업 · 미저장 표지
export type PopupRevision = { id: string; label: string; caption: string }
export type EquipmentPopupData = {
  title: string
  icon: string
  empty: string | null
  head: { text: string; badge: { text: string; color: string } | null } | null
  modes: string[]
  open_mode: string
  unsaved: boolean
  load?: {
    scenarios: { id: string; label: string }[]
    picked: string
    revisions: PopupRevision[]
    seed: string | null
    count_line: string | null
    no_revisions: string | null
    discard: string | null
    /** 확인 체크 이름(서버 편집 미저장이 없어도 — Space 층 사용 초안만 있을 때). */
    discard_label?: string
    /** 공식 설비 시나리오 id — 층 사용 초안은 공식에서만 산다(가정을 고르면 버림 확인). */
    official_scenario?: string | null
    /** 층 사용 초안이 있고 가정 시나리오를 고른 회차의 한 줄(지금 FLOOR_DRAFT_DISCARD_NOTE). */
    floor_draft_note?: string
    discard_help: string | null
    no_revisions_help: string | null
    texts: { scenario: string; revision: string; load: string }
  }
  save?: {
    empty: string | null
    stale: string | null
    refusal: string | null
    load_latest: { label: string; scenario_id: string; schedule_revision_id: string; help: string } | null
    button: string
    has_changes: boolean
    help: string
    note_placeholder: string
    saved_by_placeholder: string
  }
}

export function useEquipmentPopup(pair: Pair, scenario: string | null, screen: string, version: number) {
  return useQuery({
    queryKey: ['equipment', 'popup', pairText(pair), scenario, screen, version],
    queryFn: () => {
      const params = new URLSearchParams({ screen })
      if (scenario) params.set('scenario', scenario)
      return getJson<EquipmentPopupData>(`/equipment-scenarios/popup?${params.toString()}`)
    },
    staleTime: 0,
  })
}

export type EquipmentUnsaved = {
  unsaved: boolean
  count: number
  badge: { text: string; color: string } | null
  suffix: string | null
  locked_mark: string
}

export const UNSAVED_KEY = ['equipment', 'unsaved'] as const

/** 그 탭의 설비 편집 미저장 표지 — 설비 시나리오 줄을 세우는 화면에서만 묻는다. 편집 · 버리기 · 저장 뒤 `noteEquipmentEdits` 가 낡힌다. */
export function useEquipmentUnsaved(pair: Pair, enabled: boolean) {
  return useQuery({
    queryKey: [...UNSAVED_KEY, pairText(pair)],
    queryFn: () => getJson<EquipmentUnsaved>('/equipment-scenarios/unsaved'),
    enabled,
    staleTime: 30_000,
  })
}

/** 설비 편집본(설비 마스터 · Space 배치)이 미저장 ↔ 저장됨으로 바뀐 때 — 사이드바 줄 배지 · 머리 띠 꼬리를 다시 묻게 한다. */
export function noteEquipmentEdits(queryClient: QueryClient): void {
  void queryClient.invalidateQueries({ queryKey: [...UNSAVED_KEY] })
  // 시나리오 관리 · Space 의 「변경을 버리고 불러오기」 판정(…/edits)도 같은 미저장 셈이다.
  void queryClient.invalidateQueries({ queryKey: ['scenario_management', 'equipment-edits'] })
  // 보관 잠금(저장하지 않은 편집이 든 시나리오)도 같은 셈이다 — api/equipmentArchive.ts ARCHIVE_KEY.
  void queryClient.invalidateQueries({ queryKey: ['scenario_management', 'equipment-archive'] })
}

// 쌍을 바꿔도 다시 받지 않는 질의(신원 · 가이드).
const PAIR_STABLE_KEYS = new Set(['me', 'guide'])

/** 서버가 돌려준 옮길 쌍(follow)으로 이 탭의 쌍을 바꾸고, 쌍을 읽는 질의(껍데기 설비 줄 · 머리 띠 · 설비 화면 · 계산)를 낡힌다. */
export function followPair(
  queryClient: QueryClient,
  follow: { scenario_id: string; schedule_revision_id: string } | null | undefined,
): void {
  if (!follow) return
  adoptPair(queryClient, { scenario: follow.scenario_id, revision: follow.schedule_revision_id })
}

/** 같은 쌍을 버릴 편집 없이 다시 불러왔다 — 쌍 · 편집 세대가 그대로라 설비 마스터가 다시 짓지 않으므로 쥔 편집본 번호를 다시 열게 알린다.
 *  서버에 버릴 편집이 없다는 답은 그 번호가 살아 있다는 뜻이 아니다(서버가 다시 섬) — 살아 있으면 같은 편집본이 와 적용 전 편집이 남는다. */
export const EQUIPMENT_RELOADED_EVENT = 'capa-equipment-pair-reloaded'

/** 쌍을 옮긴다 — 미저장 편집을 버리라고 했으면 서버 편집본을 먼저 버리고, 설비 화면 · 계산 값을 새 쌍으로 다시 받게 한다
 *  (사이드바 팝업 「불러오기」 · 「최신 rN 불러오기(변경 버림)」 과 설비 마스터 저장 구획의 같은 단추 — 지금 select_equipment_scenario). */
export async function moveEquipmentPair(
  queryClient: QueryClient,
  scenario: string,
  revision: string | null,
  discard: boolean,
  /** 서버가 옮길 쌍을 받아 준 뒤 · 쌍을 바꾸기 전에 부른다(옮긴 쌍으로 다시 받는 화면보다 먼저 — 층 사용 초안 버리기). */
  beforeMove?: () => void,
): Promise<void> {
  const done = await fetchEquipmentActivation(scenario, revision)
  beforeMove?.()
  if (discard) {
    await discardEquipmentEdits(done.scenario_id)
    appStore.getState().bumpEdits()
  }
  const held = appStore.getState().equipment
  appStore.getState().setEquipment({ scenario: done.scenario_id, revision: done.schedule_revision_id })
  if (!discard && held?.scenario === done.scenario_id && held.revision === done.schedule_revision_id) {
    window.dispatchEvent(new Event(EQUIPMENT_RELOADED_EVENT))
  }
  await queryClient.invalidateQueries({ predicate: (query) => !PAIR_STABLE_KEYS.has(String(query.queryKey[0])) })
  alertsStore.getState().ingest(done.notices.map(noticeAlert), currentPage())
}

/** 이 탭의 쌍을 바꾸고 쌍을 읽는 질의를 낡힌다(제 저장 뒤 옮김 · 서버가 합쳐지지 않는 쌍을 옮김 — state/pairMove.ts). */
export function adoptPair(queryClient: QueryClient, pair: { scenario: string; revision: string | null }): void {
  appStore.getState().setEquipment(pair)
  void queryClient.invalidateQueries({ predicate: (query) => !PAIR_STABLE_KEYS.has(String(query.queryKey[0])) })
}

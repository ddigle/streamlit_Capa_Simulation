// Purpose: 시나리오 관리 · 사이드바 조건 팝업 창구 부르기(질의 키는 frontend.md 5장 꼴 — [화면, 갈래, …조건]).
// 읽기는 TanStack
// Query, 쓰기는 postJson(거절 본문의 글을 ApiError 에 싣는다). 서버가 지은 글 · 표 칸을 그대로 받는다(결정 4).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, getJson } from './client.ts'
import type { AlertNote, Blocks, Cell, Meta, TableBlock } from './types.ts'
import { newIdempotencyKey } from './write.ts'

export type Source = { revision: string | null; period: readonly [number, number] | null }

export function sourceQuery(source: Source, extra?: Record<string, string | null | undefined>): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', `revision:${source.revision}`)
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const [name, value] of Object.entries(extra ?? {})) if (value) params.set(name, value)
  const text = params.toString()
  return text ? `?${text}` : ''
}

export async function postJson<T>(path: string, body: unknown, source?: Source): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}${source ? sourceQuery(source) : ''}`, {
    method: 'POST',
    credentials: 'same-origin',
    // 요청 하나에 열쇠 하나 — 같은 열쇠로 다시 오면 서버가 쓰지 않고 첫 답을 준다(write_gate.idempotent).
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders(), 'Idempotency-Key': newIdempotencyKey() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json().catch(() => null)) as
    | {
        data: T & { refused?: { code: string; message: string; status: number } }
        error?: string
        message?: string
        failure?: { kind?: unknown; line?: unknown } | null
      }
    | null
  if (!response.ok || !parsed) {
    // 창구가 처리 못 한 오류 봉투(code 'unhandled')는 그 오류 종류 · 첫 줄도 싣는다 — 목록 맞추기(POST 읽기 질의)가 그 화면 멈춤 판을 세운다.
    const raw = parsed?.failure && typeof parsed.failure === 'object' ? parsed.failure : null
    const failure = raw && typeof raw.kind === 'string' ? { kind: raw.kind, line: typeof raw.line === 'string' ? raw.line : '' } : null
    throw new ApiError(response.status, 'http', parsed?.error ?? null, parsed?.message ?? null, failure)
  }
  // 사용자가 고칠 수 있는 거절은 200 + refused(곁 거부 글) — 화면은 ApiError 로 받아 그 글을 그린다.
  const refused = parsed.data?.refused
  if (refused) throw new ApiError(refused.status, 'http', refused.code, refused.message)
  return parsed.data
}

export type Notice = {
  kind: 'success' | 'info' | 'warning' | 'error'
  text: string
  place?: 'beside'
  goto?: string[] | null
  target?: string[] | null
  /** 등록부 코드(없으면 갈래 코드 FL-01 ~ 04) — 예 등록 뒤 업무 키 충돌 SC-04. */
  code?: string
  /** Alarm 줄에서 펼쳐 볼 표(지금 queue_flash tables). */
  tables?: AlertNote['tables']
}

export type TableData = { columns: { name: string; label: string; px?: number; help?: string }[]; rows: Cell[][]; csv?: TableBlock['csv'] }

export type ListBlock = TableData & {
  ids: string[]
  marks: { saved?: string; place?: number; problem?: string }[]
  codes: Record<string, string>
  orderToken: string
  open: string | null
}

export type RevisionsBlock = TableData & {
  ids: string[]
  marks: { saved?: string; problem?: string }[]
  owner: string
  title: string
  sub: string
  picked: string | null
  archive_confirm: string
}

export type NameEdit = { seen: string; text: string }

export type ListDraft = {
  scenarios: Record<string, NameEdit>
  revisions: Record<string, NameEdit>
  order: string[] | null
  order_base: string[] | null
  opened: string | null
  picked: string | null
}

export const EMPTY_DRAFT: ListDraft = { scenarios: {}, revisions: {}, order: null, order_base: null, opened: null, picked: null }

export type ChangeLine = { kind: 'scenario' | 'revision'; id: string; label: string; before: string; after: string; problem?: string; mark?: string; note?: string }
export type Changes = {
  counts: { scenario: number; order: number; revision: number; blocked: number }
  groups: { id: string; name: string; lines: ChangeLine[] }[]
  order: { moved: number; problem?: string }
}

export type ScreenUi = {
  tabs: string[]
  modes: string[]
  sides: string[]
  can: { list_edit: boolean; official: boolean; archive: boolean; delete: boolean; create: boolean }
  texts: Record<string, string> & { clone_fields: Record<string, string> }
}

export type ScenarioView = {
  blocks: Blocks
  draft: ListDraft
  changes: Changes
  pending: number
  official_lock: OfficialLock
  ui: ScreenUi
  loaded: { scenario_id: string; revision_id: string; scenario_name: string; revision_no: number } | null
  meta: Meta
}

export type OfficialLock = { scenario_id: string; help: string } | null

export type ListView = {
  blocks: Blocks
  draft: ListDraft
  changes: Changes
  pending: number
  gone: number
  official_lock: OfficialLock
}

export function useScenarioView(source: Source, enabled: boolean) {
  return useQuery({
    queryKey: ['scenario_management', 'view', source.revision],
    queryFn: () => getJson<ScenarioView>(`/views/scenario-management${sourceQuery({ revision: source.revision, period: null })}`),
    enabled,
    staleTime: 30_000,
  })
}

/** 목록 초안 맞추기 — 초안이 바뀔 때마다(이름 · 차례 · 연 줄 · 고른 리비전) 서버가 맞춘 표 · 수 · 막힘을 준다. */
export function useListView(source: Source, draft: ListDraft, enabled: boolean, version: number) {
  return useQuery({
    queryKey: ['scenario_management', 'list', source.revision, draft, version],
    queryFn: () => postJson<ListView>('/scenario-mgmt/list', { draft }, { revision: source.revision, period: null }),
    enabled,
    placeholderData: (previous) => previous,
    staleTime: 30_000,
  })
}

export type HistoryView = { blocks: Blocks }
export function useHistory(enabled: boolean, version: number) {
  return useQuery({
    queryKey: ['scenario_management', 'history', version],
    queryFn: () => getJson<HistoryView>('/scenario-mgmt/history'),
    enabled,
  })
}

export type ArchivedView = { items: { id: string; name: string }[]; chosen: string | null; scope: string | null; confirm: string | null }
export function useArchived(chosen: string | null, enabled: boolean, version: number) {
  return useQuery({
    queryKey: ['scenario_management', 'archived', chosen, version],
    queryFn: () => getJson<ArchivedView>(`/scenario-mgmt/archived${chosen ? `?scenario=${encodeURIComponent(chosen)}` : ''}`),
    enabled,
    placeholderData: (previous) => previous,
  })
}

export type OfficialView = {
  scenario_id: string
  revision_id: string
  current: { head: string; line: string; name: string } | null
  next: { head: string; line: string }
  same: boolean
  virtual_warning: string | null
  default_name: string
  expected_latest_release_no: number
}
export function useOfficialPreview(target: { scenario: string; revision: string } | null) {
  return useQuery({
    queryKey: ['scenario_management', 'official', target?.scenario, target?.revision],
    queryFn: () =>
      getJson<OfficialView>(
        `/scenario-mgmt/official/preview?scenario=${encodeURIComponent(target?.scenario ?? '')}&revision=${encodeURIComponent(target?.revision ?? '')}`,
      ),
    enabled: target !== null,
    staleTime: 0,
    gcTime: 0,
  })
}

export type CheckTable = TableData & { index: number; title: string; shown: number; total: number }
export type CheckGroup = {
  key: string
  level: string
  level_label: string | null
  title: string
  count: number | null
  count_text: string
  subtitle: string
  tip: string | null
  rules: boolean
  has_rows: boolean
  tables: CheckTable[]
  arrival: { path: string; key: string; value: string | null; tab: boolean } | null
}
export type InputCheck = {
  scenario_id: string
  revision_id: string
  head: string
  calculation: { text: string; tone: string }
  stopped: boolean
  groups: CheckGroup[]
}
export function useInputCheck(target: { scenario: string; revision: string } | null) {
  return useQuery({
    queryKey: ['scenario_management', 'input_check', target?.scenario, target?.revision],
    queryFn: () =>
      getJson<InputCheck>(
        `/scenario-mgmt/input-check?scenario=${encodeURIComponent(target?.scenario ?? '')}&revision=${encodeURIComponent(target?.revision ?? '')}`,
      ),
    enabled: target !== null,
    staleTime: 5 * 60_000,
  })
}

export type WideView = { caption: string; table: TableData & { height: number } }
export function useWide(target: { scenario: string; revision: string; group: string; table: number } | null) {
  return useQuery({
    queryKey: ['scenario_management', 'wide', target],
    queryFn: () =>
      getJson<WideView>(
        `/scenario-mgmt/input-check/wide?scenario=${encodeURIComponent(target?.scenario ?? '')}&revision=${encodeURIComponent(target?.revision ?? '')}&group=${encodeURIComponent(target?.group ?? '')}&table=${target?.table ?? 0}`,
      ),
    enabled: target !== null,
  })
}

export function checkCsvHref(scenario: string, revision: string, group: string, table: number): string {
  return `${API_PREFIX}/scenario-mgmt/input-check.csv?scenario=${encodeURIComponent(scenario)}&revision=${encodeURIComponent(revision)}&group=${encodeURIComponent(group)}&table=${table}`
}

export type Activation = { scenario_id: string; revision_id: string; period: [number, number]; notices: Notice[] }
/** 불러오기 전 확인 — `discard` 는 「변경을 버리고 불러오기」 를 체크한 누름(없이 버릴 것을 쥔 탭이면 서버가 거절한다 — 화면이 낡은
 *  상태로 확인을 건너뛰어도 리비전만 바뀌어 편집 화면이 409 에 멈추지 않게). */
export function fetchActivation(scenario: string | null, revision: string, discard = false): Promise<Activation> {
  const query = new URLSearchParams({ revision })
  if (scenario) query.set('scenario', scenario)
  if (discard) query.set('discard', '1')
  return getJson<Activation>(`/scenario-mgmt/activation?${query.toString()}`)
}

export type ShiftSources = { scenarios: { id: string; name: string }[]; revisions: { id: string; label: string }[]; seed: string | null }
export function useShiftSources(source: Source, scenario: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['scenario_management', 'shift_sources', source.revision, scenario],
    queryFn: () => getJson<ShiftSources>(`/scenario-mgmt/shift/sources${sourceQuery({ revision: source.revision, period: null }, { scenario })}`),
    enabled,
    placeholderData: (previous) => previous,
  })
}

export type ShiftPreview = {
  revision_id: string
  years: number
  before: string
  after: string
  table: TableData
  provenance: string
  default_name: string
  virtual_count: number
}
export function useShiftPreview(revision: string | null, years: number) {
  return useQuery({
    queryKey: ['scenario_management', 'shift_preview', revision, years],
    queryFn: () => getJson<ShiftPreview>(`/scenario-mgmt/shift/preview?revision=${encodeURIComponent(revision ?? '')}&years=${years}`),
    enabled: revision !== null,
    placeholderData: (previous) => previous,
  })
}

export function useCloneCaption(source: Source, enabled: boolean) {
  return useQuery({
    queryKey: ['scenario_management', 'clone', source.revision],
    queryFn: () => getJson<{ caption: string }>(`/scenario-mgmt/clone${sourceQuery({ revision: source.revision, period: null })}`),
    enabled,
  })
}

export type EquipmentView = {
  blocks: Blocks
  empty?: string
  scenarios: { id: string; name: string }[]
  picked?: string
  revisions?: { id: string; label: string; no: number }[]
  revision_default?: string | null
  count_line?: string
  empty_revisions?: string | null
  loaded?: { scenario_id: string | null; schedule_revision_id: string | null }
  texts?: Record<string, string>
  /** 두 표 도구 막대의 CSV 내려받기를 세우나(서버가 화면 등급으로 — 설비 화면 내려받기, 관리자부터). */
  export?: boolean
}
export function equipmentPair(pair: { scenario: string; revision: string | null } | null): string | null {
  return pair ? `${pair.scenario}:${pair.revision ?? ''}` : null
}
/** 설비 시나리오 탭 화면 값 창구 주소 — 표 CSV 도 같은 주소로 그 표를 다시 짓는다. */
export function equipmentViewPath(pair: { scenario: string; revision: string | null } | null, picked: string | null): string {
  const eq = equipmentPair(pair)
  const query = new URLSearchParams()
  if (eq) query.set('eq', eq)
  if (picked) query.set('scenario', picked)
  const text = query.toString()
  return `/views/scenario-management/equipment${text ? `?${text}` : ''}`
}
export function useEquipmentView(pair: { scenario: string; revision: string | null } | null, picked: string | null, enabled: boolean, version: number) {
  const eq = equipmentPair(pair)
  return useQuery({
    queryKey: ['scenario_management', 'equipment', eq, picked, version],
    queryFn: () => getJson<EquipmentView>(equipmentViewPath(pair, picked)),
    enabled,
    placeholderData: (previous) => previous,
  })
}

export type EquipmentActivation = { scenario_id: string; schedule_revision_id: string | null; label: string; notices: Notice[] }
export type EquipmentEdits = { unsaved: boolean; discard: string; discard_help: string }

/** 그 탭의 저장하지 않은 설비 편집(설비 마스터 · Space 배치)이나 입력 비가동(Preference)이 있나 — 「이 리비전 불러오기」 확인 칸. */
export function useEquipmentEdits(enabled: boolean) {
  return useQuery({
    queryKey: ['scenario_management', 'equipment-edits'],
    queryFn: () => getJson<EquipmentEdits>('/equipment-scenarios/edits'),
    staleTime: 0,
    enabled,
  })
}

/** 확인한 불러오기가 쌍을 바꾸기 전에 설비 편집을 버린다. 옮길 설비 시나리오가 다르면 서버가 입력 비가동 초안도 함께 버린다. */
export function discardEquipmentEdits(scenario: string): Promise<{ discarded: boolean }> {
  return postJson<{ discarded: boolean }>(`/equipment-scenarios/edits/discard?${new URLSearchParams({ scenario }).toString()}`, {})
}

export function fetchEquipmentActivation(scenario: string, revision: string | null): Promise<EquipmentActivation> {
  const query = new URLSearchParams({ scenario })
  if (revision) query.set('revision', revision)
  return getJson<EquipmentActivation>(`/equipment-scenarios/activation?${query.toString()}`)
}

export type ScenarioPicker = {
  title: string
  mode: string
  head: { text: string; badge: { text: string; color: string } | null } | null
  head_empty: string
  empty: string | null
  scenarios: { id: string; label: string }[]
  picked: string | null
  revisions: { id: string; label: string; caption: string }[]
  seed: string | null
  no_revisions: string | null
  texts: Record<string, string>
}
export function useScenarioPicker(source: Source, scenario: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['shell', 'scenario_picker', source.revision, scenario],
    queryFn: () => getJson<ScenarioPicker>(`/shell/scenario-picker${sourceQuery({ revision: source.revision, period: null }, { scenario })}`),
    enabled,
    placeholderData: (previous) => previous,
    staleTime: 0,
  })
}

export type PeriodBounds = { title: string; bounds: [number, number]; this_month: number }
export function usePeriodBounds(source: Source, enabled: boolean) {
  return useQuery({
    queryKey: ['shell', 'period_bounds', source.revision],
    queryFn: () => getJson<PeriodBounds>(`/shell/period-bounds${sourceQuery({ revision: source.revision, period: null })}`),
    enabled,
  })
}

const LEVEL: Record<Notice['kind'], AlertNote['level']> = { success: 'info', info: 'info', warning: 'check', error: 'error' }
const CODE: Record<Notice['kind'], string> = { success: 'FL-01', info: 'FL-02', warning: 'FL-03', error: 'FL-04' }

/** 동작 결과 한 줄 → 알림창 사건 알림(FL-01 ~ 04 — 지금 queue_flash 의 코드). 짧은 글은 앞 60자. 탭 길(goto — 탭 이름 ·
 *  화면 주소 · 안쪽 탭 길)이 있으면 그 화면이 「그 화면으로」 의 주소이고, 대상(target — 시나리오 · 리비전)은 줄이 들고 다니다
 *  누를 때 그 화면 「점검」 칸으로 간다(지금 queue_flash goto · target). */
export function noticeAlert(notice: Notice): AlertNote {
  const short = notice.text.length > 60 ? `${notice.text.slice(0, 59)}…` : notice.text
  const note: AlertNote = { code: notice.code ?? CODE[notice.kind], kind: 'event', level: LEVEL[notice.kind], short: short.split('\n')[0] ?? short, full: notice.text }
  if (notice.tables?.length) note.tables = notice.tables
  const href = notice.goto?.[1]
  if (href) {
    note.href = href
    // 줄의 화면 칸 — 탭 길의 화면 이름(사이드바 저장처럼 다른 화면에서 낸 경고도 「시나리오 관리」).
    if (notice.goto?.[0]) note.page = notice.goto[0]
  }
  const [scenario, revision] = notice.target ?? []
  if (href && scenario && revision) note.target = { kind: CHECK_TARGET_KIND, scenario, revision }
  return note
}

/** 경고 줄 대상의 받는 쪽 이름 — 시나리오 관리 목록 관리 「점검」 칸(지금 scenario_list_state.CHECK_TARGET_KIND). */
export const CHECK_TARGET_KIND = 'check'

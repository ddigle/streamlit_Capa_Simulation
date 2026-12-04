// Purpose: 「HOME 설정」 창구 — 읽기 하나(F01)와 쓰기(F02 ~ F14).
// 질의 키는 여기 한 곳에서 짓는다(frontend 5장 — 쓴 조건을 키에).
// 쓰기 답은 saved · unchanged 둘이고 거절(403 등급 · 409 겹침 · 422 값)은 ApiError 의 detail 글을 그린다. 저장 뒤에는
// 이 창구와 공용 프로필을 읽는 화면 값(HOME · Static Capa 등)을 다시 받게 한다(낡은 판정 기준이 남지 않게).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, getJson } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote } from '../../api/types.ts'
import { invalidateSharedData } from '../../api/queries.ts'
import { sourceText } from '../../state/draftSource.ts'

export type Toggles = { past: boolean; edp: boolean; execution: boolean }

export type TabText = { icon: string; label: string }
export type Option = { value: string; label: string }
export type Notice = { icon: string; text: string }

export type Texts = Record<string, unknown> & {
  title: string
  box_help: string
  pending_help: string
  stopped_help: string
  tabs: TabText[]
  shared_save_help: string
  note_label: string
  dimension: string
}

export type Threshold = {
  version: number
  caption: string
  secure: number
  warning: number
  monthly: [number | null, number | null][]
  outside: { count: number; label: string } | null
}
export type Monthly = {
  version: number
  caption: string
  values: number[]
  hidden: { label: string; help: string } | null
}
export type ExecutionRow = { month: number | null; process: string | null; delta: number | null; note: string }
export type Execution = { version: number; caption: string; rows: ExecutionRow[] }
export type Summary = { version: number; caption: string; note: string }
export type Top5 = { version: number; caption: string; min: number; max: number }
export type KeyProcess = {
  version: number
  caption: string
  presets: { name: string; processes: string[] }[]
  default: string | null
  options: { value: string; label: string; absent: boolean }[]
  values: { name: string; text: string }[]
}
export type ProcessGroupRow = { process: string; label: string; group: string | null; absent: boolean }
export type ProcessGroup = { version: number; caption: string; groups: string[]; rows: ProcessGroupRow[]; has_absent: boolean }
export type Revision = { id: string; label: string }
export type Scenario = { id: string; name: string }
export type Comparison = {
  version: number
  scenarios: Scenario[]
  scenario_id: string | null
  revision_id: string | null
  revisions: Revision[]
  filled: boolean
  note: { label: string; text: string; help: string | null } | null
}
export type MainCase = {
  case_no: number
  head: string
  seen: [string | null, string | null]
  scenario_id: string | null
  revision_id: string | null
  revisions: Revision[]
  filled: boolean
  vanished: boolean
  error: string | null
}
export type MainCases = {
  version: number
  caption: string
  official: string
  scenarios: Scenario[]
  unset: string
  cases: MainCase[]
  overlaps: string[]
}
export type PastTable = {
  name: string
  title: string
  icon: string
  columns: string[]
  caption: string
  /** 칸을 편 회차의 알림(PA-01 — 되돌릴 수 없는 덮어쓰기와 이 표의 양식 규칙). */
  opening: AlertNote
  count: number
  rows: (string | number | null)[][]
}

/** 붙여넣기 칸 작업 줄의 「CSV 양식 다운로드」 주소(저장본 · 비면 예시 행 — 지금 past_table_csv). */
export function pastTemplateHref(table: string): string {
  return `${API_PREFIX}/profiles/past-data/template.csv?table=${encodeURIComponent(table)}`
}
export type Past = { version: number; caption: string; tables: PastTable[] }

export type SettingsData = {
  read_only: boolean
  stopped: string | null
  /** 공용 프로필을 읽지 못한 팝업(HM-01 — 마크 · 알림). 있으면 다른 칸은 없다. */
  error?: { code: string; mark: string; next: string | null; message: string; note: AlertNote }
  texts: Texts
  inputs: { months: number[]; month_labels: string[]; processes: Option[]; notices: Notice[] }
  threshold: Threshold
  advance_load: Monthly
  advance_shipment: Monthly
  execution: Execution
  summary: Summary
  top5: Top5
  key_process: KeyProcess
  process_group: ProcessGroup
  comparison: Comparison
  main_cases: MainCases
  past: Past
  toggles: Toggles
  blocks: Record<string, unknown>
  meta: { today: string; period: [number, number]; revision: string | null }
}

export type SaveAnswer = { status: 'saved' | 'unchanged'; message: string; version: number; target?: string | null; pair?: (string | null)[] }

function query(source: Source, toggles: Toggles | null): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (toggles) {
    params.set('past', toggles.past ? '1' : '0')
    params.set('edp', toggles.edp ? '1' : '0')
    params.set('execution', toggles.execution ? '1' : '0')
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** 질의 키 — 쓴 조건(리비전 · 조회기간 · 토글)을 모두 싣는다. 저장 뒤 지우기는 머리 ['home', 'settings'] 로 한꺼번에. */
export function settingsKey(source: Source, toggles: Toggles | null) {
  return ['home', 'settings', source.revision, source.period, toggles] as const
}

export function useHomeSettings(source: Source, toggles: Toggles | null, enabled: boolean) {
  return useQuery({
    queryKey: settingsKey(source, toggles),
    queryFn: () => getJson<SettingsData>(`/home/settings${query(source, toggles)}`),
    // 팝업을 열 때마다 다시 확인한다 — 남의 저장을 놓치지 않게(지금 「팝업 본문이 공용 저장값을 다시 읽는다」).
    staleTime: 0,
    enabled,
  })
}

export type BoxData = { read_only: boolean; texts: Pick<Texts, 'title' | 'box_help' | 'pending_help' | 'stopped_help'> }

/** 상자 글만(계산 없음) — 재료를 받기 전에도 상자 풍선이 서게. */
export function useHomeSettingsBox() {
  return useQuery({
    queryKey: ['home', 'settings', 'box'],
    queryFn: () => getJson<BoxData>('/home/settings?part=box'),
    staleTime: Infinity,
  })
}

/** 쓰기 하나 — PUT/POST JSON. 거절이면 ApiError(detail = 서버 글). */
export async function send<T = SaveAnswer>(method: 'PUT' | 'POST', path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(payload),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let body: { data?: T; error?: unknown; message?: unknown } = {}
  try {
    body = (await response.json()) as typeof body
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  if (!response.ok) {
    throw new ApiError(
      response.status,
      'http',
      typeof body.error === 'string' ? body.error : null,
      typeof body.message === 'string' ? body.message : null,
    )
  }
  return body.data as T
}

/** 저장 뒤 — 공용 판정 기준을 읽는 화면 모두(HOME · Static Capa · 산출 결과 확보율 · 그림 …)를 다시 받게 한다. */
export async function afterSave(client: QueryClient): Promise<void> {
  await invalidateSharedData(client)
}

export function refusalText(error: unknown, fallback: string): string {
  if (error instanceof ApiError && error.detail) return error.detail
  return fallback
}

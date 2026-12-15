// Purpose: 표준 목표 창구 — 화면 값 묶음 · 주차 CSV · 양식 CSV · 붙여넣기 저장 · 비우기.
// 질의 키는 여기 한 곳에서 짓는다
// (TanStack Query 키 꼴: [화면, 'view', 리비전, 조회기간, 화면 값, 공용 공정] — 빠뜨리면 낡은 결과가 조용히 보인다, state 9-3).
// 공용 공정은 화면 값 묶음에 넣지 않는다 — 주차 표와 그 CSV 만 싣고, 양식 · 붙여넣기 · 비우기는 카드 값만 싣는다.
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, getJson } from '../../api/client.ts'
import { RECHECK_MS, type Source, type ViewData } from '../../api/queries.ts'
import type { AlertNote, Cell, TableBlock } from '../../api/types.ts'
import { sourceText } from '../../state/draftSource.ts'
import type { ProcessView } from './SharedProcess.tsx'

export const SCREEN = 'standard_target_capa'
const BASE = '/views/standard-target'

/** 브라우저가 든 화면 값(결정 7). null = 싣지 않음 — 서버가 연 리비전 프리셋(없으면 화면 기본값)으로 채운다. */
export type Conditions = {
  start: string | null
  end: string | null
  processes: string[] | null
  metric: string | null
  detail: boolean | null
  level: string | null
  pkg: boolean
  page: number
  logic: (string | null)[]
}

export const EMPTY_CONDITIONS: Conditions = {
  start: null,
  end: null,
  processes: null,
  metric: null,
  detail: null,
  level: null,
  pkg: false,
  page: 0,
  logic: [],
}

export type Option = { value: string; label: string }

/** 화면들이 같이 쓰는 공용 공정(다른 화면에서 고른 값)과 그 값을 고른 화면 이름. */
export type SharedAsk = { processes: readonly string[]; origin: string }
export const NO_SHARED: SharedAsk = { processes: [], origin: '' }

export type WeekTable = {
  columns: { name: string; label: string }[]
  weeks: { name: string; label: string }[]
  rows: { cells: string[]; values: string[]; group: number; boundary: number | null }[]
  page: { index: number; options: string[] } | null
  widths: number[]
  empty?: string
}

export type SmallTable = {
  columns: { name: string; label: string; align?: 'left' | 'right'; help?: string; kind?: string }[]
  rows: Cell[][]
  height?: 'content' | number
  csv?: TableBlock['csv']
}

export type ChainLink = {
  field: string
  label: string
  options: Option[]
  value: string | null
  disabled: boolean
  help: string | null
  placeholder: string
}

export type MetricItem = { label: string; value: string }

export type Body =
  | { kind: 'error' }
  | { kind: 'empty'; heading: string; line: string }
  | {
      kind: 'weekly'
      heading: string
      csv: { name: string }
      missing: SmallTable | null
      table: WeekTable
    }
  | {
      kind: 'logic'
      heading: string
      chain?: ChainLink[]
      empty?: string
      error?: ErrorBlock
      result?: {
        heading: string
        metrics: MetricItem[][]
        formula: string
        share: MetricItem[]
        contribution_heading: string
        contribution_caption: string
        contribution: SmallTable
      }
    }

export type ErrorBlock = { code: string; message: string; mark: string | null; next: string | null; line: string | null }

export type PresetFields = {
  start: string | null
  end: string | null
  processes: string[]
  show_detail: boolean
  detail_level: string
  output_metric: string
}

export type Texts = Record<
  | 'paste_title'
  | 'paste_opening'
  | 'paste_text_label'
  | 'paste_apply'
  | 'template'
  | 'paste_empty_why'
  | 'clear_title'
  | 'clear_opening'
  | 'clear_confirm'
  | 'clear_confirm_help'
  | 'csv'
  | 'missing_title'
  | 'missing_help',
  string
>

export type TargetView = {
  preset?: PresetFields
  card?: { label: string; icon: string }
  texts: Texts
  dates?: { label: string; start: string; end: string; min: string; max: string }
  /** 자료 달 범위(YYYYMM 둘 — RQ_UPEH). 조회일 범위 끝 = 조회기간 ∩ 이 범위 — 다시 받는 동안 새 주차 열 뼈대 판정(conditions.weekDates)이 쓴다. */
  data_months?: [number, number]
  filter?: {
    label: string
    /** 이름 줄 끝 풍선 — 조회 조건의 「공정」(공용 거름)과 가르는 글. */
    help: string
    placeholder: string
    options: Option[]
    selected: string[]
    public_default: string[]
    override: boolean
    badge: { text: string; color: string }
    caption: string
    restore: string
    /** 고르기 판 「선택 해제」 단추 글. */
    clear: string
  }
  output?: { label: string; options: string[]; value: string; help: string }
  detail?: { label: string; value: boolean; shown: boolean }
  level?: { label: string; options: Option[]; value: string; shown: boolean }
  pkg?: { label: string; value: boolean; shown: boolean }
  actions?: {
    shown: boolean
    paste: { label: string; icon: string }
    clear: { label: string; icon: string; disabled: boolean; help: string | null }
  }
  exceptions?: { label: string }
  /** 사이드바 「공정」 줄과 판 글(공용 공정 — 지금 앱에 짝 없음). */
  process?: ProcessView
  body: Body
}

export type TargetData = ViewData & { view: TargetView }

/** 화면 값 → 질의 칸. 싣지 않은 칸(null)은 빼서 서버가 프리셋으로 채우게 한다. */
export function conditionParams(values: Conditions): Record<string, string> {
  const out: Record<string, string> = {}
  if (values.start) out.start = values.start
  if (values.end) out.end = values.end
  if (values.processes !== null) out.processes = JSON.stringify(values.processes)
  if (values.metric) out.metric = values.metric
  if (values.detail !== null) out.detail = values.detail ? '1' : '0'
  if (values.level) out.level = values.level
  if (values.pkg) out.pkg = '1'
  if (values.page) out.page = String(values.page)
  if (values.logic.some((item) => item !== null)) out.logic = JSON.stringify(values.logic)
  return out
}

export function queryText(source: Source, extra: Record<string, string>, shared: SharedAsk = NO_SHARED): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const [name, value] of Object.entries(extra)) params.set(name, value)
  for (const process of shared.processes) params.append('process', process)
  if (shared.processes.length && shared.origin) params.set('origin', shared.origin)
  const text = params.toString()
  return text ? `?${text}` : ''
}

export function targetKey(source: Source, values: Conditions, shared: SharedAsk = NO_SHARED) {
  return [SCREEN, 'view', source.revision, source.period, conditionParams(values), shared] as const
}

export function useTargetView(source: Source, values: Conditions, shared: SharedAsk, enabled: boolean) {
  return useQuery({
    queryKey: targetKey(source, values, shared),
    queryFn: () => getJson<TargetData>(`${BASE}${queryText(source, conditionParams(values), shared)}`),
    staleTime: RECHECK_MS,
    enabled,
    // 화면 값을 바꾸는 동안 앞 결과를 그대로 두고 새 결과로 갈아 끼운다(지금 앱처럼 화면이 비지 않는다).
    placeholderData: (previous) => previous,
  })
}

export function weeklyCsvHref(source: Source, values: Conditions, shared: SharedAsk): string {
  return `${API_PREFIX}${BASE}/weekly.csv${queryText(source, conditionParams(values), shared)}`
}

export function templateCsvHref(source: Source, values: Conditions): string {
  return `${API_PREFIX}${BASE}/template.csv${queryText(source, conditionParams(values))}`
}

export type WriteAnswer = { ok: boolean; note?: AlertNote; template?: string; rows?: number }

/** 쓰기 · 창 열기 창구 — 거절(422 의 FL-04 알림)도 답으로 받는다. 그 밖의 거절은 ApiError. */
async function call(method: 'GET' | 'POST', path: string, body?: unknown): Promise<WriteAnswer> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      ...capaHeaders(),
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: body === undefined ? null : JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json()) as { data?: WriteAnswer; error?: string; message?: string }
  if (response.ok || (response.status === 422 && parsed.data)) return parsed.data ?? { ok: false }
  throw new ApiError(response.status, 'http', parsed.error ?? null, parsed.message ?? null)
}

export function openPasteForm(source: Source, values: Conditions): Promise<WriteAnswer> {
  return call('GET', `${BASE}/availability/form${queryText(source, conditionParams(values))}`)
}

export function openClearForm(source: Source, values: Conditions): Promise<WriteAnswer> {
  return call('GET', `${BASE}/availability/clear-form${queryText(source, conditionParams(values))}`)
}

export function savePaste(source: Source, values: Conditions, text: string, key: string): Promise<WriteAnswer> {
  return call('POST', `${BASE}/availability${queryText(source, conditionParams(values))}`, { text, key })
}

export function clearSaved(source: Source, values: Conditions, key: string): Promise<WriteAnswer> {
  return call('POST', `${BASE}/availability/clear${queryText(source, conditionParams(values))}`, {
    confirmed: true,
    key,
  })
}

/** 멱등 키 하나(같은 누름을 두 번 보내도 한 번 쓴다 — 지금 세대 칸 `write_once_value` 의 짝). */
export function writeKey(): string {
  return crypto.randomUUID().replaceAll('-', '')
}

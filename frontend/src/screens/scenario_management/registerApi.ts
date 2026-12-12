// Purpose: 시나리오 관리 「DB 등록」 탭 창구 부르기 — 탭 값(원천 종류 · 칸 글 · AD-04) · DB 목록 조회 · 검색 · 고르기 · DB 저장 · 원천 CSV 올림(본문 = 파일 바이트) · 놓기 · 저장.
// 글 · 표 칸은 서버가 짓는다(결정 4).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, getJson } from '../../api/client.ts'
import type { Notice } from '../../api/scenarioMgmt.ts'
import type { AlertNote, Cell } from '../../api/types.ts'

export type RegisterFields = { code: string; source_name: string; scenario_name: string; revision_name: string; registered_at: string; note: string }

export type RegisterTexts = {
  route_label: string
  routes: string[]
  db: {
    date_label: string
    default_window: [string, string]
    query: string
    query_locked: string | null
    /** 조회 중 글 — `{label}` 자리에 「시작 ~ 끝」(지금 QueryWindow.label). */
    query_spinner: string
    empty: string
    search_label: string
    search_help: string
    scope_label: string
    scopes: string[]
    busy_label: string
    hidden_label: string
    hidden_value: string
    hidden_help: string
    list_height: number
    row_height: number
    reset: string
    detail_label: string
    detail_help: string
    detail_empty: string
    /** 상세 조회 기간이 빈 저장의 기본 창 — 원천 DB 등록시점 앞 · 뒤 날 수(저장 중 글의 기간만 짓는다). */
    detail_days: [number, number]
    fields: RegisterFields
    save: string
    save_locked: string | null
    unsavable: string
    /** 저장 중 글 — `{label}` · `{days}`. */
    spinner: string
  }
  csv: {
    upload_label: string
    limit_mb: number
    limit_text: string
    fields: RegisterFields
    save: string
    no_file: string
    unreadable: string
    no_pick: string
    unsavable: string
    too_large: string
    spinner: string
  }
  revision_default: string
  registered_at_placeholder: string
  registered_at_pattern: string
  registered_at_error: string
}

export type Prefill = { simulation_code: string; source_name: string; scenario_name: string; revision_name: string; registered_at: string; note: string }

export type Inspected = {
  file_id: string
  file_name: string
  size: number
  refusal?: string
  value_line?: string
  table?: { columns: { name: string; label: string }[]; rows: Cell[][] }
  codes?: string[]
  pick?: number | null
  prefill?: Record<string, Prefill>
  savable?: Record<string, boolean>
  rows?: Record<string, number>
}

export type RegisterTab = {
  blocks: Record<string, { items: AlertNote[] }>
  texts: RegisterTexts
  extra_chip: { text: string; help: string } | null
  held: Inspected | null
  /** 서버가 이 탭의 DB 목록 칸을 쥐었나(새로고침 앞 조회가 남았나). */
  listed?: boolean
}

/** DB 목록 한 벌 — 서버가 그 탭의 조회 결과를 쥐고 검색 · 표시 범위로 좁혀 낸다(지금 _render_catalog_list). */
export type Listing = {
  caption: string
  window: [string, string]
  keyword: string
  scope: string
  /** 찾기 칸 · 표시 범위가 작업 줄에 서나(조회 결과에 행이 있을 때). */
  searchable: boolean
  /** 빈 목록 글(기간에 없음 · 검색 결과 없음) — 표 대신. */
  empty: string | null
  table: { columns: { name: string; label: string }[]; rows: Cell[][] } | null
  signatures: string[]
  savable: boolean[]
  /** 행이 많을 때 행 수 표지 값(「3,001행 — 많음」). */
  busy: string | null
  /** 고른 행의 지금 자리 — 검색에 가려졌으면 null 이고 `hidden`. */
  picked: number | null
  hidden: boolean
}

/** 행 고르기 답 — 새로 고른 행(`fresh`)이면 등록 칸 처음 값 · 상세 조회 기본 창 · 등록일 값 줄. */
export type Picked = {
  signature: string
  savable: boolean
  fresh: boolean
  prefill?: Prefill
  detail?: [string, string] | null
  span_line?: string | null
}

export const REGISTER_KEY = ['scenario_management', 'register'] as const

export function useRegisterTab(enabled: boolean) {
  return useQuery({ queryKey: REGISTER_KEY, queryFn: () => getJson<RegisterTab>('/scenario-mgmt/register'), staleTime: 30_000, enabled })
}

/** 원천 CSV 올림 — 본문은 파일 바이트 그대로(지금 업로드 칸이 서버에 보내는 것과 같은 한 벌). 질의의 `modified`(파일 수정
 * 시각 — 밀리초)는 리비전 메모의 원천 파일 기록이고, 브라우저가 주지 않으면 싣지 않는다(서버가 「모름」 으로 적음). */
export async function inspectCsv(file: File): Promise<Inspected> {
  const modified = Number.isFinite(file.lastModified) && file.lastModified > 0 ? `&modified=${Math.trunc(file.lastModified)}` : ''
  const response = await fetch(`${API_PREFIX}/scenario-mgmt/register/csv/inspect?name=${encodeURIComponent(file.name)}${modified}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'text/csv', ...capaHeaders() },
    body: file,
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json().catch(() => null)) as { data: Inspected; error?: string; message?: string } | null
  if (!response.ok || !parsed) throw new ApiError(response.status, 'http', parsed?.error ?? null, parsed?.message ?? null)
  return parsed.data
}

/** CSV 저장 답 — `discarded_edit` 는 새 리비전을 올리며 서버가 이 탭의 시나리오 편집본을 버렸나(지금 finish_registration 의 활성화). */
export type Saved = { scenario_id: string; revision_id: string; period: [number, number]; notices: Notice[]; discarded_edit?: boolean }

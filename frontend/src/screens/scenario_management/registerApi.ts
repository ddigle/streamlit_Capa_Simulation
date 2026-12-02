// Purpose: 시나리오 관리 「DB 등록」 탭 창구 부르기 — 탭 값(원천 종류 · 칸 글 · AD-04) · DB 목록 조회 · 원천 CSV 올림(본문 = 파일 바이트) · 놓기 · 저장.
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
    empty: string
    detail_label: string
    detail_help: string
    detail_empty: string
    fields: RegisterFields
    save: string
    save_locked: string | null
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
}

export const REGISTER_KEY = ['scenario_management', 'register'] as const

export function useRegisterTab(enabled: boolean) {
  return useQuery({ queryKey: REGISTER_KEY, queryFn: () => getJson<RegisterTab>('/scenario-mgmt/register'), staleTime: 30_000, enabled })
}

/** 원천 CSV 올림 — 본문은 파일 바이트 그대로(지금 업로드 칸이 서버에 보내는 것과 같은 한 벌). */
export async function inspectCsv(file: File): Promise<Inspected> {
  const response = await fetch(`${API_PREFIX}/scenario-mgmt/register/csv/inspect?name=${encodeURIComponent(file.name)}`, {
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

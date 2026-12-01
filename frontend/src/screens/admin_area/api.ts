// Admin Area 창구 부르기 — 화면 값 묶음 · 진단 · 쓰기(이 화면 안에만 둔다 — space/api.ts 와 같은 결).
// 질의 키는 frontend.md 5장 꼴 [화면, 갈래]. 쓰기가 되면 Admin 묶음과 계산 · 껍데기 질의를 다시 묻게 한다 —
// 표시명 · 표시순서 · 라인 그룹 · 부하 예외는 모든 계산 화면이 읽는 공용 설정이다(설계 shell 3-6).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { API_PREFIX, ApiError, getJson, tabMark, type Envelope } from '../../api/client.ts'
import type { AlertNote, Blocks } from '../../api/types.ts'

export const SCREEN = 'admin_area'
export const ADMIN_KEY = [SCREEN, 'view'] as const
export const DIAG_KEY = [SCREEN, 'diag'] as const

export type RawTable = {
  columns: { name: string; label: string }[]
  rows: (string | number | null | { value: string | number | null; text: string })[][]
}

export type AdminView = { blocks: Blocks; meta: { today: string | null } }

export function useAdminView() {
  return useQuery({
    queryKey: ADMIN_KEY,
    queryFn: () => getJson<AdminView>('/views/admin-area'),
    staleTime: 30_000,
    retry: (count, error) => !(error instanceof ApiError && error.status === 403) && count < 2,
  })
}

export type Section = { visible: boolean } & Record<string, unknown>
export type Diag = { blocks: { 'admin_area/diag': Record<'audit' | 'bdq' | 'sync' | 'modules', Section> } }

export function useAdminDiag(enabled: boolean) {
  return useQuery({
    queryKey: DIAG_KEY,
    queryFn: () => getJson<Diag>('/admin/diag'),
    staleTime: 30_000,
    enabled,
    retry: false,
  })
}

export type WriteAnswer = {
  ok: boolean
  status: number
  message: string
  data: Record<string, unknown> | null
}

/** 쓰기 한 번 — 봉투를 풀어 성공 · 거절(글)을 돌려준다. 판 머리가 없으면 「서버가 바뀌었다」. */
export async function send(method: 'POST' | 'PUT' | 'DELETE', path: string, body: unknown): Promise<WriteAnswer> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', 'X-Capa-Tab': tabMark() },
    body: JSON.stringify(body ?? {}),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json()) as Envelope<Record<string, unknown> | null> & { message?: string }
  if (!response.ok) {
    return { ok: false, status: response.status, message: parsed.message ?? `HTTP ${response.status}`, data: null }
  }
  const data = parsed.data ?? {}
  return { ok: true, status: response.status, message: String(data.message ?? ''), data }
}

/** 공용 설정을 바꾼 뒤 — Admin 묶음 · 계산 화면 · 껍데기 상태를 낡게 한다(목록 · 나 · Guide 는 그대로). */
export function invalidateAfterWrite(client: QueryClient): void {
  void client.invalidateQueries({
    predicate: (query) => {
      const head = query.queryKey[0]
      if (head === 'me' || head === 'guide') return false
      if (head === 'shell') return query.queryKey[1] === 'status'
      return true
    },
  })
}

export function block<T>(blocks: Blocks | undefined, name: string): T | undefined {
  return blocks?.[name] as T | undefined
}

export function alertsOf(blocks: Blocks | undefined, name: string): AlertNote[] {
  return block<{ items: AlertNote[] }>(blocks, name)?.items ?? []
}

export function fileHref(path: string): string {
  return `${API_PREFIX}${path}`
}

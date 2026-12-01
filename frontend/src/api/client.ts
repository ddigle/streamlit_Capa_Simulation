// 창구 받기 감싸개 — 같은 출처 · 쿠키는 브라우저가 싣는다. 응답 봉투 {data, alerts, versions} 를 푼다.
// 판 머리(X-Capa-Api)가 없거나 JSON 이 아니면 「서버가 바뀌었다」 로 읽는다(되돌린 날 모르는 GET 에 HTML 200 이 오는 자리).
import { useQuery } from '@tanstack/react-query'

export const API_PREFIX = '/api/v1'
const TAB_KEY = 'capa-tab-id'
const TAB_HEADER = 'X-Capa-Tab'

export type Envelope<T> = { data: T; alerts: unknown[]; versions: Record<string, unknown> }

export class ApiError extends Error {
  readonly status: number
  readonly kind: 'http' | 'not-api'
  /** 창구 거절 본문의 코드 · 사람이 읽는 글(봉투 꼴 `{error, message}` — 없으면 null). */
  readonly code: string | null
  readonly detail: string | null

  constructor(status: number, kind: 'http' | 'not-api', code: string | null = null, detail: string | null = null) {
    super(`${kind}:${status}`)
    this.status = status
    this.kind = kind
    this.code = code
    this.detail = detail
  }
}

/** 거절 본문({data: null, error, message})을 읽는다 — JSON 이 아니거나 꼴이 다르면 둘 다 null. */
async function refusalOf(response: Response): Promise<{ code: string | null; detail: string | null }> {
  try {
    const body = (await response.json()) as { error?: unknown; message?: unknown }
    return {
      code: typeof body.error === 'string' ? body.error : null,
      detail: typeof body.message === 'string' ? body.message : null,
    }
  } catch {
    return { code: null, detail: null }
  }
}

let memoryTab: string | null = null

/** 브라우저 탭 하나의 표지(sessionStorage) — 감사 · 편집본 열쇠용. 신원이 아니다. */
export function tabMark(): string {
  try {
    const known = window.sessionStorage.getItem(TAB_KEY)
    if (known) return known
    const made = crypto.randomUUID().replaceAll('-', '')
    window.sessionStorage.setItem(TAB_KEY, made)
    return made
  } catch {
    memoryTab ??= crypto.randomUUID().replaceAll('-', '')
    return memoryTab
  }
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json', [TAB_HEADER]: tabMark() },
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  if (!response.ok) {
    const { code, detail } = await refusalOf(response)
    throw new ApiError(response.status, 'http', code, detail)
  }
  const body = (await response.json()) as Envelope<T>
  return body.data
}

export type Me = {
  signed_in: boolean
  loginid: string | null
  name: string | null
  dept: string | null
  grade: 'viewer' | 'editor' | 'manager' | 'developer'
  grade_label: string
  unrestricted: boolean
  sign_in_ended: string | null
  sso: 'off' | 'on' | 'broken'
  operational: boolean
  tab: string | null
}

export function useMe() {
  return useQuery({ queryKey: ['me'], queryFn: () => getJson<Me>('/me'), staleTime: Infinity })
}

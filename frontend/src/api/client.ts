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

const EQUIPMENT_HEADER = 'X-Capa-Eq'
let equipmentPairText: string | null = null

/** 고른 설비 시나리오 쌍(결정 7 — id 둘)을 모든 창구 요청에 싣는다(서버 `EquipmentPairGate` — 꼴 「시나리오:리비전」).
 *  null 이면 싣지 않는다 — 서버가 새 세션 기본값(최신 공식 발행)을 연다. */
export function setEquipmentPairHeader(pair: { scenario: string; revision: string | null } | null): void {
  equipmentPairText = pair ? `${pair.scenario}:${pair.revision ?? ''}` : null
}

/** 머리를 싣지 못하는 내려받기 주소(<a download>)에 붙일 질의 `eq_pair` 값(고른 쌍이 없으면 null). */
export function equipmentPairParam(): string | null {
  return equipmentPairText
}

/** 창구 요청 공통 머리 — 탭 표지 · 고른 설비 시나리오 쌍. */
export function capaHeaders(): Record<string, string> {
  const headers: Record<string, string> = { [TAB_HEADER]: tabMark() }
  if (equipmentPairText) headers[EQUIPMENT_HEADER] = equipmentPairText
  return headers
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json', ...capaHeaders() },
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

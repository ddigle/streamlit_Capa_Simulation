// 쓰기 창구 부르기 — 같은 출처 · 탭 표지 · 같은 요청 거름 열쇠(Idempotency-Key)를 싣는다. 거절(4xx)도 봉투를 풀어
// 돌려준다 — 쓰기 거절은 화면이 알림 · 곁 한 줄 · 적어 둔 답변으로 그려야 해서 예외로 던지지 않는다.
// 판 머리(X-Capa-Api)가 없거나 JSON 이 아니면 「서버가 바뀌었다」 로 읽고 ApiError 를 던진다.
import { API_PREFIX, ApiError, tabMark, type Envelope } from './client.ts'

export type WriteAnswer<T> = {
  ok: boolean
  status: number
  data: T
  /** 거절 코드 · 사람이 읽는 글(봉투 꼴 `{error, message}` — 성공이면 null). */
  code: string | null
  message: string | null
}

/** 누름 하나 · 폼 한 세대에 열쇠 하나 — 같은 열쇠로 다시 보내면 서버가 쓰지 않고 첫 답을 준다. */
export function newIdempotencyKey(): string {
  return `k-${crypto.randomUUID().replaceAll('-', '')}`
}

export async function sendJson<T>(
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  body: unknown,
  idempotencyKey: string,
): Promise<WriteAnswer<T>> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-Capa-Tab': tabMark(),
      'Idempotency-Key': idempotencyKey,
    },
    body: body === undefined ? null : JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let parsed: (Envelope<T> & { error?: unknown; message?: unknown }) | null = null
  try {
    parsed = (await response.json()) as Envelope<T> & { error?: unknown; message?: unknown }
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  return {
    ok: response.ok,
    status: response.status,
    data: (parsed.data ?? ({} as T)) as T,
    code: typeof parsed.error === 'string' ? parsed.error : null,
    message: typeof parsed.message === 'string' ? parsed.message : null,
  }
}

/** 거절도 봉투로 받는 읽기 — 막힘(403 멈춤 글)처럼 거절 자체가 화면 장면인 창구가 쓴다. */
export async function fetchAnswer<T>(path: string): Promise<WriteAnswer<T>> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'X-Capa-Tab': tabMark() },
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let parsed: (Envelope<T> & { error?: unknown; message?: unknown }) | null = null
  try {
    parsed = (await response.json()) as Envelope<T> & { error?: unknown; message?: unknown }
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  return {
    ok: response.ok,
    status: response.status,
    data: (parsed.data ?? ({} as T)) as T,
    code: typeof parsed.error === 'string' ? parsed.error : null,
    message: typeof parsed.message === 'string' ? parsed.message : null,
  }
}

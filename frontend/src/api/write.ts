// Purpose: 쓰기 창구 부르기 — 같은 출처 · 탭 표지 · 같은 요청 거름 열쇠(Idempotency-Key)를 싣는다.
// 거절도 봉투를 풀어
// 돌려준다 — 쓰기 거절은 화면이 알림 · 곁 한 줄 · 적어 둔 답변으로 그려야 해서 예외로 던지지 않는다. 업무 규칙 거절은
// 200 답의 `data.refusal`({code, text} — 생산 계획과 같은 꼴), 낡은 판 · 겹침 · 꼴 · 등급은 4xx 봉투 `{error, message}` 다 —
// 둘 다 ok=false 로 읽는다. 판 머리(X-Capa-Api)가 없거나 JSON 이 아니면 「서버가 바뀌었다」 로 읽고 ApiError 를 던진다.
import { notePairMove } from '../state/pairMove.ts'
import { API_PREFIX, ApiError, capaHeaders, type Envelope } from './client.ts'

export type WriteAnswer<T> = {
  ok: boolean
  status: number
  data: T
  /** 거절 코드 · 사람이 읽는 글(4xx 봉투 `{error, message}` 또는 200 답의 `data.refusal` — 성공이면 null). */
  code: string | null
  message: string | null
}

/** 200 답에 실린 업무 규칙 거절(`data.refusal`) — 꼴이 다르면 null. */
export function refusalIn(data: unknown): { code: string; text: string } | null {
  if (!data || typeof data !== 'object') return null
  const refusal = (data as { refusal?: unknown }).refusal
  if (!refusal || typeof refusal !== 'object') return null
  const { code, text } = refusal as { code?: unknown; text?: unknown }
  return typeof code === 'string' && typeof text === 'string' ? { code, text } : null
}

function answerOf<T>(response: Response, parsed: Envelope<T> & { error?: unknown; message?: unknown }): WriteAnswer<T> {
  const refusal = refusalIn(parsed.data)
  return {
    ok: response.ok && refusal === null,
    status: response.status,
    data: (parsed.data ?? ({} as T)) as T,
    code: typeof parsed.error === 'string' ? parsed.error : (refusal?.code ?? null),
    message: typeof parsed.message === 'string' ? parsed.message : (refusal?.text ?? null),
  }
}

/** 누름 하나 · 폼 한 세대에 열쇠 하나 — 같은 열쇠로 다시 보내면 서버가 쓰지 않고 첫 답을 준다. */
export function newIdempotencyKey(): string {
  return `k-${crypto.randomUUID().replaceAll('-', '')}`
}

/** 서버 답을 받지 못한 실패인가(api/lostAnswer LostAnswerError — 서버가 받아 썼는지 모름). */
export function lostAnswer(error: unknown): boolean {
  return error instanceof ApiError && error.kind === 'lost'
}

/** 다시 누를 쓰기의 열쇠 — 보낸 내용(글)과 그 열쇠를 든다. 같은 내용이면 같은 열쇠, 바뀌었으면 새 열쇠다. 답을 받지 못한 누름
 *  (`settle(true)`)만 열쇠를 남기고, 서버가 답했으면(쓴 답 · 거절) 놓아 다음 누름은 새 열쇠다 — 서버는 쓴 답만 열쇠에 남겨(api/write_gate)
 *  같은 열쇠로 다시 오면 쓰지 않고 첫 답을 준다. 든 자리(저장 구획 · 팝오버)가 내려가면 함께 사라진다. */
export class ResendKey {
  private held: { key: string; content: string } | null = null

  take(content: string): string {
    const key = this.held?.content === content ? this.held.key : newIdempotencyKey()
    this.held = { key, content }
    return key
  }

  settle(lost: boolean): void {
    if (!lost) this.held = null
  }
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
      ...capaHeaders(),
      'Idempotency-Key': idempotencyKey,
    },
    body: body === undefined ? null : JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  notePairMove(response)
  let parsed: (Envelope<T> & { error?: unknown; message?: unknown }) | null = null
  try {
    parsed = (await response.json()) as Envelope<T> & { error?: unknown; message?: unknown }
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  return answerOf(response, parsed)
}

/** 거절도 봉투로 받는 읽기 — 막힘(403 멈춤 글)처럼 거절 자체가 화면 장면인 창구가 쓴다. */
export async function fetchAnswer<T>(path: string): Promise<WriteAnswer<T>> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json', ...capaHeaders() },
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let parsed: (Envelope<T> & { error?: unknown; message?: unknown }) | null = null
  try {
    parsed = (await response.json()) as Envelope<T> & { error?: unknown; message?: unknown }
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  return answerOf(response, parsed)
}

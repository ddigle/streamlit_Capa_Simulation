// Purpose: 커뮤니티 상태 창구(GET /api/v1/community/status) — 켜짐이면 그 값, 404 · 꺼짐 · 꼴이 다르면 null(사이드바 상자 없음). 망 오류 · 5xx · 옮김 ·
// 시작 임시 응답(재시작 중 — X-Capa-Stage)은 던진다(질의가 오류로 남아 몇 번 늦춰 다시 묻고, 바깥 틀은 꺼짐으로 읽지 않는다 — 한 번 닿지 않았다고 열린
// 커뮤니티 탭을 걷지 않게).
// 감싸지 않은 fetch 로 묻는다 — 없는 창구(옛 서버) · 앱이 아닌 답이 세션 띠(서버 바뀜 · 끊김) 표지가 되지 않게(api/writeWatch rawFetch).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX } from '../../api/client.ts'
import { rawFetch } from '../../api/writeWatch.ts'
import { SESSION } from '../../text/gen/session.ts'

export type CommunityStatus = { enabled: true; online: number; full: boolean; instance: string }

export const COMMUNITY_API = `${API_PREFIX}/community`
export const STATUS_QUERY_KEY = ['community', 'status'] as const

/** 봉투 `{data: {enabled, online, full, instance}}` 를 읽는다 — 켜짐이 아니거나 꼴이 다르면 null. */
export function statusOf(body: unknown): CommunityStatus | null {
  if (!body || typeof body !== 'object') return null
  const data = (body as { data?: unknown }).data
  if (!data || typeof data !== 'object') return null
  const raw = data as { enabled?: unknown; online?: unknown; full?: unknown; instance?: unknown }
  if (raw.enabled !== true) return null
  return {
    enabled: true,
    online: typeof raw.online === 'number' ? raw.online : 0,
    full: raw.full === true,
    instance: typeof raw.instance === 'string' ? raw.instance : '',
  }
}

/** 상태 창구가 답하지 못함(망 오류 · 5xx · 옮김 · 401) — 꺼짐이 아니다. */
export class CommunityStatusUnavailable extends Error {}

/** 오류로 남은 상태를 다시 묻는 횟수와 늦춤 1 · 2 · 4 · 8 · 16초 — 서버를 다시 띄우는 30초 남짓을 덮는다(앱 질의 기본 늦춤은 바쁨이 아니면 0이다). */
export const STATUS_RETRIES = 5
export function statusRetryDelay(attempt: number): number {
  return Math.min(16_000, 1000 * 2 ** attempt)
}

/** 상태를 한 번 묻는다 — 옮김은 따라가지 않는다(세션이 끝나 문지기가 IdP 로 보내도 교차 출처 요청을 내지 않게). 404 · 앱이 아닌 답 · 켜짐
 *  아님은 null, 답하지 못함(시작 임시 응답 포함)은 CommunityStatusUnavailable. */
export async function fetchCommunityStatus(fetcher: typeof fetch = rawFetch()): Promise<CommunityStatus | null> {
  let response: Response
  try {
    response = await fetcher(`${COMMUNITY_API}/status`, {
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'manual',
      headers: { Accept: 'application/json' },
    })
  } catch {
    throw new CommunityStatusUnavailable('community status unreachable')
  }
  if (response.headers.has(SESSION.headers.stage)) throw new CommunityStatusUnavailable('community status staged')
  if (response.status === 404) return null
  if (!response.ok) throw new CommunityStatusUnavailable(`community status ${response.status || response.type}`)
  try {
    return statusOf(await response.json())
  } catch {
    return null
  }
}

/** 바깥 틀이 한 번 묻고 오래 둔다(끄개는 서버를 다시 띄울 때만 바뀐다 — 통로가 「꺼짐」 을 받으면 다시 묻는다). 답하지 못함은 늦춰 다시 묻고,
 *  그래도 오류로 남으면 탭이 다시 보일 때 묻는다(질의 라이브러리의 「초점」 은 visibilitychange 만 듣는다 — 다른 앱에서 돌아오는 창 focus 에는
 *  묻지 않음. 주기 타이머는 두지 않는다). */
export function useCommunityStatus() {
  return useQuery({
    queryKey: STATUS_QUERY_KEY,
    queryFn: () => fetchCommunityStatus(),
    staleTime: Infinity,
    retry: STATUS_RETRIES,
    retryDelay: statusRetryDelay,
    refetchOnWindowFocus: (query) => query.state.status === 'error',
  })
}

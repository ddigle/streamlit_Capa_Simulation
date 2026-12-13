// Purpose: 커뮤니티 상태 창구(GET /api/v1/community/status) — 켜짐이면 그 값, 404 · 꺼짐 · 오류 · 꼴이 다르면 null(사이드바 상자 없음).
// 감싸지 않은 fetch 로 묻는다 — 없는 창구(옛 서버) · 앱이 아닌 답이 세션 띠(서버 바뀜 · 끊김) 표지가 되지 않게(api/writeWatch rawFetch).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX } from '../../api/client.ts'
import { rawFetch } from '../../api/writeWatch.ts'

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

/** 상태를 한 번 묻는다 — 옮김은 따라가지 않는다(세션이 끝나 문지기가 IdP 로 보내도 교차 출처 요청을 내지 않게). */
export async function fetchCommunityStatus(fetcher: typeof fetch = rawFetch()): Promise<CommunityStatus | null> {
  try {
    const response = await fetcher(`${COMMUNITY_API}/status`, {
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'manual',
      headers: { Accept: 'application/json' },
    })
    if (!response.ok) return null
    return statusOf(await response.json())
  } catch {
    return null
  }
}

/** 바깥 틀이 한 번 묻고 오래 둔다(끄개는 서버를 다시 띄울 때만 바뀐다 — 통로가 「꺼짐」 을 받으면 다시 묻는다). */
export function useCommunityStatus() {
  return useQuery({ queryKey: STATUS_QUERY_KEY, queryFn: () => fetchCommunityStatus(), staleTime: Infinity, retry: false })
}

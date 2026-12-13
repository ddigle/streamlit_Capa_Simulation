// Purpose: VOC 창구(K01 ~ K05) — 읽기 키는 쓴 거르기를 싣고, 쓰기는 같은 요청 거름 열쇠를 싣는다.
// 쓰기 뒤에는 VOC 키 앞머리를
// 비운다(VOC 는 지금도 캐시를 두지 않는다 — 쓰기가 잦아서).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { AlertNote, Blocks, Meta } from '../../api/types.ts'
import { sendJson, type WriteAnswer } from '../../api/write.ts'

export type VocFilter = { category: readonly string[]; openOnly: boolean; q: string }

export type VocReply = { id: string; author: string; created: string; body: string }

export type VocPost = {
  id: string
  summary: string
  category: string
  title: string
  author: string
  created: string
  resolved: boolean
  badge: { text: string; color: string }
  body: string
  replies: VocReply[]
}

export type VocView = {
  texts: Record<string, string>
  limits: Record<'author' | 'title' | 'body' | 'reply', number>
  heights: Record<'body' | 'reply', number>
  categories: string[]
  trailing_press_ms: number
  can: { post: boolean; manage: boolean }
  draft: { storage_key: string; restored: AlertNote }
  filter: { category: string[]; open_only: boolean; q: string }
  posts: VocPost[]
  error: { code: string; mark: string; next: string | null } | null
  blocks: Blocks
  meta: Meta
}

export type WriteResult = {
  notices?: AlertNote[]
  beside?: { kind: 'error' | 'warning'; text: string } | null
  kept?: string | null
  replayed?: boolean
}

function search(filter: VocFilter): string {
  const params = new URLSearchParams()
  for (const item of filter.category) params.append('category', item)
  if (filter.openOnly) params.set('open_only', '1')
  if (filter.q.trim()) params.set('q', filter.q)
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** `enabled` 가 거짓이면 받지 않고 다시 받기에도 끼지 않는다(닫힌 새 글 팝업 — 켜질 때 낡은 · 실패한 답을 다시 받는다). */
export function useVocView(filter: VocFilter, enabled = true) {
  return useQuery({
    queryKey: ['voc', 'view', { category: [...filter.category], openOnly: filter.openOnly, q: filter.q }],
    queryFn: () => getJson<VocView>(`/views/voc${search(filter)}`),
    staleTime: 0,
    enabled,
    placeholderData: keepPreviousData,
  })
}

// 이 문서(페이지를 읽은 한 번)의 표지 — 세대는 화면 값 칸(메모리)이라 새로고침하면 0 으로 돌아가는데 탭 표지는
// 남는다. 표지를 열쇠에 섞지 않으면 새로고침 뒤 같은 글을 다시 올릴 때 서버가 지난 답을 돌려줘 쓰지 않는다.
const DOCUMENT_MARK = crypto.randomUUID().replaceAll('-', '').slice(0, 12)

/** 같은 문서 · 같은 세대 · 같은 입력이면 같은 열쇠(지금 write_once 의 입력 지문) — 빠른 두 번 누름은 서버가 한 번만 쓴다. */
export function writeKey(kind: string, generation: number, payload: unknown): string {
  const text = `${DOCUMENT_MARK}|${kind}|${generation}|${JSON.stringify(payload)}`
  let a = 0x811c9dc5
  let b = 0x01000193
  for (let index = 0; index < text.length; index += 1) {
    const code = text.charCodeAt(index)
    a = Math.imul(a ^ code, 0x01000193) >>> 0
    b = Math.imul(b ^ code, 0x5bd1e995) >>> 0
  }
  return `voc-${kind}-${generation}-${a.toString(16)}${b.toString(16)}`
}

export function postVoc(body: { category: string; title: string; body: string; author: string }, key: string) {
  return sendJson<WriteResult>('POST', '/voc/posts', body, key)
}

export function replyVoc(
  postId: string,
  body: { body: string; author: string; filter: { category: readonly string[]; open_only: boolean; q: string } },
  key: string,
) {
  return sendJson<WriteResult>('POST', `/voc/posts/${encodeURIComponent(postId)}/replies`, body, key)
}

export function resolveVoc(postId: string, resolved: boolean, key: string) {
  return sendJson<WriteResult>('PATCH', `/voc/posts/${encodeURIComponent(postId)}`, { resolved }, key)
}

export function deleteVoc(postId: string, replyCount: number, key: string): Promise<WriteAnswer<WriteResult>> {
  return sendJson<WriteResult>('DELETE', `/voc/posts/${encodeURIComponent(postId)}?reply_count=${replyCount}`, undefined, key)
}

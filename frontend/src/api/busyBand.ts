// Purpose: 바쁨 띠 갈래 — 무거운 계산 문이 바쁨(503 busy)으로 거절한 화면 읽기를 질의 캐시에서 찾아 「다시 받는 중」 · 「멈춤」 으로 가른다(보드 7 (가) — 동시 상한 · 줄 안내 띠).
// 세션 · 연결 띠(api/sessionBand)와 달리 서버를 따로 묻지 않는다 — 앱이 답한 거절(X-Capa-Api)이라 다시 받기는 그 읽기의 질의 다시 받기(api/client
// retryBusy — Retry-After 뒤 상한까지)가 맡는다. 띠는 질의 상태에서 저절로 서고 걷힌다: 다시 받는 동안은 서버 거절 글 그대로, 상한을 넘겨 오류로 선
// 읽기가 남으면 「멈춤」(띠 글 · 「다시 시도」 — shell/SessionBand). 보는 질의(관찰자가 있는 것)만 센다 — 숨은 화면 · 걷힌 질의는 띠를 세우지 않는다.
import { useQueryClient, type Query, type QueryCache } from '@tanstack/react-query'
import { useCallback, useSyncExternalStore } from 'react'
import { isBusy } from './client.ts'

export type BusyBand = { kind: 'none' } | { kind: 'retrying'; text: string } | { kind: 'stopped' }

/** 다시 받는 중인 바쁨 읽기(받는 중 · 창이 가려져 멈춤)의 거절 글 — 아니면 null. */
function retryingText(query: Query): string | null {
  const state = query.state
  if (state.fetchStatus === 'idle' || !isBusy(state.fetchFailureReason)) return null
  return state.fetchFailureReason.detail ?? ''
}

/** 바쁨 거절로 멈춘(상한을 넘겨 오류로 선) 읽기인가. */
export function stoppedBusy(query: Query): boolean {
  return query.state.status === 'error' && query.state.fetchStatus === 'idle' && isBusy(query.state.error)
}

export function busyBandOf(cache: QueryCache): BusyBand {
  let stopped = false
  for (const query of cache.getAll()) {
    if (!query.isActive()) continue
    const text = retryingText(query)
    if (text !== null) return { kind: 'retrying', text }
    if (stoppedBusy(query)) stopped = true
  }
  return stopped ? { kind: 'stopped' } : { kind: 'none' }
}

/** 질의 캐시가 바뀔 때마다 다시 가른다(띠 갈래 · 글이 같으면 다시 그리지 않음 — 글 한 줄 열쇠). */
export function useBusyBand(): BusyBand {
  const cache = useQueryClient().getQueryCache()
  const subscribe = useCallback((listener: () => void) => cache.subscribe(listener), [cache])
  const key = useSyncExternalStore(subscribe, () => {
    const band = busyBandOf(cache)
    return band.kind === 'retrying' ? `retrying\n${band.text}` : band.kind
  })
  if (key === 'none') return { kind: 'none' }
  if (key === 'stopped') return { kind: 'stopped' }
  return { kind: 'retrying', text: key.slice('retrying\n'.length) }
}

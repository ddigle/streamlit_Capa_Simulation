// Purpose: 개선 지도 보기 묶기 — 층이면 R16, 아니면 R15 를 react-query 로 읽고(앞 답을 쥔 채 다시 읽음), 답을 장면(보기 · 구현 중 멈춤 · 끔 · 도면에 없는 층 · 실패)으로 가른다.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import type { WriteAnswer } from '../../api/write.ts'
import { IMPROVE_KEY, readMapFab, readMapFloor } from '../../improve/api.ts'
import { HOME_TEXT } from '../../improve/storeState.ts'
import type { UnfinishedStopped } from '../pending/index.tsx'
import type { MapAnswerData } from './mapState.ts'

export type MapAnswer = WriteAnswer<MapAnswerData>

export function mapKey(floor: string | null, query: string) {
  return [...IMPROVE_KEY, 'map', floor ?? 'fab', query] as const
}

export function useMapView(floor: string | null, query: string) {
  return useQuery({
    queryKey: mapKey(floor, query),
    queryFn: (): Promise<MapAnswer> => (floor ? readMapFloor(floor, query) : readMapFab(query)),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
}

export type MapScene =
  | { kind: 'waiting' }
  | { kind: 'view'; view: MapAnswerData }
  | { kind: 'stop'; stop: UnfinishedStopped['stop'] }
  | { kind: 'no_floor' }
  | { kind: 'failed'; status: number; code: string | null; message: string | null }

/** 답 → 장면. 403 구현 중은 멈춤 글, 404 끔은 서버 글을 같은 멈춤 꼴로, 층 422 · 404 no_floor 는 도면에 없는 층(화면이 FAB 로 선다). */
export function sceneOf(answer: MapAnswer | undefined, floor: string | null): MapScene {
  if (!answer) return { kind: 'waiting' }
  if (answer.ok) return { kind: 'view', view: answer.data }
  if (answer.status === 403 && answer.code === 'unfinished_hidden') {
    const stop = (answer.data as unknown as UnfinishedStopped | null)?.stop
    if (stop) return { kind: 'stop', stop }
  }
  if (answer.status === 404 && answer.code === 'improve_off') return { kind: 'stop', stop: { text: answer.message ?? '', home: HOME_TEXT } }
  if (floor !== null && (answer.status === 422 || (answer.status === 404 && answer.code === 'no_floor'))) return { kind: 'no_floor' }
  return { kind: 'failed', status: answer.status, code: answer.code, message: answer.message }
}

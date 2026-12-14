// Purpose: VOC 화면과 머리 띠 「VOC」 새 글 팝업이 함께 쓰는 것 — 화면 값 칸 이름 · 알림을 다는 화면 · 곁 한 줄 꼴 · 쓰기 하나만 도는 그물 · 실패 글.
import { useCallback, useRef } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import type { VocFilter } from './api.ts'

export const SCREEN = 'voc'
export const PAGE = { title: 'VOC', href: 'voc' }
/** 거르기 첫 값 — VOC 화면 칸과 새 글 팝업이 같은 질의 키를 쓴다(같은 캐시). */
export const NO_FILTER: VocFilter = { category: [], openOnly: false, q: '' }
export type Beside = { kind: 'error' | 'warning'; text: string } | null

export function notify(notes: readonly AlertNote[] | undefined): void {
  if (notes?.length) alertsStore.getState().ingest(notes, PAGE)
}

/** 쓰기 하나를 겹치지 않게 — 같은 이름의 누름이 아직 도는 동안 온 누름은 버린다(서버 열쇠 거름 앞의 첫 그물). */
export function useOnce() {
  const running = useRef(new Set<string>())
  return useCallback(async <T,>(name: string, work: () => Promise<T>): Promise<T | null> => {
    if (running.current.has(name)) return null
    running.current.add(name)
    try {
      return await work()
    } finally {
      running.current.delete(name)
    }
  }, [])
}

export function serverFailure(error: unknown): string {
  return (error instanceof ApiError ? error.detail : null) ?? SHELL_TEXT.failed
}

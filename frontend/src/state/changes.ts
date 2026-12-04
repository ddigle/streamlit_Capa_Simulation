// Purpose: 이 탭의 변경 — 머리 변경 칩 · 화면 탭 점 · 떠나기 확인이 함께 읽는 한 벌(지금 change_summary · page_unsaved_marks 의 새 판).
// 서버가 든 편집본(생산 계획 · 기준 정보 · 설비 · Space)은 서버가 사람 · 탭마다 보고, 브라우저만 아는 값(VOC 적어 둔 답변 수 ·
// UPEH 가정 % · Space 층 사용 초안이 있나)은 질의로 싣는다 — 글 · 차례는 서버가 짓는다(GET /shell/changes, 결정 4).
// 지금 앱은 회차마다 다시 판정한다. 새 판은 편집본이 쓰기로만 바뀌므로 창구 쓰기가 답을 받을 때(api/writeWatch.ts)와 실은 값이
// 바뀔 때만 다시 묻는다 — 탭을 옮기거나 화면이 다시 받을 때는 묻지 않는다.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useStore } from 'zustand'
import { getJson } from '../api/client.ts'
import { writeStore } from '../api/writeWatch.ts'
import { DEFAULT_UPEH, UPEH_NAME, UPEH_SCREEN, type Upeh } from '../screens/process_capa_detail/state.ts'
import { keptStore } from '../screens/voc/kept.ts'
import { useApp } from './app.ts'
import { useScreenValue } from './screenValues.ts'
import { useFloorDraftPending } from './spaceFloorDraft.ts'

export type ChangeGroup = 'lose' | 'keep' | 'assume'

/** 칩 판 한 줄 — 묶음 · 화면 이름 · 짧은 글 · 칩 맨 위 글 · 그 화면 주소(없으면 null) · 그 화면 안 탭 이름. */
export type ChangeItem = { group: ChangeGroup; page: string; text: string; top: string; href: string | null; tab: string }

export type Changes = {
  items: ChangeItem[]
  /** 점을 찍을 화면 id → 풍선 꼬리(「적어 둔 답변 2건」). */
  marks: Record<string, string>
  /** 떠날 때(새로고침 · 탭 닫기) 물을까 — 가정 묶음 밖 줄이 있으면. */
  leave: boolean
}

export const CHANGES_KEY = 'shell-changes'

export function changesPath(kept: number, upeh: number, floor = false): string {
  const params = new URLSearchParams()
  if (kept > 0) params.set('kept', String(kept))
  if (upeh !== DEFAULT_UPEH.percent) params.set('upeh', String(upeh))
  if (floor) params.set('floor', '1')
  const text = params.toString()
  return text ? `/shell/changes?${text}` : '/shell/changes'
}

/** 변경 칩 꼴 — 수 · 맨 위 한 줄 · 가정 묶음만 있나(회색 점 — 지금 alert_center.js chipOf). */
export function chipOf(items: readonly ChangeItem[]): { count: number; top: string; onlyAssume: boolean } {
  return {
    count: items.length,
    top: items[0]?.top ?? '',
    onlyAssume: items.length > 0 && items.every((item) => item.group === 'assume'),
  }
}

export function useChanges(enabled = true): Changes | undefined {
  const kept = useStore(keptStore, (state) => state.items.length)
  const [upeh] = useScreenValue<Upeh>(UPEH_SCREEN, UPEH_NAME, DEFAULT_UPEH)
  const floor = useFloorDraftPending()
  const pair = useApp((state) => state.equipment)
  const writes = useStore(writeStore, (state) => state.count)
  const query = useQuery({
    queryKey: [CHANGES_KEY, kept, upeh.percent, floor, pair?.scenario ?? null, pair?.revision ?? null, writes],
    queryFn: () => getJson<Changes>(changesPath(kept, upeh.percent, floor)),
    staleTime: Infinity,
    gcTime: 60_000,
    placeholderData: keepPreviousData,
    enabled,
  })
  return query.data
}

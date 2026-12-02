// 이 탭의 변경 — 머리 변경 칩 · 화면 탭 점 · 떠나기 확인이 함께 읽는 한 벌(지금 change_summary · page_unsaved_marks 의 새 판).
// 서버가 든 편집본(생산 계획 · 기준 정보 · 설비 · Space)은 서버가 사람 · 탭마다 보고, 브라우저만 아는 값(VOC 적어 둔 답변 수 ·
// UPEH 가정 %)은 질의로 싣는다 — 글 · 차례는 서버가 짓는다(GET /shell/changes, 결정 4).
// 지금 앱은 회차마다 다시 판정한다. 새 판은 다른 창구 요청이 모두 끝날 때(쓰기 뒤 다시 받기 · 화면 갱신)와 실은 값이 바뀔 때 다시 묻는다.
import { keepPreviousData, useIsFetching, useQuery } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { useStore } from 'zustand'
import { getJson } from '../api/client.ts'
import { DEFAULT_UPEH, UPEH_NAME, UPEH_SCREEN, type Upeh } from '../screens/process_capa_detail/state.ts'
import { keptStore } from '../screens/voc/kept.ts'
import { useApp } from './app.ts'
import { useScreenValue } from './screenValues.ts'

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

export function changesPath(kept: number, upeh: number): string {
  const params = new URLSearchParams()
  if (kept > 0) params.set('kept', String(kept))
  if (upeh !== DEFAULT_UPEH.percent) params.set('upeh', String(upeh))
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
  const pair = useApp((state) => state.equipment)
  const others = useIsFetching({ predicate: (query) => query.queryKey[0] !== CHANGES_KEY })
  const query = useQuery({
    queryKey: [CHANGES_KEY, kept, upeh.percent, pair?.scenario ?? null, pair?.revision ?? null],
    queryFn: () => getJson<Changes>(changesPath(kept, upeh.percent)),
    staleTime: Infinity,
    placeholderData: keepPreviousData,
    enabled,
  })
  const { refetch } = query
  const before = useRef(others)
  useEffect(() => {
    // 다른 창구 요청이 모두 끝난 때 — 쓰기 뒤 다시 받기 · 편집 표 갱신 뒤라 편집본이 바뀌었을 수 있다.
    if (enabled && before.current > 0 && others === 0) void refetch()
    before.current = others
  }, [others, enabled, refetch])
  return query.data
}

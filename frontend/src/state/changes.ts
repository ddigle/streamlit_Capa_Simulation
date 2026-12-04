// Purpose: 이 탭의 변경 — 머리 변경 칩 · 화면 탭 점 · 떠나기 확인이 함께 읽는 한 벌(지금 change_summary · page_unsaved_marks 의 새 판).
// 서버가 든 편집본(생산 계획 · 기준 정보 · 설비 · Space · 입력 비가동)은 서버가 사람 · 탭마다 보고, 브라우저만 아는 값(VOC 적어 둔
// 답변 수 · UPEH 가정 % · Space 층 사용 초안 · HOME 설정 Past Data 대기 · 시나리오 관리 목록 고침이 있나)은 질의로 싣는다 — 글 ·
// 차례는 서버가 짓는다(GET /shell/changes, 결정 4).
// 지금 앱은 회차마다 다시 판정한다. 새 판은 편집본이 쓰기로만 바뀌므로 창구 쓰기가 답을 받을 때(api/writeWatch.ts)와 실은 값이
// 바뀔 때만 다시 묻는다 — 탭을 옮기거나 화면이 다시 받을 때는 묻지 않는다.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useStore } from 'zustand'
import { getJson } from '../api/client.ts'
import { EMPTY_DRAFT, type ListDraft } from '../api/scenarioMgmt.ts'
import { writeStore } from '../api/writeWatch.ts'
import { DEFAULT_UPEH, UPEH_NAME, UPEH_SCREEN, type Upeh } from '../screens/process_capa_detail/state.ts'
import { hasPastDraft, usePastDraft } from '../screens/home_settings/pending.ts'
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
// 시나리오 관리 목록 초안 화면 값 칸(screens/scenario_management/CapaTab — useScreenValue(SCREEN, 'draft')).
const LIST_SCREEN = 'scenario_management'
const LIST_DRAFT = 'draft'

export function changesPath(kept: number, upeh: number, floor = false, past = false, list = false): string {
  const params = new URLSearchParams()
  if (kept > 0) params.set('kept', String(kept))
  if (upeh !== DEFAULT_UPEH.percent) params.set('upeh', String(upeh))
  if (floor) params.set('floor', '1')
  if (past) params.set('past', '1')
  if (list) params.set('list', '1')
  const text = params.toString()
  return text ? `/shell/changes?${text}` : '/shell/changes'
}

/** 시나리오 관리 목록 초안(화면 값 칸 — 서버가 맞춘 초안)에 저장하지 않은 이름 · 차례 고침이 있나(지금 list_has_edits ·
 *  scenario_list_edits.has_edits). 연 줄 · 고른 리비전만 든 초안은 고침이 아니다. */
export function listHasEdits(draft: ListDraft | null | undefined): boolean {
  if (!draft) return false
  return Object.keys(draft.scenarios ?? {}).length > 0 || Object.keys(draft.revisions ?? {}).length > 0 || draft.order != null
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
  const past = hasPastDraft(usePastDraft())
  const [listDraft] = useScreenValue<ListDraft>(LIST_SCREEN, LIST_DRAFT, EMPTY_DRAFT)
  const list = listHasEdits(listDraft)
  const pair = useApp((state) => state.equipment)
  const writes = useStore(writeStore, (state) => state.count)
  const query = useQuery({
    queryKey: [CHANGES_KEY, kept, upeh.percent, floor, past, list, pair?.scenario ?? null, pair?.revision ?? null, writes],
    queryFn: () => getJson<Changes>(changesPath(kept, upeh.percent, floor, past, list)),
    staleTime: Infinity,
    gcTime: 60_000,
    placeholderData: keepPreviousData,
    enabled,
  })
  return query.data
}

// Purpose: 탭 메뉴 여럿 닫기(개편 shell-03 · close-many (가)) — 「다른 탭 모두 닫기」 는 누른 탭 · 고정 탭을, 「모두 닫기」 는 고정 탭만 남기고, 닫을 탭들에 적용 전 편집이 있으면 한 번만 묻는다.
// 물음은 그 화면에만 있는 적용 전 편집(작은 편집표 — 숨은 탭 포함)만 센다 — 주황 점만 있는 탭(서버 편집본)은 닫아도 남아 묻지 않는다(UI-STA-02).
// 확인 글은 지금 떠나기 틀(page_tabs.TEXT leave)에 닫을 탭들의 「화면 · 편집표」 목록을 쉼표로 잇는다. 확인 = 모두 닫음 · 취소 = 하나도 안 닫음.
import { leaveList, localEditsStore } from '../state/localEdits.ts'
import type { ShellStore, TabKey } from '../state/shell.ts'
import { announceLeaving } from './navigate.ts'
import type { CloseManyMode } from './PageTabs.tsx'

/** 닫을 탭(고정 · 남길 탭 빼고 — 보이는 차례). */
export function closingTabs(state: { tabs: readonly TabKey[]; pinned: readonly TabKey[] }, target: TabKey, mode: CloseManyMode): TabKey[] {
  return state.tabs.filter((key) => !state.pinned.includes(key) && (mode === 'all' || key !== target))
}

/** 여럿 닫기를 돌린다 — 닫았으면 참(취소 · 닫을 탭 없음이면 거짓). `leave` 는 떠나기 틀, `ask` 는 확인 창(기본 window.confirm). 확인해
 *  닫은 탭의 적용 전 편집 표지는 곧바로 걷는다(칩 · 탭 점 · 떠나기). 지금 탭이 닫히면 떠나는 누름이라 묻기 전에 떠나기 신호를 쏜다. */
export function runCloseMany(
  store: ShellStore,
  target: TabKey,
  mode: CloseManyMode,
  leave: string,
  ask: (text: string) => boolean = (text) => window.confirm(text),
): boolean {
  const state = store.getState()
  const closing = closingTabs(state, target, mode)
  if (!closing.length) return false
  if (closing.includes(state.active)) announceLeaving()
  const edits = localEditsStore.getState().edits
  const lost = closing.filter((key) => (edits[key]?.names.length ?? 0) > 0)
  if (lost.length) {
    const list = lost.flatMap((key) => {
      const edit = edits[key]
      return edit ? [leaveList(edit)] : []
    })
    if (!ask(leave.replace('{list}', list.join(', ')))) return false
  }
  store.getState().closeMany(closing, mode === 'others' ? target : null)
  for (const key of lost) localEditsStore.getState().set(key, null)
  return true
}

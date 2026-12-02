// 브라우저만 아는 적용 전 편집 — 가용설비 현황 작은 편집표(기존 보유대수 · 비가동 일정)에서 고쳤지만 「편집본에 적용」 을 누르지
// 않은 칸. 서버 편집본에 아직 없어 GET /shell/changes 가 모른다. 머리 변경 칩 · 화면 탭 점 · 떠나기 확인이 서버 변경과 함께
// 읽는다(지금 change_summary.session_changes 의 small_editor_edits 줄 · page_unsaved_marks 의 「적용 전 편집: 제목 · 이름」 ·
// leave_notice). 지금 앱은 그 화면일 때만 싣는다(화면을 떠나면 편집표가 사라진다) — 새 판은 화면을 살려 두어 편집이 남으므로
// 편집이 사는 동안 싣는다(화면을 닫으면 그 화면이 걷는다).
import { createStore, useStore } from 'zustand'
import type { ChangeItem, Changes } from './changes.ts'

/** 한 화면의 적용 전 편집 — 화면 이름 · 편집표 이름들 · 칩 맨 위 글. */
export type LocalEdit = { page: string; names: readonly string[]; top: string }

type LocalEditsState = {
  edits: Readonly<Record<string, LocalEdit>>
  set: (screen: string, edit: LocalEdit | null) => void
}

function same(a: LocalEdit | undefined, b: LocalEdit | null): boolean {
  if (!a || !b) return !a && !b
  return a.page === b.page && a.top === b.top && a.names.length === b.names.length && a.names.every((name, index) => name === b.names[index])
}

export const localEditsStore = createStore<LocalEditsState>()((set, get) => ({
  edits: {},
  set: (screen, edit) => {
    const before = get().edits
    if (same(before[screen], edit)) return
    const next = { ...before }
    if (edit && edit.names.length) next[screen] = edit
    else delete next[screen]
    set({ edits: next })
  },
}))

export function useLocalEdits(): Readonly<Record<string, LocalEdit>> {
  return useStore(localEditsStore, (state) => state.edits)
}

/** 서버 변경(칩 줄 · 탭 점 · 떠나기)에 브라우저 적용 전 편집을 더한다 — 칩 줄은 「잃음」 묶음 끝(지금 차례: 편집 화면 적용 전 다음),
 *  탭 점 풍선은 서버 꼬리 뒤에 잇고, 떠날 때 묻는다. */
export function mergeChanges(changes: Changes | undefined, edits: Readonly<Record<string, LocalEdit>>): Changes | undefined {
  const screens = Object.keys(edits)
  if (!screens.length) return changes
  const base: Changes = changes ?? { items: [], marks: {}, leave: false }
  const local: ChangeItem[] = screens.map((screen) => {
    const edit = edits[screen]!
    return { group: 'lose', page: edit.page, text: `적용 전 편집 · ${edit.names.join(', ')}`, top: edit.top, href: screen, tab: '' }
  })
  const lastLose = base.items.reduce((at, item, index) => (item.group === 'lose' ? index : at), -1)
  const items = [...base.items.slice(0, lastLose + 1), ...local, ...base.items.slice(lastLose + 1)]
  const marks = { ...base.marks }
  for (const screen of screens) {
    const edit = edits[screen]!
    const note = `적용 전 편집: ${edit.names.map((name) => `${edit.page} · ${name}`).join(', ')}`
    marks[screen] = marks[screen] ? `${marks[screen]} · ${note}` : note
  }
  return { items, marks, leave: true }
}

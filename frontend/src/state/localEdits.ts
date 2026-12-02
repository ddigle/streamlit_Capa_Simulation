// Purpose: 브라우저만 아는 적용 전 편집 — 가용설비 현황 작은 편집표(기존 보유대수 · 비가동 일정)에서 고쳤지만 「편집본에 적용」 을 누르지 않은 칸.
// 서버 편집본에 아직 없어 GET /shell/changes 가 모른다. 머리 변경 칩 · 화면 탭 점 · 떠나기 확인이 서버 변경과 함께
// 읽는다(지금 change_summary.session_changes 의 small_editor_edits 줄 · page_unsaved_marks 의 「적용 전 편집: 제목 · 이름」 ·
// leave_notice). 지금 앱은 그 화면일 때만 싣는다(화면을 떠나면 편집표가 사라진다) — 새 판은 화면을 살려 두어 편집이 남으므로
// 편집이 사는 동안 싣는다. 화면 탭을 옮겨 숨어도(<Activity hidden> 은 effect 를 정리한다) 남기고, 화면 탭 × 를 확인했거나 화면이
// 정말 내려놓일 때만 걷는다. 화면 탭 × 는 이 목록으로 한 번 묻는다(closeAsk — 지금 탭 줄 leaveOk · UI-STA-02).
import { useEffect, type RefObject } from 'react'
import { createStore, useStore } from 'zustand'
import { appStore, type AppState } from './app.ts'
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

/** 편집표를 다시 짓는 열쇠 — 설비 쌍 · 편집본 세대(가용설비 설비 마스터의 key). 바뀌면 그 위의 적용 전 편집은 사라진다. */
function rebuildKey(state: AppState): string {
  const pair = state.equipment
  return `${pair ? `${pair.scenario}:${pair.revision ?? ''}` : ''}#${state.editsGen}`
}

// 숨은 화면(<Activity hidden>)은 다시 지어져도 정리 effect 가 돌지 않는다 — 열쇠가 바뀌면 여기서 표지를 걷는다(보이는 화면은 다시 지은
// 편집표가 제 값으로 다시 적는다). 걷지 않으면 사라진 편집을 칩 · 탭 점이 세고 화면 탭 × 가 잃을 것 없이 묻는다(UI-STA-02).
appStore.subscribe((state, before) => {
  if (rebuildKey(state) !== rebuildKey(before) && Object.keys(localEditsStore.getState().edits).length) {
    localEditsStore.setState({ edits: {} })
  }
})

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

/** 떠나기 글의 목록 — 지금 leave_notice 처럼 「제목 · 이름」 을 쉼표로 잇는다. */
export function leaveList(edit: LocalEdit): string {
  return edit.names.map((name) => `${edit.page} · ${name}`).join(', ')
}

/** 화면 탭 × 를 눌렀을 때 물을 글 — 그 화면에만 있는 적용 전 편집이 있으면 떠나기 글, 없으면 null(묻지 않음). 서버 편집본은 탭을
 *  닫아도 남아 묻지 않는다(잃을 것이 있을 때만 — UI-STA-02). 숨은 탭도 닫으면 잃으므로 같다(지금 앱은 지금 탭만 물었다 — 떠난 화면은
 *  편집이 이미 사라졌다). */
export function closeAsk(screen: string, template: string): string | null {
  const edit = localEditsStore.getState().edits[screen]
  if (!edit || !edit.names.length) return null
  return template.replace('{list}', leaveList(edit))
}

/** 그 화면이 정말 내려놓일 때만 그 화면의 적용 전 편집을 걷는다 — 화면 · 안쪽 탭을 옮겨 숨으면(<Activity hidden>) effect 는
 *  정리되지만 DOM 과 편집표 상태는 남으므로 표지도 남긴다. DOM 이 떨어진 뒤의 정리(화면 탭을 닫음 · 다시 지음 · 화면 오류)만
 *  걷는다. `root` 는 그 화면 몫의 맨 바깥 요소다. */
export function useDropLocalEditsOnUnmount(screen: string, root: RefObject<Element | null>): void {
  useEffect(() => {
    const node = root.current
    return () => {
      if (!node?.isConnected) localEditsStore.getState().set(screen, null)
    }
  }, [screen, root])
}

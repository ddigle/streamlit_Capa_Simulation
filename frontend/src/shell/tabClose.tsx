// Purpose: 화면 탭 닫기 한 벌 — 탭 × 와 탭 메뉴 「다른 탭 모두 닫기」 · 「모두 닫기」 가 닫을 탭을 셈하고, 그 화면들에만 있는 적용 전 편집이 사라지면 앱 안 확인창으로 한 번만 묻고, 닫은 뒤 초점을 남은 탭에 둔다.
// 묻는 것은 닫으면 정말 사라지는 편집(작은 편집표 — 숨은 탭 포함)뿐이다 — 주황 점만 있는 탭(서버 편집본)은 닫아도 남아 묻지 않는다(UI-STA-02).
// 확인창은 답을 기다리지 않으므로 물음을 상태로 쥔다: 확인 = 그때의 탭 · 편집으로 다시 셈해 닫음(그 사이 다른 편집이 새로 사라지게 되면 그것까지 적어
// 다시 물음) · 취소 · Esc · × = 하나도 안 닫음 · 묻는 동안 지금 탭이 바뀌거나(뒤로 · 알림) 닫을 탭이 없어지면 물음을 걷음 · 묻는 동안의 다른 닫기는
// 받지 않음. 지금 탭을 닫는 누름은 떠나는 누름이라 묻기 전에 떠나기 신호를 한 번 쏜다.
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import type { Manifest } from '../api/types.ts'
import { leaveList, localEditsStore } from '../state/localEdits.ts'
import type { ShellStore, TabKey } from '../state/shell.ts'
import { ConfirmDialog } from '../ui/kit/ConfirmDialog.tsx'
import { announceLeaving } from './navigate.ts'
import { fill, focusActiveTab, type CloseManyMode } from './PageTabs.tsx'

/** 닫기 갈래 — 한 탭(×) · 누른 탭만 남김 · 모두. */
export type CloseMode = 'one' | CloseManyMode

/** 닫을 탭(보이는 차례) — 고정 탭은 닫지 않고 탭 하나는 늘 남는다: 하나만 남았으면 × 도 닫지 않고, 고정 탭이 없을 때 「모두 닫기」 는 지금 탭을
 *  남긴다(남는 탭의 편집은 물음에도 적지 않는다). */
export function closingTabs(state: { tabs: readonly TabKey[]; pinned: readonly TabKey[]; active: TabKey }, target: TabKey, mode: CloseMode): TabKey[] {
  const free = state.tabs.filter((key) => !state.pinned.includes(key))
  if (mode === 'one') return free.includes(target) && state.tabs.length > 1 ? [target] : []
  if (mode === 'others') return free.filter((key) => key !== target)
  return free.length === state.tabs.length ? free.filter((key) => key !== state.active) : free
}

/** 닫으면 사라지는 적용 전 편집 — 탭마다 「화면 · 편집표」 한 줄. */
function lostEdits(keys: readonly TabKey[]): string[] {
  const { edits } = localEditsStore.getState()
  return keys.flatMap((key) => {
    const edit = edits[key]
    return edit?.names.length ? [leaveList(edit)] : []
  })
}

type Asked = { target: TabKey; mode: CloseMode; title: string; active: TabKey; lost: string[] }

/** 탭 닫기 손잡이와 확인창 — `labelOf` 는 탭 이름, `onMoved` 는 지금 탭이 바뀐 뒤(주소 맞춤). */
export function useTabClose(
  store: ShellStore,
  texts: Manifest['texts']['tabs'],
  labelOf: (key: TabKey) => string,
  onMoved: (active: TabKey) => void,
): { close: (target: TabKey, mode?: CloseMode) => void; confirm: ReactNode } {
  const [asked, setAsked] = useState<Asked | null>(null)
  const asking = useRef(false)
  useEffect(() => {
    asking.current = asked !== null
  }, [asked])
  // 확인해 닫은 차례 — 누른 ×(연 자리)가 탭과 함께 사라져 초점 둘 곳이 없으면 남은 지금 탭 단추에 둔다.
  const [answered, setAnswered] = useState(0)
  useEffect(() => {
    if (answered) focusActiveTab()
  }, [answered])

  const run = useCallback(
    (target: TabKey, mode: CloseMode, closing: readonly TabKey[]) => {
      const before = store.getState().active
      if (mode === 'one') store.getState().close(target)
      else store.getState().closeMany(closing, mode === 'others' ? target : null)
      // 닫은 탭의 적용 전 편집 표지는 곧바로 걷는다(칩 · 탭 점 · 떠나기).
      for (const key of closing) localEditsStore.getState().set(key, null)
      const after = store.getState().active
      if (after !== before) onMoved(after)
    },
    [store, onMoved],
  )

  const close = useCallback(
    (target: TabKey, mode: CloseMode = 'one') => {
      if (asking.current) return
      const state = store.getState()
      const closing = closingTabs(state, target, mode)
      if (!closing.length) return
      if (closing.includes(state.active)) announceLeaving()
      const lost = lostEdits(closing)
      if (!lost.length) {
        run(target, mode, closing)
        return
      }
      const title = mode === 'one' ? fill(texts.close, { label: labelOf(target) }) : mode === 'others' ? texts.close_others : texts.close_all
      asking.current = true
      setAsked({ target, mode, title: title ?? '', active: state.active, lost })
    },
    [store, run, texts, labelOf],
  )

  // 모달이 막지 못하는 길(브라우저 뒤로 · 알림 · 꺼진 모듈 탭)로 지금 탭이나 닫을 탭이 달라지면 물음을 걷는다 — 낡은 물음에 답하지 않게.
  useEffect(() => {
    if (!asked) return
    return store.subscribe((state) => {
      if (state.active !== asked.active || !closingTabs(state, asked.target, asked.mode).length) setAsked(null)
    })
  }, [asked, store])

  const answer = () => {
    if (!asked) return
    const closing = closingTabs(store.getState(), asked.target, asked.mode)
    const lost = lostEdits(closing)
    if (lost.some((line) => !asked.lost.includes(line))) {
      setAsked({ ...asked, lost })
      return
    }
    setAsked(null)
    setAnswered((count) => count + 1)
    run(asked.target, asked.mode, closing)
  }

  return {
    close,
    confirm: (
      <ConfirmDialog
        open={asked !== null}
        title={asked?.title ?? ''}
        confirmLabel={texts.discard ?? asked?.title ?? ''}
        onConfirm={answer}
        onClose={() => setAsked(null)}
        name="tab_close"
      >
        <p>{fill(texts.lost ?? texts.leave, { list: asked?.lost.join(', ') ?? '' })}</p>
      </ConfirmDialog>
    ),
  }
}

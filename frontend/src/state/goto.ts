// Purpose: 「그 화면으로」 의 안쪽 탭 · 대상(지금 alert_center.js goTo · settleTab).
// 알림 줄 · 변경 칩 줄이 그 화면 안 탭(`tab` — 탭 안 탭은
// 「바깥 › 안」)을 들고 오면 그 화면이 보인 뒤 이름이 맞는 탭 · 전환 단추를 바깥부터 한 칸씩 누른다(이미 고른 칸은 누르지 않음).
// 줄이 대상(`target` — 「소요대수에 들지 않은 수요」 경고의 리비전)을 들고 오면 탭 길 끝에서 그 화면 값 칸 `goto_target` 에
// 적는다(대상 칸은 그 하나 — 시나리오 관리 「점검」 칸처럼 화면 값으로 받거나 `takeGotoTarget` 으로 한 번 꺼낸다). 기다리는
// 시간이 지나거나 단추를 찾지 못하면 대상째 버린다.
import { createStore } from 'zustand'
import type { GotoTarget } from '../api/types.ts'
import { readScreenValue, writeScreenValue } from './screenValues.ts'

/** 탭 안 탭을 잇는 글(지금 TAB_PATH). */
export const TAB_PATH = ' › '
/** 기다리는 시간(지금 PENDING_TAB_MS 와 같은 뜻 — 화면을 처음 받는 시간까지). */
export const PENDING_MS = 8000

export type { GotoTarget }

/** 대상을 받는 화면 값 칸 이름(받는 화면이 한 번 쓰고 비운다). `at` 은 같은 줄을 다시 눌러도 새 값이 되게 하는 표지. */
export const GOTO_TARGET = 'goto_target'

export type PendingGoto = { key: string; tab: string; target: GotoTarget | null; until: number }

type GotoState = {
  pending: PendingGoto | null
  start: (key: string, tab: string, target: GotoTarget | null, now?: number) => void
  clear: () => void
  hold: (key: string, target: GotoTarget) => void
}

export const gotoStore = createStore<GotoState>()((set) => ({
  pending: null,
  start: (key, tab, target, now = Date.now()) => {
    if (!tab && !target) {
      set({ pending: null })
      return
    }
    set({ pending: { key, tab, target, until: now + PENDING_MS } })
  },
  clear: () => set({ pending: null }),
  hold: (key, target) => writeScreenValue(key, GOTO_TARGET, { ...target, at: Date.now() }),
}))

/** 받는 화면이 남은 대상을 한 번 꺼낸다(그 종류만 — 화면 값 칸 `goto_target` 을 비운다). */
export function takeGotoTarget(key: string, kind: string): GotoTarget | null {
  const held = gotoTarget(readScreenValue<unknown>(key, GOTO_TARGET, null))
  if (!held || held.kind !== kind) return null
  writeScreenValue(key, GOTO_TARGET, null)
  return held
}

/** 줄이 실은 대상 꼴 — 세 칸이 모두 비지 않은 글이면 그 셋만(지금 goTarget). */
export function gotoTarget(value: unknown): GotoTarget | null {
  if (!value || typeof value !== 'object') return null
  const record = value as Record<string, unknown>
  const { kind, scenario, revision } = record
  if (typeof kind !== 'string' || typeof scenario !== 'string' || typeof revision !== 'string') return null
  if (!kind || !scenario || !revision) return null
  return { kind, scenario, revision }
}

/** 탭 단추 글이 고른 탭인가 — 단추 글 앞에는 아이콘 이름 글자가 붙어 있어 끝으로 견준다(지금 tabMatches). */
export function tabMatches(text: string | null | undefined, label: string): boolean {
  const plain = String(text ?? '').replace(/\s+/g, ' ').trim()
  const want = label.replace(/\s+/g, ' ').trim()
  return want !== '' && plain.endsWith(want)
}

/** 탭 길을 첫 칸과 나머지로(지금 tabStep). */
export function tabStep(path: string): [string, string] {
  const parts = path
    .split(TAB_PATH)
    .map((part) => part.trim())
    .filter(Boolean)
  return [parts[0] ?? '', parts.slice(1).join(TAB_PATH)]
}

const TAB_BUTTONS = '[role="tab"], [role="radio"], [role="radiogroup"] button'

function chosen(button: Element): boolean {
  return ['aria-selected', 'aria-checked', 'aria-pressed'].some((name) => button.getAttribute(name) === 'true')
}

/** 한 걸음 — 그 화면 칸(`root`)에서 다음 탭 칸을 찾아 누른다. 'wait'(아직 안 섬) · 'next'(눌렀거나 이미 고름 — 남은 길) ·
 *  'done'(길 끝) · 'lost'(시간 넘김 · 단추 없음). 남은 길 · 대상은 저장소에 적는다. */
export function settleStep(root: ParentNode | null, now = Date.now()): 'wait' | 'next' | 'done' | 'lost' {
  const pending = gotoStore.getState().pending
  if (!pending) return 'done'
  if (now > pending.until) {
    gotoStore.getState().clear()
    return 'lost'
  }
  if (!root) return 'wait'
  if (!pending.tab) {
    if (pending.target) gotoStore.getState().hold(pending.key, pending.target)
    gotoStore.getState().clear()
    return 'done'
  }
  const [first, rest] = tabStep(pending.tab)
  const button = [...root.querySelectorAll<HTMLElement>(TAB_BUTTONS)].find((item) => tabMatches(item.textContent, first))
  if (!button) return 'wait'
  if (!chosen(button)) button.click()
  gotoStore.setState({ pending: { ...pending, tab: rest } })
  if (!rest) {
    if (pending.target) gotoStore.getState().hold(pending.key, pending.target)
    gotoStore.getState().clear()
    return 'done'
  }
  return 'next'
}

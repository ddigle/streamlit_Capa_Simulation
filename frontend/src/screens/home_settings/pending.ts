// Purpose: Past Data 대기(붙여넣어 읽고 아직 저장하지 않은 표) — 브라우저가 든다(아침 물음 Q8 가).
// 팝업을 닫아도 남고 이 브라우저 탭
// 저장소(sessionStorage)에 두어 화면 탭을 다녀와도 남는다(지금 세션 칸과 같은 「닫아도 남음」 — 새로고침 · 다른 PC 에서는
// 사라진다). 대기가 있으면 「HOME 설정」 상자 왼쪽 주황 띠 · 팝업 안 Past Data 탭 점이 선다.
import { useSyncExternalStore } from 'react'

export type PendingTable = { columns: string[]; rows: (string | number | null)[][] }
export type PendingTables = Readonly<Record<string, PendingTable>>

const KEY = 'capa-home-past-draft-v1'
const listeners = new Set<() => void>()
let memory: PendingTables = read()

function read(): PendingTables {
  try {
    const raw = window.sessionStorage.getItem(KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw) as unknown
    return parsed && typeof parsed === 'object' ? (parsed as PendingTables) : {}
  } catch {
    return {}
  }
}

function write(next: PendingTables): void {
  memory = next
  try {
    if (Object.keys(next).length) window.sessionStorage.setItem(KEY, JSON.stringify(next))
    else window.sessionStorage.removeItem(KEY)
  } catch {
    // 저장소를 못 쓰면 메모리에만 둔다(그 탭이 살아 있는 동안).
  }
  for (const listener of listeners) listener()
}

export const pastDraft = {
  get: (): PendingTables => memory,
  put: (name: string, table: PendingTable): void => write({ ...memory, [name]: table }),
  clear: (): void => write({}),
  subscribe: (listener: () => void): (() => void) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },
}

export function usePastDraft(): PendingTables {
  return useSyncExternalStore(pastDraft.subscribe, pastDraft.get, pastDraft.get)
}

export function hasPastDraft(tables: PendingTables): boolean {
  return Object.keys(tables).length > 0
}

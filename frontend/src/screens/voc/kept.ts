// Purpose: 적어 둔 답변 — 남지 못한 답변 글을 거절된 차례대로 든다(겹쳐 온 같은 글은 한 번).
// 「닫기」 까지 VOC 맨 위 칸에 남는다.
// 지금은 서버 세션 칸이라 새로고침에 사라졌다 — 새 앱은 이 브라우저 탭(sessionStorage)에 두어 새로고침에도 남긴다
// (설계 screens-shell 13장 Q2 권장 「브라우저」). 서버 · DB · 다른 사람에게 가지 않는다.
import { createStore, useStore } from 'zustand'

const KEY = 'capa-voc-kept-replies'

function load(): string[] {
  try {
    const raw = window.sessionStorage.getItem(KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === 'string') : []
  } catch {
    return []
  }
}

function save(items: readonly string[]): void {
  try {
    if (items.length) window.sessionStorage.setItem(KEY, JSON.stringify(items))
    else window.sessionStorage.removeItem(KEY)
  } catch {
    // 저장소가 막히면 이 문서 동안만 남는다.
  }
}

type KeptState = { items: readonly string[]; keep: (reply: string) => void; clear: () => void }

export const keptStore = createStore<KeptState>()((set, get) => ({
  items: load(),
  keep: (reply) => {
    const items = get().items
    if (!reply.trim() || items.includes(reply)) return
    const next = [...items, reply]
    save(next)
    set({ items: next })
  },
  clear: () => {
    save([])
    set({ items: [] })
  },
}))

export function useKept(): readonly string[] {
  return useStore(keptStore, (state) => state.items)
}

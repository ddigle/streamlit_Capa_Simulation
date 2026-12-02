// Purpose: 알림 칸 상태 — 오른쪽 아래 알림창(뜬 것)과 머리 Alarm 패널(쌓인 줄).
// 지금 알림 칸 규칙의 바탕만 옮긴다:
// 상태 알림은 지문(코드 + 범위 + 내용)이 바뀔 때만 띄우고, 조건이 사라지면 그 줄에 「해소」 를 단다. 줄은
// 이 브라우저 탭(sessionStorage)에 200줄 · 12시간까지 남는다(UI-STA-04 지금 값).
import { createStore, useStore } from 'zustand'
import type { AlertNote, GotoTarget } from '../api/types.ts'

export const LOG_LIMIT = 200
export const LOG_HOURS = 12
const LOG_KEY = 'capa-alarm-log-v1'
const SEEN_KEY = 'capa-alarm-seen-v1'
export const TOAST_MS = 8000

export type AlarmRow = {
  id: string
  code: string
  kind: 'event' | 'state'
  level: AlertNote['level']
  short: string
  full: string
  scopeLabel: string
  page: string
  href: string
  /** 그 화면 안 탭(「그 화면으로」 가 그 탭까지 연다 — 탭 안 탭은 「바깥 › 안」). */
  tab: string
  /** 「그 화면으로」 가 닿은 뒤 그 화면에 넘길 대상(지금 alerts.GotoTarget — 줄이 들고 다닌다). 없으면 null. */
  target: GotoTarget | null
  tables: NonNullable<AlertNote['tables']>
  key: string
  at: number
  resolvedAt: number | null
  read: boolean
}

type AlertsState = {
  rows: readonly AlarmRow[]
  toasts: readonly string[]
  seen: Readonly<Record<string, string>>
  ingest: (notes: readonly AlertNote[], page: { title: string; href: string }, now?: number) => void
  dismiss: (id: string) => void
  readAll: () => void
}

function load<T>(key: string, fallback: T): T {
  try {
    const raw = window.sessionStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

function save(key: string, value: unknown): void {
  try {
    window.sessionStorage.setItem(key, JSON.stringify(value))
  } catch {
    // 저장소가 막히면 이 문서 동안만 남는다.
  }
}

/** 보관 규칙 — 12시간 안 · 새 것부터 200줄. */
export function kept(rows: readonly AlarmRow[], now: number): AlarmRow[] {
  const floor = now - LOG_HOURS * 3600_000
  return rows.filter((row) => row.at >= floor).slice(-LOG_LIMIT)
}

let counter = 0
function newId(now: number): string {
  counter += 1
  return `${now.toString(36)}-${counter}`
}

export function createAlertsStore(storage = true) {
  return createStore<AlertsState>()((set, get) => ({
    rows: storage ? kept(load<AlarmRow[]>(LOG_KEY, []), Date.now()) : [],
    toasts: [],
    seen: storage ? load<Record<string, string>>(SEEN_KEY, {}) : {},
    ingest: (notes, page, now = Date.now()) => {
      let rows = [...get().rows]
      const seen = { ...get().seen }
      const toasts = [...get().toasts]
      let changed = false
      for (const note of notes) {
        const key = `${note.code}|${note.scope ?? ''}`
        if (note.kind === 'state') {
          const held = seen[key] ?? ''
          if (note.active && note.fp) {
            if (held === note.fp) continue
            rows = rows.map((row) => (row.key === key && row.resolvedAt === null ? { ...row, resolvedAt: now } : row))
            const id = newId(now)
            rows.push({
              id,
              code: note.code,
              kind: 'state',
              level: note.level,
              short: note.short,
              full: note.full,
              scopeLabel: note.scope_label ?? '',
              page: note.page ?? page.title,
              href: note.href ?? page.href,
              tab: note.tab ?? '',
              target: note.target ?? null,
              tables: note.tables ?? [],
              key,
              at: now,
              resolvedAt: null,
              read: false,
            })
            toasts.push(id)
            seen[key] = note.fp
            changed = true
          } else if (!note.active && held) {
            rows = rows.map((row) => (row.key === key && row.resolvedAt === null ? { ...row, resolvedAt: now } : row))
            seen[key] = ''
            changed = true
          }
          continue
        }
        // 같은 사건 표지(scope)는 이 탭에서 한 번만(없는 주소 알림 — 지금 앱 TOLD 칸과 같은 뜻).
        const told = note.id ? `id:${note.id}` : note.scope ? key : null
        if (told) {
          if (seen[told]) continue
          seen[told] = 'told'
        }
        const id = newId(now)
        rows.push({
          id,
          code: note.code,
          kind: 'event',
          level: note.level,
          short: note.short,
          full: note.full,
          scopeLabel: note.scope_label ?? '',
          page: note.page ?? page.title,
          href: note.href ?? page.href,
          tab: note.tab ?? '',
          target: note.target ?? null,
          tables: note.tables ?? [],
          key,
          at: now,
          resolvedAt: null,
          read: false,
        })
        toasts.push(id)
        changed = true
      }
      if (!changed) return
      const trimmed = kept(rows, now)
      if (storage) {
        save(LOG_KEY, trimmed)
        save(SEEN_KEY, seen)
      }
      set({ rows: trimmed, seen, toasts })
    },
    dismiss: (id) => set({ toasts: get().toasts.filter((item) => item !== id) }),
    readAll: () => {
      const rows = get().rows.map((row) => (row.read ? row : { ...row, read: true }))
      if (storage) save(LOG_KEY, rows)
      set({ rows })
    },
  }))
}

export const alertsStore = createAlertsStore()

export function useAlerts<T>(pick: (state: AlertsState) => T): T {
  return useStore(alertsStore, pick)
}

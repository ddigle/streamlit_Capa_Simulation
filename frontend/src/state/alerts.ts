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
  /** 닫힌 까닭(지금 alert_center `resolvedWhy`) — 조건이 사라짐(gone) · 같은 범위에서 내용이 바뀜(changed) · 범위가 바뀜(scope).
   *  패널이 「해소」 · 「내용 바뀜」 · 「범위 바뀜」 으로 적는다. 옛 줄(칸 없음)은 해소. */
  resolvedWhy?: ResolvedWhy
  read: boolean
}

export type ResolvedWhy = 'gone' | 'changed' | 'scope'

type AlertsState = {
  rows: readonly AlarmRow[]
  toasts: readonly string[]
  /** 방금 누른 동작의 결과 칸(지금 alert_center `C.resultKey`) — 제 시간 동안 상한 위 한 칸이고 넘침 후보에서 빠진다. */
  result: string | null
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

// 지금 alerts.FLASH_CODES — 방금 누른 동작의 결과 알림(flash 칸)의 코드.
const FLASH_CODE = /^FL-0[1-4]$/

/** 방금 누른 동작의 결과 알림인가 — 표지(`flash`)가 있으면 그것, 없으면 사건 알림의 flash 코드. */
export function isFlash(note: AlertNote): boolean {
  return note.flash ?? (note.kind === 'event' && FLASH_CODE.test(note.code))
}

const LEVEL_RANK: Readonly<Record<string, number>> = { info: 0, check: 1, action: 2, error: 3 }

/** Alarm 배지 색 — 안 읽은 줄 가운데 가장 무거운 단계(지금 alert_center `badgeOf`). 안 읽은 줄이 없으면 null. */
export function unreadLevel(rows: readonly { read?: boolean; level: string }[]): string | null {
  let level: string | null = null
  for (const row of rows) {
    if (row.read) continue
    if (level === null || (LEVEL_RANK[row.level] ?? 0) > (LEVEL_RANK[level] ?? 0)) level = row.level
  }
  return level
}

/** 알림창에 남길 칸(쌓인 차례 그대로) — 지금 alert_center `overflowVictim`: 상한을 넘으면 단계가 가장 낮은 칸, 같은 단계면 먼저
 *  선 칸부터 걷는다. 방금 누른 동작의 결과 칸(`result`)은 걷지 않고 상한 위 한 칸으로 선다. */
export function keptToasts(
  toasts: readonly string[],
  levelOf: (id: string) => string,
  limit: number,
  result: string | null,
): string[] {
  const staying = [...toasts]
  const extra = result !== null && staying.includes(result) ? 1 : 0
  while (staying.length > limit + extra) {
    let victim: string | null = null
    for (const id of staying) {
      if (id === result) continue
      if (victim === null || (LEVEL_RANK[levelOf(id)] ?? 0) < (LEVEL_RANK[levelOf(victim)] ?? 0)) victim = id
    }
    if (victim === null) break
    staying.splice(staying.indexOf(victim), 1)
  }
  return staying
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
    result: null,
    seen: storage ? load<Record<string, string>>(SEEN_KEY, {}) : {},
    ingest: (notes, page, now = Date.now()) => {
      let rows = [...get().rows]
      const seen = { ...get().seen }
      const toasts = [...get().toasts]
      let result = get().result
      let changed = false
      for (const note of notes) {
        const key = `${note.code}|${note.scope ?? ''}`
        if (note.kind === 'state') {
          // 같은 코드의 다른 범위(시나리오 · 조회기간 · 리비전을 바꿈)는 지금 범위가 아니다 — 열린 줄을 닫고 그 알림창 칸을 걷는다(지금
          // alert_center `handleState` 의 「범위가 바뀜」 — 저장으로 설비 리비전 쌍이 옮은 뒤의 Space 겹침 줄 EQ-17 등).
          const moved = rows.filter((row) => row.kind === 'state' && row.code === note.code && row.key !== key && row.resolvedAt === null)
          if (moved.length) {
            const ids = new Set(moved.map((row) => row.id))
            rows = rows.map((row) => (ids.has(row.id) ? { ...row, resolvedAt: now, resolvedWhy: 'scope' as const } : row))
            for (const row of moved) seen[row.key] = ''
            const staying = toasts.filter((id) => !ids.has(id))
            toasts.splice(0, toasts.length, ...staying)
            changed = true
          }
          const held = seen[key] ?? ''
          if (note.active && note.fp) {
            if (held === note.fp) continue
            rows = rows.map((row) =>
              row.key === key && row.resolvedAt === null ? { ...row, resolvedAt: now, resolvedWhy: 'changed' as const } : row,
            )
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
            rows = rows.map((row) =>
              row.key === key && row.resolvedAt === null ? { ...row, resolvedAt: now, resolvedWhy: 'gone' as const } : row,
            )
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
        // 새 결과가 서면 앞 결과는 보통 칸(넘침 후보)이 된다.
        if (isFlash(note)) result = id
        changed = true
      }
      if (!changed) return
      const trimmed = kept(rows, now)
      if (storage) {
        save(LOG_KEY, trimmed)
        save(SEEN_KEY, seen)
      }
      set({ rows: trimmed, seen, toasts, result })
    },
    dismiss: (id) =>
      set({ toasts: get().toasts.filter((item) => item !== id), result: get().result === id ? null : get().result }),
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

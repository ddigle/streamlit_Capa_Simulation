// Purpose: 알림 칸 상태 — 오른쪽 아래 알림창(뜬 것)과 머리 Alarm 패널(쌓인 줄).
// 지금 알림 칸 규칙의 바탕만 옮긴다:
// 상태 알림은 지문(코드 + 범위 + 내용)이 바뀔 때만 띄우고, 조건이 사라지면 그 줄에 「해소」 를 단다. 줄은
// 이 브라우저 탭(sessionStorage)에 200줄 · 12시간까지 남는다(UI-STA-04 지금 값).
// 같은 사건 알림(코드 + 짧은 글 — 지금 alert_center `eventKey`)은 Alarm 줄 하나에 묶어 횟수를 올리고, 앞 알림창이 떠 있거나
// 걷힌 지 반복 창(지금 alerts.REPEAT_WINDOW_SECONDS) 안이면 새 칸을 쌓지 않고 앞 칸을 구석으로 옮겨 「×n」 을 붙인다(UI-NTF-07).
import { createStore, useStore } from 'zustand'
import type { AlertNote, GotoTarget } from '../api/types.ts'

export const LOG_LIMIT = 200
export const LOG_HOURS = 12
const LOG_KEY = 'capa-alarm-log-v1'
const SEEN_KEY = 'capa-alarm-seen-v1'
export const TOAST_MS = 8000
// 한꺼번에 서는 칸 수 — 서버 값(껍데기 목록 popups.limit)이 오기 전 · 없을 때만 쓰는 값(지금 alert_center `limits.popups || 3`).
export const TOAST_LIMIT = 3
// 반복 창 — 서버 값(껍데기 목록 popups.repeat_ms)이 오기 전 · 없을 때만 쓰는 값(지금 alert_center `|| 60000` 과 같은 뜻).
export const REPEAT_MS = 60_000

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
  /** 딸린 표에 든 공정(개편 views-14 — 서버 `processes`). 없으면 딸린 표의 「공정」 칸에서 같은 셈으로 뽑는다(`rowProcesses`). */
  processes?: ProcessHit[]
  key: string
  /** 마지막 시각(지금 row.last) — 같은 사건이 다시 나면 그 시각으로 오르고 줄은 맨 앞(가장 새 것)으로 간다. */
  at: number
  /** 처음 시각(지금 row.first). */
  first: number
  /** 같은 사건 알림이 난 횟수(지금 row.n) — Alarm 줄의 「×n」. 상태 알림 줄은 늘 1. */
  n: number
  /** 로그의 계기(지금 row.cause — 「「저장」 누름」 등). 빈 글이면 판이 기본 글(조건이 처음 보임 · 내용이 바뀜 · 동작 결과)을 단다. */
  cause?: string
  /** 로그의 원본 오류(지금 row.detail). */
  detail?: string
  /** 상태 알림 줄이 선 까닭(지금 handleState 의 verdict — 처음 · 해소 뒤 다시는 new, 같은 범위 새 지문은 change). 계기 기본 글을 가른다. */
  opened?: 'new' | 'change'
  resolvedAt: number | null
  /** 닫힌 까닭(지금 alert_center `resolvedWhy`) — 조건이 사라짐(gone) · 같은 범위에서 내용이 바뀜(changed) · 범위가 바뀜(scope).
   *  패널이 「해소」 · 「내용 바뀜」 · 「범위 바뀜」 으로 적는다. 옛 줄(칸 없음)은 해소. */
  resolvedWhy?: ResolvedWhy
  read: boolean
}

export type ResolvedWhy = 'gone' | 'changed' | 'scope'

/** 알림창 칸 하나의 거동(지금 alert_center `C.live`) — 「×n」(burst), 다시 선 차례(serial — 칸 시계를 다시 세우고 반복이면 시선을
 *  끈다), 이번에 선 것이 반복인가(repeat), 보인 뒤 걷힌 시각(goneAt — 반복 창의 시작). 칸 id 는 Alarm 줄 id 다. */
export type ToastLive = {
  burst: number
  serial: number
  repeat: boolean
  goneAt: number | null
}

type AlertsState = {
  rows: readonly AlarmRow[]
  toasts: readonly string[]
  /** 방금 누른 동작의 결과 칸(지금 alert_center `C.resultKey`) — 제 시간 동안 상한 위 한 칸이고 넘침 후보에서 빠진다. */
  result: string | null
  seen: Readonly<Record<string, string>>
  /** 알림창 칸마다의 거동(`ToastLive`). */
  live: Readonly<Record<string, ToastLive>>
  /** 마지막 ingest 가 세운(또는 구석으로 옮긴) 칸. */
  placed: string | null
  /** 반복 창(ms) — 서버 값(`configure`). */
  repeatMs: number
  /** 한꺼번에 서는 칸 수 — 서버 값(`configure` — 껍데기 목록 popups.limit). */
  limit: number
  /** 줄이 들어온 차례 — ingest 가 줄을 바꿀 때만 오른다(읽음 표시는 올리지 않음). Alarm 판이 열린 동안 「새로 그림」 의 표지다. */
  rev: number
  configure: (repeatMs: number | undefined, limit?: number | undefined) => void
  ingest: (notes: readonly AlertNote[], page: { title: string; href: string }, now?: number) => void
  /** 칸을 걷는다 — `seen` 이 거짓이면(방금 세운 칸이 넘침으로 곧바로 걷힘) 반복 창을 이 회로 열지 않는다. */
  dismiss: (id: string, seen?: boolean, now?: number) => void
  readAll: () => void
  /** 이 줄들만 읽음으로(지금 `markRead` — 판을 열 때 · 열린 동안 줄이 들어올 때 거르기에 보이는 줄). */
  markRead: (ids: readonly string[]) => void
  /** 사건 알림 줄을 풀린 것으로 걷는다 — 이 사건 열쇠(`eventKey`)의 열린 줄에 해소(조건이 사라짐)를 달고 읽음으로 두며 그 알림창 칸을
   *  걷는다. 알린 값이 버려진 사건(Space 「호기 정보」 칸 막음 `EQ-25` 를 「편집 취소」 · 「모두 버리기」 로 버림 — 2026-12-13 보드
   *  D6-BULK ② 나)만 부른다. 같은 사건이 다시 나면 그 줄이 다시 열린다(`ingest`). */
  settle: (keys: readonly string[], now?: number) => void
}

/** Alarm 판 거르기(지금 alert_center `C.filter`) — 단계('all' 이면 모두) · 화면 이름('' 이면 모든 화면) · 닫힌 것 숨김, 공정 이름
 *  (개편 views-14 — 없거나 '' 이면 모든 공정). */
export type AlarmFilter = { level: string; page: string; hideResolved: boolean; process?: string }

/** 알림 줄에 걸린 공정 하나(개편 views-14) — 원래 이름 · 표시명 · 딸린 표의 그 공정 줄 수(서버 api/alert_capture.py `note_processes`). */
export type ProcessHit = { name: string; label: string; rows: number }

/** 공정을 넓힌 표지 꼴 — 서버가 받은 표지에 단 `processes`(api/types.ts AlertNote 는 그대로 두고 여기서 넓힌다). */
export type ProcessNote = AlertNote & { processes?: ProcessHit[] }

/** 딸린 표의 공정 칸 이름(서버 `alert_capture.PROCESS_COLUMN` · 지금 알림 표와 같은 글 — 표시명은 표의 `shown`). */
export const PROCESS_COLUMN = '공정'

/** 딸린 표들에 든 공정 — 서버 `note_processes` 와 같은 셈(공정 칸 값마다 표시명 · 줄 수, 처음 나온 차례, 빈 값은 뺌). */
export function tableProcesses(tables: readonly NonNullable<AlertNote['tables']>[number][]): ProcessHit[] {
  const found = new Map<string, ProcessHit>()
  for (const table of tables) {
    const at = table && Array.isArray(table.columns) ? table.columns.indexOf(PROCESS_COLUMN) : -1
    if (at < 0 || !Array.isArray(table.rows)) continue
    const shown = table.shown?.[PROCESS_COLUMN] ?? {}
    for (const row of table.rows) {
      const value = row[at]
      if (value === null || value === undefined || !String(value).trim()) continue
      const name = String(value)
      const hit = found.get(name) ?? { name, label: shown[name] ?? name, rows: 0 }
      hit.rows += 1
      found.set(name, hit)
    }
  }
  return [...found.values()]
}

/** 줄에 걸린 공정 — 서버가 실은 것, 없으면 딸린 표에서 뽑은 것. */
export function rowProcesses(row: AlarmRow): ProcessHit[] {
  return row.processes ?? tableProcesses(row.tables)
}

/** 공정 거르기 고를 거리 — 줄에 있는 공정마다 그 공정이 걸린 줄 수(「DEMO-공정 B (3)」), 가장 새 줄의 것부터. */
export function alarmProcesses(rows: readonly AlarmRow[]): { name: string; label: string; count: number }[] {
  const found = new Map<string, { name: string; label: string; count: number }>()
  for (const row of [...rows].reverse()) {
    for (const hit of rowProcesses(row)) {
      const held = found.get(hit.name) ?? { name: hit.name, label: hit.label, count: 0 }
      held.count += 1
      found.set(hit.name, held)
    }
  }
  return [...found.values()]
}

/** 고른 공정이 그 줄의 딸린 표에 든 줄 수(공정 거르기 동안 줄마다 「(n)」) — 고른 공정이 없으면 null. */
export function processRows(row: AlarmRow, process: string | undefined): number | null {
  if (!process) return null
  return rowProcesses(row).find((hit) => hit.name === process)?.rows ?? 0
}

function processesOf(note: AlertNote): { processes?: ProcessHit[] } {
  const processes = (note as ProcessNote).processes
  return Array.isArray(processes) ? { processes } : {}
}

export const NO_FILTER: AlarmFilter = { level: 'all', page: '', hideResolved: false }

/** 판에 보일 줄(지금 `visibleRows`) — 단계 · 화면 거르기와 「닫힌 것 숨김」(닫힌 상태 알림 줄 — 해소 · 내용 바뀜 · 범위 바뀜), 마지막
 *  시각이 늦은 것부터. 같은 시각이면 나중에 들어온 줄이 먼저다. */
export function visibleRows(rows: readonly AlarmRow[], filter: AlarmFilter): AlarmRow[] {
  return [...rows]
    .reverse()
    .filter(
      (row) =>
        (filter.level === 'all' || row.level === filter.level) &&
        (!filter.page || row.page === filter.page) &&
        (!filter.process || rowProcesses(row).some((hit) => hit.name === filter.process)) &&
        // 닫힌 줄 — 상태 알림의 해소 · 내용 바뀜 · 범위 바뀜과 풀린 것으로 걷은 사건 알림(`settle`).
        !(filter.hideResolved && row.resolvedAt !== null),
    )
    .sort((a, b) => b.at - a.at)
}

/** 화면 거르기 고를 거리 — 줄에 있는 화면 이름, 가장 새 줄의 것부터(지금 `paintList`). */
export function alarmPages(rows: readonly AlarmRow[]): string[] {
  return [...new Set([...rows].reverse().map((row) => row.page).filter(Boolean))]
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

/** 보관 규칙 — 12시간 안 · 새 것부터 200줄(지금 `pruneRows` — 마지막 시각으로 센다). 차례는 마지막 시각이 이른 것부터다. */
export function kept(rows: readonly AlarmRow[], now: number): AlarmRow[] {
  const floor = now - LOG_HOURS * 3600_000
  return rows
    .filter((row) => row.at >= floor)
    .sort((a, b) => a.at - b.at)
    .slice(-LOG_LIMIT)
}

/** 같은 사건 알림의 열쇠 — 코드 + 짧은 글(지금 alert_center `eventKey`). */
export function eventKey(note: { code: string; short: string }): string {
  return `${note.code}\u0000${note.short}`
}

/** 같은 사건 알림이 반복 창 안인가(지금 `isRepeat`) — 앞 알림창이 떠 있거나 보인 뒤 걷힌 지 `windowMs` 안. */
export function isRepeat(live: ToastLive | undefined, visible: boolean, now: number, windowMs: number): boolean {
  if (!live) return false
  if (visible) return true
  return live.goneAt !== null && now - live.goneAt <= windowMs
}

/** 저장본에서 읽은 줄 — 횟수 · 처음 시각이 없던 옛 줄은 1 · 마지막 시각으로 메운다. */
function loaded(rows: readonly AlarmRow[]): AlarmRow[] {
  return rows.map((row) => ({ ...row, n: typeof row.n === 'number' && row.n > 0 ? row.n : 1, first: typeof row.first === 'number' ? row.first : row.at }))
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
 *  선 칸부터 걷는다. 방금 누른 동작의 결과 칸(`result`)은 걷지 않고 상한 위 한 칸으로 선다. 칸을 세울 때마다(알림 하나마다) 부른다. */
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
    rows: storage ? kept(loaded(load<AlarmRow[]>(LOG_KEY, [])), Date.now()) : [],
    toasts: [],
    result: null,
    seen: storage ? load<Record<string, string>>(SEEN_KEY, {}) : {},
    live: {},
    placed: null,
    repeatMs: REPEAT_MS,
    limit: TOAST_LIMIT,
    rev: 0,
    configure: (repeatMs, limit) => {
      if (typeof repeatMs === 'number' && repeatMs > 0 && repeatMs !== get().repeatMs) set({ repeatMs })
      if (typeof limit === 'number' && limit > 0 && limit !== get().limit) set({ limit })
    },
    ingest: (notes, page, now = Date.now()) => {
      let rows = [...get().rows]
      const seen = { ...get().seen }
      const toasts = [...get().toasts]
      const live = { ...get().live }
      const repeatMs = get().repeatMs
      const limit = get().limit
      let result = get().result
      let placed = get().placed
      let changed = false
      // 칸을 세우거나(처음 · 반복 창 밖) 구석으로 옮긴다(반복 창 안 — 「×n」 을 올리고 시계를 다시 세운다). 지금 `showPopup` — 결과
      // 칸 표지를 먼저 정하고, 칸 하나를 세울 때마다 넘침을 걷는다(한 번에 여러 알림이 들어와도 알림마다 — 지금 showPopup 을 알림마다
      // 부르는 차례). 걷힌 칸이 방금 세운 칸이면 보인 적이 없어 반복 창을 열지 않고, 앞에 선 칸이면 연다(지금 `hidePopup` 의 seen).
      const raise = (id: string, repeatable: boolean, flash: boolean) => {
        const before = live[id]
        const at = toasts.indexOf(id)
        const repeat = repeatable && isRepeat(before, at >= 0, now, repeatMs)
        live[id] = { burst: repeat && before ? before.burst + 1 : 1, serial: (before?.serial ?? 0) + 1, repeat, goneAt: before?.goneAt ?? null }
        if (at >= 0) toasts.splice(at, 1)
        toasts.push(id)
        placed = id
        // 새 결과가 서면 앞 결과는 보통 칸(넘침 후보)이 되고, 결과 칸이 결과 아닌 같은 알림으로 다시 서면 보통 칸이다.
        if (flash) result = id
        else if (result === id) result = null
        const levelOf = (toast: string) => rows.find((row) => row.id === toast)?.level ?? 'info'
        const staying = keptToasts(toasts, levelOf, limit, result)
        for (const gone of toasts) {
          if (staying.includes(gone)) continue
          const held = live[gone]
          if (held && gone !== id) live[gone] = { ...held, goneAt: now }
        }
        toasts.splice(0, toasts.length, ...staying)
      }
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
            const opened = held ? 'change' : 'new'
            rows = rows.map((row) =>
              row.key === key && row.resolvedAt === null ? { ...row, resolvedAt: now, resolvedWhy: 'changed' as const } : row,
            )
            // 한 상태 코드는 알림창 한 칸 — 같은 코드 + 범위의 앞 칸(내용이 바뀌기 전 · 해소 뒤 다시)이 떠 있으면 걷고 새 칸을 구석에
            // 세운다(지금 showPopup 이 같은 열쇠 `state:<코드|범위>` 의 앞 칸을 지움 — 적용마다 내용이 바뀌는 상태 알림이 같은 글 칸을
            // 쌓아 다른 알림을 밀어내지 않게).
            const sameKey = new Set(rows.filter((row) => row.kind === 'state' && row.key === key).map((row) => row.id))
            if (sameKey.size) toasts.splice(0, toasts.length, ...toasts.filter((id) => !sameKey.has(id)))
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
              ...processesOf(note),
              cause: note.cause ?? '',
              detail: note.detail ?? '',
              opened,
              key,
              at: now,
              first: now,
              n: 1,
              resolvedAt: null,
              read: false,
            })
            // 새 칸은 제 단계 시간을 새로 센다 — 앞 칸 시계를 잇지 않는다(개편 toast-timer (가) — 지금 앱은 앞 칸 시계가 새 칸을 걷음).
            raise(id, false, isFlash(note))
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
        // 같은 사건 알림(코드 + 짧은 글)의 줄이 있으면 그 줄에 합친다 — 횟수 · 마지막 시각을 올리고 다시 안 읽음, 글 · 자리 · 단계는
        // 새 알림의 것, 표 · 「그 화면으로」 대상은 새 알림에 있을 때만 갈고(지금 `writeEventRow` · `freshenEventRow`), 줄은 맨 앞으로.
        const same = eventKey(note)
        const at = rows.findIndex((row) => row.kind === 'event' && eventKey(row) === same)
        const fresh = {
          level: note.level,
          full: note.full,
          page: note.page ?? page.title,
          href: note.href ?? page.href,
          tab: note.tab ?? '',
          // 계기 · 원본 오류도 새 알림의 것(지금 freshenEventRow).
          cause: note.cause ?? '',
          detail: note.detail ?? '',
        }
        let id: string
        const before = at >= 0 ? rows[at] : undefined
        if (before) {
          id = before.id
          rows.splice(at, 1)
          // 풀린 것으로 걷은 줄(`settle`)도 같은 사건이 다시 나면 다시 연다 — 닫힌 까닭을 걷는다.
          const { resolvedWhy: _closed, ...open } = before
          rows.push({
            ...open,
            ...fresh,
            tables: note.tables?.length ? note.tables : before.tables,
            // 공정은 딸린 표를 따른다 — 새 알림이 표를 갈 때만 그 알림의 공정으로(표를 두면 앞 공정 그대로).
            ...(note.tables?.length ? { processes: (note as ProcessNote).processes } : {}),
            target: note.target ?? before.target,
            at: now,
            n: before.n + 1,
            resolvedAt: null,
            read: false,
          })
        } else {
          id = newId(now)
          rows.push({
            id,
            code: note.code,
            kind: 'event',
            short: note.short,
            ...fresh,
            scopeLabel: note.scope_label ?? '',
            target: note.target ?? null,
            tables: note.tables ?? [],
            ...processesOf(note),
            key,
            at: now,
            first: now,
            n: 1,
            resolvedAt: null,
            read: false,
          })
        }
        raise(id, true, isFlash(note))
        changed = true
      }
      if (!changed) return
      const trimmed = kept(rows, now)
      // 보관에서 걷힌 줄의 칸 거동은 버린다(줄 id 가 칸 id 다).
      const alive = new Set(trimmed.map((row) => row.id))
      for (const id of Object.keys(live)) if (!alive.has(id)) delete live[id]
      if (storage) {
        save(LOG_KEY, trimmed)
        save(SEEN_KEY, seen)
      }
      set({ rows: trimmed, seen, toasts: toasts.filter((id) => alive.has(id)), result, live, placed, rev: get().rev + 1 })
    },
    dismiss: (id, seen = true, now = Date.now()) => {
      const { toasts, result, live } = get()
      if (!toasts.includes(id)) return
      const held = live[id]
      set({
        toasts: toasts.filter((item) => item !== id),
        result: result === id ? null : result,
        live: held && seen ? { ...live, [id]: { ...held, goneAt: now } } : live,
      })
    },
    readAll: () => {
      const rows = get().rows.map((row) => (row.read ? row : { ...row, read: true }))
      if (storage) save(LOG_KEY, rows)
      set({ rows })
    },
    markRead: (ids) => {
      const want = new Set(ids)
      if (!get().rows.some((row) => !row.read && want.has(row.id))) return
      const rows = get().rows.map((row) => (row.read || !want.has(row.id) ? row : { ...row, read: true }))
      if (storage) save(LOG_KEY, rows)
      set({ rows })
    },
    settle: (keys, now = Date.now()) => {
      const want = new Set(keys)
      const gone = new Set(get().rows.filter((row) => row.kind === 'event' && row.resolvedAt === null && want.has(eventKey(row))).map((row) => row.id))
      if (!gone.size) return
      const rows = get().rows.map((row) => (gone.has(row.id) ? { ...row, resolvedAt: now, resolvedWhy: 'gone' as const, read: true } : row))
      const { toasts, result, live } = get()
      const nextLive = { ...live }
      for (const id of gone) if (toasts.includes(id) && nextLive[id]) nextLive[id] = { ...nextLive[id], goneAt: now }
      if (storage) save(LOG_KEY, rows)
      set({
        rows,
        toasts: toasts.filter((id) => !gone.has(id)),
        result: result !== null && gone.has(result) ? null : result,
        live: nextLive,
        rev: get().rev + 1,
      })
    },
  }))
}

export const alertsStore = createAlertsStore()

/** 알림 줄의 화면(이름 · 주소). */
export type AlarmPage = { title: string; href: string }

// 지금 보는 화면 — 지금 앱은 회차마다 그 화면을 적고(alerts.note_page — 탭 이름 · 주소) 화면 없는 꼴(pageless — 공지판 등)이 아니면
// 모든 표지가 그 화면 · 주소를 단다. 바깥 틀(껍데기 · 사이드바 팝업 · 표 도구 막대 등)이 넣는 알림도 그 회차 화면에 달려 Alarm 화면
// 거르기 · 「그 화면으로」 가 선다. 껍데기가 지금 탭이 바뀔 때마다 적는다. 서버가 실은 note.page 는 그대로 이긴다.
let shownPage: AlarmPage = { title: '', href: '' }

/** 지금 보는 화면을 적는다(껍데기 — 지금 alerts.note_page). */
export function notePage(page: AlarmPage): void {
  shownPage = page
}

/** 지금 보는 화면(지금 alerts.current_page) — 바깥 틀이 넣는 알림의 화면 칸. */
export function currentPage(): AlarmPage {
  return shownPage
}

export function useAlerts<T>(pick: (state: AlertsState) => T): T {
  return useStore(alertsStore, pick)
}

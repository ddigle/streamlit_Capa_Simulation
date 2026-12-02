// Purpose: 설비 마스터 표 규칙 — 한꺼번에 고치기의 칸 수 · 날짜 밀기 · 잠긴 단추의 까닭.
// 지금 grid.js `<grid-plan>` 와 쌍둥이(공용 사례 파일로 맞댄다). 까닭 글은
// 서버 문장으로 옮길 몫(결정 4)이라 화면을 옮길 때 서버 글 표로 바꾼다.

export interface PlanRow {
  values: Readonly<Record<string | number, unknown>> | readonly unknown[]
  [key: string]: unknown
}

type Locked = (row: PlanRow, col: number | string) => boolean

function cellOf(row: PlanRow, col: number | string): unknown {
  return (row.values as Record<string | number, unknown>)[col]
}

/** 밀 날 수 — 음수(「−」 기호도) 받음, 0 · 꼴 밖이면 null. */
export function parseDays(text: unknown): number | null {
  const value = String(text == null ? '' : text)
    .trim()
    .replace(/−/g, '-')
    .replace(/^\+/, '')
  if (!/^-?\d+$/.test(value)) return null
  const days = Number(value)
  return days === 0 ? null : days
}

export function shiftIso(iso: string, days: number): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null
  const moment = new Date(iso + 'T00:00:00Z')
  if (Number.isNaN(moment.getTime())) return null
  moment.setUTCDate(moment.getUTCDate() + days)
  return moment.toISOString().slice(0, 10)
}

export function planSet(rows: readonly PlanRow[], col: number | string, text: unknown, locked: Locked): number {
  const value = String(text == null ? '' : text).trim()
  return rows.filter((row) => !locked(row, col) && String(cellOf(row, col) || '').trim() !== value).length
}

export function planShift(rows: readonly PlanRow[], cols: readonly (number | string)[], days: number | null, locked: Locked): number {
  if (days === null) return 0
  let count = 0
  for (const row of rows) {
    for (const col of cols) {
      if (!locked(row, col) && shiftIso(String(cellOf(row, col) || ''), days)) count += 1
    }
  }
  return count
}

export function searchLockText(query: unknown): string {
  return String(query || '').trim() ? '' : '설비명을 치면 누를 수 있습니다'
}

export function conditionLockText(picked: unknown, rows: number): string {
  if (rows) return ''
  return picked ? '조건에 맞는 호기가 없습니다' : '조건을 고르면 누를 수 있습니다'
}

export function loadAllLockText(shown: number, total: number): string {
  return total && shown >= total ? '전체를 불러왔습니다' : ''
}

export function applyLockText(count: number, ready: boolean, lockReason: string): string {
  if (count) return ''
  if (lockReason) return lockReason
  return ready ? '바뀔 칸이 없습니다' : '넣을 값을 고르면 누를 수 있습니다'
}

export function shiftLockText(count: number, days: number | null, lockReason: string): string {
  if (count) return ''
  if (lockReason) return lockReason
  return days === null ? '밀 날 수를 적으면 누를 수 있습니다' : '밀 일정이 있는 칸이 없습니다'
}

/** 일정이 있는 칸이 모두 잠겼으면 그 첫 칸([줄, 칸]) — 풀린 일정이 있거나 일정이 없으면 null. */
export function lockedShiftCell(rows: readonly PlanRow[], cols: readonly (number | string)[], locked: Locked): [PlanRow, number | string] | null {
  let first: [PlanRow, number | string] | null = null
  for (const row of rows) {
    for (const col of cols) {
      if (!shiftIso(String(cellOf(row, col) || ''), 0)) continue
      if (!locked(row, col)) return null
      if (!first) first = [row, col]
    }
  }
  return first
}

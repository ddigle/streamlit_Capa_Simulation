// Purpose: 편집 표 바닥 — 칸 폭 맞춤 · 끌어 바꾸기 · 표마다 브라우저 저장.
// 지금 범용 그리드 eg_toolbar.js `<eg-width>` 와 쌍둥이(공용 사례 파일로 맞댄다).
import { clampNum } from './nav.ts'

export type Measure = (text: string, head: boolean) => number

/** 머리 글(굵게) + headPad 와 칸 글 + pad 가운데 넓은 쪽을 [low, high] 로. 같은 글은 한 번만 잰다. numeric 이면 가장 긴 글보다 두 글자 넘게 짧은 글은 재지 않는다. */
export function fitWidth(
  texts: Iterable<string>,
  measure: Measure,
  head: unknown,
  pad: number,
  headPad: number,
  low: number,
  high: number,
  numeric: boolean,
): number {
  let most = measure(String(head), true) + headPad
  const seen = new Set<string>()
  let longest = 0
  for (const text of texts) {
    if (seen.has(text)) continue
    seen.add(text)
    if (text.length > longest) longest = text.length
  }
  for (const text of seen) {
    if (text === '' || (numeric && text.length < longest - 2)) continue
    const width = measure(text, false) + pad
    if (width > most) most = width
  }
  return clampNum(Math.ceil(most), low, high)
}

/** 머리 경계 끌기 — 누른 자리에서 옮긴 만큼, [low, high] 로. */
export function dragWidth(startWidth: number, startX: number, x: number, low: number, high: number): number {
  return clampNum(Math.round(startWidth + x - startX), low, high)
}

/** 숨긴 칸 기억 열쇠 — 칸 폭 장부와 같은 꼴(표마다 · 이 브라우저만, grid-21). 값은 숨긴 칸 이름 목록. */
export function hiddenStoreKey(host: string, table: string): string {
  return 'capa-edit-grid-v1:' + host + ':' + table + ':hidden'
}

/** 숨긴 칸 이름 읽기 — 없거나 깨졌으면 빈 목록. */
export function readHidden(store: WidthStorage | null, key: string): string[] {
  try {
    const raw = store?.getItem(key)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === 'string') : []
  } catch {
    return []
  }
}

/** 숨긴 칸 이름 쓰기 — 빈 목록이면 지운다. 저장소를 못 쓰면 조용히 넘긴다(그 회차 메모리만). */
export function writeHidden(store: (WidthStorage & { removeItem?: (key: string) => void }) | null, key: string, names: readonly string[]): void {
  try {
    if (!names.length) store?.removeItem?.(key)
    else store?.setItem(key, JSON.stringify(names))
  } catch {
    // 저장 막힘(사생활 창 등) — 그 회차만.
  }
}

export function widthStoreKey(host: string, table: string): string {
  return 'capa-edit-grid-v1:' + host + ':' + table + ':widths'
}

/** 칸 이름(저장 열쇠) — 분류 칸 'k:이름', 값 칸 'v:월'. 월이 밀려도 같은 이름 칸의 폭을 되찾는다. */
export function widthNames(keyCols: readonly ({ name?: unknown } | null)[], valueCols: readonly unknown[]): string[] {
  return keyCols.map((col) => 'k:' + String(col && col.name)).concat(valueCols.map((name) => 'v:' + String(name)))
}

export interface WidthStorage {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
}

/** 저장된 폭 — 없거나 읽지 못하면 null. 저장에 없는 칸은 fallback 폭, 저장 값은 [low, high] 로. */
export function readWidths(
  storage: WidthStorage | null | undefined,
  key: string,
  names: readonly string[],
  fallback: readonly number[],
  low: number,
  high: number,
): number[] | null {
  let saved: unknown = null
  try {
    const text = storage ? storage.getItem(key) : null
    saved = text ? JSON.parse(text) : null
  } catch {
    return null
  }
  if (!saved || typeof saved !== 'object' || Array.isArray(saved)) return null
  const book = saved as Record<string, unknown>
  let found = 0
  const widths = names.map((name, c) => {
    const value = Number(book[name])
    if (!Number.isFinite(value) || value <= 0) return fallback[c] as number
    found += 1
    return clampNum(Math.round(value), low, high)
  })
  return found ? widths : null
}

/** 폭을 저장한다(지금 칸 이름만). 저장하지 못하면 false. */
export function writeWidths(storage: WidthStorage | null | undefined, key: string, names: readonly string[], widths: readonly number[]): boolean {
  if (!storage) return false
  const saved: Record<string, number> = {}
  names.forEach((name, c) => {
    saved[name] = Math.round(widths[c] as number)
  })
  try {
    storage.setItem(key, JSON.stringify(saved))
    return true
  } catch {
    return false
  }
}

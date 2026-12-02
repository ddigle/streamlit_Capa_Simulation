// Purpose: 설비 마스터 표 규칙 — 붙인 글을 칸 판으로(한 칸이면 null — 보통 붙여넣기), 붙일 자리, 설비명 열로 줄 맞대기.
// 지금 grid.js
// `<grid-paste>` 와 쌍둥이(공용 사례 파일로 맞댄다). 읽기는 바닥의 readClipboard 하나(CR 버림 옵션)를 쓴다.
import { readClipboard, type Matrix } from '../clip.ts'

/** 붙인 글 → 칸 판. 탭 · 줄바꿈이 없으면(한 칸) null. \r 은 버린다. */
export function parseClipboard(text: unknown): Matrix | null {
  const body = String(text == null ? '' : text).replace(/\r/g, '').replace(/\n$/, '')
  if (!/[\t\n]/.test(body)) return null
  return readClipboard(text, 'drop')
}

export interface EquipPastePlan {
  ids: string[]
  cols: string[]
  rows: (string | null)[][]
  cut: number
  skipped: number
  count: number
  tooMany: boolean
}

/** 붙일 자리 — 시작 줄 · 칸부터 보이는 차례대로. 표 끝을 넘은 줄은 cut, 칸 끝을 넘거나 잠긴 칸은 skipped(그 칸은 null). */
export function planPaste(
  cells: readonly (readonly string[])[],
  startRow: number,
  startCol: number,
  rowIds: readonly string[],
  colNames: readonly string[],
  editable: (id: string, col: string) => boolean,
  limit: number,
): EquipPastePlan {
  const height = Math.min(cells.length, Math.max(rowIds.length - startRow, 0))
  const width = cells.reduce((most, line) => Math.max(most, line.length), 0)
  const cols = colNames.slice(startCol, startCol + width)
  const ids = rowIds.slice(startRow, startRow + height)
  let skipped = 0
  let count = 0
  const rows = ids.map((id, r) => {
    const line = cells[r] ?? []
    skipped += Math.max(line.length - cols.length, 0)
    return cols.map((col, c) => {
      if (c >= line.length) return null
      if (!editable(id, col)) {
        skipped += 1
        return null
      }
      count += 1
      return line[c] ?? null
    })
  })
  const total = cells.reduce((sum, line) => sum + line.length, 0)
  return { ids, cols, rows, cut: cells.length - height, skipped, count, tooMany: total > limit }
}

export interface NameMatch {
  ids: string[]
  missing: string[]
  twice: string[]
}

/** 설비명 열부터 붙인 덩이의 줄 — 첫 열 설비명으로 보이는 줄([id, 설비명])을 맞댄다. 못 맞댄 이름이 하나라도 있으면 붙이지 않는다. */
export function pasteRowsByName(cells: readonly (readonly unknown[])[], rows: readonly (readonly [string, unknown])[]): NameMatch {
  const byName = new Map<string, string | null>()
  for (const [id, name] of rows) {
    const key = String(name == null ? '' : name).trim()
    if (key) byName.set(key, byName.has(key) ? null : id)
  }
  const ids: string[] = []
  const missing: string[] = []
  const twice: string[] = []
  const seen = new Set<string>()
  for (const line of cells) {
    const key = String(line[0] == null ? '' : line[0]).trim()
    const id = key ? byName.get(key) : null
    if (!id) missing.push(key)
    else if (seen.has(key)) twice.push(key)
    else ids.push(id)
    seen.add(key)
  }
  return { ids, missing, twice }
}

/** 못 맞댄 이름의 한 줄 — 앞 셋만(빈 이름은 「빈 설비명」). 다 맞댔으면 빈 글. 이 글은 서버 문장으로 옮길 몫(결정 4)이다. */
export function namePasteRefusal(matched: NameMatch): string {
  const list = (names: readonly string[]) => {
    const shown = names.slice(0, 3).map((name) => name || '빈 설비명').join(', ')
    return names.length > 3 ? shown + ' 외 ' + (names.length - 3).toLocaleString() + '개' : shown
  }
  if (matched.missing.length) {
    return (
      '붙인 설비명 ' +
      matched.missing.length.toLocaleString() +
      '개를 표에서 찾지 못해 붙이지 않았습니다 — ' +
      list(matched.missing) +
      ' · 찾기 칸으로 불러온 뒤 다시 붙입니다'
    )
  }
  if (matched.twice.length) return '붙인 글에 같은 설비명이 두 번 있어 붙이지 않았습니다 — ' + list(matched.twice)
  return ''
}

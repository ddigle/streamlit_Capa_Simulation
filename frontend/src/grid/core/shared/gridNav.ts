// Purpose: 설비 마스터 · 시나리오 목록 공용 — 옆 · 위아래 칸 찾기(잠긴 칸 · 지운 줄 건너뜀).
// 지금 grid_shared_assets/nav.js `<grid-nav>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export interface RowCol {
  row: number
  col: number
}

export type Dir = 'right' | 'left' | 'down' | 'up'

/** 옆 · 위아래 칸. 잠긴 칸은 건너뛰고 한 방향으로 limit 칸까지만 찾는다. */
export function nextCell(
  rowCount: number,
  colCount: number,
  from: RowCol,
  dir: Dir,
  editable: (row: number, col: number) => boolean,
  limit?: number,
): RowCol | null {
  let row = from.row
  let col = from.col
  const most = Number.isInteger(limit) ? (limit as number) : 80
  for (let step = 0; step < most; step += 1) {
    if (dir === 'right') col += 1
    else if (dir === 'left') col -= 1
    else if (dir === 'down') row += 1
    else row -= 1
    if (row < 0 || row >= rowCount || col < 0 || col >= colCount) return null
    if (editable(row, col)) return { row, col }
  }
  return null
}

/** 화살표가 옮겨 갈 칸(줄 id · 칸) — ids 는 화면 차례의 모든 줄(지운 줄도). 지금 칸을 못 찾으면 null. */
export function moveFocus<C>(ids: readonly string[], cols: readonly C[], at: { id: string; col: C }, dir: Dir): { id: string; col: C } | null {
  const from = { row: ids.indexOf(at.id), col: cols.indexOf(at.col) }
  if (from.row < 0 || from.col < 0) return null
  const next = nextCell(ids.length, cols.length, from, dir, () => true, 1)
  return next ? { id: ids[next.row] as string, col: cols[next.col] as C } : null
}

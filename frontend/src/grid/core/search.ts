// Purpose: 편집 표 바닥 — 찾기(보이는 글에서 대소문자 무시 부분 일치).
// 칸 번호는 보기 좌표 r × cols + c. 지금 범용 그리드 eg_toolbar.js
// `<eg-search>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export function searchNeedle(query: unknown): string {
  return String(query === null || query === undefined ? '' : query).trim().toLowerCase()
}

export function searchHas(text: unknown, needle: string): boolean {
  return needle !== '' && String(text).toLowerCase().indexOf(needle) >= 0
}

/** test(r, c) 가 참인 칸 번호(오름차순). */
export function searchCells(rows: number, cols: number, test: (r: number, c: number) => boolean): Int32Array {
  const found: number[] = []
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) if (test(r, c)) found.push(r * cols + c)
  }
  return Int32Array.from(found)
}

/** 칸 번호의 자리(없으면 -1) — 목록은 오름차순이다. */
export function searchIndex(list: ArrayLike<number>, cell: number): number {
  let low = 0
  let high = list.length - 1
  while (low <= high) {
    const mid = (low + high) >> 1
    const at = list[mid] as number
    if (at === cell) return mid
    if (at < cell) low = mid + 1
    else high = mid - 1
  }
  return -1
}

/** 다음(dir 1) · 이전(-1) 일치의 자리. at 이 일치 자리면 한 걸음, -1 이면 from 칸에서. 끝과 처음이 이어 돈다. 없으면 -1. */
export function searchStep(list: ArrayLike<number>, at: number, dir: number, from: number): number {
  const n = list.length
  if (!n) return -1
  if (at >= 0) return (((at + dir) % n) + n) % n
  let low = 0
  let high = n
  while (low < high) {
    const mid = (low + high) >> 1
    if ((list[mid] as number) < from) low = mid + 1
    else high = mid
  }
  if (dir > 0) return low < n ? low : 0
  return low > 0 ? low - 1 : n - 1
}

// Purpose: 편집 표 바닥 — 칸 폭 → 왼쪽 끝 자리 · 고정 칸 수.
// 지금 범용 그리드 eg_pure.js `<eg-layout>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export function columnLefts(widths: readonly number[]): { lefts: number[]; total: number } {
  const lefts: number[] = []
  let x = 0
  for (const width of widths) {
    lefts.push(x)
    x += width
  }
  return { lefts, total: x }
}

/** 앞에서부터 열쇠 칸을 고정하되 누적 폭이 표 폭 × ratio 를 넘는 칸부터는 풀어 함께 굴린다(첫 열쇠 칸은 늘 고정). */
export function frozenCount(widths: readonly number[], keyCount: number, gridWidth: number, ratio: number): number {
  if (keyCount <= 0) return 0
  const limit = Math.max(gridWidth, 0) * ratio
  let used = widths[0] || 0
  let count = 1
  while (count < keyCount && used + (widths[count] || 0) <= limit) {
    used += widths[count] || 0
    count += 1
  }
  return count
}

export function colAtX(lefts: readonly number[], x: number): number {
  let low = 0
  let high = lefts.length - 1
  while (low < high) {
    const mid = (low + high + 1) >> 1
    if ((lefts[mid] as number) <= x) low = mid
    else high = mid - 1
  }
  return Math.max(low, 0)
}

export interface KeyColumn {
  name?: string
  width?: number
}

export function defaultWidths(keyCols: readonly (KeyColumn | null)[], valueCount: number, keyWidth: number, valueWidth: number): number[] {
  const widths = keyCols.map((col) => (Number(col && col.width) > 0 ? Number(col && col.width) : keyWidth))
  for (let c = 0; c < valueCount; c += 1) widths.push(valueWidth)
  return widths
}

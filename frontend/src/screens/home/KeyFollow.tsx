// Purpose: HOME 주요공정 줄 · 열 따라 보기 — 히트맵 칸에 올리면 그 공정 줄(라벨 칸 + 월 칸 전체 폭)과 그 달 열(그 그림 높이)에 옅은 띠를 얹고, 떠나면 걷는다(풍선은 그림 그대로).
// 띠 둘은 서로 다른 자리(slots.keyLabel · keyMonths)라 올린 칸을 화면 값 칸(follow.KEY_FOLLOW)에 둔다 — 올림 귀(keyHover)가 쓰고 겹층이 읽는다.
import { useEffect } from 'react'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { KEY_FOLLOW, cellOfPoint } from './follow.ts'
import { Band } from './overlay/Band.tsx'
import { Layer } from './overlay/Layer.tsx'
import type { MarkCell } from './overlay/marks.ts'
import { SCREEN, type FigureHover, type MarkBox } from './types.ts'

/** 따라 보는 칸의 띠 — 라벨 칸은 그 줄, 월 칸은 그 줄(그림 폭 전체) + 그 달 열(그림 높이 전체). */
export function keyBands(cell: MarkCell | undefined, side: 'label' | 'months', width: number, height: number): MarkBox[] {
  if (!cell) return []
  const row = { x: 0, y: cell.y, w: width, h: cell.h }
  return side === 'label' ? [row] : [row, { x: cell.x, y: 0, w: cell.w, h: height }]
}

export function KeyFollow(props: { side: 'label' | 'months'; cells: readonly MarkCell[]; width: number; height: number }) {
  const [at] = useScreenValue<number | null>(SCREEN, KEY_FOLLOW, null)
  // 화면을 떠나면(내려놓음) 걷는다 — 다시 열면 올림 없이 선다.
  useEffect(() => () => writeScreenValue(SCREEN, KEY_FOLLOW, null), [])
  const cell = at === null ? undefined : props.cells[at]
  return (
    <Layer name="key-follow">
      <Band boxes={keyBands(cell, props.side, props.width, props.height)} />
    </Layer>
  )
}

/** 주요공정 월 그림 올림 귀 — 올린 점의 칸을 따라 보고, 떠나면 걷는다. */
export function keyHover(cells: readonly MarkCell[], monthLabels: readonly string[], height: number | undefined): FigureHover {
  return {
    onHover: (points) => writeScreenValue(SCREEN, KEY_FOLLOW, cellOfPoint(points, cells, monthLabels, height)),
    onUnhover: () => writeScreenValue(SCREEN, KEY_FOLLOW, null),
  }
}

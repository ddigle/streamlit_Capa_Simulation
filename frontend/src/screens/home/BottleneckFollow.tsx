// Purpose: HOME 상세 B/N 같은 공정 따라 보기 — 따라 보는 공정(follow.BN_FOLLOW)의 칸마다 2px 테, 나머지 칸에 옅은 막, 그 공정의 경고 · 부족 칸에만 칸 오른쪽 끝 확보율 칩을 얹는다(셈 · 판정 · 글은 서버 marks 그대로).
// 따라 볼 공정은 마우스 올림(bnHover — 상세 B/N 월 그림 올림 귀)과 키보드 한 칸(BottleneckKeys)이 정한다. 칸 누름은 지금처럼 공정 Capa 상세 열기다(보드 답 MB-CHART2 ① 다).
import { useEffect } from 'react'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { BN_FOLLOW, cellOfPoint } from './follow.ts'
import { Chip } from './overlay/Chip.tsx'
import { Layer } from './overlay/Layer.tsx'
import type { MarkCell } from './overlay/marks.ts'
import { Ring } from './overlay/Ring.tsx'
import { Veil } from './overlay/Veil.tsx'
import { SCREEN, type FigureHover, type MarkVerdict } from './types.ts'

/** 확보율 칩을 다는 판정 — 경고 · 부족(확보 칸은 칸 색이 말해 숫자를 두지 않는다). */
export const CHIP_VERDICTS: ReadonlySet<MarkVerdict> = new Set(['warning', 'shortage'])

/** 보이는 칸 — 접힌 순위(limit 넘음)는 뺀다. */
export function shownCells(cells: readonly MarkCell[], limit?: number): MarkCell[] {
  return limit === undefined ? [...cells] : cells.filter((cell) => (cell.rank ?? 0) <= limit)
}

/** 따라 보는 공정의 테 · 나머지 막 · 확보율 칩 칸. 공정이 없으면 모두 빈 목록. */
export function followParts(cells: readonly MarkCell[], process: string | null, limit?: number) {
  const shown = shownCells(cells, limit)
  if (process === null) return { rings: [], veils: [], chips: [] }
  const same = shown.filter((cell) => cell.process === process)
  return {
    rings: same,
    veils: shown.filter((cell) => cell.process !== process),
    chips: same.filter((cell) => cell.verdict !== null && CHIP_VERDICTS.has(cell.verdict) && cell.rate !== null),
  }
}

export function BottleneckFollow(props: { cells: readonly MarkCell[]; limit?: number | undefined }) {
  const [process] = useScreenValue<string | null>(SCREEN, BN_FOLLOW, null)
  // 화면을 떠나면(내려놓음) 걷는다.
  useEffect(() => () => writeScreenValue(SCREEN, BN_FOLLOW, null), [])
  const parts = followParts(props.cells, process, props.limit)
  return (
    <Layer name="bn-follow">
      <Veil boxes={parts.veils} />
      <Ring boxes={parts.rings} />
      {parts.chips.map((cell) => (
        <Chip key={`${cell.m}-${cell.rank ?? 0}`} box={cell} text={cell.rate ?? ''} />
      ))}
    </Layer>
  )
}

/** 상세 B/N 월 그림 올림 귀 — 올린 칸의 공정을 따라 보고, 떠나면 걷는다. 점 y 는 올린 그림의 높이로 읽는다(접은 꼴 짝이면 그 짝 높이). */
export function bnHover(cells: readonly MarkCell[], monthLabels: readonly string[], height: number | undefined): FigureHover {
  return {
    onHover: (points, figure) => {
      const at = cellOfPoint(points, cells, monthLabels, figure?.layout.height ?? height)
      writeScreenValue(SCREEN, BN_FOLLOW, at === null ? null : (cells[at]?.process ?? null))
    },
    onUnhover: () => writeScreenValue(SCREEN, BN_FOLLOW, null),
  }
}

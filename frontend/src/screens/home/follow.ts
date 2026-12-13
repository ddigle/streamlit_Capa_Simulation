// Purpose: HOME 따라 보기 상태 — 주요공정 · 상세 B/N 겹층(라벨 칸 · 월 칸 두 자리)과 올림 귀가 함께 읽고 쓰는 값(화면 값 칸 — 짓개는 훅을 부르지 않는다)과 올린 점을 marks 칸으로 읽는 셈.
import type { ChartPoint } from '../../charts/index.ts'
import type { MarkCell } from './overlay/marks.ts'

/** 주요공정 따라 보기 — 올린 칸(marks key 칸 차례 번호) 또는 null. */
export const KEY_FOLLOW = 'key.follow'

/** 올린 점 → 그 칸의 marks 칸 차례 번호(없으면 null). 달은 표적 customdata 첫 칸(달 글)으로, 줄은 점 y 로 찾는다 — 「데이터 1 = 1px」 그림이라
 *  그림 높이 − y 가 그 칸 가운데의 위 기준 px 다. 과거 실적 칸(이동 정보 공정이 빈 칸)도 같은 길이다. */
export function cellOfPoint(points: readonly ChartPoint[], cells: readonly MarkCell[], monthLabels: readonly string[], height: number | undefined): number | null {
  if (height === undefined) return null
  for (const point of points) {
    const label = Array.isArray(point.customdata) ? (point.customdata as unknown[])[0] : undefined
    const m = typeof label === 'string' ? monthLabels.indexOf(label) : -1
    const y = Number(point.y)
    if (m < 0 || !Number.isFinite(y)) continue
    const center = height - y
    const index = cells.findIndex((cell) => cell.m === m && center >= cell.y && center <= cell.y + cell.h)
    if (index >= 0) return index
  }
  return null
}

/** 상세 B/N 따라 보기 — 따라 보는 원 공정 이름(marks bn 칸의 process) 또는 null. 마우스 올림 · 키보드 초점 칸이 쓴다. */
export const BN_FOLLOW = 'bn.follow'

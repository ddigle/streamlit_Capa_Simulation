// Purpose: HOME 겹층 재료(서버 home/marks) 읽기 — 배열 줄을 칸 이름 사전으로 풀고, 짓개가 맥락에서 marks 덩이를 꺼낸다.
import type { SlotContext } from '../slots.tsx'
import type { HomeMarks, MarkVerdict } from '../types.ts'

/** 겹층이 그리는 칸 하나 — 자리(x · y · w · h)는 그 그림 왼쪽 위 기준 px. */
export type MarkCell = {
  m: number
  process: string | null
  verdict: MarkVerdict | null
  rate: string | null
  x: number
  y: number
  w: number
  h: number
  link: unknown[] | null
  rank: number | null
}

export type MarkFigure = 'lob' | 'top5' | 'key' | 'bn'

/** 응답의 marks 덩이(옛 응답 · 그림을 싣지 않은 판이면 undefined). */
export function homeMarks(ctx: Pick<SlotContext, 'block'>): HomeMarks | undefined {
  return ctx.block<HomeMarks>('marks')
}

/** 그림 하나의 칸 — 서버 줄 꼴(cols) 차례대로 읽는다(top5 · bn 은 끝 칸이 순위). */
export function markCells(marks: HomeMarks | undefined, figure: MarkFigure): MarkCell[] {
  if (!marks) return []
  return marks[figure].map(([m, process, verdict, rate, x, y, w, h, link, rank]) => ({
    m,
    process,
    verdict,
    rate,
    x,
    y,
    w,
    h,
    link,
    rank: rank ?? null,
  }))
}

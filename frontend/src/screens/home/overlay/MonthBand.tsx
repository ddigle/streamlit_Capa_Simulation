// Purpose: HOME 이번 달 세로 띠 — 요청의 업무 오늘이 든 달 칸(서버 marks.now)을 월 칸 전체 높이의 옅은 띠 + 위 3px 진한 줄로 꿰고, 판을 내렸을 때 다시 세운 달 머리 줄에도 같은 칸에 3px 줄을 단다.
// 글자는 두지 않는다. 달이 월 축에 없으면(now 없음) 아무것도 그리지 않는다. 자리는 칸 번호 × 칸 폭(월 칸 · 머리 줄 strip 모두 왼쪽 0 기준).
import type { HomeMarks } from '../types.ts'

type Now = NonNullable<HomeMarks['now']>

/** 월 칸(capa-home-month-canvas) 안 — 그림 넷 + 제목 띠 짝 빈 칸 전체 높이. */
export function MonthBand(props: { now: Now | null; monthWidth: number }) {
  const { now } = props
  if (!now) return null
  return <div className="capa-home-month-band" aria-hidden="true" data-m={now.m} style={{ left: now.m * props.monthWidth, width: props.monthWidth }} />
}

/** 다시 세운 달 머리 줄(StuckHead strip) 안 — 같은 칸 위 3px 줄(가로 자리는 strip 이 월 칸을 따라감). */
export function MonthHeadLine(props: { now: Now | null; monthWidth: number }) {
  const { now } = props
  if (!now) return null
  return <span className="capa-home-month-head-line" aria-hidden="true" data-m={now.m} style={{ left: now.m * props.monthWidth, width: props.monthWidth }} />
}

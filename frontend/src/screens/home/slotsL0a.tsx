// Purpose: HOME 판 화면 자리 짓개 — 겹층 · 이번 달 띠 · 달 넘기기 몫(갈래 L0a). 서버 marks 덩이가 없으면(옛 응답) 자리를 내지 않는다.
import { MONTH_STEP_RESERVE_PX, MonthStep } from './MonthStep.tsx'
import { MonthBand, MonthHeadLine } from './overlay/MonthBand.tsx'
import { homeMarks } from './overlay/marks.ts'
import type { SlotContext } from './slots.tsx'
import type { BoardSlots } from './types.ts'

export function slotsL0a(ctx: SlotContext): Partial<BoardSlots> {
  const marks = homeMarks(ctx)
  if (!marks) return {}
  const width = ctx.layout.month_width
  const step: Partial<BoardSlots> = { scrollEnd: <MonthStep monthWidth={width} now={marks.now} />, scrollEndWidth: MONTH_STEP_RESERVE_PX }
  if (!marks.now) return step
  return {
    canvas: <MonthBand now={marks.now} monthWidth={width} />,
    head: <MonthHeadLine now={marks.now} monthWidth={width} />,
    ...step,
  }
}

// Purpose: HOME 판 화면 자리 짓개 — 판정 범례 · 생산계획 LOB 보기 · 제품 비중 범례 몫(갈래 L1 이 채움).
import { LobChartSwitch, type LobChartBlock } from './LobChartSwitch.tsx'
import { homeMarks } from './overlay/marks.ts'
import type { SlotContext } from './slots.tsx'
import type { BoardSlots } from './types.ts'

export function slotsL1(ctx: SlotContext): Partial<BoardSlots> {
  const marks = homeMarks(ctx)
  const chart = ctx.block<LobChartBlock>('lob_chart')
  const row = marks?.lob_label
  if (!chart || !row) return {}
  return { lobLabel: <LobChartSwitch block={chart} box={row} store={ctx.home} /> }
}

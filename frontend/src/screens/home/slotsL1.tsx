// Purpose: HOME 판 화면 자리 짓개 — 판정 범례 · 생산계획 LOB 보기 · 제품 비중 범례 몫(갈래 L1 이 채움).
import { LegendChips, type LegendBlock } from './LegendChips.tsx'
import { LobChartSwitch, type LobChartBlock } from './LobChartSwitch.tsx'
import { homeMarks } from './overlay/marks.ts'
import { ShareFocus, type ShareLegend } from './ShareFocus.tsx'
import type { SlotContext } from './slots.tsx'
import type { BoardSlots } from './types.ts'

export function slotsL1(ctx: SlotContext): Partial<BoardSlots> {
  const marks = homeMarks(ctx)
  const chart = ctx.block<LobChartBlock>('lob_chart')
  const share = ctx.block<ShareLegend>('share.legend')
  const legend = ctx.block<LegendBlock>('legend')
  const row = marks?.lob_label
  const label = [
    chart && row ? <LobChartSwitch key="lob-chart" block={chart} box={row} store={ctx.home} /> : null,
    share?.items.length ? <ShareFocus key="share-focus" legend={share} /> : null,
  ].filter(Boolean)
  return {
    ...(label.length ? { lobLabel: label } : {}),
    ...(legend ? { legend: <LegendChips block={legend} /> } : {}),
  }
}

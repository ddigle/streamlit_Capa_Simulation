// Purpose: HOME 판 화면 자리 짓개 — 판정 범례 · 생산계획 LOB 보기 · 제품 비중 범례 몫(갈래 L1 이 채움).
import { LegendChips, LegendVeil, type LegendBlock } from './LegendChips.tsx'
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
  // 판정 끔 막 — 범례 칩이 끈 판정의 칸(네 그림 — Top 5 는 LOB 월 그림 안 · 과부족 보기 LOB 칸은 막대 끝 밖 글 자리까지)을 덮는다.
  const veils: Partial<BoardSlots> =
    legend && marks
      ? {
          lobMonths: <LegendVeil marks={marks} figures={['lob', 'top5']} lobTexts={chart?.texts} />,
          keyMonths: <LegendVeil marks={marks} figures={['key']} />,
          bnMonths: <LegendVeil marks={marks} figures={['bn']} />,
        }
      : {}
  return {
    ...(label.length ? { lobLabel: label } : {}),
    ...(legend ? { legend: <LegendChips block={legend} /> } : {}),
    ...veils,
  }
}

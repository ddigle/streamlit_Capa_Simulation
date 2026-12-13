// Purpose: HOME 판 화면 자리 짓개 — 주요공정 · 상세 B/N 따라 보기 · 접기 몫(갈래 L3). 서버 marks 덩이가 없으면(옛 응답) 자리를 내지 않는다.
import { homeCellLink } from '../../charts/index.ts'
import { BottleneckFollow, bnHover } from './BottleneckFollow.tsx'
import { BottleneckKeys, hitNames } from './BottleneckKeys.tsx'
import { openProcessDetail } from './HomeBoard.tsx'
import { KeyFollow, keyHover } from './KeyFollow.tsx'
import { homeMarks, markCells } from './overlay/marks.ts'
import type { SlotContext } from './slots.tsx'
import type { BoardSlots, Sections } from './types.ts'

export function slotsL3(ctx: SlotContext): Partial<BoardSlots> {
  const marks = homeMarks(ctx)
  if (!marks) return {}
  const slots: Partial<BoardSlots> = {}
  const key = markCells(marks, 'key')
  if (key.length) {
    const height = ctx.figures.keyMonths?.layout.height ?? 0
    slots.keyLabel = <KeyFollow side="label" cells={key} width={ctx.layout.label_width} height={height} />
    slots.keyMonths = <KeyFollow side="months" cells={key} width={ctx.monthLabels.length * ctx.layout.month_width} height={height} />
    slots.keyHover = keyHover(key, ctx.monthLabels, ctx.figures.keyMonths?.layout.height)
  }
  const bn = markCells(marks, 'bn')
  if (bn.length) {
    const figure = ctx.figures.bnMonths
    const title = ctx.block<Sections>('sections')?.bottleneck ?? '상세 B/N 공정'
    slots.bnMonths = (
      <>
        <BottleneckFollow cells={bn} />
        <BottleneckKeys
          cells={bn}
          monthLabels={ctx.monthLabels}
          monthWidth={ctx.layout.month_width}
          label={title}
          names={hitNames(figure, bn, ctx.monthLabels)}
          onOpen={(cell) => openProcessDetail({ points: [], link: homeCellLink(cell.link) }, ctx.home.getState().toggles, 'bottleneck')}
        />
      </>
    )
    slots.bnHover = bnHover(bn, ctx.monthLabels, figure?.layout.height)
  }
  return slots
}

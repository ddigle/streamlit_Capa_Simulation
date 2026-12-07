// Purpose: 그림 자리의 그림 없는 세 상태(받는 중 · 빈 · 못 그림)를 상태 그릇(ui/StateBox — grid-05)에 담아 서버가 먼저 실은 그림 높이로 세운다(views-25).
// 받는 중 = 같은 높이 빈 자리(스피너 없음 — 지금 꼴), 빈 = 점선 자리 + 지금 앱 빈 글 한 줄(UI-LAY-10 — 점선 자리 .st-slot 꼴), 못 그림 =
// 「데이터 Error | Alarm 확인 필요」 마크 둘뿐(까닭 글 없음 — 글은 서버 MARK_LABEL · MARK_NEXT). 그림 그릇(PlotlyFigure · VegaFigure)이
// 그림 상자 안에 둔다 — 그리기 상자(ref)는 그대로 붙어 있어 그림이 오면 그 자리에 그린다.
import { StateBox } from '../ui/StateBox.tsx'
import type { FigureSlot, SlotPhase } from './types.ts'

export function SlotState(props: { slot: FigureSlot; phase: SlotPhase }) {
  const { slot, phase } = props
  if (phase === 'empty') {
    return (
      <StateBox state="empty" as="section" className="st-slot capa-chart-slot" label={slot.empty ?? undefined} height={slot.height}>
        <span>{slot.empty ?? ''}</span>
      </StateBox>
    )
  }
  if (phase === 'error') {
    return <StateBox state="error" height={slot.height} mark={{ code: slot.code, text: slot.mark, next: slot.next, dataKey: null }} />
  }
  return <StateBox state="loading" height={slot.height} />
}

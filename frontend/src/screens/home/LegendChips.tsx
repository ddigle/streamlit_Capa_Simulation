// Purpose: HOME 「Capa LOB 현황」 제목 줄 판정 범례(서버 home/legend) — 확보 · 경고 · 부족 칩 셋, 경고 · 부족 뒤에 이 기간 생산계획 LOB 의 그 판정 달 수(계산 달만 — 확보 수 · 경계 숫자는 없음).
// 제목 줄의 바로 아래 자식으로 서야 한다(class capa-status-legend — 좁은 창 줄바꿈 규칙이 그 자리를 찾는다).
import type { MarkVerdict } from './types.ts'

/** 서버 새 덩이 home/legend 꼴(api/home_touch.legend) — 칩 차례 확보 · 경고 · 부족, 수는 경고 · 부족만(확보는 null). */
export type LegendBlock = { items: { verdict: MarkVerdict; label: string; count: number | null }[] }

export function LegendChips(props: { block: LegendBlock }) {
  return (
    <div className="capa-status-legend capa-home-legend" data-key="home_status_legend">
      {props.block.items.map((item) => (
        <span key={item.verdict} className="capa-status-legend-item" data-verdict={item.verdict}>
          <span className="capa-status-legend-chip" style={{ background: `var(--capa-status-${item.verdict})` }} />
          <span>{item.label}</span>
          {item.count === null ? null : <span className="capa-home-legend-count">{item.count}</span>}
        </span>
      ))}
    </div>
  )
}

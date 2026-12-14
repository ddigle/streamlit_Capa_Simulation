// Purpose: HOME 「Capa LOB 현황」 제목 줄 판정 범례(서버 home/legend) — 확보 · 경고 · 부족 칩 셋(경고 · 부족 뒤에 이 기간 생산계획 LOB 의 그 판정 달 수 — 계산 달만, 확보 수 ·
// 경계 숫자는 없음). 칩을 누르면 그 판정을 끈다 — 네 그림(생산계획 LOB · Top 5 · 주요공정 · 상세 B/N)의 그 판정 칸을 옅은 막(겹층 Veil — 칸 자리 · 판정은 서버 marks, 과부족
// 보기 LOB 칸은 막대 끝 밖 글 자리까지)으로 덮고, 다시 누르면 걷는다. 끔은 HOME 을 떠나거나 화면이 숨으면(<Activity hidden>) 풀리고, 인쇄에서는 막이 남는다.
// 범례는 제목 줄의 바로 아래 자식으로 서야 한다(class capa-status-legend — 좁은 창 줄바꿈 규칙이 그 자리를 찾는다).
import { useEffect } from 'react'
import { createStore, useStore } from 'zustand'
import type { LobTextBox } from './LobChartSwitch.tsx'
import { Layer } from './overlay/Layer.tsx'
import { markCells, type MarkCell, type MarkFigure } from './overlay/marks.ts'
import { Veil } from './overlay/Veil.tsx'
import type { HomeMarks, MarkBox, MarkVerdict } from './types.ts'

/** 서버 새 덩이 home/legend 꼴(api/home_touch.legend) — 칩 차례 확보 · 경고 · 부족, 수는 경고 · 부족만(확보는 null). */
export type LegendBlock = { items: { verdict: MarkVerdict; label: string; count: number | null }[] }

/** 끈 판정(이 탭 — 화면 숨김 · 떠남에 풀림). 범례 칩과 그림 자리 막이 함께 읽는다. */
export const legendOffStore = createStore<{ off: readonly MarkVerdict[]; toggle: (verdict: MarkVerdict) => void; clear: () => void }>()((set, get) => ({
  off: [],
  toggle: (verdict) => {
    const off = get().off
    set({ off: off.includes(verdict) ? off.filter((item) => item !== verdict) : [...off, verdict] })
  },
  clear: () => {
    if (get().off.length) set({ off: [] })
  },
}))

export function LegendChips(props: { block: LegendBlock }) {
  const off = useStore(legendOffStore, (state) => state.off)
  // 화면이 숨거나(<Activity hidden> — effect 정리) 걷히면 끔을 푼다.
  useEffect(() => () => legendOffStore.getState().clear(), [])
  return (
    <div className="capa-status-legend capa-home-legend" data-key="home_status_legend">
      {props.block.items.map((item) => (
        <button
          key={item.verdict}
          type="button"
          className="capa-status-legend-item capa-home-legend-chip"
          data-verdict={item.verdict}
          aria-pressed={off.includes(item.verdict)}
          onClick={() => legendOffStore.getState().toggle(item.verdict)}
        >
          <span className="capa-status-legend-chip" style={{ background: `var(--capa-status-${item.verdict})` }} />
          <span className="capa-home-legend-name">{item.label}</span>
          {item.count === null ? null : <span className="capa-home-legend-count">{item.count}</span>}
        </button>
      ))}
    </div>
  )
}

/** 칸 상자에 같은 달의 막대 끝 밖 글 자리를 합친 상자(글 자리가 없으면 칸 상자 그대로). */
function withTexts(cell: MarkCell, texts: readonly LobTextBox[]): MarkBox {
  return texts
    .filter(([m]) => m === cell.m)
    .reduce<MarkBox>((box, [, x, y, w, h]) => {
      const left = Math.min(box.x, x)
      const top = Math.min(box.y, y)
      return { x: left, y: top, w: Math.max(box.x + box.w, x + w) - left, h: Math.max(box.y + box.h, y + h) - top }
    }, { x: cell.x, y: cell.y, w: cell.w, h: cell.h })
}

/** 그림 하나 위 끈 판정 막 — `figures` 의 marks 칸 가운데 끈 판정인 칸을 덮는다(끈 것이 없으면 아무것도 그리지 않는다). 인쇄에 남는다.
 *  생산계획 LOB 칸은 과부족 보기의 막대 끝 밖 글 자리(서버 home/lob_chart texts)까지 덮는다 — 짧은 막대의 글이 막대 밖에 선다. */
export function LegendVeil(props: { marks: HomeMarks; figures: readonly MarkFigure[]; lobTexts?: readonly LobTextBox[] | undefined }) {
  const off = useStore(legendOffStore, (state) => state.off)
  if (!off.length) return null
  const texts = props.lobTexts ?? []
  const boxes = props.figures.flatMap((figure) =>
    markCells(props.marks, figure)
      .filter((cell) => cell.verdict !== null && off.includes(cell.verdict))
      .map((cell) => (figure === 'lob' ? withTexts(cell, texts) : cell)),
  )
  return (
    <Layer name="legend-off" print="keep">
      <Veil boxes={boxes} />
    </Layer>
  )
}

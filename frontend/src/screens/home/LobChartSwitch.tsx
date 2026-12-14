// Purpose: HOME 「생산계획 LOB」 그림 보기 고르기(확보 현황 · 과부족 — 서버 home/lob_chart) — 라벨 칸 「생산계획 LOB」 행 아래쪽에 두 칸 고르기를 얹는다.
// 고르면 보는 조건 저장소(lobChart)를 바꾸고 HOME 을 다시 받는다(표 보기와 같은 기다림). 잠긴 판(B/N 막대가 없는 그림)은 서버가 「확보 현황」 으로 푼 값을
// 보이고 「과부족」 을 잠근다. 칸 꼴은 표 보기 단추 줄(ViewSwitch — capa-segmented · capa-segment)과 같다.
import { useStore } from 'zustand'
import type { HomeStore, LobChart } from '../../state/home.ts'
import type { MarkBox } from './types.ts'

/** 서버 새 덩이 home/lob_chart 꼴(api/home_touch.lob_chart — 표 보기 table_views 와 같은 꼴). 과부족 보기면 `texts` 에 막대 끝 밖 글 자리
 *  `[m, x, y, w, h]`(LOB 월 그림 왼쪽 위 기준 px — 판정 끔 막이 그 달 칸 상자에 합친다). */
export type LobChartBlock = { options: { value: LobChart; label: string }[]; value: LobChart; locked: boolean; texts?: LobTextBox[] }
export type LobTextBox = readonly [m: number, x: number, y: number, w: number, h: number]

/** `box` 는 라벨 그림 기준 「생산계획 LOB」 행 자리(marks.lob_label) — 고르기는 그 아래 절반 가운데에 선다(제목 글은 행 가운데). */
export function LobChartSwitch(props: { block: LobChartBlock; box: MarkBox; store: HomeStore }) {
  const { block, box } = props
  const held = useStore(props.store, (state) => state.lobChart)
  const shown = block.locked ? block.value : held
  return (
    <div className="capa-home-lob-chart" style={{ left: box.x, top: box.y + box.h / 2, width: box.w, height: box.h / 2 }}>
      <fieldset className="capa-segmented capa-home-view-switch" aria-label="생산계획 LOB 보기" data-key="home_lob_chart">
        {block.options.map((option) => {
          const active = option.value === shown
          return (
            <button
              key={option.value}
              type="button"
              className="capa-segment"
              aria-pressed={active}
              data-active={active || undefined}
              disabled={block.locked && option.value !== block.value}
              onClick={() => props.store.getState().setLobChart(option.value)}
            >
              {option.label}
            </button>
          )
        })}
      </fieldset>
    </div>
  )
}

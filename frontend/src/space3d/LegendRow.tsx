// Purpose: 3D 칸 발치의 범례 줄 — 기준일을 고정하는 색 기준(필요 단축 · 설비 상태 · 효율 차이)의 면 칸과 원천 표지(「가상 데이터」)를 도면 범례와 같은 견본 · 같은 글로 세운다.
// 테 · 덧표시 칸(반입 전 · 반출/이설 예정 · 정지 중 · 운영 비가동 · 미확인)은 싣지 않는다 — 그 뜻은 데이터 창 칩이 말하고, 발치는 좁다.
import type { LegendEntry, LiveHead } from '../space/live.ts'
import { Tipped } from '../ui/Tip.tsx'
import { SPACE3D_TEXT } from './texts.ts'

/** 싣지 않는 칸의 꼴 — 도면 범례의 테 · 덧표시 칸. */
const MARK_LOOKS: readonly string[] = ['pre', 'exit', 'stopped', 'offline', 'flag']

/** 발치에 세울 범례 칸(서버가 준 차례 · 글 그대로). */
export function legendCells(entries: readonly LegendEntry[]): LegendEntry[] {
  return entries.filter((entry) => !MARK_LOOKS.includes(entry.look))
}

export function LegendRow(props: { entries: readonly LegendEntry[]; live: LiveHead | null }) {
  const cells = legendCells(props.entries)
  const mark = props.live?.mark ?? ''
  if (cells.length === 0 && !mark) return null
  return (
    <ul className="capa-space3d-legend" data-testid="capa-space3d-legend" aria-label={SPACE3D_TEXT.legend}>
      {mark ? (
        <li>
          {props.live?.notes.length ? (
            <Tipped className="capa-space3d-virtual" text={props.live.notes.join('\n')} focusable>
              {mark}
            </Tipped>
          ) : (
            <span className="capa-space3d-virtual">{mark}</span>
          )}
        </li>
      ) : null}
      {cells.map((entry) => (
        <li key={entry.label}>
          <span
            // 견본은 서버가 준 스타일 글 그대로다(도면 범례와 같은 길).
            ref={(node) => {
              if (node) node.style.cssText = entry.css
            }}
            aria-hidden="true"
          >
            {entry.inner}
          </span>
          {entry.label}
        </li>
      ))}
    </ul>
  )
}

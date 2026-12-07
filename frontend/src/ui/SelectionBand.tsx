// Purpose: 고른 줄 띠 공용 부품 — 줄을 고르는 동안 작업 줄 자리를 같은 높이 띠(「고른 n줄」 · 동작 단추들 · 「선택 풀기」)가 덮는다(views-04 · 12-04 R06 ②).
// 꼴은 설비 마스터 띠(master.css .eqm-band — 2px 강조 테두리 · 고른 칸 칠 · 띠 단추 안 여백 0 12px)를 본으로 곁 CSS(selectionBand.css)에 둔다.
// 자리는 부르는 쪽이 정한다 — 작업 줄 상자 안에서 그 상자를 덮게 놓으면(position absolute · inset 0) 표 윗선이 움직이지 않는다. Esc · 「선택 풀기」
// 는 onClear(초점을 표로 돌리는 일은 부르는 쪽). 설비 마스터 띠를 이 부품으로 갈아 끼우는 일은 장부 held_part(편집 표 횡전개 차례 2).
import type { KeyboardEvent as ReactKeyboardEvent, ReactNode } from 'react'
import './selectionBand.css'

export interface SelectionBandProps {
  /** 고른 수 글(예 「고른 3줄」 — 부르는 쪽이 채움). */
  countText: string
  /** 띠 동작 단추들(예 「고른 줄 지우기」). */
  children?: ReactNode
  clearLabel: string
  onClear: () => void
  dataKey?: string | undefined
}

export function SelectionBand(props: SelectionBandProps) {
  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    props.onClear()
  }
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 띠는 단추 묶음 도구 줄(role=toolbar — 설비 마스터 띠와 같은 꼴)
    <div className="capa-sel-band" role="toolbar" aria-label={props.countText} data-key={props.dataKey} data-testid="capa-sel-band" tabIndex={-1} onKeyDown={onKeyDown}>
      <span className="capa-sel-band-count">{props.countText}</span>
      {props.children}
      <button type="button" className="capa-button capa-sel-band-clear" data-key={props.dataKey ? `${props.dataKey}_clear` : undefined} onClick={props.onClear}>
        {props.clearLabel}
      </button>
    </div>
  )
}

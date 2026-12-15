// Purpose: 고른 줄 띠 공용 부품 — 줄을 고르는 동안 작업 줄 자리를 같은 높이 띠(「고른 n줄」 · 동작 단추들 · 「선택 풀기」)가 덮는다(views-04 · 12-04 R06 ②).
// 꼴은 설비 마스터 띠(master.css .eqm-band — 2px 강조 테두리 · 고른 칸 칠 · 띠 단추 안 여백 0 12px)를 본으로 곁 CSS(selectionBand.css)에 둔다.
// 자리는 부르는 쪽이 정한다 — 작업 줄 상자 안에서 그 상자를 덮게 놓으면(position absolute · inset 0) 표 윗선이 움직이지 않는다. Esc · 「선택 풀기」
// 는 onClear(초점을 표로 돌리는 일은 부르는 쪽). 설비 마스터 띠는 옛 겉 이름(look master)으로 부른다.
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
  /** 겉 — 없으면 공용 겉. master 는 겉을 걷을 때 공용 겉 하나로. */
  look?: 'shared' | 'master' | undefined
}

/** 겉 — shared: 공용 겉, master: 설비 마스터 띠 옛 겉(지금 짜임 · 클래스 그대로 — 막대 이름 · Esc 풀기는 그 표의 키 거동과 함께 바닥 옮김 때). */
const SKINS = {
  shared: { root: 'capa-sel-band', count: 'capa-sel-band-count', clear: 'capa-button capa-sel-band-clear', toolbar: true, testId: 'capa-sel-band' },
  master: { root: 'eqm-band', count: 'eqm-band-count', clear: 'capa-button capa-button-small capa-button-ghost', toolbar: false, testId: 'equipment_grid_selection' },
} as const

export function SelectionBand(props: SelectionBandProps) {
  const skin = SKINS[props.look ?? 'shared']
  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    props.onClear()
  }
  // 띠는 단추 묶음 도구 줄이다(role=toolbar).
  const bar = skin.toolbar ? ({ role: 'toolbar', 'aria-label': props.countText, tabIndex: -1, onKeyDown } as const) : {}
  return (
    <div className={skin.root} data-key={props.dataKey} data-testid={skin.testId} {...bar}>
      <span className={skin.count}>{props.countText}</span>
      {props.children}
      <button type="button" className={skin.clear} data-key={props.dataKey ? `${props.dataKey}_clear` : undefined} onClick={props.onClear}>
        {props.clearLabel}
      </button>
    </div>
  )
}

// Purpose: 설비 마스터 두 칸 틀 — 지금 side_panel.split_frame(MASTER_SIDE)의 꼴(그릇은 공용 옆 판 ui/SidePane — 개편 grid-26).
// 테두리 하나의 편집기 영역 안 왼쪽 표 · 오른쪽 칸. 오른쪽
// 칸 맨 앞에 칸막이(끌어 폭 바꾸기 · ← → · 칸 머리 접기 단추 — 폭 · 접힘은 이 브라우저 저장소에 기억), 그 뒤 「호기 상세 · 새
// 호기 · 저장 전 변경 · 저장 이력」 고르기, 그 뒤 본문(창 높이 안에서 스크롤 · 붙어 있음). 처음 폭은 옛 7:3 의 오른쪽(30% −
// 28px)이고 360px · 40% 와 760px · 60% 사이로 잡는다(지금 SIDE_MIN · SIDE_MAX).
import type { ReactNode } from 'react'
import { clampSide, readSideHeld, SidePane, type SidePaneNames } from '../../ui/SidePane.tsx'
import { Segmented } from '../../ui/stlike/stlike.tsx'
import type { SideName } from './masterTypes.ts'

const STORE = 'capa-equipment-side-react-v1'

/** 두 칸이 쌓이는 좁은 창(master.css @media (max-width: 640px) — 지금 side_panel SIDE_STACK_MAX_PX, 개편 master-stack-width (가)) — 접힘은
 *  넓은 창에서만(지금 side_panel 좁은 창은 펼친 꼴). */
export const STACK_MEDIA = '(max-width: 640px)'

/** 설비 마스터 이름 — 공용 옆 판 그릇(ui/SidePane — 개편 grid-26)을 지금 DOM · 이름(eqm-*) · 폭 변수 그대로 부른다(꼴 바뀜 0). */
const NAMES: SidePaneNames = {
  frame: 'eqm-frame',
  left: 'eqm-left',
  right: 'eqm-right',
  splitter: 'eqm-splitter',
  grip: 'eqm-grip',
  top: 'eqm-side-top',
  fold: 'eqm-fold',
  rail: 'eqm-rail',
  railLabel: 'eqm-rail-label',
  body: 'eqm-side-body',
  widthVar: '--eqm-side-w',
}
const KEYS = {
  frame: 'equipment_master_frame',
  left: 'equipment_master_left',
  right: 'equipment_master_right',
  splitter: 'equipment_master_side_splitter',
  body: 'equipment_master_side_body',
}

export { clampSide }

export function MasterFrame(props: {
  left: ReactNode
  sides: readonly SideName[]
  side: SideName
  onSide: (side: SideName) => void
  folded: boolean
  onFold: (folded: boolean) => void
  children: ReactNode
}) {
  return (
    <SidePane
      left={props.left}
      head={<Segmented label="오른쪽 칸" labelHidden options={props.sides} value={props.side} onChange={props.onSide} name="equipment_master_side_v1" compact />}
      railLabel={props.side}
      folded={props.folded}
      onFold={props.onFold}
      store={STORE}
      stackMedia={STACK_MEDIA}
      names={NAMES}
      keys={KEYS}
      // 글자 언어 — 호기 상세 · 새 호기 · 저장 전 변경은 지금 표 부품 오른쪽 칸(grid.js emg-side — 뿌리 lang="ko"), 저장 이력은 Streamlit
      // 위젯(문서 언어 en)이다.
      bodyLang={props.side === '저장 이력' ? undefined : 'ko'}
    >
      {props.children}
    </SidePane>
  )
}

export function initialFold(): boolean {
  return readSideHeld(STORE).folded
}

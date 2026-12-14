// Purpose: 커뮤니티 연결 판(계약 5절) — 다른 창에서 들어옴(「이 창으로 다시 들어오기」) · 꽉 참을 게임 창 가운데 판으로 세운다.
// 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 머리 띠가 다리의 status() 로 그린다(계약 6절) — 화면이 그 위에 표지를 겹치면 게임 머리
// 단추를 가려 따로 그리지 않는다(UI-LAY-13 — 늘 보이는 상태 표지의 자리는 머리). 꺼짐은 그리지 않는다(바깥 틀이 탭을 걷는다).
import { Button } from '../../ui/controls.tsx'
import { COMMUNITY_TEXT } from './texts.ts'
import type { Status } from './transport.ts'

export function ConnectionMark(props: { status: Status; onBack: () => void }) {
  const { status } = props
  if (status !== 'moved' && status !== 'full') return null
  return (
    <div className="cm-hold" data-status={status} data-key="community_hold">
      <output>{COMMUNITY_TEXT.status[status]}</output>
      {status === 'moved' ? <Button kind="primary" label={COMMUNITY_TEXT.back} dataKey="community_back" onClick={props.onBack} /> : null}
    </div>
  )
}

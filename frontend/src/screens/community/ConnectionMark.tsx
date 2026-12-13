// Purpose: 커뮤니티 연결 표지 한 줄(계약 5절) — 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 오른쪽 위에 겹친 작은 표지, 다른 창에서 들어옴(「이 창으로 다시 들어오기」) · 꽉 참은 창 가운데 판.
// 본문 위에 줄을 새로 두지 않는다 — 화면 칸 위에 겹쳐 높이를 먹지 않는다(UI-LAY-13). 꺼짐은 그리지 않는다(바깥 틀이 탭을 걷는다).
import { Button } from '../../ui/controls.tsx'
import { COMMUNITY_TEXT } from './texts.ts'
import type { Status } from './transport.ts'

export function ConnectionMark(props: { status: Status; onBack: () => void }) {
  const { status } = props
  if (status === 'off') return null
  if (status === 'moved' || status === 'full') {
    return (
      <div className="cm-hold" data-status={status} data-key="community_hold">
        <output>{COMMUNITY_TEXT.status[status]}</output>
        {status === 'moved' ? <Button kind="primary" label={COMMUNITY_TEXT.back} dataKey="community_back" onClick={props.onBack} /> : null}
      </div>
    )
  }
  return (
    <output className="cm-mark" data-status={status} data-key="community_status">
      <span className="cm-dot" aria-hidden="true" />
      <span>{COMMUNITY_TEXT.status[status]}</span>
    </output>
  )
}

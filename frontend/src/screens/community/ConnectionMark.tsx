// Purpose: 커뮤니티 연결 판 — 다른 창에서 들어옴(「이 창으로 다시 들어오기」) · 꽉 참 · 게임 창이 서기 전의 다시 붙는 중을 화면 가운데 판으로 세운다.
// 게임 창이 선 뒤의 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 머리 띠가 다리의 status() 로 그린다 — 화면이 그 위에 표지를 겹치면 게임 머리
// 단추를 가려 따로 그리지 않는다(UI-LAY-13 — 늘 보이는 상태 표지의 자리는 머리). 꺼짐은 그리지 않는다(바깥 틀이 탭을 걷는다).
// 다시 붙는 중 판은 1초 뒤에 보인다(곧 들어가는 보통 길에서 깜박이지 않게 — CSS). 판이 서면 단추에 초점을 둔다.
import { useEffect, useRef } from 'react'
import { Button } from '../../ui/controls.tsx'
import { COMMUNITY_TEXT } from './texts.ts'
import type { Status } from './transport.ts'

type Marked = keyof typeof COMMUNITY_TEXT.status

function markedOf(status: Status): Marked | null {
  return status === 'moved' || status === 'full' || status === 'retry' ? status : null
}

export function ConnectionMark(props: { status: Status; onBack: () => void }) {
  const status = markedOf(props.status)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (status === 'moved') box.current?.querySelector('button')?.focus({ preventScroll: true })
  }, [status])
  if (!status) return null
  return (
    <div ref={box} className="cm-hold" data-status={status} data-key="community_hold" aria-busy={status === 'retry' || undefined}>
      <output>{COMMUNITY_TEXT.status[status]}</output>
      {status === 'moved' ? <Button kind="primary" label={COMMUNITY_TEXT.back} dataKey="community_back" onClick={props.onBack} /> : null}
    </div>
  )
}

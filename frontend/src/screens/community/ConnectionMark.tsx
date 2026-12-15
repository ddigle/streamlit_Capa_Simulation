// Purpose: 커뮤니티 연결 판 — 다른 창에서 들어옴(「이 창으로 다시 들어오기」) · 꽉 참 · 게임 창이 서기 전의 다시 붙는 중과, 서버 저장의 다른 곳에서 들어옴(「여기서 다시 하기」) · 불러오는 중 · 못 읽음(「지금 다시」)을 화면 가운데 판으로 세운다.
// 게임 창이 선 뒤의 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 머리 띠가 다리의 status() 로 그린다 — 화면이 그 위에 표지를 겹치면 게임 머리
// 단추를 가려 따로 그리지 않는다(UI-LAY-13 — 늘 보이는 상태 표지의 자리는 머리). 꺼짐은 그리지 않는다(바깥 틀이 탭을 걷는다).
// 다시 붙는 중 · 불러오는 중 판은 1초 뒤에 보인다(곧 들어가는 보통 길에서 깜박이지 않게 — CSS). 단추가 있는 판이 서면 단추에 초점을 둔다.
import { useEffect, useRef } from 'react'
import { Button } from '../../ui/controls.tsx'
import { COMMUNITY_TEXT } from './texts.ts'

export type Mark = keyof typeof COMMUNITY_TEXT.status

const ACTIONS: Partial<Record<Mark, string>> = { moved: COMMUNITY_TEXT.back, taken: COMMUNITY_TEXT.here, broken: COMMUNITY_TEXT.again }

export function ConnectionMark(props: { mark: Mark; onBack: () => void }) {
  const { mark } = props
  const action = ACTIONS[mark]
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (action) box.current?.querySelector('button')?.focus({ preventScroll: true })
  }, [action])
  return (
    <div ref={box} className="cm-hold" data-status={mark} data-key="community_hold" aria-busy={mark === 'retry' || mark === 'load' || undefined}>
      <output>{COMMUNITY_TEXT.status[mark]}</output>
      {action ? <Button kind="primary" label={action} dataKey="community_back" onClick={props.onBack} /> : null}
    </div>
  )
}

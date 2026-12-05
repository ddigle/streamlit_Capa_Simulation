// Purpose: 표 부품 안 잠긴 단추의 까닭 풍선 — 지금 grid.js tipWrap(감싼 칸 .emg-tip-host 와 그 안 글 상자 .emg-tip)의 꼴 · 거동.
// 꺼진 단추는 마우스 · 초점을 받지 않아 감싼 칸이 받는다(설계 규칙 UI-INP-07). 꺼진 동안은 감싼 칸이 탭 자리를 맡고(tabIndex 0),
// 켜지면 단추에 돌려준다. 풍선은 단추 오른쪽 끝에 맞춰 위로 뜨고(앱 전체 풍선 지연 뒤 — 마우스, 초점은 곧바로) 글이 없으면 서지
// 않는다(.eqm-tip:empty). 지금 화면의 help= 풍선(공용 부품 ui/Tip)과 달리 표 부품 제 풍선이라 이 꼴을 따로 둔다(결정 9 — 지금 앱 그대로).
import { useId, type ReactNode } from 'react'
import './gridTip.css'

export function GridTip(props: { reason: string | null | undefined; locked?: boolean; className?: string; testId?: string; children: ReactNode }) {
  const id = useId()
  const reason = props.reason ?? ''
  const locked = props.locked ?? Boolean(reason)
  return (
    <span
      className={props.className ? `eqm-tip-host ${props.className}` : 'eqm-tip-host'}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 꺼진 단추는 초점을 받지 못해 감싼 칸이 탭 자리를 맡는다(지금 tipWrap holdFocus · UI-INP-07)
      tabIndex={locked ? 0 : -1}
      aria-describedby={reason ? id : undefined}
      data-testid={props.testId}
    >
      {props.children}
      <span className="eqm-tip" id={id} role="tooltip">
        {reason}
      </span>
    </span>
  )
}

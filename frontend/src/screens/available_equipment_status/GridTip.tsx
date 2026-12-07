// Purpose: 표 부품 안 잠긴 단추의 까닭 풍선 — 지금 grid.js tipWrap(감싼 칸 .emg-tip-host 와 그 안 글 상자 .emg-tip)의 꼴 · 거동.
// 꺼진 단추는 마우스 · 초점을 받지 않아 감싼 칸이 받는다(설계 규칙 UI-INP-07). 꺼진 동안은 감싼 칸이 탭 자리를 맡고(tabIndex 0),
// 켜지면 단추에 돌려준다. 풍선은 단추 오른쪽 끝에 맞춰 위로 뜨고(앱 전체 풍선 지연 뒤 — 마우스, 키보드 초점은 곧바로) 글이 없으면
// 서지 않는다(.eqm-tip:empty). 시계는 공용 풍선 부품(ui/Tip 'grid' 갈래 — 떼면 곧바로 닫힘 · Esc · 한 번에 하나와 무관)이고, 상자 꼴 ·
// 자리는 이 화면 CSS(gridTip.css — 지금 cells.css 값)가 맡는다.
import type { ReactNode } from 'react'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import './gridTip.css'

export function GridTip(props: { reason: string | null | undefined; locked?: boolean; className?: string; testId?: string; children: ReactNode }) {
  const tip = useTip('end', { kind: 'grid' })
  const reason = props.reason ?? ''
  const locked = props.locked ?? Boolean(reason)
  return (
    <span
      className={props.className ? `eqm-tip-host ${props.className}` : 'eqm-tip-host'}
      // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 꺼진 단추는 초점을 받지 못해 감싼 칸이 탭 자리를 맡는다(지금 tipWrap holdFocus · UI-INP-07)
      tabIndex={locked ? 0 : -1}
      aria-describedby={reason ? tip.id : undefined}
      data-testid={props.testId}
      {...tip.handlers}
    >
      {props.children}
      <TipBubble tip={tip} text={reason} className="eqm-tip" />
    </span>
  )
}

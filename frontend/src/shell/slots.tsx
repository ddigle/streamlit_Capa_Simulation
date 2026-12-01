// 사이드바 칸 — 화면이 조건 카드를 꽂는 자리(지금 sidebar_status.condition_card 와 1:1). 화면은 포털로
// 꽂고, 그 화면이 <Activity hidden> 으로 숨으면 React 가 가까운 포털도 함께 숨긴다 — 탭을 옮기면 그
// 화면의 카드도 사라지고 돌아오면 펼침 그대로 선다. 차례(조건 패널 → 카드 → Support → 앱 정보)는 껍데기가 정한다.
import { createContext, useContext, useId, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { useScreenValue } from '../state/screenValues.ts'
import { Icon } from '../ui/Icon.tsx'

export const CardSlotContext = createContext<HTMLElement | null>(null)

export function SidebarCard(props: { screen: string; name: string; label: string; icon?: string; children: ReactNode }) {
  const slot = useContext(CardSlotContext)
  // 한 번 편 카드는 탭을 옮겨도 편 채다(sidebar_status 머리말) — 펼침은 화면 값 칸.
  const [open, setOpen] = useScreenValue(props.screen, `card.${props.name}`, false)
  const bodyId = useId()
  if (!slot) return null
  return createPortal(
    <section className="capa-card" data-key={`condition_card_${props.screen}`} data-open={open || undefined}>
      <button
        type="button"
        className="capa-card-head"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen(!open)}
      >
        <Icon name={props.icon} />
        <span className="capa-card-label">{props.label}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="capa-card-chevron" />
      </button>
      <div className="capa-card-body" id={bodyId} hidden={!open}>
        {props.children}
      </div>
    </section>,
    slot,
  )
}

/** 사이드바가 카드 칸 요소를 세운다(콜백 ref). */
export function useCardSlot(): [HTMLElement | null, (element: HTMLElement | null) => void] {
  return useState<HTMLElement | null>(null)
}

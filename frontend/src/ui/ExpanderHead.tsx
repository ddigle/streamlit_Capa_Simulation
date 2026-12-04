// Purpose: 펼침 상자(st.expander) 머리 안 한 벌 — 왼쪽 세모(접힘 keyboard_arrow_right · 펼침 keyboard_arrow_down), 아이콘을 준 펼침은 그 아이콘만(마우스를 올리면 세모), 그 뒤 라벨(지금 Streamlit 1.63 잰 값 — styles/screens.css .capa-exp-*).
import type { ReactNode } from 'react'
import { Icon } from './Icon.tsx'

/** 머리 요소(단추 · summary)에 `capa-exp-head` 와 `data-icon`(아이콘을 준 펼침)을 달고 이 부품을 안에 둔다. */
export function ExpanderHeadParts(props: { icon?: string | null | undefined; open: boolean; label: ReactNode }) {
  return (
    <>
      {props.icon ? <Icon name={props.icon} className="capa-exp-icon capa-exp-own" /> : null}
      <Icon name={props.open ? 'keyboard_arrow_down' : 'keyboard_arrow_right'} className="capa-exp-icon capa-exp-arrow" />
      <span className="capa-exp-label">{props.label}</span>
    </>
  )
}

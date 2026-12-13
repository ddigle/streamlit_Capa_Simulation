// Purpose: HOME 겹층 판 — 그림 하나 위에 같은 크기로 얹는 판(누름 · 풍선은 그림이 받음). 그림 그릇과 따로 그려 그림을 걷고 다시 그려도 남는다.
// 화면 자리(slots.*Months · *Label)에 두면 그 그림과 한 감싸개(capa-home-fig — 위치 기준)에 들어 감싸개 = 그림 그릇 크기를 덮는다.
// 인쇄에서는 올림 · 따라 보기 판(print="hide" — 기본)은 숨고, 판정 끔 막처럼 남겨야 할 판은 print="keep" 으로 둔다.
import type { ReactNode } from 'react'

export function Layer(props: { name: string; print?: 'keep' | 'hide'; children?: ReactNode }) {
  return (
    <div className="capa-home-layer" data-layer={props.name} data-print={props.print ?? 'hide'} aria-hidden="true">
      {props.children}
    </div>
  )
}

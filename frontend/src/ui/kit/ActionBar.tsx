// Purpose: 공용 작업 줄 · 저장 줄(규격 K5) — 왼쪽 주 동작 → 보조, 오른쪽 끝 표 도구 자리 한 꼴. 저장 줄은 저장(칠함 · 맨 앞) → 변경 메모 칸 → 그 밖 동작 → 표 도구. 좁으면 내려앉되 잘리지 않는다.
// 단추는 공용 단추(Button)를 슬롯에 넣는다 — 칠한 주 단추는 줄에 하나(규칙집 칠한 단추 하나 — 화면이 지킨다), 드문 같은 갈래 둘 이상은
// 「<동사> ▾」 하나로 모은다. 줄은 자리만 잡고 저장 상태 글은 두지 않는다(상태는 알림창 · Alarm — UI-TXT-02).
import type { ReactNode } from 'react'
import './actionBar.css'

/** 작업 줄 — 한 작업 단위의 동작과 그 표의 도구. */
export function ActionRow(props: {
  /** 왼쪽 동작 — 주(칠함 하나) → 보조 차례. */
  children: ReactNode
  /** 오른쪽 끝 표 도구(전체 화면 · 찾기 · 칸 보이기). */
  tools?: ReactNode
  name?: string | undefined
  testId?: string | undefined
}) {
  return (
    <div className="kit-bar" data-key={props.name} data-testid={props.testId}>
      {props.children}
      {props.tools ? <div className="kit-bar-tools">{props.tools}</div> : null}
    </div>
  )
}

/** 저장 줄 — 저장이 맨 앞, 그 옆이 변경 메모 칸이다. */
export function SaveRow(props: {
  /** 저장 단추(공용 단추 primary). */
  save: ReactNode
  /** 변경 메모 칸 — 남는 폭을 쓴다. */
  memo?: ReactNode
  /** 저장 밖 동작(되돌리기 등). */
  children?: ReactNode
  tools?: ReactNode
  name?: string | undefined
  testId?: string | undefined
}) {
  return (
    <ActionRow name={props.name} testId={props.testId} tools={props.tools}>
      {props.save}
      {props.memo ? <div className="kit-bar-memo">{props.memo}</div> : null}
      {props.children}
    </ActionRow>
  )
}

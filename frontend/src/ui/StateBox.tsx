// Purpose: 상태 그릇 — 한 자리의 빈 · 읽는 중 · 데이터 때문에 못 그림 세 상태가 부르는 쪽이 준 그 자리 높이 하나를 함께 지킨다(12-04 레퍼런스 R05).
// 빈 = 부르는 쪽 꼴 그대로(점선 자리 Slot · 편집 표 빈 상자 .cg-empty — 같은 태그 · 클래스 · 글, 높이만 그릇이 준다), 읽는 중 = 같은 높이의
// 빈 자리(스피너 없음 — 앞 내용이 있으면 부르는 쪽이 ui/stale 로 흐림), 못 그림 = 「데이터 Error | Alarm 확인 필요」 마크 둘뿐(까닭 글 없음 —
// 글은 서버 texts · 알림창 · Alarm). 높이는 앱 전체 한 값이 아니다 — 편집 표 자리는 그 표 상자 높이, 점선 자리는 지금 Slot minHeight.
import type { CSSProperties, ReactNode } from 'react'
import { DataErrorMark } from './DataErrorMark.tsx'

export type StateKind = 'empty' | 'loading' | 'error'

export interface StateMark {
  code: string
  text: string | null | undefined
  next: string | null | undefined
  dataKey?: string | null | undefined
}

export interface StateBoxProps {
  state: StateKind
  /** 그 자리 높이(px 수 또는 CSS 길이) — 세 상태가 이 높이를 최소 높이로 지킨다. 없으면 높이를 주지 않는다(부르는 쪽 CSS 그대로). */
  height?: number | string | undefined
  /** 빈 상태 그릇 태그 · 클래스 · 이름 · data-key · 덧 스타일 — 지금 꼴을 그대로 옮긴다. */
  as?: 'div' | 'section' | undefined
  className?: string | undefined
  label?: string | undefined
  dataKey?: string | undefined
  style?: CSSProperties | undefined
  /** 못 그림 상태의 마크 두 칸(서버 글). */
  mark?: StateMark | null | undefined
  children?: ReactNode
}

function heightCss(height: number | string | undefined): string | undefined {
  if (height === undefined) return undefined
  return typeof height === 'number' ? `${height}px` : height
}

export function StateBox(props: StateBoxProps) {
  const minHeight = heightCss(props.height)
  if (props.state === 'empty') {
    const Tag = props.as ?? 'div'
    const style = minHeight === undefined ? props.style : { minHeight, ...props.style }
    return (
      <Tag className={props.className} aria-label={props.label} data-key={props.dataKey} style={style}>
        {props.children}
      </Tag>
    )
  }
  if (props.state === 'loading') {
    // 처음 읽기 — 같은 높이의 빈 자리(지금 꼴 — 스피너 없음).
    return <div className="capa-state-box" data-state="loading" aria-busy="true" data-key={props.dataKey} style={{ minHeight, ...props.style }} />
  }
  return (
    <div className="capa-state-box" data-state="error" data-key={props.dataKey} style={{ minHeight, ...props.style }}>
      {props.mark ? <DataErrorMark code={props.mark.code} text={props.mark.text} next={props.mark.next} dataKey={props.mark.dataKey} /> : null}
    </div>
  )
}

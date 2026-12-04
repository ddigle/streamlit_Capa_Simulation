// Purpose: 「데이터 Error」 마크 한 벌 — 데이터 때문에 화면 · 구획을 못 그린 자리에 서는 두 칸 상자(칠한 「! 데이터 Error」 칸 + 「Alarm 확인 필요」 칸)를 모든 화면이 이 부품 하나로 짓는다(지금 components/data_error_mark.data_error_mark_html 과 같은 짜임 · 클래스 — UI-CON-04).
// 두 칸 글은 부르는 화면이 서버에서 받아 넘긴다(결정 4 — 서버 MARK_LABEL · MARK_NEXT) — 이 파일은 글을 짓지 않는다. 오류 글(까닭 · 고칠 곳)은 알림창 · Alarm 으로만 간다.
// 상자는 글 폭으로 선다 — 부모가 세로 flex · 격자여도 늘어나지 않고(지금 st.html 칸 안 inline-flex 와 같은 폭), 좁으면 두 칸이 줄을 바꾼다.

export interface DataErrorMarkProps {
  /** 알림 코드(ST-20 · PD-01 · RS-01 …) — data-code 로 단다. */
  code: string
  /** 칠한 칸 글(서버 MARK_LABEL) — 없으면 아이콘만(부르는 쪽이 받은 그대로). */
  text: string | null | undefined
  /** 둘째 칸 글(서버 MARK_NEXT 「Alarm 확인 필요」) — 모든 자리가 서버 값을 넘긴다(비면 칠한 칸만). */
  next: string | null | undefined
  /** data-key — 기본 「capa-data-error-mark」, null 이면 달지 않는다. */
  dataKey?: string | null | undefined
  testId?: string | undefined
}

export function DataErrorMark(props: DataErrorMarkProps) {
  const dataKey = props.dataKey === undefined ? 'capa-data-error-mark' : props.dataKey
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 지금 data_error_mark_html 의 <div role="status"> 그대로(같은 짜임 · 블록 칸)
    <div className="capa-data-error-mark" role="status" data-code={props.code} data-key={dataKey ?? undefined} data-testid={props.testId}>
      <span className="capa-data-error-mark__label">
        <span className="capa-data-error-mark__icon" aria-hidden="true">
          !
        </span>
        {props.text}
      </span>
      {props.next ? <span className="capa-data-error-mark__next">{props.next}</span> : null}
    </div>
  )
}

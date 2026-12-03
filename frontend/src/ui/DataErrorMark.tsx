// Purpose: 「데이터 Error」 마크 한 벌 — 데이터 때문에 화면 · 구획을 못 그린 자리에 서는 표지를 모든 화면이 이 부품 하나로 짓는다(지금 components/data_error_mark 한 곳과 같은 짜임 — UI-CON-04).
// 글은 부르는 화면이 서버에서 받아 넘긴다(결정 4) — 이 파일은 글을 짓지 않는다. 오류 글(까닭 · 고칠 곳)은 알림창 · Alarm 으로만 간다.

export interface DataErrorMarkProps {
  /** 알림 코드(ST-20 · PD-01 · RS-01 …) — data-code 로 단다. */
  code: string
  /** 마크 글(서버 MARK_LABEL 등) — 없으면 아이콘만(부르는 쪽이 받은 그대로). */
  text: string | null | undefined
  /** 마크 곁 둘째 칸 글(「Alarm 확인 필요」 — 서버 MARK_NEXT). 없으면 마크만. */
  next?: string | null | undefined
  /** data-key — 기본 「capa-data-error-mark」, null 이면 달지 않는다. */
  dataKey?: string | null | undefined
  title?: string | undefined
  testId?: string | undefined
  /** 둘째 칸이 없어도 줄 칸(.capa-data-error-mark-row)으로 감싼다 — 부모가 세로 flex 여도 마크가 글 폭에 머문다(공정 Capa 상세 꼴). */
  row?: boolean | undefined
}

export function DataErrorMark(props: DataErrorMarkProps) {
  const dataKey = props.dataKey === undefined ? 'capa-data-error-mark' : props.dataKey
  const mark = (
    <span className="capa-data-error-mark" data-code={props.code} data-key={dataKey ?? undefined} data-testid={props.testId} title={props.title}>
      <span className="capa-data-error-mark-icon" aria-hidden="true">
        !
      </span>
      {props.text}
    </span>
  )
  if (!props.next && !props.row) return mark
  return (
    <span className="capa-data-error-mark-row">
      {mark}
      {props.next ? <span className="capa-data-error-mark-next">{props.next}</span> : null}
    </span>
  )
}

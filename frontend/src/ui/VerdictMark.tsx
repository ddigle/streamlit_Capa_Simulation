// Purpose: 판정 글자 꼴 작은 부품 — 판정 색 네모 ■(꾸밈 · 읽기 도구에 숨김) + 낱말(본문 색 — 네모만 판정 색). KPI 칸과 HOME 「Capa 요약」 글이 함께 쓴다.
// 색 없이도 「■ 부족」 글로 읽힌다(UI-ACC-03). 겉꼴은 공용 .capa-metric-verdict(styles/screens.css) 그대로다.

/** 판정 글자 — `tone` 은 서버 판정 이름(shortage · warning · secure — 네모 색), `text` 는 그 낱말. */
export function VerdictMark(props: { tone: string; text: string }) {
  return (
    <span className="capa-metric-verdict" data-verdict={props.tone}>
      <span className="capa-metric-verdict-mark" aria-hidden="true">
        ■
      </span>
      {props.text}
    </span>
  )
}

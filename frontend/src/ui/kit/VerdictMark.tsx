// Purpose: 공용 판정 글자(규격 K10) — 판정 색 네모 ■(꾸밈 · 읽기 도구에 숨김) + 낱말(본문 색 — 네모만 판정 색). KPI 칸 · 값 띠 · HOME 「Capa 요약」 글이 함께 쓴다.
// 색 없이도 「■ 부족」 글로 읽힌다(UI-ACC-03 · UI-DAT-03). look 은 옮기는 동안만 쓰는 옛 겉 이름 — 겉 입힘(규격 ④)에서 'kit' 하나로 걷는다.
import './kpiCard.css'

/** 겉 — kit = 규격 겉. metric = 지표 카드 · HOME 요약 글, band = 한 줄 값 띠. */
export type VerdictLook = 'kit' | 'metric' | 'band'
const ROOTS: Record<VerdictLook, string> = { kit: 'kit-verdict', metric: 'capa-metric-verdict', band: 'capa-band-verdict' }

/** 판정 글자 — `tone` 은 서버 판정 이름(shortage · warning · secure — 네모 색), `text` 는 그 낱말. */
export function VerdictMark(props: { tone: string; text: string; look?: VerdictLook }) {
  const root = ROOTS[props.look ?? 'kit']
  return (
    <span className={root} data-verdict={props.tone}>
      <span className={`${root}-mark`} aria-hidden="true">
        ■
      </span>
      {props.text}
    </span>
  )
}

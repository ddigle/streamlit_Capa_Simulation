// Purpose: HOME 계산 단계 막대 — HOME 이 제 값을 받는 동안 머리 띠 툴바 단추 바로 왼쪽(회차 표지 자리)에 단계 글 · 퍼센트와 막대를 세운다(지금 loading_progress · app_header 막대 자리 — 개편 progress-stop (가)).
// 막대가 선 동안 회차 표지(달리는 사람 · Stop)는 서지 않는다(함께 서지 않음 — shell/RunStatus). 단계 값은 HOME 화면이 새 서버 단계 창구에서 받아
// 적는다(screens/home/stages.ts → state/app.ts homeStage). 좁은 창(900px 아래)에서는 지금처럼 글을 읽기 도구 몫으로 숨기고 막대 뒤에 퍼센트만.
import { HOME_SCREEN } from '../router/router.ts'
import { useApp } from '../state/app.ts'

export function HomeProgress(props: { active: string }) {
  const stage = useApp((state) => state.homeStage)
  if (props.active !== HOME_SCREEN || !stage) return null
  const text = `${stage.label} · ${stage.percent}%`
  return (
    // 글자 언어는 문서(en)를 따른다 — 지금 막대는 Streamlit 문서 안이다.
    <div className="capa-home-progress" data-testid="capa-home-progress">
      <span className="capa-home-progress-text">{text}</span>
      <span className="capa-home-progress-bar">
        <progress className="capa-home-progress-track" max={100} value={stage.percent} aria-label={text} />
        <span className="capa-home-progress-percent" aria-hidden="true">{`${stage.percent}%`}</span>
      </span>
    </div>
  )
}

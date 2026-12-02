// Purpose: 시나리오를 불러오면 풀 값(지금 scenario_activation._release_stale_ui_state 의 「보는 내용이 바뀌는 경로」 몫 가운데 화면 밖 저장소에 든 것).
// UPEH 가정 %(공정 Capa 상세 · 필요 단축 일정이 함께 쓰는 값)는 100 으로 적고 적용 구간(시작 · 끝 월)은 조회
// 조건이라 둔다 — 새 시나리오는 있는 그대로 먼저 보여야 한다. 같은 시나리오의 새 리비전 저장은 방금 보던 내용을 그대로 적은
// 것이라 부르지 않는다(app.ts — 불러오기만 부른다). HOME 토글은 state/home.ts 가 불러오기 횟수(loads)를 듣고 푼다.
import { screenValueKey, screenValues } from './screenValues.ts'

/** 공정 Capa 상세 state.ts 의 UPEH_SCREEN · UPEH_NAME 과 같은 칸. */
export const UPEH_VALUE_KEY = screenValueKey('shared', 'upeh_assumption')
const UPEH_DEFAULT_PERCENT = 100

export function releaseOnLoad(): void {
  const held = screenValues.getState().values[UPEH_VALUE_KEY] as { percent?: number } | undefined
  if (held && typeof held === 'object' && held.percent !== UPEH_DEFAULT_PERCENT) {
    screenValues.getState().set(UPEH_VALUE_KEY, { ...held, percent: UPEH_DEFAULT_PERCENT })
  }
}

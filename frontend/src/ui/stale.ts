// Purpose: 다시 읽는 동안 앞 내용을 흐리는 표지(data-stale) — 앞 답이 있는 채로 창구를 다시 받는 동안만 선다.
// 지금 앱은 회차가 시작되면 Streamlit 이 아직 다시 그리지 않은 요소에 낡음 표지(data-stale)를 달아 불투명도 0.33 으로 흐리고,
// 앱 규칙(components/sidebar_style.py STALE_DIM_DELAY)이 그 흐림을 0.3초 늦춰 그 안에 끝나는 짧은 회차는 흐리지 않는다. 새 앱은
// 화면이 다시 받는 칸(앞 답을 둔 채 조건을 바꿔 받기 · 같은 조건 다시 받기)에 같은 표지를 달고, 꼴은 styles/screens.css 한 곳이다.
// 처음 읽기(그릴 앞 내용이 없음)는 서지 않는다 — 지금 앱도 처음 여는 화면은 흐릴 것이 없이 빈 자리다(스피너 없음).

/** 창구 질의에서 흐림에 쓰는 두 값(TanStack Query 결과의 일부). */
export type Reading = { isFetching: boolean; data?: unknown }

/** 앞 답을 보이는 채로 다시 받는 중이면 'true'(속성 값), 아니면 undefined(속성 없음). 여럿이면 하나라도 그러면 선다. */
export function staleMark(...readings: readonly Reading[]): 'true' | undefined {
  return readings.some((reading) => reading.isFetching && reading.data !== undefined) ? 'true' : undefined
}

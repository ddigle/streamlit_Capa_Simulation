// Purpose: 그림 바닥이 받는 trace 종류 — 서버 api/figures.py 의 REGISTERED_TRACES 와 같다(tests/test_web_figures.py 가 묶는다).
// 지금 앱 그림이 쓰는 종류뿐이다(Scatter · Bar · Heatmap · Table · Pie · Waterfall — px.timeline 은 Bar). 엔진(dist-min)은 모든 trace 를
// 그리지만, 쓰는 것만 고른 묶음으로 바꾸면 등록 밖 trace 를 plotly.js 가 오류 없이 산점도로 그리므로 서버 · 감싸개 둘 다 이 목록으로 막아 둔다.
// 엔진을 들이지 않고 읽을 수 있게 따로 둔다(첫 화면 묶음에 엔진이 딸려 오지 않게).
export const REGISTERED_TRACES = ['scatter', 'bar', 'heatmap', 'pie', 'waterfall', 'table'] as const

export type RegisteredTrace = (typeof REGISTERED_TRACES)[number]

const KNOWN: ReadonlySet<string> = new Set(REGISTERED_TRACES)

export function isRegisteredTrace(kind: string): kind is RegisteredTrace {
  return KNOWN.has(kind)
}

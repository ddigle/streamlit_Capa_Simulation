// 그림 묶음이 등록한 trace 종류 — plotly.ts 가 등록하는 것과 같고, 서버 api/figures.py 의 REGISTERED_TRACES 와 같다
// (tests/test_web_figures.py 가 묶는다). 이 목록 밖 trace 는 plotly.js 가 오류 없이 산점도로 그리므로 감싸개가 막는다.
// 엔진을 들이지 않고 읽을 수 있게 따로 둔다(첫 화면 묶음에 엔진이 딸려 오지 않게).
export const REGISTERED_TRACES = ['scatter', 'bar', 'heatmap', 'pie', 'waterfall', 'table'] as const

export type RegisteredTrace = (typeof REGISTERED_TRACES)[number]

const KNOWN: ReadonlySet<string> = new Set(REGISTERED_TRACES)

export function isRegisteredTrace(kind: string): kind is RegisteredTrace {
  return KNOWN.has(kind)
}

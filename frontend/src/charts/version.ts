// Purpose: 그림 엔진 판 — 파이썬 plotly 6.9.0 이 싣는 plotly.js 판에 못박는다(frontend 설계 8-2).
// 그림 칸 이름 · 검증이 그 판의 스키마를 따르므로, 서버가 지은 그림을 같은 판으로 그린다.
// tests/test_web_figures.py 가 plotly.offline.get_plotlyjs_version() · package-lock.json 과 견준다.
export const PLOTLY_JS_VERSION = '3.7.0'

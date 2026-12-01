# Purpose: 새 서버(React 화면의 집) 꾸러미 머리 — 창구 · 진입점 묶음과 Streamlit 몫의 경계를 적는다.

"""새 서버(React 화면의 집) — Starlette 창구 · 진입점 묶음.

- `host.create_host` — 상태 검사 · 창구 · 빌드 결과물 내주기를 한 앱으로 세운다(진입 스크립트
  `scripts/run_web_server.py` 가 uvicorn 으로 띄운다).
- `app.api_app` — `/api/v1` 아래 창구 묶음.
- `identity_gate` — 요청마다 신원 칸을 담는 문지기 자리.
- `drafts` — 서버 편집본 손잡이의 꼴(아직 빈 꼴).

**Streamlit 몫.** 껍데기 창구(상태 검사 · `/me` · 껍데기 목록 · Guide · 결과물)와 그 import 길에는
Streamlit 이 없다(`tests/test_web_server.py` · `tests/test_web_shell.py` 가 하위 프로세스로 지킨다).
계산에 닿는 창구(`/shell/status` · `/views/…`)는 계산 함수가 `st.cache_data` 때문에 Streamlit 을
라이브러리로 들인다(`calc_entry` 머리말 — 준비 13 에서 걷는다). 다만 세션 칸(`st.session_state`)은
읽지도 쓰지도 않는다 — 실행 문맥 없는 서버에서 그 칸은 모든 요청이 함께 쓰는 프로세스 하나의 모의
칸이다(`tests/test_web_static_capa.py` 의 그물이 지킨다).
"""

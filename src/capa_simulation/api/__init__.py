# Purpose: 새 서버(React 화면의 집) 꾸러미 머리 — Streamlit 을 들이지 않는 창구 · 진입점 묶음.

"""새 서버(React 화면의 집) — Streamlit 을 들이지 않는 Starlette 창구 · 진입점 묶음.

- `host.create_host` — 상태 검사 · 창구 · 빌드 결과물 내주기를 한 앱으로 세운다(진입 스크립트
  `scripts/run_web_server.py` 가 uvicorn 으로 띄운다).
- `app.api_app` — `/api/v1` 아래 창구 묶음.
- `identity_gate` — 요청마다 신원 칸을 담는 문지기 자리.
- `drafts` — 서버 편집본 손잡이의 꼴(아직 빈 꼴).

이 묶음과 그 import 길에는 Streamlit 이 없어야 한다(`tests/test_web_server.py` 가 하위 프로세스로
지킨다).
"""

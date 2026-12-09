# React 판 파일 서술 — 지금 앱 모듈을 새 서버 · 프런트와 함께 쓰는 자리

> 손 글 참고 문서. 지금 앱 파일 서술(`docs/reference/files/`)은 지금 앱의 책임만 적고, React 판(새 서버
> `src/capa_simulation/api/` · 프런트 `frontend/`)이 그 모듈을 함께 쓰려고 생긴 몫은 여기에 적는다 — 늘 읽는
> 문서의 크기 상한(`tests/test_doc_budget.py`)을 React 판 서술로 채우지 않기 위해서다. 새 서버 모듈 목록은 생성
> 색인 `docs/reference/module_index.md` 가 맡는다.

## 편집 그리드

- `src/capa_simulation/services/edit_grid_texts.py` — 범용 편집 그리드 브라우저 글 표(`texts` · `texts_for_empty` ·
  `CHANGES_BUTTON` · `choice_error` — 오류 · 붙여넣기 · 채우기 · 되돌리기 알림, streamlit 모름). 새 서버 편집본
  창구(`api/grid_drafts`)가 싣는다. 지금 그리드 껍데기(`components/edit_grid` — 파일 서술 components 「글(`texts`)」
  줄의 짓는 곳, 지금 앱 파일이라 고치지 않음)와 한 벌인 쌍둥이고, `tests/test_edit_grid_texts_twin.py` 가 두 쪽 몸 ·
  글이 같은지 묶는다.
- `tests/fixtures/edit_grid_cases.json` 의 `pure` 칸(구획 표지 · 단계 꼴) — 손 JS 순수 구획과 React 판
  TS(`frontend/src/grid/core/`)가 함께 읽는다(`tests/test_grid_pure_cases_js.py` · `frontend/src/grid/core/cases.test.ts`).
  같은 파일의 판정 사례는 파일 서술 services `edit_grid_service` 줄(쌍둥이 시험 `test_edit_grid_service` ·
  `test_edit_grid_assets`)이 맡는다. `gesture` 칸(누름 몸짓 — 채우기 손잡이 · 칸 두 번 누름)은 지금 그리드 가짜 DOM
  (`tests/test_edit_grid_fill_js.py`)과 React 편집 표(`frontend/src/grid/view/EditGrid.test.tsx`)가 같은 답으로 돌린다.

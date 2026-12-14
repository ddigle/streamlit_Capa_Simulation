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

## 결과물 반입 꾸러미 · 라이선스

- `scripts/build_frontend_import_pack.py` — 반입 조건(결정 기록 「운영·배포」 2026-12-09)의 꾸러미 목록 · 사람이 읽는 표를
  `docs/react/import_pack/`(`sbom.cdx.json` CycloneDX 1.5 · `packages.md`)에 짓는 생성기. 원천은 커밋한 파일뿐이다 — 잠금 파일 ·
  `package.json` · 결과물 고지 파일 `frontend/release/.vite/license.md`(라이선스 전문 — 꾸러미에는 sha256 만) · 지문 목록
  `frontend/release.sha256`. 짓기는 사외에서 결과물을 지은 뒤 함께 커밋하고(사내에서 돌려 쓰지 않음), `--check` 는 Node 없이
  낡음과 라이선스 빨간 줄(허용 목록 · 고지와 잠금 파일 맞댐 · 결과물 JS · CSS · HTML 낱말 · 한 파일 안 묶인 꾸러미 표 · 원본 글
  파일)을 본다. 결과물 고지에 짧은 고지만 든 묶인 꾸러미는 원본 npm 꾸러미의 라이선스 파일을 바이트 그대로
  `docs/react/import_pack/licenses/` 에 손으로 옮겨 두고(생성기는 짓지도 지우지도 않음 — 원본에 라이선스 파일이 없는 꾸러미는 원본
  고지를 그대로 두고 「원본 고지 그대로(전문 파일 없음 — 라이선스)」 라 부른다), 생성기 `INNER` 가 판 · 판 근거 · sha256 을
  쥐어 빠짐 · 바뀜 · 묶은 꾸러미 판 바뀜을 빨간 줄로 본다(표 B-1). 허용 목록과 꾸러미 밖 결과물 파일 목록의 주인은 `scripts/export_frontend_licenses.py`(`frontend/third-party/licenses.json`)
  이고 이 생성기는 그것을 부른다. 시험 `tests/test_frontend_import_pack.py`, 사외 CI `frontend` 작업 「7/8」 단계.

## 지문 대조 선언

- `docs/react/fp_declared.json` — 새 판이 지금 앱과 일부러 다르게 지은 지문 덩이마다 바뀜 꼴(견줌 줄 꼴 이름)과 그 좁힘
  (`row-order` · 그림 `figure` 는 trace 수 같음 + 그대로여야 할 trace 자리(값 · 점 행 — 판정 색까지) + 적으면 한쪽에만 있는 trace 수 상한 `moved`(나머지는 차례까지 같고 한쪽에만 있는 trace 들의 점 행 — customdata 행 + 막대 색 + 풍선 꼴 글, 점 차례 무시 — 모음이 같음) ·
  `figure-style` · 항목 `items` · `text` 는 빠진 · 새 항목 digest(DB 상태로 갈리면 후보 여럿 가운데 하나, 나머지는 차례까지 같음), 회차 `rounds`) · 개편 장부 id · 한 줄 까닭을 적은
  손 파일. `scripts/fp_compare.py --declared` 가 읽어 꼴과 좁힘이 함께 맞는 줄만 「선언 n」(`◇` 줄 수)으로 따로 세고(`--strict` 도 막지 않음)
  좁힘 밖(`[꼴:round|n|same|moved|only|order]`) · 다른 꼴 · 선언 밖 덩이는 그대로 실패로 둔다. 그림 좁힘은 trace 만 본다 — 축 · 주석 글은
  선언 그림 덩이에서 보지 않는다(trace 가 없는 GAP 시트 라벨 칸은 덩이 통째 — 알고 받는 예외). 런북 6-2 「새 화면 판 · 지문 도구」(L2 지문 대조 — 부르는 판의 7장이 펜스를 싣는다)가 넘긴다. 목록은 개편 장부 선언 맞댐(지금 앱 ↔ 새 서버 짚힘이 걸린 entry)과
  한 벌이라 장부가 바뀌면 함께 고친다. 시험 `tests/test_fp_tools.py`(꼴 · 좁힘 · 등록표 덩이 · 회차 · 견줌이 쓰는 꼴 이름).

## Space 섬

- `src/capa_simulation/components/space_layout_editor_assets/editor.js` 의 React 판 켬 깃발(`data.reactFlags` — 창구
  `api/space_editor.py` `ISLAND_FLAGS`, React 판 `frontend/src/space/bridge.ts` 가 얹는다) — 지금 앱 부품은 넘기지 않아 꼴이 그대로다.
  `saveRow` 는 저장 줄이 있는 주인의 섬에만 닿고(`SpaceIsland` `saveRow` — 주지 않으면 `withoutSaveRow` 가 걷는다) 「적용」 · 「처음
  상태로」 를 화면 저장 줄(`screens/space_status/UnsavedPanel.tsx`, 이름 「편집 취소」)이 쥐게 한다(같은 사건의 act `focus` 는 도면에
  초점을 둔다) — 편집은 두 단추를 칸째 숨기고 적용 전 상태를 상태 값 `edits`(epoch · 변경 수 · 잠긴 까닭 · 열린 「호기 정보」 칸)로 알리며 그림자
  뿌리 사건 `capa-island-command`(act `apply` · `reset`)로 숨은 단추를 누른다. 보기는 첫 줄 왼쪽 끝에 `<slot name="lead">` 를 두어
  「배치 편집」 켜기가 비치고(그 키는 도면 단축키가 받지 않는다), 켜기가 비친 FAB 보기 도구 줄(`has-lead`)은 ① 다음 「단축키」 ·
  「화면 고정」 을 아이콘만으로(`is-hfit1`) · ② · ③ · 「설비 찾기」 최소 폭 100(`is-hfit2`) 차례로 접고 ⑥ 에서는 찾기 칸이 120 ~ 200
  이다(첫 줄이 다시 접히지 않게). `hostLock` 은 도구 줄 「화면 고정」 이 Streamlit 본문 칸 대신 섬 칸(그림자 뿌리 주인)을 품은 가장
  가까운 스크롤 칸(화면 칸)을 굴려 편집기 맨 위를 그 칸 위 끝 + 8 에 맞추고 그 칸에만 `data-space-lock` 을 단다(막는 규칙은
  `frontend/src/space/island.css`). 자산 html · css 에는 새 자리가 없다(`tests/test_space_editor_reform_js.py`).

## Guide 새 화면 판

- `src/capa_simulation/guides/<화면 id>.md` 는 두 앱이 함께 읽는 원문이다. 새 서버 창구(`api/app.py` `guide_view`)만 새 화면에서 동작 ·
  자리가 달라진 글을 갈아 끼워 낸다(`api/guide_react.py` — 짝 목록 `api/guide_react_edits/<화면 id>.md`, 화면마다 원문 조각 · 새 화면 글 짝). 지금 앱 원문 · Guide 는
  그대로다. 원문 조각은 원문에 꼭 한 번 있어야 하고(`tests/test_web_guide_react.py`), 원문 그 자리를 고치면 짝도 같은 변경에서 고친다.
  짝이 있는 화면은 `api/guide_react_edits/` 의 파일 목록이다 — 처음 짝은 Space 현황(저장 줄 · 「배치 편집」 켜기 자리 · 화면 고정 ·
  「버리기 ▾」 — 2026-12-13 보드 D6-BULK ④ 가)이고, 낱말 바꿈이 한 화면 한 자리 글만 바꿀 때도 그 화면 짝 목록에 둔다(보드 줄마다 표지
  밑 한 짝 — 줄 하나만 되돌린다).
- 새 화면에서 낱말 표대로 바꾼 단추 이름(2026-12-13 보드 D0-WHEN W-WORDS 나 · 2026-12-14 보드 MA-WORDS ④ · MB-RESET)은
  `api/react_words.py` 가 맡는다 — 낱말 · 보드 줄마다 한 덩이 · 한 커밋(「하나 더」 확인에서 한 낱말만 되돌린다). 새 서버가 싣는 이름
  상수와, 지금 앱과 함께 쓰는 글(새 화면 판 Guide · 붙여넣기 거부 글)의 옛 이름을 갈아 끼우는 `react_words` 다.
- 낱말 N-1(「실행 취소」 → 「되돌리기」)의 Space 섬 몫은 낱말 깃발 `words`(도구 줄 단추 · 단축키 판 「Ctrl+Z」 줄 · 보내기 칩 풍선 —
  `api/space_editor.py` `ISLAND_FLAGS`)다. 지금 앱 부품은 깃발을 넘기지 않아 「실행 취소」 그대로다.

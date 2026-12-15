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
  선언 그림 덩이에서 보지 않는다(trace 가 없는 GAP 시트 라벨 칸은 덩이 통째 — 알고 받는 예외). 런북 6-2 「새 화면 판 · 지문 도구」(L2 지문 대조 — 부르는 판의 7장이 펜스를 싣는다)가 넘긴다. 7장이 L2 를 부르지 않는 판에서
  펜스 꼴 시험(`tests/test_fp_tools.py` · `tests/test_runbook_no_internal_db_reads.py`)은 마지막 펜스 견본 `tests/fixtures/runbook_l2_fence.md`(`deploy/202612110030`
  판 7-0 차례 14 · 7-46 ③ 글자 그대로)를 보고, 다음에 부르는 판의 7장이 그 꼴을 옮긴다. 목록은 개편 장부 선언 맞댐(지금 앱 ↔ 새 서버 짚힘이 걸린 entry)과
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

## 커뮤니티(텃밭마을)

새 화면에만 있는 화면이다(지금 앱 짝 없음 — 결정 기록 「화면」 커뮤니티 줄). 허브 창구 · 웹소켓 말 · 거절 코드 · 끄개의 정본은 `api/community.py` 머리
글이고, 이 절은 파일 책임과 화면 · 게임 문서 · 허브가 함께 지키는 계약을 적는다 — 바꾸면 세 쪽과 그 시험을 같은 변경에서 고친다.

- `src/capa_simulation/api/community.py` — 허브. 마을은 프로세스 메모리 한 벌(DB · 파일 · 스레드 없음 — 일꾼 1 · 한 프로세스 전제)이고, 창구 넷
  (`/api/v1/community/status` · `join` · `sync` · `leave`)과 웹소켓 `/api/v1/community/ws` 는 `host.build_host` 가 창구 묶음 앞에 둔다. 끄개(읽는 곳은
  `community_enabled` 하나) · 상한 · 셈(`Hub.snapshot()`)도 여기다. 시험 `tests/test_community_hub.py` · `tests/test_community_routes.py`.
- `src/capa_simulation/api/community_rules.py` — 허브의 상태 없는 규칙(시계는 부르는 쪽이 줌): 아이디 · 기기 열쇠 · presence 고침(최상위 합침 · `null` 은 그 칸
  지움 · 4096 바이트 · 깊이 8) · 말 토큰 통(3개 · 0.7초) · 고침 빈도(12/초) · 글 다듬기(제어 · 형식 글자 · `<` `>` 걷음). 시험 `tests/test_community_rules.py`.
- `src/capa_simulation/api/community_store.py` — 저장 허브: 사람마다의 상자(지금 판을 메모리에 쥠) · 차례표(`turn`) · 이름 표 · S3 로 모아 올리기(사람마다 15초에
  한 번, 첫 판 · 마지막 저장 · 별명 바뀜은 다음 바퀴) · 저장소가 막혔을 때의 쉼. S3 부르기만 스레드 풀로 넘긴다. 시험 `tests/test_community_store.py` ·
  `tests/test_community_store_routes.py`(새 서버 + 가짜 S3).
- `src/capa_simulation/io/village_saves.py` — 저장 객체의 열쇠 · 꼴 · S3 부르기 한 곳(버킷 `community/` — 사람마다 `saves/<열쇠>.json`, 요일마다 앞 판
  `days/<열쇠>/<0~6>.json`, 별명 표 `names.json` — `io/s3_small` 로 받고 쓴다). 열쇠는 정규화한 loginid 에서 셈하고 파일에 loginid 는 없다. 객체 없음만
  「없음」 이고 꼴이 어긋나면 `BrokenSave` 다. 켜지는 곳은 `place()`. 시험 `tests/test_village_saves.py`.
- `scripts/village_save_name.py` — loginid 로 저장 파일의 이름 한 줄을 찍는다(개발자가 그 사람의 파일을 되살리거나 지울 때 — `docs/objectstore_setup.md`). S3 를
  부르지 않는다. 가짜 S3 는 `scripts/s3_mock_store.py` 다.
- `frontend/src/screens/community/` — 화면. `index.tsx` 아이디 → 게임 창 · 통로 · 다리를 쥐는 화면, `transport.ts` 손님 통로, `bridge.ts` 게임 다리,
  `CommunityBox.tsx` 사이드바 상자, `IdForm.tsx` 아이디 폼, `ConnectionMark.tsx` 가운데 판(다른 창 · 꽉 참 · 창이 서기 전 다시 붙는 중), `status.ts` 상태 창구,
  `identity.ts` 저장 열쇠 · 사람별 아이디 저장, `frameInput.ts` 게임 창 입력 다리(F8 · 누름은 곧바로, Esc 는 게임이 쓰지 않았을 때만
  한 바퀴 뒤 바깥 문서로), `names.ts` · `texts.ts` 이름 · 글 한 곳.
- `frontend/village.html` · `frontend/village/`(`game.js` · `palette.js` · `village.css`) — 게임 문서(Vite 둘째 입구, 결과물 `/village.html` · `/assets/village-*`).
  tsc 범위 밖이라 `tests/test_village_game_files.py` 가 지킨다(팔레트 밖 색 0 · HTML 주입 0 · 직접 통신 0 · 인라인 0 · 모듈 문법 · 글 다듬기).

계약:

- **이름** — 상자 · 탭 「커뮤니티」, 주소 `/community`, 탭 열쇠 `community`(껍데기 목록 밖 바깥 틀 전용 — `names.ts`), 게임 이름 「텃밭마을」(게임 안 글).
- **사람** — 사람 열쇠는 허브만 안다(통합인증 켜짐 = 문지기 신원, 꺼짐 = 기기 열쇠 `dev:` + 16~64자, 웹소켓 · 쓰기의 Origin 이 Host 와 같아야 함). 손님에게
  가는 것은 `{peer, by, name, sid, presence}` 뿐 — `peer` 세션마다 새 id, `by` 사람마다 프로세스 수명 동안 같은 무작위 id, `name` 허브가 확인한 아이디, `sid`
  세션마다 농장 번호(우편함 자리일 뿐 — 장면 열쇠는 `by`, 농장 · 집 저장은 `saveKey`): 지금 들어와 있는 세션끼리 0~15 를 나누고 세션이 끝나면 풀린다. 들어올
  때 그 사람이 앞서 받은 번호가 비었으면 그것, 아니면 가장 작은 빈 번호, 다 찼으면 -1 이고 한 세션 동안 그대로다. loginid · 실명 · 부서는 보내지 않는다.
  한 사람 한 세션(같은 사람이 다시 들어오면 앞 세션 `moved`). 아이디는 앞뒤 공백 뺀 2~12자(한글 음절 · 영문 · 숫자 · `_` · `-`), 대소문자 무시 겹침 금지, 예약어(운영 · 관리자 · 시스템 · admin · system · 개발자 · developer)는 안에 든 것도 막고,
  프로세스 수명 동안 그 사람 몫으로 잡아 둔다.
- **허브 한도** — 세션 상한 60(넘으면 `full`) · 통합인증 켜짐에서 한 사람 연결 넷(넘으면 받기 전에 닫음) · 첫 말 `join` 5초 · 들어온 뒤 말 없는 90초 1008 · 틀
  8192 바이트 넘음 1009 · `refuse` 뒤 4001 · `moved` 뒤 4002 · 폴링 세션은 15초 `sync` 없으면 끝 · `peers` 는 100ms 틱 묶음 · `instance` 는 프로세스 시작 때 무작위.
  `nm` 칸은 무시하고 `sid` 칸은 허브 값으로 덮는다. 채팅 · 이름 · 열쇠는 로그 · 감사에 쓰지 않는다.
- **끄개** — `CAPA_COMMUNITY` 칸이 없거나 `off` 가 아니면 켬(대소문자 · 앞뒤 공백 무시, 부를 때마다 읽음). 끄면 상자 없음 · 창구 모두 404 `off` · 새 웹소켓은
  받기 전에 닫음(HTTP 403) · 열린 웹소켓은 다음 틱 1008 · 끈 채 `/community` 는 HOME + `FL-02`.
- **통로**(`transport.ts`) — 웹소켓 먼저. 물러섬 넷(거절 · 5초 안 안 열림 · 열린 뒤 5초 안 `welcome` 없음 · 2분 안 30초를 못 간 끊김 셋 — 앞 셋은 한 번도
  `welcome` 을 받지 못한 화면만 곧바로) → 같은 마을에 HTTP 폴링(`join` `fellback: true` → 보이는 동안 1초 `sync`, 그 화면 수명 동안 머묾). 다시 붙기는 1 · 2 · 4 …
  30초 + 흔들림, `instance` 가 바뀌면 다시 `join`, 아이디 거절(`name_invalid` · `name_taken`)은 다시 붙지 않고 폼(거절 글은 입력 곁), `full` 은 늦춰 다시, 401 은
  바깥 틀 로그인 끝 길(새 글 없음). 열린 뒤 1008 은 상태 창구로 가른다 — 401 · 옮김이면 로그인 끝 길 · 404 · 켜짐 아님이면 `off` · 켜짐 · 닿지 않음이면 늦춤 다시
  붙기(말 없는 90초 닫힘도 이 길). 시작 임시 응답(재시작 중 모든 경로의 200 안내 쪽 — `X-Capa-Stage`)은 통로 · 상태 질의 모두 꺼짐이 아니라 닿지 않음으로
  읽는다. 통합인증 켜짐(기기 열쇠 없음 · 바깥 틀이 받은 계정 있음)은 웹소켓을 열 때마다 먼저 상태 창구에 쓰기 머리를 실어 계정을 본다 — 웹소켓은 계정 머리를
  싣지 못한다. 409 계정 바뀜은 바깥 틀 멈춤 판 · 401 · 옮김은 로그인 끝 길(둘 다 열지 않음), 그 밖(답 없음 포함)은 연다. 웹소켓 `ping` 20초, 창구 요청은
  10초에 끊음, 쓰기는 바깥 틀 쓰기 머리 둘(`X-Capa-Tab` · `X-Capa-Account`)만 싣는 감싸지 않은 fetch. 표지 `live` 실시간 · `slow` 느린 연결 · `retry` 다시
  붙는 중 · `moved` 다른 창에서 들어왔어요 · `full` 마을이 꽉 찼어요 · `off`.
- **숨김** — 화면이 숨으면(`<Activity hidden>`) leave 하고 게임에 숨김을 알리며, 다시 보이면 저장된 아이디로 조용히 다시 들어간다(다른 창에 옮겨 갔거나 ·
  꺼졌거나 · 아이디가 거절된 뒤는 아니다).
- **저장 열쇠** — `saveKey` = `/me` 신원(켜짐) 또는 기기 열쇠(꺼짐)의 SHA-256 앞 16자(보안 맥락 밖이면 64비트 FNV-1a — 다만 새 화면은 https 전제다. http 면
  바깥 틀이 먼저 `crypto.randomUUID` 에서 멈춰 새 화면 전체가 빈다) — 허브 id 와 무관해 재시작 · 배포를 넘어 농장 · 아이디가 남는다. 아이디
  `tbm.name.v1:<saveKey>` · 게임 저장 `tbm.save.v1:<saveKey>`(브라우저 사람별 — 공용 PC 에서 앞사람 아이디가 뜨지 않게). 같은 사람의 창 둘은 한 열쇠를
  함께 쓴다 — 저장에 칸 `gen`(쓸 때마다 +1 — 쥔 gen 이 0, 곧 처음이거나 gen 없는 판을 읽었으면 시계 ms 에서 센다)을 두고, 다리 `status()` 가 `moved` 인 창은 쓰지
  않으며(2초 · 숨음 · pagehide 모두), 쓰기 전에 저장된 `gen` 이 마지막으로 읽거나 쓴 것보다 크면 덮지 않고 다시 읽어 「다른 창에서 바뀐 것을 불러왔어요」 를 알린다.
  `storage` 사건 · 다시 보일 때는 손대지 않은 동안(밀린 창은 손댄 채여도, 알림 없이) 더 새 판을 불러온다. 12-14 판 게임은 `gen` 을 모르는 칸이라 쓸 때 지운다 — 없으면
  0 으로 쳐서 그 판은 불러오지 않는다.
- **다리**(`bridge.ts`) — 같은 출처 iframe(sandbox 없음). 화면이 창을 띄우기 전에 부모 `window.capaVillage` 를 세우고 탭을 닫으면 걷는다. 게임은 부팅 때
  `window.parent.capaVillage` 를 한 번 쥔다(없으면 「커뮤니티 화면에서 열어 주세요」 한 줄만). 꼴 — `me()` `{peer, by, name, sid, saveKey}` ·
  `room.presence(patch)`(던지지 않음) · `room.onPeers(cb({joined, updated, left}))`(원소 = Peer + `isMe: false`) · `room.onConnection(cb(connected))`(다시 붙으면
  참 — 게임은 presence 전부를 다시 보냄) · `onHidden(cb(hidden))`(숨으면 rAF · 타이머 멈춤) · `activity()`(게임 안 입력 — 바깥 틀 로그인 늘리기가 사람 입력으로 셈) ·
  `rename()`(아이디 바꾸기 폼) · `status()`(표지 값 — 게임은 `moved` 면 저장을 쓰지 않는다). 듣는 쪽 오류는 삼킨다.
- **게임 문서 지킴** — 남이 보낸 글은 캔버스 `fillText` · `textContent` 로만 그린다(innerHTML 에 바깥 값 0). 색은 `frontend/village/palette.js` 한 곳에 이름으로
  (색 토큰 규칙 밖 — 결정 기록). 결과물 검사(`scripts/check_frontend_release.py`)는 맨 위의 모든 입구 문서(`index.html` 과 곁의 `*.html`)를 같은 그물로 본다.

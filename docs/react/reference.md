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
  초점을 두고, `stay` 는 화면이 묻는 확인창을 걷어 층을 열지 않을 때 섬이 적어 둔 「… 여는 중…」 을 걷는다 — 보기에서도) — 편집은 두 단추를 칸째 숨기고 적용 전 상태를 상태 값 `edits`(epoch · 변경 수 · 잠긴 까닭 · 열린 「호기 정보」 칸)로 알리며 그림자
  뿌리 사건 `capa-island-command`(act `apply` · `reset`)로 숨은 단추를 누른다. 층 보기는 고른 호기를 상태 값 `chosen`(epoch · id)으로
  알린다. 보기는 첫 줄 왼쪽 끝에 `<slot name="lead">` 를 두어
  「배치 편집」 켜기가 비치고(그 키는 도면 단축키가 받지 않는다), 켜기가 비친 FAB 보기 도구 줄(`has-lead`)은 ① 다음 「단축키」 ·
  「화면 고정」 을 아이콘만으로(`is-hfit1`) · ② · ③ · 「설비 찾기」 최소 폭 100(`is-hfit2`) 차례로 접고 ⑥ 에서는 찾기 칸이 120 ~ 200
  이다(첫 줄이 다시 접히지 않게). 저장 줄이 있는 주인이 층 보기 data 에 `find` 를 얹으면(`SpaceIsland` `extra` — 화면 묶음 후보를
  `screens/space_status/floorFind.ts` 가 FAB 도면 data `find` 와 같은 꼴로, 못 받았으면 null 로 잠금 — 확인 글은 싣지 않는다) 층 보기 도구 줄에도 「설비 찾기」 칸이
  선다(`FLOOR_FIND`). 이 층 도면에 보이는 호기는 섬이 그 자리에서 맞추고 그 밖은 `find` 를 보내며, 맞춘 뒤 `attractRing` 이 시선을 한 번
  끈다. 접는 차례는 `is-vfit1` · `is-hfit1` · `is-hfit2` · ⑥ 이다(`tests/test_space_floor_find_js.py`). `hostLock` 은 도구 줄 「화면 고정」 이 Streamlit 본문 칸 대신 섬 칸(그림자 뿌리 주인)을 품은 가장
  가까운 스크롤 칸(화면 칸)을 굴려 편집기 맨 위를 그 칸 위 끝 + 8 에 맞추고 그 칸에만 `data-space-lock` 을 단다(막는 규칙은
  `frontend/src/space/island.css`). 자산 html · css 에는 새 자리가 없다(`tests/test_space_editor_reform_js.py`).
- 개선 섬의 레이아웃 인쇄 — 창구가 `print` 를 싣고(`api/improve_views.py` `ISLAND_DROPS` 는 `sheet` 만) 「레이아웃 인쇄」 가 층 보기에 선다. 핀 겹은
  `print_fit.js` 맨 아래 구획(`printPinGroups` 종이 mm 로 묶은 숫자 원 · `printPinSpots` 이름 · 꼬리표 · 기둥 이름 · 표지를 비킨 머리와 끌줄 ·
  `printPinLegend` 범례 넷)이고 편집기 인쇄 구획이 `IMPROVE` 일 때만 재료 · 범위 칸(`PRINT_WORDS.improveRange`)을 싣는다. Space 현황 인쇄는
  `improve` 가 없어 그대로다(`tests/test_space_improve_print_js.py`).

## Guide 새 화면 판

- `src/capa_simulation/guides/<화면 id>.md` 는 두 앱이 함께 읽는 원문이다. 새 서버 창구(`api/app.py` `guide_view`)만 새 화면에서 동작 ·
  자리가 달라진 글을 갈아 끼우고, 새 화면에만 있는 기능의 글(Space 3D 보기 따위 — 원문에는 두지 않는다)은 짝으로 더해 낸다(절 하나는 뒤 제목 줄이 원문 조각, `api/guide_react.py` — 짝 목록 `api/guide_react_edits/<화면 id>.md`, 화면마다 원문 조각 · 새 화면 글 짝). 지금 앱 원문 · Guide 는
  그대로다. 만드는 중인 기능의 글은 그 아래 `unfinished/` 폴더의 짝이고 「구현 중 화면」 이 열린 사람에게만 얹는다. 원문 조각은 원문에 꼭 한 번 있어야 하고(`tests/test_web_guide_react.py`), 원문 그 자리를 고치면 짝도 같은 변경에서 고친다.
  짝이 있는 화면은 `api/guide_react_edits/` 의 파일 목록이다 — 처음 짝은 Space 현황(저장 줄 · 「배치 편집」 켜기 자리 · 화면 고정 ·
  「버리기 ▾」 — 2026-12-13 보드 D6-BULK ④ 가)이고, 낱말 바꿈이 한 화면 한 자리 글만 바꿀 때도 그 화면 짝 목록에 둔다(보드 줄마다 표지
  밑 한 짝 — 줄 하나만 되돌린다).
- 새 화면에서 낱말 표대로 바꾼 단추 이름(2026-12-13 보드 D0-WHEN W-WORDS 나 · 2026-12-14 보드 MA-WORDS ④ · MB-RESET)은
  `api/react_words.py` 가 맡는다 — 낱말 · 보드 줄마다 한 덩이 · 한 커밋(「하나 더」 확인에서 한 낱말만 되돌린다). 새 서버가 싣는 이름
  상수와, 지금 앱과 함께 쓰는 글(새 화면 판 Guide · 붙여넣기 거부 글 · 등급 거절 글 · 공식버전 없음 알림)의 옛 이름을 갈아 끼우는
  `react_words` 다. 「데이터 Error」 · 빈 상태 알림은 창구가 그 감싸개 `data_error_note` 로만 짓는다 — 빈 상태 판정은 원문으로 끝낸
  뒤 알림 글만 바꾼다(`tests/test_web_data_error_mark.py`).
- 낱말 N-1(「실행 취소」 → 「되돌리기」)의 Space 섬 몫은 낱말 깃발 `words`(도구 줄 단추 · 단축키 판 「Ctrl+Z」 줄 · 보내기 칩 풍선 —
  `api/space_editor.py` `ISLAND_FLAGS`)다. 지금 앱 부품은 깃발을 넘기지 않아 「실행 취소」 그대로다.

## 커뮤니티(텃밭마을)

새 화면에만 있는 화면이다(지금 앱 짝 없음 — 결정 기록 「화면」 커뮤니티 줄). 허브 창구 · 웹소켓 말 · 거절 코드 · 끄개의 정본은 `api/community.py` 머리
글, 한 사람에게 가는 말(1:1 · 막기)의 정본은 `api/community_relay.py`, 놀이 말은 `api/community_rooms.py`, 놀이 판정은 `api/community_games.py`, 서버 저장 규칙은 `api/community_store.py` 머리 글이고, 이 절은 파일 책임과 화면 · 게임 문서 · 허브가 함께 지키는 계약을 적는다 — 바꾸면 세
쪽과 그 시험을 같은 변경에서 고친다.

- `src/capa_simulation/api/community.py` — 허브. 마을은 프로세스 메모리 한 벌(DB · 스레드 없음 — 일꾼 1 · 한 프로세스 전제)이고, 창구 여섯
  (`/api/v1/community/status` · `join` · `sync` · `leave` · `open` · `save`)과 웹소켓 `/api/v1/community/ws` 는 `host.build_host` 가 창구 묶음 앞에 둔다.
  끄개(읽는 곳은 `_switch` 하나 — 마을 `community_enabled` · 1:1 과 놀이 `relay_enabled`) · 상한 · 셈(`Hub.snapshot()`)도 여기다. `open` · `save` 는 저장 창구이고 규칙은 `community_store.py` 다. 시험
  `tests/test_community_hub.py` · `tests/test_community_routes.py`.
- `src/capa_simulation/api/community_rules.py` — 허브의 상태 없는 규칙(시계는 부르는 쪽이 줌): 아이디 · 기기 열쇠 · presence 고침(최상위 합침 · `null` 은 그 칸
  지움 · 4096 바이트 · 깊이 8) · 말 토큰 통(3개 · 0.7초) · 고침 빈도(12/초) · 글 다듬기(제어 · 형식 글자 · `<` `>` 걷음). 시험 `tests/test_community_rules.py`.
- `src/capa_simulation/api/community_relay.py` — 봉투: 한 사람에게 가는 말(1:1) · 막기 · 받지 않기의 상태와 규칙. 놀이 말은 `Relay.on` 으로 붙는다. 시험 `tests/test_community_relay.py`.
- `src/capa_simulation/api/community_rooms.py` — 놀이 방: 청하기 · 판 자리 · 끊김 기다림 · 다시 하기 · 보상 번호의 상태와 때. `community.py` 는 들어옴 · 떠남 · 훑기에서 부르기만 한다. 시험
  `tests/test_community_rooms.py`.
- `src/capa_simulation/api/community_games.py` — 놀이 넷(`om` 오목 · `rp` 가위바위보 · `ho` 홀짝 · `sh` 신발 멀리 던지기)의 상태 없는 판정(시계 · 난수는 부르는 쪽이 줌)과 자리마다 보낼 칸. 시험 `tests/test_community_games.py`.
- `src/capa_simulation/api/community_store.py` — 저장 허브: 사람마다의 상자(지금 판을 메모리에 쥠) · 차례표(`turn`) · 이름 표 · S3 로 모아 올리기(사람마다 15초에
  한 번, 첫 판 · 마지막 저장 · 별명 바뀜은 다음 바퀴) · 저장소가 막혔을 때의 쉼. S3 부르기만 스레드 풀로 넘긴다. 시험 `tests/test_community_store.py` ·
  `tests/test_community_store_routes.py`(새 서버 + 가짜 S3).
- `src/capa_simulation/io/village_saves.py` — 저장 객체의 열쇠 · 꼴 · S3 부르기 한 곳(버킷 `community/` — 사람마다 `saves/<열쇠>.json`, 요일마다 앞 판
  `days/<열쇠>/<0~6>.json`, 별명 표 `names.json` — `io/s3_small` 로 받고 쓴다). 열쇠는 정규화한 loginid 에서 셈하고 파일에 loginid 는 없다. 객체 없음만
  「없음」 이고 꼴이 어긋나면 `BrokenSave` 다. 켜지는 곳은 `place()`(판정은 공용 `io/bucket_place` — 아래 「개선 카드」). 시험 `tests/test_village_saves.py`.
- `scripts/village_save_name.py` — loginid 로 저장 파일의 이름 한 줄을 찍는다(개발자가 그 사람의 파일을 되살리거나 지울 때 — `docs/objectstore_setup.md`). S3 를
  부르지 않는다. 가짜 S3 는 `scripts/s3_mock_store.py` 다.
- `frontend/src/screens/community/` — 화면. `index.tsx` 아이디 → 게임 창 · 저장 · 통로 · 다리를 쥐는 화면, `transport.ts` 손님 통로, `store.ts` 서버 저장의
  손님(열기 · 자동 저장 · 마지막 저장 · 닫힘), `storeRules.ts` 그 순수 규칙(시작할 판 고르기 · 판 번호 · 사본 꼴 · 보낼 때 — 엇갈림은 `storeFuzz.test.ts` 가 차례를
  섞어 본다), `bridge.ts` 게임 다리, `CommunityBox.tsx` 사이드바 상자, `IdForm.tsx` 아이디 폼, `ConnectionMark.tsx` 가운데 판(다른 창 · 다른 곳 · 꽉 참 · 판을
  불러오는 중 · 못 읽음 · 창이 서기 전 다시 붙는 중), `status.ts` 상태 창구, `identity.ts` 저장 열쇠 · 사람별 아이디 저장, `frameInput.ts` 게임 창 입력
  다리(F8 · 누름은 곧바로, Esc 는 게임이 쓰지 않았을 때만 한 바퀴 뒤 바깥 문서로 — 화면이 숨어 다리를 걷을 때 초점이 게임 창이면 `index.tsx` 가 뺀다), `names.ts` · `texts.ts` 이름 · 글 한 곳, `fakeSocket.ts`
  시험이 함께 쓰는 가짜 웹소켓.
- `frontend/village.html` · `frontend/village/` — 게임 문서(Vite 둘째 입구, 결과물 `/village.html` · `/assets/village-*` — 한 덩이로 묶임). 입구 `game.js` ·
  `palette.js` · `village.css` 와 나눈 모듈이고 파일마다의 책임은 첫 줄 `// Purpose:` 가 말한다. 맨 위에서 도는 코드와 부모 창 잡기는 입구에만 둔다. `rules/` 는
  순수 규칙(DOM · 캔버스 · 다리 0), `art/` 는 그림, `scenes/` 는 장면마다의 짓기와 그리기(`farm.js` 농장 · `house.js` 집 안 — 마을과 짓기 도우미는 `scenes.js`), `feats/` 는 기능 이음이다.
  농장 · 집 장면은 보는 농장 · 집의 단계에 맞춰 짓는다(`scenes.js` `placeOf` · `restage`). 기능은 `state.js` `addPart` 한 번으로 장면마다 그리기 · 쓸 거리 · 누르기 · 덧땅 · 날 넘김을 걸고(부르는
  자리와 차례는 그 파일 주석), 이웃에게 보내는 칸은 `net.js` `addPres`(없어지면 `null` 로 지움)로 더한다. 꾸미기는 공통 `feats/deco.js`(판 펴고 접기 · 창고에서 꺼내기 · 들기 취소)와
  장소 몫(집 `feats/deco_house.js` `houseOps` · 농장 `feats/deco_farm.js` — `addDeco(장면, ops)` 로 건다)으로 나뉘고, 꾸미는 동안의 끌기는 `input.js` 가 맡는다 — 누름 하나는 누를 때 정한
  갈래(집은 것 옮기기 · 화면 밀기나 놓기 · 칸 칠하기)로 뗄 때까지 간다. 게임 하루 · 시각 · 날씨는 `base.js` `nowMs`(서버 시각, 없으면 PC 시계 — 1분 안쪽으로 뒤로 가면 멈춰 기다림)가,
  출석 · 보상 · 반려동물 밥과 자라기의 날은 `today` 가 읽는다.
  - 한 곳에서만 고치는 것 — 장면 크기 · 밭 · 방 · 문 · 출구 `rules/stages.js`, 앉는 자리 · 자세 거름 `rules/pose.js`, 사람 상자 · 앉은 치수 · 얹을 자리
    `rules/look.js`, 사람 누르기 판정 `rules/hit.js`, 가구의 몸 상자 · 누르기 판정 `rules/house.js` `bodyBox` · `pickItem`(그리기와 테도 이 상자를 쓴다 — 가구 표에 더하면 그대로 듣는다) · 든 가구가 놓일 칸 `holdTile`(비친 그림과 놓기가 함께 쓴다), 저장 꼴 `rules/save.js`, 물건 그림 크기 `art/objects.js` `SIZE`, 색과 색 사다리 `palette.js`, 물건 갈래의
    동작 `draw.js` `ACT_KINDS`, 화면 자리(창 · 곁 판 · 사람 카드 `#pmenu` · 알림) `ui.js`, 1:1 대화 · 막은 목록의 규칙 `rules/dm.js`, 동전 값 · 이긴 보상 · 전적 · 출석 `rules/econ.js`, 놀이의 게이지 · 궤적 · 남은 초
    `rules/play.js`(판정은 허브 — 두 쪽이 `village_play.json` 을 함께 읽는다), 「오늘」 `base.js` `today()`.
  - ③ 의 규칙과 그림도 한 곳씩이다 — 농장 · 집 단계 0 · 1 · 2 의 크기 · 한도 `rules/stages.js`, 넓힌 밭 · 집을 앞 판이 아는 몫과 나머지로 나누고 붙이기 `rules/wide.js`(저장 `wide` 와 이웃 칸
    `fz · fx · hz · hx` 가 같은 나누기), 농장 꾸밈의 표(칸 꾸밈 · 물건) · 놓기 판정(자리 · 한도 · 길막) · 이웃 칸 `fk · fo` 와 저장 `farm.deco` 의 부호 · 두 줄 담의 모서리 `nookMask` `rules/decor.js`,
    차림의 표(자리 · 공짜와 산 것) · 탈이 덮는 것 `seenAs` `rules/look.js`, 가축(닭 · 양 · 젖소)의 표 · 마리 상한 · 자라기 · 먹이 · 거두기 · 우리 자리 · 시각과 씨앗으로 정하는 걸음 · 이웃 칸 `hd`
    `rules/herd.js`, 강아지 · 고양이의 생김새 · 옷 표 · 이름 · 이웃 칸 `pt · pa` · 자라기(다섯 밤) · 하루 한 번 밥 · 따라가기와 쉬는 자리 `rules/pet.js`, 값 `rules/econ.js` `ECON`(씨앗 · 가구 ·
    농장 물건 · 칸 꾸밈은 제 표), 사고 데려오는 자리를 여닫는 문 `rules/open.js` `OPEN` 한 줄(닫아도 저장 읽기와 이미 가진 것은 그대로). 번호가 곧 저장 · 이웃 글의 부호인 표는 끝에만 덧붙인다.
    그림은 농장 칸 꾸밈 · 농장 물건 `art/farmdeco.js`, 작물 · 흙 · 집 바깥 세 단계 `art/objects.js`, 집 안 가구 서른여섯 · 벽지 여덟 · 바닥 여덟과 벽 옆면 `art/furniture.js`(칸 위로 솟는 높이는
    `rules/house.js` `up`), 사람이 걸치는 것 `art/wear.js`, 동물 머리탈 · 전신탈 `art/suits.js`, 가축과 우리 `art/animals.js`, 강아지 · 고양이와 밥그릇 `art/pets.js` 이고, 색 사다리는 `palette.js`
    끝의 `LOOK_X` · `FUR` · `ROOM` · `FARM` · `PET` · `HERD` 다.
  - 두 곳을 함께 고치는 것 — 낮은 창에서 놀이 판을 옆으로 펴는 조건은 `village.css` 와 `feats/play.js` `LOW` 에 같이 적혀 있고, 놀이 판과 꾸미기 판을 하나만 펴는 창(`feats/play.js` `tight`)의 950 은 `village.css` 의 두 판 폭(300 · 620)과 여백이다. 낮은 창의 꾸미기 판 자리는
    `village.css` 한 곳이고, `draw.js` `measureInsets` 는 판이 선 자리를 재어 장면을 아래 · 왼쪽 어느 쪽으로 비킬지 정한다.
  - 마을은 40×36 칸이고 위 26줄(`VILLAGE.yard`)이 광장, 아래가 놀이 마당이다. 광장은 난수 차례로 심어 `buildSquare` 를 고치면 다른 물건 자리까지 바뀐다 — 더할 물건은
    `buildVillage` 에서 광장을 다 지은 뒤 놓는다.
  - ③ 의 기능 이음 — 가게와 출하 상자 `feats/shop.js`: 갈래 다섯(씨앗 · 집 가구 · 농장 꾸밈 · 꾸밈 · 넓히기)을 제 손으로 세우고 다른 기능은 `addShelf` 로 더한다(목장이 「동물」). 사는 것은 모두
    `buy` 를 지나 곧바로 적히고 값이 `TWICE_AT`(200원)부터는 두 번 눌러 산다. 넓히기는 농장 · 집을 한 단계씩 팔고, 칸에 넓힌 땅에 못 서게 될 꾸밈 수(`stageLoss`)가 서며 산 자리에서 커진다 —
    창고로 간 꾸밈까지 한 번에 적고, 칸을 지은 뒤 단계가 바뀌었으면 사지 않는다. 출하 상자의 「모두 팔기」 는 창 아래 붙박이 띠다. 「내 모습」 `feats/wardrobe.js`: 갈래 여섯(모습 · 옷 · 모자 ·
    소품 · 탈 · 반려 — `addTab` · `addPreview` 로 더함), 안 산 것은 입어 보기만 되고 「이대로 하기」 는 바꾼 글자만 적는다. 전신탈 · 머리탈 아래 자리를 입어 보면 무엇을 벗으면 보이는지
    알리고, 이웃에게 가는 차림 칸은 `lx` 다. 농장 꾸미기 `feats/deco_farm.js`: 칸 꾸밈 붓 · 농장 물건 · 처음부터 있던 등 · 덤불 옮기기(치운 번호 `farm.deco.b`) · 이웃 칸 `fk · fo · fb` · 밟는 칸
    덧판 한 장 · 내 저장 맞추기 `settleMine`. 가축 `feats/ranch.js`: 동물이 있는 우리만 덧땅에 세우고 걸음 자리에 그림 · 거두기 · 쓰다듬기 · 먹이통의 「목장」 창 · 가게 「동물」 갈래와 출하
    줄(`addSale`) · 이웃 칸 `hd` · 처음 보는 농장의 그림은 뒤 프레임마다 두 장까지 나눠 굽는다. 강아지 · 고양이 `feats/pet.js`: 따라가기 · 동물 카드 · 쓰다듬기 · 하루 한 번 밥(`feedNow`) · 새끼가
    자라는 순간 · 이웃 칸 `pt · pa` — 쓰다듬기 · 밥 뒤의 이름 · 하트는 이름표 벌리기(`draw.js` `spreadTags`)에 들어 사람 이름표를 다 놓은 뒤 비켜 선다(`petSpread`).
    화면 자리 `ui.js` 에는 동물 카드(`UI.petCard` — 사람 카드 `#pmenu` 자리, 단추 줄은 사람 카드와 함께 `cardRow`)와 창 머리 띠(창 `#card` 의 제목은 굴려도 위에 붙박이고 닫기 단추가 그 띠
    안 — `village.css` `.card>h2`)가 더해졌다. 카메라는 아래 띠 · 펼친 꾸미기 판 · 넓은 창에서 함께 편 놀이 판이 가리는 만큼을 빼고 남은 자리 가운데에 장면을 둔다(`draw.js` `measureInsets` ·
    `camTarget`).
  - 뒤에 선 사람 · 동물의 얼굴을 가리는 키 큰 물건에는 `see` · `fade: 1`(가릴 때 비침)을, 바닥에 닿는 자리가 여럿인 물건에는 `sh` 대신 `feet` 를 단다. 부품이 그리는 동물은 그리기 목록 항목에
    `face: [발 x, 발 y, 얼굴까지 높이]` 를 달아 사람처럼 비침을 고르고(`draw.js` `hidesFace`), 집 안의 단단한 가구는 `scenes/house.js` 가 가구마다 그리기 물건 하나(`standOf`)를 기억해 같은 비침을 쓴다.
  - 새 사람의 첫 모습은 별명에서 정한다(`lookFrom`) — 모습은 이웃에게 나가므로 `saveKey` 처럼 사람에게서 나온 값으로 셈하지 않는다.
  - tsc 범위 밖이라 시험이 지킨다 — 파일 약속(팔레트 밖 색 0 · HTML 주입 0 · 직접 통신 0 · 인라인 0 · 모듈 문법 · 글 다듬기)은 `tests/test_village_game_files.py`,
    순수 규칙과 presence 최악 표본은 `test_village_rules.py` · `test_village_pose.py` · `test_village_hit.py`, 장면 · 물건 · 그리기는 `test_village_scene_table.py` ·
    `test_village_objects.py` · `test_village_frame.py` · `test_village_people_art.py`, 앉기 · 누르기 · 다시 이어짐은 `test_village_house_sit.py` ·
    `test_village_press_people.py` · `test_village_deco_pick.py`(가구 집기) · `test_village_back_on.py`, 저장은 `test_village_server_save.py`, 1:1 · 막기는 `test_village_dm.py`, 놀이는 `test_village_play.py`(셈) · `test_village_play_flow.py`(흐름) · `test_village_play_art.py`(그림), 동전 · 출석은
    `test_village_econ.py`, 공개 말과 1:1 이 글쇠 · 줄 누르기 때문에 서로에게 새지 않는 것과 받기를 꺼 둔 채 말할 때 묻는 것은 `test_village_say_keys.py`, 창은 `test_village_windows.py` 다. 벡터는 `tests/fixtures/community/` 이고, 칸을 일부러 바꾸면
    벡터도 함께 고친다.
  - ③ 의 시험 — 규칙은 `test_village_decor.py`(벡터 `village_decor.json`) · `test_village_wear.py`(`village_wear.json`) · `test_village_wide.py`(넓힌 땅의 나누기 · 붙이기와 앞 판 왕복 —
    `village_wide.json`, 얼린 앞 판 `village_rules_p1.json` · `village_rules_p2.json`) · `test_village_herd.py`(`village_herd.json`) · `test_village_pet.py`(`village_pet.json`) · `test_village_words.py`(낱말
    그물과 부호 표의 앞부분 — 표에 줄을 더하면 그 줄도 시험 목록 끝에 더한다), 저장의 새 칸 · 표끼리의 맞물림 · 가장 큰 저장은 `test_village_rules.py`, 그림은 `test_village_farmdeco.py` ·
    `test_village_furniture.py` · `test_village_wear_art.py`(지문 `village_person_art.json` — 아무것도 안 걸친 사람은 한 점도 달라지지 않는다) · `test_village_suits.py` · `test_village_animals.py`(지문
    `village_herd_art.json` · `village_herd_own.json`) · `test_village_pets.py`(지문 `village_pets_art.json`) · `test_village_art_reads.py`, 장면 · 끌기 · 시계는 `test_village_places.py` · `test_village_drag.py` ·
    `test_village_clock.py`, 기능은 `test_village_open.py`(문 · 갈래 더하기 · 두 번 누르기) · `test_village_shop.py` · `test_village_widen.py` · `test_village_wardrobe.py` · `test_village_deco_farm.py` ·
    `test_village_house_deco.py` · `test_village_ranch.py` · `test_village_herd_shop.py` · `test_village_pet_walk.py` · `test_village_pet_adopt.py` · `test_village_pet_wear.py` · `test_village_pet_card.py` ·
    `test_village_pet_grow.py` · `test_village_pet_feed.py` 다. 게임의 서로 다른 색은 600 을 넘지 않는다(`test_village_game_files.py`). 그림을 일부러 다시 그릴 때만 지문을 새로 짓는다.
  - 이웃에게 보내는 한 덩이의 게임 몫은 3,450B 이고 칸 묶음마다의 몫(기본 160 · 말 1,600 · 농장 1,050 · 집 460 · 모습 60 · 반려 120)을 `test_village_rules.py` 의 `SHARES` 가 못박는다 — 새 칸은
    제 몫 안에서만 더한다. 최악 표본은 `tests/fixtures/community/presence_budget.json`(`reach` 는 말을 덜지 않고 게임 몫 안, `cap` 은 오래된 말을 덜어 낸 뒤 허브 한도 4,096 안)이다. ③ 이 더한 칸은
    넓힌 땅 `fz · fx · hz · hx` · 농장 꾸밈 `fk · fo · fb` · 가축 `hd` · 차림 `lx` · 반려동물 `pt · pa` 이고, 허브는 바뀌지 않아 이름표 없는 손님의 얼린 칸(`LEGACY_FIELDS`)에는 들지 않는다.

계약:

- **이름** — 상자 · 탭 「커뮤니티」, 주소 `/community`, 탭 열쇠 `community`(껍데기 목록 밖 바깥 틀 전용 — `names.ts`), 게임 이름 「텃밭마을」(게임 안 글).
- **사람** — 사람 열쇠는 허브만 안다(통합인증 켜짐 = 문지기 신원, 꺼짐 = 기기 열쇠 `dev:` + 16~64자, 웹소켓 · 쓰기의 Origin 이 Host 와 같아야 함). 손님에게
  가는 것은 `{peer, by, name, sid, presence}` 뿐(이름표 손님에게는 `sid` 뒤에 `cp` — 아래 「기능 이름표」) — `peer` 세션마다 새 id, `by` 사람마다 프로세스 수명 동안 같은 무작위 id, `name` 허브가 확인한 아이디, `sid`
  세션마다 농장 번호(우편함 자리일 뿐 — 장면 열쇠는 `by`, 농장 · 집 저장은 아래 「서버 저장」 · 「저장 열쇠」): 지금 들어와 있는 세션끼리 0~15 를 나누고 세션이 끝나면 풀린다. 들어올
  때 그 사람이 앞서 받은 번호가 비었으면 그것, 아니면 가장 작은 빈 번호, 다 찼으면 -1 이고 한 세션 동안 그대로다. loginid · 실명 · 부서는 보내지 않는다.
  한 사람 한 세션(같은 사람이 다시 들어오면 앞 세션 `moved` — 다만 차례표 없는 12-14 판 탭은 그 사람의 저장을 쥔 창이 살아 있는 동안 제가 `moved` 를 받는다). 아이디는 앞뒤 공백 뺀 2~12자(한글 음절 · 영문 · 숫자 · `_` · `-`), 대소문자 무시 겹침 금지, 예약어(운영 · 관리자 · 시스템 · admin · system · 개발자 · developer)는 안에 든 것도 막고,
  그 사람 몫으로 잡아 둔다 — 서버 저장이 서면 꺼져 있어도 · 서버가 다시 떠도(다시 뜬 뒤 첫 사람이 저장을 열 때 표를 읽는다), 아니면 프로세스 수명 동안.
  게임은 남을 `by` 로만 안다 — 서버가 다시 떠 열쇠가 모두 바뀐 때(내 `by` 도 바뀜)만 15초 안의 같은 아이디로 잇는다. 1:1 대화는 끊긴 때부터, 구경하던 집의 주인은 떠난 것을 안 때(다시 이어진 때)부터 센다.
  구경하던 주인을 기다리는 그 15초 동안은 마을로 돌려보내지 않는다(`net.js` `ownerDue`). 같은 서버에서 주인이 나간 때는 5초 뒤 마을이다.
- **허브 한도** — 세션 상한 60(넘으면 `full`) · 통합인증 켜짐에서 한 사람 연결 넷(넘으면 받기 전에 닫음) · 첫 말 `join` 5초 · 들어온 뒤 말 없는 90초 1008 · 틀
  8192 바이트 넘음 1009 · `refuse` 뒤 4001 · `moved` 뒤 4002 · 폴링 세션은 15초 `sync` 없으면 끝 · `peers` 는 100ms 틱 묶음(바뀐 칸 손님은 같은 차례끼리 한 글을 함께 받음) · 전부 다시 청함은 사람마다 10초에 한 번 · `instance` 는 프로세스 시작 때 무작위.
  `nm` 칸은 무시하고 `sid` 칸은 허브 값으로 덮는다. 채팅 · 이름 · 열쇠는 로그 · 감사에 쓰지 않는다.
- **끄개** — `CAPA_COMMUNITY`(대소문자 · 앞뒤 공백 무시, 부를 때마다 읽음). 칸이 없거나 아래 둘이 아니면 모두 켬. `village` 는 마을만 켬 — 허브 이름표에서 `dm` · `play` 가 빠져(`hub_caps`) 게임이 1:1 · 놀이 단추를 숨기고, 봉투 말은 까닭
  `off` 로 답하며 서 있던 판은 걷는다(저장은 그대로). `off` 는 모두 끔 — 상자 없음 · 창구 모두 404 `off` · 새 웹소켓은
  받기 전에 닫음(HTTP 403) · 열린 웹소켓은 다음 틱 1008 · 끈 채 `/community` 는 HOME + `FL-02`. 저장만 끄는 칸은 없다.
- **기능 이름표** — 판은 번호가 아니라 아는 기능 이름으로 가른다. 손님은 `join` 에 `caps`(그 화면이 아는 기능)를 싣고, 허브는 그 손님에게만 `welcome` · `join` 답 끝에
  `caps`(허브가 아는 기능) · `build`(허브가 아는 게임 파일 이름 — `host.village_build` 가 결과물 이름표 `.vite/manifest.json` 에서 한 번 읽음, 없으면 `null`)를, Peer 에
  그 사람의 `cp` 를 붙인다. `cp` 는 presence 밖이라 `v` 를 올리지 않는다. `caps` 를 내지 않은 손님(12-14 판)에게 가는 글은 이름표 전과 바이트까지 같다
  (`tests/fixtures/community/hub_unlabeled.json`). 지금 이름은 `delta`(바뀐 칸) · `dm`(1:1) · `play`(놀이) 셋 — 기능을 지으면 허브 `community.CAPS` 와 화면 `transport.ts` `CAPS` 에 같은 이름을 더한다.
  그 기능을 모르는 화면에 건 말은 까닭 `old` 로 답한다.
- **바뀐 칸**(`delta`) — 둘 다 알면 `updated` 의 원소는 `{peer, presence}` 이고 presence 에는 그사이 바뀐 칸만(지운 칸은 `null`) 든다. `joined` 는 늘 전부다. 지운 칸
  표지는 세션마다 32개(`GONE_KEEP`)만 쥐고, 걷은 표지보다 옛 차례에는 그 사람을 전부로 낸다. 웹소켓 틱에는 제 것도 실려 통로가 거르고, 폴링 답에는 싣지 않는다. 통로가 쥔 Peer 에
  합쳐 게임에는 늘 전체를 넘긴다. 모르는 사람의 바뀐 칸이 오면 전부를 다시 청한다(웹소켓 `{t:'x', k:'full'}` · 폴링 `since` 0). 떠남 기록(60초)이 걷힌 뒤의 전부에는
  `whole: true` 가 붙고 통로는 거기 없는 사람을 떠난 것으로 걷는다. 이름표 없는 손님에게는 얼린 칸 열셋(`LEGACY_FIELDS`)만 전부 싣는다 — 새 presence 칸을 그 목록에 더하지 않는다.
- **봉투**(한 사람에게 가는 말 — 꼴 · 크기 · 통 · 까닭 코드의 정본은 `api/community_relay.py` 머리 글) — 손님 → 허브 `{t:'x', i, k, to?, b?}`, 허브 → 손님 `in` 목록(웹소켓은 틱 묶음 끝 칸, 폴링은 `sync` 답 끝 칸 — 실을 것이 없으면 칸이 없다).
  - 막힘과 받지 않음은 어디서나 `closed` 하나다 — 막힌 사람이 막혔음을 알 길을 만들지 않는다.
  - 막은 목록과 받지 않기는 저장이 게임 몫이고 허브는 사람 열쇠로 쥔다. `join` 의 `blk` · `off` 는 차례표를 본 뒤 읽는다 — `blk` 는 더하기만 하니 풀기는 늘 `x blk` 로 보낸다. 첫 `join` 은 게임 창이 서기 전이라 실리지 않아, 게임이 서면 `x set` · `x blk` 로 맞춘다.
  - 사람을 골라 막는 말은 `to` 와 아이디를 함께 싣는다. 아이디만 온 막기는 저장한 목록을 다시 맞추는 말이라, 그 아이디를 새로 가진 남을 막지 않는다.
  - 1:1 글은 로그 · 셈 · 저장 · 콘솔 어디에도 쓰지 않는다. 아직 못 준 것만 세션마다 32개 · 30초까지 메모리에 든다(폴링 손님 몫).
- **놀이**(말 꼴 · 때 · 까닭의 정본은 `api/community_rooms.py`, 판 칸은 `api/community_games.py` 머리 글) — 판정과 숨긴 값은 허브 한 곳이고, 화면은 허브가 준 장(`room` — 사건이 아니라 매번 판 전체)을 그리고 낸 수만 보낸다.
  - 화면은 같은 `tb` 면 `n` 이 큰 장만, 다른 `tb` 면 안 끝난 장일 때만 갈아탄다. 폴링 답이 사라지면 그 장은 다시 오지 않으므로 이어질 때마다 `look` 으로 지금 판을 묻는다.
  - 허브는 보상을 줄 판인지(`rw` 번호)만 정하고 액수 · 하루 합은 게임(`rules/econ.js`)이 정한다. 같은 번호는 한 번만 받는다 — 번호를 저장의 `win.ids` 에 적어 다른 PC 에서 이어도 같다.
  - 누가 놀고 있나는 presence 에 없다. 탭이 한 번이라도 숨은 뒤부터 `aw` 칸을 싣고, 1 인 사람을 청하면 `away` 다.
- **1:1 화면**(`feats/dm.js`) — 다리 · 허브가 모두 `dm` 을 알 때만 보인다. 대화는 메모리에만(여덟 · 대화마다 40줄 · 떠난 뒤 10분) 있고 게시판 「최근 이야기」 에도 넣지 않는다. 6초 안에 받음 확인이 없으면 「전해졌는지 몰라요」 이고 늦은 확인이 오면 고친다. 막은 사람의 공개 말은 게임이
  거른다 — 1:1 이 꺼진 허브에서도 거른다. 1:1 이 켜진 동안 공개 말 칸의 안내 글은 늘 「모두에게 말하기」 다.
  - 게임 화면의 Enter — 펴 둔 놀이 판 → 펴 둔 대화 쪽 → 안 읽은 1:1 가운데 가장 최근에 온 것(`openUnread` — 막은 사람의 것은 치지 않는다) → 공개 말 칸 차례로 간다. 빈 공개 말 칸의 Enter 는 안 읽은 1:1 이 먼저이고, 없으면 펴 둔 놀이 판 · 대화 쪽이다(펴 둔 상대의 말은 오자마자 읽은 것이 된다).
  - 글이 든 공개 말 칸의 Enter 는 거기서 끝난다 — 모두에게 보내고 초점도 그 칸에 남아, 이어 친 공개 말이 1:1 로 가지 않는다.
  - 그 글을 쓰기 시작하기 앞에 와서 아직 답하지 않은 1:1 이 있으면(펴 둔 대화 · 놀이 판 상대의 말도), 보내기 앞에 「누구에게 말할까요?」 를 한 번 묻는다(`whomFirst`). 단추는 「<그 사람>에게만」(가장 최근에 온 사람) · 「모두에게」 이고 첫 초점은 창의 닫기다 — 창이 뜬 줄 모르고 이어 친 Space · Enter 는 창만 닫고 글은 공개 칸에 남는다. 「<그 사람>에게만」 은 글을 그 대화 칸으로 옮기기만 하고(쓰다 만 1:1 글 뒤에 이음), 「모두에게」 는 보낸다. 「모두에게」 는 그때까지 온 말에만 걸려, 같은 사람이든 남이든 새 1:1 이 오면 다음 공개 말에 다시 묻는다. 그 사람에게 1:1 로 답하면 걷힌다. Esc · 닫기는 아무것도 보내지 않고 글을 칸에 둔다. 글을 쓰는 중에 온 1:1 · 떠난 사람 · 막은 사람 · 1:1 이 꺼진 허브 · 한글 조합을 끝내는 Enter 에는 묻지 않고, 창을 연 Enter 의 되풀이는 창의 단추를 누르지 않는다. 옮겨 이은 글이 80자를 넘으면 앞만 보내고 나머지는 칸에 남는다.
  - 1:1 칸 둘은 그 칸을 연 Enter 를 누르고 있어 되풀이되는 것을 보내지 않는다(`heldEnter`). 친 글이 있으면 되풀이로 온 Enter 에도 보낸다 — 한글 조합을 끝낸 Enter 가 되풀이로 올 수 있다.
  - 대화창은 「1:1」 줄만 눌리고(그 대화를 연다) 나머지 줄은 게임 화면으로 지나간다.
  - 내 「1:1 받기」 가 꺼져 있으면 말 걸기와 보내기가 먼저 켤지 묻는다 — 켠 것(`set`)이 글(`dm`)보다 먼저 나가야 답이 막히지 않는다.
- **놀이 화면**(`feats/play.js`) — 허브가 `play` 를 알고 그 사람 화면도 알 때만 카드에 「같이 놀기」 가 선다.
  - 글쇠 — 숫자는 내 차례에만, Space · E 는 두는 동안 상대 차례에도 놀이가 먹는다(먼저 누른 Space 가 가게를 열거나 걸상에서 일으키지 않게). 오목의 방향키 · Enter 는 초점이 판 안일 때만이다. Esc 는 사람 카드 다음에 판을 접는다. 단추의 뜻이 바뀐 뒤 0.35초(`TAP_MS`)는 누름을 받지 않는다.
  - 이긴 쪽 · 점수 · 받은 돈은 움직임이 끝난 뒤에 글로 알린다(저장은 곧바로). 전적은 두던 장을 이 창에서 본 판만 센다.
  - 자리 — 낮은 창에서는 그림이 왼쪽이고 나머지가 오른쪽이며, 모자라면 1:1 줄만 줄인다 — 단추 · 글 · 말 칸은 굴리지 않고 보이게 한다. 판 · 청하기 카드 · 접은 단추가 있는 동안 출석 카드는 걷혔다가 돌아온다(`UI.playBusy`). 좁고 낮은 창(폭 540 미만 · 높이 600 이하)에서는 「사람들」 판을 여는 동안 접은 단추가 판 뒤에 선다.
    내 집에서 꾸미는 동안에는 폭 540 ~ 900 · 높이 600 이하에서 접은 단추가 말 칸과 한 줄에 선다. 폭 700 이하, 그리고 폭 950 이하 · 높이 720 이하에서는 놀이 판과 꾸미기 판을 하나만 편다 — 꾸미는 중에 선 판은 접은 채 알리고, 펴면 꾸미기가 닫힌다(든 가구는 제자리로).
- **서버 저장** — 통합인증이 켜지고 동기화가 `managed` 인 서버에서만 선다. 서지 않는 서버(와 꼴 밖의 loginid)는 `open` 에 `{store:false}` 로 답하고 손님은 아래 「저장 열쇠」 대로
  브라우저에 저장한다. 켜짐인데 설정이 틀리거나 버킷을 못 읽으면 `unread` 다 — 「없음」 으로 치지 않는다.
  - 창구 — `open` `{turn?}` → `{store:true, turn, same, name, rev, now}`(`same` 이 거짓이면 + `made` · `save`), `save` `{turn, rev?, made?, save?, last?}` →
    `{rev, held, now}`. 거절 코드 넷을 더 쓴다 — `reopen` 410(허브가 모르는 차례표) · `unread` 503 · `broken` 409(파일이 깨짐) · `rate_limited` 429. `save` 본문 상한 102,400
    바이트.
  - 차례표 — `open` 이 주는 `turn` 을 쥔 창 하나만 저장하고 `join` 에도 싣는다. 새로 들어오면 앞 창은 `moved` 를 받고 마지막 판(`last`)을 보낸다(허브가 2초까지 기다림). 판은 번호
    `rev` 가 클 때만 받는다. 허브는 판 안을 보지 않는다.
  - 별명 — 서버의 별명이 먼저이고 폼에서 온 아이디만 그것을 이긴다. 바꾸면 곧바로 올린다.
  - 손님 — 처음 바뀌면 1초 뒤, 이어지는 동안은 5초 사이로 보내고, 실패하면 2초에서 30초까지 늦춰 다시 보낸다. 날 넘김만으로는 보내지 않는다 — 열어만 본 PC 가 농장을 덮지
    않게. 막은 사람의 바뀐 아이디 · 열쇠를 따라 적는 것도 같은 까닭으로 손댐이 아니다(`draw.js` `markQuiet`). `open` 의 답을 못 받았으면 다음 `open` 이 답할 때까지 저장을 보내지 않고, `reopen` 이면 통로를 끊고 문부터 다시 지난다. 쥔 판이 낡았을 수 있는 동안(숨었다 다시 보임 ·
    앞뒤로 가기로 되살아남 · `reopen`)은 게임 창이 `inert` 다.
  - 표지 — 닿지 않은 판이 10초 넘게 남거나 허브가 올리지 못하는 중(`held`)이면 게임 머리 표지에 「저장 대기」 가 붙는다. 가운데 판 글은 「다른 곳에서 들어왔어요」 + 「여기서 다시
    하기」 · 「저장된 판을 불러오는 중이에요」 · 「저장된 판을 읽지 못했어요」 + 「지금 다시」.
- **통로**(`transport.ts`) — 웹소켓 먼저. 물러섬 넷(거절 · 5초 안 안 열림 · 열린 뒤 5초 안 `welcome` 없음 · 2분 안 30초를 못 간 끊김 셋 — 앞 셋은 한 번도
  `welcome` 을 받지 못한 화면만 곧바로) → 같은 마을에 HTTP 폴링(`join` `fellback: true` → 보이는 동안 1초 `sync`, 그 화면 수명 동안 머묾). 다시 붙기는 1 · 2 · 4 …
  30초 + 흔들림, `instance` 가 바뀌면 다시 `join`, 아이디 거절(`name_invalid` · `name_taken`)은 다시 붙지 않고 폼(거절 글은 입력 곁), `full` 은 늦춰 다시, 401 은
  바깥 틀 로그인 끝 길(새 글 없음). 열린 뒤 1008 은 상태 창구로 가른다 — 401 · 옮김이면 로그인 끝 길 · 404 · 켜짐 아님이면 `off` · 켜짐 · 닿지 않음이면 늦춤 다시
  붙기(말 없는 90초 닫힘도 이 길). 시작 임시 응답(재시작 중 모든 경로의 200 안내 쪽 — `X-Capa-Stage`)은 통로 · 상태 질의 모두 꺼짐이 아니라 닿지 않음으로
  읽는다. 서버 저장이 서면 새로 들어가기 앞마다 저장의 문(`store.ts` `gate` → `open`)을 지나 차례표를 받고, 이 문이 계정 확인을 겸한다. 문이 없는 서버에서
  통합인증 켜짐(기기 열쇠 없음 · 바깥 틀이 받은 계정 있음)은 웹소켓을 열 때마다 먼저 상태 창구에 쓰기 머리를 실어 계정을 본다 — 웹소켓은 계정 머리를
  싣지 못한다. 409 계정 바뀜은 바깥 틀 멈춤 판 · 401 · 옮김은 로그인 끝 길(둘 다 열지 않음), 그 밖(답 없음 포함)은 연다. 웹소켓 `ping` 20초, 창구 요청은
  10초에 끊음, 쓰기는 바깥 틀 쓰기 머리 둘(`X-Capa-Tab` · `X-Capa-Account`)만 싣는 감싸지 않은 fetch. 표지 `live` 실시간 · `slow` 느린 연결 · `retry` 다시
  붙는 중 · `moved` 다른 창에서 들어왔어요(서버 저장이면 「다른 곳에서 들어왔어요」) · `full` 마을이 꽉 찼어요 · `off`. `features()` 는 이 화면과 허브가 둘 다 아는 기능만
  참인 `{delta, dm, play}` 와 `build` 이고, 이어질 때마다 새로 정한다(옛 허브면 모두 거짓 · `null`). 다시 이어질 때는 사람들을 먼저, 이어짐을 나중에 알린다 — 게임이 앉던 자리에
  이웃이 앉았으면 일어선 상태로 보낸다. 봉투는 웹소켓이면 곧바로, 폴링이면 다음 `sync` 의 `out` 으로 보낸다 — 허브가 받은 가장 큰 `i` 이하를 버리므로 차례를 바꾸지 않고, 1:1 은 허브의 통이 받는 빠르기만큼만 싣는다(두 쪽 값은 `tests/test_community_relay.py` 가
  견준다). `sync` 가 실패하면 같은 `i` 로 다시 싣고 30초가 지나면 버린다. `i` 는 벽시계 바탕에서 늘기만 하고, 받는 쪽은 `(from.by, i)` 최근 200개로 겹침을 거른다. 통로가 스스로 짓는 받음 확인은 둘 — 크기를 넘은 `big`, 한 번도 나가지 못하고 걷힌 `lost`(멈춤 · 30초). 보냈지만
  답을 잃은 것은 닿았는지 모르므로 아무 확인도 내지 않는다.
- **숨김** — 화면이 숨으면(`<Activity hidden>`) 저장이 마지막 판을 보낸 뒤 leave 하고 게임에 숨김을 알린다. 다시 보이면 저장을 먼저 연 뒤 그 아이디로 조용히 다시
  들어간다(다른 창에 옮겨 갔거나 · 꺼졌거나 · 아이디가 거절된 뒤는 아니다). 앞뒤로 가기로 되살아난 문서도 같다.
- **저장 열쇠** — `saveKey` = `/me` 신원(켜짐) 또는 기기 열쇠(꺼짐)의 SHA-256 앞 16자(보안 맥락 밖이면 64비트 FNV-1a — 다만 새 화면은 https 전제다. http 면
  바깥 틀이 먼저 `crypto.randomUUID` 에서 멈춰 새 화면 전체가 빈다) — 허브 id 와 무관해 재시작 · 배포를 넘어 농장 · 아이디가 남는다. 아이디
  `tbm.name.v1:<saveKey>` · 게임 저장 `tbm.save.v2:<saveKey>`(브라우저 사람별 — 공용 PC 에서 앞사람 아이디가 뜨지 않게). 처음 열 때 v2 가 없거나
  못 읽으면 12-14 판의 `tbm.save.v1:<saveKey>` 를 읽어 한 번 옮기고, v1 은 쓰지도 지우지도 않는다. 판은 `{v:2, rev, gen, look, wear, own, coins, seeds, crops, inv, tiles,
  house{z, w, f, items}, farm{z, day, t, deco}, blk, off, win, gs, att, wide, herd, pet}` 이고(`blk` 막은 아이디 쉰 · `off` 받지 않기 · `win` 그날 받은 이긴 보상과 번호 서른 · `gs` 놀이마다 이김 · 짐 · 비김 · `att` 출석 ·
  `wide` 넓힌 땅의 나머지 `{farm{day, t}, house{w, f, items}}` · `herd` 가축 `{day, feed, list, goods}` · `pet` 반려동물 `{k, out, hi, a}` — 하나는 `{n 이름, f 생김새, w 입은 것, b 데려온 날, g 다 자람, m 마지막 밥 날}`.
  셋은 있을 때만 싣고 꼴이 깨지면 그 칸만 없다. 옛 자리 `farm.t` 는 늘 84칸이고 `house` 에는 앞 판이 아는 벽지 · 바닥 · 가구만 두어 앞 판이 그대로 읽는다 — 게임 안에서는 한 밭 · 한 집이고
  쓸 때 나누고(`rules/wide.js` `splitSave`) 읽을 때 붙인다(`joinSave`). 나누지 않고 적힌 넓힌 밭과 단계 값이 깨진 밭은 칸 수가 말하는 단계로 나눠 읽고(`mendField`), 자리나 방향이 깨진 아는 가구는
  창고로 보낸다. `wide` 바로 아래의 모르는 칸은 지키지만 그 안의 `farm` · `house` 에 더한 칸은 남지 않는다 — 뒤 판은 `wide` 의 새 칸으로 둔다), 모르는 맨 위 칸과 모르는 가구는 버리지 않는다(뒤 판 탭이 쓴 것을 앞 판 탭이 지우지 않게 — 놓인 모르는 가구는
  창고로 센다). 막은 사람의 열쇠 `blkBy` 도 그렇게 다닌다 — `rules/save.js` `KNOWN` 에 넣지 않고 `feats/dm.js` 가 읽으며, 서버가 다시 떴으면 버리고 아이디로 맞춘다. 하루에 한 번 · 하루 몇 원을 재는 곳은 모두 `today()`(한국 0시 — 다리 `now()`, 없으면 PC 시계)를 본다 —
  게임 하루 `dayNow()` 와 다르다. 64KB(UTF-16 글자 × 2)를 넘으면 쓰지 않고 한 번 알린다. 서버 저장이 선 곳에서는 이 열쇠들을 옮길 때 읽기만 하고, 닿기 전의 판은 사본 `tbm.box.v1:<loginid 지문>`
  하나에 둔다 — 사본이 있는 사람은 `{store:false}` 여도 브라우저 저장으로 돌아가지 않고 기다린다. 브라우저 저장에서 같은 사람의 창 둘은 한 열쇠를
  함께 쓴다 — 저장에 칸 `gen`(쓸 때마다 +1 — 쥔 gen 이 0, 곧 처음이거나 gen 없는 판을 읽었으면 시계 ms 에서 센다)을 두고, 다리 `status()` 가 `moved` 인 창은 쓰지
  않으며(2초 · 숨음 · pagehide 모두), 쓰기 전에 저장된 `gen` 이 마지막으로 읽거나 쓴 것보다 크면 덮지 않고 다시 읽어 「다른 창에서 바뀐 것을 불러왔어요」 를 알린다.
  `storage` 사건 · 다시 보일 때는 손대지 않은 동안(밀린 창은 손댄 채여도, 알림 없이) 더 새 판을 불러온다. `gen` 이 없거나 틀린 판은
  0 으로 쳐서 불러오지 않는다.
- **다리**(`bridge.ts`) — 같은 출처 iframe(sandbox 없음). 화면이 창을 띄우기 전에 부모 `window.capaVillage` 를 세우고 탭을 닫으면 걷는다. 게임은 부팅 때
  `window.parent.capaVillage` 를 한 번 쥔다(없으면 「커뮤니티 화면에서 열어 주세요」 한 줄만). 꼴 — `me()` `{peer, by, name, sid, saveKey}` ·
  `room.presence(patch)`(던지지 않음) · `room.onPeers(cb({joined, updated, left}))`(원소 = Peer + `isMe: false`) · `room.onConnection(cb(connected))`(다시 붙으면
  참 — 게임은 presence 전부를 다시 보냄) · `room.send(k, to, body)`(봉투 번호 `i`, 이어지지 않았으면 `null`) · `room.onMessage(cb(items))`(듣는 쪽이 없는 동안 온 것은 32개 · 30초까지 담았다가 처음 듣는 쪽 하나에 준다) · `room.prefs({blk, off})`(다음 `join` 부터 실림 — 바뀔
  때마다 새로 건넨다) · `onHidden(cb(hidden))`(숨으면 rAF · 타이머 멈춤) · `activity()`(게임 안 입력 — 바깥 틀 로그인 늘리기가 사람 입력으로 셈) ·
  `rename()`(아이디 바꾸기 폼) · `status()`(표지 값 — 브라우저 저장에서 게임은 `moved` 면 저장을 쓰지 않는다) · `features()`(위 「통로」) · `now()`(서버 시각 UTC 밀리초 — 받은 적이 없거나
  브라우저 저장 서버면 `null`) · `store()`(서버 저장 — 브라우저 저장 서버면 `null`, 게임은 부팅 때 한 번 읽음). 듣는 쪽 오류는 삼킨다.
  `store()` 의 칸 — `read()` 지금 판 · `write(판, 손댐)`(닫혔으면 거짓 — 게임은 손댄 표시를 남김) · `state()` `ok` · `wait` · `closed` · `first()`(이 브라우저에서 처음 계정의
  판으로 시작했나, 한 번만 참 — 옛 판이 남아 있으면 게임이 한 줄 알림) · `onLoad(cb)`(다른 곳의 판이 옴) · `onLast(cb)`(떠나기 앞 — 바뀐 것이 있으면 그 자리에서 `write`).
  게임은 새 판을 알아본다 — 다리에 `features` 나 `room.send` 가 없거나(첫째 배포의 바깥 틀) `build` 가 제 파일 이름과 다르면 「판이 바뀌었어요 — 브라우저를 새로 고쳐 주세요」 를 한 번 알린다(저절로 새로 고치지 않는다).
- **게임 문서 지킴** — 남이 보낸 글은 캔버스 `fillText` · `textContent` 로만 그린다(innerHTML 에 바깥 값 0). 색은 `frontend/village/palette.js` 한 곳에 이름으로
  (색 토큰 규칙 밖 — 결정 기록). 결과물 검사(`scripts/check_frontend_release.py`)는 맨 위의 모든 입구 문서(`index.html` 과 곁의 `*.html`)를 같은 그물로 본다.
- **알고 둔 한계**(저장 · 판 섞임 · 1:1 · 놀이 · 꾸미기 · 넓히기 · 동물 — 그 밖은 `docs/TODO.md` 2장 커뮤니티 줄)
  - 막기 — 서버가 다시 뜨거나 막은 목록을 쥔 세션 없는 사람이 500명을 넘어 걷히면 아이디로만 다시 맞춘다. 그사이 막힌 사람이 아이디를 바꿨으면 풀린다(다시 막으면 된다). 열어만 둔 화면이 본 바뀐 아이디는 다른 PC 의 저장이 먼저 올라가면 남지 않는다. 화면을 다시 연 직후 목록을 맞추는
    동안(쉰 개면 약 45초) 막은 사람의 1:1 은 내게 안 보이지만 그 사람에게는 닿은 것으로 보인다. 끄개 `village` 면 푸는 단추도 숨는다.
  - 1:1 — 웹소켓이 닫히는 순간에 보낸 것은 받음 확인이 오지 않는다. 폴링 답이 길에서 사라지면 그 답에 실린 1:1 과 청하기는 다시 오지 않는다(보낸 쪽은 받음 확인을 이미 받았다). 느린 연결에서 오래 잇달아 쓰면 늦게 닿고, 30초 넘게 밀린 줄은 「보내지 못했어요」 가 된다.
    공개 말 칸에 글을 치는 중에 1:1 이 오면 그 글은 묻지 않고 모두에게 간다(이미 쓰기 시작한 공개 말로 본다 — 칸의 안내 글과 새 1:1 줄만 알려 준다). 쓰다 만 공개 글을 지우지 않고 통째로 덮어 친 답도 같다. 두 사람이 잇달아 말을 걸면 묻는 창은 가장 최근 사람만 이름으로 낸다. 1:1 을 읽지 않고 공개로만 말하면 새 1:1 마다 한 번씩 묻는다. 거꾸로 안 읽은 1:1 이 있을 때 게임 화면에서 Enter 로 시작한 공개 말은 그 사람에게만 간다 — 공개로 돌아가려면 「닫기」 를 누르거나 공개 말 칸을 누른다.
    「1:1」 줄을 누르려는 찰나 새 줄이 와 밀리면 다른 사람의 대화가 열린다. 남아 있는 「1:1」 줄 밑에 선 이웃은 그 줄이 누름을 받는다. 받기 · 막기를 10초 안에 열 번 넘게 바꾼 직후에는 켠 것이 1초 남짓 늦게 닿아 그사이 온 답이 막힐 수 있다.
  - 놀이 — 판과 보상 횟수는 서버 메모리에만 있어 서버가 다시 뜨면 새로 센다. 한 판에서 끊긴 시간을 더해 30초를 넘기면 진다. 폴링 손님에게 보이는 남은 시간은 많아야 2초쯤 넉넉하다(허브 여유 3초 안). 신발의 각도 · 힘은 손님 값이라 서버가 확인하지 못한다. 서버 저장이 없는 서버에서는 하루 200원과
    출석의 「오늘」 을 브라우저마다 · PC 시계로 센다. 좁고 짧은 게임 창(360×640)의 오목 칸은 18px 라 고른 뒤 「여기 두기」 로 확인한다. 화면 읽기 프로그램은 오목에서 상대가 둔 자리를 읽어 주지 않는다(차례만).
    폴링 손님이 나간다는 말 없이 사라지면 떠난 때를 허브가 알아챈 때로 적는다 — 마을이 빈 채 오래 지난 뒤 그 판의 상대가 혼자 먼저 들어오면 옛 판의 끝 장이 한 번 뜰 수 있다(웹소켓이 끊겼거나 나가기를 누른 판은 끊긴 때부터 세어 뜨지 않는다).
  - 출석 카드가 떠 있는 동안 그 밑에 선 이웃은 눌리지 않는다 — 카드를 닫거나 찍으면 눌린다.
  - 꾸미기 — 둘을 하나만 펴는 창보다 큰 창에서 놀이 판과 꾸미기 판을 함께 펴면 놀이 판이 방 일부를 가린다(놀이를 접으면 다 보인다). 폭 540 미만의 낮은 창과 높이 290 안팎의 창에서는 문 앞에 선 채로는 벽 쪽 가구가 안 보인다 — 벽 앞에 서면 보이고, 손가락은 꾸미기를 끄고 걸어간 뒤 다시 켠다.
  - 손가락 — 톡 쳐서 든 가구를 다시 눌러 끌면 끈 자리가 아니라 누른 자리에 놓인다(들지 않은 것을 곧바로 끌거나, 놓을 자리를 톡 치면 된다). 전화에서는 사람 카드의 「막기」 가 누른 자리 곁에 설 수 있다 — 잘못 막았으면 「사람들」 맨 아래에서 푼다.
  - 서버 저장 — pod 가 둘이면 저장이 서로 덮는다(한 프로세스 전제). CI/CD 때 옛 서버와 새 서버가 겹쳐 떠 있는지는 아직 재지 않았다 — 겹치면 옛 서버의 늦은 올리기가 그사이 한 몫을 덮을 수 있다. 떠난 사람의 파일과 별명을 저절로 지우지 않는다. loginid 를 새 사람에게 다시 주면 앞사람의 농장과 별명을 물려받는다.
    파일이 깨진 사람은 개발자가 고칠 때까지 들어가지 못한다. 동기화를 `local` 로 내리면 이미 옮긴 사람은 불러오는 중에 머문다(끄개를 함께 내린다). 파일 이름은 가리개라 loginid
    목록이 있으면 맞춰 볼 수 있다. 셈이 화면에 있어 제 동전을 개발 도구로 고치는 것은 막지 못한다.
  - 저장의 틈 — 끊긴 채 놀고 다른 PC 에서 이어 하면 나중에 이어 한 쪽이 남는다. 잠들었다 깬 PC 에서 첫 1~2초에 손댄 것, 숨겼다 곧바로 돌아온 창이 다음 저장을 보내기 전 몇 초에
    손댄 것은 그사이 다른 PC 가 이어 하면 빠질 수 있다. 앞 날 판만 거절하는 버킷이면 스무 번(5분) 뒤 그 날의 앞 판 한 벌을 버린다(본 판은 남음).
  - 표지 — 버킷에 올리지 못한 것은 그 사람의 다음 저장 답으로 알게 되어, 그 뒤 아무것도 하지 않으면 「저장 대기」 가 바로 서지 않는다. 폭 400 안팎에서는 긴 표지가 머리 띠를 한 줄 늘린다.
  - 되돌림 — 앞 판으로 되돌리면 옛 게임은 옮길 때의 v1 을 읽어 그 뒤 진척이 안 보이고, 다시 올리면 돌아온다. 옛 판 탭이 v1 에 쓴 진척은 새 판에 보이지 않는다.
    되돌리기 앞부터 열려 있던 커뮤니티 탭은 「다시 붙는 중」 에 머문다 — 새로 고치면 앞 판 마을이 뜬다(앞 서버에 여는 창구가 없어 기다리는 것, 저장된 농장은 그대로).
  - 새로 고치지 않은 옛 탭 — 서버가 다시 뜬 직후에는 꺼져 있는 사람의 별명을 잡을 수 있다(주인에게는 아이디 폼이 서고, 농장은 섞이지 않는다). 놀이 마당에 있는 사람을 옛 장면 맨 아래 끝에 그리고, 받는 양은 바뀐 칸 전의 크기다. 옛 바깥 틀 안에 새 게임이 뜨면 앉은 이웃이 선 모습으로 보이고 그 자리에
    앉으면 다툰다.
  - ③(수는 합성 · 같은 PC · 샘플 관측) — 장면에 처음 들어가는 프레임이 ② 보다 길다: 집 보통 판 5.2 ~ 5.7ms(② 2.5 ~ 3.0) · 꾸밈 가득한 2단계 집 10.7 ~ 11.7ms(② 3.1 ~ 3.3) · 꾸밈 · 가축 가득한
    2단계 농장 26.8 ~ 28.9ms(② 는 0단계라 같은 조건이 아님 — 12.9 ~ 13.7). 이웃이 꾸밈을 가득 놓은 농장에 처음 들어가면 꾸밈 그림 · 덧판 굽기에 35ms 남짓이 더 든다. 문을 모두 닫아도 같고(가진 것은
    그대로 그림), 다시 들어갈 때는 굽지 않는다. 0단계 농장 아래 두 줄에 놓은 꾸밈은 나무에 가린다. 나무 · 바위 · 집 · 출하 상자 · 울타리 · 연못은 옮기지 못한다(처음부터 있던 것 가운데 옮기는
    것은 집 안 가구와 농장의 등 · 덤불이다). 반려동물 이름은 아이디와 같은 글자 규칙 · 사칭 낱말만 거른다 — 욕설 목록은 없다(아이디도 같다). 밥은 동물이 멈춰 선 때만 그린다 — 따라오는 중에
    주거나 받으면 그릇 · 하트 없이 준 것으로만 남는다. 옷장 「반려」 에서 준 밥과 「다 자라게」 의 반짝임은 창 뒤에 선다. 첫 안내를 보고 아무것도 하지 않고 닫으면(저장이 한 번도 안 나감) 다음에
    열 때 또 뜬다. 주인이 곧바로 아래로 걸으면 뒤따르는 동물의 얼굴 위에 주인 이름표가 선다. 폭 400 안팎 · 높이 388 안팎의 창에서는 알림(2.8초)이 창 머리 띠를 덮는다 — 「내 모습」 은 이름 오른쪽 끝, 가게에서 잇달아
    사면 「가게」 · 가진 돈 · 「닫기」 까지.

## 개선 카드

새 화면에만 있는 화면이다(지금 앱 짝 없음 — 지금 앱은 0줄). 사이드바 「생산 지원」 상자(머리 화면 없음) 안에 「개선 지도」 · 「카드 목록」 · 「개선 보고」 가 선다. 저장 꼴 · 판 · 겹침 ·
탐침의 정본은 `io/improve_store.py` 머리 글, 판정 차례 · 칸 · 거절 글은 `api/improve_gate.py`, 쓰기 창구는 `api/improve_view.py`, 보기 · 엑셀은 `api/improve_views.py`,
범위 · 그날 상태는 `services/improve_range.py` 머리 글이고, 이 절은 파일 책임과 저장 · 창구 · 화면이 함께 지키는 계약을 적는다 — 바꾸면 세 쪽과 그 시험을 같은 변경에서 고친다.
답 JSON 꼴은 `frontend/src/improve/types.ts` 한 곳이고 `tests/improve_shapes.py` 가 서버 답의 열쇠 집합과 맞댄다.

- `src/capa_simulation/io/bucket_place.py` — 운영 버킷 작은 저장 자리 판정 공용(텃밭마을 · 개선 카드): `ready`(통합인증 켜짐 + `managed` + 키) · `unset`(켜짐인데 설정이
  어긋남) · `off` 와 능력 파일의 `conditional_put_if_none_match_star` 를 함께 준다. 능력 파일을 읽는 곳이 `io/object_storage.load_settings` 하나라, 개선 모듈은
  `io.object_storage` 를 들이지 않고 이것만 부른다. S3 를 부르지 않는다. 시험 `tests/test_bucket_place.py`.
- `src/capa_simulation/io/improve_store.py` — 저장 바닥 한 곳: 키 함수(정수 · 무작위 16진만 — JSON 안의 글은 키가 되지 못하고 LIST 는 부르지 않는다) · 꼴 검사(쓸 때와
  읽을 때 같음) · 카드 판 넣기만 쓰기 · 요약 · 카드 잠금 · 번호 잡기 · 사진 칸 · 숨김 · 되살림 · 영구 지우기(미리 보기와 같은 키 함수 `purge_keys`) · 분류 판과 씨앗 첫 판 ·
  다시 짓기 · 탐침 · 물러남. 끄개 `switch` · 「배포 확인」 낱말 `status_word` · 메모리 값(`memory_card_count` · `probe_result` — S3 0)도 여기다. 주인 · 등급 · 날짜
  견줌 · 감사 · 알림은 하지 않고 값과 예외만 돌려준다. 시험 `tests/test_improve_store.py`(메모리 저장소) · `tests/test_improve_store_s3.py`(가짜 S3 — 412 · 조건 머리를 무시하는
  저장소 · 답 끊김 · 코드 없는 404 · 영구 지우기의 DELETE 가 모두 그 번호 아래 · 객체마다 상한 · 마감).
- `src/capa_simulation/io/improve_jpeg.py` — 사진 서버 검사(표준 라이브러리만): JPEG 머리 · 구획 구조 · 바이트 · 긴 변을 보고 HEIC · DRM 꼴 · 깨진 것을 거절하며, 메타 마커
  APP1 ~ APP15 · COM 을 걷는다(위치 정보가 저장소에 남지 않는다). 시험 `tests/test_improve_jpeg.py`.
- `src/capa_simulation/io/improve_cleanup.py` — 하루 정리: 숨긴 카드 · 뺀 사진의 나이를 저장소 시계(판 HEAD 의 `Last-Modified` · `Date`)로 재어 `AGE_DAYS`(31) 이상이면
  지운다. 판단은 카드 판에서만 하고 회차 예산(`ROUND_HEAD_BUDGET` · `ROUND_DELETE_LIMIT`) 안에서 멈춘 번호부터 잇는다. `DELETE_ENABLED`(참)가 거짓이면 셈만이다
  (DELETE 0 · 카드 판 쓰기 0 — 낡은 요약 줄 고침만 쓴다 — 시험이 `delete=False` 로 그 갈래를 본다). 마지막 셈 `last_tally` 는 Admin 「개선 정리」 줄이다. 시험 `tests/test_improve_cleanup.py` ·
  `tests/test_improve_worker.py`(일꾼 갈래).
- `src/capa_simulation/services/improve_range.py` — 범위 · 그날 상태 · 날짜 검사의 한 곳(`default_range` · `state_on` · `period` · `in_range` · `check_dates` …). 전 · 후 날짜를
  견주는 곳은 이 모듈 밖에 두지 않는다(`tests/test_improve_dates_net.py` 가 AST 로 붙든다). 시험 `tests/test_improve_range.py`.
- `src/capa_simulation/services/improve_around.py` — 그때 이름(점을 품은 영역 · 베이 · 가까운 Main 설비 · 가장 가까운 기둥)과 「도면 밖」 판정(캔버스 줄임 · 층 꺼짐). 시험
  `tests/test_improve_around.py`.
- `src/capa_simulation/services/improve_tally.py` — 범위에 든 카드의 수(개선 · 층별 · 분류별 · 칸 · 구역). 시험 `tests/test_improve_tally.py`.
- `src/capa_simulation/services/improve_xlsx.py` — 카드 목록 · 개선 보고 엑셀(사진 없이 글만 — `io/xlsx_small` 위). 수식 꼴 글은 글자 칸으로만, 칸 글은 32,767자 안. 시험
  `tests/test_improve_xlsx.py`.
- `src/capa_simulation/services/improve_report.py` — 개선 보고 덩이(수 · 카드 줄 · 층 작은 그림 재료 · 메일 글)의 순수 셈. 보고 화면은 아직 없다. 시험 `tests/test_improve_report.py`.
- `src/capa_simulation/api/improve_gate.py` — 두 창구 모듈이 함께 쓰는 판정 차례(`write_refusal` · `read_refusal` · `closed`) · 단추 판정 `can` · S3 칸 · 본문 흘려
  읽기 · 봉투 · 거절 글과 알림 글(화면은 글을 짓지 않는다). 시험 `tests/test_improve_gate.py`.
- `src/capa_simulation/api/improve_plan.py` — 개선 카드가 읽는 공식 도면(층 캔버스 · 켬/끔 · 그날 영역 · 베이 · Main 설비 · 기둥). 요청의 설비 시나리오 쌍을 보지 않는다
  (`api/space_editor.open_context(official=True)`). 시험 `tests/test_improve_plan.py`.
- `src/capa_simulation/api/improve_view.py` — 쓰기 · 읽기 창구 `ROUTES`(카드 · 고치기 · 숨김 · 되살림 · 영구 지우기와 그 미리 보기 · 사진 올리기 · 빼기 · 되살림 · 사진 받기 ·
  분류 목록 · 그때 이름 미리 보기). 시험 `tests/test_improve_routes.py`(새 서버 + 가짜 S3) · 등급 그물 다섯째 갈래 `tests/test_grade_ui_react.py`.
- `src/capa_simulation/api/improve_views.py` — 보기 `ROUTES`(개선 지도 FAB · 층, 카드 목록, 3D 핀, 개선 보고 — 층 고르기 판 `floor_list` 는 개선 지도와 같은 셈, 엑셀 둘). 시험
  `tests/test_improve_views.py` · `tests/test_improve_report_view.py`.
- `config/improve_categories_seed.json` — 분류 처음 목록 씨앗(`{format, items:[{name, letter?}]}`). 분류 판이 하나도 없을 때 첫 분류 읽기에서 한 번 조건부로 첫 판이 되고,
  판이 있으면 읽지도 덮지도 않는다. 사외 저장소에 커밋되므로 사내 식별값(설비 · 공정 · 제품 이름)은 넣지 않는다.
- `src/capa_simulation/components/space_layout_editor_assets/improve_pins.js` — 도면 섬의 개선 순수 셈(배율에 따른 핀 뭉치기 · 묶음을 누르면 갈 배율 · 받은 수로 진하기 단계 ·
  밀도 칸 · 구역 상자 · 단계별 수 폭 · 가장자리 자리 · 맞춤 · 섬 data 개선 칸 다듬기 · 누름 계획 · 범례 줄). 수는 세지 않는다(서버 몫). `_EDITOR_JS` 에서 `print_fit.js` 뒤 · `editor.js` 앞에 잇는다. 시험 `tests/test_improve_pins_js.py` ·
  `tests/test_space_improve_hooks_js.py`(섬 갈고리).

함께 쓰는 모듈에 생긴 몫:

- `io/s3_small.py` — `put_object(..., if_none_match=True)` 가 `If-None-Match: *` 를 싣고(서명에 듦) 412 · 409 `ConditionalRequestConflict` 를 `KIND_PRECONDITION` 으로 가른다.
  기본은 싣지 않아 다른 쓰는 곳은 그대로다. 개선은 객체마다 상한 · 마감(`improve_store.deadline_for` — 요청 마감 + 크기 ÷ 0.3 MiB/s)을 넘기고 `delete_object` 에도 마감을
  넘긴다. 시험 `tests/test_s3_small_conditional.py`.
- `io/village_saves.py` — `place()` 는 `io/bucket_place` 의 판정을 옛 꼴(낱말 · 닿을 곳)로 내보낸다(동작 그대로).
- `object_sync_worker.py` — 고리 맨 끝 갈래 `_run_improve`(시작 15분 뒤 · 하루마다). 자리가 ready 이고 끄개가 켬일 때만 저장소를 부르고, 카드 사이마다 올리기에 자리를
  내준다(`_should_yield`). 실패는 로그 한 줄과 Admin 「개선 정리」 줄뿐이고 DB 실패 수 · `SY-02` 를 건드리지 않는다. 감사 `sys_improve_cleanup`. 새 스레드는 없다.
- `navigation.py` — 새 화면 전용 상자 `ReactGroupSpec` · `REACT_GROUPS`(「생산 지원」 — `after="production_progress"`) · `REACT_SPECS`(`ALL_SPECS` 밖이라 `st.navigation` 에
  들지 않고, path 는 `frontend/src/screens/<id>`). `PageSpec.has_page_conditions`(공통 줄 없이 화면 칸 조건 구역을 세움), 목록 ↔ 지도 주소 인자 상수 여섯
  (`IMPROVE_FLOOR_PARAM` · `IMPROVE_CARD_PARAM` · `IMPROVE_FROM_PARAM` · `IMPROVE_TO_PARAM` · `IMPROVE_CATS_PARAM` · 지도 가장자리 → 목록 번호 찾기 `IMPROVE_FIND_PARAM` —
  `screen_links.LINK_PARAMS` 가 가리킨다). 두 화면은 「구현 중」 이 아니다(모두에게 열림).
- `scripts/export_shell_manifest.py` · `api/shell_manifest.py` — 생성물 `screens` 에 `REACT_SPECS` 를, 새 칸 `react_groups`(판정 이름 `gate` `improve`)에 상자를 싣는다. 서버가
  요청마다 판정(`gate_open` — 끄개 off, 또는 운영 서버에서 자리 off 면 닫음) · 구현 중 화면 빼기 · 자리(`after` — 이 요청에 보이는 상자로 풂)를 하고, 그 화면 Guide 는 요청 때
  `guides/<화면 id>.md` 가 있는지 본다. `groups` · `menu_items` 와 지금 앱 메뉴 대등 시험은 그대로다.
- `api/app.py`(경로 표에 두 `ROUTES`) · `api/space_editor.py`(`open_context` 의 `official` — 기본값이면 지금 그대로) · `auth/grades.py`(`ACTIONS` 세 줄) ·
  `audit/events.py`(사건 다섯) · `alerts.py`(`IM-01` ~ `IM-11` — `IM-11` 만 상태 알림 「개선 카드 저장소 없음」) · `deploy_check.py`(칸 `개선` — `CELL_KEYS` 맨 끝) ·
  `api/start_check_view.py`(`improve_lines` — 「서버 시작 점검」 개선 줄 둘).
- `components/space_layout_editor_assets/editor.js` · `editor.html` · `editor.css` — 갈고리는 모두 섬 data 에 `improve` 칸이 있을 때만 선다(`IMPROVE`, 클래스 머리 `sle-imp` — `sle-pin`
  은 기준일 고정 뜻). 보기 종류마다 한 겹(핀 · 숫자 원 + 가장자리 표지 / 밀도 칸 칠 / 구역 칠 — 칠은 누름 없음)이고 점선 핀은 세 갈래 모두다. 지금 앱 · Space 현황은 그 칸이 없어 그대로다(`tests/test_web_space_editor.py` 손대지 않고 통과).

프런트:

- `frontend/src/improve/` — 두 화면이 함께 쓰는 바닥. `types.ts` 답 꼴, `api.ts` 창구 부르기(사진 받기는 동시 `PHOTO_PARALLEL` · 503 한 번 다시 · 올리기는
  octet-stream + `X-Capa-Split`), `query.ts` 질의 낱말 · 기본 범위 · 날짜 칸 끝, `link.ts` 목록 → 지도 주소(지도가 읽은 뒤 주소에서 걷는다), `Conditions.tsx` 사이드바 「분류」 ·
  「상태」 칸, `storeState.ts` 저장 상태 → 「데이터 Error」 표지 · 쓰기 잠김 까닭(두 화면이 같은 셈), `CardWindow.tsx` 카드 창 한 부품(보기 · 넣기 · 고치기 · 단추는 서버
  `card.can` 만 — 그릇은 부르는 쪽) · `photos.tsx` 사진 칸 · `cardText.ts` 글 · 날짜 판정 · `cardWindow.css`, `photoPrep.ts` 사진 준비(머리로 꼴을 가려 HEIC 거절 → 화면용 ·
  미리보기 두 벌 JPEG 을 한 본문으로 — 원본과 위치 정보는 서버에 오지 않는다). 서버 값을 글로 옮긴 상수 셋은 `tests/test_improve_front_constants.py` 가 맞댄다.
- `frontend/src/screens/improve_map/` — 개선 지도. `index.tsx` 화면 몸(층 보기의 화면 조작 상자 「개선 지도」 — 보기 종류 Segmented), `mapState.ts` 화면 값(보기 종류 `mode`
  포함) · 섬 data 개선 칸 · 섬 사건 · 기간 따라감 판정(순수), `api.ts` 보기 묶기(층 · FAB → 장면), `texts.ts` 글.
- `frontend/src/screens/improve_cards/` — 카드 목록. `index.tsx` 화면 몸, `table.ts` 표 짓기 · `filter.ts` 조건 값 · `categories.ts` 분류 목록 창 초안(순수), `thumbs.ts` 대표
  미리보기 받기, `CardsConditions.tsx` 사이드바 조건, `CategoriesWindow.tsx` 관리자 「분류 목록」 창, `notify.ts` 알림 길, `texts.ts` 글.
- `frontend/src/screens/improve_report/` — 개선 보고. `index.tsx` 화면 몸(작업 줄 · 미리 보기 · 인쇄 · 메일 글 · 엑셀), `ReportConditions.tsx` 사이드바 조건(기간 · 층 — 답
  `floor_list` · 분류), `specs.ts` 쪽 재료 · `paginate.ts` 쪽 나눔(순수 — 쪽 아래 1cm 는 `print_fit.js` A4 `stamp` 와 같은 값을 시험이 맞댐), `sheet.ts` 종이 문서 짓개(쪽 CSS ·
  DOM — 사용자 글은 글자로만) · `sketch.ts` 층 작은 그림 SVG, `frame.ts` 숨은 문서 틀(재기 · 인쇄 — `@page` 는 그 문서에만), `Preview.tsx` 줄인 미리 보기(그림자 뿌리),
  `photos.ts` 대표 사진 책(없음 · 일시 가름), `notify.ts` 알림 길, `texts.ts` 글. 머리 띠 Print 이음은 `shell/printHook.ts`(`useScreenPrint` · `runScreenPrint`).
- 3D 개선 핀 — `space3d/pins.ts`(3D 핀 자리 · 높이 `dims.ts` `PIN_M` · 가림 · 고르기 · 걷기 조준 — 장면 자리는 `scene.ts` `scenePoint`) · `space3d/PinWindow.tsx`(작은 창) ·
  `improve/CardDialog.tsx`(「자세히」 카드 창).
- 셸 · 공통 부품에 생긴 몫 — `shell/Sidebar.tsx`(새 화면 상자 — 「현황 요약」 줄 없이 선언 자리 뒤, 공통 줄이 0 인 화면의 화면 칸 조건 구역, 이름 줄 + 값 칸 한 줄 부품
  `PageConditionRow`) · `shell/AppShell.tsx`(`showConditions` 가 `has_page_conditions` 를 봄) · `api/types.ts`(`ReactGroup` · `react_groups` · `has_page_conditions`) ·
  `ui/stlike/DateRangeField.tsx`(덧칩 `chips` — 범위를 든 칩, 주지 않으면 그대로) · `ui/DataTable.tsx`(그림 칸 `cellPicture` — 주지 않으면 그대로) ·
  `screens/pending/index.tsx`(멈춤 그림 `UnfinishedStop` 내보냄) · `ui/clipboard.ts`(클립보드 쓰기 한 곳 — Alarm 기록 상자 · 멈춤 판 · Admin 이 옮겨 씀) ·
  `grid/core/keys.ts`(Esc 가 「카드 넣기」 를 풂). 시험 `shell/reactGroups.test.tsx` · `ui/stlike/dateChips.test.tsx` · `ui/tablePicture.test.tsx` · `ui/clipboard.test.ts`.
- Guide — `guides/improve_map.md` · `guides/improve_cards.md` · `guides/improve_report.md`(선 기능의 절만).

계약:

- **이름** — 상자 「생산 지원」(slug `production_support`), 화면 id `improve_map` 「개선 지도」 · `improve_cards` 「카드 목록」 · `improve_report` 「개선 보고」. 창구는 앞머리
  `/api/v1` 아래 `/improve/…` · `/views/improve_map/…` · `/views/improve_cards` · `/views/improve_report` 이고 경로에 하이픈이 없다.
- **저장 자리** — 운영 버킷 `improve/` 아래 요약 `index.json` · 분류 판 `categories/r<6자리>.json` · 카드 판 `cards/<번호>/r<6자리>.json`(정본) · 영구 지움 표지
  `cards/<번호>/purged.json` · 사진 `photos/<번호>/p<6자리>.v.jpg`(화면용) · `.t.jpg`(미리보기) · 탐침 `_probe/<무작위>`(쓰고 곧바로 지움). 지울 키는 키 함수가 정수로만
  짓고 `cards/<번호>/` · `photos/<번호>/` 밖이면 거절한다. 세대 · 하루 한 번 세대 정리 · 되돌리기 · 사본은 이 접두를 나열 · 복사 · 지우지 않는다(정리 접두를 고치지 않음 —
  `tests/test_improve_prefix.py`). 앱 키에 이 접두의 읽기 · 쓰기 · 목록 보기 · 지우기가 든다 — 목록 보기는 없는 키에 404 를 받기 위해서다(`docs/objectstore_setup.md`).
- **판 · 겹침** — 한 쓰기가 카드 판 하나(넣기만 — 덮어쓰지 않음)다. 새 객체는 능력 참 + 탐침 「지킴」 이면 `If-None-Match: *` 만, 탐침 전이거나 「무시」 면 HEAD 로 없음을 본 뒤
  그 머리를, 탐침 「거절」(저장소가 그 머리를 오류로 거절)이거나 능력 거짓이면 HEAD 뒤 그냥 PUT 한다. 412 는 409 `conflict` 다. 프로세스 안은 카드 잠금이다. 요약은 파생물이고 쓸 때마다 `ver` 를 하나 올린다(엑셀 질의 `v`).
  요약 · 첫 판은 HEAD 로 있음을 본다(코드 없는 404 를 주는 저장소에서도 첫 판이 섬). 못 읽음 · 403 은 없음이 아니다 — 빈 요약을 쓰지 않고 「데이터 Error」 + 쓰기 잠금이다.
  모르는 칸은 다시 쓸 때 그대로 나르고, 새 format 카드는 보기만이다.
- **탐침** — 자리가 ready 일 때 첫 개선 쓰기 직전에 한 번(프로세스마다 · 능력 참이면 분류 첫 판(씨앗) 쓰기도 첫 쓰기, 결과는 메모리 — 기동 길과 진단 펼침은 S3 0).
  낱말 `조건쓰기 지킴|무시|거절 · 없는키 404|403 · 지우기 됨|거절`(못 잰 칸 `모름`), 아직이면 `탐침 안잼`. 지우기는 코드 없는 404 도 없는 키(지움)로 본다.
- **끄개** — `CAPA_IMPROVE`(부를 때마다 읽음 · 대소문자 · 앞뒤 공백 무시). 칸이 없거나 아래 둘 밖이면 켬, `read` 는 보기만(쓰기 403 `improve_read_only` · 정리 멈춤),
  `off` 는 상자 · 창구(404 `improve_off`) · 정리를 통째로 끈다. 저장소는 손대지 않는다.
- **자리** — 쓰기는 자리 `ready` + 검증된 신원일 때만이다. 운영 서버에서 `off` 면 상자를 세우지 않고, 운영이 아닌 서버(개발 · 사본)는 잠긴 빈 지도로 선다. `unset` 은 쓰기 503
  `improve_unset`, 화면은 「데이터 Error」 + 쓰기 잠김이다. 보기(`/views/…` · 핀)는 `off` · `unset` 이어도 200 에 `store.state` 를 싣고 S3 를 부르지 않는다.
- **판정 차례(쓰기)** — 끄개 off → 끄개 read → 신원(401) → 등급(403 `grade`) → 자리 → (번호 경로) 메모리 요약으로 이른 주인 대조(S3 0) → 본문 → 칸 →
  `write_gate.BOOK.run`(같은 `Idempotency-Key` 는 첫 답 — 카드 · 판이 하나만 선다). 등급을 자리 앞에 두어 S3 없는 등급 그물이 관리자 몫 벽을 잰다. JSON 본문
  (16 KiB)은 쓰기 칸을 쥐기 전에 다 읽고, 사진 본문(화면용 2 MiB + 미리보기 256 KiB)은 올리기 칸 안에서 `Content-Length` 부터 본다. 정본 대조(없음 · 숨김 · 주인)는 칸 안에서
  카드를 다시 읽어 한다.
- **칸** — 이벤트 루프 위 세마포어: 읽기 2 · 쓰기 1 · 사진 받기 2(스레드 풀 가운데 5칸까지) + 사진 올리기 처리 2(본문 받기 · JPEG 검사 — S3 밖). 마감(읽기 · 사진 받기 9초 ·
  쓰기 · 올리기 4초) 안에서 기다리고 지나면 503 `busy`(`Retry-After: 2`)다. 저장소가 안 되면 5 · 10 · 20 · 40 · 60초 물러나고 그동안 503 `store_down` 이다.
- **등급 · 사람** — 열람 `improve.write`(제 카드 쓰기 · 고치기 · 숨김 · 사진), 관리자 `improve.manage`(남의 카드 · 되살림 · 뺀 사진 되살림 · 영구 지우기 · 숨긴 카드 보기) ·
  `improve.categories`(분류 목록). 「본인」 은 등급이 아니라 주인 열쇠 대조다(정규화한 loginid 에서 셈한 32자 — 파일에 loginid 는 없다). 쓴 사람 이름은 IdP 이름(없으면
  loginid)이고 카드 판 · 요약에 든다. 숨긴 카드는 관리자 밖에는 404 `gone` 이고, 관리자도 되살린 뒤 고친다(`card_hidden`).
- **사진** — 브라우저가 줄인 두 벌(화면용 긴 변 1600 · 2 MiB, 미리보기 400 · 256 KiB)을 한 본문으로 잇고 `X-Capa-Split` 에 화면용 바이트 수를 싣는다. 원본 상한(15MB ·
  5천만 화소)은 브라우저만 본다(답 `limits`). JPG · PNG 만 받고 HEIC 는 `IM-01` 거절이다. 쪽마다 3장이고 첫 장이 대표다. 사진 칸 키는 한 번 쓰면 덮지 않는다. 빼기는 새 판에서
  빠지고 객체는 남는다(`removed` — 관리자 되살림, 31일 뒤 정리 몫). 받기는 `nosniff` · `Content-Security-Policy: sandbox; default-src 'none'` 이고 고아
  칸 · 뺀 사진 · 숨긴 카드의 사진은 관리자 밖에 404 다. 캐시는 두 길 — 보통 사진은 `Cache-Control: private, no-cache` + 강한 꼬리표 `ETag: "<번호>-<칸>-<벌>"`(칸 · 번호는 다시
  쓰지 않는다)이고, 판정(권한 · 그 카드의 지금 사진인가)을 먼저 한 뒤 `If-None-Match` 가 맞으면 304(S3 GET 0)다. 관리자만 받는 사진(숨긴 카드 · 뺀 사진)은 `no-store` · 꼬리표 없음이다.
- **분류** — 판마다 새 객체 · 40줄 · 이름 20자 · 핀 글자 1자, 지우기 대신 숨김이다. 색은 저장하지 않고 id 로 짓는다(`MARK_COLOR_KEYS` 차례). 숨기지 않은 줄끼리 글자가
  겹치면 거부한다. 분류가 없으면 카드는 「분류 없음」 이다.
- **범위** — 카드가 범위에 드는 것은 진행 기간(전 날짜 ~ 완료면 후 날짜, 아니면 보는 날)이 범위와 하루라도 겹칠 때다. 완료 = 후 사진 1장 이상 그리고 후 날짜 ≤ 보는 날. 기본
  범위는 (보는 날 − 30일, 보는 날) 양 끝 포함이다. 전 날짜 ≤ 서버 업무 오늘 · 후 날짜 ≥ 전 날짜이고 후 날짜는 후 사진이 있을 때만 선다(첫 후 사진에 비어 있으면 그날로
  채움). 판정은 `services/improve_range` 만 하고 화면은 답의 `state` · 수만 그린다.
- **감사** — 쓰기 창구마다 성공 · 실패 한 줄(`data_improve_card` · `data_improve_photo` · `data_improve_purge` · `data_improve_categories` — 한 일 · 결과 · 바이트 · 객체 수)이고
  하루 정리는 `sys_improve_cleanup` 이다. 제목 · 글 · 분류 이름 · 쓴 사람 이름은 싣지 않고 보기는 남기지 않는다. 등급 거절은 `grades.require` 가 따로 남긴다.
- **진단 값(모두 메모리 — S3 0)** — 「배포 확인」 칸 `개선 <ready|읽기만|off|unset|꺼짐>` 이고 `ready` · `읽기만` 이면 `, 카드 <n|모름>`(이 서버가 요약을 아직 읽지 않았으면
  `모름`)이 붙는다. Admin 「서버 시작 점검」 은 `개선 · <낱말>[ · 카드 n] · <탐침 낱말|탐침 안잼>` 과 `개선 정리 · <셈만|지움> · 지울(지운) 카드 n · 지울(지운) 사진 n · 건너뜀
  n · 마지막 MM-DD HH:MM`(돌기 전 `안 돎`, 멈춤 `못 돎 <까닭>`) 두 줄이다.
- **화면** — 개선 지도는 탭 줄 바로 아래 옆 판(왼쪽 도면 섬 — Space 와 같은 섬, 오른쪽 카드 창)이다. 섬 data 는 Space 보기 그대로이되 레이아웃 인쇄(`print`) · 호기 정보 창
  (`sheet`)을 걷고 핀 덩이는 따로 `improve` 칸이다. 섬 첫 줄 「카드 넣기」 → 한 번 누름이 자리(점선 핀이 저장 · 취소까지 남음)이고 Esc · 단추를 다시 누르면 풀린다. 조건은 사이드바
  (기간 · 층 · 분류 · 상태 — 기간은 기준일을 따라가다 사람이 고르면 멈추고, 층은 FAB 와 답 `floor_list`). 목록에서 넘어온 주소 인자(층 · 카드 · 범위 · 분류)를 읽고 걷는다. 카드 목록은 작업 줄(「엑셀」 · 관리자
  「분류 목록」) → 읽기 표이고 표 막대 CSV 는 없다. 줄을 누르면 개선 지도의 그 층 · 그 카드로 간다(숨긴 · 도면 밖 카드도). 숨긴 카드는 관리자 「숨긴 카드」 조건에서만 보인다.
  층 보기에서만 사이드바 화면 조작 상자 「개선 지도」 · Segmented 「보기 종류」(핀 · 밀도 · 구역 — 화면 값, 처음 핀)가 서고, 층 답은 늘 밀도 칸 `cells`(`cell_size` 네모) ·
  구역 수 `zones {zones, outside}`(합 = 핀 수)를 싣는다. FAB 답은 블록 셋째 줄 「개선 n」(`FAB_LINE` — 켠 층 · n ≥ 1)을 섬 data 에 덧쓴다. 섬 data 개선 칸 여섯(`mode` ·
  `cells` · `cellSize` · `zones` · `edges` — `off_plan` 가운데 캔버스 밖만 · `range`)은 FAB 에서 핀 · 빈 값이다. 도면 밖 표지 사건 `improveOff {epoch, no}` → 카드 목록 주소
  `find`(번호 찾기) · `floor` · `from` · `to` 이고 목록이 읽고 걷는다(찾기 칸 = 번호 · 층 · 기간, 그 밖은 처음 값). 레이아웃 인쇄는 `ISLAND_DROPS` 가 정한다.

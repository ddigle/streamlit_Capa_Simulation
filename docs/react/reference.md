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
  「없음」 이고 꼴이 어긋나면 `BrokenSave` 다. 켜지는 곳은 `place()`. 시험 `tests/test_village_saves.py`.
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

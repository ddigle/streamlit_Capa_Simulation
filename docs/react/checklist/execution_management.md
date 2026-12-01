# 화면별 점검표 — 실행 관리 (`execution_management`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/execution_management.py` · 주소 `execution_management`
- 항목 10(확신 상 4 · 중 4 · 하 2) · 화면에서 찾을 것이 있는 항목 8 · 손으로 볼 항목 1 · 찾을 것 25(화면 글 · 요소 22)
- 기계용: [`execution_management.json`](execution_management.json)

## UI-INP-07 · 못 하는 조작은 잠그고, 없는 기능만 숨긴다

> 판단: 이 조작은 지금만 못 하나(→ 잠금 + 까닭), 이 화면에 아예 없나(→ 숨김)? 잠근 단추가 서버가 판정해야 하는 단추인가? 꺼진 단추의 까닭 풍선을 마우스와 키보드로 열 수 있나? 등급 때문에 못 하는 것인가(→ 숨김 — 예외), 그 자리가 값을 보이던 곳인가(→ 값만)?

- [ ] 운영 서버(통합인증 켜짐)의 실무자에게는 목차에 구현 중 화면(실적 셋) 카드가 없어 다섯이고, 맨 아래 이행 현황판 점선 자리도 없다. 세 영역의 Dynamic Capa 는 카드 · 이름 · 풍선이 그대로이고 「열기」 만 없다(설계 규칙 UI-INP-07 예외 — 숨긴 자리가 값을 보이던 곳이면 값만). 같은 서버의 개발자는 지금처럼 여덟 · 「열기」 둘 · 자리 하나다(UI-LAY-10 예외 — 2026-11-24 정식판 마감 2-A). 판정은 사이드바와 같은 `sso_identity.unfinished_hidden` 하나다. — `tests/test_execution_management_page.py::test_draft_cards_and_the_dashboard_slot_are_developer_only_on_the_operational_server` · 확신 상 · 규칙 UI-INP-07, UI-LAY-10
  - 같음 「:material/my_location: 지금 여기」 차례 — value · caption
- [ ] 운영 서버(통합인증 켜짐)에서 구현 중 화면은 개발자에게만 사이드바에 선다 — Capa Chatbot · 생산 진도 · Dynamic Capa 상자와 실행 관리의 실적 셋. 그 밖의 등급은 실행 관리 하위가 다섯이다. Support 상자의 VOC 는 누구에게나 그대로다(설계 규칙 UI-INP-07 예외 — 등급 밖 기능은 숨김). — `tests/test_grade_ui_core.py::test_only_the_developer_sees_the_unfinished_screens_in_the_sidebar` · 확신 중 · 규칙 UI-INP-07, UI-LAY-10
  - 보임 「VOC」 (소스 조각)
- [ ] 실제 `app.py` 의 실행 관리 머리 — 운영 서버의 실무자는 목차 링크가 다섯(실적 셋 없음)이고 세 영역의 「열기」 는 Static Capa 하나(Dynamic Capa 는 이름 · 풍선만)이며 이행 현황판 점선 자리가 없다. 같은 서버의 개발자는 여덟 · 「열기」 둘 · 자리 하나다(2026-11-24 정식판 마감 2-A — 설계 규칙 UI-INP-07 예외 · UI-LAY-10 예외). 판정은 사이드바와 같은 `unfinished_hidden` 하나다. — `tests/test_grade_ui_core.py::test_the_execution_head_drops_the_draft_cards_and_the_slot_for_all_but_the_developer` · 확신 상 · 규칙 UI-INP-07, UI-LAY-10
  - 손으로 봄(위 문장으로)

## UI-LAY-08 · 화면마다 한 문장 정체성

> 판단: 이 보기는 이 화면의 정체성 문장에 드나? 안 들면 맡은 화면으로 링크.

- [ ] 하위 화면 목차는 사이드바 선언 차례 그대로(지금 여덟 — 제약 시뮬레이션까지)이고, 카드는 화면 이름 링크 하나다 — 그 화면이 보는 것은 카드 밑 회색 줄이 아니라 Guide 「이 영역의 화면」 이다(설계 규칙 UI-TXT-01 · 02 — 규칙집 6-39). — `tests/test_execution_management_page.py::test_the_table_of_contents_follows_the_sidebar_declaration` · 확신 중 · 규칙 UI-LAY-08, UI-TXT-01
  - 같음 「:material/my_location: 지금 여기」 차례 — value · caption
  - 안 보임 「부서별 Gap · A/Item —」 — value · caption
  - 안 보임 expander — expander
  - 안 보임 status — status

## UI-LAY-10 · 빈 자리도 먼저 세운다

> 판단: 이 칸이 비어 있을 때 무엇이 들어올 자리인지 보이나?

- [ ] 운영 서버(통합인증 켜짐)의 실무자에게는 목차에 구현 중 화면(실적 셋) 카드가 없어 다섯이고, 맨 아래 이행 현황판 점선 자리도 없다. 세 영역의 Dynamic Capa 는 카드 · 이름 · 풍선이 그대로이고 「열기」 만 없다(설계 규칙 UI-INP-07 예외 — 숨긴 자리가 값을 보이던 곳이면 값만). 같은 서버의 개발자는 지금처럼 여덟 · 「열기」 둘 · 자리 하나다(UI-LAY-10 예외 — 2026-11-24 정식판 마감 2-A). 판정은 사이드바와 같은 `sso_identity.unfinished_hidden` 하나다. — `tests/test_execution_management_page.py::test_draft_cards_and_the_dashboard_slot_are_developer_only_on_the_operational_server` · 확신 상 · 규칙 UI-INP-07, UI-LAY-10
  - 같음 「:material/my_location: 지금 여기」 차례 — value · caption
- [ ] 영역 뜻풀이 · 목차 차례는 자리 글이 아니라 풍선이고(설계 규칙 UI-TXT-01 · 02), 다음 판에 숫자가 들어올 칸은 점선 자리 하나다(UI-LAY-10 — 제목 · 표지 한 줄, 문장 없음). — `tests/test_execution_management_page.py::test_explanations_ride_tooltips_and_the_next_release_is_a_dashed_slot` · 확신 상 · 규칙 UI-LAY-10, UI-TXT-01
  - 안 보임 「합니다.」 — value · caption
  - 안 보임 「입니다.」 — value · caption
  - 안 보임 「다음 판에서」 — value · caption
  - 보임 「사이드바 차례 그대로」 — help · value · markdown
  - 보임 「<strong>이행 현황판 자리</strong>」
  - 보임 「<span>부서별 Gap · A/Item 숫자 · 다음 판</span>」
  - 보임 「border:2px dashed」
- [ ] 운영 서버(통합인증 켜짐)에서 구현 중 화면은 개발자에게만 사이드바에 선다 — Capa Chatbot · 생산 진도 · Dynamic Capa 상자와 실행 관리의 실적 셋. 그 밖의 등급은 실행 관리 하위가 다섯이다. Support 상자의 VOC 는 누구에게나 그대로다(설계 규칙 UI-INP-07 예외 — 등급 밖 기능은 숨김). — `tests/test_grade_ui_core.py::test_only_the_developer_sees_the_unfinished_screens_in_the_sidebar` · 확신 중 · 규칙 UI-INP-07, UI-LAY-10
  - 보임 「VOC」 (소스 조각)
- [ ] 실제 `app.py` 의 실행 관리 머리 — 운영 서버의 실무자는 목차 링크가 다섯(실적 셋 없음)이고 세 영역의 「열기」 는 Static Capa 하나(Dynamic Capa 는 이름 · 풍선만)이며 이행 현황판 점선 자리가 없다. 같은 서버의 개발자는 여덟 · 「열기」 둘 · 자리 하나다(2026-11-24 정식판 마감 2-A — 설계 규칙 UI-INP-07 예외 · UI-LAY-10 예외). 판정은 사이드바와 같은 `unfinished_hidden` 하나다. — `tests/test_grade_ui_core.py::test_the_execution_head_drops_the_draft_cards_and_the_slot_for_all_but_the_developer` · 확신 상 · 규칙 UI-INP-07, UI-LAY-10
  - 손으로 봄(위 문장으로)

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 영역 뜻풀이 · 목차 차례는 자리 글이 아니라 풍선이고(설계 규칙 UI-TXT-01 · 02), 다음 판에 숫자가 들어올 칸은 점선 자리 하나다(UI-LAY-10 — 제목 · 표지 한 줄, 문장 없음). — `tests/test_execution_management_page.py::test_explanations_ride_tooltips_and_the_next_release_is_a_dashed_slot` · 확신 상 · 규칙 UI-LAY-10, UI-TXT-01
  - 안 보임 「합니다.」 — value · caption
  - 안 보임 「입니다.」 — value · caption
  - 안 보임 「다음 판에서」 — value · caption
  - 보임 「사이드바 차례 그대로」 — help · value · markdown
  - 보임 「<strong>이행 현황판 자리</strong>」
  - 보임 「<span>부서별 Gap · A/Item 숫자 · 다음 판</span>」
  - 보임 「border:2px dashed」
- [ ] 하위 화면 목차는 사이드바 선언 차례 그대로(지금 여덟 — 제약 시뮬레이션까지)이고, 카드는 화면 이름 링크 하나다 — 그 화면이 보는 것은 카드 밑 회색 줄이 아니라 Guide 「이 영역의 화면」 이다(설계 규칙 UI-TXT-01 · 02 — 규칙집 6-39). — `tests/test_execution_management_page.py::test_the_table_of_contents_follows_the_sidebar_declaration` · 확신 중 · 규칙 UI-LAY-08, UI-TXT-01
  - 같음 「:material/my_location: 지금 여기」 차례 — value · caption
  - 안 보임 「부서별 Gap · A/Item —」 — value · caption
  - 안 보임 expander — expander
  - 안 보임 status — status

## 규칙 id 없음 — 시험 파일별

### tests/test_execution_management_page.py

- [ ] (the head draws without opening any database) — `tests/test_execution_management_page.py::test_the_head_draws_without_opening_any_database` · 확신 상
  - 같음 「page_guide_trigger」 차례 — button
  - 안 보임 selectbox — selectbox
  - 안 보임 toggle — toggle

### tests/test_grade_ui_core.py

- [ ] 「이 등급으로 보기」 동안은 보는 등급의 사이드바다 — 구현 중 화면이 빠지고, 앱 정보 카드 「끝내기」 로 돌아오면 다시 선다. — `tests/test_grade_ui_core.py::test_a_preview_hides_the_unfinished_screens_too` · 확신 중 · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-INP-08, UI-LAY-11, UI-LAY-12, UI-LAY-13, UI-NTF-03, UI-TXT-05
  - 안 보임 「Admin Area」
  - 안 보임 화면 값 `grade_preview`
- [ ] 운영(`APP_ENV`)인데 통합인증이 꺼진 서버는 관리자 몫까지라 구현 중 화면이 아무에게도 서지 않는다 — Admin Area 가 모두에게 잠긴 것과 같다(그 상태 자체가 `AD-02`). — `tests/test_grade_ui_core.py::test_the_production_server_with_sso_off_hides_them_from_everyone` · 확신 중 · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-INP-08, UI-LAY-11, UI-LAY-12, UI-LAY-13, UI-NTF-03, UI-TXT-05
  - 안 보임 「Admin Area」

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 화면 쪽 내부 — 회차 요청의 화면 해시(`intended_page_script_hash`), `st.navigation()` 이 적은 화면 목록의 `script_path` · 앱 스크립트 자리(`main_script_path`), 이번 회차 화면 (`page_script_hash`)도 못 읽으면 막이가 말없이 꺼진다 — `st.navigation` 앱을 실제로 돌려 옮긴 회차의 화면 해시 · 경로를 읽는지 본다. — `tests/test_stale_page_guard.py::test_the_real_streamlit_internals_still_show_the_page_of_a_navigation_run` · 확신 하
  - 같음 「」 — incoming · probe_runs · session_state
  - 같음 「app_pages/two.py」 — incoming_path · probe_runs · session_state
  - 끝이 같음 「probe_two_text」 — incoming · session_state · probe_runs
  - 보임 「pages_manager=self._pages_manager」 (소스 조각)
- [ ] 판을 올려 Streamlit 내부가 바뀌면 막이는 말없이 꺼진다(못 읽으면 막지 않는다) — 실제 실행에서 요청이 실은 위젯 id 와 회차에 등록한 위젯 id 를 읽는지 본다. — `tests/test_stale_page_guard.py::test_the_real_streamlit_internals_still_show_the_request_and_body_widgets` · 확신 하
  - 끝이 같음 「guard_probe_text」 — probe_incoming · session_state
  - 끝이 같음 「guard_probe_text」 — probe_before · probe_after · session_state

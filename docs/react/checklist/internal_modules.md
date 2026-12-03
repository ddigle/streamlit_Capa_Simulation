# 화면별 점검표 — 모듈 (`internal_modules`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/internal_modules.py` · 주소 `internal_modules`
- 항목 8(확신 상 1 · 중 4 · 하 3) · 화면에서 찾을 것이 있는 항목 8 · 손으로 볼 항목 0 · 찾을 것 29(화면 글 · 요소 26)
- 기계용: [`internal_modules.json`](internal_modules.json)

## UI-TXT-03 · 값 요약 · 길 안내 문장을 머리에 달지 않는다 — 바로 가기도 두지 않는다

> 판단: 이 글은 값을 보이나, 길을 말하나? 길이면 지우고 바로 가기도 세우지 않는다 — 고치는 곳은 Guide · 풍선이 말한다.

- [ ] 단독 실행(내비게이션 없음)에서도 선다 — 링크는 `render_page_link` 가 글로 물러선다 (`st.page_link` 였으면 `StreamlitPageNotFoundError` 로 화면 전체가 죽는다). — `tests/test_internal_modules_page.py::test_the_index_lists_switched_on_modules_and_counts_the_rest` · 확신 중 · 규칙 UI-TXT-03
  - 안 보임 info — info
  - 같음 「**데모 모듈** · **데모 고장** · **데모 키**」 차례 — value · markdown
  - 보임 「L0 Lab」 — value · markdown
  - 보임 「사이드바에서 데모 화면 (구현중)」 — value · caption
  - 보임 「사이드바에서 키 데모 (구현중)」 — value · caption
  - 같음 「꺼짐 1 · 실패 2」 — value · caption
  - 보임 「「모듈 상태」」 — help · caption · value

## 규칙 id 없음 — 시험 파일별

### tests/test_grade_ui_modules.py

- [ ] 열람 · 실무자도 모듈 안에서 올리고 조회한다 — 등급 판정(`grades.require`)이 한 번도 서지 않고, 작업 기록에는 그 사람 · 그 등급 · 대상 모듈 · 결과 낱말과 크기만 남는다(파일 이름 · 값 없음). — `tests/test_grade_ui_modules.py::test_a_low_grade_uploads_and_queries_from_a_module_and_the_work_log_names_them` · 확신 중 · 파일 단위 규칙 UI-INP-07, UI-TXT-02
  - 같음 화면 값 `mod_demo_ok__store` = `올림`
  - 같음 화면 값 `mod_demo_ok__query` = `2행`
  - 안 보임 「demo.csv」 — ev
  - 안 보임 「secret-value」 — ev
- [ ] 실제 `app.py` 로 색인 화면과 견본 모듈 화면을 연다 — 등급 넷 모두 멈춤 글 없이 같은 단추가 선다(모듈은 열람부터 · 모듈 멈춤은 없다 — 2차 정한 것). — `tests/test_grade_ui_modules.py::test_every_grade_opens_the_module_index_and_the_module_page_alike` · 확신 중 · 파일 단위 규칙 UI-INP-07, UI-TXT-02
  - 같음 「모듈」 차례 — value · title
  - 안 보임 warning — warning
  - 같음 「**데모 모듈** · **데모 고장** · **데모 키**」 차례 — value · markdown
  - 같음 「데모 화면」 차례 — value · title

### tests/test_internal_modules_page.py

- [ ] (without modules the index says so in one line) — `tests/test_internal_modules_page.py::test_without_modules_the_index_says_so_in_one_line` · 확신 중
  - 같음 「모듈」 차례 — value · title
  - 안 보임 info — info
  - 보임 「켜진 모듈이 없습니다.」 — value · caption
  - 안 보임 「꺼짐」 — value · caption

### tests/test_page_header_description.py

- [ ] DB 없이 서는 모듈 색인으로 본다 — 머리 설명 줄이 없고 Guide 단추가 그 말을 연다. — `tests/test_page_header_description.py::test_a_page_that_had_no_guide_now_opens_one_and_keeps_its_header_bare` · 확신 상 · 파일 단위 규칙 UI-LAY-13, UI-TXT-01, UI-TXT-02
  - 안 보임 「동료가 만든」 — value · caption
  - 보임 「동료가 만든 화면」 — value · markdown · button

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 견본 모듈 화면 다섯을 지금 `app.py` 와 손님 스크립트로 돌리면 본문 요소(종류 · 글)와 키 알림(MO-02)이 같고, 손님 첫 화면은 빈 자리 한 줄이다. 「하나 더」 를 누르면 두 쪽 모두 1 이 선다. — `tests/test_web_module_window.py::test_every_demo_page_draws_the_same_body_in_the_window_as_in_the_current_app` · 확신 하
  - 같음 「켜진 모듈이 없습니다.」 차례 — value · caption
  - 같음 「1」 차례 — value · metric
- [ ] 복사 단추 모듈은 이 시험 프로세스에서 손님 런타임보다 먼저 들였다(새 서버가 Admin · 멈춤 판 창구로 먼저 들이는 꼴) — 손님이 제 등록부에 다시 선언하지 않으면 「not registered」 로 카드째 넘어진다. — `tests/test_web_module_window.py::test_the_copy_button_declared_before_the_guest_runtime_still_stands_in_the_window` · 확신 하
  - 보임 「화면에 오류가 났습니다」 — value · error
- [ ] 창 안에서도 패키지가 없는 화면은 오류 카드(「담당자용 진단」 에 ModuleNotFoundError · 패키지 이름)로 서고, 접두 없는 키를 만든 화면은 그 화면 주소를 단 MO-02 알림 표지를 낸다. — `tests/test_web_module_window.py::test_the_failure_card_and_the_key_alert_stand_in_the_window` · 확신 하
  - 보임 「화면에 오류가 났습니다」 — value · error
  - 보임 「ModuleNotFoundError」 — value · expander · code · label
  - 보임 「demo_not_installed_package」 — value · expander · code · label
  - 보임 「plain_key」 (소스 조각) — alert
  - 같음 「mod-demo_keys-main」 — alert

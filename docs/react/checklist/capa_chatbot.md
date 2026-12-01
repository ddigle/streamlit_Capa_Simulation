# 화면별 점검표 — Capa Chatbot (구현중) (`capa_chatbot`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/capa_chatbot.py` · 주소 `capa_chatbot` · 구현중
- 항목 23(확신 상 5 · 중 13 · 하 5) · 화면에서 찾을 것이 있는 항목 12 · 손으로 볼 항목 6 · 찾을 것 34(화면 글 · 요소 27)
- 기계용: [`capa_chatbot.json`](capa_chatbot.json)

## UI-DAT-12 · 표의 % 칸은 소수 둘째 자리 고정 · 한 도우미

> 판단: 이 표의 % 칸이 줄마다 같은 자릿수인가? 새 % 칸을 도우미 밖 꼴(`format="percent"` · 100 배 한 열 + 「%%」)로 적었나?

- [ ] 근거 표 숫자 칸은 옆 실적 화면과 같은 꼴이다 — 서식 없이 내면 Gap 이 분수(-0.1093)로 나와 결론의 「-10.9%」·조건의 「Gap … (%)」 와 어긋났고 기준·실적도 0.82 · 0.7107 이었다(2026-10-30 E2E). 실수 칸은 모두 서식이 있거나 % 표 칸(소수 둘째 자리 고정 글 — 2026-11-19 보드 m19-e2e-percent)이고 Gap 은 % 표 칸에 칸 이름이 단위를 단다(`Gap (%)`). 지표마다 단위가 다른 「왜 부족해?」 표는 미리 지은 글이고 % 글은 % 표 칸과 같은 소수 둘째 자리 고정이다(UPEH 값은 대수 글). Gap 단위는 셈(빼기 · 비율)과 상관없이 「%」 다(「[퍼센트 포인트 기호]」 를 쓰지 않는다 — 2026-11-01 사용자 결정). — `tests/test_capa_chatbot_page.py::test_evidence_numbers_read_like_the_actual_screens` · 확신 중 · 규칙 UI-DAT-12
  - 같음 「Gap (%)」 (소스 조각) (조건부) — label · columns
  - 안 보임 「단위」 — columns · value · dataframe
  - 안 보임 「%」 — value · dataframe
  - 손으로 봄 — 못 푼 기대 `TABLE_PERCENT_DIGITS`(코어 글을 풀지 못함)

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 오른쪽 「연결 방식」 카드에는 제목과 목록만 서고 회색 설명 세 문장은 Guide 가 말한다(2차 보드 Q2-24 — 화면에 설명 글을 달지 않는다, 설계 규칙 UI-TXT-01). 그 문장은 화면 글 문장 그물이 「미정리」 로 세던 이 화면의 마지막 자리였다. — `tests/test_capa_chatbot_page.py::test_the_connection_card_keeps_a_title_and_a_list_and_the_guide_tells_why` · 확신 중 · 규칙 UI-TXT-01
  - 수 markdown = `1` — value · markdown · main
  - 앞이 같음 「- 」 — value · markdown · main
  - 보임 「연결 방식 — Capa 데이터를 매번 모델에 재학습시키지 않습니다.」
  - 보임 「승인된 조회 도구로 전달해 근거가 있는 답변을 만듭니다.」
  - 보임 「감사 이력은 연결 전에 별도 정책으로 확정합니다.」
- [ ] 첫 카드 「Capa 분석 대화」 에는 답의 네 칸을 말하는 설명 글이 없고 그 말은 Guide 가 한다 (2026-11-10 보드 Q-9 — 화면에 설명 글을 달지 않는다, 설계 규칙 UI-TXT-01). — `tests/test_capa_chatbot_page.py::test_the_four_parts_of_an_answer_are_told_by_the_guide_not_the_chat_card` · 확신 중 · 규칙 UI-TXT-01
  - 보임 「답은 네 칸으로 옵니다 — 결론 · 근거 표 · 사용한 조건과 산식 · 한계」
  - 보임 「연결 뒤에도 이 네 칸은 그대로입니다」
- [ ] 「추천 질문」 카드는 머리와 단추뿐이다 — 단추 차례의 뜻(무엇이 나쁜가 → … → 더 내려가면 어디인가)과 누르면 어떻게 되는지는 머리 밑 회색 줄이 아니라 Guide 가 말한다(2026-11-21 확인 보드 q-chatbot a — 2차 보드 Q2-25 「그대로」 를 바꿈, 설계 규칙 UI-TXT-01 · UI-TXT-02). Guide 가 말하는 차례는 실제 단추 차례이고, 첫 답이 대화에 있어 첫 단추는 꺼져 있다. — `tests/test_capa_chatbot_page.py::test_the_suggested_questions_card_has_no_order_line_and_the_guide_tells_the_order` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 보임 「추천 질문 — 단추 넷은 실제로 묻게 되는 차례로 놓여 있습니다.」
  - 보임 「무엇이 나쁜가(기준 미달인 공정) → 왜 나쁜가(가장 나쁜 공정이 왜 부족한지) → 무엇부터 할까(개선 차례) → 더 내려가면 어디인가(제품까지 내려간 문제).」
  - 보임 「단추를 누르면 그 답이 아래에 더해지며 이미 물은 질문의 단추는 꺼집니다.」
  - 보임 「`대화 비우기` 는 첫 답만 남깁니다.」
  - 같음 「shortfall · cause · priority · reference」 차례
  - 수 button = `4` — label · button · main
  - 끝이 같음 「— 왜 부족해?」 — label · button · main

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] 「추천 질문」 카드는 머리와 단추뿐이다 — 단추 차례의 뜻(무엇이 나쁜가 → … → 더 내려가면 어디인가)과 누르면 어떻게 되는지는 머리 밑 회색 줄이 아니라 Guide 가 말한다(2026-11-21 확인 보드 q-chatbot a — 2차 보드 Q2-25 「그대로」 를 바꿈, 설계 규칙 UI-TXT-01 · UI-TXT-02). Guide 가 말하는 차례는 실제 단추 차례이고, 첫 답이 대화에 있어 첫 단추는 꺼져 있다. — `tests/test_capa_chatbot_page.py::test_the_suggested_questions_card_has_no_order_line_and_the_guide_tells_the_order` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 보임 「추천 질문 — 단추 넷은 실제로 묻게 되는 차례로 놓여 있습니다.」
  - 보임 「무엇이 나쁜가(기준 미달인 공정) → 왜 나쁜가(가장 나쁜 공정이 왜 부족한지) → 무엇부터 할까(개선 차례) → 더 내려가면 어디인가(제품까지 내려간 문제).」
  - 보임 「단추를 누르면 그 답이 아래에 더해지며 이미 물은 질문의 단추는 꺼집니다.」
  - 보임 「`대화 비우기` 는 첫 답만 남깁니다.」
  - 같음 「shortfall · cause · priority · reference」 차례
  - 수 button = `4` — label · button · main
  - 끝이 같음 「— 왜 부족해?」 — label · button · main

## 규칙 id 없음 — 시험 파일별

### tests/test_alert_center.py

- [ ] 합성 샘플 표지(2026-11-09 보드 T8) — 원천 미연결 화면(`pending_source`)이고 「샘플 데이터」 가 켜졌을 때만. 스위치는 처음 연 세션에 켜짐이다. — `tests/test_alert_center.py::test_the_sample_mark_stands_only_on_pending_source_screens_with_samples_on` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13
  - 같음 화면 값 `sample` = `expected`
  - 같음 화면 값 `sample` = `False`

### tests/test_app_navigation.py

- [ ] 팝업 호스트 프래그먼트는 두 줄이 다 서지 않는 화면에서도 매 전체 실행 불린다 — 이번 실행에 등록되지 않은 프래그먼트는 여는 콜백도 팝업 닫기도 겨눌 수 없다. 그런 화면에서는 열림 키를 버리는 갈래만 돈다(같은 페이지 회차라 `forget_page_dialogs` 가 아니라 호스트가 지운다). — `tests/test_app_navigation.py::test_the_dialog_host_runs_on_every_full_run_even_where_no_field_stands` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 안 보임 「sidebar_scenario_field」 — button
- [ ] `Support` 상자는 안의 화면(Admin Area·VOC)으로 **들어온 회차에만** 펴진다. — `tests/test_app_navigation.py::test_the_support_box_opens_on_entering_its_pages_and_never_forces_closed` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_capa_chatbot_page.py

- [ ] 근거 표는 사본으로 나간다 — 받은 쪽이 제자리에서 고쳐도 다음 회차의 근거 표는 새로 만든 대본과 같다. — `tests/test_capa_chatbot_page.py::test_a_caller_that_edits_the_evidence_leaves_the_answers_intact` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] Admin 에서 표시명을 바꾸면 다음 회차의 답이 새 글자다. 대화 기록은 답 이름이라 질문 글자가 바뀌어도 남는다. — `tests/test_capa_chatbot_page.py::test_a_new_display_name_rebuilds_the_answers_and_keeps_the_conversation` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `capa_chatbot_transcript` = `[after[0].key, after[1].key]`
- [ ] (a suggested question adds its answer in one run) — `tests/test_capa_chatbot_page.py::test_a_suggested_question_adds_its_answer_in_one_run` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `capa_chatbot_transcript` = `[answers[0].key, answers[1].key]`
- [ ] (clearing the conversation keeps only the first answer) — `tests/test_capa_chatbot_page.py::test_clearing_the_conversation_keeps_only_the_first_answer` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `capa_chatbot_transcript` = `[first.key]`
- [ ] 질문·결론·조건은 대화 줄과 추천 질문 단추 라벨(마크다운)에 실린다 — 사람이 적은 표시명의 물결표가 지움선이 되지 않게 막는다(E2E r2 #71 — 개선 거리 I11). — `tests/test_capa_chatbot_page.py::test_the_answers_block_the_markdown_in_display_names` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「표시\~공정\~」
- [ ] (the answers show the same evidence as a fresh build) — `tests/test_capa_chatbot_page.py::test_the_answers_show_the_same_evidence_as_a_fresh_build` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 결론·질문·조건·근거 표의 공정은 옆 화면(효율 실적)과 같은 표시명이다(2026-10-25 E2E). — `tests/test_capa_chatbot_page.py::test_the_answers_use_the_shared_process_display_names` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「표시공정」 — label
  - 앞이 같음 「표시공정」 — value · dataframe · columns
- [ ] 근거 표 비율이 0.82·-0.1093 소수로 보였는데 캡션은 「효율 실적 화면의 우선순위 표와 같은 값」 이다 — 그 표는 82%·-10.93% 꼴이라 서식을 맞춘다(E2E r1). 단위가 줄마다 다른 「왜 부족해?」 근거는 그 지표 화면의 꼴로 적은 글자다. — `tests/test_capa_chatbot_page.py::test_the_evidence_ratios_use_the_same_percent_format_as_the_actual_screens` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 끝이 같음 「%」 — value · dataframe
- [ ] 머리에는 배지 줄(「구현중 · 인터랙티브 프로토타입 · … 미연결」)이 없고 「샘플 데이터」 는 사이드바 조회 조건 패널 줄이다 — 구현 중 표지는 화면 탭 이름 곁, 합성 샘플 표지는 머리 띠다 (2026-11-09 보드 T8). 끄면 자리 표지 「… 연결 대기」 가 무엇을 기다리는지 말한다. — `tests/test_capa_chatbot_page.py::test_the_head_has_no_badge_line_and_the_switch_is_a_sidebar_row` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 toggle — toggle · main

### tests/test_page_tabs.py

- [ ] (an eleventh page is refused and the previous page stays) — `tests/test_page_tabs.py::test_an_eleventh_page_is_refused_and_the_previous_page_stays` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 보임 「안 쓰는 탭을 닫아 주세요」 — text · notice

### tests/test_scenario_transform_source_memo.py

- [ ] `app.py` 를 그대로 띄워 시나리오 관리에서 원본을 고른 뒤 다른 페이지로 가면 메모가 없다. — `tests/test_scenario_transform_source_memo.py::test_switching_pages_in_the_app_drops_the_sources` · 확신 상
  - 같음 화면 값 `scenario_page_mode` = `연도 Shift`

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 계산 멈춤 글의 예시 행은 공정 표시명이다(2026-11-11 입력 점검 검토 보드 F7 (나)) — 「점검」 칸 멈춤 부제 풍선과 공식 지정 거부 상자(둘 다 마크다운)에서 표시명의 물결표 · 별표가 지움선 · 기울임이 되지 않는다. 표시명은 공용 프로필(Admin Proc Rename 이 쓰는 자리)에 적는다. — `tests/test_process_label_markdown_sinks.py::test_a_stopped_revision_shows_the_display_names_literally` · 확신 하
  - 수 caption = `1` — help · caption
  - 보임 「공식버전으로 지정할 수 없습니다」 — value · error
- [ ] (the actual summary conclusion shows the display name literally) — `tests/test_process_label_markdown_sinks.py::test_the_actual_summary_conclusion_shows_the_display_name_literally` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 결론·질문(말풍선·추천 질문 단추)·조건 줄 — 조회기간 「26.01~12월」 과 짝을 짓지 않는다. — `tests/test_process_label_markdown_sinks.py::test_the_chatbot_script_shows_the_display_name_literally` · 확신 하
  - 보임 「· 공정 」
  - 보임 「조회기간 」
- [ ] (the dynamic summary and detail caption show the display name literally) — `tests/test_process_label_markdown_sinks.py::test_the_dynamic_summary_and_detail_caption_show_the_display_name_literally` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 같은 화면(HOME Preference)의 이웃 자리 — 확보율 보정의 짝 없는 행 경고. 프리셋에 있으나 그리지 않는 공정은 2026-11-04(설계 규칙 UI-TXT-01 · AMB-02)부터 이름을 늘어놓는 캡션 없이 「공정」 칸 칩의 「· 이 화면에 없음」 과 칸 풍선이다 — 칩 글자는 마크다운이 아니다. — `tests/test_process_label_markdown_sinks.py::test_the_preference_notices_show_the_display_name_literally` · 확신 하 · 규칙 UI-TXT-01
  - 손으로 봄(위 문장으로)

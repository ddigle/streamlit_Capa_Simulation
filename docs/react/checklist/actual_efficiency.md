# 화면별 점검표 — 효율 실적 (구현중) (`actual_efficiency`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/actual_efficiency.py` · 주소 `actual_efficiency` · 구현중
- 항목 14(확신 상 3 · 중 0 · 하 11) · 화면에서 찾을 것이 있는 항목 7 · 손으로 볼 항목 7 · 찾을 것 14(화면 글 · 요소 14)
- 기계용: [`actual_efficiency.json`](actual_efficiency.json)

## 규칙 id 없음 — 시험 파일별

### tests/test_app_navigation.py

- [ ] 공통 줄 없이 카드를 세우는 구현 중 화면은 `has_condition_cards` 를 선언하지 않는다 — 제목은 「샘플 데이터」 줄이 미룬 패널을 열 때 함께 선다. 그 줄이 카드보다 먼저라는 차례에 기대므로 카드가 실제로 서는 탭에서 앱 전체 차례 「제목 → 패널 → 카드」 를 본다(제목은 하나). — `tests/test_app_navigation.py::test_a_deferred_panel_screen_stands_heading_panel_then_its_card` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 「샘플 데이터」 스위치는 샘플 화면 전체가 나눠 쓴다. 두 번째 화면에서도 켜진 채다. — `tests/test_app_navigation.py::test_the_shared_sample_switch_stays_on_across_sample_pages` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_performance_actual_tabs.py

- [ ] 머리에는 배지 줄(「구현중 · 인터랙티브 프로토타입 · … 미연결」)이 없다 — 구현 중 표지는 화면 탭 이름 곁, 합성 샘플 표지는 머리 띠다(2026-11-09 보드 T8, 본문 상단 문구 · 여백 최소화). 큰 제목은 사이드바 라벨에서 「(구현중)」 을 뗀 이름이다(화면에서는 숨는다). 끄면 연결 전 자리가 무엇을 기다리는지 말한다. — `tests/test_performance_actual_tabs.py::test_the_head_has_no_badge_line_on_either_side_of_the_switch` · 확신 상
  - 보임 「<strong>… 연결 대기</strong>」 (틀) — body · html

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] (closed summary and action tabs draw nothing) — `tests/test_performance_actual_tabs.py::test_closed_summary_and_action_tabs_draw_nothing` · 확신 하
  - 보임 multiselect — multiselect · sidebar
- [ ] (opening a tab draws it in that run) — `tests/test_performance_actual_tabs.py::test_opening_a_tab_draws_it_in_that_run` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 구획을 읽는 법(Gap · 순위 · 점수 셈)은 구획 제목 풍선이다 — 열린 탭 자리에는 설명 캡션이 없다 (설계 규칙 UI-TXT-01 · UI-TXT-02, 합성 데모라 빈 결과 줄도 서지 않는다). 요약 탭의 결론도 칸 풍선이다(2026-11-09 보드 T8). — `tests/test_performance_actual_tabs.py::test_reading_notes_are_tooltips_not_lines_in_the_open_tab` · 확신 하 · 규칙 UI-TXT-01, UI-TXT-02
  - 손으로 봄(위 문장으로)
- [ ] 상세 분석의 조회 조건(분석 기간 · 공정 · 제품)은 사이드바 「효율 실적 조건」 카드이고 그 탭이 열린 회차에만 선다(2026-11-09 보드 T8 — 구현 중 화면도 지금 사이드바로, 설계 규칙 UI-LAY-02). 카드가 없는 회차를 지나도 고른 값은 남는다(`persist_state`). — `tests/test_performance_actual_tabs.py::test_the_detail_conditions_stand_in_the_sidebar_card_while_the_tab_is_open` · 확신 하 · 규칙 UI-LAY-02
  - 같음 「분석 기간 · 공정 · 제품」 차례 — label
- [ ] 지표의 뜻(무엇을 재는가 · 기준이 어디서 오는가)은 머리 캡션이 아니라 실적 칸 풍선이다. — `tests/test_performance_actual_tabs.py::test_the_metric_meaning_is_the_tooltip_of_the_actual_card` · 확신 하
  - 손으로 봄 — 못 푼 기대 `EFFICIENCY_METRIC.description`(코어 글을 풀지 못함)
- [ ] (the open action tab shows the priority table) — `tests/test_performance_actual_tabs.py::test_the_open_action_tab_shows_the_priority_table` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (the open summary shows the same numbers) — `tests/test_performance_actual_tabs.py::test_the_open_summary_shows_the_same_numbers` · 확신 하
  - 같음 「…개」 (틀) — label · value · metric
- [ ] 샘플을 끄면 「연결되면 계산할 것」 네 줄은 제목 풍선이다 — 자리에는 제목과 연결 대기 표지 한 줄뿐이다(설계 규칙 UI-LAY-10 · UI-TXT-01, 사용자 답 desc-blocks). — `tests/test_performance_actual_tabs.py::test_the_pending_screen_keeps_what_it_will_calculate_in_the_title_tooltip` · 확신 하 · 규칙 UI-LAY-10, UI-TXT-01
  - 보임 「연결되면 계산할 것」 — help · markdown · value
  - 손으로 봄 — 못 푼 기대 `EFFICIENCY_METRIC.gap_formula`(코어 글을 풀지 못함)
  - 보임 「<strong>… 연결 대기</strong>」 (틀) — body · html
- [ ] (the priority table is built once and only for an open tab that uses it) — `tests/test_performance_actual_tabs.py::test_the_priority_table_is_built_once_and_only_for_an_open_tab_that_uses_it` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 「샘플 데이터」 는 사이드바 조회 조건 패널 줄(이름 + 스위치)이고 뜻 · 「실적 아님」 은 이름 풍선이다 — 본문에는 스위치 상자도 「합성 샘플 실적 아님」 표지도 없다(2026-11-09 보드 T8 — 합성 샘플 표지는 머리 띠 몫). 끄면 연결 전 자리만 서고 본문 캡션은 없다(설계 규칙 UI-TXT-04 · UI-TXT-07 · UI-LAY-02). — `tests/test_performance_actual_tabs.py::test_the_sample_switch_is_a_sidebar_row_with_its_meaning_in_the_name_tooltip` · 확신 하 · 규칙 UI-LAY-02, UI-TXT-04, UI-TXT-07
  - 보임 「켜면 연결 후 모습」 — help · caption · sidebar · value
  - 보임 「실적이 아닙니다」 — help · caption · sidebar · value
  - 보임 「… 연결 대기」 (틀) — help · caption · sidebar · value
  - 보임 「이 자리에 들어옵니다」 — help · markdown · value
- [ ] 요약 결론(가장 시급한 공정)은 칸 위 캡션이 아니라 「개선 필요 공정」 칸 풍선이다 — 본문 상단 문구 최소화(2026-11-09 보드 T8). 공정 이름 바로 뒤에 조사를 붙이지 않는다 — 라틴 이름이 「이(가)」 가 됐다(「TC Bonding 이(가) 12개월 연속 …」 — E2E r2 #90·r3 #93). 건수는 칸 값이라 풍선이 되풀이하지 않는다(설계 규칙 UI-TXT-04 · UI-TXT-07). — `tests/test_performance_actual_tabs.py::test_the_summary_verdict_is_the_tooltip_of_the_needs_action_card` · 확신 하 · 규칙 UI-TXT-04, UI-TXT-07
  - 보임 「3개월 이상 연속」 — help · metric · label
  - 보임 「**…** · …개월 연속 미달」 (틀) — help · metric · label
  - 안 보임 「이(가)」 — help · metric · label
  - 안 보임 「개선 필요 공정은」 — help · metric · label

# 화면별 점검표 — Static Capa (`static_capa`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/static_capa.py` · 주소 `static_capa`
- 항목 21(확신 상 2 · 중 9 · 하 10) · 화면에서 찾을 것이 있는 항목 18 · 손으로 볼 항목 2 · 찾을 것 64(화면 글 · 요소 58)
- 기계용: [`static_capa.json`](static_capa.json)

## UI-DAT-10 · 화면은 표시명, 파일은 원본

> 판단: 이 이름은 사람이 읽나, 파일로 돌아오나?

- [ ] 화면은 표시명, 파일은 원본이다(UI-DAT-10 · 2026-11-06 사용자 답). 프레임은 원본 공정을 들고 칸이 글자만 표시명으로 그린다 — 칸은 읽기 전용이다. 막대 끝은 표마다 정해져 그 표의 어느 값도 잘리지 않는다. 값이 빈 표도 멈추지 않고 끝이 기본 확보 기준에 남는다. — `tests/test_static_capa_layout.py::test_the_tables_hand_the_original_process_and_the_raw_rate_to_the_toolbar_csv` · 확신 중 · 규칙 UI-DAT-10
  - 보임 「APPLY_RENAME = True」 (소스 조각)
  - 같음 「Process-A · Process-B · Process-A」 차례 — value · dataframe · main · columns
  - 같음 「progress」 — type · type_config · columns · dataframe · main · value
  - 같음 「percent」 — format · type_config · columns · dataframe · main · value
  - 손으로 봄 — 못 푼 기대 `PERCENT_STEP`(코어 글을 풀지 못함)
  - 같음 「Process-A」 차례 — value · dataframe · main · columns

## UI-NTF-01 · 알림은 한 꼴 · 한 길

> 판단: 이 알림은 등록부 코드가 있나? 알림창 말고 다른 꼴로 서는 까닭이 있나? 이 팝업은 닫는 회차에 알림 표지를 쓰나 — 쓰면 앱 전체로 닫나? 방금 누른 동작의 결과면 버튼 곁 결과 길(`queue_flash`)로 내 넘침에서 걷히지 않나?

- [ ] 두 결과 상자가 비면 표 대신 「…이 없습니다」 평문 한 줄이 선다 — 「없음」 이라는 값이다. 초록 성공 상자는 알림창 몫이라 쓰지 않고(UI-NTF-01), 하는 법 · 길 안내도 붙이지 않는다 (2026-11-04 AMB-02 (가)). 페이지는 exec 때 이름을 집으므로 모듈 속성을 바꾸면 빈 표가 든다. — `tests/test_static_capa_layout.py::test_an_empty_result_box_says_so_in_one_plain_line` · 확신 중 · 규칙 UI-NTF-01
  - 안 보임 success — success · main
  - 보임 「선택 기간에 경고 기준 미달 공정이 없습니다.」 — value · caption · main
  - 보임 「선택 기간에 경고 이상·확보 기준 미달 공정이 없습니다.」 — value · caption · main

## UI-NTF-08 · 데이터 때문에 못 그린 자리는 「데이터 Error」 마크

> 판단: 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나?

- [ ] 빈 칸 때문에 멈춘 계산은 채울 표를 말하고 「그 화면으로」 가 기준 정보를 연다(설계 규칙 UI-NTF-08, 공용 판정 `calculation_stop_notice`). — `tests/test_static_capa_layout.py::test_a_blank_stop_sends_the_alarm_to_the_reference_screen` · 확신 중 · 규칙 UI-NTF-08
  - 같음 「ST-20」 — code · alert · keep
  - 같음 「대당 Capa 계산 멈춤 — 기준 정보 「효율」 빈 칸 2건을 채움」 — short · alert · keep
  - 같음 「기준 정보」 — page · alert · keep
  - 안 보임 「RQ_RUN_RATE」 (소스 조각) — full · alert · keep

## 규칙 id 없음 — 시험 파일별

### tests/test_app_navigation.py

- [ ] 대당 Capa·소요대수 계산은 섰고 확보율 단계에서 난 오류는 「계산 멈춤」이 아니다. — `tests/test_app_navigation.py::test_a_securement_error_on_static_capa_keeps_applied` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「시험용 확보율 오류」
  - 같음 「:material/check_circle: 적용 · 26.01–26.03」

### tests/test_extra_process_registration.py

- [ ] (home static and calculation pages show both extra processes) — `tests/test_extra_process_registration.py::test_home_static_and_calculation_pages_show_both_extra_processes` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_static_capa_layout.py

- [ ] 표가 `alerts.TABLE_ROW_LIMIT` 를 넘으면 이 줄에 싣지 못해 글이 본문 자리(산출 결과 소요대수 탭)를 가리킨다 — 이 화면에 펼침을 세우지는 않는다. — `tests/test_static_capa_layout.py::test_a_plan_list_too_large_for_the_alarm_is_pointed_at_on_the_result_page` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 안 보임 「tables」 (소스 조각)
  - 끝이 같음 「목록: 산출 결과 › 소요대수」 — short
  - 보임 「산출 결과 → 소요대수 탭에 있습니다」 — full
  - 안 보임 expander — expander
- [ ] 줄당 36px 셈은 그려지는 줄(약 31px, 샘플 관측)보다 커 9행 표 아래에 값 없는 빈 줄이 2칸 가까이 섰고, 아래 끝 150px 은 줄이 적은 표에도 빈 줄을 세웠다. 상한 560px 은 그대로다. — `tests/test_static_capa_layout.py::test_a_shortfall_table_is_as_tall_as_its_rows` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 손으로 봄(위 문장으로)
- [ ] 현황 요약의 알림은 계획 쪽 건수만 싣는다 — 경로 쪽(대당 Capa 가 없어 뺀 부하 경로)은 계획을 고치지 않아도 늘 있을 수 있어(사내 실데이터에서 0 이 아니었다) 열 때마다 서는 경고가 된다 — 경로 쪽은 시나리오 관리 › 목록 관리 「점검」 칸이 센다. 경로 쪽만 있으면 알림이 없고, 함께 있으면 계획 쪽만 적는다(페이지는 exec 때 이름을 집으므로 모듈 속성을 바꾸면 그 셈이 들어간다). — `tests/test_static_capa_layout.py::test_the_summary_leaves_the_route_side_count_to_the_input_check` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 보임 「RQ_REQB 경로에 닿지 않은 계획 부하 2건」 — full
  - 안 보임 「대당 Capa 가 없어 뺀 부하 경로」 — full
- [ ] 경로에 닿지 않은 계획 부하는 소요대수에 들지 않아 미달 건수·필요대수가 그만큼 작다 — 산출 결과에만 있던 그 건수를 현황 요약에서도 조회기간으로 알린다(E2E r2 static — PKG PLAN 을 고쳤는데 현황 요약 수가 그대로라 헷갈렸다). 2026-11-03(결정 보드 D2 (나))부터 자리에 그리지 않는 상태 알림이다 — 들지 않은 수요가 없어도 「없음」 표지를 낸다(해소). — `tests/test_static_capa_layout.py::test_the_summary_says_how_much_demand_the_required_count_left_out` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 안 보임 warning — warning · main
  - 같음 「check」 — level
  - 보임 「소요대수에 들지 않은 수요가 있습니다(조회기간)」 — full
  - 보임 「RQ_REQB 경로에 닿지 않은 계획 부하 1건」 — full
  - 보임 「목록은 Alarm 의 이 줄에 딸린 표입니다」 — full
  - 같음 「소요대수에 안 든 계획 수요 1건(조회기간) — 목록: Alarm › 이 줄」 — short
  - 같음 「경로 키 어긋남」 차례 — alert
  - 같음 「」 — fp
- [ ] 판정 기준 입력은 없앴다(2026-10-06 사용자 결정). 카드는 지금 기준 값만 보인다 — 「판정 기준은 HOME 설정 → 판정 기준 탭에서 정합니다」 길 안내 글은 걷었고(2026-11-04 AMB-06 (나)), 정하는 자리는 Guide 가 말한다(아래 시험). — `tests/test_static_capa_layout.py::test_the_threshold_card_only_shows_the_threshold_in_use` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 보임 「확보 기준 110% · 경고 기준 100%」 — value · caption · sidebar
  - 안 보임 「추가 필요대수 계산 기준」 — label · expander · main
  - 보임 button `page_guide_trigger`
- [ ] 경고 기준 미달 · 확보 기준 추가 확보 표에 CSV 단추를 두지 않는다 — 내려받기는 표 도구 막대 한 곳이다(2026-11-05 사용자 요청 — 기능 중복). 두 표는 그대로 선다. — `tests/test_static_capa_layout.py::test_the_two_result_boxes_keep_their_tables_and_carry_no_csv_button` · 확신 중 · 파일 단위 규칙 UI-DAT-10, UI-DAT-12, UI-LAY-12, UI-TXT-03
  - 수 columns = `2` — dataframe · main · columns · value
  - 보임 「경고기준 필요대수」 — columns · value · dataframe · main
  - 안 보임 「경고기준 필요대수」 — columns · value · dataframe · main

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 운영 서버(통합인증 켜짐)의 실무자에게는 목차에 구현 중 화면(실적 셋) 카드가 없어 다섯이고, 맨 아래 이행 현황판 점선 자리도 없다. 세 영역의 Dynamic Capa 는 카드 · 이름 · 풍선이 그대로이고 「열기」 만 없다(설계 규칙 UI-INP-07 예외 — 숨긴 자리가 값을 보이던 곳이면 값만). 같은 서버의 개발자는 지금처럼 여덟 · 「열기」 둘 · 자리 하나다(UI-LAY-10 예외 — 2026-11-24 정식판 마감 2-A). 판정은 사이드바와 같은 `sso_identity.unfinished_hidden` 하나다. — `tests/test_execution_management_page.py::test_draft_cards_and_the_dashboard_slot_are_developer_only_on_the_operational_server` · 확신 하 · 규칙 UI-INP-07, UI-LAY-10
  - 같음 「:material/my_location: 지금 여기」 차례 — value · caption
- [ ] 영역 뜻풀이 · 목차 차례는 자리 글이 아니라 풍선이고(설계 규칙 UI-TXT-01 · 02), 다음 판에 숫자가 들어올 칸은 점선 자리 하나다(UI-LAY-10 — 제목 · 표지 한 줄, 문장 없음). — `tests/test_execution_management_page.py::test_explanations_ride_tooltips_and_the_next_release_is_a_dashed_slot` · 확신 하 · 규칙 UI-LAY-10, UI-TXT-01
  - 안 보임 「합니다.」 — value · caption
  - 안 보임 「입니다.」 — value · caption
  - 안 보임 「다음 판에서」 — value · caption
  - 보임 「사이드바 차례 그대로」 — help · value · markdown
  - 보임 「<strong>이행 현황판 자리</strong>」
  - 보임 「<span>부서별 Gap · A/Item 숫자 · 다음 판</span>」
  - 보임 「border:2px dashed」
- [ ] 이 화면에 없는 공정은 칩의 「· 이 화면에 없음」 과 「공정」 칸 풍선으로만 말한다 — 칸 밑에 이름을 늘어놓던 안내 문장(「이번 시나리오·조회기간에 없어 그리지 않는 공정: …」)은 없다. 그런 공정이 없는 프리셋에는 풍선도 없다. — `tests/test_place_text_lines.py::test_a_preset_process_absent_here_is_a_chip_marker_with_a_field_tooltip` · 확신 하 · 파일 단위 규칙 UI-NTF-01, UI-TXT-01, UI-TXT-02, UI-TXT-04
  - 같음 「공정」 — label · multiselect
  - 같음 「「이 화면에 없음」 공정은 이번 시나리오 · 조회기간에 없어 히트맵에 그리지 않습니다. 공용 설정이라 저장해도 프리셋에 그대로 남고 그 공정이 있는 화면에서는 그려집니다. 빼려면 칩을 지웁니다.」 — help · multiselect
  - 보임 「ELSEWHERE · 이 화면에 없음」 — options · multiselect
- [ ] 「고칠 프리셋」 밑 기본 프리셋은 「**기본 프리셋** · 「이름」」 값 줄이다 — 「기본」 의 뜻(새로 연 HOME 이 처음 보는 것)은 풍선이고 줄에 괄호 설명을 붙이지 않는다. — `tests/test_place_text_lines.py::test_the_default_preset_is_a_value_line_with_its_meaning_in_a_tooltip` · 확신 하 · 파일 단위 규칙 UI-NTF-01, UI-TXT-01, UI-TXT-02, UI-TXT-04
  - 같음 「새로 연 HOME 이 처음 보는 프리셋(맨 앞)입니다. 「기본으로」 가 고른 프리셋을 맨 앞으로 옮깁니다.」 — help · caption · value
  - 보임 「처음 보는」
- [ ] 개선 필요 공정이 없으면 요약 결론은 「개선 필요 0개」 칸 값이다 — 경고 · 성공 상자도 칸 위 캡션도 없고 풍선은 판정 기준만 말한다(본문 상단 문구 최소화 — 2026-11-09 보드 T8). — `tests/test_place_text_lines.py::test_the_dynamic_capa_summary_says_no_process_with_the_card_value` · 확신 하 · 파일 단위 규칙 UI-NTF-01, UI-TXT-01, UI-TXT-02, UI-TXT-04
  - 같음 「0개」 — value · metric · tabs · label
  - 안 보임 「가장 낮은 공정」 — help · metric · tabs · label
- [ ] 확보율 보정의 짝 없는 행 · 0 에서 자른 행 경고는 팝업 안 입력 곁 자리 글이고(2026-11-03 결정) 건수 · 행만 적는다 — 저장이 남아 다른 시나리오에서 쓰인다는 것과 0 에서 자르는 까닭은 Guide 가 말한다. — `tests/test_place_text_lines.py::test_the_execution_notices_name_rows_and_the_guide_says_why` · 확신 하 · 파일 단위 규칙 UI-NTF-01, UI-TXT-01, UI-TXT-02, UI-TXT-04
  - 같음 「이번 시나리오·조회기간에 짝이 없어 반영되지 않은 행 1건: 27.03·HBOND · 조정 결과가 0% 아래로 내려가 0 에서 자른 행 2건」 차례 — warning
  - 보임 「그 공정이 있는 시나리오에서는 그대로 적용됩니다」
  - 보임 「0 에서 자르고」
- [ ] 붙여넣기 칸에는 글 · 칸 풍선이 없고, 되돌릴 수 없는 덮어쓰기와 그 표에 넣을 것(단위 · 받지 않는 글자)은 칸을 편 회차의 알림이다(UI-NTF-09, 2026-11-05 검수 static-37). — `tests/test_place_text_lines.py::test_the_past_data_paste_box_says_its_table_rules_by_alert` · 확신 하 · 규칙 UI-NTF-09
  - 보임 「통째로 바뀝니다」 — value
- [ ] 모든 공정이 정상이면 개선과제 구획은 평문 한 줄이고, 요약 결론은 「개선 필요 공정 0개」 칸 값이라 칸 위 캡션이 없다(본문 상단 문구 최소화 — 2026-11-09 보드 T8). — `tests/test_place_text_lines.py::test_the_performance_screen_says_no_process_in_one_plain_line` · 확신 하 · 파일 단위 규칙 UI-NTF-01, UI-TXT-01, UI-TXT-02, UI-TXT-04
  - 같음 「0개」 (조건부) — value · metric · tabs · label
  - 안 보임 「가장 시급한 공정」 (조건부) — help · metric · tabs · label
- [ ] 모든 컬럼이 정상이면 점검 결론은 평문 한 줄이다(초록 상자 없음). — `tests/test_place_text_lines.py::test_the_source_quality_verdict_is_one_plain_line` · 확신 하 · 규칙 UI-TXT-01
  - 안 보임 success — success
  - 안 보임 warning — warning
  - 보임 「2개 컬럼 모두 값이 차 있고 상수 컬럼이 없습니다.」 — caption
  - 보임 「**기준 행 수** · 원천 10행」 — caption
  - 보임 「`비어 있음`」 — help · columns · dataframe
  - 보임 「`상수`」 — help · columns · dataframe
- [ ] (column filter shows labels but keeps original selection values) — `tests/test_process_label_boundaries.py::test_column_filter_shows_labels_but_keeps_original_selection_values` · 확신 하 · 파일 단위 규칙 UI-DAT-10
  - 같음 「절단 · MOLD」 차례 — options · multiselect
  - 같음 화면 값 `probe_공정` = `['SAW']`
  - 같음 「SAW」 — value · text

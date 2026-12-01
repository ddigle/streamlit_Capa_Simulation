# 화면별 점검표 — 산출 결과 (`calculation_result`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/calculation_result.py` · 주소 `calculation_result`
- 항목 131(확신 상 5 · 중 31 · 하 95) · 화면에서 찾을 것이 있는 항목 85 · 손으로 볼 항목 31 · 찾을 것 311(화면 글 · 요소 230)
- 기계용: [`calculation_result.json`](calculation_result.json)

## UI-NTF-05 · 문제는 숨기지 않는다 — 자리를 옮길 뿐

> 판단: 이 경고를 걷은 뒤에도 사용자가 이 문제를 알 길이 있나?

- [ ] 조회기간에 소요기준 BOX · PCB 경로가 있는 공정이 있으면 대당 Capa · 소요대수 · 확보율 표 제목 줄에 같은 「계산 밖 n공정」 표지가 서고, 풍선이 까닭과 공정 표시명 · 빠진 소요기준을 말한다 — 경로 일부만 빠진 공정은 「— 일부 경로」. 경고 알림은 아니고(UI-NTF-05), 표는 두 계산이 그 경로를 버린 그대로다. — `tests/test_calculation_result_tabs.py::test_the_three_result_tables_carry_an_outside_calculation_mark_with_its_balloon` · 확신 중 · 규칙 UI-NTF-05, UI-TXT-04
  - 같음 화면 값 `captured_processes::unit_capacity_monthly_table` = `['Process-A']`
  - 같음 화면 값 `captured_processes::required_equipment_summary_table` = `['Process-A']`
  - 같음 화면 값 `captured_processes::securement_rate_monthly_table` = `['Process-A']`
  - 안 보임 「계산 밖」 — alert

## UI-NTF-08 · 데이터 때문에 못 그린 자리는 「데이터 Error」 마크

> 판단: 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나?

- [ ] 세 탭에 마크가 서는 계산 멈춤 — 빈 칸이면 짧은 글 · 「그 화면으로」 가 기준 정보로 가고, 그 밖의 멈춤은 이 화면에 남는다(`calculation_stop_notice`, 설계 규칙 UI-NTF-08). — `tests/test_calculation_result_tabs.py::test_a_blank_stop_sends_the_alarm_to_the_reference_screen` · 확신 중 · 규칙 UI-NTF-08
  - 같음 「ST-20」 — code · alert · keep
  - 다름 「기준 정보」 (조건부) — page · alert · keep
  - 안 보임 「RQ_RUN_RATE」 (소스 조각) (조건부) — full · alert · keep

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] P2 — 경로에 닿지 않은 계획 부하는 소요대수 탭이 건수(상태 알림 `ST-01`)·목록·CSV 로 알린다. — `tests/test_calculation_result_tabs.py::test_the_required_tab_lists_plan_load_that_reaches_no_route` · 확신 중 · 규칙 UI-TXT-01
  - 안 보임 warning — warning
  - 같음 「ST-01」 — code
  - 보임 「RQ_REQB 경로에 닿지 않은 계획 부하 1건」 — full
  - 보임 「Alarm › 이 줄」 — short
  - 안 보임 「경로에 닿지 않은 계획 부하」 — label · expander
  - 보임 「경로 키 어긋남」 — help · alert
  - 보임 「RQ_REQB」 — help · alert
  - 앞이 같음 「Capa_Unrouted_Loads_」 — file · alert

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 조회기간에 소요기준 BOX · PCB 경로가 있는 공정이 있으면 대당 Capa · 소요대수 · 확보율 표 제목 줄에 같은 「계산 밖 n공정」 표지가 서고, 풍선이 까닭과 공정 표시명 · 빠진 소요기준을 말한다 — 경로 일부만 빠진 공정은 「— 일부 경로」. 경고 알림은 아니고(UI-NTF-05), 표는 두 계산이 그 경로를 버린 그대로다. — `tests/test_calculation_result_tabs.py::test_the_three_result_tables_carry_an_outside_calculation_mark_with_its_balloon` · 확신 중 · 규칙 UI-NTF-05, UI-TXT-04
  - 같음 화면 값 `captured_processes::unit_capacity_monthly_table` = `['Process-A']`
  - 같음 화면 값 `captured_processes::required_equipment_summary_table` = `['Process-A']`
  - 같음 화면 값 `captured_processes::securement_rate_monthly_table` = `['Process-A']`
  - 안 보임 「계산 밖」 — alert

## UI-TXT-08 · 해당이 없으면 아무것도 그리지 않는다

> 판단: 문제가 없는 날 이 자리는 비는가? 이 목록은 조건의 내역인가, 사람이 처리할 대상 · 기록 · 결과인가?

- [ ] BOX · PCB 경로가 없으면 세 표 제목 줄에 표지를 그리지 않는다(UI-TXT-08). — `tests/test_calculation_result_tabs.py::test_no_outside_calculation_mark_stands_without_box_or_pcb_routes` · 확신 중 · 규칙 UI-TXT-08
  - 손으로 봄(위 문장으로)

## 규칙 id 없음 — 시험 파일별

### tests/test_calculation_result_heatmap.py

- [ ] (an opened heatmap stays open after a trip to another tab) — `tests/test_calculation_result_heatmap.py::test_an_opened_heatmap_stays_open_after_a_trip_to_another_tab` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 조회 조건의 공정(공용 공정 칸)으로 표를 좁히면 히트맵도 같은 공정만 그린다. — `tests/test_calculation_result_heatmap.py::test_the_heatmap_follows_the_table_filter_and_carries_no_extra_parts` · 확신 중
  - 같음 「히트맵」 차례 — label · expander
  - 안 보임 「히트맵 주요 공정」 — label · multiselect · sidebar
  - 안 보임 「securement_shortage_summary」 — dataframe
  - 같음 화면 값 `captured_heatmap_processes` = `['Process-A', 'Process-B']`
  - 같음 화면 값 `captured_heatmap_processes` = `app.session_state[TABLE_PROCESSES]`
  - 같음 화면 값 `captured_processes::securement_rate_monthly_table` = `['Process-B']`
  - 같음 화면 값 `captured_heatmap_processes` = `['Process-B']`

### tests/test_calculation_result_sheet.py

- [ ] (a narrowed process filter narrows the sheet and keeps the file name) — `tests/test_calculation_result_sheet.py::test_a_narrowed_process_filter_narrows_the_sheet_and_keeps_the_file_name` · 확신 중
  - 같음 「Process-B」
- [ ] (the required sheet follows the detail toggle and the filter) — `tests/test_calculation_result_sheet.py::test_the_required_sheet_follows_the_detail_toggle_and_the_filter` · 확신 중
  - 같음 「download_required_equipment_summary_csv · download_required_equipment_summary_xlsx」 차례
  - 같음 「소요대수」 차례
  - 같음 「끔 · 전체」 차례
  - 같음 「Process-B」
  - 보임 「download_required_equipment_detail_xlsx」 (소스 조각)
  - 안 보임 「download_required_equipment_summary_xlsx」 (소스 조각)
  - 같음 「download_required_equipment_detail_csv · download_required_equipment_detail_xlsx」 차례
  - 같음 「켬」
- [ ] 소요대수 `표 조건` 카드에서 값을 고른 칸마다 시트 머리 값에 (카드에 보이는 칸 글자, 고른 값) 한 줄이 선다 — 본문은 그 거름의 CSV 와 같다. 상세를 끄면 상세에만 있는 칸의 줄은 빠지고(선택은 세션에 남아도 요약 표에는 걸리지 않는다), 「필터 초기화」 뒤에는 카드 줄이 없다. — `tests/test_calculation_result_sheet.py::test_the_required_sheet_heading_lists_each_card_filter_on_screen` · 확신 중
  - 같음 「1A · 2A」 차례 — options · multiselect
  - 같음 「켬 · 전체 · 1A」 차례 — label · multiselect
  - 같음 「1A · 2A」 — label · multiselect
  - 안 보임 「required_equipment_filter_MCP_SEQ」 — multiselect
  - 같음 「Main」 — label · multiselect
- [ ] 확보율 탭도 같다 — 탭을 오가도 짓지 않고, 기억을 비우면 같은 바이트를 다시 짓는다. — `tests/test_calculation_result_sheet.py::test_the_securement_csv_is_remembered_and_rebuilds_the_same_bytes` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 통은 조건이 바뀐 회차에 한 번 짓고 세션에 기억한다 — 같은 조건으로 돌아오면 다시 짓지 않고, 닫힌 탭의 통은 짓지 않는다(공정 Capa 상세 선례 — 새 `st.cache_*` 없음). — `tests/test_calculation_result_sheet.py::test_the_sheet_is_built_once_per_condition_and_not_in_a_closed_tab` · 확신 중
  - 같음 「대당 Capa」 차례
  - 같음 「대당 Capa · 대당 Capa」 차례
  - 같음 「제품」
  - 같음 「대당 Capa · 대당 Capa · 소요대수」 차례
- [ ] 시트는 화면 그대로(공정 표시명), 곁 CSV 는 오늘처럼 원본 이름이다. — `tests/test_calculation_result_sheet.py::test_the_sheet_uses_the_screen_process_names_while_the_csv_keeps_the_source` · 확신 중
  - 보임 「가공」
  - 안 보임 「Process-A」
  - 보임 「Process-A」
- [ ] (the step view sheet follows the view and waits for a process) — `tests/test_calculation_result_sheet.py::test_the_step_view_sheet_follows_the_view_and_waits_for_a_process` · 확신 중
  - 안 보임 「download_unit_capacity_xlsx」 (소스 조각)
  - 안 보임 「download_unit_capacity_csv」 (소스 조각)
  - 같음 「STEP별 대당 Capa」 차례
  - 같음 「STEP별」
  - 안 보임 「집계 수준」
- [ ] 같은 조건의 회차는 CSV 를 다시 짓지 않고, 수준 · 공정 거름이 바뀌면 그 조건으로 짓고, 돌아오면 기억한 바이트다. 기억을 비우고 다시 지은 바이트는 기억한 것과 같다. — `tests/test_calculation_result_sheet.py::test_the_unit_capacity_csv_is_remembered_by_its_conditions` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (the unit capacity sheet stands beside the csv with the same table) — `tests/test_calculation_result_sheet.py::test_the_unit_capacity_sheet_stands_beside_the_csv_with_the_same_table` · 확신 중
  - 같음 「download_unit_capacity_csv · download_unit_capacity_xlsx」 차례
  - 같음 「시트 엑셀」 — label
  - 같음 「공정별 대당 Capa」 차례
  - 같음 「시나리오 · 조회기간 · 표시 방식 · 집계 수준 · 공정」 차례
  - 앞이 같음 「26.08」
  - 같음 「공정별 · 공정 · 전체」 차례

### tests/test_calculation_result_tabs.py

- [ ] 표 하나의 오류(표시순서 규칙 충돌 등)는 그 표의 탭에만 뜬다. 다른 탭은 그대로 쓴다. — `tests/test_calculation_result_tabs.py::test_a_month_table_error_stays_in_its_own_tab` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 안 보임 error — error
  - 같음 「RQ_DISPLAY_ORDER의 컬럼 정렬 규칙이 충돌합니다: ['공정']」 차례
- [ ] 표가 `alerts.TABLE_ROW_LIMIT` 를 넘는 목록만 본문 펼침으로 남는다 — 표시명 표 · 원본 CSV 그대로이고 글이 그 자리를 가리킨다. 닫힌 탭에는 그리지 않는다. — `tests/test_calculation_result_tabs.py::test_a_required_list_too_large_for_the_alarm_stays_on_the_page` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 안 보임 「tables」 (소스 조각)
  - 보임 「이 탭 「소요대수 제외 기준정보」」 — short
  - 보임 「소요대수 제외 기준정보」 — label · expander
  - 보임 「download_required_exclusions_csv」 (소스 조각)
  - 안 보임 「소요대수 제외 기준정보」 — label · expander
- [ ] 확보율 탭의 표가 멈춘 회차 — 그 탭의 공정 칸(표 뒤에 선다)이 빠지지 않고 잠긴 줄로 자리를 지킨다(검수 보드 p-stop-row — HOME 과 같은 꼴). — `tests/test_calculation_result_tabs.py::test_a_securement_tab_error_keeps_the_process_row_locked` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 손으로 봄(위 문장으로)
- [ ] 알림에 싣기에 큰 제외 목록(`alerts.TABLE_ROW_LIMIT` 초과)은 본문 펼침으로 남는다 — 편 상태는 다른 탭에 갔다 와도 그대로다. 그때 알림 짧은 글은 그 펼침을 가리킨다. — `tests/test_calculation_result_tabs.py::test_an_opened_large_exclusion_box_stays_open_after_a_trip_to_another_tab` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 안 보임 「tables」 (소스 조각) — alert
  - 보임 「「제외 기준정보 확인」」 — short · alert
- [ ] (only the open tab builds its month table) — `tests/test_calculation_result_tabs.py::test_only_the_open_tab_builds_its_month_table` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 같음 「get_required_month_table」 차례
  - 보임 화면 값 `captured_dimensions::required_equipment_summary_table`
  - 같음 「get_scenario_securement_rate」 차례
  - 보임 화면 값 `captured_dimensions::securement_rate_monthly_table`
- [ ] 소요대수 CSV 바이트는 표 내용 지문 키 캐시다. 필터로 표가 바뀌면 파일도 그 표를 싣는다. — `tests/test_calculation_result_tabs.py::test_the_required_csv_follows_the_table_filter` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 앞이 같음 「Capa_Required_Equipment_Summary_」 — file_name · captured_downloads · session_state
- [ ] 소요대수 「상세」 표와 그 제외 목록(`ST-15`)은 같은 화면 대당 Capa 표처럼 분류 칸 Stack 바로 뒤에 CUSTOM 을 세운다(`RESULT_DIMENSIONS`) — 한 제품의 부품이 한 줄로 합쳐지지 않는다. — `tests/test_calculation_result_tabs.py::test_the_required_detail_and_its_exclusion_list_put_custom_beside_the_stack` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 손으로 봄(위 문장으로)
- [ ] 소요대수 탭의 「상세」 를 오가는 회차는 제외 목록 표를 다시 짓지 않고 같은 알림(`ST-15`)을 같은 표와 함께 낸다. 기억을 비우면 다시 지은 표가 기억한 표와 같다. — `tests/test_calculation_result_tabs.py::test_the_required_lists_are_remembered_across_detail_toggles_and_match_a_fresh_build` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 같음 「notice」 차례
- [ ] 소요대수 탭은 열린 회차마다 경로 쪽(`ST-15` · PKG 규칙 `ST-21` · 부하 예외 바탕 없음 `ST-22`)과 계획 쪽(`ST-01` — Static Capa 와 같은 코드 · 같은 범위) 상태 알림을 내고, 목록은 본문 펼침이 아니라 그 알림 줄의 표다(2026-11-05 사용자 요청(검수표) — 「Alarm 안 표로 이동」). 선언이 없는 시나리오에서 `ST-22` 는 「없음」 이다. — `tests/test_calculation_result_tabs.py::test_the_required_tab_alerts_and_carries_its_lists_on_the_alarm_rows` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 안 보임 warning — warning
  - 같음 「소요대수」 — tab · alert
  - 안 보임 「ST-14」 — code · alert · kind
  - 안 보임 「HM-02」 — code · alert · kind
  - 안 보임 expander — expander
- [ ] 대당 Capa 탭의 제외 기준정보 표(`ST-14`)도 같은 기억이다 — 집계 수준을 바꿔도 다시 짓지 않고, 기억을 비우면 같은 표를 다시 짓는다. — `tests/test_calculation_result_tabs.py::test_the_unit_capacity_exclusion_table_is_remembered_by_the_result_key` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 같음 「page」 차례
- [ ] 대당 Capa 의 제외 알림과 「제외 기준정보」 목록은 우하단 알림창 · Alarm 이다(2026-11-02 사용자 요청(검수표) — 「알림과 제외 기준정보는 우하단 팝업(통일된 양식)으로 뜨고 누적 알람에서 제외 기준정보를 확인할 수 있게」). 본문에는 경고 상자 · 펼침 · 표 위 그림(옛 제외 워터폴)이 없다. — `tests/test_calculation_result_tabs.py::test_the_unit_capacity_exclusions_ride_on_the_alarm_row_not_the_page` · 확신 중 · 파일 단위 규칙 UI-TXT-04
  - 안 보임 warning — warning
  - 같음 「state」 — kind · alert
  - 같음 「check」 — level · alert
  - 같음 「대당 Capa」 — tab · alert
  - 앞이 같음 「대당 Capa 산출에서 기준 2개를 뺐습니다」 — short · alert
  - 보임 「Alarm」 (소스 조각) — short · alert
  - 보임 「제외사유」 — full · alert
  - 앞이 같음 「Capa_Unit_Capacity_Exclusions_」 — file · alert
  - 보임 「제외사유」 — columns · alert
  - 같음 「공정」 — columns · alert

### tests/test_extra_process_registration.py

- [ ] (home static and calculation pages show both extra processes) — `tests/test_extra_process_registration.py::test_home_static_and_calculation_pages_show_both_extra_processes` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_page_tabs.py

- [ ] 탭 깔때기 풍선의 글자는 그 탭 화면의 글자다(2차 보드 Q2-17) — 산출 결과가 보낸 표시명이어도 Space 탭(원본 이름으로 그리는 화면)은 원본, 산출 결과 탭은 표시명. 값과 차례는 같다. — `tests/test_page_tabs.py::test_each_tab_funnel_title_reads_that_screens_letters` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「공정 WF 입고검사 · 몰드 — 산출 결과 에서」 — title · id · proc · tabs · data · session_state
  - 같음 「공정 WF · Mold — 산출 결과 에서」 — title · id · proc · tabs · data · session_state
- [ ] 화면 탭 표지(2026-11-09 보드 C1 (라)) — 공용 공정 값이 있을 때 따라가는 화면(선언 한 곳 `shared_process.FOLLOWERS`)의 탭에만 선다. 아직 그리지 않은 화면은 청록(`miss` 거짓), 마지막으로 그린 선택지에 없는 공정이 있으면 주황이고 풍선이 그 공정을 풀어 쓴다. 하나 따라감 화면은 값이 하나일 때만 따른다. — `tests/test_page_tabs.py::test_screens_that_follow_the_shared_process_carry_a_funnel_mark` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 화면 값 `data` = `first`
- [ ] Space 에서 고른 값은 표시명을 싣지 않는다 — 그래도 표시명 화면 탭 풍선은 그 화면 표시명(공용 표시명 프로필)이고 Space 탭은 원본이다(2차 보드 Q2-18). — `tests/test_page_tabs.py::test_values_picked_on_space_read_display_names_on_display_screen_tabs` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「공정 WF 입고검사 · Mold — Space 에서」 — title · id · proc · tabs · data · session_state
  - 같음 「공정 WF · Mold — Space 에서」 — title · id · proc · tabs · data · session_state

### tests/test_process_field.py

- [ ] 표시명이 그 화면 다른 공정의 원본과 같으면(Shipping Inspection → 「AVI」, AVI 는 따로 있는 공정) 칩 · 판 · 탭 풍선도 값 칸처럼 「AVI (Shipping Inspection)」 으로 가른다 — 맨 「AVI」 는 다른 공정으로 읽힌다(검토 지적). Space 에서 고른 값(보낸 글자 없음)도 같다. 그 화면을 처음 그린 회차는 페이지보다 먼저 만든 칩이 선택지를 모르므로 회차 표지의 `labels` 가 그 글자를 실어 알림 칸 JS 가 바로잡고, 다음 회차부터는 칩도 그 글자다. 따라가지 않는 화면(HOME)은 공용 값과 그린 화면 선택지를 합친 목록으로 가른다 — 산출 결과를 그린 뒤라 같은 글자다. — `tests/test_process_field.py::test_a_display_name_clashing_with_another_process_reads_like_the_field` · 확신 중 · 파일 단위 규칙 UI-LAY-02
  - 같음 「AVI \(Shipping Inspection\)」 (소스 조각) — label
  - 같음 「공정 AVI (Shipping Inspection) — Space 에서」 — title · tab
  - 같음 화면 값 `labels` = `['AVI (Shipping Inspection)']`
- [ ] 표시명 화면에서 고른 뒤 같은 세션에 표시명이 바뀌면(Admin Proc Rename) 그 화면의 머리 칩 · 판 · 탭 풍선도 값 칸처럼 새 이름이다 — 보낸 글자(옛 표시명)가 남아 한 화면에 두 이름이 서지 않는다(2차 보드 Q2-18 · 검토 지적). — `tests/test_process_field.py::test_a_drawn_display_screen_reads_the_renamed_display_name_not_the_old_sent_one` · 확신 중 · 파일 단위 규칙 UI-LAY-02
  - 같음 「새 WF 이름 외 1개」 — label
  - 같음 「공정 새 WF 이름 · Mold — 산출 결과 에서」 — title · tab
- [ ] 그 화면 선택지에 없는 값(「n개 이 화면 없음」)은 프로필의 표시명이다 — 선택지로 가른 글자 함수는 선택지 밖 값에 보이지 않는 U+2060 을 붙이므로 그 함수로 적지 않는다. — `tests/test_process_field.py::test_a_value_this_screen_lacks_reads_the_display_name_without_a_hidden_mark` · 확신 중 · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF 입고검사 · 피엠씨」 차례 — labels · chip · session_state
  - 같음 「공정 WF 입고검사 — HOME 에서
피엠씨 는 이 화면에 없음」 (소스 조각) — title · tab
  - 안 보임 「⁠」 — chip · session_state
- [ ] 머리 칩 · 판의 글자는 그 화면 글자다 — Space(원본 이름으로 그리는 화면)에서는 원본, 표시명으로 그리는 화면과 따라가지 않는 화면(HOME)은 표시명(2026-11-10 보드 Q-3 — 한 화면 한 이름). 공용 표시명 프로필이 비었으면(이 시험 — DB 파일이 아직 없음 · 읽지 못함) 보낸 화면이 실은 글자다. 값(원본)과 차례는 같다. — `tests/test_process_field.py::test_the_header_chip_reads_original_names_on_space_and_sent_labels_elsewhere` · 확신 중 · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF 입고검사 · 몰드」 차례 — labels · home · chips · session_state
- [ ] 표시명 화면(산출 결과 — 아직 그리지 않음)과 따라가지 않는 화면(HOME)의 칩 · 판은 지금 공용 표시명 프로필로 적는다(2차 보드 Q2-18 — 칩 · 판 · 풍선은 늘 그 화면 글자). Space(원본 이름으로 그리는 화면)에서 고른 값처럼 보낸 글자가 없어도, 보낸 글자가 옛 표시명이어도(같은 세션에 Admin Proc Rename 으로 바뀜) 그 화면 표시명이고, 프로필에서 지운 표시명(보낸 글자에만 남음)은 원본이다. Space 는 원본 그대로다(Q-3). — `tests/test_process_field.py::test_the_header_chip_reads_the_shared_display_names_before_the_sent_letters` · 확신 중 · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF 입고검사 · 새 몰드 · PMC」 차례 — labels · home · chips · session_state

### tests/test_web_figures.py

- [ ] (heatmap equals the current app in both themes) — `tests/test_web_figures.py::test_heatmap_equals_the_current_app_in_both_themes` · 확신 상
  - 손으로 봄(위 문장으로)

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 가장 흔한 경우 — HOME 에서 사이드바 카드의 토글을 켠 채 다른 리비전을 불러온다. — `tests/test_e2e_scenario_switch.py::test_toggles_flipped_in_the_card_on_main_are_released_by_a_load` · 확신 하 · 파일 단위 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 사이드바 「신규 리비전 저장」은 HOME 토글을 풀지 않는다 — 화면에도, 계산에도. — `tests/test_e2e_scenario_switch.py::test_toggles_survive_saving_a_revision_of_the_same_scenario` · 확신 하 · 파일 단위 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 팝업은 지금 페이지가 적은 선택지만 쓴다 — 다른 페이지의 선택지로 판을 세우지 않는다. — `tests/test_process_field.py::test_a_dialog_on_another_page_has_nothing_to_pick` · 확신 하 · 파일 단위 규칙 UI-LAY-02
  - 보임 「고를 공정 없음」 — value · caption
- [ ] 같은 전체 회차에 두 번 불러도 값 칸은 하나다(같은 key 의 위젯이 둘이면 멈춘다). — `tests/test_process_field.py::test_the_field_is_drawn_once_per_run` · 확신 하 · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] (the picker remembers this screens options and visible texts) — `tests/test_process_field.py::test_the_picker_remembers_this_screens_options_and_visible_texts` · 확신 하 · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄 — 못 푼 기대 `process_field.MULTI`(코어 글을 풀지 못함)
  - 같음 「산출 결과」 — session_state
  - 같음 「WF · Mold · Underfill」 차례 — options · session_state
  - 같음 「Mold (WF) · Mold · Underfill」 차례 — session_state
- [ ] (without a shared value the field reads all and nothing is marked) — `tests/test_process_field.py::test_without_a_shared_value_the_field_reads_all_and_nothing_is_marked` · 확신 하 · 파일 단위 규칙 UI-LAY-02
  - 같음 「전체 3공정」 — label
  - 같음 화면 값 `test_chosen` = `[]`
  - 같음 「공정」 차례
- [ ] 표시순서만 바뀌어도 그리드 줄 차례가 바로 따라 바뀐다(캐시 키의 표시순서 다이제스트). — `tests/test_reference_data_page.py::test_a_display_order_swap_reorders_the_cached_edit_table` · 확신 하
  - 같음 「Process-A · Process-B」 차례
  - 같음 「Process-B · Process-A」 차례
- [ ] 붙여넣기도 격자와 같은 하한·상한(`reference_grid.GRID_FORMATS`)을 지난다(사내 감사 E5). — `tests/test_reference_data_page.py::test_a_pasted_ratio_outside_the_grid_range_is_refused_in_the_dialog` · 확신 하
  - 보임 「0 \~ 1」 — value
  - 보임 「'85'」 — value
  - 안 보임 화면 값 `test_month_updates`
- [ ] 원천에 측정률 행이 전혀 없는 시나리오도 연다 — 표시명 프로필이 있어도, 붙여넣기·STEP 도. — `tests/test_reference_data_page.py::test_a_scenario_without_ratio_rows_opens_every_tab` · 확신 하
  - 같음 「이 기간에 WF측정률 행이 없습니다.」 — value · caption
  - 같음 「P100 · P200」 차례
- [ ] 공용 값이 이 화면에 없는 공정뿐이면 표는 전체를 보인다(값은 지우지 않는다). — `tests/test_reference_data_page.py::test_a_shared_process_this_screen_lacks_leaves_the_table_whole` · 확신 하
  - 같음 「HB 접합」 차례
- [ ] 쓰는 경로가 없는 칸의 0 은 계산을 멈추지 않는다 — 막는 범위는 계산과 같다. — `tests/test_reference_data_page.py::test_a_zero_in_a_cell_no_upeh_path_uses_is_still_allowed` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 붙여넣기도 격자와 같은 `to_rows` 를 지난다 — 팝업 안에 막힌 까닭을 쓴다. — `tests/test_reference_data_page.py::test_a_zero_in_a_run_day_cell_by_paste_is_blocked_the_same_way` · 확신 하
  - 보임 「「일수」 표에 0 이하 값을 넣은 칸 1개」 — value
  - 보임 「RQ_RUN_DAY의 RUN_DAY 값은 0보다 커야 합니다」 — value
  - 안 보임 화면 값 `test_month_updates`
- [ ] 여유율·일수는 쓰는 칸의 0 도 막는다(결함 B). 전에는 비우기만 막고 0 은 적용·저장됐다. — `tests/test_reference_data_page.py::test_a_zero_in_a_vital_cell_an_upeh_path_uses_is_blocked` · 확신 하
  - 보임 「「여유율」 표에 0 이하 값을 넣은 칸 1개」 — value · error
  - 보임 「202608 · 공정=Process-A / 양산구분=양산 (넣은 값 0)」 — value · error
  - 보임 「RQ_VITAL의 편중률 값은 0보다 커야 합니다」 — value · error
  - 안 보임 화면 값 `test_month_updates`
- [ ] 표 위 「변경사항 적용」 이 막힌 까닭은 그 버튼 바로 아래 뜬다 — 표 아래가 아니다(누른 자리에서 아무 일도 없어 보이면 적용된 줄 안다 — 2026-09-28 리뷰에서 재현). 작업 줄 칸은 그리드 자리보다 앞이고, 막혀도 그 표 초안은 남아 고칠 수 있다. — `tests/test_reference_data_page.py::test_an_apply_error_shows_right_under_the_button_and_keeps_the_draft` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 조회기간에 편집할 경로 STEP 이 없으면 빈 결과 한 줄(평문 — 파란 상자 아님)이고, 조회기간을 넓히라는 길 안내는 그 줄의 풍선이다(설계 규칙 UI-TXT-03 · 04). 추가·삭제 단추는 서지 않는다. — `tests/test_reference_data_page.py::test_an_empty_step_list_is_one_plain_line_and_the_fix_is_its_tooltip` · 확신 하 · 규칙 UI-TXT-03
  - 같음 「선택한 조회기간에 편집할 공정 경로 STEP이 없습니다.」 차례 — value · caption
  - 보임 「조회기간」 — help · caption · value
  - 안 보임 「STEP」 — value
  - 안 보임 「open_capacity_step_dialog」 — button
- [ ] 한 표를 적용해도 다른 표에서 고치고 아직 적용하지 않은 편집은 버리지 않는다. — `tests/test_reference_data_page.py::test_applying_one_table_keeps_another_tabs_unapplied_edits` · 확신 하
  - 안 보임 화면 값 `reference_data_own_change`
- [ ] 붙여넣기 적용은 활성 시나리오를 바꾼다 — 팝업 회차 뒤 앱 전체 회차가 돌아 결과 알림이 작업 줄 아래 서고 팝업은 닫힌다. 사람 속도의 둘째 누름이 닫힌 팝업 본문을 다시 돌리지 않는다. — `tests/test_reference_data_page.py::test_applying_the_paste_reruns_the_whole_page` · 확신 하
  - 안 보임 화면 값 `reference_data_open_dialog`
  - 보임 「붙여넣기 데이터를」 — value
- [ ] 소요대수 제외 목록도 본문 펼침이 아니라 그 알림(`ST-15`)의 표다 — 표 행 수가 그 알림 건수다 (2026-11-05 사용자 요청(검수표) — 「Alarm 안 표로 이동」). — `tests/test_reference_data_page.py::test_calculation_result_alerts_both_exclusions_and_carries_the_required_list` · 확신 하
  - 같음 「P300 · P200」 차례
  - 안 보임 warning — warning
  - 같음 「ST-15」 — code · alert
  - 보임 「4건을 제외했습니다(부하량 발생 3건)」 — full · alert
  - 보임 「Alarm › 이 줄 「소요대수 제외 기준정보」」 — full · alert
  - 안 보임 「소요대수 제외 기준정보」 — label · expander
  - 같음 「P200 · P300 · P400 · P500」 차례 — alert
  - 같음 「Capa_Required_Equipment_Exclusions_202608_202608.csv」 — file · alert
  - 안 보임 「download_required_exclusions_csv」 (소스 조각)
- [ ] 두 제외 목록 모두 화면은 표시명, 내려받는 파일은 원본이다. — `tests/test_reference_data_page.py::test_calculation_result_exclusion_csvs_keep_the_original_process_name` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 대당 Capa 의 제외 기준정보는 본문 펼침 · 경고 상자가 아니라 상태 알림(`ST-14`)의 표다 — Alarm 줄에서 펼쳐 보고 CSV 로 내려받는다(2026-11-02 사용자 요청(검수표)). — `tests/test_reference_data_page.py::test_calculation_result_puts_the_excluded_capacity_rows_on_the_alarm_row` · 확신 하
  - 안 보임 warning — warning
  - 안 보임 「제외 기준정보 확인」 — label · expander
  - 보임 「기준 2개」 — short · alert
  - 같음 「P300 · P200」 차례
  - 같음 「WF측정률 음수 · Lot 측정률 음수」 차례
  - 같음 「Capa_Unit_Capacity_Exclusions_202608_202608.csv」 — file
  - 안 보임 「download_unit_capacity_exclusions_csv」 (소스 조각)
- [ ] 편집 표마다 붙여넣기 팝업이 열리고, 경로 표(UPEH·측정률)는 그리드 분류 칸 끝이 STEP·MCP 다. — `tests/test_reference_data_page.py::test_capacity_editors_show_route_keys_without_exceptions` · 확신 하
  - 같음 「STEP_SEQ · MCP_SEQ」 차례 (조건부) — name
  - 안 보임 「STEP_SEQ」 (소스 조각) (조건부) — name
- [ ] 제외 목록(Alarm 줄의 표)은 값이 원본이고 화면 표시명은 따로 싣는다 — CSV 는 원본이다. — `tests/test_reference_data_page.py::test_capacity_exclusion_table_shows_the_display_name_while_its_csv_keeps_the_original` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 붙여넣기도 격자와 같은 규칙을 탄다 — 막힌 까닭은 알림창으로 간다(창 안에 글을 두지 않는다). — `tests/test_reference_data_page.py::test_clearing_a_run_day_cell_by_paste_is_blocked_the_same_way` · 확신 하
  - 보임 「「일수」 표에서 값을 지운 칸 1개」 — value
  - 안 보임 화면 값 `test_month_updates`
- [ ] 효율·여유율·일수에는 중립값이 없다. 경로가 쓰는 칸을 비우면 적용 전에 막는다(결함 4). — `tests/test_reference_data_page.py::test_clearing_a_run_rate_cell_an_upeh_path_uses_is_blocked` · 확신 하
  - 보임 「UPEH 경로가 씁니다」 — value · error
  - 보임 「202608」 — value · error
  - 보임 「Process-A」 — value · error
  - 안 보임 화면 값 `test_month_updates`
- [ ] 집계된 값이라 가볍다. 전체 조망이 이 뷰의 용도이므로 미선택 동작을 바꾸지 않는다. — `tests/test_reference_data_page.py::test_effective_process_capacity_still_shows_every_process_without_a_filter` · 확신 하
  - 같음 화면 값 `captured_processes::unit_capacity_monthly_table` = `['Process-A', 'Process-B']`
  - 안 보임 「STEP별로 그릴 공정이 없습니다.」
  - 보임 「download_unit_capacity_csv」 (소스 조각)
- [ ] 측정률 표를 통째로 비워도 화면이 서지 않는다(결함 C). — `tests/test_reference_data_page.py::test_emptying_a_ratio_table_keeps_the_page_open` · 확신 하
  - 같음 「이 기간에 Lot측정률 행이 없습니다.」 차례 — value · caption
  - 안 보임 「측정률」 — value
  - 보임 「전체 1개 행」 — scope
  - 안 보임 「행이 없습니다」 — value · caption
- [ ] 설비대수 세 표의 공용 공정 칸은 표시명을 보이고, 왕복 양식은 원본 공정명이다. — `tests/test_reference_data_page.py::test_equipment_count_paste_forms_stay_original_while_the_process_field_shows_labels` · 확신 하
  - 같음 「Process-A」 차례
- [ ] 시트에 직접 쓴 값이 활성 시나리오까지 간다. — `tests/test_reference_data_page.py::test_equipment_editor_saves_the_edited_month_to_the_scenario` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 설비대수 세 RQ 는 각각 편집기와 붙여넣기 양식을 갖는다. — `tests/test_reference_data_page.py::test_equipment_tab_gives_each_rq_its_own_editor_and_clipboard` · 확신 하
  - 보임 「…_apply」 (틀) — button
  - 보임 「…대수 표 붙여넣기」 (틀) — label · text_area
- [ ] 편집 표 아홉이 모두 다른 화면(HOME)에서 좁힌 공정을 따라간다 — 그리드가 그 공정만 보이고 (feed `filters`), 공정은 카드 칸이 아니라 조회 조건 패널의 값 칸이며 「HOME 에서」 출처가 선다. 값 칸의 선택지는 이 표의 공정이고 출처 이름은 「기준 정보」 다. — `tests/test_reference_data_page.py::test_every_edit_table_follows_the_shared_process_from_another_screen` · 확신 하
  - 같음 「Process\-B」 — label · button · sidebar
  - 보임 「HOME 에서」 — value · caption · sidebar
  - 같음 「기준 정보」 — session_state
  - 같음 「Process-B」 차례 — session_state
- [ ] 매핑이 비어 있으면 화면에도 원본 공정명이 그대로 보인다(표시명 칸이 없다). — `tests/test_reference_data_page.py::test_exclusion_tables_stay_original_without_a_rename_profile` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] UPEH 의 빈 달을 채울 때 효율 행도 본다(2026-09-29 2차 리뷰 결함 A). — `tests/test_reference_data_page.py::test_filling_an_upeh_month_without_a_run_rate_row_is_blocked_until_it_is_filled` · 확신 하
  - 보임 「「효율」 표에 1건 — 202609 · 공정=Process-A / 양산구분=양산」 — value · error
  - 보임 「RQ_RUN_RATE 연결값이 없는 대당 Capa 기준이 있습니다」 — value · error
  - 안 보임 화면 값 `active_scenario`
- [ ] `replace_month_range` 는 조회기간을 통째로 갈아끼운다. 걸러진 공정이 빠지면 삭제된다 — 그리드는 필터를 브라우저가 걸고(feed `filters`) 적용은 언제나 전체 양식에 업무 키로 덮는다. — `tests/test_reference_data_page.py::test_filtered_run_day_grid_keeps_the_process_the_filter_hid` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] UPEH 탭은 분류 컬럼이 아홉 개다. 되머지 키가 탭마다 다르다는 것을 함께 고정한다. — `tests/test_reference_data_page.py::test_filtered_upeh_editor_keeps_the_process_the_filter_hid` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 붙여넣기는 표 위 작업 줄의 「Excel 붙여넣기」 팝업이다. 팝업은 한 번에 하나다. — `tests/test_reference_data_page.py::test_load_input_tabs_expose_plan_and_yield_clipboard_round_trip` · 확신 하
  - 안 보임 text_area — text_area
- [ ] Process-B 의 표시명이 원본 Process-A 와 같아 두 행이 같은 글자로 보여도 편집은 그 행에 앉는다 (2026-10-10 다른 화면 후속 — 선택 상자의 「같은 글자면 다른 값」 결함이 편집표에도 있는지 잰다). — `tests/test_reference_data_page.py::test_month_editor_edit_lands_on_the_original_process_even_when_two_labels_collide` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 붙여넣기 팝업의 왕복 양식은 표시명이 닿으면 안 되는 첫 번째 자리다. — `tests/test_reference_data_page.py::test_month_editor_paste_template_keeps_the_original_process_name` · 확신 하
  - 같음 「Process-A · Process-B」 차례
  - 보임 「원본 공정명」 — value
  - 안 보임 「원본 공정명」 — value · caption
- [ ] 편집 그리드 분류 칸의 값은 원본이고 표시명은 따로 싣는다. 업무 키와 저장값이 여기 걸린다. — `tests/test_reference_data_page.py::test_month_editor_shows_the_label_but_returns_the_original_process` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (only uncounted pkg rows raise no capacity warning) — `tests/test_reference_data_page.py::test_only_uncounted_pkg_rows_raise_no_capacity_warning` · 확신 하
  - 안 보임 「tables」 (소스 조각) — alert
- [ ] 「Excel 붙여넣기」 를 여닫아도 페이지를 다시 계산하지 않는다 — 여는 콜백 뒤 호스트 (`reference_data_dialog_host`)만 돌고 닫기(X · 바깥 · Esc)도 호스트만 돈다(2026-11-08 사용자 답 U5, 설계 규칙 UI-PRF-01 — 전에는 열기 · 닫기가 앱 전체 회차였다). 팝업은 호스트가 앱 전체 회차에 잡아 둔 이벤트 칸 한 자리에 서고 그 자리로 돌아간다. 닫으면 글 칸 값을 지워 다시 연 창이 여는 알림을 또 낸다. — `tests/test_reference_data_page.py::test_opening_and_closing_the_paste_dialog_runs_only_its_host` · 확신 하 · 규칙 UI-PRF-01
  - 같음 「html」
  - 같음 「UPEH 표 붙여넣기」 text_area `capa_upeh_editor_csv_clipboard` — label · text_area
  - 같음 「PA-01」 차례 — code
  - 같음 화면 값 `capa_upeh_editor_csv_clipboard` = `남은글`
  - 안 보임 화면 값 `reference_data_open_dialog`
  - 안 보임 화면 값 `capa_upeh_editor_csv_clipboard`
  - 같음 「」 text_area `capa_upeh_editor_csv_clipboard` — value · text_area
- [ ] 편집표·STEP 목록은 적용과 같은 기간(선택기간 ∩ UPEH 범위)이다(결함 3). — `tests/test_reference_data_page.py::test_reference_editors_use_the_same_window_as_the_apply` · 확신 하
  - 같음 화면 값 `test_step_reqb_rows` = `2`
- [ ] (required equipment detail exposes route filters) — `tests/test_reference_data_page.py::test_required_equipment_detail_exposes_route_filters` · 확신 하
  - 보임 「Step」 — label · multiselect · toggle · sidebar
  - 보임 「MCP」 — label · multiselect · toggle · sidebar
- [ ] UPEH 0 으로 빠지던 경로를 0 보다 크게 살리면 새 경로처럼 효율 행을 먼저 갖추게 한다. — `tests/test_reference_data_page.py::test_reviving_a_zero_upeh_route_without_a_run_rate_row_is_blocked` · 확신 하
  - 보임 「0 이하에서 다시 살린 경로가 쓰는 기준정보 행이 없습니다」 — value · error
  - 보임 「「효율」 표에 1건 — 202609 · 공정=Process-A / 양산구분=양산」 — value · error
  - 안 보임 화면 값 `active_scenario`
- [ ] 두 탭은 `dimensions` 가 `공정`·`양산구분` 으로 완전히 같다. — `tests/test_reference_data_page.py::test_run_rate_and_vital_tabs_share_the_process_but_keep_their_other_filters` · 확신 하
  - 안 보임 「capa_vital_editor_filter_공정」 — multiselect
- [ ] STEP 추가·삭제는 가끔 하는 쓰기라 본문이 아니라 표 위 작업 줄의 팝업이다. — `tests/test_reference_data_page.py::test_step_changes_open_in_a_popup_from_the_action_row` · 확신 하
  - 안 보임 「capacity_step_route」 — selectbox
- [ ] (step editor clones the selected route in one submit) — `tests/test_reference_data_page.py::test_step_editor_clones_the_selected_route_in_one_submit` · 확신 하
  - 같음 화면 값 `test_step_reqb_rows` = `2`
- [ ] 첫 줄을 골라(또는 손대지 않고) STEP 을 추가하면 그 줄의 경로에 더해진다(2026-10-10 리뷰 재현 — 표시명이 겹치거나 `양산구분` 만 다른 두 줄이 같은 글자라 마지막 줄 경로에 더해졌고, 손대지 않은 기본값도 첫 왕복에서 마지막 줄로 바뀌었다). — `tests/test_reference_data_page.py::test_step_route_add_clones_the_line_the_user_sees` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 첫 줄을 골라 지우면 그 줄의 STEP 만 지워진다 — 다른 공정·갈래의 STEP 은 남는다. — `tests/test_reference_data_page.py::test_step_route_delete_removes_the_line_the_user_sees` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 선택 라벨이 표시명이어도 STEP 복제는 원본 경로에 그대로 적용된다. — `tests/test_reference_data_page.py::test_step_route_selection_still_edits_the_original_process` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] STEP 구성 요약 표와 복제·삭제 대상 선택 라벨도 화면이라 표시명을 쓴다. — `tests/test_reference_data_page.py::test_step_summary_and_route_selector_show_the_display_name` · 확신 하
  - 앞이 같음 「가공 · 」 — options · selectbox
- [ ] (step unit capacity draws only the selected process) — `tests/test_reference_data_page.py::test_step_unit_capacity_draws_only_the_selected_process` · 확신 하
  - 안 보임 「STEP별로 그릴 공정이 없습니다.」
  - 같음 화면 값 `captured_processes::unit_capacity_monthly_table` = `['Process-A']`
  - 보임 「download_unit_capacity_csv」 (소스 조각)
- [ ] 전 공정 STEP 을 그리면 Plotly 데이터가 폭증한다. 미선택이면 표를 만들지도 않는다. — `tests/test_reference_data_page.py::test_step_unit_capacity_stays_empty_until_a_process_is_selected` · 확신 하 · 규칙 UI-INP-07, UI-TXT-01
  - 보임 「STEP별로 그릴 공정이 없습니다.」
  - 안 보임 「download_unit_capacity_csv」 (소스 조각)
  - 안 보임 화면 값 `captured_dimensions::unit_capacity_monthly_table`
  - 보임 「집계 수준」 — help · selectbox
  - 보임 「고른 공정만」 segmented_control `unit_capacity_view_mode` — help · segmented_control
- [ ] 카드의 「표시 방식」 이 본문 표를 바꾸고, 대당 Capa 탭이 열린 회차에만 서며, 값은 남는다. — `tests/test_reference_data_page.py::test_the_card_view_mode_switches_the_table_and_belongs_to_its_tab` · 확신 하
  - 보임 「STEP_SEQ」 (소스 조각) — session_state
  - 안 보임 「STEP_SEQ」 (소스 조각) — session_state
  - 안 보임 「unit_capacity_view_mode」 — segmented_control
  - 같음 「STEP별」 segmented_control `unit_capacity_view_mode` — value · segmented_control · sidebar
- [ ] 적용하지 않은 편집이 남은 종류 단추 옆에 점이 찍힌다(일수 · 효율 — 표마다 따로). 편집이 없으면 아무 단추에도 없다. — `tests/test_reference_data_page.py::test_the_edited_tab_gets_a_pending_dot` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 표시명 프로필이 없는 표는 양식 이름과 화면 이름이 같아 그 풍선을 달지 않는다. — `tests/test_reference_data_page.py::test_the_paste_field_has_no_rename_tooltip_without_display_names` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 붙여넣기 완료 문구는 표마다 맞는 말이다(결함 5). — `tests/test_reference_data_page.py::test_the_paste_notice_says_what_happened_to_the_cleared_cells` · 확신 하
  - 보임 「값이 지워진 칸 1개는 측정률 1.0 으로 계산합니다」 — value
  - 안 보임 「계산에서 빠집니다」 — value
  - 보임 「빈칸 1개는 0 대로 저장했습니다」 — value
  - 안 보임 「빈칸」 — value
  - 안 보임 「지워진 칸」 — value
- [ ] 글 칸 · 양식 칸은 화면이 부르는 이름이고(UI-CON-02) 내려받는 파일 이름은 원본 표 그대로다. — `tests/test_reference_data_page.py::test_the_paste_window_uses_the_screen_name_but_the_file_keeps_the_table_name` · 확신 하 · 규칙 UI-CON-02
  - 앞이 같음 「RQ_EQP_OWN_」 — file_name
  - 끝이 같음 「.csv」 (소스 조각) — file_name
- [ ] 공정을 고르지 않은 값 칸의 「전체 N공정」 은 STEP 뷰에서 거짓말이 된다 — 고르라고 한다. — `tests/test_reference_data_page.py::test_the_process_filter_placeholder_follows_the_view` · 확신 하
  - 같음 「전체 2공정」 button `FIELD_KEY` — label · button · sidebar
  - 같음 「공정을 선택하세요」 button `FIELD_KEY` — label · button · sidebar
- [ ] 「변경사항 적용」 다음 회차에 사이드바는 방금 적용한 표를 「적용 전 편집」으로 세지 않는다. — `tests/test_reference_data_page.py::test_the_sidebar_does_not_count_the_table_just_applied_as_pending` · 확신 하
  - 보임 「RQ_UPEH」 (소스 조각) — test_month_updates · session_state
- [ ] 수는 도구 막대 「적용 전 (n)」 과 같은 칸 수다 — 한 표에서 여러 칸을 고쳐도 다 센다. — `tests/test_reference_data_page.py::test_the_step_popup_counts_the_cells_it_drops_not_the_tables` · 확신 하
  - 보임 「적용 안 한 편집 2개 버림 · UPEH」 — value · caption
- [ ] 「STEP 추가·삭제」 는 여덟 팝업(U5)에 들지 않아 같은 열림 칸으로 페이지가 부른다 — 여는 회차는 앱 전체이고, 호스트는 그 값을 지우지 않고 빈 자리만 쓴다. — `tests/test_reference_data_page.py::test_the_step_popup_still_opens_with_a_page_round` · 확신 하
  - 같음 화면 값 `reference_data_open_dialog` = `step`
- [ ] STEP 을 더하거나 빼면 UPEH·측정률 표의 행이 바뀌어 그 표의 편집이 버려진다. 팝업이 먼저 말하고, 더한 뒤에는 그 표들의 초안이 사라지며 알림이 무엇을 버렸는지 남긴다. 다른 표(일수)의 초안은 남는다. — `tests/test_reference_data_page.py::test_the_step_popup_warns_before_it_drops_unapplied_upeh_edits` · 확신 하
  - 안 보임 warning — warning
  - 보임 「적용 안 한 편집 2개 버림 · UPEH · Lot측정률」 — value · caption
  - 보임 「「변경사항 적용」」 — help · button · label
  - 같음 「P100 · P200」 차례 — button · text_input · label
  - 보임 「UPEH·Lot측정률 표의 적용하지 않은 편집은 버렸습니다」 — value · button · text_input · label
- [ ] STEP 구성은 공용 공정 칸을 잇지 않는다 — 그 종류에서는 값 칸이 서지 않는다. — `tests/test_reference_data_page.py::test_the_step_view_does_not_follow_the_shared_process` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 공정은 조회 조건 패널의 공용 공정 값 칸이고 공정 밖 필터 · 「상세」 는 「표 조건」 카드다. 거를 칸이 공정뿐인 표(일수)에는 카드가 서지 않는다 — 빈 카드를 두지 않는다. — `tests/test_reference_data_page.py::test_the_table_filters_and_the_overview_detail_live_in_the_sidebar_card` · 확신 하
  - 안 보임 multiselect — multiselect · sidebar
  - 안 보임 multiselect — multiselect · main
  - 같음 「capa_run_rate_editor_filter_양산구분」 차례 — multiselect · sidebar
  - 안 보임 toggle — toggle · sidebar
  - 안 보임 toggle — toggle · main
- [ ] UPEH 그리드의 월 칸 머리 풍선(`valueHelp`)은 Main 행 UPEH · MI 행 「ST(분)」 를 밝히고, 값은 유효숫자 여섯 자리로 다룬다 — 0.01분보다 작은 MI 의 ST 가 0 으로 잘리지 않는다. 다른 표에는 풍선이 없다(한 칸에 행마다 다른 값이 드는 표만 밝힌다). — `tests/test_reference_data_page.py::test_the_upeh_editor_names_st_minutes_and_keeps_small_values` · 확신 하
  - 같음 「RQ_UPEH」 — table
  - 보임 「ST(분)」
  - 보임 「Main」 (소스 조각)
  - 같음 「sig」 — kind · fmt
  - 같음 「Area_Name」 — name
  - 같음 화면 값 `cells` = `{key: {'202608': 0.000123}}`
- [ ] `표시 방식`(공정별·STEP별)은 집계 수준과 함께 `표 조건` 카드에 선다. — `tests/test_reference_data_page.py::test_the_view_mode_and_the_filters_sit_in_the_card` · 확신 하
  - 같음 「unit_capacity_view_mode」 차례 — segmented_control · sidebar
  - 안 보임 segmented_control — segmented_control · main
  - 안 보임 multiselect — multiselect · sidebar
  - 보임 「unit_capacity_detail_level」 — selectbox · sidebar
- [ ] PKG 의 Buffer 가 아닌 행은 고칠 것이 없다. 대당 Capa 알림 건수(`ST-15`)에 섞이면 안 되고, 규칙 안내는 알림 단계의 따로 된 알림(`ST-21`)이다. — `tests/test_reference_data_page.py::test_uncounted_pkg_rows_are_a_notice_not_a_capacity_warning` · 확신 하
  - 안 보임 warning — warning
  - 보임 「4건을 제외했습니다(부하량 발생 3건)」 — full · alert
  - 같음 「ST-21」 — code · alert
  - 같음 「info」 — level · alert
  - 같음 「P600」 차례 — alert
  - 안 보임 「P600」 (소스 조각) — alert
- [ ] 필터를 만지지 않은 적용은 예전과 같아야 한다. — `tests/test_reference_data_page.py::test_unfiltered_editor_apply_saves_the_same_rows_as_before` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 조건 카드는 열린 탭 것만 선다. 닫힌 동안 위젯은 없어도 선택은 `persist_state` 로 남는다. 공정은 세 탭이 같이 쓰는 공용 공정 칸이라 탭을 옮겨도 그대로 걸린다. — `tests/test_reference_data_page.py::test_unit_capacity_controls_keep_their_choice_across_tabs` · 확신 하
  - 같음 화면 값 `captured_processes::unit_capacity_monthly_table` = `['Process-B']`
  - 안 보임 「unit_capacity_detail_level」 — selectbox
  - 안 보임 「download_unit_capacity_csv」 (소스 조각)
  - 같음 「Process\-B」 button `FIELD_KEY` — label · button · sidebar
  - 같음 「공정」 selectbox `unit_capacity_detail_level` — value · selectbox
- [ ] UPEH 적용 검사는 **적용 전 활성 시나리오**와 맞댄다(결함 1). — `tests/test_reference_data_page.py::test_upeh_apply_after_a_step_add_checks_against_the_active_scenario` · 확신 하
  - 같음 「P100 · P200」 차례
- [ ] 부하 예외 선언 판을 읽지 못해도(파일 잠금 — 선언 저장 뒤 공용 프로필이 빗나간 회차) 화면이 멈추지 않고 같은 「데이터 Error」 마크(`SC-02`)이고 리비전 표는 남는다. 판을 모르니 센 「계산」 글은 버린다 — 다음에 읽은 판으로 다시 센다. — `tests/test_scenario_input_check.py::test_a_declaration_read_failure_is_the_same_mark_and_drops_the_counted_labels` · 확신 하
  - 다름 「— · none」 차례
  - 안 보임 「계산 멈춤」
- [ ] Capa 시나리오 탭이 닫힌 회차에도 그 본문은 그린다 — 그 회차의 「점검」 칸은 세지 않는다. — `tests/test_scenario_input_check.py::test_a_hidden_tab_draws_the_table_without_counting` · 확신 하
  - 손으로 봄 — 못 푼 기대 `CHECKS_KEY`(코어 글을 풀지 못함)
- [ ] 누른 회차에 함께 닿은 고름이 그린 리비전과 다르면 아무것도 하지 않고 단추 곁에 알린다. — `tests/test_scenario_input_check.py::test_a_press_after_another_pick_does_nothing` · 확신 하
  - 같음 화면 값 `active_persisted_revision_id` = `base`
- [ ] 누른 줄의 리비전 — 목록이 다른 시나리오를 「상세」 칸에 연 채여도 누른 회차에 「점검」 칸을 열고(탭 길 마지막 칸은 콜백이 연다) 그 시나리오 · 리비전을 고른다(최신도 올라와 있는 것도 아닌 리비전이어도 고름 씨앗이 덮지 않는다). 「점검」 칸이 서지 않는 회차에 남은 대상은 꺼내지 않고(다음 앱 전체 회차 앞에서 알림 칸이 버린다 — `test_alert_center`), 한 번 쓴 뒤에는 사용자가 고른 줄이 이긴다. — `tests/test_scenario_input_check.py::test_a_pressed_target_is_picked_when_the_check_side_shows` · 확신 하
  - 같음 화면 값 `scenario_list_check_target` = `(scenario_id, target)`
  - 안 보임 화면 값 `scenario_list_check_target`
  - 같음 화면 값 `active_persisted_revision_id` = `base`
  - 앞이 같음 「됨 · 확인 」
- [ ] 점검을 읽지 못하면 「데이터 Error」 마크(`SC-02`)이고 리비전 표는 남는다 — 다른 리비전을 고를 수 있다. — `tests/test_scenario_input_check.py::test_a_read_failure_is_the_data_error_mark_and_the_table_stays` · 확신 하
  - 손으로 봄 — 못 푼 기대 `CHECKS_KEY`(코어 글을 풀지 못함)
  - 안 보임 「계산 멈춤」
- [ ] 고르지 않은 리비전은 「—」 이고, 고르면 그 회차에 「됨 · 확인 n」 이 선다. 다른 리비전으로 옮겨도 이 세션에서 센 글은 남는다(시안 ga-stop). — `tests/test_scenario_input_check.py::test_a_revision_turns_from_dash_to_its_count_when_picked_and_keeps_it` · 확신 하
  - 같음 「— · none」 차례
  - 앞이 같음 「됨 · 확인 」
  - 같음 「check」
  - 같음 「됨 · done」 차례
  - 보임 「행 보기」 (조건부) — label · button
  - 보임 「그 화면으로」 (조건부) — label · button
- [ ] 「계산」 칸 글은 그 글을 센 부하 예외 선언 판에서만 산다 — 선언은 리비전 없이 셈을 바꾸므로 (2026-11-22 답 Q3 (가)) 선언을 저장하면(공용 프로필 비우기 뒤) 센 글을 모두 버리고 고른 리비전부터 새 판으로 다시 센다. 고르지 않은 리비전은 다시 「—」 다. — `tests/test_scenario_input_check.py::test_a_saved_route_exception_declaration_drops_the_counted_labels` · 확신 하
  - 같음 「— · none」 차례
- [ ] 경고를 낸 뒤 보관 · 삭제된 시나리오의 경고 줄을 누르면 조용히 버린다 — 연 시나리오 · 고름은 그대로다(Alarm 줄은 이 탭 저장소에 남아 그 사이 시나리오가 사라질 수 있다). — `tests/test_scenario_input_check.py::test_a_warning_target_for_a_gone_scenario_is_dropped` · 확신 하
  - 안 보임 화면 값 `scenario_list_check_target`
- [ ] 같은 경고 줄을 다시 누르면 그 사이 고른 리비전에서 다시 그 줄의 리비전으로, 앞 경고 줄을 누르면 그 줄의 리비전으로 간다 — 줄이 대상을 들고 다닌다(2026-11-11 다음 배포 물음 보드 F4 뒤 (a)). 누르지 않고 손으로 연 「점검」 칸은 연 시나리오 · 고름을 그대로 둔다 — 경고를 냈다고 세션에 남는 것이 없다(저장 · 지정 · 복제 · 자동 갱신 시험이 본다). — `tests/test_scenario_input_check.py::test_each_press_picks_its_own_rows_revision_and_a_hand_opened_check_moves_nothing` · 확신 하 · 규칙 UI-NAV-01
  - 안 보임 화면 값 `scenario_list_check_target`
- [ ] 올라와 있는 리비전의 「그 화면으로」 — 불러오지 않고 도착 탭을 기억 칸에 적고 옮김을 대기한다(옮기는 것은 `app.py`). 풍선이 없다. — `tests/test_scenario_input_check.py::test_go_on_the_loaded_revision_remembers_the_tab_and_queues_the_switch` · 확신 하
  - 같음 「고른 리비전을 불러온 뒤 엽니다.」 — help · button
  - 같음 화면 값 `page_tabs_queued_switch` = `CALCULATION_RESULT.path`
- [ ] 미저장 편집이 있으면 불러오지 않고 사이드바 시나리오 팝업이 그 리비전으로 묻는다 — 옮기지 않는다. — `tests/test_scenario_input_check.py::test_go_over_unsaved_edits_asks_in_the_sidebar_popup` · 확신 하
  - 같음 화면 값 `active_persisted_revision_id` = `base`
- [ ] 「점검」 을 보며 다른 시나리오 줄을 열어도 칸이 남는다(결정 16) — 그 시나리오의 리비전을 이어 센다. — `tests/test_scenario_input_check.py::test_opening_another_row_keeps_the_check_panel` · 확신 하
  - 같음 「점검」 segmented_control `SIDE_KEY` — value · segmented_control
  - 같음 「됨」
  - 보임 「등록 때 뺀 원천 행」
  - 보임 「—」
- [ ] 「행 보기」 는 앞 칸 · 앞 행과 「앞 n행 · 전체 m행」 · 넓게 보기 · CSV 를 펼친다. 「넓게 보기」 는 화면 팝업 호스트 하나로 열리고, 그 칸이 그 단추를 그리는 동안 남는다. — `tests/test_scenario_input_check.py::test_rows_open_in_place_and_the_wide_view_opens_on_the_page_host` · 확신 하 · 규칙 UI-CON-01
  - 같음 「행 접기」 button `input_check_rows_capacity` — label · button
  - 앞이 같음 「앞 」
  - 보임 「· 전체 」
  - 같음 「생산계획년월 · 공정 · 양산구분 · 제품정보 · 제외사유」 차례 — columns · value · dataframe
  - 보임 「효율(CAPA_RUN_RATE) 0 이하」 — value · dataframe
  - 같음 「tertiary · 」 차례 — download_button
  - 같음 「input_check_wide」 — session_state
- [ ] 오른쪽 칸은 다섯이고 「점검」 은 「상세」 다음이다. 「상세」 칸에서 리비전을 골라도 세지 않고 (UI-PRF-01), 「점검」 칸이 열린 회차에 고른 리비전 하나만 센다. — `tests/test_scenario_input_check.py::test_the_check_panel_is_the_second_of_five_and_counts_only_when_open` · 확신 하 · 규칙 UI-PRF-01
  - 같음 「상세 · 점검 · 저장 전 변경 · 공식 이력 · 보관함」 차례
  - 손으로 봄 — 못 푼 기대 `CHECKS_KEY`(코어 글을 풀지 못함)
  - 같음 「checks」 — mode
  - 같음 「됨 · done」 차례
  - 앞이 같음 「r」
  - 보임 「· 전체 기간 」
  - 보임 「규칙대로 셈에서 뺀 것」 — label · button
- [ ] 「등록 때 뺀 원천 행」 의 「그 화면으로」 는 같은 화면 DB 등록 탭이다 — 탭만 바꾸고 불러오지 않는다. — `tests/test_scenario_input_check.py::test_the_db_registration_group_switches_the_tab_on_this_page` · 확신 하
  - 같음 화면 값 `scenario_management_tabs` = `:material/cloud_download: DB 등록`
  - 같음 화면 값 `active_persisted_revision_id` = `base`
- [ ] 경고 줄이 들고 갈 대상 — 쓴 리비전을 알면 그 리비전, 모르면(빠른 둘째 누름이 이어받은 회차 따위) None 이라 갈 곳만 남는다. 어느 쪽이든 세션에는 아무것도 적지 않는다 — 누를 때만 알림 칸이 적는다(2026-11-11 다음 배포 물음 보드 F4 뒤 (a)). — `tests/test_scenario_input_check.py::test_the_goto_target_rides_on_the_row_only_when_the_revision_is_known` · 확신 하
  - 같음 화면 값 `known` = `{'kind': CHECK_TARGET_KIND, 'scenario': 'S', 'revision': 'R'}`
  - 같음 화면 값 `unknown` = `None`
  - 같음 화면 값 `written` = `['known', 'unknown']`
  - 같음 「scenario_list_check_target」
- [ ] 부하 예외 선언 두 묶음도 다른 묶음과 같은 줄로 선다 — 「행 보기」 로 펼친 표는 공정 표시명, 「그 화면으로」 는 없고, 「넓게 보기」 · CSV 가 선다. 바꾼 경로 표는 손으로 지은 결과 행이다(시드의 WF Core 경로는 바탕이 없어 바꾼 줄이 없다). — `tests/test_scenario_input_check.py::test_the_route_exception_groups_open_into_label_tables_without_a_go_button` · 확신 하
  - 안 보임 「input_check_go_…」 (틀) — button
  - 같음 「공정」 차례 — columns · value · dataframe
  - 같음 「DEMO 없는 표시명」 차례 — value · dataframe
  - 같음 「생산계획년월 · 공정 · 제품정보 · WF 구분 · 부하량」 차례 — columns · value · dataframe
  - 같음 「…:0」 (틀) — session_state
  - 보임 「r1 · …」 (틀)
- [ ] 규칙 줄을 펼치면 표마다 굵은 캡션 소제목 하나 — 이름보다 크지 않고, 수는 부제와 표 아래 「전체 m행」 에만 있다(UI-TXT-07). — `tests/test_scenario_input_check.py::test_the_rules_row_opens_into_small_subheadings_without_counts` · 확신 하 · 규칙 UI-TXT-07
  - 보임 「**PKG Buffer 밖**」
  - 안 보임 「PKG Buffer 밖」 — value · markdown
  - 보임 「앞 2행 · 전체 2행」
- [ ] 부가 설명 글의 풍선(`caption_help`)은 준 줄에만 선다 — 부가 설명이 없으면 풍선도 서지 않는다(자리 글은 값 · 표지만이고 그 뜻은 풍선 — 설계 규칙 UI-TXT-04). — `tests/test_table_toolbar.py::test_the_heading_caption_carries_its_balloon_only_when_given` · 확신 하 · 규칙 UI-TXT-04
  - 손으로 봄(위 문장으로)
- [ ] 표 제목 줄(`table_heading_row`)은 곁에 맨 CSV 단추(35px) · 「내려받기 ▾」 메뉴(28px) · 「표시 범위」 칸 무엇이 서든 35px 하나다 — 산출 결과 탭을 오가거나 소요대수 「상세」 를 켜고 끌 때 표 윗선이 그대로다(2026-11-11 다음 배포 물음 보드 C9 뒤 (나)). 높이는 줄 key 접두어로 걸고 서식은 메뉴 높이와 같은 앱 전체 서식 한 `st.html` 에 한 번 싣는다. 메뉴는 28px 그대로다. — `tests/test_table_toolbar.py::test_the_heading_row_is_one_height_whatever_stands_beside` · 확신 하 · 규칙 UI-PRF-03
  - 손으로 봄 — 못 푼 기대 `TABLE_HEADING_ROW_HEIGHT_PX`(코어 글을 풀지 못함)
  - 손으로 봄 — 못 푼 기대 `DOWNLOAD_MENU_HEIGHT_PX`(코어 글을 풀지 못함)
  - 같음 「<style>[class*="st-key-table_heading_row_"] { min-height: …px; }</style>」 (틀) (소스 조각)
  - 안 보임 「st-key-download_menu_」
- [ ] 「내려받기 ▾」 메뉴 하나에 CSV 여럿(넘긴 차례) → 엑셀 칸(필요 단축 일정 CSV 줄 — CSV 셋 · 진척 비교 CSV 와 「진척 보고」, 2026-11-29 사용자 답). 기본 높이 메뉴(`compact=False` — 이웃이 기본 높이 팝오버인 줄, 설계 규칙 UI-CON-01)도 같은 꼴이고 CSV 가 없으면 엑셀 칸만 선다. — `tests/test_table_toolbar.py::test_the_menu_holds_many_csvs_then_the_excel_slot` · 확신 하 · 규칙 UI-CON-01
  - 같음 「보고」 — menu_report · label
- [ ] 28px 메뉴(`compact`)는 접두어로 시작하는 key 만, 기본 높이 메뉴는 접두어가 든 key 를 받지 않는다 — 높이 서식(`DOWNLOAD_MENU_STYLE`)이 key 글자로 걸리기 때문이다. — `tests/test_table_toolbar.py::test_the_menu_key_follows_its_height` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-LAY-03
  - 보임 「download_menu_」 (소스 조각) — exception
- [ ] 한 쌍의 꼴 — 부르는 쪽 줄에 「내려받기 ▾」 메뉴 하나, 그 안에 CSV 단추 → 「시트 엑셀」 칸 (2026-11-10 답 Q2-7). 시트를 나중에 채워도(공정 Capa 상세 — 제품 행 표를 받은 뒤) 같은 자리 · 꼴이고, CSV 가 없으면 묶을 것이 없어 메뉴 없이 엑셀 칸만 줄에 선다. — `tests/test_table_toolbar.py::test_the_pair_is_one_download_menu_on_the_callers_row` · 확신 하 · 규칙 UI-LAY-11
  - 손으로 봄(위 문장으로)
- [ ] 줄에 선 「내려받기 ▾」 메뉴(또는 CSV 가 없어 메뉴 없이 선 「시트 엑셀」 칸)의 높이는 네 자리(공정 Capa 상세 · 산출 결과 · Static 대비 일정 · 호기 목록) 모두 28px 하나다 — 높이는 `render_download_pair` 가 메뉴 · 칸에 다는 key 접두어로 걸고, 서식은 `app.py` 가 매 회차 보내는 앱 전체 서식에 한 번 싣는다(2026-11-11 남은 물음 보드 C9). 부르는 자리는 제 높이 서식을 두지 않는다. — `tests/test_table_toolbar.py::test_the_pair_menu_height_is_one_value_from_the_pair_helper` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-LAY-03
  - 손으로 봄 — 못 푼 기대 `DOWNLOAD_MENU_HEIGHT_PX`(코어 글을 풀지 못함)
  - 앞이 같음 「<style>[class*="st-key-download_menu_"] button」 (소스 조각)
  - 보임 「height: …px;」 (틀) (소스 조각)
  - 같음 「download_menu_download_unit_capacity_csv」
  - 앞이 같음 「download_menu_」
  - 안 보임 「SHEET_CSV_STYLE」 (소스 조각)
  - 안 보임 「min-height: 28px; height: 28px」 (소스 조각) (조건부)
- [ ] (the pair refuses a menu key outside the prefix) — `tests/test_table_toolbar.py::test_the_pair_refuses_a_menu_key_outside_the_prefix` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-LAY-03
  - 보임 「download_menu_」 (소스 조각) — exception

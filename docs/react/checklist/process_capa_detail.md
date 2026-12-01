# 화면별 점검표 — 공정 Capa 상세 (`process_capa_detail`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/process_capa_detail.py` · 주소 `process_capa_detail`
- 항목 189(확신 상 16 · 중 97 · 하 76) · 화면에서 찾을 것이 있는 항목 122 · 손으로 볼 항목 45 · 찾을 것 541(화면 글 · 요소 440)
- 기계용: [`process_capa_detail.json`](process_capa_detail.json)

## UI-CON-01 · 새로 넣는 단추는 이웃과 같은 꼴(일체감)

> 판단: 이 단추만 다른 부품에서 왔나? 그렇다면 글꼴을 물려받았나?

- [ ] 「시트 CSV」 · 「시트 엑셀」 은 「조회 결과 · 표시」 전환 줄 오른쪽 끝의 「내려받기 ▾」 메뉴 하나다 — 시트 위에 단추가 따로 한 줄을 차지하지 않는다(2026-11-09 사용자 보드 T3 · 2026-11-10 답 Q2-7 꼴, 시트 엑셀 넓히기 2). 호기 목록에는 시트 내려받기가 없고 목록 아래 제 메뉴(CSV · 시트 엑셀)다. — `tests/test_availability_gap_panel.py::test_the_sheet_downloads_are_one_menu_on_the_switch_row` · 확신 중 · 규칙 UI-CON-01, UI-PRF-03
  - 같음 「시트 CSV · 시트 엑셀」 차례 — label
  - 같음 「내려받기」 — label · popover
  - 같음 「download_equipment_gap_sheet_csv · download_equipment_gap_sheet_xlsx」 차례 — popover
  - 앞이 같음 「download_menu_」
  - 같음 「CSV 다운로드 · 시트 엑셀」 차례 — label
  - 같음 「download_equipment_gap_unit_list_csv · download_equipment_gap_unit_list_xlsx」 차례 — popover

## UI-CON-03 · 같은 역할은 같은 꼴

> 판단: 이 상자는 옆 상자와 모양 · 차례가 같은가? 다르면 그 까닭이 선언에 있나 — 한 화면의 공간 때문이라면 다르게 두지 않는다.

- [ ] 줄 끝 풍선은 마지막 전환과 작은 간격의 한 칸이다 — 전환끼리는 넓게 띄워도 풍선이 따로 떠 보이지 않게 Main 머리 줄의 줄 끝 풍선과 같은 간격이다(설계 규칙 UI-CON-03). — `tests/test_availability_gap_panel.py::test_the_row_help_shares_a_small_gap_cell_with_the_last_switch` · 확신 중 · 규칙 UI-CON-03
  - 손으로 봄(위 문장으로)

## UI-DAT-10 · 화면은 표시명, 파일은 원본

> 판단: 이 이름은 사람이 읽나, 파일로 돌아오나?

- [ ] `EQ-08` 은 전문만 화면 꼴(계산 멈춤 예시 행이 공정 표시명 — 2026-11-11 입력 점검 검토 보드 F7 (나))이고 「원본 오류」 칸과 지문은 표시명 없는 원문이다 — 표시명만 고쳐도 알림이 다시 서지 않는다(설계 규칙 UI-NTF-04 · UI-DAT-10). — `tests/test_availability_gap_panel.py::test_the_static_error_detail_and_fingerprint_stay_the_original_text` · 확신 중 · 규칙 UI-DAT-10, UI-NTF-04
  - 끝이 같음 「— 예시 27.04 표시-A 양산」 — full
  - 끝이 같음 「— 예시 27.04 표시-B 양산」 — full
  - 끝이 같음 「— 테스트 조회 실패」 — full

## UI-DAT-12 · 표의 % 칸은 소수 둘째 자리 고정 · 한 도우미

> 판단: 이 표의 % 칸이 줄마다 같은 자릿수인가? 새 % 칸을 도우미 밖 꼴(`format="percent"` · 100 배 한 열 + 「%%」)로 적었나?

- [ ] 세 결과 가운데 고른 것만 그린다. 그림·시트·교차검증의 설비 일정 기준 가용은 같은 환산 값이다 (EQ-1 환산비 1.5 — 기존보유 3 + 1.5 = 4.5). — `tests/test_availability_gap_panel.py::test_only_the_selected_result_is_drawn_and_counts_keep_their_axes` · 확신 중 · 규칙 UI-DAT-12
  - 같음 「가용대수 비교」 segmented_control `equipment_gap_result_view_v1` — value · segmented_control
  - 안 보임 dataframe — dataframe
  - 같음 「−1.50」 — text · annotations · layout · plotly_chart
  - 수 dataframe = `1` — dataframe
  - 같음 「Die Attach」 — value · dataframe
  - 같음 「%+.1f%%」 — dataframe
  - 같음 「60.0%」 차례 — dataframe
  - 같음 「45.0%」 차례 — dataframe
  - 같음 「10」 차례 — dataframe
  - 같음 「4.5」 차례 — dataframe
  - 같음 「Die Attach」 selectbox `equipment_gap_process_filter_v1` — value · selectbox

## UI-LAY-03 · 대상의 조작은 대상 곁에

> 판단: 이 단추를 누르려고 데이터에서 눈을 떼고 스크롤해야 하나?

- [ ] 단추를 표에서 떼어 페이지 끝에 두지 않는다(설계 규칙 UI-LAY-03) — 표 도구 줄이 캔버스보다 먼저 서고 CSV 는 그 줄의 끝, 곧 첫 그림 앞이다. — `tests/test_process_capa_detail_page.py::test_the_unit_csv_stands_on_the_tool_row_above_the_canvas` · 확신 중 · 규칙 UI-LAY-03
  - 같음 「내려받기」 — label
  - 같음 「process_detail_units_csv · process_detail_sheet_xlsx」 차례
  - 같음 「이 공정 단축 일정 CSV · 시트 엑셀」 차례 — label
  - 손으로 봄 — 못 푼 기대 `DOWNLOAD_STYLE`(코어 글을 풀지 못함)

## UI-LAY-10 · 빈 자리도 먼저 세운다

> 판단: 이 칸이 비어 있을 때 무엇이 들어올 자리인지 보이나?

- [ ] 고른 칸은 범위 지문과 함께 남는다. 공정을 바꾸면 지난 칸은 무시한다 — 다른 공정의 같은 자리 칸을 열지 않는다. — `tests/test_availability_gap_panel.py::test_a_click_does_not_follow_the_table_into_another_scope` · 확신 중 · 규칙 UI-LAY-10, UI-TXT-01
  - 보임 「칸을 누르면 근거가 여기에 뜹니다」 — help · markdown · value
  - 보임 「고른 칸이 없습니다.」 — value · caption

## UI-LAY-11 · 표 위 작업 줄은 기준 창에서 한 줄

> 판단: 기준 창(4장)에서 이 작업 줄이 한 줄인가? 아니면 뺄 같은 일 단추 · 메뉴로 묶을 드문 단추 · 줄일 이름이 남았나?

- [ ] 「비가동 기준」 고르기는 ③ 이 펼쳐진 동안만 서고(④ 보기와 같은 꼴), 접힌 동안에도 고른 값은 이 세션에 남아 다시 펴면 그대로이고 시트 엑셀 머리 값도 따른다. 두 고르기(비가동 기준 · ④ 보기)는 보이는 캡션 없이 서고 뜻은 선 것 가운데 마지막 고르기와 한 칸인 ⓘ 하나다(2026-11-12 남은 물음 보드 ③-2 (가) — 줄이는 차례, UI-LAY-11 · UI-TXT-02). 숨긴 라벨은 뜻 있는 이름이다(UI-LAY-13). 「분류」 는 캡션과 한 칸이라 함께 줄을 넘는다. — `tests/test_process_capa_detail_page.py::test_the_basis_picker_follows_the_effect_section_and_the_two_pickers_share_one_info_mark` · 확신 중 · 규칙 UI-LAY-11, UI-LAY-13, UI-TXT-02
  - 같음 「process_detail_downtime_basis」 차례
  - 안 보임 「비가동 기준」 — value · caption
  - 안 보임 「④」 — value · caption
  - 같음 「비가동 기준」 segmented_control `process_detail_downtime_basis` — label · segmented_control
  - 같음 「④ 단축 보기」 segmented_control `process_detail_units_view` — label · segmented_control
  - 보임 「Static · 일정」
  - 보임 「전체 · 단축 필요만」
  - 보임 「비가동대수를 ① Static 가용대수에서 뺄지, ② 일정 가용대수에서」
  - 수 caption = `1` — caption · help
  - 같음 화면 값 `process_detail_downtime_basis` = `schedule`
  - 안 보임 「비가동 기준」
  - 같음 「schedule」 segmented_control `process_detail_downtime_basis` — value · segmented_control
  - 같음 「일정」

## UI-LAY-12 · 같은 일을 하는 단추는 한 화면에 하나

> 판단: 이 단추를 걷어도 같은 화면의 다른 자리에서 같은 대상에 같은 결과를 낼 수 있나? 그렇다면 대상 곁 하나만 남긴다.

- [ ] KPI 아래에 「다음 화면 · 일정 n개월 — 필요 단축 일정」 줄이 없다(2026-11-10 보드 c2-picked). 일정 부족 달이 있는 공정에도 맨 아래 링크가 선다 — 근거 패널의 그 달 단추가 서지 않는 달을 보고 있어도 길이 남는다(2026-11-10 답 Q2-8 — 설계 규칙 UI-LAY-12 예외). 내려받기 둘은 그대로다. — `tests/test_process_capa_detail_page.py::test_the_kpi_has_no_next_screen_row_and_the_closing_link_stands_on_a_short_process` · 확신 중 · 규칙 UI-LAY-12
  - 안 보임 「개월 — 」 — label · button
  - 같음 「이 달 일정 부족 — 필요 단축 일정」 button `process_detail_evidence_open_shortening` — label · button

## UI-LAY-13 · 페이지 상단을 비워 본문 핵심이 탭 줄 바로 아래에 선다

> 판단: 화면 탭 줄 아래 첫 칸이 이 화면의 핵심 내용인가? 아니라면 그 칸은 칩 · 안내 · 값 · 단추 · 라벨 · 빈 틈 가운데 무엇이고, 늘 보여야 하면 머리 띠 · 탭 표지로, 아니면 위 갈 곳 가운데 어디로 가나?

- [ ] 「비가동 기준」 고르기는 ③ 이 펼쳐진 동안만 서고(④ 보기와 같은 꼴), 접힌 동안에도 고른 값은 이 세션에 남아 다시 펴면 그대로이고 시트 엑셀 머리 값도 따른다. 두 고르기(비가동 기준 · ④ 보기)는 보이는 캡션 없이 서고 뜻은 선 것 가운데 마지막 고르기와 한 칸인 ⓘ 하나다(2026-11-12 남은 물음 보드 ③-2 (가) — 줄이는 차례, UI-LAY-11 · UI-TXT-02). 숨긴 라벨은 뜻 있는 이름이다(UI-LAY-13). 「분류」 는 캡션과 한 칸이라 함께 줄을 넘는다. — `tests/test_process_capa_detail_page.py::test_the_basis_picker_follows_the_effect_section_and_the_two_pickers_share_one_info_mark` · 확신 중 · 규칙 UI-LAY-11, UI-LAY-13, UI-TXT-02
  - 같음 「process_detail_downtime_basis」 차례
  - 안 보임 「비가동 기준」 — value · caption
  - 안 보임 「④」 — value · caption
  - 같음 「비가동 기준」 segmented_control `process_detail_downtime_basis` — label · segmented_control
  - 같음 「④ 단축 보기」 segmented_control `process_detail_units_view` — label · segmented_control
  - 보임 「Static · 일정」
  - 보임 「전체 · 단축 필요만」
  - 보임 「비가동대수를 ① Static 가용대수에서 뺄지, ② 일정 가용대수에서」
  - 수 caption = `1` — caption · help
  - 같음 화면 값 `process_detail_downtime_basis` = `schedule`
  - 안 보임 「비가동 기준」
  - 같음 「schedule」 segmented_control `process_detail_downtime_basis` — value · segmented_control
  - 같음 「일정」

## UI-NTF-02 · 상태 경고는 자리에 세우지 않는다

> 판단: 이 글은 조건이 사라지면 같이 사라지나? 그렇다면 상태다 — 알림으로. 고칠 입력이 다른 화면이면 그 줄이 그 화면을 열고, 전문만 읽어도 어느 화면의 일인지 아나?

- [ ] 정리 줄에 늘 서던 「사용기준 제외 n대 · 일정 미정 · 오늘이 든 달 · 단축은 Static 을 바꾸지 않음」 글은 걷었다 — 사용기준 제외 대수는 상태 알림(`PD-04` — 알림창 · Alarm)이고, 단축이 바꾸는 숫자는 Guide 「단축 목표와 대책」 이 적는다(산출 근거 머리는 접는 상자라 풍선이 없다 — 2026-11-12 시안 카드 k-c5 「잃는 것」 · 설계 규칙 UI-TXT-01 · 04 · UI-NTF-02). — `tests/test_process_capa_detail_page.py::test_units_left_out_by_usage_basis_raise_an_alert_and_leave_the_closing_row_quiet` · 확신 중 · 규칙 UI-NTF-02, UI-TXT-01
  - 앞이 같음 「사용기준 제외 1대 — 」 — short
  - 보임 「단축 후보에도 들지 않습니다」 — full
  - 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 보임 「단축이 바꾸는 숫자」

## UI-NTF-04 · 확인 · 조치 알림에는 로그 + 복사

> 판단: 이 알림을 받은 사람이 메신저로 넘기면 받는 쪽이 원인을 찾을 수 있나?

- [ ] `EQ-08` 은 전문만 화면 꼴(계산 멈춤 예시 행이 공정 표시명 — 2026-11-11 입력 점검 검토 보드 F7 (나))이고 「원본 오류」 칸과 지문은 표시명 없는 원문이다 — 표시명만 고쳐도 알림이 다시 서지 않는다(설계 규칙 UI-NTF-04 · UI-DAT-10). — `tests/test_availability_gap_panel.py::test_the_static_error_detail_and_fingerprint_stay_the_original_text` · 확신 중 · 규칙 UI-DAT-10, UI-NTF-04
  - 끝이 같음 「— 예시 27.04 표시-A 양산」 — full
  - 끝이 같음 「— 예시 27.04 표시-B 양산」 — full
  - 끝이 같음 「— 테스트 조회 실패」 — full

## UI-NTF-07 · 반복된 같은 알림은 묶고 그때만 시선을 끈다

> 판단: 이 알림이 1분에 열 번 나면 화면은 어떻게 되나?

- [ ] (the page opens with header kpis canvas and evidence without equipment) — `tests/test_process_capa_detail_page.py::test_the_page_opens_with_header_kpis_canvas_and_evidence_without_equipment` · 확신 중 · 규칙 UI-NTF-07, UI-NTF-08, UI-TXT-07
  - 앞이 같음 「**…**」 (틀)
  - 보임 「설비 일정 없음: 저장본 없음」
  - 같음 「최저 확보율 · 확보 기준 미달 · 부족 원인 · 대책」 차례 — label · metric
  - 같음 「일정 없음」 — value · metric
  - 안 보임 「staticPlot」 (소스 조각)
  - 보임 「① Static 기준」
  - 안 보임 「② 일정 가용」
  - 같음 「산출 근거 · … · …」 (틀)
  - 안 보임 「산출 근거 ·」 — value · markdown
  - 안 보임 「④ 단축 근거」
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 앞이 같음 「공정 Capa 상세 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」 — value · caption
  - 안 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 보임 「process_detail_sheet_xlsx」 (소스 조각) — download_button
  - 안 보임 「process_detail_open_shortening_tab」 — button
  - 같음 「상세 Capa」 차례
  - 같음 「설비 일정 없음: 저장본 없음」
  - 같음 「사이드바에서 HOME」 — value · caption

## UI-NTF-08 · 데이터 때문에 못 그린 자리는 「데이터 Error」 마크

> 판단: 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나?

- [ ] (the page opens with header kpis canvas and evidence without equipment) — `tests/test_process_capa_detail_page.py::test_the_page_opens_with_header_kpis_canvas_and_evidence_without_equipment` · 확신 중 · 규칙 UI-NTF-07, UI-NTF-08, UI-TXT-07
  - 앞이 같음 「**…**」 (틀)
  - 보임 「설비 일정 없음: 저장본 없음」
  - 같음 「최저 확보율 · 확보 기준 미달 · 부족 원인 · 대책」 차례 — label · metric
  - 같음 「일정 없음」 — value · metric
  - 안 보임 「staticPlot」 (소스 조각)
  - 보임 「① Static 기준」
  - 안 보임 「② 일정 가용」
  - 같음 「산출 근거 · … · …」 (틀)
  - 안 보임 「산출 근거 ·」 — value · markdown
  - 안 보임 「④ 단축 근거」
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 앞이 같음 「공정 Capa 상세 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」 — value · caption
  - 안 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 보임 「process_detail_sheet_xlsx」 (소스 조각) — download_button
  - 안 보임 「process_detail_open_shortening_tab」 — button
  - 같음 「상세 Capa」 차례
  - 같음 「설비 일정 없음: 저장본 없음」
  - 같음 「사이드바에서 HOME」 — value · caption

## UI-PRF-03 · 틀 · 자리 · 스크롤은 흔들리지 않는다

> 판단: 이 조작 뒤 사용자가 보던 줄이 그 자리에 있나?

- [ ] 「시트 CSV」 · 「시트 엑셀」 은 「조회 결과 · 표시」 전환 줄 오른쪽 끝의 「내려받기 ▾」 메뉴 하나다 — 시트 위에 단추가 따로 한 줄을 차지하지 않는다(2026-11-09 사용자 보드 T3 · 2026-11-10 답 Q2-7 꼴, 시트 엑셀 넓히기 2). 호기 목록에는 시트 내려받기가 없고 목록 아래 제 메뉴(CSV · 시트 엑셀)다. — `tests/test_availability_gap_panel.py::test_the_sheet_downloads_are_one_menu_on_the_switch_row` · 확신 중 · 규칙 UI-CON-01, UI-PRF-03
  - 같음 「시트 CSV · 시트 엑셀」 차례 — label
  - 같음 「내려받기」 — label · popover
  - 같음 「download_equipment_gap_sheet_csv · download_equipment_gap_sheet_xlsx」 차례 — popover
  - 앞이 같음 「download_menu_」
  - 같음 「CSV 다운로드 · 시트 엑셀」 차례 — label
  - 같음 「download_equipment_gap_unit_list_csv · download_equipment_gap_unit_list_xlsx」 차례 — popover

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 고른 칸은 범위 지문과 함께 남는다. 공정을 바꾸면 지난 칸은 무시한다 — 다른 공정의 같은 자리 칸을 열지 않는다. — `tests/test_availability_gap_panel.py::test_a_click_does_not_follow_the_table_into_another_scope` · 확신 중 · 규칙 UI-LAY-10, UI-TXT-01
  - 보임 「칸을 누르면 근거가 여기에 뜹니다」 — help · markdown · value
  - 보임 「고른 칸이 없습니다.」 — value · caption
- [ ] 설비 일정 기준 칸은 호기 줄(기존보유 줄 포함) — 줄을 더하면 칸. Static 칸은 출처, GAP 칸은 식과 짝 호기다. — `tests/test_availability_gap_panel.py::test_a_clicked_cell_lists_its_units_and_adds_up_to_the_cell` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「기존보유 · 전체 · EQ-1」 차례
  - 같음 「—」 — placeholder · dataframe
  - 안 보임 「공정」 — columns
  - 보임 「보유 7.00 + 대여 −1.00 = 6.00 · 기준정보 가용 6.00」 — value · markdown
  - 보임 「RQ_EQP_OWN」 — value · caption
  - 보임 「GAP 가용 = 설비 일정 4.50 − Static 6.00 = −1.50」 — value · markdown
  - 같음 「음수: 기준정보(약속)가 설비 일정보다 많습니다.  
양수: 설비 일정이 기준정보보다 많습니다.」 (소스 조각) — help · markdown · value
  - 보임 「음수:」
  - 보임 「양수:」
- [ ] 세션이 가정(셋업 실무)이어도 HOME 칸으로 들어온 공정 Capa 상세는 공식이고 줄이 잠긴다. 같은 화면에서 다시 돌아도(◀▶ 와 같은 회차) 공식이고, 그 화면 탭이 열린 채 다른 화면에 갔다 와도 이어 보아 공식이다(2026-10-24 페이지 탭). 탭을 닫고 새로 들어오면 세션을 따른다. — `tests/test_equipment_scenario_screens.py::test_a_home_visit_to_the_detail_stays_official_and_locks_the_row` · 확신 상 · 규칙 UI-TXT-01
  - 같음 화면 값 `process_detail_equipment_basis` = `official`
  - 같음 「운영 일정 · r1 (고정)」 — label
  - 같음 「HOME 칸에서 들어온 방문이라 공식 설비 시나리오로 고정했습니다 — ◀▶ 로 옮겨도 그대로입니다. 사이드바에서 고른 설비 시나리오로 보려면 위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」 차례
  - 보임 「위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」
  - 안 보임 「HOME 칸에서 들어온 방문이라 공식 설비 시나리오로 고정했습니다 — ◀▶ 로 옮겨도 그대로입니다. 사이드바에서 고른 설비 시나리오로 보려면 위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」 — value · caption · sidebar
  - 끝이 같음 「(고정)」 — label
  - 같음 「셋업 실무 · r1」 — label
  - 안 보임 화면 값 `process_detail_equipment_basis`
- [ ] 필요 단축 일정 카드의 「공정 Capa 상세에서 근거 보기」 — 주소 인자로 받은 그 카드의 목표·기간·대수로 출처 띠를 내고, 접어 둔 ③ 을 다시 편다. 「← 필요 단축 일정」 은 그 공정을 강조해 돌아간다. — `tests/test_process_capa_detail_page.py::test_a_shortening_card_link_shows_its_band_from_the_address_only` · 확신 중 · 규칙 UI-TXT-01
  - 수 caption = `1` — value · caption
  - 앞이 같음 「:material/call_received:」 — value · caption
  - 보임 「카드(목표 120%(1.20) · 기간 26.01–26.06)에서 열었습니다」 — value · caption
  - 보임 「그 카드: 단축 2대 · 신규 1대」 — value · caption
  - 안 보임 「다를 수 있습니다」 — value · caption
  - 같음 「이 화면은 확보 기준(월별)·RQ_REQB 기간 기준이라 단축 대수가 그 카드와 다를 수 있습니다 — 띠의 값은 링크 주소에 실려 온 그 카드의 값입니다.」 — help · caption · value
  - 같음 「summary · units」 차례
  - 같음 「필요 단축 일정」 — label · button
  - 같음 화면 값 `equipment_shortening_highlight_v1` = `(DYNAMIC_PROCESS, HIGHLIGHT_FROM_DETAIL)`
  - 안 보임 화면 값 `equipment_shortening_process_filter_v1`
- [ ] 정리 줄에 늘 서던 「사용기준 제외 n대 · 일정 미정 · 오늘이 든 달 · 단축은 Static 을 바꾸지 않음」 글은 걷었다 — 사용기준 제외 대수는 상태 알림(`PD-04` — 알림창 · Alarm)이고, 단축이 바꾸는 숫자는 Guide 「단축 목표와 대책」 이 적는다(산출 근거 머리는 접는 상자라 풍선이 없다 — 2026-11-12 시안 카드 k-c5 「잃는 것」 · 설계 규칙 UI-TXT-01 · 04 · UI-NTF-02). — `tests/test_process_capa_detail_page.py::test_units_left_out_by_usage_basis_raise_an_alert_and_leave_the_closing_row_quiet` · 확신 중 · 규칙 UI-NTF-02, UI-TXT-01
  - 앞이 같음 「사용기준 제외 1대 — 」 — short
  - 보임 「단축 후보에도 들지 않습니다」 — full
  - 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 보임 「단축이 바꾸는 숫자」

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] 설비 일정 기준 칸은 호기 줄(기존보유 줄 포함) — 줄을 더하면 칸. Static 칸은 출처, GAP 칸은 식과 짝 호기다. — `tests/test_availability_gap_panel.py::test_a_clicked_cell_lists_its_units_and_adds_up_to_the_cell` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「기존보유 · 전체 · EQ-1」 차례
  - 같음 「—」 — placeholder · dataframe
  - 안 보임 「공정」 — columns
  - 보임 「보유 7.00 + 대여 −1.00 = 6.00 · 기준정보 가용 6.00」 — value · markdown
  - 보임 「RQ_EQP_OWN」 — value · caption
  - 보임 「GAP 가용 = 설비 일정 4.50 − Static 6.00 = −1.50」 — value · markdown
  - 같음 「음수: 기준정보(약속)가 설비 일정보다 많습니다.  
양수: 설비 일정이 기준정보보다 많습니다.」 (소스 조각) — help · markdown · value
  - 보임 「음수:」
  - 보임 「양수:」
- [ ] 「비가동 기준」 고르기는 ③ 이 펼쳐진 동안만 서고(④ 보기와 같은 꼴), 접힌 동안에도 고른 값은 이 세션에 남아 다시 펴면 그대로이고 시트 엑셀 머리 값도 따른다. 두 고르기(비가동 기준 · ④ 보기)는 보이는 캡션 없이 서고 뜻은 선 것 가운데 마지막 고르기와 한 칸인 ⓘ 하나다(2026-11-12 남은 물음 보드 ③-2 (가) — 줄이는 차례, UI-LAY-11 · UI-TXT-02). 숨긴 라벨은 뜻 있는 이름이다(UI-LAY-13). 「분류」 는 캡션과 한 칸이라 함께 줄을 넘는다. — `tests/test_process_capa_detail_page.py::test_the_basis_picker_follows_the_effect_section_and_the_two_pickers_share_one_info_mark` · 확신 중 · 규칙 UI-LAY-11, UI-LAY-13, UI-TXT-02
  - 같음 「process_detail_downtime_basis」 차례
  - 안 보임 「비가동 기준」 — value · caption
  - 안 보임 「④」 — value · caption
  - 같음 「비가동 기준」 segmented_control `process_detail_downtime_basis` — label · segmented_control
  - 같음 「④ 단축 보기」 segmented_control `process_detail_units_view` — label · segmented_control
  - 보임 「Static · 일정」
  - 보임 「전체 · 단축 필요만」
  - 보임 「비가동대수를 ① Static 가용대수에서 뺄지, ② 일정 가용대수에서」
  - 수 caption = `1` — caption · help
  - 같음 화면 값 `process_detail_downtime_basis` = `schedule`
  - 안 보임 「비가동 기준」
  - 같음 「schedule」 segmented_control `process_detail_downtime_basis` — value · segmented_control
  - 같음 「일정」
- [ ] 「구획」 칩은 라벨을 숨긴 칸이라 위젯 풍선이 서지 않는다 — 뜻은 칩 바로 뒤 빈 캡션 풍선 하나다(2026-11-10 보드 Q-8 · 설계 규칙 UI-TXT-02). — `tests/test_process_capa_detail_page.py::test_the_sections_meaning_sits_in_one_info_mark_after_the_chips` · 확신 중 · 규칙 UI-TXT-02
  - 수 caption = `1` — caption · help
  - 같음 「」 — value · caption · help

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 기준정보에 없는 공정을 골라도 GAP 을 「+설비 일정」으로 내지 않는다(2026-10-01 결정). — `tests/test_availability_gap_panel.py::test_a_process_only_in_the_equipment_side_shows_no_gap_and_says_why` · 확신 중 · 규칙 UI-TXT-04
  - 보임 「Wire Bond」 — alert
  - 안 보임 info — info
  - 보임 「「Wire Bond」 공정은 기준정보(Static)에 없어 GAP 을 내지 않습니다」 — value · caption
  - 안 보임 「분류별 내역」 — value · caption
  - 보임 「기준정보(Static)에 없는 공정」
  - 같음 「한쪽 공정 · GAP 없음」
  - 앞이 같음 「:material/filter_alt: 」 (소스 조각)
  - 보임 「「Wire Bond」 공정은 기준정보(Static)에 없어 GAP 을 내지 않습니다」 — help · caption · value
  - 보임 「있는 쪽 값만 보입니다」 — help · caption · value
  - 안 보임 「GAP 을 내지 않습니다」 — value · caption
  - 보임 「.st-key-equipment_gap_row_end)」 (소스 조각)
  - 보임 「flex: 1 1 fit-content」 (소스 조각)
  - 손으로 봄 — 못 푼 기대 `ROW_END_STYLE`(코어 글을 풀지 못함)
  - 보임 「기준정보(Static)에 없는 공정이라 맞대지 않습니다」 — value · caption
- [ ] (missing input is explained before any result) — `tests/test_availability_gap_panel.py::test_missing_input_is_explained_before_any_result` · 확신 중 · 규칙 UI-TXT-04
  - 안 보임 dataframe — dataframe
  - 안 보임 info — info
  - 보임 「먼저 적어야」 (조건부) — help · caption · value

## UI-TXT-07 · 같은 정보를 거듭 그리지 않는다

> 판단: 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나?

- [ ] 탭 머리의 구획 제목(「Static · 설비 일정 기준 가용대수 비교」 — 안쪽 탭 이름과 같은 말)과 「확보율 교차검증」 제목(고른 전환 값과 같은 말)은 두지 않고, 「조회 결과」 · 「표시」 전환 단추는 라벨 줄을 걷는다(2026-11-09 상단 띠 재고 — 설계 규칙 UI-TXT-07). — `tests/test_availability_gap_panel.py::test_the_panel_head_has_no_section_title_or_label_rows` · 확신 중 · 규칙 UI-TXT-07
  - 안 보임 「Static · 설비 일정 기준 가용대수 비교」 — value · markdown
  - 같음 「조회 결과 — 가용대수 비교는 Static 과 설비 일정 기준 가용대수를 달마다 나란히, 분류별 내역은 그 값이 나온 보유 · 대여 · 가용 줄을, 확보율 교차검증은 같은 소요대수에 두 가용대수를 나눈 확보율을 봅니다.」 차례
  - 같음 「조회 결과 — 가용대수 비교는 Static 과 설비 일정 기준 가용대수를 달마다 나란히, 분류별 내역은 그 값이 나온 보유 · 대여 · 가용 줄을, 확보율 교차검증은 같은 소요대수에 두 가용대수를 나눈 확보율을 봅니다.

표시 — 시트는 Static · 설비 일정 기준 · GAP 9행을 달마다, 호기 목록은 호기별 기여를 상태 분류(셋업 진행중 · 입고 예정 · 보관 …)로 봅니다.」 차례
  - 안 보임 「확보율 교차검증」 — value · markdown
  - 앞이 같음 「맞대어 본 달: 」
  - 끝이 같음 「설비 조회기간이 덮는 달로 좁혔습니다 — 시나리오 조회기간이 더 넓어도 그 달의 설비 상태를 만들지 않았으면 맞댈 수 없습니다. 조회기간을 넓히면 늘어납니다.

조회 결과 — 가용대수 비교는 Static 과 설비 일정 기준 가용대수를 달마다 나란히, 분류별 내역은 그 값이 나온 보유 · 대여 · 가용 줄을, 확보율 교차검증은 같은 소요대수에 두 가용대수를 나눈 확보율을 봅니다.」 (소스 조각)
- [ ] (a ready process draws the equipment schedule sections) — `tests/test_process_capa_detail_page.py::test_a_ready_process_draws_the_equipment_schedule_sections` · 확신 중 · 규칙 UI-TXT-07
  - 같음 「DEMO_Chip_Attach」 — value
  - 보임 「설비 일정 참고 · Cut-off 10일」
  - 보임 「DA-01」
  - 안 보임 「staticPlot」 (소스 조각)
  - 같음 「」
  - 앞이 같음 「설비 일정 기준」 — help
  - 같음 「Static · 일정」 차례 — options · segmented_control
  - 같음 「static」 — value · segmented_control
  - 같음 「전체 · 단축 필요만」 차례 — options · segmented_control
  - 같음 「all」 — value · segmented_control
  - 안 보임 「pcd-legend」
  - 안 보임 「설비 마스터가 없습니다」 — value · caption
- [ ] (the page opens with header kpis canvas and evidence without equipment) — `tests/test_process_capa_detail_page.py::test_the_page_opens_with_header_kpis_canvas_and_evidence_without_equipment` · 확신 중 · 규칙 UI-NTF-07, UI-NTF-08, UI-TXT-07
  - 앞이 같음 「**…**」 (틀)
  - 보임 「설비 일정 없음: 저장본 없음」
  - 같음 「최저 확보율 · 확보 기준 미달 · 부족 원인 · 대책」 차례 — label · metric
  - 같음 「일정 없음」 — value · metric
  - 안 보임 「staticPlot」 (소스 조각)
  - 보임 「① Static 기준」
  - 안 보임 「② 일정 가용」
  - 같음 「산출 근거 · … · …」 (틀)
  - 안 보임 「산출 근거 ·」 — value · markdown
  - 안 보임 「④ 단축 근거」
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 앞이 같음 「공정 Capa 상세 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」 — value · caption
  - 안 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 보임 「process_detail_sheet_xlsx」 (소스 조각) — download_button
  - 안 보임 「process_detail_open_shortening_tab」 — button
  - 같음 「상세 Capa」 차례
  - 같음 「설비 일정 없음: 저장본 없음」
  - 같음 「사이드바에서 HOME」 — value · caption

## 규칙 id 없음 — 시험 파일별

### tests/test_alert_center.py

- [ ] UPEH 가정(100% 아님)은 「가정 사용 중」 묶음 한 줄 — 그 화면(공정 Capa 상세)으로 가는 주소를 단다. — `tests/test_alert_center.py::test_the_change_chip_lists_an_upeh_assumption_in_the_assume_group` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13
  - 손으로 봄(위 문장으로)

### tests/test_app_navigation.py

- [ ] 공정 Capa 상세의 ◀▶·칸 누름은 본문 프래그먼트(`process_detail_view`)만 **한 번** 다시 돌린다 — `app.py` 가 끝까지 돈 실행 표지를 세운 실제 앱에서 본다. 콜백이 `st.rerun(<key>)` 를 부르면 콜백만 도는 회차가 하나 더 돈다(그래서 `rerun_app_unless_alone`). 그 회차는 이벤트 칸에 앱 전체 회차의 그 프래그먼트와 같은 자리 · 같은 종류만 쓴다 — 글이 바뀌는 것은 지금 보는 달 표지(월 그림 위 덧칠 서식 — `selected_month_style`)를 실은 서식 하나뿐이다. — `tests/test_app_navigation.py::test_a_month_step_on_the_process_detail_reruns_only_its_view_inside_the_app` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「.svg-container::after」 (소스 조각)
- [ ] HOME 칸 클릭은 `st.switch_page(공정 Capa 상세, query_params=…)` 다(콜백 쪽은 `tests/test_process_detail_state.py`). 실제 `app.py` 내비게이션에서 그 주소로 들어오면 사이드바 조회 조건 패널의 공정 값 칸(공용 공정 칸 — 하나 고름)이 그 공정을 보이고, 읽은 키만 지워 테마 인자는 남는다. — `tests/test_app_navigation.py::test_the_process_detail_page_opens_from_its_address_inside_the_app` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 화면 값 `process_detail_process` = `target`
  - 안 보임 「process」 (소스 조각)
  - 안 보임 「from」 (소스 조각)
  - 같음 「dark」 차례 — theme

### tests/test_availability_gap_panel.py

- [ ] Streamlit 1.63 selectbox 는 같은 글자 둘 중 **마지막**으로 돌아온다. — `tests/test_availability_gap_panel.py::test_a_display_name_equal_to_another_process_still_picks_the_right_process` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「전체 합계 · Die Attach · Probe · Probe (Etch)」 차례 — options · selectbox
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Etch`
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Probe`
- [ ] 표시명이 `전체 합계` 와 같으면 다음 회차의 기본값이 그 공정으로 바뀌었다(리뷰 재현). — `tests/test_availability_gap_panel.py::test_a_display_name_equal_to_the_total_marker_keeps_the_default` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `전체 합계`
  - 보임 「전체 합계 (Etch)」 selectbox `equipment_gap_process_filter_v1` — options · selectbox
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Etch`
- [ ] 브라우저는 고른 **글자**를 들고 있다가 되보낸다(일반 AppTest 는 이 결함을 못 본다). — `tests/test_availability_gap_panel.py::test_a_held_process_keeps_its_value_when_its_text_changes_in_the_browser` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Die Attach`
  - 같음 「Etch (Die Attach)」 (소스 조각)
- [ ] (a held process survives a colliding display name) — `tests/test_availability_gap_panel.py::test_a_held_process_survives_a_colliding_display_name` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Probe`
- [ ] Admin 에서 표시명을 바꾸면 브라우저의 옛 글자가 선택지에 없어 한 조작 뒤 선택이 빠졌다. — `tests/test_availability_gap_panel.py::test_a_held_process_survives_a_new_display_name_in_the_browser` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Die Attach`
  - 같음 「Probe (Die Attach)」 (소스 조각)
- [ ] 보기를 열어 둔 rerun(같은 조건)은 다시 맞대지 않는다 — 패널이 키를 받으면 캐시를 쓴다. — `tests/test_availability_gap_panel.py::test_a_keyed_rerun_does_not_cross_check_again` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 페이지처럼 소요대수를 로더로 넘기면 다른 보기는 풀지 않고, 교차검증도 빗나갈 때만 푼다. — `tests/test_availability_gap_panel.py::test_a_lazy_demand_is_read_only_when_the_cross_check_misses` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 화면 값 `required_loads` = `0`
  - 같음 화면 값 `required_loads` = `1`
- [ ] (a process only in the reference side shows its static without gap) — `tests/test_availability_gap_panel.py::test_a_process_only_in_the_reference_side_shows_its_static_without_gap` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「「Probe」 공정은 설비 일정 기준이 나오지 않아」 — value · caption
- [ ] 설비 조회일(패널 `months`)이 소요대수의 조회기간보다 넓어도 캐시 길과 키 없는 길이 같은 달만 맞댄다 — 키 없는 길에 기간을 주지 않으면 그 밖의 달이 소요대수 0 · 확보율 빈 행으로 다시 실린다. — `tests/test_availability_gap_panel.py::test_both_cross_check_paths_compare_only_the_demand_period` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] EQ-1(가용) 비가동은 대여로 깎이고, 셋업 호기 EQ-S 의 비가동은 대여에 들지 않는다 — 근거 카드가 그 호기를 「가용을 깎지 않은 비가동」으로 따로 적는다. 칸마다 보유 + 대여 = 가용. — `tests/test_availability_gap_panel.py::test_downtime_is_lent_only_where_it_cut_availability` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「EQ-1」 차례
  - 보임 「가용을 깎지 않은 비가동 1호기(EQ\-S」 — value · caption
- [ ] (hidden tab skips output and preserves both selections) — `tests/test_availability_gap_panel.py::test_hidden_tab_skips_output_and_preserves_both_selections` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 selectbox — selectbox
  - 안 보임 segmented_control — segmented_control
  - 안 보임 dataframe — dataframe
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Etch`
  - 같음 화면 값 `equipment_gap_result_view_v1` = `분류별 내역`
  - 같음 「Etch」 selectbox `equipment_gap_process_filter_v1` — value · selectbox
  - 같음 「분류별 내역」 segmented_control `equipment_gap_result_view_v1` — value · segmented_control
- [ ] (missing demand only blocks the cross check) — `tests/test_availability_gap_panel.py::test_missing_demand_only_blocks_the_cross_check` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 dataframe — dataframe
  - 보임 「소요대수를 읽지 못해」
- [ ] Static 을 아예 못 읽으면 시트의 Static·GAP 은 「—」 이고 까닭은 「기준정보에 없는 공정」이 아니라 「Static 을 읽지 못함」이다. — `tests/test_availability_gap_panel.py::test_missing_static_keeps_dynamic_detail_and_explains_cross_check_limit` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 warning — warning
  - 보임 「테스트 조회 실패」 — alert
  - 보임 「Static 을 읽지 못해」
  - 안 보임 「기준정보(Static)에 없는」
  - 보임 「Static 을 읽지 못해 「Die Attach」 공정의 GAP」 — help · caption · value
  - 안 보임 dataframe — dataframe
  - 보임 「Static 가용대수가 없어」 — value · caption
- [ ] 한쪽에만 있는 공정 경고(마크다운)는 원본 공정명을 날로 실어 「E2E~공정~X」 를 「E2E<del>공정</del>X」 로 그렸다(2026-10-26 E2E r5). 이제 상태 알림(`EQ-06`)이고 알림창 · 패널은 평문(`textContent`)이라 이름을 막지 않고 글자 그대로 싣는다(2026-11-03 D2). — `tests/test_availability_gap_panel.py::test_name_mismatch_notices_keep_the_original_names_as_plain_text` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「설비에는 있는데 기준정보에 없는 공정 1개: E2E~공정~X」 — alert
  - 안 보임 「\~」 — alert
- [ ] 공정명이 어긋난 자리를 알리는 문구는 설비 마스터·기준정보에서 고칠 **원본** 이름이다. — `tests/test_availability_gap_panel.py::test_name_mismatch_notices_keep_the_original_process_names` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「Wire Bond」 — alert
  - 안 보임 「표시-WB」 — alert
  - 보임 「표시-WB」 selectbox `equipment_gap_process_filter_v1` — options · selectbox
  - 보임 「「Wire Bond」 공정은 기준정보(Static)에 없어」 — value · caption
  - 안 보임 「표시-WB」 — value · caption
  - 보임 「아래 이름은 공정 표시명이 아니라 원본 공정명입니다」 — alert
- [ ] (no undated line without undated units) — `tests/test_availability_gap_panel.py::test_no_undated_line_without_undated_units` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용대수에서 빠진다 — 자리 줄이 아니라 Main 과 같은 상태 알림(`EQ-22`)이다(2026-11-09 상단 띠 재고). — `tests/test_availability_gap_panel.py::test_non_hbm_units_are_a_state_alert_in_every_view` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 앞이 같음 「사용기준 HBM·EDP 밖 2대 제외」 — short
- [ ] (period notices do not direct users to the old preference tab) — `tests/test_availability_gap_panel.py::test_period_notices_do_not_direct_users_to_the_old_preference_tab` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「Cut-off 때문에」 — alert
  - 보임 「조회기간을 넓히면」 — help · caption
  - 안 보임 「맞대어 본 달」 — value · caption
  - 안 보임 「Preference」 — alert · value · caption · warning
- [ ] 2026-10-10 사용자 결정 — 보이는 글자만 표시명이다. — `tests/test_availability_gap_panel.py::test_process_display_names_label_the_screen_but_values_stay_original` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「전체 합계 · Die Attach · Etch · Probe」 차례 — options · selectbox
  - 같음 「전체 합계 · Etch · Probe · 표시-DA」 차례 — options · selectbox
  - 같음 「Die Attach」 selectbox `equipment_gap_process_filter_v1` — value · selectbox
  - 같음 화면 값 `equipment_gap_process_filter_v1` = `Die Attach`
  - 보임 「Die Attach」
  - 안 보임 「표시-」
  - 보임 「구분 · 표시-DA」 — data
  - 같음 「공정 · 표시-DA」 차례 — data
  - 안 보임 「공정」 — columns
  - 보임 「표시\-DA」 — value · markdown
  - 보임 「표시-DA」
  - 안 보임 「Die Attach」
- [ ] (removed process returns to total without losing the result choice) — `tests/test_availability_gap_panel.py::test_removed_process_returns_to_total_without_losing_the_result_choice` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「전체 합계」 selectbox `equipment_gap_process_filter_v1` — value · selectbox
  - 같음 「분류별 내역」 segmented_control `equipment_gap_result_view_v1` — value · segmented_control
- [ ] 맞대지 못하는 까닭은 소요대수 → Static 차례로 하나만 알린다 — 캐시를 지나도(로더) 같다. — `tests/test_availability_gap_panel.py::test_the_cross_check_explains_what_is_missing_in_the_same_order` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 수 caption = `1` — value · info · caption
  - 안 보임 dataframe — dataframe
- [ ] 기준정보에 없는 공정은 확보율 표에 빈 행으로 실리지 않고, 비교한 공정 수에도 없다. — `tests/test_availability_gap_panel.py::test_the_cross_check_leaves_out_a_process_missing_from_the_reference` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 「실제로 비교한 공정」 — value · caption
  - 보임 「기준정보에 없는 공정 1개」 — alert
  - 안 보임 「기준정보(Static)에 없는 공정」 — value · caption
  - 안 보임 dataframe — dataframe
  - 보임 「「Wire Bond」 공정은 기준정보(Static)에 없어 확보율을 맞대지 않습니다」 — value · caption
  - 안 보임 info — info
  - 보임 「아직 맞대어 볼 수 있는 공정이 없습니다.」 — value · caption
  - 보임 「Probe」 (소스 조각) — alert
- [ ] 「비가동 일정에서 화살표로 보기」 는 `from=gap` 을 싣는다 — 공정 Capa 상세가 ⑤ 를 접어 두었어도 다시 펴 링크 글이 거짓이 되지 않게. 테마 인자는 지금 값을 함께 싣는다. — `tests/test_availability_gap_panel.py::test_the_detail_link_opens_that_month_with_the_downtime_section` · 확신 상 · 파일 단위 규칙 UI-DAT-12
  - 같음 「app_pages/process_capa_detail.py」 — page · test_link · session_state
- [ ] 공정 표시명은 사람이 적은 글이다 — 근거 카드 머리(마크다운)에서 「공정~표시~D」 의 가운데가 지움선이 되지 않는다(공정 Capa 상세 「산출 근거」 머리와 같은 꼴). — `tests/test_availability_gap_panel.py::test_the_evidence_title_blocks_the_tildes_of_a_display_name` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 끝이 같음 「· 공정\~표시\~D」 — value · markdown
- [ ] 근거 카드의 「가용을 깎지 않은 비가동」 줄(캡션)은 설비명을 날로 실었다 — 「EQ~S~R」 의 가운데가 지움선이 된다(2026-10-26 E2E r5 와 같은 결함류). 물결표를 막는다. — `tests/test_availability_gap_panel.py::test_the_idle_downtime_note_blocks_the_tildes_of_the_unit_names` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「1호기(EQ\~S\~R)」 — value · caption
- [ ] 물결표만 막으면 「EQ*S*R」 의 별표 짝이 기울임이 되어 「EQSR」 로 보인다 — 설비명 목록은 이름마다 막는다(개선 거리 I11, AGENTS 9장 설비명 목록 규칙). — `tests/test_availability_gap_panel.py::test_the_idle_downtime_note_keeps_the_stars_of_the_unit_names` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「1호기(EQ\*S\*R)」 — value · caption
- [ ] 같은 키 꼴이라도 입력이 다르면 다른 표 — 공정 하나를 뺀 입력이 옛 표를 받지 않는다. — `tests/test_availability_gap_panel.py::test_the_keyed_cross_check_follows_the_inputs` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 시나리오 키를 주면 교차검증이 캐시를 지나지만 화면은 캐시 없이 맞댄 것과 글자까지 같다. 입력(공정 하나 빠짐)이 바뀌면 키도 바뀌어 새로 맞댄 표가 나온다. — `tests/test_availability_gap_panel.py::test_the_keyed_cross_check_shows_what_the_uncached_one_shows` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 표시명이 하나도 없으면 경고·캡션이 예전 문장 그대로다 — 「상자에는 표시명으로 보입니다」 를 적을 까닭이 없다(2026-10-10 재검증). — `tests/test_availability_gap_panel.py::test_the_original_name_notes_appear_only_when_a_listed_name_is_relabelled` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 보임 「Wire Bond」 — alert
  - 안 보임 「표시명」 — alert
  - 안 보임 「표시명」 — value · caption
  - 보임 「상자에는 표시명으로 보입니다」 — alert
  - 안 보임 「뺐습니다」 — value · caption
- [ ] 패널이 조립한 캐시 키가 두 성분을 다 싣는다 — 한쪽 입력만 바뀐 회차가 옛 표를 받지 않는다. — `tests/test_availability_gap_panel.py::test_the_panel_key_carries_both_the_comparison_and_the_scenario` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 손으로 봄(위 문장으로)
- [ ] 시트 엑셀은 지금 화면 시트 그대로(같은 칸 값 · 「—」) — 파일 이름은 시트 CSV 와 같고 확장자만 `.xlsx`. 통은 조건이 바뀐 뒤 처음 그리는 회차에 한 번 짓는다 — 칸 누름 · 같은 조건 회차는 다시 짓지 않고, 공정을 바꾸면 새로 짓는다(새 `st.cache_*` 없음 — 세션 몇 벌). — `tests/test_availability_gap_panel.py::test_the_sheet_excel_is_the_screen_sheet_built_once_per_condition` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「전체 합계」 차례
  - 같음 「Static_대비_일정_시트_202610_202610.xlsx」 — file_name
  - 같음 「전체 합계 · Die Attach」 차례
- [ ] 호기 목록 시트 엑셀은 화면 표 그대로 — 같은 열 · 행, 공정 표시명, 화면 숫자 꼴(대수 · 환산대수 「%.3f」 → `0.000`)의 숫자 칸, 맨 위 값 줄에 분류 거름. CSV 는 원본 공정명 그대로다. — `tests/test_availability_gap_panel.py::test_the_unit_list_excel_is_the_screen_table_with_the_screen_digits` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「호기 목록」 차례 — data
  - 같음 「전체 합계」 — data
  - 같음 「전체」 — data
  - 보임 「표시-DA」 — value · dataframe
  - 같음 「0.000」 — data · columns · value · dataframe
  - 끝이 같음 「.xlsx」 (소스 조각) — file_name
- [ ] 「호기 목록」은 상태 분류별 호기 기여다. 기존보유·가용의 환산대수를 더하면 시트의 설비 일정 기준 가용이다. — `tests/test_availability_gap_panel.py::test_the_unit_list_shows_every_contribution_behind_the_counts` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 같음 「시트」 segmented_control `equipment_gap_detail_mode_v2` — value · segmented_control
  - 안 보임 「상태별 대수」 — value · caption
  - 안 보임 「칸을 누르면 그 달」 — value · caption
  - 같음 「CSV 다운로드」 — label
  - 같음 「분류는 호기 상태 기준이라 `운영 비가동` 은 시트의 대여(비가동)와 다를 수 있습니다 — 셋업 중 · 보관 호기의 비가동도 듭니다. 대수(몇 대) 축은 목록의 `대수` 칸, 시트 · 확보율의 축은 `환산대수` 칸입니다.」 multiselect `equipment_gap_detail_category_v1` — help · multiselect
  - 보임 「`운영 비가동` 은 시트의 대여(비가동)와 다를 수」
  - 안 보임 「운영 비가동」 — value · caption
- [ ] 날짜가 빈 신규 호기는 Dynamic 에 들지 않는다 — 자리 줄이 아니라 Main 과 같은 상태 알림 (`EQ-20`)이다(2026-11-09 상단 띠 재고). 설비 마스터 전체를 세어 공정 · 조회 결과 고르기에 지문이 기대지 않는다. — `tests/test_availability_gap_panel.py::test_undated_units_are_a_state_alert_in_every_view` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 앞이 같음 「일정 미정 2대 (반입 미정 1 · Qual 미정 1)」 — short
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다.」 — full
- [ ] (unmatched processes stay out of totals and fallback rows) — `tests/test_availability_gap_panel.py::test_unmatched_processes_stay_out_of_totals_and_fallback_rows` · 확신 중 · 파일 단위 규칙 UI-DAT-12
  - 안 보임 warning — warning
  - 보임 「Probe」 (소스 조각) — alert
  - 보임 「「전체 합계」 에서 빠집니다」 — full
  - 앞이 같음 「전체 합계에서 뺀 한쪽 공정 」 — short
  - 안 보임 「…」 — short
  - 안 보임 「한쪽에만 있는 공정」 — value · caption
  - 안 보임 「Static 값으로 채운」 — value · caption
  - 보임 「Static 값으로 채워 비교 표에서 뺍니다」 — full
  - 보임 「Cut-off 가 없어 Static 값으로 채운 공정은 차이가 늘 0 입니다 — 맞대어 본 것이 아니라 같은 값을 두 번 본 자리라 표에서 뺍니다.」 — full
  - 안 보임 「위 경고」 — value · caption
  - 안 보임 dataframe — dataframe
  - 보임 「아직 맞대어 볼 수 있는 공정이 없습니다」 — value · caption

### tests/test_equipment_scenario_screens.py

- [ ] HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 「이 공정 제약 시뮬레이션」 판정만 세션 스냅샷으로 한 번 더 낸다 — 제약 시뮬레이션은 늘 사이드바 설비 시나리오다(D6·R-14). 풍선이 그 사실을 말한다. 사이드바로 들어온 방문은 화면의 판정을 그대로 쓴다(한 번). — `tests/test_equipment_scenario_screens.py::test_a_home_visit_judges_the_constraint_link_by_the_session_snapshot` · 확신 상
  - 같음 「DEMO_Chip_Attach · DEMO_Chip_Attach」 차례
  - 보임 「사이드바 설비 시나리오 기준으로 엽니다」 — help · page
  - 같음 「DEMO_Chip_Attach」 차례
- [ ] R-14 — HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 링크의 켜짐·꺼짐은 **세션 스냅샷 판정**을 따른다. 공식은 서고 가정은 서지 않는 공정이면 꺼지고(까닭 풍선), 그 반대면 켜진다. 판정 차례는 화면 판정(공식 스냅샷) → 링크 판정(세션 스냅샷)이다 — 두 판정의 답을 갈라 링크가 어느 쪽을 보는지 잰다. — `tests/test_equipment_scenario_screens.py::test_a_home_visit_opens_or_locks_the_constraint_link_by_the_session_judgment` · 확신 상
  - 보임 「사이드바 설비 시나리오 기준으로 엽니다」 — help · page

### tests/test_equipment_scenario_session.py

- [ ] (the save section stands only on the screens that build the draft) — `tests/test_equipment_scenario_session.py::test_the_save_section_stands_only_on_the_screens_that_build_the_draft` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_page_tabs.py

- [ ] HOME 칸은 옮기기 **전에** 상한을 본다 — 공정 Capa 상세로 옮겼다가 `app.py` 가 되돌리면 브라우저 기록에 두 화면이 쌓여 뒤로가기가 그 화면에 갇힌다. 전달 칸도 적지 않는다. — `tests/test_page_tabs.py::test_a_home_cell_at_the_limit_is_refused_before_moving` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 보임 「「공정 Capa 상세」」 — text · notice

### tests/test_process_capa_detail_page.py

- [ ] 설비 DB 를 못 읽어도 ① Static 구획·KPI·근거 패널은 남는다. 머리 배지와 알림 짧은 글이 같은 말이다. — `tests/test_process_capa_detail_page.py::test_a_broken_equipment_database_keeps_the_official_section` · 확신 중
  - 보임 「설비 일정 없음: 설비 DB 오류」
  - 같음 「설비 일정 없음: 설비 DB 를 읽지 못했습니다 — 개발자에게 알려 주세요」 차례 — short
  - 보임 「① Static 기준」
  - 안 보임 「② 일정 가용」
  - 같음 「최저 확보율」 — label · metric
  - 같음 「상세 Capa」 차례
  - 같음 「① Static」
- [ ] (a chosen process survives reruns and keeps the month) — `tests/test_process_capa_detail_page.py::test_a_chosen_process_survives_reruns_and_keeps_the_month` · 확신 중
  - 앞이 같음 「**…**」 (틀)
  - 같음 화면 값 `process_detail_month` = `months[-1]`
- [ ] 다른 공정의 원본 이름과 같은 표시명(Admin `Proc Rename`)을 단 공정은 두 파일 이름 끝이 값 칸 · 고르기 판과 같은 「표시명 (원본)」 이다 — 겹친 두 공정이 같은 이름으로 받아지지 않는다(2026-11-11 다음 배포 물음 보드 B3 뒤 (나) · 2차 보드 Q2-18). 원본 이름 그대로인 쪽은 그 이름이다. — `tests/test_process_capa_detail_page.py::test_a_clashing_display_name_downloads_under_the_picker_text` · 확신 중
  - 같음 「process_capa_detail_units_…_…_….csv」 (틀) — file_name · captured_downloads · session_state
  - 같음 「process_capa_detail_…_…_….xlsx」 (틀) — file_name · captured_downloads · session_state
  - 끝이 같음 「_….xlsx」 (틀) — file_name · captured_downloads · session_state
- [ ] 공용 값은 사이드바 공정 칸 팝업에서 직접 고른 공정만 보낸다(2026-11-09 보드 C2 (가)). 처음 열 때의 기본 공정(기간 최저 확보율 공정)은 공용 값을 만들지 않고, HOME 그림 칸(전달 칸)으로 들어온 회차도 다른 화면의 거름을 그대로 둔다 — 한 공정을 들여다본 일로 3공정 거름이 사라지지 않게. — `tests/test_process_capa_detail_page.py::test_a_first_open_or_a_home_cell_sends_no_shared_process` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (a home cell reopens the summary section) — `tests/test_process_capa_detail_page.py::test_a_home_cell_reopens_the_summary_section` · 확신 중
  - 보임 「① Static 기준 ▸」
  - 같음 「summary」 차례
  - 보임 「① Static 기준 ▾」
- [ ] (a month outside the page axis opens the default month with a notice) — `tests/test_process_capa_detail_page.py::test_a_month_outside_the_page_axis_opens_the_default_month_with_a_notice` · 확신 중
  - 보임 「90.01」 — full
  - 보임 「밖이라」 — full
- [ ] 칸 누름은 콜백이 세션 달을 적고 본문 프래그먼트만 다시 돈다(그 콜백 자체는 `tests/test_process_capa_view.py`). 그 회차는 이벤트 칸에 앱 전체 회차의 그 프래그먼트와 같은 자리를 쓰고, 그림·근거 패널은 같은 달의 앱 전체 회차와 같다. — `tests/test_process_capa_detail_page.py::test_a_picked_month_reruns_only_the_view_fragment_with_the_same_event_slots` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 경로가 모두 소요기준 BOX 인 공정(계산 밖)을 고르면 ③ 판정 카드가 「소요 없음」 이 아니라 「계산 밖(소요기준 BOX)」 이라고 말한다 — 산출 결과 표 제목 줄 표지와 같은 목록 칸이다. 경로가 계산되는 공정의 카드는 그대로다. — `tests/test_process_capa_detail_page.py::test_a_process_with_only_box_routes_says_outside_calculation_on_the_judgement_card` · 확신 중
  - 보임 「DEMO_Final_Test」 — options
  - 보임 「계산 밖(소요기준 BOX) — 판정하지 않습니다」
  - 안 보임 「소요 없음」
  - 안 보임 「계산 밖」
- [ ] 공정 표시명(Admin `Proc Rename`)은 사람이 적은 글이다 — 머리 줄과 「산출 근거」 제목은 마크다운이라 「1~2차/3~4차」 의 물결표 짝이 지움선이 되고 `**…**`·`[…](…)` 가 굵게·눌리는 링크가 됐다(E2E 2026-10-26). 제약 시뮬레이션 머리처럼 글자 그대로 막는다. — `tests/test_process_capa_detail_page.py::test_a_renamed_process_label_reads_as_written_in_the_header_and_the_evidence_head` · 확신 중
  - 안 보임 「](https://」 (소스 조각)
  - 안 보임 「**굵게**」
- [ ] 부하 예외 선언을 저장한 DB 로 선언 공정을 열면 「경로별 인자」 표의 「부하량」 바로 뒤에 「부하량 근거」 칸이 선다 — 화면이 그 경로 표를 지은 계산 키에서 선언을 풀어 넘긴다(AGENTS 5장 44 · 6장 (l)). 선언 밖 공정은 칸이 없다. 시드에는 Buffer 경로가 없어 선언 공정의 Core 줄은 「부하 예외 바탕 없음」 으로 빠지므로 칸이 서는 것만 본다. 선언이 다른 시험의 숫자를 바꾸지 않게 모듈 DB 대신 따로 된 DB 를 쓴다. — `tests/test_process_capa_detail_page.py::test_a_saved_declaration_adds_the_load_basis_column_on_the_declared_process_only` · 확신 중
  - 같음 「부하량 근거」 — columns · value
  - 안 보임 「부하량 근거」 — columns · value
- [ ] 판정은 통과했는데 설비 일정 계산이 멈추면 알림 짧은 글이 머리 배지와 같은 「계산 오류」다 — 「설비 일정 참고」로 서지 않고, 이미 맞은 조건(저장본·이름·Cut-off)을 까닭처럼 적지 않는다. — `tests/test_process_capa_detail_page.py::test_a_schedule_calculation_error_names_itself_and_keeps_the_official_section` · 확신 중
  - 보임 「설비 일정 없음: 계산 오류」
  - 같음 「설비 일정 없음: 계산 오류」 — short
  - 보임 「시험용 계산 오류」 — full
  - 앞이 같음 「설비 일정을 계산하지 못했습니다」 — full
  - 안 보임 「Cut-off 가 적힌 공정에만」 — full
  - 보임 「① Static 기준」
  - 안 보임 「② 일정 가용」
  - 안 보임 「process_detail_units_csv」 (소스 조각) — download_button
  - 안 보임 「process_detail_open_shortening_tab」 — button
- [ ] 구획이 넷이던 세션(아는 구획 칸 없음)은 새 「③ 비가동」 을 한 번 펴 둔다 — 전에 연 화면에서 새 구획이 접힌 채 뜨지 않게(2026-11-12 시안 카드 k-c4). 그 뒤 접으면 접힌 채다. — `tests/test_process_capa_detail_page.py::test_a_session_from_four_sections_opens_the_new_section_once` · 확신 중
  - 같음 「summary · downtime_effect · units」 차례
  - 같음 「summary」 차례
- [ ] HOME 에서 공정 하나로 좁히면 이 화면이 그 공정을 열고 값 칸이 「HOME 에서」 를 단다. 이 화면에서 팝업 밖 길(◀▶)로 다른 공정으로 넘기면 출처가 걷히고 공용 값은 그대로다(2026-11-08 사용자 답 P2-2 — 팝업에서 직접 고른 공정만 보낸다, 2026-11-09 보드 C2 (가)). — `tests/test_process_capa_detail_page.py::test_a_single_shared_process_opens_on_the_detail_page_and_names_its_origin` · 확신 중
  - 보임 「HOME 에서」 — value · caption · sidebar
  - 안 보임 「HOME 에서」 — value · caption · sidebar
- [ ] 공통 진입이 오류로 멈춘 회차도 전달 칸을 꺼낸다 — 남기면 나중에 사이드바로 들어온 방문이 그 칸을 「HOME 에서 온 것」으로 읽어 거짓 출처 띠를 단다. — `tests/test_process_capa_detail_page.py::test_a_stopped_visit_consumes_the_transfer_slot` · 확신 중
  - 보임 「시험용 진입 오류」
  - 안 보임 화면 값 `process_detail_request`
- [ ] 계산이 멈춘 회차에도 「설비 시나리오」 줄이 정상 회차처럼 잠그지 않은 채 선다(2026-11-10 답 Q2-29) — 다른 설비 시나리오로 옮기는 길이고, 빠지면 아래 공정 줄 · 카드가 한 줄 올라온다. HOME 칸 방문이어도 공식 고정(「(고정)」)은 걸지 않는다(공정 · 달을 정하기 전이다). — `tests/test_process_capa_detail_page.py::test_a_stopped_visit_keeps_the_equipment_scenario_row_unlocked` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 두 부품 공식버전 — 「제품별 소요대수」 를 펴면 부품이 둘인 제품만 부품마다 한 줄이고 라벨 칸에서도 부품이 갈린다. ① 소요 카드의 상위 제품과 시트 엑셀도 같은 이름표다(PRC-01). 제품 거르기는 제품정보 단위 그대로다. — `tests/test_process_capa_detail_page.py::test_a_two_part_product_splits_the_product_rows_and_the_demand_card` · 확신 중
  - 보임 「… (…)」 (틀) (소스 조각)
  - 보임 「└ …」 (틀)
  - 앞이 같음 「└ 」
  - 끝이 같음 「· …」 (틀)
- [ ] 주소 인자 `?process=` 는 누구나 적어 보낼 수 있다 — 경고 상자에 마크다운으로 그리면 링크 하나로 남의 화면에 외부 이미지·임의 링크를 띄운다. 이제 그 알림은 사건 알림(`PD-02` — 알림창 · Alarm)이고 알림창 · 패널은 글을 `textContent` 로 넣어 마크다운이 그려지지 않는다 — 이름은 글자 그대로 싣고 경고 상자(마크다운)는 그리지 않는다. — `tests/test_process_capa_detail_page.py::test_an_address_process_outside_the_list_is_shown_as_literal_text` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] HOME 오염 회귀(화면) — 150% 로 본 뒤 100% 로 다시 열면 최저 확보율이 처음 공식 값 그대로다. — `tests/test_process_capa_detail_page.py::test_an_assumption_does_not_leak_into_the_official_rate_cache` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 카드가 본 설비 시나리오(`eq` 주소 인자)는 누구나 적어 보낼 수 있는 글이다 — 출처 띠(캡션, 마크다운)에 실을 때 물결표 짝·링크가 해석되지 않게 막는다(E2E 2026-10-26 같은 갈래). — `tests/test_process_capa_detail_page.py::test_an_equipment_name_from_the_card_address_reads_as_written_in_the_band` · 확신 중
  - 보임 「카드는 「…」 기준」 (틀) — value · caption
  - 안 보임 「](http」 (소스 조각) — value · caption
- [ ] 칸을 누르면 콜백이 세션 달을 적는다 — 그 달로 근거 패널·그림의 지금 보는 달이 옮겨 간다. 지금 보는 달 표지(머리 밑줄·열 테두리)는 그림에 굽지 않고 월 그림 위 덧칠 서식이다 — 달만 바뀐 회차는 그림이 같고(브라우저가 캔버스를 다시 그리지 않는다) 덧칠 자리가 그 달 열로 옮겨 간다. — `tests/test_process_capa_detail_page.py::test_an_injected_month_moves_the_evidence_panel_and_the_canvas_mark` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 110% 면 머리 배지·효과 한 줄, ① 끝 세 줄, KPI 회색 줄 「가정 전」, 역산 둘, 가정 CSV(파일 이름·첫 열)가 선다. 가정과 견주는 값은 「가정 전」 이라 부른다(2026-11-12 사용자 답 q2 (가)). — `tests/test_process_capa_detail_page.py::test_an_upeh_assumption_marks_the_header_rows_kpis_and_csv` · 확신 중
  - 보임 「UPEH 가정 110% · 26.01–26.12」
  - 수 caption = `1` — caption · value
  - 안 보임 「필요 단축 일정」 — value · caption
  - 보임 「필요 단축 일정은 이 가정을 걸지 않습니다(늘 가정 전)」 — help · caption · value
  - 안 보임 「판정 대조」
  - 안 보임 「비가동 영향」
  - 앞이 같음 「가정 전 」
  - 안 보임 「공식」 — metric
  - 보임 「③ 판정 (UPEH 가정 110%)」
  - 보임 「가정 전: 확보율 」
  - 앞이 같음 「확보 기준 미달 0 → 」 — value · caption
  - 앞이 같음 「구간 안 단축 0 → 」 — value · caption
  - 끝이 같음 「_upeh110_202601_202612_DEMO_Chip_Attach.csv」 — file_name · captured_downloads · session_state
  - 끝이 같음 「_upeh110_202601_202612_DEMO_Chip_Attach.xlsx」 — file_name
  - 같음 「UPEH 가정 110% · 26.01–26.12」
  - 보임 「UPEH 110% · 확보율」
  - 같음 「UPEH 가정」
- [ ] (at 100 percent the page shows only the official basis) — `tests/test_process_capa_detail_page.py::test_at_100_percent_the_page_shows_only_the_official_basis` · 확신 중
  - 안 보임 「UPEH 가정」
  - 안 보임 「UPEH 100%」
  - 안 보임 「가정 전」 — metric
  - 안 보임 「소요 −」 — value · caption
  - 안 보임 「_upeh」 (소스 조각) — file_name · captured_downloads · session_state
- [ ] (expanding products adds rows and the split drops a single basis) — `tests/test_process_capa_detail_page.py::test_expanding_products_adds_rows_and_the_split_drops_a_single_basis` · 확신 중
  - 보임 「소요대수 ▸」
  - 안 보임 segmented_control — segmented_control
  - 보임 「소요대수 ▾」
  - 안 보임 「소요기준」 — options · segmented_control
  - 보임 「Stack」 — options · segmented_control
- [ ] (folding the summary leaves its title and disables the product toggle) — `tests/test_process_capa_detail_page.py::test_folding_the_summary_leaves_its_title_and_disables_the_product_toggle` · 확신 중
  - 보임 「① Static 기준 ▸」
  - 안 보임 「총보유대수」
  - 안 보임 segmented_control — segmented_control
  - 앞이 같음 「산출 근거 ·」
  - 같음 「dynamic · units · downtime」 차례
- [ ] (folding units hides its more toggle even when it was on) — `tests/test_process_capa_detail_page.py::test_folding_units_hides_its_more_toggle_even_when_it_was_on` · 확신 중
  - 같음 「더 보기 — 신규 설비 모두」 — label · toggle
  - 보임 「④ 단축 ▸」
  - 다름 「더 보기 — 신규 설비 모두」 — label · toggle
  - 같음 화면 값 `process_detail_show_all_units` = `True`
- [ ] (the address opens that process and month) — `tests/test_process_capa_detail_page.py::test_the_address_opens_that_process_and_month` · 확신 중
  - 같음 화면 값 `process_detail_month` = `first_month`
- [ ] 일정 부족 달이 없는 공정에도 맨 아래 링크가 서고, 그 카드에서 왔으면(「← 필요 단축 일정」) 서지 않는다. — `tests/test_process_capa_detail_page.py::test_the_closing_link_stands_when_nothing_else_leads_to_the_shortening_page` · 확신 중
  - 안 보임 「process_detail_evidence_open_shortening」 (소스 조각)
  - 같음 「필요 단축 일정」 button `process_detail_back_to_shortening` — label · button
- [ ] 설비 일정이 서지 않는 공정이면 링크는 자리를 지킨 채 꺼지고 풍선이 까닭을 말한다(D11). — `tests/test_process_capa_detail_page.py::test_the_constraint_link_is_disabled_with_its_reason_without_equipment` · 확신 중
  - 같음 「설비 일정이 서야 엽니다 — 저장본 없음」 — help
  - 같음 「설비 일정이 서야 엽니다 — 설비 없음」 — help
- [ ] 가용설비 현황 「비가동 일정에서 화살표로 보기」(`from=gap`)로 들어오면 접어 둔 ⑤ 를 다시 편다 — 링크 글이 거짓이 되지 않게. 다른 구획의 접힘은 둔다. — `tests/test_process_capa_detail_page.py::test_the_gap_link_reopens_the_downtime_section` · 확신 중
  - 보임 「⑤ 비가동 일정 ▸」
  - 같음 「summary · downtime」 차례
  - 보임 「⑤ 비가동 일정 ▾」
  - 보임 「④ 단축 ▸」
- [ ] 머리 「이 공정 제약 시뮬레이션」 — 주소 인자는 원본 공정명(+ 테마)뿐, 설비 일정이 서므로 켜져 있다. — `tests/test_process_capa_detail_page.py::test_the_header_links_this_process_to_the_constraint_simulation` · 확신 중
  - 같음 「이 공정 제약 시뮬레이션」 — label
- [ ] 머리 ◀ ▶ 는 기호만 보이지만 접근 이름(라벨)은 갈 곳 — 「다음 미달 공정: <공정명> · 최저 …」 다(E2E 2026-10-26 — 이름이 「◀」·「▶」 뿐이라 읽기 도구가 갈 곳을 몰랐다). 라벨 글은 화면에서 시각적으로만 숨기고 기호를 대체 글 없는 생성 글로 그린다. 풍선은 그대로다. — `tests/test_process_capa_detail_page.py::test_the_header_step_buttons_are_named_by_where_they_go` · 확신 중
  - 같음 「이전 미달 공정 없음」 — label · button
  - 앞이 같음 「다음 미달 공정: 」 — label · button
  - 보임 「 · 최저 」 — label · button
  - 같음 「다음 미달 공정: …」 (틀) — label · button
  - 보임 「content:"◀" / ""」
  - 보임 「content:"▶" / ""」
  - 보임 「clip-path:inset(50%)」 (소스 조각)
  - 안 보임 「display:none」
  - 앞이 같음 「이전 미달 공정: 」 button `process_detail_previous_process` — label · button
- [ ] 머리 ◀▶ 는 확보 기준 미달 공정을 최저 확보율이 낮은 차례로 넘기고, 옮긴 공정의 첫 미달 달을 연다. 기본 공정(최저 확보율)이 첫째라 ◀ 는 쓸 수 없다. — `tests/test_process_capa_detail_page.py::test_the_header_steps_through_shortfall_processes` · 확신 중
  - 앞이 같음 「미달 1/」
  - 앞이 같음 「미달 2/」
  - 앞이 같음 「**…**」 (틀)
  - 같음 화면 값 `process_detail_month` = `months[0]`
- [ ] HOME 「확보율 보정」 토글이 켜져 있고 이 공정·달에 증감이 있으면 「확보율 (HOME 표시)」 회색 줄이 선다(HOME 과 같은 계산). 토글이 꺼져 있거나 얹을 것이 없으면 줄이 없다 — 원 확보율과 같은 줄을 두지 않는다. — `tests/test_process_capa_detail_page.py::test_the_home_display_row_appears_only_when_home_adds_an_execution_delta` · 확신 중
  - 안 보임 「확보율 (HOME 표시)」
  - 보임 「확보율 (HOME 표시)」
- [ ] (the home transfer slot opens the cell and shows the origin band) — `tests/test_process_capa_detail_page.py::test_the_home_transfer_slot_opens_the_cell_and_shows_the_origin_band` · 확신 중
  - 안 보임 「칸에서 열었습니다」 — value · info
- [ ] 「투자 검토 대상」 표지와 산출 결과 링크는 근거 패널이 그 달 원인이 보유로도 부족일 때 단다 (단독 실행은 갈 페이지가 없어 글자로 물러선다) — KPI 아래에는 원인별 줄이 없다(2026-11-10 보드 c2-picked). 기간 전체의 원인별 달 수는 KPI 「부족 원인」 이다. — `tests/test_process_capa_detail_page.py::test_the_investment_mark_stands_in_the_evidence_panel_of_an_owned_shortfall_month` · 확신 중
  - 안 보임 「개월 — 산출 결과」 — value · caption
  - 같음 「:red-badge[투자 검토 대상]」 (조건부) — value · markdown
  - 같음 「사이드바에서 이 달 보유로도 부족 — 산출 결과」 차례 (조건부) — value · caption
- [ ] (the page identity lives in the guide not in the header) — `tests/test_process_capa_detail_page.py::test_the_page_identity_lives_in_the_guide_not_in_the_header` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (the product filter lists the process products and folds the rest) — `tests/test_process_capa_detail_page.py::test_the_product_filter_lists_the_process_products_and_folds_the_rest` · 확신 중
  - 보임 「거르기 밖」
- [ ] 경로 표가 「경로별 인자」 펼침의 첫 요소면 표 앞에 띄움이 선다 — 표 도구 막대가 펼침 머리 오른쪽 끝 아래 22px 를 덮어 머리를 누른 손이 막대 「Search」 에 먹혔다(2026-11-12 E2E · AGENTS 9장 「표 도구 막대」). 표는 기억 상자(`remembered_expander`) 안 도우미 함수에 있어 그물(`tests/test_table_toolbar.py`)이 보지 못한다. — `tests/test_process_capa_detail_page.py::test_the_route_factor_table_keeps_the_toolbar_off_the_expander_head` · 확신 중
  - 같음 「space」
  - 같음 「Dataframe」
- [ ] 「경로별 인자」 표의 UPEH(Main)·ST(MI)는 경로마다 하나만 값이다 — 다른 칸은 「None」 글자가 아니라 빈칸이다(Streamlit 1.63 `st.dataframe` 은 `placeholder` 가 없으면 결측 칸에 「None」). — `tests/test_process_capa_detail_page.py::test_the_route_factor_table_leaves_the_other_basis_cell_blank` · 확신 중
  - 같음 「」 — placeholder · dataframe · columns · value
- [ ] 선택지는 설비 일정이 없는 공정에서도 다섯 그대로다 — 빼면 세션 값이 선택지 밖으로 나가 지워진다(2026-11-12 사용자 답 k-c4). — `tests/test_process_capa_detail_page.py::test_the_section_chips_start_all_open_with_five_fixed_options` · 확신 중
  - 같음 「① Static · ② 일정 가용 · ③ 비가동 · ④ 단축 · ⑤ 비가동 일정」 차례 — options · pills
  - 보임 「① Static 기준 ▾」
- [ ] 「시트 엑셀」 은 표 도구 줄 오른쪽 끝(CSV 곁)에 늘 선다. 내용은 지금 화면 상태 그대로다 — 켠 구획만 행이 서고 접은 구획은 제목 줄(▸)뿐, 「제품별 소요대수」 를 켜면 펼친 제품 줄, 달 열은 화면 달 그대로, 둘째 시트는 호기 CSV 와 같은 표다(2026-11-10 보드 c2-picked). — `tests/test_process_capa_detail_page.py::test_the_sheet_xlsx_follows_the_screen_state` · 확신 중
  - 같음 「process_capa_detail_…_…_DEMO_Chip_Attach.xlsx」 (틀) — file_name
  - 같음 「상세 Capa · 단축 일정」 차례
  - 같음 「DEMO_Chip_Attach」
  - 보임 「 · r」
  - 다름 「—」
  - 앞이 같음 「설비 일정 참고 · Cut-off 10일」
  - 같음 「① Static · ② 일정 가용 · ③ 비가동 · ④ 단축 · ⑤ 비가동 일정」
  - 같음 「Static」
  - 같음 「전체」
  - 앞이 같음 「확보 기준(월별)」
  - 보임 「DA-01」
  - 보임 「소요대수 ▸」
  - 끝이 같음 「%」
  - 같음 「① Static · ② 일정 가용」
  - 앞이 같음 「펼침 · 분류 」
  - 안 보임 「비가동 기준」
  - 안 보임 「④ 단축」
  - 보임 「③ 비가동 ▸」
  - 보임 「④ 단축 ▸」
  - 보임 「⑤ 비가동 일정 ▸」
  - 안 보임 「DA-01」
  - 보임 「소요대수 ▾」
  - 앞이 같음 「└ 」
- [ ] 필요 단축 일정 링크는 「강조 공정」 칸 하나만 적는다 — 공정 필터(공용 조회 조건 0019 의 세션 칸)는 심지 않는다. 심은 [공정] 을 사용자가 지우면 빈 선택이 공용 프로필에 저장됐다(2026-10-22 결함). 필요 단축 일정은 별도 화면이라(2026-10-18) 가용설비 현황의 탭 칸도 건드리지 않는다. — `tests/test_process_capa_detail_page.py::test_the_shortening_link_highlights_the_card_without_planting_the_filter` · 확신 중
  - 안 보임 화면 값 `equipment_active_tab`
  - 안 보임 화면 값 `equipment_shortening_process_filter_v1`
  - 같음 화면 값 `equipment_shortening_highlight_v1` = `(DYNAMIC_PROCESS, HIGHLIGHT_FROM_DETAIL)`
- [ ] (the unit csv is this process only with the tab columns) — `tests/test_process_capa_detail_page.py::test_the_unit_csv_is_this_process_only_with_the_tab_columns` · 확신 중
  - 같음 「process_capa_detail_units_…_…_DEMO_Chip_Attach.csv」 (틀) — file_name · captured_downloads · session_state
- [ ] ④ 보기 고르기는 ④ 가 펼쳐진 동안만 서고, 고른 값은 이 세션 동안 남아 시트 엑셀 머리 값도 따른다(2026-11-12 사용자 답 q6 메모 · k-c6). — `tests/test_process_capa_detail_page.py::test_the_units_view_picker_follows_the_units_section` · 확신 중
  - 같음 「process_detail_units_view」 차례
  - 같음 「단축 필요만」
  - 보임 「단축 후 확보율」
  - 같음 화면 값 `process_detail_units_view` = `shortening`
- [ ] UPEH 가정 표지가 머리와 표 사이에 서면 막대는 그 표지 줄 오른쪽 빈 끝에 뜬다 — 띄움이 없다. — `tests/test_process_capa_detail_page.py::test_the_upeh_mark_stands_between_the_expander_head_and_the_route_table` · 확신 중
  - 보임 「UPEH 가정 미반영」 — value
  - 같음 「Dataframe」
- [ ] 끝까지 돈 실행 표지(`app.py`)가 없는 회차 — 페이지만 띄운 이 하네스가 그렇다 — 의 ◀▶ 는 프래그먼트만 돌리지 않고 앱 전체로 올린다(`rerun_app_unless_alone`). 표지가 있는 실제 앱에서 프래그먼트만 한 번 도는 것은 `tests/test_app_navigation.py` 가 본다. — `tests/test_process_capa_detail_page.py::test_without_a_finished_app_run_a_month_step_escalates_to_the_whole_page` · 확신 중
  - 같음 화면 값 `process_detail_month` = `months[1]`

### tests/test_process_detail_state.py

- [ ] (a cell click writes the transfer slot and switches with the theme) — `tests/test_process_detail_state.py::test_a_cell_click_writes_the_transfer_slot_and_switches_with_the_theme` · 확신 상
  - 손으로 봄(위 문장으로)
- [ ] 상한(10개)에서 거절된 HOME 칸 누름은 아무것도 남기지 않는다. 그림 선택은 값이 남는 위젯이고 브라우저는 거절된 뒤에도 그 선택을 들고 있다가 다음 조작마다 되보낸다. 상한을 본문에서 거르면 그 `st.rerun()` 이 그림을 그리기 전에 끊어 서버가 선택 값을 걷고, 탭 하나를 닫은 다음 회차에 되보낸 선택이 「바뀐 값」으로 다시 들어와 거절했던 칸으로 공정 Capa 상세가 열렸다(E2E 결함). — `tests/test_process_detail_state.py::test_a_home_cell_refused_at_the_tab_limit_does_not_come_back_on_a_later_run` · 확신 상
  - 안 보임 화면 값 `process_detail_queued`
  - 안 보임 화면 값 `process_detail_request`
  - 보임 「「공정 Capa 상세」」 — session_state
  - 같음 화면 값 `test_home_pick` = `26.03`
- [ ] 열린 탭으로 돌아온 첫 회차가 사용자 조작으로 끊기면 실행 표지는 앞 화면 그대로이고, 다음 회차는 같은 화면이다(`page_changed=False`). 그 회차도 이어 봐야 한다 — 출처 띠·가로 시작 달· HOME 방문의 공식 설비 기준이 말없이 걷히면 안 된다. 탭을 닫았다 다시 열면 새 방문이다. — `tests/test_process_detail_state.py::test_an_interrupted_return_to_the_open_detail_tab_still_continues_the_visit` · 확신 상
  - 같음 화면 값 `page_tabs_reentry` = `PROCESS_CAPA_DETAIL.path`
  - 같음 「official」
- [ ] 이미 연 탭으로 돌아온 회차(탭 줄이든 사이드바든)는 이어 본다(2026-10-24 사용자 결정) — 다른 화면을 보고 와도 HOME·카드 출처 띠, 가로 스크롤 시작 달, 설비 방문 기준이 남는다. 탭을 닫았다가 다시 열면(표지 없음) 지금처럼 새 방문이다. — `tests/test_process_detail_state.py::test_reentering_the_open_detail_tab_keeps_the_origin_bands_and_scroll_anchor` · 확신 상
  - 같음 「official」
- [ ] 위 대역 앱들은 이동 함수를 스스로 부른다. 실제 HOME 프래그먼트(`render_home_figures`)가 본문 첫 줄에서, 숨은 탭·그림 없음 조기 반환보다 **앞에서** 대기 칸을 꺼내 옮기는지는 여기서 지킨다 — 빠지거나 반환 뒤로 밀리면 칸 클릭이 아무 일도 하지 않고 대기 칸이 남는다. — `tests/test_process_detail_state.py::test_the_real_home_figures_fragment_switches_a_queued_cell_before_its_early_return` · 확신 상
  - 안 보임 화면 값 `process_detail_queued`
  - 같음 화면 값 `process_detail_request` = `request`

### tests/test_tilde_names_pages.py

- [ ] 필요 단축 일정 카드 링크로 연 공정 Capa 상세 — 출처 띠 끝 「카드는 「…」 기준」 은 주소 인자 `eq` 를 싣는다(2026-10-26 리뷰 — 「E2E~가정~X r9」 가 지움선, `![x](주소)` 는 이미지가 됐다). — `tests/test_tilde_names_pages.py::test_a_card_link_equipment_name_is_blocked_on_the_process_detail_band` · 확신 상
  - 보임 「카드~가정~F r9」 — title

### tests/test_upeh_assumption_controls.py

- [ ] (the percent set on the detail page holds on the first shortening run) — `tests/test_upeh_assumption_controls.py::test_the_percent_set_on_the_detail_page_holds_on_the_first_shortening_run` · 확신 상
  - 손으로 봄(위 문장으로)

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 카드를 그리기 전에 멈춘 회차에는 제목 아래 상자가 하나도 없어 CSS 가 제목을 감춘다. — `tests/test_app_navigation.py::test_a_card_only_screen_that_stops_before_its_card_leaves_the_heading_alone` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「VOC 게시판을 읽지 못함」
- [ ] 카드를 선언하고 공통 줄이 없는 화면(`defer_page_condition_slots(heading=False)`)이 패널 칸을 쓰면 패널만 선다 — 제목은 `app.py` 가 이미 세웠다. 차례는 「제목 → 패널 → 카드」 다. — `tests/test_app_navigation.py::test_a_declared_card_screen_opens_its_deferred_panel_without_a_second_heading` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 실제 `app.py` 배선(E2E #102) — 올라와 있는 「증설안」 r1 에 남이 r2 를 저장했다. — `tests/test_app_navigation.py::test_a_revision_saved_elsewhere_marks_the_header_and_the_scenario_badge` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「증설안 · r1」 button `sidebar_scenario_field` — label · button
  - 보임 「 · 저장된 리비전";」 — button
  - 보임 「증설안 · r1 」 — button
  - 보임 「 · 최신 r2 있음";」 — button
  - 보임 「:orange-badge[최신 r2 있음]」 — value · caption · button
- [ ] VOC 는 공통 조건을 읽지 않지만 글 목록 필터가 자기 조건 카드라 제목은 선다. — `tests/test_app_navigation.py::test_a_screen_with_only_its_own_card_keeps_the_heading` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 통합인증이 꺼진 `app.py`(개발 · 사내 PC · WebIDE · 시험)는 감사 기록기를 한 번도 부르지 않는다 — 세션 시작 · 비우기 · 넣기 모두 0 이고 요소 차례도 그대로다(설계서 AU13). — `tests/test_app_navigation.py::test_an_off_server_never_calls_the_audit_recorder` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 고를 수 있는 범위 밖의 조회기간은 매 회차 범위 끝으로 끼운다(2026-10-11 병합 전 리뷰). — `tests/test_app_navigation.py::test_an_out_of_range_period_is_snapped_back_each_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 화면 값 `production_month_range_v2` = `(format_month(MONTH_SELECTION_START), format_month(MONTH_SELECTION_END))`
- [ ] 팝업을 여는 칸 다섯 모두 다른 팝업 열림 키부터 비운다(AGENTS 2장 — 여는 콜백의 `forget_page_dialogs`). 한 실행에 팝업이 둘 불리면 `StreamlitInvalidLayoutContextError` 로 화면이 멈춘다(2026-10-10 브라우저 실측). 2026-10-11 병합 전 리뷰가 넷 중 하나만 고정돼 있다고 짚었다. — `tests/test_app_navigation.py::test_every_popup_opener_clears_the_other_popup_keys_first` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 강조색으로 칠한 단추(primary·primary 폼 제출)·multiselect 고른 칩의 글자색 스타일을 매 회차 그 회차 테마로 보낸다 — 어두운 테마의 밝은 강조색 위 Streamlit 흰 글자는 1.86:1 이었다(표준 목표 「가용설비 붙여넣기」·표준 대비 재공 현황 조회 조건 칩). 밝은 테마는 흰 글자 그대로다. — `tests/test_app_navigation.py::test_every_run_paints_the_accent_button_text_for_its_theme` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「button[kind="primary"]:not(:disabled)」 (소스 조각) — body · html
- [ ] 페이지가 `st.stop()` 으로 멈춘 실행은 끝까지 돈 실행이고, 다른 요청이 끊은 실행은 아니다. — `tests/test_app_navigation.py::test_only_a_page_that_stops_itself_counts_as_a_completed_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 화면 값 `complete` = `complete`
- [ ] 같은 숫자 — 값 칸으로 팝업을 열고 닫는 것은 열림 키와 초안만 바꾼다. 활성 리비전· `content_token`·조회기간과 HOME 의 Figure·글이 열기 전과 같다. AppTest 는 여는 콜백이 물러나는 길(앱 전체 재실행)을 탄다 — 프래그먼트 회차는 페이지를 아예 다시 그리지 않는다. — `tests/test_app_navigation.py::test_opening_and_closing_a_condition_dialog_leaves_the_numbers_alone` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 카드는 페이지보다 **먼저** 그린다 — 페이지가 `st.stop()` 해도 남는다. VOC 게시판을 읽지 못하면 VOC 는 오류만 적고 멈춘다. 그 회차에도 카드가 서고, 「조회 조건」 제목을 살리는 상자로 세지 않는다(제목은 CSS 가 감춘다). — `tests/test_app_navigation.py::test_the_app_credits_card_survives_a_screen_that_stops_early` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「VOC 게시판을 읽지 못함」
  - 안 보임 「st-key-condition_card_」
- [ ] 부트스트랩이 실패해 `st.stop()` 으로 끝나는 화면에도 머리 띠가 선다. 올라온 시나리오가 없으므로 앱 이름 두 줄이다(위 줄 메인 라벨 · 아래 줄 부제). — `tests/test_app_navigation.py::test_the_bootstrap_error_screen_still_shows_the_app_name_in_the_header` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 수 error = `1` — error
  - 보임 「content: "…";」 (틀) (소스 조각)
- [ ] 미저장 판정은 사이드바 시나리오 줄의 「미저장 변경」과 같은 함수다(`has_unsaved_scenario_changes`). — `tests/test_app_navigation.py::test_the_header_marks_unsaved_edits` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「 · 미저장 변경";」
  - 안 보임 「공식 v1」
- [ ] 머리 띠 위 줄은 이 세션에 적용 중인 시나리오·리비전과 상태다(2026-10-06 사용자 결정). 빈 저장소는 내장 시드를 공식 v1 로 올린다. 개발 정보는 머리 띠에 없다(사이드바 맨 아래 카드). — `tests/test_app_navigation.py::test_the_header_names_the_scenario_this_session_applied` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「content: "… · r1 … · 공식 v1";」 (틀)
  - 보임 「content: "… · 적용 26.01–26.12 · 내장 시드 」 (틀)
  - 안 보임 「demo.contact@example.invalid」 (소스 조각)
- [ ] HOME 을 무겁게 하지 않는다(2026-10-03 사용자 원칙). 머리 띠는 세션이 든 값만 읽는다 — 그리는 동안 시나리오 저장소 메서드도, DuckDB 연결도 한 번도 부르지 않는다. — `tests/test_app_navigation.py::test_the_header_reads_no_database_on_a_rerun` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 실제 `app.py` 배선 — 입장 화면 요약의 공식버전 확인 → HOME 제목 줄 칩 → 사이드바 불러오기. — `tests/test_app_navigation.py::test_the_home_main_case_chips_follow_the_real_official_check` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「증설안 · r1」 button `sidebar_scenario_field` — label · button
  - 같음 「primary」 — button
  - 같음 「secondary」 — button
  - 같음 「home_preference_case2_scenario」 — selectbox · button
- [ ] 규칙 23 — HOME 제목 줄의 주요 Case 칩도 회차마다 DB 를 읽지 않는다. — `tests/test_app_navigation.py::test_the_home_main_case_chips_read_no_database_on_a_rerun` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「load_global_main_cases」 (소스 조각)
- [ ] HOME 은 탭 없이 한 화면이라(2026-11-02) 주요공정 히트맵 줄·공정 필터 줄·`LOB 표시 조건` 카드·「HOME 설정」 상자가 늘 선다 — 「HOME 설정」 팝업을 연 회차에도 그대로다. — `tests/test_app_navigation.py::test_the_home_panel_rows_and_settings_box_stay_while_the_settings_popup_is_open` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 화면 값 `home_open_dialog` = `settings`
  - 같음 「sidebar_scenario_field · sidebar_period_field · dashboard_bottleneck_process_dialog_open · home_key_process_field」 차례
- [ ] 입장 화면은 무거운 부트스트랩보다 **먼저**, 그리고 **매 회차** 그려진다. — `tests/test_app_navigation.py::test_the_intro_overlay_is_drawn_before_the_bootstrap_on_every_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 내장 시드(공식버전 하나)에서 요약이 실제로 계산되어 나간다. 값은 회차마다 같다. — `tests/test_app_navigation.py::test_the_intro_summary_sends_every_official_month_once_per_value` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 앞이 같음 「#」 (소스 조각) — color · products · data
- [ ] 색인 화면은 모듈 상자의 머리이거나(모듈 있음) 그 자리에 홀로(모듈 없음) — 늘 한 번이다. — `tests/test_app_navigation.py::test_the_module_index_page_is_ordered_exactly_once_with_or_without_modules` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 조회기간은 팝업의 「적용」을 눌러야 바뀐다(2026-10-10 — 전에는 고르는 즉시 바뀌었다). — `tests/test_app_navigation.py::test_the_period_changes_only_when_applied_in_its_dialog` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 안 보임 「고를 수 있는 범위」 — value · caption
  - 같음 화면 값 `production_month_range_v2` = `before`
  - 같음 화면 값 `production_month_range_v2` = `('2026-02', '2026-04')`
  - 같음 「:material/check_circle: 적용 · 26.02–26.04」
  - 같음 「26.02 → 26.04」 button `sidebar_period_field` — label · button
- [ ] 사이드바 시나리오 줄은 회차마다 저장소를 읽지 않는다 — 팝업을 연 동안에만 읽는다. — `tests/test_app_navigation.py::test_the_scenario_field_reads_no_database_until_its_dialog_opens` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 페이지가 `st.stop()` 해도 Summary GAP 은 페이지 뒤에서 만든다(페이지보다 앞에서는 않는다). — `tests/test_app_navigation.py::test_the_summary_gap_is_warmed_after_a_page_that_stops` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「summary · page · warm」 차례
- [ ] Space FAB 전체 배치는 설비 편집본 세대를 올리지 않고 따로 대기한다. 그 대기분만 있어도 테마 단추가 묻게 표지를 단다 — 묻지 않고 새로고침하면 새 세션이 대기분을 잃는다. — `tests/test_app_navigation.py::test_the_theme_marker_counts_a_pending_fab_layout` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 누르면 공정 Capa 상세로 옮기는 HOME 세 월 그림의 둘째 누름 거름은 테마 버튼 iframe 에 한 번 실린다(`components/cell_press_guard.py`). 빠지면 칸 더블클릭의 둘째 누름이 떠나는 HOME 프래그먼트 회차를 청해 옮긴 화면 본문이 빈 채 남는다(2026-10-27 E2E). — `tests/test_app_navigation.py::test_the_toolbar_iframe_carries_the_second_press_guard_for_home_cell_charts` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 칸 선택을 켠 그림(HOME 두 월 그림·공정 Capa 상세 결합 캔버스·가용설비 비교 시트·제약 시뮬레이션 그래프와 계산표) 위에서 시작한 터치가 화면을 스크롤하게 하는 막이는 테마 버튼 iframe 에 한 번 실린다(`components/plotly_touch_scroll.py`). 빠지면 그 그림 위 터치 스크롤이 다시 막힌다. — `tests/test_app_navigation.py::test_the_toolbar_iframe_carries_the_touch_scroll_guard_for_home_cell_charts` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「.st-key-process_detail_summary_months .js-plotly-plot」 (소스 조각)
  - 보임 「.st-key-equipment_gap_sheet_chart .js-plotly-plot」 (소스 조각)
  - 보임 「.st-key-constraint_sim_rate_chart .js-plotly-plot」 (소스 조각)
  - 보임 「.st-key-constraint_sim_sheet_chart .js-plotly-plot」 (소스 조각)
- [ ] (a process with equipment shows kpis and figures) — `tests/test_constraint_simulation_page.py::test_a_process_with_equipment_shows_kpis_and_figures` · 확신 하 · 규칙 UI-TXT-01, UI-TXT-07
  - 같음 「DEMO_Chip_Attach」 — value
  - 같음 「DEMO PRODUCT A」 selectbox `constraint_sim_product` — value · selectbox
  - 같음 「제약 제품 확보율 충족 · 기존 제품 최저 확보율 · 기준 미달 달 (기존 제품) · 개조 대수」 차례 — label · metric
  - 안 보임 「**이 조건의 개조 창**」
  - 안 보임 「**개조 일정**」
  - 보임 「**월별 확보율**」
  - 보임 「**월별 계산표**」
  - 보임 「제약 120%」
  - 보임 「기준 HOME」
  - 보임 「개조 30일」
  - 안 보임 「저장하지 않는 시뮬레이션입니다」
  - 같음 「저장하지 않는 시뮬레이션입니다 — 조건은 이 세션에만 남고 다른 사람에게 보이지 않습니다. 공식 확보율·HOME·필요 단축 일정은 그대로입니다.」 — help · caption · value
- [ ] (the process param is taken once and the theme stays) — `tests/test_constraint_simulation_page.py::test_the_process_param_is_taken_once_and_the_theme_stays` · 확신 하
  - 같음 「DEMO_Chip_Attach」 — value
  - 안 보임 「process」 (소스 조각)
  - 보임 화면 값 `theme`
- [ ] 로직 분석 식 세 줄(대당 Capa · 대당 일 Capa · 일 표준 가능량)도 적힌 수로 검산되거나 「≈」 다 (`standard_target_capa.logic_formula_text` — 화면 대본으로 그린다). — `tests/test_formula_text.py::test_the_logic_analysis_lines_recompute` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-DAT-07
  - 손으로 봄(위 문장으로)
- [ ] 적어 둔 답변이 있으면 다른 화면에서도 VOC 탭에 점이 서고 테마 단추 · 떠나기 확인 표지가 선다 — 새로고침 · 테마 전환이 확인 없이 지우지 않는다(아침 보드 X1). — `tests/test_page_tabs.py::test_a_kept_voc_reply_marks_the_voc_tab_and_the_theme_button` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「VOC — 적어 둔 답변 1건」 — title
- [ ] (a module page becomes a tab without server paths) — `tests/test_page_tabs.py::test_a_module_page_becomes_a_tab_without_server_paths` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「데모 화면 · extension · mod-demo_ok-main」 차례 — label · icon · href
  - 같음 「구현 중」 — wip
  - 같음 「데모 화면」 — pages
- [ ] (a queued tab switches the page) — `tests/test_page_tabs.py::test_a_queued_tab_switches_the_page` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「Capa LOB Summary」 차례 — value · title
  - 안 보임 화면 값 `page_tabs_queued_switch`
- [ ] HOME 계산 중에 누른 탭은 서버가 곧바로 세운 새 회차(`runner.fastReruns`)의 맨 앞 (`st.navigation()` 바로 뒤)에서 옮긴다 — 그 회차는 HOME 본문(`get_home_simulation`)을 부르지 않는다(사내 리뷰 202610271800 발견 3). 콜백이 적은 대기 칸을 그 회차에 적어 재현한다. — `tests/test_page_tabs.py::test_a_tab_pressed_while_home_computes_moves_before_home_computes_again` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「home」 차례
- [ ] 다른 탭을 닫아도 지금 화면은 그대로이고, 닫은 화면을 다시 열면 보던 조건이 이어진다. — `tests/test_page_tabs.py::test_closing_a_background_tab_keeps_the_page_and_its_conditions` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「STEP별」 segmented_control `unit_capacity_view_mode` — value · segmented_control
- [ ] (closing the active tab moves to its right neighbour) — `tests/test_page_tabs.py::test_closing_the_active_tab_moves_to_its_right_neighbour` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 산출 결과 「표시 방식」은 같은 카드의 「집계 수준」처럼 다른 탭에 갔다 와도 남는다. — `tests/test_page_tabs.py::test_conditions_survive_a_tab_round_trip` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「app_pages/calculation_result.py」 — active
  - 같음 「STEP별」 segmented_control `unit_capacity_view_mode` — value · segmented_control
  - 같음 「양산」 selectbox `unit_capacity_detail_level` — value · selectbox
- [ ] 끌어서 차례 바꾸기(2026-11-02 사용자 요청) — 고정하지 않은 탭을 옮긴 그림(`order`)이 오면 다음 회차의 data 가 그 차례와 받은 번호(`seq`)를 싣고, 지금 화면은 그대로다. 고정 탭(HOME)은 그림이 어디에 두든 고정 묶음에 남는다. — `tests/test_page_tabs.py::test_moving_a_tab_through_the_app_keeps_the_new_order_and_the_page` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] (opening two pages lists both with home pinned first) — `tests/test_page_tabs.py::test_opening_two_pages_lists_both_with_home_pinned_first` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「load_conversion」 — href
  - 같음 「」 — href
  - 같음 「page_tabs_strip」 — key
  - 손으로 봄 — 못 푼 기대 `MAX_TABS`(코어 글을 풀지 못함)
  - 같음 「HOME」 — pages
  - 같음 「생산 계획」 — load_conversion · pages
- [ ] 테마 단추의 「저장 안 함」 확인도 탭 점과 같은 판정이다 — 전에 빠져 있던 두 초안이 든다. — `tests/test_page_tabs.py::test_past_data_and_scenario_table_drafts_mark_their_tabs_and_the_theme_button` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 고정한 탭은 왼쪽으로 가고 × 가 없다. HOME 도 고정을 풀면 닫힌다. 다른 화면으로 옮겨도 고정은 남고, 닫은 HOME 을 사이드바로 다시 열면 끝에 고정 없이 붙는다. — `tests/test_page_tabs.py::test_pinning_and_unpinning_through_the_app_keep_pinned_tabs_left` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 진짜 프래그먼트 회차로 본다 — HOME 이 끝까지 돈 뒤 다른 탭을 고정하면 콜백만 도는 회차와 빈 프래그먼트 회차만 돌고 HOME 본문은 다시 오지 않는다(바탕 3aad85d 는 앱 전체 회차 — 사본에서 델타 259개·HOME 진행 막대 12/12). 고정은 세션 목록에 들어 다음 앱 전체 회차의 data 가 싣는다. — `tests/test_page_tabs.py::test_pinning_on_a_finished_home_reruns_only_the_empty_fragment` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 화면 값 `page_tabs_pinned` = `(H, A)`
  - 같음 화면 값 `page_tabs_open` = `(H, B, A)`
  - 같음 화면 값 `page_tabs_order_seq` = `1`
  - 같음 화면 값 `page_tabs_epoch` = `epoch`
- [ ] (reentering an open tab marks reentry but a new page does not) — `tests/test_page_tabs.py::test_reentering_an_open_tab_marks_reentry_but_a_new_page_does_not` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 화면 값 `page_tabs_reentry` = `None`
  - 같음 화면 값 `page_tabs_reentry` = `H`
  - 같음 화면 값 `page_tabs_reentry` = `A`
- [ ] (the scenario management tab is remembered across a tab round trip) — `tests/test_page_tabs.py::test_the_scenario_management_tab_is_remembered_across_a_tab_round_trip` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 탭 줄은 세션·선언만 읽는다 — 그리는 동안 저장소·연결 호출이 0 이다. — `tests/test_page_tabs.py::test_the_tab_strip_reads_no_database_on_a_rerun` · 확신 하 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 칸 선택 콜백은 브라우저가 쥔 칸을 적는다 — 빈 선택(고른 칸이 풀림) · 축 밖 점이면 지운다. — `tests/test_process_capa_view.py::test_a_cell_click_records_the_cell_the_browser_holds` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (a cell click writes the month of the cell) — `tests/test_process_capa_view.py::test_a_cell_click_writes_the_month_of_the_cell` · 확신 하
  - 같음 화면 값 `process_detail_month` = `expected`
  - 같음 화면 값 `process_detail_evidence_box` = `True`
- [ ] HBM·EDP 호기도 기존보유도 없는 공정은 채울 입력이 없다 — 빈 상태 평문이다(UI-TXT-04). 저장본 · 이름 · Cut-off 를 다 지난 공정이라 풍선은 이 공정에 빠진 조건만 적는다. — `tests/test_process_capa_view.py::test_a_process_without_counted_units_is_a_plain_line_with_the_rule_in_its_help` · 확신 하 · 규칙 UI-TXT-04
  - 같음 「일정 가용·비가동·단축·비가동 일정(②~⑤)은 사용기준 HBM·EDP 호기나 기존보유가 있는 공정에만 섭니다.」 — help · caption
  - 보임 「사용기준 HBM·EDP」
  - 안 보임 「Cut-off」
- [ ] (an entry reopens only the section its path points at) — `tests/test_process_capa_view.py::test_an_entry_reopens_only_the_section_its_path_points_at` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (an entry without a known path leaves the sections) — `tests/test_process_capa_view.py::test_an_entry_without_a_known_path_leaves_the_sections` · 확신 하
  - 같음 「summary」 차례
- [ ] Cut-off 를 적을 곳은 가용설비 현황이다 — 자리에는 마크만, 길은 Alarm 줄이다(UI-NTF-08). — `tests/test_process_capa_view.py::test_an_input_missing_from_another_screen_is_a_mark_with_the_road_in_its_alert` · 확신 하 · 규칙 UI-NTF-08
  - 안 보임 caption — caption
  - 같음 「AVI — 설비 일정 없음: Cut-off 미기재」 — short
  - 앞이 같음 「공정 Capa 상세 · AVI — 가용설비 현황의 공정별 Cut-off」 — full
  - 손으로 봄 — 못 푼 기대 `EQUIPMENT_SCREEN`(코어 글을 풀지 못함)
- [ ] (contributing units list the shortened and new units of that month) — `tests/test_process_capa_view.py::test_contributing_units_list_the_shortened_and_new_units_of_that_month` · 확신 하
  - 같음 「→ EQ-23 27.02.26→27.02.08 (−18일, +1.60) · → 추가1 신규 필요 Qual 27.02.10 (+0.50)」 차례
  - 끝이 같음 「· 반입 전」
  - 같음 「→ EQ-23 27.02.26→27.02.08 (−18일, +0.40)」 차례
- [ ] 저장본 없음은 공정마다 다른 일이 아니라 설비 DB 전체의 일이다 — 글에 공정을 넣으면 고를 때마다 Alarm 줄이 는다. id · 코드 · 짧은 글이 같아야 알림창 한 번, 줄 하나다(UI-NTF-07). — `tests/test_process_capa_view.py::test_no_snapshot_is_one_alert_whichever_process_is_open` · 확신 하 · 규칙 UI-NTF-07
  - 앞이 같음 「공정 Capa 상세 — 설비 DB 에 저장된 설비 마스터가 없습니다.」 — full
  - 손으로 봄 — 못 푼 기대 `EQUIPMENT_SCREEN`(코어 글을 풀지 못함)
- [ ] (the canvas is remembered a few times in the session) — `tests/test_process_capa_view.py::test_the_canvas_is_remembered_a_few_times_in_the_session` · 확신 하
  - 같음 화면 값 `same` = `True`
  - 같음 화면 값 `kept` = `CANVAS_MEMO_LIMIT`
- [ ] (the canvas key moves with every drawn condition) — `tests/test_process_capa_view.py::test_the_canvas_key_moves_with_every_drawn_condition` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 맨 아래 필요 단축 일정 링크 — 그 카드에서 왔으면(「← 필요 단축 일정」 이 같은 길) 서지 않고, 일정 부족 달이 있는 공정에도 선다(2026-11-10 답 Q2-8 — 근거 패널의 그 달 단추는 그 달을 골라야 서서 처음 연 달이 일정 부족 달이 아니면 길이 없었다). KPI 아래에는 「일정 n개월 — 필요 단축 일정」 줄이 없다(2026-11-10 보드 c2-picked). — `tests/test_process_capa_view.py::test_the_closing_link_steps_aside_only_for_a_visit_from_the_card` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] Static 대비 일정은 Summary 안쪽 탭이다(2026-10-24) — 바깥·안쪽 기억 칸을 함께 적는다. — `tests/test_process_capa_view.py::test_the_gap_link_remembers_the_static_tab_without_touching_its_widget_or_filters` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] KPI 회색 줄은 바뀌는 값 · 기준 표지만이다 — 늘 같은 「월별 확보 기준」 · 대책의 「설비 일정 기준」 은 걷고 `?` 풍선과 Guide 가 말한다(2026-11-20 갈래 판정, 설계 규칙 UI-TXT-01 · UI-TXT-05). 「Static 기준 | UPEH 가정 기준」 과 「가정 전 n」 은 남고, 「달 수」 는 값의 단위라 남는다. 부족 원인 꼬리 「일정은 설비 일정」 은 값에 「일정 n」 이 설 때만 붙는 기준 표지다 — 설비 일정 계획이 없을 때(`None`)도, 있어도 일정 부족 달이 없을 때(0)도 붙지 않는다(2026-11-21 갈래 판정). — `tests/test_process_capa_view.py::test_the_kpi_grey_lines_keep_values_and_basis_marks_and_the_help_says_the_rest` · 확신 하 · 규칙 UI-TXT-01, UI-TXT-05
  - 같음 「없음」 — value · label · metric
  - 보임 「확보 기준(월별)」 — help · label · metric
  - 보임 「설비 일정 기준 가용」 — help · label · metric
  - 앞이 같음 「설비 일정 기준」 — help · label · metric
- [ ] Alarm 줄에는 표 곁이 없다 — 전문 끝은 「위」 가 아니라 ① 로 가리킨다. — `tests/test_process_capa_view.py::test_the_missing_input_alarm_points_at_the_official_table_without_a_place_word` · 확신 하
  - 끝이 같음 「① Static 기준은 그대로입니다.」
  - 안 보임 「위」
  - 끝이 같음 「① Static 기준은 그대로입니다.」 — full
- [ ] (the month next screens read that month cause and schedule) — `tests/test_process_capa_view.py::test_the_month_next_screens_read_that_month_cause_and_schedule` · 확신 하
  - 같음 「이 달 보유로도 부족 — 산출 결과」
  - 같음 「이 달 가용 불일치 — 가용설비 현황」
  - 같음 「이 달 일정 부족 — 필요 단축 일정」
- [ ] (the month steps stop at the axis ends) — `tests/test_process_capa_view.py::test_the_month_steps_stop_at_the_axis_ends` · 확신 하
  - 같음 화면 값 `process_detail_month` = `expected`
  - 같음 화면 값 `process_detail_evidence_box` = `True`
- [ ] 맨 아래 링크가 서지 않는 공정에서도 두 화면의 설비 기준이 갈린다는 풍선이 남는다. — `tests/test_process_capa_view.py::test_the_next_screen_button_keeps_the_balloon_of_the_closing_link` · 확신 하
  - 같음 「두 화면의 설비 기준이 다릅니다」 button `to_shortening` — help · button
- [ ] (the prescription counts this process plan) — `tests/test_process_capa_view.py::test_the_prescription_counts_this_process_plan` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 경로별 인자 표는 선언 공정일 때만 「부하량 근거」 칸을 더한다 — 자리 글은 늘리지 않는다 (설명은 칸 머리 풍선 · Guide). — `tests/test_process_capa_view.py::test_the_route_table_shows_the_load_basis_only_for_a_declared_process` · 확신 하
  - 안 보임 caption — caption
  - 같음 「부하량 근거」 (조건부) — columns · value · dataframe
  - 같음 「Buffer Wafer × Core 구분_Chip · 」 차례 (조건부) — value · dataframe
- [ ] 지난 달(오늘이 든 생산월 앞)은 단축으로 바꿀 수 없다 — KPI 「일정」 은 그 달을 세지 않는다. — `tests/test_process_capa_view.py::test_the_schedule_cause_skips_months_before_today` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (the sections seed all open and keep only known ids) — `tests/test_process_capa_view.py::test_the_sections_seed_all_open_and_keep_only_known_ids` · 확신 하
  - 같음 「summary · units」 차례
- [ ] ④ 보기를 「단축 필요만」 으로 고르면 시트 엑셀의 ④ 도 그 줄만이다 — 그림과 같은 행 모델이다. — `tests/test_process_capa_view.py::test_the_sheet_follows_the_units_view_of_the_screen` · 확신 하
  - 보임 「단축 후 확보율」
- [ ] 시트 머리 값 「비가동 기준」 · 「④ 단축」 은 화면 고르기 값 그대로이고, 그 구획(③ · ④)이 시트에 펼쳐 섰을 때만 선다(2026-11-12 사용자 답 k-c6 — 화면과 같게). — `tests/test_process_capa_view.py::test_the_sheet_heading_writes_the_two_pickers_only_for_drawn_sections` · 확신 하
  - 같음 「Static」
  - 같음 「전체」
  - 같음 「일정」
  - 같음 「단축 필요만」
  - 안 보임 「비가동 기준」
  - 안 보임 「④ 단축」
- [ ] 시트 엑셀은 회차마다 만들지 않는다 — 조건이 같으면 세션에 기억한 바이트를 쓰고(달 칸 누름 · 다른 위젯), 조건이 바뀐 회차에만 만든다. 기억은 몇 벌뿐이다. — `tests/test_process_capa_view.py::test_the_sheet_is_built_once_per_condition_and_remembered_a_few_times` · 확신 하
  - 같음 화면 값 `built_once` = `1`
  - 같음 화면 값 `built` = `5`
  - 같음 화면 값 `kept` = `SHEET_MEMO_LIMIT`
- [ ] 시트 키는 고른 달을 받지 않는다(달 칸을 눌러도 시트는 그대로) — 머리 값 줄(시나리오 이름 · 설비 기준) · 펼침 · UPEH 가정이 바뀌면 바뀐다. — `tests/test_process_capa_view.py::test_the_sheet_key_follows_the_heading_and_the_drawn_conditions` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 시트 머리 값 「구획」 은 시트에 실제로 선 구획만 적는다 — 설비 일정이 서지 않으면 ② ~ ⑤ 칩이 켜져 있어도 ① 뿐이고, 그 ① 마저 접었으면 「모두 접힘」 이다. — `tests/test_process_capa_view.py::test_the_sheet_sections_line_names_only_the_sections_the_sheet_draws` · 확신 하
  - 같음 「① Static」
  - 같음 「모두 접힘」
  - 같음 「① Static · ② 일정 가용 · ③ 비가동 · ④ 단축 · ⑤ 비가동 일정」
  - 같음 「① Static · ② 일정 가용 · ③ 비가동 · ⑤ 비가동 일정」
  - 같음 「① Static · ② 일정 가용 · ③ 비가동」
- [ ] KPI 회색 줄은 좁은 창에서 끝이 말줄임으로 잘린다. 「확보 기준 미달」 이 「월 최대 −6대 · 기간 합 아님」 이던 때 1024px 창에서 「… 기간 합…」 만 남아 기간 합으로 읽혔다 — 회색 줄은 월 최대 대수만 두고 「기간 합이 아닙니다」 는 `?` 풍선에 둔다. — `tests/test_process_capa_view.py::test_the_shortage_caption_keeps_its_negation_in_the_help` · 확신 하
  - 같음 「월 최대 −6대」 — metric · label
  - 보임 「기간 합이 아닙니다」 — help · metric · label
- [ ] (the shortening card stands only when the month is not met) — `tests/test_process_capa_view.py::test_the_shortening_card_stands_only_when_the_month_is_not_met` · 확신 하
  - 같음 「④ 단축 근거 (설비 일정 · 목표 110%)」 — title
  - 앞이 같음 「목표 」
  - 보임 「 × 109.5%」
  - 보임 「구간 」
  - 보임 「바닥 」
  - 보임 「→ 단축 후 」
  - 앞이 같음 「상태: 」
- [ ] ④ 단축 근거의 「가용 → 호기 +x … → 단축 후」 는 그 달 식이다 — 호기 줄 증분의 합이 단축 후 − 가용과 맞아야 한다(소수 둘째 자리 반올림 차이만). 앞 달에 당겨 뒤 달을 메운 호기가 대상 월 몫을 적으면 어긋난다(E2E 2026-10-26 — 27.01 4.00→5.50 인데 +0.05). — `tests/test_process_capa_view.py::test_the_shortening_card_unit_gains_add_up_to_the_month_after_shortening` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 월별 표 두 종류의 껍데기가 달 칸 몫을 걸고, 그 몫은 달 칸 두 칸이다. HOME · 가용설비 · 제약 · 공정 상세는 이 인자를 주지 않아 지금 폭 그대로다. — `tests/test_split_column_width.py::test_monthly_tables_ask_for_the_month_room` · 확신 하
  - 보임 「min(clamp(810px, 81.413%, 876px), calc(100% - …px))」 (틀) (소스 조각) — body · html
  - 안 보임 「month_room_px」 (소스 조각)
- [ ] 바닥 아래로 좁아진 라벨 컬럼은 캔버스가 바닥 폭을 지키고 스크롤한다. 표가 길어 네이티브 막대는 표 끝에 떨어지니 월 쪽과 같은 위쪽 막대를 쓰고, 높이가 같아 두 표의 첫 행이 맞는다. — `tests/test_split_column_width.py::test_the_label_canvas_scrolls_under_its_own_bar_at_the_floor` · 확신 하
  - 같음 「.st-key-demo_label_scroll · .st-key-demo_month_scroll」 차례 — target_selector
  - 다름 「월별 데이터 가로 스크롤」 — aria_label
  - 보임 「.st-key-demo_label_scroll {」 (소스 조각) — body · html
  - 보임 「scrollbar-width: none !important;」 (소스 조각) — body · html

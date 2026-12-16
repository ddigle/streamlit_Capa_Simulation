# 화면별 점검표 — 가용설비 현황 (`available_equipment_status`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/available_equipment_status.py` · 주소 `available_equipment_status`
- 항목 477(확신 상 56 · 중 262 · 하 159) · 화면에서 찾을 것이 있는 항목 327 · 손으로 볼 항목 100 · 찾을 것 1078(화면 글 · 요소 876)
- 기계용: [`available_equipment_status.json`](available_equipment_status.json)

## UI-ACC-02 · 좁은 폭에서는 줄이고 · 합치고 · 쌓는다

> 판단: 창을 반으로 줄이면 무엇이 잘리거나 겹치나?

- [ ] (the history and downloads render in the tab) — `tests/test_equipment_master_tab.py::test_the_history_and_downloads_render_in_the_tab` · 확신 중 · 규칙 UI-ACC-02, UI-TXT-01
  - 안 보임 columns — columns
  - 안 보임 「바로 다시 그립니다」 — value · caption

## UI-CON-02 · 한 개념 한 이름 — 바꾸면 한 번에

> 판단: 이 이름이 가리키는 것이 앱에 하나뿐인가? 바꾼 옛 이름이 어디에 남았나?

- [ ] 호기 목록 보기의 입력 비가동 표지는 「이 목록에 없음」 한 뜻이다 — 「입력 비가동 반영」(이 값에 들었다는 꼬리)을 쓰지 않아 표지와 풍선이 거꾸로 읽히지 않는다(설계 규칙 UI-CON-02). 표지는 혼자 한 줄을 세우지 않고 「조회 결과 · 표시」 전환 줄 오른쪽 끝 칸(시트의 「내려받기 ▾」 자리)의 작은 글이다(설계 규칙 UI-LAY-13 · UI-TXT-04). — `tests/test_manual_downtime_static_gap.py::test_the_unit_list_says_the_input_is_not_in_the_list_with_a_one_way_marker` · 확신 중 · 규칙 UI-CON-02, UI-LAY-13, UI-TXT-04
  - 같음 「입력 비가동(가용설비 현황 › Preference)은 호기에 잇지 않은 공정 × 달 손실이라 이 목록에 없습니다 — `시트` 의 설비 일정 기준 대여(비가동) · 가용에는 듭니다.」 — help · caption · value
  - 안 보임 「반영」
  - 보임 「이 목록에 없음」
  - 보임 「이 목록에 없습니다」

## UI-DAT-11 · 상태 표지는 일어난 것만 · 서로 어긋나지 않게

> 판단: 이 화면의 표지 둘이 서로 다른 말을 하나? 표지가 말하는 일이 실제로 일어났나?

- [ ] 「표 보기 · 필터」 표지 · 잠김 풍선은 편집표에 **건** 보기를 따른다(설계 규칙 UI-DAT-11). 작은 편집표는 폼 밖이라 필터 값을 고르는 즉시 회차가 돈다 — 고르기만 하고 「보기 적용」 을 누르지 않으면 표는 아직 거르지 않고 행 추가 · 삭제도 열려 있으니 표지가 없다. 적용한 뒤 칸을 비우기만 하면 표는 아직 걸러져 잠겨 있으니 표지가 남는다. — `tests/test_equipment_pages.py::test_the_filter_mark_follows_the_applied_view_not_the_picked_one` · 확신 상 · 규칙 UI-DAT-11
  - 같음 「표 보기 · 」 차례

## UI-INP-07 · 못 하는 조작은 잠그고, 없는 기능만 숨긴다

> 판단: 이 조작은 지금만 못 하나(→ 잠금 + 까닭), 이 화면에 아예 없나(→ 숨김)? 잠근 단추가 서버가 판정해야 하는 단추인가? 꺼진 단추의 까닭 풍선을 마우스와 키보드로 열 수 있나? 등급 때문에 못 하는 것인가(→ 숨김 — 예외), 그 자리가 값을 보이던 곳인가(→ 값만)?

- [ ] 「한 단계 되돌리기」 는 「리비전 저장」 과 같은 제출 단추다 — 출납은 묶어 보내므로 회차의 단계 수는 브라우저보다 늦어 잠그면 방금 고친 것을 되돌리는 누름을 놓친다. 잠그지 않고 누른 회차에 판정해 알림창이 알린다(설계 규칙 UI-INP-07, g5-09). 무엇을 되돌리나는 풍선이다. — `tests/test_equipment_master_tab.py::test_the_undo_button_stays_live_and_answers_when_there_is_nothing_to_undo` · 확신 중 · 규칙 UI-INP-07
  - 같음 「한 단계 되돌리기」 button `equipment_master_undo_v1` — label · button
  - 보임 「일괄 삭제」 button `equipment_master_undo_v1` — help · button
  - 같음 「되돌릴 고침이 없습니다」 차례
- [ ] 남이 그 설비 시나리오에 새 리비전을 저장해 세션이 낡으면 머리 줄 표지 「일정 잠김」(풍선이 낡음 글) · 상태 알림 `EQ-19` 와 시나리오 칸 잠금이 선다 — 세 문장 상자는 걷었다(2026-11-08 사용자 답 c1). 표지는 머리 줄의 늘 서 있는 칸 안이라 오른쪽 칸·표 고르기 자리가 그 회차 전후로 같다(R21 — CCv2 마운트 앞 요소가 생기면 마운트가 다시 선다). 표 data 의 잠금 까닭에 낡음 글이 실린다. — `tests/test_equipment_master_tab_scenarios.py::test_a_stale_warning_that_appears_keeps_the_tab_layout_in_place` · 확신 중 · 규칙 UI-INP-07
  - 안 보임 「stale」 (소스 조각)
  - 안 보임 「가 더 새롭습니다」
  - 보임 「가 더 새롭습니다」 — value · help · caption
  - 보임 「가 더 새롭습니다」 — full
  - 보임 「가 더 새롭습니다」 — stale
- [ ] 남이 그 가정 시나리오에 다른 배치를 저장한 낡은 세션의 배치 잠금 — 자리에는 표지 「배치 잠김」 한 마디이고(Space 현황 표지와 같은 꼴, 설계 규칙 UI-TXT-01 · UI-INP-07), 무엇이 잠기는지 한 문장과 까닭은 풍선이다. 「잠겨 있어 있던」 이 어색했고, 까닭 글(「… 저장됐습니다 — 배치를 고치려면 …」)을 「— 까닭」 으로 이어 대시 둘이 이어 붙었다(E2E) — 까닭은 그 뒤 둘째 문장이다. — `tests/test_equipment_master_tab_scenarios.py::test_the_layout_lock_is_a_mark_whose_help_gives_the_reason_as_a_second_sentence` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 수 caption = `1` — caption · value
  - 앞이 같음 「배치 편집이 잠겨 있어, 원래 있던 호기의 배치 칸은 고칠 수 없고 새 호기는 자리 없이 들어갑니다. 」 — help · caption · value
  - 안 보임 「잠겨 있어 있던」 — help · caption · value
  - 보임 「다른 배치가 저장됐습니다 — 배치를 고치려면 최신」 — help · caption · value
  - 같음 「배치 편집이 잠겨 있어, 원래 있던 호기의 배치 칸은 고칠 수 없고 새 호기는 자리 없이 들어갑니다.」
- [ ] 바뀐 것이 없으면 잠긴 단추의 풍선이 까닭을 먼저 말하고 곁 캡션은 없다(설계 규칙 UI-INP-07 · UI-TXT-07). 편집이 생기면 까닭이 빠지고 뜻만 남는다. — `tests/test_equipment_save_preflight.py::test_the_popup_save_says_why_it_is_locked_in_its_balloon` · 확신 상 · 규칙 UI-INP-07, UI-TXT-07
  - 같음 「저장할 변경이 없습니다. 올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다.」 — help · button
  - 안 보임 「저장할 변경이 없습니다.」 — value · caption
  - 같음 「올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다.」 — help · button
- [ ] 옛 r1 을 고르면 값 줄 · 확인 체크 글이 새 번호 · 비가동 · 일정 없음 · 바뀌는 호기 수와 「r1 뒤에 공통 대장에 든 호기 n대」 를 적고 설명은 단추 풍선이 말하며, 확인 체크를 켜야 단추가 선다 (검수표 11/02 equip-41). 되돌리면 r3 이 r1 의 일정으로 서고 공식으로 발행되며, 이 세션(저장 안 한 편집 없음)이 r3 으로 옮긴다. 공통 대장은 그대로다. — `tests/test_equipment_scenario_screens.py::test_the_tab_restores_an_old_revision_after_a_confirm_that_says_what_changes` · 확신 중 · 규칙 UI-INP-07
  - 보임 「r2는 「운영 일정」 의 최신이라 되돌릴 것이 없습니다」
  - 보임 「새 리비전 r3 · 비가동 1행 → 1행 · 일정 없음 1대(새로 빠짐 1대) · 공식 v3 지정」
  - 안 보임 「그대로 남습니다」
  - 안 보임 「「일정 없음」 이 됩니다」
  - 앞이 같음 「위 확인 체크를 켜면 누를 수 있습니다. r1의 일정(날짜 여섯·시나리오 메모·비가동)을 새 리비전 r3으로 저장」 — help · button
  - 끝이 같음 「공식 설비 시나리오라 저장과 같이 새 리비전을 공식으로 지정합니다 — 지정하지 않은 더 새 리비전이 있으면 지정하지 않습니다.」 — help · button
  - 같음 「r1의 일정으로 되돌립니다 — 호기 2대의 일정이 바뀌고, r1 뒤에 공통 대장에 든 호기 1대는 「일정 없음」 이 됩니다.」 — label
  - 앞이 같음 「r1의 일정(날짜 여섯」 button `equipment_scenario_manage_restore_v1` — help · button
  - 보임 「「운영 일정」 r1의 일정으로 되돌려 r3을 저장했습니다(일정이 바뀐 호기 2대).」
  - 보임 「공식 v3으로 지정했습니다.」
  - 보임 「이 세션을 r3으로 옮겼습니다.」
  - 같음 화면 값 `schedule_revision_id` = `third`
  - 같음 「restore」
  - 같음 「운영 일정 · 공식 v3 · r3 · ● r3」 차례
- [ ] 저장하지 않은 편집이 있으면 「불러오기」 가 잠기고 그 동안만 풍선이 까닭을 말한다 — 체크로 풀리면 풍선이 없다(설계 규칙 UI-INP-07). — `tests/test_equipment_scenario_session.py::test_a_load_locked_by_unsaved_edits_says_why_only_while_locked` · 확신 상 · 규칙 UI-INP-07
  - 손으로 봄(위 문장으로)

## UI-INP-08 · 붙여넣기 · 양식 창은 한 꼴

> 판단: 이 창 안에 글 칸 · 입력 칸 · 작업 줄 말고 다른 글이 있나? 적용이 왼쪽, 양식이 오른쪽 한 줄이고 창 제목 옆인가? 글 칸 라벨이 창 제목을 거듭하지 않나? 창을 키울 수 있나?

- [ ] 내려받은 「현재 데이터」 를 그대로 다시 올리면 미리보기가 「바뀔 행 2행 · 기존 대체 2건」 이라고 해 내려받기 캡션 「그대로 붙여넣어도 통과합니다」 와 어긋났다(E2E — 실제로 바뀐 칸 0). 바뀌는 줄만 세어 「바뀌는 값 없음 · 바뀔 행 0행」 이고 같은 값 그대로인 줄은 「변경 없음」 으로 센다. 한 칸을 고치면 그 줄만 바뀔 행이다. — `tests/test_equipment_master_tab_scenarios.py::test_reimporting_the_current_data_counts_no_row_to_change` · 확신 중 · 규칙 UI-INP-08
  - 보임 「**설비 마스터 · 바뀌는 값 없음 · 바뀔 행 0행**」
  - 앞이 같음 「**설비 마스터 · 바뀔 행 1행** · 공통 칸 1」
  - 안 보임 「넣은 뒤 편집본」

## UI-LAY-01 · 설정은 사이드바 설정 상자

> 판단: 이 단추는 공용 값을 고치는 팝업을 여나? 그렇다면 사이드바 설정 상자다.

- [ ] 저장본이 없으면 첫 화면이 세 데이터를 건수와 함께 짚는다 — 설비 마스터 · 운영 비가동 줄은 넣는 팝업으로 가는 단추를 달고, Cut-off 줄은 건수만이다(공용 설정이라 사이드바 「가용설비 설정」 상자가 연다 — 설계 규칙 UI-LAY-01 · AMB-07 (가)). — `tests/test_equipment_pages.py::test_the_empty_page_lists_the_three_inputs_with_counts_and_links` · 확신 상 · 규칙 UI-LAY-01
  - 안 보임 「**설비 마스터** 0건」 — value · markdown
  - 보임 「✗ **설비 마스터** 0건」 — value · markdown
  - 보임 「✗ **비가동 일정** 0건」 — value · markdown
  - 보임 「✓ **공정별 Cut-off** 1건」 — value · markdown
  - 안 보임 「equipment_first_data_cut_v1」 — button
  - 안 보임 「설정에서 보기」 — label · button
  - 같음 화면 값 `equipment_active_tab` = `:material/table_rows: 설비 마스터`

## UI-LAY-03 · 대상의 조작은 대상 곁에

> 판단: 이 단추를 누르려고 데이터에서 눈을 떼고 스크롤해야 하나?

- [ ] 작은 편집표 둘(기존 보유대수·비가동 일정)에 각각 컬럼 선택과 행 필터가 붙는다 — 설비 마스터는 표 컴포넌트(칸 묶음·정렬·불러오기)라 보기 설정이 없다(개편 B1). — `tests/test_equipment_pages.py::test_the_view_controls_render_for_each_small_editor` · 확신 상 · 규칙 UI-LAY-03, UI-LAY-11
  - 끝이 같음 「-…_view_popover」 (틀) — main
  - 같음 「선택」 — label · main
  - 끝이 같음 「-equipment_…_selection_menu_v1__g0」 (틀) — main
  - 같음 「편집본에 적용 · 모두 선택」 차례 — label · main
  - 같음 「표 보기」 — label · main
  - 보임 「<style>…</style>」 (틀) (소스 조각) — body · html
  - 같음 「보기 적용」 차례 — label · button · main

## UI-LAY-05 · 머리 띠 · 툴바는 앱 전체의 것만

> 판단: 이 단추는 모든 화면에서 같은 뜻인가? 아니면 화면 안으로.

- [ ] 운영 서버(통합인증 켜짐)의 새 세션은 「샘플 데이터」 가 꺼진 채 선다 — 개발자가 처음 연 구현 중 화면의 사이드바 패널 줄은 끔이고 본문은 「… 연결 대기」 점선 자리다. 스위치를 그리기 전에 처음 값을 읽는 머리 띠 「합성 샘플」 표지와 탭 「구현중」 풍선 꼬리도 그 첫 회차부터 서지 않는다(UI-LAY-05). 설비 마스터가 빈 가용설비 현황의 본문 스위치도 실무자에게 끔이고 「조회할 호기 없음」 이 선다. 처음 값은 내장 시드 막이와 같은 판정이다(UI-LAY-10 — 빈 자리를 먼저 세움). — `tests/test_sample_switch_default.py::test_the_operational_server_starts_with_the_sample_off` · 확신 중 · 규칙 UI-LAY-05, UI-LAY-10
  - 보임 「dynamic_capa_sample_data」 — toggle · sidebar
  - 같음 화면 값 `dynamic_capa_sample_data` = `False`

## UI-LAY-10 · 빈 자리도 먼저 세운다

> 판단: 이 칸이 비어 있을 때 무엇이 들어올 자리인지 보이나?

- [ ] 운영 서버(통합인증 켜짐)의 새 세션은 「샘플 데이터」 가 꺼진 채 선다 — 개발자가 처음 연 구현 중 화면의 사이드바 패널 줄은 끔이고 본문은 「… 연결 대기」 점선 자리다. 스위치를 그리기 전에 처음 값을 읽는 머리 띠 「합성 샘플」 표지와 탭 「구현중」 풍선 꼬리도 그 첫 회차부터 서지 않는다(UI-LAY-05). 설비 마스터가 빈 가용설비 현황의 본문 스위치도 실무자에게 끔이고 「조회할 호기 없음」 이 선다. 처음 값은 내장 시드 막이와 같은 판정이다(UI-LAY-10 — 빈 자리를 먼저 세움). — `tests/test_sample_switch_default.py::test_the_operational_server_starts_with_the_sample_off` · 확신 중 · 규칙 UI-LAY-05, UI-LAY-10
  - 보임 「dynamic_capa_sample_data」 — toggle · sidebar
  - 같음 화면 값 `dynamic_capa_sample_data` = `False`

## UI-LAY-11 · 표 위 작업 줄은 기준 창에서 한 줄

> 판단: 기준 창(4장)에서 이 작업 줄이 한 줄인가? 아니면 뺄 같은 일 단추 · 메뉴로 묶을 드문 단추 · 줄일 이름이 남았나?

- [ ] 비가동 일정 작은 편집표 — 필터로 고르고 「선택 행 삭제」·「삭제 확정」, 되살리기는 「저장 전 변경」 의 「한 단계 되돌리기」. 확인은 값 한 줄과 「삭제 확정」 풍선이고(설계 규칙 UI-NTF-09 — 상자 · 대상 목록을 늘어놓지 않는다), 확정 알림이 무엇을 얼마나 지웠는지와 저장 · 되살리기 단추를 말한다. 표 위에는 상자도 단추도 남지 않는다(설계 규칙 UI-NTF-03). — `tests/test_equipment_bulk_delete_page.py::test_the_downtime_small_editor_keeps_the_old_bulk_delete` · 확신 중 · 규칙 UI-LAY-11, UI-NTF-03, UI-NTF-09
  - 같음 「모두 선택」 button `equipment_downtime_select_matching_v1` — label · button
  - 보임 「필터에 맞는 행」 button `equipment_downtime_select_matching_v1` — help · button
  - 보임 「비가동 일정 …건 지움」 (틀) — value · caption
  - 보임 「「리비전 저장」」
  - 보임 「「한 단계 되돌리기」」
  - 앞이 같음 「비가동 일정 …건을 편집본에서 지웠습니다. 대상: …」 (틀) — value
  - 안 보임 「설비 데이터 저장」 — value
  - 안 보임 info — info
  - 같음 「equipment_master_undo_v1」 차례 — button · label
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
- [ ] 작은 편집표 둘(기존 보유대수·비가동 일정)에 각각 컬럼 선택과 행 필터가 붙는다 — 설비 마스터는 표 컴포넌트(칸 묶음·정렬·불러오기)라 보기 설정이 없다(개편 B1). — `tests/test_equipment_pages.py::test_the_view_controls_render_for_each_small_editor` · 확신 상 · 규칙 UI-LAY-03, UI-LAY-11
  - 끝이 같음 「-…_view_popover」 (틀) — main
  - 같음 「선택」 — label · main
  - 끝이 같음 「-equipment_…_selection_menu_v1__g0」 (틀) — main
  - 같음 「편집본에 적용 · 모두 선택」 차례 — label · main
  - 같음 「표 보기」 — label · main
  - 보임 「<style>…</style>」 (틀) (소스 조각) — body · html
  - 같음 「보기 적용」 차례 — label · button · main

## UI-LAY-13 · 페이지 상단을 비워 본문 핵심이 탭 줄 바로 아래에 선다

> 판단: 화면 탭 줄 아래 첫 칸이 이 화면의 핵심 내용인가? 아니라면 그 칸은 칩 · 안내 · 값 · 단추 · 라벨 · 빈 틈 가운데 무엇이고, 늘 보여야 하면 머리 띠 · 탭 표지로, 아니면 위 갈 곳 가운데 어디로 가나?

- [ ] 호기 목록 보기의 입력 비가동 표지는 「이 목록에 없음」 한 뜻이다 — 「입력 비가동 반영」(이 값에 들었다는 꼬리)을 쓰지 않아 표지와 풍선이 거꾸로 읽히지 않는다(설계 규칙 UI-CON-02). 표지는 혼자 한 줄을 세우지 않고 「조회 결과 · 표시」 전환 줄 오른쪽 끝 칸(시트의 「내려받기 ▾」 자리)의 작은 글이다(설계 규칙 UI-LAY-13 · UI-TXT-04). — `tests/test_manual_downtime_static_gap.py::test_the_unit_list_says_the_input_is_not_in_the_list_with_a_one_way_marker` · 확신 중 · 규칙 UI-CON-02, UI-LAY-13, UI-TXT-04
  - 같음 「입력 비가동(가용설비 현황 › Preference)은 호기에 잇지 않은 공정 × 달 손실이라 이 목록에 없습니다 — `시트` 의 설비 일정 기준 대여(비가동) · 가용에는 듭니다.」 — help · caption · value
  - 안 보임 「반영」
  - 보임 「이 목록에 없음」
  - 보임 「이 목록에 없습니다」

## UI-NTF-02 · 상태 경고는 자리에 세우지 않는다

> 판단: 이 글은 조건이 사라지면 같이 사라지나? 그렇다면 상태다 — 알림으로. 고칠 입력이 다른 화면이면 그 줄이 그 화면을 열고, 전문만 읽어도 어느 화면의 일인지 아나?

- [ ] 곁 경고는 고칠 표가 바로 아래일 때만이다 — 잠긴 표에는 고칠 입력이 없어 경고 상자를 세우지 않고, 같은 조건은 화면의 상태 알림 `EQ-12` 가 말한다(설계 규칙 UI-NTF-02 · g8-15). — `tests/test_cutoff_tabs.py::test_the_locked_table_leaves_the_missing_cutoff_to_the_alert` · 확신 중 · 규칙 UI-NTF-02
  - 안 보임 「모두 채워졌습니다」 — value · caption
- [ ] 옛 배포가 0027 경계 뒤에 계약 v3 리비전을 남기면 설비 화면이 상태 알림(`SB-19`)을 낸다 — 자리에는 경고 상자도 링크 단추도 그리지 않고(설계 규칙 UI-NTF-02), 그 줄의 「그 화면으로」 가 시나리오 관리 「설비 시나리오」 탭을 연다. 그 탭의 「이대로 이어 쓰기」 뒤에는 경고가 걷힌다. — `tests/test_equipment_scenario_screens.py::test_a_legacy_trace_warns_and_the_section_continues_writing` · 확신 상 · 규칙 UI-NTF-02
  - 안 보임 「옛 배포로 저장한 설비 리비전」 — value · warning
  - 같음 「action」 — level · alert · code
  - 보임 「옛 배포로 저장한 설비 리비전 1개」 — full · alert · code
  - 보임 「시나리오 관리 › 설비 시나리오의 「이대로 이어 쓰기」」 — full · alert · code
  - 안 보임 「이어 쓰기」 — label · button
  - 보임 「옛 배포 리비전 1개 · 설비 저장 막힘」 — value · caption
  - 안 보임 「되돌릴 수 없습니다」 — value · caption
  - 앞이 같음 「위 확인 체크를 켜면 누를 수 있습니다.」 — help · button
  - 보임 「이어 쓰기는 되돌릴 수 없습니다」 — help · button
  - 보임 「옛 배포 리비전 r2를 공통 대장 최신으로」 — label · checkbox
  - 보임 「호기 2대가 그 리비전에 없어 모든 설비 시나리오에서 빠지고」 — label · checkbox
  - 같음 「백업을 복원할 수 있으면 복원이 먼저입니다(런북 4-2). 이어 쓰기는 되돌릴 수 없습니다.」 button `equipment_scenario_manage_continue_v1` — help · button
  - 안 보임 「옛 배포 리비전 1개」 — value · caption
- [ ] 입력 비가동을 뺀 계획이면 상태 알림 `CS-05` 가 선다 — 짧은 글은 합 대수 띠(「입력 비가동 반영(n칸 · 합 x대)」)와 고칠 자리, 전문 첫머리는 이 화면 · 공정이고 줄의 「그 화면으로」 는 가용설비 현황 › Preference 다. 머리 줄 · 본문에는 서지 않는다(2026-11-10 보드 Q-4 — 필요 단축 일정 `RS-05` 와 같은 꼴, 설계 규칙 UI-NTF-02). 칸이 없으면 「해소」(`active` 거짓)다. — `tests/test_manual_downtime_pages.py::test_constraint_simulation_raises_the_entered_downtime_as_a_state_alert` · 확신 상 · 규칙 UI-NTF-02
  - 안 보임 「입력 비가동 반영」
  - 앞이 같음 「입력 비가동 반영(」 — short
  - 끝이 같음 「— 가용설비 현황 › Preference」 — short
  - 안 보임 「가용 넘침」 — short
  - 앞이 같음 「제약 시뮬레이션 · … — 입력 비가동 반영(」 (틀) — full
  - 안 보임 「가용 = 설비 일정 기준」
- [ ] (required shortening takes the input from the available units) — `tests/test_manual_downtime_pages.py::test_required_shortening_takes_the_input_from_the_available_units` · 확신 상 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「입력 비가동 반영」 — value · caption
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」
  - 안 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」 — value · caption
  - 앞이 같음 「입력 비가동 반영(」 — short
  - 끝이 같음 「— 가용설비 현황 › Preference」 — short
  - 앞이 같음 「필요 단축 일정 — 입력 비가동 반영(」 — full
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동대수를 설비 일정 기준 가용에서 뺐습니다(호기별 비가동과 별도).」 — full

## UI-NTF-03 · 동작 결과는 알림창 하나로

> 판단: 사용자가 그 자리에서 고쳐야 할 것이 있나? 없으면 알림창.

- [ ] 비가동 일정 작은 편집표 — 필터로 고르고 「선택 행 삭제」·「삭제 확정」, 되살리기는 「저장 전 변경」 의 「한 단계 되돌리기」. 확인은 값 한 줄과 「삭제 확정」 풍선이고(설계 규칙 UI-NTF-09 — 상자 · 대상 목록을 늘어놓지 않는다), 확정 알림이 무엇을 얼마나 지웠는지와 저장 · 되살리기 단추를 말한다. 표 위에는 상자도 단추도 남지 않는다(설계 규칙 UI-NTF-03). — `tests/test_equipment_bulk_delete_page.py::test_the_downtime_small_editor_keeps_the_old_bulk_delete` · 확신 중 · 규칙 UI-LAY-11, UI-NTF-03, UI-NTF-09
  - 같음 「모두 선택」 button `equipment_downtime_select_matching_v1` — label · button
  - 보임 「필터에 맞는 행」 button `equipment_downtime_select_matching_v1` — help · button
  - 보임 「비가동 일정 …건 지움」 (틀) — value · caption
  - 보임 「「리비전 저장」」
  - 보임 「「한 단계 되돌리기」」
  - 앞이 같음 「비가동 일정 …건을 편집본에서 지웠습니다. 대상: …」 (틀) — value
  - 안 보임 「설비 데이터 저장」 — value
  - 안 보임 info — info
  - 같음 「equipment_master_undo_v1」 차례 — button · label
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
- [ ] 표 조작 결과도 표 안 띠가 아니라 알림창이다(설계 규칙 UI-NTF-03 — 띠는 표 머리를 43px 밀었다, 샘플 관측). 바뀌면 성공, 바뀐 것이 없으면 안내, 막힌 칸이 있으면 경고이고 글의 호기 이름은 꾸밈으로 읽히지 않는다. — `tests/test_equipment_master_tab.py::test_grid_results_go_to_the_alert_popup_in_the_kind_of_what_happened` · 확신 중 · 규칙 UI-NTF-03
  - 같음 「값 넣기 — 1칸 바뀜」 차례
  - 같음 「값 넣기 — 0칸 바뀜」 차례
  - 같음 「새 호기 1대 뺌」 차례
- [ ] 불러옴 · 목록 비움 결과는 표 안 띠가 아니라 알림창 · Alarm 이다(설계 규칙 UI-NTF-03) — 띠는 닫을 때까지 남아 표 머리를 43px 밀었고 호기를 더한 뒤에도 옛 대수를 적었다(g5-02, 샘플 관측). 이미 목록에 있어 새로 든 것이 없으면 성공이 아니라 안내이고, 글의 호기 이름은 꾸밈으로 읽히지 않는다. — `tests/test_equipment_master_tab.py::test_load_and_clear_results_go_to_the_alert_popup_and_leave_the_table_alone` · 확신 중 · 규칙 UI-NTF-03
  - 같음 「목록을 비웠습니다 — 고친 내용은 그대로 남습니다」 차례
  - 같음 「DA*01* — 1대를 새로 불러왔습니다」 차례
  - 같음 「DA*01* — 0대를 새로 불러왔습니다(1대는 이미 목록에 있음)」 차례
  - 안 보임 「toast」 (소스 조각)
- [ ] (the sidebar popup save refuses with the same judgement) — `tests/test_equipment_save_preflight.py::test_the_sidebar_popup_save_refuses_with_the_same_judgement` · 확신 상 · 규칙 UI-NTF-03
  - 보임 「다른 사람이 저장하기 전에 고친 일정·시나리오 메모 칸 1개(호기 1대)는 저장되지 않습니다」
  - 보임 「그 칸을 되돌리면(↶) 공통 칸은 저장됩니다」
  - 같음 「저장하지 못했습니다: …」 (틀) — session_state
- [ ] 확인 체크 뒤 다른 사용자가 같은 r1 로 먼저 되돌려 최신이 r1 과 같아졌다 — 누른 회차에는 단추가 빠져 그 누름이 버려진다. 아무것도 하지 않았다는 것을 알림창 · Alarm 에 한 번 내고(설계 규칙 UI-NTF-03) 다음 회차에는 다시 내지 않는다. — `tests/test_equipment_scenario_screens.py::test_a_restore_confirmed_before_someone_else_restored_the_same_says_nothing_was_done` · 확신 중 · 규칙 UI-NTF-03
  - 보임 「모두 같아 되돌릴 것이 없습니다」
  - 같음 「FL-03」 — code
  - 같음 「그 사이 다른 사용자가 저장해 「운영 일정」 최신 r3이 r1의 일정·비가동과 모두 같아져 되돌릴 것이 없습니다 — 아무것도 바꾸지 않았습니다.」 — value
- [ ] 낡기 전에 일정·시나리오 메모 칸과 공통 칸을 고친 세션 — 팝업 「저장」 은 경고 글에 그 칸 수와 고칠 길(되돌리면 공통 칸은 저장된다)을 적고, 누르면 같은 글로 거부한다(예전에는 「공통 칸만 저장됩니다」 라더니 「화면을 다시 불러와 …」 로 통째로 거부했다 — 다시 불러오면 공통 편집까지 잃는다). 그 칸을 되돌리면 공통 칸이 저장된다(설비 마스터 탭의 고칠 것 줄과 같은 판정). — `tests/test_equipment_scenario_session.py::test_a_stale_popup_save_names_the_schedule_cells_to_undo_before_and_after_the_click` · 확신 상 · 규칙 UI-NTF-03
  - 보임 「공통 칸만 저장됩니다」 — value · warning
  - 같음 「저장하지 못했습니다: …」 (틀) — session_state
  - 보임 「공통 대장 r2」 — session_state

## UI-NTF-06 · 알림 짧은 글은 무엇을 · 어디서

> 판단: 이 짧은 글만 읽고 어디로 갈지 아나?

- [ ] (required shortening takes the input from the available units) — `tests/test_manual_downtime_pages.py::test_required_shortening_takes_the_input_from_the_available_units` · 확신 상 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「입력 비가동 반영」 — value · caption
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」
  - 안 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」 — value · caption
  - 앞이 같음 「입력 비가동 반영(」 — short
  - 끝이 같음 「— 가용설비 현황 › Preference」 — short
  - 앞이 같음 「필요 단축 일정 — 입력 비가동 반영(」 — full
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동대수를 설비 일정 기준 가용에서 뺐습니다(호기별 비가동과 별도).」 — full

## UI-NTF-09 · 되돌릴 수 없는 결과는 누르기 전에 보이게

> 판단: 이 단추를 잘못 눌렀을 때 되돌릴 길이 있나? 없다면 그 결과가 누르기 전에 보이나(풍선 · 확인 창 · 곁 한 줄)? 확인 창 글이 값 줄 · 체크 글의 수를 넘어 문장을 늘어놓지 않나?

- [ ] 검수표 11/02 equip-13 — 저장 칸에 경고 · 확인 체크가 없고, 저장하면 공통 대장에서 빠지며 결과 알림이 지운 호기 수와 일정이 함께 빠진 다른 설비 시나리오 수를 적는다. — `tests/test_equipment_assumption_rawdata.py::test_removing_a_unit_scheduled_in_another_scenario_saves_and_says_so` · 확신 중 · 규칙 UI-NTF-09
  - 안 보임 checkbox — checkbox
  - 안 보임 「EQ-02」
  - 보임 「지운 호기 1대(다른 설비 시나리오 1개 일정도 빠짐)」
- [ ] 비가동 일정 작은 편집표 — 필터로 고르고 「선택 행 삭제」·「삭제 확정」, 되살리기는 「저장 전 변경」 의 「한 단계 되돌리기」. 확인은 값 한 줄과 「삭제 확정」 풍선이고(설계 규칙 UI-NTF-09 — 상자 · 대상 목록을 늘어놓지 않는다), 확정 알림이 무엇을 얼마나 지웠는지와 저장 · 되살리기 단추를 말한다. 표 위에는 상자도 단추도 남지 않는다(설계 규칙 UI-NTF-03). — `tests/test_equipment_bulk_delete_page.py::test_the_downtime_small_editor_keeps_the_old_bulk_delete` · 확신 중 · 규칙 UI-LAY-11, UI-NTF-03, UI-NTF-09
  - 같음 「모두 선택」 button `equipment_downtime_select_matching_v1` — label · button
  - 보임 「필터에 맞는 행」 button `equipment_downtime_select_matching_v1` — help · button
  - 보임 「비가동 일정 …건 지움」 (틀) — value · caption
  - 보임 「「리비전 저장」」
  - 보임 「「한 단계 되돌리기」」
  - 앞이 같음 「비가동 일정 …건을 편집본에서 지웠습니다. 대상: …」 (틀) — value
  - 안 보임 「설비 데이터 저장」 — value
  - 안 보임 info — info
  - 같음 「equipment_master_undo_v1」 차례 — button · label
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
- [ ] 필수 칸이 빈 새 줄은 Streamlit 이 서버에 보내지 않아 「편집본에 적용」 뒤 말없이 사라졌다(E2E — 비가동 일정 새 줄에 설비명만 넣고 적용). 버린 줄 수는 서버가 셀 수 없으니 표 아래 한 줄이 넣기 전에 그 표의 필수 칸을 적어 알린다. — `tests/test_equipment_data_workspace.py::test_each_small_editor_says_a_new_row_needs_its_required_cells_before_applying` · 확신 중 · 규칙 UI-NTF-09
  - 손으로 봄(위 문장으로)

## UI-PRF-03 · 틀 · 자리 · 스크롤은 흔들리지 않는다

> 판단: 이 조작 뒤 사용자가 보던 줄이 그 자리에 있나?

- [ ] 새 호기 이름 바꿈은 행 id 를 바꿔 표 목록 지문도 바꾼다 — 그 옮김이 다음 표 그리기에 한 번 실려야 브라우저가 고름 · 스크롤을 지킨다(설계 규칙 UI-PRF-03). 전에는 서비스가 낸 옮김을 표 data 에 싣지 않아 이름을 바꾸면 표가 맨 위로 튀었다. 「한 단계 되돌리기」 의 되옮김도 같고, 상세에 연 id 도 따라간다. — `tests/test_equipment_master_tab.py::test_a_new_units_rename_and_its_undo_reach_the_next_table_draw_once` · 확신 중 · 규칙 UI-PRF-03
  - 같음 「n:DA-11 · n:DA-02」 차례 — id · rows
  - 같음 화면 값 `equipment_grid_detail_v1` = `n:DA-11`
  - 같음 화면 값 `equipment_grid_detail_v1` = `n:DA-01`

## UI-STA-02 · 확인 창은 잃을 것이 있을 때만 · 한 번

> 판단: 잃을 것이 없는데도 묻나? 한 동작에 두 번 묻나?

- [ ] 가용설비 현황 Preference 「입력 비가동」 초안은 세션 칸이라 화면을 옮겨도 남지만 새로고침 · 테마 전환에는 사라진다(2026-11-19 사용자 요청). 어느 화면에서나 가용설비 현황 탭에 점, 머리 변경 칩 「저장 안 함」 에 Preference 탭을 가리키는 한 줄이 선다. 떠나도 남으므로 떠나기 확인 글에는 들지 않는다(설계 규칙 UI-STA-02). 초안을 비우면 둘 다 걷힌다. — `tests/test_page_tabs.py::test_a_manual_downtime_draft_marks_the_equipment_tab_and_the_change_chip_from_any_page` · 확신 상 · 규칙 UI-STA-02
  - 같음 화면 값 `test_marks` = `{AVAILABLE_EQUIPMENT_STATUS.path: '저장하지 않은 입력 비가동'}`
  - 같음 화면 값 `test_leave` = ``
  - 같음 화면 값 `test_marks` = `{}`
  - 같음 화면 값 `test_changes` = `[]`

## UI-STA-03 · 건 조건은 옮겨 다녀도 남는다

> 판단: 다른 화면에 다녀오면 내가 건 조건이 그대로인가?

- [ ] 탭을 열기만 한 상자는 기본값을 굳히지 않는다 — 다른 화면에서 저장해 세션이 새 리비전으로 가면 리비전 상자가 그 최신으로, 사이드바에서 다른 시나리오를 올리면 시나리오 상자가 그 시나리오로 간다. 옛 리비전이 남으면 「공식으로 지정」 이 고른 적 없는 리비전을 최신 위 공식으로 올린다(설계 규칙 UI-STA-03 의 대상은 사용자가 건 조건이다, AGENTS 9장 씨앗 규칙). — `tests/test_equipment_scenario_screens.py::test_a_box_nobody_picked_follows_the_session_after_a_round_trip` · 확신 중 · 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 고른 설비 시나리오 · 리비전은 작업 대상이라 탭이 열린 회차에만 그려져도 세션에 남는다 — 다른 탭 · 다른 화면에 다녀오면 그대로이고(설계 규칙 UI-STA-03 · 04), 다른 시나리오를 고르면 앞 시나리오의 리비전이 남지 않고 그 시나리오 최신으로 간다(`prune_named_choice`). — `tests/test_equipment_scenario_screens.py::test_the_picked_scenario_and_revision_survive_a_tab_and_a_page_round_trip` · 확신 상 · 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 운영 서버에서도 한 번 켜면 그 세션 동안 켜짐이다 — 재공 현황에서 켠 값이 Dynamic Capa 의 패널 줄과 가용설비 현황의 본문 스위치로 넘어가고, 다시 끈 값도 넘어간다(같은 공유 키 — UI-STA-03). 처음 값은 아직 스위치를 그리지 않은 세션에만 걸린다. — `tests/test_sample_switch_default.py::test_a_turned_switch_keeps_its_value_across_screens_on_the_operational_server` · 확신 중 · 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)

## UI-STA-05 · 쓰기 단추는 두 번 누름 · 남의 저장을 가른다

> 판단: 두 사람이 같은 순간 저장하면 누구 것이 남고, 진 쪽은 그것을 아나?

- [ ] 저장을 누른 회차가 남의 저장에 지면 초안을 모두 버린다 — 조회기간 밖이라 보이지 않던 칸까지. 거부 글 끝에 버린 칸 수와 그 가운데 보이지 않던 칸 수를 붙인다(저장 아닌 회차의 버림 알림과 같이 말없이 버리지 않는다 — 설계 규칙 UI-STA-05). 「되돌리기」 풍선도 숨은 칸 수를 말한다. — `tests/test_manual_downtime_tab.py::test_a_refused_save_says_how_many_typed_cells_it_dropped_including_hidden_ones` · 확신 중 · 규칙 UI-STA-05
  - 보임 「다른 사용자가 먼저」 — value · error
  - 수 error = `1` — value · error

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 가정 세션에서 표로 고친 배치 칸은 편집본에 그대로 들어가고 그때의 역할 "overlay" 를 찍는다. 저장하면 그 시나리오 새 리비전의 배치 차이가 되고 공식은 그대로다. — `tests/test_equipment_assumption_rawdata.py::test_an_assumption_grid_layout_edit_stays_its_own_and_stamps_the_role` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-07
  - 안 보임 「배치 칸 고침은」
  - 안 보임 「설비 시나리오 ·」 — value · markdown
  - 앞이 같음 「표 — 설비 마스터」 — help · markdown · caption · value
  - 보임 「공식 자리로 되돌릴 수 있습니다」 — help · markdown · caption · value
  - 보임 「가정 시나리오면 그 시나리오에만(공식과 다른」
  - 보임 「공식 자리로 되돌림」
  - 같음 「고치는 중」
  - 같음 화면 값 `equipment_layout_role_v1` = `overlay`
  - 보임 「「셋업 실무」의 가정 배치를 저장했습니다(공식과 다른 호기 1대)」
  - 안 보임 「Space 현황은」
- [ ] 메뉴 「엑셀·CSV」 — 세 표의 「현재 데이터」 단추가 양식 셋 곁에 서고, 캡션과 파일 이름이 저장본 번호를 말한다. — `tests/test_equipment_data_workspace.py::test_current_data_downloads_stand_beside_the_templates_and_name_their_basis` · 확신 중 · 규칙 UI-TXT-01
  - 보임 「설비 마스터 현재 데이터 · 2행」
  - 보임 「기존 보유대수 현재 데이터 · 0행」
  - 보임 「비가동 일정 현재 데이터 · 0행」
  - 보임 「저장본 r…」 (틀)
  - 보임 「저장본과 같음」
  - 보임 「표에서 고친 값은」 — help · caption · value
  - 같음 「equipment_master_r1_c1_20260924.csv」
  - 같음 「equipment_master_셋업_실무_2차_r1_c1_20260924.csv」
  - 같음 「equipment_master_r0_edited_20260924.csv」
- [ ] 공통 칸만 바꾼 저장(담당자)은 일정 리비전을 만들지 않아 저장 이력 일정 표에 없었다 — 방금 저장한 사람이 제 저장을 찾지 못했다(E2E). 일정 표 아래 그 사실을 적고 「공통 대장 저장 이력」 에 공통 리비전의 저장자·메모와 그 공통을 함께 본 이 시나리오 일정 리비전을 싣는다. — `tests/test_equipment_data_workspace.py::test_the_history_also_lists_a_common_only_save_with_its_memo` · 확신 중 · 규칙 UI-TXT-01
  - 안 보임 「담당만 바꿈」 — value · dataframe
  - 보임 「공통 칸만 바꾼 저장(설비명 바꿈·담당자 등)은 일정 리비전을 만들지 않아 위 목록에 없습니다 — 아래 「공통 대장 저장 이력」 에 있습니다.」 — help · caption · value
  - 안 보임 「공통 칸만 바꾼 저장(설비명 바꿈·담당자 등)은 일정 리비전을 만들지 않아 위 목록에 없습니다 — 아래 「공통 대장 저장 이력」 에 있습니다.」
  - 보임 「공통 대장 저장 이력 2건」 — label · expander
- [ ] (the history and downloads render in the tab) — `tests/test_equipment_master_tab.py::test_the_history_and_downloads_render_in_the_tab` · 확신 중 · 규칙 UI-ACC-02, UI-TXT-01
  - 안 보임 columns — columns
  - 안 보임 「바로 다시 그립니다」 — value · caption
- [ ] 남이 그 가정 시나리오에 다른 배치를 저장한 낡은 세션의 배치 잠금 — 자리에는 표지 「배치 잠김」 한 마디이고(Space 현황 표지와 같은 꼴, 설계 규칙 UI-TXT-01 · UI-INP-07), 무엇이 잠기는지 한 문장과 까닭은 풍선이다. 「잠겨 있어 있던」 이 어색했고, 까닭 글(「… 저장됐습니다 — 배치를 고치려면 …」)을 「— 까닭」 으로 이어 대시 둘이 이어 붙었다(E2E) — 까닭은 그 뒤 둘째 문장이다. — `tests/test_equipment_master_tab_scenarios.py::test_the_layout_lock_is_a_mark_whose_help_gives_the_reason_as_a_second_sentence` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 수 caption = `1` — caption · value
  - 앞이 같음 「배치 편집이 잠겨 있어, 원래 있던 호기의 배치 칸은 고칠 수 없고 새 호기는 자리 없이 들어갑니다. 」 — help · caption · value
  - 안 보임 「잠겨 있어 있던」 — help · caption · value
  - 보임 「다른 배치가 저장됐습니다 — 배치를 고치려면 최신」 — help · caption · value
  - 같음 「배치 편집이 잠겨 있어, 원래 있던 호기의 배치 칸은 고칠 수 없고 새 호기는 자리 없이 들어갑니다.」
- [ ] 세션이 가정(셋업 실무)이어도 HOME 칸으로 들어온 공정 Capa 상세는 공식이고 줄이 잠긴다. 같은 화면에서 다시 돌아도(◀▶ 와 같은 회차) 공식이고, 그 화면 탭이 열린 채 다른 화면에 갔다 와도 이어 보아 공식이다(2026-10-24 페이지 탭). 탭을 닫고 새로 들어오면 세션을 따른다. — `tests/test_equipment_scenario_screens.py::test_a_home_visit_to_the_detail_stays_official_and_locks_the_row` · 확신 상 · 규칙 UI-TXT-01
  - 같음 화면 값 `process_detail_equipment_basis` = `official`
  - 같음 「운영 일정 · r1 (고정)」 — label
  - 같음 「HOME 칸에서 들어온 방문이라 공식 설비 시나리오로 고정했습니다 — ◀▶ 로 옮겨도 그대로입니다. 사이드바에서 고른 설비 시나리오로 보려면 위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」 차례
  - 보임 「위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」
  - 안 보임 「HOME 칸에서 들어온 방문이라 공식 설비 시나리오로 고정했습니다 — ◀▶ 로 옮겨도 그대로입니다. 사이드바에서 고른 설비 시나리오로 보려면 위 탭 줄에서 이 화면 탭을 닫고 다시 여세요.」 — value · caption · sidebar
  - 끝이 같음 「(고정)」 — label
  - 같음 「셋업 실무 · r1」 — label
  - 안 보임 화면 값 `process_detail_equipment_basis`
- [ ] Die Attach 202610 — 기존보유 3 + EQ-1 환산 1.5 = 4.5 에서 입력 1.0 을 뺀다. — `tests/test_manual_downtime_static_gap.py::test_the_panel_sheet_figure_and_evidence_take_the_input_out` · 확신 중 · 규칙 UI-TXT-01
  - 보임 「입력 비가동 −1.00」 — customdata · name · data · plotly_chart
  - 보임 「입력 비가동 · Preference」 — value · dataframe
  - 보임 「(그 가운데 입력 비가동 −1.00)」 — value · markdown
  - 보임 「Preference 에서 공정 × 달로 넣은 비가동」 — help · markdown
  - 안 보임 「Preference 에서 공정 × 달로 넣은 비가동」 — value · caption
  - 같음 「입력 비가동 · Preference」 차례 — value · dataframe
- [ ] Space 편집기에서 바꾼 저장 안 한 이름 — 설비 마스터 탭 알림 칸이 Space 상자와 같은 꼴 (「이름 바꿈 n건」 · 표 · `NAME_CHANGES_CAPTION`)으로 보인다. — `tests/test_unit_rename_shared.py::test_the_master_tab_lists_the_unsaved_renames_made_in_space` · 확신 상 · 규칙 UI-TXT-01
  - 같음 「:material/badge: 같은 호기 · 저장하면 새 이름」 — value · caption
  - 같음 「이름 바꾸기는 같은 호기입니다 — 저장하면 새 리비전부터 새 이름이고, 모든 설비 시나리오의 일정·비가동이 새 이름을 따라갑니다. 지난 리비전은 옛 이름 그대로이고, 필요 단축 일정 진척 비교는 지금 이름 한 줄로 이어 봅니다(모듈 묶음은 그때 모듈이 모두 지금 한 묶음에 있을 때만). 설비 마스터를 바깥 Excel 에서 붙여넣어 관리하면 그 Excel 의 이름도 바꿔야 합니다.」 — help · caption

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] Cut-off 가 없으면 Dynamic 을 낼 수 없다. 조용히 0 을 보이지 않고 이유를 말한다. — `tests/test_cutoff_tabs.py::test_the_gap_tab_asks_for_a_cutoff_before_it_computes` · 확신 중 · 규칙 UI-TXT-04
  - 보임 「먼저 적어야」 — help · caption · value
- [ ] 호기 목록 보기의 입력 비가동 표지는 「이 목록에 없음」 한 뜻이다 — 「입력 비가동 반영」(이 값에 들었다는 꼬리)을 쓰지 않아 표지와 풍선이 거꾸로 읽히지 않는다(설계 규칙 UI-CON-02). 표지는 혼자 한 줄을 세우지 않고 「조회 결과 · 표시」 전환 줄 오른쪽 끝 칸(시트의 「내려받기 ▾」 자리)의 작은 글이다(설계 규칙 UI-LAY-13 · UI-TXT-04). — `tests/test_manual_downtime_static_gap.py::test_the_unit_list_says_the_input_is_not_in_the_list_with_a_one_way_marker` · 확신 중 · 규칙 UI-CON-02, UI-LAY-13, UI-TXT-04
  - 같음 「입력 비가동(가용설비 현황 › Preference)은 호기에 잇지 않은 공정 × 달 손실이라 이 목록에 없습니다 — `시트` 의 설비 일정 기준 대여(비가동) · 가용에는 듭니다.」 — help · caption · value
  - 안 보임 「반영」
  - 보임 「이 목록에 없음」
  - 보임 「이 목록에 없습니다」

## UI-TXT-07 · 같은 정보를 거듭 그리지 않는다

> 판단: 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나?

- [ ] 가정 세션에서 표로 고친 배치 칸은 편집본에 그대로 들어가고 그때의 역할 "overlay" 를 찍는다. 저장하면 그 시나리오 새 리비전의 배치 차이가 되고 공식은 그대로다. — `tests/test_equipment_assumption_rawdata.py::test_an_assumption_grid_layout_edit_stays_its_own_and_stamps_the_role` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-07
  - 안 보임 「배치 칸 고침은」
  - 안 보임 「설비 시나리오 ·」 — value · markdown
  - 앞이 같음 「표 — 설비 마스터」 — help · markdown · caption · value
  - 보임 「공식 자리로 되돌릴 수 있습니다」 — help · markdown · caption · value
  - 보임 「가정 시나리오면 그 시나리오에만(공식과 다른」
  - 보임 「공식 자리로 되돌림」
  - 같음 「고치는 중」
  - 같음 화면 값 `equipment_layout_role_v1` = `overlay`
  - 보임 「「셋업 실무」의 가정 배치를 저장했습니다(공식과 다른 호기 1대)」
  - 안 보임 「Space 현황은」
- [ ] 저장 구획은 수 칸 · 칸 글이 이미 말한 것을 거듭하지 않는다(설계 규칙 UI-TXT-07, g5-10). 누른 뒤의 거부는 그대로다. — `tests/test_equipment_master_tab.py::test_the_save_section_repeats_neither_nothing_changed_nor_the_error_count` · 확신 중 · 규칙 UI-TXT-07
  - 안 보임 「고친 것이 없습니다」 — value · caption
  - 보임 「고친 것이 없습니다」 — value
- [ ] 바뀐 것이 없으면 잠긴 단추의 풍선이 까닭을 먼저 말하고 곁 캡션은 없다(설계 규칙 UI-INP-07 · UI-TXT-07). 편집이 생기면 까닭이 빠지고 뜻만 남는다. — `tests/test_equipment_save_preflight.py::test_the_popup_save_says_why_it_is_locked_in_its_balloon` · 확신 상 · 규칙 UI-INP-07, UI-TXT-07
  - 같음 「저장할 변경이 없습니다. 올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다.」 — help · button
  - 안 보임 「저장할 변경이 없습니다.」 — value · caption
  - 같음 「올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다.」 — help · button
- [ ] (required shortening takes the input from the available units) — `tests/test_manual_downtime_pages.py::test_required_shortening_takes_the_input_from_the_available_units` · 확신 상 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「입력 비가동 반영」 — value · caption
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」
  - 안 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동」 — value · caption
  - 앞이 같음 「입력 비가동 반영(」 — short
  - 끝이 같음 「— 가용설비 현황 › Preference」 — short
  - 앞이 같음 「필요 단축 일정 — 입력 비가동 반영(」 — full
  - 보임 「가용설비 현황 › Preference 의 공정 × 달 비가동대수를 설비 일정 기준 가용에서 뺐습니다(호기별 비가동과 별도).」 — full

## 규칙 id 없음 — 시험 파일별

### tests/test_alert_center.py

- [ ] 머리 띠 공정 칩(2026-11-09 보드 C1 (라)) — 공용 값 · 보이는 글자 · 「Mold 외 2개」 · 출처 · 판을 싣고, 지금 화면이 따라가는 화면이면 세션 기록의 짐작(`here`)을 단다. 따라가지 않는 화면(HOME)은 짐작이 없다(흐린 칩). 값이 그대로면 data 가 같다. — `tests/test_alert_center.py::test_the_process_chip_carries_the_shared_value_labels_and_a_guess_for_this_screen` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13
  - 같음 「Mold · Underfill · PMC」 차례 — values · process · data · session_state
  - 같음 「몰드 · Underfill · PMC」 차례 — labels · process · data · session_state
  - 같음 「몰드 외 2개」 — top · process · data · session_state
  - 같음 「산출 결과」 — origin · process · data · session_state
  - 같음 「sidebar_process_field」 — field · process · data · session_state
  - 같음 「data-capa-process」 — marker · process · data · session_state
  - 같음 화면 값 `process` = `chip`
- [ ] 머리 칩 · 판의 차례는 따라가는 화면이면 이 화면 선택지 차례다 — 걸린 공정 먼저, 없는 공정 뒤. 칩의 첫 이름이 사이드바 값 칸(표시순서상 첫 공정) · 탭 풍선과 같아진다. 따라가지 않는 화면 (HOME)은 보낸 차례 그대로다. 이 화면 기록이 그대로면 data 가 같다. — `tests/test_alert_center.py::test_the_process_chip_names_the_first_process_in_this_screens_order` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13
  - 같음 「Mold · Underfill · PMC」 차례 — values · process · data · session_state
  - 같음 「Mold · Underfill · PMC」 차례 — labels · process · data · session_state
  - 같음 「Mold 외 2개」 — top · process · data · session_state
  - 같음 「Mold · Underfill」 차례 — inside · here · process · data · session_state
  - 같음 화면 값 `process` = `chip`

### tests/test_app_navigation.py

- [ ] 가용설비 현황은 `Summary` › `Static 대비 일정` 탭만 활성 시나리오·조회기간을 읽는다. — `tests/test_app_navigation.py::test_a_tab_scoped_screen_shows_the_common_boxes_only_on_that_tab` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 가용설비 현황 「가용설비 설정」 상자(2026-11-03 — 설정 단추는 사이드바 상자로)는 HOME 「HOME 설정」 과 같은 자리다 — 사이드바 최상위 칸으로 조회 조건 패널 **바로 밑**, `설비 조회 조건` 카드 **위**. 본문(제목 줄 끝)에는 설정 단추가 없다. 누르면 다른 팝업 열림 키(사이드바 시나리오 팝업)부터 비우고 연다 — 한 실행에 팝업이 둘 불리지 않는다(AGENTS 9장 「팝업과 콜백」). — `tests/test_app_navigation.py::test_the_equipment_settings_box_stands_right_under_the_panel_and_above_the_card` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_cutoff_tabs.py

- [ ] 거부된 저장 뒤 칸을 고쳐 다시 저장했다. 거부 회차가 초안만 바꾸고 끝나 화면의 표가 옛 위젯으로 남았고, 고친 칸은 그 옛 위젯 앞으로 가 버려져 표가 거부된 값으로 돌아갔다(2026-11-08 검토). — `tests/test_cutoff_tabs.py::test_a_cell_fixed_after_a_refused_save_reaches_the_next_save` · 확신 중
  - 안 보임 error — error
- [ ] 채우기도 같은 폼의 제출이다 — 거부 뒤 고친 칸이 풍선 말대로 그대로 남아 저장까지 간다. — `tests/test_cutoff_tabs.py::test_a_cell_fixed_after_a_refused_save_survives_filling` · 확신 중
  - 같음 「Process-A · Process-B」 차례 — session_state
- [ ] 필터가 걸린 표는 행 고정이라 위젯이 그대로 서고 편집이 남는다 — 다시 그려도 거른 행의 칸이 다른 행에 붙거나 사라지지 않는다. — `tests/test_cutoff_tabs.py::test_a_cell_fixed_after_a_refused_save_under_a_row_filter_reaches_the_next_save` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 「바뀐 것이 없습니다」 도 초안을 바꾼다 — 저장에 들지 않는 빈 행의 비고가 그렇다. 그 회차가 표를 다시 그리지 않으면 다음 칸이 버려져 같은 답만 되풀이했다(2026-11-08 검토). — `tests/test_cutoff_tabs.py::test_a_cell_typed_after_an_unchanged_save_reaches_the_next_save` · 확신 중
  - 같음 「바뀐 것이 없습니다 — 표가 지금 공용 Cut-off 그대로라 저장하지 않았습니다.」 차례 — value · info
  - 같음 「memo」
- [ ] 남의 저장에 거부된 창 안의 누름은 쓰지 않지만, 거기 실린 칸은 다음 저장까지 간다. — `tests/test_cutoff_tabs.py::test_a_cell_typed_in_the_refusal_window_reaches_the_next_save` · 확신 중
  - 보임 「다른 사용자가 먼저」 — value · warning
- [ ] A 가 탭을 연 뒤 B 가 Process-B 를 저장했다. A 가 옛 초안의 다른 행을 고쳐 저장하면 막고 최신 저장본(Process-B 포함)으로 다시 연다 — 저장은 표 전체 교체라 그대로 쓰면 B 의 행이 지워져 그 공정이 월별 가용대수에서 빠진다. — `tests/test_cutoff_tabs.py::test_a_cutoff_saved_by_someone_else_is_not_erased_by_an_older_draft` · 확신 중
  - 같음 「Process-A · Process-B」 차례
  - 보임 「다른 사용자가 먼저」 — value · warning
  - 같음 「Process-A · Process-B」 차례 — session_state
- [ ] 같은 까닭의 반대 차례 — 저장 뒤 창 안의 채우기도 제 답을 받는다. — `tests/test_cutoff_tabs.py::test_a_fill_right_after_a_save_answers_for_the_fill` · 확신 중
  - 보임 「더할 공정이 없습니다.」 — value
- [ ] 빠진 공정을 화면이 말해야 한다 — 조용히 빠지면 옆 탭 합이 이유 없이 작아진다. 팝업 안에는 고칠 표 곁 경고(이름 목록 — 자리 글)가 서고, 화면은 팝업을 열지 않아도 상태 알림(`EQ-12` — 알림창 · Alarm)을 낸다(2026-11-03 D2). — `tests/test_cutoff_tabs.py::test_a_process_without_a_cutoff_is_surfaced_not_silently_dropped` · 확신 중
  - 보임 「Cut-off 를 적지 않은 공정」 — value · warning
  - 보임 「Cut-off 를 적지 않은 공정」 — full
  - 보임 「「가용설비 설정」」 — short
  - 보임 「설비 공정으로 채우기」 — full
- [ ] 채우기와 저장의 표지 칸이 하나면 1초 창 안의 저장을 채우기의 둘째 누름으로 읽어, 저장을 누른 사람이 저장 쪽 답을 받지 못했다(2026-11-08 검토). — `tests/test_cutoff_tabs.py::test_a_save_right_after_filling_answers_for_the_save` · 확신 중
  - 보임 「바뀐 것이 없습니다 — 표가 지금 공용 Cut-off 그대로라 저장하지 않았습니다.」 — value · info
- [ ] Cut-off 를 저장하면 비교 탭이 공정 선택과 그림을 낸다. — `tests/test_cutoff_tabs.py::test_a_saved_cutoff_lets_the_gap_tab_draw` · 확신 중
  - 보임 「공정」 — label · selectbox
  - 같음 「Cut-off 저장」 — label · button
- [ ] 빠른 두 번 누름은 첫 누름이 행을 더한 뒤라 둘째 누름에 더할 공정이 없다. 그 답이 「1개 행을 더했습니다」 를 덮어 행이 늘었는데 「더할 공정이 없습니다」 만 떴다(2026-11-08 브라우저 측정). 창이 지난 뒤의 누름에는 그대로 답한다. — `tests/test_cutoff_tabs.py::test_a_second_press_of_fill_does_not_cover_what_the_first_added` · 확신 중
  - 같음 「Process-A · Process-B」 차례 — session_state
  - 보임 「1개 행을 표 끝에 더했습니다.」 — value
  - 안 보임 「더할 공정이 없습니다.」 — value
  - 보임 「더할 공정이 없습니다.」 — value
- [ ] 남의 저장 뒤 옛 화면 두 번 누름이 둘 다 거부된 다음, 최신 화면을 보고 한 번 누른 저장은 저장된다. Proc Rename·표시순서·자동 갱신 설정은 본 값을 거부 뒤 회차가 적어, 둘째 누름이 그 회차를 끊으면 창 뒤의 한 번 누름이 옛 본 값으로 또 거부됐다(2026-10-27 E2E). Cut-off 는 거부 회차가 초안과 출발점을 함께 다시 세우므로(`_reset_draft`) 거부 표지 회차가 본 값을 적지 않아도 된다 — 그 꼴을 지킨다. — `tests/test_cutoff_tabs.py::test_a_single_press_after_a_held_double_press_saves_the_cutoff` · 확신 중
  - 보임 「다른 사용자가 먼저」 — value · warning
  - 같음 「Process-A · Process-B」 차례 — session_state
  - 안 보임 warning — warning
- [ ] 칸을 친 채 「표 보기」 의 공정 필터 · 볼 컬럼을 바꾸면 회차가 돌며 표를 새로 세워 친 칸이 말없이 사라졌다(AVI 44.5 → 20.8, 저장 「바뀐 것이 없습니다」 — X1). 보기 설정은 폼 안이라 바꾸기만 해서는 회차가 돌지 않고, 「보기 적용」 이 친 칸과 새 보기를 함께 가져간다 — 친 칸은 앞 보기의 행 자리로 읽힌다. — `tests/test_cutoff_tabs.py::test_changing_the_view_keeps_a_typed_cell_and_the_view_apply_brings_both` · 확신 중
  - 수 dataframe = `1` — value · dataframe
- [ ] 저장 안 한 칸을 친 채 「설비 공정으로 채우기」 를 눌렀다. 단추가 폼 밖이라 친 칸이 서버에 없는데 표를 새로 세워 그 값이 말없이 사라졌고, 이어 저장하면 「바뀐 것이 없습니다」 였다(2026-11-08 점검). 풍선은 「적어 둔 값은 그대로 둡니다」 라고 한다. — `tests/test_cutoff_tabs.py::test_filling_keeps_a_typed_value_and_adds_the_missing_process` · 확신 중
  - 같음 「Process-A · Process-B」 차례 — session_state
  - 보임 「1개 행을 표 끝에 더했습니다.」 — value
- [ ] 표에 손으로 더한 행은 제출 전에는 서버에 없다 — 채우기가 폼을 받아야 같은 공정을 두 번 더하지 않는다. — `tests/test_cutoff_tabs.py::test_filling_sees_a_row_added_in_the_table_but_not_saved` · 확신 중
  - 같음 「Process-A · Process-B」 차례 — session_state
  - 보임 「더할 공정이 없습니다.」 — value
- [ ] 공정 필터가 걸린 표는 일부 행만 보이지만 초안 전체에 값을 얹고 그 끝에 더한다. — `tests/test_cutoff_tabs.py::test_filling_under_a_row_filter_keeps_the_typed_value` · 확신 중
  - 같음 「Process-A · Process-C · Process-B」 차례 — session_state
- [ ] 더할 공정이 없으면 표를 다시 세우지 않고 누른 회차에 그렇게 답한다 — 친 값은 저장까지 간다. 전에는 무응답으로 표만 새로 서서 친 값을 버렸다(2026-11-08 점검). — `tests/test_cutoff_tabs.py::test_filling_with_nothing_to_add_keeps_the_table_and_says_so` · 확신 중
  - 보임 「더할 공정이 없습니다.」 — value
- [ ] A 가 「설정」 을 열어 보고 닫은 뒤 B 가 AVI-PKG 를 12 로 저장하면, A 가 다시 열어도 옛 값(45)이 보였고 고치지 않은 채 누른 저장이 「다른 사용자가 먼저 …」 로 거부됐다(2026-10-27 E2E) — 초안이 그리는 회차마다 다시 적혀 닫아도 남았다. 새로 열면 초안을 걷어 최신 저장본에서 연다. — `tests/test_cutoff_tabs.py::test_reopening_settings_shows_a_cutoff_saved_by_someone_else` · 확신 중
  - 안 보임 「다른 사용자가 먼저」 — value · warning
  - 보임 「바뀐 것이 없습니다 — 표가 지금 공용 Cut-off 그대로라 저장하지 않았습니다.」 — value
- [ ] (settings offers cutoff input on an empty database) — `tests/test_cutoff_tabs.py::test_settings_offers_cutoff_input_on_an_empty_database` · 확신 중
  - 보임 「Cut-off 저장」 — label · button
  - 보임 「설비 공정으로 채우기」 — label · button
- [ ] 「CSV 다운로드」 는 「Cut-off 저장」 · 「설비 공정으로 채우기」 와 한 줄 오른쪽 끝이다(g17 — 창 작업 줄은 적용 왼쪽 · 내려받기 오른쪽). 내려받기 단추는 폼 안에 둘 수 없어 폼 앞에 두고 서식이 제출 줄 끝에 얹는다 — 서식은 빈 칸과 함께 제출 줄 안에 서서 이벤트 칸을 쓰지 않는다. — `tests/test_cutoff_tabs.py::test_the_csv_button_sits_at_the_end_of_the_cutoff_save_line` · 확신 중
  - 보임 「.st-key-… { position: absolute;」 (틀) (소스 조각)
  - 끝이 같음 「</style><span></span>」 (소스 조각)
- [ ] 편집표에는 컬럼 선택·행 필터가 붙는다. 다른 편집표와 세션 키가 겹치면 안 된다. — `tests/test_cutoff_tabs.py::test_the_cutoff_editor_has_its_own_view_controls` · 확신 중
  - 보임 「equipment_cutoff_view_v1_columns」 — multiselect
- [ ] 호기가 없고 샘플도 끄면 머리 배지도 조건 카드 표지도 없는 이 탭의 본문이 호기 없음을 말한다 — 빈 까닭이 Cut-off 와 상관없다. 카드는 접힌 채 조회 조건을 담아 표지를 카드에 두지 않는다. — `tests/test_cutoff_tabs.py::test_the_gap_tab_says_no_units_with_the_sample_switch_off` · 확신 중
  - 같음 「가용설비 현황 「설비 마스터」 탭에서 호기를 입력하거나 「샘플 데이터」 스위치를 켜면 화면을 살펴볼 수 있습니다.」 — help · caption · main · value
  - 안 보임 「조회할 호기 없음」 — value · caption · sidebar
- [ ] 샘플을 켠 회차에는 호기가 보이므로 호기 없음 표지가 서지 않는다. — `tests/test_cutoff_tabs.py::test_the_gap_tab_stays_silent_about_units_while_the_sample_shows` · 확신 중
  - 안 보임 「조회할 호기 없음」 — value · caption · main
- [ ] 잠긴 표에도 왕복 양식 CSV 단추를 둔다 — 표 도구 막대 내려받기에는 감춘 「제품구분」 칸이 없고 표가 비면 받을 길이 없었다(2026-11-08 사용자 답 d6 — 「왕복 양식은 둔다」). 단추는 잠김 표지와 한 줄 오른쪽 끝이고, 표 위 줄에 누를 것이 생겨 앞 띄움을 둔다 (`tests/test_table_toolbar.py`). 고치는 표는 같은 단추가 「Cut-off 저장」 줄 끝이다(g17). — `tests/test_cutoff_tabs.py::test_the_locked_table_keeps_the_round_trip_csv_beside_its_lock_mark` · 확신 중
  - 수 dataframe = `1` — dataframe
  - 보임 「Cut-off 잠김」 — value · caption
- [ ] 상태 알림(`EQ-12`)의 알림창 · 패널은 평문(`textContent`)이라 이름을 막지 않고 글자 그대로 싣는다. 빠진 공정이 없으면 해소 표지(`active` 거짓)를 낸다. — `tests/test_cutoff_tabs.py::test_the_missing_cutoff_alert_keeps_the_process_names_verbatim` · 확신 중
  - 보임 「빠집니다 — E2E~공정~X, SAMPLE1.」 — full
  - 안 보임 warning — warning
- [ ] 팝업 안 「Cut-off 를 적지 않은 공정」 경고는 그 이름을 그대로 새 행에 옮겨 적으라는 글인데, 원본 공정명 「E2E~공정~X」 의 물결표가 지움선이 되어 「E2E공정X」 로 보였다(2026-10-26 E2E r5). 이름의 물결표만 막고 「빠집니다」 굵게는 둔다. 팝업 본문은 상태 알림을 내지 않는다(화면이 낸다). — `tests/test_cutoff_tabs.py::test_the_missing_cutoff_warning_blocks_the_tildes_of_the_process_names` · 확신 중
  - 끝이 같음 「**빠집니다** — E2E\~공정\~X, SAMPLE1」 — value · warning
- [ ] 팝업 머리에 안내 글(공용 설정 · 닫기 전에 저장)을 두지 않는다 — 그 말은 「Cut-off 저장」 단추 풍선이 한다. — `tests/test_cutoff_tabs.py::test_the_settings_popup_has_no_header_note_and_the_save_button_says_it` · 확신 중
  - 안 보임 「공용 설정입니다」 — value · caption
  - 안 보임 「닫기 전에」 — value · caption
  - 같음 「모든 설비 시나리오가 함께 쓰는 공용 Cut-off 로 저장합니다. 저장하지 않고 팝업을 닫으면 고친 칸은 사라집니다.」 — help · button · label
  - 보임 「공용」
  - 보임 「닫으면」
- [ ] 보기 설정은 접힘 줄이 아니라 제출 줄 끝 「표 보기 ▾」 팝오버다(2026-11-09 사용자 보드 T5 — 설비 마스터 작은 편집표와 같은 꼴, 앞서 g17 「표 보기 설정 위아래로 여백이 뜨는데 공간 최적화해」). 저장 줄 아래 알림 칸은 칸 하나라 알림이 없으면 비고, 폼 안 빈 칸은 줄 사이 간격을 먹지 않는다(`app_header.EMPTY_FORM_SLOT_SELECTOR`). 표 도구 막대 띄움과 표는 간격 없는 칸 하나다(저장 줄 → 표 38px — 막대 37px 위). — `tests/test_cutoff_tabs.py::test_the_view_settings_row_carries_no_empty_gaps` · 확신 중
  - 같음 「equipment_cutoff_submit_row_v1」 — main
  - 끝이 같음 「-equipment_cutoff_view_v1_view_popover」 — main
  - 같음 「표 보기」 — label · main
  - 같음 「보기 적용」 차례 — label · button · main
  - 같음 「Block」 — main
  - 같음 「space」 — main
  - 같음 「Dataframe」 — main

### tests/test_downtime_wall.py

- [ ] 「이 등급으로 보기」 로만 막힌 누름(실제 등급은 개발자)은 보는 등급으로 알리되 감사 줄은 남기지 않는다 — 막힌 사람이 없다. — `tests/test_downtime_wall.py::test_a_grid_edit_refused_only_by_the_preview_leaves_no_audit_line` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 실무자가 「엑셀·CSV로 한꺼번에」 로 이 시나리오에 일정이 없는 호기의 비가동을 넣으면 편집본에 들지 않는다 — 들면 저장 때 그 호기의 일정 행이 끌려 와 계산 대상이 바뀌므로 저장 벽이 통째 거절한다(그 세션의 비가동 저장이 모두 막히지 않게 들어오는 길에서 걷는다). — `tests/test_downtime_wall.py::test_an_editor_downtime_for_a_unit_without_a_schedule_never_reaches_the_buffer` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 실무자의 설비 마스터 표 출납(칸 고침)은 편집본에 들지 않는다 — 한 번 들면 그 세션의 비가동 저장이 모두 거절된다. — `tests/test_downtime_wall.py::test_an_editor_grid_edit_never_reaches_the_buffer` · 확신 중
  - 보임 「grade」 (소스 조각) — locks · rows
- [ ] 실무자는 「엑셀·CSV로 한꺼번에」 의 「등록할 표」 가 비가동 일정 하나다 — 비가동만 넣어 「리비전 저장」 하면 저장된다(양식 · 현재 데이터 왕복과 같은 길). — `tests/test_downtime_wall.py::test_an_editor_imports_only_downtime_and_saves_it` · 확신 중
  - 같음 「비가동 일정」 차례 — options · selectbox
- [ ] 설비 마스터 「리비전 저장」 — 관리자로 그리고 일정 칸을 고친 뒤 실무자로 내려 누른다(편집본 거름이 실무자의 일정 고침을 받지 않으므로 그 앞에서 고친다 — 벽에 실제로 닿는다). — `tests/test_downtime_wall.py::test_the_master_tab_save_of_a_schedule_cell_is_refused_for_an_editor` · 확신 중
  - 같음 「2026-08-25」 — session_state

### tests/test_e2e_equipment_import.py

- [ ] 공정명만 양식과 같고 나머지가 다르면 막지 않는다. — `tests/test_e2e_equipment_import.py::test_a_paste_that_only_repeats_the_template_process_name_is_still_the_user_s_row` · 확신 중
  - 보임 「공통 대장 r1」 — value
- [ ] 한 칸만 고치면 그 행은 사용자의 것이 되어 저장이 끝까지 간다. — `tests/test_e2e_equipment_import.py::test_an_edited_count_turns_the_template_row_into_a_saved_revision` · 확신 중
  - 보임 「오류 1개를 고쳐야 저장됩니다」 — value · error
  - 보임 「공통 대장 r1」 — value
- [ ] 설비 마스터 양식의 예시 한 줄도 기존 보유대수와 같은 자리에서 막혀야 한다. — `tests/test_e2e_equipment_import.py::test_the_untouched_master_template_row_is_stopped_at_save` · 확신 중
  - 보임 「고쳐야 저장됩니다」 — value · error
  - 안 보임 「설비 데이터를 저장했습니다」 — value
- [ ] 양식을 그대로 붙여넣으면 변경 내용은 보여 주고 저장 확정에서 예시 행을 막는다. — `tests/test_e2e_equipment_import.py::test_the_untouched_template_row_can_be_previewed_but_not_saved` · 확신 중
  - 같음 「기존 보유대수 양식」 — label
  - 안 보임 「Wafer_Sorter_P878」 (소스 조각) — session_state
  - 보임 「오류 1개를 고쳐야 저장됩니다」 — value · error
  - 안 보임 「설비 데이터를 저장했습니다」 — value

### tests/test_equipment_assumption_rawdata.py

- [ ] 가정 세션에서 지운 호기를 같은 이름으로 다시 넣고(붙여넣기 — 같은 설비명이면 같은 호기) 배치를 옮겨 저장해도 같은 호기(저장본 키)라 그 시나리오의 배치 차이로 가고 공식 X좌표는 그대로다(S1 리뷰가 막던 「공식으로 샘」 을 S3 는 역할 저장으로 막는다). — `tests/test_equipment_assumption_rawdata.py::test_an_assumption_layout_save_never_moves_the_official_unit` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 공식 세션의 「엑셀·CSV로 한꺼번에」 붙여넣기가 배치 칸을 바꾸면 미리보기 주의에 공식 배치가 바뀐다고 적는다(가정 세션의 「가정 배치 n대」 짝 — `test_equipment_master_tab_scenarios`). — `tests/test_equipment_assumption_rawdata.py::test_an_official_import_warns_it_moves_the_official_layout` · 확신 중
  - 보임 「공식 배치 1칸(호기 1대 — EQ\-01)이 바뀝니다」 — session_state
- [ ] (removing a unit only this scenario schedules names no other scenario) — `tests/test_equipment_assumption_rawdata.py::test_removing_a_unit_only_this_scenario_schedules_names_no_other_scenario` · 확신 중
  - 안 보임 「일정도 빠짐」
- [ ] (the locked paste check takes new units and unchanged layout cells) — `tests/test_equipment_assumption_rawdata.py::test_the_locked_paste_check_takes_new_units_and_unchanged_layout_cells` · 확신 중
  - 보임 「붙여넣기가 새 호기 1대(EQ\-NEW)에 자리(동·층·X좌표·Y좌표)를 넣습니다」
  - 보임 「있던 호기 1대(EQ\-01)」
  - 보임 「있던 호기 1대(EQ\-101)」
- [ ] 가용설비 현황이 설비 마스터 탭에 넘기는 배치 칸 판정은 `space_edit_mode` 다 — 남이 그 시나리오에 다른 배치를 저장한 낡은 가정 세션은 탭 머리에 잠금 글이 선다(S3 리뷰 — 하네스가 직접 넣던 것을 페이지로 본다). — `tests/test_equipment_assumption_rawdata.py::test_the_page_passes_the_space_judgment_to_the_master_tab` · 확신 상
  - 보임 「배치 편집이 잠겨 있어」 — help · caption · value
  - 보임 「r2에 다른 배치가 저장됐습니다」 — help · caption · value
- [ ] 사이드바 팝업 저장은 설비 마스터 탭과 같은 저장이다 — 지울 호기로 거절되던 길이 없어지고 같은 결과 알림이 알림창 · Alarm 으로만 간다(검수표 11/02 equip-13). — `tests/test_equipment_assumption_rawdata.py::test_the_popup_save_removes_the_unit_and_says_so_like_the_tab` · 확신 상
  - 안 보임 checkbox — checkbox
  - 안 보임 「EQ-02」
  - 같음 「FL-01」 — session_state
  - 보임 「다른 설비 시나리오 1개 일정도 빠짐」 — session_state
- [ ] 지운 호기의 일정이 빠진 시나리오 수는 저장이 쓰는 그때의 수다 — 화면을 그린 뒤 남이 그 호기 일정이 든 시나리오를 만들어도(복제) 그것까지 센다(옛 확인 체크의 낡음 대조를 대신한다). — `tests/test_equipment_assumption_rawdata.py::test_the_removal_count_is_taken_when_the_save_writes` · 확신 중
  - 보임 「다른 설비 시나리오 2개 일정도 빠짐」
- [ ] 찍힌 역할이 바뀐 잠금 글 — Space 현황은 그 자리의 「배치 변경만 버리기」 를, 설비 마스터 탭은 그 단추가 없으므로 Space 현황 저장 안 한 배치 변경 상자를 가리킨다(S3 리뷰). — `tests/test_equipment_assumption_rawdata.py::test_the_role_changed_lock_points_the_master_tab_at_the_space_box` · 확신 중
  - 같음 「locked」 — seen · session_state
  - 보임 「— 「배치 변경만 버리기」 로 버린 뒤」 — seen · session_state
  - 보임 「Space 현황 「저장 안 한 배치 변경」 상자의 「배치 변경만 버리기」 로」 — seen · session_state

### tests/test_equipment_bulk_delete_page.py

- [ ] 미룬 되살리기는 그 표 편집표의 제출이 한다 — 누른 회차가 끊긴 사이 표 고르기를 바꿔 그 표를 그리지 않으면 탭 ① 이 곧바로 되살린다. 남겨 두면 나중에 그 표를 열 때 말없이 되살아난다. — `tests/test_equipment_bulk_delete_page.py::test_a_deferred_restore_runs_at_once_when_its_table_is_not_drawn` · 확신 중
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 안 보임 화면 값 `equipment_workspace_restore_request_v1`
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
- [ ] (a delete op with nothing chosen changes nothing) — `tests/test_equipment_bulk_delete_page.py::test_a_delete_op_with_nothing_chosen_changes_nothing` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 다른 칸은 고치지 않고 지우기만 한 편집본도 「저장하지 않은 편집」이다. — `tests/test_equipment_bulk_delete_page.py::test_a_deletion_alone_counts_as_an_unsaved_edit` · 확신 중
  - 보임 「다른 사용자가 공통 대장 r2」 — value · warning
  - 보임 「버리고」 — value · warning
- [ ] 호기만 지우고 일정을 남기면 저장이 「설비 마스터에 없는 설비의 비가동 일정」으로 막힌다. — `tests/test_equipment_bulk_delete_page.py::test_a_deletion_saves_without_orphaned_downtime` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 작은 편집표 「삭제 확정」 을 사람 속도(0.2초)로 두 번 누르면 둘째 누름은 첫 회차가 꺼낸 확인 대기의 단추에 닿아 아무것도 하지 않는 회차가 되는데, 첫 회차가 꺼내 그린 「…편집본에서 지웠습니다」 를 그 회차가 지웠다(2026-10-27 E2E 5/9 — 행은 한 번만 지워짐). 삭제를 되살리는 「한 단계 되돌리기」 도 같다. 쓰기 알림 표지가 창 안이면 같은 info 꼴로 다시 그린다 — 창이 0 이면 옛 동작이다. — `tests/test_equipment_bulk_delete_page.py::test_a_double_press_on_confirm_and_undo_keeps_their_notices` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (deleting loaded units takes their downtime and undo brings both back) — `tests/test_equipment_bulk_delete_page.py::test_deleting_loaded_units_takes_their_downtime_and_undo_brings_both_back` · 확신 중
  - 같음 「되돌림: 호기 지움」 차례
- [ ] 표 조작 → 일괄 삭제 → 표 조작 뒤 — 일괄 삭제가 그 앞 표 단계를 비워 삭제가 맨 위이고, 그 뒤 쌓인 표 조작부터 되돌린 다음 삭제를 되살린다. 그 앞 고침은 값이 남고 되돌리지 않는다. — `tests/test_equipment_bulk_delete_page.py::test_one_step_undo_takes_table_steps_first_and_the_bulk_delete_under_them` · 확신 중
  - 보임 화면 값 `equipment_grid_undo_v1`
  - 안 보임 화면 값 `equipment_grid_undo_v1`
  - 앞이 같음 「표 밖에서 편집본을 바꿔」
  - 같음 「삭제 뒤」
  - 같음 「되돌림: 메모1 고침」 차례
  - 같음 「삭제 전」
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 같음 「되돌릴 고침이 없습니다」 차례
- [ ] 이름을 바꾸면 지운 행은 옛 이름을 지녀 되살릴 수 없다(`follow_unit_renames`) — 이름 바꿈은 되돌려도 삭제는 돌아오지 않는다. — `tests/test_equipment_bulk_delete_page.py::test_renaming_after_a_bulk_delete_leaves_nothing_for_one_step_undo_to_bring_back` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
  - 같음 「되돌림: 설비명 고침」 차례
  - 같음 「되돌릴 고침이 없습니다」 차례
- [ ] 되살릴 표에 적용하지 않은 편집이 있으면 그 편집을 먼저 편집본에 넣고 되살린다 — 옛 「삭제 되돌리기」(편집표 제출 단추)가 그랬다. 콜백에서 되살리면 그 표 편집표를 새로 세우며 편집을 알림 없이 버린다 — 화면 탭을 옮길 때는 묻고 지키는 편집이다. — `tests/test_equipment_bulk_delete_page.py::test_restoring_a_bulk_delete_keeps_an_unapplied_edit_of_that_table` · 확신 중
  - 같음 「방금 지운 행을 편집본에 되살렸습니다.」 차례
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
  - 안 보임 화면 값 `equipment_workspace_restore_request_v1`
- [ ] 되살리기는 콜백이라 편집표 위젯이 서기 전이다 — 그 표의 줄 번호 delta 가 되살린 표 위에 얹히지 않게 새 위젯으로 세운다. — `tests/test_equipment_bulk_delete_page.py::test_restoring_a_bulk_delete_stands_that_table_editor_up_anew` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 되살리기도 편집본을 바꾼다 — 세대가 올라야 그 세대를 보는 쪽이 새 편집본을 본다. — `tests/test_equipment_bulk_delete_page.py::test_restoring_a_deleted_unit_raises_the_buffer_generation_again` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 호기 상세 「이 호기 지우기」 의 결과는 알림창 값 한 줄이다 — 저장해야 지워진다 · 모든 설비 시나리오에서 빠진다는 말은 단추 풍선 · Guide 다(2026-11-05 사용자 답). — `tests/test_equipment_bulk_delete_page.py::test_the_detail_delete_result_is_one_value_line_in_the_alert_popup` · 확신 중
  - 같음 「1대 지울 목록에 넣음」 차례

### tests/test_equipment_data_workspace.py

- [ ] 「예시 행 n건 지우기」 의 둘째 누름이 첫 회차가 단추를 다시 그리기 전의 옛 화면에 닿으면 콜백이 뺄 행 없이 다시 돌아 「예시 행 0건을 편집본에서 뺐습니다」 로 첫 알림을 덮었다(2026-10-27 E2E 「삭제 확정」 과 같은 결함류). 뺄 행이 없는 누름은 아무것도 하지 않는다. — `tests/test_equipment_data_workspace.py::test_a_double_press_on_dropping_example_rows_keeps_the_first_notice` · 확신 중
  - 보임 「예시 행 1건을 편집본에서 뺐습니다」
  - 안 보임 「예시 행 0건」
- [ ] 미리본 뒤 표에서 편집본을 고치면 옛 미리보기는 거둔다 — 「편집본에 넣기」 가 꺼지고, 다시 미리보면 그 고침 위에 붙여넣기가 얹힌다(옛 후보가 표 고침을 지우지 않는다). — `tests/test_equipment_data_workspace.py::test_a_grid_edit_after_review_requires_review_again` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
  - 같음 「검토 뒤」
  - 보임 「NEW」 (소스 조각)
- [ ] 붙여넣기가 아니라 편집 버퍼에 남은 개발용 샘플도 같은 두 함수가 잡는다. — `tests/test_equipment_data_workspace.py::test_a_sample_row_left_in_the_edit_buffer_is_flagged_and_cleared` · 확신 중
  - 보임 「예시 행 …건」 (틀)
  - 안 보임 「예시 행」
  - 같음 화면 값 `equipment_workspace_drop_examples_v1` = `True`
- [ ] 다른 사람이 저장한 직후의 작은 편집표 제출은 옛 편집본 위의 것이다 — 새 저장본에 얹지 않고 그 사실을 알린다(표 출납은 `base` 대조로 같은 규칙 — `test_equipment_master_tab_scenarios`). — `tests/test_equipment_data_workspace.py::test_a_small_editor_apply_on_the_run_that_saw_someone_elses_save_is_not_applied` · 확신 중
  - 보임 「반영하지 않았습니다」
  - 같음 「OLD-001 · NEW-002」 차례 — session_state
- [ ] 사내의 옛 머리 엑셀을 그대로 붙여넣어도 저장되고, 빠진 `투자기준` 은 알림 한 줄로 남는다. — `tests/test_equipment_data_workspace.py::test_an_old_header_paste_is_renamed_and_the_dropped_column_is_announced` · 확신 중
  - 보임 「투자기준」
  - 같음 「OLD-HEADER」 차례
- [ ] 결측 칸은 빈칸이다. 기본값(`placeholder=None`)이면 Streamlit 이 "None" 글자를 그린다. — `tests/test_equipment_data_workspace.py::test_blank_cells_in_the_small_editors_render_empty_not_none` · 확신 중
  - 같음 「」 — placeholder
- [ ] 미리본 뒤 붙여넣기나 등록할 표를 바꾸고 「편집본에 넣기」 를 누르면 넣지 않고 미리보기를 새 입력으로 갱신한다(`ImportReview.matches`). 다시 누르면 그때 넣는다. — `tests/test_equipment_data_workspace.py::test_changed_input_and_target_cannot_put_the_previous_review` · 확신 중
  - 같음 「SECOND」 차례 — session_state
  - 보임 「미리보기를 갱신」
  - 같음 「기존 보유대수」 — session_state
- [ ] (csv review and future open downtime history) — `tests/test_equipment_data_workspace.py::test_csv_review_and_future_open_downtime_history` · 확신 중
  - 같음 「대체」 차례
- [ ] 고친 것이 없으면 회차마다 CSV 를 다시 만들지 않는다(점검 A9·개편 명세 8장) — 저장본과 같은 표는 리비전 캐시의 바이트를 쓰고, 편집본 세대가 같은 동안은 세션 메모다. 고친 표만 한 번 직렬화한다. — `tests/test_equipment_data_workspace.py::test_current_data_downloads_reuse_the_bytes_until_the_buffer_changes` · 확신 중
  - 보임 「저장하지 않은 변경 포함」
- [ ] 편집 버퍼가 저장본과 다르면 캡션이 「저장하지 않은 변경 포함」으로 바뀌고 단추 행 수도 버퍼를 따른다. 내보내는 것이 저장본이 아니라 **지금 보는 편집본**임을 화면이 말한다. — `tests/test_equipment_data_workspace.py::test_current_data_downloads_say_when_the_buffer_differs_from_the_saved_revision` · 확신 중
  - 보임 「저장본과 같음」
  - 보임 「저장하지 않은 변경 포함」
  - 보임 「설비 마스터 현재 데이터 · 2행」
- [ ] 「예시 행 n건 지우기」 는 편집본을 바꾸는 표 밖 길이라 다른 길과 같이 남은 붙여넣기 미리보기를 거둔다(`replace_equipment_buffer`) — 다시 짓지 않는다(개편 D 리뷰 rs-d). 옛 폼은 입력 탭 미리보기와 이 단추가 한 화면에 함께 서서 그 후보를 다시 지었는데, 그때 팝업이 넘기는 배치 역할·「배치 칸도 붙여넣기」·공식 자리를 빠뜨려 가정 세션의 「배치 칸 끔」 미리보기가 배치 칸을 받는 쪽으로 바뀌었다. 미리보기는 「엑셀·CSV로 한꺼번에」 팝업이 열린 동안에만 살고, 넣기 앞 대조(`ImportReview.matches`)가 바뀐 편집본을 다시 미리보게 하며, 그 미리보기는 지운 표지(`DROP_EXAMPLE_ROWS_KEY`)로 예시 행을 뺀다. — `tests/test_equipment_data_workspace.py::test_dropping_example_rows_withdraws_a_lingering_preview` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
  - 같음 화면 값 `equipment_workspace_drop_examples_v1` = `True`
  - 같음 「예시 행 …건을 편집본에서 뺐습니다. 다음 붙여넣기·CSV 미리보기도 예시 행을 빼고 검토합니다 — 저장 검증은 그대로 돕니다.」 (틀)
- [ ] 저장 이력의 조회 조건(공정소분류·비가동유형·기간)과 조회 리비전은 보기 조건이다 — 탭 ① 은 숨은 회차에 그리지 않으므로(개편 명세 2-3) Summary 에 갔다 와도 남는 것은 `persist_state="session"` 덕이다. — `tests/test_equipment_data_workspace.py::test_history_filters_survive_a_trip_to_summary` · 확신 중
  - 같음 「Die Attach」 차례 — value · multiselect
  - 같음 「고장」 차례 — value · multiselect
  - 같음 화면 값 `equipment_history_event_start_v3` = `date(2026, 3, 1)`
  - 같음 화면 값 `equipment_history_event_end_v3` = `date(2026, 3, 31)`
- [ ] Space 에서 끈 층은 표 `동`·`층` 칸 고르는 값에서 칸 단위로 빠진다 — 6개 층을 다 끈 동, 다섯 동 모두에서 끈 층. 표에 이미 있는 값은 남는다. 비활성 층으로 옮긴 호기는 탭 머리 경고만 서고 저장은 된다(저장 검사 그대로, S5). — `tests/test_equipment_data_workspace.py::test_inactive_floors_leave_the_location_choices_but_present_values_stay` · 확신 중
  - 같음 「C1 · C2 · C3 · C4」 차례
  - 같음 「1F · 2F · 3F · 4F · 5F」 차례
  - 보임 「비활성 층으로 옮긴 호기 1대」
  - 보임 「C5 6F 생산라인 아님」
  - 보임 「C5」 (소스 조각)
  - 보임 「6F」
- [ ] (invalid input remains editable and successful retry creates one revision) — `tests/test_equipment_data_workspace.py::test_invalid_input_remains_editable_and_successful_retry_creates_one_revision` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
- [ ] 저장본에 모듈 행 12A·12B(Main 설비 12)가 있을 때 설비 행 12 를 붙여넣고 미리본다(점검 A3). — `tests/test_equipment_data_workspace.py::test_pasting_a_unit_row_over_saved_modules_names_both_sides_and_the_way_out` · 확신 중
  - 보임 「설비 행 SMP-DAF-12(붙여넣기) · 모듈 행 SMP-DAF-12A, SMP-DAF-12B(편집본)」
  - 보임 「붙여넣기는 이미 있는(편집본의) 행을 지우지 않습니다」
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
- [ ] 내려받은 것을 고치지 않고 그대로 붙여넣어도 통과한다 — 이 기능의 합격선이다. — `tests/test_equipment_data_workspace.py::test_pasting_the_exported_current_data_back_round_trips_through_the_tab` · 확신 중
  - 보임 「바뀐 내용이 없어 저장하지 않았습니다.」
- [ ] 예방형 안내를 더해도 **저장 검증은 그대로다.** 지우지 않고 「리비전 저장」 하면 고칠 것으로 막히고, 그 줄을 모르는 다른 저장 길(사이드바 팝업·Space — `save_equipment_buffer`)도 막힌다. — `tests/test_equipment_data_workspace.py::test_saving_the_template_example_row_without_dropping_it_is_still_blocked` · 확신 중
  - 보임 「오류 1개를 고쳐야 저장됩니다」
  - 보임 「예시 행이 1건」 — session_state
- [ ] 저장한 메모는 칸에서 비워진다. 그대로 남으면 다음 리비전에 말없이 다시 실렸다 (2026-10-05 E2E — r4 와 r5 가 같은 메모). 저장 콜백이 다음 회차 칸 앞에서 빈 값을 적는다. — `tests/test_equipment_data_workspace.py::test_the_change_memo_is_cleared_after_a_save_and_not_reused` · 확신 중
  - 같음 「」 — value · text_input
  - 같음 「M1 메모」
- [ ] 「조회 리비전」 닫힌 칸은 칸 폭을 넘겨 끊겼다(g5-20, 샘플 관측) — 「r3 · 이름」 만 적고 메모는 바로 위 표에서 본다. — `tests/test_equipment_data_workspace.py::test_the_history_revision_box_shows_only_the_revision_and_leaves_the_note_to_the_table` · 확신 중
  - 같음 「r1」 차례 — options · selectbox
- [ ] 설비명 「DA*31*R」 의 별표 짝이 비활성 층 경고·다시 세움 알림(마크다운)에서 기울임이 되어 「DA31R」 로 보였다 — 물결표만 막았다(2026-10-27 E2E). 서비스가 지은 경고는 글 통째로, 이름 목록은 이름마다 구두점을 막는다. — `tests/test_equipment_data_workspace.py::test_the_inactive_floor_warning_and_dropped_notice_keep_the_stars_of_unit_names` · 확신 중
  - 보임 「DA\*31\*R」
  - 안 보임 「DA*31*R」
  - 보임 「빠진 호기 1대(DA\*31\*R)의 편집은 뺐습니다」
- [ ] 비활성 층으로 옮긴 호기 경고는 서비스가 지은 글이라 호기 이름을 날로 담는다 — 경고 상자 (마크다운)에서 「DA~21~R」 의 가운데가 지움선이 됐다(2026-10-26 E2E r5). 그리는 자리에서 막는다. — `tests/test_equipment_data_workspace.py::test_the_inactive_floor_warning_blocks_the_tildes_of_the_moved_unit` · 확신 중
  - 보임 「DA\~21\~R」
  - 안 보임 「DA~21~R」
- [ ] 저장 미리보기 경고는 마크다운 자리다 — 직접 적은 사유(2026-10-26)의 물결표·별표는 지움선· 기울임이 되지 않게 막아 싣는다(`literal_markdown`). 옮긴 호기 이름도 적힌다. — `tests/test_equipment_data_workspace.py::test_the_inactive_floor_warning_shows_a_typed_reason_as_written` · 확신 중
  - 보임 「C2 3F 창고\~임시\~\*」
  - 안 보임 「창고~임시~」
  - 끝이 같음 「: …」 (틀)
- [ ] 저장을 누르기 전에 알리고(「저장 전 변경」 고칠 것 한 줄 · 기존 보유대수 표 위 경고), 한 번 눌러 지우면 그대로 저장까지 간다. 지운 표지(`DROP_EXAMPLE_ROWS_KEY`)가 남아 다시 미리볼 때도 예시 줄을 merge 전에 거른다. — `tests/test_equipment_data_workspace.py::test_the_template_example_row_is_flagged_before_save_and_cleared_in_one_click` · 확신 중
  - 보임 「예시 행 1건」
  - 같음 「예시 행 1건 지우기」 button `equipment_workspace_drop_examples_button_v1` — label · button
  - 안 보임 「예시 행」
  - 보임 「예시 행 1건을 편집본에서 뺐습니다」
  - 같음 화면 값 `equipment_workspace_drop_examples_v1` = `True`
  - 보임 「고친 것이 없습니다」
- [ ] (thirty rows are put then saved once with other tables preserved) — `tests/test_equipment_data_workspace.py::test_thirty_rows_are_put_then_saved_once_with_other_tables_preserved` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_equipment_master_scope.py

- [ ] 머리 표지는 탭 밖이 그리는 값을 담는다 — 첫 칸 고침(미저장 편집)과 팝업 열림 칸에 바뀌고, 아무것도 바꾸지 않은 회차에는 그대로다. — `tests/test_equipment_master_scope.py::test_the_head_marks_move_with_what_is_drawn_outside_the_tab` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 넘긴 재료가 없는 회차는 마지막 페이지 회차가 적은 자리에서 같은 재료를 다시 세운다 — 공식 세션과, 확인용 공식 스냅숏을 함께 드는 가정 설비 시나리오 세션 모두. — `tests/test_equipment_master_scope.py::test_the_rebuilt_materials_are_the_ones_the_page_handed_over` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 저장 토큰은 (공통 대장 최신, 세션 설비 시나리오의 최신 일정) 리비전 쌍이다 — 페이지 회차가 적은 자리의 DB 를 캐시로 읽는다. 남이 공통 대장을 저장하면 앞쪽이 바뀐다. — `tests/test_equipment_master_scope.py::test_the_saved_pair_token_moves_when_someone_else_saves_the_common_ledger` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_equipment_master_scope_runs.py

- [ ] 제 「리비전 저장」 이 DB 에 쓴 뒤 끊기고(fastReruns) 다음 칸이 구역 회차로 닿는다 — 받기 콜백은 옛 편집본에 얹지 않고 미루며, 뒷정리 대기(`own_save_unsettled`)가 머리 표지를 바꿔 콜백 끝에서 앱 전체로 올라간다. 그 회차가 끊긴 제 저장을 이어 다시 세운 편집본(새 일정 리비전을 썼으면 세션을 옮긴 뒤)에 그 칸을 얹고 ack 를 싣는다. — `tests/test_equipment_master_scope_runs.py::test_a_cell_after_my_cut_save_rises_and_lands_on_the_rebuilt_buffer` · 확신 중
  - 같음 「저장 직후 값」
- [ ] 구역 회차의 「리비전 저장」 이 DB 에 쓰는 사이 다른 회차의 받기 콜백이 옛 편집본에 칸을 얹고 ack 를 그린다(Streamlit 1.63 은 그 회차를 다른 스레드로 세운다 — 여기서는 쓰기 안에서 그 콜백을 부른다). 저장 콜백 끝에서 앱 전체로 올라가 다시 세운 편집본에 그 칸을 다시 얹는다. — `tests/test_equipment_master_scope_runs.py::test_a_cell_landing_while_my_scope_save_writes_is_taken_again` · 확신 중
  - 같음 「저장 전 값」
  - 같음 「쓰는 사이 값」
  - 보임 화면 값 `equipment_grid_own_save_carry_v1`
- [ ] 깨끗한 편집본의 첫 칸은 미저장 표시(머리 띠 칩 · 탭 점 · 떠나기 확인)를 세워 출납 콜백 끝에서 앱 전체로 올라가고 그 회차의 feed 가 ack 를 싣는다. 다음 칸은 구역 회차 하나다 — 그 회차의 델타는 모두 구역 것이고 이벤트 칸 자리는 앱 전체 회차와 같다. — `tests/test_equipment_master_scope_runs.py::test_a_first_edit_rises_at_the_callback_end_and_the_next_edit_stays_in_the_scope` · 확신 중
  - 같음 「첫 값」
  - 같음 「둘째 값」
- [ ] 「새 호기」 칸 초안(상태 값 `draft`)은 구역 회차 하나다 — 세션 초안에 적는다. — `tests/test_equipment_master_scope_runs.py::test_a_new_unit_draft_stays_in_the_scope` · 확신 중
  - 같음 화면 값 `equipment_new_unit_draft_v1` = `{'seq': 5, 'values': values}`
- [ ] 앱 전체 회차 안에서 페이지가 세션 · 편집본을 세운 뒤 · 탭 본문이 저장 토큰을 찍기 전에 남이 공통 대장을 저장한다. 그 회차는 편집본을 세운 쌍(페이지가 본 값)을 찍으므로 다음 구역 회차가 남의 저장을 알아보고 본문 뒤에서 올라가 그 앱 전체 회차가 편집본을 다시 세운다 — 낡은 편집본에 칸이 쌓이지 않는다. — `tests/test_equipment_master_scope_runs.py::test_a_save_by_someone_else_before_the_stamp_is_seen_by_the_next_scope_run` · 확신 중
  - 같음 「남의 값」
- [ ] 남이 공통 대장을 저장한 뒤의 칸 고침은 미저장 표시가 그대로여도 구역 본문을 그린 뒤 앱 전체로 올라간다(저장 토큰 — R4). 그 구역 회차는 편집본이 낡았다고 본문에 넘기고(작은 편집표 제출 거절), 앱 전체 회차의 편집본 세우기가 새 저장본으로 다시 세운다(머리가 센 편집을 버려 한 번 더 돈다). 그 앱 전체 회차가 넘긴 한 번만 쓰는 표지(`drafts_replaced`)는 다음 구역 회차에서 꺼진다. — `tests/test_equipment_master_scope_runs.py::test_a_save_by_someone_else_rises_after_the_body_and_the_one_shot_mark_goes_off` · 확신 중
  - 같음 「남의 값」
- [ ] 구역 회차는 `app.py` 의 실행 핀 밖에서 돈다 — 저장 토큰 읽기와 본문의 설비 DB 읽기가 핀 하나 안이다(캐시를 비운 회차라 둘 다 DB 를 연다). — `tests/test_equipment_master_scope_runs.py::test_a_scope_run_reads_the_equipment_database_under_one_pin` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 작은 편집표의 첫 칸과 「편집본에 적용」 누름이 한 요청에 실리면 편집표 콜백 끝에서 올리지 않는다 — 그 올리기는 같은 상호작용의 누름을 버린다. 구역 본문이 누름을 판정해 편집을 편집본에 넣고 앱 전체 회차로 끝난다. — `tests/test_equipment_master_scope_runs.py::test_a_small_editor_first_edit_with_the_apply_press_in_one_request_is_applied` · 확신 중
  - 보임 「DEMO-P」 — session_state
- [ ] 제 「리비전 저장」 이 쓰기 뒤 끊긴 사이(뒷정리 대기)에 누른 작은 편집표 제출은 구역 회차의 저장 토큰이 달라도 남의 저장으로 거절하지 않는다 — 올라간 앱 전체 회차가 끊긴 제 저장을 잇는다. — `tests/test_equipment_master_scope_runs.py::test_a_small_editor_submit_after_my_cut_save_blames_no_one_else` · 확신 중
  - 같음 「저장할 값」
- [ ] 남이 저장한 뒤 누른 작은 편집표 「편집본에 적용」 은 낡은 편집본에 넣지 않고 거절한다 — 앱 전체 회차는 페이지의 편집본 세우기가 넘긴 표지로, 구역 회차는 그 표지가 꺼지므로 구역 안에서 다시 판정해서. 거절 글은 다시 세운 편집본 위의 작은 편집표 자리에 선다. — `tests/test_equipment_master_scope_runs.py::test_a_small_editor_submit_after_someone_elses_save_is_refused` · 확신 중
  - 같음 「equipment_workspace_error_v1」 차례
  - 보임 「이번 제출은 반영하지 않았습니다」 — value · error
  - 같음 「남의 값」
- [ ] 낡은 세션의 낡기 전 편집이 저장을 막으면 저장 구획 단추 아래에 「최신 rN 불러오기(변경 버림)」 와 그 실패 칸이 선다 — 그 칸이 서는 「저장 전 변경」 도 다른 갈래와 같은 자리를 쓴다. — `tests/test_equipment_master_scope_runs.py::test_a_stale_session_with_a_refused_edit_writes_the_same_event_slots` · 확신 중
  - 같음 「equipment_master_load_latest_v1」 — button
- [ ] 설비 마스터를 고칠 수 없는 등급(열람)의 표 출납은 받지 않고 거절을 담는다 — 받기 콜백 끝에서 앱 전체로 올라가 그 회차가 거절 알림을 낸다(구역 회차에는 낼 자리가 없다). — `tests/test_equipment_master_scope_runs.py::test_an_outbox_refused_by_the_grade_rises_and_raises_the_refusal` · 확신 중
  - 안 보임 화면 값 `grade_refusal_pending`
- [ ] 「한 단계 되돌리기」 는 미저장 표시가 그대로면 구역 회차 하나이고, 저장본으로 돌아오면(탭 점 · 변경 칩이 걷힘) 콜백 끝에서 앱 전체로 올라간다. — `tests/test_equipment_master_scope_runs.py::test_an_undo_rises_only_when_it_returns_to_the_saved_buffer` · 확신 중
  - 같음 「첫 값」
- [ ] 「목록 비우기」 · 「조건별」 불러오기(트리거 `clear` · `load`)는 구역 회차 하나씩이다 — 불러온 목록 · 결과 알림은 구역 안이다. 표 칸 정렬은 브라우저 몫이라 서버 회차가 없다. — `tests/test_equipment_master_scope_runs.py::test_clearing_and_a_conditions_load_stay_in_the_scope` · 확신 중
  - 같음 「s:DA-02」 차례 — id · rows
- [ ] 「이 호기로 새 호기 만들기」(트리거 `copy`)는 그 호기 값을 「새 호기」 초안에 담고 오른쪽 칸을 「새 호기」 로 여는 구역 회차 하나다. — `tests/test_equipment_master_scope_runs.py::test_copying_a_unit_into_a_new_one_stays_in_the_scope` · 확신 중
  - 같음 화면 값 `seq` = `1`
- [ ] 열람 · 실무자 · 관리자 — 저장 구획 · 메뉴 · 작은 편집표 작업 줄이 등급마다 갈려도 열두 갈래가 이벤트 칸에 같은 수의 자리를 쓴다(그리지 않은 몫은 빈 서식). — `tests/test_equipment_master_scope_runs.py::test_every_grade_writes_the_same_number_of_event_slots` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 표 고르기(설비 마스터 · 기존 보유대수 · 비가동 일정) × 오른쪽 칸(호기 상세 · 새 호기 · 저장 전 변경 · 저장 이력) 열두 갈래가 이벤트 칸에 같은 자리를 쓴다(R5) — 그리지 않은 갈래(작은 편집표 · 저장 구획) 몫은 빈 서식이 채운다. — `tests/test_equipment_master_scope_runs.py::test_every_table_and_side_writes_the_same_event_slots` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 「비가동 일정 표에서 고치기」(트리거 `goto`)는 표 고르기를 비가동 일정으로, 그 표 설비명 거르기를 그 호기로 바꾸는 구역 회차 하나다 — 그 회차가 비가동 일정 작은 편집표를 그린다. — `tests/test_equipment_master_scope_runs.py::test_going_to_the_downtime_table_stays_in_the_scope` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 낡은 세션의 낡기 전 편집이 저장을 막아 선 「최신 rN 불러오기(변경 버림)」 를 구역 회차에서 누르면 세션을 옮기고 콜백 끝에서 앱 전체로 올라간다(구역 본문은 돌지 않는다) — 그 회차가 옮긴 리비전으로 편집본을 다시 세운다. — `tests/test_equipment_master_scope_runs.py::test_loading_the_latest_revision_in_a_scope_run_rises_at_the_callback_end` · 확신 중
  - 다름 화면 값 `schedule_revision_id` = `latest`
  - 같음 화면 값 `schedule_revision_id` = `latest`
- [ ] 「리비전 저장」 · 「모두 버리기」 · 「엑셀·CSV로 한꺼번에」 팝업 열기는 하는 일이 탭 밖(페이지가 세우는 세션 · 편집본, 팝업 호스트)에 닿아 콜백 끝에서 앱 전체로 올라간다. — `tests/test_equipment_master_scope_runs.py::test_save_discard_and_the_import_popup_rise_at_the_callback_end` · 확신 중
  - 다름 「버릴 값」
- [ ] 표 고르기 · 오른쪽 칸을 바꾸는 누름은 구역 회차 하나다 — 구역이 이벤트 칸에 쓰는 자리는 앱 전체 회차와 같다. 작은 편집표에 적용하지 않은 편집이 생기거나 걷히면(탭 점 · 떠나기 확인) 편집표 콜백 끝에서 올라간다 — 구역 본문은 돌지 않고 올라간 앱 전체 회차가 편집표를 한 번 그린다(AGENTS 9장 R8 — 편집표는 떠나기 명부 밖이다). — `tests/test_equipment_master_scope_runs.py::test_switching_the_table_or_the_side_stays_in_the_scope` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 끄개(`CAPA_EDITOR_SCOPES=off`)면 탭 ① 은 구역을 세우지 않는다 — 미저장이 서는 첫 칸도 미저장 표시가 그대로인 다음 칸도 앱 전체 회차 하나(`[[]]`)이고 그 회차의 feed 가 ack 를 싣는다. 묶음 쉼은 지난 판 값(`grid_shared.ORDINARY_SEND_MS`)이다. — `tests/test_equipment_master_scope_runs.py::test_with_scopes_off_a_cell_edit_runs_the_whole_app` · 확신 중
  - 손으로 봄 — 못 푼 기대 `grid_shared.ORDINARY_SEND_MS`(코어 글을 풀지 못함)

### tests/test_equipment_master_tab.py

- [ ] (a bad date stays as a cell draft and blocks the revision save) — `tests/test_equipment_master_tab.py::test_a_bad_date_stays_as_a_cell_draft_and_blocks_the_revision_save` · 확신 중
  - 보임 「오류」 — value · error
- [ ] 못 읽은 칸 초안은 편집본 밖이다 — 사이드바 팝업·Space 저장(`save_equipment_buffer`)도 막는다 (개편 명세 5-3). 칸을 다시 고치면 초안이 걷히고 저장된다. — `tests/test_equipment_master_tab.py::test_a_cell_draft_blocks_every_save_path` · 확신 중
  - 보임 「못 읽은 값 1칸」 — session_state
  - 안 보임 화면 값 `equipment_grid_overlay_v1`
- [ ] (a cell edit from the grid outbox lands in the buffer and marks the tab) — `tests/test_equipment_master_tab.py::test_a_cell_edit_from_the_grid_outbox_lands_in_the_buffer_and_marks_the_tab` · 확신 중
  - 같음 「홍길동」 차례 — session_state
- [ ] 표 마운트는 껍데기와 feed 두 요소로 간다(`split_grid_data`). 칸 하나를 고친 회차와 그대로 다시 돈 회차는 껍데기를 앞 회차 그대로(같은 내용 — 브라우저 해시 참조) 다시 내고, 고친 줄과 ack 는 feed 로 간다. 이은 data 는 그 칸을 고친 값이다. — `tests/test_equipment_master_tab.py::test_a_cell_edit_resends_the_same_table_shell_and_only_that_row_in_the_feed` · 확신 중
  - 같음 「n:DA-01」 차례 — rows
  - 같음 「홍길동」 — values · rows · id
- [ ] 끊긴 저장이 새 일정 리비전을 썼으면 다음 회차가 세션을 그 리비전으로 옮긴다 — 옮긴 회차도 남의 일정 저장으로 읽지 않는다(a5). — `tests/test_equipment_master_tab.py::test_a_cut_save_that_wrote_a_new_schedule_revision_moves_the_session_quietly` · 확신 중
  - 같음 「2026-12-01」 — session_state
- [ ] 자리 거부 한 줄은 마운트에 실어 보낸 뒤 그 마운트가 사라지면 거둔다 — 브라우저의 닫은 번호는 마운트마다 새로 시작해 탭 · 칸을 다녀오면 닫은 줄이 되살아났다(리뷰 rs-b1y). — `tests/test_equipment_master_tab.py::test_a_delivered_side_refusal_does_not_come_back_when_its_mount_returns` · 확신 중
  - 같음 「그 호기를 찾지 못했습니다」 — text · toast
- [ ] 첫 회차가 단추를 다시 그린 뒤 닿은 둘째 누름은 세대가 같아 세대만으로는 일부러 누른 다음 단계와 가를 수 없다 — 브라우저에서 0.15초 더블클릭 셋 중 둘이 이 꼴이었다(2026-10-27 E2E 사본 재확인). 첫 되돌리기의 창(`TRAILING_PRESS_SECONDS`) 안 누름은 같은 더블클릭으로 본다 — 창이 0 이면 옛 동작(두 단계)이다. — `tests/test_equipment_master_tab.py::test_a_double_press_landing_on_the_redrawn_undo_is_still_one_step` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 메모1·2·3 을 차례로 고친 뒤 「한 단계 되돌리기」 를 더블클릭(0.15초)하면 메모3·메모2 가 함께 돌아가고 알림은 「되돌림: 메모2 고침」 뿐이었다(2026-10-27 E2E 3/3). 둘째 누름이 첫 회차가 단추를 다시 그리기 전의 옛 화면에 닿으면 같은 누름 세대를 싣는다 — 되돌리지도 알리지도 않는다. 창이 지난 뒤 다시 그린 단추를 누르면 한 단계 더 되돌린다. — `tests/test_equipment_master_tab.py::test_a_double_press_on_one_step_undo_takes_back_only_the_last_step` · 확신 중
  - 같음 「t-1 · t-2 · 」 차례
  - 같음 「되돌림: 메모3 고침」 차례
  - 같음 「t-1 ·  · 」 차례
  - 같음 「되돌림: 메모2 고침」 차례
- [ ] 「리비전 저장」 콜백이 DB 쓰기 뒤 · 뒷정리 전에 끊기면(fastReruns — 저장 중 다음 조작이 새 회차를 세움) 다음 회차가 새 저장본을 남의 저장으로 읽어 「다른 사용자가 … 저장해 … 버렸습니다」 를 알리고 성공 알림이 사라졌다(a5). 끊기지 않는 제 저장 표지로 뒷정리 · 성공 알림을 잇는다 — 목록은 새 저장본 id 로 옮고 머리 변경 칩도 걷힌다. — `tests/test_equipment_master_tab.py::test_a_save_cut_after_its_write_is_settled_as_my_own_save_on_the_next_run` · 확신 중
  - 같음 화면 값 `equipment_grid_loaded_v1` = `('s:DA-01',)`
- [ ] 넣기가 남긴 되돌리기 단계 — 작은 편집표 적용(표 밖 길)이 비우며 알림창으로 알린다. — `tests/test_equipment_master_tab.py::test_a_small_editor_apply_that_empties_the_grid_undo_says_so_in_the_alert_popup` · 확신 중
  - 앞이 같음 「표 밖에서 편집본을 바꿔」
- [ ] 범위 밖 동·층 거부 문구는 `st.error` 가 마크다운으로 그린다 — 물결표 둘이 취소선이 되지 않게 `\~` 로 막혀 그려진다(문구 바이트 자체는 규칙 시험이 고정한다). — `tests/test_equipment_master_tab.py::test_an_out_of_range_location_rejection_keeps_its_tildes` · 확신 중
  - 보임 「동은 C1\~C5, 층은 1F\~6F 범위여야 합니다」 — value
- [ ] 「리비전 저장」 콜백이 편집본을 비운 뒤 본문이 다시 세우기 전에 회차가 끊기면 받기 콜백이 편집본 없이 돈다. 전에는 앱 전체가 `KeyError` 로 멈췄다(샘플 관측). 이제 op 를 남겨 두었다가 다시 세운 편집본을 본 본문이 세어 알린다. — `tests/test_equipment_master_tab.py::test_an_outbox_in_the_hole_a_save_leaves_is_counted_after_the_buffer_is_rebuilt` · 확신 중
  - 보임 「고침 1건은 반영하지 않았습니다」
- [ ] (loading by name and opening the detail) — `tests/test_equipment_master_tab.py::test_loading_by_name_and_opening_the_detail` · 확신 중
  - 같음 「n:DA-02」 차례 — session_state
  - 같음 「X-9」 차례 — missing
  - 같음 화면 값 `equipment_grid_detail_v1` = `n:DA-02`
  - 같음 「n:DA-02」 — id · unit
- [ ] 같은 틈에 도는 「한 단계 되돌리기」 · 불러오기 · 가져오기도 앱 전체를 멈추지 않는다. — `tests/test_equipment_master_tab.py::test_other_callbacks_in_the_same_hole_do_not_stop_the_app` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 상세 설비명 칸 확정 = 같은 호기 이름 바꿈(개편 명세 4-11 — 사용자 R2·G4). 저장 요청에 이름 지도가 실려 호기 키를 잇고, 저장 뒤 목록·상세 id 가 새 이름 id 로 옮는다. — `tests/test_equipment_master_tab.py::test_renaming_in_the_detail_is_the_same_unit_and_follows_the_save` · 확신 중
  - 같음 「DA-11 · DA-02」 차례 — session_state
  - 같음 화면 값 `units` = `{'DA-11': 'DA-01'}`
  - 같음 화면 값 `equipment_grid_detail_v1` = `s:DA-01`
  - 같음 「s:DA-11 · s:DA-02」 차례 — session_state
  - 같음 화면 값 `equipment_grid_detail_v1` = `s:DA-11`
- [ ] 작은 편집표의 적용 전 편집 — 탭 ① 점, 화면 탭 줄 떠나기 확인(`page_tabs.leave_notice`). 대역은 브라우저처럼 폼 안 편집을 제출 전에는 보내지 않는다(`forms=True`) — 편집표가 폼 안이면 적용 전 편집이 서버에 오지 않아 점도 확인도 서지 않는다(리뷰 rs-b1y 재현). — `tests/test_equipment_master_tab.py::test_small_editor_edits_mark_the_tab_and_the_leave_question` · 확신 중
  - 같음 화면 값 `test_master_tab_leave_notice` = `가용설비 현황 · 비가동 일정`
  - 같음 「DA-01」 차례 — session_state
  - 같음 화면 값 `test_master_tab_leave_notice` = ``
- [ ] 작은 편집표의 적용 전 편집은 표 고르기(안쪽)·바깥 탭을 바꾸면 묻지 않고 사라진다(그 표를 그리지 않는다). 그 회차에 위젯 상태는 회차 끝까지 세션에 남아 — 페이지보다 먼저 그리는 탭 줄 점· 떠나기 확인·테마 표지와 탭 ① 점이 이미 사라진 편집을 한 회차 동안 말했다(E2E 결함: 떠나기 확인이 「사라집니다 — 떠날까요?」 를 거짓으로 물었다). — `tests/test_equipment_master_tab.py::test_switching_away_from_a_small_editor_drops_its_marks_in_the_same_run` · 확신 상
  - 같음 화면 값 `test_master_tab_leave_before` = `가용설비 현황 · 비가동 일정`
  - 같음 「적용 전 편집: 가용설비 현황 · 비가동 일정」 — session_state
  - 같음 화면 값 `test_master_tab_leave_before` = ``
- [ ] 메뉴 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 는 같은 팝업을 열고 메뉴는 팝업 뒤에 남지 않는다 — 세대 꼬리 key 로 닫힌 채 다시 선다(여닫힘을 받으면 메뉴를 열 때마다 회차가 돈다). 닫힌 뒤 초점을 메뉴 단추로 돌리도록 불러오기 data 가 그 길을 말한다. 다른 길로 열면 그 표지가 걷힌다. — `tests/test_equipment_master_tab.py::test_the_data_menu_opens_the_import_dialog_and_closes_itself` · 확신 중
  - 같음 「엑셀·CSV」
  - 같음 「equipment_master_data_menu_v1__g0」 차례
  - 손으로 봄 — 못 푼 기대 `emg.TOOLS_KEY`(코어 글을 풀지 못함)
  - 같음 화면 값 `equipment_master_data_menu_generation_v1` = `1`
  - 같음 「equipment_master_data_menu_v1__g1」 차례
- [ ] (the first data goes through the import dialog and one revision save) — `tests/test_equipment_master_tab.py::test_the_first_data_goes_through_the_import_dialog_and_one_revision_save` · 확신 중
  - 같음 「DA-01 · DA-02」 차례 — session_state
  - 같음 「n:DA-01 · n:DA-02」 차례 — session_state
  - 같음 「n:DA-01 · n:DA-02」 차례 — id · rows
  - 앞이 같음 「붙여넣기로 2행을 편집본에 넣었습니다」
  - 보임 「설비 데이터를 저장했습니다」 — value
  - 같음 「s:DA-01 · s:DA-02」 차례 — session_state
- [ ] Space 층 비활성의 짝 단위 거름(D6·R2) — 「C1 3F」 만 꺼지면 층 칸 단위 선택지에는 3F 가 남고 (다른 동은 사용), 층 칸 정의의 `optionsBy` 가 C1 에서 3F 를 뺀다. JS 가 그 줄의 동으로 고른다. — `tests/test_equipment_master_tab.py::test_the_floor_column_narrows_by_building_where_only_the_pair_is_inactive` · 확신 중
  - 보임 「3F」 — options · name · columns
  - 같음 「1F · 2F · 4F · 5F · 6F」 차례 — name · columns
  - 같음 「1F · 2F · 3F · 4F · 5F · 6F」 차례 — name · columns
  - 안 보임 「optionsBy」 — name · columns
- [ ] 엑셀·CSV 미리보기에 새 설비명 「NEW*A*1」 을 붙이면 「없는 설비명 1건(NEWA1)」 처럼 별표 짝이 기울임이 됐다 — 서비스 예외 글이 물결표만 막는 길을 지났다(2026-10-27 E2E). 설비명을 날로 담은 거절(`EquipmentNamesError`)은 화면이 이름마다 구두점을 막아 다시 짓는다. 예외 글 자체는 날 이름이다. — `tests/test_equipment_master_tab.py::test_the_import_preview_errors_keep_the_stars_of_unit_names` · 확신 중
  - 보임 「없는 설비명 1건(NEW\*A\*1)」 — value
  - 안 보임 「NEW*A*1」 — value
  - 보임 「(NEW*A*1)」 (소스 조각) — value
- [ ] 「현재 데이터」 를 받아 한 칸만 고쳐 넣으면 결과가 맞댄 줄 전부(「675행을 편집본에 넣었습니다」)를 셌다 — 「저장 전 변경」 에는 고친 칸 하나뿐이었다(2026-10-27 E2E). 미리보기 머리의 「바뀔 행」 처럼 실제로 바뀐 줄만 세고, 바뀐 줄이 없으면 편집본이 그대로라고 말한다. — `tests/test_equipment_master_tab.py::test_the_import_result_counts_only_the_rows_that_changed` · 확신 중
  - 앞이 같음 「붙여넣기로 3행을」
  - 앞이 같음 「붙여넣기로 1행을 편집본에」
  - 같음 「붙여넣기에 바뀌는 값이 없어 편집본은 그대로입니다」
- [ ] 팝업이 닫힐 때마다(넣은 뒤·Esc·바깥 누름 — `_close_dialog`) 표 불러오기 data 의 `dialogClosed` 가 오른다 — 그 회차에 표가 초점을 여는 단추로 돌린다(그림자 DOM 안 단추라 Streamlit 이 돌려주지 못한다, 2026-10-26 E2E). — `tests/test_equipment_master_tab.py::test_the_loader_learns_each_close_of_the_import_dialog` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (the master tab is not drawn while summary is open) — `tests/test_equipment_master_tab.py::test_the_master_tab_is_not_drawn_while_summary_is_open` · 확신 중
  - 같음 「equipment_grid_table」
- [ ] 탭 ① 은 숨은 회차에 그리지 않는다 — 저장자는 `persist_state` 로 남고 변경 메모(입력 초안)는 버려진다(개편 명세 2-3). — `tests/test_equipment_master_tab.py::test_the_saver_survives_a_trip_to_summary_and_the_note_does_not` · 확신 중
  - 같음 「담당A」 text_input `equipment_workspace_save_saved_by` — value · text_input
  - 같음 「」 text_input `equipment_workspace_note_v1` — value · text_input
- [ ] 작은 편집표 둘은 폼 밖이다(D11 — 적용 전 편집이 회차마다 서버에 와야 점·떠나기 확인이 선다). — `tests/test_equipment_master_tab.py::test_the_small_editors_are_not_inside_a_form` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 맨 위 단계가 통째 단계(엑셀·CSV 넣기)이고 비가동 일정 표의 적용 전 편집이 「선택」 칸 체크뿐이면 미룬 「한 단계 되돌리기」 가 아무 일도 하지 않았다 — 체크도 편집으로 세 미뤘는데, 통째 단계라 되돌리기를 잇지 않고 편집본도 그대로라 비우지도 알리지도 않았다(몇 번을 눌러도 같음). 값이 그대로인 편집은 넣기를 그대로 되돌리고 체크(고른 줄)는 남긴다. — `tests/test_equipment_master_tab.py::test_undo_over_an_import_with_only_a_checked_row_in_the_downtime_table_still_undoes` · 확신 중
  - 같음 「DA-01 · DA-02」 차례 — session_state
  - 같음 「DA-01」 차례 — session_state
  - 안 보임 화면 값 `equipment_grid_undo_v1`
  - 안 보임 화면 값 `equipment_workspace_grid_undo_request_v1`
  - 앞이 같음 「되돌림:」
- [ ] 「한 단계 되돌리기」 가 비가동 일정 표를 바꾸면(지운 새 호기의 비가동을 되살림) 그 표의 적용 전 편집이 말없이 사라졌다(X1 — 바탕부터, 편집표를 새로 세우며 버림). 적용 전 편집을 먼저 편집본에 넣고 되돌린다 — 되살린 줄과 고친 칸이 함께 남는다. — `tests/test_equipment_master_tab.py::test_undo_that_changes_the_downtime_table_keeps_its_unapplied_edits` · 확신 중
  - 같음 「DA-01 · DA-02」 차례 — session_state
  - 같음 「DA-01」 차례 — session_state
  - 같음 「」
  - 같음 「점검」
  - 앞이 같음 「되돌림:」

### tests/test_equipment_master_tab_new_unit.py

- [ ] 검수표 11/02 equip-13 — 가정 설비 시나리오 세션의 사이드바 팝업 「저장」 도 체크 · 공식 가용대수 경고가 없고 변경 메모 · 저장자 · 저장 단추만이다. 공식 세션도 같다. — `tests/test_equipment_master_tab_new_unit.py::test_the_assumption_sidebar_popup_save_has_no_checks_or_warning` · 확신 중
  - 안 보임 checkbox — checkbox
  - 안 보임 「공식 가용대수」
- [ ] 팝업 저장도 옛 판에서 끄고 넣은 호기까지 함께 넣고 결과 알림(알림창 · Alarm)이 그 대수를 적는다 — 저장 전에 서던 한 줄은 없다. — `tests/test_equipment_master_tab_new_unit.py::test_the_sidebar_popup_save_counts_a_unit_left_off_before` · 확신 중
  - 안 보임 「「새 호기」 칸에서」
  - 같음 「FL-01」 — session_state
  - 보임 「다른 설비 시나리오 1개에 호기 1대」 — session_state
  - 안 보임 「「새 호기」 칸에서」 — session_state
  - 보임 「EQ-09」

### tests/test_equipment_master_tab_scenarios.py

- [ ] 남이 공통 대장을 저장해 편집본을 다시 세울 때 내 편집이 없으면 아무 알림도 없어 목록·이름이 바뀐 까닭을 알 수 없었다(E2E #38). 그 회차에 머리 알림 칸에 「다른 사용자가 공통 대장 rN을 저장해 최신 저장본으로 다시 열었습니다 · 이름 바뀐 호기 n대」 를 한 번 띄운다(버림 경고는 서지 않는다). — `tests/test_equipment_master_tab_scenarios.py::test_a_reopen_by_someone_elses_common_save_is_told_even_without_my_edits` · 확신 중
  - 같음 「:material/sync:」 — value
  - 안 보임 「다시 열었습니다」
  - 안 보임 「다시 열었습니다」 — value
- [ ] E2E r6 곁 자리 — 가정 세션에서 배치 칸을 고친 뒤 남이 공통 대장을 저장한 직후 「리비전 저장」 을 누르면 콜백이 편집본을 다시 세우기 전에 저장하다 거부된다. 같은 회차 머리 알림은 「… 다시 얹었습니다」 인데 거부 글은 「화면을 다시 불러와 …」 라 서로 다른 길을 말했다 — 거부 글도 다시 열었다고 말한다. — `tests/test_equipment_master_tab_scenarios.py::test_a_save_pressed_right_after_another_common_save_says_the_reopen_path` · 확신 중
  - 같음 화면 값 `equipment_layout_role_v1` = `overlay`
  - 보임 「그 위에 다시 얹었습니다」
  - 보임 「이 화면을 그 저장본으로 다시 열었습니다」
  - 끝이 같음 「최신 저장본을 확인한 뒤 다시 고쳐 저장하세요.」
  - 안 보임 「화면을 다시 불러와」
- [ ] 낡은 세션의 낡기 전 편집이 「리비전 저장」 을 막으면 저장 구획에 「최신 rN 불러오기(변경 버림)」 가 선다 — 누르면 세션이 그 설비 시나리오 최신으로 옮고 편집은 버려진다(E2E #79). 버려질 칸은 「저장하기 전에 고칠 것」 줄이 이름으로 적는다. 막을 편집이 없으면 단추도 없다. — `tests/test_equipment_master_tab_scenarios.py::test_a_stale_save_refusal_in_the_tab_sits_beside_a_load_latest_button` · 확신 중
  - 보임 「버려질 칸: EQ-01 시나리오 메모」 — errors
  - 같음 「최신 r… 불러오기(변경 버림)」 (틀) — label · button
  - 같음 화면 값 `equipment_scenario_selection_v1` = `{'scenario_id': setup, 'schedule_revision_id': latest.latest_schedule_revision_id}`
  - 다름 「낡기 전 메모」
- [ ] 남이 그 시나리오에 새 리비전을 저장한 낡은 가정 세션 — 팝업은 시나리오 칸을 바꾸는 붙여넣기를 거절하고(`stale_paste_refusal`), 배치 편집이 잠긴 회차라 있던 호기 배치 칸을 바꾸는 붙여넣기도 미리보기 전에 막는다(`layout_paste_refusal`). 공통 칸만 바꾸는 붙여넣기는 미리본다. — `tests/test_equipment_master_tab_scenarios.py::test_a_stale_session_import_is_refused_and_a_locked_layout_paste_too` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
  - 보임 「일정·시나리오 메모 칸이 바뀌는 호기 1대가 있어 낡은 리비전에 넣지 않습니다」
  - 보임 「붙여넣기가 있던 호기 1대(EQ\-01)의 배치 칸을 바꿉니다」
- [ ] 역할이 찍힌 세션은 회차마다 `live_layout_role` 이 편집본 배치 편집을 본다 — 편집본 세대 열쇠 메모로 바뀐 것 없는 회차·배치에 닿지 않는 칸 고침 회차에는 편집본 전체를 다시 재지 않는다(개편 명세 8장 예산, 리뷰 rs-b1y 측정). — `tests/test_equipment_master_tab_scenarios.py::test_a_stamped_session_measures_layout_edits_once_per_buffer_generation` · 확신 중
  - 같음 화면 값 `equipment_layout_role_v1` = `official`
  - 같음 「홍길동」
- [ ] 설비 시나리오 이름 「E2E~가정~A」 — 낡은 세션 경고·비가동 「선택 행 삭제」 풍선·저장 이력 머리가 물결표를 `\~` 로 막아 취소선(「E2E<del>가정</del>A」)이 되지 않는다. 탭 맨 위 설비 시나리오 알약은 사이드바 줄 · 머리 띠와 같은 값이라 두지 않는다(2026-11-09 상단 띠 재고). — `tests/test_equipment_master_tab_scenarios.py::test_a_tilde_scenario_name_keeps_its_tildes_in_every_markdown_spot_of_the_tab` · 확신 중
  - 보임 「가 더 새롭습니다」 — help · caption
  - 보임 「의 일정 리비전」
  - 안 보임 「설비 시나리오 ·」
- [ ] 남이 공통을 저장하며 저장본 호기 이름을 바꾸면(공식 세션에서 상세 설비명 고침 → 「리비전 저장」) 이 세션의 불러온 목록·열어 둔 상세는 호기 키로 이어 새 이름 id 로 옮는다 — 행 id 가 `s:` + 저장본 설비명이라 옮기지 않으면 살아 있는 호기가 목록에서 말없이 빠지고 상세가 빈 안내로 돌아갔다(E2E eq-flows — 「불러온 호기 19대 / 전체 20대」). 가정 세션(「셋업 실무」)도 같다. — `tests/test_equipment_master_tab_scenarios.py::test_a_unit_another_user_renames_stays_loaded_and_open_under_its_new_name` · 확신 중
  - 같음 「s:EQ-01 · s:EQ-02」 차례 — id · rows
  - 같음 「s:EQ-02」 — id · unit
  - 같음 「EQ-01 · EQ-02R」 차례 — session_state
  - 같음 「s:EQ-01 · s:EQ-02R」 차례 — session_state
  - 같음 화면 값 `equipment_grid_detail_v1` = `s:EQ-02R`
  - 같음 「s:EQ-01 · s:EQ-02R」 차례 — id · rows
  - 같음 「s:EQ-02R」 — open
  - 같음 「s:EQ-02R」 — id · unit
  - 같음 「s:EQ-01」 차례 — id · rows
- [ ] 가정 설비 시나리오의 「일정 확인」 은 공식 일정 기준이다(4-1·4-10) — 그 시나리오 일정을 모두 뒤로 미뤄도 공식 일정에서 미확인인 호기가 불러오기 줄 수에 든다. — `tests/test_equipment_master_tab_scenarios.py::test_an_assumption_counts_schedule_alerts_by_the_official_schedule` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 배치 차이가 아직 없는 가정 시나리오(갓 복제 — `official_places` 빈 dict)에서도 공식 층이 다른 호기를 한 묶음으로 묶는 고침은 「저장하기 전에 고칠 것」 에 오르고 오류 수에 든다(리뷰 rs-b1y — 전에는 저장을 누른 회차에야 저장소가 거부했다). — `tests/test_equipment_master_tab_scenarios.py::test_an_assumption_group_across_official_floors_is_a_fix_first_line_without_differences` · 확신 중
  - 보임 「가정 설비 시나리오에서는 공식 층이 다른 호기를 한 묶음으로 묶지 않습니다」 — errors
  - 보임 「고쳐야 저장됩니다」
- [ ] (an assumption import grouping across official floors is refused before preview) — `tests/test_equipment_master_tab_scenarios.py::test_an_assumption_import_grouping_across_official_floors_is_refused_before_preview` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
  - 보임 「가정 설비 시나리오에서는 공식 층이 다른 호기를 한 묶음으로 묶지 않습니다」
- [ ] 가정 세션 팝업 「배치 칸도 붙여넣기」 는 기본 끔이다(Q2) — 끄면 있던 호기 배치 칸은 지금 값, 켜면 그 시나리오의 배치 차이로 들어가 역할 "overlay" 를 찍고, 저장하면 공식은 그대로다. — `tests/test_equipment_master_tab_scenarios.py::test_an_assumption_import_with_layout_cells_saves_as_that_scenarios_difference` · 확신 중
  - 보임 「배치 칸은 붙여넣지 않고 지금 값을 두었습니다」 — session_state
  - 보임 「가정 배치 1대(EQ\-01)가 바뀝니다」 — session_state
  - 같음 화면 값 `equipment_layout_role_v1` = `overlay`
- [ ] 설비 시나리오 이름 「E2E*가정*A」 — 낡은 세션 경고·배치 잠김 표지 풍선·비가동 「선택 행 삭제」 풍선이 별표를 `\*` 로 막는다. 물결표만 막아 「E2E<em>가정</em>A」 로 기울고 별표가 사라졌다(2026-10-26 E2E r5 — 이 글들은 표(JS)의 평문 잠금 글에도 가서 그리는 자리에서 막는다). — `tests/test_equipment_master_tab_scenarios.py::test_an_asterisk_scenario_name_stays_literal_in_every_markdown_spot_of_the_tab` · 확신 중
  - 보임 「가 더 새롭습니다」 — help · caption
  - 보임 「다른 배치가 저장됐습니다」 — help · caption
  - 보임 「지울 수 없습니다」 — help · button
- [ ] 지금 값 그대로인 붙여넣기·CSV(날짜 칸 포함)를 넣어도 편집본 세대가 오르지 않는다 — 저장본 사본의 날짜 칸은 `datetime64[us]`, 넣은 표는 `[ns]` 라 `DataFrame.equals` 가 「바뀜」 으로 읽어 「저장 전 변경」 0건인데 「미저장 변경」·탭 점·떠나기 확인이 남았다(E2E). 비가동 일정도 같고, 낡은 세션은 그대로인 비가동 붙여넣기를 거절하지 않는다. — `tests/test_equipment_master_tab_scenarios.py::test_an_import_that_changes_nothing_leaves_no_unsaved_edit` · 확신 중
  - 같음 「datetime64[us]」 (소스 조각) — session_state
  - 안 보임 「낡은 리비전에 넣지 않습니다」
- [ ] 「편집본에 넣기」 는 저장하지 않으므로 배치 칸을 바꾼 넣기는 그때의 역할을 찍는다 — 넣은 뒤 저장 전에 역할이 바뀌면 저장소가 대조해 막는다(설계 6-2, 리뷰 rs-b1y). 배치 칸이 아닌 넣기는 찍지 않는다. — `tests/test_equipment_master_tab_scenarios.py::test_an_import_that_moves_layout_cells_stamps_the_role` · 확신 중
  - 같음 「넣은 이력」
  - 안 보임 화면 값 `equipment_layout_role_v1`
  - 같음 화면 값 `equipment_layout_role_v1` = `official`
- [ ] 저장 뒤의 옛 누름(그린 회차 `base` 가 지금과 다름)은 쓰지도 알리지도 않는다(4-6 다). — `tests/test_equipment_master_tab_scenarios.py::test_an_old_save_click_from_before_the_last_save_is_ignored` · 확신 중
  - 같음 화면 값 `result_written` = `False`
- [ ] 칸에서 단추로 초점이 옮겨 가며 보낸 출납과 「리비전 저장」 누름이 한 회차에 오면 저장 콜백이 출납을 먼저 반영하고 저장한다 — 잣대는 편집본 세대가 아니라 그린 회차 `base` 다(11장 검토). — `tests/test_equipment_master_tab_scenarios.py::test_an_outbox_and_the_save_click_in_one_rerun_are_saved_together` · 확신 중
  - 같음 「같은 회차」
- [ ] 남이 공통을 저장해 편집본을 다시 세우면 그 전 `base` 로 보낸 출납은 반영하지 않고 토스트로 센다(개편 명세 4-10·6-4). — `tests/test_equipment_master_tab_scenarios.py::test_an_outbox_from_before_another_users_save_is_dropped_and_told` · 확신 중
  - 다름 「옛 고침」
- [ ] 호기 상세 「비가동 일정 표에서 고치기」(`goto` → `_on_goto`) — 표 고르기를 「비가동 일정」 으로, 그 표 설비명 거르기를 그 이름으로 세워 편집표에 그 호기 비가동만 선다(4-6 가). 진짜 콜백은 회차 맨 앞에서 돈다 — 대역은 그리는 자리에서 돌아 위젯 뒤 대입이 되므로 페이지 앞에서 부른다. — `tests/test_equipment_master_tab_scenarios.py::test_fix_in_the_downtime_table_filters_that_unit_and_opens_the_table` · 확신 중
  - 같음 화면 값 `equipment_master_table_v1` = `설비 마스터`
  - 같음 화면 값 `equipment_master_table_v1` = `비가동 일정`
  - 같음 화면 값 `equipment_downtime_view_filter_설비명` = `['EQ-01']`
  - 같음 「EQ-01」 차례 — value · multiselect
- [ ] 「엑셀·CSV로 한꺼번에」 거부 문구가 붙여넣은 설비명을 그대로 실어도 물결표가 취소선이 되지 않는다(`markdown_safe_tildes`) — 「없는~호기~X」·「NEW~01~」 글자 그대로. — `tests/test_equipment_master_tab_scenarios.py::test_import_refusals_keep_the_tildes_of_a_pasted_name` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 설비 마스터 탭은 저장본의 Main 설비 묶음 환산비 합을 점검해 상태 알림 `EQ-26`(확인 필요)을 낸다 — MOD-1 모듈 넷이 환산비를 비워(1 로 셈) 합 4. 자리에는 글을 두지 않고(알림창 · Alarm), 고칠 곳은 설비 마스터 탭 · 딸린 표는 그 묶음이다. 환산비를 0.25 넷으로 고친 저장본이 서면 해소다. — `tests/test_equipment_master_tab_scenarios.py::test_module_groups_whose_ratios_do_not_add_up_to_one_raise_a_check_alert` · 확신 중
  - 같음 「합이 1 이 아닌 모듈 환산비 묶음 1개 — 설비 마스터 환산비 칸」 — short
  - 보임 「MOD-1 4」 — full
  - 같음 「설비 마스터」 — tab
  - 안 보임 「환산비 묶음」
- [ ] 가정 세션에서 시나리오 칸과 공통 칸을 고친 뒤 남이 그 시나리오에 저장해 낡은 세션이 됐다 — 일정이 바뀐 저장은 저장소가 늘 거부하므로 「저장하기 전에 고칠 것」 에 그 칸 수와 되돌리는 길을 싣고 저장을 막는다(예전에는 저장을 눌러야 「다른 사용자가 먼저 …」 로 공통 칸까지 거부되고 고칠 것 표시가 없었다). 시나리오 칸을 되돌리면 공통 칸은 저장된다. — `tests/test_equipment_master_tab_scenarios.py::test_scenario_cells_edited_before_the_session_went_stale_block_the_save_with_a_way_out` · 확신 중
  - 보임 「「저장 전 변경」 에서 되돌려야」 — help · errors · caption
  - 보임 「고쳐야 저장됩니다」
  - 같음 「공통 이력」
- [ ] 남의 저장이 내 편집을 버렸다는 경고는 한 회차만 서서 바로 다음 조작에 사라졌다 — 화면을 늦게 본 사람은 편집이 사라진 까닭을 몰랐다(E2E #66). 「알림 닫기」 를 누를 때까지 남긴다. — `tests/test_equipment_master_tab_scenarios.py::test_the_discarded_edits_warning_stays_until_it_is_closed` · 확신 중
  - 안 보임 「다시 열었습니다」 — value
- [ ] 팝업의 CSV 칸도 서버 전체 상한이 아니라 칸 고유 상한(50MB)이다(옛 입력 탭 시험을 팝업으로). — `tests/test_equipment_master_tab_scenarios.py::test_the_import_dialog_csv_box_has_its_own_limit` · 확신 중
  - 같음 「또는 CSV 파일 업로드」 차례 — label · file_uploader
- [ ] 설비 마스터 붙여넣기는 설비명과 붙인 열만 바꾼다(`read_equipment_update` — 옛 입력 탭 그대로). — `tests/test_equipment_master_tab_scenarios.py::test_the_import_dialog_pastes_only_the_pasted_columns` · 확신 중
  - 같음 「김담당」 — session_state
- [ ] 미리보기의 주의는 창 안 상자가 아니라 알림창이다(2026-11-05 검수 static-37) — 미리본 회차에 한 번 뜨고 미리보기 표는 그대로 선다. — `tests/test_equipment_master_tab_scenarios.py::test_the_import_review_cautions_go_to_the_alert_popup` · 확신 중
  - 안 보임 warning — warning
  - 같음 「FL-03」 — code
  - 보임 「가정 배치 1대」 — value
  - 보임 dataframe — dataframe
- [ ] 작업 줄 오른쪽 양식은 고른 표의 것이다 — 표를 고르면 팝업이 다시 돌아 따라온다(폼 밖). — `tests/test_equipment_master_tab_scenarios.py::test_the_import_window_template_follows_the_chosen_table` · 확신 중
  - 보임 「equipment_import_template_master」 (소스 조각)
  - 보임 「equipment_import_template_downtime」 (소스 조각)
  - 안 보임 「equipment_import_template_master」 (소스 조각)
- [ ] 가정 시나리오에 배치 차이가 있는 호기 — 호기 상세 「공식 자리로 되돌리기」 가 공식 일곱 칸을 편집본에 적고(설계 13-1), 저장하면 그 시나리오의 배치 차이가 빠진다. — `tests/test_equipment_master_tab_scenarios.py::test_the_official_place_revert_from_the_detail_saves_without_a_difference` · 확신 중
  - 앞이 같음 「공식 자리로 되돌렸습니다 — 1대」
- [ ] 미리보기는 입력 칸보다 오래 사는 세션 칸이다 — 새 화면 방문(`page_visit`)·팝업 닫기 (`_close_dialog` — Esc·바깥 누름의 on_dismiss)·다시 열기 때 거둔다. 닫힌 회차에 입력 칸이 버려져 다시 열면 빈 입력에 옛 미리보기만 남았다(리뷰 rs-b1y). — `tests/test_equipment_master_tab_scenarios.py::test_the_preview_is_withdrawn_on_a_new_visit_and_when_the_dialog_closes` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_preview_v1`
- [ ] 칸 되돌리기로 배치 편집이 사라지면 찍힘이 걷힌다(`live_layout_role`). 그 되돌리기를 한 단계 되돌려 배치 편집이 돌아오면 다시 찍는다(리뷰 rs-b1y — 전에는 되돌리기를 찍지 않았다). — `tests/test_equipment_master_tab_scenarios.py::test_undo_that_brings_a_layout_edit_back_stamps_the_role_again` · 확신 중
  - 같음 화면 값 `equipment_layout_role_v1` = `official`
  - 안 보임 화면 값 `equipment_layout_role_v1`

### tests/test_equipment_pages.py

- [ ] (available equipment page opens with empty database) — `tests/test_equipment_pages.py::test_available_equipment_page_opens_with_empty_database` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 「가용설비 현황」 — value · title
  - 안 보임 「Data확보중」 — value · markdown
  - 같음 「:material/table_rows: 설비 마스터 · :material/insights: Summary · :material/dashboard: Main · :material/compare_arrows: Static 대비 일정 · :material/tune: Preference」 차례 — label · tabs
  - 같음 「equipment_settings_open_v1」 — button
  - 보임 「sidebar_process_field」 — button · sidebar
  - 보임 「볼 내용」 — label · segmented_control · main
  - 보임 「보기」 — label · selectbox · main
  - 안 보임 segmented_control — segmented_control · sidebar
  - 같음 「설비 데이터 입력」 — label · button
- [ ] 「엑셀·CSV로 한꺼번에」 팝업의 붙여넣기·미리보기·「편집본에 넣기」 는 저장하지 않고, 「저장 전 변경」 의 「리비전 저장」 이 불변 리비전에 한 번에 저장한다(개편 B1 — 첫 리비전도 한 길). — `tests/test_equipment_pages.py::test_baseline_paste_import_needs_a_preview_before_it_saves` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 「Process-X」 차례 — session_state
  - 같음 「Process-X」 차례
- [ ] 감춘 컬럼도 편집본에는 그대로 들어간다. — `tests/test_equipment_pages.py::test_hiding_a_column_keeps_its_values_in_the_saved_frame` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 「숨겨도 유지할 값」 차례 — session_state
  - 같음 「숨겨도 유지할 값」 차례
  - 같음 「숨김 컬럼 보존」 차례
  - 같음 「EQ-1」 차례
- [ ] 배포 직전부터 열려 있던 브라우저 세션에서도 첫 렌더가 죽으면 안 된다. — `tests/test_equipment_pages.py::test_page_reseeds_drafts_for_a_session_opened_before_the_baseline_table` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 보임 화면 값 `equipment_baseline_draft_v3`
- [ ] 저장본이 생기면 목록을 그리지 않는다. 첫 행동 안내와 같은 조건이다. — `tests/test_equipment_pages.py::test_the_first_data_checklist_disappears_once_a_revision_exists` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 안 보임 「설비 데이터 입력」 — label · button
  - 안 보임 「설비 마스터 탭에서 붙여넣기」 — label · button
  - 안 보임 「설정에서 보기」 — label · button
- [ ] Summary 의 안쪽 탭은 바깥 Summary 안에서 늘 부르므로 바깥이 숨어도 안쪽 고른 탭의 `open` 은 참이다 — 본문 갈래는 둘을 합친 판정(`NestedTab`)이라 ① 을 보는 회차에 Main 탐색·Static 대비 일정 구간 계산을 부르지 않는다(사양 R23). — `tests/test_equipment_pages.py::test_the_master_tab_run_skips_the_summary_work` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 화면 값 `summary_calls` = `[]`
  - 보임 「spans」 (소스 조각) — summary_calls · session_state
  - 보임 「explorer」 (소스 조각) — summary_calls · session_state
- [ ] ③ Preference — 행은 저장본의 공정, 열은 사이드바 조회기간의 달이다(설비 0032 공용 프로필). — `tests/test_equipment_pages.py::test_the_preference_tab_lists_the_saved_processes_by_the_period_months` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 「DEMO_PROC」 차례 — value · dataframe
  - 같음 「공정 · 202607 · 202608 · 202609」 차례 — columns · value · dataframe
  - 앞이 같음 「:material/history:」 — label · expander
- [ ] 설비 DB 를 읽지 못한 회차 — 페이지는 오류를 알리고 멈추고, 「가용설비 설정」 상자는 잠긴 채 같은 자리에 선다(팝업 본문의 저장소가 없다 — HOME 계산 멈춤의 「HOME 설정」 과 같은 꼴). — `tests/test_equipment_pages.py::test_the_settings_box_is_locked_in_place_when_the_equipment_db_cannot_open` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 보임 「설비 현황을 준비하지 못했습니다」
  - 보임 「설비 DB 를 읽지 못해」 — help · button
- [ ] 「가용설비 설정」 은 사이드바 상자다(2026-11-03 사용자 지시 — 설정 단추는 사이드바 상자로). — `tests/test_equipment_pages.py::test_the_settings_box_stands_in_the_sidebar_above_the_card_on_every_tab` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 같음 「가용설비 설정」
  - 손으로 봄 — 못 푼 기대 `SETTINGS_BOX_KEY`(코어 글을 풀지 못함)
  - 안 보임 「equipment_settings_open_v1」 — button · main
  - 같음 「가용설비 설정」 — label · button · sidebar
  - 보임 「공정별 Cut-off」 — help · button · sidebar
  - 같음 「Cut-off 저장」 — label · button
- [ ] 저장하지 않은 설비 편집이 있으면 ① 탭 이름 옆에 점 — 라벨 글자는 그대로(탭 위젯 id), CSS 로 찍는다(`tab_marks`). 판정은 화면 탭 줄의 점과 같다(편집본 세대가 씨앗보다 앞섬). — `tests/test_equipment_pages.py::test_unsaved_equipment_edits_put_a_dot_on_the_master_tab` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-DAT-12, UI-LAY-01
  - 손으로 봄(위 문장으로)

### tests/test_equipment_process_labels.py

- [ ] 표시명을 정한 공정이 없으면 지금과 글자까지 같다 — 선택지는 원본 공정명의 가나다순이다. — `tests/test_equipment_process_labels.py::test_without_display_names_the_page_keeps_the_original_names` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_equipment_scenario_screens.py

- [ ] 세션이 그대로여도 고르지 않은 상자는 돌아왔을 때 그 시나리오 최신을 다시 본다 — 다른 세션이 저장한 새 리비전으로. 고른 리비전은 세션이 그대로라 남는다. — `tests/test_equipment_scenario_screens.py::test_a_box_nobody_picked_takes_what_another_session_saved_on_return` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] r1 되돌리기 확인 체크를 켠 채 같은 r1 의 「여기서 새 시나리오」 를 누른다 — 그 사이 다른 사용자가 같은 r1 로 되돌려 되돌리기 단추가 빠졌다. 되돌리기를 누르지 않았으니 「그 사이 같아짐」 알림으로 회차를 끊지 않고 새 시나리오를 만든다 — 끊으면 되돌리기 뒤에 그리는 단추의 누름이 버려진다. 쳐 둔 「공식 지정 메모」 도 남는다. — `tests/test_equipment_scenario_screens.py::test_a_branch_press_after_someone_else_restored_the_same_is_not_eaten_by_the_restore_notice` · 확신 중
  - 같음 「B 공식 지정 메모」 — value · text_input
  - 보임 「B 분기 시나리오」
  - 안 보임 「되돌릴 것이 없습니다 — 아무것도」 — value
- [ ] HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 「이 공정 제약 시뮬레이션」 판정만 세션 스냅샷으로 한 번 더 낸다 — 제약 시뮬레이션은 늘 사이드바 설비 시나리오다(D6·R-14). 풍선이 그 사실을 말한다. 사이드바로 들어온 방문은 화면의 판정을 그대로 쓴다(한 번). — `tests/test_equipment_scenario_screens.py::test_a_home_visit_judges_the_constraint_link_by_the_session_snapshot` · 확신 상
  - 같음 「DEMO_Chip_Attach · DEMO_Chip_Attach」 차례
  - 보임 「사이드바 설비 시나리오 기준으로 엽니다」 — help · page
  - 같음 「DEMO_Chip_Attach」 차례
- [ ] 남이 먼저 바꾼 설비 시나리오 이름·리비전명(「E2E*가정*D」·「B*안*2」)은 거절 글에서도 별표 그대로다 — 예외 글은 물결표만 막아 「E2E<em>가정</em>D」 로 기울고 별표가 사라졌다(E2E r5). 지금 이름을 잘못 읽게 된다. — `tests/test_equipment_scenario_screens.py::test_a_name_refusal_keeps_the_asterisks_of_the_name_someone_else_wrote` · 확신 중
  - 보임 「먼저 이름을 바꿨습니다(지금: E2E\*가정\*D)」 — value · error
  - 보임 「먼저 리비전명을 바꿨습니다(지금: B\*안\*2)」 — value · error
- [ ] 남이 먼저 바꾼 설비 시나리오 이름·리비전명(「E2E~가정~D」·「B~안~2」)은 거절 글에서도 물결표 그대로다 — 저장소 예외 글이 날 이름을 담아 마크다운이 「E2E<del>가정</del>D」 로 그렸다. — `tests/test_equipment_scenario_screens.py::test_a_name_refusal_keeps_the_tildes_of_the_name_someone_else_wrote` · 확신 중
  - 보임 「먼저 이름을 바꿨습니다(지금: E2E\~가정\~D)」 — value · error
  - 보임 「먼저 리비전명을 바꿨습니다(지금: B\~안\~2)」 — value · error
- [ ] 고른 리비전은 올라와 있는 쌍이 그대로인 동안만 남는다(`REVISION_SEED_KEY` 와 같은 약속) — 세션이 새 리비전으로 가면 상자가 최신으로 돌아와 다음 동작이 옛 고름에 걸리지 않는다. — `tests/test_equipment_scenario_screens.py::test_a_picked_revision_gives_way_when_the_session_moves` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 다른 시나리오를 살펴보던 고름은 세션 시나리오가 그대로인 동안 남는다 — 세션이 자기 시나리오 안에서 새 리비전으로 간 것은 그 고름의 전제가 아니다. 세션이 다른 시나리오로 가면 시나리오 상자가 세션을 따라가고 앞 고름은 되살아나지 않는다. — `tests/test_equipment_scenario_screens.py::test_a_picked_scenario_stays_while_the_session_only_moves_within_its_own_scenario` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 확인 체크 뒤 다른 사용자가 저장하면(확인 글을 정한 그 시나리오 최신이 바뀜) 누른 회차에 체크가 풀린 새 칸이 서고 단추가 잠긴다 — 본 적 없는 차이로 되돌리지 않고 까닭을 알린다. 바뀐 글을 보고 다시 체크하면 그 글의 수대로 되돌린다. — `tests/test_equipment_scenario_screens.py::test_a_restore_confirmed_before_someone_else_saved_waits_for_a_new_confirm` · 확신 중
  - 보임 「호기 2대의 일정이 바뀌고」 — label
  - 보임 「확인 체크를 풀었습니다」
  - 보임 「호기 3대의 일정이 바뀌고」 — label
  - 안 보임 「확인 체크를 풀었습니다」
  - 보임 「r1의 일정으로 되돌려 r4를 저장했습니다(일정이 바뀐 호기 3대).」
- [ ] 리비전 상자의 기본은 올라와 있는 리비전이 아니라 그 시나리오 최신이다(Guide 「기본은 최신」) — 사이드바에서 옛 리비전을 올리고 돌아와도 그렇다. — `tests/test_equipment_scenario_screens.py::test_a_session_on_an_old_revision_still_opens_the_box_on_the_latest` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 옛 배포 리비전이 공식 일정과도 합쳐지지 않으면 설비 화면이 「준비하지 못했습니다」 로 멈추지 않고 공통만 읽어 **일정 없이** 연다(배지 「일정 없이 엶」·알림). 설비 시나리오 탭은 이어 쓰기 단추 대신 그 까닭과 백업 복원을 말하고, Space 도 열린다(편집 잠금). — `tests/test_equipment_scenario_screens.py::test_an_unmergeable_legacy_trace_opens_the_screens_without_schedules_and_says_restore` · 확신 상
  - 안 보임 「준비하지 못했습니다」 — full · alert · active · value · warning · sidebar
  - 보임 「일정 없이 열었습니다」 — full · alert · active · value · warning · sidebar
  - 보임 「옛 배포로 저장한 설비 리비전 1개」 — full · alert · active · value · warning · sidebar
  - 같음 「운영 일정」 — label
  - 보임 「일정 없이 엶」 — value · caption · sidebar
  - 같음 「운영 일정 · ● 일정 없이 엶」 차례
  - 보임 「일정 없이 열었습니다」
  - 같음 「설비 시나리오」 — tab
  - 보임 「:material/block: 이어 쓰기 막힘」
  - 안 보임 「이어 쓸 수 없습니다」
  - 보임 「이어 쓸 수 없습니다」 — help · button
  - 보임 「백업을 복원하세요」 — help · button
  - 안 보임 「준비하지 못했습니다」
- [ ] 함께 넣기를 끄고 공식에 넣은 새 호기는 가정 설비 시나리오에 일정이 없다 — 가용설비 현황이 「일정 없음 1대」 를 알리고, 공식 설비 시나리오로 돌아오면 그 알림이 없다(공식에는 일정이 있다). — `tests/test_equipment_scenario_screens.py::test_an_unscheduled_unit_is_announced_and_left_out_of_the_assumption` · 확신 상
  - 안 보임 「일정이 없는 호기」 — value
  - 보임 「일정이 없는 호기 1대」 — full
- [ ] 공식 시나리오에 발행하지 않은 더 새 리비전(r2)이 있으면 값 줄이 「공식 지정 안 함」 이고 (저장소 `_plan_publish` 와 같은 판정), 되돌린 r3 을 발행하지 않고 알림이 그 까닭과 「공식으로 발행」 을 말한다. — `tests/test_equipment_scenario_screens.py::test_restoring_the_official_scenario_over_an_unpublished_revision_says_it_did_not_publish` · 확신 중
  - 끝이 같음 「 · 공식 지정 안 함」
  - 끝이 같음 「공식 설비 시나리오라 저장과 같이 새 리비전을 공식으로 지정합니다 — 지정하지 않은 더 새 리비전이 있으면 지정하지 않습니다.」 button `equipment_scenario_manage_restore_v1` — help · button
  - 보임 「r1의 일정으로 되돌려 r3을 저장했습니다」
  - 보임 「공식 설비 시나리오에 공식으로 지정하지 않은 더 새 리비전이 있어 공식 지정은 하지 않았습니다 — 이 탭의 「공식으로 지정」 으로 냅니다.」
  - 안 보임 「지정했습니다.」
- [ ] S2 리뷰 — 공식 시나리오의 「가정이던 때」 리비전(배치 차이만 다름)을 고르면 저장소는 차이를 버리고 쓸 것이 없다고 본다. 확인 화면도 같은 판정이라 확인 체크·단추를 세우지 않고(전에는 체크·단추가 서고 누르면 아무것도 쓰지 않았다), 단추가 없어 풍선도 없으니 결론 앞 표지가 차이가 따라오지 않는다고 적는다. — `tests/test_equipment_scenario_screens.py::test_restoring_the_official_scenario_to_a_layout_only_revision_offers_nothing` · 확신 중
  - 보임 「배치 차이 호기 1행 따라오지 않음」
  - 보임 「모두 같아 되돌릴 것이 없습니다」
  - 안 보임 「공식으로 지정합니다」
- [ ] 이 세션에 저장하지 않은 설비 편집이 있으면 되돌린 뒤에도 세션을 새 리비전으로 옮기지 않는다 — 편집을 버리지 않고, 알림이 사이드바에서 최신을 불러오라고 말한다. 탭의 리비전 상자는 새 리비전으로 간다. — `tests/test_equipment_scenario_screens.py::test_restoring_with_unsaved_equipment_edits_leaves_the_session_where_it_was` · 확신 중
  - 보임 「r1의 일정으로 되돌려 r3을 저장했습니다」
  - 보임 「저장하지 않은 설비 편집이 있어 보던 리비전을 그대로 둡니다」
  - 안 보임 「이 세션을」
  - 같음 「운영 일정 · ● r2 · 최신 아님」 차례
- [ ] 「설정」 팝업의 공용 Cut-off — 가정 설비 시나리오면 읽기 전용(E3, 개편 전 `Preference` 탭). — `tests/test_equipment_scenario_screens.py::test_settings_cutoff_is_read_only_on_an_assumption_and_open_on_the_official` · 확신 상
  - 다름 「Cut-off 는 모든 설비 시나리오 공용입니다 — 공식 설비 시나리오에서 고칩니다. 지금은 가정 설비 시나리오를 보는 중이라 표를 잠갔습니다.」 — help · caption
  - 같음 「Cut-off 저장」 — label · button
  - 같음 「Cut-off 는 모든 설비 시나리오 공용입니다 — 공식 설비 시나리오에서 고칩니다. 지금은 가정 설비 시나리오를 보는 중이라 표를 잠갔습니다.」 — help · caption
  - 다름 「Cut-off 는 모든 설비 시나리오 공용입니다 — 공식 설비 시나리오에서 고칩니다. 지금은 가정 설비 시나리오를 보는 중이라 표를 잠갔습니다.」 — value
  - 다름 「Cut-off 저장」 — label · button
- [ ] 설비 화면 첫 회차부터 머리 띠 아래 줄 끝에 설비 시나리오가 선다(한 회차 늦지 않음). Space 도 같은 꼬리다(S3 — 「(고정)」 을 걷었다). — `tests/test_equipment_scenario_screens.py::test_the_header_ends_with_the_equipment_scenario_in_the_same_run` · 확신 상
  - 안 보임 「설비 시나리오 ·」
  - 보임 「설비 시나리오 · 운영 일정 · r1 · 공식 v1」
  - 안 보임 「(고정)」
- [ ] 확인 체크는 고른 리비전의 확인 글에 묶인다 — r1 에서 체크한 뒤 r2 를 고르면 r2 의 확인 글은 풀린 채 서고 단추가 잠긴다(r2 글을 보지 않고 되돌리지 않게). 새 리비전명 칸도 리비전마다 따로다(「r1 일정 복원」 이 r2 로 따라가지 않게). 리비전만 바꾼 것이라 「그 사이 바뀌었다」 알림은 없다. — `tests/test_equipment_scenario_screens.py::test_the_restore_confirm_and_fields_belong_to_the_chosen_revision` · 확신 중
  - 앞이 같음 「r2의 일정으로 되돌립니다」 — label
  - 같음 「」 — value
  - 안 보임 「확인 체크를 풀었습니다」
- [ ] 「시나리오 이름 바꾸기」 칸은 팝오버 안에서 매 회차 그려져 key 가 남는다 — 고치지 않은 칸은 남이 바꾼 이름으로 다시 서고, 고치던 칸은 그 사이 남이 바꿨으면 덮지 않고 거절해 지금 이름을 알린다(칸을 세울 때 본 이름과 대조한다). — `tests/test_equipment_scenario_screens.py::test_the_scenario_name_field_follows_a_rename_by_someone_else_and_refuses_over_it` · 확신 중
  - 같음 「운영 일정」 text_input `field` — value · text_input
  - 같음 「셋업 B」 text_input `field` — value · text_input
  - 보임 「설비 시나리오 이름을 바꾸지 않았습니다 — 다른 사용자가 먼저 이름을 바꿨습니다(지금: 셋업 C)」
  - 같음 「셋업 C」 차례
  - 같음 「셋업 C」 text_input `f'{RENAME_KEY}__g1__{OPERATIONS}'` — value · text_input
- [ ] 리비전명은 이름표다 — 저장하면 리비전 표가 바로 새 이름을 보인다. 칸을 세운 뒤 남이 먼저 바꿨으면 덮지 않고 맨 위에 지금 이름을 알리고 칸을 그 이름으로 다시 세운다. — `tests/test_equipment_scenario_screens.py::test_the_tab_names_a_revision_and_refuses_a_name_someone_changed_meanwhile` · 확신 중
  - 보임 「r1 · 셋업 전 일정 — 리비전명을 저장했습니다」
  - 같음 「셋업 전 일정」 차례
  - 같음 「셋업 전 일정」
  - 보임 「다른 사용자가 먼저 리비전명을 바꿨습니다(지금: 남이 바꿈)」
  - 같음 「남이 바꿈」
  - 같음 「남이 바꿈」 text_input `f'{REVISION_NAME_KEY}__g2__{first}'` — value · text_input
- [ ] 「여기서 새 시나리오」 는 최신이 아닌 리비전에서도 된다 — 새 시나리오 r1 은 그 리비전의 일정이고 그 뒤 공통 대장에 든 호기는 일정 없음이다(값 줄이 수를 적는다). — `tests/test_equipment_scenario_screens.py::test_the_tab_starts_a_new_scenario_from_an_old_revision` · 확신 중
  - 보임 「새 설비 시나리오 r1 · 일정 없음 1대(r1 뒤에 든 호기 1대)」
  - 보임 「「운영 일정」 r1에서 설비 시나리오 「r1 가지」 r1을 만들었습니다」

### tests/test_equipment_scenario_session.py

- [ ] 가정 설비 시나리오 세션의 팝업 「저장」 은 체크 없이 저장하고, 공식에 넣을 것이 없으면 공식 발행이 그대로다(옛 체크가 서지 않던 길과 같은 결과 — E2E #135). 새 비가동처럼 함께 넣기로 공식 설비 시나리오에 새 리비전이 생기는 저장이면 공식으로 발행한다 — 설비 마스터 탭과 같은 규칙. — `tests/test_equipment_scenario_session.py::test_a_hypothetical_popup_save_publishes_only_when_it_reaches_the_official` · 확신 상
  - 안 보임 checkbox — checkbox
- [ ] 공식을 보던 세션 — 남이 입력 비가동만 저장해 공식 번호가 올라도 그 발행 쌍으로 따라가고(기준선 저장이 막히지 않는다) 토큰이 같아 편집본이 산다. — `tests/test_equipment_scenario_session.py::test_a_manual_downtime_release_keeps_the_session_official` · 확신 중
  - 같음 화면 값 `schedule_revision_id` = `newest`
- [ ] 공식 시나리오에 발행하지 않은 더 새 리비전이 있으면 새 세션은 공식 발행 그대로 연다 — 낡음. — `tests/test_equipment_scenario_session.py::test_a_new_session_on_an_unpublished_newer_revision_opens_stale` · 확신 중
  - 같음 「official」 — space
- [ ] (a new session opens the latest official release) — `tests/test_equipment_scenario_session.py::test_a_new_session_opens_the_latest_official_release` · 확신 중
  - 같음 「운영 일정」 — name
  - 같음 「official」 — space
- [ ] r1 에만 Qual일정이 있는 호기의 Qual상태를 남이 비우면(교차 검증은 최신·공식만 지킨다) r1 을 든 세션은 다음 회차에 그 시나리오 최신으로 옮기고 한 번 알린다(검토 2-12). — `tests/test_equipment_scenario_session.py::test_a_pinned_pair_that_no_longer_merges_moves_to_the_latest_with_a_notice` · 확신 중
  - 보임 「「운영 일정」 r1」 — notice
  - 보임 「r2」 (소스 조각) — notice
  - 보임 「합칠 수 없어」 — notice
- [ ] 팝업 「저장」 의 거부 글이 담은 설비 시나리오 이름(「E2E~가정~D」)은 물결표 그대로다 — 낡기 전에 비가동 한 줄을 더한 세션의 저장은 저장소가 「다른 사용자가 먼저 「…」 r2를 저장해」 로 거부하고, 그 글을 마크다운이 「E2E<del>가정</del>D」 로 그렸다. — `tests/test_equipment_scenario_session.py::test_a_popup_save_refusal_keeps_the_tildes_of_the_scenario_name` · 확신 상
  - 보임 「다른 사용자가 먼저 「E2E\~가정\~D」 r2를 저장해」 — session_state
- [ ] 낡은 세션 팝업 「저장」 의 거절 곁에 「최신 rN 불러오기(변경 버림)」 — 누르면 세션이 그 설비 시나리오 최신으로 옮고 저장 안 한 편집은 버려지며 사이드바 줄이 불러왔다고 알린다(E2E #79 — 거절 글만 있어 사이드바 팝업 「불러오기」 로 다시 찾아가야 했다). — `tests/test_equipment_scenario_session.py::test_a_stale_popup_save_offers_loading_the_latest_beside_the_refusal` · 확신 상
  - 같음 「최신 r2 불러오기(변경 버림)」 — label · button
  - 같음 화면 값 `equipment_scenario_selection_v1` = `{'scenario_id': clone.equipment_scenario_id, 'schedule_revision_id': latest.latest_schedule_revision_id}`
  - 보임 「r2」 (소스 조각) — session_state
  - 보임 「불러왔습니다」 — session_state
- [ ] 낡은 세션의 설비 마스터 탭 — 표 data 가 시나리오 일곱 칸을 잠그고(`stale`) 새 행·저장본 호기 지우기를 막으며 맨 위에 그 알림이 선다. 비가동 일정 작은 편집표는 통째로 잠기고 「선택 행 삭제」 가 꺼진다 — 기존 보유대수는 공통이라 그대로 지운다. 칸 머리 풍선 첫 마디가 어느 쪽인지 말한다. — `tests/test_equipment_scenario_session.py::test_a_stale_session_locks_the_schedule_cells_and_row_adds_but_not_common_cells` · 확신 중
  - 안 보임 「가 더 새롭습니다」 — value · warning
  - 보임 「최신 r2를 불러온 뒤 지우세요」 (조건부)
  - 보임 「가 더 새롭습니다」 (조건부) — help · caption
  - 안 보임 「가 더 새롭습니다」 (조건부) — help · caption
  - 앞이 같음 「시나리오 — 「운영 일정」 에만 저장」 — help · name · columns
  - 앞이 같음 「공통 — 모든 설비 시나리오에 같은 값」 — help · name · columns
  - 앞이 같음 「공통 — 공식 일정 기준」 — help · name · columns
  - 보임 「최신 r2를 불러온 뒤 지우세요」 (조건부) — help · downtime
- [ ] (an own schedule save moves the selection and a common save keeps it) — `tests/test_equipment_scenario_session.py::test_an_own_schedule_save_moves_the_selection_and_a_common_save_keeps_it` · 확신 중
  - 같음 화면 값 `revisions` = `revisions`
  - 같음 화면 값 `reopened` = `[None, None, None]`
  - 보임 「「운영 일정」 r2」 (조건부) — message · session_state
  - 보임 「공식 v2」 (조건부) — message · session_state
  - 보임 「공통 대장 r2」 (조건부) — message · session_state
  - 안 보임 「「운영 일정」」 (조건부) — message · session_state
- [ ] 가정 설비 시나리오 세션의 Space 는 그 시나리오의 배치 차이를 고친다(LY4 — 1단계 「공식 발행 쌍에서만」 잠금을 걷었다). — `tests/test_equipment_scenario_session.py::test_another_scenario_is_an_assumption_and_edits_its_own_layout` · 확신 중
  - 같음 「셋업 실무」 — name
  - 같음 「overlay」 — space
- [ ] 설비 데이터를 읽지 않던 Qual 마감 계산기 탭은 필요 단축 일정 팝업으로 옮겼다(2026-10-24) — 가용설비 현황에는 줄을 빼는 탭이 없다. — `tests/test_equipment_scenario_session.py::test_every_equipment_tab_has_the_equipment_row` · 확신 상
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.equipment_scenario_tabs`(코어 글을 풀지 못함)
- [ ] 남이 내 시나리오에 일정을 저장하면 세션은 고른 리비전 그대로다(고정) — 「최신 r2 있음」. — `tests/test_equipment_scenario_session.py::test_someone_elses_save_into_my_scenario_keeps_my_pin_and_marks_it_stale` · 확신 중
  - 같음 「overlay」 — space
- [ ] (switching with unsaved edits needs the discard check and keeps the fab) — `tests/test_equipment_scenario_session.py::test_switching_with_unsaved_edits_needs_the_discard_check_and_keeps_the_fab` · 확신 중
  - 보임 「변경을 버리고 불러오기」 — refusal · session_state
  - 같음 화면 값 `accepted` = `None`
  - 같음 화면 값 `buffer_after` = `False`
  - 같음 화면 값 `fab_kept` = `True`
  - 같음 화면 값 `replaced` = `False`
  - 같음 화면 값 `now` = `('셋업 실무', 1)`
- [ ] 공식이 바뀌면 고정한 세션 줄은 그 회차에 「최신 r2 있음」 으로 바뀐다 — 줄을 페이지가 그 회차 목록으로 그리므로 한 회차 늦지 않는다. — `tests/test_equipment_scenario_session.py::test_the_badge_turns_when_someone_else_publishes_in_the_same_run` · 확신 상
  - 같음 「운영 일정 · r1」 — label
  - 보임 「:orange-badge[최신 r2 있음]」
- [ ] 설비 시나리오를 옮긴 회차의 변경 칩 「설비 가정」 — 칩은 페이지보다 먼저 서지만 옮기는 콜백이 라벨을 바로 적어 한 회차 늦지 않는다(가정으로 옮기면 그 회차에 서고, 공식으로 돌아오면 그 회차에 사라진다). — `tests/test_equipment_scenario_session.py::test_the_change_chip_follows_a_scenario_switch_in_the_same_run` · 확신 중
  - 같음 화면 값 `chips` = `[[], assumed, []]`
- [ ] (the popup loads another scenario and says so) — `tests/test_equipment_scenario_session.py::test_the_popup_loads_another_scenario_and_says_so` · 확신 상
  - 같음 화면 값 `now` = `('운영 일정', 1)`
  - 같음 화면 값 `now` = `('셋업 실무', 1)`
- [ ] 「저장」 구획의 말은 단추 풍선 한 줄이다(검수표 11/02 equip-13) — 늘 하는 일 · 작은 편집표의 적용 전 편집은 Guide 다. 걷힌 옛 폼의 「보기 적용」 을 가리키지 않는다(E2E — 칸을 고친 뒤 팝업 「저장」 을 연 꼴). — `tests/test_equipment_scenario_session.py::test_the_popup_save_note_names_the_small_editors_apply_button` · 확신 상
  - 안 보임 「편집본에 적용」 — value · caption
  - 안 보임 checkbox — checkbox
  - 안 보임 「공통 칸은 공통 대장」 — value · caption
  - 보임 「바뀐 쪽만 새 리비전이 됩니다」
  - 안 보임 「보기 적용」 — value · caption
  - 안 보임 「폼에서」 — value · caption
- [ ] 팝업 저장 뒤 결과 알림(「…「E2E~가정~D」 r2.」)은 물결표 그대로다 — 설비 마스터 탭은 같은 `save_result_message` 를 감싸 그리는데 팝업 쪽은 그대로 그려 「E2E<del>가정</del>D」 가 됐다. 2026-11-03(결정 보드 D3 (가))부터 사이드바 줄 아래가 아니라 오른쪽 아래 알림창이다 — 알림창은 평문(`textContent`)이라 이름의 물결표가 그대로 보인다. — `tests/test_equipment_scenario_session.py::test_the_popup_save_result_keeps_the_tildes_of_the_scenario_name` · 확신 상
  - 안 보임 success — success · sidebar
  - 보임 「「E2E~가정~D」 r2」 — full · alert · flash
- [ ] (the popup save writes the edit into the session scenario) — `tests/test_equipment_scenario_session.py::test_the_popup_save_writes_the_edit_into_the_session_scenario` · 확신 상
  - 보임 「공통 대장 r2」 — session_state
- [ ] (the save section stands only on the screens that build the draft) — `tests/test_equipment_scenario_session.py::test_the_save_section_stands_only_on_the_screens_that_build_the_draft` · 확신 상
  - 손으로 봄(위 문장으로)
- [ ] 고정 쌍이 합쳐지지 않아 그 시나리오 최신으로 옮긴 알림(「「…」 r1을 … 합칠 수 없어」)은 날 설비 시나리오 이름을 담는다 — 사이드바 줄과 시나리오 관리 구획 모두 사건 알림(`SB-14` — 알림창 · Alarm, 평문)으로 물결표 그대로 낸다(자리에는 그리지 않는다). — `tests/test_equipment_scenario_session.py::test_the_session_move_notice_keeps_the_tildes_of_the_scenario_name` · 확신 상
  - 안 보임 warning — warning · sidebar
  - 보임 「「운영~일정~A」 r1」 — full · alert · code
  - 보임 「「운영~일정~A」 r…」 (틀) — full
- [ ] `app.py` 는 설비 DB 를 열지 않는다(HOME 회차에 저장소 호출 0). 설비 화면도 바뀐 것 없는 회차는 목록·공통 최신·합친 본문을 캐시에서 받아 저장소를 부르지 않는다. — `tests/test_equipment_scenario_session.py::test_the_shell_never_opens_the_equipment_repository_and_a_warm_page_run_does_not_either` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_equipment_side_panel.py

- [ ] 페이지 서식은 스타일만 든 `st.html` 한 덩이라 이벤트 칸으로 간다 — 오른쪽 칸 갈래·표 고르기와 상관없이 같은 글이 같은 자리 하나에 선다(이벤트 칸 자리가 갈래마다 밀리면 그 뒤 토스트·팝업 자리가 흔들린다). — `tests/test_equipment_side_panel.py::test_the_layout_style_is_one_event_slot_with_the_same_text_in_every_branch` · 확신 중 · 파일 단위 규칙 UI-LAY-09
  - 안 보임 「/*」
  - 안 보임 「position: fixed」 (소스 조각)
- [ ] 테두리 하나의 편집기 영역(`FRAME_KEY`) 안에 key 가로 칸(접지 않음, 간격 없음)이 서고 그 안 왼쪽·오른쪽 key 칸이다 — 표 구획에 따로 테두리가 없어 오른쪽 칸이 영역 안 서브페이지로 보인다. 오른쪽 칸은 칸막이 마운트 → 「오른쪽 칸」 고르기 → 본문 칸 차례다. 고른 칸(호기 상세·새 호기· 저장 전 변경 + 저장 구획·저장 이력)은 모두 본문 칸 안이다 — 본문 칸이 높이 상한 안에서 스크롤하고 칸막이·고르기는 그 위에 남는다(명세 15-3). — `tests/test_equipment_side_panel.py::test_the_right_column_holds_the_splitter_then_the_choice_then_one_body` · 확신 중 · 파일 단위 규칙 UI-LAY-09
  - 같음 「NONE」
  - 손으로 봄 — 못 푼 기대 `emg.SIDE_CHOICE_KEY`(코어 글을 풀지 못함)
  - 보임 「test_place_equipment_grid_table」 (소스 조각)
  - 보임 「equipment_master_save_v1」 (소스 조각)
  - 손으로 봄 — 못 푼 기대 `emg.SPLITTER_KEY`(코어 글을 풀지 못함)
- [ ] 칸막이 data — 떠 있는 단추에 쓸 지금 칸 이름, 한계(CSS 와 같은 수), 줄·오른쪽 칸 key, 화면 탭 줄 선택자. 표에서 설비명을 누르거나(`open`) 첫 화면 「+ 새 호기」(`new`)로 오른쪽 칸을 연 회차에만 `reveal` 이 오른다 — 접혀 있으면 편다(누른 것이 보이게). 다시 그리기·고르기 바꿈은 올리지 않는다. — `tests/test_equipment_side_panel.py::test_the_splitter_names_the_open_panel_and_unfolds_when_the_table_opens_one` · 확신 중 · 파일 단위 규칙 UI-LAY-09
  - 같음 「호기 상세」 — label
  - 같음 「.st-key-page_tabs_strip」 (소스 조각) — cover
  - 같음 「새 호기」 — label
  - 같음 「저장 전 변경」 — label

### tests/test_manual_downtime_static_gap.py

- [ ] (an input above the month stops at zero and says so) — `tests/test_manual_downtime_static_gap.py::test_an_input_above_the_month_stops_at_zero_and_says_so` · 확신 중
  - 보임 「넣은 10대 가운데 그 달 가용만큼만 뺐습니다」 — help · markdown
- [ ] (the cross check numerator takes the input out) — `tests/test_manual_downtime_static_gap.py::test_the_cross_check_numerator_takes_the_input_out` · 확신 중
  - 안 보임 「입력 비가동 반영」 — value · caption
  - 앞이 같음 「입력 비가동 반영(1칸 · 합 1대)」 — short
  - 같음 「Preference」 — tab
  - 같음 「Die Attach」 차례 — alert
- [ ] 실제 가용설비 현황 페이지 — 설비 DB 에 넣은 입력 비가동이 Static 대비 일정 시트에 닿는다 (페이지가 `load_manual_downtime` 으로 읽어 패널에 넘긴다). 빈 설비 DB 는 샘플 fleet·샘플 기존보유를 보인다(시뮬레이션 DB 가 없어 Static 은 「—」 — 설비 일정 기준 세 줄만 본다). — `tests/test_manual_downtime_static_gap.py::test_the_real_page_takes_the_saved_input_out_of_the_static_comparison` · 확신 상
  - 안 보임 「입력 비가동 반영」
  - 보임 「입력 비가동 반영」
- [ ] 호기 필터 시트는 호기만 더한다 — 기존보유처럼 공정 단위인 입력 비가동은 들지 않는다. — `tests/test_manual_downtime_static_gap.py::test_the_unit_filter_sheet_leaves_the_input_out` · 확신 중
  - 같음 「:material/filter_alt: 호기 필터」 — value · caption
  - 보임 「기존보유 · 입력 비가동은 호기 속성이 없어 빠지고, Static · GAP 은 공정 단위 기준정보라 맞대지 않습니다(—).」 — help · caption
  - 보임 「기존보유 · 입력 비가동은」

### tests/test_manual_downtime_tab.py

- [ ] 브라우저가 보낸 칸 편집은 편집표 `on_change` 가 그 회차 첫머리에 초안에 접는다 — `app.py` 처럼 페이지보다 먼저 센 초안 칸 수가 그 회차에 벌써 1 이다(탭 점 · 변경 칩 · 새로고침 확인이 한 회차 늦지 않다). 칸을 저장본 값으로 되돌리면 같은 회차에 0 이다. — `tests/test_manual_downtime_tab.py::test_a_browser_cell_edit_is_folded_by_the_callback_before_the_page_draws` · 확신 중
  - 같음 화면 값 `count_before_page` = `1`
  - 같음 화면 값 `count_before_page` = `0`
- [ ] 둘째 누름이 첫 저장의 뒷정리를 끊으면 칸을 비울 표지가 없다 — 제 저장임을 알아본 둘째 회차가 칸을 비운다. AppTest 는 두 요청을 겹칠 수 없어 누른 화면의 위젯 값과 끊긴 회차가 남긴 본 version 을 되살려 한 번 더 보낸다. — `tests/test_manual_downtime_tab.py::test_a_double_press_that_cut_the_first_run_still_empties_the_note` · 확신 중
  - 보임 「입력 비가동대수를 저장했습니다」 — value
  - 같음 「」 — value
- [ ] 입력 비가동을 고칠 수 없는 화면 등급(개발자의 「이 등급으로 보기 → 열람」 포함)은 읽기 표만 그린다 — 초안을 버리지 않고 점 · 칩도 세지 않는다. 고칠 수 있는 등급으로 돌아오면 칸이 다시 얹히고 수도 다시 선다. — `tests/test_manual_downtime_tab.py::test_a_grade_that_cannot_edit_keeps_the_draft_without_counting_it` · 확신 중
  - 같음 화면 값 `count_before_page` = `1`
  - 같음 화면 값 `count_before_page` = `0`
- [ ] (a locked tab shows the reason and cannot save) — `tests/test_manual_downtime_tab.py::test_a_locked_tab_shows_the_reason_and_cannot_save` · 확신 중
  - 다름 「잠금」 — value
  - 같음 「잠금」 — help · caption
  - 같음 「잠금」 — help · button · label
- [ ] 편집 칸은 공정 목록 · 표시명 · 저장본을 함수 인자로 받지 않고 탭 본문이 회차마다 적은 세션 칸과 캐시로 다시 읽는다(AGENTS 9장 「구역 회차 규칙」 R3 — 구역 인자는 작은 값만). 공정이 많은 (실데이터 수십) 화면도 그대로 서고 저장된다. — `tests/test_manual_downtime_tab.py::test_a_long_process_list_reaches_the_editor_through_the_session_not_arguments` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 쓰지 않은 저장은 적은 메모를 지우지 않는다 — 까닭을 고쳐 다시 누르면 그 메모가 실린다. — `tests/test_manual_downtime_tab.py::test_a_refused_or_unchanged_save_keeps_the_typed_note` · 확신 중
  - 같음 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value
  - 같음 「그대로」 — value
  - 보임 「다른 사용자가 먼저」 — value · error
  - 같음 「거부될 메모」 — value
- [ ] 저장자·변경 메모는 선택이다 — 둘 다 비운 저장의 버전 캡션은 출처 자리를 건너뛴 `공용 버전 v1 · <저장 시각>` 이다(2026-10-27 E2E — `v1 · · 2026-…` 처럼 구분자가 겹쳤다). — `tests/test_manual_downtime_tab.py::test_a_save_without_saver_and_memo_shows_a_caption_without_doubled_separators` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 저장에 성공하면 변경 메모 칸이 빈다 — 다시 적지 않은 메모가 값만 고친 다음 저장의 기록에 실렸다. 저장자 칸은 같은 화면의 다음 저장에 이어 쓰도록 남는다. — `tests/test_manual_downtime_tab.py::test_a_saved_note_leaves_the_field_and_only_the_saver_stays_for_the_next_save` · 확신 중
  - 같음 「」 — value
  - 같음 화면 값 `equipment_manual_downtime_saved_by` = `홍길동`
- [ ] 공정이 없는 설비 시나리오로 옮겨 표가 서지 않아도(「넣을 칸이 없습니다」) 남은 초안을 버릴 「되돌리기」 가 선다 — 점 · 칩이 말하는 칸을 그 화면에서 지울 수 있다. 초안이 없으면 서지 않는다. — `tests/test_manual_downtime_tab.py::test_a_screen_without_cells_offers_to_drop_a_leftover_draft` · 확신 중
  - 같음 「넣을 칸이 없습니다.」 — value · caption
  - 같음 화면 값 `count_before_page` = `1`
  - 같음 화면 값 `count_before_page` = `0`
- [ ] 첫 저장의 둘째 누름으로 판정된 누름은 쓰지 않으니 메모도 기록에 들지 않는다 — 다른 메모면 칸에 남긴다. 같은 칸의 꼬리 누름(`save_once` 가 첫 결과를 돌려준다)과 버전 대조 거부 두 갈래다. — `tests/test_manual_downtime_tab.py::test_a_second_press_with_another_note_keeps_the_note_it_did_not_save` · 확신 중
  - 같음 「」 — value
  - 보임 「입력 비가동대수를 저장했습니다」 — value
  - 같음 「둘째 메모」 — value
- [ ] (a second session that started from the old version is refused) — `tests/test_manual_downtime_tab.py::test_a_second_session_that_started_from_the_old_version_is_refused` · 확신 중
  - 보임 「다른 사용자가 먼저」 — value · error
- [ ] 저장 뒤 새로 그린 표에서 온 같은 입력의 둘째 누름은 「바뀐 것이 없습니다」 가 아니라 성공을 다시 알린다(2026-10-27 리뷰 dblclick). 창이 지난 같은 입력은 전처럼 「바뀐 것이 없습니다」 다. — `tests/test_manual_downtime_tab.py::test_a_trailing_press_of_the_same_input_repeats_the_success` · 확신 중
  - 보임 「입력 비가동대수를 저장했습니다」 — value
  - 다름 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value
  - 같음 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value
- [ ] 남의 저장에 거부된 누름의 둘째 누름(held) 회차는 최신 저장본으로 표를 그리고, 그 표에 친 값은 다음 누름에 닿는다. — `tests/test_manual_downtime_tab.py::test_a_value_typed_after_a_held_second_press_reaches_the_next_press` · 확신 중
  - 보임 「다른 사용자가 먼저」 — value · error
  - 다름 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value · info
- [ ] 칸을 고친 직후 다른 화면으로 옮긴 회차 — 표를 그리지 않는 회차에도 그 회차 첫머리의 `on_change` 가 칸을 초안에 접어 두어 돌아오면 그 칸이 선다. — `tests/test_manual_downtime_tab.py::test_an_edit_sent_with_the_press_that_leaves_the_screen_is_kept` · 확신 중
  - 같음 화면 값 `count_before_page` = `1`
- [ ] 저장한 첫 회차가 뒷정리 전에 끊긴 제 저장(`_settle_draft` — 제 저장 짝이 있다)은 보이는 칸만 초안에서 빼고 조회기간 밖이라 보이지 않는 칸은 남긴다. 머리는 칸 수를 싣지 않아 「있음」 그대로라 앱 전체를 다시 돌지 않고, 성공 알림은 그 회차의 알림 칸이 낸다. — `tests/test_manual_downtime_tab.py::test_an_own_save_cut_short_with_hidden_cells_left_does_not_rerun_and_still_says_saved` · 확신 중
  - 보임 「입력 비가동대수를 저장했습니다 — 공정 Capa 상세 ③·⑤·필요 단축 일정·제약 시뮬레이션·Space 필요 단축 보기·Summary › Static 대비 일정이 새 값으로 계산합니다.」 — value
  - 같음 화면 값 `equipment_manual_downtime_base_version` = `1`
  - 같음 화면 값 `count_before_page` = `1`
- [ ] (an unchanged save writes nothing) — `tests/test_manual_downtime_tab.py::test_an_unchanged_save_writes_nothing` · 확신 중
  - 같음 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value
- [ ] 남의 저장이 초안을 모두 버린 회차는 머리가 「있음」 에서 「없음」 으로 바뀌어 앱 전체를 한 번 더 돈다 — 다시 돈 회차의 머리는 걷혀 있다. — `tests/test_manual_downtime_tab.py::test_another_save_dropping_every_cell_reruns_once_to_clear_the_head` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 표가 떠 있는 채 남이 저장하면 다음 회차(아무 조작)가 브라우저에 남은 칸 편집까지 버리고 최신을 그린다 — 버린 칸 수를 알림창 · Alarm 으로만 알리고, 다음 회차의 표는 새 위젯이라 옛 편집이 다시 접히지 않는다. — `tests/test_manual_downtime_tab.py::test_another_save_under_a_mounted_editor_drops_the_typed_cells_with_their_count` · 확신 중
  - 같음 화면 값 `count_before_page` = `0`
- [ ] 초안이 붙든 version 위에 남이 저장하면 다음 회차는 초안을 버리고 그 수를 알림창 · Alarm 으로만 알린 뒤(곁 상자 없음) 최신 저장본을 그린다 — 남의 칸 위에 옛 초안을 얹어 보이지 않게 덮지 않는다. — `tests/test_manual_downtime_tab.py::test_another_sessions_save_drops_the_draft_and_says_so` · 확신 중
  - 같음 화면 값 `equipment_manual_downtime_base_version` = `1`
- [ ] 남이 저장하면 다음 회차(제출 아님)는 새 key 로 그 저장본을 그린다 — 보내지 않은 편집이 남의 칸을 가린 채 본 version 만 최신으로 오르지 않는다(2026-10-27 리뷰 samecell). — `tests/test_manual_downtime_tab.py::test_another_sessions_save_redraws_the_table_from_the_new_version` · 확신 중
  - 보임 「공용 버전 v1」 — value · caption
- [ ] 조회기간을 바꿔 보이지 않게 된 칸은 초안에 남고(점이 남는다) 저장은 보이는 칸만이다 — 다시 그 달을 보면 칸이 선다. — `tests/test_manual_downtime_tab.py::test_cells_out_of_the_period_stay_in_the_draft_and_are_not_saved` · 확신 중
  - 같음 「공정 · 202607」 차례
- [ ] (edit save and the table redraws the saved values) — `tests/test_manual_downtime_tab.py::test_edit_save_and_the_table_redraws_the_saved_values` · 확신 중
  - 보임 「입력 비가동대수를 저장했습니다」 — value
- [ ] 머리 글(화면 탭 점 풍선 · 변경 칩)은 칸 수를 싣지 않는다 — 첫 칸을 고친 회차에 서고, 둘째 칸 · 하나를 되돌린 회차에는 그대로이며, 마지막 칸을 되돌린 회차에 걷힌다. 어느 편집도 앱 전체를 한 번 더 돌리지 않는다(칸마다 스크립트 한 번). — `tests/test_manual_downtime_tab.py::test_the_head_changes_only_on_the_first_edit_and_the_last_revert_without_extra_runs` · 확신 중
  - 같음 화면 값 `head_before_page` = `_HEAD_OFF`
  - 같음 화면 값 `count_before_page` = `2`
- [ ] 「열 · 생산월 … · 빈칸 = 0 · 모든 설비 시나리오 공용」 은 제목 아래 줄이 아니라 제목 풍선이고, 조회기간 밖에 저장된 칸은 있을 때만 버전 줄 표지다. 저장자 · 변경 메모 칸은 라벨 줄이 없고 칸 안 안내 글이 이름을 말한다(2026-11-09 상단 띠 재고 — 페이지 상단 문구 · 여백 최소화). — `tests/test_manual_downtime_tab.py::test_the_heading_row_carries_the_column_note_and_the_form_has_no_label_row` · 확신 중
  - 안 보임 「열 · 생산월」 — value · caption
  - 보임 「지금 열: 생산월 26.07–26.08.」 — help · caption · markdown · value
  - 보임 「열은 사이드바 조회기간의 생산월 — 공정별 Cut-off 의 W/D 월(공정 Capa 상세와 같은 달)입니다. 빈칸은 0 이고, 조회기간 밖에 저장된 칸은 그대로 둡니다. 모든 설비 시나리오가 함께 씁니다.」 — help · caption · markdown · value
  - 수 caption = `1` — value · caption
  - 보임 「 · 조회기간 밖 저장 1칸 · 」 — value · caption
- [ ] (the month columns are numbers with two decimals) — `tests/test_manual_downtime_tab.py::test_the_month_columns_are_numbers_with_two_decimals` · 확신 중
  - 같음 「26.07」 — label · columns · dataframe
  - 같음 「%.2f」 — format · type_config · columns · dataframe
- [ ] (the revert button drops the draft) — `tests/test_manual_downtime_tab.py::test_the_revert_button_drops_the_draft` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 남의 저장이 초안을 버린 회차는 앱 머리(화면 탭 점 · 변경 칩 · ③ 탭 점 — 페이지보다 먼저 센 초안 칸 수)도 그 회차에 걷는다(2026-11-19 E2E e3-D1 — 버림 경고와 빈 표가 선 회차에 점 · 「변경 1」 칩이 남고 한 번 더 움직여야 걷혔다). 버린 회차는 한 번 다시 돌아 머리를 새 수로 그리고, 버림 경고는 그 다시 돈 회차에 알림창 · Alarm 으로 한 번 선다. 다음 회차는 다시 돌지 않고 새로 내지도 않는다. — `tests/test_manual_downtime_tab.py::test_the_run_that_drops_the_draft_clears_the_dot_and_chip_count_in_the_same_run` · 확신 중
  - 같음 화면 값 `count_before_page` = `1`
  - 같음 화면 값 `count_before_page` = `0`
- [ ] 남의 저장에 거부된 누름의 둘째 누름(held)이 거부 뒤 회차를 끊었을 때 — 그 회차는 본 version 을 최신으로 적으므로 칸도 최신 key 로 그린다. 옛 key(본 값 v0)로 그리면 거부된 옛 편집이 선 채 남고, 그 위에 친 칸은 다음 누름의 최신 key 위젯에 닿지 않아 「바뀐 것이 없습니다」 로 버려졌다(2026-11-02 E2E — 둘째 누름 간격 0.13 ~ 0.23초). — `tests/test_manual_downtime_tab.py::test_the_second_press_of_a_refused_press_redraws_the_latest_so_the_next_press_saves` · 확신 중
  - 보임 「다른 사용자가 먼저」 — value · error
  - 수 error = `1` — value · error
  - 다름 「바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 버전을 만들지 않았습니다.」 — value
- [ ] 적은 칸은 세션 초안이라 다른 화면에 다녀와도(위젯 상태가 걷혀도) 표에 다시 선다 — 그대로 저장하면 그 값이 남고 초안이 빈다. 저장자 · 메모 칸도 남는다(`persist_state`). — `tests/test_manual_downtime_tab.py::test_typed_cells_survive_another_screen_and_save_from_the_draft` · 확신 중
  - 같음 「홍길동」 text_input `equipment_manual_downtime_saved_by` — value · text_input
- [ ] (typing a cell back to its saved value leaves no draft) — `tests/test_manual_downtime_tab.py::test_typing_a_cell_back_to_its_saved_value_leaves_no_draft` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_page_tabs.py

- [ ] 입력 비가동 초안이 있으면 다른 화면에서도 가용설비 현황 탭에 점이 서고 테마 단추 · 새로고침 확인 표지가 선다 — 새로고침 · 테마 전환이 확인 없이 지우지 않는다. — `tests/test_page_tabs.py::test_a_manual_downtime_draft_marks_the_theme_button_on_another_page` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「」 — leave
- [ ] 설비 편집본 세대가 세운 세대보다 앞서면(RawData 제출·Space 적용) 두 탭에 점 — FAB 대기 칸 없이 세대 길만으로도 찍는다. 세대가 같아지면(저장) 점이 걷힌다. — `tests/test_page_tabs.py::test_an_equipment_buffer_ahead_of_its_seed_marks_both_equipment_tabs` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 보임 「저장하지 않은 설비 편집」 — title
- [ ] 공정 Capa 상세의 다음 화면 단추도 옮기기 전에 상한을 본다 — 실패한 클릭의 강조 공정·탭 기억이 남으면 나중에 사이드바로 연 그 화면이 「공정 Capa 상세에서 연 공정」 강조를 단다. — `tests/test_page_tabs.py::test_detail_next_screen_buttons_write_nothing_at_the_limit` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 보임 「「필요 단축 일정」」 — session_state
  - 보임 「「가용설비 현황」」 — session_state
- [ ] (unsaved equipment edits mark both equipment tabs) — `tests/test_page_tabs.py::test_unsaved_equipment_edits_mark_both_equipment_tabs` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_sample_switch_default.py

- [ ] 운영 아님(개발 `app.py` · 사내 WebIDE · 사내 PC · 시험)은 지금처럼 켜짐으로 선다 — 처음 연 회차부터 머리 띠 「합성 샘플」 표지 · 탭 풍선 꼬리가 서고, 같은 두 화면이 켜짐이고 연결 전 자리 · 「조회할 호기 없음」 이 없다. — `tests/test_sample_switch_default.py::test_off_the_operational_server_the_sample_starts_on` · 확신 중 · 파일 단위 규칙 UI-LAY-05, UI-LAY-10, UI-NTF-05, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_schedule_confirmation_screens.py

- [ ] 편집본 기준이다 — 표에서 고친 저장 전 실적이 곧바로 그 호기를 빼고, 「엑셀·CSV로 한꺼번에」 로 편집본에 넣은 행도 그렇다. — `tests/test_schedule_confirmation_screens.py::test_the_master_tab_follows_unsaved_edits_and_the_put_rows` · 확신 중
  - 같음 「s:EQ-DONE · s:EQ-LATE」 차례 — alert
  - 같음 「s:EQ-LATE」 차례 — alert
- [ ] 불러오기 줄 「일정 확인 n대」 가 그 호기를 세고, 표 줄 설비명 풍선이 단계·갈래를 말한다(개편 명세 4-1·4-4). 저장은 막지 않는다 — 고칠 것(오류)이 없다. — `tests/test_schedule_confirmation_screens.py::test_the_master_tab_marks_each_unit_and_stage_to_check` · 확신 중
  - 같음 「s:EQ-DONE · s:EQ-LATE · s:EQ-MOVED」 차례 — alert
- [ ] (the master tab shows nothing when every stage is consistent) — `tests/test_schedule_confirmation_screens.py::test_the_master_tab_shows_nothing_when_every_stage_is_consistent` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_space_shortening_layer_page.py

- [ ] 조작 줄에는 마크만 서고 글은 알림이다 — 그 줄의 「그 화면으로」 가 Cut-off 를 고칠 화면을 연다. — `tests/test_space_shortening_layer_page.py::test_an_empty_cutoff_stops_with_the_mark_and_the_alarm_opens_the_equipment_status` · 확신 상
  - 안 보임 warning — warning
  - 같음 「필요 단축을 칠하지 못했습니다 — 공정별 Cut-off 없음」 — short
  - 보임 「Cut-off 를 먼저」 — full

### tests/test_unit_rename_shared.py

- [ ] Main 설비 이름만 바꿔도 일괄 삭제 되살리기(`LAST_REMOVED_KEY`)는 버린다 — 지운 모듈 행이 옛 묶음 이름으로 돌아와 한 설비가 둘로 갈린다. — `tests/test_unit_rename_shared.py::test_a_group_rename_alone_also_drops_the_delete_undo` · 확신 중
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`
- [ ] 비가동 일정 작은 편집표의 선택·삭제 확인 대기의 키와 목록 필터의 고른 값이 새 이름으로 옮겨 가고, 되돌리기 기억은 버린다(Main 설비 이름만 바꿔도). 필터는 그 위젯을 그리기 전에만 고칠 수 있어 다음 그리기에서 얹힌다. — `tests/test_unit_rename_shared.py::test_follow_moves_the_selection_the_pending_delete_and_the_list_filters` · 확신 중
  - 같음 화면 값 `equipment_workspace_selection_v1` = `{DOWNTIME_TARGET: frozenset({('EQ-201', '고장', '2026-08-10')}), BASELINE_TARGET: frozenset({('EQ-01', '양산')})}`
  - 같음 화면 값 `equipment_workspace_pending_delete_v1` = `(DOWNTIME_TARGET, frozenset({('EQ-201', '고장', '2026-08-10')}))`
  - 안 보임 화면 값 `equipment_workspace_last_removed_v1`

### tests/test_web_available_equipment.py

- [ ] 같은 DB · 같은 날 — 지금 화면이 표 부품(`equipment_master_grid._GRID`)에 넘기는 칸 정의 · 칸 묶음 · 잠금 · 불러오기 재료와 새 서버 편집본 응답이 같다(줄은 둘 다 아직 비었다). — `tests/test_web_available_equipment.py::test_the_master_grid_and_loader_match_what_the_screen_gives_its_grid` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_web_equipment_first_data.py

- [ ] 호기 없는 설비 DB(초기화만 · 옛 배포 흔적 한 줄)의 Summary › Main — 지금 화면(「샘플 데이터」 끈 세션)처럼 사이드바 「설비 조회 조건」 카드에 값 한 마디 + 풍선, 본문에 「등록된 호기가 없습니다.」 한 줄만이고 볼 내용 줄 · 카드 칸 · 조회 조건 패널의 공용 공정 줄이 없다(12-06 물음 1 (가)). Main 따로 창구는 결과 덩이 없이 그 회차 알림만 낸다. — `tests/test_web_equipment_first_data.py::test_an_empty_fleet_summary_is_the_page_with_the_sample_off` · 확신 중
  - 안 보임 segmented_control — segmented_control · main
  - 안 보임 「sidebar_process_field」 — button · sidebar
  - 다름 「가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다.」 — help · caption · sidebar · value
  - 같음 「등록된 호기가 없습니다.」 — items · blocks · data
  - 안 보임 「…/…」 (틀) — blocks · data

### tests/test_web_equipment_loader.py

- [ ] 남이 그 시나리오에 저장해 낡은 세션(고른 옛 리비전) — 불러오기 재료의 새 호기 잠금이 서고(첫 화면 「+ 새 호기」 가 꺼진다) 「새 호기」 칸은 「… 더 새롭습니다」 까닭으로 잠긴다(지금 `test_a_stale_session_locks_the_panel_and_the_loader_button` 과 같은 표본). — `tests/test_web_equipment_loader.py::test_a_stale_session_locks_new_rows_on_the_loader_and_the_new_unit_panel` · 확신 중
  - 보임 「더 새롭습니다」 — locked · draft_id
  - 안 보임 「EQ-09」 — names · loader · draft_id
- [ ] 가정 설비 시나리오의 「일정 확인」 은 공식 일정 기준이다(4-1·4-10) — 그 시나리오 일정을 모두 뒤로 미뤄도 공식 일정에서 미확인인 호기가 불러오기 줄 수에 든다(지금 탭과 같은 호기). — `tests/test_web_equipment_loader.py::test_an_assumption_counts_alerts_by_the_official_schedule` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 불러옴 · 목록 비움 결과 글(알림창) · 못 찾은 설비명 줄이 지금 탭과 같다 — 이미 목록에 있으면 안내, 못 찾은 설비명은 설비명 갈래에서만 남고 다음 불러오기 · 비우기가 걷는다. — `tests/test_web_equipment_loader.py::test_load_clear_and_missing_names_say_what_the_tab_says` · 확신 중
  - 같음 「bad_load」 — error · draft_id
- [ ] (nothing to check leaves the alerts empty) — `tests/test_web_equipment_loader.py::test_nothing_to_check_leaves_the_alerts_empty` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 「일정 확인 n대」 의 호기와 불러온 줄의 설비명 풍선 갈래 글이 지금 탭과 같다(개편 명세 4-1·4-4 — `test_the_master_tab_marks_each_unit_and_stage_to_check` 와 같은 표본). — `tests/test_web_equipment_loader.py::test_the_alerts_count_each_unit_and_stage_like_the_master_tab` · 확신 중
  - 같음 「s:EQ-DONE · s:EQ-LATE · s:EQ-MOVED」 차례 — loader
  - 같음 「일정 확인 — 3대를 새로 불러왔습니다」 차례

### tests/test_web_equipment_role.py

- [ ] 남이 그 가정 시나리오에 다른 배치를 저장한 낡은 쌍 — 설비 마스터 머리 아래 「배치 잠김」 표지가 서고 풍선이 지금 화면 표지 풍선과 같다(무엇이 잠기는지 + 까닭). 표의 배치 칸 잠금 까닭도 같은 글이다. — `tests/test_web_equipment_role.py::test_a_stale_assumption_with_another_layout_marks_the_master_head_like_the_page` · 확신 상
  - 같음 「locked」 — mode · layout
  - 보임 「배치 편집이 잠겨 있어」 — lock · layout
  - 보임 「r2에 다른 배치가 저장됐습니다」 — lock · layout
  - 보임 화면 값 `layout`
- [ ] 가정 세션 — 맨 위 줄 표 고르기 풍선이 배치 칸 저장 자리(공식 자리로 되돌림)를 말하고, 표로 고친 배치 칸은 편집본에 그대로 들어가며 역할 "overlay" 를 찍는다. 저장하면 그 시나리오 새 리비전의 배치 차이고 공식은 그대로다 — 지금 앱이 다시 읽어도 같다. — `tests/test_web_equipment_role.py::test_an_assumption_grid_layout_edit_stamps_overlay_and_saves_only_that_scenario` · 확신 중
  - 같음 「overlay」 — mode · layout
  - 앞이 같음 「표 — 설비 마스터」 — layout
  - 보임 「공식 자리로 되돌릴 수 있습니다」 — layout
  - 같음 「overlay」
  - 보임 「「셋업 실무」의 가정 배치를 저장했습니다(공식과 다른 호기 1대)」 — message
  - 안 보임 「Space 현황은」 — message
  - 같음 「고치는 중」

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
- [ ] (blank values are not offered and a chosen column with no value filters nothing) — `tests/test_availability_gap_unit_filter.py::test_blank_values_are_not_offered_and_a_chosen_column_with_no_value_filters_nothing` · 확신 하
  - 같음 「M-1 · M-2」 차례 — options · multiselect
- [ ] 컬럼을 빼면 그 값 선택도 풀린다. 남기면 다시 고를 때 잊은 조건이 되살아난다. — `tests/test_availability_gap_unit_filter.py::test_removing_a_column_releases_its_values` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 표지 풍선의 호기 수는 시트에 실제로 더해진 호기 수다. — `tests/test_availability_gap_unit_filter.py::test_the_caption_counts_only_the_units_inside_the_chosen_process` · 확신 하 · 규칙 UI-TXT-04
  - 앞이 같음 「공정구분: Line\-A — 호기 2개만 더합니다.」 — help · caption · value
  - 보임 「기존보유 · 입력 비가동은 호기 속성이 없어 빠지고, Static · GAP 은 공정 단위 기준정보라 맞대지 않습니다(—).」 — help · caption · value
  - 안 보임 「개만 더합니다」 — value · caption
  - 안 보임 「호기 속성이 없어」 — value · caption
  - 보임 「호기 1개만 더합니다」 — help · caption · value
- [ ] 본문 「호기 필터」 표지 풍선의 「공정구분: …」(마크다운)은 고른 값을 날로 실으면 「L~A~X」 의 가운데가 지움선이 된다(2026-10-26 E2E r5 와 같은 결함류 — Summary 걸린 조건 줄). 물결표를 막는다. — `tests/test_availability_gap_unit_filter.py::test_the_filter_caption_blocks_the_tildes_of_the_chosen_values` · 확신 하
  - 앞이 같음 「공정구분: L\~A\~X —」 — help · caption · value
- [ ] 물결표만 막으면 「L*A*X」 의 별표 짝이 기울임이 되어 「LAX」 로 보인다 — 고른 값은 이름마다 막는다(개선 거리 I11). — `tests/test_availability_gap_unit_filter.py::test_the_filter_caption_keeps_the_stars_of_the_chosen_values` · 확신 하
  - 앞이 같음 「공정구분: L\*A\*X —」 — help · caption · value
- [ ] (unit filter sums only the chosen units and blanks static and gap) — `tests/test_availability_gap_unit_filter.py::test_unit_filter_sums_only_the_chosen_units_and_blanks_static_and_gap` · 확신 하
  - 보임 「호기 필터 중에는」
  - 보임 「호기 필터」 — value · caption
  - 같음 「EQ-1」 차례 — value · dataframe
- [ ] 무엇을 볼지 고르는 전환(조회 결과·표시)은 본문, 거르는 조건(공정·호기 필터)은 카드다. — `tests/test_availability_gap_unit_filter.py::test_view_switches_stay_in_the_body_and_filters_go_to_the_card` · 확신 하
  - 안 보임 segmented_control — segmented_control · sidebar
  - 같음 「equipment_gap_process_filter_v1」 차례 — selectbox · sidebar
  - 같음 「equipment_gap_unit_filter_columns_v1」 차례 — multiselect · sidebar
- [ ] 칸 누름은 시트 프래그먼트만 돈다. 그 회차의 그림·근거 카드는 같은 선택의 앱 전체 회차와 같고, 이벤트 칸에는 늘 스타일만 든 `st.html` 셋 — 앱 전체 회차의 그 프래그먼트와 같은 자리 — 만 쓴다. — `tests/test_availability_sheet_panel.py::test_a_clicked_cell_reruns_only_the_sheet_with_the_full_run_output` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 호기 필터(조건 카드)는 앱 전체 회차다. 필터 중 시트의 칸 누름도 프래그먼트 회차이고 이벤트 칸 수가 같다. Static·GAP 칸은 「—」 이고 설비 일정 기준 칸은 걸린 호기만이다. — `tests/test_availability_sheet_panel.py::test_a_unit_filter_is_a_full_run_and_writes_the_same_event_slots` · 확신 하
  - 손으로 봄 — 못 푼 기대 `tokens.TEXT_MUTED`(코어 글을 풀지 못함)
  - 같음 「EQ-1 · EQ-3」 차례 — value · dataframe
  - 보임 「호기 필터 중에는」 — value · caption
- [ ] 같은 칸 다시 누르기 = 닫기(닫기 단추 없음). 빈 선택도 닫는다. 닫은 뒤 같은 칸은 한 번에 다시 열린다. 머리·축 밖의 점은 무시한다. 세대는 누를 때마다 오른다. — `tests/test_availability_sheet_panel.py::test_clicking_the_same_cell_again_closes_it_and_one_click_reopens_it` · 확신 하
  - 같음 화면 값 `equipment_gap_sheet_cell` = `expected`
  - 같음 화면 값 `equipment_gap_sheet_generation` = `generation`
- [ ] 시트 아래 회색 범례 한 줄을 걷었다(2026-11-20 사용자 답 — 공정 Capa 상세 「시트 범례」 와 같은 꼴, 설계 규칙 UI-TXT-01 · UI-TXT-02). 칸 표지(GAP −/+ 글자색 · 「—」 · ⚠)는 캔버스에 그대로 서고(`test_gap_cells_take_the_delta_colours_and_blank_cells_say_why`), 그 뜻은 Guide 「분류별 내역 — 9행 시트」 의 「시트 표지」 가 말한다. — `tests/test_availability_sheet_panel.py::test_no_legend_line_stands_under_the_sheet_and_the_guide_reads_the_marks` · 확신 하 · 규칙 UI-TXT-01, UI-TXT-02
  - 안 보임 「기준정보가 많음」 — body · html · value · markdown · caption
  - 안 보임 「설비 일정이 많음」 — body · html · value · markdown · caption
  - 안 보임 「맞댈 수 없는 칸」 — body · html · value · markdown · caption
  - 안 보임 「공정 Capa 상세 ① 과 같은 면」 — body · html · value · markdown · caption
  - 안 보임 「기준정보 가용 ≠ 보유 + 대여」 — body · html · value · markdown · caption
- [ ] (an empty equipment database stands the card and one mark) — `tests/test_constraint_simulation_page.py::test_an_empty_equipment_database_stands_the_card_and_one_mark` · 확신 하 · 규칙 UI-NTF-07, UI-NTF-08
  - 보임 「설비 일정 없음: 저장본 없음」
  - 앞이 같음 「제약 시뮬레이션 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」
  - 안 보임 metric — metric
- [ ] 한 누름이 FAB 대기분(설비 · Space 저장 — 관리자부터)과 비가동을 함께 쓰려 하면 첫 쓰기 전에 통째로 거절한다 — 반쪽 저장이 없다. — `tests/test_downtime_wall.py::test_an_editor_with_a_pending_fab_layout_saves_nothing` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 사이드바 「설비 데이터 저장」(팝업) — 실무자부터 서지만 비가동 밖 변경은 저장 순간 막는다. — `tests/test_downtime_wall.py::test_the_sidebar_save_of_a_schedule_edit_is_refused_for_an_editor` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 화면: 「설정」 팝업에서 Cut-off 를 저장하면 다음 회차가 그 값을 쓴다 — stat 을 고정해도. — `tests/test_equipment_current_reads.py::test_a_cutoff_saved_on_the_screen_is_what_the_next_run_counts_with` · 확신 하 · 규칙 UI-TXT-08
  - 보임 「Cut-off 를 적지 않은 공정」 — value · warning
  - 보임 「Cut-off 를 적지 않은 공정」 — full
  - 안 보임 「Cut-off 를 적지 않은 공정」 — value · warning
  - 안 보임 「모두 채워졌습니다」 — value · caption
  - 보임 「Cut-off」 — value
  - 보임 「저장했습니다」 — value
- [ ] 화면: 설비 마스터 탭에서 리비전을 저장하면 다음 회차의 편집본은 **방금 저장한 리비전**에서 선다 — stat 을 고정해도. — `tests/test_equipment_current_reads.py::test_a_master_tab_save_on_the_screen_rebuilds_the_draft_from_the_new_revision` · 확신 하
  - 같음 화면 값 `equipment_draft_revision_v4` = `repository.load_snapshot(first).token`
  - 같음 화면 값 `equipment_draft_revision_v4` = `repository.load_snapshot(second).token`
  - 보임 「고친 것이 없습니다」 — value
- [ ] 화면: Space `배치 저장`(`save_space_layout` 경로)도 같다 — stat 을 고정해도 저장 뒤 편집본과 편집기가 새 리비전에서 선다. — `tests/test_equipment_current_reads.py::test_a_space_layout_save_rebuilds_the_draft_from_the_new_revision` · 확신 하
  - 같음 화면 값 `equipment_draft_revision_v4` = `outsider.load_snapshot(second).token`
- [ ] 두 화면이 그 회차에 설비 DB 를 여는 곳은 주차별 가용대수 읽기 하나다. 위젯 하나에 다시 도는 회차가 그 읽기를 캐시에서 받아야 회차마다 DB 인스턴스를 새로 만들지 않는다. — `tests/test_equipment_current_reads.py::test_a_warm_run_of_the_page_does_not_reopen_the_equipment_database` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 화면: 표준 목표에서 가용설비를 붙여넣거나 입력을 초기화하면 다음 회차가 그 값으로 센다 — stat 을 고정해도(비우기가 빠지면 옛 가용대수로 그린다). — `tests/test_equipment_current_reads.py::test_availability_pasted_or_cleared_on_the_screen_is_what_the_next_run_counts_with` · 확신 하
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(before * 2.5)`
- [ ] Streamlit 1.63 은 선택값을 **보이는 글자**로 주고받는다. `Other` 의 표시명이 원본 `Die Attach` 와 같으면 같은 글자 둘 중 첫째로 돌아와 엉뚱한 공정으로 걸렀다(병합 전 리뷰 재현). 겹친 선택지는 「표시명 (원본)」 으로 갈라 보인다. — `tests/test_equipment_explorer.py::test_a_display_name_equal_to_another_process_name_still_picks_the_right_process` · 확신 하
  - 같음 「Die Attach · Die Attach (Other)」 차례 — options · multiselect
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Other']`
  - 보임 「공정소분류: Die Attach \(Other\)」 — value · caption
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Die Attach']`
- [ ] 브라우저는 고른 **글자**를 들고 있다가 되보낸다(일반 AppTest 는 이 결함을 못 본다). — `tests/test_equipment_explorer.py::test_a_held_process_keeps_its_value_when_its_text_changes_in_the_browser` · 확신 하
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Other']`
  - 같음 「Wire Bond (Other)」 차례
  - 보임 「공정소분류: Wire Bond \(Other\)」 — value · caption
- [ ] 고른 뒤에 겹치는 표시명이 생겨도 선택이 다른 공정으로 바뀌지 않는다. — `tests/test_equipment_explorer.py::test_a_held_selection_survives_a_colliding_display_name` · 확신 하
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Other']`
- [ ] 일정이 지났는데 실적이 비고 상태가 계획·확정인 설비는 상태 알림(`EQ-21`)이다(2026-10-16 사용자 결정 — 오늘 기준 고정, 저장본 기준). 자리 표지 줄은 없고, 설비 마스터 전체를 세어 Main 의 기준일 · 공정 고르기와 상관없이 같은 지문이다. — `tests/test_equipment_explorer.py::test_an_unconfirmed_unit_is_a_state_alert_on_the_main_tab` · 확신 하
  - 앞이 같음 「미확인 1대 (반입 1 · Qual 1) — 일정이 지났는데 실적이 빔」 — short
- [ ] (each question and representation replaces the previous result) — `tests/test_equipment_explorer.py::test_each_question_and_representation_replaces_the_previous_result` · 확신 하
  - 안 보임 dataframe — dataframe
  - 보임 「Weeknum」 — columns · value · dataframe
  - 보임 「기존보유대수」 — columns · value · dataframe
  - 수 dataframe = `4` — value · dataframe
  - 같음 「EQ-QUAL」 차례 — value · dataframe
  - 안 보임 「실행관리」 — value · markdown
  - 안 보임 「실행 관리」 — value · markdown
- [ ] (hidden main preserves the inactive view selection) — `tests/test_equipment_explorer.py::test_hidden_main_preserves_the_inactive_view_selection` · 확신 하
  - 안 보임 dataframe — dataframe
  - 같음 「그 달 전체」 selectbox `equipment_explorer_inactive_view` — value · selectbox
  - 보임 「비가동 시작」 — columns · value · dataframe
- [ ] (hidden main preserves the question date and process selection) — `tests/test_equipment_explorer.py::test_hidden_main_preserves_the_question_date_and_process_selection` · 확신 하
  - 안 보임 dataframe — dataframe
  - 같음 「비가동 호기」 segmented_control `equipment_explorer_question` — value · segmented_control
  - 같음 「Die Attach」 차례 — value · multiselect
  - 같음 화면 값 `equipment_explorer_as_of` = `date(2026, 10, 8)`
  - 같음 「EQ-QUAL」 차례 — value · dataframe
- [ ] 10월 6일 고장은 7일까지이고 Qual은 10일이다. 같은 주 안에서도 답이 달라진다. — `tests/test_equipment_explorer.py::test_inactive_units_follow_the_chosen_day_not_the_week_end` · 확신 하
  - 보임 「2026-10-06」 — value · markdown
  - 같음 「EQ-QUAL」 차례 — value · dataframe
  - 안 보임 dataframe — dataframe
- [ ] (no unconfirmed line when every open stage is still ahead) — `tests/test_equipment_explorer.py::test_no_unconfirmed_line_when_every_open_stage_is_still_ahead` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (no undated line when every new unit has dates) — `tests/test_equipment_explorer.py::test_no_undated_line_when_every_new_unit_has_dates` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용대수에서 빠지고 상태 알림(`EQ-22`)으로 알린다 — 자리 표지 줄은 없다. 호기 현황은 그대로 센다. — `tests/test_equipment_explorer.py::test_non_hbm_units_leave_the_availability_count_but_stay_in_the_unit_status` · 확신 하
  - 앞이 같음 「사용기준 HBM·EDP 밖 1대 제외」 — short
  - 보임 「사용기준이 HBM·EDP 가 아닌 호기(설비 마스터 기준)는 총대수·가용대수·비가동대수 모두에서 뺐습니다」 — full
  - 같음 「EQ-NONHBM」 차례 — alert
- [ ] 2026-10-10 사용자 결정 — 보이는 글자만 표시명이다. 선택값(세션)·거르는 값은 원본이다. — `tests/test_equipment_explorer.py::test_process_display_names_label_the_main_tab_but_values_stay_original` · 확신 하
  - 같음 「Die Attach · Other」 차례 — options · multiselect
  - 같음 「Other · 표시-DA」 차례 — options · multiselect
  - 같음 「Die Attach」 차례 — value · multiselect
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Die Attach']`
  - 보임 「공정소분류: 표시\-DA」 — value · caption
  - 안 보임 「공정소분류: Die Attach」 — value · caption
  - 보임 「표시-DA」 — plotly_chart
  - 안 보임 「Die Attach」 — plotly_chart
- [ ] EQ-QUAL 은 10월 1일 입고, 10일 Qual. 기간은 일정을 모으고 기준일은 완료·예정을 가른다. — `tests/test_equipment_explorer.py::test_stage_transitions_read_the_period_and_split_done_from_planned_by_the_day` · 확신 하
  - 같음 화면 값 `equipment_dashboard_start_date` = `date(2026, 10, 1)`
  - 같음 화면 값 `equipment_explorer_as_of` = `date(2026, 10, 6)`
  - 같음 「2건」 — label · value · metric
  - 같음 「1건」 — label · value · metric
  - 같음 「1대」 — label · value · metric
  - 같음 「완료」 — value · dataframe
  - 같음 「예정」 — value · dataframe
  - 같음 「EQ-QUAL · EQ-QUAL」 차례 — value · dataframe
  - 같음 「Qual」 차례 — value · dataframe
  - 보임 「일정상태: 예정」 — value · caption
  - 안 보임 dataframe — dataframe
  - 보임 「단계 전환 일정이 없습니다」 — value · caption
  - 안 보임 info — info
- [ ] Main 의 걸린 조건 줄(캡션 — 마크다운)은 고른 공정 이름을 날로 실어 「공정소분류: E2E~공정~X」 가 「E2E<del>공정</del>X」 로 그려졌다(2026-10-26 E2E r5). 이름의 물결표를 막는다. — `tests/test_equipment_explorer.py::test_the_filter_caption_blocks_the_tildes_of_the_chosen_process` · 확신 하
  - 같음 「:material/filter_alt: 공정소분류: E2E\~공정\~X」 차례 — value · caption
- [ ] 가용대수의 마지막 주 대수 요약은 「주차별 설비 현황」 제목 줄 오른쪽 끝 값 글이다 — 제목 위에 따로 줄을 세우지 않는다(2026-11-09 사용자 보드 T2). 두 글은 공용 버전 줄과 같은 밑줄 맞춤이고, 값 글은 한 덩이로 줄 끝에 밀려 좁으면 통째로 다음 줄로 내려간다(`"push"` — 2026-11-11 보드 D1). — `tests/test_equipment_explorer.py::test_the_last_week_summary_sits_at_the_right_end_of_the_chart_heading` · 확신 하
  - 보임 「#### 주차별 설비 현황」 — value · main
  - 앞이 같음 「…마지막 주 」 (틀) — value · main
  - 앞이 같음 「…설비 마스터 」 (틀) — value · main
  - 같음 「설비 마스터의 호기만 셉니다 — 집계형 기존 보유대수는 제외됩니다.」 — help · main
- [ ] 10월 11일에는 비가동 호기가 하나도 없지만, 10월 안에는 둘이 있었다. — `tests/test_equipment_explorer.py::test_the_month_view_catches_what_the_chosen_day_misses` · 확신 하
  - 같음 「기준일 시점」 selectbox `equipment_explorer_inactive_view` — value · selectbox
  - 안 보임 dataframe — dataframe
  - 같음 「비가동 시작 · 비가동 종료」 차례 — columns · value · dataframe
  - 같음 「기준일이 든 달 안에서 한 번이라도 보유 중이면서 가용이 아니었던 호기입니다. 구간이 바뀌는 날마다 다시 재어 합칩니다 — 상태 이름으로 고르지 않습니다.」 — help · markdown · value
  - 안 보임 「상태 이름으로 고르지」 — value · caption
  - 같음 화면 값 `equipment_explorer_as_of` = `date(2026, 10, 11)`
- [ ] 「볼 내용」 다섯 단추 줄은 한 줄(nowrap)이라 390px 창에서 「단계 전환」 이 화면 밖으로 잘렸다 (E2E) — 그 칸(`st-key-` + `QUESTION_KEY`)의 단추 줄을 접는 스타일을 함께 그린다. — `tests/test_equipment_explorer.py::test_the_question_buttons_wrap_instead_of_running_off_a_narrow_window` · 확신 하
  - 손으로 봄 — 못 푼 기대 `QUESTION_WRAP_STYLE`(코어 글을 풀지 못함)
  - 보임 「.st-key-equipment_explorer_question 」 (소스 조각)
  - 보임 「flex-wrap: wrap」 (소스 조각)
- [ ] 볼 내용 · 보기 · 표현은 라벨 줄을 걷는다 — 라벨은 접근성 이름으로 남고(2026-11-09 상단 띠 재고 · 사용자 보드 T6) 세 칸의 뜻은 줄 끝 빈 캡션의 풍선 하나가 말한다(1.63 은 라벨을 숨기면 위젯 풍선도 숨긴다). 풍선은 `표현` 이 있는 보기(프래그먼트가 줄 끝에 쓴다)에도 없는 보기에도 하나다. — `tests/test_equipment_explorer.py::test_the_question_view_and_expression_switches_have_no_label_row` · 확신 하
  - 같음 「볼 내용 · 보기 · 표현 — 무엇을(가용대수 · 호기 현황 · 비가동 호기 · Qual 일정 · 단계 전환), 어떤 꼴로(보기), 차트 · 표 가운데 무엇으로(표현 — 같은 값) 볼지 고릅니다.」 차례 — help · caption · value
- [ ] `shared_screen` 을 주면 `공정소분류` 는 조회 조건의 공용 공정 칸이다(2026-11-08 사용자 답 P1). 시뮬레이션 공정과 이름이 같을 때만 걸리고, 이름이 다르면 전체를 보인다 — 이름 줄 배지 없이 값 칸 표지가 그 공정을 실어 머리 띠 칩이 「1개 이 화면 없음」 으로 말한다(2026-11-09 보드 P1-6). 공정은 머리 띠 칩이 말하므로 걸린 조건 줄에 거듭 적지 않는다(UI-TXT-07). — `tests/test_equipment_explorer.py::test_the_shared_process_field_filters_main_and_marks_a_missing_name` · 확신 하 · 규칙 UI-TXT-07
  - 안 보임 「equipment_dashboard_small_processes」 — multiselect
  - 같음 「전체 2공정」 button `FIELD_KEY` — label · button
  - 같음 「EQ-OTHER」 차례 — value · dataframe · columns
  - 수 columns = `4` — value · dataframe · columns
  - 같음 「HB 접합」 차례 — missing · here
- [ ] 반입 · Qual 일정이 빈 신규 호기는 숫자 밑 표지 줄이 아니라 상태 알림(`EQ-20`)이다 — 자리에는 그리지 않는다(2026-11-09 상단 띠 재고, 설계 규칙 UI-TXT-04 · UI-NTF-02). 설비 마스터 전체를 세어 지문이 볼 내용 · 공정 고르기에 기대지 않고, 목록은 Alarm 줄의 표 · 고칠 자리는 설비 마스터 탭이다. — `tests/test_equipment_explorer.py::test_undated_new_unit_is_a_state_alert_not_a_line_under_the_numbers` · 확신 하 · 규칙 UI-NTF-02, UI-TXT-04
  - 앞이 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음」 — short
  - 같음 「설비 마스터」 — tab
  - 같음 「EQ-NODATE」 차례 — alert
- [ ] `Die Attach` 와 `Die Attach ` 는 같은 규칙으로 같은 표시명이 된다 — 원본 글자로 가른다. — `tests/test_equipment_explorer.py::test_whitespace_variants_of_a_mapped_process_stay_apart` · 확신 하
  - 보임 「표시-DA (Die Attach)」 — options · multiselect
  - 보임 「표시-DA (Die Attach )」 — options · multiselect
  - 같음 화면 값 `equipment_dashboard_small_processes` = `['Die Attach ']`
- [ ] 화면: 캐시를 비운 첫 회차와 캐시가 적중한 다음 회차가 같은 표·차트·지표·글을 그린다. — `tests/test_equipment_main_cache.py::test_a_warm_rerun_shows_exactly_what_a_cold_run_showed` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 화면: 같은 조건의 rerun 은 구간을 다시 만들지 않고 같은 그림이다. 필터·기간·마스터를 바꾸면 새 그림이다. — `tests/test_equipment_main_cache.py::test_the_gantt_view_redraws_for_filter_period_and_master_changes` · 확신 하
  - 보임 「EQ-NODATE」
- [ ] (a blocked add keeps the draft and says why) — `tests/test_equipment_master_tab_new_unit.py::test_a_blocked_add_keeps_the_draft_and_says_why` · 확신 하
  - 같음 「아직 추가할 수 없습니다 — 설비명 칸을 확인합니다」 — text · toast
  - 같음 「EQ-01」 — values · draft
- [ ] 설계 Q1 — 가정 설비 시나리오의 「새 호기」 칸으로 있는 묶음에 드는 모듈을 넣으면 공식 배치(공통 대장)에는 좌표 없이 그 묶음의 동·층으로 들어간다(비모듈 새 호기는 자리 없이 — 위 시험). 좌표·크기는 묶음 몫이라 칸에서 잠긴다. — `tests/test_equipment_master_tab_new_unit.py::test_a_module_added_in_an_assumption_session_takes_its_groups_floor_officially` · 확신 하
  - 보임 「설비 데이터를 저장했습니다」 — value
- [ ] 설계 Q1 — 가정 설비 시나리오에서 넣은 새 호기의 동·층은 그 시나리오의 배치 차이로만 저장되고 공식 배치(공통 대장)에는 자리 없이 들어간다. — `tests/test_equipment_master_tab_new_unit.py::test_a_new_unit_saved_in_an_assumption_session_has_no_official_place` · 확신 하
  - 보임 「설비 데이터를 저장했습니다」 — value
  - 같음 「C2 · 3F」 차례
- [ ] 두 번 누른 「호기 추가」 의 둘째 op 가 다음 회차에 따로 와도(같은 `draftSeq`, 「새 호기」 칸이 아직 서 있음) 말없이 버린다 — 「아직 추가할 수 없습니다」 토스트도, 넣은 뒤 남긴 초안(공정·동·층)을 옛 초안 전부로 같은 번호에 덮는 것도 없다(다시 열면 「이미 있는 호기」 오류가 서던 길). — `tests/test_equipment_master_tab_new_unit.py::test_a_second_add_in_a_later_run_is_dropped_and_keeps_the_kept_draft` · 확신 하
  - 앞이 같음 「EQ-09를 표 맨 위에 넣었습니다」
  - 같음 화면 값 `equipment_new_unit_draft_v1` = `kept`
  - 같음 「」 — values · draft
- [ ] (a sent draft is checked by the save rules) — `tests/test_equipment_master_tab_new_unit.py::test_a_sent_draft_is_checked_by_the_save_rules` · 확신 하
  - 같음 「이미 있는 호기입니다: eq-01(EQ-01)」 — errors
  - 같음 「eq-01」 — values · draft
- [ ] (a stale session locks the panel and the loader button) — `tests/test_equipment_master_tab_new_unit.py::test_a_stale_session_locks_the_panel_and_the_loader_button` · 확신 하
  - 보임 「더 새롭습니다」 — locked
  - 안 보임 「EQ-09」 — session_state
- [ ] 옛 판에서 함께 넣기를 끄고 넣어 저장 전 편집에 남은 호기 — 옛 고름 칸 · 옛 꼴 초안 · 옛 꼴 op(`propagate` 칸)가 그대로 있어도 칸이 그려지고 저장되며 늘 넣는다. 이름을 바꾼 뒤에도 같고, 다른 길로 든 새 호기와 섞여도 같다. — `tests/test_equipment_master_tab_new_unit.py::test_a_unit_left_off_by_the_old_choice_still_spreads_and_nothing_breaks` · 확신 하
  - 보임 「다른 설비 시나리오 1개에 호기 2대」 — value
  - 안 보임 「「새 호기」 칸에서」 — value
- [ ] 새 호기 자리(동·층·레이아웃표시)는 배치 편집이다 — 「호기 추가」 도 붙여넣기 새 행·엑셀·CSV 넣기처럼 그때의 역할을 찍는다(설계 6-2). 그래야 넣은 뒤 저장 전에 공식 설비 시나리오가 바뀌면 화면 잠금·저장소 대조가 선다(가정 세션의 자리가 공식 대장으로 새지 않게 — Q1). — `tests/test_equipment_master_tab_new_unit.py::test_adding_a_unit_stamps_the_layout_role_of_the_session` · 확신 하
  - 안 보임 화면 값 `equipment_layout_role_v1`
  - 같음 화면 값 `equipment_layout_role_v1` = `overlay`
  - 같음 화면 값 `equipment_layout_role_v1` = `official`
- [ ] (adding puts the unit on top opens its detail and keeps process and floor) — `tests/test_equipment_master_tab_new_unit.py::test_adding_puts_the_unit_on_top_opens_its_detail_and_keeps_process_and_floor` · 확신 하
  - 같음 「EQ-09」 — session_state
  - 같음 화면 값 `equipment_grid_detail_v1` = `n:EQ-09`
  - 같음 「n:EQ-09」 — id · unit
  - 같음 「new」 — tag · unit
  - 앞이 같음 「EQ-09를 표 맨 위에 넣었습니다」
- [ ] (an assumption session notes the place and has no spread warning) — `tests/test_equipment_master_tab_new_unit.py::test_an_assumption_session_notes_the_place_and_has_no_spread_warning` · 확신 하 · 규칙 UI-TXT-01
  - 안 보임 「propagateWarning」 (소스 조각)
  - 안 보임 「propagateDefault」 (소스 조각)
  - 보임 「가정 설비 시나리오」
- [ ] 가정 세션 Space 「배치 저장」 도 새 호기를 다른 설비 시나리오에 같은 일정으로 넣는다(설비 마스터 탭·사이드바 팝업과 같음 — 저장 칸 체크는 없다, 검수표 11/02 equip-13). 호기 목록은 공통 대장 하나라 공식에도 그 호기가 있고 일정도 같아 「일정 없음」 이 아니다. 공식으로 발행한다. 자리는 그 가정 시나리오의 배치에만 있다(Q1). — `tests/test_equipment_master_tab_new_unit.py::test_an_assumption_space_save_spreads_a_new_unit_to_the_official` · 확신 하
  - 보임 「EQ-09」
- [ ] 가정 설비 시나리오 세션의 탭 저장 — 「새 호기」 칸에서 넣은 호기는 공식 설비 시나리오에 새 리비전을 만들고 체크 없이 공식 vN 을 내며 결과 알림이 그것을 적는다(저장소 기본값 그대로 — 검수표 11/02 equip-13). — `tests/test_equipment_master_tab_new_unit.py::test_an_assumption_tab_save_publishes_what_it_spreads_to_the_official` · 확신 하
  - 안 보임 checkbox — checkbox
  - 보임 「설비 데이터를 저장했습니다」 — value
  - 보임 「EQ-09」
  - 보임 「공식 v… 지정」 (틀) — value
- [ ] 가정 설비 시나리오 세션에서 그 시나리오 일정만 고친 저장은 공식 설비 시나리오에 새 리비전을 만들지 않는다 — 저장해도 공식 발행은 그대로다(옛 체크가 서지 않던 길과 같은 결과, I53). 저장소 판정(`_plan_publish`)이 그렇게 가른다. — `tests/test_equipment_master_tab_new_unit.py::test_an_assumption_tab_save_that_reaches_nothing_official_publishes_nothing` · 확신 하
  - 보임 「설비 데이터를 저장했습니다」 — value
  - 안 보임 「공식 v」 — value
- [ ] (copying by name keeps what was typed and tells a miss) — `tests/test_equipment_master_tab_new_unit.py::test_copying_by_name_keeps_what_was_typed_and_tells_a_miss` · 확신 하
  - 같음 「「없는」 설비명을 찾지 못했습니다」 — text · toast
  - 같음 「EQ-30」 — values · draft
  - 같음 「2026-12-01」 — values · draft
  - 같음 「Process-A」 — values · draft
- [ ] 저장 전 새 호기는 지울 목록에 들지 않고 바로 빠진다(2026-11-05 사용자 답) — 알림창 글이 「새 호기 1대 뺌」 이고 「한 단계 되돌리기」 로 돌아온다. — `tests/test_equipment_master_tab_new_unit.py::test_deleting_an_unsaved_unit_from_its_detail_says_it_left_and_undo_brings_it_back` · 확신 하
  - 같음 「새 호기 1대 뺌」 차례
  - 안 보임 「n:EQ-09」 — session_state
- [ ] 「새 호기」 칸에서 넣은 호기는 늘 다른 설비 시나리오에 같은 일정으로 들어가고 결과 알림이 그 대수를 적는다(2026-11-05 사용자 답 — 호기별 체크를 걷었다). — `tests/test_equipment_master_tab_new_unit.py::test_every_new_unit_spreads_when_saved_and_the_result_says_how_many` · 확신 하
  - 보임 「설비 데이터를 저장했습니다」 — value
  - 보임 「다른 설비 시나리오 1개에 호기 2대」 — value
  - 안 보임 「「새 호기」 칸에서」 — value
- [ ] (make a new unit from the detail copies info and place) — `tests/test_equipment_master_tab_new_unit.py::test_make_a_new_unit_from_the_detail_copies_info_and_place` · 확신 하
  - 같음 「Process-A」 — values · draft
  - 같음 「C1 · 1F」 차례 — values · draft
  - 같음 「」 — values · draft
  - 앞이 같음 「EQ-01 의 호기 정보·위치를 가져왔습니다」
- [ ] (making a unit from a vanished detail says so with the right particle) — `tests/test_equipment_master_tab_new_unit.py::test_making_a_unit_from_a_vanished_detail_says_so_with_the_right_particle` · 확신 하
  - 같음 「그 호기를 찾지 못했습니다」 — text · toast
- [ ] (the loader offers new and the panel shows the check bar) — `tests/test_equipment_master_tab_new_unit.py::test_the_loader_offers_new_and_the_panel_shows_the_check_bar` · 확신 하
  - 같음 「new」 — panel
  - 같음 「N · N · Y」 차례 — values · draft
- [ ] 검수표 11/02 equip-13 — 저장 구획에 체크 · 경고 · 설명 줄이 없다. 지운 호기 · 함께 넣기 · 발행의 말은 Guide · 결과 알림이고 「리비전 저장」 풍선은 어디로 저장되나 한 줄이다. — `tests/test_equipment_master_tab_new_unit.py::test_the_tab_save_section_has_only_note_saver_and_buttons` · 확신 하
  - 안 보임 checkbox — checkbox
  - 안 보임 warning — warning
  - 안 보임 「공식 가용대수」
  - 안 보임 「새 리비전으로 저장됩니다」
  - 안 보임 「「새 호기」 칸에서」
  - 보임 「공통 칸은 모든 설비 시나리오에」 — help · button
  - 같음 「저장자(선택)」 text_input `equipment_workspace_save_saved_by` — label · text_input
- [ ] 낡은 세션의 Space 「배치 저장」 에 FAB 전체 배치 대기분이 있으면 FAB 는 저장하고 설비 쪽만 같은 글로 막는다 — FAB 는 설비 리비전과 무관한 별도 쓰기라 설비 저장의 거부가 막지 않는다(예전 그대로). 낡은 세션 검사를 FAB 쓰기 **앞**으로 올리면 FAB 대기분도 쓰지 않고 멈춰 이 시험이 실패한다 — 그 차례 바꿈은 사용자 확인 전이다(2026-10-26 리뷰). — `tests/test_equipment_save_preflight.py::test_a_stale_space_layout_save_still_writes_the_pending_fab_layout` · 확신 하
  - 보임 「FAB 전체 배치는 저장했지만」
  - 같음 「MINE」 차례
- [ ] (the master tab lists the stale cells and saves nothing) — `tests/test_equipment_save_preflight.py::test_the_master_tab_lists_the_stale_cells_and_saves_nothing` · 확신 하
  - 보임 「다른 사람이 저장하기 전에 고친 일정·시나리오 메모 칸 1개(호기 1대)는 저장되지 않습니다」
  - 보임 「그 칸을 되돌리면(↶) 공통 칸은 저장됩니다」
  - 보임 「고쳐야 저장됩니다」
- [ ] Space 「배치 저장」 — 배치는 빨리 감기로 저장할 수 있는 세션이라 단추가 서지만, 낡기 전에 고친 시나리오 칸이 있으면 쓰기 전에 같은 글로 멈춘다(예전에는 「다른 사용자가 먼저 … 저장해」). — `tests/test_equipment_save_preflight.py::test_the_space_layout_save_refuses_with_the_same_judgement` · 확신 하
  - 안 보임 「다른 사용자가 먼저」
  - 같음 「최신 r… 불러오기(변경 버림)」 (틀) — label · button
  - 같음 화면 값 `equipment_scenario_selection_v1` = `{'scenario_id': setup, 'schedule_revision_id': latest.latest_schedule_revision_id}`
- [ ] 기준정보 오류는 프레임이 필요 없는 보기에서도 같은 문구로 알린다. — `tests/test_equipment_scenario_demand.py::test_a_calculation_error_is_told_in_every_view_with_the_same_words` · 확신 하
  - 보임 「소요대수를 읽지 못해 확보율을 맞댈 수 없습니다.」
  - 보임 「활성 시나리오의 소요대수를 읽지 못해 필요 단축 일정을 계산하지 않았습니다. [시험] RQ_UPEH 의 UPEH 가 0 입니다 — 기준 정보에서 고치세요.」
- [ ] 오류 확인이 적중한 뒤 밀려난 소요대수를 다시 꺼내다 멈춰도 예외가 아니라 그 보기의 마크다. — `tests/test_equipment_scenario_demand.py::test_a_demand_that_stops_after_a_cached_check_is_told_not_raised` · 확신 하
  - 보임 「확보율을 맞대지 못했습니다 — [시험] 잠깐 못 읽었습니다.」
  - 보임 「활성 시나리오의 소요대수를 읽지 못해 필요 단축 일정을 계산하지 않았습니다. [시험] RQ_UPEH 의 UPEH 가 0 입니다 — 기준 정보에서 고치세요.」
- [ ] 일시 오류는 캐시에 굳지 않는다 — 같은 시나리오 키라도 다음 회차에 풀린다(두 탭 모두). — `tests/test_equipment_scenario_demand.py::test_a_passing_error_is_not_kept` · 확신 하
  - 안 보임 「[시험] 잠깐 못 읽었습니다.」
  - 보임 「[시험] 잠깐 못 읽었습니다.」
- [ ] 조회기간이 소요대수 밖이면 교차검증은 다른 계산 화면과 같은 문구로 데이터 범위를 알린다. — `tests/test_equipment_scenario_demand.py::test_a_period_outside_the_demand_tells_the_data_range_not_a_read_failure` · 확신 하
  - 안 보임 「소요대수를 읽지 못해」
- [ ] 오류 확인·달 범위·계획(또는 교차검증)이 한 회차에 함께 빗나가도 소요대수는 한 번만 푼다. — `tests/test_equipment_scenario_demand.py::test_a_rerun_where_every_cache_misses_reads_the_demand_once` · 확신 하
  - 같음 「…-gap-2」 (틀)
- [ ] content_token·기준정보 버전·조회기간 어느 것이 바뀌어도 두 탭이 새 소요대수를 쓴다. — `tests/test_equipment_scenario_demand.py::test_an_edit_or_another_revision_reads_the_new_demand` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 가용대수 비교·분류별 내역의 rerun 은 소요대수를 풀지 않는다. 교차검증은 빗나간 회차에 한 번, 필요 단축 일정은 달 범위·계획이 빗나간 회차에만 푼다 — 같은 조건의 rerun 은 0번이다. — `tests/test_equipment_scenario_demand.py::test_views_that_need_no_demand_do_not_read_it` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (a deleted saved unit keeps the mark until it comes back) — `tests/test_equipment_unsaved_mark.py::test_a_deleted_saved_unit_keeps_the_mark_until_it_comes_back` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] (a new unit added then deleted leaves no mark and undo brings it back) — `tests/test_equipment_unsaved_mark.py::test_a_new_unit_added_then_deleted_leaves_no_mark_and_undo_brings_it_back` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] 층 대기분은 편집본 표 밖이라 표만 대면 저장본과 같아 보인다 — 저장할 것이 남아 있다. — `tests/test_equipment_unsaved_mark.py::test_a_pending_floor_layout_keeps_the_mark_when_a_new_unit_goes_back_out` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] 거부된 「리비전 저장」 을 곧 한 번 더 누르면 둘째 누름이 다시 도는 회차를 거부를 그리기 전에 끊을 수 있다 — 그 누름의 결과(「고친 것이 없습니다」)가 결과 칸에 담긴다. 비켜 둔 거부는 그 칸이 아닌 곳으로 되돌려 둘째 누름의 회차가 결과와 함께 그리고 한 번 보낸다(사본 앱 두 세션 확인 — 결과 칸으로 되돌리면 곁 글 · 알림창 · Alarm 어디에도 남지 않았다). — `tests/test_equipment_unsaved_mark.py::test_a_refusal_survives_a_second_press_that_cuts_the_head_run_before_it_draws` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 수 error = `1` — value · error
  - 보임 「저장하지 않았습니다」 — code · full · alert · flash
  - 같음 「고친 것이 없습니다」 — code · full · alert · flash
- [ ] (a rename taken back after the buffer clears the mark) — `tests/test_equipment_unsaved_mark.py::test_a_rename_taken_back_after_the_buffer_clears_the_mark` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `marks` = `[False, True, False]`
- [ ] 버린 편집이 없으면 머리가 이미 맞다 — 남의 저장으로 다시 세운 회차도 한 번만 돈다. — `tests/test_equipment_unsaved_mark.py::test_a_reopen_without_lost_edits_does_not_spend_one_more_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `test_head_runs` = `runs + 1`
  - 같음 화면 값 `test_head_marks` = `([], [])`
- [ ] 「리비전 저장」 이 남의 공통 저장에 거부된 회차 — 본문이 편집을 버려 머리를 다시 그리려 한 번 더 돈다. 그 회차가 거부 글을 꺼내 보낸 뒤 다시 돌면 곁 글이 사라지므로, 거부 글은 다시 돈 회차가 한 번 그리고 한 번 보낸다. — `tests/test_equipment_unsaved_mark.py::test_a_save_refused_by_another_users_common_save_keeps_its_refusal_after_the_head_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `test_head_marks` = `([], [])`
  - 같음 화면 값 `test_head_runs` = `runs + 2`
  - 수 error = `1` — value · error
  - 안 보임 「남은 편집」 — value · error
  - 끝이 같음 「최신 저장본을 확인한 뒤 다시 고쳐 저장하세요.」 — value · error
- [ ] 버린 편집이 없으면 머리가 이미 맞다 — 세션을 옮긴 회차도 한 번만 돈다. — `tests/test_equipment_unsaved_mark.py::test_a_session_move_without_an_edit_does_not_spend_one_more_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `test_head_runs` = `runs + 1`
  - 같음 화면 값 `test_head_marks` = `([], [])`
- [ ] 새 호기만이 아니다 — 고친 칸을 되돌려 저장할 내용이 없어져도 표시가 걷힌다. — `tests/test_equipment_unsaved_mark.py::test_an_edit_taken_back_clears_the_mark` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] 끊긴 사이 낸 고침은 브라우저 출납에만 남아 새 세션에 닿는다. 저장본과 세대가 같아도 세션 표지가 달라 편집본에 들어가지 않고, 그 손실은 재시작 · 세션 만료 알림이 이미 알렸으므로 또 세지 않는다. — `tests/test_equipment_unsaved_mark.py::test_an_outbox_from_the_session_before_changes_nothing_and_says_nothing` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] (another edit keeps the mark when a new unit goes back out) — `tests/test_equipment_unsaved_mark.py::test_another_edit_keeps_the_mark_when_a_new_unit_goes_back_out` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] (another path that puts the saved values back clears the mark) — `tests/test_equipment_unsaved_mark.py::test_another_path_that_puts_the_saved_values_back_clears_the_mark` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `marks` = `[False, True, False]`
- [ ] 표시만 걷는다 — 편집본 출발점(`base`)이 그대로라 표시가 걷히기 전에 보낸 op 를 버리지 않는다. — `tests/test_equipment_unsaved_mark.py::test_clearing_the_mark_keeps_the_base_so_an_op_already_on_its_way_still_lands` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 보임 「n:EQ-09」 — id · rows
- [ ] 남의 저장으로 고정한 일정 리비전을 지금 공통 대장과 합칠 수 없게 되면 세션이 그 시나리오 최신으로 옮기며 내 편집을 버린다(`_move_after_incompatible`). 앱 머리는 그 편집을 센 채 그렸다 — 남의 저장이 편집본을 다시 세운 회차처럼 그 회차에 한 번 다시 돌아 칩 · 탭 점을 걷고, 옮겼다는 알림(`SB-14`)은 다시 돈 회차가 같은 id 로 한 번 더 보낸다. 다시 돈 회차는 되풀이되지 않는다. — `tests/test_equipment_unsaved_mark.py::test_the_head_drops_an_edit_a_session_move_threw_away_in_the_same_run` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 같음 화면 값 `test_head_marks` = `([], [])`
  - 같음 화면 값 `test_head_runs` = `runs + 2`
  - 보임 「저장하지 않은 설비 편집은 버렸습니다」 — full
  - 같음 화면 값 `test_head_runs` = `runs + 3`
- [ ] 남의 저장으로 본문이 편집본을 다시 세우며 내 편집을 버리면, 앱 머리는 이미 그 편집을 센 채 그렸다 — 다음 조작을 기다리지 않고 그 회차에 한 번 다시 돌아 칩 · 탭 점을 걷는다(UI-DAT-11). 버림 알림은 그대로 서고, 다시 돈 회차는 되풀이되지 않는다. — `tests/test_equipment_unsaved_mark.py::test_the_head_drops_an_edit_another_users_save_threw_away_in_the_same_run` · 확신 하 · 규칙 UI-DAT-11
  - 같음 화면 값 `test_head_marks` = `([], [])`
  - 같음 화면 값 `test_head_runs` = `runs + 2`
  - 같음 화면 값 `test_head_runs` = `runs + 3`
- [ ] 가정 설비 시나리오의 세션 저장본(공통 + 일정 합침)에서도 내용 대조가 맞는다. — `tests/test_equipment_unsaved_mark.py::test_the_same_holds_in_an_assumption_scenario` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] (undoing the add itself also clears the mark) — `tests/test_equipment_unsaved_mark.py::test_undoing_the_add_itself_also_clears_the_mark` · 확신 하 · 파일 단위 규칙 UI-DAT-11, UI-STA-02
  - 손으로 봄(위 문장으로)
- [ ] (a condition is a full run and the next expression run uses it) — `tests/test_explorer_expression_fragment.py::test_a_condition_is_a_full_run_and_the_next_expression_run_uses_it` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (switching the expression reruns only the result with the full run numbers) — `tests/test_explorer_expression_fragment.py::test_switching_the_expression_reruns_only_the_result_with_the_full_run_numbers` · 확신 하
  - 같음 「」
- [ ] 기간·기준일은 조건(본문 상자나 카드)이다 — 표현 프래그먼트에 들지 않는다. — `tests/test_explorer_expression_fragment.py::test_the_date_widgets_stay_outside_the_result_fragment` · 확신 하
  - 같음 「」
- [ ] 위 시험이 헛돌지 않는다 — 프래그먼트 안에 그린 칸이면 프래그먼트 id 가 잡힌다. — `tests/test_explorer_expression_fragment.py::test_the_probe_sees_a_date_field_drawn_inside_a_fragment` · 확신 하
  - 다름 「」
- [ ] 로직 분석 식 세 줄(대당 Capa · 대당 일 Capa · 일 표준 가능량)도 적힌 수로 검산되거나 「≈」 다 (`standard_target_capa.logic_formula_text` — 화면 대본으로 그린다). — `tests/test_formula_text.py::test_the_logic_analysis_lines_recompute` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-DAT-07
  - 손으로 봄(위 문장으로)
- [ ] 설비 시나리오 「공식으로 지정」 — 관리자로 그린 화면(단추가 선 옛 화면)에서 실무자로 내려 누르면 쓰는 순간의 벽이 막는다. 본문 누름이라 받는 자리는 화면 감싸기(`run_core_page`)다 — 오류 카드 없이 거절 알림 한 번, 공식 번호 그대로. — `tests/test_grade_ui_equip.py::test_a_publish_pressed_on_a_screen_drawn_before_losing_the_grade_is_refused_once` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 안 보임 error — error
- [ ] (an equipment alarm table keeps its rows but drops csv below the manager) — `tests/test_grade_ui_equip.py::test_an_equipment_alarm_table_keeps_its_rows_but_drops_csv_below_the_manager` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (off the signed in operational server the equipment screens stay as they are) — `tests/test_grade_ui_equip.py::test_off_the_signed_in_operational_server_the_equipment_screens_stay_as_they_are` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 안 보임 「grade」 (소스 조각) — locks · rows
- [ ] (space editing and floor use stand from the manager) — `tests/test_grade_ui_equip.py::test_space_editing_and_floor_use_stand_from_the_manager` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] FAB 자리의 「공식으로 바꾸기」 는 세션을 옮기는 일이라 등급과 상관없이 가정 설비 시나리오에서만 선다 — 이미 공식을 보는 열람 · 실무자에게 서지 않는다(E2E — 편집 권한이 등급으로 꺼진 것을 가정으로 읽었다). — `tests/test_grade_ui_equip.py::test_switching_to_official_stands_only_on_an_assumption_for_every_grade` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the cutoff save and csv stand from the manager) — `tests/test_grade_ui_equip.py::test_the_cutoff_save_and_csv_stand_from_the_manager` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the data menu items follow the grade) — `tests/test_grade_ui_equip.py::test_the_data_menu_items_follow_the_grade` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 안 보임 「엑셀·CSV」 (조건부)
  - 보임 「엑셀·CSV」 (조건부)
  - 보임 「비가동 일정」 (조건부) — download_button
- [ ] (the equipment scenario buttons follow the grade) — `tests/test_grade_ui_equip.py::test_the_equipment_scenario_buttons_follow_the_grade` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 보임 「이 리비전 불러오기」
- [ ] (the gap sheet download menu stands from the manager) — `tests/test_grade_ui_equip.py::test_the_gap_sheet_download_menu_stands_from_the_manager` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the manual downtime save stands from the editor) — `tests/test_grade_ui_equip.py::test_the_manual_downtime_save_stands_from_the_editor` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the master grid is locked below the save grade) — `tests/test_grade_ui_equip.py::test_the_master_grid_is_locked_below_the_save_grade` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the save section and small editors follow the grade) — `tests/test_grade_ui_equip.py::test_the_save_section_and_small_editors_follow_the_grade` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 안 보임 「선택」 (조건부) — columns
- [ ] (the sidebar save mode stands from the editor) — `tests/test_grade_ui_equip.py::test_the_sidebar_save_mode_stands_from_the_editor` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (the unit sheet csv stands from the manager) — `tests/test_grade_ui_equip.py::test_the_unit_sheet_csv_stands_from_the_manager` · 확신 하 · 파일 단위 규칙 UI-INP-07, UI-LAY-12, UI-NTF-03, UI-NTF-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (proc rename notices block the listed names) — `tests/test_markdown_name_lists.py::test_proc_rename_notices_block_the_listed_names` · 확신 하
  - 보임 「모델*별*B」 — full
- [ ] 물결표만 막으면(옛 `markdown_safe_tildes`) 「모델*별*B」 의 별표 짝이 기울임이 된다 — 이름마다 막는다(「설정」 팝업 안 경고 — 고칠 표 곁 자리 글). — `tests/test_markdown_name_lists.py::test_the_missing_cutoff_warning_blocks_the_process_names` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (the performance summary conclusion blocks the display name) — `tests/test_markdown_name_lists.py::test_the_performance_summary_conclusion_blocks_the_display_name` · 확신 하
  - 보임 「**…** · 」 (틀) — help · metric · label
  - 안 보임 「공정~가~A」 — help · metric · label
- [ ] 한쪽에만 있는 공정은 상태 알림(`EQ-06`, 평문)이다 — 이름을 막지 않고 글자 그대로 싣는다. — `tests/test_markdown_name_lists.py::test_the_unmatched_process_alert_keeps_the_raw_names_verbatim` · 확신 하
  - 보임 「공정~가~A」 — full
  - 보임 「모델*별*B」 — full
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
- [ ] (the page opens with header kpis canvas and evidence without equipment) — `tests/test_process_capa_detail_page.py::test_the_page_opens_with_header_kpis_canvas_and_evidence_without_equipment` · 확신 하 · 규칙 UI-NTF-07, UI-NTF-08, UI-TXT-07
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
- [ ] Cut-off 가 하나도 없으면 다른 화면(가용설비 현황)에서 채울 입력이 빠진 멈춤이다 — 자리에는 「데이터 Error」 마크뿐이고(상자 · 글 없음) 글은 알림이며, 그 줄의 「그 화면으로」 가 고칠 화면을 연다. — `tests/test_required_shortening_tab.py::test_a_missing_cutoff_stops_with_the_mark_and_the_alarm_opens_the_equipment_status` · 확신 하
  - 안 보임 warning — warning
  - 안 보임 info — info
  - 같음 「필요 단축 일정을 계산하지 못했습니다 — 공정별 Cut-off 없음」 — short
  - 보임 「공정별 Cut-off 를 먼저 적어야」 — full
  - 같음 「공정 · 고를 수 없음」 차례
- [ ] 일정 미정 신규 호기는 Dynamic 에도 단축 후보에도 들지 않는다 — 다른 탭과 같은 한 줄로 알린다. — `tests/test_required_shortening_tab.py::test_undated_new_units_are_announced_as_not_being_candidates` · 확신 하 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「일정 미정」 — value · caption · main
  - 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음 · 설비 마스터 일정 칸」 — short
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다. 단축 후보에도 들지 않습니다.」 — full
  - 앞이 같음 「필요 단축 일정 — 일정 미정 1대」 — full
  - 보임 「가용설비 현황 › 설비 마스터의 일정 칸」 — full
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용 · 단축 후보에서 빠진다 — 자리에는 그리지 않고, 「사용기준 HBM·EDP 밖 N대 제외」(가용설비 현황과 같은 글)는 상태 알림 짧은 글, 뺀 곳 · 후보 아님은 그 전문이다(설계 규칙 UI-TXT-01 · UI-NTF-02 · UI-TXT-07). — `tests/test_required_shortening_tab.py::test_units_outside_the_usage_basis_are_an_alert_with_the_rule_in_its_full_text` · 확신 하 · 규칙 UI-NTF-02, UI-TXT-01, UI-TXT-07
  - 안 보임 「사용기준」 — value · caption · main
  - 보임 「HBM·EDP」
  - 앞이 같음 「사용기준 HBM·EDP 밖 」 — short
  - 끝이 같음 「대 제외」 — short
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 안 보임 「tab」 (소스 조각)
- [ ] 같은 표 · 같은 기준일로 지금 탐색기가 그린 표(보이는 칸 `column_order` · 칸 글)와 제목 글이 새 서버 덩이와 같다. — `tests/test_web_equipment_main.py::test_the_table_and_heading_are_what_the_current_explorer_draws` · 확신 하
  - 손으로 봄(위 문장으로)

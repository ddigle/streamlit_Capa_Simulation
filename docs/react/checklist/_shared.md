# 화면별 점검표 — 공용 부품 · 껍데기(화면에 못 붙인 시험) (`_shared`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 항목 356 · 화면에서 찾을 것이 있는 항목 211 · 손으로 볼 항목 80 · 찾을 것 752(화면 글 · 요소 525)
- 기계용: [`_shared.json`](_shared.json)

## 가르지 못함 · tests/test_alerts.py

- [ ] `tab` 은 그 화면 안 탭 이름(「그 화면으로」 가 연다), `tables` 는 Alarm 줄에서 펼칠 표들 — 조건이 있을 때만 싣고(없음 표지에 표를 싣지 않는다) 커서 None 인 칸은 뺀다. — `tests/test_alerts.py::test_a_state_alert_carries_its_tab_and_a_table_only_while_the_condition_holds` · 파일 단위 규칙 UI-ACC-03, UI-NTF-01, UI-NTF-04, UI-NTF-06
  - 같음 「대당 Capa」 — tab · alert
  - 안 보임 「tables」 (소스 조각) — alert
- [ ] 상태 알림은 그 조건을 보는 회차마다 부르고 이벤트 칸에 늘 한 자리를 쓴다 — 조건이 없어도 `active=False` 표지다(해소를 알린다). 자리(본문)에는 아무것도 그리지 않는다(D2 (나)). — `tests/test_alerts.py::test_a_state_alert_writes_one_event_slot_whether_or_not_the_condition_holds` · 파일 단위 규칙 UI-ACC-03, UI-NTF-01, UI-NTF-04, UI-NTF-06
  - 같음 「Static Capa · static_capa」 차례 — page · href · alert
  - 같음 「check」 — level · alert
  - 같음 「빠진 수요 2건」 — short · alert
  - 앞이 같음 「DEMO 시나리오」 — scope_label · alert
  - 안 보임 warning — warning
- [ ] 사건 알림은 담기만 한다 — 이벤트 칸을 쓰지 않아 어느 갈래에서 불러도 된다. 같은 회차의 다음 표지 자리(`flush`)가 보낸다. 알릴 것이 없는 `flush` 는 빈 스타일 한 자리다. — `tests/test_alerts.py::test_an_event_is_queued_without_drawing_and_sent_by_the_next_marker` · 파일 단위 규칙 UI-ACC-03, UI-NTF-01, UI-NTF-04, UI-NTF-06
  - 같음 「<style></style>」 차례 — body · html
  - 같음 화면 값 `outbox_after_event` = `1`
  - 같음 「FL-01 · event · info · 「저장」 누름」 차례 — code · kind · level · cause · alert
  - 안 보임 화면 값 `alerts_outbox_v1`
- [ ] (an unregistered code is refused) — `tests/test_alerts.py::test_an_unregistered_code_is_refused` · 파일 단위 규칙 UI-ACC-03, UI-NTF-01, UI-NTF-04, UI-NTF-06
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_all_pages_render.py

- [ ] (page renders without exceptions) — `tests/test_all_pages_render.py::test_page_renders_without_exceptions`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_baseline_double_submit.py

- [ ] (a saved form comes back as a new popover and a refused one does not) — `tests/test_baseline_double_submit.py::test_a_saved_form_comes_back_as_a_new_popover_and_a_refused_one_does_not`
  - 보임 「같은 이름」
- [ ] 옛 화면은 그 기준선을 고른 비교 칸 값·체크한 확인 칸을 함께 보낸다 — 그래도 거른다. — `tests/test_baseline_double_submit.py::test_a_second_press_of_a_finished_delete_neither_writes_nor_notifies`
  - 보임 「기준선을 지웠습니다 — 「지울 것」」 — checkbox · selectbox · label
- [ ] (a second submit of the saved form neither saves nor overrides the notice) — `tests/test_baseline_double_submit.py::test_a_second_submit_of_the_saved_form_neither_saves_nor_overrides_the_notice`
  - 보임 「기준선을 저장했습니다 — 「첫 저장」」
  - 같음 「첫 저장」 차례

## 가르지 못함 · tests/test_edit_grid_component.py

- [ ] (an error stays in its cell and reaches the feed) — `tests/test_edit_grid_component.py::test_an_error_stays_in_its_cell_and_reaches_the_feed`
  - 보임 「85% 는 0.85」 — max · errors · texts
- [ ] (an op from an old generation is dropped and told) — `tests/test_edit_grid_component.py::test_an_op_from_an_old_generation_is_dropped_and_told`
  - 손으로 봄(위 문장으로)
- [ ] (an outbox edit lands in the draft and comes back with its ack) — `tests/test_edit_grid_component.py::test_an_outbox_edit_lands_in_the_draft_and_comes_back_with_its_ack`
  - 같음 화면 값 `demo_grid_cells__DEMO_SMALL` = `{'cells': {KEY_ONE: {'202701': 0.5}}, 'bad': {}}`
- [ ] (applying merges the draft and starts a new generation) — `tests/test_edit_grid_component.py::test_applying_merges_the_draft_and_starts_a_new_generation`
  - 안 보임 화면 값 `demo_grid_cells__DEMO_SMALL`
- [ ] 표를 바꿔도 그리드 key·자리가 같고(다시 마운트되지 않는다) 표마다 초안이 남는다. 지금 그리지 않는 표의 op 도 op 의 `table` 로 그 표 초안에 쓴다. — `tests/test_edit_grid_component.py::test_switching_tables_keeps_the_mount_and_each_tables_draft`
  - 같음 「DEMO_BIG」 — table
  - 같음 「DEMO_SMALL」 — table
- [ ] 콜백은 inbox 에 쌓기만 하고(무거운 일 없음) 반영은 본문 — 대역은 그리는 자리에서 콜백을 부르므로 그 회차의 feed 에는 아직 없고 다음 회차에 실린다. — `tests/test_edit_grid_component.py::test_the_callback_only_queues_and_the_body_applies`
  - 안 보임 화면 값 `demo_grid_inbox`
- [ ] (the feed and the grid mount in a fixed order with fixed keys) — `tests/test_edit_grid_component.py::test_the_feed_and_the_grid_mount_in_a_fixed_order_with_fixed_keys`
  - 같음 「DEMO_SMALL」 — table
  - 같음 「demo_grid」 — host
  - 같음 「적용 전 변경」 — changes · texts
  - 같음 「적용 전」 — texts
  - 같음 「<style>.st-key-demo_grid-feed{display:none}</style>」 (소스 조각)
- [ ] (undo and redo travel through the outbox) — `tests/test_edit_grid_component.py::test_undo_and_redo_travel_through_the_outbox`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_equipment_grid_group_writes.py

- [ ] 설비 마스터 탭에서 모듈 한 줄(G1-B)의 담당자를 바꾸면 형제 셋이 함께 바뀌어 고친 줄 바로 아래에 끼어 오고(그 회차 표 data 에 `inserted` 가 한 번 실린다), 알림창 한 줄이 「GRP-1 묶음 4줄 담당자 담당B」 다. 저장 전 고칠 것이 없어 「리비전 저장」 이 된다. — `tests/test_equipment_grid_group_writes.py::test_a_group_edit_in_the_master_tab_brings_its_siblings_in_and_says_one_line`
  - 같음 「s:G1-A · s:G1-C · s:G1-D」 차례 — inserted
  - 보임 「GRP-1 묶음 4줄 담당자 담당B」
- [ ] 담당자가 갈린 묶음(옛 저장본 꼴 — 저장소에 바로 넣음)은 「리비전 저장」 을 막고 「저장 전 변경」 고칠 것에 그 묶음 줄을 낸다. 묶음 한 줄에 그 줄 값을 다시 넣기만 해도 형제가 맞춰져 저장된다(2026-11-12 사용자 답 3-3 · 설계 G4). — `tests/test_equipment_grid_group_writes.py::test_a_split_group_blocks_the_save_until_one_of_its_cells_is_put_again`
  - 보임 「같은 Main 설비의 모듈 행은 담당자 칸이 같아야 합니다」

## 가르지 못함 · tests/test_equipment_master_grid.py

- [ ] (a load is filtered and trimmed) — `tests/test_equipment_master_grid.py::test_a_load_is_filtered_and_trimmed`
  - 같음 「load」
  - 같음 「s:A · n:B」 차례
  - 같음 「「A」」 — label
- [ ] (dialog clear and unknown names) — `tests/test_equipment_master_grid.py::test_dialog_clear_and_unknown_names`
  - 손으로 봄(위 문장으로)
- [ ] (each mount gets its key its data and the palette) — `tests/test_equipment_master_grid.py::test_each_mount_gets_its_key_its_data_and_the_palette`
  - 같음 「A」 차례 — names
- [ ] (side open needs no view and goto names a known table) — `tests/test_equipment_master_grid.py::test_side_open_needs_no_view_and_goto_names_a_known_table`
  - 손으로 봄(위 문장으로)
- [ ] (table triggers from an old view are dropped) — `tests/test_equipment_master_grid.py::test_table_triggers_from_an_old_view_are_dropped`
  - 손으로 봄(위 문장으로)
- [ ] (the outbox reaches its handler and is read from the mount) — `tests/test_equipment_master_grid.py::test_the_outbox_reaches_its_handler_and_is_read_from_the_mount`
  - 같음 「m-1」

## 가르지 못함 · tests/test_equipment_master_save_race.py

- [ ] Streamlit 1.63 은 저장 콜백이 DB 에 쓰는 사이 닿은 다음 조작의 회차를 다른 스레드로 세운다 — 그 회차의 받기 콜백은 아직 쓰기 전이라 저장 직후 칸을 곧 버려질 옛 편집본에 얹고 ack 를 그린다(브라우저는 그 op 를 버린다). 그 op 를 이음 표지에 남겼다가 제 저장 뒤 다시 세운 편집본에 다시 얹는다 — 저장 콜백이 끝까지 돌든 쓰기 뒤에 끊기든. 끊긴 저장이 새 일정 리비전을 썼으면 그 op 는 세션을 옮겨 다시 세운 편집본에 얹는다(옮기기 전 편집본에 얹으면 다시 세울 때 사라진다). — `tests/test_equipment_master_save_race.py::test_a_cell_landing_on_the_old_buffer_while_my_save_writes_is_taken_again`
  - 손으로 봄(위 문장으로)
- [ ] 저장 콜백이 끝까지 돈 뒤 저장 직전 `base` 로 닿은 칸 — 저장본 위에 얹는다(새 호기 id 는 저장 뒤 id 로). 저장에 든 넣기 · 붙여넣기가 같은 출납으로 다시 와도 두 번 들지 않는다. — `tests/test_equipment_master_save_race.py::test_a_cell_typed_right_after_my_save_lands_on_the_saved_buffer`
  - 같음 「NEW-01」
  - 같음 「저장 직후 새 호기」
  - 같음 「저장 직후 값」
  - 같음 「붙인 값」
- [ ] 저장 콜백이 DB 쓰기 뒤에 끊기고(fastReruns) 다음 회차의 받기 콜백에 저장 직후 칸이 닿는다 — 이미 저장한 옛 편집본에 얹지 않고 다시 세운 편집본으로 미뤄 얹는다. 그 회차가 제 저장 알림 창(1초)을 넘겨 와도(`busy-server`) 남의 저장으로 읽지 않는다. 새 호기를 넣은 저장은 새 일정 리비전을 써 다음 회차에 세션을 옮기며 한 번 더 다시 세운다 — 그 사이에도 미뤄 두었다가 마지막 편집본에 얹는다(이어 받은 옛 출발점 둘). — `tests/test_equipment_master_save_race.py::test_a_cell_typed_while_my_save_was_cut_waits_and_lands_after_the_rebuild`
  - 같음 「저장 직후 값」
  - 같음 「저장 직후 새 호기」
  - 같음 「붙인 값」
- [ ] 「모두 버리기」 로 다시 세운 편집본에는 그 전 `base` 의 칸을 얹지 않는다 — 버린 것으로 세고 남의 저장 탓으로 적지 않는다. 앞 「리비전 저장」 의 이음 표지도 걷힌다. — `tests/test_equipment_master_save_race.py::test_an_edit_sent_before_discard_all_is_not_brought_back`
  - 보임 화면 값 `equipment_grid_own_save_carry_v1`
  - 안 보임 화면 값 `equipment_grid_own_save_carry_v1`
  - 다름 「버리기 직전 값」
- [ ] 첫 「리비전 저장」 이 쓰는 사이 친 칸이 옛 편집본에 얹힌다. 화면에 저장 결과가 없고 「저장 전 변경」 이 그대로라 한 번 더 누른다 — 첫 콜백이 쓰기 뒤 끊긴 뒤(`after-cut` — 알림 창 안이면 `save_once` 가 첫 결과를 돌려주고, 창을 지난 `after-cut-late` 는 저장소가 거부한 것을 제 저장 짝으로 알아본다)든 아직 쓰는 중(`while-writing` — 둘째 누름의 회차가 다른 스레드로 선다)이든. 둘째 누름은 새로 쓰지 않고 첫 저장을 잇는다. 그 누름이 이음 표지를 새로 적으면 쓰는 사이 친 칸의 seq 가 「저장에 든 것」 으로 들어가 다시 세운 편집본에 얹히지 않았다. — `tests/test_equipment_master_save_race.py::test_pressing_save_again_keeps_the_cell_typed_while_my_save_wrote`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_equipment_master_tab_memo.py

- [ ] (unchanged reruns skip the fixed costs and edits redo them once) — `tests/test_equipment_master_tab_memo.py::test_unchanged_reruns_skip_the_fixed_costs_and_edits_redo_them_once`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_equipment_partial_paste.py

- [ ] 저장본 위에 「설비명 + 설비이력」만 붙여넣고 저장하면, 새 리비전의 나머지 열은 저장본과 같다 — 이 기능의 합격선이다. — `tests/test_equipment_partial_paste.py::test_a_partial_paste_is_previewed_and_saved_leaving_the_other_columns_alone`
  - 같음 「설비이력 · 설비이력」 차례 — session_state
  - 보임 「붙여넣은 열 1개(설비이력)만 바꿉니다」 — value
  - 같음 「10월 점검 · 셋업 완료」 차례

## 가르지 못함 · tests/test_equipment_save_double_press.py

- [ ] (a double click on the revision save reports its own save) — `tests/test_equipment_save_double_press.py::test_a_double_click_on_the_revision_save_reports_its_own_save` · 파일 단위 규칙 UI-STA-05
  - 같음 「더블클릭」 차례
  - 보임 「설비 데이터를 저장했습니다」
  - 같음 「더블클릭」 차례 — session_state
- [ ] (a double click on the space layout save reports its own save) — `tests/test_equipment_save_double_press.py::test_a_double_click_on_the_space_layout_save_reports_its_own_save` · 파일 단위 규칙 UI-STA-05
  - 보임 「설비 데이터를 저장했습니다」
- [ ] FAB 대기분만 저장한 첫 누름이 대기분을 비운 뒤 닿은 둘째 누름은 「바뀐 내용이 없어 …」 로 첫 성공 알림을 덮었다(2026-10-27 E2E). 창(`TRAILING_PRESS_SECONDS`) 안이면 첫 성공을 다시 낸다 — 설비 마스터 탭·사이드바 팝업 저장도 같은 함수를 지난다. — `tests/test_equipment_save_double_press.py::test_a_fab_save_pressed_again_after_it_finished_repeats_its_success` · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `first` = `FAB_SAVED_MESSAGE`
  - 같음 화면 값 `second` = `FAB_SAVED_MESSAGE`
  - 같음 「B」 차례
- [ ] FAB 전체 배치도 같은 꼴이다 — 첫 콜백이 쓴 뒤 대기분을 비우기 전에 끊기면 둘째 누름이 옛 본 저장값으로 다시 써 「다른 사용자가 먼저」 로 거부되었다. 같은 대기분은 다시 쓰지 않는다. — `tests/test_equipment_save_double_press.py::test_a_second_press_of_the_same_fab_pending_does_not_report_a_conflict` · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `first` = `True`
  - 같음 화면 값 `second` = `True`
  - 같음 화면 값 `pending_left` = `False`
  - 같음 「B」 차례
- [ ] 첫 콜백이 저장·뒷정리를 마친 뒤 옛 화면의 「배치 저장」 이 한 번 더 닿아도 다시 저장하지 않고 성공 알림만 남는다 — 그린 회차의 저장 세대(변경 메모 칸 번호)가 지금과 다르면 옛 화면의 누름이다 (AGENTS 9장 쓰기 단추 세대). — `tests/test_equipment_save_double_press.py::test_a_space_layout_save_pressed_again_from_the_old_screen_keeps_its_success` · 파일 단위 규칙 UI-STA-05
  - 보임 「설비 데이터를 저장했습니다」

## 가르지 못함 · tests/test_equipment_shared_drafts.py

- [ ] (a layout staged before the first seeding survives) — `tests/test_equipment_shared_drafts.py::test_a_layout_staged_before_the_first_seeding_survives`
  - 같음 화면 값 `pending` = `{('C1', '1F'): (130.0, 60.0)}`
- [ ] (a space save without master changes makes no revision) — `tests/test_equipment_shared_drafts.py::test_a_space_save_without_master_changes_makes_no_revision`
  - 보임 「새 리비전 없이」 — message · session_state
- [ ] (an edit made in space first survives when rawdata seeds later) — `tests/test_equipment_shared_drafts.py::test_an_edit_made_in_space_first_survives_when_rawdata_seeds_later`
  - 같음 화면 값 `generation_bumped` = `True`
  - 같음 화면 값 `applied_view_dropped` = `True`
  - 같음 화면 값 `x` = `55.0`
- [ ] 함께 넣기를 끄고 「운영 일정」 에 넣은 새 호기는 「셋업 실무」 에서 일정 없음이다(F4). 편집용 사본(39칸)에는 남고, 계산 사본(`calculation_drafts`)에서는 그 호기와 그 비가동이 빠진다. — `tests/test_equipment_shared_drafts.py::test_calculation_drafts_leave_out_the_units_unscheduled_in_this_scenario`
  - 보임 「EQ-NEW」 — draft_units · session_state
  - 같음 화면 값 `unscheduled` = `['EQ-NEW']`
  - 안 보임 「EQ-NEW」 — calculation_units · session_state
  - 안 보임 「EQ-NEW」 — session_state
  - 보임 「EQ-NEW」 — calculation_units · session_state
  - 같음 화면 값 `unscheduled` = `[]`
- [ ] (rawdata save carries the canvas space enlarged) — `tests/test_equipment_shared_drafts.py::test_rawdata_save_carries_the_canvas_space_enlarged`
  - 같음 화면 값 `staged` = `{('C1', '1F'): (130.0, 60.0)}`
  - 보임 「r2」 (소스 조각) — message · session_state
  - 보임 「도면 요소」 — message · session_state
  - 보임 「겹친 순서」 — message · session_state
  - 같음 화면 값 `cleared` = `True`
  - 같음 「MK-1」 차례
- [ ] (someone elses save discards pending layouts and says so) — `tests/test_equipment_shared_drafts.py::test_someone_elses_save_discards_pending_layouts_and_says_so`
  - 보임 「다른 사용자가 공통 대장 r2」 — value · warning
  - 같음 「:material/sync_problem:」 — warning · value
  - 보임 「다른 사용자가 공통 대장 r2」 — short
  - 같음 화면 값 `pending` = `{}`
  - 같음 화면 값 `pending_stacks` = `{}`
  - 같음 화면 값 `message` = `바뀐 내용이 없어 저장하지 않았습니다.`
- [ ] (the run that reseeds after someone elses save is flagged once) — `tests/test_equipment_shared_drafts.py::test_the_run_that_reseeds_after_someone_elses_save_is_flagged_once`
  - 같음 화면 값 `bumped` = `False`
  - 같음 화면 값 `flags` = `[False, True, False]`

## 가르지 못함 · tests/test_key_process_preset_messages.py

- [ ] 「프리셋 삭제」의 빠른 둘째 누름은 잠긴 단추에 닿아 아무것도 하지 않는다 — 앞 회차의 알림을 지우지 않고 다시 그린다. 창(`TRAILING_PRESS_SECONDS`)이 지난 회차는 그리지 않는다. AppTest 는 누른 화면의 위젯 값을 붙잡아 한 번 더 보낸다(창은 시험이 정한다). — `tests/test_key_process_preset_messages.py::test_a_quick_second_press_of_delete_keeps_the_notice`
  - 같음 「맨 앞」 차례
- [ ] (preset actions pick the object particle by the name) — `tests/test_key_process_preset_messages.py::test_preset_actions_pick_the_object_particle_by_the_name`
  - 같음 「맨 앞」 차례

## 가르지 못함 · tests/test_key_process_tilde_names.py

- [ ] (the delete check and the notices keep the tildes) — `tests/test_key_process_tilde_names.py::test_the_delete_check_and_the_notices_keep_the_tildes`
  - 같음 「「A\~B 묶음\~2」를 기본 프리셋으로 옮겼습니다.」 차례 — value · error
- [ ] (the sidebar field caption and dialog keep the tildes) — `tests/test_key_process_tilde_names.py::test_the_sidebar_field_caption_and_dialog_keep_the_tildes`
  - 같음 「A~B 묶음~2」 — value · radio

## 가르지 못함 · tests/test_module_api.py

- [ ] (a failed callback leaves its marker in the session) — `tests/test_module_api.py::test_a_failed_callback_leaves_its_marker_in_the_session`
  - 같음 「ValueError」 — kind · session_state
  - 같음 「눌러서 난 오류」 — message · session_state
  - 같음 「demo_a/page.py:11 in boom」 차례 — frames · session_state
  - 같음 「callback」 — demo_a
- [ ] (guard turns an error into a card in place) — `tests/test_module_api.py::test_guard_turns_an_error_into_a_card_in_place`
  - 같음 「앞 줄 · 뒤 줄」 차례 — value · markdown
  - 앞이 같음 「「시험 모듈」 화면의 이 자리에 오류가 났습니다」 — value · error
  - 안 보임 「KeyError」 — value · error
  - 보임 「KeyError: '자리 오류'」 — value · code · expander · label
  - 보임 「화면의 나머지와 다른 화면은 그대로」 — value · code · expander · label
  - 같음 「guard」 — demo_a
- [ ] 견본은 빈 데이터 자리로 선다(모듈 시험이 빈 tmp 뿌리로 도는 것과 같다). — `tests/test_module_api.py::test_the_demo_ok_page_stands_on_its_own`
  - 같음 「데모 화면」 차례 — value · title
  - 같음 화면 값 `mod_demo_ok__count` = `1`
- [ ] 머리말은 제목 하나다. 성숙도 L0 · L1 의 「구현중」 은 본문 배지 줄로 그리지 않는다 — 사이드바 라벨 「(구현중)」 · 화면 탭 표지가 말한다(창구 1.2 — 2026-11-10 보드 Q-5). 넘기던 모듈의 호출은 그대로 돈다. — `tests/test_module_api.py::test_the_header_draws_no_badge_line_and_makes_no_session_key`
  - 같음 「시험 화면」 차례 — value · title
  - 안 보임 「구현중」 — value · markdown
  - 안 보임 「-badge[」 (소스 조각) — value · markdown

## 가르지 못함 · tests/test_module_helpers.py

- [ ] 운영 서버 밖(개발 · 시험)에서 견본 단추는 화면을 깨지 않고 「쓸 수 없음」 을 적는다. — `tests/test_module_helpers.py::test_the_demo_ok_buttons_report_unavailable_off_the_operating_server`
  - 같음 화면 값 `mod_demo_ok__store` = `쓸 수 없음`
  - 같음 화면 값 `mod_demo_ok__query` = `쓸 수 없음`
- [ ] (the demo ok buttons round trip through the store) — `tests/test_module_helpers.py::test_the_demo_ok_buttons_round_trip_through_the_store`
  - 같음 화면 값 `mod_demo_ok__store` = `올림`
  - 같음 화면 값 `mod_demo_ok__store` = `받음`
  - 같음 화면 값 `mod_demo_ok__query` = `1행`

## 가르지 못함 · tests/test_popover_keys.py

- [ ] 저장 안 한 배치 상자의 「버리기」 팝오버는 저장 오류가 위에 생기고 빠져도 같은 블록이다. — `tests/test_popover_keys.py::test_the_space_save_popovers_survive_a_save_error_above_them` · 파일 단위 규칙 UI-PRF-03
  - 보임 「버리기」
  - 보임 「저장하지 못했습니다」 — value · error
  - 끝이 같음 「space_layout_discard_popover」

## 가르지 못함 · tests/test_process_group_editor.py

- [ ] 그룹을 고른 저장은 새 버전이고 원본 공정명으로 저장한다. 목록에 없는 저장 공정은 손대지 않으면 그대로 남고(통째 교체가 남의 값을 지우지 않음), 그룹 칸을 비우면 빠진다. — `tests/test_process_group_editor.py::test_a_chosen_group_saves_and_keeps_the_stored_processes_off_this_screen`
  - 같음 「라인 그룹을 저장했습니다.」 차례
  - 같음 「」 text_input `home_process_group_note` — value · text_input
  - 같음 「웹 직접 편집」
- [ ] (a read failure is a data error mark on the card) — `tests/test_process_group_editor.py::test_a_read_failure_is_a_data_error_mark_on_the_card`
  - 안 보임 dataframe — dataframe
  - 안 보임 button — button
  - 안 보임 error — error
- [ ] 남의 저장에 거부된 저장은 적은 메모를 지우지 않는다(확보율 보정 편집기와 같은 꼴). — `tests/test_process_group_editor.py::test_a_refused_save_keeps_the_typed_note`
  - 같음 「거부될 메모」 text_input `home_process_group_note` — value · text_input
- [ ] 남이 먼저 저장한 뒤 옛 화면의 저장 — 표 key 가 저장본 version 을 따라 바뀌어 옛 편집은 버려지고 표가 새 저장본으로 선다. 저장소의 버전 대조가 거부하고 아무것도 쓰지 않는다. 새 화면을 보고 다시 누른 저장은 지난다. — `tests/test_process_group_editor.py::test_a_save_on_a_screen_older_than_another_save_is_refused_and_its_edits_dropped`
  - 수 error = `1` — error
  - 보임 「다른 사용자가 먼저」 — error
  - 같음 「라인 그룹을 저장했습니다.」 차례
- [ ] 남의 저장 뒤 옛 화면의 두 번 누름 — 거부 회차가 본 version 을 최신으로 적어 둘째 누름은 대조를 지나지만, 거부 직후 창(`TRAILING_PRESS_SECONDS`) 안이라 저장하지 않고 그 거부를 한 번 다시 알린다(「바뀐 것이 없습니다」 로 덮지 않는다). 창이 지난 뒤 새 화면을 보고 고쳐 누른 저장은 지난다. — `tests/test_process_group_editor.py::test_a_second_press_right_after_a_refusal_keeps_the_refusal`
  - 수 error = `1` — error
  - 보임 「다른 사용자가 먼저」 — error
  - 같음 「라인 그룹을 저장했습니다.」 차례
- [ ] 둘째 누름이 거부 뒤 회차를 끊고 거부 표지에 걸려 끝나도 그 회차가 그린 최신 version 을 본 값으로 적는다 — 창이 지난 뒤 새 화면을 보고 한 번 누른 저장은 저장된다. 끊긴 회차는 본 version 을 옛 값으로 되살려 흉내 낸다. — `tests/test_process_group_editor.py::test_a_single_press_after_a_held_second_press_saves`
  - 수 error = `1` — error
  - 보임 「다른 사용자가 먼저」 — error
  - 같음 「라인 그룹을 저장했습니다.」 차례
- [ ] 느린 둘째 누름(첫 저장 뒤 새로 그린 표에 닿음 — 같은 표라 바뀐 것이 없다)은 「바뀐 것이 없습니다」 로 방금 성공을 덮지 않는다(write_guard.held_notice 창 안). — `tests/test_process_group_editor.py::test_a_slow_second_press_repeats_the_success`
  - 같음 「라인 그룹을 저장했습니다.」 차례
- [ ] 저장본이 없는 v0 의 첫 저장은 손대지 않아도 쓴다(0행). 그 뒤 손대지 않은 저장은 새 버전 없이 「바뀐 것이 없습니다」 이고, 메모만 적어도 같다. — `tests/test_process_group_editor.py::test_an_untouched_save_makes_no_new_version_but_the_first_save_writes`
  - 같음 「라인 그룹을 저장했습니다.」 차례
  - 같음 「바뀐 것이 없습니다 — 지금 라인 그룹 그대로라 새 버전을 만들지 않았습니다.」 차례
- [ ] 값만 보기 — 표는 잠기고(줄 더하기 없음) 저장 단추 · 메모 칸이 없다. 값과 「이 화면에 없음」 줄은 그대로 보인다. — `tests/test_process_group_editor.py::test_below_the_manager_the_card_shows_values_only`
  - 안 보임 button — button
  - 안 보임 text_input — text_input
  - 보임 「공용 버전 v1」 — caption
- [ ] (no options draw one caption and no table) — `tests/test_process_group_editor.py::test_no_options_draw_one_caption_and_no_table`
  - 같음 「조회기간에 계산된 공정이 없어 입력할 칸이 없습니다.」 — caption
  - 안 보임 dataframe — dataframe
  - 안 보임 button — button
  - 안 보임 text_input — text_input
- [ ] 열쇠가 같은 선택지(U+00A0 · 끝 공백만 다름)는 처음 나온 원본 한 줄이다. 저장 공정이 목록에 없으면 뒤에 붙고 「· 이 화면에 없음」 을 단다 — 칸 풍선은 그 줄이 있을 때만이다. — `tests/test_process_group_editor.py::test_rows_are_the_options_then_the_stored_processes_off_this_screen`
  - 같음 「「이 화면에 없음」 공정은 이번 시나리오 · 조회기간에 확보율이 없어 그룹 단추에 들지 않습니다. 공용 설정이라 저장해도 그대로 남고, 그 공정에 확보율이 있는 시나리오 · 조회기간에서는 공정 필터 그룹 단추에 듭니다. 빼려면 라인 그룹 칸을 비웁니다.」 — help
  - 같음 「라인 그룹」 — label
  - 같음 「라인 그룹 저장」 차례 — label · button
  - 같음 「변경 메모」 차례 — label · text_input
  - 보임 「공용 버전 v1」 — caption

## 가르지 못함 · tests/test_profile_save_double_press.py

- [ ] 거름은 같은 입력만 거른다 — 창 안이라도 고친 글은 새로 저장한다. — `tests/test_profile_save_double_press.py::test_a_different_input_inside_the_window_still_saves`
  - 손으로 봄(위 문장으로)
- [ ] 새 프리셋의 둘째 누름은 아직 「새 프리셋」 인 옛 화면의 입력이다 — 같은 이름을 하나 더 넣으려다 거절이 방금 한 저장 자리에 섰다. — `tests/test_profile_save_double_press.py::test_a_slow_double_press_of_a_new_preset_saves_it_once_without_a_name_clash`
  - 같음 「프리셋 「A 그룹」을 저장했습니다.」 차례
- [ ] (a slow double press of the advance load saves one version) — `tests/test_profile_save_double_press.py::test_a_slow_double_press_of_the_advance_load_saves_one_version`
  - 같음 「선행 B/O 를 공용 설정으로 저장했습니다.」 차례
- [ ] (a slow double press of the summary note saves one version) — `tests/test_profile_save_double_press.py::test_a_slow_double_press_of_the_summary_note_saves_one_version`
  - 같음 「Capa 요약을 저장했습니다.」 차례
- [ ] (a slow double press of the top5 band saves one version) — `tests/test_profile_save_double_press.py::test_a_slow_double_press_of_the_top5_band_saves_one_version`
  - 같음 「B/N Top5 확보율 구간을 저장했습니다.」 차례
- [ ] (an overlapping double press of the summary note saves one version) — `tests/test_profile_save_double_press.py::test_an_overlapping_double_press_of_the_summary_note_saves_one_version`
  - 같음 「Capa 요약을 저장했습니다.」 차례

## 가르지 못함 · tests/test_reference_cache.py

- [ ] (activated duckdb snapshot is the only effective reference) — `tests/test_reference_cache.py::test_activated_duckdb_snapshot_is_the_only_effective_reference`
  - 같음 「`1`」 — value · markdown
  - 같음 「`True`」 — value · markdown
- [ ] 불러온 리비전이 없다는 것을 종류로 알린다 — 오류를 글로 바꾸는 쪽 (`page_bootstrap.bootstrap_error_message`)이 보관본만 남은 저장소를 갈라 낸다. 계산 화면들이 잡는 `RuntimeError` 그대로다. — `tests/test_reference_cache.py::test_both_reads_without_an_activated_snapshot_raise_the_no_active_revision_kind`
  - 같음 「`True` · `True`」 차례 — value · markdown
- [ ] (reference cache requires an activated duckdb snapshot) — `tests/test_reference_cache.py::test_reference_cache_requires_an_activated_duckdb_snapshot`
  - 보임 「공식버전이 없어 불러온 시나리오가 없습니다」 — value · markdown
  - 안 보임 「DuckDB」 — value · markdown

## 가르지 못함 · tests/test_reference_csv_tools_component.py

- [ ] 팝업 하나에 붙여넣기 칸 하나다. 칸 이름이 어느 RQ 인지 말하고 양식 버튼이 함께 선다. — `tests/test_reference_csv_tools_component.py::test_each_clipboard_form_names_its_table_and_template`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_saved_note.py

- [ ] 앞 회차가 끝나기 전에 온 다른 글 — 표지만 걷고 칸은 지킨다. — `tests/test_saved_note.py::test_a_field_holding_another_text_is_not_emptied`
  - 같음 「둘째 메모」 text_input `demo_note` — value · text_input
  - 안 보임 화면 값 `demo_note__note_saved`
- [ ] (a refused save leaves the field alone) — `tests/test_saved_note.py::test_a_refused_save_leaves_the_field_alone`
  - 같음 「거절될 메모」 text_input `demo_note` — value · text_input
- [ ] 칸을 갈아 끼우지 않는다 — 위젯 id 가 같아 Enter 저장의 초점이 칸에 남고 재시작 뒤 새 세션의 칸도 같은 위젯이다. 그 회차의 제출 값은 적은 글 그대로다. — `tests/test_saved_note.py::test_a_saved_note_empties_the_same_widget`
  - 같음 「」 text_input `demo_note` — value · text_input
  - 같음 화면 값 `submitted_notes` = `['첫 메모']`
- [ ] 같은 글의 둘째 누름 회차는 칸을 비우지 않는다 — 비우면 그 회차의 입력이 바뀌어 같은 입력의 거름(`save_once`)을 지나 한 번 더 쓴다. 뒤따르는 회차가 비운다. — `tests/test_saved_note.py::test_a_second_press_keeps_its_input_and_the_next_run_empties_the_field`
  - 같음 화면 값 `submitted_notes` = `['첫 메모']`
  - 같음 「」 text_input `demo_note` — value · text_input
- [ ] (an empty note leaves no mark) — `tests/test_saved_note.py::test_an_empty_note_leaves_no_mark`
  - 안 보임 화면 값 `demo_note__note_saved`
- [ ] 앞 회차의 빈 값이 둘째 누름을 보낸 뒤에 브라우저에 닿으면 칸은 비고 그 글은 서버에만 남는다 — 제출 회차가 글을 다시 실어 보낸다. 다음 제출부터는 다시 적지 않는다. — `tests/test_saved_note.py::test_another_text_sent_right_after_the_field_was_emptied_is_written_back`
  - 같음 「둘째 메모」 text_input `demo_note` — value · text_input
- [ ] 출발점이 옮겨 간 누름은 새 묶음이다. 대조가 없는 저장(`start` 없음)은 첫 글을 적지 않는다 — `mark_note_saved_again` 을 부르지 않는다. — `tests/test_saved_note.py::test_the_first_press_is_counted_per_start_and_only_for_version_checked_saves`
  - 같음 화면 값 `demo_note__note_first_press` = `(FIRST_PRESS_START + 1, '뒤 메모')`
  - 안 보임 화면 값 `demo_note__note_first_press`
- [ ] 같은 글의 둘째 누름이 빈 값보다 먼저 떠났다 — 첫 누름이 쓴 글이다. 그 회차가 빈 값을 다시 적지 않으면 뒤따른 회차가 앞 회차의 빈 값을 덮어 칸에 메모가 되살아나 다음 저장의 기록에 실린다. — `tests/test_saved_note.py::test_the_same_text_sent_right_after_the_field_was_emptied_empties_it_again`
  - 같음 「」 text_input `demo_note` — value · text_input
  - 같음 화면 값 `submitted_notes` = `['첫 메모', '']`
- [ ] 비운 지 창이 지난 뒤 같은 글을 적어 누른 것은 사람이 다시 적은 메모다. — `tests/test_saved_note.py::test_the_same_text_typed_again_after_the_window_is_kept`
  - 같음 「첫 메모」 text_input `demo_note` — value · text_input
  - 같음 화면 값 `submitted_notes` = `['첫 메모', '첫 메모']`
- [ ] 끊긴 첫 회차가 표지를 남기지 못한 자리 — 첫 누름의 글이면 비우고, 다른 글이면 쓰이지 않은 글이라 남긴다. — `tests/test_saved_note.py::test_the_second_press_empties_only_the_note_of_the_first_press`
  - 같음 「둘째 메모」 text_input `demo_note` — value · text_input
  - 같음 「」 text_input `demo_note` — value · text_input

## 가르지 못함 · tests/test_scenario_preset_state.py

- [ ] (current standard target filter is captured for next revision) — `tests/test_scenario_preset_state.py::test_current_standard_target_filter_is_captured_for_next_revision`
  - 같음 「Process-B」 차례 — captured_preset · session_state
- [ ] 세션에서 바꾼 조회·집계 설정은 다음 리비전을 저장할 때 캡처된다(불변조건 12). — `tests/test_scenario_preset_state.py::test_current_view_settings_are_captured_for_next_revision_only`
  - 같음 「Stack」 — restored_preset · session_state
  - 같음 「가용대수」 — restored_preset · session_state
  - 같음 「WF 구분」 — captured_preset · session_state
  - 같음 「대당 일 Capa」 — captured_preset · session_state
  - 같음 화면 값 `observed_token` = `token-1`
- [ ] HOME 조회기간 밖이라 보이지 않던 포함 공정도 프리셋에 실린다. `RQ_REQB` 밖 공정은 뺀다. — `tests/test_scenario_preset_state.py::test_hidden_processes_are_saved_and_unknown_ones_dropped`
  - 같음 「Process-A · Process-C」 차례 — captured_preset · session_state
- [ ] (new dataset preset activates every month and process) — `tests/test_scenario_preset_state.py::test_new_dataset_preset_activates_every_month_and_process`
  - 같음 「Process-A · Process-B」 차례 — captured_preset · session_state
- [ ] (new dataset preset clears standard target view settings) — `tests/test_scenario_preset_state.py::test_new_dataset_preset_clears_standard_target_view_settings`
  - 같음 「제품정보」 — captured_preset · session_state
  - 같음 「일 표준 가능량」 — captured_preset · session_state
- [ ] (pending preset is applied before shared widgets) — `tests/test_scenario_preset_state.py::test_pending_preset_is_applied_before_shared_widgets`
  - 같음 화면 값 `production_month_range_v2` = `('2026-08', '2027-12')`
  - 같음 화면 값 `dashboard_bottleneck_process_selection` = `['Process-A', 'Process-B']`
  - 같음 화면 값 `dashboard_secure_threshold_percent` = `pytest.approx(112.0)`
  - 같음 화면 값 `dashboard_warning_threshold_percent` = `pytest.approx(97.0)`
  - 같음 화면 값 `standard_target_process_default` = `['Process-B']`
  - 같음 화면 값 `standard_target_process_filter` = `['Process-B']`
  - 안 보임 화면 값 `pending_scenario_preset`
  - 안 보임 화면 값 `production_month_picker`
- [ ] (pending preset restores standard target view settings) — `tests/test_scenario_preset_state.py::test_pending_preset_restores_standard_target_view_settings`
  - 같음 화면 값 `standard_target_start_date` = `date(2026, 8, 10)`
  - 같음 화면 값 `standard_target_end_date` = `date(2026, 8, 20)`
  - 같음 화면 값 `standard_target_show_detail` = `True`
  - 같음 화면 값 `standard_target_detail_level` = `Stack`
  - 같음 화면 값 `standard_target_output_metric` = `가용대수`
- [ ] 날짜를 저장하지 않은 리비전은 페이지가 조회기간에서 기본값을 다시 뽑게 둔다. — `tests/test_scenario_preset_state.py::test_pending_preset_without_saved_dates_clears_the_session_dates`
  - 안 보임 화면 값 `standard_target_start_date`
  - 안 보임 화면 값 `standard_target_end_date`

## 가르지 못함 · tests/test_session_slot.py

- [ ] 「있거나 없음」 칸 — `peek` 는 비었거나 꼴이 다르면 None, `get` 은 처음 값이 없어 막힌다. — `tests/test_session_slot.py::test_a_slot_without_an_initial_value_is_peeked`
  - 같음 화면 값 `demo_peek` = `None`
  - 같음 화면 값 `demo_peek` = `있음`
  - 같음 화면 값 `demo_lookup` = `True`
- [ ] 앞 판이 같은 이름에 다른 꼴을 남겼으면 처음 값으로 읽고, `setdefault` 는 갈아 넣는다. — `tests/test_session_slot.py::test_a_value_of_another_kind_reads_as_the_initial_value`
  - 같음 화면 값 `demo_read` = `0`
  - 같음 화면 값 `demo_slot_count` = `다른 꼴`
  - 같음 화면 값 `demo_slot_box` = `{'n': 1}`
- [ ] (an empty slot reads its initial value without writing it) — `tests/test_session_slot.py::test_an_empty_slot_reads_its_initial_value_without_writing_it`
  - 같음 화면 값 `demo_seen_before` = `False`
  - 같음 화면 값 `demo_read` = `0`
  - 같음 화면 값 `demo_present_after_read` = `False`
  - 안 보임 화면 값 `demo_slot_count`
- [ ] (set and clear round trip) — `tests/test_session_slot.py::test_set_and_clear_round_trip`
  - 같음 화면 값 `demo_after` = `2`
  - 같음 화면 값 `demo_after` = `4`
  - 같음 화면 값 `demo_seen_before` = `True`
  - 안 보임 화면 값 `demo_slot_count`
  - 같음 화면 값 `demo_after` = `0`
- [ ] 바뀌는 그릇은 칸에 든 것 그대로라 제자리에서 고친 것이 다음 회차에 남는다. — `tests/test_session_slot.py::test_setdefault_hands_back_the_stored_container`
  - 같음 화면 값 `demo_slot_box` = `{'n': 2}`

## 가르지 못함 · tests/test_session_table_sharing.py

- [ ] 세션 표에 같은 dtype 으로 제자리 쓰면 바로 터지고 공용 칸 · 다른 세션의 숫자는 그대로다. — `tests/test_session_table_sharing.py::test_a_hidden_in_place_write_fails_loudly_instead_of_reaching_other_sessions`
  - 손으로 봄(위 문장으로)
- [ ] 부트스트랩 뒤 세션 원본 · 편집본의 배열은 모두 잠겼고 공용 칸과 같은 메모리다. — `tests/test_session_table_sharing.py::test_a_new_session_shares_the_locked_official_tables`
  - 손으로 봄(위 문장으로)
- [ ] 사이드바 불러오기(HOME 주요 Case 칩도 같은 길)도 그 리비전의 공용 칸을 함께 쓴다. — `tests/test_session_table_sharing.py::test_a_revision_loaded_from_the_sidebar_shares_its_slot_too`
  - 같음 화면 값 `test_load_result` = `None`
- [ ] 저장 뒤 길은 공용 칸을 거치지 않는다(저장소가 새로 읽은 한 벌) — 그 한 벌을 잠그고 편집본이 함께 쓴다(2026-11-17 보드 q-share: 저장 뒤 길은 지금 그대로). — `tests/test_session_table_sharing.py::test_a_saved_revision_keeps_its_own_read_and_locks_it`
  - 손으로 봄(위 문장으로)
- [ ] 편집 적용은 그 표만 새 프레임으로 갈아 끼운다 — 나머지는 계속 함께 쓰고 공용 칸은 그대로. — `tests/test_session_table_sharing.py::test_an_edit_replaces_only_its_table_and_leaves_the_slot_alone`
  - 손으로 봄(위 문장으로)
- [ ] 스위치를 끄면(`off`) 세션마다 공용 칸과 데이터 배열을 함께 쓰지 않는 깊은 사본이다. — `tests/test_session_table_sharing.py::test_the_switch_turns_sharing_off`
  - 손으로 봄(위 문장으로)

## 가르지 못함 · tests/test_shared_process.py

- [ ] (a followed process stops counting once the value moves away) — `tests/test_shared_process.py::test_a_followed_process_stops_counting_once_the_value_moves_away` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] C2 (가) — 하나 고름 화면의 사이드바 칸 팝업에서 고른 공정은 공용 값을 그 하나로 바꾼다(출처 = 그 화면). 그 화면은 이 값을 본 것 · 따라 연 것으로 쳐 다시 「따라 열지」 않고, 다른 하나 고름 화면은 그 공정을 따라 연다. — `tests/test_shared_process.py::test_a_pick_on_a_single_screen_sends_that_one_process_and_counts_as_followed` · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF」
  - 같음 「WF」 차례
- [ ] (a screen reads only its own processes and keeps the others) — `tests/test_shared_process.py::test_a_screen_reads_only_its_own_processes_and_keeps_the_others` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Underfill · Mold」 차례
  - 같음 「HB 접합」 차례
  - 같음 「HB 접합 · Mold · Underfill」 차례
- [ ] P2-2 — 값이 바뀐 뒤 처음 그리는 회차에 공용 값이 하나이고 목록에 있으면 그 공정을 연다. 값이 여럿이면(이 화면에 걸리는 것이 하나뿐이어도) 보던 공정을 둔다. — `tests/test_shared_process.py::test_a_single_screen_follows_once_and_only_when_the_value_is_one_process` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Mold」
- [ ] 하나인데 목록에 없으면(리비전을 바꿔 사라진 공정) 본 것으로 치지 않는다 — 돌아오면 그때 연다. — `tests/test_shared_process.py::test_a_single_value_missing_from_the_list_opens_once_the_list_brings_it_back` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] HOME 그림 칸 · 카드 링크 · 주소로 들어온 회차에는 따르지 않고, 다음 회차에도 덮지 않는다. — `tests/test_shared_process.py::test_an_entered_route_wins_and_the_value_counts_as_seen` · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF」
- [ ] (applying on a screen keeps the values that screen could not touch) — `tests/test_shared_process.py::test_applying_on_a_screen_keeps_the_values_that_screen_could_not_touch` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Underfill · HB 접합」 차례
  - 같음 「가용설비」
  - 같음 「HB 접합」 차례
- [ ] (clear empties the value and its origin) — `tests/test_shared_process.py::test_clear_empties_the_value_and_its_origin` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] 기준 정보 「거름 밖 n개」 의 셈 — 걸린 값이 없으면 0 이다. — `tests/test_shared_process.py::test_drafts_hidden_by_the_shared_value_are_counted` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] 들어온 길 · 기본 공정 · 따라 연 공정은 보내지 않는다 — `follow_single` 은 값을 바꾸지 않고, 칸을 그리는 것(`note_drawn`)도 값을 바꾸지 않는다. — `tests/test_shared_process.py::test_entered_routes_default_and_followed_processes_are_not_sent` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Mold · Underfill」 차례
- [ ] P2-1 — HOME 「선택 공정 적용」 은 이번 선택지 안에서 켠 공정만 복사한다. 모두 켰으면 지운다. — `tests/test_shared_process.py::test_home_sends_only_what_it_narrowed_and_clears_when_everything_is_on` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Mold · Underfill」 차례
  - 같음 「HOME」
- [ ] 보내는 화면이 준 보이는 글자는 머리 칩이 읽는다. 주지 않은 값은 앞서 받은 글자를 잇고, 그것도 없으면 원본이다. HOME 「적용」 도 글자를 싣는다. — `tests/test_shared_process.py::test_labels_ride_along_and_fall_back_to_the_original_name` · 파일 단위 규칙 UI-LAY-02
  - 같음 「WF · 몰드」 차례
  - 같음 「Underfill · Mold」 차례
  - 같음 「Underfill · 몰드」 차례
- [ ] (publish keeps original names in order and bumps the version only on change) — `tests/test_shared_process.py::test_publish_keeps_original_names_in_order_and_bumps_the_version_only_on_change` · 파일 단위 규칙 UI-LAY-02
  - 같음 「Mold · Underfill」 차례
  - 같음 「HOME」
- [ ] (the origin is named only on other screens) — `tests/test_shared_process.py::test_the_origin_is_named_only_on_other_screens` · 파일 단위 규칙 UI-LAY-02
  - 같음 「HOME」
- [ ] 화면 탭 표지 · 머리 칩의 근거 — 그리기 전은 「모두 있음」 짐작(청록), 그린 뒤에는 그 선택지에 없는 공정(주황)이다. 하나 따라감은 값이 하나일 때만 따른다. — `tests/test_shared_process.py::test_the_screen_mark_guesses_until_drawn_then_reads_the_last_drawn_options` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] 모두 켜고 「적용」 하면 이 화면 몫은 전체다 — HOME 「적용」 처럼 모두 켠 목록을 값으로 남기지 않는다(남으면 리비전을 바꿔 새로 들어온 공정이 따라가는 화면마다 걸러진다). 이 화면에 없는 값은 그대로 남는다. — `tests/test_shared_process.py::test_turning_every_process_on_a_screen_is_the_same_as_choosing_none` · 파일 단위 규칙 UI-LAY-02
  - 같음 「HB 접합」 차례

## 가르지 못함 · tests/test_shortening_baseline_notice.py

- [ ] 보던 기준선이 목록에서 사라지면(다른 사용자 · 다른 탭이 지움) 그 회차에 「비교 안 함」 으로 돌리고 사건 알림 `RS-06` 을 한 번 낸다(알림 단계 — 남은 물음 보드 D4 (나)). 이름은 앞 회차가 상자에 세운 목록에서 찾고, 화면 자리에는 글을 달지 않는다. 처음 연 회차(세션 값 없음) · 「비교 안 함」 은 알리지 않는다. — `tests/test_shortening_baseline_notice.py::test_a_compared_baseline_that_vanished_is_announced_once_with_its_name` · 파일 단위 규칙 UI-NTF-05
  - 같음 화면 값 `equipment_shortening_compare_v1` = `-`
  - 같음 「info · 보던 기준선 「V 하나」가 지워져 진척 비교를 껐습니다」 차례 — level · short
  - 앞이 같음 「「진척 비교」 에서 보던 기준선 「설비 마스터 · 2026-11-10 · V 하나」가 목록에서」 — full
  - 안 보임 caption — caption
  - 안 보임 markdown — markdown
  - 안 보임 warning — warning
  - 안 보임 info — info
- [ ] 칸은 셋이다 — 빈 칸부터 차례로 담고, 다 차면 마지막 칸만 바꾼다(앞 알림은 남는다). 몇 개를 담든 이벤트 칸에는 정확히 한 자리를 쓴다. — `tests/test_shortening_baseline_notice.py::test_a_fourth_notice_before_a_draw_replaces_only_the_last_one` · 파일 단위 규칙 UI-NTF-05
  - 같음 「「A」. · 「B」. · 「D」.」 차례 — value
- [ ] 목록을 읽지 못한 회차(`listed` 거짓 — 빈 목록)는 비교를 끄되 지워졌다고 알리지 않는다 — 지워졌는지 모른다. 이 세션의 상자에 선 적 없는 값(옛 화면이 라벨 글로 되돌려 보낸 값 · 새 세션에 남은 값)은 「보던 기준선」 이 아니라 알리지 않는다. — `tests/test_shortening_baseline_notice.py::test_a_list_that_could_not_be_read_or_a_value_never_shown_raises_no_alert` · 파일 단위 규칙 UI-NTF-05
  - 같음 화면 값 `equipment_shortening_compare_v1` = `-`
- [ ] 그리기 전에 콜백이 둘 돌아 알림 둘을 남기면 둘 다 싣는다 — 한 칸에 덮어 적으면 앞 알림(저장 성공)은 사라지고 뒤 알림만 보인다. 거절은 알림창으로만 낸다(자리 상자 없음). — `tests/test_shortening_baseline_notice.py::test_two_callbacks_before_one_draw_report_both_notices` · 파일 단위 규칙 UI-NTF-05
  - 같음 「FL-01 · FL-03」 차례 — code
  - 보임 「저장했습니다」 — value
  - 보임 「같은 이름」 — value
  - 안 보임 warning — warning
  - 안 보임 toast — toast

## 가르지 못함 · tests/test_shortening_cumulative_page.py

- [ ] 팝업을 연 때 그 주가 비어 있었는데 남이 넣고(70) 다시 고쳤으면(80) 「기록 지우기」 는 겹친 저장으로 거절한다 — 누른 회차에 새로 읽은 값을 기대값으로 넘기지 않는다. — `tests/test_shortening_cumulative_page.py::test_a_delete_refuses_a_record_this_popup_never_saw`
  - 보임 「다른 사용자가 먼저」
  - 안 보임 「기록을 지웠습니다」
- [ ] 「이번 주 값 넣기」 로 저장하면 그 화면 호기 표가 기록과 함께 남고(설비 0037 — 합은 넣은 화면 합계, 범위 · 기준은 그 화면), 앞 주도 넣기 근거가 있으면 「주차별」 그림에 그 주 까닭 꼬리표가 선다(2026-11-20 · 21 보드 답 중간-1). 기록을 지우면 스냅숏도 지워진다. — `tests/test_shortening_cumulative_page.py::test_a_filled_save_keeps_the_screen_table_and_the_weeks_chart_tags_the_change`
  - 수 text = `1` — text · annotations · layout
  - 보임 「Qual 당김 1대」 — text · annotations · layout
  - 보임 「합 −9일 = 지난 기록 대비 −9일」 — hovertext · data
  - 같음 「triangle-down」 — symbol · marker · data
- [ ] (a goal with only days is refused beside the inputs) — `tests/test_shortening_cumulative_page.py::test_a_goal_with_only_days_is_refused_beside_the_inputs`
  - 같음 「목표 일수와 목표 주차를 함께 적으세요.」 차례 — value · warning
- [ ] 「이번 주 값 넣기」 는 본문이 그린 화면 합계로 이번 주 칸을 채우고(고쳐 적을 수 있다) 「기록 저장」 이 공용 기록에 남긴다. 팝업은 열린 채 띠가 새 값으로 선다(UI-STA-06), 결과는 알림창. — `tests/test_shortening_cumulative_page.py::test_a_record_is_filled_from_the_screen_saved_edited_and_deleted` · 규칙 UI-STA-06
  - 보임 「…일」 (틀) — help · button
  - 보임 「…일」 (틀)
  - 보임 「누적 진척 기록을 저장했습니다」
  - 보임 「기록 없음」
- [ ] 겹친 저장(UI-STA-05) — 팝업이 본 뒤 남이 같은 주를 고쳤으면 쓰지 않고 곁 + 알림창으로 알린다. — `tests/test_shortening_cumulative_page.py::test_a_record_refuses_a_save_when_someone_else_changed_that_week` · 규칙 UI-STA-05
  - 보임 「다른 사용자가 먼저」
- [ ] 화면 합계가 적을 수 있는 위끝을 넘으면 「이번 주 값 넣기」 는 잠기고 풍선이 까닭을 말한다. 눌린 채 남은 넣은 값(세션 칸)이 있어도 칸은 그 값으로 서지 않아 팝업이 멈추지 않는다. — `tests/test_shortening_cumulative_page.py::test_a_screen_total_above_the_input_limit_locks_the_fill`
  - 보임 「위끝」 — help · button
- [ ] 칸이 본 값(100) 그대로 눌러도 그 사이 남이 120 으로 고쳤으면 겹친 저장이다 — 「이미 100일」 이라는 사실과 다른 글을 내지 않고 120 을 남긴다. — `tests/test_shortening_cumulative_page.py::test_an_unchanged_save_is_judged_by_the_store_not_by_what_the_popup_saw`
  - 보임 「다른 사용자가 먼저」
  - 안 보임 「바뀐 것이 없습니다」
- [ ] 조건 카드 「공정」 은 여럿 고른 뒤 「적용」 한 번이다(2026-11-20 사용자 결정). 「적용」 은 앱 전체 회차 하나이고 같은 카드의 「Static | 설비 마스터」 전환 · 진척 비교 고름 · 머리 「누적 진척」 띠를 건드리지 않는다 — 진척 비교는 적용한 공정의 카드로 좁혀 견주고, 「이번 주 값 넣기」 의 화면 합계는 적용한 공정 · 전환의 기준 그대로의 합계다. 전환을 바꿔도 적용한 공정은 그대로다. — `tests/test_shortening_cumulative_page.py::test_applying_processes_keeps_the_basis_the_comparison_and_the_strip`
  - 같음 화면 값 `equipment_shortening_basis_v1` = `Static`
  - 같음 화면 값 `equipment_shortening_compare_v1` = `stored.baseline_id`
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[chosen]`
  - 같음 「설비 마스터」 — session_state · button_group · sidebar · selectbox
- [ ] 값은 기록 기준 — 마지막 기록 · 그 앞 기록 대비(늘면 ▲ 와 +) · 첫 기록 → 목표 막대와 남은 일수. 「주차별」 을 누르면 띠 아래에 꺾은선 + 목표선이 펼쳐지고 앱 전체가 다시 돌아도 남는다. — `tests/test_shortening_cumulative_page.py::test_records_draw_the_latest_days_change_and_what_is_left_to_the_goal`
  - 보임 「126일」
  - 보임 「지난 기록 대비 ▲ +6일」
  - 보임 「최종 목표 30일(…)」 (틀)
  - 보임 「남은 96일」
  - 같음 「circle · circle · triangle-up」 차례 — symbol · marker · data
  - 같음 「+6일」 차례 — text · data
- [ ] (the goal is saved and cleared from the popup) — `tests/test_shortening_cumulative_page.py::test_the_goal_is_saved_and_cleared_from_the_popup`
  - 보임 「남은 30일」
  - 보임 「최종 목표 미지정」
- [ ] 「내려받기 ▾」 의 「진척 보고」(2026-11-29 사용자 답) — 누적 진척 · 지난 주 대비는 남긴 기록 · 넣기 스냅숏이고(이번 주 넣기 · 앞 주 넣기 → 두 주를 견줌), 기준선을 고르면 진척 비교 · 이행 지연이 더 서고 그 머리에 화면 조건 줄이 선다. 파일 이름은 받은 날의 주이고 저장하지 않은 기준 정보 · 생산 계획 고침이 있으면 `_unsaved` 와 조건 표지다. 같은 세션에서 기록이 바뀌면 통도 다시 짓는다(기억 키). — `tests/test_shortening_cumulative_page.py::test_the_progress_report_holds_the_stored_weeks_and_adds_the_comparison_when_chosen`
  - 같음 「required_shortening_report_….xlsx」 (틀)
  - 같음 「누적 진척 · 지난 주 대비」 차례
  - 보임 「넣기로 남긴 주가 둘이 안 돼 견주지 않습니다」
  - 같음 「넣기」
  - 보임 「… → …」 (틀)
  - 보임 「Qual 당김」
  - 보임 「넣기」
  - 같음 「누적 진척 · 지난 주 대비 · 진척 비교 · 이행 지연」 차례 — selectbox
  - 보임 「기준선과 받은 날의 계획을 견줌 — 받는 날마다 달라집니다」 — selectbox
  - 보임 「설비 마스터 · … · DEMO 기준선」 (틀) — selectbox
  - 안 보임 「조건 표지」 — selectbox
  - 같음 「required_shortening_report_…_unsaved.xlsx」 (틀) — selectbox
  - 보임 「조건 표지」 — selectbox
  - 보임 「저장하지 않은 기준 정보 · 생산 계획 고침 있음」 — selectbox
- [ ] 같은 세션에서 기록이 바뀌면 통을 다시 짓는다(기억 키에 기록 · 스냅숏) — 「누적 진척」 이번 주 줄을 칸으로 본다: 기록 전에는 단축 필요일수 · 기록 칸이 비고, 손으로 적어 저장하면 그 수와 「손으로 적음」, 「이번 주 값 넣기」 로 저장하면 화면 합계와 「넣기」 · 넣기 화면 합계다. — `tests/test_shortening_cumulative_page.py::test_the_report_this_week_line_follows_a_hand_save_then_a_filled_save`
  - 안 보임 「C」 (소스 조각)
  - 안 보임 「G」 (소스 조각)
  - 안 보임 「H」 (소스 조각)
- [ ] 넣기 스냅숏만 못 읽으면 「진척 보고」 는 기록만으로 선다(넣기 주가 「손으로 적음」, 「지난 주 대비」 는 견주지 않음)고 상태 알림 `RS-08` 이 알린다. 기록부터 못 읽으면 단추가 없다(띠가 알린다). — `tests/test_shortening_cumulative_page.py::test_the_report_without_readable_snapshots_falls_back_to_the_records_and_alerts`
  - 같음 「넣기」
  - 같음 「누적 진척 · 지난 주 대비」 차례
  - 같음 「손으로 적음」
  - 보임 「넣기로 남긴 주가 둘이 안 돼 견주지 않습니다」
  - 보임 「조건 표지」
  - 보임 「넣기 스냅숏을 읽지 못해 기록만으로 지음」
  - 같음 「check」 — level
  - 보임 「DEMO 스냅숏 읽기 실패」 — full
  - 안 보임 「equipment_shortening_report_xlsx」 (소스 조각) — captured_downloads · session_state
  - 보임 「equipment_shortening_units_csv」 (소스 조각) — captured_downloads · session_state
- [ ] 스냅숏이 아직 없는 통과 스냅숏을 못 읽어 비우고 지은 통은 스냅숏 몫이 같다 — 같은 세션에서 읽기가 깨지면 기억한 통을 그대로 내지 않고 조건 표지를 단 통을 다시 짓는다(기억 키에 「못 읽음」), 다시 읽히면 표지가 걷힌다. — `tests/test_shortening_cumulative_page.py::test_the_unread_snapshot_mark_is_part_of_the_remembered_report_key`
  - 안 보임 「넣기 스냅숏을 읽지 못해 기록만으로 지음」
  - 보임 「넣기 스냅숏을 읽지 못해 기록만으로 지음」
- [ ] 「이번 주 값 넣기」 의 화면 합계는 조건 카드 「Static | 설비 마스터」 전환이 고른 기준의 계획이다. 진척 비교가 기준선과 같은 다른 기준의 계획을 보이는 회차(보드 답 Q14 (가))에도 합계는 전환의 기준 그대로다 — 풍선이 그 기준을 말한다. — `tests/test_shortening_cumulative_page.py::test_this_weeks_value_follows_the_basis_switch_even_beside_another_basis_baseline`
  - 같음 「Static」 — session_state
  - 같음 「설비 마스터」 — session_state · button_group · sidebar
  - 보임 「이 기준으로 견줌(전환은 설비 마스터)」 — selectbox · button_group · sidebar
  - 같음 화면 값 `shortening_cumulative_screen_total_v1` = `master_total`
  - 보임 「…일(설비 마스터 기준 · 목표」 (틀) — help · button · selectbox · button_group · sidebar
- [ ] 샘플 fleet 은 기준선과 같은 까닭으로 「이번 주 값 넣기」 가 잠긴다 — 손으로는 적는다. — `tests/test_shortening_cumulative_page.py::test_this_weeks_value_is_locked_on_the_sample_fleet`
  - 보임 「기준선과 같은 까닭」 — help · button
- [ ] 누적-5 a — 진척 비교를 고르지 않아도 머리 한 줄이 KPI 위에 선다. 기록 · 목표가 없으면 점선 표지(설계 규칙 UI-LAY-10)이고 「주차별」 은 잠겨 까닭 풍선을 단다(UI-INP-07). — `tests/test_shortening_cumulative_page.py::test_without_records_the_strip_stands_with_marks_and_a_locked_weeks_button` · 규칙 UI-INP-07, UI-LAY-01, UI-LAY-10
  - 보임 「기록 없음」
  - 보임 「최종 목표 미지정」
  - 보임 「기록이 없습니다」 — help · button
  - 보임 「누적 진척 설정」 — label · button · sidebar

## 가르지 못함 · tests/test_sidebar_box_toggle.py

- [ ] DB 에 쓰는 콜백(HOME 비교 시나리오 · 리비전)이 도는 동안 사이드바 상자를 누르면 새 요청이 콜백 바로 뒤 · 본문 앞에서 실행을 끊는다. 표지가 없으면 앞 전체 실행의 「끝났다」 가 남고 고른 값은 이미 세션에 들어가 「바뀐 위젯」 으로 세지 않아, 상자 콜백이 프래그먼트만 돌려 본문이 새 비교 대상 전의 것으로 남았다(2026-10-15 브라우저 재현 — 양성 대조). 표지(`lowers_app_run`)가 있으면 앱 전체로 물러난다(2026-11-19 사용자 권장대로). — `tests/test_sidebar_box_toggle.py::test_a_box_pressed_while_a_writing_callback_ran_falls_back_to_the_whole_app` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `complete` = `True`
  - 같음 화면 값 `sidebar_box_toggle_test_saved` = `나`
  - 다름 화면 값 `complete` = `marked`
- [ ] 화면 탭 줄의 핀은 Components v2 트리거다 — 누름이 바꾸는 것은 부품 key 의 위젯이 아니라 트리거 모음 칸(`<부품 id>__events`)이라, 그 칸을 다른 위젯으로 세면 핀을 누를 때마다 앱 전체가 다시 돌았다(2026-11-02 사용자 요청 — 핀 고정에 페이지 로딩). 입력칸이 함께 바뀌면 여전히 거짓이다. — `tests/test_sidebar_box_toggle.py::test_a_components_v2_trigger_alone_counts_as_only_that_widget` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `sidebar_box_toggle_test_probe` = `True`
  - 같음 화면 값 `sidebar_box_toggle_test_probe` = `False`
- [ ] 같은 세션의 실행은 겹칠 수 있다(Streamlit 이 새 상호작용 때 돌던 실행에 멈춤만 걸고 새 실행을 따로 띄운다). 늦게 끝난 옛 실행이 새 실행의 「아직 안 끝남」을 덮어쓰지 않는다. — `tests/test_sidebar_box_toggle.py::test_a_run_that_began_later_keeps_an_older_run_from_marking_complete` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `probe_after_older` = `False`
  - 같음 화면 값 `probe_after_newer` = `True`
- [ ] 표지는 이어지는 전체 실행이 다시 정한다 — 끊기지 않고 끝까지 돈 뒤의 상자 여닫기는 그대로 프래그먼트만 돌린다(표지가 여닫기를 늘 앱 전체로 미루지 않는다). — `tests/test_sidebar_box_toggle.py::test_a_writing_callback_that_ran_to_the_end_keeps_the_fragment_toggle` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `complete` = `True`
- [ ] (only the box changed is detected) — `tests/test_sidebar_box_toggle.py::test_only_the_box_changed_is_detected` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `sidebar_box_toggle_test_probe` = `True`
- [ ] 입력칸에 쓰다 상자를 누르면 둘이 한 상호작용으로 온다 — 그때는 앱 전체를 돌려야 한다. — `tests/test_sidebar_box_toggle.py::test_the_box_and_another_widget_changed_together_is_not_only_the_box` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `sidebar_box_toggle_test_probe` = `False`

## 가르지 못함 · tests/test_space_module_group_save.py

- [ ] 붙여넣기(설비명과 바꿀 열만)로 모듈 하나를 옮기면 넣은 뒤 「저장 전 변경」 고칠 것이 되고 「리비전 저장」 이 막힌다. 한 단계 되돌리기로 넣기를 거둔 뒤 안 바뀐 옛 묶음만 있는 붙여넣기는 저장된다. 담당자는 묶음이 저장 때 같아야 하는 칸이고(2026-11-12 답 3-3) 「엑셀·CSV로 한꺼번에」 는 형제를 같이 바꾸지 않아 묶음 넷을 모두 붙인다. — `tests/test_space_module_group_save.py::test_a_paste_that_moves_one_module_is_flagged_after_putting_and_refused_on_save`
  - 보임 「고쳐야 저장됩니다」 — value · error
- [ ] 설비 마스터 탭: 모듈 하나를 옮긴 편집본은 「저장 전 변경」 고칠 것(어느 묶음인지)으로 저장 전에 알리고 「리비전 저장」 을 막아 리비전이 생기지 않는다. 묶음째 옮긴 편집본은 저장된다. 표의 모듈 묶음 좌표·크기 칸은 잠겨 그 까닭이 「배치 편집기에서」 다(D9). — `tests/test_space_module_group_save.py::test_the_master_tab_refuses_a_module_edit_and_takes_a_whole_group_move`
  - 보임 「배치 편집기」 — module
  - 같음 「모듈 묶음 좌표·크기는 Space 배치 편집기에서 고칩니다」 — module
  - 보임 「고쳐야 저장됩니다」 — value · error
- [ ] Space 배치 저장도 편집본 전체를 저장하므로 RawData 에서 모듈 하나만 옮긴 저장 안 한 편집이 남아 있으면 같은 문구로 거부한다. 배치 편집기에서 그 묶음을 옮겨 다시 놓으면 저장된다. — `tests/test_space_module_group_save.py::test_the_space_save_refuses_a_rawdata_module_edit_left_in_the_draft`
  - 손으로 봄(위 문장으로)
- [ ] Space 배치 저장: 숨은 모듈(레이아웃표시 N)이 있는 묶음을 다른 층으로 보낸 적용은 숨은 모듈의 좌표가 비어 RawData 규칙으로는 바둑판이 아니지만 편집기 결과(적용 뒤 모양)라 저장된다. — `tests/test_space_module_group_save.py::test_the_space_save_takes_an_editor_result_even_where_the_rawdata_rule_would_not`
  - 보임 「GRP-1」 — session_state
  - 안 보임 화면 값 `equipment_editor_module_layouts_v1`

## 가르지 못함 · tests/test_table_view_controls.py

- [ ] Streamlit 1.63 multiselect 는 같은 글자 둘 중 첫째로 돌아온다 — `DA2` 를 골라도 `DA` 로 걸렀다(병합 전 리뷰 재현). 겹친 선택지는 「표시명 (원본)」 으로 갈라 보인다. — `tests/test_table_view_controls.py::test_a_colliding_filter_label_still_filters_the_chosen_process`
  - 같음 「DA · DA (DA2) · WB」 차례 — options · multiselect
  - 같음 화면 값 `labelled_view_filter_공정` = `['DA2']`
  - 같음 화면 값 `visible_processes` = `['DA2']`
- [ ] 모든 값을 고른 거름(「Select all」)은 행을 하나도 줄이지 않는다 — 원본 RangeIndex 를 그대로 돌려준다. `.loc` 로 거른 일반 정수 Index 를 넘기면 행 추가가 열린 편집표가 `hide_index=True` 를 무시하고 머리 없는 인덱스 칸(「0」)을 맨 앞에 세웠다(E2E — 비가동 일정 「표에서 고치기」). — `tests/test_table_view_controls.py::test_a_filter_that_keeps_every_row_hands_back_the_original_range_index`
  - 같음 화면 값 `view_filtered` = `False`
  - 같음 화면 값 `view_index` = `RangeIndex`
- [ ] 원본 DA 가 없을 때 「DA」(= DA2)를 고른 뒤 DA 가 생기면 글자가 「DA (DA2)」 로 바뀐다 — 매 회차 세션에 다시 적지 않으면 브라우저가 옛 글자로 DA 를 되살렸다(2026-10-10 재검증). — `tests/test_table_view_controls.py::test_a_held_filter_value_keeps_its_value_when_its_text_changes_in_the_browser`
  - 같음 화면 값 `labelled_view_filter_공정` = `['DA2']`
  - 같음 화면 값 `visible_processes` = `['DA2']`
  - 같음 「DA (DA2)」 차례
- [ ] 선택지가 상한(`MAX_FILTER_OPTIONS`)을 넘는 칸은 다중선택을 세우지 않는다 — 그래도 다른 자리가 적어 둔 값(「비가동 일정 표에서 고치기」 의 설비명)은 그 값만으로 세워 거른다(리뷰 rs-b1y — 전에는 조용히 빠져 전체 표가 섰다). 지우면 칸이 사라진다. — `tests/test_table_view_controls.py::test_a_preset_filter_on_a_column_over_the_option_limit_still_filters`
  - 같음 화면 값 `visible_names` = `['EQ-007']`
  - 같음 「EQ-007」 차례 — options · multiselect
- [ ] 보이는 행이 바뀌면 편집표를 **새 위젯으로** 세운다 — 세션 칸만 지우면 브라우저가 옛 편집을 행 위치 그대로 다시 보내 다른 행에 붙는다(2026-09-29 2차 리뷰). 처음 그리는 회차에는 버릴 것이 없어 그대로다. — `tests/test_table_view_controls.py::test_changing_the_visible_rows_rebuilds_the_editor_but_the_first_render_does_not`
  - 같음 화면 값 `seen_editor_key` = `view_test_editor`
  - 같음 화면 값 `seen_editor_key` = `view_test_editor__g1`
- [ ] 고름과 적용이 갈리는 부르는 쪽(폼 밖 작은 편집표)은 편집표에 건 보기의 `filtered` 를 넘긴다 — 표지 · 잠김 풍선은 그것을 따르고, 고르기만 한 필터로 잠겼다고 말하지 않는다(UI-DAT-11). — `tests/test_table_view_controls.py::test_the_filter_mark_follows_the_applied_view_when_the_caller_passes_it` · 규칙 UI-DAT-11
  - 같음 「… · 필터」 (틀) — label
- [ ] 보기 설정은 접힘 줄이 아니라 「표 보기 ▾」 팝오버다(2026-11-09 사용자 보드 T5 — 부르는 쪽이 표 작업 줄 끝에 세운다). 필터가 걸린 동안은 단추 글 끝 표지 「필터」 와 풍선이 행 추가 · 삭제 잠김을 말하고, 표 위 · 아래에 설명 줄을 세우지 않는다(설계 규칙 UI-TXT-04). — `tests/test_table_view_controls.py::test_the_view_settings_are_a_popover_that_marks_a_filtered_table` · 규칙 UI-TXT-04
  - 안 보임 expander — expander
  - 끝이 같음 「-…」 (틀)
  - 같음 「… · 필터」 (틀) — label

## 가르지 못함 · tests/test_theme_fragment_run.py

- [ ] 앱 전체 회차와 프래그먼트 회차가 같은 팔레트다 — 본문 글자와 이벤트 칸의 풍선 스타일 모두. — `tests/test_theme_fragment_run.py::test_a_fragment_run_reads_the_theme_its_full_run_resolved`
  - 보임 「mode=… surface=…」 (틀) (소스 조각)
  - 보임 「background: …;」 (틀) (소스 조각)

## 가르지 못함 · tests/test_upeh_assumption_controls.py

- [ ] 조회기간이 바뀌어 고른 달이 선택지 밖이면 지우지 않고 새 값을 적는다. — `tests/test_upeh_assumption_controls.py::test_a_month_outside_the_new_options_gets_a_new_value_written`
  - 같음 화면 값 `upeh_assumption_start_month` = `202609`
  - 같음 화면 값 `upeh_assumption_end_month` = `202611`
  - 같음 화면 값 `result` = `(120, 202609, 202611, True)`
- [ ] (a percent enables the span and back to 100 turns it off) — `tests/test_upeh_assumption_controls.py::test_a_percent_enables_the_span_and_back_to_100_turns_it_off`
  - 같음 화면 값 `result` = `(110, 202608, 202612, True)`
  - 같음 화면 값 `result` = `(100, 202608, 202612, False)`
- [ ] 범위 밖 값은 가까운 끝으로 깎아 칸과 적용값이 같다 — 칸에 79 가 남은 채 적용값은 앞 값이던 어긋남(2026-10-27 표적 E2E)이 없다. — `tests/test_upeh_assumption_controls.py::test_a_percent_outside_the_range_is_clamped_and_shown_in_the_box`
  - 손으로 봄(위 문장으로)
- [ ] (a period without future months draws only the percent box) — `tests/test_upeh_assumption_controls.py::test_a_period_without_future_months_draws_only_the_percent_box`
  - 같음 화면 값 `result` = `None`
  - 보임 「이번 달 이후의 달이 없어」 — value · caption
- [ ] (at 100 percent the span is disabled and the assumption is off) — `tests/test_upeh_assumption_controls.py::test_at_100_percent_the_span_is_disabled_and_the_assumption_is_off`
  - 같음 「26.06 · 26.07 · 26.08 · 26.09 · 26.10 · 26.11 · 26.12」 차례 — options · selectbox
  - 같음 화면 값 `result` = `(100, 202606, 202612, False)`
  - 안 보임 「upeh_assumption_reset」 — button
  - 보임 「이 세션만」 — value · caption
- [ ] 칸을 비우고 Enter 하면 100%(꺼짐)다 — 최소값 80% 가 아니다(2026-10-27 표적 E2E). — `tests/test_upeh_assumption_controls.py::test_clearing_the_percent_box_turns_the_assumption_off_at_100`
  - 같음 화면 값 `result` = `(100, 202606, 202612, False)`
  - 안 보임 「upeh_assumption_reset」 — button
- [ ] 브라우저 쪽 계약 — 칸에 위젯 기본값도 범위도 싣지 않는다. — `tests/test_upeh_assumption_controls.py::test_the_browser_box_neither_fills_a_cleared_value_nor_holds_an_out_of_range_one`
  - 손으로 봄(위 문장으로)
- [ ] (the inverse button writes the value into the percent box) — `tests/test_upeh_assumption_controls.py::test_the_inverse_button_writes_the_value_into_the_percent_box`
  - 보임 「구간 안 단축 0 → UPEH ≥ 118%」 — value · caption
  - 안 보임 「test_upeh_inverse」 — button

## 공용 바탕 · admin_view

- [ ] 담아 둔 사건 알림도 마크 표지로 나간다 — 멈춘 화면에는 뒤 표지 자리가 없다. — `tests/test_data_error_mark.py::test_a_held_event_leaves_with_the_mark_before_the_page_stops` · 파일 단위 규칙 UI-NTF-08
  - 같음 「SB-14 · ST-20」 차례 — code · alert
- [ ] 채울 입력이 다른 화면에 있는 멈춤(재공 현황 주차별 가용대수 · 필요 단축 일정 Cut-off) — 자리에는 같은 마크뿐이고 길 안내는 Alarm 줄의 「그 화면으로」 다. `goto` 를 안 주면 이번 화면이다. — `tests/test_data_error_mark.py::test_a_mark_whose_input_lives_on_another_screen_sends_the_alarm_there` · 파일 단위 규칙 UI-NTF-08
  - 다름 「
import streamlit as st

from capa_simulation import alerts
from capa_simulation.components.data_error_mark import render_data_error

alerts.note_page("산출 결과", "calculation_result")
message = st.session_state.get(
    "message",
    "RQ_RUN_RATE의 값이 빈 기준이 있습니다: 2건, 예시 [202704]\n\n- 수율 탭에서 고치세요",
)
render_data_error(message, code="ST-20", tab="소요대수")
st.stop()
」 (소스 조각)
  - 같음 「표준 목표 · standard_target_capa」 차례 — page · href · alert
- [ ] 불러온 리비전이 없는 빈 상태는 마크가 아니라 회색 한 줄이고, 공식버전이 없으면 알림은 그 화면 코드의 사건 알림이 아니라 공식버전 없음 상태 알림 `SC-01` 하나다(확인 단계 · 「그 화면으로」 시나리오 관리 › Capa 시나리오) — 화면이 머리를 붙였어도 같다(카드 p1-no-revision · 2026-11-14 물음 보드 decided 5). 시나리오가 하나도 없는 저장소는 회색 줄은 같고 알림이 그 갈래(「그 화면으로」 시나리오 관리 › DB 등록)다(물음 보드 seed (nopub)). — `tests/test_data_error_mark.py::test_a_missing_official_is_a_grey_line_and_the_one_missing_official_alert` · 파일 단위 규칙 UI-NTF-08
  - 보임 「capa-empty-state」 — body · html
  - 보임 「공식버전 없음」 — body · html
- [ ] 공식버전은 있는데 이 세션이 안 불러온 빈 상태는 공식버전 없음이 아니다 — 그 화면 코드의 확인 단계 사건 알림(「새로고침하면 공식버전을 엶」)이고 「그 화면으로」 는 없다. — `tests/test_data_error_mark.py::test_a_screen_that_has_not_loaded_the_official_keeps_its_own_check_alert` · 파일 단위 규칙 UI-NTF-08
  - 같음 「ST-20 · check · event」 차례 — code · level · kind · alert
  - 같음 「불러온 시나리오 없음 — 새로고침하면 공식버전을 엶」 — short · alert
  - 같음 「불러온 시나리오가 없어 볼 것이 없음」 — cause · alert
  - 안 보임 「tab」 (소스 조각) — alert
- [ ] 자리에는 마크 · 「Alarm 확인 필요」 뿐이고(상자 · 글 없음) 오류 글은 오류 단계 사건 알림으로 간다 — 같은 글이면 같은 id(회차마다 다시 그려도 알림창 한 번), `keep` 은 Alarm 줄을 지키라는 표지다. — `tests/test_data_error_mark.py::test_the_mark_stands_alone_and_the_text_goes_only_to_the_alert` · 파일 단위 규칙 UI-NTF-08
  - 안 보임 error — error
  - 안 보임 warning — warning
  - 안 보임 info — info
  - 안 보임 caption — caption
  - 같음 「ST-20 · event · error」 차례 — code · kind · level · alert
  - 같음 「RQ_RUN_RATE의 값이 빈 기준이 있습니다: 2건, 예시 [202704]」 — short · alert
  - 끝이 같음 「- 수율 탭에서 고치세요」 — full · alert
  - 같음 「데이터 때문에 화면을 그리지 못함」 — cause · alert
  - 앞이 같음 「page-」 — id · alert
  - 같음 「계산을 멈췄습니다.」 차례
- [ ] 마크와 표지가 한 칸이라 프래그먼트 · 팝업 본문의 이벤트 칸 자리 수가 갈래마다 같다(AGENTS 9장) — 스타일만 든 `st.html` 을 쓰지 않는다. — `tests/test_data_error_mark.py::test_the_mark_writes_no_event_slot_so_a_fragment_keeps_its_count` · 파일 단위 규칙 UI-NTF-08
  - 보임 「capa-data-error-mark」 — body · html
  - 보임 「data-capa-alerts」 — body · html
  - 보임 「<div」 (소스 조각) — body · html

## 공용 바탕 · data_error_mark

- [ ] 빈 디스크로 뜬 운영 서버 — 어느 화면도 예외 · 「데이터 Error」 마크 없이 서고, 리비전으로 본문을 그리는 화면은 회색 「공식버전 없음」 한 줄이다. 어느 화면을 열어도 시드 시나리오 · 공식이 생기지 않는다. 알림은 어느 화면이 내도 공식버전 없음 `SC-01` 의 「시나리오 없음」 갈래 한 줄이고 (목록 관리에서 고를 시나리오가 없다) 「그 화면으로」 는 시나리오 관리 › DB 등록이다 — 시나리오 관리 탭이 내는 것과 같은 줄이다(2026-11-14 물음 보드 seed (nopub)). — `tests/test_application_bootstrap.py::test_every_screen_of_an_empty_operational_server_stands_without_a_seed`
  - 보임 「capa-empty-state」 (조건부) — body · html
  - 보임 「공식버전 없음」 (조건부) — body · html
- [ ] (streamlit session activates seed on first start) — `tests/test_application_bootstrap.py::test_streamlit_session_activates_seed_on_first_start`
  - 같음 「`True`」 — value · markdown
- [ ] 생산 계획 화면 덩이 `load_conversion/error`(`mark` + `outside_tabs`)는 탭 줄 앞 화면째 멈춤 마크만 뜬다 — 셋째 표본 b3(수율 표만 멈춤)의 수율 탭 마크는 그 탭 몫이라 덩이 없음(새 서버 화면 덩이도 화면째 멈춤에만 선다). 나무를 걸을 때 둘러싼 `st.tabs` 탭 이름표가 잎에 실린다(12차 h02). — `tests/test_fp_screen_capture.py::test_a_page_stop_mark_spec_skips_the_marks_inside_tabs`
  - 같음 「수율」 차례
- [ ] 구획 머리 캡션(Admin 표시순서 · 라인 그룹 · Proc Rename)은 사람 글 막음(`literal_markdown` 역빗금)을 걷어 뜬다 — 메모 없는 웹 저장이 출처에 적는 「웹 직접 편집 · 기준 정보/설비대수」 처럼 구두점이 든 출처 · 메모도 새 서버 꾸밈 없는 글과 같다. — `tests/test_fp_screen_capture.py::test_a_section_caption_is_read_without_the_markdown_escapes`
  - 손으로 봄(위 문장으로)
- [ ] 공정 Capa 상세 산출 근거 달 덩이(`kept`)는 화면이 그 달을 그렸을 때만 선다 — 축 밖 달이면 화면이 첫 달로 물러서 세션 칸을 덮고 첫 달 카드를 그리므로 그 달 덩이가 아니다(새 서버도 축 달만 싣는다 — 사내 DB 축이 합성 표본 달을 다 덮지 못해도 거짓 빨강이 아니게). — `tests/test_fp_screen_capture.py::test_an_evidence_month_the_screen_fell_back_from_is_absent`
  - 손으로 봄(위 문장으로)
- [ ] (capture screens) — `tests/test_fp_screen_capture.py::test_capture_screens`
  - 손으로 봄(위 문장으로)
- [ ] VOC 글 상자(`expanders` — 이름표 갈래 아님)가 하나도 없으면 덩이 없음이다 — 새 서버도 글이 없으면 싣지 않고, 「아직 올라온 글이 없습니다.」 는 요약 덩이 몫이다. — `tests/test_fp_screen_capture.py::test_no_voc_post_box_is_no_block`
  - 손으로 봄(위 문장으로)
- [ ] 「Static 대비 일정」 회색 한 줄(`gap.lines` — `texts` + `absent_if_none`)은 든 글이 없으면 덩이 없음이다(새 서버는 줄이 없으면 키를 두지 않는다). 든 글이 있으면 그린 차례 글 덩이. — `tests/test_fp_screen_capture.py::test_the_grey_line_spec_stands_only_when_a_line_stands`
  - 손으로 봄(위 문장으로)
- [ ] HOME 설정 「주요 Case」 의 슬롯 1 공식버전 줄은 사람 글 막음(`literal_markdown` 역빗금)을 걷어 뜬다 — 공식안 이름에 구두점(「26.11」 · 「(DEMO-SIM-2644)」)이 있어도 새 서버 꾸밈 없는 글과 같다. — `tests/test_fp_screen_capture.py::test_the_latest_official_line_is_read_without_the_markdown_escapes`
  - 손으로 봄(위 문장으로)
- [ ] 입력 비가동 저장 이력 표(`in_expander`)는 「저장 이력 n건」 펼침 안 표다 — 빈 이력은 표 대신 캡션이라 본문 표 수가 줄어도 자리 어긋남(화면째 멈춤)이 아니라 덩이 없음이다. 머리 캡션 덩이(`outside_expander`)는 그 펼침 안 캡션을 섞지 않는다. 두 덩이는 새 앱과 짝이 없어(입력 비가동이 설비 시나리오마다 따로) 등록표에 없고, 이 시험이 두 찾는 법을 붙든다. — `tests/test_fp_screen_capture.py::test_the_manual_downtime_history_is_found_in_its_expander`
  - 같음 「버전」 차례 — columns
- [ ] `pending` 덩이(호기 없는 Space 「연결 대기」 — 12차 e02)는 지금 `render_pending_source` 가 그리는 제목 마크다운(「:material/pending:」) 글 · 그 풍선 · 바로 뒤 점선 자리 html 의 글 마디다. 자리가 없으면 덩이 없음. — `tests/test_fp_screen_capture.py::test_the_pending_source_reads_the_heading_its_help_and_the_slot`
  - 같음 「Space 현황 · 들어올 값 · 설비 운영 DB 연결 대기」 차례 — values
- [ ] 제약 시뮬레이션 「개조 일정」(`or_caption`)은 차수 줄이 서면 그 줄들, 넣을 차수가 없으면 바로 뒤 빈 상태 캡션 하나를 뜬다(새 서버 `empty` 글과 맞댐). 줄 뒤에 선 캡션은 받지 않는다. — `tests/test_fp_screen_capture.py::test_the_schedule_list_takes_the_empty_caption_when_no_batch_stands`
  - 손으로 봄(위 문장으로)
- [ ] 가용설비 「분류별 내역 › 호기 목록」(`gap.units`)이 서지 않는 회차(넷째 표본 — 공식버전이 없어 Static 이 비고 범위가 빔 · 「표시할 값이 없습니다.」)에 같은 회차 본문 첫 표 — 숨은 회차에도 그리는 Preference 「입력 비가동」 표 — 를 집지 않는다(12차 h01: 10차부터의 지문 실패 1 은 그 오집음이었다). 호기 목록이 서면 그 표를 집는다. 거르는 열이 지금 `_unit_table` 열인지는 `tests/test_fp_tools.py` 가 본다. — `tests/test_fp_screen_capture.py::test_the_unit_list_spec_does_not_take_the_hidden_preference_table`
  - 손으로 봄(위 문장으로)

## 공용 바탕 · literal_markdown

- [ ] `st.badge` 는 라벨의 `[`·`]` 를 스스로 막는다 — `literal_markdown` 으로 감싸면 `\[` 가 한 번 더 막혀 「설비 시나리오 · \[가정\] 10월 증설안」 으로 역슬래시가 보였다(2026-10-26 E2E). 다른 구두점은 그대로 막는다(`*증설*` 이 기울임이 되지 않게). — `tests/test_literal_markdown.py::test_a_badge_label_shows_brackets_without_a_backslash`
  - 같음 「[가정] 10월 \*증설\*안」
  - 같음 「:blue-badge[\[가정\] 10월 \*증설\*안]」 — value · markdown
- [ ] 값 글 자리 둘 — `"push"` 는 표지 칸 + 미는 서식을 한 캡션에 싣고(시나리오 복제 · 필요 단축 일정 — 이벤트 칸을 쓰지 않는다) 맨 `<` 를 글자로 바꾼다. 막은 물결표와 배지 지시문은 그대로다(시나리오 복제 — 2026-11-11 보드 D1 로 오른쪽 맞춤 칸 꼴에서 옮김). `"after"` 는 앞 칸 바로 뒤 맨 캡션이다(Proc Rename 표지). 값이 없으면 둘 다 아무것도 그리지 않는다 — 줄에 빈 칸이 남지 않는다. — `tests/test_profile_caption.py::test_row_values_keep_their_two_places` · 파일 단위 규칙 UI-CON-04
  - 같음 「<style>[data-testid="stElementContainer"]:has(.capa-row-value){margin-left:auto}</style>」 (소스 조각)
  - 같음 「보유 공정 밖 표시명 1건 · 표지 풍선」 차례 — value · help
- [ ] 제목과 공용 버전 줄은 한 가로 칸의 두 칸이다(2026-11-08 사용자 그림 메모 g18) — 제목 풍선은 제목에, 버전 줄은 `profile_version_caption` 글(출처는 막힌 글)이다. 칸이 좁으면 줄을 바꾼다. — `tests/test_profile_caption.py::test_the_heading_puts_the_version_line_beside_the_title` · 파일 단위 규칙 UI-CON-04
  - 보임 「profile_heading_demo_threshold」 (소스 조각)
  - 보임 「profile_heading_demo_advance」 (소스 조각)
  - 같음 「#### :material/rule: 확보율 판정 기준」 — value
  - 같음 「판정 기준 풍선」 — help
- [ ] 제목 줄 값 글(2026-11-09 사용자 보드 T2 — 가용설비 결과 제목 줄)은 제목과 한 가로 칸이고 값 글은 한 덩이로 줄 오른쪽 끝에 밀린다(`"push"` — 좁으면 통째로 다음 줄, 2026-11-11 보드 D1). 줄 칸 key · 글자 밑줄 맞춤은 공용 버전 줄과 같고 풍선은 값 글에 있다. — `tests/test_profile_caption.py::test_the_heading_value_sits_at_the_right_end_of_the_title_row` · 파일 단위 규칙 UI-CON-04
  - 같음 「#### 주차별 설비 현황」 — value
  - 같음 「값 풍선」 — help
- [ ] 두 글을 글자 밑줄에 맞추는 규칙은 버전 줄과 한 마크다운에 실린다(이벤트 칸을 쓰지 않는다). 그 캡션은 HTML 을 받으므로 사람 글의 `<` 는 `literal_markdown` 이, 앱 글의 맨 `<` 는 글자 참조가 막아 태그로 읽히지 않는다. — `tests/test_profile_caption.py::test_the_version_line_carries_its_baseline_rule_without_raw_html` · 파일 단위 규칙 UI-CON-04
  - 같음 「<style>[class*="st-key-profile_heading_"]{align-items:baseline}</style>」 (소스 조각)
- [ ] `style=` 은 그 구획의 다른 칸에 거는 서식이다 — 팝업 본문(HOME 설정)은 스타일만 든 `st.html` 을 쓸 수 없어(이벤트 칸) 버전 줄 캡션 끝에 `<style>` 로 함께 싣는다. 본문 칸이 하나 더 서지 않는다. — `tests/test_profile_caption.py::test_the_version_line_carries_the_section_style_too` · 파일 단위 규칙 UI-CON-04
  - 손으로 봄(위 문장으로)
- [ ] 보드 답 Q14 (가) — 기준선은 그때 현재 일정 기준(처음 Static)을 남기고, 전환을 설비 마스터로 바꿔도 진척 비교는 그 기준선과 같은 기준(Static)의 계획과 견준다. 요약 기준선 칸에 기준 한 마디, 기준 값 글도 보이는 계획의 기준이다. — `tests/test_shortening_progress_tab.py::test_a_baseline_keeps_its_basis_and_is_compared_on_that_basis`
  - 같음 화면 값 `equipment_shortening_basis_v1` = `Static`
  - 같음 「Static」
  - 보임 「현재 일정 기준 Static — 이 기준으로 견줌(전환은 설비 마스터)」 — selectbox · button_group · sidebar
  - 보임 「Static 역산 가용(환산) · 오늘」 — value · caption · selectbox · button_group · sidebar
  - 보임 「<b>… 0</b>」 (틀) (소스 조각) — selectbox · button_group · sidebar
- [ ] 기준선 이름은 사람이 적은 글이다 — 저장 알림·같은 이름 거절·「기준선 지우기」 확인 글·지움 알림은 마크다운(결과 알림 원문·캡션)이라 「10/01~10/07 기준~A」 의 물결표 짝이 지움선이 되지 않게 막는다(E2E 2026-10-26). 진척 비교 선택 상자 라벨은 글자 그대로라 손대지 않는다. — `tests/test_shortening_progress_tab.py::test_a_baseline_name_with_tildes_reads_as_written_in_the_notices_and_the_delete_caption`
  - 보임 「기준선을 저장했습니다」
  - 보임 「같은 이름의 기준선이 이미 있습니다」
  - 보임 「기준선을 지웠습니다」 — button · checkbox · selectbox · label
- [ ] (a duplicate name is refused and a baseline is deleted only when confirmed) — `tests/test_shortening_progress_tab.py::test_a_duplicate_name_is_refused_and_a_baseline_is_deleted_only_when_confirmed` · 규칙 UI-NTF-03
  - 보임 「같은 이름의 기준선이 이미 있습니다」
  - 안 보임 「같은 이름」 — value · warning
  - 보임 「「정말 지웁니다」를 체크한 뒤」 — button · selectbox
  - 보임 「기준선을 지웠습니다 — 「같은 이름」」 — button · checkbox · selectbox · label
  - 같음 「-」 — value · selectbox · button · checkbox · label
  - 같음 「비교 안 함」 차례 — options · selectbox · button · checkbox · label
  - 안 보임 「shk-prog」 — button · checkbox · selectbox · label
- [ ] 이행 지연 — 기준선의 목표 Qual 이 지났는데 설비 마스터 Qual 이 끝나지 않은 당긴 호기. 진척 보드 아래 목록, 보드의 「이행 지연」 칸, 그 진척 카드 머리·호기 줄의 「지연」 표지가 선다. 담당자는 줄 옆 글과 풍선이다. — `tests/test_shortening_progress_tab.py::test_a_past_baseline_target_without_a_finished_qual_is_flagged_as_delayed`
  - 보임 「이행 지연 1대 — 기준선 목표 Qual 이 지났는데 Qual 미완료」 — label · status · selectbox
  - 보임 「>지연 1대</span>」 — selectbox
  - 보임 「>지연</span>」 — selectbox
  - 보임 「담당 샘플 담당자」 — selectbox
  - 보임 「기준선 대비」 — columns · value · dataframe · selectbox
  - 보임 「이행 지연」 — columns · value · dataframe · selectbox
- [ ] 기준선 저장 → 목록에 뜸 → Qual 을 당기고 늦춘 저장 → 고르면 두 줄 카드·요약·CSV. — `tests/test_shortening_progress_tab.py::test_a_saved_baseline_is_listed_and_compares_two_lanes_per_unit`
  - 보임 「기준선을 저장했습니다 — 「9월 정기」」
  - 같음 「9월 정기」
  - 같음 「shortening-test」
  - 같음 「… 기준선」 (틀) — value
  - 같음 「-」 — value · selectbox
  - 보임 「진척 비교 요약」 — selectbox
  - 안 보임 「계획 · LOB 요약」 — selectbox
  - 보임 「<div class="shk-prog-label">…」 (틀) (소스 조각) — selectbox
  - 같음 「-5」 — selectbox
  - 같음 「7」 — selectbox
  - 같음 「개선」 — selectbox
  - 같음 「악화」 — selectbox
  - 보임 「일 줄임</span>」 — selectbox
  - 보임 「일 늘어남</span>」 — selectbox
  - 보임 「확보 −5일」 — selectbox
  - 보임 「확보 +7일」 — selectbox
  - 안 보임 「shk-prog」 — selectbox
  - 보임 「계획 · LOB 요약」 — selectbox
- [ ] 기준선은 다섯 목표만 얼린다 — 직접 넣은 다섯 밖 목표(115%)로 저장해도 얼린 표는 다섯이고, 그 목표로 진척 비교를 고르면 견주지 않고 빈 결과 한 줄(까닭은 풍선)이다. 빈 기준선과 견주면 지금 호기가 모두 「신규 필요」 로 읽힌다(2026-11-11 사용자 고칠 것 Q2-26 — 답 밖, 지금 꼴과 가까운 쪽). 다섯 가운데 하나로 돌아가면 다시 견준다. — `tests/test_shortening_progress_tab.py::test_a_typed_target_outside_the_five_is_not_compared_with_a_baseline`
  - 안 보임 「진척 비교 요약」 — selectbox
  - 안 보임 「shk-prog」 — selectbox
  - 안 보임 「계획 · LOB 요약」 — selectbox
  - 같음 「기준선에 목표 115% 결과가 없습니다.」 — value · caption · selectbox
  - 안 보임 「equipment_shortening_progress_csv」 — download_button · selectbox
  - 보임 「진척 비교 요약」 — selectbox
- [ ] 기준선을 저장한 뒤 당긴 호기 하나의 설비명을 **통째 저장**(엑셀 · CSV 처럼 이름 지도 없이) 으로 바꿨다. 지운 호기와 새 호기로 들어가 호기 키가 새것이라 이을 근거가 없다 — 옛 이름 줄은 「해소」, 새 이름 줄은 「신규 필요」로 갈리고, 진척 비교가 그 가능성을 한 줄로 알려야 한다. — `tests/test_shortening_progress_tab.py::test_a_unit_renamed_after_the_baseline_is_flagged_as_a_possible_rename` · 규칙 UI-TXT-01
  - 같음 「해소」 — selectbox
  - 같음 「신규 필요」 — selectbox
  - 보임 「이름을 바꿨거나」 — help · caption · selectbox · value
  - 안 보임 「이름을 바꿨거나」 — value · caption · selectbox
  - 보임 「모듈 묶음이 갈라지거나」 — help · caption · selectbox · value
  - 안 보임 「한 줄로 잇습니다」 — help · caption · selectbox · value
  - 보임 「기준선과 견줌」
  - 보임 「이름을 바꿨거나」
  - 안 보임 「:material/」
- [ ] 기준선을 저장한 뒤 화면의 이름 바꾸기(이름 지도를 실은 저장 — 호기 키가 그대로)로 바꾼 호기는 지금 이름 한 줄이고 CSV 끝 칸과 「진척 보고」 가 그때 이름을 싣는다. 줄 수와 일수는 바꾸기 전과 같고 이름 바꿈 의심 표지가 서지 않는다. — `tests/test_shortening_progress_tab.py::test_a_unit_renamed_in_the_app_after_the_baseline_stays_one_row`
  - 안 보임 「이름 바꿈 의심」 — value · caption · selectbox
  - 보임 「기준선 호기」
- [ ] 결과 보드 여쭘-4 a — 기준선과 지금 사이에 한 시점만 Static 기준의 남는 호기(현재 일정 없음)인 호기는 진척이 아니라 범위 바뀜이다. 카드 배지 「기준 바뀜」, 요약 호기 변동 「기준 바뀜 1」 과 합계 칸 「기준 바뀜 1대(현재 n일) 빼고 견줌」 이고, 합계 · 증감 · 개선/악화는 그 호기를 빼고 견준다(나머지는 같은 계획이라 「변동 없음」). 「이번 주 값 넣기」 의 화면 합계는 진척 비교와 상관없이 그대로다. — `tests/test_shortening_progress_tab.py::test_a_unit_whose_static_spare_side_changed_since_the_baseline_reads_as_a_basis_change`
  - 같음 「Static」 — session_state
  - 같음 화면 값 `shortening_cumulative_screen_total_v1` = `plain_total`
  - 같음 「기준 바뀜」 — selectbox
  - 같음 「」 — selectbox
  - 보임 「>기준 바뀜</span>」 — selectbox
  - 보임 「기준 바뀜 1대(현재 …일) 빼고 견줌」 (틀) — selectbox
  - 보임 「<b>… 0</b>」 (틀) (소스 조각) — selectbox
  - 보임 「<span class="shk-kpi-value">…일</span>」 (틀) — selectbox
- [ ] 빈 이름도 이름 칸이 까닭인 거절이다 — 팝오버 폼 위 오류 + 알림창(`FL-04`)이고, 고칠 입력이 없는 거절(머리 밑 칸 · 경고 상자)로 가지 않는다. — `tests/test_shortening_progress_tab.py::test_an_empty_name_is_refused_beside_the_name_field_and_in_the_alert_popup`
  - 보임 「기준선 이름을 적어 주세요」 — value · error
  - 같음 「FL-04」 차례 — code · error · value
  - 안 보임 warning — warning
- [ ] RawData 제출·Space 배치 대기는 편집본(buffer)에만 쌓이고 계산은 저장본 사본만 읽는다 — 화면의 계획이 그대로이니 기준선 저장도 막지 않는다(막으면 원치 않는 공용 리비전을 강요한다). — `tests/test_shortening_progress_tab.py::test_an_unsaved_equipment_edit_does_not_block_saving_a_baseline`
  - 같음 「기준선 이름」 — label · text_input
  - 안 보임 「설비 편집」 — value · info
- [ ] 2026-11-20 사용자 요청(요약 값 아래 회색 설명 줄 · 공정 카드 범례 줄을 Guide 로)을 같은 꼴 전체로 — 진척 비교의 합계 칸은 라벨 · 값 · 막대와 합계에서 뺀 몫 줄(있을 때만)만이고, 두 줄 카드의 호기 줄 위 범례 글도 없다(호기가 없는 카드의 빈 글 위 포함). 걷은 뜻은 Guide 「진척 비교」 의 요약 · 카드 줄이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02 · PRC-01). 기준선 칸의 출처 줄은 값이라 그대로다. — `tests/test_shortening_progress_tab.py::test_the_progress_view_has_no_unit_legend_or_total_note_and_the_guide_says_them` · 규칙 UI-TXT-01, UI-TXT-02
  - 보임 「진척 비교 요약」 — selectbox
  - 보임 「class="shk-prog-unit"」 (소스 조각) — selectbox
  - 끝이 같음 「 빼고 견줌」 — selectbox
  - 안 보임 「shk-units-legend」 — selectbox
  - 안 보임 「호기마다 두 줄」 — selectbox
  - 안 보임 「칸은 달」 — selectbox
  - 안 보임 「점선은 오늘」 — selectbox
  - 안 보임 「오른쪽은 기존」 — selectbox
  - 안 보임 「당긴 호기의 합」 — selectbox
  - 안 보임 「지금 맞댄 공정」 — selectbox
  - 안 보임 「목표 110% ·」 — selectbox
  - 보임 「현재 일정 기준 」 — selectbox
  - 보임 「그날 오늘 」 — selectbox
  - 보임 「class="shk-empty"」 (소스 조각)
  - 안 보임 「shk-units-legend」
  - 안 보임 「호기마다 두 줄」
- [ ] 같은 이름 거절 알림은 적은 이름을 글자 그대로 싣는다 — 예외 글을 `bootstrap_error_message`(물결표만 막는다)로만 넘기면 별표가 기울임·굵게, `[안내](…)` 가 누를 수 있는 링크가 됐다(2026-10-27 E2E). 저장소 예외는 이름을 속성으로도 싣고 화면이 `literal_markdown` 으로 다시 짓는다. — `tests/test_shortening_progress_tab.py::test_the_same_name_refusal_shows_the_name_as_written`
  - 보임 「기준선을 저장하지 않았습니다 — …」 (틀)
- [ ] 샘플 fleet 은 합성값이라 공용 기록으로 남기지 않는다 — 팝오버에는 표지 한 마디와 꺼진 단추만 두고 까닭은 그 단추 풍선이다(검수표 11/02 equip-44 와 같은 꼴). — `tests/test_shortening_progress_tab.py::test_the_sample_fleet_cannot_be_saved_as_a_baseline`
  - 다름 「기준선 이름」 — label · text_input
  - 안 보임 「기준선을 저장하지 않습니다」 — value · info
  - 보임 「샘플 데이터를 보는 중이라 기준선을 저장하지 않습니다」 — help · button · label
- [ ] 「기준선 저장」 팝오버 머리에 설명 글을 두지 않는다 — 무엇을 얼려 남기고 고칠 수 없다는 말은 저장 단추 풍선이다(누르기 전에 보인다). — `tests/test_shortening_progress_tab.py::test_the_save_popover_has_no_head_note_and_the_button_says_what_it_freezes`
  - 같음 「지금 계획의 다섯 목표 결과(호기별 필요 · 확보 시점과 단축일수)를 그대로 얼려 모든 사용자의 「진척 비교」 목록에 남깁니다. 저장한 기준선은 고칠 수 없습니다.」 — help
  - 보임 「고칠 수 없습니다」
  - 안 보임 「그대로 얼려」 — value · caption
- [ ] 「비교 안 함」 이 기본이고 그때는 진척 비교를 하나도 그리지 않는다 — 기존 화면 그대로. — `tests/test_shortening_progress_tab.py::test_without_a_baseline_the_tab_is_the_plain_view_with_a_save_entry`
  - 같음 「진척 비교」 — label · selectbox
  - 같음 「-」 — value · selectbox
  - 같음 「비교 안 함」 차례 — options · selectbox
  - 안 보임 「shk-prog」
  - 안 보임 「진척 비교 요약」
  - 보임 「부족 공정」
  - 보임 「계획 · LOB 요약」
  - 안 보임 「equipment_shortening_progress_csv」 (소스 조각) — download_button
  - 같음 「… 기준선」 (틀) — value
- [ ] 그물이 실제로 걸리는지 — 막지 않은 이름은 잡고, 막은 이름·마크다운이 아닌 요소는 지나간다. — `tests/test_tilde_names_pages.py::test_the_net_sees_a_bare_name_on_a_markdown_element`
  - 보임 「시뮬~가정~A」
  - 앞이 같음 「Expandable.label:」
  - 보임 「B~안~2」

## 공용 바탕 · process_labels

- [ ] 조회기간에 확보율을 낼 공정이 없어 계획 앞에서 멈춘 회차도 두 모드가 `CS-05` 를 낸다(`active` 거짓 — 공정이 빈 범위라 앞 회차 줄은 알림 칸이 「범위 바뀜」 으로 닫는다). 그 회차에 표지가 오지 않으면 앞 줄이 「지금도 있음」 으로 남는다. — `tests/test_manual_downtime_pages.py::test_a_screen_without_a_process_closes_the_entered_downtime_alert`
  - 보임 「조회기간에 확보율을 낼 공정이 없습니다.」
- [ ] 설비 일정이 서지 않아 계획 앞에서 멈춘 회차는 입력 비가동 알림 `CS-05` 를 「해소」(`active` 거짓 하나)로 낸다 — 두 모드가 `render_equipment_plan` 바로 뒤 한 자리에서 부르고 계획이 없으면 조건도 없다(필요 단축 일정 `RS-05` 의 멈춘 회차 꼴). — `tests/test_manual_downtime_pages.py::test_a_stopped_constraint_screen_closes_the_entered_downtime_alert`
  - 안 보임 metric — metric
- [ ] (process capa detail draws the entered row and names it) — `tests/test_manual_downtime_pages.py::test_process_capa_detail_draws_the_entered_row_and_names_it` · 규칙 UI-TXT-01
  - 안 보임 「월별 비가동대수(입력)」
  - 안 보임 「입력 비가동 반영」
  - 보임 「월별 비가동대수(입력)」
  - 보임 「입력 비가동 반영(」
  - 안 보임 「비가동대수에 넣었습니다」
  - 보임 「③ 비가동대수에 넣었습니다(⑤ 첫 줄」
- [ ] 호기 일정이 없는 공정(기존보유만)은 ④ · ⑤ 가 서지 않아 입력 줄이 ③ 끝에 선다 — 닫는 알림도 그 자리를 가리킨다(2026-10-27 리뷰 nit). — `tests/test_manual_downtime_pages.py::test_process_capa_detail_points_to_the_downtime_section_when_there_are_no_units`
  - 보임 「월별 비가동대수(입력)」
  - 보임 「③ 비가동대수에 넣었습니다(③ 끝 줄」
  - 안 보임 「⑤ 첫 줄」
- [ ] 「개조 일정」 모드도 같은 함수 · 같은 범위 · 같은 내용으로 `CS-05` 를 낸다 — 모드를 바꿔도 같은 알림이라 다시 뜨지 않는다. 출처 띠 끝에는 「입력 비가동 반영(…)」 이 없다(2026-11-09 보드 c-schedule-head · 2026-11-10 보드 Q-4). — `tests/test_manual_downtime_pages.py::test_the_schedule_mode_raises_the_same_entered_downtime_alert`
  - 안 보임 「입력 비가동 반영」
- [ ] 브라우저는 고른 글자 `X` 를 들고 있다. `X` 가 빠진 회차에 그 값이 표시명 `X` 인 `A` 로 읽히면 안 된다 — 첫 회차에 선택이 비고 서버가 그 사실을 브라우저에 적어 보낸다(`set_value`). — `tests/test_process_rename.py::test_a_held_original_that_leaves_the_options_is_dropped_not_swapped` · 파일 단위 규칙 UI-DAT-10
  - 같음 「B · X · X (A)」 차례 — options
  - 같음 화면 값 `stale_choice` = `['X']`
  - 같음 화면 값 `stale_choice` = `[]`
- [ ] (a board pick highlights that process and renews the table key) — `tests/test_shortening_board.py::test_a_board_pick_highlights_that_process_and_renews_the_table_key`
  - 같음 화면 값 `test_highlight` = `None`
  - 같음 화면 값 `equipment_shortening_highlight_v1` = `('DEMO_B', HIGHLIGHT_FROM_BOARD)`
  - 같음 화면 값 `test_highlight` = `ShorteningHighlight('DEMO_B', HIGHLIGHT_FROM_BOARD)`
  - 같음 화면 값 `equipment_shortening_board_generation` = `1`
  - 같음 화면 값 `equipment_shortening_board_generation` = `2`
  - 안 보임 화면 값 `equipment_shortening_highlight_v1`
- [ ] 강조 카드는 표 아래 화면 밖이다 — 줄을 고른 회차에 한 번만 그 카드로 굴린다(설계 규칙 UI-NAV-01). 다음 회차 · 다른 길로 건 강조는 스크롤을 움직이지 않는다(UI-PRF-03). — `tests/test_shortening_board.py::test_a_board_pick_scrolls_to_the_card_once` · 규칙 UI-NAV-01, UI-PRF-03
  - 같음 「equipment_shortening_highlight_notice」 — notice
- [ ] (a malformed highlight is ignored) — `tests/test_shortening_board.py::test_a_malformed_highlight_is_ignored`
  - 같음 화면 값 `test_highlight` = `None`
- [ ] 맞대지 못한 공정은 카드가 없다 — 굴릴 곳이 없고 표지도 남기지 않는다. — `tests/test_shortening_board.py::test_a_pick_without_a_card_does_not_scroll`
  - 손으로 봄(위 문장으로)
- [ ] Space 「필요 단축」 보기의 「필요 단축 일정에서 이 공정 보기」 가 적는 출처(2026-10-24). 배지 글이 없으면 `current_highlight` 가 그 강조를 말없이 버린다. — `tests/test_shortening_board.py::test_a_space_highlight_is_kept_with_its_own_badge`
  - 같음 「Space 도면에서 연 공정」
  - 같음 화면 값 `test_highlight` = `ShorteningHighlight('DEMO_A', 'space')`
- [ ] 접는 보드는 인자로만 켠다(필요 단축 일정 — 그림 메모 g03 「접고 펼 수 있게, 기본은 접힘」). 켜면 테 두른 칸 대신 처음 접힌 기억 상자이고 제목 줄 · 읽는 법 풍선이 따로 서지 않는다. 끄면 지금 꼴(테 두른 칸 + 제목 풍선) 그대로다. 접혀 있어도 상자 안 칸은 돌아 카드 차례가 같다. — `tests/test_shortening_board.py::test_the_board_folds_only_when_asked_and_keeps_the_same_order`
  - 수 status = `1` (조건부) — status · label
  - 같음 화면 값 `board_order` = `['DEMO_A', 'DEMO_B']`
  - 같음 「카드 차례」 selectbox `BOARD_ORDER_KEY` — label · selectbox
- [ ] 신규(추가N) 줄의 단축일수·담당자 없는 칸은 「None」 글자가 아니라 「—」 다(이행 지연 표와 같다). — `tests/test_shortening_board.py::test_the_imminent_table_draws_empty_cells_as_a_dash_like_the_delayed_table`
  - 같음 「—」 — placeholder · dataframe
  - 수 dataframe = `1` — value · dataframe
  - 같음 「DEMO 담당」 — value · dataframe
- [ ] DB 새 판은 DB 마다 코드가 따로다(`GL-02` 시뮬레이션 · `GL-06` 설비 — 한 코드면 화면을 옮길 때마다 지문이 바뀐다). 자리에는 그리지 않고, 새 판이 아니면 「없음」 표지다. — `tests/test_state_alerts.py::test_a_database_ahead_of_the_code_is_a_state_alert_per_database` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 안 보임 warning — warning
  - 같음 「GL-02 · GL-06」 차례 — code · alert
  - 같음 「시뮬레이션 DB가 코드보다 새 버전(DB 99 · 코드 41) — 최신 배포를 다시 적용」 — short · alert
  - 앞이 같음 「설비 DB가 이 코드보다 새 버전입니다(DB 50 · 코드 33)」 — full · alert
- [ ] `goto` 셋째 칸은 그 화면의 표(기준 정보 종류 단추 글)다 — 줄의 화면 칸이 「화면 › 표」 가 되고 「그 화면으로」 가 그 단추까지 누른다. 두 칸이면 지금처럼 화면만 연다. 빈 칸 멈춤의 표는 여기로 온다(`page_bootstrap.calculation_stop_notice`). — `tests/test_state_alerts.py::test_a_goto_with_a_table_opens_that_table_on_the_other_screen` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 같음 「기준 정보 · reference_data · 효율」 차례 — page · href · tab · alert
  - 같음 「기준 정보 · reference_data · 소요대수」 차례 — page · href · tab · alert
- [ ] 줄 차례가 바뀌어 편집을 버린 회차는 사건 알림 `ST-09`(조치 필요)로 한 번 알리고, 자리에는 그리지 않는다. 버린 것이 없는 회차도 이벤트 칸 한 자리(빈 스타일)를 쓴다. — `tests/test_state_alerts.py::test_a_row_order_reset_is_an_event_alert_and_writes_one_event_slot_every_run` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 같음 「<style></style>」 차례 — body · html
  - 안 보임 warning — warning
  - 같음 「ST-09 · event · action」 차례 — code · kind · level · alert
  - 보임 「(PKG PLAN)」 (소스 조각) — full · alert
  - 끝이 같음 「다시 입력」 — short · alert
- [ ] 마크와 따로 보내는 오류 알림도 사건 알림 하나(오류 단계)다. id 가 글의 지문이라 회차마다 다시 그려도 같은 글이면 브라우저가 한 번만 띄운다. 알림창 짧은 글은 첫 문단이고, 사람이 고칠 수 없는 DB 실패면 그 갈래 이름 + 「— 개발자에게 알려 주세요」 다(카드 p1-no-revision). — `tests/test_state_alerts.py::test_a_separately_sent_page_error_alerts_once_per_message` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 같음 「ST-20 · event · error」 차례 — code · kind · level · alert
  - 같음 「데이터베이스를 열지 못함 — 개발자에게 알려 주세요」 — short · alert
  - 같음 「데이터베이스를 열지 못했습니다. - 원문: lock」 — full · alert
  - 같음 「산출 결과 · 소요대수」 차례 — page · tab · alert
- [ ] 채울 입력이 다른 화면이면 줄의 화면 칸과 「그 화면으로」 가 그 화면이다(`render_data_error` 의 `goto` 와 같다 — 마크가 탭 여럿에 서는 산출 결과가 이 길로 낸다). — `tests/test_state_alerts.py::test_a_separately_sent_page_error_can_open_the_screen_to_fill` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 같음 「대당 Capa 계산 멈춤 — 기준 정보 「효율」 빈 칸 2건을 채움」 — short · alert
  - 같음 「산출 결과 — 대당 Capa 계산이 멈췄습니다.」 — full · alert
  - 같음 「기준 정보 · reference_data」 차례 — page · href · alert
- [ ] 부하 예외 바탕이 없어 뺀 경로(`ST-22`)는 대당 Capa 가 없어 뺀 경로(`ST-15`)에 섞이지 않는다 — 고칠 곳이 수율 · Chip 구성이다(2026-11-22 사용자 답 Q13). 표 행 수가 그 알림 건수이고 CSV 이름도 따로다. 소요대수 탭이 열린 회차마다 셋이 늘 서고, 그런 줄이 없으면 `ST-22` 는 「없음」 이다. — `tests/test_state_alerts.py::test_basis_missing_routes_are_their_own_alert_apart_from_the_unit_capacity_one` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 안 보임 warning — warning
  - 앞이 같음 「대당 Capa 가 없어 소요대수에서 뺀 경로 1건」 — short · code · alert
  - 같음 「check」 — level · code · alert
  - 같음 「부하 예외 바탕 없음 2건 — 목록: Alarm › 이 줄」 — short · code · alert
  - 보임 「수율 · Chip 구성」 — full · code · alert
  - 보임 「두 표기」 — full · code · alert
  - 보임 「수율 · Chip 구성에 그 제품의 같은 WF 구분이 두 표기」 — full · code · alert
  - 안 보임 「목록의 WF 구분 표기로」 — full · code · alert
  - 같음 「Capa_Required_Route_Exception_Basis_202601_202601.csv」 — file · alert · code
  - 같음 화면 값 `lists` = `['소요대수 제외 기준정보', 'PKG Buffer 밖 행', '부하 예외 바탕 없는 경로']`
  - 안 보임 「tables」 — code · alert
- [ ] 계획 쪽 알림(`ST-01` · `ST-04`)의 지문 내용은 계획 쪽 세 수와 경로 쪽 합(늘 0) 네 칸이다. — `tests/test_state_alerts.py::test_the_plan_side_fingerprint_keeps_its_four_cells` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 손으로 봄(위 문장으로)
- [ ] 측정률 가정(`HM-02`)은 자리에 그리지 않는다 — 짧은 글이 무엇을(표 · 건수) 어디서(기준 정보) 고치는지 말하고, 가정이 없으면 「없음」 표지(해소)다. — `tests/test_state_alerts.py::test_the_ratio_assumption_is_a_state_alert_with_where_to_fix_it` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 안 보임 warning — warning
  - 같음 「측정률 빈 경로를 1.0 으로 계산(Lot측정률 3건) — 기준 정보 그 표에서 채움」 — short · alert
  - 보임 「2026-01, 2026-02」 — full · alert
  - 안 보임 「**」 — full · alert
- [ ] 범위 = 활성 리비전 내용 토큰(+ 조회기간 · 조회일). 범위 줄은 기간 말을 붙이고, 저장하지 않은 편집이 든 토큰이면 그 말을 붙인다. — `tests/test_state_alerts.py::test_the_simulation_scope_is_the_content_token_and_the_period_it_looks_at` · 파일 단위 규칙 UI-NTF-02, UI-NTF-08, UI-TXT-08
  - 같음 「시나리오 전체 기간」 — label · session_state
  - 같음 「26.01–26.12」 — label · session_state
  - 같음 「26.01.05–26.02.01」 — label · session_state
  - 같음 「미저장 편집 · 26.01–26.12」 — label · period · session_state
- [ ] (a new content token reloads the demand) — `tests/test_wip_route_choices_memo.py::test_a_new_content_token_reloads_the_demand`
  - 같음 화면 값 `demand_calls` = `2`
- [ ] 표시순서는 reference_version 을 바꾸지 않고 바뀐다 — 내용 지문으로 다시 계산한다. — `tests/test_wip_route_choices_memo.py::test_a_new_display_order_reorders_the_products`
  - 같음 화면 값 `demand_calls` = `2`
  - 같음 「Product-A · Product-B」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-A', 'Product-B']`
- [ ] 조회 월은 오늘에서 나온다. 날짜가 달 경계를 넘은 회차에는 그 달로 자른 소요대수를 다시 꺼내 선택지와 표준 기준선 입력(`selected_required`)에 쓴다 — 옛 달의 묶음이 남으면 안 된다. — `tests/test_wip_route_choices_memo.py::test_a_new_query_month_uses_the_demand_cut_to_that_month`
  - 같음 화면 값 `demand_calls` = `2`
  - 다름 화면 값 `demand_months` = `first_months`
  - 같음 「Product-B」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B']`
- [ ] reference_version 도 키다 — 기준정보가 바뀌면 같은 content_token 이어도 다시 꺼낸다. — `tests/test_wip_route_choices_memo.py::test_a_new_reference_version_reloads_the_demand`
  - 같음 화면 값 `demand_calls` = `2`
- [ ] (a rerun reuses the choices without reloading demand) — `tests/test_wip_route_choices_memo.py::test_a_rerun_reuses_the_choices_without_reloading_demand`
  - 같음 화면 값 `demand_calls` = `1`
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
- [ ] 가용대수는 경로 메모 밖에서 읽는다. 경로 메모가 적중한 회차에도(소요대수를 다시 꺼내지 않음) 저장으로 바뀐 가용대수가 표준 기준선과 「표준 미설정」 지표에 그 회차에 들어간다. — `tests/test_wip_route_choices_memo.py::test_an_availability_change_reaches_the_baseline_on_a_memo_hit`
  - 같음 「0개」
  - 같음 화면 값 `demand_calls` = `1`
  - 다름 「0개」

## 공용 바탕 · status_metric

- [ ] (the metric row fixes value and caption line heights) — `tests/test_status_metric.py::test_the_metric_row_fixes_value_and_caption_line_heights`
  - 보임 「.st-key-sample_row [data-testid="stMetricValue"],
.st-key-sample_row [data-testid="stMetricValue"] * {
    line-height: …;」 (틀) (소스 조각)
  - 보임 「.st-key-sample_row [data-testid="stMetricDelta"],
.st-key-sample_row [data-testid="stMetricDelta"] * {
    line-height: …;」 (틀) (소스 조각)
- [ ] (the metric row stretches cards to one height) — `tests/test_status_metric.py::test_the_metric_row_stretches_cards_to_one_height`
  - 보임 「.st-key-sample_row [data-testid="stHorizontalBlock"] {」 (소스 조각)
  - 보임 「align-items: stretch !important;」 (소스 조각)
  - 보임 「:has(> [data-testid="stMetric"]) {」 (소스 조각)
  - 보임 「.st-key-sample_row [data-testid="stMetric"] {
    height: 100%;」 (소스 조각)
  - 보임 「flex: 1 1 0 !important;」 (소스 조각)
- [ ] 카드 최소 폭이 0 이면 좁은 창(1024~1366px)에서 카드가 글자보다 좁아져 값·라벨이 한 줄 말줄임으로 잘렸다(「71.8% / 82…」 · 「99.2…」 · 「중앙 설비 성능 실현…」). 최소 폭을 내용 폭으로 두어 들어가지 않는 카드는 다음 줄로 내린다 — 라벨은 grid 칸 최소 폭이 0 이라 따로 내용 폭으로 둔다. — `tests/test_status_metric.py::test_the_metric_row_wraps_cards_instead_of_cutting_their_text`
  - 보임 「.st-key-sample_row [data-testid="stHorizontalBlock"] > * {
    flex: 1 1 0 !important;
    min-width: min-content !important;
}」 (소스 조각)
  - 안 보임 「min-width: 0」 (소스 조각)
  - 보임 「.st-key-sample_row [data-testid="stMetricLabel"] {
    min-width: max-content;」 (소스 조각)

## 공용 바탕 · tab_state

- [ ] `persist_state="session"` 이 시나리오 전환의 기본값 쓰기를 무력화하지 않는다. — `tests/test_view_state_survives_reload.py::test_a_toggle_is_released_even_though_it_persists`
  - 손으로 봄(위 문장으로)
- [ ] 기억이 첫 선택에 박히면 그 뒤로 어느 탭을 골라도 불러오기가 그리로 되돌린다. — `tests/test_view_state_survives_reload.py::test_switching_tabs_updates_the_memory`
  - 손으로 봄(위 문장으로)
- [ ] (the open tab survives a sidebar reload) — `tests/test_view_state_survives_reload.py::test_the_open_tab_survives_a_sidebar_reload`
  - 같음 「UPEH」 차례
  - 같음 「효율」 차례
- [ ] (the query conditions survive a sidebar reload) — `tests/test_view_state_survives_reload.py::test_the_query_conditions_survive_a_sidebar_reload`
  - 같음 「P2」 차례
- [ ] 기억 칸은 위젯 키와 **달라야** 한다. 같으면 위젯이 사라질 때 함께 사라진다. — `tests/test_view_state_survives_reload.py::test_the_remembered_tab_is_not_the_widget_itself`
  - 다름 「page_tab」
  - 같음 「여유율」
- [ ] 같은 한 번의 불러오기에서 토글은 풀리고 탭은 남아야 한다. — `tests/test_view_state_survives_reload.py::test_the_tab_survives_the_same_reload_that_releases_the_toggle`
  - 같음 「효율」

## 공용 바탕 · write_guard

- [ ] 같은 상호작용에 초안 없던 표의 첫 op(출납)와 「변경사항 적용」 누름이 함께 와도 누름이 산다 — 출납 콜백이 콜백 끝에서 올리면(`st.rerun()`) 본문이 보는 단추 누름이 버려진다. — `tests/test_grid_scopes.py::test_a_first_edit_and_an_apply_press_in_one_request_still_apply`
  - 손으로 봄(위 문장으로)
- [ ] 같은 상호작용에 초안 없던 표의 첫 op(출납)와 「변경사항 적용」 누름이 함께 와도 적용된다 — 단추 콜백이 출납 콜백보다 먼저 돌아 그 표 출납을 받아 적용하고(`settle_inbox`), 두 콜백 끝 올리기는 앱 전체 회차 하나다. — `tests/test_grid_scopes.py::test_a_plan_first_edit_and_an_apply_press_in_one_request_still_apply`
  - 다름 화면 값 `content_token` = `token`
- [ ] 첫 칸은 초안 칸이 서서 출납 콜백 끝에서 앱 전체로 올라가고, 그 회차의 feed 가 ack 를 싣는다. 초안이 있는 둘째 칸은 구역 회차 하나다. 되돌려 초안이 비면 본문 뒤에서 올라간다. — `tests/test_grid_scopes.py::test_a_plan_grid_edit_runs_its_scope_and_rises_only_when_the_draft_set_changes`
  - 손으로 봄(위 문장으로)
- [ ] 구역 회차의 「변경사항 적용」 은 본문이 적용하고 머리 표지(활성 시나리오 내용)가 본문 뒤에서 앱 전체로 올린다 — 그 회차는 새 원본으로 그리고 초안이 없다. — `tests/test_grid_scopes.py::test_a_reference_apply_in_the_scope_applies_and_rises`
  - 손으로 봄(위 문장으로)
- [ ] 첫 칸은 구역 본문이 반영한 뒤 본문 뒤에서 앱 전체로 올라가고(출납 콜백은 올리지 않는다) ack 가 남는다. 둘째 칸은 구역 회차 하나다. — `tests/test_grid_scopes.py::test_a_reference_grid_edit_rises_after_the_body_only_when_the_draft_set_changes`
  - 손으로 봄(위 문장으로)
- [ ] 작업 줄 단추 — 「Excel 붙여넣기」 는 구역 밖 팝업을 그리러, 「편집 취소」 · 「변경사항 적용」 은 초안 · 원본이 바뀌어 콜백 끝에서 앱 전체로 올라간다. — `tests/test_grid_scopes.py::test_plan_scope_buttons_rise_at_the_callback_end`
  - 다름 화면 값 `content_token` = `token`
- [ ] 구역 안 「Excel 붙여넣기」 — 여는 콜백이 호스트만 다시 돌리고(`rerun_fragment_if_alone` — `[[구역], [호스트]]`), 그러지 못하면(직전 앱 전체 회차가 끝나지 않음 · 다른 위젯도 바뀜 등) 열림 칸이 바뀐 머리 표지가 콜백 끝에서 앱 전체로 올린다(`[[구역], []]`). 어느 길이든 팝업이 선다. AppTest 는 판정(`fragment_rerun_is_safe`)을 넘지 못해 호스트 길은 판정을 대역으로 연다. — `tests/test_grid_scopes.py::test_the_reference_paste_popup_opens_from_inside_the_scope`
  - 손으로 봄(위 문장으로)
- [ ] 끄개(`CAPA_EDITOR_SCOPES=off`)면 생산 계획 · 기준 정보 그리드는 구역을 세우지 않는다 — 초안이 서는 첫 칸도, 초안이 그대로인 둘째 칸도 앱 전체 회차 하나(`[[]]`)이고 그 회차의 feed 가 ack 를 싣는다. 묶음 쉼은 지난 판 값(`grid_shared.ORDINARY_SEND_MS`)이다. — `tests/test_grid_scopes.py::test_with_scopes_off_a_grid_edit_runs_the_whole_app`
  - 손으로 봄 — 못 푼 기대 `grid_shared.ORDINARY_SEND_MS`(코어 글을 풀지 못함)

## 껍데기 · audit_actor

- [ ] (the session line is once per session and work takes the cookie actor) — `tests/test_audit_access_events.py::test_the_session_line_is_once_per_session_and_work_takes_the_cookie_actor`
  - 같음 「session_created · data_scenario_delete · data_scenario_delete」 차례 — ev
  - 같음 「」 — ip
  - 같음 「developer」 — grade
- [ ] 손님 스크립트(`module_window_page.py`)의 회차 안에서 감사 기록기가 물은 행위자는 쿠키를 지금 다시 검증한 사람(소문자)이다 — 새 서버 해석기(요청 칸)는 그 스레드에서 비어 있다. 같은 프로세스의 다른 스레드(요청 밖)에서는 빈 행위자다. — `tests/test_module_window_ops.py::test_inside_a_guest_run_the_actor_is_the_cookie_verified_person`
  - 손으로 봄 — 못 푼 기대 `recorder.NOBODY`(코어 글을 풀지 못함)
- [ ] 창마다 Streamlit 세션이 서도 「세션 시작」 줄은 바깥 탭 몫이다 — 손님 회차는 그 줄을 남기지 않는다(지금 앱도 모듈 화면은 앱 세션 하나 안). — `tests/test_module_window_ops.py::test_the_guest_writes_no_session_line_of_its_own`
  - 손으로 봄(위 문장으로)

## 껍데기 · grade_ui

- [ ] 작은 인자 검사에 걸린 구역은 본문 오류처럼 코어 화면 카드로 선다(R6) — Streamlit 기본 오류 상자가 아니다. — `tests/test_fragment_scope.py::test_a_big_scope_argument_is_the_core_page_card`
  - 손으로 봄(위 문장으로)
- [ ] 구역 회차 본문 머리의 저장 토큰 읽기(R4 — DuckDB 를 읽을 수 있다)와 본문 뒤 머리 표지 견주기(R2)가 던져도 본문 오류처럼 코어 화면 카드로 그 구역 자리에 선다(R6) — Streamlit 기본 오류 상자가 아니다. 콜백이 머리 표지를 읽지 않는 대본(본문 뒤 올리기)으로 본다. — `tests/test_fragment_scope.py::test_a_failing_token_or_head_read_in_a_scope_run_is_the_core_page_card`
  - 손으로 봄(위 문장으로)
- [ ] 첫 칸 고치기는 머리 표지(저장 안 함 있음)를 바꿔 앱 전체 회차로 올라간다 — 콜백 끝에서 올리든 본문 뒤에서 올리든 그 회차의 부품은 보낸 op 의 ack 를 받는다(출납이 쌓이지 않는다). 구역 밖 머리도 새 값이다. — `tests/test_fragment_scope.py::test_a_first_edit_rises_to_the_app_run_and_keeps_the_outbox_ack`
  - 같음 「head=True」 차례
- [ ] 대조 — 본문 앞에서 `st.rerun(scope="app")` 으로 올리면 그 회차가 다시 그리지 않은 부품의 상태 값(출납)을 회차 끝 정리가 지워, 올라간 앱 전체 회차의 부품은 ack 없이 그려진다. op 는 콜백이 이미 반영했으므로 브라우저는 반영된 op 를 다시 보내게 된다. — `tests/test_fragment_scope.py::test_a_pre_body_rise_loses_the_ack_of_the_edit_that_raised_it`
  - 손으로 봄(위 문장으로)
- [ ] 한계 — 구역 본문이 부품을 그리기 **전에** 등급 거절을 내면 그 회차는 부품 상태 값(출납)을 다시 그리지 못한 채 끝난다. `in_fragment` 가 올리든 그냥 끝내든 회차 끝 정리(`st.stop` 밖의 모든 끝)가 그 상태 값을 지워, 올라간 앱 전체 회차의 부품은 ack 없이 그려진다. 그래서 거절될 수 있는 쓰기는 콜백(`on_press` — 콜백 끝 올리기는 상태 값이 남는다)에 두고, 편집기는 마운트별 seq 로 겹침을 거른다 — 브라우저가 반영된 op 를 다시 보내도 한 번만 들어가고 그 회차가 ack 를 싣는다. — `tests/test_fragment_scope.py::test_a_refusal_in_the_body_before_the_component_loses_its_ack_and_seq_filtering_heals_it`
  - 손으로 봄(위 문장으로)
- [ ] 구역 회차 콜백의 등급 거절은 `on_press` 가 콜백 끝에서 앱 전체 회차로 올린다 — 그 회차의 `emit` 이 알림을 내고 표지를 걷는다. 본문을 시작하기 전이라 부품 상태 값이 남는다. — `tests/test_fragment_scope.py::test_a_refused_callback_in_a_scope_run_rises_at_the_callback_end`
  - 안 보임 화면 값 `grade_refusal_pending`
- [ ] 남의 저장(R4) — 구역 회차 본문 머리가 다시 읽은 토큰이 앱 전체 회차에 찍은 값과 다르면 본문 뒤에서 앱 전체로 올린다. 올라간 회차가 새 토큰을 찍어 다음 칸은 다시 구역 회차다. — `tests/test_fragment_scope.py::test_a_save_by_someone_else_rises_after_the_body`
  - 손으로 봄(위 문장으로)
- [ ] 구역 회차의 본문 오류(R6)는 Streamlit 기본 오류 상자가 아니라 코어 화면 카드로 그 구역 자리에 서고, 회차는 멈춤으로 끝난다(카드 칸 key `page_failure_card.CARD_KEY`). — `tests/test_fragment_scope.py::test_a_scope_body_failure_is_the_core_page_card_not_the_default_box`
  - 손으로 봄(위 문장으로)
- [ ] 앱 전체 회차의 구역 오류(R6 — 본문 · 머리 표지 찍기)는 그 구역 자리 카드가 아니라 화면 감싸기(`run_core_page`)의 카드다 — 구역 없는 화면과 같이 프래그먼트 밖에 하나 서고 기본 오류 상자가 없다. 숨은 탭 안 구역이 보이는 탭보다 먼저 그려져도 카드가 숨은 탭 안에 서지 않는다. 실패 기록은 하나이고 종류는 안의 오류다. — `tests/test_fragment_scope.py::test_an_app_run_failure_in_a_scope_is_the_page_card_outside_the_scope`
  - 같음 「시험 화면 · probe」 차례
- [ ] 머리 표지가 그대로인 칸 고치기(두 번째 칸)는 구역 회차 하나로 끝난다 — 앱 전체 회차가 없다. 한 번만 쓰는 인자(`one_shot`)는 키워드로 넘기든 위치로 넘기든 구역 회차에서 꺼진다(R3). — `tests/test_fragment_scope.py::test_an_edit_that_keeps_the_head_marks_stays_a_scope_run`
  - 같음 화면 값 `seen_fresh` = `True`
  - 같음 화면 값 `app_runs` = `runs`
  - 같음 화면 값 `seen_fresh` = `False`
- [ ] 바깥 프래그먼트 회차가 안쪽 구역을 부르면 그 인자는 앞 앱 전체 회차 값이 아니라 새 값이다 — 한 번만 쓰는 인자를 끄지 않는다. 구역 자신의 회차에서만 끈다(`own_fragment_run`). — `tests/test_fragment_scope.py::test_an_outer_fragment_run_keeps_the_one_shot_argument_it_passes`
  - 같음 화면 값 `seen_fresh` = `False`
  - 같음 화면 값 `seen_fresh` = `True`
- [ ] 끄개 뒤 구역(`fragment_scope.fragment`)은 켬(기본)이면 구역이다 — 첫 칸은 구역 회차로 시작해 앱 전체로 오르고, 다음 칸은 구역 회차 하나다. 끄면(`off`) 같은 대본이 프래그먼트를 세우지 않아 부품이 구역 밖에 그려지고, 칸마다 앱 전체 회차 하나다(`fragment_ids_this_run == []`). ack · 반영 · 머리 표지는 그 회차에 실리고, 한 번만 쓰는 인자는 구역 회차가 없으니 꺼지지 않는다. — `tests/test_fragment_scope.py::test_with_scopes_off_a_widget_in_a_scope_runs_the_whole_app`
  - 같음 「head=True」 차례
  - 같음 화면 값 `seen_fresh` = `True`

## 껍데기 · missing_page

- [ ] 요청한 주소가 이번에 도는 화면이면(첫 화면 포함) 알리지 않는다. — `tests/test_missing_page.py::test_a_registered_or_root_address_says_nothing`
  - 손으로 봄(위 문장으로)
- [ ] 등록되지 않은 주소로 들어와 HOME 을 돌면 안내 알림 하나 — 같은 주소는 이 세션에 한 번이다. — `tests/test_missing_page.py::test_an_unknown_address_is_told_once`
  - 같음 「없는 화면 주소 — HOME 을 열었습니다」 — short · alert · code
  - 보임 「/old_screen」 — full · alert · code
  - 같음 「없는 화면 주소로 들어옴」 — cause · alert · code

## 껍데기 · page_failure_card

- [ ] 띠 → 주 단추 하나 → 문의 줄 → 참고 줄 → 접힌 진단(관리자 몫일 때) — 판마다 같은 차례이고 참고 줄은 「참고 <사유 낱말> · <UTC 분>」(+ 오류 종류) 한 꼴이다. 한 화면 오류의 사유 낱말 자리는 참고 번호(8자 — 관리자 알림 `AD-22` · 서버 로그와 같은 번호)다. — `tests/test_stop_panel.py::test_every_stop_panel_stands_in_one_order`
  - 보임 「style="…">demo@example.com</a>」 (틀) (소스 조각) — value

## 껍데기 · page_guide

- [ ] 390px 창에서 가용설비 현황 Guide 의 「묶음·보유·대여·가용」 표(400px)가 칸(320px)을 넘어 대화상자를 옆으로 밀고 「가용」 열이 잘렸다(2026-10-26 E2E). 본문은 키 붙은 칸에 들고, 그 칸의 표만 제 폭 안에서 옆으로 굴린다 — 기본 규칙은 모든 화면이 매 회차 깐다. — `tests/test_page_guide.py::test_a_wide_guide_table_scrolls_inside_its_own_box` · 파일 단위 규칙 UI-CON-02, UI-TXT-02
  - 보임 「| 묶음 | 보유 | 대여 | 가용 |」

## 껍데기 · process_field

- [ ] DA2 의 표시명이 원본 DA 와 같다 — 「DA (DA2)」 로 갈라 보이고 그 글자를 고르면 DA2 다. — `tests/test_column_filter.py::test_a_colliding_display_name_is_split_and_filters_the_chosen_process`
  - 같음 「DA · DA (DA2) · WB」 차례 — options
  - 같음 화면 값 `labelled_filter_공정` = `['DA2']`
  - 같음 화면 값 `visible_processes` = `['DA2']`
- [ ] 모든 값을 고르면(「Select all」 로 다 담은 중간 상태) 원본 표 그대로다. `.loc` 로 거르면 `RangeIndex` 가 일반 `Index` 로 바뀌어 숨은 인덱스 열이 더 실리고, 편집표는 인덱스 꼴이 위젯 신원이라 새 위젯으로 서서 표 전체를 다시 보냈다. 하나라도 빼면 예전처럼 걸러진 행 번호다. — `tests/test_column_filter.py::test_a_filter_that_keeps_every_row_returns_the_table_with_its_range_index`
  - 같음 화면 값 `visible_processes` = `['DA', 'DA2', 'WB']`
  - 같음 화면 값 `visible_processes` = `['DA', 'WB']`
- [ ] DA 가 없을 때 「DA」(= DA2)를 고른 뒤 DA 가 생기면 글자가 「DA (DA2)」 로 바뀐다 — 매 회차 다시 적지 않으면 브라우저가 옛 글자 「DA」 로 원본 DA 를 되살렸다. — `tests/test_column_filter.py::test_a_held_filter_keeps_its_value_when_its_text_changes`
  - 같음 화면 값 `labelled_filter_공정` = `['DA2']`
  - 같음 화면 값 `visible_processes` = `['DA2']`
  - 같음 「DA (DA2)」 차례
- [ ] Admin 이 표시명을 모두 지우면 그 회차에 이 칸은 표시명이 없는 칸이 된다 — 그래도 잡은 값을 다시 적어야 브라우저의 옛 글자 「가공」 이 걷혀 선택이 빠지지 않는다. — `tests/test_column_filter.py::test_a_held_filter_survives_when_every_display_name_is_removed`
  - 같음 화면 값 `labelled_filter_공정` = `['DA2']`
  - 같음 화면 값 `visible_processes` = `['DA2']`
  - 같음 「DA2」 차례
- [ ] (a table filtered only by process keeps no card controls) — `tests/test_column_filter.py::test_a_table_filtered_only_by_process_keeps_no_card_controls`
  - 같음 화면 값 `visible_processes` = `['DA', 'WB']`
  - 같음 화면 값 `visible_processes` = `['DA']`
- [ ] `shared_screen` 을 주면 `공정` 은 카드 상자가 아니라 조회 조건의 공용 공정 칸이고 공용 값으로 거른다(2026-11-08 사용자 답 P1). 다른 칸은 카드 그대로, 「필터 초기화」 는 카드 칸만 지운다. — `tests/test_column_filter.py::test_the_process_column_becomes_the_shared_field_only_when_asked`
  - 안 보임 「shared_filter_공정」 — multiselect
  - 보임 「shared_filter_Area_Name」 — multiselect
  - 같음 「전체 3공정」 button `FIELD_KEY` — label · button
  - 같음 화면 값 `visible_processes` = `['WB']`
  - 같음 화면 값 `closed_processes` = `['WB']`
  - 같음 화면 값 `shared_filter_Area_Name` = `[]`
  - 같음 「WB · Ghost」 차례
- [ ] 잠긴 동안만 까닭 풍선이 선다 — 풀린 단추에 까닭을 달지 않는다(설계 규칙 UI-INP-07). — `tests/test_column_filter.py::test_the_reset_button_says_why_only_while_it_is_locked` · 규칙 UI-INP-07
  - 같음 「적용하지 않은 편집이 있어 잠겼습니다.」 — help · button
- [ ] 표시명이 없으면 글자·차례가 예전 그대로다(데이터 차례). — `tests/test_column_filter.py::test_without_display_names_the_filter_keeps_its_texts_and_order`
  - 같음 「DA · DA2 · WB」 차례 — options · multiselect
  - 같음 「Main · MI」 차례 — options · multiselect
- [ ] 「가공」(= Process-A)을 고른 뒤 Admin 이 표시명을 Process-B 로 바꾸면 글자가 바뀐다 — 공용 값은 원본 Process-A 그대로이고 값 칸은 새 글자를 보인다. — `tests/test_process_choice_pages.py::test_calculation_result_filter_keeps_its_value_when_the_display_name_changes`
  - 같음 「가공」 button `FIELD_KEY` — label · button · sidebar
  - 같음 「Process-A」 차례
  - 같음 「Process\-B \(Process\-A\)」 (소스 조각) button `FIELD_KEY` — label · button · sidebar
- [ ] Process-A 의 표시명이 원본 Process-B 와 같다 — 판 타일 · 값 칸은 「Process-B (Process-A)」 로 가르고, 고른 값은 원본이다(공용 공정 칸 — 2026-11-08 사용자 답 P1, 판은 원본 값을 보낸다). — `tests/test_process_choice_pages.py::test_calculation_result_filter_splits_a_colliding_display_name`
  - 같음 「Process-A · Process-B」 차례 — options · session_state
  - 같음 「Process-B (Process-A) · Process-B」 차례 — session_state
  - 같음 「Process\-B \(Process\-A\)」 (소스 조각) button `FIELD_KEY` — label · button · sidebar
- [ ] 기본값은 관리 우선순위 1위(실현률이 가장 낮은 공정)다. 위젯 `index=` 가 아니라 세션에 심는다 — 둘을 함께 주면 Streamlit 이 경고한다. 표시명이 없으면 글자·차례가 예전 그대로다(원본 가나다순). — `tests/test_process_choice_pages.py::test_dynamic_capacity_process_defaults_to_the_worst_process`
  - 같음 화면 값 `dynamic_capacity_process_filter` = `worst`
- [ ] (dynamic capacity process keeps its value when the display name changes) — `tests/test_process_choice_pages.py::test_dynamic_capacity_process_keeps_its_value_when_the_display_name_changes`
  - 같음 화면 값 `dynamic_capacity_process_filter` = `second`
  - 같음 「… (…)」 (틀) (소스 조각)
- [ ] 둘째 공정의 표시명이 첫째 공정의 원본과 같다 — 「첫째 (둘째)」 로 갈라 고른 공정이 든다. — `tests/test_process_choice_pages.py::test_dynamic_capacity_process_splits_a_colliding_display_name`
  - 보임 「… (…)」 (틀) (소스 조각) — options
  - 같음 화면 값 `dynamic_capacity_process_filter` = `second`
- [ ] 고른 「가공」 이 Admin 저장으로 「Process-B (Process-A)」 가 돼도 Process-A 그대로다 — 매 회차 다시 적지 않으면 브라우저의 옛 글자가 선택지에 없어 선택이 빠졌다. — `tests/test_process_choice_pages.py::test_logic_analysis_process_keeps_its_value_when_the_display_name_changes`
  - 같음 화면 값 `standard_target_logic_process` = `Process-A`
  - 같음 「Process-B (Process-A)」 (소스 조각)
- [ ] 이 주의 선택지는 Process-A 하나지만 글자는 공정 전체로 가른다 — 주차를 옮겨도 덜 흔들린다. — `tests/test_process_choice_pages.py::test_logic_analysis_process_splits_a_colliding_display_name`
  - 같음 「Process-B (Process-A)」 차례 — options
  - 같음 화면 값 `standard_target_logic_process` = `Process-A`
- [ ] (performance filter keeps its value when the display name changes) — `tests/test_process_choice_pages.py::test_performance_filter_keeps_its_value_when_the_display_name_changes`
  - 같음 화면 값 `label_test_process_filter` = `[second]`
- [ ] (performance filter splits a colliding display name) — `tests/test_process_choice_pages.py::test_performance_filter_splits_a_colliding_display_name`
  - 같음 화면 값 `label_test_process_filter` = `[second]`
- [ ] (performance filter without display names keeps its texts) — `tests/test_process_choice_pages.py::test_performance_filter_without_display_names_keeps_its_texts`
  - 손으로 봄(위 문장으로)
- [ ] (standard target filter keeps its value when the display name changes) — `tests/test_process_choice_pages.py::test_standard_target_filter_keeps_its_value_when_the_display_name_changes`
  - 같음 화면 값 `standard_target_process_filter` = `['Process-A']`
  - 같음 「Process-B (Process-A)」 차례
- [ ] (standard target filter splits a colliding display name) — `tests/test_process_choice_pages.py::test_standard_target_filter_splits_a_colliding_display_name`
  - 같음 「Process-B (Process-A) · Process-B」 차례 — options
  - 같음 화면 값 `standard_target_process_filter` = `['Process-A']`
- [ ] (wip status filter keeps its value when the display name changes) — `tests/test_process_choice_pages.py::test_wip_status_filter_keeps_its_value_when_the_display_name_changes`
  - 같음 화면 값 `wip_status_process_filter` = `['T-Process']`
  - 같음 「P-Process (T-Process)」 차례
- [ ] (wip status filter splits a colliding display name) — `tests/test_process_choice_pages.py::test_wip_status_filter_splits_a_colliding_display_name`
  - 같음 「P-Process · P-Process (T-Process)」 차례 — options
  - 같음 화면 값 `wip_status_process_filter` = `['T-Process']`

## 껍데기 · sso_expiry

- [ ] (nothing is queued outside the window) — `tests/test_sso_expiry.py::test_nothing_is_queued_outside_the_window`
  - 손으로 봄(위 문장으로)
- [ ] 첫 회차에 한 번 담고 같은 세션의 다음 회차에는 다시 담지 않는다. 새 세션(새로고침)이 다시 담아도 id 가 같아 같은 브라우저 탭은 한 번만 띄운다. — `tests/test_sso_expiry.py::test_the_alert_is_queued_once_with_a_fixed_id`
  - 같음 「로그인 최대 시간까지 8분 — 저장해 두세요」 — short
  - 같음 「하루 한 번 통합인증을 다시 확인합니다. 끝나면 다시 로그인해야 하고 저장하지 않은 편집은 사라집니다. 로그아웃 뒤 다시 로그인하면 시간이 새로 셉니다.」 — full
  - 같음 「event · action」 차례 — kind · level
  - 안 보임 「page」 (소스 조각)
  - 안 보임 「href」 (소스 조각)

## 껍데기 · sso_identity

- [ ] (resolved admin alerts carry no admin text for users and anonymous) — `tests/test_admin_alert_resolved_markers.py::test_resolved_admin_alerts_carry_no_admin_text_for_users_and_anonymous`
  - 손으로 봄(위 문장으로)

## 껍데기 · table_toolbar

- [ ] 값 글에 전체 행 수가 들어 행 수가 바뀌면 브라우저가 쥔 옛 글이 새 보기에 없다. 고른 차례 그대로 칸 값을 적어 새 글이 함께 간다 — 적지 않으면 옛 행 수가 칸에 남고, 첫 범위로 적으면 필터 한 번에 고른 범위를 잃는다. — `tests/test_hierarchical_monthly_table.py::test_a_new_row_count_keeps_the_picked_range_with_the_new_total`
  - 같음 「3–4행 / 7행」 selectbox `paged_table_page` — options · selectbox
  - 같음 「3–4행 / 6행」 — options · selectbox
  - 같음 화면 값 `paged_table_page` = `1`
- [ ] 행이 줄어 고른 차례가 없어지면 끝 범위로 자른다 — 칸 값과 그려지는 행이 함께 맞는다. — `tests/test_hierarchical_monthly_table.py::test_a_range_past_the_new_end_falls_to_the_last_range`
  - 같음 「5–5행 / 5행」 — options · value · selectbox
- [ ] 필터 회차가 새 글을 보내기 전에 떠난 다음 회차는 옛 글을 싣고 온다. 새 보기에 없는 글은 풀리지 않은 글자로 남아 위젯이 첫 범위로 되돌렸다 — 마지막으로 그린 차례로 다시 적는다. — `tests/test_hierarchical_monthly_table.py::test_an_old_label_from_a_late_rerun_does_not_drop_the_picked_range`
  - 같음 「3–4행 / 6행」 — options · value · selectbox
- [ ] 「표시 범위」 칸은 행이 `page_size` 를 넘을 때만 생긴다. 생겨도 표의 자리는 같아야 한다 — 밀리면 가로 스크롤 컴포넌트가 다시 마운트되어 스크롤 위치를 잃는다. — `tests/test_hierarchical_monthly_table.py::test_the_row_pager_does_not_move_the_table`
  - 안 보임 selectbox — selectbox
  - 같음 「표시 범위」 차례 — label · selectbox
- [ ] 칸을 옮겨도 고른 값은 표 key 에 붙은 같은 칸에 남는다. — `tests/test_hierarchical_monthly_table.py::test_the_row_pager_keeps_the_picked_range_on_the_key_it_always_had`
  - 같음 화면 값 `paged_table_page` = `1`
- [ ] 표 위에 줄을 더 세우지 않는다 — 칸은 제목 줄 CSV 곁이고, 라벨은 접고 쪽수 캡션도 없다. 전체 행 수는 값 글이 든다. — `tests/test_hierarchical_monthly_table.py::test_the_row_pager_stands_on_the_heading_row`
  - 안 보임 caption — caption
  - 같음 「1–2행 / 5행 · 3–4행 / 5행 · 5–5행 / 5행」 차례 — options · selectbox
- [ ] 「바뀐 것이 없습니다」 같은 안내도 창 안에 그리지 않는다. — `tests/test_paste_form.py::test_a_note_goes_to_the_alert_popup_and_not_the_window` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 안 보임 info — info
  - 같음 「FL-02」 — code
  - 같음 「same」 text_area `demo_text` — value · text_area
- [ ] 입력 곁 거부도 창 안에 그리지 않는다 — 글은 칸에 남아 고쳐 다시 누른다. — `tests/test_paste_form.py::test_a_refusal_goes_to_the_alert_popup_and_not_the_window` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「FL-04」 — code
  - 보임 「붙여넣으세요」 — value
- [ ] 빈 칸 까닭 풍선은 창이 받는 것을 말한다 — 표가 아닌 목록을 받는 창은 제 글을 내려 준다. — `tests/test_paste_form.py::test_a_window_that_takes_no_table_gives_its_own_empty_reason` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「표를 붙여넣으면 누를 수 있습니다.」 — empty · capa_paste_host_plain · key · reasons · data
- [ ] 양식이 없는 창의 작업 줄에는 내려받기가 없다 — 빈 칸이 남지 않는다. — `tests/test_paste_form.py::test_a_window_without_a_template_has_only_the_apply_button` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「넣기」 차례 — label · button
  - 보임 「capa_paste_head_demo」 (소스 조각)
- [ ] 작업 줄은 한 줄이다 — 왼쪽 묶음에 「적용」, 그 오른쪽에 양식 내려받기(양끝 맞춤이라 좁아져 접혀도 그 차례다). — `tests/test_paste_form.py::test_the_action_row_is_apply_on_the_left_and_the_template_on_the_right` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「Block · DownloadButton」 차례
  - 같음 「적용」 — label
  - 같음 「CSV 양식 다운로드」 — label
- [ ] 서식이 이 이름으로 옮긴다 — 창이면 제목 줄, 표 상자 안 칸이면 그 상자 맨 위다. 내용 폭으로 왼쪽에 붙어 「적용」 과 양식이 나란하다(양끝으로 벌어지면 제목 옆에 서지 못한다). — `tests/test_paste_form.py::test_the_action_row_is_named_for_where_it_stands` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 보임 「JUSTIFY_START」 (소스 조각)
- [ ] 창을 연 회차에 한 번 — 회차가 다시 돌아도 다시 뜨지 않고, 닫았다 열면 다시 뜬다. — `tests/test_paste_form.py::test_the_opening_note_goes_up_once_per_opening` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「PA-01」 — code · alert
  - 보임 「되돌릴 수 없습니다」 — full · alert · code
  - 안 보임 warning — warning
  - 안 보임 caption — caption
  - 안 보임 「PA-01」
- [ ] 라벨은 창 제목과 거듭되는 말이라 화면에 보이지 않고, 글은 접근성 이름으로 남는다. 제목만으로 무엇을 넣는 칸인지 모르는 창만 보인다. — `tests/test_paste_form.py::test_the_text_label_is_hidden_but_stays_the_accessible_name` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「표 붙여넣기」 — label · text_area
- [ ] 크기는 칸 이름별로 기억하고 잠금 까닭은 데이터로 간다 — 회차마다 같은 값이다. — `tests/test_paste_form.py::test_the_window_component_gets_its_size_slot_and_the_lock_reasons` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 같음 「capa_paste_host_demo」 — key
  - 같음 「import」 — data
  - 같음 「capa-paste-size:」 — data

## 앱 전체(app.py) — 화면 이름 없음

- [ ] `app.py` 를 운영 꼴(통합인증 꺼짐 · `APP_ENV` 운영)로 빈 디스크에 띄운 HOME — 머리 띠에 내장 시드 이름 · 「공식 v1」 이 없고 본문은 회색 「공식버전 없음」 한 줄이다. 같은 디스크를 개발 꼴로 띄우면 지금처럼 시드가 공식 v1 로 선다. — `tests/test_application_bootstrap.py::test_the_app_on_an_empty_operational_server_names_no_seed_in_the_header`
  - 보임 「capa-empty-state」 — body · html
  - 보임 「공식버전 없음」 — body · html
- [ ] 첫 세션의 부트스트랩이 시드를 올리는가는 운영 서버 판정(Admin Area 잠금과 같은 뿌리) 하나로 갈린다 — 개발 `app.py` · 사내 PC 는 지금처럼 시드로 시작한다. — `tests/test_application_bootstrap.py::test_the_session_bootstrap_seeds_only_off_the_operational_server`
  - 손으로 봄(위 문장으로)
- [ ] 다른 세션이 먼저 지운 기준선을 지우면 쓰지 않고 경고만 알린다. 「진척 비교」 상자가 조건 카드(앱 전체 회차)라 그 목록을 다시 세우도록 앱 전체 회차로 바뀐다(그림 메모 g03 뒤). — `tests/test_baseline_double_submit.py::test_deleting_a_baseline_another_session_deleted_warns_and_reruns_the_whole_app`
  - 보임 「이미 지워진 기준선입니다」 — value
  - 같음 「warning」 — flash
  - 안 보임 「이미 지워진」 — value · warning
  - 같음 「-」 — value · selectbox
  - 같음 「비교 안 함」 차례 — options · selectbox
- [ ] 같은 페이지에서 끝까지 돈 실행 뒤에 시작한 실행이 끝나지 않았으면(새 상호작용이 끊었거나 아직 도는 실행) 호스트만 돌리지 않는다 — 앱 전체가 돌아 페이지를 끝까지 그린다. 팝업은 그 전체 실행이 연다(열림 키는 그대로 적힌다). 페이지는 같으므로 「끝나지 않음」 판정 하나만 이 경우를 막는다. — `tests/test_condition_dialog_host.py::test_the_opener_falls_back_after_a_run_that_did_not_finish` · 파일 단위 규칙 UI-LAY-02
  - 안 보임 화면 값 `home_open_dialog`
- [ ] 끝까지 돈 실행이 아직 하나도 없으면(첫 실행이 도는 도중) 호스트만 돌리지 않는다. — `tests/test_condition_dialog_host.py::test_the_opener_falls_back_before_any_run_finished` · 파일 단위 규칙 UI-LAY-02
  - 안 보임 화면 값 `home_open_dialog`
- [ ] 입력칸에 쓰다 값 칸을 누르면 둘이 한 상호작용으로 온다 — 그 입력은 페이지가 다시 돌아야 보인다. — `tests/test_condition_dialog_host.py::test_the_opener_falls_back_when_another_widget_changed_too` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] 끝까지 돈 실행과 이번 실행의 페이지가 다르면(페이지를 옮기는 실행이 본문 전에 끊긴 경우) 직전 실행의 인자로 호스트만 돌리면 옛 페이지의 팝업이 된다 — 물러난다. — `tests/test_condition_dialog_host.py::test_the_opener_falls_back_when_the_page_differs_from_the_completed_run` · 파일 단위 규칙 UI-LAY-02
  - 손으로 봄(위 문장으로)
- [ ] 끝까지 돈 실행 뒤 값 칸만 누르면 호스트 프래그먼트만 다시 돈다. 그 순간 열림 키·초안은 이미 적혀 있고 다른 팝업 칸은 비어 있다(한 실행에 팝업 하나) — 콜백의 마지막 줄이라는 뜻이다. — `tests/test_condition_dialog_host.py::test_the_opener_reruns_only_the_dialog_host_after_doing_all_its_work` · 파일 단위 규칙 UI-LAY-02
  - 같음 화면 값 `complete` = `True`
  - 같음 「불러오기」 (조건부) — mode
- [ ] (a body refusal is one notice without an error card and does not loop) — `tests/test_grade_wall.py::test_a_body_refusal_is_one_notice_without_an_error_card_and_does_not_loop`
  - 안 보임 error — error
  - 같음 화면 값 `runs` = `2`
- [ ] (a dialog refusal reruns the whole app to notify) — `tests/test_grade_wall.py::test_a_dialog_refusal_reruns_the_whole_app_to_notify`
  - 안 보임 화면 값 `written`
- [ ] (a pressed callback refusal writes nothing and notifies once) — `tests/test_grade_wall.py::test_a_pressed_callback_refusal_writes_nothing_and_notifies_once`
  - 같음 화면 값 `pressed` = `True`
  - 안 보임 화면 값 `written`
- [ ] (an ended sign in notice is not a grade notice) — `tests/test_grade_wall.py::test_an_ended_sign_in_notice_is_not_a_grade_notice`
  - 같음 「로그인이 끝나 저장하지 않았습니다 — 다시 로그인하세요」 차례 — value
- [ ] 구역 회차는 `app.py` 의 실행 핀 밖에서 돈다 — PKG PLAN 구역 본문이 시나리오 DB 핀(`pinned_connections`)을 스스로 잡는다. 적용 알림 창 안의 칸 고치기는 구역 본문이 소요대수에 들지 않은 수요를 다시 알리고, 공정 표시명 캐시가 비었으면 그 읽기가 DB 를 연다. 창은 시험 동안 넉넉히 늘린다(AppTest 회차는 사람 손보다 느리다). — `tests/test_grid_scopes.py::test_a_plan_scope_run_reads_the_database_under_its_own_pin`
  - 손으로 봄(위 문장으로)
- [ ] 공통 글 칸에는 풍선도 안내 문장(placeholder)도 없다 — 칸의 규칙은 연 회차의 알림과 Guide 가 말한다. — `tests/test_paste_form.py::test_every_paste_text_area_helper_has_no_tooltip_or_placeholder` · 파일 단위 규칙 UI-INP-07, UI-INP-08
  - 손으로 봄(위 문장으로)
- [ ] 앱 전체 회차·목표·저장 성공·같은 이름 거절·진척 비교 어느 회차든 같은 이벤트 칸 자리를 쓰고, 결과 알림은 그 한 자리의 표지에 실린다(토스트가 아니다). — `tests/test_shortening_baseline_notice.py::test_the_view_writes_the_same_event_slots_in_every_branch` · 규칙 UI-NTF-03
  - 같음 「html」
  - 같음 「success」 — flash
  - 보임 「기준선을 저장했습니다」 — markdown
  - 같음 「error」 — flash
  - 보임 「같은 이름」 — markdown
  - 안 보임 「같은 이름」 — value · warning
  - 보임 「.shk-prog-summary」 (소스 조각) — body · html
  - 보임 「진척 비교 요약」 — body · html
- [ ] 본문이 도는 사이 새 전체 실행이 시작했으면 본문이 끝나도 그 실행의 「아직 안 끝남」을 덮지 않는다. — `tests/test_sidebar_box_toggle.py::test_a_fragment_body_does_not_restore_over_a_run_that_began_meanwhile` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 앱 전체 재실행으로 끝날 수 있는 프래그먼트 본문(주요공정 프리셋 카드·조건 패널 팝업 본문)이 새 상호작용에 끊기면 그 뒤의 상자 클릭은 앱 전체로 물러난다 — 저장 뒤의 `st.rerun(scope="app")` 이 나가지 못했을 수 있어 본문이 저장 전 묶음을 보여 준다. 끝까지 돌았으면 앞 표지(끝남)로 돌아가 프래그먼트만 돈다(양성 대조). — `tests/test_sidebar_box_toggle.py::test_a_fragment_body_that_reruns_the_app_holds_the_run_open_until_it_finishes` · 파일 단위 규칙 UI-PRF-01
  - 같음 화면 값 `complete` = `True`
  - 같음 화면 값 `complete` = `reruns_fragment`
- [ ] 앱 전체 요청을 프래그먼트 회차로 바꾸면 브라우저가 이미 지운 `run_every` 시계를 다시 세울 회차가 오지 않는다 — 그 페이지의 여닫기는 앱 전체로 돈다. — `tests/test_sidebar_box_toggle.py::test_a_page_with_a_periodic_fragment_keeps_toggles_on_the_whole_app` · 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 프래그먼트 안 위젯의 요청은 프래그먼트 회차라 브라우저가 시계를 지우지 않는다 — 표가 서 있어도 그대로 프래그먼트만 돌린다. — `tests/test_sidebar_box_toggle.py::test_a_widget_inside_a_fragment_keeps_the_fragment_rerun` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 표는 그 실행의 표지다 — `run_every` 프래그먼트가 없는 새 전체 실행 뒤에는 여닫기가 다시 프래그먼트만 돌린다(양성 대조). — `tests/test_sidebar_box_toggle.py::test_leaving_the_page_brings_the_fragment_toggle_back` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 페이지가 `st.stop()` 으로 멈춘 실행 뒤에는 프래그먼트만 돈다. 새 상호작용이 끊은 실행 뒤에는 물러난다 — 끊긴 실행은 본문이 반쯤 그려진 채라, 프래그먼트만 돌리면 그대로 남는다(2026-10-14 브라우저 확인). — `tests/test_sidebar_box_toggle.py::test_only_a_run_the_page_stopped_itself_lets_the_box_skip_the_body` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 직전 실행이 끝났다는 표지가 없으면 물러난다. 기억 칸은 그래도 적는다. — `tests/test_sidebar_box_toggle.py::test_the_callback_does_not_rerun_the_fragment_before_a_completed_run` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 끝까지 돈 실행 뒤에 새 실행이 시작했으면(아직 도는 실행) 물러난다. — `tests/test_sidebar_box_toggle.py::test_the_callback_does_not_rerun_the_fragment_while_a_run_is_incomplete` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] (the callback falls back when another widget changed too) — `tests/test_sidebar_box_toggle.py::test_the_callback_falls_back_when_another_widget_changed_too` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 끝까지 돈 실행과 이번 실행의 페이지가 다르면(페이지를 옮기는 실행이 본문 전에 끊긴 경우) 물러난다. — `tests/test_sidebar_box_toggle.py::test_the_callback_falls_back_when_the_page_differs_from_the_completed_run` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)
- [ ] 양성 대조 — 이것이 없으면 아무것도 하지 않는 콜백도 위 두 검사를 통과한다. — `tests/test_sidebar_box_toggle.py::test_the_callback_reruns_only_the_fragment_after_a_completed_run` · 파일 단위 규칙 UI-PRF-01
  - 손으로 봄(위 문장으로)

## 여러 화면(이동 · 사이드바 · 탭 줄)

- [ ] 예전 배포로 되돌린 DB 도 화면은 그대로 열리고, 그 DB 를 여는 화면마다 상태 알림이 선다. — `tests/test_app_navigation.py::test_a_database_newer_than_the_code_is_warned_on_the_screens_that_open_it` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「GL-02」 차례 — alert
  - 앞이 같음 「시뮬레이션 DB가 이 코드보다 새 버전입니다(DB … · 코드」 (틀) — alert
  - 같음 「GL-02 · GL-06」 차례 — alert
  - 앞이 같음 「설비 DB가 이 코드보다 새 버전입니다」 — alert
- [ ] 조회기간 **밖** 달의 기준정보 오류로 계산이 멈추면 「✓ 적용」 대신 「계산 멈춤」이다. — `tests/test_app_navigation.py::test_a_stopped_calculation_withdraws_applied` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「밖의 달에 기준정보 오류가 있어 계산을 멈췄습니다」
  - 같음 「:material/block: 계산 멈춤」
- [ ] 공통 줄을 읽지 않는 구현 중 화면은 제목 · 패널에 공통 줄 없이 「샘플 데이터」 줄 하나만 세운다 — 본문 머리에는 스위치가 없다(2026-11-09 보드 T8). 줄은 이름 + 스위치(값 칸 단추가 아니다)이고 처음 연 세션은 켜짐이다. 다른 화면으로 가면 패널이 걷힌다. — `tests/test_app_navigation.py::test_an_unfinished_screen_puts_only_its_sample_row_in_the_panel` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「dynamic_capa_sample_data」 차례 — toggle · sidebar
  - 안 보임 toggle — toggle · main
  - 안 보임 「sidebar_conditions_box」 (소스 조각)
- [ ] 그룹 상자는 **페이지가 바뀐 회차에만** 규칙대로 되돌리고, 그 안에서는 사용자 뜻대로 둔다. — `tests/test_app_navigation.py::test_group_boxes_follow_the_page_only_when_the_page_changes` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 하위가 없는 그룹도 **상자에는 들어가되 펼침 장치는 갖지 않는다.** — `tests/test_app_navigation.py::test_groups_without_subpages_are_boxed_but_not_expandable` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄 — 못 푼 기대 `CAPA_CHATBOT.title`(코어 글을 풀지 못함)
  - 손으로 봄 — 못 푼 기대 `SCENARIO_MANAGEMENT.title`(코어 글을 풀지 못함)
- [ ] 그룹 상자는 **지금 보고 있는 페이지가 든 것 하나만** 펴진다. — `tests/test_app_navigation.py::test_only_the_group_holding_the_current_page_is_expanded` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] `Support` 상자와 앱 정보 카드는 화면마다 사이드바 최상위의 **같은 순번**이다. — `tests/test_app_navigation.py::test_support_and_the_credits_card_keep_one_sidebar_slot_on_every_screen` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 「조회 조건」 제목은 통합 조건 패널 **바로 앞**이다. — `tests/test_app_navigation.py::test_the_conditions_heading_stands_right_before_the_panel` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 같음 「sidebar_conditions_box」
- [ ] 패널은 **늘 펼친** 한 상자이고, 줄은 그 화면이 실제로 읽는 조건뿐이다(`PageSpec`). — `tests/test_app_navigation.py::test_the_conditions_panel_holds_only_the_rows_the_screen_reads` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 안 보임 「sidebar_conditions_box」 (소스 조각)
- [ ] `app.py` 는 실행마다 핀 함수를 새로 import 하므로 기록용 대역이 그대로 불린다. — `tests/test_app_navigation.py::test_the_equipment_db_is_pinned_only_on_the_screen_that_declares_it` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 실행 관리 머리(데이터를 읽지 않는 목차)는 앱 안에서 하위 여섯과 Static·Dynamic 머리로 가는 링크를 단다. 공통 조건도 조건 카드도 없어 「조회 조건」 구역이 서지 않고, 사이드바는 그 그룹만 편다. — `tests/test_app_navigation.py::test_the_execution_head_links_every_screen_of_its_group` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 생산 진도 상자는 하위 샘플 셋이 들어 다른 계산 그룹처럼 펼침 상자다(2026-11-04 검수 의견 prog-01). 머리 · 샘플 어느 화면에서나 그 상자만 펴지고, 상자 안 링크는 머리(「현황 요약」)와 샘플 셋이다. 화면 탭 상한(10)에 걸리지 않게 앞 시험과 따로 연다. 데이터를 읽지 않아 「조회 조건」 공통 줄이 서지 않는다. — `tests/test_app_navigation.py::test_the_production_progress_box_opens_on_its_head_and_every_sample` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] 실행 핀은 게으르다 — 그 회차에 DB 를 읽는 저장소 연결이 있을 때만 핀 하나를 더한다. — `tests/test_app_navigation.py::test_the_run_pin_opens_a_database_only_on_a_rerun_that_reads_it` · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)
- [ ] (the row stands on the equipment screens with this runs label) — `tests/test_equipment_scenario_session.py::test_the_row_stands_on_the_equipment_screens_with_this_runs_label`
  - 같음 「운영 일정 · r1」 — label
  - 보임 「:green-badge[공식 v1]」
- [ ] 배포 날 모두가 열람이다 — 첫 회차의 자동 쓰기(비교 · 주요 Case 메우기 · 사라진 지정 비우기 · 표시순서 첫 판)가 벽에 걸려 서는 화면이 없다. — `tests/test_grade_ui_calc.py::test_a_viewer_draws_every_calc_page_without_a_refusal` · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-NTF-03, UI-NTF-05, UI-NTF-09, UI-STA-04, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 가정 설비 시나리오 세션 — 설비 화면 머리 알림·잠금 글·Space 머리 줄이 그 이름을 싣는다. — `tests/test_tilde_names_pages.py::test_tilde_names_are_blocked_in_an_assumption_equipment_session`
  - 보임 「11~12월 증설」 — title
- [ ] (tilde names are blocked on every markdown element of the main screens) — `tests/test_tilde_names_pages.py::test_tilde_names_are_blocked_on_every_markdown_element_of_the_main_screens`
  - 보임 「시뮬~가정~A」
  - 보임 「시뮬~가정~A」 — title
  - 보임 「운영~일정~B」 — title
  - 보임 「VOC~제목~E」 — title
  - 보임 「공정~표시~D」 — title

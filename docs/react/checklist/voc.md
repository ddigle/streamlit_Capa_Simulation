# 화면별 점검표 — VOC (`voc`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/voc.py` · 주소 `voc`
- 항목 61(확신 상 3 · 중 33 · 하 25) · 화면에서 찾을 것이 있는 항목 39 · 손으로 볼 항목 12 · 찾을 것 136(화면 글 · 요소 100)
- 기계용: [`voc.json`](voc.json)

## UI-DAT-11 · 상태 표지는 일어난 것만 · 서로 어긋나지 않게

> 판단: 이 화면의 표지 둘이 서로 다른 말을 하나? 표지가 말하는 일이 실제로 일어났나?

- [ ] Admin 「부대공정」 앱 작성의 고친 표는 세션 칸이라 화면을 옮겨도 남고 새로고침에 사라진다 — Admin Area 탭 점과 머리 변경 칩 「저장 안 함」 한 줄이 같은 판정으로 함께 선다(UI-LAY-04 · UI-DAT-11). 떠나도 남으므로 떠나기 확인 글에는 들지 않는다. 펼친 판과 같아지면 둘 다 걷힌다. — `tests/test_page_tabs.py::test_extra_process_editor_edits_mark_the_tab_and_the_change_chip_together` · 확신 중 · 규칙 UI-DAT-11, UI-LAY-04
  - 같음 화면 값 `test_marks` = `{ADMIN_AREA.path: UNSAVED_NOTE}`
  - 같음 화면 값 `test_leave` = ``
  - 같음 화면 값 `test_marks` = `{}`
  - 같음 화면 값 `test_changes` = `[]`

## UI-LAY-04 · 여러 화면에 걸친 상태는 머리 한 곳

> 판단: 이 상태를 다른 화면에 가서도 알아야 하나? 그렇다면 머리.

- [ ] Admin 「부대공정」 앱 작성의 고친 표는 세션 칸이라 화면을 옮겨도 남고 새로고침에 사라진다 — Admin Area 탭 점과 머리 변경 칩 「저장 안 함」 한 줄이 같은 판정으로 함께 선다(UI-LAY-04 · UI-DAT-11). 떠나도 남으므로 떠나기 확인 글에는 들지 않는다. 펼친 판과 같아지면 둘 다 걷힌다. — `tests/test_page_tabs.py::test_extra_process_editor_edits_mark_the_tab_and_the_change_chip_together` · 확신 중 · 규칙 UI-DAT-11, UI-LAY-04
  - 같음 화면 값 `test_marks` = `{ADMIN_AREA.path: UNSAVED_NOTE}`
  - 같음 화면 값 `test_leave` = ``
  - 같음 화면 값 `test_marks` = `{}`
  - 같음 화면 값 `test_changes` = `[]`

## UI-NTF-03 · 동작 결과는 알림창 하나로

> 판단: 사용자가 그 자리에서 고쳐야 할 것이 있나? 없으면 알림창.

- [ ] 다른 세션이 그 사이 지운 글에 답변을 남기면 거짓 성공 대신 거절을 알린다(2026-10-26 E2E). — `tests/test_voc_page.py::test_a_reply_to_a_post_deleted_by_another_session_is_refused_and_kept` · 확신 중 · 규칙 UI-NTF-03
  - 안 보임 warning — warning
  - 같음 「지워진 글에 적은 답변」 차례 — value · code

## UI-NTF-09 · 되돌릴 수 없는 결과는 누르기 전에 보이게

> 판단: 이 단추를 잘못 눌렀을 때 되돌릴 길이 있나? 없다면 그 결과가 누르기 전에 보이나(풍선 · 확인 창 · 곁 한 줄)? 확인 창 글이 값 줄 · 체크 글의 수를 넘어 문장을 늘어놓지 않나?

- [ ] 「닫기」 는 글을 되돌릴 수 없이 버린다 — 누르기 전에 풍선이 말한다(UI-NTF-09). — `tests/test_voc_page.py::test_the_close_button_warns_that_the_kept_reply_goes_away` · 확신 중 · 규칙 UI-NTF-09
  - 보임 「되돌릴 수 없습니다」 button `voc_kept_reply_close` — help · button

## 규칙 id 없음 — 시험 파일별

### tests/test_grade_ui_calc.py

- [ ] (voc manage buttons are the developers and posting is everyones) — `tests/test_grade_ui_calc.py::test_voc_manage_buttons_are_the_developers_and_posting_is_everyones` · 확신 상 · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-NTF-03, UI-NTF-05, UI-NTF-09, UI-STA-04, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] (with sign in off the operational server stops only the developers part) — `tests/test_grade_ui_calc.py::test_with_sign_in_off_the_operational_server_stops_only_the_developers_part` · 확신 상 · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-NTF-03, UI-NTF-05, UI-NTF-09, UI-STA-04, UI-STA-05
  - 보임 「:material/autorenew: 자동 갱신」 — label · tabs · main
  - 안 보임 「설정 저장」
  - 안 보임 「지금 실행」
  - 안 보임 「답변 완료로 표시」
  - 보임 「글 올리기」

### tests/test_page_tabs.py

- [ ] VOC 「적어 둔 답변」 은 세션 칸이라 화면을 옮겨도 남지만 새로고침 · 테마 전환에는 사라진다 — 「잃을 것」 이다(아침 보드 X1). 어느 화면에서나 VOC 탭에 점, 머리 변경 칩 「저장 안 함」 에 한 줄이 선다. 떠나도 남으므로 떠나기 확인 글에는 들지 않는다. 닫으면 둘 다 걷힌다. — `tests/test_page_tabs.py::test_a_kept_voc_reply_marks_the_voc_tab_and_the_change_chip_from_any_page` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 화면 값 `test_marks` = `{_VOC_PAGE: '적어 둔 답변 2건'}`
  - 같음 화면 값 `test_leave` = ``
  - 같음 화면 값 `test_marks` = `{}`
  - 같음 화면 값 `test_changes` = `[]`

### tests/test_voc_draft_keeper.py

- [ ] VOC 화면은 폼 두 칸의 선택자와 지금 폼 세대, 세션 표지를 넘긴다. 세션 표지는 회차를 건너 같고, 글을 올리면 세대가 올라 브라우저가 초안을 버린다. — `tests/test_voc_draft_keeper.py::test_the_voc_page_hands_the_form_keys_and_generation_to_the_keeper` · 확신 중
  - 같음 「capa-voc-post-draft」
  - 같음 「VO-02」 — code · alert
  - 같음 「info」 — level · alert
  - 같음 「event」 — code · alert
  - 보임 「되살렸습니다」 — short · alert
  - 보임 「탭을 닫으면 사라집니다」 — full · alert
  - 같음 「.st-key-voc_post_title input」 (소스 조각)
  - 같음 「.st-key-voc_post_body textarea」 (소스 조각)
  - 보임 「글을 올렸습니다.」 — value

### tests/test_voc_page.py

- [ ] 위 글에서 무엇을 해도 아래 글에 체크해 둔 「삭제 확인」 옆 「글 삭제」 단추가 남는다. — `tests/test_voc_page.py::test_a_checked_delete_confirm_keeps_its_button_after_acting_on_another_post` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
  - 같음 「」 text_area `f'voc_reply_body_{upper}'` — value · text_area
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「」 text_input `voc_post_title` — value · text_input
  - 같음 「」 text_area `voc_post_body` — value · text_area
  - 같음 「새 글 · 위 글 · 아래 글」 차례
- [ ] (a double click of a reply on two runs replies once) — `tests/test_voc_page.py::test_a_double_click_of_a_reply_on_two_runs_replies_once` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「확인했습니다.」 차례 — body
  - 보임 「답변을 남겼습니다.」 — value
  - 같음 「」 text_area `f'voc_reply_body_{post_id}'` — value · text_area
- [ ] 더블클릭은 두 회차의 콜백이 수 ms 차이로 같은 세대 0 을 보아 같은 글이 두 건 올랐다. — `tests/test_voc_page.py::test_a_double_click_on_two_runs_posts_once` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「」 text_input `voc_post_title` — value · text_input
  - 같음 「」 text_area `voc_post_body` — value · text_area
- [ ] 첫 답변 앞뒤로 key 있는 글 상자와 답변 칸의 자리가 그대로다(2026-10-05 E2E). — `tests/test_voc_page.py::test_a_first_reply_keeps_the_post_box_and_reply_form_in_place` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
  - 끝이 같음 「답변 1」
- [ ] 화면 탭 점 · 머리 변경 칩은 페이지 앞에서 `voc_draft_keeper.kept_reply_count` 로 적어 둔 답변을 센다 — 화면이 그 칸에 적고 「닫기」 가 걷는다(아침 보드 X1 — 새로고침 · 테마 전환 앞에서 묻는다). — `tests/test_voc_page.py::test_a_kept_reply_is_counted_where_the_unsaved_marks_read_it` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 글이 화면 아래쪽이면 거절 직후 「적어 둔 답변」 은 창 위로 벗어나 있다. 다음 회차에 꺼내 버리면 다른 글을 처리하는 사이 맨 위를 한 번도 보지 않은 답변이 사라진다(u2-06). — `tests/test_voc_page.py::test_a_kept_reply_stays_until_it_is_closed` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「보지 못한 답변」 차례 — value · code
  - 안 보임 code — code
  - 안 보임 「voc_kept_reply_close」 — button
- [ ] 「답변 완료로 표시」를 0.2~0.45초 간격으로 두 번 누르면, 첫 회차가 끝나 같은 자리에 선 새 세대의 「미답변으로 되돌리기」 에 둘째 누름이 닿아 글이 다시 미답변이 됐다(2026-10-27 E2E — 알림도 없었다). 그 단추는 세대가 맞아 지나간 화면 거름에 걸리지 않는다. 쓰기 직후 `TRAILING_PRESS_SECONDS` 안의 그 누름은 더블클릭의 둘째로 보고 되돌리지 않는다. 창이 지난 누름은 일부러 되돌리는 것이다. AppTest 의 두 회차 사이 시간이 들쭉날쭉해 창은 시험이 정한다. — `tests/test_voc_page.py::test_a_press_on_the_replacing_unresolve_button_right_after_resolving_does_not_undo_it` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 글이 남아 있어도 VOC 필터에서 빠지면 그 회차에 상자가 서지 않는다 — 거절 칸도 적은 답변도 상자 안이라 알림 없이 사라지고, 필터를 끄면 그제야 거절만 뒤늦게 떴다(2026-11-08 u2-05 검토). — `tests/test_voc_page.py::test_a_refused_reply_on_a_post_the_filter_dropped_meanwhile_is_kept` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 안 보임 error — error
- [ ] 상자가 서는 글은 그대로 곁 칸이 거절을 받고 적은 답변이 칸에 남는다 — 맨 위로 올리지 않는다. — `tests/test_voc_page.py::test_a_refused_reply_stays_in_its_box_while_the_filter_still_shows_the_post` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「작성자를 입력하세요.」 차례 — value · error
  - 같음 「필터 안 글에 적은 답변」 text_area `reply_key` — value · text_area
  - 안 보임 code — code
- [ ] 작성자를 빠뜨려 거절된 글은 제목·내용을 **지우지 않는다**(2026-10-05 E2E). — `tests/test_voc_page.py::test_a_rejected_post_keeps_what_was_typed_and_a_saved_one_clears` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「작성자를 입력하세요.」 — value · error
  - 같음 「제목 A」 text_input `voc_post_title` — value · text_input
  - 같음 「길게 적은 내용」 text_area `voc_post_body` — value · text_area
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「」 text_input `voc_post_title` — value · text_input
  - 같음 「」 text_area `voc_post_body` — value · text_area
- [ ] 거절 문구는 글 상자 안 늘 서 있는 칸에 선다 — 생기고 빠져도 아래 단추 줄 자리가 그대로다. — `tests/test_voc_page.py::test_a_rejected_reply_keeps_its_text_and_a_saved_one_clears` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「작성자를 입력하세요.」 — value · error
  - 같음 「확인했습니다.」 text_area `reply_key` — value · text_area
  - 보임 「답변을 남겼습니다.」 — value
  - 같음 「」 text_area `reply_key` — value · text_area
- [ ] 저장소는 입력을 글 확인보다 먼저 본다 — 작성자가 빈 세션의 거절이 지운 글 상자 안 칸에 담겨 어디에도 그려지지 않았고 적은 답변까지 사라졌다(2026-11-08 미검증 경로 점검 u2-05). — `tests/test_voc_page.py::test_a_reply_refused_for_its_input_on_a_deleted_post_still_says_the_post_is_gone` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 안 보임 error — error
- [ ] 쓰기와 읽기가 함께 실패하면 본문이 데이터 Error 에서 멈춰 상자가 서지 않는다. 답변이 남지 않았다는 말 없이 적은 글이 사라졌고, 풀린 뒤에야 거절만 뒤늦게 떴다(2026-11-08 u2-05 검토). — `tests/test_voc_page.py::test_a_reply_that_failed_while_the_posts_cannot_be_read_is_kept` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「FL-04」 — code
  - 앞이 같음 「답변을 남기지 못했습니다. 적어 둔 답변은 화면 맨 위에 둡니다.」 — value
  - 같음 「잠금 중 보낸 답변」 차례 — value · code
  - 안 보임 error — error
  - 같음 「」 text_area `reply_key` — value · text_area
- [ ] 지우기를 끝낸 글의 누름이 한 번 더 들어와도 다시 지우지 않는다. — `tests/test_voc_page.py::test_a_second_press_of_a_finished_delete_writes_nothing_and_notifies_only_its_tail` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「글을 지웠습니다.」 — value
- [ ] 「답변 완료로 표시」를 빠르게 두 번 눌러도 되돌아가지 않고, 답변도 한 번만 남는다. — `tests/test_voc_page.py::test_a_second_press_of_resolve_or_reply_does_not_repeat_it` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
  - 같음 「」 text_area `f'voc_reply_body_{post_id}'` — value · text_area
- [ ] 남은 글 위에 또 거절되면 앞 글을 덮지 않고, 겹쳐 온 같은 글은 두 번 붙이지 않는다(u2-06). — `tests/test_voc_page.py::test_a_second_refusal_adds_to_the_kept_reply_instead_of_replacing_it` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 빠른 두 번 누름 — 올린 폼의 제출이 한 번 더 들어와도 같은 글을 또 올리지 않는다. — `tests/test_voc_page.py::test_a_second_submit_of_a_posted_form_neither_posts_nor_refills` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「」 text_input `voc_post_title` — value · text_input
  - 같음 「」 text_area `voc_post_body` — value · text_area
- [ ] 「글 올리기」를 0.15~0.3초 간격으로 두 번 누르면 둘째 누름이 방금 비운 새 폼에 닿는다 (2026-10-26 E2E). 한 건만 올라가지만 성공 알림 대신 「제목을 입력하세요.」가 남았다. 쓰기 직후 (`TRAILING_PRESS_SECONDS`) 의 **빈** 제출은 그 꼬리로 보고 성공을 다시 알린다. 창이 지난 빈 제출은 그대로 거절한다. AppTest 의 두 회차 사이 시간이 들쭉날쭉해 창은 시험이 정한다. — `tests/test_voc_page.py::test_a_slow_second_press_on_the_cleared_post_form_keeps_the_success` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「글을 올렸습니다.」 차례 (조건부) — value
  - 같음 「제목을 입력하세요.」 차례 (조건부) — value · error
- [ ] 「답변 남기기」도 같다 — 느린 두 번 누름의 빈 제출이 「답변 내용을 입력하세요.」를 남기지 않는다. — `tests/test_voc_page.py::test_a_slow_second_press_on_the_cleared_reply_form_keeps_the_success` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
  - 같음 「답변을 남겼습니다.」 차례 (조건부) — value
  - 같음 「답변 내용을 입력하세요.」 차례 (조건부) — value · error
- [ ] 「글 올리기」를 거의 동시에(0.05초 안) 두 번 누르면 둘째 누름이 아직 옛 화면의 폼에 닿는다 (2026-10-26 E2E). 지나간 세대라 쓰지 않고 끝나는데, 앞 회차가 꺼내 그린 「글을 올렸습니다.」를 그 회차가 지워 한 건 올라갔는데 알림이 남지 않았다. 쓰기 직후의 그 누름은 성공을 다시 알린다. 창이 지난 옛 화면의 누름은 알리지 않는다. AppTest 는 누른 화면의 위젯 값을 붙잡아 한 번 더 보낸다. — `tests/test_voc_page.py::test_a_very_fast_second_press_on_the_old_post_form_keeps_the_success` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「글을 올렸습니다.」 — value
  - 같음 「」 text_input `voc_post_title` — value · text_input
- [ ] 「답변 남기기」도 같다 — 옛 화면의 답변 폼에 닿은 둘째 누름이 「답변을 남겼습니다.」를 지우지 않는다. — `tests/test_voc_page.py::test_a_very_fast_second_press_on_the_old_reply_form_keeps_the_success` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
- [ ] 글을 올린 회차가 쓴 뒤 둘째 누름이 아닌 조작에 끊기면 세대는 그대로다. 그 뒤 글을 고쳐 누른 올리기를 세대만 보는 표지가 「이미 썼다」 로 보고 쓰지 않은 채 성공을 알리고 폼을 비웠다 — 고친 글이 말없이 사라졌다(2026-10-26 리뷰). 표지는 입력 지문도 들어 고친 글은 새로 올린다. — `tests/test_voc_page.py::test_an_edited_post_after_an_interrupted_one_posts` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「제목 A」 차례
  - 같음 「제목 A · 제목 B」 차례
  - 보임 「글을 올렸습니다.」 — value
- [ ] (an opened post stays open after a reply) — `tests/test_voc_page.py::test_an_opened_post_stays_open_after_a_reply` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「답변을 남겼습니다.」 — value
  - 끝이 같음 「답변 1」
- [ ] (an opened post stays open after a trip to another screen) — `tests/test_voc_page.py::test_an_opened_post_stays_open_after_a_trip_to_another_screen` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 다른 세션이 이미 지운 글을 옛 화면에서 「글 삭제」 하면 「글을 지웠습니다.」 가 떴다(E2E r3). 답변·답변 완료 표시와 같은 「그 사이 지운 글입니다」 를 알림창 · Alarm 에 낸다(`FL-03`). — `tests/test_voc_page.py::test_deleting_a_post_deleted_by_another_session_says_it_was_already_gone` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 안 보임 warning — warning
- [ ] 「답변 완료로 표시」 · 「미답변으로 되돌리기」 는 저장되는 누름이라 알림창에 결과를 낸다 — 배지는 글 상자를 펴야 보인다(아침 보드 a2 「VOC 표시만 알림을 낸다」). 겹쳐 온 둘째 누름은 다시 쓰지 않고 같은 알림만 다시 적는다. — `tests/test_voc_page.py::test_marking_a_post_answered_or_open_again_says_so_in_the_popup` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「답변 완료로 표시했습니다.」 차례 — value
  - 안 보임 success — success
  - 같음 「미답변으로 되돌렸습니다.」 차례 — value
- [ ] 다른 세션이 지운 글의 「답변 완료로 표시」는 알림 없이 글만 사라지지 않고 거절을 알린다. — `tests/test_voc_page.py::test_resolving_a_post_deleted_by_another_session_is_refused` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 안 보임 warning — warning
  - 안 보임 code — code
- [ ] (the author survives a trip to another screen) — `tests/test_voc_page.py::test_the_author_survives_a_trip_to_another_screen` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 같음 「검증자A」 text_input `voc_author` — value · text_input
- [ ] 제목·작성자는 마크다운으로 그려지는 글 상자 라벨·답글 caption 에서도 적은 글자 그대로다. — `tests/test_voc_page.py::test_the_title_and_authors_show_as_typed_not_as_markdown` · 확신 중 · 파일 단위 규칙 UI-INP-05, UI-STA-05
  - 보임 「A\~B\~C 단가 \$1\.2 \!\[x\]\(http\:\/\/127\.0\.0\.1\:9\/a\.png\) · \*익명\* · 」
  - 안 보임 「![x](」 (소스 조각)
  - 끝이 같음 「답변 1」
  - 앞이 같음 「\_답변\_ · 」 — value · caption

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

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
- [ ] 표준 목표 「붙여넣기 적용」 — 끊긴 첫 붙여넣기 뒤 다른 표를 붙여 누른 적용이 쓰이지 않고 성공만 떴다(저장값은 첫 표 그대로). — `tests/test_write_entry_points.py::test_a_different_paste_after_an_interrupted_one_saves_it` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `race_writes` = `2`
- [ ] 「기준선 저장」(콜백) — 끊긴 첫 저장 뒤 다른 이름으로 누른 저장이 쓰이지 않고 첫 기준선 이름으로 성공이 떴다. — `tests/test_write_entry_points.py::test_a_differently_named_baseline_after_an_interrupted_one_saves_it` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 보임 「기준선을 저장했습니다 — 「끊긴 뒤 둘째 기준선」」
- [ ] 사이드바 「신규 리비전 저장」 — 첫 저장 뒤 끊긴 세션에서 다른 이름으로 누른 저장이 쓰이지 않고 「신규 리비전 r2를 저장했습니다」 와 첫 저장 스냅샷 활성화로 끝났다. — `tests/test_write_entry_points.py::test_a_differently_named_sidebar_save_after_an_interrupted_one_writes` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `test_saved_revision_name` = `둘째 저장안`
  - 같음 화면 값 `test_activation_path` = `저장`
  - 같음 화면 값 `sidebar_revision_save_generation` = `1`
- [ ] 같은 이름이라도 그 사이 편집을 적용했으면(편집본 토큰이 바뀜) 새 저장이다 — 옛 스냅샷을 활성화하면 적용한 편집이 말없이 사라졌다. — `tests/test_write_entry_points.py::test_a_same_named_sidebar_save_of_new_edits_after_an_interrupted_one_writes` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `sidebar_revision_save_generation` = `1`
- [ ] 파생 「새 시나리오로 저장」(연도 Shift) — 옛 코드는 둘째 회차가 같은 이름으로 거절됐다. — `tests/test_write_entry_points.py::test_a_second_press_of_a_derived_save_creates_once` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 손으로 봄(위 문장으로)
- [ ] 설비 시나리오 「새 시나리오 만들기」 — 옛 코드는 둘째 회차가 같은 이름으로 거절됐다. — `tests/test_write_entry_points.py::test_a_second_press_of_an_equipment_scenario_branch_creates_once` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `equipment_scenario_manage_generation_v1` = `1`
- [ ] 표준 목표 「붙여넣기 적용」 — 옛 코드는 둘째 회차가 같은 표를 한 번 더 썼다. — `tests/test_write_entry_points.py::test_a_second_press_of_the_availability_paste_saves_once` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `race_writes` = `1`
- [ ] 「기준선 저장」(콜백) — 옛 코드는 둘째 회차가 같은 이름으로 거절돼 성공 대신 거절이 섰다. — `tests/test_write_entry_points.py::test_a_second_press_of_the_baseline_save_saves_once` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 「겹친 기준선」 차례
  - 보임 「기준선을 저장했습니다 — 「겹친 기준선」」
  - 안 보임 「저장하지 않았습니다」
  - 같음 화면 값 `equipment_shortening_baseline_form_generation` = `1`
- [ ] 사이드바 「신규 리비전 저장」(스피너 몇 초) — 옛 코드는 같은 리비전을 두 건 남겼다. — `tests/test_write_entry_points.py::test_a_second_press_of_the_sidebar_revision_save_saves_once` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 같음 화면 값 `test_saved_revision_name` = `겹친 저장안`
  - 같음 화면 값 `test_activation_path` = `저장`
  - 같음 화면 값 `sidebar_revision_save_generation` = `1`
- [ ] 쓴 뒤 활성화가 실패하면 「저장하지 못했습니다」 가 아니라 저장했다고 알린다(리비전은 이미 DB 에 있다). 같은 입력으로 다시 누르면 다시 쓰지 않고 든 결과로 불러오기만 다시 한다. — `tests/test_write_entry_points.py::test_a_sidebar_save_whose_activation_fails_says_it_saved_and_reloads_on_the_next_press` · 확신 하 · 파일 단위 규칙 UI-STA-05
  - 보임 「신규 리비전 r2를 저장했지만」 — value · error
  - 안 보임 「저장하지 못했습니다」 — value · error
  - 같음 「불러오기 실패안」 차례
  - 같음 화면 값 `test_activation_path` = `저장`
  - 같음 화면 값 `sidebar_revision_save_generation` = `1`

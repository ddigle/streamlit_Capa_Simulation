# 화면별 점검표 — 표준 대비 재공 현황 (구현중) (`wip_status`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/wip_status.py` · 주소 `wip_status` · 구현중
- 항목 9(확신 상 3 · 중 5 · 하 1) · 화면에서 찾을 것이 있는 항목 4 · 손으로 볼 항목 5 · 찾을 것 35(화면 글 · 요소 30)
- 기계용: [`wip_status.json`](wip_status.json)

## UI-CON-03 · 같은 역할은 같은 꼴

> 판단: 이 상자는 옆 상자와 모양 · 차례가 같은가? 다르면 그 까닭이 선언에 있나 — 한 화면의 공간 때문이라면 다르게 두지 않는다.

- [ ] 숨긴 화면을 주소 · 탭 · 알림으로 열면 본문 대신 Admin Area 와 같은 멈춤이다(「개발자만 여는 화면입니다」 + 「HOME 으로」 — UI-CON-03). 화면 파일이 돌지 않아 「샘플 데이터」 스위치가 없고, 사이드바 조회 조건 구역(재공은 시나리오를 읽는 선언이다)도 머리 띠 「합성 샘플」 표지도 서지 않는다 — 스위치를 켠 세션이어도. 같은 주소의 개발자는 본문 · 패널 · 표지가 그대로 선다. — `tests/test_grade_ui_core.py::test_an_unfinished_screen_opened_by_address_stops_like_the_admin_area` · 확신 상 · 규칙 UI-CON-03
  - 손으로 봄(위 문장으로)

## UI-CON-04 · 같은 꼴은 공용 부품 하나

> 판단: 이 꼴을 다른 화면도 그리나? 그렇다면 같은 함수를 부르나?

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-INP-04 · 적용형 입력은 단추 상태가 말한다

> 판단: 적용 전후가 같을 때 단추가 그렇다고 말하나?

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-LAY-02 · 조건은 사이드바 조회 조건 패널 하나

> 판단: 이 조건을 바꾸면 이 화면 결과가 바뀌나? 아니면 줄을 세우지 않는다. 공정이면 이 화면은 보내나 · 받나 · 따라가나(다섯 규칙 가운데 어디)? 공용 값을 이 두 모듈 밖에서 만지지 않나?

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-LAY-06 · 옮기면 쓰는 차례로 다시 짠다

> 판단: 옮긴 뒤 가장 자주 쓰는 칸이 첫 화면에 보이나?

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-STA-03 · 건 조건은 옮겨 다녀도 남는다

> 판단: 다른 화면에 다녀오면 내가 건 조건이 그대로인가?

- [ ] 운영 서버에서도 한 번 켜면 그 세션 동안 켜짐이다 — 재공 현황에서 켠 값이 Dynamic Capa 의 패널 줄과 가용설비 현황의 본문 스위치로 넘어가고, 다시 끈 값도 넘어간다(같은 공유 키 — UI-STA-03). 처음 값은 아직 스위치를 그리지 않은 세션에만 걸린다. — `tests/test_sample_switch_default.py::test_a_turned_switch_keeps_its_value_across_screens_on_the_operational_server` · 확신 상 · 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] (wip status page renders filtered step product grid) — `tests/test_wip_status_page.py::test_wip_status_page_renders_filtered_step_product_grid` · 확신 중 · 규칙 UI-CON-04, UI-INP-04, UI-LAY-02, UI-LAY-06, UI-TXT-01, UI-TXT-02
  - 같음 「표준 대비 재공 현황」 — value · title
  - 안 보임 「-badge[」 (소스 조각) — value · markdown · main
  - 안 보임 multiselect — multiselect · main
  - 같음 「공정 · 제품」 차례 — label · multiselect · sidebar
  - 끝이 같음 「조건 적용」 — label · button · sidebar
  - 같음 「공정 · 제품」 차례 — label · multiselect
  - 같음 「P-Process · T-Process」 차례 — options · multiselect
  - 같음 「Product-B · Product-A」 차례 — options · multiselect
  - 같음 화면 값 `captured_wip_products` = `['Product-B', 'Product-A']`
  - 같음 화면 값 `captured_wip_steps` = `['P100', 'T100']`
  - 다름 화면 값 `captured_wip_labels` = `None`
  - 같음 화면 값 `captured_wip_days` = `11`
  - 끝이 같음 「조건 적용」 — label · button
  - 같음 「선택 경로 · 오늘 표준 충족 · 오늘 Flow 부족 · 표준 미설정」 차례 — label · metric
  - 보임 「Flow 막대는 표준 이상이면 초록색」 — help · markdown · value
  - 보임 「11일」 — help · markdown · value
  - 안 보임 「Flow 막대」 — value · caption

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 공정이나 제품을 다 비우면 그릴 것이 없어 멈춘다 — 파란 안내 상자 · 하는 법 없이 회색 평문 한 줄이다(설계 규칙 UI-TXT-04). — `tests/test_wip_status_page.py::test_wip_status_page_without_a_choice_stops_on_one_plain_line` · 확신 중 · 규칙 UI-TXT-04
  - 안 보임 info — info
  - 보임 「고른 공정 또는 제품이 없습니다.」 — value · caption
  - 안 보임 metric — metric
  - 같음 「표시할 공정 선택」 — label · popover · sidebar

## 규칙 id 없음 — 시험 파일별

### tests/test_page_tabs.py

- [ ] 탭 이름은 「(구현중)」 을 떼고, 그 말은 이름 곁 「구현중」 표지 + 풍선이 한다(2026-11-09 보드 T8 (가) — 본문 머리에는 배지 줄을 두지 않는다). 풍선은 선언의 원천 이름이고, 샘플을 켠 동안만 「합성 샘플로 미리 봄」 을 붙인다. — `tests/test_page_tabs.py::test_a_tab_label_drops_only_the_implementing_suffix` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 「표준 대비 재공 현황」 — label
  - 손으로 봄 — 못 푼 기대 `WIP_STATUS.title`(코어 글을 풀지 못함)
  - 같음 「구현 중 — 재공 실적 DB 미연결 · 화면은 합성 샘플로 미리 봄」 — wip
  - 같음 「」 — wip
  - 같음 「구현 중 — 재공 실적 DB 미연결」 — wip

### tests/test_wip_status_page.py

- [ ] 설비 DB 가 비면 입력 표가 없는 이 화면에 "입력 표에 행이 없습니다" 오류가 떴다. 채울 입력이 빠진 멈춤은 「데이터 Error」 마크다 — 자리에 노란 상자 · 「표준 목표 열기」 링크가 없고 글은 알림이며, 그 줄의 「그 화면으로」 가 표준 목표를 연다. — `tests/test_wip_status_page.py::test_an_empty_equipment_db_stops_with_the_mark_and_the_alarm_opens_the_target` · 확신 중
  - 안 보임 error — error
  - 안 보임 warning — warning
  - 안 보임 「표준 목표」 — value · caption
  - 같음 「재공 현황을 그리지 못했습니다 — 주차별 가용대수 없음」 — short
  - 보임 「주차별 가용대수가 없어」 — full
  - 안 보임 「`」 — full
  - 앞이 같음 「재공 현황 — 」 — full
  - 안 보임 「여기」 — full
  - 안 보임 multiselect — multiselect
  - 안 보임 metric — metric
- [ ] 표준 대비 재공은 `PageContext` 를 쓰지 않아 회차에 한 번 부하 예외 선언 판을 읽고, 경로 선택지 · 주차 표준 두 계산 키가 그 한 판으로 접힌다 — 두 키의 둘째 칸이 같은 계산 토큰이다(AGENTS 5장 45). — `tests/test_wip_status_page.py::test_both_calculation_keys_fold_the_declaration_read_once_this_run` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 머리에는 배지 줄(「구현중 · 인터랙티브 프로토타입 · … 미연결」)이 없다 — 구현 중 표지는 화면 탭 이름 곁, 합성 샘플 표지는 머리 띠다(2026-11-09 보드 T8). 「샘플 데이터」 는 사이드바 줄이고 끄면 자리 표지 「… 연결 대기」 가 무엇을 기다리는지 말한다. — `tests/test_wip_status_page.py::test_the_head_has_no_badge_line_on_either_side_of_the_switch` · 확신 중
  - 손으로 봄(위 문장으로)

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 화면은 기억한 Figure 를 그리기만 한다. 실제 격자로 두 번 그린 뒤에도 메모의 Figure 는 같은 객체이고 그 입력으로 새로 만든 것과 JSON 이 같다 — 받은 쪽이 고치면 다음 회차가 낡은 그림을 다시 쓴다. — `tests/test_wip_grid_figure_memo.py::test_the_page_leaves_the_remembered_figure_as_built` · 확신 하
  - 손으로 봄(위 문장으로)

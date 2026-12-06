# 화면별 점검표 — 제약 시뮬레이션 (`constraint_simulation`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/constraint_simulation.py` · 주소 `constraint_simulation`
- 항목 109(확신 상 4 · 중 83 · 하 22) · 화면에서 찾을 것이 있는 항목 93 · 손으로 볼 항목 10 · 찾을 것 362(화면 글 · 요소 305)
- 기계용: [`constraint_simulation.json`](constraint_simulation.json)

## UI-ACC-02 · 좁은 폭에서는 줄이고 · 합치고 · 쌓는다

> 판단: 창을 반으로 줄이면 무엇이 잘리거나 겹치나?

- [ ] 설비 일정이 서지 않는 공정(빈 설비 DB)은 멈춘 갈래다 — 카드에는 잠긴 빈 고르기 칸이 제 key 로 선다(카드 모양이 같게 — 페이지 위젯은 key 를 받는다, AGENTS 9장). 정본은 건드리지 않는다. — `tests/test_constraint_simulation_holdings_page.py::test_a_stopped_branch_stands_an_idle_picker` · 확신 중 · 규칙 UI-ACC-02
  - 수 multiselect = `1` — multiselect · label
  - 같음 「고를 호기 없음」 — placeholder · multiselect
  - 앞이 같음 「설비 일정이 서는 공정에서 고릅니다.」 — help · multiselect
  - 같음 화면 값 `constraint_sim_held_units` = `{DYNAMIC_PROCESS: ['CA-01']}`

## UI-INP-07 · 못 하는 조작은 잠그고, 없는 기능만 숨긴다

> 판단: 이 조작은 지금만 못 하나(→ 잠금 + 까닭), 이 화면에 아예 없나(→ 숨김)? 잠근 단추가 서버가 판정해야 하는 단추인가? 꺼진 단추의 까닭 풍선을 마우스와 키보드로 열 수 있나? 등급 때문에 못 하는 것인가(→ 숨김 — 예외), 그 자리가 값을 보이던 곳인가(→ 값만)?

- [ ] 보유 0 · 신규 끔이 기본 — 1판과 같은 요약이고 설비 일정 칸은 받지 않는다(끈 세션 비용 0). — `tests/test_constraint_simulation_options_page.py::test_the_defaults_keep_the_first_version_and_skip_the_timeline` · 확신 중 · 규칙 UI-INP-07
  - 앞이 같음 「「신규 설비는 개조 없이」 를 켜면 씁니다.」 — help
  - 같음 「1대」
  - 앞이 같음 「1번에 나눠 개조 · 첫 비가동 」
  - 안 보임 「보유」
  - 안 보임 「신규」
  - 안 보임 「개조 없이 쓰는 전용」

## UI-NTF-02 · 상태 경고는 자리에 세우지 않는다

> 판단: 이 글은 조건이 사라지면 같이 사라지나? 그렇다면 상태다 — 알림으로. 고칠 입력이 다른 화면이면 그 줄이 그 화면을 열고, 전문만 읽어도 어느 화면의 일인지 아나?

- [ ] HOME 칸으로 연 공정 Capa 상세(설비 「공식 고정」)의 머리 링크로 넘어오면 이 화면은 세션의 가정 시나리오로 계산한다(D6) — 기준이 말없이 바뀌지 않게 그 공정·그 방문 동안 상태 알림 (`CS-03`)이 선다(2026-10-25 E2E #39 — 자리에 그리지 않는다, 설계 규칙 UI-NTF-02). 다른 공정을 고르거나 다른 화면에 다녀오면 「해소」 로 닫히고, 사이드바로 온 방문·공식 세션에는 서지 않는다. — `tests/test_constraint_simulation_page.py::test_arriving_from_a_home_locked_detail_says_the_equipment_is_the_session_one` · 확신 중 · 규칙 UI-NTF-02
  - 안 보임 info — info
  - 안 보임 「공정 Capa 상세는 HOME 칸에서」
- [ ] 개조 창 첫날이 오늘보다 앞이면 그래프 · 계산표가 「제때 시작했다면」 의 값이라는 가정을 상태 알림(`CS-04`)으로 남긴다 — 자리에는 그리지 않는다(설계 규칙 UI-NTF-05 · UI-NTF-02). 전문은 창마다 날짜 · 대수와 「이미 지난 날짜」 꼬리다. 개조를 끄면 창이 없어 「해소」 다. — `tests/test_constraint_simulation_page.py::test_late_modification_windows_raise_a_state_alert_not_a_place_line` · 확신 중 · 규칙 UI-NTF-02, UI-NTF-05
  - 같음 「check」 — level
  - 앞이 같음 「첫날이 지난 개조 창 」 — short
  - 보임 「「제때 시작했다면」」 — full
  - 보임 「 비가동 · 」 — full
  - 보임 「 · 첫 비가동 」
  - 끝이 같음 「(지남)」

## UI-NTF-03 · 동작 결과는 알림창 하나로

> 판단: 사용자가 그 자리에서 고쳐야 할 것이 있나? 없으면 알림창.

- [ ] 지금 설비 시나리오 · 조회기간의 이 공정 목록에 없는 호기는 고름에서 빼고 한 줄로 알린다(결정 B3-2 — 선택지가 조회기간에 하루라도 있는 호기라 조회기간을 좁혀 빠진 호기도 같다). 줄은 고쳐 읽은 「보유 제약 호기」 칸 바로 밑이다(입력 곁 — 본문 맨 위 안내 상자가 아니다, 설계 규칙 UI-NTF-03). 같은 화면에 남고, 고름을 바꾸면 걷힌다. 다른 공정의 고름은 그대로다. — `tests/test_constraint_simulation_holdings_page.py::test_units_missing_from_the_scenario_are_dropped_with_one_notice` · 확신 중 · 규칙 UI-NTF-03
  - 보임 「지금 설비 시나리오 · 조회기간의 이 공정 목록에 없는 1대(CA-GONE)를 뺐습니다」
  - 안 보임 info — info
  - 같음 「CA-02」 차례 — value · multiselect
  - 같음 화면 값 `constraint_sim_held_units` = `{DYNAMIC_PROCESS: ['CA-02'], 'DEMO_Other': ['X-1']}`
  - 보임 「보유 제약 호기 1대」
  - 보임 「CA-GONE」
  - 안 보임 「CA-GONE」
  - 안 보임 화면 값 `constraint_sim_held_dropped`
  - 보임 「보유 제약 호기 2대」

## UI-NTF-05 · 문제는 숨기지 않는다 — 자리를 옮길 뿐

> 판단: 이 경고를 걷은 뒤에도 사용자가 이 문제를 알 길이 있나?

- [ ] 개조 창 첫날이 오늘보다 앞이면 그래프 · 계산표가 「제때 시작했다면」 의 값이라는 가정을 상태 알림(`CS-04`)으로 남긴다 — 자리에는 그리지 않는다(설계 규칙 UI-NTF-05 · UI-NTF-02). 전문은 창마다 날짜 · 대수와 「이미 지난 날짜」 꼬리다. 개조를 끄면 창이 없어 「해소」 다. — `tests/test_constraint_simulation_page.py::test_late_modification_windows_raise_a_state_alert_not_a_place_line` · 확신 중 · 규칙 UI-NTF-02, UI-NTF-05
  - 같음 「check」 — level
  - 앞이 같음 「첫날이 지난 개조 창 」 — short
  - 보임 「「제때 시작했다면」」 — full
  - 보임 「 비가동 · 」 — full
  - 보임 「 · 첫 비가동 」
  - 끝이 같음 「(지남)」

## UI-NTF-07 · 반복된 같은 알림은 묶고 그때만 시선을 끈다

> 판단: 이 알림이 1분에 열 번 나면 화면은 어떻게 되나?

- [ ] (an empty equipment database stands the card and one mark) — `tests/test_constraint_simulation_page.py::test_an_empty_equipment_database_stands_the_card_and_one_mark` · 확신 중 · 규칙 UI-NTF-07, UI-NTF-08
  - 보임 「설비 일정 없음: 저장본 없음」
  - 앞이 같음 「제약 시뮬레이션 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」
  - 안 보임 metric — metric

## UI-NTF-08 · 데이터 때문에 못 그린 자리는 「데이터 Error」 마크

> 판단: 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나?

- [ ] (an empty equipment database stands the card and one mark) — `tests/test_constraint_simulation_page.py::test_an_empty_equipment_database_stands_the_card_and_one_mark` · 확신 중 · 규칙 UI-NTF-07, UI-NTF-08
  - 보임 「설비 일정 없음: 저장본 없음」
  - 앞이 같음 「제약 시뮬레이션 — 」 — full
  - 보임 「설비 마스터가 없습니다」 — full
  - 안 보임 「설비 마스터가 없습니다」
  - 안 보임 metric — metric

## UI-PRF-03 · 틀 · 자리 · 스크롤은 흔들리지 않는다

> 판단: 이 조작 뒤 사용자가 보던 줄이 그 자리에 있나?

- [ ] 공통 진입이 멈춘 회차에도 「설비 시나리오」 줄이 정상 회차처럼 잠그지 않은 채 선다(2026-11-11 보드 C1 — 공정 Capa 상세 Q2-29 와 같은 길) — 다른 설비 시나리오로 옮기는 길이고, 빠지면 아래 잠긴 공정 줄 · 조건 카드가 한 줄 올라온다. 줄 차례도 정상 회차와 같다. — `tests/test_constraint_simulation_page.py::test_a_stopped_entry_keeps_the_equipment_scenario_row_unlocked` · 확신 중 · 규칙 UI-PRF-03
  - 손으로 봄(위 문장으로)

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] (a process with equipment shows kpis and figures) — `tests/test_constraint_simulation_page.py::test_a_process_with_equipment_shows_kpis_and_figures` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-07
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
- [ ] 소개 · 사용법 · 저장 규칙은 머리에 늘 두지 않는다 — Guide 와 모드 전환 줄 끝 ⓘ, 「이 세션만」 표지 풍선이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_constraint_simulation_page.py::test_the_header_has_no_description_line` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 안 보임 「기존 제품 확보율이 언제부터」
  - 안 보임 「언제 할지 찾습니다」
  - 안 보임 「그때그때 보기」
  - 보임 「N대 × D일 개조」

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] 소개 · 사용법 · 저장 규칙은 머리에 늘 두지 않는다 — Guide 와 모드 전환 줄 끝 ⓘ, 「이 세션만」 표지 풍선이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_constraint_simulation_page.py::test_the_header_has_no_description_line` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 안 보임 「기존 제품 확보율이 언제부터」
  - 안 보임 「언제 할지 찾습니다」
  - 안 보임 「그때그때 보기」
  - 보임 「N대 × D일 개조」
- [ ] 모드 전환 「제약 영향 | 개조 일정」 은 본문이 아니라 사이드바 조건 카드 맨 위다(2026-11-08 사용자 그림 메모 g12). 카드는 처음 펼친 채 선다 — 전환이 그 안이고 뜻은 그 줄 끝 ⓘ 다. — `tests/test_constraint_simulation_page.py::test_the_mode_switch_stands_at_the_top_of_the_condition_card` · 확신 중 · 규칙 UI-TXT-02
  - 같음 「constraint」 — value · button_group · sidebar
  - 같음 「constraint_sim_mode」 — button_group · sidebar · label
  - 같음 「constraint_sim_mode」 차례 — button_group · sidebar · label
  - 같음 「」 — value · caption · sidebar · label
  - 같음 「constraint_sim_proportional」 — toggle · sidebar · label
  - 같음 「비중 배분 비교」 — label · toggle
  - 보임 「**견주기**」 — value · caption · sidebar · label

## UI-TXT-03 · 값 요약 · 길 안내 문장을 머리에 달지 않는다 — 바로 가기도 두지 않는다

> 판단: 이 글은 값을 보이나, 길을 말하나? 길이면 지우고 바로 가기도 세우지 않는다 — 고치는 곳은 Guide · 풍선이 말한다.

- [ ] 「가용설비 설정」 팝업에 7.5 를 적으면 계산은 7일 창을 쓴다(`wd_window` 내림). 조건 줄이 「Cut-off 7일 — 「설정」 팝업의 공정별 값」 이라 팝업의 7.5 와 어긋나 보였다(2026-10-26 E2E) — 내림을 함께 적는다(팝업 이름은 2026-11-03 부터 사이드바 상자와 같은 「가용설비 설정」). — `tests/test_constraint_simulation_page.py::test_a_fractional_cutoff_is_named_as_the_floored_days_it_counts` · 확신 중 · 규칙 UI-TXT-03
  - 같음 「Cut-off 7일(7.5일 내림)」 — value · caption
  - 같음 「가용설비 현황 사이드바 「가용설비 설정」 팝업의 공정별 값입니다(모든 설비 시나리오 공용).」 — help · caption · value

## UI-TXT-07 · 같은 정보를 거듭 그리지 않는다

> 판단: 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나?

- [ ] (a process with equipment shows kpis and figures) — `tests/test_constraint_simulation_page.py::test_a_process_with_equipment_shows_kpis_and_figures` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-07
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

## 규칙 id 없음 — 시험 파일별

### tests/test_constraint_simulation_holdings_page.py

- [ ] 정본 칸이 틀린 꼴이면 빈 것으로 본다 — 위젯 예외 없이 고름이 비어 선다. — `tests/test_constraint_simulation_holdings_page.py::test_a_broken_held_map_is_read_as_empty` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 첫 증가에서 보유(CA-01)가 다 덮었지만 신규 CA-N0(11/21)은 1월 증가(12/25)가 34일 뒤라 B1 이 없어도 붙지 않았다 — 「보유로 덮여 붙지 않은 호기」 가 아니고, 까닭은 창 안 증가 없음이다. — `tests/test_constraint_simulation_holdings_page.py::test_a_first_cover_holding_back_no_unit_says_nothing_on_the_card` · 확신 중
  - 같음 「개조 30일 안에 늘어날 전용이 없어」
- [ ] 뒤 증가에서만 덮이는 꼴(결정 B1 — 증가마다). 1월 증가는 보유가 아직 없어(CA-N5 는 3/11) 개조로 채우고, 6월 증가(W/D 첫날 5/25)에서 남은 보유 CA-N5 가 남은 증가를 다 덮어 그 증가부터 신규를 붙이지 않는다 — B1 이 없었다면 CA-N6(5/20)이 6월 몫에 붙었다. 그 호기의 까닭은 그 달을 적는다(첫 증가 꼴이 아니다 — 2026-11-01 리뷰). — `tests/test_constraint_simulation_holdings_page.py::test_a_later_cover_names_its_month_in_the_reason` · 확신 중
  - 같음 「CA-N6」
  - 같음 「26년 6월 증가부터 보유 제약 설비로 다 덮어」
- [ ] 신규 CA-N2(12/25 기여 시작)를 보유로 고르면 신규 후보에서 빠진다 — 두 번 세지 않는다. — `tests/test_constraint_simulation_holdings_page.py::test_a_picked_new_unit_is_no_longer_a_new_unit` · 확신 중
  - 보임 「기준일 이후 기여 시작 신규 설비 1대(조회기간에 가용 1대) · …」 (틀)
  - 보임 「기준일 이후 기여를 시작하는 신규 설비가 없습니다.」
  - 같음 「전용 최대 1대 = 신규 0 · 보유 1 · 개조 0」
- [ ] 축 안에서 기여를 시작하는 호기는 그날을 적는다 — 그날부터 보유로 센다. — `tests/test_constraint_simulation_holdings_page.py::test_a_unit_arriving_inside_the_axis_shows_its_start` · 확신 중
  - 보임 「CA-N5 · 환산 1 · 2026-03-11 기여 시작」 multiselect `constraint_sim_held_units_input` — options · multiselect
- [ ] 보유(고른 CA-01)만으로 제약 기간을 다 덮으면 CA-N1(12/21)을 붙이지 않는다(결정 B1) — 옛 차례였다면 CA-N1 이 1월 몫에 붙어 12/21 ~ 12/24 대기가 섰다. — `tests/test_constraint_simulation_holdings_page.py::test_holdings_covering_the_period_skip_the_new_unit` · 확신 중
  - 같음 「보유 제약 설비로 제약 기간을 다 덮어」
  - 같음 「전용 최대 1대 = 신규 0 · 보유 1 · 개조 0」
  - 안 보임 「대기 4일」
- [ ] 고른 호기 + 목록에 없는 보유 칸 — 계산은 둘을 함께 보유로 센다(보유 3대). — `tests/test_constraint_simulation_holdings_page.py::test_picked_units_and_the_number_field_add_up` · 확신 중
  - 보임 「보유 제약 호기 1대 + 2대」
- [ ] (picking a unit holds it without a modification) — `tests/test_constraint_simulation_holdings_page.py::test_picking_a_unit_holds_it_without_a_modification` · 확신 중
  - 같음 「0대」
  - 같음 「전용 최대 1대 = 보유 1 · 개조 0」
  - 보임 「보유 제약 호기 1대」
  - 보임 「고른 호기 1대 · 환산 합 1대」
  - 안 보임 「보유 호기 = 」
  - 안 보임 「개조 없이 쓰는 전용」
  - 같음 「CA-01」 차례
  - 같음 화면 값 `constraint_sim_held_units` = `{DYNAMIC_PROCESS: ['CA-01']}`
- [ ] 선택지는 그 공정 세션 설비 시나리오의 호기다(기존보유는 호기가 아니라 없다) — 호기 번호 차례. 축 첫 W/D 날(12/25) 전에 기여를 시작한 호기는 날짜를 적지 않는다. 고르지 않으면 1판과 같은 요약이고, 숫자 칸은 「목록에 없는 보유」 로 같이 선다(결정 B3-3). — `tests/test_constraint_simulation_holdings_page.py::test_the_picker_lists_the_session_units_and_changes_nothing_until_picked` · 확신 중
  - 같음 「보유 제약 호기」 — label · multiselect
  - 같음 「목록에 없는 보유 제약 설비 (환산 대수)」 number_input `constraint_sim_owned_units` — label · number_input
  - 같음 「1대」
  - 안 보임 「보유」
- [ ] (the picks survive a round trip) — `tests/test_constraint_simulation_holdings_page.py::test_the_picks_survive_a_round_trip` · 확신 중
  - 같음 「CA-05 · CA-06」 차례 — value · multiselect
  - 보임 「보유 제약 호기 2대」
- [ ] (turning modification off locks the picker and keeps the picks) — `tests/test_constraint_simulation_holdings_page.py::test_turning_modification_off_locks_the_picker_and_keeps_the_picks` · 확신 중
  - 같음 「CA-01」 차례 — value · multiselect
  - 안 보임 「보유」
  - 같음 「—」
  - 보임 「보유 제약 호기 1대」

### tests/test_constraint_simulation_options_page.py

- [ ] 범위 밖 보유 값·날짜가 아닌 기준일은 위젯 앞에서 기본값으로 다시 심는다(위젯 예외 없음). — `tests/test_constraint_simulation_options_page.py::test_a_broken_session_value_is_reseeded` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] CA-N1 은 제약 기간 첫 달 W/D 첫날(12/25) 나흘 전인 12/21 부터 기여한다 — 1월 증가가 개조 기간(30일) 안이라 셋업 때부터 붙이고 12/21~12/24 를 신규 대기로 뺀다(옛 규칙은 기간 전 신규라 개조 1대였다). — `tests/test_constraint_simulation_options_page.py::test_a_new_unit_four_days_before_the_period_waits_instead_of_a_modification` · 확신 중
  - 보임 「기준일 이후 기여 시작 신규 설비 1대(조회기간에 가용 1대) · CA-N1」
  - 안 보임 「제약 기간 전에 기여를 시작한」
  - 같음 「0대」
  - 같음 「전용 최대 1대 = 신규 1 · 개조 0」
- [ ] CA-N0(11/21)은 1월 증가(12/25)가 34일 뒤라 개조 기간 밖이다 — 일반 설비가 되어 1월 몫은 개조 창이다(답 1-3 의 좁혀진 뜻). — `tests/test_constraint_simulation_options_page.py::test_a_new_unit_more_than_the_modification_days_early_is_ordinary` · 확신 중
  - 보임 「기준일 이후 기여 시작 신규 설비 1대(조회기간에 가용 1대) · CA-N0」
  - 같음 「1대」
  - 같음 「전용 최대 1대 = 신규 0 · 개조 1」
  - 같음 「CA-N0」
  - 같음 「개조 30일 안에 늘어날 전용이 없어」
- [ ] 설비 일정 계산이 터지면 「설비 일정을 계산하지 못했습니다」 다(「제약 시뮬레이션을 …」 가 아니다). — `tests/test_constraint_simulation_options_page.py::test_a_timeline_failure_is_an_equipment_error` · 확신 중
  - 보임 「설비 일정을 계산하지 못했습니다」
  - 안 보임 「제약 시뮬레이션을 계산하지 못했습니다」
  - 안 보임 metric — metric
- [ ] 기준일 12/1 이면 CA-N2(기여 시작 12/25 = 1월 W/D 첫날)가 신규라 1월 몫 1대를 개조 없이 덮는다. 기준일만 바꾸면 같은 설비 일정 칸을 다시 쓴다(기준일은 캐시 키 밖) — 2/1 이면 신규가 없어 1판과 같다. — `tests/test_constraint_simulation_options_page.py::test_new_units_follow_the_reference_day_through_one_shared_timeline` · 확신 중
  - 앞이 같음 「기여 시작이」 — help
  - 보임 「기준일 이후 기여 시작 신규 설비 1대(조회기간에 가용 1대) · CA-N2」
  - 안 보임 「신규 = 기여 시작」
  - 보임 「신규 개조 없이(2025-12-01~)」
  - 같음 「0대」
  - 같음 「전용 최대 1대 = 신규 1 · 개조 0」
  - 안 보임 「**신규 대기**」
  - 보임 「기준일 이후 기여를 시작하는 신규 설비가 없습니다.」
  - 같음 「1대」
- [ ] (owned units replace the modification and say so) — `tests/test_constraint_simulation_options_page.py::test_owned_units_replace_the_modification_and_say_so` · 확신 중
  - 같음 「0대」
  - 같음 「전용 최대 1대 = 보유 1 · 개조 0」
  - 보임 「보유 제약 1대」
  - 안 보임 「개조 없이 쓰는 전용」
  - 안 보임 「비가동 · **」
- [ ] 공정 Capa 상세 → 이 화면(신규 켬): 설비 일정은 상세에서만 돈다(같은 키 — 새 캐시 없음). — `tests/test_constraint_simulation_options_page.py::test_the_detail_page_and_this_page_share_one_timeline` · 확신 중
  - 같음 「0대」
- [ ] (the options survive a round trip) — `tests/test_constraint_simulation_options_page.py::test_the_options_survive_a_round_trip` · 확신 중
  - 같음 화면 값 `constraint_sim_new_since` = `BEFORE_NEW_UNIT`
- [ ] (turning modification off locks both options) — `tests/test_constraint_simulation_options_page.py::test_turning_modification_off_locks_both_options` · 확신 중
  - 앞이 같음 「「개조 필요」 를 켜면 씁니다.」 — help
  - 보임 「개조 없음」
  - 안 보임 「보유」
  - 안 보임 「신규」
  - 같음 「—」
  - 같음 화면 값 `constraint_sim_owned_units` = `3`
  - 같음 화면 값 `constraint_sim_new_units` = `True`

### tests/test_constraint_simulation_page.py

- [ ] 칸에 치고 Enter 없이 버튼을 누르면 칸 확정과 버튼 누름이 한 회차에 든다 — 마지막에 누른 버튼이 정본이고, 버튼이 켜지고, 칸도 그 값을 보인다(2026-10-26 E2E — 친 값이 버튼을 덮었다). — `tests/test_constraint_simulation_page.py::test_a_button_pressed_right_after_typing_wins_over_the_typed_value` · 확신 중
  - 같음 「__custom__」 button_group `pills_key` — value · button_group
- [ ] 공용 값은 사이드바 공정 칸 팝업에서 직접 고른 공정만 보낸다(2026-11-09 보드 C2 (가)). 처음 열 때의 기본 공정은 공용 값을 만들지 않고, 주소 `process`(공정 Capa 상세 머리 링크)로 들어온 회차도 다른 화면의 거름을 그대로 둔다 — 한 공정을 들여다본 일로 3공정 거름이 사라지지 않게. — `tests/test_constraint_simulation_page.py::test_a_first_open_or_a_handed_over_process_sends_no_shared_process` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
- [ ] (a narrower period rewrites the constraint months with a note) — `tests/test_constraint_simulation_page.py::test_a_narrower_period_rewrites_the_constraint_months_with_a_note` · 확신 중
  - 같음 화면 값 `constraint_sim_period_start` = `202603`
  - 같음 화면 값 `constraint_sim_period_end` = `202606`
  - 보임 「제약 기간을 보이는 달로 옮겼습니다」 — value · caption · sidebar
  - 안 보임 info — info
- [ ] 켜진 버튼을 다시 누르면 숫자 칸이 새 key 로 서고, 그 key 를 처음 적은 회차가 `set_value` 로 값을 싣는다. 그 회차가 보내기 전에 다음 누름(더블클릭의 둘째)에 끊기면 다음 회차는 같은 값이라 적지 않아 칸이 `set_value` 없이 브라우저에 처음 닿는다 — 그때 칸의 기본값이 최소값(50)이면 브라우저가 50 으로 세우고 다음 조작에 되보내 정본이 50 이 됐다(2026-10-27 E2E). 적지 않은 회차의 칸은 늘 지금 값을 기본값으로 싣는다. — `tests/test_constraint_simulation_page.py::test_a_new_typed_field_that_reaches_the_browser_without_its_value_stands_at_the_value` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (a picked month reruns only the view fragment with the same event slots) — `tests/test_constraint_simulation_page.py::test_a_picked_month_reruns_only_the_view_fragment_with_the_same_event_slots` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 버튼을 누르면 숫자 칸이 새 key 로 선다 — 브라우저 칸이 쥔 범위 밖 글(301)을 버리게. — `tests/test_constraint_simulation_page.py::test_a_preset_button_redraws_the_typed_field_under_a_new_key` · 확신 중
  - 같음 「constraint_sim_target_input」 차례
  - 보임 「제약 110%」
  - 같음 화면 값 `constraint_sim_target` = `125`
  - 다름 「constraint_sim_mod_days_input」 차례
- [ ] (a process without equipment stops with its reason) — `tests/test_constraint_simulation_page.py::test_a_process_without_equipment_stops_with_its_reason` · 확신 중
  - 보임 「설비 일정 없음: 설비 없음」
  - 안 보임 metric — metric
- [ ] 제품별 소요를 읽다 실패하면 본문이 그 오류 글을 싣는다 — 「소요가 있는 제품이 없어」 안내로 까닭을 바꾸지 않는다(카드 표지 `NO_PRODUCT_MARK` 와 같은 까닭). — `tests/test_constraint_simulation_page.py::test_a_product_read_error_says_so_instead_of_no_products` · 확신 중
  - 보임 「제품별 소요를 읽지 못했습니다 — 시험 — 제품별 소요 표를 만들지 못했습니다」
  - 안 보임 「소요가 있는 제품이 없어」 — value · info
  - 보임 「제품 · 읽지 못함」
  - 안 보임 metric — metric
- [ ] (a ready process missing from the plan stops with a mark) — `tests/test_constraint_simulation_page.py::test_a_ready_process_missing_from_the_plan_stops_with_a_mark` · 확신 중
  - 보임 「설비 일정 없음: 계획에 공정 없음」
  - 보임 「이름이 시나리오 공정과 완전히 같아야 맞댑니다」 — full
  - 안 보임 metric — metric
- [ ] 다른 화면에서 공정 하나로 좁히면 이 화면이 그 공정을 열고 값 칸이 「HOME 에서」 를 단다. 이 화면에서 팝업 밖 길로 다른 공정을 열면 출처가 걷히고 공용 값은 그대로다(P2-2 — 팝업에서 직접 고른 공정만 보낸다, C2 (가)). 따라 연 공정은 설비 일정이 서지 않아도 연다 — 고른 것과 같은 멈춘 자리다. — `tests/test_constraint_simulation_page.py::test_a_single_shared_process_opens_here_and_names_its_origin` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 같음 「DEMO_Final_Test」 — value
  - 보임 「HOME 에서」 — value · caption · sidebar
  - 보임 「설비 일정 없음」
  - 안 보임 「HOME 에서」 — value · caption · sidebar
  - 같음 「DEMO_Final_Test」 차례
- [ ] 링크로 들어와 곧바로 공정을 바꿨는데, 지운 `?process=` 가 브라우저에 닿기 전이라 옛 주소를 실은 회차가 오면 — 그 값은 이미 적용했으므로 다시 적용하지 않는다(공정 Capa 상세의 「적용한 묶음」 막이와 같다). 인자가 걷힌 회차가 지나면 같은 링크로 다시 들어올 때 다시 적용한다. — `tests/test_constraint_simulation_page.py::test_a_stale_process_param_does_not_overwrite_a_later_pick` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 같음 「DEMO_Final_Test」 — value
  - 안 보임 「process」 (소스 조각)
- [ ] 공통 진입이 오류로 멈춘 회차 — 본문은 데이터 Error 마크 한 칸(글은 `CS-01` 알림)이고, 조회 조건 패널의 공정 줄은 잠긴 값 칸 「계산 멈춤」 으로 자리를 지킨다 — 빠지면 아래 칸이 올라온다(2차 보드 Q2-28 — 산출 결과 · 공정 Capa 상세 p-stop-row 와 같은 꼴). — `tests/test_constraint_simulation_page.py::test_a_stopped_entry_keeps_the_locked_process_row` · 확신 중
  - 보임 「시험용 진입 오류」
  - 안 보임 metric — metric
- [ ] 어댑터 「제품별 소요 합이 공정 소요와 다릅니다」 가 「설비 일정을 계산하지 못했습니다」 로 둔갑하지 않는다. — `tests/test_constraint_simulation_page.py::test_a_sum_mismatch_is_a_constraint_error_not_an_equipment_error` · 확신 중
  - 보임 「제약 시뮬레이션을 계산하지 못했습니다 — 제품별 소요 합이 공정 소요와 다릅니다」
  - 안 보임 「설비 일정을 계산하지 못했습니다」
- [ ] 두 부품 공식버전 — 제약 제품 선택지는 이름만 쓴 제품 전체 뒤에 부품마다 「제품 (부품)」 줄이고(2026-11-23 보드 답 D3 (나)) 부품이 하나뿐인 제품은 이름 한 줄이다. 첫 값과 세션에 남은 제품 이름은 제품 전체(부품 소요의 합)이고, 부품 줄은 그 부품만 제약 제품으로 센다 — 달마다 제약 소요 + 기존 소요 = 공정 소요. 그래프 제목 · 머리 줄 글은 고른 이름표 그대로다. — `tests/test_constraint_simulation_page.py::test_a_two_part_product_offers_the_whole_product_then_each_part` · 확신 중
  - 보임 「DEMO PRODUCT B」 — options · selectbox
- [ ] 넘겨받은 공정이 선택지에 없으면 처음 열 때와 같은 기본 공정(설비 일정이 서는 첫 공정)을 열고 알림이 연 공정을 말한다 — 이 방문 한 번의 사건 알림(`CS-02` — 알림창 · Alarm, 평문)이다. — `tests/test_constraint_simulation_page.py::test_an_unknown_process_param_warns_and_opens_the_first_ready_process` · 확신 중
  - 보임 「넘겨받은 공정」 — full
  - 보임 「「없는_공정」」 — full
  - 같음 「DEMO_Chip_Attach」 — value
  - 보임 「엽니다」 — full
  - 보임 「「DEMO_Chip_Attach」」 — full
- [ ] 두 그림은 칸 누름(`selection_mode="points"`)을 켜고 `on_select` 가 달 콜백이다 — 위 콜백 시험이 도는 것과 화면이 그 콜백을 거는 것을 함께 지킨다. — `tests/test_constraint_simulation_page.py::test_both_figures_wire_their_cell_clicks_to_the_month_callbacks` · 확신 중
  - 같음 「points」 — selection_mode
- [ ] (conditions and the picked month survive a round trip and get pruned) — `tests/test_constraint_simulation_page.py::test_conditions_and_the_picked_month_survive_a_round_trip_and_get_pruned` · 확신 중
  - 같음 화면 값 `constraint_sim_target` = `110`
  - 같음 「DEMO PRODUCT B」 selectbox `constraint_sim_product` — value · selectbox
  - 같음 화면 값 `constraint_sim_month` = `202604`
  - 같음 「DEMO PRODUCT A」 selectbox `constraint_sim_product` — value · selectbox
  - 같음 화면 값 `constraint_sim_product` = `DEMO PRODUCT A`
- [ ] 「HOME 기준」 은 공용 판정 기준을 달마다 쓴다 — 기준을 올리면 미달 셈이 따라가고, 월별 예외가 입력 칸 범위(50~300%) 밖이어도 예외 없이 그 달이 판정된다(명세 2-7·6-2 ⑦⑰). — `tests/test_constraint_simulation_page.py::test_home_thresholds_follow_the_shared_profile_even_outside_the_input_range` · 확신 중
  - 같음 「없음」
  - 같음 「1개월」
  - 보임 「HOME(월별)」
- [ ] 「가용이 모자란 달」 이 넉 달 이상이면 카드 캡션은 달 수 · 첫 · 끝 달만 적고 달마다 「전용 n대 중 m대만 배정」 은 key 붙은 「달마다 보기」 펼침에 든다(2026-10-25 E2E — 30개월이 한 줄로 늘어졌다). — `tests/test_constraint_simulation_page.py::test_many_short_months_fold_their_values_into_a_keyed_expander` · 확신 중
  - 보임 「전용 대수를 다 배정하지 못한 달 5개월(27.06–27.10 사이)」
  - 안 보임 「필요 6대」
- [ ] 칸에 치고 Enter 없이 **이미 켜진** 버튼을 눌러도 버튼이 이긴다 — 켜진 버튼 누름은 프런트가 그 버튼을 풀어(`None`) 보내고, 콜백이 마지막으로 켠 버튼으로 되돌린다(2026-10-26 E2E — `required=True` 는 그 누름을 삼켜 친 166 이 적혔다). 정본·버튼·칸 모두 버튼 값이다. — `tests/test_constraint_simulation_page.py::test_pressing_the_lit_button_right_after_typing_keeps_the_button_value` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 공용 값이 여럿이면 보던 공정을 둔다 — 이 목록에 걸리는 것이 하나뿐이어도 열지 않는다(P2-2). — `tests/test_constraint_simulation_page.py::test_several_shared_processes_keep_the_process_in_view` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 안 보임 「HOME 에서」 — value · caption · sidebar
- [ ] 그래프 칸·계산표 칸 콜백(D9·R-12) — 누른 칸의 달을 적고(계산표는 행과 상관없이 그 열), 두 그림이 한 세대 칸을 함께 올려 둘 다 새 요소가 된다. 마지막 누름이 이긴다. 빈 선택(같은 칸 다시 누름)·축 밖 점은 보던 달 그대로지만 세대는 오른다 — 두 그림의 옛 선택이 함께 비워진다. — `tests/test_constraint_simulation_page.py::test_the_chart_and_sheet_callbacks_write_the_month_and_bump_one_shared_generation` · 확신 중
  - 같음 화면 값 `constraint_sim_month` = `202705`
  - 같음 화면 값 `drawn` = `(0, 0)`
  - 같음 화면 값 `constraint_sim_month` = `month`
  - 같음 화면 값 `constraint_sim_month_picked` = `True`
  - 같음 화면 값 `constraint_sim_select_generation` = `generation`
  - 같음 화면 값 `drawn` = `(generation, generation)`
  - 안 보임 화면 값 `constraint_sim_month_picked`
- [ ] 월별 확보율 카드의 「옅은 칠 = 제약 기간」 캡션과 계산표 위 「… 표 첫 달 앞에서 시작」 표지 줄은 본문에 두지 않는다 — 뜻은 카드 제목 풍선과 Guide 다(2026-11-09 사용자 검수 g12-2). 옅은 칠의 뜻은 계산표 머리 칠처럼 Guide 에만 있다 — 그래프 제목 풍선에도 두지 않는다(2026-11-09 보드 c-legend — 표와 같게). 표 앞 창 · 대기의 날짜 · 대수는 계산표 제목 풍선 끝이다 (`sheet_help`). — `tests/test_constraint_simulation_page.py::test_the_chart_and_sheet_marks_live_in_the_card_title_tips` · 확신 중
  - 안 보임 「옅은 칠」
  - 안 보임 「표 첫 달 앞에서 시작」
  - 안 보임 「옅은 칠」 — help · markdown · value
  - 보임 「계산표 제목 풍선 끝에 그 뜻과 창 · 대기마다 날짜 · 대수가 붙습니다」
  - 보임 「읽는 법: **옅은 칠 = 제약 기간**(계산표 머리 칠과 같은 뜻입니다)」
- [ ] 고른 달 계산 카드가 없어(2026-11-08 사용자 그림 메모 g12) 그래프 카드는 가로 줄에 서지 않고 온 폭이다 — 본문 차례는 보기 토글 → 그래프 카드 → 계산표 카드. — `tests/test_constraint_simulation_page.py::test_the_chart_and_the_sheet_stand_full_width_one_after_another` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 공정 Capa 상세 → 이 화면(같은 세션·같은 날): 계획 계산은 상세에서만 돈다(같은 키 — 명세 R1). — `tests/test_constraint_simulation_page.py::test_the_detail_page_and_this_page_share_one_plan` · 확신 상
  - 보임 metric — metric
- [ ] 「HOME 기준」 일 때 숫자 칸은 HOME 기본 확보 기준을 보인다 — Preference 가 받는 250% 면 칸도 250 이다(칸이 50 ~ 200% 이던 때는 200 으로 잘려 머리 「HOME 250%」 와 어긋났다, 2026-11-02 결정). — `tests/test_constraint_simulation_page.py::test_the_general_target_field_shows_a_home_default_above_200_unclipped` · 확신 중
  - 같음 화면 값 `constraint_sim_general` = `None`
  - 보임 「기준 HOME 250%」
- [ ] 기준 확보율 직접 입력 칸은 HOME 판정 기준 저장 범위와 같은 50 ~ 300% 다(2026-11-02 사용자 결정 — 50 ~ 200% 이던 칸은 250 을 막아 Preference 에 저장한 기준을 칠 수 없었다). 같은 카드의 다른 칸 범위(제약 확보율 50 ~ 300% · 개조 기간 1 ~ 365일)는 그대로다. — `tests/test_constraint_simulation_page.py::test_the_general_target_field_takes_the_home_threshold_range` · 확신 중
  - 같음 화면 값 `constraint_sim_general` = `250`
  - 보임 「기준 250%」
- [ ] 기준 확보율 칸은 정수 %(1 단위)다 — 판정 기준은 정수 % 이고 판정은 확보율을 사사오입해 견준다 (2026-11-01 사용자 결정, 0.5% 단위 칸을 대신한다). HOME 일 때 칸은 HOME 기본의 정수 T(110)다. — `tests/test_constraint_simulation_page.py::test_the_general_target_takes_whole_percent_and_home` · 확신 중
  - 같음 화면 값 `constraint_sim_general` = `None`
  - 같음 「%.0f」 — number_input
  - 같음 화면 값 `constraint_sim_general` = `107`
  - 보임 「기준 107%」
  - 보임 「기준 HOME」
- [ ] 공정 Capa 상세 머리 링크(주소 `process`)로 들어온 회차는 들어온 길이 이기고 이번 공용 값은 본 것으로 친다 — 다음 회차에도 공용 공정으로 바뀌지 않는다(P2-2). — `tests/test_constraint_simulation_page.py::test_the_handed_over_process_wins_over_the_shared_one` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 안 보임 「HOME 에서」 — value · caption · sidebar
- [ ] 머리 줄은 조건을 되읊지 않고 출처 띠 · 계산표 범례도 두지 않는다 — 조건은 사이드바 칸, 출처와 읽는 법은 Guide 다(2026-11-08 사용자 그림 메모 g12). 계산이 건 표지가 없으면 머리 줄이 서지 않는다(맨 위 되돌아가기 링크는 두지 않는다 — 2026-11-09 보드 T4). — `tests/test_constraint_simulation_page.py::test_the_header_repeats_no_conditions_and_no_source_band` · 확신 중
  - 안 보임 「 · 제약 120%」
  - 안 보임 「기준 HOME(」
  - 안 보임 「가용 = 설비 일정 기준」
  - 안 보임 「소요 = 활성 시나리오」
  - 안 보임 「머리 옅은 칠」
  - 안 보임 「대수는 환산 대수」
- [ ] 사람 손 빠르기로 누르면 칸 확정이 먼저 한 회차를 돌리고(정본이 친 값, 버튼은 숨은 맞춤 버튼), 그 회차를 아직 받지 못한 브라우저는 켜진 채 보이던 버튼을 풀어 `None` 을 보낸다 — 그래도 버튼 값이 이긴다(2026-10-26 사본 앱 — 0.15초 누름에서 친 값이 이겼다). 맞춤 값의 버튼 칸이 `None` 이면 이 `None` 이 바뀜이 아니라 콜백이 없다. — `tests/test_constraint_simulation_page.py::test_the_lit_button_wins_even_when_the_typed_value_ran_its_own_rerun_first` · 확신 중
  - 같음 「__custom__」 button_group `pills_key` — value · button_group
- [ ] (the page writes nothing and skips the shortening profile and baselines) — `tests/test_constraint_simulation_page.py::test_the_page_writes_nothing_and_skips_the_shortening_profile_and_baselines` · 확신 중
  - 보임 metric — metric
- [ ] (the period boxes follow each other like the mock) — `tests/test_constraint_simulation_page.py::test_the_period_boxes_follow_each_other_like_the_mock` · 확신 중
  - 같음 화면 값 `constraint_sim_period_start` = `202601`
  - 같음 화면 값 `constraint_sim_period_end` = `202612`
  - 같음 화면 값 `constraint_sim_period_start` = `202608`
  - 같음 화면 값 `constraint_sim_period_end` = `202608`
  - 같음 화면 값 `constraint_sim_period_start` = `202603`
  - 같음 화면 값 `constraint_sim_period_end` = `202603`
  - 보임 「26.03 ·」
- [ ] 범위 슬라이더가 튜플을 잃던 함정의 되풀이 막기 — 상자 글자를 브라우저처럼 들고 다른 위젯을 만진다. — `tests/test_constraint_simulation_page.py::test_the_period_boxes_keep_their_months_when_other_widgets_rerun` · 확신 중
  - 같음 화면 값 `constraint_sim_period_start` = `202604`
  - 같음 화면 값 `constraint_sim_period_end` = `202612`
- [ ] 상자를 고치기 전에는 제약 기간이 기본값(그 제품의 첫 소요 달 ~ 보이는 마지막 달)을 따라가 제품을 바꾸면 그 제품의 첫 소요 달로 다시 선다 — 앞 제품의 기간이 남아 「소요가 없어」 안내만 보였다(2026-10-25 E2E #15). 상자를 고친 뒤에는 제품을 바꿔도 그대로다. — `tests/test_constraint_simulation_page.py::test_the_period_follows_the_product_until_the_boxes_are_edited` · 확신 중
  - 같음 「DEMO PRODUCT A」 selectbox `constraint_sim_product` — value · selectbox
  - 같음 화면 값 `constraint_sim_period_start` = `202601`
  - 같음 화면 값 `constraint_sim_period_start` = `202605`
  - 같음 화면 값 `constraint_sim_period_end` = `202612`
  - 안 보임 「소요가 없어」 — value · info
  - 같음 화면 값 `constraint_sim_period_start` = `202607`
- [ ] R(설비 일정 계획 칸 — `load_required_shortening_for_target`)과 Rc(제품별 소요 — `get_process_product_demand`)는 따로 받는 칸이다. 두 칸이 같은 판이어야 Rc ≤ R 이고 Re = R − Rc 가 맞으므로 둘 다 같은 계산 키(`page_inputs.capacity_cache_key` — 부하 예외 선언을 접은 계산 토큰)로 받는다. 선언을 저장한 DB 에서 두 길이 받은 시나리오 키가 같고 그 토큰에 선언이 접혀 있는지 본다 — 한 길만 선언을 떼면 Admin 이 선언을 저장한 뒤 R 은 앞 판의 칸, Rc 는 새 판이 된다. — `tests/test_constraint_simulation_page.py::test_the_plan_cell_and_the_product_demand_read_one_declaration_key` · 확신 중
  - 보임 「|rx:」
- [ ] 공정은 카드의 상자가 아니라 조회 조건 패널의 공정 값 칸(하나 고름 — 공용 공정 칸)이다. 글자는 지금 공정이고 카드에는 공정 상자가 없다(2026-11-08 사용자 답 P1). — `tests/test_constraint_simulation_page.py::test_the_process_is_the_shared_single_choice_field_in_the_conditions_panel` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
- [ ] (the process param is taken once and the theme stays) — `tests/test_constraint_simulation_page.py::test_the_process_param_is_taken_once_and_the_theme_stays` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 안 보임 「process」 (소스 조각)
  - 보임 화면 값 `theme`
- [ ] 390px 창에서 그래프 그림 칸이 199px 로 줄어 세운 달 눈금 30개(글자 폭 12px)가 6.6px 간격으로 포개져 검은 띠가 됐다(2026-10-25 E2E). 그래프는 카드 안 스크롤 상자 → 캔버스(가장 좁은 폭 `chart_min_width_px`) 안에 서고, 카드가 그보다 좁으면 상자가 가로로 스크롤한다. 폭은 고정하지 않아 넓은 창에서는 카드를 채운다 — 사본 앱 1280px 창 · 사이드바 펼침의 30개월 그림(522px)은 가장 좁은 폭보다 넓어 스크롤이 생기지 않는다. — `tests/test_constraint_simulation_page.py::test_the_rate_chart_keeps_a_minimum_width_and_scrolls_inside_a_narrow_card` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 같은 공정을 다른 화면에서 다시 넘겨받아도 넘겨받은 공정이 이긴다 — 첫 도착 뒤 이 화면이 한 번 더 돌지 않고 떠나 주소 인자 막이 칸(`CONSTRAINT_QUERY_SEEN_KEY`)이 그 값으로 남았어도, 페이지 방문 차례가 다르면 새 방문이라 다시 적용한다(P2-2 — 공정 Capa 상세의 「새 방문」 판정과 같은 길). — `tests/test_constraint_simulation_page.py::test_the_same_handed_over_process_wins_again_on_a_new_visit` · 확신 중
  - 같음 「DEMO_Chip_Attach」 — value
  - 안 보임 「HOME 에서」 — value · caption · sidebar
- [ ] 두 모드는 공정 칸을 나눈다 — 「개조 일정」 모드도 같은 값 칸이고 공용 공정을 따라 연다. — `tests/test_constraint_simulation_page.py::test_the_schedule_mode_follows_the_same_shared_process` · 확신 중
  - 같음 「DEMO_Final_Test」 — value
- [ ] 달 칸을 누르기 전에는 조건이 바뀔 때마다 고른 달이 그 조건의 기본 달(영향 시작)로 다시 선다 — 제약 기간을 옮겼는데 고른 달 계산이 기간 밖 달에 남았다(2026-10-25 E2E #14·#105). 누른 뒤에는 그 달이 보이는 동안 그대로다. — `tests/test_constraint_simulation_page.py::test_the_selected_month_follows_the_conditions_until_a_month_is_clicked` · 확신 중
  - 안 보임 화면 값 `constraint_sim_month_picked`
  - 같음 화면 값 `constraint_sim_month` = `202610`
- [ ] 월별 계산표의 「제약 제품 · 이름표」 제목은 부품 줄이면 다른 화면처럼 부품 끝을 남기고 앞을 줄인다 — 앞을 남겨 끝을 자르면 어느 부품인지 안 보인다. 이 폭에서는 제품 이름 쪽만 줄고 부품은 온전히 남는다. 제품 전체 줄(이름만)은 지금 꼴 그대로다. — `tests/test_constraint_simulation_page.py::test_the_sheet_title_of_a_part_keeps_the_part_end` · 확신 중
  - 같음 「제약 제품 · …」 (틀)
  - 앞이 같음 「제약 제품 · 」
  - 끝이 같음 「… (…)」 (틀) (소스 조각)
- [ ] 고르기의 형제 부품(`ConstraintLabels.part_siblings`)이 계산표 제목 줄임에 닿는다 — 끝을 길게 같이 쓰는 두 부품도 「제약 제품 · 이름표」 제목이 서로 다른 글이다. 형제를 빼고 그리면 둘이 같은 글이다(페이지가 형제를 넘기지 않으면 이 시험이 잡는다). — `tests/test_constraint_simulation_page.py::test_the_sheet_titles_of_parts_sharing_their_end_stay_apart` · 확신 중
  - 앞이 같음 「제약 제품 · 」
- [ ] 사이드바로 처음 열면(공정 칸이 빔) 첫 공정이 아니라 설비 일정이 서는 첫 공정이다 — 첫 화면이 멈춘 자리가 아니라 계산이게(2026-10-25 E2E #106). 설비는 첫 공정이 아닌 공정 하나에만 둔다. 고른 공정은 그 뒤로 그대로다. — `tests/test_constraint_simulation_page.py::test_the_sidebar_first_open_picks_the_first_process_with_an_equipment_schedule` · 확신 중
  - 다름 「DEMO_Final_Test」 — options
  - 같음 「DEMO_Final_Test」 — value
  - 보임 metric — metric
- [ ] (the target buttons and the typed value share one value) — `tests/test_constraint_simulation_page.py::test_the_target_buttons_and_the_typed_value_share_one_value` · 확신 중
  - 같음 화면 값 `constraint_sim_target` = `120`
  - 같음 화면 값 `constraint_sim_target` = `130`
  - 보임 「제약 130%」
  - 보임 「소요 × 130% 올림」 — help · metric · label
  - 안 보임 「130%」 — metric · label
  - 같음 화면 값 `constraint_sim_target` = `125`
  - 같음 「__custom__」 button_group `constraint_sim_target_pills` — value · button_group
  - 보임 「제약 125%」
  - 같음 화면 값 `constraint_sim_target` = `140`
- [ ] 기준 확보율 · 제약 확보율 칸은 소수를 받아 사사오입한 정수 % 로 읽는다 — HOME 판정 기준 칸과 한 규칙(2026-11-01 사용자 결정 — 109.5 → 110, 108.5 → 109). 정수 숫자 칸(`%d`)은 브라우저가 친 글을 `parseInt` 로, 서버가 `int()` 로 읽어 109.5 를 말없이 109 로 버렸다(2026-11-01 브라우저 훑기). 칸은 소수 칸이고 보이는 꼴은 반을 올리는 `%.0f` 이며 정본은 정수다. — `tests/test_constraint_simulation_page.py::test_the_whole_percent_fields_round_a_typed_decimal_half_up` · 확신 중
  - 같음 「%.0f」 — number_input
- [ ] (turning modification off locks the days and blanks the fourth kpi) — `tests/test_constraint_simulation_page.py::test_turning_modification_off_locks_the_days_and_blanks_the_fourth_kpi` · 확신 중
  - 다름 「—」
  - 같음 「—」
  - 보임 「개조 없음」
  - 같음 「」
  - 보임 「개조를 끄면 「—」 입니다 — 비가동 없이 배정만 바꿉니다.」 — help · metric · label

### tests/test_equipment_scenario_screens.py

- [ ] HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 「이 공정 제약 시뮬레이션」 판정만 세션 스냅샷으로 한 번 더 낸다 — 제약 시뮬레이션은 늘 사이드바 설비 시나리오다(D6·R-14). 풍선이 그 사실을 말한다. 사이드바로 들어온 방문은 화면의 판정을 그대로 쓴다(한 번). — `tests/test_equipment_scenario_screens.py::test_a_home_visit_judges_the_constraint_link_by_the_session_snapshot` · 확신 상
  - 같음 「DEMO_Chip_Attach · DEMO_Chip_Attach」 차례
  - 보임 「사이드바 설비 시나리오 기준으로 엽니다」 — help · page
  - 같음 「DEMO_Chip_Attach」 차례
- [ ] R-14 — HOME 칸 방문(공식 잠금)이고 세션이 가정 설비 시나리오면 링크의 켜짐·꺼짐은 **세션 스냅샷 판정**을 따른다. 공식은 서고 가정은 서지 않는 공정이면 꺼지고(까닭 풍선), 그 반대면 켜진다. 판정 차례는 화면 판정(공식 스냅샷) → 링크 판정(세션 스냅샷)이다 — 두 판정의 답을 갈라 링크가 어느 쪽을 보는지 잰다. — `tests/test_equipment_scenario_screens.py::test_a_home_visit_opens_or_locks_the_constraint_link_by_the_session_judgment` · 확신 상
  - 보임 「사이드바 설비 시나리오 기준으로 엽니다」 — help · page

### tests/test_page_tabs.py

- [ ] 화면 탭 표지(2026-11-09 보드 C1 (라)) — 공용 공정 값이 있을 때 따라가는 화면(선언 한 곳 `shared_process.FOLLOWERS`)의 탭에만 선다. 아직 그리지 않은 화면은 청록(`miss` 거짓), 마지막으로 그린 선택지에 없는 공정이 있으면 주황이고 풍선이 그 공정을 풀어 쓴다. 하나 따라감 화면은 값이 하나일 때만 따른다. — `tests/test_page_tabs.py::test_screens_that_follow_the_shared_process_carry_a_funnel_mark` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 같음 화면 값 `data` = `first`

### tests/test_process_capa_detail_page.py

- [ ] 설비 일정이 서지 않는 공정이면 링크는 자리를 지킨 채 꺼지고 풍선이 까닭을 말한다(D11). — `tests/test_process_capa_detail_page.py::test_the_constraint_link_is_disabled_with_its_reason_without_equipment` · 확신 중
  - 같음 「설비 일정이 서야 엽니다 — 저장본 없음」 — help
  - 같음 「설비 일정이 서야 엽니다 — 설비 없음」 — help
- [ ] 머리 「이 공정 제약 시뮬레이션」 — 주소 인자는 원본 공정명(+ 테마)뿐, 설비 일정이 서므로 켜져 있다. — `tests/test_process_capa_detail_page.py::test_the_header_links_this_process_to_the_constraint_simulation` · 확신 중
  - 같음 「이 공정 제약 시뮬레이션」 — label

### tests/test_web_constraint_simulation.py

- [ ] (conditions match the page) — `tests/test_web_constraint_simulation.py::test_conditions_match_the_page` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 멈추는 갈래 — 지금 화면 시험과 같은 흉내(계산 칸 함수를 바꿈)를 두 길에 함께 건다. 새 서버도 그 이름을 부를 때 모듈에서 찾는다. — `tests/test_web_constraint_simulation.py::test_stop_scenes_match_the_page` · 확신 중
  - 보임 「constraint_simulation/error」
- [ ] 멈춘 갈래마다 머리 줄 덩이가 두 길에 함께 서거나 함께 없고, 서면 글 · 배지 꼴이 같다. — `tests/test_web_constraint_simulation.py::test_the_stopped_header_line_is_the_page_line` · 확신 중
  - 보임 「:…[」 (틀) (소스 조각) (조건부) — items

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

- [ ] 로직 분석 식 세 줄(대당 Capa · 대당 일 Capa · 일 표준 가능량)도 적힌 수로 검산되거나 「≈」 다 (`standard_target_capa.logic_formula_text` — 화면 대본으로 그린다). — `tests/test_formula_text.py::test_the_logic_analysis_lines_recompute` · 확신 하 · 파일 단위 규칙 UI-CON-04, UI-DAT-07
  - 손으로 봄(위 문장으로)
- [ ] 기한 「26.02 W/D 첫날 전」 = 1/24 — 1/16 부터 9일뿐이라 30일 개조는 한 대도 못 넣는다. — `tests/test_modification_schedule_page.py::test_a_deadline_that_cannot_hold_the_window_reports_the_alternatives` · 확신 하 · 규칙 UI-TXT-07
  - 같음 「0 / 4대 · 」 차례
  - 보임 「기한(없으면 조회기간 끝)까지 넣을 수 있는 대수」 — help · metric · label
  - 같음 「못 맞춤」
  - 보임 「**다 넣지 못했습니다 — 대안**」
  - 보임 「기한(2026-01-24)까지 넣을 수 있는 대수: **0 / 4대**」
  - 보임 「기한 없이 기준을 지키면 끝나는 날: **2026-02-14** (26.02 W/D)」
  - 보임 「넣을 수 있는 첫날(2026-01-16) \~ 기한(2026-01-24)이 9일로 개조 기간 30일보다 짧습니다」
  - 안 보임 「기준을 0% 까지 낮춰도」
  - 보임 「넣을 수 있는 차수가 없습니다.」
- [ ] (a process without equipment stops with its reason) — `tests/test_modification_schedule_page.py::test_a_process_without_equipment_stops_with_its_reason` · 확신 하 · 규칙 UI-NTF-08
  - 보임 「설비 일정 없음: 설비 없음」
  - 앞이 같음 「개조 일정 · 」 — full
  - 보임 「개조 일정은 설비 일정 기준 가용(공정 Capa 상세 ③ 일정 기준 실가용과 같은 값)으로」 — full
  - 안 보임 「공정 Capa 상세 ③ 일정 기준 실가용과 같은 값」
  - 안 보임 metric — metric
- [ ] (a service error is a schedule error not an equipment error) — `tests/test_modification_schedule_page.py::test_a_service_error_is_a_schedule_error_not_an_equipment_error` · 확신 하
  - 보임 「개조 일정을 찾지 못했습니다 — 설비 일정 기준 계획에 202601」
  - 안 보임 「설비 일정을 계산하지 못했습니다」
  - 안 보임 metric — metric
- [ ] 「가장 고르게」 인데 여유만으로도 기한을 못 맞추면 「가장 빨리」 로 놓았다고 기한 칸이 적는다. — `tests/test_modification_schedule_page.py::test_an_even_run_that_misses_the_deadline_says_it_placed_the_earliest_way` · 확신 하
  - 같음 「못 맞춤」
  - 보임 「가장 빨리로 배치」
- [ ] UPEH 가정을 켠 세션이면 두 모드가 같은 상태 알림 `CS-06` 하나를 낸다 — 두 모드 모두 공식 소요로 센다. 머리 줄에는 아무것도 서지 않는다(2차 보드 Q2-13 — 입력 비가동 `CS-05` 와 같은 꼴, 설계 규칙 UI-NTF-02). 범위는 활성 리비전뿐이라 조회기간 · 모드를 바꿔도 같은 줄이고, 줄의 「그 화면으로」 는 UPEH 가정 칸이 있는 공정 Capa 상세다. 기본값(100%)으로 돌리면 「해소」 다. 세션 칸은 첫 회차 뒤에 넣는다 — 첫 회차의 시나리오 활성화가 기본값으로 되돌린다. — `tests/test_modification_schedule_page.py::test_both_modes_raise_the_upeh_assumption_they_do_not_apply_as_a_state_alert` · 확신 하 · 규칙 UI-NTF-02
  - 보임 metric — metric
  - 같음 「constraint」 button_group `constraint_sim_mode` — value · button_group
  - 같음 「check」 — level
  - 같음 「UPEH 가정 110% 미적용(공식 소요) — 공정 Capa 상세」 — short
  - 앞이 같음 「제약 시뮬레이션 — UPEH 가정 110% 미적용」 — full
  - 손으로 봄 — 못 푼 기대 `UPEH_SCREEN`(코어 글을 풀지 못함)
  - 같음 「schedule」 button_group `constraint_sim_mode` — value · button_group
  - 보임 「UPEH 가정 미적용 · 입력 비가동 알림도 제약 영향 모드와 같습니다」
  - 안 보임 「머리 줄 표지」
- [ ] (both modes share one plan and the schedule mode writes nothing) — `tests/test_modification_schedule_page.py::test_both_modes_share_one_plan_and_the_schedule_mode_writes_nothing` · 확신 하
  - 보임 metric — metric
- [ ] (schedule conditions and the mode survive a round trip) — `tests/test_modification_schedule_page.py::test_schedule_conditions_and_the_mode_survive_a_round_trip` · 확신 하
  - 같음 「schedule」 button_group `constraint_sim_mode` — value · button_group
  - 같음 화면 값 `constraint_sim_sched_days` = `45`
  - 보임 「개조 6대 × 45일」
- [ ] (the constraint mode is the default and the switch stands on top) — `tests/test_modification_schedule_page.py::test_the_constraint_mode_is_the_default_and_the_switch_stands_on_top` · 확신 하
  - 같음 「constraint」 — value · button_group
  - 같음 「제약 영향 · 개조 일정」 차례 — options · button_group
- [ ] 못 맞춘 기한 칸 캡션도 대안 셋과 같은 글 「기준 1% 낮추기」 이고, 풍선이 그 글을 풀어 말한다. — `tests/test_modification_schedule_page.py::test_the_deadline_card_says_how_far_to_lower_the_target_as_a_positive_number` · 확신 하
  - 같음 「못 맞춤 · 1대 남음 · 기준 1% 낮추기」 차례
  - 보임 「「기준 n% 낮추기」」 — help · metric · label
  - 안 보임 「완화」 — metric · value · help
- [ ] 기한 칸 풍선은 칸이 실제로 적는 것만 말한다 — 「못 맞춤」 은 기한을 골랐을 때만 서므로 「기한(없으면 조회기간 끝)」 이라고 하지 않고, 낮출 폭은 기준을 낮춰 다 들어갈 때만 붙으며 0% 까지 낮춰도 못 넣으면 대안 셋이 까닭을 적는다(2026-10-26 리뷰). — `tests/test_modification_schedule_page.py::test_the_deadline_help_speaks_only_of_what_the_cell_writes` · 확신 하
  - 같음 「기한(「X월 W/D 첫날 전」)까지 모든 개조를 마치는가입니다 — 기한을 고르지 않았으면 「없음」 입니다. 못 맞추면 남은 대수를 적고, 기준을 낮춰 기한 안에 다 넣을 수 있으면 그 폭도 적습니다(「기준 n% 낮추기」 — 기준 확보율 칸에 칠 정수 % 라 적힌 만큼 낮추면 들어갑니다. 「HOME 기준」 에 월별 예외가 있으면 n 은 모든 달 기준을 n% 낮추는 폭이라, 칸에 한 값을 치면 기본보다 낮던 달의 기준이 올라가 들어가지 않을 수 있습니다). 0% 까지 낮춰도 못 넣으면 폭 대신 그 까닭을 아래 「다 넣지 못했습니다 — 대안」 이 적습니다.」 — help · metric · label
  - 안 보임 「없으면 조회기간 끝」 — help · metric · label
  - 보임 「기한을 고르지 않았으면 「없음」」 — help · metric · label
  - 보임 「다 넣을 수 있으면 그 폭도」 — help · metric · label
  - 보임 「폭 대신 그 까닭을 아래 「다 넣지 못했습니다 — 대안」」 — help · metric · label
  - 보임 「":material/warning: **다 넣지 못했습니다 — 대안**"」
- [ ] 시작 「26.03 W/D 첫날(02-22)부터」 면 기한은 26.04 부터다 — 고른 기한이 시작보다 앞이 되면 「없음」 으로 돌아간다. — `tests/test_modification_schedule_page.py::test_the_deadline_offers_only_months_after_the_chosen_start` · 확신 하
  - 앞이 같음 「없음」 — options · selectbox
  - 앞이 같음 「26.04 」 — options · selectbox
  - 같음 화면 값 `constraint_sim_sched_deadline` = `0`
- [ ] 「가장 고르게」 는 기한이 있어야 열리고, 열리면 「가장 빨리」 보다 최저 여유가 크다 — 여유가 큰 공정(내장 시드 확보율 수천 %)에서도 고정 위 끝(+100%)에 멈추지 않는다. — `tests/test_modification_schedule_page.py::test_the_even_objective_opens_only_with_a_deadline` · 확신 하
  - 같음 「맞춤」
  - 보임 「가장 고르게 기준 +」
  - 보임 「가장 고르게」
  - 같음 화면 값 `constraint_sim_sched_objective` = `earliest`
- [ ] (the figure draws one bar per batch on the wd coordinate) — `tests/test_modification_schedule_page.py::test_the_figure_draws_one_bar_per_batch_on_the_wd_coordinate` · 확신 하
  - 같음 「4대」 차례 — text · data · plotly_chart · orientation
  - 보임 「개조 전」 — name · data · plotly_chart
  - 보임 「개조 뒤」 — name · data · plotly_chart
- [ ] (the general target is one value for both modes) — `tests/test_modification_schedule_page.py::test_the_general_target_is_one_value_for_both_modes` · 확신 하
  - 같음 화면 값 `constraint_sim_general` = `105`
  - 보임 「기준 105%」
  - 보임 「제약 제품 확보율 충족」 — label · metric
- [ ] 개조 일정 모드의 「기준 확보율」 직접 입력 칸도 소수를 받아 사사오입한 정수 % 로 읽는다 — 제약 영향 모드 · HOME 판정 기준 칸과 한 규칙(2026-11-01 사용자 결정 — 109.5 → 110, 108.5 → 109). 정수 숫자 칸(`%d`)은 브라우저가 친 글을 `parseInt` 로, 서버가 `int()` 로 읽어 109.5 를 109 로 버렸다. 칸은 소수 칸 · `%.0f` 이고 정본은 정수다. — `tests/test_modification_schedule_page.py::test_the_schedule_general_target_rounds_a_typed_decimal_half_up` · 확신 하
  - 같음 「%.0f」 — number_input
  - 같음 화면 값 `constraint_sim_general` = `kept`
  - 보임 「기준 …%」 (틀)
- [ ] 「HOME 기준」 일 때 개조 일정 칸도 HOME 기본 확보 기준을 자르지 않고 보인다 — Preference 가 받는 250% 면 칸도 250 이고 머리는 「HOME 250%」 다(칸이 50 ~ 200% 이던 때는 200 으로 잘렸다). — `tests/test_modification_schedule_page.py::test_the_schedule_general_target_shows_a_home_default_above_200_unclipped` · 확신 하
  - 같음 화면 값 `constraint_sim_general` = `None`
  - 보임 「기준 HOME 250%」
- [ ] 개조 일정 모드의 「기준 확보율」 직접 입력 칸도 HOME 판정 기준 저장 범위와 같은 50 ~ 300% 다(2026-11-02 사용자 결정 — 50 ~ 200% 이던 칸은 250 을 막아 Preference 에 저장한 기준을 칠 수 없었다). 같은 카드의 다른 칸(개조 대수 · 개조 기간 · 동시 상한 · 안전 여유) 범위는 그대로다. — `tests/test_modification_schedule_page.py::test_the_schedule_general_target_takes_the_home_threshold_range` · 확신 하
  - 같음 화면 값 `constraint_sim_general` = `250`
  - 보임 「기준 250%」
- [ ] (the schedule mode draws its card kpis figure and list) — `tests/test_modification_schedule_page.py::test_the_schedule_mode_draws_its_card_kpis_figure_and_list` · 확신 하 · 규칙 UI-TXT-01
  - 안 보임 multiselect — multiselect
  - 같음 화면 값 `constraint_sim_sched_days` = `30`
  - 같음 「__none__」 button_group `constraint_sim_sched_concurrent_pills` — value · button_group
  - 같음 「earliest」 — value · button_group
  - 같음 「2026-02-14 · 26.02 W/D 안 · 1차수」 차례
  - 같음 「4대 · 상한 없음」 차례
  - 같음 「없음」
  - 보임 「**개조 일정**」
  - 보임 「**1** · 2026-01-16 \~ 2026-02-14 · **4대** · 26.01 9일 · 26.02 21일」
  - 보임 「개조 4대 × 30일」
  - 보임 「가장 빨리」
  - 보임 「동시 상한 없음」
  - 안 보임 「**아직 일정에 넣지 않은 개조만** 넣습니다 — 설비 시나리오 비가동에 이미 든 개조는 가용에서 이미 빠져 있어 두 번 빠집니다.」
  - 안 보임 「두 번 빠집니다」
  - 보임 「**아직 일정에 넣지 않은 개조만** 넣습니다 — 설비 시나리오 비가동에 이미 든 개조는 가용에서 이미 빠져 있어 두 번 빠집니다.」 number_input `constraint_sim_sched_units` — help · number_input
  - 안 보임 「저장하지 않는 시뮬레이션입니다」
  - 같음 「저장하지 않는 시뮬레이션입니다 — 조건은 이 세션에만 남고 다른 사람에게 보이지 않습니다. 공식 확보율·HOME·필요 단축 일정은 그대로입니다.」 — help · caption · value
  - 안 보임 「가용 = 설비 일정 기준」
  - 안 보임 「HOME·Static」
  - 같음 「차수 = 같은 날 시작하는 묶음 · 날짜는 비가동 첫날 ~ 마지막 날(다음 날부터 일반 가용) · 끝은 걸친 W/D 달별 일수 · 대수는 환산 대수(호기는 고르지 않음)」 — help · markdown · value
  - 안 보임 「같은 날 시작하는 묶음」
  - 같음 「Cut-off 7일」 — value · caption
  - 같음 「가용설비 현황 사이드바 「가용설비 설정」 팝업의 공정별 값입니다(모든 설비 시나리오 공용).」 — help · caption · value
  - 같음 「막대 글은 대수입니다 — 글이 들지 않는 막대는 풍선에 있습니다. 막대는 W/D 구간 좌표라 달력 앞 달의 비가동이 Cut-off 만큼 앞선 다음 달 칸에 들 수 있습니다.」 — help · markdown · value
  - 안 보임 「W/D 구간 좌표라」
  - 보임 「글이 들지 않는 막대」
  - 안 보임 「글이 들지 않는 막대」
  - 안 보임 「아래 띠 =」
  - 안 보임 「옅은 빨강 칠」
  - 보임 「읽는 법: **아래 띠 = 차수별 개조 비가동** · **옅은 빨강 칠 = 개조 없이도 기준(+ 안전 여유) 미달이라 넣지 않은 달** · **옅은 회색 칠 = 넣을 수 없는 달(시작 앞 · 기한 뒤)**」
  - 안 보임 「**다 넣지 못했습니다 — 대안**」
- [ ] 요약 셋째 칸은 기준 대비 여유(%)가 값이고 그 달 확보율이 캡션이다 — 「[퍼센트 포인트 기호]」 는 쓰지 않는다 (2026-11-01 사용자 결정). — `tests/test_modification_schedule_page.py::test_the_tightest_margin_kpi_reads_the_margin_first` · 확신 하
  - 앞이 같음 「+」
  - 끝이 같음 「%」
  - 보임 「 · 확보율 」
- [ ] (the units help says which units to count) — `tests/test_modification_schedule_page.py::test_the_units_help_says_which_units_to_count` · 확신 하
  - 손으로 봄 — 못 푼 기대 `UNITS_HELP`(코어 글을 풀지 못함)
  - 보임 「아직 개조하지 않은」 — help · number_input
  - 보임 「개조된 채 들어오는 신규」 — help · number_input
- [ ] 동시 상한 「없음」 이면 칸이 빈다 — 4를 치면 상한 4대가 정본이 되고, 대수를 늘려도 그대로다 (칸이 개조 대수를 보이던 때는 같은 값을 쳐도 콜백이 돌지 않아 상한이 조용히 사라졌다). — `tests/test_modification_schedule_page.py::test_typing_the_shown_concurrency_value_keeps_the_cap` · 확신 하
  - 같음 화면 값 `constraint_sim_sched_concurrent` = `4`
  - 같음 「상한 4대」
  - 보임 「동시 4대까지」

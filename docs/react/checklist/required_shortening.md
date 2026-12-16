# 화면별 점검표 — 필요 단축 일정 (`required_shortening`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/required_shortening.py` · 주소 `required_shortening`
- 항목 124(확신 상 4 · 중 80 · 하 40) · 화면에서 찾을 것이 있는 항목 85 · 손으로 볼 항목 27 · 찾을 것 349(화면 글 · 요소 261)
- 기계용: [`required_shortening.json`](required_shortening.json)

## UI-DAT-11 · 상태 표지는 일어난 것만 · 서로 어긋나지 않게

> 판단: 이 화면의 표지 둘이 서로 다른 말을 하나? 표지가 말하는 일이 실제로 일어났나?

- [ ] (saving a baseline in the view reruns the whole app and lists it) — `tests/test_shortening_view_fragment.py::test_saving_a_baseline_in_the_view_reruns_the_whole_app_and_lists_it` · 확신 중 · 규칙 UI-DAT-11
  - 같음 화면 값 `test_full_app_runs` = `full_runs + 1`
  - 보임 「기준선을 저장했습니다」
  - 수 selectbox = `2` — options · selectbox
  - 보임 「진척 비교 요약」
  - 같음 화면 값 `test_full_app_runs` = `full_runs + 2`
  - 안 보임 「진척 비교 요약」
  - 같음 「-」 — value · selectbox
  - 같음 「비교 안 함」 차례 — options · selectbox
  - 같음 「RS-06」 — code
  - 같음 「info」 — level
  - 보임 「비교 안 함」 — full
  - 안 보임 「지워져」 — value · caption · markdown

## UI-LAY-06 · 옮기면 쓰는 차례로 다시 짠다

> 판단: 옮긴 뒤 가장 자주 쓰는 칸이 첫 화면에 보이나?

- [ ] (the page draws kpis the plan summary and process cards) — `tests/test_required_shortening_tab.py::test_the_page_draws_kpis_the_plan_summary_and_process_cards` · 확신 중 · 규칙 UI-LAY-06
  - 보임 「부족 공정」
  - 보임 「신규 필요」
  - 보임 「계획 · LOB 요약」
  - 보임 「일정 기준 B/N 확보율 현재」
  - 보임 「일정 기준 B/N 확보율 단축 후」
  - 안 보임 「Dynamic」 (소스 조각)
  - 보임 「12.50」
  - 보임 「176K」
  - 안 보임 「198K」
  - 보임 「class="shk-unit"」 (소스 조각)
  - 안 보임 「shk-gain」
  - 안 보임 「(기여 」
  - 안 보임 「목표 확보율」 — label · selectbox · sidebar
  - 같음 「진척 비교 · 시작 월 · 끝 월」 차례 — label · selectbox · sidebar
  - 같음 화면 값 `condition_card_shortening` = `True`
  - 안 보임 「column」 (소스 조각)
  - 보임 「공정 (표시순서)」 — body · html · sidebar
  - 같음 「equipment_shortening_units_csv · equipment_shortening_units_all_levels_csv · equipment_shortening_months_csv · equipment_shortening_report_xlsx」 차례
  - 같음 「진척 보고」 — label

## UI-LAY-12 · 같은 일을 하는 단추는 한 화면에 하나

> 판단: 이 단추를 걷어도 같은 화면의 다른 자리에서 같은 대상에 같은 결과를 낼 수 있나? 그렇다면 대상 곁 하나만 남긴다.

- [ ] (the example draws the original results) — `tests/test_qual_deadline_calculator.py::test_the_example_draws_the_original_results` · 확신 중 · 규칙 UI-LAY-12
  - 같음 화면 값 `equipment_qualcalc_today_v1` = `TODAY`
  - 같음 「U21 · U22 · U23」 차례
  - 같음 「2027-04-05」

## UI-NTF-02 · 상태 경고는 자리에 세우지 않는다

> 판단: 이 글은 조건이 사라지면 같이 사라지나? 그렇다면 상태다 — 알림으로. 고칠 입력이 다른 화면이면 그 줄이 그 화면을 열고, 전문만 읽어도 어느 화면의 일인지 아나?

- [ ] 일정 미정 신규 호기는 Dynamic 에도 단축 후보에도 들지 않는다 — 다른 탭과 같은 한 줄로 알린다. — `tests/test_required_shortening_tab.py::test_undated_new_units_are_announced_as_not_being_candidates` · 확신 중 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「일정 미정」 — value · caption · main
  - 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음 · 설비 마스터 일정 칸」 — short
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다. 단축 후보에도 들지 않습니다.」 — full
  - 앞이 같음 「필요 단축 일정 — 일정 미정 1대」 — full
  - 보임 「가용설비 현황 › 설비 마스터의 일정 칸」 — full
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용 · 단축 후보에서 빠진다 — 자리에는 그리지 않고, 「사용기준 HBM·EDP 밖 N대 제외」(가용설비 현황과 같은 글)는 상태 알림 짧은 글, 뺀 곳 · 후보 아님은 그 전문이다(설계 규칙 UI-TXT-01 · UI-NTF-02 · UI-TXT-07). — `tests/test_required_shortening_tab.py::test_units_outside_the_usage_basis_are_an_alert_with_the_rule_in_its_full_text` · 확신 중 · 규칙 UI-NTF-02, UI-TXT-01, UI-TXT-07
  - 안 보임 「사용기준」 — value · caption · main
  - 보임 「HBM·EDP」
  - 앞이 같음 「사용기준 HBM·EDP 밖 」 — short
  - 끝이 같음 「대 제외」 — short
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 안 보임 「tab」 (소스 조각)

## UI-NTF-03 · 동작 결과는 알림창 하나로

> 판단: 사용자가 그 자리에서 고쳐야 할 것이 있나? 없으면 알림창.

- [ ] 받는 범위(50 ~ 300% — 판정 기준 칸과 한 값) 밖이거나 칸이 비면 그 칸 바로 밑에 거부 한 줄만 서고 팝업은 열린 채, 목표 · 값 칸은 그대로다. 소수는 사사오입한 정수 % 다(109.5 → 110 — 판정 기준 칸과 한 규칙). 받는 범위를 한참 넘는 값(1 뒤 0 서른)도 멈추지 않고 거부다. 칸에는 하한 · 상한이 없다 — 음수도 브라우저 칸 검증(영어 풍선)에 막히지 않고 서버에 닿아 같은 거부 한 줄이다. — `tests/test_required_shortening_tab.py::test_a_typed_target_out_of_range_or_empty_is_refused_beside_the_entry` · 확신 중 · 규칙 UI-NTF-03
  - 안 보임 error — error

## UI-NTF-06 · 알림 짧은 글은 무엇을 · 어디서

> 판단: 이 짧은 글만 읽고 어디로 갈지 아나?

- [ ] 일정 미정 신규 호기는 Dynamic 에도 단축 후보에도 들지 않는다 — 다른 탭과 같은 한 줄로 알린다. — `tests/test_required_shortening_tab.py::test_undated_new_units_are_announced_as_not_being_candidates` · 확신 중 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「일정 미정」 — value · caption · main
  - 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음 · 설비 마스터 일정 칸」 — short
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다. 단축 후보에도 들지 않습니다.」 — full
  - 앞이 같음 「필요 단축 일정 — 일정 미정 1대」 — full
  - 보임 「가용설비 현황 › 설비 마스터의 일정 칸」 — full

## UI-PRF-01 · 데이터가 안 바뀌는 조작은 다시 돌지 않는다

> 판단: 이 조작 뒤 서버가 다시 계산해야 할 값이 있나? 팝업이면 다시 연 창의 서버 판정(여는 알림 · 확인 체크 잠금)이 처음 연 때와 같고, 팝업이 채운 공용 저장값이 남의 저장을 덮지 않나?

- [ ] 「Qual 마감 계산기」 를 여닫아도 필요 단축 일정을 다시 계산하지 않는다 — 여는 콜백 뒤 호스트(`required_shortening_dialog_host`)만 돌고 닫기(X · 바깥 · Esc)도 호스트만 돈다 (2026-11-08 사용자 결정 U5, 설계 규칙 UI-PRF-01). 팝업은 호스트가 앱 전체 회차에 잡아 둔 이벤트 칸 한 자리에 서고 닫으면 그 자리가 빈 스타일로 돌아간다. — `tests/test_qual_deadline_calculator.py::test_opening_and_closing_the_calculator_runs_only_its_host` · 확신 중 · 규칙 UI-PRF-01
  - 같음 「html」
  - 같음 「9대」
  - 안 보임 화면 값 `required_shortening_open_dialog`
- [ ] 목표 확보율 팝업을 열고 고르지 않고 닫으면(X · 바깥 · Esc) 페이지를 다시 계산하지 않는다 — 여는 회차도 닫는 회차도 화면 팝업 호스트만 돈다(설계 규칙 UI-PRF-01, 2차 보드 Q2-26). 닫으면 열림 칸과 라디오 값을 지워 다시 연 팝업이 지금 목표로 선다. 목표는 그대로다. — `tests/test_shortening_view_fragment.py::test_opening_and_dismissing_the_target_picker_runs_only_the_host` · 확신 중 · 규칙 UI-PRF-01
  - 같음 화면 값 `test_full_app_runs` = `full_runs`

## UI-PRF-03 · 틀 · 자리 · 스크롤은 흔들리지 않는다

> 판단: 이 조작 뒤 사용자가 보던 줄이 그 자리에 있나?

- [ ] 호기가 없고 샘플도 끄면 고를 조건이 없다 — 카드를 비워 두지 않고 값 한 마디(하는 법은 풍선)를 두고, 본문에는 빈 결과 평문 한 줄만 둔다(같은 말을 두 번 그리지 않는다 — UI-TXT-04 · 07). — `tests/test_required_shortening_tab.py::test_an_empty_fleet_explains_the_empty_card` · 확신 중 · 규칙 UI-PRF-03, UI-TXT-04
  - 안 보임 info — info · toggle
  - 보임 「등록된 호기가 없습니다.」 — value · caption · main · toggle

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 붙여넣는 꼴(「한 줄에 한 달 …」)은 글 칸 풍선이 말한다 — 칸 위에 늘 서는 캡션이 아니다 (설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_qual_deadline_calculator.py::test_the_paste_format_is_the_text_area_tooltip_not_a_line_above_it` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「한 줄에 한 달: `목표 가용대수 [탭] 호기들` — 1월부터 12줄. 호기 칸은 비워도 됩니다.」 text_area `equipment_qualcalc_paste_text_v1` — help · text_area
  - 안 보임 「한 줄에 한 달: `목표 가용대수 [탭] 호기들` — 1월부터 12줄. 호기 칸은 비워도 됩니다.」 — value · caption
- [ ] 기준선 없이 「기준선 대비 악화 먼저」 를 고르면 실제로 쓴 차례(표시순서)를 값 한 마디로 적고 까닭은 풍선이다. 기한 임박 표의 「신규」 뜻은 `구분` 칸 머리 풍선이다 — 표 밑 설명 줄이 아니다(설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_required_shortening_tab.py::test_a_worsened_first_order_without_a_baseline_says_the_order_it_used` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「:material/sort: 지금 표시순서」 — value · caption · selectbox
  - 같음 「「기준선 대비 악화 먼저」 는 「진척 비교」 에서 기준선을 골랐을 때 씁니다.」 — help · caption · selectbox · value
  - 손으로 봄 — 못 푼 기대 `IMMINENT_KIND_HELP`(코어 글을 풀지 못함)
  - 안 보임 「추가 호기입니다」 — selectbox
- [ ] 2026-11-20 사용자 요청 — 요약 카드 넷은 라벨 · 값만이고(회색 설명 줄 없음) 공정 카드의 호기 줄 위 범례 글도 없다. 걷은 뜻은 Guide 「단축 계획」 의 「KPI 네 칸의 뜻」 · 「호기 줄 표지」 가 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02). 흐린 ○ 표지는 그대로다. 호기가 없는 카드의 빈 글 위에도 범례가 붙지 않는다. — `tests/test_required_shortening_tab.py::test_the_summary_notes_and_the_unit_legend_left_the_screen_for_the_guide` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 안 보임 「class="shk-kpi-note"」 (소스 조각)
  - 안 보임 「class="shk-units-legend"」 (소스 조각)
  - 보임 「class="shk-unit"」 (소스 조각)
  - 보임 「class="shk-other"」 (소스 조각)
  - 안 보임 「한 달이라도 모자란 공정」
  - 안 보임 「고른 공정 중」
  - 안 보임 「맞댄 공정 중」
  - 안 보임 「Qual 이른 순 → 호기 번호 순」
  - 안 보임 「가장 긴 날수」
  - 안 보임 「새로 들일 대수」
  - 안 보임 「호기별 단축 —」
  - 안 보임 「(흐림)」
  - 안 보임 「줄에 올리면」
  - 보임 「class="shk-empty"」 (소스 조각)
  - 안 보임 「shk-units-legend」
- [ ] 「맞대지 못한 공정」은 마스터·Cut-off 이름을 맞추라는 안내라 원본 이름이다. — `tests/test_required_shortening_tab.py::test_the_unmatched_list_keeps_the_original_names` · 확신 중 · 규칙 UI-TXT-01
  - 같음 「RS-02」 — code
  - 같음 「check」 — level
  - 보임 「맞대지 못한 공정 1개」 — short
  - 보임 「Alarm › 이 줄」 — short
  - 보임 「Cut-off 미기재 1개」 — full
  - 같음 「시나리오에만 있는 공정」 차례 — alert
  - 같음 「미기재」 차례 — alert
  - 안 보임 「표시-빠진공정」 — full
  - 앞이 같음 「설비 마스터 `공정소분류` 와 시나리오 `공정` 이 같은 이름일 때만 맞댑니다. Cut-off 를 적지 않은 공정은 일정 기준 가용을 낼 수 없어 시나리오 쪽에만 남습니다.」 — help · alert
  - 안 보임 「같은 이름일 때만 맞댑니다」 — value · caption
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용 · 단축 후보에서 빠진다 — 자리에는 그리지 않고, 「사용기준 HBM·EDP 밖 N대 제외」(가용설비 현황과 같은 글)는 상태 알림 짧은 글, 뺀 곳 · 후보 아님은 그 전문이다(설계 규칙 UI-TXT-01 · UI-NTF-02 · UI-TXT-07). — `tests/test_required_shortening_tab.py::test_units_outside_the_usage_basis_are_an_alert_with_the_rule_in_its_full_text` · 확신 중 · 규칙 UI-NTF-02, UI-TXT-01, UI-TXT-07
  - 안 보임 「사용기준」 — value · caption · main
  - 보임 「HBM·EDP」
  - 앞이 같음 「사용기준 HBM·EDP 밖 」 — short
  - 끝이 같음 「대 제외」 — short
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 안 보임 「tab」 (소스 조각)

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] 붙여넣는 꼴(「한 줄에 한 달 …」)은 글 칸 풍선이 말한다 — 칸 위에 늘 서는 캡션이 아니다 (설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_qual_deadline_calculator.py::test_the_paste_format_is_the_text_area_tooltip_not_a_line_above_it` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「한 줄에 한 달: `목표 가용대수 [탭] 호기들` — 1월부터 12줄. 호기 칸은 비워도 됩니다.」 text_area `equipment_qualcalc_paste_text_v1` — help · text_area
  - 안 보임 「한 줄에 한 달: `목표 가용대수 [탭] 호기들` — 1월부터 12줄. 호기 칸은 비워도 됩니다.」 — value · caption
- [ ] 기준선 없이 「기준선 대비 악화 먼저」 를 고르면 실제로 쓴 차례(표시순서)를 값 한 마디로 적고 까닭은 풍선이다. 기한 임박 표의 「신규」 뜻은 `구분` 칸 머리 풍선이다 — 표 밑 설명 줄이 아니다(설계 규칙 UI-TXT-01 · UI-TXT-02). — `tests/test_required_shortening_tab.py::test_a_worsened_first_order_without_a_baseline_says_the_order_it_used` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 같음 「:material/sort: 지금 표시순서」 — value · caption · selectbox
  - 같음 「「기준선 대비 악화 먼저」 는 「진척 비교」 에서 기준선을 골랐을 때 씁니다.」 — help · caption · selectbox · value
  - 손으로 봄 — 못 푼 기대 `IMMINENT_KIND_HELP`(코어 글을 풀지 못함)
  - 안 보임 「추가 호기입니다」 — selectbox
- [ ] 2026-11-20 사용자 요청 — 요약 카드 넷은 라벨 · 값만이고(회색 설명 줄 없음) 공정 카드의 호기 줄 위 범례 글도 없다. 걷은 뜻은 Guide 「단축 계획」 의 「KPI 네 칸의 뜻」 · 「호기 줄 표지」 가 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02). 흐린 ○ 표지는 그대로다. 호기가 없는 카드의 빈 글 위에도 범례가 붙지 않는다. — `tests/test_required_shortening_tab.py::test_the_summary_notes_and_the_unit_legend_left_the_screen_for_the_guide` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02
  - 안 보임 「class="shk-kpi-note"」 (소스 조각)
  - 안 보임 「class="shk-units-legend"」 (소스 조각)
  - 보임 「class="shk-unit"」 (소스 조각)
  - 보임 「class="shk-other"」 (소스 조각)
  - 안 보임 「한 달이라도 모자란 공정」
  - 안 보임 「고른 공정 중」
  - 안 보임 「맞댄 공정 중」
  - 안 보임 「Qual 이른 순 → 호기 번호 순」
  - 안 보임 「가장 긴 날수」
  - 안 보임 「새로 들일 대수」
  - 안 보임 「호기별 단축 —」
  - 안 보임 「(흐림)」
  - 안 보임 「줄에 올리면」
  - 보임 「class="shk-empty"」 (소스 조각)
  - 안 보임 「shk-units-legend」

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 세션에 값이 없으면 공용 프로필로 심는다 — 지금 맞댄 공정에 없는 공정만 빼고(프로필에는 남는다). — `tests/test_required_shortening_tab.py::test_a_new_session_opens_with_the_shared_filter_profile` · 확신 중 · 규칙 UI-TXT-04
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[first]`
  - 보임 「공용 설정」 — value · caption · sidebar
  - 같음 「기간 · 공정을 바꾸면 모든 사용자의 기본 조회 조건이 됩니다.」 — help · caption · sidebar · value
  - 안 보임 「모든 사용자의 기본 조회 조건」 — value · caption · sidebar
  - 같음 「:material/visibility_off: 고를 수 없는 공용 설정 공정 1개」 — value · caption · sidebar
  - 보임 「ABSENT\-PROC」 — help · caption · sidebar · value
  - 보임 「공용 설정에는 남습니다」 — help · caption · sidebar · value
  - 안 보임 「ABSENT」 — value · caption · sidebar
- [ ] 호기가 없고 샘플도 끄면 고를 조건이 없다 — 카드를 비워 두지 않고 값 한 마디(하는 법은 풍선)를 두고, 본문에는 빈 결과 평문 한 줄만 둔다(같은 말을 두 번 그리지 않는다 — UI-TXT-04 · 07). — `tests/test_required_shortening_tab.py::test_an_empty_fleet_explains_the_empty_card` · 확신 중 · 규칙 UI-PRF-03, UI-TXT-04
  - 안 보임 info — info · toggle
  - 보임 「등록된 호기가 없습니다.」 — value · caption · main · toggle
- [ ] 요약 카드에서 목표 % 를 걷어도(2026-11-20 사용자 요청 — 규칙집 6-39) 목표는 본문에 값으로 남는다 — 카드가 서면 카드마다 표 머리 「과부족 (목표 n%)」, 공정을 비우고 모자란 공정이 없는 목표라 카드가 없으면 빈 결과 줄 「목표 n% 에서 모자란 달이 있는 공정이 없습니다.」 다(설계 규칙 UI-TXT-04). — `tests/test_required_shortening_tab.py::test_the_target_stays_in_the_body_on_every_card_or_in_the_empty_line` · 확신 중 · 규칙 UI-TXT-04
  - 보임 「목표 50% 에서 모자란 달이 있는 공정이 없습니다.」

## UI-TXT-07 · 같은 정보를 거듭 그리지 않는다

> 판단: 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나?

- [ ] 일정 미정 신규 호기는 Dynamic 에도 단축 후보에도 들지 않는다 — 다른 탭과 같은 한 줄로 알린다. — `tests/test_required_shortening_tab.py::test_undated_new_units_are_announced_as_not_being_candidates` · 확신 중 · 규칙 UI-NTF-02, UI-NTF-06, UI-TXT-07
  - 안 보임 「일정 미정」 — value · caption · main
  - 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음 · 설비 마스터 일정 칸」 — short
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다. 단축 후보에도 들지 않습니다.」 — full
  - 앞이 같음 「필요 단축 일정 — 일정 미정 1대」 — full
  - 보임 「가용설비 현황 › 설비 마스터의 일정 칸」 — full
- [ ] 사용기준이 HBM·EDP 가 아닌 호기는 가용 · 단축 후보에서 빠진다 — 자리에는 그리지 않고, 「사용기준 HBM·EDP 밖 N대 제외」(가용설비 현황과 같은 글)는 상태 알림 짧은 글, 뺀 곳 · 후보 아님은 그 전문이다(설계 규칙 UI-TXT-01 · UI-NTF-02 · UI-TXT-07). — `tests/test_required_shortening_tab.py::test_units_outside_the_usage_basis_are_an_alert_with_the_rule_in_its_full_text` · 확신 중 · 규칙 UI-NTF-02, UI-TXT-01, UI-TXT-07
  - 안 보임 「사용기준」 — value · caption · main
  - 보임 「HBM·EDP」
  - 앞이 같음 「사용기준 HBM·EDP 밖 」 — short
  - 끝이 같음 「대 제외」 — short
  - 손으로 봄 — 못 푼 기대 `AVAILABLE_EQUIPMENT_STATUS.href`(코어 글을 풀지 못함)
  - 안 보임 「tab」 (소스 조각)

## 규칙 id 없음 — 시험 파일별

### tests/test_app_navigation.py

- [ ] 필요 단축 일정 카드의 「도면에서 보기」 는 실제 `st.page_link`(Space 경로·`layer=short` 주소)로 선다(단독 실행의 물러선 글이 아니다). 그 주소로 Space 에 들어온 회차는 페이지가 색 기준을 적고 한 번 더 돌아(`st.rerun`) 사이드바 시나리오·조회기간 줄이 그 회차에 바로 선다 — `app.py` 가 사이드바를 페이지보다 먼저 그리므로 다시 돌지 않으면 한 회차 늦는다. — `tests/test_app_navigation.py::test_the_shortening_card_links_to_space_and_the_arrival_shows_the_rows_at_once` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 보임 「layer=short」 (소스 조각) — page_link · label · main
  - 같음 화면 값 `space_color_basis` = `필요 단축`
  - 안 보임 「layer」 (소스 조각)

### tests/test_equipment_scenario_session.py

- [ ] (the save section stands only on the screens that build the draft) — `tests/test_equipment_scenario_session.py::test_the_save_section_stands_only_on_the_screens_that_build_the_draft` · 확신 상
  - 손으로 봄(위 문장으로)

### tests/test_page_tabs.py

- [ ] 공정 Capa 상세의 다음 화면 단추도 옮기기 전에 상한을 본다 — 실패한 클릭의 강조 공정·탭 기억이 남으면 나중에 사이드바로 연 그 화면이 「공정 Capa 상세에서 연 공정」 강조를 단다. — `tests/test_page_tabs.py::test_detail_next_screen_buttons_write_nothing_at_the_limit` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13, UI-NAV-01, UI-PRF-01, UI-STA-02, UI-STA-03
  - 보임 「「필요 단축 일정」」 — session_state
  - 보임 「「가용설비 현황」」 — session_state

### tests/test_qual_deadline_calculator.py

- [ ] (a changed number or today recomputes and hides the example badge) — `tests/test_qual_deadline_calculator.py::test_a_changed_number_or_today_recomputes_and_hides_the_example_badge` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「2대」
  - 같음 「마감이 이미 지남」
  - 같음 「12개월」
- [ ] (a cleared target cell skips that month) — `tests/test_qual_deadline_calculator.py::test_a_cleared_target_cell_skips_that_month` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「—」 — value · dataframe
  - 같음 「목표 없음」 — value · dataframe
  - 같음 「5월」
- [ ] (an editor edit recomputes and survives a hidden tab) — `tests/test_qual_deadline_calculator.py::test_an_editor_edit_recomputes_and_survives_a_hidden_tab` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「U20」
  - 같음 「1월에 적은 호기 — 2월에 처음 필요」
  - 같음 「U20」 — session_state
- [ ] (an empty paste changes nothing) — `tests/test_qual_deadline_calculator.py::test_an_empty_paste_changes_nothing` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「붙여넣은 줄이 없습니다.」 차례 — value
  - 같음 「equipment_qualcalc_editor_v1」
- [ ] (clear keeps cutoff year and today and reset brings the example back) — `tests/test_qual_deadline_calculator.py::test_clear_keeps_cutoff_year_and_today_and_reset_brings_the_example_back` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 화면 값 `equipment_qualcalc_today_v1` = `TODAY`
  - 같음 「0대」
  - 같음 「—」
  - 보임 「적은 신규 호기가 없습니다.」 — value · caption
  - 같음 「9대」
- [ ] 호스트만 도는 닫기 · 다시 열기에도 숫자 칸 · 편집표 값은 남는다(입력은 이 세션에 남는다). 닫기가 지우는 것은 붙여넣기 글 칸 초안 하나다 — 다시 연 칸이 빈 글로 서고 서버도 빈 값을 본다. — `tests/test_qual_deadline_calculator.py::test_inputs_survive_a_host_only_close_and_the_paste_draft_does_not` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 보임 화면 값 `equipment_qualcalc_paste_text_v1`
  - 안 보임 화면 값 `equipment_qualcalc_paste_text_v1`
  - 같음 화면 값 `equipment_qualcalc_cutoff_v1` = `15`
  - 같음 「」 text_area `equipment_qualcalc_paste_text_v1` — value · text_area
- [ ] (inputs survive closing and reopening the dialog) — `tests/test_qual_deadline_calculator.py::test_inputs_survive_closing_and_reopening_the_dialog` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 손으로 봄(위 문장으로)
- [ ] 팝업을 연 회차와 닫은 회차가 이벤트 칸에 같은 수의 자리를 쓴다. 다르면 그 뒤 기준선 알림 토스트 자리가 밀려 지난 알림이 다시 뜬다(`shortening_progress_panel`). 계산기 서식은 안내 줄과 한 `st.html` 에 실려 본문 칸으로 간다 — 지난 마감·부족 달이 생겨 띠 색이 붙어도 같다. — `tests/test_qual_deadline_calculator.py::test_opening_the_dialog_keeps_the_event_slot_count` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 다름 「0대」
- [ ] 열세 줄 이상 붙여 넣으면 원본은 말없이 앞 열두 줄만 넣고 「12개월을 넣었습니다」 라고만 했다(2026-10-25 E2E #113) — 넣지 않은 줄 수를 알림에 덧붙인다. — `tests/test_qual_deadline_calculator.py::test_pasting_more_than_twelve_lines_says_how_many_were_left_out` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「12개월을 넣었습니다. 열두 달을 넘은 2줄(빈 줄을 빼고 13번째 줄부터)은 넣지 않았습니다.」 차례 — value
- [ ] 편집표 델타는 행 위치라 그대로 두면 붙여 넣은 값을 다시 덮는다 — 넣으면 편집표를 새로 세운다. — `tests/test_qual_deadline_calculator.py::test_pasting_replaces_editor_edits_of_those_months` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「U20」
  - 다름 「equipment_qualcalc_editor_v1」
  - 같음 「2개월을 넣었습니다.」 차례 — value
  - 같음 「U9」
- [ ] 되돌리기는 편집표를 새 위젯으로 세운다 — 옛 델타가 예시 위에 다시 얹히지 않는다. — `tests/test_qual_deadline_calculator.py::test_reset_discards_the_editor_edits` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 다름 「0개월」
  - 같음 「0개월」
  - 다름 「equipment_qualcalc_editor_v1」
- [ ] 호기가 없어 화면이 멈춰도(`st.stop`) 계산기는 열린다 — 설비 데이터와 잇지 않는다. — `tests/test_qual_deadline_calculator.py::test_the_calculator_opens_even_when_the_screen_has_no_units` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 보임 「등록된 호기가 없습니다」 — value · caption
  - 같음 「9대」
- [ ] 편집표 세 칸 폭의 합이 가장 좁은 입력 칸(390px 창 — 270px) 안에 든다. 넘으면 표가 칸 안에서 가로로 넘어 「신규 호기」 머리가 오른쪽 끝에서 잘리고(2026-10-25 E2E #114 — 390px 에서 375px 칸 합), 그 칸을 고칠 때 표가 오른쪽으로 밀려 「월」 칸이 가려진다(`large` 일 때 1600px 창에서 105px 넘쳤다). 읽기만 하는 「월」 만 붙박는다 — 입력 칸을 붙박으면 값이 흐린 글자로 그려져 잠긴 칸처럼 보인다. — `tests/test_qual_deadline_calculator.py::test_the_month_editor_fits_inside_the_input_box` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「월 · 목표 가용대수 · 신규 호기」 차례
  - 같음 「월」 차례 — pinned · columns · dataframe
- [ ] 월 편집표 바로 앞에 띄움이 있다 — 표 위로 솟는 도구 막대가 「오늘」 칸을 덮지 않게. — `tests/test_qual_deadline_calculator.py::test_the_month_editor_keeps_room_for_its_toolbar_below_the_today_field` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「space」 — main
- [ ] 원본 「엑셀에서 한 번에 붙여넣기」 — 둘째 칸부터 끝까지가 호기, 붙여 넣은 줄 뒤 달은 그대로. — `tests/test_qual_deadline_calculator.py::test_the_paste_box_fills_months_from_january_like_the_original` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「1개월을 넣었습니다.」 차례 — value
  - 같음 「U1 U2 · U21 · U22」 차례 — session_state
- [ ] 필요 단축 일정 사이드바의 「Qual 마감 계산기」 상자가 팝업을 연다(2026-11-09 사용자 검수 g03-1 — 머리 끝 단추에서 옮김). 상자는 설정 상자와 같은 꼴(상자 key 접두어 · 같은 제목 팝업)이고 본문에는 그 단추가 없다. 닫혀 있으면 계산기를 그리지 않는다. 팝업 안에는 본문 제목을 다시 적지 않는다(팝업 머리가 제목이다). — `tests/test_qual_deadline_calculator.py::test_the_sidebar_box_opens_the_calculator_in_a_dialog` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 안 보임 화면 값 `required_shortening_open_dialog`
  - 같음 「Qual 마감 계산기」 차례 — label · button · sidebar
  - 같음 화면 값 `required_shortening_open_dialog` = `qual_calculator`
  - 같음 「9대」
  - 같음 화면 값 `equipment_qualcalc_today_v1` = `date.today()`
  - 안 보임 tabs — tabs
- [ ] 목표 칸에 `step` 을 주지 않는다 — Streamlit 1.63 편집표는 `step` 의 소수 자릿수에서 값을 잘라 저장한다(19.3456 → 19.34, 원본은 그대로 계산). `format` 도 없어 적은 값이 그대로 보인다. — `tests/test_qual_deadline_calculator.py::test_the_target_column_keeps_every_decimal` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 같음 「19.35 · 부족 1.35대」 차례 — value · dataframe
- [ ] 원본처럼 좁으면 위아래로 — 두 칸을 담은 줄의 폭으로 가른다(사이드바가 본문 폭을 바꾼다). 가르는 폭은 입력 칸 · 틈 · 결과 칸의 가장 좁은 폭의 합이고, 900px 창(사이드바 열림, 줄 565px)은 쌓이고 1600px 창(줄 1265px)은 나란히 선다. — `tests/test_qual_deadline_calculator.py::test_the_two_boxes_stack_when_the_row_cannot_hold_both` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 손으로 봄 — 못 푼 기대 `calculator._STACK_BELOW_PX`(코어 글을 풀지 못함)
  - 보임 「.st-key-… { container: capa-qualcalc / inline-size; }」 (틀) (소스 조각)
  - 보임 「@container capa-qualcalc (width < …px)」 (틀) (소스 조각)
  - 보임 「[data-testid="stLayoutWrapper"]:has(> .st-key-…)」 (틀) (소스 조각)
  - 보임 「flex: 0 0 …px」 (틀) (소스 조각)
- [ ] 호기별 표 칸마다 폭이 있고 `메모` 칸이 원본 메모 한 가지를 다 담는다(폭을 주지 않으면 머리 글 폭에 고른 몫만 붙어 1600px 창에서 90px 안팎으로 잘렸다). 결과 칸이 옆에 설 때의 가장 좁은 폭은 이 표를 가로 넘김 없이 담는 폭이다. — `tests/test_qual_deadline_calculator.py::test_the_unit_table_gives_the_memo_room_and_fits_the_side_by_side_results_box` · 확신 중 · 파일 단위 규칙 UI-LAY-12
  - 손으로 봄 — 못 푼 기대 `calculator._RESULTS_MIN_PX`(코어 글을 풀지 못함)

### tests/test_required_shortening_tab.py

- [ ] 첫 공정의 표시명이 둘째 공정의 원본 이름과 같으면 고르는 칸이 같은 글자 둘 중 첫째로 돌아와 다른 공정이 세션·공용 프로필에 들어갔다(병합 전 리뷰). 「표시명 (원본)」 으로 가른다 — 판은 원본 값을 보내지만 보이는 글자도 갈라야 사람이 고른다. — `tests/test_required_shortening_tab.py::test_a_display_name_equal_to_another_process_still_saves_the_chosen_process` · 확신 중
  - 보임 「… (…)」 (틀) (소스 조각)
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[chosen]`
- [ ] 공정 Capa 상세에서 옮겨 온 공정은 카드 맨 위(테두리·배지)다. 공용 설정의 공정 선택 밖이면 그 까닭을 적고, 공정 필터(0019 세션 칸·공용 프로필)는 건드리지 않는다 — 강조를 꺼도 그대로다. — `tests/test_required_shortening_tab.py::test_a_highlight_from_the_detail_page_tops_the_cards_without_writing_the_shared_filter` · 확신 중
  - 보임 「data-highlight="공정 Capa 상세에서 연 공정"」
  - 보임 「공용 설정의 공정 선택 밖 — KPI·CSV 에 들지 않음」
  - 안 보임 화면 값 `equipment_shortening_highlight_v1`
  - 안 보임 「data-highlight」 — button
- [ ] 계획 값을 못 읽은 까닭은 길 수 있다 — 한 줄(`nowrap`)이면 상자 오른쪽 밖으로 나가므로 줄을 바꾼다. — `tests/test_required_shortening_tab.py::test_a_long_plan_error_wraps_inside_the_lob_panel` · 확신 중
  - 같음 「normal」
- [ ] Cut-off 가 하나도 없으면 다른 화면(가용설비 현황)에서 채울 입력이 빠진 멈춤이다 — 자리에는 「데이터 Error」 마크뿐이고(상자 · 글 없음) 글은 알림이며, 그 줄의 「그 화면으로」 가 고칠 화면을 연다. — `tests/test_required_shortening_tab.py::test_a_missing_cutoff_stops_with_the_mark_and_the_alarm_opens_the_equipment_status` · 확신 중
  - 안 보임 warning — warning
  - 안 보임 info — info
  - 같음 「필요 단축 일정을 계산하지 못했습니다 — 공정별 Cut-off 없음」 — short
  - 보임 「공정별 Cut-off 를 먼저 적어야」 — full
  - 같음 「공정 · 고를 수 없음」 차례
- [ ] (a missing scenario stops with a notice) — `tests/test_required_shortening_tab.py::test_a_missing_scenario_stops_with_a_notice` · 확신 중
  - 안 보임 warning — warning
  - 보임 「소요대수를 읽지 못해」 — full
  - 보임 「활성 시나리오가 없습니다」 — full
  - 안 보임 「다른 탭」 — full
  - 같음 「공정 · 고를 수 없음」 차례
- [ ] 조회기간이 시나리오 데이터 밖이면 다른 계산 화면처럼 데이터 범위를 알리고 멈춘다. — `tests/test_required_shortening_tab.py::test_a_period_outside_the_scenario_data_stops_with_the_data_range` · 확신 중
  - 안 보임 error — error
  - 앞이 같음 「선택 범위에 소요대수 산출 기준이 없습니다.」 — full
  - 보임 「(데이터 범위 …–…)」 (틀) — full
  - 안 보임 「같은 이름으로 함께 있는 공정」 — value · caption
  - 같음 「공정 · 고를 수 없음」 차례
- [ ] 조회기간이 데이터와 일부만 겹치면 지금처럼 겹친 달로 좁혀 계획을 세운다. — `tests/test_required_shortening_tab.py::test_a_period_partly_before_the_scenario_data_still_plans` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 저장된 달이 지금 고를 수 없는 달이면 코드 기본값(조회기간 전체)으로 연다. 프로필은 그대로다. — `tests/test_required_shortening_tab.py::test_a_profile_month_outside_the_options_falls_back_to_the_default` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 같은 공정을 차례만 바꿔 「적용」 하면(판이 연다 — 마운트 시험) 한 줄 칸의 첫 이름 · 판 지금 값 · 공용 설정 차례가 그 차례로 바뀐다. — `tests/test_required_shortening_tab.py::test_a_reordered_apply_moves_the_first_process_and_saves_the_order` · 확신 중
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[second, first]`
  - 같음 「… 외 1개」 (틀) — label
- [ ] 맞대지 못한 공정이 없어도 부른다(해소) — 표를 싣지 않는다. — `tests/test_required_shortening_tab.py::test_a_screen_with_every_process_matched_has_no_unmatched_alert` · 확신 중
  - 안 보임 「tables」 (소스 조각)
- [ ] Space 「필요 단축 일정에서 이 공정 보기」 가 적은 목표(세션 칸)를 값 칸이 그대로 보이고 — 다섯 밖이라도 받는 범위(50 ~ 300%) 안의 직접 넣은 값이면 그대로다(2026-11-11 사용자 고칠 것 Q2-26) — 받을 수 없는 값(범위 밖 · 숫자 아님)은 110% 로 되적는다. — `tests/test_required_shortening_tab.py::test_a_target_from_space_or_a_stale_session_value_is_shown_in_the_field` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 다섯 밖의 목표를 직접 넣으면(115%) 값 칸 · KPI · 공정 카드 · 고른 목표 CSV 가 그 목표다. 「목표 전체」 CSV 는 다섯 목표 그대로다. 다시 열면 라디오는 모두 꺼지고 숫자 칸이 지금 목표를 보인다 — 어느 쪽이 지금 값인지 한 꼴(2026-11-11 사용자 고칠 것 Q2-26). — `tests/test_required_shortening_tab.py::test_a_target_typed_outside_the_five_plans_that_value_and_keeps_the_five_downloads` · 확신 중
  - 보임 「과부족 (목표 115%)」
  - 앞이 같음 「required_shortening_units_115pct_」 — file_name
- [ ] 공정 표시명이 바뀐 직후 옛 판에서 온 「적용」 처럼 선택지에 없는 값이 섞이면 그 값만 버리고 고른 차례는 지킨다 — 사용자가 고르지 않은 값이 세션 · 공용 설정에 들지 않는다. 꼴이 맞지 않는 트리거는 아무것도 하지 않는다. — `tests/test_required_shortening_tab.py::test_an_apply_carrying_a_process_not_on_the_board_keeps_only_the_known_ones` · 확신 중
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[second, first]`
- [ ] 적용 구간이 카드 기간(공용 설정)과 겹치지 않아도 본문에 줄을 더하지 않는다 — 이 화면은 어느 쪽이든 가정을 걸지 않는다. — `tests/test_required_shortening_tab.py::test_an_assumption_outside_the_card_months_adds_no_line_either` · 확신 중
  - 안 보임 「적용된 달 없음」 — value · caption
- [ ] 판의 「선택 해제」 는 판 안의 고름만 비운다(서버에 가지 않는다 — 판 JS 마운트 시험). 비운 고름을 「적용」 하면 빈 목록 하나가 와 그 회차에 한 줄 칸이 「미선택 시 목표 미달 공정 전체」 로 돌아오고 공용 설정도 빈다. 공용 판 꼴의 비우기 트리거(`clear`)도 같이 받는다. — `tests/test_required_shortening_tab.py::test_an_emptied_board_applied_saves_no_process` · 확신 중
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[]`
  - 같음 「미선택 시 목표 미달 공정 전체」 — label
- [ ] (an unmatched highlight says there is no card) — `tests/test_required_shortening_tab.py::test_an_unmatched_highlight_says_there_is_no_card` · 확신 중
  - 보임 「맞댄 공정이 아니라 카드가 없습니다」
  - 안 보임 「DEMO-NOT-MATCHED」
- [ ] 이 칸에서 고르지 않음은 「목표 미달 공정 전체」 다 — 모두 켬은 맞댄 공정 전부라 카드가 목표를 채운 공정까지 선다(판이 둘을 같이 보지 않게 `wholeIsAll` 을 끈다). — `tests/test_required_shortening_tab.py::test_applying_every_process_is_not_the_same_as_none` · 확신 중
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `options`
- [ ] (at 100 percent there is no assumption line) — `tests/test_required_shortening_tab.py::test_at_100_percent_there_is_no_assumption_line` · 확신 중
  - 안 보임 「UPEH 가정 비교」 — label · toggle
- [ ] B/N 아래 공정 이름은 달 칸(84px) 안에서 말줄임으로 끝나고 전체 이름은 풍선이다 — `nowrap` 만 두면 칸을 넘어 옆 달 이름과 포개졌다(2026-10-26 E2E — 1440px 에서 이름 60개 가운데 41개). — `tests/test_required_shortening_tab.py::test_bn_process_names_end_inside_their_month_cell` · 확신 중
  - 같음 「nowrap」
  - 같음 「100%」
  - 같음 「hidden」 — overflow
  - 같음 「ellipsis」
- [ ] 카드 상세 링크의 숫자(공정 전부 — `shortening_watch.detail_numbers`)는 한 회차에 한 번만 내고, 계획 키 · 목표 · 기간이 같은 다음 회차는 세션에 든 한 벌을 쓴다. 목표를 바꾸면 같은 계획 키로 새로 낸다. 카드마다 링크는 그대로 선다. — `tests/test_required_shortening_tab.py::test_card_link_numbers_are_made_once_per_plan_key_target_and_period` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 바꾸면 그 자리에서 저장하고, 새 세션(다른 사용자)은 그 값으로 연다. 기간·공정은 따로 쓴다. — `tests/test_required_shortening_tab.py::test_changing_the_filter_saves_it_for_every_new_session` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 선택지·카드 제목·B/N 공정은 표시명이고, 세션·공용 프로필·CSV `공정` 은 원본이다. — `tests/test_required_shortening_tab.py::test_process_display_names_label_the_screen_but_values_stay_original` · 확신 중
  - 보임 「표시-첫공정」
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `[first]`
  - 같음 「표시-첫공정」 차례
  - 보임 「title="원본 공정명 …"」 (틀)
  - 보임 「<span class="shk-sub shk-bn-name" title="표시-첫공정">표시-첫공정</span>」
  - 안 보임 「표시-」 — data · captured_downloads · session_state
  - 같음 「표시-둘째공정」 차례
- [ ] 2026-11-20 사용자 결정(편집기 다시 로딩 줄이기 Q6) — 공정은 팝오버 안 고르기 판에서 여럿 고른 뒤 「적용」 한 번이다. 판을 누르는 동안은 서버가 돌지 않고(판은 브라우저 안 초안 — 시험할 회차가 없다), 「적용」 은 트리거 하나라 앱 전체 회차가 한 번이다: 콜백이 회차 앞에서 세션 칸 · 공용 프로필을 적어 그 회차의 한 줄 칸 · 카드 · 판 지금 값이 곧바로 고른 값이다. 판은 고른 차례를 지키고 모두 켬을 고르지 않음과 같이 보지 않으며, 비우기 단추는 판 안의 고름만 비우고 제 이름을 받는다. — `tests/test_required_shortening_tab.py::test_processes_are_picked_on_the_board_and_applied_once_in_one_app_run` · 확신 중
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `picked`
  - 같음 「… 외 1개」 (틀) — label
- [ ] 저장된 호기 마스터면 카드마다 「공정 Capa 상세에서 근거 보기」(단독 실행은 글자로 물러선다)가 서고, 설비 마스터 담당자가 호기 줄 풍선과 「호기별」 CSV 에 실린다. — `tests/test_required_shortening_tab.py::test_saved_fleet_cards_link_to_the_detail_page_and_carry_the_manager` · 확신 중
  - 보임 「담당자 샘플 담당자」
- [ ] 심은 세션 값과 위젯 기본값(`index=`·`default=`)을 함께 주면 Streamlit 이 경고한다(AGENTS 9장). — `tests/test_required_shortening_tab.py::test_seeding_the_filter_raises_no_widget_value_warning` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 보드 답 Q08 · Q11 (가) — Static 기준은 일정 미정 호기도 역산해 마감을 주거나(가용에 든다 — 반입일정은 보지 않는다) 남는 호기로 추가N 보다 먼저 단축 후보에 둔다. 그래서 「가용대수에 세지 않음 · 단축 후보에도 들지 않습니다」(`RS-03`)를 내지 않는다. 설비 마스터로 바꾸면 그 알림이 전과 같은 글로 서고, 기준이 범위에 들어 전환은 앞 줄을 「범위 바뀜」 으로 닫는다. — `tests/test_required_shortening_tab.py::test_static_basis_does_not_announce_the_undated_units_it_reverses` · 확신 중
  - 같음 화면 값 `equipment_shortening_basis_v1` = `Static`
  - 같음 「일정 미정 1대 (반입 미정 1) — 가용대수에 세지 않음 · 설비 마스터 일정 칸」 — short · button_group · sidebar
  - 보임 「날짜가 들어올 때까지 가용대수에 세지 않습니다. 단축 후보에도 들지 않습니다.」 — full · button_group · sidebar
- [ ] 보드 답 Q13 (가) — Static 가용대수가 없는 공정은 계산하지 않고 맞대지 못한 공정 알림 (`RS-02`) 표에 「Static 가용 없음」 으로 둔다. 화면은 멈추지 않는다. — `tests/test_required_shortening_tab.py::test_static_without_a_static_table_lists_every_process_as_static_missing` · 확신 중
  - 보임 「Static 가용 없음」 — alert
  - 보임 「계산할 달에 Static 가용대수가 있는 공정이 없습니다.」 — value · caption
- [ ] (switching the target level changes the result without errors) — `tests/test_required_shortening_tab.py::test_switching_the_target_level_changes_the_result_without_errors` · 확신 중
  - 보임 「과부족 (목표 130%)」
- [ ] 보드 답 Static-0 · Q01 · Q02 — 조건 카드 맨 위 「Static | 설비 마스터」 전환은 처음 Static 이다. 기준 값 글 · CSV 맨 앞 칸이 기준을 따르고, 바꾸면 앱 전체가 다시 돌아 그 기준의 계획이다. 호기 줄은 고르지 않은 기준의 일정을 흐린 ○ 로 함께 그리고, 그 이름(기준마다 다름)은 줄 풍선에 선다 — 줄 위 범례 글은 없다(뜻은 Guide). 기준은 본문 → 공정 카드 → 호기 줄로 건너가므로 두 기준 모두 화면에서 그 이름을 본다. — `tests/test_required_shortening_tab.py::test_the_card_opens_on_static_and_switching_to_the_master_redraws_the_plan` · 확신 중
  - 같음 「Static」 — value · button_group · sidebar
  - 보임 「Static 역산 가용(환산) · 오늘」
  - 같음 「현재 일정 기준」 — columns
  - 보임 「class="shk-other"」 (소스 조각)
  - 보임 「… 20」 (틀)
  - 같음 화면 값 `equipment_shortening_basis_v1` = `설비 마스터`
  - 보임 「설비 일정 기준 가용(환산) · 오늘」
  - 안 보임 「… 20」 (틀)
- [ ] (the card order follows the board order) — `tests/test_required_shortening_tab.py::test_the_card_order_follows_the_board_order` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 카드의 공정 칸은 고른 칩을 늘어놓지 않고 한 줄 「<처음 고른 공정> 외 n개」 다(2026-11-09 사용자 검수 g03-2). 하나면 그 이름, 고르지 않았으면 지금의 전체 글이고, 둘 이상이면 풍선이 전체 목록이다. 고르기 판은 그 팝오버 안이다. 첫 이름은 표시순서가 아니라 처음 고른 공정이다 — 판이 누른 차례로 쌓아 보내고(`pickOrder`) 적용한 값 · 판의 지금 값도 그 차례다. — `tests/test_required_shortening_tab.py::test_the_card_process_field_reads_the_first_pick_and_the_rest_on_one_line` · 확신 중
  - 같음 「미선택 시 목표 미달 공정 전체」 — label
  - 같음 「… 외 2개」 (틀) — label
  - 안 보임 「선택」 — label
  - 같음 화면 값 `equipment_shortening_process_filter_v1` = `picked`
  - 보임 「popover」 (소스 조각)
- [ ] 계산 페이지 공통 진입은 그 회차의 부하 예외 선언 판을 읽어 계산 키에 접는다 — 수요 키 (`scenario_cache_key`)와 HOME 과 같은 계획 키(`build_home_simulation_cache_key`)의 둘째 칸이 내용 토큰에 그 선언을 접은 계산 토큰이다(AGENTS 5장 44 · 45). — `tests/test_required_shortening_tab.py::test_the_page_folds_the_read_declaration_into_its_calculation_keys` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] CSV 세 벌 — 고른 목표의 호기별 단축 일정, 다섯 목표를 한 파일로, 공정·월(목표 칸 추가). — `tests/test_required_shortening_tab.py::test_the_page_offers_three_csvs_with_the_unit_schedule` · 확신 중
  - 같음 「호기별 단축 일정 CSV」 — label
  - 같음 「호기별 단축 일정 CSV · 목표 전체」 — label
  - 같음 「공정·월 CSV」 — label
  - 앞이 같음 「required_shortening_units_110pct_」 — file_name
- [ ] 머리에 소개 줄이 없고(정체성은 Guide 첫 단락 — 그림 메모 g03), KPI 아래·카드 위에 접힌 공정 진척 보드 상자(카드와 같은 공정·차례)와 그 안의 기한 임박, 이행 지연 안내가 선다. 샘플 fleet 에서는 상세 근거 링크를 숨긴다(상세는 저장본만 본다). — `tests/test_required_shortening_tab.py::test_the_page_states_its_identity_and_draws_the_progress_board` · 확신 중
  - 안 보임 「단축이 필요한 공정 전부의 진척 관리 한 페이지」
  - 같음 「공정 진척 보드」 차례 — label · status
  - 같음 화면 값 `equipment_shortening_board_box` = `False`
  - 안 보임 「공정마다 한 줄입니다」
  - 안 보임 「단축이 필요한 공정마다 한 줄입니다 — 줄을 고르면 그 공정 카드를 맨 위로 올려 강조합니다. 깊게 보려면 카드의 「공정 Capa 상세에서 근거 보기」 입니다.」
  - 안 보임 「기준선 대비」 — columns
  - 같음 「카드 차례」 selectbox `equipment_shortening_board_order_v1` — label · selectbox
  - 같음 「기한 임박(일)」 — label · number_input
  - 앞이 같음 「기한 임박 」 — label · status
  - 같음 「:material/history: 이행 지연 —」 — value · caption
  - 같음 「「진척 비교」 에서 기준선을 고르면 기준선의 목표 Qual 이 지났는데 설비 마스터 Qual실적이 비었거나 Qual상태가 완료가 아닌 호기를 모읍니다.」 — help · caption · value
  - 안 보임 「사이드바에서 공정 Capa 상세에서 근거 보기」
- [ ] Density·Wafer 는 HOME 과 **같은 키**로 부른다 — 과거 구간(Past Data)이 있으면 그 달까지다. — `tests/test_required_shortening_tab.py::test_the_plan_summary_uses_homes_key_with_past_data` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (the process filter narrows the cards) — `tests/test_required_shortening_tab.py::test_the_process_filter_narrows_the_cards` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 목표 확보율은 Space 「필요 단축」 보기와 같은 부품이다(2차 보드 Q2-26) — 패널 줄 「목표 확보율」 + 값 칸, 누르면 이 화면 팝업 호스트가 다섯 목표 라디오를 열고, 고르면 곧바로 닫히며(열림 칸 · 라디오 값을 지운다) 그 목표로 다시 그린다. 값은 세션 칸이다(공용 프로필에 쓰지 않는다). — `tests/test_required_shortening_tab.py::test_the_target_is_a_panel_value_field_that_opens_a_picker_like_space` · 확신 중
  - 보임 「목표 확보율」 — value · caption · sidebar
  - 같음 「90% · 100% · 110% · 120% · 130%」 차례 — options · radio
- [ ] 가정을 켜도 이 화면(보기·CSV 세 벌·기준선·진척 비교)은 공식 계획이다 — 가정이 켜졌음은 머리 변경 칩이 알리고 이 화면 본문에는 적지 않는다. 이 화면에 걸리지 않음은 조건 카드 UPEH 칸의 표지 「이 화면 미반영」 + 풍선과 % 칸 풍선 끝이 말한다(가정이 꺼지면 표지도 없다). 공식 대 가정 비교 보기(토글)는 없다. 입력은 조건 카드(사이드바) 끝 「이 세션만」 묶음이다(공정 Capa 상세와 같은 세션 칸). — `tests/test_required_shortening_tab.py::test_the_upeh_assumption_sits_in_the_condition_card_and_keeps_the_screen_official` · 확신 중
  - 수 caption = `1` — caption · sidebar · value
  - 안 보임 「UPEH 가정 비교」 — label · toggle
  - 안 보임 「UPEH 가정 비교」
  - 안 보임 「UPEH 가정」 — columns
  - 안 보임 「upeh」 (소스 조각) — file_name · captured_downloads · session_state

### tests/test_shortening_view_fragment.py

- [ ] 다른 세션이 저장한 기준선도 다음 본문 프래그먼트 회차가 앱 전체로 올려 카드 선택지에 세운다 — 카드 칸은 프래그먼트 밖이라 프래그먼트 회차만으로는 목록이 그대로였다. 목록이 같으면 프래그먼트 회차 그대로다. — `tests/test_shortening_view_fragment.py::test_a_baseline_another_session_saved_joins_the_card_on_the_next_view_run` · 확신 중
  - 같음 「비교 안 함」 차례 — options · selectbox
  - 같음 화면 값 `test_full_app_runs` = `full_runs`
  - 같음 화면 값 `test_full_app_runs` = `full_runs + 1`
  - 같음 「-」 — value · selectbox
- [ ] 어둡게 쓰는 세션의 프래그먼트 회차도 어두운 색이다 — 같은 목표의 앱 전체 회차와 바이트까지 같다. — `tests/test_shortening_view_fragment.py::test_a_dark_session_draws_the_view_run_in_dark_colors_like_the_full_run` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 목표를 고르거나 받을 수 있는 값을 넣은 상호작용은 두 칸의 콜백이 세션에 적고 닫으며 앱 전체를 돌린다 — 팝업 본문(라디오 · 칸)은 그 상호작용에 다시 그려지지 않는다(콜백 안 `st.rerun()`). 받을 수 없는 값은 콜백이 적지 않아 팝업 회차 하나가 칸 곁에 거부 글을 적고 팝업은 열린 채다. 라디오가 칸보다 먼저다 — 거부 글이 선 채 라디오를 고르면 라디오 값이 적힌다. — `tests/test_shortening_view_fragment.py::test_a_picked_or_typed_target_is_applied_by_the_callback_without_redrawing_the_picker` · 확신 중
  - 같음 화면 값 `test_full_app_runs` = `full_runs + 1`
  - 같음 「120%」 button `LEVEL_FIELD.field_key` — label · button
  - 같음 「115%」 button `LEVEL_FIELD.field_key` — label · button
  - 같음 화면 값 `test_full_app_runs` = `full_runs`
  - 같음 「130%」 button `LEVEL_FIELD.field_key` — label · button
- [ ] 목표 확보율 값 칸은 팝업을 호스트만 돌려 열고, 고른 목표로 앱 전체 회차 한 번이 그린다 — 그 숫자는 같은 목표의 본문 프래그먼트 회차와 바이트까지 같다(2차 보드 Q2-26). — `tests/test_shortening_view_fragment.py::test_choosing_the_target_opens_on_the_host_and_draws_the_view_run_numbers` · 확신 중
  - 같음 「」
  - 같음 화면 값 `test_full_app_runs` = `full_runs`
  - 같음 「…%」 (틀) button `LEVEL_FIELD.field_key` — label · button
- [ ] (deleting this sessions baseline reruns the whole app and a failed save does not) — `tests/test_shortening_view_fragment.py::test_deleting_this_sessions_baseline_reruns_the_whole_app_and_a_failed_save_does_not` · 확신 중
  - 같음 화면 값 `test_full_app_runs` = `full_runs`
  - 보임 「같은 이름」
  - 같음 화면 값 `test_full_app_runs` = `full_runs + 1`
  - 보임 「기준선을 지웠습니다」
  - 같음 「-」 — value · selectbox
  - 같음 「비교 안 함」 차례 — options · selectbox
- [ ] (the card filter is a full run and the next view run keeps it) — `tests/test_shortening_view_fragment.py::test_the_card_filter_is_a_full_run_and_the_next_view_run_keeps_it` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 카드 `진척 비교` 선택지는 「기준 · 저장일 · 이름」 이고 기준은 그 기준선의 현재 일정 기준이다 — 전환(이 시험은 설비 마스터)과 다른 Static 기준선도 「Static」 으로 선다(2026-11-24 사용자 요청 — 진척 비교는 그 기준의 지금 계획과 견주므로 고를 때부터 보인다). 기준 칸이 없는 옛 기준선(설비 0035 전에 저장 — NULL)은 「설비 마스터」 다. 보던 기준선이 지워진 회차의 `RS-06` 전문도 같은 라벨이다. — `tests/test_shortening_view_fragment.py::test_the_compare_box_names_each_baseline_with_its_schedule_basis` · 확신 중
  - 같음 「비교 안 함 · Static · 2026-11-24 · 11-24 기준선 · 설비 마스터 · 2026-11-15 · 11월 정기」 차례 — options · selectbox
  - 같음 「-」 — value · selectbox
  - 같음 「비교 안 함 · 설비 마스터 · 2026-11-15 · 11월 정기」 차례 — options · selectbox
  - 앞이 같음 「「진척 비교」 에서 보던 기준선 「Static · 2026-11-24 · 11-24 기준선」이 목록에서」 — full
- [ ] 공용 판정 기준(HOME Preference)은 프래그먼트 회차마다 다시 읽는다 — 칩 색이 따라 바뀐다. — `tests/test_shortening_view_fragment.py::test_the_view_reads_the_shared_thresholds_on_every_run` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_upeh_assumption_controls.py

- [ ] (the percent set on the detail page holds on the first shortening run) — `tests/test_upeh_assumption_controls.py::test_the_percent_set_on_the_detail_page_holds_on_the_first_shortening_run` · 확신 상
  - 손으로 봄(위 문장으로)

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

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
- [ ] 화면 — 칩을 고른 층에서 칩 밖 공정의 호기를 도면에서 누르면(뷰어 콜백이 남기는 표지) 그 회차에 칩이 풀려 흐린 배지가 없고, 칩 공정 호기를 누르면 칩이 남는다(개선 I70). — `tests/test_space_shortening_layer_page.py::test_a_dim_badge_press_on_the_page_clears_the_chip_and_the_dimming` · 확신 하
  - 안 보임 화면 값 `space_shortening_picked_now`
- [ ] T-P7 — 계산이 `ValueError` 로 멈추면 그 까닭을 붙인 한 줄(「필요 단축 일정을 계산하지 못했습니다 — …」)이고 Space 는 그대로다. 까닭은 예외 글이라 담은 이름의 물결표를 막는다(설비 검증 오류는 설비명 목록을 담는다). — `tests/test_space_shortening_layer_page.py::test_a_failing_plan_stops_with_the_calculation_line` · 확신 하
  - 보임 「필요 단축 일정을 계산하지 못했습니다 — 계산 실패 흉내 「NEW~01~C」」
  - 보임 dataframe — dataframe
- [ ] 칠할 것이 없는 빈 상태(`info`)는 회색 평문 한 줄이다 — 경고 상자 · 마크가 아니고 알림도 없다 (설계 규칙 UI-TXT-04). — `tests/test_space_shortening_layer_page.py::test_a_layer_with_nothing_to_paint_is_one_plain_line_not_a_box_or_a_mark` · 확신 하 · 규칙 UI-TXT-04
  - 같음 「조회기간에 월이 없습니다.」 차례 — value · caption
  - 안 보임 warning — warning
- [ ] (a missing scenario warns once and keeps space as it is) — `tests/test_space_shortening_layer_page.py::test_a_missing_scenario_warns_once_and_keeps_space_as_it_is` · 확신 하
  - 보임 「필요 단축을 칠하지 못했습니다」
  - 보임 「도면·배치 편집·다른 색 기준은 그대로」
  - 안 보임 「short」 (소스 조각)
  - 보임 dataframe — dataframe
  - 안 보임 「shortBadges」 (소스 조각)
  - 같음 「필요 단축은 오늘 기준 — 색 기준을 바꾸면 고른 날로 돌아갑니다」
- [ ] T-P7 — 조회기간에 소요대수가 없으면 필요 단축 일정과 같은 까닭 글로 멈춘다(경고 한 줄, Space 는 그대로). — `tests/test_space_shortening_layer_page.py::test_a_period_without_demand_stops_with_the_board_reason` · 확신 하
  - 보임 「필요 단축을 칠하지 못했습니다」
  - 보임 「소요대수 산출 기준이 없습니다」
  - 안 보임 「short」 (소스 조각)
- [ ] 칩을 고른 채 목표를 바꿔 그 공정이 「단축 없음」 이 되면 칩을 푼다 — 남으면 층 호기 전체가 흐려졌다(개선 I70 · E2E r1 #77). 목표를 바꿔도 단축이 남으면 칩은 그대로이고, 그 목표에서 일부러 고른 「단축 없음」 칩도 남긴다(목표를 다시 바꿀 때 푼다). — `tests/test_space_shortening_layer_page.py::test_a_process_chip_is_released_when_a_new_target_leaves_it_nothing_to_shorten` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] (a process chip outside this floor is cleared before the widget) — `tests/test_space_shortening_layer_page.py::test_a_process_chip_outside_this_floor_is_cleared_before_the_widget` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] R5·D12 — 켠 동안 계획을 못 읽은 회차는 고정 줄이 실려 뷰어가 모든 호기의 지연·보관 면을 끈다. 범례도 채우기 칸(그 밖·지연·보관)을 싣지 않고 테·덧표시만이다 — 도면에 없는 빨강·검정 견본을 세우지 않는다(리뷰: C1 1F 「지연 1대」). 공정구분이면 그 칸이 그대로 선다(대조). — `tests/test_space_shortening_layer_page.py::test_a_stopped_layer_legend_shows_no_fill_swatches_the_drawing_does_not_paint` · 확신 하
  - 같음 「필요 단축은 오늘 기준 — 색 기준을 바꾸면 고른 날로 돌아갑니다」
- [ ] Space 「필요 단축」 보기의 목표 팝업도 필요 단축 일정과 **같은 부품**이라 직접 입력 칸이 선다(2026-11-11 사용자 고칠 것 Q2-26 — 부품을 가르지 않아 넓게 입힘). 다섯 밖 값(175%)을 넣으면 곧바로 닫히며 그 목표로 도면 · 요약을 그리고(계획은 필요 단축 일정과 같은 키 · 같은 길로 그 값 하나를 더한다), 범위 밖은 칸 밑 거부 한 줄이다. 「도면에서 보기」 주소의 `target` 도 같은 범위로 받는다. — `tests/test_space_shortening_layer_page.py::test_a_target_typed_in_the_space_picker_paints_that_target_with_the_same_part` · 확신 하
  - 손으로 봄 — 못 푼 기대 `LEVEL_ENTRY_KEY`(코어 글을 풀지 못함)
  - 같음 화면 값 `space_shortening_level_v1` = `1.1`
  - 같음 화면 값 `space_shortening_level_v1` = `1.75`
  - 보임 「목표 175%」
  - 안 보임 error — error
  - 같음 「175%」 button `LEVEL_FIELD_KEY` — label · button
- [ ] T-P6(LY6) — 가정 설비 시나리오 세션에서도 Space 키 = 필요 단축 일정 키(두 화면이 같은 세션 시나리오를 따른다). 기준 캡션은 그 시나리오(「셋업 실무 · r1 · 가정」)이고 「다를 수 있습니다」 글은 없다. — `tests/test_space_shortening_layer_page.py::test_an_assumption_session_shares_the_shortening_key_and_names_its_scenario` · 확신 하
  - 보임 「설비 시나리오 「셋업 실무 · r2 · 가정」 기준」
  - 안 보임 「다를 수 있습니다」
- [ ] 층 사용 명세 8-2 — 비활성 층 상세에서도 보기는 배너 아래 그대로 선다(그 층에 남은 호기를 열어 보여 준다). 추가N 은 붙이지 않는다(새 호기를 들일 자리가 아니다). 처음 판은 그 층에서 보기를 쉬어 페이더·공정구분 색으로 돌아갔다. — `tests/test_space_shortening_layer_page.py::test_an_inactive_floor_detail_keeps_the_view_but_carries_no_virtual_units` · 확신 하
  - 보임 「추가」
  - 같음 「필요 단축은 오늘 기준 — 색 기준을 바꾸면 고른 날로 돌아갑니다」
  - 앞이 같음 「:material/block: **비활성 층** ·」
  - 안 보임 「비활성 층에는 필요 단축 보기를 싣지 않습니다」
  - 안 보임 「추가」
  - 앞이 같음 「**:material/event_upcoming: 이 층 ·」
- [ ] 명세 10-2 — 공용 조회 조건을 못 읽으면(저장소가 `duckdb.Error`) 멈추지 않고 두 화면 모두 코드 기본 달로 계속한다(`shortening_filter_profile_or_default` — Space 만 멈추면 두 화면의 달이 갈린다). — `tests/test_space_shortening_layer_page.py::test_an_unreadable_shared_profile_falls_back_to_the_code_months_on_both_screens` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 명세 4-4 — 배치 편집 토글 도움말이 편집 중에는 필요 단축 보기를 쉰다고 켜기 전에 말한다(FAB·층). — `tests/test_space_shortening_layer_page.py::test_both_layout_edit_toggles_say_the_shortening_view_rests_while_editing` · 확신 하
  - 보임 「편집하는 동안 그 보기를 쉬고」 — help · toggle
- [ ] T-P5 — 같은 설비 DB·같은 흉내로 필요 단축 일정 → Space(레이어 켬). 두 회차의 계획 키가 같고 계획 몸통은 한 번이다. 세션 기간 칸을 다르게 심으면 키가 갈린다(달이 키에 든다). — `tests/test_space_shortening_layer_page.py::test_both_screens_build_the_same_plan_key_for_the_official_session` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 현재 일정 기준(2026-11-20 보드 답 Q03 (나)) — 처음은 Static 이고 필요 단축 일정 · Space 「필요 단축」 보기가 같은 세션 칸 · 같은 계획 키(끝 칸 「Static」)를 쓴다. Space 카드에도 같은 전환이 서고, 거기서 설비 마스터로 바꾸면 키의 끝 칸만 바뀐다. Static 역산 상태 알림(`RS-07`)은 두 화면이 같은 범위 · 같은 지문이다. — `tests/test_space_shortening_layer_page.py::test_both_screens_share_the_static_basis_switch_and_its_plan_key` · 확신 하
  - 같음 「Static」 — keys
  - 같음 화면 값 `equipment_shortening_basis_v1` = `Static`
  - 같음 「Static」 — value · button_group · sidebar
- [ ] FAB 전체 배치 편집도 보기를 쉰다 — FAB 편집기에는 캡션이 없어 본문 조작 줄이 까닭 한 줄을 맡는다(층 상세 편집기 캡션과 겹치지 않게 FAB 편집에서만). — `tests/test_space_shortening_layer_page.py::test_fab_layout_editing_rests_the_layer_with_one_note` · 확신 하
  - 같음 「fab」 — scope
  - 다름 「view」 — mode
- [ ] (layout editing rests the layer and shows the default colours) — `tests/test_space_shortening_layer_page.py::test_layout_editing_rests_the_layer_and_shows_the_default_colours` · 확신 하 · 규칙 UI-INP-07, UI-PRF-03
  - 다름 「view」 — mode
  - 보임 「canvasEditable」 (소스 조각)
  - 안 보임 「shortBadges」 (소스 조각)
  - 안 보임 「asOfPinned」 (소스 조각)
  - 안 보임 「layer」 (소스 조각) — items
  - 같음 「필요 단축」 radio `space_color_basis` — value · radio · sidebar
  - 같음 화면 값 `space_shortening_level_v1` = `1.2`
- [ ] 칩을 고른 채 흐린 다른 공정 배지(호기)를 누르면 머리 줄은 칩 공정, 상세 카드는 다른 공정 호기를 말했다(개선 I70 · E2E r3 #126). 그 회차에 칩을 비운다 — 칩 공정 호기를 누르면 그대로다. — `tests/test_space_shortening_layer_page.py::test_picking_a_unit_outside_the_chip_process_releases_the_chip` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 구두점이 든 가정 설비 시나리오 이름은 기준 캡션에서 한 번만 막힌다 — 두 번 막으면 `\` 자체가 막혀 「가정\~R5\~X \(10\-12월\)」 처럼 역슬래시가 글자로 보였다(2026-10-26 E2E 5회차). — `tests/test_space_shortening_layer_page.py::test_the_basis_caption_blocks_the_assumption_name_only_once` · 확신 하
  - 보임 「설비 시나리오 「… · r1 · 가정」 기준」 (틀)
  - 안 보임 「\\」
- [ ] (the detail button queues the shortening page with highlight and target) — `tests/test_space_shortening_layer_page.py::test_the_detail_button_queues_the_shortening_page_with_highlight_and_target` · 확신 하
  - 보임 화면 값 `main`
  - 같음 「space」 — session_state
  - 같음 화면 값 `equipment_shortening_level_v1` = `1.2`
  - 안 보임 화면 값 `equipment_shortening_process_filter_v1`
  - 같음 「Space 도면에서 연 공정」 — session_state
- [ ] 비활성 층 호기는 도면에 그려지지 않는데 「도면 5」 에 들고 끝에 「비활성 층 4대」 가 따로 붙어 셈이 맞아 보이지 않았다(E2E r1). 합(모든 층)은 그대로 두고 괄호 안을 도면 · 비활성 층 · 자리 없음으로 나눈다. — `tests/test_space_shortening_layer_page.py::test_the_fab_summary_splits_units_on_inactive_floors_out_of_the_drawn_count` · 확신 하
  - 안 보임 「필터 밖」
- [ ] 층 목록 표 「최대 단축(일)」 은 단축 호기가 없는 층에서 비어 있다 — 리터럴 "None" 대신 빈칸 (`placeholder=""`, 자리 없는 호기 표와 같은 꼴). — `tests/test_space_shortening_layer_page.py::test_the_floor_list_leaves_the_max_days_blank_on_floors_without_units` · 확신 하
  - 같음 「」 — placeholder · dataframe · columns · value
- [ ] 칩을 고르면 머리 줄 수와 빈 글은 그 공정만 센다 — 같은 칸의 다른 칩·도면 배지가 이 층 단축 호기를 보이는데 「이 층에는 … 없습니다」 라고 하지 않게 고른 공정을 말한다(2026-10-26 E2E). — `tests/test_space_shortening_layer_page.py::test_the_floor_panel_names_the_chosen_process_when_it_has_nothing_to_shorten` · 확신 하
  - 보임 「**:material/event_upcoming: …**」 (틀) (소스 조각) — value · markdown
- [ ] 「이 층 공정」 칩(`st.pills` — 선택지 글은 마크다운으로 그려진다)은 공정소분류 이름의 물결표· 별표를 글자 그대로 싣는다. 「Die~Attach~2」 가 지움선, 「LG*테스트*」 가 기울임으로 그려졌다 — 같은 칸의 머리 줄은 바르게 보였다(2026-10-27 E2E). 고른 값은 공정 이름 원본 그대로다. — `tests/test_space_shortening_layer_page.py::test_the_floor_process_chips_show_process_names_literally` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 켠 동안 기준일은 오늘이다 — 층 보기 칸(공정 칩·추가N)은 오늘 그려지는 행으로 센다. 뷰어 roster (페이더 범위 합집합)로 세면 지난 12개월 안에 나간 호기의 공정이 그 층 칩·추가N 에 서지만 FAB 층 대수(오늘 배치 행)에는 없다(리뷰). — `tests/test_space_shortening_layer_page.py::test_the_floor_view_counts_only_units_drawn_today_like_the_fab_counts` · 확신 하
  - 안 보임 「Final Test」 — options · button_group
- [ ] (the link opens the floor the layer the target and the chip) — `tests/test_space_shortening_layer_page.py::test_the_link_opens_the_floor_the_layer_the_target_and_the_chip` · 확신 하
  - 같음 화면 값 `space_status_selected_building` = `building`
  - 같음 화면 값 `space_status_selected_floor` = `floor`
  - 같음 화면 값 `space_color_basis` = `필요 단축`
  - 같음 화면 값 `space_shortening_level_v1` = `1.2`
  - 같음 화면 값 `space_layout_edit_mode` = `False`
  - 안 보임 화면 값 `space_status_selected_floor`
- [ ] T-P2 — 끈 동안 payload 는 레이어 코드를 지나지 않는다. 필요 단축 전용 함수(표시 얹기·층 칸·FAB 대수·범례·조작 줄)를 부르면 실패하게 갈아 끼운 끈 회차가 그대로 돌고, 켰다 끈 뒤의 FAB·층 data 는 처음 끈 회차와 같다(팔레트 `short-*` 칸은 늘 같은 값이라 함께 같다). — `tests/test_space_shortening_layer_page.py::test_the_off_payload_carries_no_residue_of_a_layer_round` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] T-P1·T-P2 — 기본(공정구분)·투자Capa 회차는 시뮬레이션 쪽을 한 번도 부르지 않는다(모듈 속성 자리에서 센다). payload 에는 `layer`·`dim`·`shortBadges`·`asOfPinned`·`linkStats.short` 가 없고 팔레트만 `short-*` 칸이 더 든다. — `tests/test_space_shortening_layer_page.py::test_the_off_screen_never_touches_the_simulation_side_and_carries_no_layer_keys` · 확신 하
  - 안 보임 「short」 (소스 조각)
  - 안 보임 「shortBadges」 (소스 조각)
  - 안 보임 「asOfPinned」 (소스 조각)
  - 안 보임 「layer」 (소스 조각) — items
  - 안 보임 「dim」 (소스 조각) — items
- [ ] 카드 「도면에서 보기」 — 저장본 fleet 이면 카드마다 선다(단독 실행에서는 물러선 글), 샘플 fleet 이면 숨긴다(결정 D13 — 상세 링크와 같이). — `tests/test_space_shortening_layer_page.py::test_the_shortening_cards_offer_the_drawing_link_only_for_saved_equipment` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 보기 상태의 목표 확보율 고르기는 사이드바 조회 조건 패널의 한 줄이다(2026-11-08 그림 메모 g05 — 「뷰어 상태에서 목표 확보율 선택 버튼 사이드바 조회조건 박스로 이동」). 줄 꼴은 패널의 다른 줄과 같은 이름 줄 + 값 칸이고 값 칸을 누르면 고르는 팝업이 열린다(검수 보드 p-target-form). 고르면 곧바로 닫히며 그 목표로 그린다. 「단축 없는 호기 흐리게」 와 기준 달 한 줄은 사이드바 `Space 조건` 카드의 「색 기준」 밑이고 도면 위 본문에는 글 줄이 없다(2026-11-09 사용자 검수 g05 — 「단축없는호기 흐리게, 날짜, 맞대지 못한 공정 등 3줄도 다른 위치로」). 끈 회차에는 줄 · 칸이 서지 않는다(그 회차는 목표를 읽지 않는다). 배치 편집으로 쉬는 회차는 `_rest_level` 시험이 본다. — `tests/test_space_shortening_layer_page.py::test_the_target_level_sits_in_the_sidebar_panel_row_and_the_dim_box_in_the_space_card` · 확신 하
  - 수 button = `1` — button · sidebar
  - 끝이 같음 「…space_target」 (틀) — sidebar
  - 보임 「목표 확보율」 — value · caption · sidebar
  - 수 caption = `1` — caption · sidebar · help
  - 앞이 같음 「:material/grid_view: 」 (소스 조각) — value · caption · sidebar · help
  - 안 보임 「필요 단축 일정과 같은 계산」 — value · caption · help · main
  - 안 보임 「맞대지 못한 공정」 — value · caption · help · main
  - 같음 「90% · 100% · 110% · 120% · 130%」 차례 — options · radio
  - 같음 화면 값 `space_shortening_level_v1` = `1.3`
  - 같음 「130%」 button `LEVEL_FIELD_KEY` — label · button
- [ ] (turning the layer on paints buckets pins today and keeps the epoch) — `tests/test_space_shortening_layer_page.py::test_turning_the_layer_on_paints_buckets_pins_today_and_keeps_the_epoch` · 확신 하 · 규칙 UI-CON-02
  - 같음 「필요 단축」 radio `space_color_basis` — value · radio · sidebar
  - 같음 화면 값 `space_status_as_of` = `other_day`
  - 안 보임 「필요 단축 일정과 같은 계산」
  - 보임 「오늘 …」 (틀)
  - 보임 「필요 단축 · 설비 합성 샘플 기준 · 」
  - 같음 「필요 단축은 오늘 기준 — 색 기준을 바꾸면 고른 날로 돌아갑니다」
  - 같음 「」 — fill · items · layer
  - 안 보임 「asOfPinned」 (소스 조각)
  - 안 보임 「shortBadges」 (소스 조각)
- [ ] 공정 필터 밖 단축 대수는 도면 위 표지 줄이 아니라 도면 아래 FAB 요약 줄 끝 값이고 뜻은 그 풍선이다(2026-11-09 사용자 검수 g05 — 페이지 상단 문구 최소화, 설계 규칙 UI-TXT-04). — `tests/test_space_shortening_layer_page.py::test_units_outside_the_process_filter_ride_on_the_fab_summary_line` · 확신 하 · 규칙 UI-TXT-04
  - 끝이 같음 「 · 필터 밖 3대」 — value
  - 보임 「도면 · 요약에 세지 않은」 — help
- [ ] T-P5 덧붙임 — 공용 조회 조건(0019)의 달을 바꾸고 세션 기간 칸이 없으면 두 화면 모두 그 프로필 달로 계산한다(같은 심기 규칙 — Space 는 읽기만 한다). — `tests/test_space_shortening_layer_page.py::test_without_session_months_both_screens_read_the_shared_profile_months` · 확신 하
  - 같음 화면 값 `equipment_shortening_start_month_v1` = `months[2]`
  - 안 보임 화면 값 `equipment_shortening_start_month_v1`

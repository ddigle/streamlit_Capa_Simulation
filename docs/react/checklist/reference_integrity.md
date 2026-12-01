# 화면별 점검표 — Dynamic Capa (`reference_integrity`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/reference_integrity.py` · 주소 `dynamic_capa` · 구현중
- 항목 42(확신 상 7 · 중 21 · 하 14) · 화면에서 찾을 것이 있는 항목 24 · 손으로 볼 항목 13 · 찾을 것 78(화면 글 · 요소 68)
- 기계용: [`reference_integrity.json`](reference_integrity.json)

## UI-CON-03 · 같은 역할은 같은 꼴

> 판단: 이 상자는 옆 상자와 모양 · 차례가 같은가? 다르면 그 까닭이 선언에 있나 — 한 화면의 공간 때문이라면 다르게 두지 않는다.

- [ ] 숨긴 화면을 주소 · 탭 · 알림으로 열면 본문 대신 Admin Area 와 같은 멈춤이다(「개발자만 여는 화면입니다」 + 「HOME 으로」 — UI-CON-03). 화면 파일이 돌지 않아 「샘플 데이터」 스위치가 없고, 사이드바 조회 조건 구역(재공은 시나리오를 읽는 선언이다)도 머리 띠 「합성 샘플」 표지도 서지 않는다 — 스위치를 켠 세션이어도. 같은 주소의 개발자는 본문 · 패널 · 표지가 그대로 선다. — `tests/test_grade_ui_core.py::test_an_unfinished_screen_opened_by_address_stops_like_the_admin_area` · 확신 상 · 규칙 UI-CON-03
  - 손으로 봄(위 문장으로)

## UI-LAY-02 · 조건은 사이드바 조회 조건 패널 하나

> 판단: 이 조건을 바꾸면 이 화면 결과가 바뀌나? 아니면 줄을 세우지 않는다. 공정이면 이 화면은 보내나 · 받나 · 따라가나(다섯 규칙 가운데 어디)? 공용 값을 이 두 모듈 밖에서 만지지 않나?

- [ ] 공정 상세의 조회 조건(조회일 · 공정 · 제품 · Stack · WF 속성)은 사이드바 「Dynamic Capa 조건」 카드이고 그 탭이 열린 회차에만 선다(2026-11-09 보드 T8, 설계 규칙 UI-LAY-02). 본문에는 고르는 칸이 없다. — `tests/test_reference_integrity_page.py::test_the_detail_conditions_stand_in_the_sidebar_card_while_the_tab_is_open` · 확신 중 · 규칙 UI-LAY-02
  - 안 보임 selectbox — selectbox
  - 같음 「공정 · 제품 · Stack · WF 속성」 차례 — label · selectbox
  - 안 보임 selectbox — selectbox · main
  - 안 보임 「조회 조건」 — value · markdown · main

## UI-LAY-05 · 머리 띠 · 툴바는 앱 전체의 것만

> 판단: 이 단추는 모든 화면에서 같은 뜻인가? 아니면 화면 안으로.

- [ ] 운영 서버(통합인증 켜짐)의 새 세션은 「샘플 데이터」 가 꺼진 채 선다 — 개발자가 처음 연 구현 중 화면의 사이드바 패널 줄은 끔이고 본문은 「… 연결 대기」 점선 자리다. 스위치를 그리기 전에 처음 값을 읽는 머리 띠 「합성 샘플」 표지와 탭 「구현중」 풍선 꼬리도 그 첫 회차부터 서지 않는다(UI-LAY-05). 설비 마스터가 빈 가용설비 현황의 본문 스위치도 실무자에게 끔이고 「조회할 호기 없음」 이 선다. 처음 값은 내장 시드 막이와 같은 판정이다(UI-LAY-10 — 빈 자리를 먼저 세움). — `tests/test_sample_switch_default.py::test_the_operational_server_starts_with_the_sample_off` · 확신 상 · 규칙 UI-LAY-05, UI-LAY-10
  - 보임 「dynamic_capa_sample_data」 — toggle · sidebar
  - 같음 화면 값 `dynamic_capa_sample_data` = `False`

## UI-LAY-10 · 빈 자리도 먼저 세운다

> 판단: 이 칸이 비어 있을 때 무엇이 들어올 자리인지 보이나?

- [ ] 샘플을 끄면 자리는 점선 상자에 연결 대기 표지 한 줄뿐이다 — 들어올 값과 연결되면 하는 일은 「표준 대비 실적 Capa」 제목 풍선이다(설계 규칙 UI-LAY-10 · UI-TXT-01 · UI-TXT-02). — `tests/test_reference_integrity_page.py::test_the_pending_screen_says_what_it_will_do_in_the_title_tooltip` · 확신 중 · 규칙 UI-LAY-10, UI-TXT-01, UI-TXT-02
  - 같음 「#### :material/pending: 표준 대비 실적 Capa」 — value · markdown
  - 보임 「이 자리에 들어옵니다」 — help · markdown · value
  - 보임 「- 같은 분류의 **생산실적 수량**」 — help · markdown · value
  - 보임 「<strong>실적 DB 연결 대기</strong>」 — body · html
  - 보임 「dashed」 (소스 조각) — body · html
  - 안 보임 「생산실적 수량」 — value · markdown
- [ ] 운영 서버(통합인증 켜짐)의 새 세션은 「샘플 데이터」 가 꺼진 채 선다 — 개발자가 처음 연 구현 중 화면의 사이드바 패널 줄은 끔이고 본문은 「… 연결 대기」 점선 자리다. 스위치를 그리기 전에 처음 값을 읽는 머리 띠 「합성 샘플」 표지와 탭 「구현중」 풍선 꼬리도 그 첫 회차부터 서지 않는다(UI-LAY-05). 설비 마스터가 빈 가용설비 현황의 본문 스위치도 실무자에게 끔이고 「조회할 호기 없음」 이 선다. 처음 값은 내장 시드 막이와 같은 판정이다(UI-LAY-10 — 빈 자리를 먼저 세움). — `tests/test_sample_switch_default.py::test_the_operational_server_starts_with_the_sample_off` · 확신 상 · 규칙 UI-LAY-05, UI-LAY-10
  - 보임 「dynamic_capa_sample_data」 — toggle · sidebar
  - 같음 화면 값 `dynamic_capa_sample_data` = `False`

## UI-STA-03 · 건 조건은 옮겨 다녀도 남는다

> 판단: 다른 화면에 다녀오면 내가 건 조건이 그대로인가?

- [ ] 운영 서버에서도 한 번 켜면 그 세션 동안 켜짐이다 — 재공 현황에서 켠 값이 Dynamic Capa 의 패널 줄과 가용설비 현황의 본문 스위치로 넘어가고, 다시 끈 값도 넘어간다(같은 공유 키 — UI-STA-03). 처음 값은 아직 스위치를 그리지 않은 세션에만 걸린다. — `tests/test_sample_switch_default.py::test_a_turned_switch_keeps_its_value_across_screens_on_the_operational_server` · 확신 상 · 규칙 UI-STA-03
  - 손으로 봄(위 문장으로)

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 산식 가이드는 위젯 없는 정적 설명이라 닫혀 있으면 그리지 않는다. 열면 그 회차에 선다. — `tests/test_reference_integrity_page.py::test_closed_formula_guide_is_not_drawn_until_its_tab_opens` · 확신 중 · 규칙 UI-TXT-01
  - 안 보임 「Capa 단계」 — value · markdown
  - 보임 「Capa 단계」 — value · markdown
  - 보임 「Gap 해석」 — value · markdown
  - 안 보임 「실제 DB 연결 시 적용」 — value · markdown
- [ ] 손실 카드는 손실 이름과 「열기」 뿐이다. 그 손실이 워터폴의 어느 두 단계 사이인지 · 칸이 없는 둘이 어디 있는지는 늘 같은 뜻이라 카드 밑 회색 부제가 아니라 Guide 「손실을 파고드는 화면」 표가 말한다(설계 규칙 UI-TXT-01 · 02 — 규칙집 6-39). — `tests/test_reference_integrity_page.py::test_the_loss_route_cards_carry_no_subtitle_and_the_guide_tells_the_waterfall_spot` · 확신 중 · 규칙 UI-TXT-01
  - 보임 「**…**」 (틀) — value · caption · markdown · tabs · label
  - 보임 「아래 표의 워터폴은 `…` 탭의 「…」 그림입니다」 (틀)
- [ ] 샘플을 끄면 자리는 점선 상자에 연결 대기 표지 한 줄뿐이다 — 들어올 값과 연결되면 하는 일은 「표준 대비 실적 Capa」 제목 풍선이다(설계 규칙 UI-LAY-10 · UI-TXT-01 · UI-TXT-02). — `tests/test_reference_integrity_page.py::test_the_pending_screen_says_what_it_will_do_in_the_title_tooltip` · 확신 중 · 규칙 UI-LAY-10, UI-TXT-01, UI-TXT-02
  - 같음 「#### :material/pending: 표준 대비 실적 Capa」 — value · markdown
  - 보임 「이 자리에 들어옵니다」 — help · markdown · value
  - 보임 「- 같은 분류의 **생산실적 수량**」 — help · markdown · value
  - 보임 「<strong>실적 DB 연결 대기</strong>」 — body · html
  - 보임 「dashed」 (소스 조각) — body · html
  - 안 보임 「생산실적 수량」 — value · markdown
- [ ] 요약 탭의 판정 기준 · 그림 읽는 법 · 손실 차례는 늘 서는 캡션이 아니라 칸 · 구획 제목의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-02 · UI-TXT-03). 결론(실현률이 가장 낮은 공정)도 칸 위 캡션이 아니라 「개선 필요」 칸 풍선이고 건수는 칸 값이다(UI-TXT-04 · UI-TXT-07 — 본문 상단 문구 최소화, 2026-11-09 보드 T8). 맨 위 「실행 관리」 되돌아가기 링크는 없다 — 화면 탭 줄 · 사이드바가 같은 길이다(같은 날 보드 T4). — `tests/test_reference_integrity_page.py::test_the_summary_keeps_its_explanations_in_tooltips` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02, UI-TXT-03, UI-TXT-04, UI-TXT-07
  - 보임 「90% 이상 정상」 — value · help · markdown · tabs · label
  - 보임 「제품 Mix」 — value · help · markdown · tabs · label
  - 보임 「효율 손실 · UPEH 손실 · 재공부족 미활용은 워터폴에서」 — value · help · markdown · tabs · label
  - 보임 「수율 손실은 워터폴에 칸이 따로 없어 기타 Gap 에」 — value · help · markdown · tabs · label
  - 보임 「설비 가용은 손실 이전의 전제」 — value · help · markdown · tabs · label
  - 보임 「80% 미만」 — help · metric · label
  - 보임 「가장 낮은 공정 — **…** · Capa 실현률 」 (틀) — help · metric · label
  - 안 보임 「가장 낮습니다」 — value · caption · tabs · label
  - 안 보임 「실행 관리」 — value · caption · main
  - 안 보임 「A/Item」 — value · caption · main

## UI-TXT-02 · 걷은 말의 갈 곳은 넷

> 판단: 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나?

- [ ] 샘플을 끄면 자리는 점선 상자에 연결 대기 표지 한 줄뿐이다 — 들어올 값과 연결되면 하는 일은 「표준 대비 실적 Capa」 제목 풍선이다(설계 규칙 UI-LAY-10 · UI-TXT-01 · UI-TXT-02). — `tests/test_reference_integrity_page.py::test_the_pending_screen_says_what_it_will_do_in_the_title_tooltip` · 확신 중 · 규칙 UI-LAY-10, UI-TXT-01, UI-TXT-02
  - 같음 「#### :material/pending: 표준 대비 실적 Capa」 — value · markdown
  - 보임 「이 자리에 들어옵니다」 — help · markdown · value
  - 보임 「- 같은 분류의 **생산실적 수량**」 — help · markdown · value
  - 보임 「<strong>실적 DB 연결 대기</strong>」 — body · html
  - 보임 「dashed」 (소스 조각) — body · html
  - 안 보임 「생산실적 수량」 — value · markdown
- [ ] 요약 탭의 판정 기준 · 그림 읽는 법 · 손실 차례는 늘 서는 캡션이 아니라 칸 · 구획 제목의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-02 · UI-TXT-03). 결론(실현률이 가장 낮은 공정)도 칸 위 캡션이 아니라 「개선 필요」 칸 풍선이고 건수는 칸 값이다(UI-TXT-04 · UI-TXT-07 — 본문 상단 문구 최소화, 2026-11-09 보드 T8). 맨 위 「실행 관리」 되돌아가기 링크는 없다 — 화면 탭 줄 · 사이드바가 같은 길이다(같은 날 보드 T4). — `tests/test_reference_integrity_page.py::test_the_summary_keeps_its_explanations_in_tooltips` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02, UI-TXT-03, UI-TXT-04, UI-TXT-07
  - 보임 「90% 이상 정상」 — value · help · markdown · tabs · label
  - 보임 「제품 Mix」 — value · help · markdown · tabs · label
  - 보임 「효율 손실 · UPEH 손실 · 재공부족 미활용은 워터폴에서」 — value · help · markdown · tabs · label
  - 보임 「수율 손실은 워터폴에 칸이 따로 없어 기타 Gap 에」 — value · help · markdown · tabs · label
  - 보임 「설비 가용은 손실 이전의 전제」 — value · help · markdown · tabs · label
  - 보임 「80% 미만」 — help · metric · label
  - 보임 「가장 낮은 공정 — **…** · Capa 실현률 」 (틀) — help · metric · label
  - 안 보임 「가장 낮습니다」 — value · caption · tabs · label
  - 안 보임 「실행 관리」 — value · caption · main
  - 안 보임 「A/Item」 — value · caption · main

## UI-TXT-03 · 값 요약 · 길 안내 문장을 머리에 달지 않는다 — 바로 가기도 두지 않는다

> 판단: 이 글은 값을 보이나, 길을 말하나? 길이면 지우고 바로 가기도 세우지 않는다 — 고치는 곳은 Guide · 풍선이 말한다.

- [ ] 요약 탭의 판정 기준 · 그림 읽는 법 · 손실 차례는 늘 서는 캡션이 아니라 칸 · 구획 제목의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-02 · UI-TXT-03). 결론(실현률이 가장 낮은 공정)도 칸 위 캡션이 아니라 「개선 필요」 칸 풍선이고 건수는 칸 값이다(UI-TXT-04 · UI-TXT-07 — 본문 상단 문구 최소화, 2026-11-09 보드 T8). 맨 위 「실행 관리」 되돌아가기 링크는 없다 — 화면 탭 줄 · 사이드바가 같은 길이다(같은 날 보드 T4). — `tests/test_reference_integrity_page.py::test_the_summary_keeps_its_explanations_in_tooltips` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02, UI-TXT-03, UI-TXT-04, UI-TXT-07
  - 보임 「90% 이상 정상」 — value · help · markdown · tabs · label
  - 보임 「제품 Mix」 — value · help · markdown · tabs · label
  - 보임 「효율 손실 · UPEH 손실 · 재공부족 미활용은 워터폴에서」 — value · help · markdown · tabs · label
  - 보임 「수율 손실은 워터폴에 칸이 따로 없어 기타 Gap 에」 — value · help · markdown · tabs · label
  - 보임 「설비 가용은 손실 이전의 전제」 — value · help · markdown · tabs · label
  - 보임 「80% 미만」 — help · metric · label
  - 보임 「가장 낮은 공정 — **…** · Capa 실현률 」 (틀) — help · metric · label
  - 안 보임 「가장 낮습니다」 — value · caption · tabs · label
  - 안 보임 「실행 관리」 — value · caption · main
  - 안 보임 「A/Item」 — value · caption · main

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 요약 탭의 판정 기준 · 그림 읽는 법 · 손실 차례는 늘 서는 캡션이 아니라 칸 · 구획 제목의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-02 · UI-TXT-03). 결론(실현률이 가장 낮은 공정)도 칸 위 캡션이 아니라 「개선 필요」 칸 풍선이고 건수는 칸 값이다(UI-TXT-04 · UI-TXT-07 — 본문 상단 문구 최소화, 2026-11-09 보드 T8). 맨 위 「실행 관리」 되돌아가기 링크는 없다 — 화면 탭 줄 · 사이드바가 같은 길이다(같은 날 보드 T4). — `tests/test_reference_integrity_page.py::test_the_summary_keeps_its_explanations_in_tooltips` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02, UI-TXT-03, UI-TXT-04, UI-TXT-07
  - 보임 「90% 이상 정상」 — value · help · markdown · tabs · label
  - 보임 「제품 Mix」 — value · help · markdown · tabs · label
  - 보임 「효율 손실 · UPEH 손실 · 재공부족 미활용은 워터폴에서」 — value · help · markdown · tabs · label
  - 보임 「수율 손실은 워터폴에 칸이 따로 없어 기타 Gap 에」 — value · help · markdown · tabs · label
  - 보임 「설비 가용은 손실 이전의 전제」 — value · help · markdown · tabs · label
  - 보임 「80% 미만」 — help · metric · label
  - 보임 「가장 낮은 공정 — **…** · Capa 실현률 」 (틀) — help · metric · label
  - 안 보임 「가장 낮습니다」 — value · caption · tabs · label
  - 안 보임 「실행 관리」 — value · caption · main
  - 안 보임 「A/Item」 — value · caption · main

## UI-TXT-07 · 같은 정보를 거듭 그리지 않는다

> 판단: 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나?

- [ ] 요약 탭의 판정 기준 · 그림 읽는 법 · 손실 차례는 늘 서는 캡션이 아니라 칸 · 구획 제목의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-02 · UI-TXT-03). 결론(실현률이 가장 낮은 공정)도 칸 위 캡션이 아니라 「개선 필요」 칸 풍선이고 건수는 칸 값이다(UI-TXT-04 · UI-TXT-07 — 본문 상단 문구 최소화, 2026-11-09 보드 T8). 맨 위 「실행 관리」 되돌아가기 링크는 없다 — 화면 탭 줄 · 사이드바가 같은 길이다(같은 날 보드 T4). — `tests/test_reference_integrity_page.py::test_the_summary_keeps_its_explanations_in_tooltips` · 확신 중 · 규칙 UI-TXT-01, UI-TXT-02, UI-TXT-03, UI-TXT-04, UI-TXT-07
  - 보임 「90% 이상 정상」 — value · help · markdown · tabs · label
  - 보임 「제품 Mix」 — value · help · markdown · tabs · label
  - 보임 「효율 손실 · UPEH 손실 · 재공부족 미활용은 워터폴에서」 — value · help · markdown · tabs · label
  - 보임 「수율 손실은 워터폴에 칸이 따로 없어 기타 Gap 에」 — value · help · markdown · tabs · label
  - 보임 「설비 가용은 손실 이전의 전제」 — value · help · markdown · tabs · label
  - 보임 「80% 미만」 — help · metric · label
  - 보임 「가장 낮은 공정 — **…** · Capa 실현률 」 (틀) — help · metric · label
  - 안 보임 「가장 낮습니다」 — value · caption · tabs · label
  - 안 보임 「실행 관리」 — value · caption · main
  - 안 보임 「A/Item」 — value · caption · main

## 규칙 id 없음 — 시험 파일별

### tests/test_alert_center.py

- [ ] 합성 샘플 표지(2026-11-09 보드 T8) — 원천 미연결 화면(`pending_source`)이고 「샘플 데이터」 가 켜졌을 때만. 스위치는 처음 연 세션에 켜짐이다. — `tests/test_alert_center.py::test_the_sample_mark_stands_only_on_pending_source_screens_with_samples_on` · 확신 상 · 파일 단위 규칙 UI-LAY-02, UI-LAY-04, UI-LAY-13
  - 같음 화면 값 `sample` = `expected`
  - 같음 화면 값 `sample` = `False`

### tests/test_app_navigation.py

- [ ] 공통 줄 없이 카드를 세우는 구현 중 화면은 `has_condition_cards` 를 선언하지 않는다 — 제목은 「샘플 데이터」 줄이 미룬 패널을 열 때 함께 선다. 그 줄이 카드보다 먼저라는 차례에 기대므로 카드가 실제로 서는 탭에서 앱 전체 차례 「제목 → 패널 → 카드」 를 본다(제목은 하나). — `tests/test_app_navigation.py::test_a_deferred_panel_screen_stands_heading_panel_then_its_card` · 확신 상 · 파일 단위 규칙 UI-DAT-11, UI-LAY-01, UI-LAY-02, UI-STA-03
  - 손으로 봄(위 문장으로)

### tests/test_dynamic_capacity_demo_memo.py

- [ ] 기억한 표는 사본으로 나간다 — 받은 쪽이 제자리에서 고쳐도 다음 회차의 데모·요약은 그대로다. — `tests/test_dynamic_capacity_demo_memo.py::test_a_caller_that_edits_the_frames_leaves_the_memo_intact` · 확신 중
  - 다름 「
from pathlib import Path

import capa_simulation
import capa_simulation.components.process_labels as process_labels_module

original_get_process_labels = process_labels_module.get_process_labels
process_labels_module.get_process_labels = lambda: process_labels_module.ProcessLabels()
try:
    page = Path(capa_simulation.__file__).resolve().parents[2] / "app_pages"
    source = page / "reference_integrity.py"
    exec(compile(source.read_text(encoding="utf-8"), str(source), "exec"))
finally:
    process_labels_module.get_process_labels = original_get_process_labels
」 (소스 조각)
- [ ] (a new session builds its own demo) — `tests/test_dynamic_capacity_demo_memo.py::test_a_new_session_builds_its_own_demo` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] (the demo is built once per session and keeps its values) — `tests/test_dynamic_capacity_demo_memo.py::test_the_demo_is_built_once_per_session_and_keeps_its_values` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 상세 집계는 기억하지 않는다 — 공정을 바꾸면 그 회차에 지표가 바뀐다. — `tests/test_dynamic_capacity_demo_memo.py::test_the_detail_tab_still_follows_its_filters` · 확신 중
  - 손으로 봄(위 문장으로)

### tests/test_module_runtime.py

- [ ] (the core dynamic box is untouched by modules) — `tests/test_module_runtime.py::test_the_core_dynamic_box_is_untouched_by_modules` · 확신 상 · 파일 단위 규칙 UI-CON-04
  - 같음 화면 값 `dynamic_capa_box` = `True`

### tests/test_reference_integrity_page.py

- [ ] 공정을 바꿔 고른 값이 선택지 밖이 되면 「전체」 로 돌아오고 **브라우저 글자도** 「전체」 다. — `tests/test_reference_integrity_page.py::test_detail_choice_missing_from_the_new_process_shows_all_in_the_browser` · 확신 중
  - 같음 「전체」
- [ ] 새 공정에도 있는 제품은 그대로 남는다 — 선택지 밖일 때만 「전체」 로 돌린다. — `tests/test_reference_integrity_page.py::test_detail_product_kept_by_the_new_process_stays_selected` · 확신 중
  - 같음 화면 값 `dynamic_capacity_product_filter` = `choice.shared_product`
- [ ] (priority table and process selector show the display name) — `tests/test_reference_integrity_page.py::test_priority_table_and_process_selector_show_the_display_name` · 확신 중
  - 보임 「표시공정」
  - 보임 「표시공정」 — options · selectbox
- [ ] (priority table stays original without a rename profile) — `tests/test_reference_integrity_page.py::test_priority_table_stays_original_without_a_rename_profile` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 표기만 표시명이다. 선택값이 표시명이면 아래 `eq` 가 원본 컬럼과 맞지 않는다. — `tests/test_reference_integrity_page.py::test_selecting_a_renamed_process_keeps_the_original_value` · 확신 중
  - 같음 화면 값 `dynamic_capacity_process_filter` = `renamed_source`
  - 보임 「표시공정 공정의 표준 Capa부터」 — help · markdown
- [ ] 공정 상세 「효율 실적 / 기준」 의 증감과 산식 가이드 「Gap 해석」 은 「%」 다 — 「[퍼센트 포인트 기호]」 를 쓰지 않는다(2026-11-01 사용자 결정 「[퍼센트 포인트 기호]표기하지말고 %로만」). 효율 Gap 은 그대로 `실적 − 표준` 이다. — `tests/test_reference_integrity_page.py::test_the_efficiency_gap_reads_percent_not_percent_point` · 확신 중
  - 끝이 같음 「%」 — metric · label
  - 안 보임 「[퍼센트 포인트 기호]」 — metric · label
  - 보임 「`실적 효율 − 표준 효율`」 — value · markdown
  - 안 보임 「[퍼센트 포인트 기호]」 — value · markdown
- [ ] 머리에는 배지 줄(「인터랙티브 프로토타입 · 실적 DB 미연결」)이 없다 — 구현 중 표지는 화면 탭 이름 곁, 합성 샘플 표지는 머리 띠다(2026-11-09 보드 T8). 「샘플 데이터」 는 사이드바 줄이다. — `tests/test_reference_integrity_page.py::test_the_head_has_no_badge_line_on_either_side_of_the_switch` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 손실 카드 다섯은 좁으면 다음 줄로 내려가는 가로 줄이다 — 다섯 칸 고정이면 창 800 에서 칸이 76px 로 줄어 「열기」 가 잘리고 제목이 음절 사이에서 접혔다(후보 g7-06, 샘플 관측). — `tests/test_reference_integrity_page.py::test_the_loss_route_cards_wrap_instead_of_staying_five_across` · 확신 중
  - 수 tabs = `5` — tabs · label
- [ ] 칸 값은 CHIP · WF · PKG 라 단위(매 · Kea)가 아니다 — 머리를 「단위」 로 바꿔 달지 않는다. — `tests/test_reference_integrity_page.py::test_the_priority_requirement_column_keeps_its_own_name` · 확신 중
  - 보임 「소요기준」 — columns · value · dataframe
  - 안 보임 「label」 — columns · dataframe · value
- [ ] 곁 칸이 좁으면 가로 스크롤 막대가 표 안 아래쪽을 차지한다 — 높이에 막대 몫을 더해 마지막 줄이 덮이지 않고, 남는 자리는 한 줄에 못 미쳐 빈 줄로 보이지 않으며, 공정이 많을 때만 상한 안에서 스크롤한다(후보 g7-08 · 샘플 관측 — 창 1283 에서 막대 10px 가 5행 아래쪽 9px 를 덮었다). — `tests/test_reference_integrity_page.py::test_the_priority_table_keeps_its_last_line_clear_of_the_bar_and_its_ceiling` · 확신 중
  - 손으로 봄(위 문장으로)
- [ ] 곁 칸이라 폭이 좁다 — 판정 글자가 이 칸뿐이므로 「상태」 는 공정 바로 뒤이고 활용률 두 칸은 이 요약 표에 두지 않는다(후보 g7-07). 곁 그림처럼 나쁜 공정이 맨 위다(후보 g7-20). — `tests/test_reference_integrity_page.py::test_the_priority_table_shows_the_verdict_right_after_the_process` · 확신 중
  - 같음 「순위 · 공정 · 상태 · 소요기준 · Capa 실현률 · 설비 성능 실현률」 차례 — columns
- [ ] 공정별 수량 단위의 뜻은 산식 가이드 탭 머리 캡션이 아니라 공정 상세 「표준 Capa」 칸 풍선이다 (본문 상단 문구 최소화 — 2026-11-09 보드 T8). — `tests/test_reference_integrity_page.py::test_the_unit_meaning_is_the_tooltip_of_the_standard_capa_card` · 확신 중
  - 보임 「WF=매, CHIP·PKG=Kea」 — help · metric · label

### tests/test_sample_switch_default.py

- [ ] 운영 아님(개발 `app.py` · 사내 WebIDE · 사내 PC · 시험)은 지금처럼 켜짐으로 선다 — 처음 연 회차부터 머리 띠 「합성 샘플」 표지 · 탭 풍선 꼬리가 서고, 같은 두 화면이 켜짐이고 연결 전 자리 · 「조회할 호기 없음」 이 없다. — `tests/test_sample_switch_default.py::test_off_the_operational_server_the_sample_starts_on` · 확신 상 · 파일 단위 규칙 UI-LAY-05, UI-LAY-10, UI-NTF-05, UI-STA-03
  - 손으로 봄(위 문장으로)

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
- [ ] 계산 멈춤 글의 예시 행은 공정 표시명이다(2026-11-11 입력 점검 검토 보드 F7 (나)) — 「점검」 칸 멈춤 부제 풍선과 공식 지정 거부 상자(둘 다 마크다운)에서 표시명의 물결표 · 별표가 지움선 · 기울임이 되지 않는다. 표시명은 공용 프로필(Admin Proc Rename 이 쓰는 자리)에 적는다. — `tests/test_process_label_markdown_sinks.py::test_a_stopped_revision_shows_the_display_names_literally` · 확신 하
  - 수 caption = `1` — help · caption
  - 보임 「공식버전으로 지정할 수 없습니다」 — value · error
- [ ] (the actual summary conclusion shows the display name literally) — `tests/test_process_label_markdown_sinks.py::test_the_actual_summary_conclusion_shows_the_display_name_literally` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 결론·질문(말풍선·추천 질문 단추)·조건 줄 — 조회기간 「26.01~12월」 과 짝을 짓지 않는다. — `tests/test_process_label_markdown_sinks.py::test_the_chatbot_script_shows_the_display_name_literally` · 확신 하
  - 보임 「· 공정 」
  - 보임 「조회기간 」
- [ ] (the dynamic summary and detail caption show the display name literally) — `tests/test_process_label_markdown_sinks.py::test_the_dynamic_summary_and_detail_caption_show_the_display_name_literally` · 확신 하
  - 손으로 봄(위 문장으로)
- [ ] 같은 화면(HOME Preference)의 이웃 자리 — 확보율 보정의 짝 없는 행 경고. 프리셋에 있으나 그리지 않는 공정은 2026-11-04(설계 규칙 UI-TXT-01 · AMB-02)부터 이름을 늘어놓는 캡션 없이 「공정」 칸 칩의 「· 이 화면에 없음」 과 칸 풍선이다 — 칩 글자는 마크다운이 아니다. — `tests/test_process_label_markdown_sinks.py::test_the_preference_notices_show_the_display_name_literally` · 확신 하 · 규칙 UI-TXT-01
  - 손으로 봄(위 문장으로)

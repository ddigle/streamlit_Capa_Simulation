# React 판 화면별 점검표 — 색인

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓고, `tests/test_react_checklist.py` 가 낡음을 막는다.

- **무엇.** 지금 앱의 화면 시험(AppTest)이 지키던 「무엇이 보이면 정상」 을 화면마다 모았다. React 로 옮긴 화면의 끝 조건(머리 없는 브라우저 확인 · 검수)으로 쓴다. 판정 문장이 몸통, 설계 규칙 id 는 묶음 머리다.
- **범위.** AppTest 에 닿는 `test_` 함수 전부 3236개 — 규칙 id 가 달린 것(351개)만이 아니다. 화면에 붙인 것 2881개(확신 상 · 중이 하나라도 있는 것 1753 · 하뿐인 것 1128 — 하는 손 보정 거리) · 공용 부품 · 껍데기 묶음 355개. 여러 화면에 붙은 항목은 화면마다 한 번씩 실린다.
- **찾을 것.** `assert` 에서 읽은 찾을 글 · 요소 · 기대 7969개 — 그 가운데 화면에서 찾을 글 · 요소 6292개(나머지는 지금 앱 세션 칸 · 소스 조각 · 시험의 if · except 안 조건부). 화면에서 찾을 것이 있는 항목 2279개 · 손으로(문장으로) 볼 항목 642개. 읽지 못한 것은 지어내지 않고 `manual` 로 둔다.
- **꼴.** 화면마다 `<화면 id>.json`(기계용 — 머리 없는 브라우저 확인이 읽음) · `<화면 id>.md`(사람용). 칸 뜻은 `index.json` 의 `fields`. 줄 번호 · 펼친 수 · 날짜는 싣지 않는다.

## 화면

| 화면 id | 이름 | 항목 | 상 | 중 | 하 | 화면에서 찾을 것 있음 | 손으로 | 파일 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `home` | HOME | 608 | 24 | 246 | 338 | 389 | 142 | [home.md](home.md) · [home.json](home.json) |
| `capa_chatbot` | Capa Chatbot (구현중) | 23 | 5 | 13 | 5 | 12 | 6 | [capa_chatbot.md](capa_chatbot.md) · [capa_chatbot.json](capa_chatbot.json) |
| `scenario_management` | 시나리오 관리 | 419 | 24 | 96 | 299 | 296 | 87 | [scenario_management.md](scenario_management.md) · [scenario_management.json](scenario_management.json) |
| `static_capa` | Static Capa | 21 | 2 | 9 | 10 | 18 | 2 | [static_capa.md](static_capa.md) · [static_capa.json](static_capa.json) |
| `load_conversion` | 생산 계획 | 161 | 6 | 61 | 94 | 106 | 31 | [load_conversion.md](load_conversion.md) · [load_conversion.json](load_conversion.json) |
| `reference_data` | 기준 정보 | 216 | 5 | 115 | 96 | 152 | 44 | [reference_data.md](reference_data.md) · [reference_data.json](reference_data.json) |
| `standard_target_capa` | 표준 목표 | 60 | 3 | 39 | 18 | 35 | 13 | [standard_target_capa.md](standard_target_capa.md) · [standard_target_capa.json](standard_target_capa.json) |
| `calculation_result` | 산출 결과 | 131 | 5 | 31 | 95 | 85 | 31 | [calculation_result.md](calculation_result.md) · [calculation_result.json](calculation_result.json) |
| `execution_management` | 실행 관리 | 10 | 4 | 4 | 2 | 8 | 1 | [execution_management.md](execution_management.md) · [execution_management.json](execution_management.json) |
| `process_capa_detail` | 공정 Capa 상세 | 189 | 16 | 97 | 76 | 122 | 45 | [process_capa_detail.md](process_capa_detail.md) · [process_capa_detail.json](process_capa_detail.json) |
| `required_shortening` | 필요 단축 일정 | 124 | 4 | 80 | 40 | 85 | 27 | [required_shortening.md](required_shortening.md) · [required_shortening.json](required_shortening.json) |
| `constraint_simulation` | 제약 시뮬레이션 | 109 | 4 | 83 | 22 | 93 | 10 | [constraint_simulation.md](constraint_simulation.md) · [constraint_simulation.json](constraint_simulation.json) |
| `available_equipment_status` | 가용설비 현황 | 476 | 56 | 261 | 159 | 327 | 100 | [available_equipment_status.md](available_equipment_status.md) · [available_equipment_status.json](available_equipment_status.json) |
| `space_status` | Space 현황 | 493 | 40 | 243 | 210 | 350 | 88 | [space_status.md](space_status.md) · [space_status.json](space_status.json) |
| `actual_efficiency` | 효율 실적 (구현중) | 14 | 3 | 0 | 11 | 7 | 7 | [actual_efficiency.md](actual_efficiency.md) · [actual_efficiency.json](actual_efficiency.json) |
| `actual_upeh` | UPEH 실적 (구현중) | 13 | 2 | 0 | 11 | 7 | 6 | [actual_upeh.md](actual_upeh.md) · [actual_upeh.json](actual_upeh.json) |
| `yield_actual` | 수율 실적 (구현중) | 12 | 1 | 0 | 11 | 7 | 5 | [yield_actual.md](yield_actual.md) · [yield_actual.json](yield_actual.json) |
| `production_progress` | 생산 진도 | 4 | 1 | 3 | 0 | 2 | 1 | [production_progress.md](production_progress.md) · [production_progress.json](production_progress.json) |
| `production_sample_1` | 샘플 페이지 1 | 0 | 0 | 0 | 0 | 0 | 0 | [production_sample_1.md](production_sample_1.md) · [production_sample_1.json](production_sample_1.json) |
| `production_sample_2` | 샘플 페이지 2 | 0 | 0 | 0 | 0 | 0 | 0 | [production_sample_2.md](production_sample_2.md) · [production_sample_2.json](production_sample_2.json) |
| `production_sample_3` | 샘플 페이지 3 | 0 | 0 | 0 | 0 | 0 | 0 | [production_sample_3.md](production_sample_3.md) · [production_sample_3.json](production_sample_3.json) |
| `reference_integrity` | Dynamic Capa | 42 | 7 | 21 | 14 | 24 | 13 | [reference_integrity.md](reference_integrity.md) · [reference_integrity.json](reference_integrity.json) |
| `wip_status` | 표준 대비 재공 현황 (구현중) | 9 | 3 | 5 | 1 | 4 | 5 | [wip_status.md](wip_status.md) · [wip_status.json](wip_status.json) |
| `internal_modules` | 모듈 | 8 | 1 | 4 | 3 | 8 | 0 | [internal_modules.md](internal_modules.md) · [internal_modules.json](internal_modules.json) |
| `admin_area` | Admin Area | 517 | 16 | 171 | 330 | 369 | 118 | [admin_area.md](admin_area.md) · [admin_area.json](admin_area.json) |
| `voc` | VOC | 61 | 3 | 33 | 25 | 39 | 12 | [voc.md](voc.md) · [voc.json](voc.json) |
| `_shared` | 공용 부품 · 껍데기 | 355 | 0 | 0 | 0 | 210 | 80 | [_shared.md](_shared.md) · [_shared.json](_shared.json) |

## 설계 규칙 줄

규칙마다 판단 질문(`docs/design_rules.md`)과, 그 규칙 id 를 판정 문장에 단 항목 수 · 화면. 시험 줄이 0 인 규칙은 시험으로 잡히지 않으므로 화면마다 판단 질문으로 본다.

| 규칙 id | 제목 | 수준 | 항목 | 화면 | 판단 |
|---|---|---|---:|---|---|
| UI-TXT-01 | 설명 문장을 늘 띄워 두지 않는다 | MUST · 확정 | 67 | `home` · `capa_chatbot` · `scenario_management` · `static_capa` · `load_conversion` · `reference_data` · `standard_target_capa` · `calculation_result` · `execution_management` · `process_capa_detail` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `wip_status` · `admin_area` · `_shared` | 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다. |
| UI-TXT-02 | 걷은 말의 갈 곳은 넷 | MUST · 확정 | 16 | `capa_chatbot` · `process_capa_detail` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `wip_status` · `admin_area` · `_shared` | 걷은 말이 넷 가운데 어디에 남았나? 아무 데도 없다면 그 말은 정말 필요 없었나? |
| UI-TXT-03 | 값 요약 · 길 안내 문장을 머리에 달지 않는다 — 바로 가기도 두지 않는다 | MUST · 확정 | 15 | `home` · `scenario_management` · `load_conversion` · `reference_data` · `standard_target_capa` · `calculation_result` · `constraint_simulation` · `space_status` · `reference_integrity` · `internal_modules` | 이 글은 값을 보이나, 길을 말하나? 길이면 지우고 바로 가기도 세우지 않는다 — 고치는 곳은 Guide · 풍선이 말한다. |
| UI-TXT-04 | 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다 | SHOULD · 확정 | 32 | `home` · `scenario_management` · `reference_data` · `standard_target_capa` · `calculation_result` · `process_capa_detail` · `required_shortening` · `available_equipment_status` · `space_status` · `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `wip_status` · `admin_area` · `_shared` | 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다. |
| UI-TXT-05 | 늘 참인 기본 맥락은 붙이지 않는다 | MUST · 확정 | 1 | `process_capa_detail` | 이 낱말이 빠지면 뜻이 달라지나? 아니면 뺀다. |
| UI-TXT-06 | 머리 · 판 · 칩 글은 미리 정한 짧은 글 | MUST · 확정 | 0 |  | 이 글은 짧은 글 표에 있나? 이 상태 때문에 머리에 새 칩 · 새 줄이 생기나? |
| UI-TXT-07 | 같은 정보를 거듭 그리지 않는다 | SHOULD · 확정 | 30 | `home` · `scenario_management` · `load_conversion` · `reference_data` · `calculation_result` · `process_capa_detail` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `admin_area` | 이 요소를 지우면 잃는 정보가 다른 자리에 이미 있나? |
| UI-TXT-08 | 해당이 없으면 아무것도 그리지 않는다 | MUST · 확정 | 11 | `home` · `scenario_management` · `reference_data` · `calculation_result` · `available_equipment_status` · `space_status` · `admin_area` | 문제가 없는 날 이 자리는 비는가? 이 목록은 조건의 내역인가, 사람이 처리할 대상 · 기록 · 결과인가? |
| UI-NTF-01 | 알림은 한 꼴 · 한 길 | MUST · 확정 | 2 | `scenario_management` · `static_capa` | 이 알림은 등록부 코드가 있나? 알림창 말고 다른 꼴로 서는 까닭이 있나? 이 팝업은 닫는 회차에 알림 표지를 쓰나 — 쓰면 앱 전체로 닫나? 방금 누른 동작의 결과면 버튼 곁 결과 길(`queue_flash`)로 내 넘침에서 걷히지 않나? |
| UI-NTF-02 | 상태 경고는 자리에 세우지 않는다 | MUST · 확정 | 24 | `home` · `scenario_management` · `process_capa_detail` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `admin_area` | 이 글은 조건이 사라지면 같이 사라지나? 그렇다면 상태다 — 알림으로. 고칠 입력이 다른 화면이면 그 줄이 그 화면을 열고, 전문만 읽어도 어느 화면의 일인지 아나? |
| UI-NTF-03 | 동작 결과는 알림창 하나로 | MUST · 확정 | 35 | `home` · `scenario_management` · `reference_data` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `admin_area` · `voc` · `_shared` | 사용자가 그 자리에서 고쳐야 할 것이 있나? 없으면 알림창. |
| UI-NTF-04 | 확인 · 조치 알림에는 로그 + 복사 | MUST · 확정 | 2 | `scenario_management` · `process_capa_detail` | 이 알림을 받은 사람이 메신저로 넘기면 받는 쪽이 원인을 찾을 수 있나? |
| UI-NTF-05 | 문제는 숨기지 않는다 — 자리를 옮길 뿐 | MUST · 확정 | 5 | `scenario_management` · `reference_data` · `calculation_result` · `constraint_simulation` · `space_status` | 이 경고를 걷은 뒤에도 사용자가 이 문제를 알 길이 있나? |
| UI-NTF-06 | 알림 짧은 글은 무엇을 · 어디서 | SHOULD · 확정 | 6 | `home` · `scenario_management` · `reference_data` · `required_shortening` · `available_equipment_status` · `space_status` | 이 짧은 글만 읽고 어디로 갈지 아나? |
| UI-NTF-07 | 반복된 같은 알림은 묶고 그때만 시선을 끈다 | MUST · 확정 | 3 | `process_capa_detail` · `constraint_simulation` · `available_equipment_status` | 이 알림이 1분에 열 번 나면 화면은 어떻게 되나? |
| UI-NTF-08 | 데이터 때문에 못 그린 자리는 「데이터 Error」 마크 | MUST · 확정 | 14 | `home` · `scenario_management` · `static_capa` · `reference_data` · `standard_target_capa` · `calculation_result` · `process_capa_detail` · `constraint_simulation` · `available_equipment_status` · `space_status` · `admin_area` | 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나? |
| UI-NTF-09 | 되돌릴 수 없는 결과는 누르기 전에 보이게 | SHOULD · 확정 | 16 | `home` · `scenario_management` · `static_capa` · `load_conversion` · `standard_target_capa` · `available_equipment_status` · `space_status` · `reference_integrity` · `admin_area` · `voc` | 이 단추를 잘못 눌렀을 때 되돌릴 길이 있나? 없다면 그 결과가 누르기 전에 보이나(풍선 · 확인 창 · 곁 한 줄)? 확인 창 글이 값 줄 · 체크 글의 수를 넘어 문장을 늘어놓지 않나? |
| UI-NTF-10 | 진단 글에도 복사 단추 | SHOULD · 확정 | 1 | `home` | 이 글을 사람이 손으로 옮겨 적게 되나? |
| UI-LAY-01 | 설정은 사이드바 설정 상자 | MUST · 확정 | 2 | `available_equipment_status` · `_shared` | 이 단추는 공용 값을 고치는 팝업을 여나? 그렇다면 사이드바 설정 상자다. |
| UI-LAY-02 | 조건은 사이드바 조회 조건 패널 하나 | MUST · 확정 | 4 | `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `wip_status` | 이 조건을 바꾸면 이 화면 결과가 바뀌나? 아니면 줄을 세우지 않는다. 공정이면 이 화면은 보내나 · 받나 · 따라가나(다섯 규칙 가운데 어디)? 공용 값을 이 두 모듈 밖에서 만지지 않나? |
| UI-LAY-03 | 대상의 조작은 대상 곁에 | MUST · 확정 | 6 | `scenario_management` · `process_capa_detail` · `available_equipment_status` · `admin_area` | 이 단추를 누르려고 데이터에서 눈을 떼고 스크롤해야 하나? |
| UI-LAY-04 | 여러 화면에 걸친 상태는 머리 한 곳 | MUST · 확정 | 2 | `home` · `load_conversion` · `admin_area` · `voc` | 이 상태를 다른 화면에 가서도 알아야 하나? 그렇다면 머리. |
| UI-LAY-05 | 머리 띠 · 툴바는 앱 전체의 것만 | MUST · 확정 | 2 | `available_equipment_status` · `reference_integrity` · `admin_area` | 이 단추는 모든 화면에서 같은 뜻인가? 아니면 화면 안으로. |
| UI-LAY-06 | 옮기면 쓰는 차례로 다시 짠다 | SHOULD · 확정 | 2 | `required_shortening` · `wip_status` | 옮긴 뒤 가장 자주 쓰는 칸이 첫 화면에 보이나? |
| UI-LAY-07 | 탭 줄보다 한 화면 · 종류 단추 | SHOULD · 확정 | 0 |  | 이 나눔은 같은 꼴 데이터의 종류인가, 성격이 다른 묶음인가, 고르기가 먼저인 많은 항목인가? |
| UI-LAY-08 | 화면마다 한 문장 정체성 | SHOULD · 확정 | 1 | `execution_management` | 이 보기는 이 화면의 정체성 문장에 드나? 안 들면 맡은 화면으로 링크. |
| UI-LAY-09 | 옆 패널은 끌고 · 접고 · 안에서만 스크롤 | SHOULD · 확정 | 0 |  | 이 패널 내용이 두 배가 되면 화면은 어떻게 되나? 접으면 본문이 넓어지고 떠 있는 단추가 그 자리의 조작을 덮지 않나? 표가 나란히 서면 머리선이 같고, 작업 줄이 접혀도 같나? |
| UI-LAY-10 | 빈 자리도 먼저 세운다 | SHOULD · 확정 | 10 | `static_capa` · `execution_management` · `process_capa_detail` · `available_equipment_status` · `actual_efficiency` · `actual_upeh` · `yield_actual` · `reference_integrity` · `admin_area` · `_shared` | 이 칸이 비어 있을 때 무엇이 들어올 자리인지 보이나? |
| UI-LAY-11 | 표 위 작업 줄은 기준 창에서 한 줄 | SHOULD · 확정 | 11 | `home` · `scenario_management` · `load_conversion` · `reference_data` · `standard_target_capa` · `calculation_result` · `process_capa_detail` · `available_equipment_status` · `admin_area` | 기준 창(4장)에서 이 작업 줄이 한 줄인가? 아니면 뺄 같은 일 단추 · 메뉴로 묶을 드문 단추 · 줄일 이름이 남았나? |
| UI-LAY-12 | 같은 일을 하는 단추는 한 화면에 하나 | SHOULD · 확정 | 2 | `process_capa_detail` · `required_shortening` | 이 단추를 걷어도 같은 화면의 다른 자리에서 같은 대상에 같은 결과를 낼 수 있나? 그렇다면 대상 곁 하나만 남긴다. |
| UI-LAY-13 | 페이지 상단을 비워 본문 핵심이 탭 줄 바로 아래에 선다 | MUST · 확정 | 2 | `process_capa_detail` · `available_equipment_status` | 화면 탭 줄 아래 첫 칸이 이 화면의 핵심 내용인가? 아니라면 그 칸은 칩 · 안내 · 값 · 단추 · 라벨 · 빈 틈 가운데 무엇이고, 늘 보여야 하면 머리 띠 · 탭 표지로, 아니면 위 갈 곳 가운데 어디로 가나? |
| UI-LAY-14 | 일하는 면은 창 끝까지 채우고, 보는 화면은 페이지째 굴린다 | SHOULD · 확정 | 0 |  | 창을 키우면 일하는 면도 함께 커지나? 이 화면에서 휠이 굴리는 것이 늘 같은 한 그릇인가 — 페이지 스크롤과 면 안 스크롤이 겹쳐 같은 손짓에 둘 다 구르나? |
| UI-LAY-15 | 작업 줄은 왼쪽에 일의 흐름, 오른쪽 끝에 도구 막대 | SHOULD · 확정 | 0 |  | 이 줄을 왼쪽부터 읽으면 일의 차례인가? 도구 막대 단추가 흐름 단추 사이에 끼었나? |
| UI-LAY-16 | 테두리 상자(카드)는 요약에만 | SHOULD · 확정 | 0 |  | 이 상자 안이 요약인가, 일하는 면인가? 상자 안에 또 상자가 있나? |
| UI-LAY-17 | 한 일 흐름의 단추는 한 작업 줄에 차례로 | SHOULD · 확정 | 0 |  | 이 흐름의 단추가 두 줄 · 두 자리로 나뉘었나? 메뉴를 여는 누름이 열린 칸을 버리나? |
| UI-LAY-18 | 무엇을 겹쳐 그리나는 사이드바, 어떻게 움직여 보나는 도구 줄 | SHOULD · 확정 | 0 |  | 이 조작은 보이는 내용을 바꾸나, 보는 자리 · 배율만 바꾸나? |
| UI-INP-01 | 편집은 엑셀 · 파워포인트 관례 | MUST · 확정 | 0 |  | 이 편집기의 관례 조작 표에 든 조작이 다 되나? 표에서 엑셀 · 파워포인트 기본 조작(네모 고르기 · Ctrl+C/V · 되돌리기)이 빠졌나? 선 꼴 요소(Space 발자국)에 두께 손잡이 · 상자 손잡이가 서나 — 파워포인트 선처럼 두 끝 손잡이로 길이만 바꾸고 두께(띠)는 고정인가? |
| UI-INP-02 | 단축키는 예약 키를 피하고 마우스 대안을 둔다 | SHOULD · 확정 | 0 |  | 이 키를 한글 자판 · Chrome · Windows 에서 누르면 다른 무엇이 먼저 일어나나? |
| UI-INP-03 | 자주 쓰는 고르기는 한눈에 보이는 판으로 | MUST · 확정 | 0 |  | 이 값을 고르는 데 몇 번 누르나? 키보드만으로 되나? |
| UI-INP-04 | 적용형 입력은 단추 상태가 말한다 | SHOULD · 확정 | 1 | `wip_status` | 적용 전후가 같을 때 단추가 그렇다고 말하나? |
| UI-INP-05 | 고르기 + 직접 넣을 길 | SHOULD · 확정 | 0 |  | 사용자가 목록에 없는 값을 넣고 싶으면 어떻게 하나? |
| UI-INP-06 | 같은 손짓은 모드마다 한 뜻 | SHOULD · 확정 | 0 |  | 이 손짓이 보기 · 편집에서 각각 무엇을 하나? 한 모드 안에서 두 뜻이 되나? |
| UI-INP-07 | 못 하는 조작은 잠그고, 없는 기능만 숨긴다 | SHOULD · 확정 | 48 | `home` · `scenario_management` · `static_capa` · `load_conversion` · `reference_data` · `standard_target_capa` · `calculation_result` · `execution_management` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `reference_integrity` · `admin_area` · `_shared` | 이 조작은 지금만 못 하나(→ 잠금 + 까닭), 이 화면에 아예 없나(→ 숨김)? 잠근 단추가 서버가 판정해야 하는 단추인가? 꺼진 단추의 까닭 풍선을 마우스와 키보드로 열 수 있나? 등급 때문에 못 하는 것인가(→ 숨김 — 예외), 그 자리가 값을 보이던 곳인가(→ 값만)? |
| UI-INP-08 | 붙여넣기 · 양식 창은 한 꼴 | MUST · 확정 | 1 | `available_equipment_status` | 이 창 안에 글 칸 · 입력 칸 · 작업 줄 말고 다른 글이 있나? 적용이 왼쪽, 양식이 오른쪽 한 줄이고 창 제목 옆인가? 글 칸 라벨이 창 제목을 거듭하지 않나? 창을 키울 수 있나? |
| UI-PRF-01 | 데이터가 안 바뀌는 조작은 다시 돌지 않는다 | MUST · 확정 | 14 | `home` · `scenario_management` · `load_conversion` · `reference_data` · `standard_target_capa` · `calculation_result` · `required_shortening` · `space_status` · `admin_area` · `_shared` | 이 조작 뒤 서버가 다시 계산해야 할 값이 있나? 팝업이면 다시 연 창의 서버 판정(여는 알림 · 확인 체크 잠금)이 처음 연 때와 같고, 팝업이 채운 공용 저장값이 남의 저장을 덮지 않나? |
| UI-PRF-02 | 되풀이 입력은 화면이 따르고 서버엔 마지막 한 번 | MUST · 확정 | 0 |  | 이 키를 열 번 누르면 서버 회차는 몇 번인가? |
| UI-PRF-03 | 틀 · 자리 · 스크롤은 흔들리지 않는다 | MUST · 확정 | 11 | `home` · `standard_target_capa` · `calculation_result` · `process_capa_detail` · `required_shortening` · `constraint_simulation` · `available_equipment_status` · `space_status` · `_shared` | 이 조작 뒤 사용자가 보던 줄이 그 자리에 있나? |
| UI-PRF-04 | 브라우저 안 보기 상태는 서버로 보내지 않는다 | SHOULD · 확정 | 0 |  | 이 상태가 바뀌면 서버가 할 일이 있나? |
| UI-PRF-05 | 긴 계산은 진행을 보이고, 비싼 계산은 한 번 | SHOULD · 확정 | 0 |  | 이 계산이 도는 동안 화면이 멈춘 듯 보이나? 탭을 열고 닫을 때마다 같은 계산이 다시 도나? |
| UI-CON-01 | 새로 넣는 단추는 이웃과 같은 꼴(일체감) | MUST · 확정 | 3 | `home` · `scenario_management` · `load_conversion` · `standard_target_capa` · `calculation_result` · `process_capa_detail` | 이 단추만 다른 부품에서 왔나? 그렇다면 글꼴을 물려받았나? |
| UI-CON-02 | 한 개념 한 이름 — 바꾸면 한 번에 | MUST · 확정 | 5 | `load_conversion` · `reference_data` · `calculation_result` · `required_shortening` · `available_equipment_status` · `space_status` · `admin_area` | 이 이름이 가리키는 것이 앱에 하나뿐인가? 바꾼 옛 이름이 어디에 남았나? |
| UI-CON-03 | 같은 역할은 같은 꼴 | MUST · 확정 | 2 | `process_capa_detail` · `reference_integrity` · `wip_status` | 이 상자는 옆 상자와 모양 · 차례가 같은가? 다르면 그 까닭이 선언에 있나 — 한 화면의 공간 때문이라면 다르게 두지 않는다. |
| UI-CON-04 | 같은 꼴은 공용 부품 하나 | SHOULD · 확정 | 3 | `home` · `wip_status` · `admin_area` | 이 꼴을 다른 화면도 그리나? 그렇다면 같은 함수를 부르나? |
| UI-CON-05 | 구획 제목은 제 시트에 붙고, 구획 사이는 한 값 | SHOULD · 확정 | 1 | `home` · `space_status` | 이 제목은 위 구획의 꼬리로 읽히나, 아래 시트의 머리로 읽히나? 같은 무리를 간격으로 벌려 갈랐나? |
| UI-CON-06 | 간격은 계단에서, 여백은 화면 성격마다 | SHOULD · 확정 | 0 |  | 이 간격은 계단 값인가? 이 화면은 화면 종류 표에서 촘촘인가, 한 단계 덜인가 — 탭마다 다른 값을 쓰지 않았나? |
| UI-CON-07 | 단추 · 입력 칸 높이는 세 단계 | SHOULD · 확정 | 0 |  | 이 단추 높이는 세 단계 가운데 하나인가, 사용자가 정한 값인가? |
| UI-CON-08 | 칠한 주 단추는 한 작업 단위에 하나 | SHOULD · 확정 | 0 |  | 이 작업 단위에 칠한 단추가 둘 이상인가? 켠 토글이 주 단추처럼 칠해졌나? |
| UI-CON-09 | 그림만 둔 단추는 누구나 아는 도구에만 | SHOULD · 확정 | 0 |  | 이 그림만 보고 누구나 하는 일을 아나? 데이터 · 흐름을 바꾸는 단추인데 글이 없나? |
| UI-DAT-01 | 퍼센트의 차이도 「%」 | MUST · 확정 | 0 |  | 차이를 「%」 로 적었을 때 비율과 헷갈리나? 그렇다면 셈 글을 붙였나? |
| UI-DAT-02 | 기준 % 는 정수 · 사사오입 · 한 함수 | MUST · 확정 | 0 |  | 화면에 보인 기준과 판정에 쓴 기준이 같은 수인가? |
| UI-DAT-03 | 판정 표현은 앱에 하나 | MUST · 확정 | 0 |  | 이 판정 색은 다른 화면의 같은 판정과 같은 색 · 같은 이름인가? |
| UI-DAT-04 | 값 글자는 큰 몫에만, 작은 몫은 풍선 | SHOULD · 확정 | 0 |  | 값 글자가 문턱 밖 조각에도 붙었나? 넘친 글이 잘렸나? |
| UI-DAT-05 | 방향은 낱말, 양은 부호 | SHOULD · 확정 | 0 |  | 부호 붙은 「완화 · 여유」 를 읽고 올리는지 낮추는지 거꾸로 읽힐 수 있나? |
| UI-DAT-06 | 없음 ≠ 0, 숫자를 반만 자르지 않는다 | MUST · 확정 | 1 | `admin_area` | 이 칸이 비었을 때와 0 일 때 화면이 다르게 보이나? |
| UI-DAT-07 | 검산되는 숫자 | MUST · 확정 | 0 |  | 적힌 수로 계산기를 두드리면 같은 답이 나오나? |
| UI-DAT-08 | 과거 구간은 표시를 갈라 같은 칸에 | SHOULD · 확정 | 0 |  | 이미 지난 달의 값을 앞으로의 계획 값으로 잘못 읽을 수 있나? |
| UI-DAT-09 | Summary 기본 기간은 「오늘」 기준 | SHOULD · 확정 | 0 |  | 이 화면을 연 사람이 가장 먼저 보고 싶은 달이 첫 화면에 드나? |
| UI-DAT-10 | 화면은 표시명, 파일은 원본 | MUST · 확정 | 3 | `static_capa` · `process_capa_detail` · `admin_area` | 이 이름은 사람이 읽나, 파일로 돌아오나? |
| UI-DAT-11 | 상태 표지는 일어난 것만 · 서로 어긋나지 않게 | MUST · 확정 | 9 | `home` · `scenario_management` · `load_conversion` · `reference_data` · `required_shortening` · `available_equipment_status` · `space_status` · `admin_area` · `voc` · `_shared` | 이 화면의 표지 둘이 서로 다른 말을 하나? 표지가 말하는 일이 실제로 일어났나? |
| UI-DAT-12 | 표의 % 칸은 소수 둘째 자리 고정 · 한 도우미 | MUST · 확정 | 2 | `capa_chatbot` · `process_capa_detail` | 이 표의 % 칸이 줄마다 같은 자릿수인가? 새 % 칸을 도우미 밖 꼴(`format="percent"` · 100 배 한 열 + 「%%」)로 적었나? |
| UI-DAT-13 | 긴 표 · 시트의 머리 줄과 가로 손잡이는 늘 보인다 | SHOULD · 확정 | 0 |  | 표 가운데로 내려도 이 칸이 어느 달 · 어느 열인지 바로 보이나? 가로로 옮길 손잡이가 화면에 있나? 같은 달 축 시트 둘이 서로 다른 달에 서 있나? |
| UI-NAV-01 | 데려가면 그 자리까지 열고 짚는다 | SHOULD · 확정 | 10 | `scenario_management` · `load_conversion` · `calculation_result` · `admin_area` · `_shared` | 도착한 사용자가 첫 클릭을 어디에 할지 찾아야 하나? |
| UI-NAV-02 | 움직임은 조용하게 · 한 번 | SHOULD · 확정 | 0 |  | 이 움직임이 반복될 때 거슬리나? 움직임 줄이기 설정에서는 어떻게 보이나? |
| UI-NAV-03 | 찾아가기는 둘레 맥락이 보이게 | SHOULD · 확정 | 0 |  | 찾아간 뒤 이 대상이 어디쯤인지 둘레로 알 수 있나? |
| UI-NAV-04 | 마우스를 올리면 뜨는 풍선은 1초 뒤에 | MUST · 확정 | 0 |  | 마우스가 지나가기만 해도 풍선이 뜨나? 새 풍선이 앱 전체 값(`--capa-tip-delay`)을 읽고 기다리는 동안 보이지 않게 숨나? 그림 안에서 옮길 때마다 다시 기다리나? 한 요소에 우리 풍선과 title 이 함께 뜨나? |
| UI-NAV-05 | 긴 화면은 구획 차례를 오른쪽에 둔다 | SHOULD · 확정 | 0 |  | 마지막 구획까지 휠을 몇 번 굴려야 하나? 지금 어느 구획을 보는지 화면이 말하나? |
| UI-STA-01 | 바뀐 것 없는 저장은 기록을 늘리지 않는다 | MUST · 확정 | 2 | `home` · `admin_area` | 같은 값을 두 번 저장하면 기록이 두 줄이 되나? |
| UI-STA-02 | 확인 창은 잃을 것이 있을 때만 · 한 번 | MUST · 확정 | 7 | `home` · `available_equipment_status` · `space_status` | 잃을 것이 없는데도 묻나? 한 동작에 두 번 묻나? |
| UI-STA-03 | 건 조건은 옮겨 다녀도 남는다 | MUST · 확정 | 4 | `home` · `scenario_management` · `available_equipment_status` · `reference_integrity` · `wip_status` | 다른 화면에 다녀오면 내가 건 조건이 그대로인가? |
| UI-STA-04 | 보기 상태의 보관 자리는 한 기준으로 | SHOULD · 확정 | 0 |  | 새로고침 · 탭 닫기 · 다른 PC 에서 이 상태는 어떻게 되어야 하나? 사용자가 그렇게 기대하나? |
| UI-STA-05 | 쓰기 단추는 두 번 누름 · 남의 저장을 가른다 | MUST · 확정 | 5 | `home` · `available_equipment_status` · `space_status` · `admin_area` · `_shared` | 두 사람이 같은 순간 저장하면 누구 것이 남고, 진 쪽은 그것을 아나? |
| UI-STA-06 | 팝업 안 저장은 팝업을 열어 둔 채 | SHOULD · 확정 | 1 | `_shared` | 저장 한 번에 팝업을 다시 열어야 하나? |
| UI-ACC-01 | 색 · 서체 · 치수는 토큰, 두 테마 함께 | MUST · 확정 | 0 |  | 어두운 테마에서 이 색은 무엇이 되나? |
| UI-ACC-02 | 좁은 폭에서는 줄이고 · 합치고 · 쌓는다 | MUST · 확정 | 4 | `constraint_simulation` · `available_equipment_status` · `admin_area` | 창을 반으로 줄이면 무엇이 잘리거나 겹치나? |
| UI-ACC-03 | 색만으로 뜻을 나르지 않는다 | MUST · 확정 | 0 |  | 흑백으로 인쇄해도 이 상태를 가를 수 있나? |
| UI-ACC-04 | 이름표는 배율을 따르고 덮을 바에는 숨긴다 | SHOULD · 확정 | 0 |  | 가장 작게 줄였을 때 글자가 도면을 덮나? |
| UI-ACC-05 | 어두운 테마 · 키보드에서도 또렷하게 | SHOULD · 확정 | 0 |  | 어두운 테마에서 이 표지의 대비는 몇 배인가? Tab 으로 왔을 때 어디에 있는지 보이고, 마우스로 누를 때는 테두리가 안 보이나? |

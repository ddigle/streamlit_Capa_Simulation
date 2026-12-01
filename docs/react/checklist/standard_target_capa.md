# 화면별 점검표 — 표준 목표 (`standard_target_capa`)

> 생성물 — 손대지 않는다. `scripts/build_react_checklist.py` 로 다시 짓는다(꼴 · 범위는 [색인](index.md)).

- 화면 파일 `app_pages/standard_target_capa.py` · 주소 `standard_target_capa`
- 항목 60(확신 상 3 · 중 39 · 하 18) · 화면에서 찾을 것이 있는 항목 35 · 손으로 볼 항목 13 · 찾을 것 152(화면 글 · 요소 102)
- 기계용: [`standard_target_capa.json`](standard_target_capa.json)

## UI-INP-07 · 못 하는 조작은 잠그고, 없는 기능만 숨긴다

> 판단: 이 조작은 지금만 못 하나(→ 잠금 + 까닭), 이 화면에 아예 없나(→ 숨김)? 잠근 단추가 서버가 판정해야 하는 단추인가? 꺼진 단추의 까닭 풍선을 마우스와 키보드로 열 수 있나? 등급 때문에 못 하는 것인가(→ 숨김 — 예외), 그 자리가 값을 보이던 곳인가(→ 값만)?

- [ ] 저장된 주차별 가용설비가 0건이면 가용대수를 곱하는 「일 표준 가능량」·「가용대수」만 빈 결과 한 줄로 멈춘다(평문 — 넣는 곳은 Guide, 설계 규칙 UI-TXT-01 · 04). 「대당 일 Capa」 는 가용대수 이전 단계라 표가 서고, 「로직 분석」 은 고르는 칸과 근거(가용대수 빈칸)를 보인다 — 한 줄만 넣었을 때와 같은 화면이다. 지울 저장값이 없어 잠긴 「입력 초기화」 는 까닭 풍선을 단다(UI-INP-07). — `tests/test_standard_target_capa_page.py::test_an_empty_availability_stops_only_the_views_that_multiply_by_it` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption
  - 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption · segmented_control
  - 안 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption · segmented_control
  - 보임 「주차별 대당 일 Capa」 — value · subheader · segmented_control
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(100.0 / 31.0)`
  - 보임 「일 표준 가능량 로직 분석」 — value · subheader · selectbox · segmented_control
  - 다름 「-」 — label · value · metric · selectbox · segmented_control
  - 보임 「일 표준 가능량 (매)」 — label · value · metric · selectbox · segmented_control
- [ ] (standard target page analyzes one selected process week) — `tests/test_standard_target_capa_page.py::test_standard_target_page_analyzes_one_selected_process_week` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 같음 「Weeknum · 공정 · 소요기준 · 양산 · 제품 · Stack · WF 속성」 차례 — label · selectbox · segmented_control
  - 보임 「산출 근거를 그릴 한 건이 아직 없습니다.」 — value · caption · segmented_control
  - 보임 「Weeknum」 — help · selectbox · segmented_control
  - 보임 「일 표준 가능량 로직 분석」 — value · subheader · selectbox · segmented_control
  - 보임 「일 표준 가능량 (매)」 — label · metric · selectbox · segmented_control
  - 수 segmented_control = `2` — dataframe · selectbox · segmented_control

## UI-NTF-08 · 데이터 때문에 못 그린 자리는 「데이터 Error」 마크

> 판단: 이 오류가 나면 이 화면 · 구획을 그리지 못하나? 볼 것이 없을 뿐이면 평문, 곁에 고칠 입력이 있으면 곁 거부다 — 못 그린 자리에 마크 말고 오류 글이 남았나?

- [ ] 빈 칸 때문에 멈춘 계산은 짧은 글이 채울 표를 말하고 「그 화면으로」 가 기준 정보를 연다 — 같은 `except` 가 받는 다른 오류는 이 화면에 머문다(설계 규칙 UI-NTF-08, 공용 판정 `calculation_stop_notice`). — `tests/test_standard_target_capa_page.py::test_a_blank_stop_sends_the_alarm_to_the_reference_screen` · 확신 중 · 규칙 UI-NTF-08
  - 다름 「
from pathlib import Path

import pandas as pd
import streamlit as st
from custom_key_tables import with_blank_custom

import capa_simulation
import capa_simulation.components.hierarchical_monthly_table as hierarchical_table
import capa_simulation.components.process_labels as process_labels_module
import capa_simulation.io.reference_cache as reference_cache
import capa_simulation.persistence.cache as persistence_cache
import capa_simulation.persistence.equipment_cache as equipment_cache
import capa_simulation.scenario_state as scenario_state
import capa_simulation.services.simulation_cache as simulation_cache
from capa_simulation.services.month_filter import filter_month_range
from capa_simulation.persistence.models import RouteLoadExceptionState


display_order = pd.DataFrame(
    columns=[
        "페이지 구분",
        "탭 구분",
        "정렬우선순위",
        "분류컬럼",
        "정렬방식",
        "분류값",
        "값표시순서",
        "활성여부",
    ]
)
scenario_tables = {
    name: pd.DataFrame()
    for name in (
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_LOT_RATIO",
        "RQ_WF_RATIO",
        "RQ_PKG_PLAN",
        "RQ_YLD",
        "RQ_REQB",
        # RQ_CHIP_QTY·RQ_CHIP_EQ 는 가상 제품 복제 등록을 위해 시나리오 소유로 승격됐다.
        "RQ_CHIP_QTY",
        "RQ_CHIP_EQ",
    )
}
scenario_tables["RQ_UPEH"] = pd.DataFrame({"생산계획년월": [202608]})
scenario_tables["RQ_RUN_DAY"] = pd.DataFrame(
    {"생산계획년월": [202608], "공정": ["Process-A"], "RUN_DAY": [31.0]}
)
scenario_tables["RQ_PKG_PLAN"] = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "생산수량": [50.0],
    }
)
scenario_tables["RQ_PKG_PLAN"] = with_blank_custom(scenario_tables["RQ_PKG_PLAN"])
scenario_tables["RQ_REQB"] = pd.DataFrame(
    {"공정": ["Process-A", "Process-B"], "양산구분": ["양산", "양산"]}
)
active = {
    "reference_version": 1,
    "revision": 1,
    # 계산 캐시 키. 프로세스 전역 캐시라 다른 테스트 파일의 가짜 active 와 겹치면 안 된다.
    "content_token": "test-standard-target-capa-page",
    "tables": scenario_tables,
}
reference_tables = {
    "RQ_MODULE": pd.DataFrame(),
    "RQ_CHIP_QTY": pd.DataFrame(),
    "RQ_DISPLAY_ORDER": display_order,
}
required_equipment = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "공정": ["Process-A"],
        "소요기준": ["WF"],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "WF 구분": ["Core"],
        "부하량": [100.0],
        "소요대수": [1.0],
    }
)
required_equipment = with_blank_custom(required_equipment)
availability = pd.DataFrame(
    {
        "공정": ["Process-A"] * 5,
        "Weeknum": ["26-W32", "26-W33", "26-W34", "26-W35", "26-W36"],
        "가용대수": [2.0] * 5,
    }
)
# 한 주만 지우면 `누락 공정·주차 확인` 안내가 뜬다. 기본은 꺼 두어 다른 테스트의 화면을
# 건드리지 않는다.
DROP_ONE_WEEK = False
if DROP_ONE_WEEK:
    availability = availability.loc[availability["Weeknum"].ne("26-W33")].reset_index(drop=True)

original_reference_version = reference_cache.get_effective_reference_version
original_route_load_exceptions = persistence_cache.load_global_route_load_exceptions
original_reference_tables = reference_cache.get_effective_reference_tables
original_equipment_repository = equipment_cache.get_equipment_repository
original_ensure_active = scenario_state.ensure_active_scenario
original_scenario_table = scenario_state.scenario_table
original_scenario_month_table = scenario_state.scenario_month_table
original_capacity_and_demand = simulation_cache.get_scenario_capacity_and_demand
original_hierarchical_render = hierarchical_table.render_hierarchical_monthly_table


class FakeEquipmentRepository:
    schema_ahead = None

    def load_standard_target_availability(self):
        return availability.copy()

    def save_standard_target_availability(self, data):
        # 붙여넣기 팝업이 저장소에 무엇을 넘겼는지 보려고 잡아 둔다.
        st.session_state["captured_saved_availability"] = data.copy()
        return data.copy()

    def clear_standard_target_availability(self):
        return None

reference_cache.get_effective_reference_version = lambda: 1
persistence_cache.load_global_route_load_exceptions = (
    lambda _path: RouteLoadExceptionState().profile
)
reference_cache.get_effective_reference_tables = lambda: reference_tables
equipment_cache.get_equipment_repository = lambda _path: FakeEquipmentRepository()
scenario_state.ensure_active_scenario = lambda _tables, _version: active
scenario_state.scenario_table = lambda scenario, name: scenario["tables"][name].copy()
# 월 인자를 버리면 화면이 어떤 달을 요청하든 결과가 같아진다. 월 슬라이스가 곧 어떤 주차가
# 살아남는지를 정하므로(월 경계 주차는 조회일의 달 바깥에 귀속될 수 있다) 운영과 같은
# 함수로 실제로 자른다. `tests/test_e2e_boundary_week.py` 가 그 경계를 따로 고정한다.
scenario_state.scenario_month_table = lambda scenario, name, start, end: filter_month_range(
    scenario["tables"][name], start, end, name
)
# 운영에서는 이 래퍼 안에서 월 슬라이스를 한다. 키의 뒤 두 칸이 화면이 계산한 시작·종료 월이다.
simulation_cache.get_scenario_capacity_and_demand = lambda cache_key, **_kwargs: (
    pd.DataFrame(),
    filter_month_range(required_equipment, cache_key[2], cache_key[3], "소요대수 상세"),
)
# 계산 블록이 던지는 예외를 화면이 어떻게 받는지 보려고 갈아끼운다. 기본은 끈다.
RAISE_IN_CALCULATION = None
if RAISE_IN_CALCULATION is not None:

    def raise_in_calculation(*_args, **_kwargs):
        raise RAISE_IN_CALCULATION

    simulation_cache.get_scenario_capacity_and_demand = raise_in_calculation


def capture_table(data, **kwargs):
    st.session_state["captured_week_columns"] = [
        column for column in data.columns if str(column).startswith("26-W")
    ]
    st.session_state["captured_classification_columns"] = kwargs["classification_columns"]
    week_columns = [column for column in data.columns if str(column).startswith("26-W")]
    if week_columns and not data.empty:
        st.session_state["captured_first_week_value"] = float(data.iloc[0][week_columns[0]])


hierarchical_table.render_hierarchical_monthly_table = capture_table

original_download_button = st.download_button


def record_download_button(label, *args, **kwargs):
    # 내보낸 바이트는 위젯 proto 에 실리지 않는다. 파일이 원본 공정명인지 보려면 여기서
    # 잡아 두는 수밖에 없다.
    captured = st.session_state.setdefault("captured_download_data", {})
    captured[kwargs.get("key")] = kwargs.get("data")
    return original_download_button(label, *args, **kwargs)


# 화면 표기만 표시명으로 바꾼다. 페이지는 exec 로 새로 읽히므로 모듈 속성을 갈아끼우면
# 페이지의 `from ... import get_process_labels` 가 이 가짜를 집는다.
APPLY_RENAME = False
original_get_process_labels = process_labels_module.get_process_labels
# **표시명이 없는 경우에도 반드시 갈아끼운다.** 진짜 `get_process_labels` 는
# `settings.DUCKDB_PATH` 의 **공용 프로필**을 읽는데, 그것은 시나리오가 아니라 그 PC 의 DB 에
# 딸린 상태다. 갈아끼우지 않으면 이 테스트는 「이 PC 에는 표시명이 없다」에 기대게 되고,
# 표시명을 실제로 쓰는 환경에서는 같은 코드에서 실패한다 — 사내 실데이터에서 그렇게 됐다.
if APPLY_RENAME:
    rename_rules = pd.DataFrame(
        [("Process-A", "가공"), ("Pre B/D", "선다이싱")],
        columns=["공정", "표시명"],
    )
    rename_version = 7
else:
    rename_rules = pd.DataFrame(columns=["공정", "표시명"])
    rename_version = 0
process_profile = process_labels_module.process_labels_from_rules(rename_rules, rename_version)
process_labels_module.get_process_labels = lambda: process_profile

try:
    st.download_button = record_download_button
    st.session_state["production_month_range_v2"] = ("2026-08", "2026-08")
    PAGE_NAME = "standard_target_capa.py"
    page = Path(capa_simulation.__file__).resolve().parents[2] / "app_pages" / PAGE_NAME
    exec(compile(page.read_text(encoding="utf-8"), str(page), "exec"))
finally:
    reference_cache.get_effective_reference_version = original_reference_version
    persistence_cache.load_global_route_load_exceptions = original_route_load_exceptions
    reference_cache.get_effective_reference_tables = original_reference_tables
    equipment_cache.get_equipment_repository = original_equipment_repository
    scenario_state.ensure_active_scenario = original_ensure_active
    scenario_state.scenario_table = original_scenario_table
    scenario_state.scenario_month_table = original_scenario_month_table
    simulation_cache.get_scenario_capacity_and_demand = original_capacity_and_demand
    hierarchical_table.render_hierarchical_monthly_table = original_hierarchical_render
    process_labels_module.get_process_labels = original_get_process_labels
    st.download_button = original_download_button
」 (소스 조각)
  - 같음 「ST-20」 — code · alert · keep
  - 같음 「대당 Capa 계산 멈춤 — 기준 정보 「효율」 빈 칸 2건을 채움」 — short · alert · keep
  - 같음 「기준 정보」 — page · alert · keep
  - 안 보임 「RQ_RUN_RATE」 (소스 조각) — full · alert · keep

## UI-NTF-09 · 되돌릴 수 없는 결과는 누르기 전에 보이게

> 판단: 이 단추를 잘못 눌렀을 때 되돌릴 길이 있나? 없다면 그 결과가 누르기 전에 보이나(풍선 · 확인 창 · 곁 한 줄)? 확인 창 글이 값 줄 · 체크 글의 수를 넘어 문장을 늘어놓지 않나?

- [ ] 창을 연 회차에 빈칸이 「그대로 둠」이라는 것과 되돌릴 수 없다는 것을 알림창으로 알리고 (설계 규칙 UI-NTF-09 — 창 안에는 글 · 칸 풍선이 없다, 2026-11-05 검수 static-37), 빈칸 행은 저장소로 넘기지 않는다. — `tests/test_standard_target_capa_page.py::test_availability_paste_keeps_blank_cells_and_says_so_before_applying` · 확신 중 · 규칙 UI-NTF-09
  - 같음 「PA-01」 — code
  - 보임 「비운 칸은 저장된 값」 — value
  - 보임 「「0 대」」 — value
  - 보임 「되돌릴 수 없습니다」 — value

## UI-PRF-01 · 데이터가 안 바뀌는 조작은 다시 돌지 않는다

> 판단: 이 조작 뒤 서버가 다시 계산해야 할 값이 있나? 팝업이면 다시 연 창의 서버 판정(여는 알림 · 확인 체크 잠금)이 처음 연 때와 같고, 팝업이 채운 공용 저장값이 남의 저장을 덮지 않나?

- [ ] 「가용설비 붙여넣기」 를 여닫아도 페이지를 다시 계산하지 않는다 — 여는 콜백 뒤 호스트 (`standard_target_dialog_host`)만 돌고 닫기도 호스트만 돈다(2026-11-08 사용자 결정 U5, 설계 규칙 UI-PRF-01). 팝업은 호스트가 앱 전체 회차에 잡아 둔 이벤트 칸 한 자리에 서고 그 자리로 돌아간다. — `tests/test_standard_target_capa_page.py::test_opening_and_closing_the_paste_dialog_runs_only_its_host` · 확신 중 · 규칙 UI-PRF-01
  - 같음 「html」
- [ ] 호스트만 도는 여는 회차에도 양식은 지금 저장값을 싣는다 — 페이지가 마지막 앱 전체 회차에 읽은 값이 아니라 팝업 본문이 다시 읽는다(`components/dialog_host.py` 쓰는 쪽이 지키는 것 1). 옛 값을 실으면 「고칠 칸만 고치고 양식을 통째로 되붙인다」 는 이 창의 쓰는 법대로 쓸 때 그 사이 남이 저장한 값을 알림 없이 덮는다(리비전 없는 upsert). — `tests/test_standard_target_capa_page.py::test_the_paste_template_carries_what_another_session_saved_after_the_page_round` · 확신 중 · 규칙 UI-PRF-01
  - 같음 「9.0」
  - 같음 「4.0」

## UI-TXT-01 · 설명 문장을 늘 띄워 두지 않는다

> 판단: 이 글을 지우면 사용자가 무엇을 못 하게 되나? 답이 없으면 지우고, 있으면 UI-TXT-02 의 갈 곳 넷 가운데 어디로 갈지 먼저 본다.

- [ ] 저장된 주차별 가용설비가 0건이면 가용대수를 곱하는 「일 표준 가능량」·「가용대수」만 빈 결과 한 줄로 멈춘다(평문 — 넣는 곳은 Guide, 설계 규칙 UI-TXT-01 · 04). 「대당 일 Capa」 는 가용대수 이전 단계라 표가 서고, 「로직 분석」 은 고르는 칸과 근거(가용대수 빈칸)를 보인다 — 한 줄만 넣었을 때와 같은 화면이다. 지울 저장값이 없어 잠긴 「입력 초기화」 는 까닭 풍선을 단다(UI-INP-07). — `tests/test_standard_target_capa_page.py::test_an_empty_availability_stops_only_the_views_that_multiply_by_it` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption
  - 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption · segmented_control
  - 안 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption · segmented_control
  - 보임 「주차별 대당 일 Capa」 — value · subheader · segmented_control
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(100.0 / 31.0)`
  - 보임 「일 표준 가능량 로직 분석」 — value · subheader · selectbox · segmented_control
  - 다름 「-」 — label · value · metric · selectbox · segmented_control
  - 보임 「일 표준 가능량 (매)」 — label · value · metric · selectbox · segmented_control
- [ ] (standard target page analyzes one selected process week) — `tests/test_standard_target_capa_page.py::test_standard_target_page_analyzes_one_selected_process_week` · 확신 중 · 규칙 UI-INP-07, UI-TXT-01
  - 같음 「Weeknum · 공정 · 소요기준 · 양산 · 제품 · Stack · WF 속성」 차례 — label · selectbox · segmented_control
  - 보임 「산출 근거를 그릴 한 건이 아직 없습니다.」 — value · caption · segmented_control
  - 보임 「Weeknum」 — help · selectbox · segmented_control
  - 보임 「일 표준 가능량 로직 분석」 — value · subheader · selectbox · segmented_control
  - 보임 「일 표준 가능량 (매)」 — label · metric · selectbox · segmented_control
  - 수 segmented_control = `2` — dataframe · selectbox · segmented_control

## UI-TXT-03 · 값 요약 · 길 안내 문장을 머리에 달지 않는다 — 바로 가기도 두지 않는다

> 판단: 이 글은 값을 보이나, 길을 말하나? 길이면 지우고 바로 가기도 세우지 않는다 — 고치는 곳은 Guide · 풍선이 말한다.

- [ ] 누락 목록은 상태 알림 `ST-17` 줄의 표다(2026-11-05 사용자 요청(검수표)) — 화면은 표시명, CSV 는 양식에 그대로 쓸 원본이고, 붙여넣을 원본이 어디 있는지는 공정 칸 머리 풍선이 알린다 — 본문 접힘 · 길 안내 글은 없다(설계 규칙 UI-TXT-03 · 04 「숨은 데이터 안내는 칸 머리 표지 + 풍선」). — `tests/test_standard_target_capa_page.py::test_missing_availability_table_shows_the_display_name_with_a_source_notice` · 확신 중 · 규칙 UI-TXT-03
  - 안 보임 「누락 공정·주차 확인」 — label · expander
  - 같음 「26-W33」 차례 — alert
  - 보임 「「가용설비 붙여넣기」 창 양식」 — help · alert
  - 앞이 같음 「Capa_Standard_Target_Missing_Availability_」 — file · alert

## UI-TXT-04 · 자리 글은 값 · 표지만, 내역 · 설명은 옮긴다

> 판단: 이 글은 값 · 표지 · 내역 · 설명 가운데 무엇인가? 값 · 표지가 아니면 자리에서 뺀다 — 서술어가 없어도 건수 · 목록을 늘어놓으면 내역이다.

- [ ] 지금 조회범위에서 뺀 행 수는 `예외 처리 공정` 표의 칸이 아니라 공정 칸 머리 풍선이다(2026-11-08 사용자 답 d8 — 조건의 내역을 칸에 늘 두지 않는다, 설계 규칙 UI-TXT-04). — `tests/test_standard_target_capa_page.py::test_the_excluded_row_count_is_the_process_column_tip` · 확신 중 · 규칙 UI-TXT-04
  - 같음 「공정 · 제외 대상 · 적용 내용」 차례 — columns · value
  - 같음 「현재 조회범위 제외 행: 0」 — help · columns

## 규칙 id 없음 — 시험 파일별

### tests/test_area_b_alerts.py

- [ ] 일부 주차만 비어 화면을 그리는 자리도 멈춘 자리(`WIP-01`)와 같은 원칙이다 — 자리에 「표준 목표에서 주차별 가용설비 입력」 링크가 없고(네비게이션 없는 시험에서 링크가 물러서는 캡션 글도 없다), 길은 그 Alarm 줄의 「그 화면으로」 다. 줄의 화면 칸 · 주소가 재공 현황이 아니라 표준 목표다. — `tests/test_area_b_alerts.py::test_a_part_unset_wip_keeps_no_link_and_the_alarm_opens_the_target` · 확신 상 · 파일 단위 규칙 UI-NTF-02, UI-NTF-08
  - 같음 「표준 미설정」 — label · metric
  - 앞이 같음 「재공 현황 — 」 — full
- [ ] 빈 칸이 없는 회차도 같은 코드로 부르고(해소) 줄의 화면 칸 · 주소는 그대로 표준 목표다 — 해소 표지가 줄을 재공 현황으로 돌려 놓지 않는다. — `tests/test_area_b_alerts.py::test_a_wip_baseline_alert_resolves_on_the_same_row_target` · 확신 상 · 파일 단위 규칙 UI-NTF-02, UI-NTF-08
  - 손으로 봄(위 문장으로)

### tests/test_e2e_boundary_week.py

- [ ] 조회 시작일 2026-02-01 이 든 26-W05 는 1월 귀속이다. 그래도 결과표에 나와야 한다. — `tests/test_e2e_boundary_week.py::test_the_page_keeps_the_week_that_holds_the_requested_start_date` · 확신 중
  - 보임 「26-W05」 — captured_week_columns · session_state
  - 보임 「26-W14」 — captured_week_columns · session_state
  - 같음 화면 값 `captured_week_columns` = `QUERY_WEEKS`
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(DAILY_STANDARD)`
  - 안 보임 「가용대수가 없어」 — value · warning
- [ ] 화면이 스스로 제시한 선택지를 다 고르면 결과가 나와야 한다. — `tests/test_e2e_boundary_week.py::test_the_page_logic_analysis_runs_on_a_month_boundary_week` · 확신 중
  - 보임 「26-W14」 — options · selectbox · segmented_control
  - 보임 「일 표준 가능량 (매)」 — label · value · metric · selectbox · segmented_control

### tests/test_grade_ui_calc.py

- [ ] (standard target paste and clear are the managers) — `tests/test_grade_ui_calc.py::test_standard_target_paste_and_clear_are_the_managers` · 확신 상 · 파일 단위 규칙 UI-CON-03, UI-INP-07, UI-NTF-03, UI-NTF-05, UI-NTF-09, UI-STA-04, UI-STA-05
  - 손으로 봄(위 문장으로)

### tests/test_standard_target_capa_page.py

- [ ] 맞춘 뒤 사용자가 조회일을 고르면 그 값이 사용자 값이다 — 넓혀도 옛 값으로 돌아가지 않는다. — `tests/test_standard_target_capa_page.py::test_a_date_chosen_while_narrowed_stays_when_the_period_widens` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] 팝업 본문이 저장값을 다시 읽지 못하면(설비 DB 잠김 등) 옛 값으로 양식을 만들지 않는다 — 알림창으로 거절하고 글 칸 · 양식을 세우지 않는다. — `tests/test_standard_target_capa_page.py::test_a_saved_availability_the_dialog_cannot_read_refuses_instead_of_an_old_template` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 「FL-04」 — code
  - 안 보임 text_area — text_area
  - 안 보임 「dialog_standard_target_availability_template」 (소스 조각)
- [ ] 「입력 초기화」 를 사람 속도(0.15~0.3초)로 두 번 누르면 앱 전체가 흰 화면이 됐다(2026-10-27 E2E — 「Cannot set a node at a delta path」). — `tests/test_standard_target_capa_page.py::test_a_second_press_of_the_closed_clear_dialog_does_not_rerun_its_body` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `clear_calls` = `1`
  - 보임 「주차별 가용설비 입력을 비웠습니다.」 — value · checkbox · button
- [ ] 붙여넣기 적용은 원본(설비 DB)을 바꾼다 — 팝업 회차 뒤 앱 전체 회차가 돌아 결과 상자가 새 값으로 다시 그려지고 팝업은 닫힌다. — `tests/test_standard_target_capa_page.py::test_applying_the_paste_reruns_the_whole_page` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 안 보임 화면 값 `standard_target_open_dialog`
  - 보임 「주차별 가용설비 최신본을 저장했습니다. 서버를 재시작해도 유지됩니다.」 — value
- [ ] 계산 블록은 다른 페이지와 같은 예외 튜플로 받는다. 서비스 예외 문구는 그대로 보인다. — `tests/test_standard_target_capa_page.py::test_calculation_block_failure_is_reported_on_the_page` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 다름 「
from pathlib import Path

import pandas as pd
import streamlit as st
from custom_key_tables import with_blank_custom

import capa_simulation
import capa_simulation.components.hierarchical_monthly_table as hierarchical_table
import capa_simulation.components.process_labels as process_labels_module
import capa_simulation.io.reference_cache as reference_cache
import capa_simulation.persistence.cache as persistence_cache
import capa_simulation.persistence.equipment_cache as equipment_cache
import capa_simulation.scenario_state as scenario_state
import capa_simulation.services.simulation_cache as simulation_cache
from capa_simulation.services.month_filter import filter_month_range
from capa_simulation.persistence.models import RouteLoadExceptionState


display_order = pd.DataFrame(
    columns=[
        "페이지 구분",
        "탭 구분",
        "정렬우선순위",
        "분류컬럼",
        "정렬방식",
        "분류값",
        "값표시순서",
        "활성여부",
    ]
)
scenario_tables = {
    name: pd.DataFrame()
    for name in (
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_LOT_RATIO",
        "RQ_WF_RATIO",
        "RQ_PKG_PLAN",
        "RQ_YLD",
        "RQ_REQB",
        # RQ_CHIP_QTY·RQ_CHIP_EQ 는 가상 제품 복제 등록을 위해 시나리오 소유로 승격됐다.
        "RQ_CHIP_QTY",
        "RQ_CHIP_EQ",
    )
}
scenario_tables["RQ_UPEH"] = pd.DataFrame({"생산계획년월": [202608]})
scenario_tables["RQ_RUN_DAY"] = pd.DataFrame(
    {"생산계획년월": [202608], "공정": ["Process-A"], "RUN_DAY": [31.0]}
)
scenario_tables["RQ_PKG_PLAN"] = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "생산수량": [50.0],
    }
)
scenario_tables["RQ_PKG_PLAN"] = with_blank_custom(scenario_tables["RQ_PKG_PLAN"])
scenario_tables["RQ_REQB"] = pd.DataFrame(
    {"공정": ["Process-A", "Process-B"], "양산구분": ["양산", "양산"]}
)
active = {
    "reference_version": 1,
    "revision": 1,
    # 계산 캐시 키. 프로세스 전역 캐시라 다른 테스트 파일의 가짜 active 와 겹치면 안 된다.
    "content_token": "test-standard-target-capa-page",
    "tables": scenario_tables,
}
reference_tables = {
    "RQ_MODULE": pd.DataFrame(),
    "RQ_CHIP_QTY": pd.DataFrame(),
    "RQ_DISPLAY_ORDER": display_order,
}
required_equipment = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "공정": ["Process-A"],
        "소요기준": ["WF"],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "WF 구분": ["Core"],
        "부하량": [100.0],
        "소요대수": [1.0],
    }
)
required_equipment = with_blank_custom(required_equipment)
availability = pd.DataFrame(
    {
        "공정": ["Process-A"] * 5,
        "Weeknum": ["26-W32", "26-W33", "26-W34", "26-W35", "26-W36"],
        "가용대수": [2.0] * 5,
    }
)
# 한 주만 지우면 `누락 공정·주차 확인` 안내가 뜬다. 기본은 꺼 두어 다른 테스트의 화면을
# 건드리지 않는다.
DROP_ONE_WEEK = False
if DROP_ONE_WEEK:
    availability = availability.loc[availability["Weeknum"].ne("26-W33")].reset_index(drop=True)

original_reference_version = reference_cache.get_effective_reference_version
original_route_load_exceptions = persistence_cache.load_global_route_load_exceptions
original_reference_tables = reference_cache.get_effective_reference_tables
original_equipment_repository = equipment_cache.get_equipment_repository
original_ensure_active = scenario_state.ensure_active_scenario
original_scenario_table = scenario_state.scenario_table
original_scenario_month_table = scenario_state.scenario_month_table
original_capacity_and_demand = simulation_cache.get_scenario_capacity_and_demand
original_hierarchical_render = hierarchical_table.render_hierarchical_monthly_table


class FakeEquipmentRepository:
    schema_ahead = None

    def load_standard_target_availability(self):
        return availability.copy()

    def save_standard_target_availability(self, data):
        # 붙여넣기 팝업이 저장소에 무엇을 넘겼는지 보려고 잡아 둔다.
        st.session_state["captured_saved_availability"] = data.copy()
        return data.copy()

    def clear_standard_target_availability(self):
        return None

reference_cache.get_effective_reference_version = lambda: 1
persistence_cache.load_global_route_load_exceptions = (
    lambda _path: RouteLoadExceptionState().profile
)
reference_cache.get_effective_reference_tables = lambda: reference_tables
equipment_cache.get_equipment_repository = lambda _path: FakeEquipmentRepository()
scenario_state.ensure_active_scenario = lambda _tables, _version: active
scenario_state.scenario_table = lambda scenario, name: scenario["tables"][name].copy()
# 월 인자를 버리면 화면이 어떤 달을 요청하든 결과가 같아진다. 월 슬라이스가 곧 어떤 주차가
# 살아남는지를 정하므로(월 경계 주차는 조회일의 달 바깥에 귀속될 수 있다) 운영과 같은
# 함수로 실제로 자른다. `tests/test_e2e_boundary_week.py` 가 그 경계를 따로 고정한다.
scenario_state.scenario_month_table = lambda scenario, name, start, end: filter_month_range(
    scenario["tables"][name], start, end, name
)
# 운영에서는 이 래퍼 안에서 월 슬라이스를 한다. 키의 뒤 두 칸이 화면이 계산한 시작·종료 월이다.
simulation_cache.get_scenario_capacity_and_demand = lambda cache_key, **_kwargs: (
    pd.DataFrame(),
    filter_month_range(required_equipment, cache_key[2], cache_key[3], "소요대수 상세"),
)
# 계산 블록이 던지는 예외를 화면이 어떻게 받는지 보려고 갈아끼운다. 기본은 끈다.
RAISE_IN_CALCULATION = None
if RAISE_IN_CALCULATION is not None:

    def raise_in_calculation(*_args, **_kwargs):
        raise RAISE_IN_CALCULATION

    simulation_cache.get_scenario_capacity_and_demand = raise_in_calculation


def capture_table(data, **kwargs):
    st.session_state["captured_week_columns"] = [
        column for column in data.columns if str(column).startswith("26-W")
    ]
    st.session_state["captured_classification_columns"] = kwargs["classification_columns"]
    week_columns = [column for column in data.columns if str(column).startswith("26-W")]
    if week_columns and not data.empty:
        st.session_state["captured_first_week_value"] = float(data.iloc[0][week_columns[0]])


hierarchical_table.render_hierarchical_monthly_table = capture_table

original_download_button = st.download_button


def record_download_button(label, *args, **kwargs):
    # 내보낸 바이트는 위젯 proto 에 실리지 않는다. 파일이 원본 공정명인지 보려면 여기서
    # 잡아 두는 수밖에 없다.
    captured = st.session_state.setdefault("captured_download_data", {})
    captured[kwargs.get("key")] = kwargs.get("data")
    return original_download_button(label, *args, **kwargs)


# 화면 표기만 표시명으로 바꾼다. 페이지는 exec 로 새로 읽히므로 모듈 속성을 갈아끼우면
# 페이지의 `from ... import get_process_labels` 가 이 가짜를 집는다.
APPLY_RENAME = False
original_get_process_labels = process_labels_module.get_process_labels
# **표시명이 없는 경우에도 반드시 갈아끼운다.** 진짜 `get_process_labels` 는
# `settings.DUCKDB_PATH` 의 **공용 프로필**을 읽는데, 그것은 시나리오가 아니라 그 PC 의 DB 에
# 딸린 상태다. 갈아끼우지 않으면 이 테스트는 「이 PC 에는 표시명이 없다」에 기대게 되고,
# 표시명을 실제로 쓰는 환경에서는 같은 코드에서 실패한다 — 사내 실데이터에서 그렇게 됐다.
if APPLY_RENAME:
    rename_rules = pd.DataFrame(
        [("Process-A", "가공"), ("Pre B/D", "선다이싱")],
        columns=["공정", "표시명"],
    )
    rename_version = 7
else:
    rename_rules = pd.DataFrame(columns=["공정", "표시명"])
    rename_version = 0
process_profile = process_labels_module.process_labels_from_rules(rename_rules, rename_version)
process_labels_module.get_process_labels = lambda: process_profile

try:
    st.download_button = record_download_button
    st.session_state["production_month_range_v2"] = ("2026-08", "2026-08")
    PAGE_NAME = "standard_target_capa.py"
    page = Path(capa_simulation.__file__).resolve().parents[2] / "app_pages" / PAGE_NAME
    exec(compile(page.read_text(encoding="utf-8"), str(page), "exec"))
finally:
    reference_cache.get_effective_reference_version = original_reference_version
    persistence_cache.load_global_route_load_exceptions = original_route_load_exceptions
    reference_cache.get_effective_reference_tables = original_reference_tables
    equipment_cache.get_equipment_repository = original_equipment_repository
    scenario_state.ensure_active_scenario = original_ensure_active
    scenario_state.scenario_table = original_scenario_table
    scenario_state.scenario_month_table = original_scenario_month_table
    simulation_cache.get_scenario_capacity_and_demand = original_capacity_and_demand
    hierarchical_table.render_hierarchical_monthly_table = original_hierarchical_render
    process_labels_module.get_process_labels = original_get_process_labels
    st.download_button = original_download_button
」 (소스 조각)
- [ ] 입력 초기화는 되돌릴 수 없다. 팝업에서 확인해야 버튼이 눌린다. — `tests/test_standard_target_capa_page.py::test_clearing_the_availability_asks_first` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 안 보임 warning — warning
  - 같음 「PA-01」 — code
  - 보임 「모든 공정·모든 주차」 — value
  - 보임 「필터·기간 밖」 — value
- [ ] 선택된 표시 항목을 다시 눌러도 선택이 비지 않는다 — 선택 표시와 본문이 늘 같은 항목이다. — `tests/test_standard_target_capa_page.py::test_clicking_the_selected_output_item_again_keeps_it_selected` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 보임 「주차별 가용대수」 — value · subheader · segmented_control
  - 같음 「가용대수」 segmented_control `standard_target_output_metric` — value · segmented_control
  - 같음 화면 값 `standard_target_output_metric` = `가용대수`
- [ ] 두 칸이 한꺼번에 기간 밖이면 한쪽 끝 하나로 몰려 한 날이 된다. 맞춤으로 바뀐 값은 기간을 넓힐 때 돌아온다 — 돌아오는 일은 사용자가 고른 값이라 다시 알리지 않는다. — `tests/test_standard_target_capa_page.py::test_dates_fitted_to_a_narrowed_period_come_back_when_it_widens` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] 닫기(X · 바깥 · Esc)는 호스트만 돌아 Streamlit 이 팝업의 글 칸 값을 거두지 않는다 — 호스트가 그 값을 지운다(`render(widget_keys=)`). 남기면 앱 전체 회차 없이 다시 연 창에서 여는 알림 PA-01 이 뜨지 않는다(`paste_form.announce_on_open` 은 글 칸 값이 없을 때 방금 열린 것으로 본다). — `tests/test_standard_target_capa_page.py::test_dismissing_the_paste_dialog_drops_its_text_so_reopening_announces_again` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 「PA-01」 차례 — code
  - 같음 화면 값 `standard_target_availability_clipboard_text` = `남은글	26-W46	1`
  - 안 보임 화면 값 `standard_target_open_dialog`
  - 안 보임 화면 값 `standard_target_availability_clipboard_text`
  - 같음 「」 text_area `standard_target_availability_clipboard_text` — value · text_area
- [ ] `예외 처리 공정` 안내는 CSV 출구가 없는 순수 표시 상수 표다. — `tests/test_standard_target_capa_page.py::test_exception_process_notice_shows_the_display_name` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] (exception process notice stays original without a rename profile) — `tests/test_standard_target_capa_page.py::test_exception_process_notice_stays_original_without_a_rename_profile` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] 가용대수가 비어 결과 계산 전에 멈추는 회차에도 `예외 처리 공정` 표가 선다. — `tests/test_standard_target_capa_page.py::test_exception_rows_are_shown_even_when_the_availability_is_empty` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 보임 「저장된 주차별 가용대수가 없습니다.」 — value · caption
  - 보임 「현재 조회범위 제외 행: 0」 — columns
- [ ] 여섯째 자리까지 더 적어도 다시 셈할 수 없는 줄(소요대수 0.0000003 → 「0.00」)은 처음 자리로 적고 등호를 「≈」 로 둔다(9장 「화면 숫자는 검산되어야 한다」) — 맞는 줄은 그대로 「=」 다. — `tests/test_standard_target_capa_page.py::test_logic_analysis_formula_marks_an_unmatched_line_approximate` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 「100.00 · ÷ · 0.00 · ≈」 차례
- [ ] 식에 적힌 인수로 다시 셈하면 적힌 결과가 나온다 — 소요대수 1.49386 을 1.49 로, 대당 일 Capa 를 둘째 자리로 깎아 적어 「54,698.63 ÷ 1.49 = 36,615.63」·「1,181.15 × 40.0 = 47,245.98」 처럼 어긋났다(2026-10-26 E2E). 결과는 위 카드 값 그대로고, 맞는 인수(RUN_DAY 31.0)는 늘리지 않는다. — `tests/test_standard_target_capa_page.py::test_logic_analysis_formula_recomputes_to_the_written_results` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 「=」 (소스 조각)
  - 같음 「31.0」
- [ ] 로직 분석은 다른 표시 항목을 보는 동안 그려지지 않는다. 돌아왔을 때 7단계 선택을 처음부터 다시 고르지 않게 선택이 남아야 한다. — `tests/test_standard_target_capa_page.py::test_logic_analysis_selections_survive_switching_the_output_item` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 보임 「일 표준 가능량 (매)」 — label · metric · selectbox · segmented_control
  - 안 보임 metric — metric · segmented_control · selectbox
- [ ] 가용대수가 없어 빈칸인 공정·주차 건수는 자리에 경고 상자로 그리지 않고 상태 알림(`ST-17`)으로 낸다 — 목록은 그 줄의 표다. 가용대수를 곱하지 않는 지표로 바꾸면 「없음」 표지(해소)다. 범위는 활성 리비전 내용과 조회일이다. — `tests/test_standard_target_capa_page.py::test_missing_availability_is_a_state_alert_not_a_box` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 안 보임 warning — warning
  - 같음 「check」 — level · alert · code
  - 앞이 같음 「가용대수가 없는 공정·주차 1건」 — short · alert · code
  - 보임 「가용설비 붙여넣기」 — full · alert · code
  - 보임 「「표시 항목」 줄 오른쪽 끝 「가용설비 붙여넣기」」 — full · alert · code
  - 안 보임 「작업 줄」 — full · alert · code
  - 안 보임 「tables」 — alert · code · segmented_control
- [ ] 표시명이 없으면 표의 공정이 곧 원본이라 공정 칸 풍선을 달지 않는다. — `tests/test_standard_target_capa_page.py::test_missing_availability_table_without_display_names_has_no_source_notice` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] 조회기간을 바꾼 뒤 과거 리비전을 열어도 페이지가 죽지 않고 범위 안으로 맞춘다. 맞춘 일은 사건 알림이다 — 조회일 칸이 접힌 카드라 본문에 글을 두면 결과 상자가 그 회차에만 밀린다. — `tests/test_standard_target_capa_page.py::test_saved_view_date_outside_the_current_period_is_clamped_with_a_notice` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `standard_target_start_date` = `date(2026, 8, 1)`
  - 같음 화면 값 `standard_target_end_date` = `date(2026, 8, 31)`
  - 보임 「조회일이 현재 조회기간 밖이라 2026-08-01 ~ 2026-08-31 안으로」 — value
  - 같음 「FL-03」 — code
  - 안 보임 warning — warning
- [ ] (saved view dates in reverse order are corrected) — `tests/test_standard_target_capa_page.py::test_saved_view_dates_in_reverse_order_are_corrected` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `standard_target_end_date` = `date(2026, 8, 25)`
  - 보임 「시작일이 종료일보다 늦어」 — value
  - 안 보임 「조회기간 밖이라」 — value
- [ ] 옵션 문자열이 바뀌어도 저장된 값 때문에 위젯 생성이 실패하지 않는다. — `tests/test_standard_target_capa_page.py::test_saved_view_settings_outside_the_current_options_fall_back` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `standard_target_output_metric` = `일 표준 가능량`
  - 같음 화면 값 `standard_target_detail_level` = `제품정보`
  - 같음 화면 값 `captured_classification_columns` = `['공정', '소요기준', '양산구분', '제품정보']`
- [ ] (standard target page renders weeknum plotly table) — `tests/test_standard_target_capa_page.py::test_standard_target_page_renders_weeknum_plotly_table` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `captured_week_columns` = `['26-W32', '26-W33', '26-W34', '26-W35']`
  - 같음 화면 값 `captured_classification_columns` = `['공정', '소요기준']`
  - 같음 「공정 필터」 — label · multiselect · sidebar
  - 같음 「PKG 기준」 — label · toggle · sidebar
  - 안 보임 multiselect — multiselect · main
  - 안 보임 toggle — toggle · main
  - 같음 「standard_target_output_metric」 차례 — toggle · sidebar · segmented_control · main
  - 안 보임 segmented_control — segmented_control · sidebar
  - 보임 「예외 처리 공정」 — label · expander
  - 안 보임 text_area — text_area
  - 같음 「가용설비 표 붙여넣기」 — label · text_area
  - 같음 화면 값 `captured_classification_columns` = `['공정', '소요기준', '양산구분', '제품정보']`
- [ ] (standard target page toggles pkg equivalent output) — `tests/test_standard_target_capa_page.py::test_standard_target_page_toggles_pkg_equivalent_output` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(200.0 / 31.0)`
  - 같음 화면 값 `captured_first_week_value` = `pytest.approx(100.0 / 31.0)`
  - 보임 「주차별 일 표준 가능량 (PKG Kea)」 — value · subheader · toggle
- [ ] 맞춘 회차가 계산 멈춤으로 끊겨도 알림은 그 회차에 나간다 — 세션에 남으면 기간을 바꾼 뒤 정상 회차가 지나간 기간을 적은 글을 꺼내 맞춘 일이 없는 회차에 거짓 알림이 된다. — `tests/test_standard_target_capa_page.py::test_the_clamp_notice_goes_out_on_the_round_a_calculation_stop_cuts_short` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 다름 「
from pathlib import Path

import pandas as pd
import streamlit as st
from custom_key_tables import with_blank_custom

import capa_simulation
import capa_simulation.components.hierarchical_monthly_table as hierarchical_table
import capa_simulation.components.process_labels as process_labels_module
import capa_simulation.io.reference_cache as reference_cache
import capa_simulation.persistence.cache as persistence_cache
import capa_simulation.persistence.equipment_cache as equipment_cache
import capa_simulation.scenario_state as scenario_state
import capa_simulation.services.simulation_cache as simulation_cache
from capa_simulation.services.month_filter import filter_month_range
from capa_simulation.persistence.models import RouteLoadExceptionState


display_order = pd.DataFrame(
    columns=[
        "페이지 구분",
        "탭 구분",
        "정렬우선순위",
        "분류컬럼",
        "정렬방식",
        "분류값",
        "값표시순서",
        "활성여부",
    ]
)
scenario_tables = {
    name: pd.DataFrame()
    for name in (
        "RQ_RUN_RATE",
        "RQ_VITAL",
        "RQ_LOT_RATIO",
        "RQ_WF_RATIO",
        "RQ_PKG_PLAN",
        "RQ_YLD",
        "RQ_REQB",
        # RQ_CHIP_QTY·RQ_CHIP_EQ 는 가상 제품 복제 등록을 위해 시나리오 소유로 승격됐다.
        "RQ_CHIP_QTY",
        "RQ_CHIP_EQ",
    )
}
scenario_tables["RQ_UPEH"] = pd.DataFrame({"생산계획년월": [202608]})
scenario_tables["RQ_RUN_DAY"] = pd.DataFrame(
    {"생산계획년월": [202608], "공정": ["Process-A"], "RUN_DAY": [31.0]}
)
scenario_tables["RQ_PKG_PLAN"] = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "생산수량": [50.0],
    }
)
scenario_tables["RQ_PKG_PLAN"] = with_blank_custom(scenario_tables["RQ_PKG_PLAN"])
scenario_tables["RQ_REQB"] = pd.DataFrame(
    {"공정": ["Process-A", "Process-B"], "양산구분": ["양산", "양산"]}
)
active = {
    "reference_version": 1,
    "revision": 1,
    # 계산 캐시 키. 프로세스 전역 캐시라 다른 테스트 파일의 가짜 active 와 겹치면 안 된다.
    "content_token": "test-standard-target-capa-page",
    "tables": scenario_tables,
}
reference_tables = {
    "RQ_MODULE": pd.DataFrame(),
    "RQ_CHIP_QTY": pd.DataFrame(),
    "RQ_DISPLAY_ORDER": display_order,
}
required_equipment = pd.DataFrame(
    {
        "생산계획년월": [202608],
        "공정": ["Process-A"],
        "소요기준": ["WF"],
        "양산구분": ["양산"],
        "제품정보": ["Product-A"],
        "Stack": ["8H"],
        "Capa Code": ["CAPA-A"],
        "Customer": ["Customer-A"],
        "CS": ["MP"],
        "WF 구분": ["Core"],
        "부하량": [100.0],
        "소요대수": [1.0],
    }
)
required_equipment = with_blank_custom(required_equipment)
availability = pd.DataFrame(
    {
        "공정": ["Process-A"] * 5,
        "Weeknum": ["26-W32", "26-W33", "26-W34", "26-W35", "26-W36"],
        "가용대수": [2.0] * 5,
    }
)
# 한 주만 지우면 `누락 공정·주차 확인` 안내가 뜬다. 기본은 꺼 두어 다른 테스트의 화면을
# 건드리지 않는다.
DROP_ONE_WEEK = False
if DROP_ONE_WEEK:
    availability = availability.loc[availability["Weeknum"].ne("26-W33")].reset_index(drop=True)

original_reference_version = reference_cache.get_effective_reference_version
original_route_load_exceptions = persistence_cache.load_global_route_load_exceptions
original_reference_tables = reference_cache.get_effective_reference_tables
original_equipment_repository = equipment_cache.get_equipment_repository
original_ensure_active = scenario_state.ensure_active_scenario
original_scenario_table = scenario_state.scenario_table
original_scenario_month_table = scenario_state.scenario_month_table
original_capacity_and_demand = simulation_cache.get_scenario_capacity_and_demand
original_hierarchical_render = hierarchical_table.render_hierarchical_monthly_table


class FakeEquipmentRepository:
    schema_ahead = None

    def load_standard_target_availability(self):
        return availability.copy()

    def save_standard_target_availability(self, data):
        # 붙여넣기 팝업이 저장소에 무엇을 넘겼는지 보려고 잡아 둔다.
        st.session_state["captured_saved_availability"] = data.copy()
        return data.copy()

    def clear_standard_target_availability(self):
        return None

reference_cache.get_effective_reference_version = lambda: 1
persistence_cache.load_global_route_load_exceptions = (
    lambda _path: RouteLoadExceptionState().profile
)
reference_cache.get_effective_reference_tables = lambda: reference_tables
equipment_cache.get_equipment_repository = lambda _path: FakeEquipmentRepository()
scenario_state.ensure_active_scenario = lambda _tables, _version: active
scenario_state.scenario_table = lambda scenario, name: scenario["tables"][name].copy()
# 월 인자를 버리면 화면이 어떤 달을 요청하든 결과가 같아진다. 월 슬라이스가 곧 어떤 주차가
# 살아남는지를 정하므로(월 경계 주차는 조회일의 달 바깥에 귀속될 수 있다) 운영과 같은
# 함수로 실제로 자른다. `tests/test_e2e_boundary_week.py` 가 그 경계를 따로 고정한다.
scenario_state.scenario_month_table = lambda scenario, name, start, end: filter_month_range(
    scenario["tables"][name], start, end, name
)
# 운영에서는 이 래퍼 안에서 월 슬라이스를 한다. 키의 뒤 두 칸이 화면이 계산한 시작·종료 월이다.
simulation_cache.get_scenario_capacity_and_demand = lambda cache_key, **_kwargs: (
    pd.DataFrame(),
    filter_month_range(required_equipment, cache_key[2], cache_key[3], "소요대수 상세"),
)
# 계산 블록이 던지는 예외를 화면이 어떻게 받는지 보려고 갈아끼운다. 기본은 끈다.
RAISE_IN_CALCULATION = None
if RAISE_IN_CALCULATION is not None:

    def raise_in_calculation(*_args, **_kwargs):
        raise RAISE_IN_CALCULATION

    simulation_cache.get_scenario_capacity_and_demand = raise_in_calculation


def capture_table(data, **kwargs):
    st.session_state["captured_week_columns"] = [
        column for column in data.columns if str(column).startswith("26-W")
    ]
    st.session_state["captured_classification_columns"] = kwargs["classification_columns"]
    week_columns = [column for column in data.columns if str(column).startswith("26-W")]
    if week_columns and not data.empty:
        st.session_state["captured_first_week_value"] = float(data.iloc[0][week_columns[0]])


hierarchical_table.render_hierarchical_monthly_table = capture_table

original_download_button = st.download_button


def record_download_button(label, *args, **kwargs):
    # 내보낸 바이트는 위젯 proto 에 실리지 않는다. 파일이 원본 공정명인지 보려면 여기서
    # 잡아 두는 수밖에 없다.
    captured = st.session_state.setdefault("captured_download_data", {})
    captured[kwargs.get("key")] = kwargs.get("data")
    return original_download_button(label, *args, **kwargs)


# 화면 표기만 표시명으로 바꾼다. 페이지는 exec 로 새로 읽히므로 모듈 속성을 갈아끼우면
# 페이지의 `from ... import get_process_labels` 가 이 가짜를 집는다.
APPLY_RENAME = False
original_get_process_labels = process_labels_module.get_process_labels
# **표시명이 없는 경우에도 반드시 갈아끼운다.** 진짜 `get_process_labels` 는
# `settings.DUCKDB_PATH` 의 **공용 프로필**을 읽는데, 그것은 시나리오가 아니라 그 PC 의 DB 에
# 딸린 상태다. 갈아끼우지 않으면 이 테스트는 「이 PC 에는 표시명이 없다」에 기대게 되고,
# 표시명을 실제로 쓰는 환경에서는 같은 코드에서 실패한다 — 사내 실데이터에서 그렇게 됐다.
if APPLY_RENAME:
    rename_rules = pd.DataFrame(
        [("Process-A", "가공"), ("Pre B/D", "선다이싱")],
        columns=["공정", "표시명"],
    )
    rename_version = 7
else:
    rename_rules = pd.DataFrame(columns=["공정", "표시명"])
    rename_version = 0
process_profile = process_labels_module.process_labels_from_rules(rename_rules, rename_version)
process_labels_module.get_process_labels = lambda: process_profile

try:
    st.download_button = record_download_button
    st.session_state["production_month_range_v2"] = ("2026-08", "2026-08")
    PAGE_NAME = "standard_target_capa.py"
    page = Path(capa_simulation.__file__).resolve().parents[2] / "app_pages" / PAGE_NAME
    exec(compile(page.read_text(encoding="utf-8"), str(page), "exec"))
finally:
    reference_cache.get_effective_reference_version = original_reference_version
    persistence_cache.load_global_route_load_exceptions = original_route_load_exceptions
    reference_cache.get_effective_reference_tables = original_reference_tables
    equipment_cache.get_equipment_repository = original_equipment_repository
    scenario_state.ensure_active_scenario = original_ensure_active
    scenario_state.scenario_table = original_scenario_table
    scenario_state.scenario_month_table = original_scenario_month_table
    simulation_cache.get_scenario_capacity_and_demand = original_capacity_and_demand
    hierarchical_table.render_hierarchical_monthly_table = original_hierarchical_render
    process_labels_module.get_process_labels = original_get_process_labels
    st.download_button = original_download_button
」 (소스 조각)
  - 보임 「조회일이 현재 조회기간 밖이라 2026-08-01 ~ 2026-08-31 안으로」 — value
  - 안 보임 화면 값 `standard_target_date_fit_flash`
- [ ] 「입력 초기화」 는 같은 열림 칸을 쓰되 페이지가 부른다 — 여는 회차는 앱 전체이고, 호스트는 그 값을 지우지 않고 빈 자리만 쓴다. — `tests/test_standard_target_capa_page.py::test_the_clear_dialog_still_opens_with_a_page_round` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 같음 화면 값 `standard_target_open_dialog` = `availability_clear`
- [ ] 줄당 35px 셈은 그려지는 줄보다 커 10행 표 아래에 값 없는 빈 줄이 1칸 넘게 섰다(샘플 관측). 줄이 상한에 들면 내용 높이로 그린다. — `tests/test_standard_target_capa_page.py::test_the_contribution_table_is_as_tall_as_its_rows` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 보임 「content」 (소스 조각)
- [ ] 누락 목록이 알림에 싣기에 크면(`alerts.TABLE_ROW_LIMIT`) 본문 「누락 공정·주차 확인」 펼침이 남는다 — 가용대수를 곱하는 지표에서만 생긴다. 생겼다 사라져도 결과 상자의 주차 표 머리(바로 뒤가 표)는 같은 자리다 — 밀리면 표의 가로 스크롤 컴포넌트가 다시 마운트되어 스크롤 위치를 잃는다. 그때 표의 공정 칸 머리 풍선이 원본 공정명을 말한다. — `tests/test_standard_target_capa_page.py::test_the_missing_availability_notice_does_not_move_the_weekly_table` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 보임 「누락 공정·주차 확인」 — label · expander
  - 보임 「「가용설비 붙여넣기」 창 양식」
  - 안 보임 「tables」 (소스 조각)
  - 보임 「결과 상자 안 「누락 공정·주차 확인」」 — short
  - 안 보임 「누락 공정·주차 확인」 — label · expander · segmented_control
- [ ] 창의 양식은 저장된 가용대수를 싣고, 저장값이 없는 공정·주차는 빈칸이다. — `tests/test_standard_target_capa_page.py::test_weekly_availability_template_carries_saved_counts_and_blanks_the_rest` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)
- [ ] 양식 CSV 는 그대로 되붙는 왕복이다. 표시명이 새면 파서가 공정을 찾지 못한다. — `tests/test_standard_target_capa_page.py::test_weekly_availability_template_keeps_the_original_process_name` · 확신 중 · 파일 단위 규칙 UI-STA-06
  - 손으로 봄(위 문장으로)

### tests/test_standard_target_weekly_cache.py

- [ ] (one edited row outside the hash sample reaches the weekly table) — `tests/test_standard_target_weekly_cache.py::test_one_edited_row_outside_the_hash_sample_reaches_the_weekly_table` · 확신 중
  - 손으로 봄(위 문장으로)

## 확신 하 — 파일 단위 언급 · 조각 import 로만 이은 시험(손 보정 거리)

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
- [ ] 설비 DB 가 비면 입력 표가 없는 이 화면에 "입력 표에 행이 없습니다" 오류가 떴다. 채울 입력이 빠진 멈춤은 「데이터 Error」 마크다 — 자리에 노란 상자 · 「표준 목표 열기」 링크가 없고 글은 알림이며, 그 줄의 「그 화면으로」 가 표준 목표를 연다. — `tests/test_wip_status_page.py::test_an_empty_equipment_db_stops_with_the_mark_and_the_alarm_opens_the_target` · 확신 하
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

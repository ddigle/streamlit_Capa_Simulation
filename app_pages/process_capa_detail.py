# Purpose: 공정 하나의 산출 근거·부족한 달·메우는 설비 일정을 잇는 「공정 Capa 상세」를 그린다.

"""공정 Capa 상세 — 공정 하나의 산출 근거 → 부족한 달 → 그 달을 메우는 설비 일정을 잇는 화면.

정체성(2026-10-22 사용자 요청): **어느 화면에서든 공정 하나를 눌러 바로 깊게 보는 목적지**다. 공정
전부의 진척 관리는 필요 단축 일정이 맡는다.

차례(2026-10-15 사용자 결정 4 — 목업 그대로, CSV 는 표 곁 · 맨 아래 필요 단축 일정 링크는 그 화면
카드에서 온 방문만 뺌 — 2026-11-10 답 Q2-8, KPI 아래 다음 화면 줄은 걷고 표 도구 줄에 「시트
엑셀」 — 2026-11-10 보드 c2-picked):

0. **머리** — 공정 표시명과 배지 둘(`Static · Core Data`, 설비 일정 상태), 그 옆 ◀▶(확보 기준
   미달 공정을 최저 확보율이 낮은 차례로 넘긴다 — 세션 값), 오른쪽 끝 「← HOME」 링크, HOME 에서
   왔으면 출처 띠, 필요 단축 일정 카드에서 왔으면 그 카드 출처 띠(주소 인자만 읽는다)와 「←
   필요 단축 일정」. 사이드바 조회 조건 패널의 「공정」 값 칸(하나 고름 — 공용 공정 칸)과
   `공정 상세 조건` 카드 — 제품 거르기(펼친 제품 행에만 걸린다)와 UPEH 가정.
1. **KPI 넷** — 최저 확보율, 확보 기준 미달 달·월 최대 부족, 부족 원인, 대책(설비 일정 기준).
   원인별 다음 화면은 KPI 아래에 두지 않고 근거 패널이 고른 달의 원인으로 단다(2026-11-10 보드
   c2-picked).
2. ~ 7. **본문 프래그먼트**(`components/process_capa_view.render_process_detail_view`, key
   `process_detail_view`) — 표 도구 줄(오른쪽 끝 「이 공정 단축 일정 CSV」 는 설비 일정이 설
   때만, 「시트 엑셀」 은 늘 — 지금 화면 상태 그대로의 상세 시트를 화면 서식째, 조건이 바뀐 회차에만
   만든다),
   결합 월 캔버스(① Static 기준 · ② 일정 가용 · ③ 비가동 · ④ 단축 · ⑤ 비가동 일정 — 2026-11-12
   사용자 답 k-c0), 접힌 산출 근거 패널(그 달 부족 원인의 다음 화면 — 달 칸을 누르면 펼친다).
   시트 범례는 Guide 다. 칸을 누르면 그 구획만 다시 돈다.
8. **정리 줄**(설비 일정이 설 때만) — 값 표지, 필요 단축 일정 화면 링크(그 화면 카드에서 온 방문 —
   도착 「← 필요 단축 일정」 이 같은 길 — 만 빼고 늘, 일정 부족 달이 있는 공정에도 — 2026-11-10 답
   Q2-8 · `shortening_link_needed`).
9. **Guide** — 헤더의 Guide 단추가 따라하기 가이드(`guides/howto/process_capa_detail/`) 옆
   창을 열고, 글 Guide(`guides/process_capa_detail.md`)는 그 창의 「설정 사전」 이다.

입력은 이 화면이 직접 모은다.

- **Static 기준** — 공통 진입(`page_bootstrap`), 유효 기간은 산출 결과처럼 `RQ_REQB` 원천에서
  정한다. 확보율은 키 전용 캐시(`get_scenario_securement_rate`), 요약은 회차마다
  (`build_process_capa_summary` — 판정 기준에 닿는다). 고른 공정의 경로가 조회기간 안에서 모두
  소요기준 BOX · PCB(계산 밖 — `get_unimplemented_basis_processes`)면 ③ 판정 카드가 「소요 없음」
  대신 「계산 밖(소요기준 …)」 이다.
- **설비 일정(참고)** — 설비 DB 의 최신 저장본·Cut-off 를 **읽기만** 한다
  (`PageSpec.uses_equipment_db`). 샘플 fleet 은 쓰지 않는다 — 저장본이 없으면 「설비 일정
  없음」이다. 판정(`dynamic_readiness`)을 통과한 공정만 계획
  (`get_required_shortening_for_target` — 단축 목표는 HOME 설정 → 판정 기준 › 확보 기준을 달마다,
  사용자 결정 2)과 설비 일정(`get_process_equipment_timeline`)을 받는다. 필요 단축 일정 화면의
  공용 조회 조건(설비 DB `0019`)·진척 비교 기준선(`0021`)·세션 칸은 읽지도 쓰지도 않는다(사용자
  결정 1) — 그 화면으로 옮길 때 적는 「강조 공정」 칸 하나만 예외다(공정 필터는 심지 않는다).
- **UPEH 가정**(조건 카드 끝 「이 세션만」 — `components/upeh_assumption_controls.py`, 필요 단축
  일정과 같은 세션 칸) — 100% 가 아니면 구간 달의 소요대수를 ÷f 한 **가정 요약**(이미 받은 확보율
  프레임에 사후로 건다 — 캐시를 쓰지 않는다)과 **가정 계획**(`load_required_shortening_for_target` —
  계획 키 끝 칸의 토큰이 가정 칸을 고른다)을 더 세운다. 판정 기준은 하나다 — 부족 띠·KPI·부족
  원인과 ② · ③ 의 소요는 가정, 가정 전 값은 ① Static 줄과 KPI 회색 줄 「가정 전 n」 에만. 머리에
  배지와 효과 한 줄, 조건 카드에 역산 둘(구간 안 단축 0 · 확보 기준 미달 0)과 「이 값으로」. 기본
  공정·달 고르기·◀▶·HOME 표시 확보율은 Static 확보율 그대로다. 가정 프레임은 시나리오 키 전용
  칸(HOME 과 같은 칸)에 넘기지 않는다.
- **HOME 표시 확보율** — HOME 의 확보율 보정·선행 B/O 를 켜고 왔거나(출처 띠) 지금 HOME 이 그
  토글을 켜 두었으면, HOME 과 같은 함수로 얹은 값을 요약 표 회색 줄로 둔다. 선행 변동률의
  계획은 HOME 과 **같은 캐시 키**(`display_month_range` 범위)로 받는다. 원 확보율과 같으면 줄을
  두지 않는다.

공정·달은 **공정 값 칸보다 먼저** 정한다(`process_detail_state.resolve_process_and_month`)
— HOME 전달 칸 → 주소 인자 → 공용 공정(값이 바뀐 뒤 처음이고 이 목록에서 하나일 때만 — 2026-11-08
사용자 답 P2-2, 보내는 것은 공정 칸에서 직접 고른 공정뿐 — 2026-11-09 보드 C2 (가)) → 세션 →
기본값(기간 최저 확보율 공정, 그 공정의 첫 확보 기준 미달 달). 공정 칸으로 공정을 바꾸면 ◀▶ 처럼
그 공정의 첫 미달 달을 열고 미달이 없으면 보던 달이다. 전달
칸은 그보다도 앞, 부트스트랩 전에 꺼낸다 — 오류로 멈춘 회차가 칸을 남기지 않게. 밖에서
들어온 회차에는 그 길(`from`)이 가리키는 구획을 다시 편다(`reopen_entry_section`).
"""

import re
from datetime import date
from functools import partial
from typing import NoReturn

import pandas as pd
import streamlit as st

from capa_simulation import alerts, shared_process
from capa_simulation.components.app_header import (
    EQUIPMENT_HEADER_HEAD,
    equipment_header_suffix,
    header_lines,
)
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.edit_file_tail import edited_file_name
from capa_simulation.components.equipment_scenario_status import (
    HOME_VISIT_LOCK_REASON,
    equipment_basis_label,
    render_equipment_scenario_row,
    render_legacy_trace_warning,
    render_stopped_equipment_scenario_row,
)
from capa_simulation.components.intro_summary import latest_official_revision
from capa_simulation.components.literal_markdown import literal_markdown
from capa_simulation.components.outside_calculation_mark import whole_outside_basis
from capa_simulation.components.page_guide import render_page_guide
from capa_simulation.components.page_header import render_page_header
from capa_simulation.components.page_link import render_page_link
from capa_simulation.components.process_capa_canvas import DynamicCanvasInput
from capa_simulation.components.process_capa_view import (
    DynamicView,
    ProcessDetailView,
    detail_file_names,
    open_shortening_page,
    render_closing_row,
    render_process_detail_view,
    render_process_kpis,
    render_process_steps,
    reopen_entry_section,
    shortening_link_needed,
)
from capa_simulation.components.process_field import (
    render_process_choice,
    render_stopped_process_field,
)
from capa_simulation.components.process_labels import get_process_labels
from capa_simulation.components.state_alerts import (
    equipment_scope,
    missing_handover_text,
)
from capa_simulation.components.upeh_assumption_controls import (
    render_inverse,
    render_upeh_assumption_controls,
    upeh_badge,
)
from capa_simulation.constraint_simulation_state import constraint_query_params
from capa_simulation.design.theme import THEME_QUERY_PARAM
from capa_simulation.equipment_scenario_activation import (
    EquipmentSession,
    official_session,
    official_snapshot_for,
    resolve_equipment_session,
)
from capa_simulation.home_state import (
    ADVANCE_TOGGLE_KEY,
    EDP_TOGGLE_KEY,
    EXECUTION_TOGGLE_KEY,
    PAST_DATA_TOGGLE_KEY,
    home_toggle,
)
from capa_simulation.navigation import CONSTRAINT_SIMULATION, HOME
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    bootstrap_error_message,
    process_page_inputs,
    prune_list_selection,
    render_schema_ahead_warning,
    stopped_field_value,
)
from capa_simulation.persistence.cache import (
    load_global_advance_load,
    load_global_execution_capacity,
    load_global_past_data,
    load_global_process_group,
)
from capa_simulation.persistence.equipment_cache import (
    get_equipment_repository,
    load_manual_downtime,
    load_process_cutoff,
)
from capa_simulation.persistence.equipment_repository import EquipmentSnapshot
from capa_simulation.process_detail_state import (
    EQUIPMENT_BASIS_OFFICIAL,
    ORIGIN_BAND_ICON,
    PROCESS_DETAIL_PROCESS_KEY,
    PROCESS_DETAIL_PRODUCT_FILTER_KEY,
    SHORTENING_BAND_HELP,
    ProcessSteps,
    equipment_band_tail,
    first_shortfall_month,
    lowest_rate_process,
    origin_band_text,
    process_steps,
    remembered_picker_summary,
    resolve_process_and_month,
    shortening_band_text,
    take_process_detail_request,
)
from capa_simulation.scenario_activation import (
    active_scenario_label,
    has_unsaved_scenario_changes,
    newer_active_revision_no,
)
from capa_simulation.services.advance_load import (
    advance_target_processes,
    build_advance_load_ratio,
)
from capa_simulation.services.display_order_scopes import (
    PAGE_CALCULATION,
    TAB_REQUIRED,
)
from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
from capa_simulation.services.equipment_units import format_unit_count
from capa_simulation.services.frame_contracts import normalize_demand_basis
from capa_simulation.services.korean_particle import (
    with_object_particle,
    with_topic_particle,
)
from capa_simulation.services.manual_downtime import ManualDowntime, manual_effect_band
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.month_filter import available_month_range
from capa_simulation.services.past_data import display_month_range
from capa_simulation.services.process_capa_detail import (
    PRODUCT_DEMAND_SPLITS,
    build_process_capa_summary,
    home_display_rates,
    process_capa_kpis,
)
from capa_simulation.services.process_cutoff import cutoff_days_words, cutoff_setting
from capa_simulation.services.process_equipment_timeline import (
    DynamicReadiness,
    dynamic_readiness,
    keep_released_units,
    unit_events,
)
from capa_simulation.services.process_picker import (
    ProcessPickerItem,
    build_process_picker_summary,
    shortfall_order,
)
from capa_simulation.services.required_shortening import (
    STATUS_EXPIRED,
    target_from_thresholds,
    unit_export_frame,
)
from capa_simulation.services.simulation_cache import (
    build_home_simulation_cache_key,
    csv_export_key,
    get_display_ordered_values,
    get_export_csv,
    get_home_lob_without_edp,
    get_home_simulation,
    get_process_calculation_rows,
    get_process_equipment_timeline,
    get_undated_equipment,
    get_unimplemented_basis_processes,
    get_usage_excluded_equipment,
    load_required_shortening_for_target,
    process_timeline_key_from_shortening,
    required_shortening_cache_key,
    required_shortening_target_cache_key,
    scenario_required_equipment,
    with_upeh_token,
)
from capa_simulation.services.undated_equipment import undated_counts
from capa_simulation.services.upeh_assumption import (
    NO_ASSUMPTION,
    AssumptionEffect,
    UpehAssumption,
    assumption_label,
    effect_text,
    percent_to_clear_securement,
    percent_to_clear_target,
    plan_counts,
    pull_changes,
    required_drop,
    scale_securement_rate,
)
from capa_simulation.services.usage_basis import usage_excluded_count, usage_exclusion_notice
from capa_simulation.settings import DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH
from capa_simulation.sidebar_status import NO_PROCESS_MARK, condition_card

# 사이드바 조건 카드. 이 화면이 실제로 읽는 고유 조건(펼친 제품 행의 거르기 · UPEH 가정)을 모은다.
# 공정 하나는 조회 조건 패널의 공용 공정 칸(하나 고름 — `components/process_field.py`)이다.
CARD_LABEL = "공정 상세 조건"
CARD_NAME = "process_capa_detail"
CARD_ICON = ":material/troubleshoot:"
# 머리 배지. Static(Core Data) 숫자는 늘, 설비 일정은 판정에 따라 「참고」·「없음: 까닭」. 이름은
# 2026-11-12 사용자 답 q2 (가) — Core Data 숫자의 「공식」 은 「Static」(발행본 이름은 그대로).
OFFICIAL_BADGE = ":gray-badge[Static · Core Data]"
# 배지 마크다운에서 글만 — 시트 엑셀 머리 값 줄에 싣는다.
BADGE_PATTERN = re.compile(r":[a-z]+-badge\[(.*)\]")
# 필요 단축 일정 카드 출처 띠 옆 「← 필요 단축 일정」 단추(그 카드를 강조해 돌아간다).
BACK_TO_SHORTENING_KEY = "process_detail_back_to_shortening"
# HOME 표시 확보율이 원 확보율과 같다고 보는 차이.
HOME_RATE_TOLERANCE = 1e-9
# 공용 공정 칸의 출처 이름. 이 화면은 공용 값을 받고, 사이드바 공정 칸에서 직접 고른 공정만 보낸다
# (2026-11-08 사용자 답 P2-2 · 2026-11-09 보드 C2 (가)).
SCREEN = "공정 Capa 상세"
# HOME 칸 방문(공식 설비 시나리오로 고정)일 때 필요 단축 일정으로 옮기는 단추의 풍선 — 그 화면은 이
# 고정을 따르지 않는다.
SHORTENING_LINK_OFFICIAL_HELP = (
    "필요 단축 일정은 사이드바의 설비 시나리오 기준입니다(이 화면은 HOME 칸에서 들어와 공식 설비 "
    "시나리오)."
)
# UPEH 가정이 켜졌을 때 효과 줄 풍선 끝에 붙는 범위 — 무엇이 가정이고 무엇이 그대로인지.
UPEH_SCOPE_HELP = (
    "이 세션만입니다 — Static 확보율·HOME·공식버전은 그대로이고, ② ~ ④·KPI·이 공정 단축 일정 "
    "CSV 는 가정 계획입니다."
)
# 역산 두 줄의 풍선(보수적인 까닭)과, 적용 구간이 이 화면 기간과 겹치지 않을 때의 표지 · 풍선.
INVERSE_HELP = (
    "역산은 구간 안 달만 보고 앞 달 단축이 넘겨 주는 몫을 빼서 보수적입니다(실제보다 큰 %)."
)
INVERSE_NONE_MARK = "역산 없음"
INVERSE_NONE_HELP = "적용 구간이 이 화면 기간과 겹치지 않아 역산하지 않습니다."

# HOME 이 남긴 전달 칸은 **무엇보다 먼저** 꺼낸다. 아래 부트스트랩·계산이 오류로 멈추면 그 회차는
# 공정·달을 정하는 자리에 닿지 못한다 — 그때 칸이 남으면 나중에 사이드바로 들어온 방문이 이 칸을
# 「HOME 에서 온 것」으로 읽는다.
home_request = take_process_detail_request()

render_page_header("공정 Capa 상세")
# 공정 표시명·배지 자리. 공정과 설비 일정 판정이 정해진 뒤 채운다 — 제목 바로 아래에 선다.
# 블록이라 계산 동안 앞 회차 줄이 남는다(AGENTS 9장). 빈 블록은 그려지지 않으므로 border·height 를
# 주지 않는다.
header_marks = st.container()
render_page_guide("process_capa_detail", title="공정 Capa 상세", howto="process_capa_detail")
# 설비 DB 경고(이 코드보다 새 스키마·옛 배포 흔적) 자리. 설비 시나리오는 아래 설비 일정 구획에서
# 읽으므로 그 뒤에 채운다 — 맨 위에 서야 한다.
equipment_notices = st.container()
# 공정 표시명은 화면 라벨이다. 선택값·세션값·주소 인자는 원본 공정명이다.
process_labels = get_process_labels()
today = date.today()


def _stop_with_error(message: str) -> NoReturn:
    """화면을 못 그리는 오류 — 자리에는 「데이터 Error」 마크만 세우고 글은 알림(`PD-01` — 같은
    글이면 이 브라우저 탭에 한 번만 알림창)으로 보낸 뒤 멈춘다."""
    render_data_error(message, code="PD-01", text="공정 Capa 상세를 준비하지 못했습니다")
    st.stop()


try:
    # 판정 기준(HOME 설정 → 판정 기준 탭의 공용 프로필)·공통 진입·유효 기간(`RQ_REQB`)·시나리오
    # 키·확보율·공정 선택지를 제약 시뮬레이션과 **같은 차례**로
    # 낸다(`page_bootstrap.process_page_inputs`) — 두 화면이 같은 계획 칸을 같은 키로 받는다. 기본
    # 공정·기본 달을 정할 때도 HOME·Static Capa 와 같은 판정 (`thresholds.status`)을 쓴다.
    page_inputs = process_page_inputs(str(DUCKDB_PATH.resolve()))
except BOOTSTRAP_ERRORS as exc:
    # 설비 시나리오 줄은 잠그지 않고 선다(2026-11-10 답 Q2-29). HOME 칸 방문의 공식 고정은 공정 ·
    # 달을 정한 뒤의 일이라 걸지 않는다.
    render_stopped_equipment_scenario_row()
    stop_message = bootstrap_error_message(exc, labels=process_labels)
    # 패널의 공정 줄도 잠긴 채 자리를 지킨다(HOME 과 같은 꼴 — 검수 보드 p-stop-row).
    render_stopped_process_field(stopped_field_value(stop_message))
    # 카드는 멈춘 회차에도 선다 — 「조회 조건」 제목만 남은 빈 구역을 만들지 않는다.
    with condition_card(CARD_LABEL, name=CARD_NAME, icon=CARD_ICON):
        st.caption(NO_PROCESS_MARK)
    _stop_with_error(stop_message)

thresholds = page_inputs.thresholds
context = page_inputs.context
active_scenario = context.active_scenario
reference_tables = context.reference_tables
effective_start, effective_end = page_inputs.effective_start, page_inputs.effective_end
capacity_cache_key = page_inputs.capacity_cache_key
securement_rate = page_inputs.securement_rate
process_column = securement_rate["공정"].astype("string").str.strip()
order_key = page_inputs.order_key
process_options = page_inputs.process_options
months = list(page_inputs.months)


def picker_items() -> tuple[ProcessPickerItem, ...]:
    """공정별 요약(조회기간 최저 확보율·미달 여부). 세션에 한 벌 기억한다 — 키는 시나리오 키(내용
    토큰·기간)·표시순서 지문·판정 기준 지문이라 같은 조건의 회차는 다시 세지 않는다."""
    return remembered_picker_summary(
        (capacity_cache_key, order_key, thresholds.digest),
        lambda: build_process_picker_summary(
            securement_rate,
            process_options,
            start_month=effective_start,
            end_month=effective_end,
            thresholds=thresholds,
        ),
    )


def default_process_choice() -> str | None:
    """기본 공정 — 조회기간 최저 확보율 공정. 세션·전달 칸·주소로 공정이 정해지지 않은 회차에만
    불린다."""
    return lowest_rate_process(picker_items())


def default_month_for(process: str | None) -> int | None:
    """그 공정의 첫 확보 기준 미달 달. 없으면 None — 첫 달을 연다."""
    if process is None:
        return None
    rows = securement_rate.loc[process_column.eq(process).fillna(False)]
    return first_shortfall_month(
        zip(rows["생산계획년월"].tolist(), rows["확보율"].tolist(), strict=True), thresholds
    )


def product_choices(process: str) -> tuple[list[str], int]:
    """제품 거르기 선택지(축 안 소요가 있는 제품, 산출 결과 · 소요대수 표시순서)와 소요기준 가짓수.

    소요기준은 공정 안에서 늘 한 값이다(계산 규칙) — 둘 이상일 때만 「분류」에 「소요기준」을 둔다.
    공정 조각(`get_process_calculation_rows`)은 키 전용 캐시라 시나리오 전체 프레임을 풀지 않는다.
    """
    rows = get_process_calculation_rows(
        capacity_cache_key,
        process,
        _scenario_tables=active_scenario["tables"],
        _reference_tables=reference_tables,
    ).required_equipment
    if rows.empty:
        return [], 0
    in_axis = rows.loc[pd.to_numeric(rows["생산계획년월"], errors="coerce").isin(months)]
    names = sorted(
        {str(name).strip() for name in in_axis["제품정보"].dropna().tolist() if str(name).strip()}
    )
    ordered = (
        get_display_ordered_values(
            pd.DataFrame({"제품정보": names}),
            order_key,
            PAGE_CALCULATION,
            TAB_REQUIRED,
            _display_order=context.display_order,
        )
        if names
        else []
    )
    bases = int(normalize_demand_basis(in_axis["소요기준"]).dropna().nunique())
    return ordered, bases


# 공정 값 칸보다 **먼저** 공정·달을 정해 세션에 적는다. HOME 이 넘긴 공정은 전달 칸으로 온다. 공용
# 공정(다른 화면에서 고른 공정)은 하나이고 이 목록에 있을 때만, 값이 바뀐 뒤 처음 그리는 회차에 연다
# — HOME 그림 칸 · 카드 링크 · 주소 `process` 로 들어온 공정이 이긴다(2026-10-22 정체성 결정).
entry = resolve_process_and_month(
    process_options,
    months,
    request=home_request,
    default_process=default_process_choice,
    default_month=default_month_for,
    follow=lambda entered: shared_process.follow_single(SCREEN, process_options, entered=entered),
)
# HOME → ①, 가용설비 현황 「비가동 일정에서 화살표로 보기」 → ⑤, 필요 단축 일정 카드 → ④. 본문
# 프래그먼트의 「구획」 칩보다 앞이라 세션에 적어도 된다.
reopen_entry_section(entry.source)

# 설비 시나리오 — 공정·달을 정한 바로 뒤에 읽는다(목록·합친 본문은 캐시라 가볍다). 출처 띠가 그
# 기준을 끝에 적고, 잠근 줄·경고가 계산 전에 선다. 사이드바에서 고른 설비 시나리오(새 세션은 공식)를
# 따르되, HOME 칸으로 들어온 방문은 ◀▶ 로 공정을 넘겨도 그 방문 동안 공식이다(E5 — 방문 기준 칸,
# `process_detail_state`). 못 읽으면 설비 일정 구획이 그 까닭을 말한다.
equipment_session: EquipmentSession | None = None
shown_session: EquipmentSession | None = None
snapshot: EquipmentSnapshot | None = None
cutoff = pd.DataFrame()
# 입력 비가동 대수(가용설비 현황 › Preference — 공용, 설비 0032). ③ · ⑤ 와 계획 키에 실린다.
manual_downtime = ManualDowntime()
equipment_error = ""
try:
    equipment_path = str(EQUIPMENT_DUCKDB_PATH.resolve())
    equipment_session = resolve_equipment_session(equipment_path)
    if entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL:
        shown_session = official_session(
            equipment_session, official_snapshot_for(equipment_path, equipment_session)
        )
    else:
        shown_session = equipment_session
    snapshot = shown_session.snapshot
    cutoff = load_process_cutoff(equipment_path)
    manual_downtime = load_manual_downtime(equipment_path)
    with equipment_notices:
        render_schema_ahead_warning(get_equipment_repository(equipment_path).schema_ahead)
        render_legacy_trace_warning(equipment_session)
except BOOTSTRAP_ERRORS as exc:
    snapshot = None
    cutoff = pd.DataFrame()
    manual_downtime = ManualDowntime()
    equipment_error = bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,))
else:
    if entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL:
        # 잠근 꼴 — HOME 칸은 공식이다. ◀▶ 로 출처 띠가 걷혀도 이 줄이 기준을 계속 보인다.
        render_equipment_scenario_row(shown_session, locked_reason=HOME_VISIT_LOCK_REASON)
    else:
        render_equipment_scenario_row(shown_session)
# 출처 띠 끝에 적을 이 화면의 설비 기준(「공식 v3」·「셋업 실무 r4」). 설비 저장본이 없으면(빈 설비
# DB) 적지 않는다 — 설비 일정 구획이 그 까닭을 말한다.
equipment_here = (
    equipment_basis_label(shown_session)
    if shown_session is not None and shown_session.snapshot is not None
    else None
)

product_options: list[str] = []
demand_bases = 0
# 조회 조건 패널의 공정 값 칸(하나 고름). 값은 원본이고 글자만 표시명이다. 그 팝업에서 직접 고른
# 공정만 공용 값으로 보낸다(C2 (가)) — HOME 칸 · 링크로 들어온 공정 · 기본 공정 · ◀▶ 넘김은 보내지
# 않는다.
selected_process = render_process_choice(
    process_options, screen=SCREEN, key=PROCESS_DETAIL_PROCESS_KEY, labels=process_labels
)
with condition_card(CARD_LABEL, name=CARD_NAME, icon=CARD_ICON):
    if selected_process is not None:
        try:
            product_options, demand_bases = product_choices(selected_process)
        except BOOTSTRAP_ERRORS:
            product_options, demand_bases = [], 0
    # 공정을 바꾸면 그 공정에 없는 제품은 걷는다(지우지 않고 새 목록을 적는다).
    prune_list_selection(PROCESS_DETAIL_PRODUCT_FILTER_KEY, product_options)
    chosen_products = st.multiselect(
        "제품 거르기",
        product_options,
        key=PROCESS_DETAIL_PRODUCT_FILTER_KEY,
        persist_state="session",
        placeholder="전체 제품",
        disabled=not product_options,
        help=(
            "본문 「제품별 소요대수」를 펼친 행에만 걸립니다 — 고르지 않은 제품의 소요는 「그 밖」 "
            "한 행에 합쳐 소요대수 합은 그대로입니다."
        ),
    )
    # 「이 세션만」 묶음 — 필요 단축 일정과 같은 세션 칸을 쓴다. 역산 줄은 계획을 세운 뒤 채운다.
    assumption: UpehAssumption | None = render_upeh_assumption_controls(
        owner=CARD_NAME,
        start_month=context.selected_start_month,
        end_month=context.selected_end_month,
        today=today,
    )
    inverse_slot = st.container()

# 넘겨받은 공정 · 달을 열지 못한 것은 이 방문 한 번의 사건 알림이다(`PD-02` · `PD-03` — 알림창 ·
# Alarm, 자리에 그리지 않는다). 알림창 · 패널은 평문이라 이름을 막지 않는다. 표지는 바로 아래
# 한 자리(`flush` — 늘 부른다)가 보낸다.
if entry.missing_process is not None:
    alerts.event(
        "PD-02",
        text=missing_handover_text(
            process_labels.label(entry.missing_process), None, fallback="기본 공정을"
        ),
    )
if entry.month_outside is not None and entry.month is not None:
    outside = with_topic_particle(month_label(entry.month_outside))
    opened = with_object_particle(month_label(entry.month))
    alerts.event(
        "PD-03",
        text=f"넘겨받은 {outside} 이 화면 기간({month_label(effective_start)}–"
        f"{month_label(effective_end)}) 밖이라 {opened} 엽니다",
    )
alerts.flush()
if entry.origin is not None:
    origin_month = entry.origin.month
    band = origin_band_text(
        entry.origin,
        month_text=month_label(origin_month) if origin_month is not None else "-",
    )
    # HOME 칸 방문은 공식 설비 시나리오다 — 띠 끝에 그 기준을 적는다. 설비 시나리오 이름은 사람
    # 글이라 캡션(마크다운)에 글자 그대로 싣는다.
    if equipment_here is not None:
        band = f"{band} · 설비는 {literal_markdown(equipment_here)} 기준"
    st.caption(f"{ORIGIN_BAND_ICON} {band}")
if entry.shortening_origin is not None:
    # 주소 인자로 받은 그 카드의 값만 적는다 — 필요 단축 일정의 세션 칸·공용 프로필은 읽지 않는다.
    # 그 카드가 본 설비 시나리오(`eq`)가 이 화면의 기준과 다르면 띠 끝에 그 사실을 적는다.
    card_band = shortening_band_text(entry.shortening_origin)
    card_tail = equipment_band_tail(entry.shortening_origin.equipment, equipment_here)
    if card_tail is not None:
        # 카드의 설비 시나리오는 주소 인자(`eq`) 글이다 — `equipment_band_tail` 이 지을 때 두 이름을
        # 막아 돌려주므로 여기서 다시 감싸지 않는다(두 번 막으면 `\~` 가 글자로 보인다).
        card_band = f"{card_band} · {card_tail}"
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.caption(f"{ORIGIN_BAND_ICON} {card_band}", width="content", help=SHORTENING_BAND_HELP)
        st.button(
            "필요 단축 일정",
            key=BACK_TO_SHORTENING_KEY,
            icon=":material/arrow_back:",
            type="tertiary",
            help="필요 단축 일정으로 돌아가 이 공정 카드를 맨 위에 강조합니다(공정 필터는 그대로).",
            on_click=open_shortening_page,
            args=(entry.shortening_origin.process,),
        )

if selected_process is None or entry.month is None:
    st.caption("조회기간에 확보율을 낼 공정이 없습니다.")
    st.stop()

process = str(selected_process)
process_label = process_labels.label(process)
scenario_tables = active_scenario["tables"]
try:
    summary = build_process_capa_summary(
        securement_rate,
        scenario_tables["RQ_EQP_OWN"],
        scenario_tables["RQ_EQP_LENT"],
        process=process,
        months=months,
        thresholds=thresholds,
    )
except BOOTSTRAP_ERRORS as exc:
    _stop_with_error(bootstrap_error_message(exc))
official_kpis = process_capa_kpis(summary)
# UPEH 가정 — 구간 달의 소요 ÷f 를 이 공정의 확보율 행에 사후로 걸고 같은 함수로 요약을 다시 낸다.
# 캐시하지 않는다(작은 프레임). 이 프레임은 시나리오 키 전용 칸(HOME 과 같은 칸)에 넘기지 않는다.
upeh_token = assumption.token(months) if assumption is not None else NO_ASSUMPTION
assumed_summary: pd.DataFrame | None = None
if upeh_token:
    try:
        assumed_summary = build_process_capa_summary(
            scale_securement_rate(
                securement_rate.loc[process_column.eq(process).fillna(False).to_numpy()],
                upeh_token,
            ),
            scenario_tables["RQ_EQP_OWN"],
            scenario_tables["RQ_EQP_LENT"],
            process=process,
            months=months,
            thresholds=thresholds,
        )
    except BOOTSTRAP_ERRORS as exc:
        _stop_with_error(bootstrap_error_message(exc))
kpis = process_capa_kpis(assumed_summary) if assumed_summary is not None else official_kpis


# ------------------------------------------------------------------ HOME 표시 확보율


def home_view_flags() -> tuple[bool, bool, bool]:
    """(확보율 보정, 선행 B/O, EDP 포함) — HOME 에서 왔으면 누른 그때의 조건, 아니면 지금 HOME
    토글."""
    if entry.origin is not None:
        return entry.origin.show_execution, entry.origin.show_advance, entry.origin.include_edp
    return (
        home_toggle(st.session_state, EXECUTION_TOGGLE_KEY),
        home_toggle(st.session_state, ADVANCE_TOGGLE_KEY),
        home_toggle(st.session_state, EDP_TOGGLE_KEY),
    )


def home_advance_ratio(include_edp: bool) -> pd.DataFrame | None:
    """HOME 「선행 B/O」 변동률 — HOME 이 지금 쓰는 계획(EDP 를 뺀 화면이면 뺀 계획)의 월별 부하량.

    HOME 과 **같은 캐시 키**로 부른다. 키의 달은 HOME 과 같은 함수
    (`past_data.display_month_range`)로 낸다 — 조회기간 ∩ 계산 원천(`RQ_PKG_PLAN`) 범위를 과거
    구간(Past Data) 달까지 넓힌 범위이고, 과거 구간을 넣을지는 HOME `Past Data 포함` 토글을
    따른다(필요 단축 일정 화면 `_lob_rows` 와 같은 길). 그래서 HOME 을 본 뒤에는 HOME 계산을 한 벌
    더 돌리지 않는다. 월별 부하량은 달마다 값이 정해지므로 축 안 달의 값은 범위와 상관없이 HOME 과
    같다. 범위가 비면 None(선행을 얹지 않는다).
    """
    source = available_month_range(reference_tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
    include_past = home_toggle(st.session_state, PAST_DATA_TOGGLE_KEY)
    past_months = (
        [
            int(month)
            for month in load_global_past_data(str(DUCKDB_PATH.resolve())).monthly["생산계획년월"]
        ]
        if include_past
        else []
    )
    display_range = display_month_range(
        (context.selected_start_month, context.selected_end_month), source, past_months
    )
    if display_range.empty:
        return None
    key = build_home_simulation_cache_key(
        reference_version=context.reference_version,
        scenario_token=active_scenario["content_token"],
        start_month=display_range.start,
        end_month=display_range.end,
        display_order=reference_tables["RQ_DISPLAY_ORDER"],
        route_exceptions=context.route_exceptions.declaration,
    )
    if include_edp:
        density = get_home_simulation(
            key,
            _tables=scenario_tables,
            _display_order=reference_tables["RQ_DISPLAY_ORDER"],
            _reference_tables=reference_tables,
        )[0]
    else:
        density = get_home_lob_without_edp(
            key, _tables=scenario_tables, _display_order=reference_tables["RQ_DISPLAY_ORDER"]
        )[0]
    advance = load_global_advance_load(str(DUCKDB_PATH.resolve())).rows
    return build_advance_load_ratio(density, advance)


def home_rates_or_none() -> dict[int, float | None] | None:
    """HOME 표시 확보율 줄. 얹을 것이 없거나 원 확보율과 같으면 None(줄 없음)."""
    show_execution, show_advance, include_edp = home_view_flags()
    if not show_execution and not show_advance:
        return None
    try:
        execution_rows = (
            load_global_execution_capacity(str(DUCKDB_PATH.resolve())).rows
            if show_execution
            else None
        )
        advance_ratio = home_advance_ratio(include_edp) if show_advance else None
        rates = home_display_rates(
            securement_rate,
            process=process,
            months=months,
            execution_rows=execution_rows,
            advance_ratio=advance_ratio,
            advance_processes=(
                advance_target_processes(
                    load_global_process_group(str(DUCKDB_PATH.resolve())).assignments
                )
                if show_advance
                else ()
            ),
        )
    except BOOTSTRAP_ERRORS:
        return None
    raw = dict(
        zip(
            summary["생산계획년월"].astype("int64").tolist(),
            pd.to_numeric(summary["확보율"], errors="coerce").tolist(),
            strict=True,
        )
    )
    differs = any(
        value is not None
        and not pd.isna(raw.get(month))
        and abs(float(value) - float(raw[month])) > HOME_RATE_TOLERANCE
        for month, value in rates.items()
    )
    return rates if differs else None


home_rates = home_rates_or_none()


# ------------------------------------------------------------------ 설비 일정(참고)


def csv_bytes(frame: pd.DataFrame) -> bytes:
    """내려받기 바이트 — BOM 이 붙은 UTF-8(Excel 이 한글을 깨뜨리지 않게)."""
    return frame.to_csv(index=False).encode("utf-8-sig")


def badge_text(badge: str) -> str:
    """머리 배지 마크다운(`:gray-badge[글]`) → 글. 배지 꼴이 아니면 그대로."""
    matched = BADGE_PATTERN.fullmatch(badge.strip())
    return matched.group(1) if matched else badge


readiness: DynamicReadiness | None = None
dynamic: DynamicView | None = None
dynamic_error = ""
# 필요 단축 일정으로 옮기는 단추의 풍선 — HOME 칸 방문이라 이 화면과 그 화면의 설비 기준이 갈릴
# 때만(자리 글로 두지 않는다, 설계 규칙 UI-TXT-01).
shortening_link_help: str | None = None
# 정리 줄의 값 표지 — (값 한 마디, 풍선).
closing_marks: list[tuple[str, str]] = []
# 사용기준이 HBM·EDP 가 아니어서 이 공정 가용 · 단축 후보에서 뺀 호기(`PD-04` 상태 알림 — 자리에
# 그리지 않는다, UI-NTF-02 · UI-TXT-04).
usage_excluded_names: list[str] = []
usage_excluded_full = ""
units_csv: bytes | None = None
# 시트 엑셀 둘째 시트 — 호기 CSV 와 같은 표(설비 일정이 설 때만).
units_export: pd.DataFrame | None = None
if equipment_error:
    dynamic_error = equipment_error
else:
    if (
        entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL
        and equipment_session is not None
        and not equipment_session.is_official_pair
    ):
        shortening_link_help = SHORTENING_LINK_OFFICIAL_HELP
    readiness = dynamic_readiness(
        snapshot.calculation_frames()[1] if snapshot is not None else None,
        snapshot.baseline if snapshot is not None else None,
        cutoff,
        process=process,
    )

if (
    readiness is not None
    and readiness.ready
    and readiness.cutoff_days is not None
    and snapshot is not None
):
    # 계산은 이 설비 시나리오에 일정이 없는 호기와 그 비가동을 뺀 세 표다(F4).
    baseline, equipment, downtime = snapshot.calculation_frames()
    # 단축 목표 = HOME 설정 → 판정 기준 › 확보 기준을 달마다(사용자 결정 2). 계산할 달 밖의 월별
    # 예외는 싣지 않아 키를 가르지 않는다.
    target = target_from_thresholds(thresholds, months)
    shortening_key = required_shortening_cache_key(
        capacity_cache_key,
        equipment=equipment,
        downtime=downtime,
        baseline=baseline,
        cutoff=cutoff,
        months=tuple(months),
        today=today,
        manual_downtime=manual_downtime,
    )
    official_target_key = required_shortening_target_cache_key(shortening_key, target)
    # UPEH 가정이면 같은 입력에 토큰만 바꾼 키 — 배수는 그 토큰에서만 나오고 가정 칸이 받는다.
    target_key = (
        required_shortening_target_cache_key(with_upeh_token(shortening_key, upeh_token), target)
        if upeh_token
        else official_target_key
    )
    timeline_key = process_timeline_key_from_shortening(shortening_key, process)
    demand_loader = scenario_required_equipment(
        capacity_cache_key,
        scenario_tables=scenario_tables,
        reference_tables=reference_tables,
    )
    try:
        official_plan = load_required_shortening_for_target(
            official_target_key,
            equipment,
            downtime,
            baseline,
            cutoff,
            required_equipment=demand_loader,
        )
        plan = (
            load_required_shortening_for_target(
                target_key,
                equipment,
                downtime,
                baseline,
                cutoff,
                required_equipment=demand_loader,
            )
            if upeh_token
            else official_plan
        )
        level = plan.at(target)
        official_level = official_plan.at(target)
        timeline = get_process_equipment_timeline(
            timeline_key, equipment, downtime, baseline, cutoff
        )
        undated = get_undated_equipment(equipment)
        usage_excluded = get_usage_excluded_equipment(equipment)
    except BOOTSTRAP_ERRORS as exc:
        dynamic_error = "설비 일정을 계산하지 못했습니다 — " + bootstrap_error_message(
            exc, database_paths=(DUCKDB_PATH, EQUIPMENT_DUCKDB_PATH)
        )
    else:
        in_process = level.process_months["공정"].astype("string").str.strip().eq(process)
        process_months = level.process_months.loc[in_process.fillna(False).to_numpy()]
        unit_mask = level.units["공정"].astype("string").str.strip().eq(process)
        process_units = level.units.loc[unit_mask.fillna(False).to_numpy()]
        official_mask = official_level.units["공정"].astype("string").str.strip().eq(process)
        official_units = official_level.units.loc[official_mask.fillna(False).to_numpy()]
        official_in_process = (
            official_level.process_months["공정"].astype("string").str.strip().eq(process)
        )
        official_process_months = official_level.process_months.loc[
            official_in_process.fillna(False).to_numpy()
        ]
        # 공식 계획에서 당겼지만 가정 계획에서 덜 당기는 호기(④ 흐린 줄, 풍선 「가정 전 −n일 → 가정
        # m일」).
        changes = pull_changes(official_units, process_units, process) if upeh_token else {}
        events = unit_events(timeline, level.units)
        if changes:
            events = keep_released_units(
                events, unit_events(timeline, official_level.units), changes
            )
        counts = undated_counts(undated, processes=[process])
        undated_total = round(sum(counts.values()), 6)
        undated_line = (
            f"일정 미정 {format_unit_count(undated_total)}대 — 날짜가 들어올 때까지 세지 않습니다"
            if undated_total > 0
            else ""
        )
        dynamic = DynamicView(
            canvas=DynamicCanvasInput(
                cutoff_days=readiness.cutoff_days,
                target=target,
                today=today,
                process_months=process_months.reset_index(drop=True),
                bridge=timeline.bridge,
                unit_events=events,
                arrows=timeline.arrows,
                exits=timeline.exits,
                has_units=readiness.has_units,
                steady_units=timeline.steady_units,
                undated_notice=undated_line,
                official_pulls=changes if upeh_token else None,
                owned_units=timeline.owned_units,
                unit_months=timeline.unit_months,
            ),
            units=process_units.reset_index(drop=True),
            memo_key=(target_key, timeline_key, undated_line),
            official_units=official_units.reset_index(drop=True) if upeh_token else None,
            official_process_months=(
                official_process_months.reset_index(drop=True) if upeh_token else None
            ),
        )
        # 정리 줄에 늘 서던 설명 · 내역 글은 걷었다(설계 규칙 UI-TXT-01 · 04 · 07) — 일정 미정은
        # ④ 끝 줄, 오늘이 든 달 · 단축이 바꾸는 숫자는 Guide 가 말하고, 사용기준 제외 대수는 상태
        # 알림(`PD-04`)이다. 입력 비가동(가용설비 현황 › Preference)을 뺐으면 값 한 마디(「입력
        # 비가동 반영(n칸 · 합 x대)」 — 필요 단축 일정과 같은 꼴)를 두고 그 자리(⑤ 첫 줄, 호기
        # 일정이 없는 공정은 ③ 끝 줄)는 풍선이 말한다. 입력 비가동은 ③ 비가동대수에 든다 — ② 가용은
        # 비가동을 빼기 전 값이다(2026-11-12 사용자 답 n1 (가)).
        manual_note = manual_effect_band(plan.manual_downtime, (process,))
        if manual_note:
            manual_place = "⑤ 첫 줄" if readiness.has_units else "③ 끝 줄"
            closing_marks.append(
                (
                    manual_note,
                    "가용설비 현황 › Preference 의 공정 × 달 비가동대수를 ③ 비가동대수에 "
                    f"넣었습니다({manual_place} — 호기별 비가동과 별도).",
                )
            )
        if usage_excluded_count(usage_excluded, processes=[process]) > 0:
            in_process = usage_excluded["공정소분류"].astype("string").str.strip().eq(process)
            usage_excluded_names = sorted(
                {
                    str(name)
                    for name in usage_excluded.loc[
                        in_process.fillna(False).to_numpy(), EQUIPMENT_ID_COLUMN
                    ].tolist()
                }
            )
            usage_excluded_full = (
                usage_exclusion_notice(usage_excluded, processes=[process]) or ""
            ) + " 단축 후보에도 들지 않습니다."
        export = unit_export_frame(plan, (target,), (process,))
        if upeh_token and assumption is not None:
            # 가정 계획의 호기 표다 — 첫 열과 파일 이름에 표지를 단다(공식 CSV 로 읽히지 않게).
            export.insert(0, "UPEH 가정", assumption_label(assumption))
        units_csv = get_export_csv(
            csv_export_key("process_detail_units", export, (), "utf-8-sig"),
            partial(csv_bytes, export),
        )
        units_export = export

if readiness is None:
    dynamic_badge = ":blue-badge[설비 일정 없음: 설비 DB 오류]"
elif dynamic is not None and readiness.cutoff_days is not None:
    setting = cutoff_setting(cutoff, process)
    days_words = cutoff_days_words(setting if setting is not None else readiness.cutoff_days)
    dynamic_badge = f":gray-badge[{readiness.badge} · Cut-off {days_words}]"
elif dynamic_error:
    dynamic_badge = ":blue-badge[설비 일정 없음: 계산 오류]"
else:
    dynamic_badge = f":blue-badge[{readiness.badge}]"
try:
    steps = process_steps(shortfall_order(picker_items()), process, month_of=default_month_for)
except BOOTSTRAP_ERRORS:
    # ◀▶ 는 곁 기능이다 — 공정별 요약을 못 내면 단추만 두지 않는다.
    steps = ProcessSteps(previous=None, following=None, position=None, total=0)
assumption_badge = upeh_badge(upeh_token)


def constraint_link_readiness() -> DynamicReadiness | None:
    """「이 공정 제약 시뮬레이션」 을 여닫는 판정 — 그 화면(세션 설비 시나리오)과 같은 기준이다.

    HOME 칸 방문(공식 잠금)이고 세션이 공식 발행 쌍이 아니면 이 화면의 `readiness` 는 공식
    스냅샷으로 낸 것이라 링크 판정만 세션 스냅샷으로 한 번 더 낸다(캐시된 스냅샷의 거르기뿐 — DB 를
    열지 않는다).
    """
    if (
        entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL
        and equipment_session is not None
        and not equipment_session.is_official_pair
        and not equipment_error
    ):
        session_snapshot = equipment_session.snapshot
        return dynamic_readiness(
            session_snapshot.calculation_frames()[1] if session_snapshot is not None else None,
            session_snapshot.baseline if session_snapshot is not None else None,
            cutoff,
            process=process,
        )
    return readiness


link_readiness = constraint_link_readiness()
constraint_link_ready = link_readiness is not None and link_readiness.ready
constraint_link_help: str | None = (
    None
    if constraint_link_ready
    else "설비 일정이 서야 엽니다 — "
    + (link_readiness.reason if link_readiness is not None else "설비 DB 오류")
)
if entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL:
    # HOME 칸 방문은 이 화면만 공식으로 잠근다 — 제약 시뮬레이션은 늘 사이드바 설비 시나리오다(D6).
    official_note = "사이드바 설비 시나리오 기준으로 엽니다."
    constraint_link_help = (
        official_note
        if constraint_link_help is None
        else f"{constraint_link_help} · {official_note}"
    )
with header_marks.container(horizontal=True, vertical_alignment="center", gap="small"):
    # 표시명은 Admin `Proc Rename` 에 사람이 적은 글이다 — 마크다운 자리라 글자 그대로 막는다.
    st.markdown(
        f"**{literal_markdown(process_label)}** {OFFICIAL_BADGE} {dynamic_badge}"
        + (f" {assumption_badge}" if assumption_badge else ""),
        width="content",
    )
    render_process_steps(steps, label_of=process_labels.label)
    st.space("stretch")
    # 늘 보이고, 설비 일정이 서지 않는 공정이면 꺼진 링크 + 풍선 까닭(D11). 주소만 싣는다 — 콜백·
    # `st.switch_page` 가 없어 프래그먼트 콜백 경고가 날 자리가 없고, 화면 탭 상한은 탭 줄 JS 가
    # 막는다.
    render_page_link(
        CONSTRAINT_SIMULATION.path,
        label="이 공정 제약 시뮬레이션",
        icon=":material/call_split:",
        query_params=constraint_query_params(process, theme=st.query_params.get(THEME_QUERY_PARAM)),
        disabled=not constraint_link_ready,
        help=constraint_link_help,
    )
    render_page_link(HOME.path, label="HOME", icon=":material/arrow_back:")


def assumption_effect_line() -> tuple[str, str]:
    """머리 아래 효과 한 줄(값 — 가정 전 → 가정)과 그 풍선(이 화면의 단축 목표 · 기간, 필요 단축
    일정은 가정을 걸지 않음 — 설명은 자리에 두지 않는다, 설계 규칙 UI-TXT-04). 가정이 꺼졌으면 빈
    글자 둘."""
    if assumption is None or not assumption.active:
        return "", ""
    elsewhere = "필요 단축 일정은 이 가정을 걸지 않습니다(늘 가정 전)."
    if not upeh_token or assumed_summary is None:
        return effect_text(AssumptionEffect(percent=assumption.percent, applied=False)), elsewhere
    official_counts = assumed_counts = None
    if dynamic is not None and dynamic.official_units is not None:
        assumed_counts = plan_counts(dynamic.units, dynamic.canvas.process_months)
        official_counts = plan_counts(
            dynamic.official_units,
            dynamic.official_process_months
            if dynamic.official_process_months is not None
            else pd.DataFrame(),
        )
    effect = AssumptionEffect(
        percent=assumption.percent,
        applied=True,
        required_drop=required_drop(summary, assumed_summary, upeh_token[1]),
        official=official_counts,
        assumed=assumed_counts,
        shortage_months=(official_kpis.shortage_months, kpis.shortage_months),
    )
    basis = (
        "이 화면 단축 목표는 판정 기준의 확보 기준(월별)이고 기간은 "
        f"{month_label(effective_start)}–{month_label(effective_end)}(RQ_REQB)입니다. "
        f"{UPEH_SCOPE_HELP} {elsewhere}"
    )
    return effect_text(effect), basis


effect_line, effect_help = assumption_effect_line()
if effect_line:
    with header_marks:
        st.caption(f":material/science: {effect_line}", help=effect_help)

render_process_kpis(
    kpis,
    thresholds=thresholds,
    dynamic=dynamic,
    official=official_kpis if upeh_token else None,
)
# 두 파일 이름 끝 공정은 공정 값 칸 · 고르기 판과 같은 글자다 — 이 화면 선택지 안에서 원본이
# 다른 공정과 표시명이 겹치면 「표시명 (원본)」(2026-11-11 다음 배포 물음 보드 B3 뒤 (나) · 2차
# 보드 Q2-18). 머리 · 시트 머리 값 줄은 표시명 그대로다.
file_names = detail_file_names(
    months,
    process_label=process_labels.unique_format_func(process_options)(process),
    upeh_token=upeh_token,
)


def sheet_heading() -> tuple[tuple[str, str], ...]:
    """시트 엑셀 맨 위 값 줄 — 머리 띠 · 공정 머리 · 사이드바 조건에 보이는 값(글자 그대로, 마크다운
    막음 없이). 시나리오는 머리 띠 위 줄과 같은 함수(`header_lines`), 설비 시나리오는 머리 띠 꼬리와
    같은 함수로 이 화면이 실제로 본 설비 기준(HOME 칸 방문이면 공식)을 적는다. 조회기간은 사이드바
    값과 적용(유효 기간 ∩ 조회기간). 구획 · 펼침 · 단축 목표는 본문 프래그먼트가 덧붙인다."""
    scenario_line, _ = header_lines(
        active_scenario_label(),
        official=latest_official_revision(),
        unsaved=has_unsaved_scenario_changes(),
        newer_revision_no=newer_active_revision_no(),
    )
    chosen = (
        f"{month_label(context.selected_start_month)}–{month_label(context.selected_end_month)}"
    )
    applied = f"{month_label(effective_start)}–{month_label(effective_end)}"
    equipment_line = (
        equipment_header_suffix(shown_session.label())
        if shown_session is not None and shown_session.snapshot is not None
        else None
    )
    rows = [
        ("공정", process_label),
        ("시나리오", scenario_line),
        ("조회기간", chosen if chosen == applied else f"{chosen} · 적용 {applied}"),
        (
            "설비 시나리오",
            equipment_line.removeprefix(f"{EQUIPMENT_HEADER_HEAD} · ") if equipment_line else "—",
        ),
        ("설비 일정", badge_text(dynamic_badge)),
    ]
    if upeh_token and assumption is not None:
        rows.append(("UPEH 가정", assumption_label(assumption)))
    return tuple(rows)


# 계산 밖 공정(소요기준 BOX · PCB 경로) — 이 공정의 경로가 조회기간 안에서 모두 계산 밖이면
# ③ 판정 카드가 「소요 없음」 대신 그 소요기준을 말한다. 목록 칸은 산출 결과 표 제목 줄 표지와
# 같은 키(선언을 접지 않은 내용 토큰 + 유효 조회기간)다.
outside_basis = whole_outside_basis(
    get_unimplemented_basis_processes(
        str(active_scenario["content_token"]),
        effective_start,
        effective_end,
        _reqb=scenario_tables["RQ_REQB"],
    ),
    process,
)

render_process_detail_view(
    ProcessDetailView(
        process=process,
        process_label=process_label,
        months=tuple(months),
        summary=summary,
        thresholds=thresholds,
        scenario_key=capacity_cache_key,
        display_order_key=order_key,
        scenario_tables=scenario_tables,
        reference_tables=reference_tables,
        display_order=context.display_order,
        products=tuple(str(name) for name in chosen_products),
        splits=tuple(
            name for name in PRODUCT_DEMAND_SPLITS if name != "소요기준" or demand_bases > 1
        ),
        home_rates=home_rates,
        dynamic=dynamic,
        readiness=readiness,
        dynamic_error=dynamic_error,
        assumed_summary=assumed_summary,
        upeh_token=upeh_token,
        initial_month=entry.scroll_month,
        units_csv=units_csv,
        units_csv_file_name=edited_file_name(file_names.units_csv),
        shortening_link_help=shortening_link_help,
        units_export=units_export,
        sheet_heading=sheet_heading(),
        sheet_file_name=edited_file_name(file_names.sheet),
        outside_basis=outside_basis,
    )
)

# 역산 — 조건 카드의 「이 세션만」 묶음 아래. 공식 값으로 낸 닫힌 식이다(구간 안 달만 본다).
if assumption is not None:
    window = assumption.months_within(months)
    with inverse_slot:
        if window:
            render_inverse(
                percent_to_clear_securement(summary, thresholds, window),
                goal="확보 기준 미달 0",
                key="process_detail_upeh_inverse_securement",
                current=assumption.percent,
                help=INVERSE_HELP,
            )
            if dynamic is not None:
                official_months = (
                    dynamic.official_process_months
                    if dynamic.official_process_months is not None
                    else dynamic.canvas.process_months
                )
                render_inverse(
                    percent_to_clear_target(official_months, window, skip_states=(STATUS_EXPIRED,)),
                    goal="구간 안 단축 0",
                    key="process_detail_upeh_inverse_target",
                    current=assumption.percent,
                    help=INVERSE_HELP,
                )
        else:
            st.caption(INVERSE_NONE_MARK, help=INVERSE_NONE_HELP)


def report_usage_excluded(names: list[str], full: str, *, active: bool) -> None:
    """사용기준이 HBM·EDP 가 아니어서 이 공정 가용 · 단축 후보에서 뺀 호기의 상태 알림(`PD-04` —
    알림창 · Alarm, 자리에는 그리지 않는다 — 설계 규칙 UI-NTF-02 · UI-TXT-04). 범위는 이 화면의
    설비 기준(세션 또는 HOME 칸 방문의 공식 — 리비전 쌍)과 공정이고 내용은 설비명 목록이다. 설비
    일정을 세우지 못한 회차에도 해소로 부른다."""
    scope = equipment_scope(shown_session) if shown_session is not None else None
    alerts.state(
        "PD-04",
        scope={**(scope.scope if scope is not None else {}), "process": process},
        content=names or None,
        active=active and bool(names),
        text=f"사용기준 제외 {len(names):,}대 — {process_label} 가용 · 단축 후보에서 뺌",
        full=full or None,
        scope_label=" · ".join(
            part for part in ((scope.label if scope is not None else ""), process_label) if part
        ),
    )


report_usage_excluded(usage_excluded_names, usage_excluded_full, active=dynamic is not None)
if dynamic is not None:
    render_closing_row(
        process=process,
        marks=closing_marks,
        show_link=shortening_link_needed(arrived_from_card=entry.shortening_origin is not None),
        link_help=shortening_link_help,
    )

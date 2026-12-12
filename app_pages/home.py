# Purpose: HOME 대시보드와 사이드바 조건·주요 Case 칩·라인 그룹 줄·「HOME 설정」 팝업을 그린다.


import time
from collections.abc import Callable, Collection, Hashable, Mapping, Sequence
from dataclasses import replace
from functools import partial
from typing import TypeVar, cast

import pandas as pd
import streamlit as st

from capa_simulation.components.auto_official_update_tab import load_auto_off_marks
from capa_simulation.components.capacity_assumption_notice import (
    assumption_message,
    assumption_short,
    render_capacity_assumption_notice,
)
from capa_simulation.components.condition_field import condition_field, condition_name_row
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.dialog_host import DialogBody
from capa_simulation.components.edit_file_tail import edited_file_name
from capa_simulation.components.home_figures import (
    BOTTLENECK_DETAIL_RANK_LIMIT,
    KEY_PROCESS_ABSENT_NOTICE,
    KEY_PROCESS_EMPTY_NOTICE,
    build_bottleneck_detail_figures,
    build_key_process_heatmap_figures,
    build_lob_summary_figures,
    build_plan_detail_figures,
)
from capa_simulation.components.home_main_case_chips import (
    OUTSIDE_SLOTS_TEXT,
    MainCaseMark,
    main_case_mark,
    pill_field_style,
    render_main_case_chips,
)
from capa_simulation.components.home_main_cases import MAIN_CASE_NOTICE_KEY
from capa_simulation.components.home_preference import (
    COMPARISON_REVISION_KEY,
    COMPARISON_SCENARIO_KEY,
    HOME_SUMMARY_DOWNLOAD_LABEL,
    HOME_SUMMARY_MAKE,
    HOME_SUMMARY_MAKE_KEY,
    HOME_SUMMARY_MAKE_LABEL,
    KEY_PROCESS_PICK_KEY,
    KEY_PROCESS_PRESET_KEY,
    forget_unlisted_comparison,
    render_home_preference,
    render_home_view_card,
    render_key_process_field,
    render_lob_title_row,
    render_stopped_key_process_field,
    seed_comparison_selection,
    unapplied_advance_text,
)
from capa_simulation.components.home_rendering import (
    BOTTLENECK_FIGURES,
    HOME_DRAWN_CONDITIONS_KEY,
    HOME_FIGURE_SCHEMA_VERSION,
    HOME_LOADING_STAGES,
    HOME_PERFORMANCE_KEY,
    KEY_PROCESS_FIGURES,
    LOB_FIGURES,
    PLAN_DETAIL_FIGURES,
    BottleneckFigures,
    HomeFigureCacheKey,
    HomeFigureSet,
    KeyProcessFigures,
    LobFigures,
    PlanDetailFigures,
    home_dashboard_panel,
    render_home_figures,
    render_home_performance,
    render_summary_notice,
    store_home_figures,
    take_home_figure_set,
    take_home_figures,
)
from capa_simulation.components.home_settings import (
    HOME_DIALOG_HOST,
    HomeSettingsInputs,
    close_home_settings,
    home_settings_inputs,
    home_settings_open,
    remember_settings_inputs,
    render_home_dialog_host,
    render_home_settings_box,
)
from capa_simulation.components.home_summary_workbook import (
    SHEET_SCHEMA_VERSION as HOME_SUMMARY_SCHEMA_VERSION,
)
from capa_simulation.components.home_summary_workbook import (
    HomeSummaryRequest,
    LobTables,
    PlanDetailTables,
    home_summary_file_name,
    home_summary_workbook,
)
from capa_simulation.components.loading_progress import LoadingProgress
from capa_simulation.components.outside_calculation_mark import (
    outside_calculation_mark,
    whole_outside_bases,
)
from capa_simulation.components.page_guide import render_page_guide
from capa_simulation.components.page_header import render_page_header_with_status
from capa_simulation.components.past_data_management import (
    past_data_has_pending,
    render_past_data_management,
)
from capa_simulation.components.plan_comparison_dumbbell import (
    plan_comparison_figure,
    plan_comparison_rows,
    render_plan_comparison_dumbbell,
)
from capa_simulation.components.process_labels import get_process_labels
from capa_simulation.components.process_picker import render_process_picker
from capa_simulation.components.revision_label import revision_label
from capa_simulation.components.sheet_download import (
    latest_remembered_bytes,
    remembered_bytes,
    scenario_period_rows,
)
from capa_simulation.components.state_alerts import simulation_scope
from capa_simulation.components.tab_state import OpenTab
from capa_simulation.components.table_toolbar import SheetFile, SheetMake
from capa_simulation.home_state import (
    ADVANCE_SHIPMENT_TOGGLE_KEY,
    ADVANCE_TOGGLE_KEY,
    COMPARISON_TOGGLE_KEY,
    EDP_TOGGLE_KEY,
    EXECUTION_TOGGLE_KEY,
    HOME_KEY_PROCESS_DIALOG,
    HOME_PROCESS_FILTER_DIALOG,
    HOME_SORT_MEMO_KEY,
    HOME_SUMMARY_SHEET_MEMO_KEY,
    HOME_TOGGLE_LABELS,
    LINE_CLASS_BASE_KEY,
    PAST_DATA_TOGGLE_KEY,
    PLAN_DETAIL_CUSTOMER_KEY,
    PRODUCT_SHARE_BASIS_DEFAULT,
    PRODUCT_SHARE_BASIS_KEY,
    home_toggle,
)
from capa_simulation.io.reference_cache import (
    get_effective_reference_tables,
    get_effective_reference_version,
)
from capa_simulation.korea_time import kst_clock
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    bootstrap_error_message,
    calculation_stop_notice,
    current_route_exceptions,
    selected_month_range,
    stopped_field_value,
)
from capa_simulation.performance import PerformanceTrace
from capa_simulation.persistence.cache import (
    get_scenario_repository,
    load_global_advance_load,
    load_global_advance_shipment,
    load_global_execution_capacity,
    load_global_key_process,
    load_global_past_data,
    load_global_process_group,
    load_global_securement_threshold,
    load_global_summary_note,
    load_global_top5_band,
    load_scenario_plan,
    scenario_has_revision,
)
from capa_simulation.scenario_preset_state import PROCESS_SEEN_KEY, PROCESS_SELECTION_KEY
from capa_simulation.scenario_state import (
    ensure_active_scenario,
)
from capa_simulation.services.advance_load import (
    advance_target_processes,
    apply_advance_to_density,
    apply_advance_to_securement,
    apply_advance_to_wafer,
    build_advance_load_ratio,
    unapplicable_advance_months,
)
from capa_simulation.services.advance_shipment import advance_shipment_notes
from capa_simulation.services.dashboard import (
    PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS,
    PRODUCTION_DETAIL_DIMENSIONS,
    add_detail_year_totals,
    align_detail_with_comparison,
    build_bottleneck_capacity,
    build_monthly_bottleneck_details_from_ranking,
    build_monthly_bottleneck_ranking,
    build_monthly_bottleneck_top5_from_ranking,
    build_monthly_bottlenecks_from_ranking,
    build_production_lob_summary,
    build_year_totals,
)
from capa_simulation.services.display_order import (
    PreparedDisplayOrder,
    apply_display_order,
    prepare_display_order,
)
from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
from capa_simulation.services.execution_capacity import (
    apply_execution_adjustment,
    clamped_execution_adjustments,
    empty_execution_capacity,
    unmatched_execution_adjustments,
)
from capa_simulation.services.key_process import resolve_preset_name
from capa_simulation.services.month_columns import (
    build_month_axis,
    build_past_month_labels,
    leading_past_column_count,
    month_label,
)
from capa_simulation.services.month_filter import available_month_range
from capa_simulation.services.past_data import (
    display_month_range,
    merge_past_frame,
    merge_past_months,
    merge_past_plan_detail,
    past_plan_detail_to_wide,
)
from capa_simulation.services.process_group import PROCESS_GROUPS, process_group_buttons
from capa_simulation.services.process_picker import (
    ProcessPickerItem,
    build_process_picker_summary,
)
from capa_simulation.services.process_selection import (
    apply_dialog_selection,
    remember_known_processes,
    resolve_included_processes,
    revision_processes,
    visible_processes,
)
from capa_simulation.services.product_parts import multi_part_products
from capa_simulation.services.product_share import (
    PRODUCT_SHARE_BASES,
    assign_product_slots,
    build_product_share_cells,
    combine_product_volume,
    past_product_volume,
)
from capa_simulation.services.securement_threshold import (
    SecurementThresholds,
    securement_threshold_caption,
)
from capa_simulation.services.simulation_cache import (
    build_home_simulation_cache_key,
    get_home_comparison_plan,
    get_home_lob_without_edp,
    get_home_plan_detail,
    get_home_simulation,
    get_unimplemented_basis_processes,
)
from capa_simulation.session_slot import SessionSlot
from capa_simulation.settings import DUCKDB_PATH
from capa_simulation.shared_process import publish_from_home
from capa_simulation.sidebar_status import (
    keeps_app_run_open,
    page_condition_slot,
    show_applied_month_range,
    show_calculation_stopped,
    show_month_range_unavailable,
    show_past_months_outside_range,
)

# 사이드바 조건 패널의 첫 페이지 칸 — B/N·확보율 판정에 넣을 공정(2026-10-10 사용자 결정: 「B/N
# 집계 공정」 상자를 「공정 필터」 줄로). 표준 목표·산출 결과의 「공정 필터」(표의 행을 거른다)와
# 이름이 같아 이름 줄 오른쪽 보조 글과 팝업 첫 캡션이 뜻(판정 대상)을 지킨다. 세션 키·프리셋 저장
# 이름은 그대로다(`PROCESS_SELECTION_KEY`).
PROCESS_FIELD_LABEL = "공정 필터"
PROCESS_FIELD_HINT = "B/N 판정 대상"
PROCESS_FIELD_KEY = "dashboard_bottleneck_process_dialog_open"
PROCESS_FIELD_ICON = ":material/filter_alt:"
# 공정 필터 팝업의 그룹 단추 · 사이드바 「라인 그룹」 단추 — 대응은 있는데 이번 선택지에 그 그룹
# 공정이 없어 잠근 단추의 까닭.
PROCESS_GROUP_ABSENT_HELP = "이 그룹에 넣은 공정이 이번 시나리오 · 조회기간에 없습니다."
# 「LOB 표시 조건」 카드 주요 Case 칩 밑 「라인 그룹」 줄 — 이름은 HOME 설정 카드 · Admin 탭과 같은
# 하나다(UI-CON-02). 단추는 공정 필터 팝업 그룹 단추와 같은 공용 대응이고, 누르면 그 그룹 공정만
# 곧바로 판정 대상이 된다. 필드 · 단추 줄 key 는 칩 모양 CSS 가 잡는 계약이다(`pill_field_style`).
LINE_CLASS_LABEL = "라인 그룹"
LINE_CLASS_SLUG = "line_class"
LINE_CLASS_FIELD_KEY = "home_line_class_field"
LINE_CLASS_ROW_KEY = "home_line_class_row"
LINE_CLASS_BUTTON_PREFIX = "home_line_class_group_"
# 단추가 이 수를 넘으면(그룹 여섯이면 FRONT · PKG · MI / TEST · FDY · 물류) 한 줄에 셋씩 같은 폭
# 격자다. 이하면 한 줄(좁으면 감싸 내림).
LINE_CLASS_ONE_ROW_MAX = 4
LINE_CLASS_GRID_COLUMNS = 3
# 계산이 멈춘 회차의 잠근 「라인 그룹」 단추 풍선(「HOME 설정」 상자의 멈춘 풍선과 같은 꼴 —
# `home_settings.STOPPED_HELP`).
LINE_CLASS_STOPPED_HELP = "계산이 멈춰 적용할 수 없습니다 — Alarm 의 오류를 먼저 고칩니다."
# 「라인 그룹」 기준값 — 눌린 단추가 없을 때 그룹을 누른 순간의 판정 대상(이번 선택지 안
# 공정)이다. 칠한 단추를 다시 누르면 이 값으로 돌아간다. 이 세션 전용이라 공용 프로필 · 리비전
# 프리셋 · 공용 공정 보내기에 싣지 않고, 시나리오를 불러오면 지운다(이름은 `home_state`). 비었거나
# 없음을 가르는 칸이라 처음 값이 없다(`peek`).
LINE_CLASS_BASE = SessionSlot(LINE_CLASS_BASE_KEY, list)
# HOME 요약 엑셀 내려받기 단추 key(「Capa LOB 현황」 제목 줄 오른쪽 끝 — 첫 걸음 「요약 엑셀
# 만들기」 와 같은 칸).
HOME_SUMMARY_XLSX_KEY = "home_summary_xlsx"


def process_field_value(included: int, total: int) -> str:
    """공정 필터 칸의 글자. 전부 켰으면 「전체 N공정」, 좁혔으면 「n / N 공정」."""
    if total == 0:
        return "집계할 공정 없음"
    if included >= total:
        return f"전체 {total}공정"
    return f"{included} / {total} 공정"


def render_line_class(
    group_buttons: tuple[tuple[str, tuple[str, ...]], ...],
    *,
    options: Sequence[str] = (),
    applied: Collection[str] = (),
    on_apply: Callable[[list[str], list[str]], None] | None = None,
) -> None:
    """「LOB 표시 조건」 카드의 「라인 그룹」 줄 — 이름 줄 + 그룹 단추(`process_group_buttons`
    묶음 그대로 — 그룹 목록 차례, 대응이 있는 그룹만). 묶음이 비면(대응 0행 · 읽기 실패) 줄째 서지
    않는다.

    누르면 그 그룹 공정(이번 선택지 안)만 곧바로 판정 대상이 된다 — `on_apply` 는 팝업 「선택 공정
    적용」 과 같은 함수(`apply_process_selection`)라 공용 공정 보내기까지 같고, 콜백이라 누른
    회차가 곧 새 판정 대상으로 계산하는 앱 전체 회차다. 적용된 판정 대상 가운데 이번 선택지 안
    공정(`applied`)이 그 그룹 공정과 같은 집합이면 그 단추를 칠한다(primary — 주요 Case 칩과 같은
    눌림 꼴). 칠한 단추가 없을 때 누르면 그 순간의 판정 대상을 기준값(`LINE_CLASS_BASE`)으로
    기억하고, 칠한 채 다른 그룹을 누르면 기준값은 처음 것 그대로다. 칠한 단추를 다시 누르면
    기준값을 이번 선택지와 맞대 적용하고 기준값을 지운다 — 기준값이 없거나 맞댄 것이 비면 전체
    공정(`options`)이다. 칠한 단추가 없는 회차는 기준값을 지운다(팝업으로 다른 공정을 적용했거나
    시나리오 · 조회기간이 바뀌어 맞지 않으면 낡은 기준값으로 돌아가지 않게). 시나리오 · 리비전을
    불러오면 불러온 판정 대상이 마침 한 그룹과 같아도 활성화가 지운다(`scenario_activation` — 같은
    시나리오의 새 리비전 저장은 둔다). 넘길 목록 · 기준값은
    그린 회차에 정한다 — 판정 대상은 이 세션의 앱 전체 회차만 바꾸고 그 회차가 줄을 다시
    그린다. 이번 선택지에 그 그룹 공정이 없으면 잠그고 팝업과 같은 까닭 풍선이다. `on_apply` 가
    없으면 계산이 멈춘 회차다 — 같은 자리에 모두 잠그고 까닭 풍선(줄이 빠지면 아래 토글이 밀린다
    — UI-PRF-03 · UI-INP-07), 이번 선택지를 몰라 기준값은 건드리지 않는다. 켜진 단추에는 풍선이
    없다(뜻은 Guide). 여러 그룹을 함께 보는 것은 팝업이다. 모양은 주요 Case 칩과 같은 알약 줄이고
    좁은 사이드바에서는 다음 줄로 감싸 내린다(`pill_field_style`). 단추가 넷을 넘으면 한 줄에 셋씩
    같은 폭 격자다(마지막 줄이 덜 차도 같은 폭 — 칸이 가장 긴 글보다 좁아지는 사이드바에서는 칸 수를
    줄인다). 잠긴 단추도 칸을 차지하고 멈춘 회차도 같은 묶음이라 줄 높이가 회차마다 같다. key 는
    그룹 목록 순번이다(한글 그룹 이름).
    """
    if not group_buttons:
        return
    applied_set = set(applied)
    painted = [
        on_apply is not None and bool(members) and set(members) == applied_set
        for _, members in group_buttons
    ]
    if on_apply is not None and not any(painted):
        LINE_CLASS_BASE.clear()
    base = LINE_CLASS_BASE.peek()
    # 칠하지 않은 단추가 남길 기준값 — 있으면 처음 것 그대로, 없으면 지금 판정 대상(선택지 차례).
    if base is None:
        remember = [process for process in options if process in applied_set]
    else:
        remember = list(base)
    restored = [process for process in options if process in set(base or ())] or list(options)
    columns = LINE_CLASS_GRID_COLUMNS if len(group_buttons) > LINE_CLASS_ONE_ROW_MAX else None
    st.html(
        pill_field_style(LINE_CLASS_FIELD_KEY, LINE_CLASS_ROW_KEY, LINE_CLASS_SLUG, columns=columns)
    )
    with st.container(key=LINE_CLASS_FIELD_KEY, gap=None):
        condition_name_row(LINE_CLASS_LABEL, slug=LINE_CLASS_SLUG)
        with st.container(
            key=LINE_CLASS_ROW_KEY,
            horizontal=True,
            vertical_alignment="center",
            gap="small",
        ):
            for (process_group, members), pressed in zip(group_buttons, painted, strict=True):
                reason: str | None = LINE_CLASS_STOPPED_HELP
                if on_apply is not None:
                    reason = None if members else PROCESS_GROUP_ABSENT_HELP
                st.button(
                    process_group,
                    key=f"{LINE_CLASS_BUTTON_PREFIX}{PROCESS_GROUPS.index(process_group)}",
                    type="primary" if pressed else "secondary",
                    disabled=reason is not None,
                    help=reason,
                    on_click=None if on_apply is None else _press_line_class,
                    args=(
                        on_apply,
                        restored if pressed else list(members),
                        list(options),
                        None if pressed else remember,
                    ),
                    width="stretch",
                )


def _press_line_class(
    on_apply: Callable[[list[str], list[str]], None],
    chosen: list[str],
    options: list[str],
    base: list[str] | None,
) -> None:
    """「라인 그룹」 단추 콜백 — 그린 회차가 정한 기준값을 적고(None 이면 지운다 — 칠한 단추를 다시
    누름) `on_apply`(팝업 적용과 같은 함수)로 `chosen` 을 적용한다."""
    if base is None:
        LINE_CLASS_BASE.clear()
    else:
        LINE_CLASS_BASE.set(base)
    on_apply(chosen, options)


def _owned_comparison_revision(
    database_path: str,
    scenario_id: str,
    revision_id: str,
) -> str | None:
    """고른 리비전이 아직 그 시나리오 것인지 확인한다.

    세션에 남은 값은 그 사이 시나리오가 지워졌거나 리비전이 사라졌을 수 있다. 그대로
    불러오면 화면 전체가 오류로 멈춘다. 확인해서 아니면 조용히 비교를 끈다.
    """
    try:
        owned = scenario_has_revision(database_path, scenario_id, revision_id)
    except BOOTSTRAP_ERRORS:
        return None
    return revision_id if owned else None


# HOME 회차마다 같은 입력으로 다시 하던 정렬 · 과거 합치기의 결과(표시순서 준비 · 공정 선택지
# 차례 · 과거 열을 붙인 계획 세부수량 · 도넛 색 칸 배정 · 비교와 맞춘 세부수량과 덤벨 줄 · 비교
# 리비전 이름)를 이 세션에 이름마다 두 벌까지 기억한다. 키는 그 결과를 정하는 입력 전부(내용 토큰이
# 든 HOME 계산 키 · 토글 · 공용 프로필 version · 공정 목록)다 — 토글 하나를 오가는 회차가 다시
# 만들지 않는다.
HOME_SORT_MEMO = SessionSlot(HOME_SORT_MEMO_KEY, dict, dict)
HOME_SORT_MEMO_DEPTH = 2
_Remembered = TypeVar("_Remembered")


def _remembered(
    name: str, key: tuple[Hashable, ...], build: Callable[[], _Remembered]
) -> _Remembered:
    """`name` 칸에 `key` 로 지은 값을 꺼낸다 — 없으면 지어 넣는다(가장 오래된 것부터 버린다). 꺼낸
    값은 고치지 않는다(부르는 쪽이 사본을 낸다)."""
    memo = HOME_SORT_MEMO.setdefault()
    held = memo.get(name)
    entries = [entry for entry in held if entry[0] == key] if isinstance(held, list) else []
    if entries:
        return entries[0][1]  # type: ignore[no-any-return]
    value = build()
    kept = [entry for entry in held if entry[0] != key] if isinstance(held, list) else []
    memo[name] = [*kept[-(HOME_SORT_MEMO_DEPTH - 1) :], (key, value)]
    return value


# Guide 를 진행 막대보다 먼저 단다. 막대 자리는 가이드가 있는 화면인지(숨은 Guide 트리거)로 툴바
# 단추 묶음의 폭을 가르므로, 막대가 먼저 그려지면 다른 화면에서 HOME 으로 올 때 첫 프레임만 Guide
# 몫(65px)만큼 오른쪽에 섰다가 옮겨 간다(8551 실측 18ms). 둘 다 가벼운 요소라 차례만 바꾼다.
render_page_guide("home", title="HOME", howto="lob")
# 진행 표시는 화면 맨 위 띠(툴바 단추 바로 왼쪽)에 앉는다(2026-10-08 사용자 결정). 본문 흐름에
# 두면 막대가 뜨고 질 때마다 아래 차트가 그만큼 밀려 보던 자리가 흔들린다. 띠 위에 고정되므로
# 막대가 뜨고 져도 본문이 움직이지 않고, 어느 스크롤 자리에서든 같은 자리에서 읽힌다.
# 제목 줄에는 끝 칸이 없다 — 큰 제목은 화면에서 숨으므로(인쇄·읽기 도구에만) 본문이 화면 탭 줄 바로
# 밑에서 시작한다. 주요 Case 칩은 사이드바 「LOB 표시 조건」 카드 맨 위, 공용 설정(전에는 본문의
# `Preference`·`Past Data` 탭)은 그 밑 「HOME 설정」 상자가 여는 팝업이다(2026-11-02 사용자 요청).
loading = LoadingProgress(
    render_page_header_with_status("Capa LOB Summary"),
    HOME_LOADING_STAGES,
)
# 성능 진단은 **위젯이 아니라 세션 스위치**다. 사이드바에 토글을 두면 모든 사용자가 늘
# 보는 자리를 개발용 계측 하나가 차지한다. 단계별 소요 시간은 `scripts/benchmark_home.py`
# 로 재는 것이 정본이고, 화면에서 봐야 할 때만 이 키를 세션에 직접 넣는다.
show_home_performance = bool(st.session_state.get(HOME_PERFORMANCE_KEY, False))
home_trace = PerformanceTrace()
# 토글의 위젯은 아래(계산 뒤) 사이드바 `LOB 표시 조건` 카드에서 그리지만 값은 계산보다
# 먼저 필요하다. 위젯이 `key` 로 쓰는 자리를 그대로 읽는다 — 사용자가 토글을 누르면 다음 실행의
# 이 줄에 새 값이 들어온다. 카드가 서지 않는 회차(다른 화면)에도 값은 `persist_state` 가 지킨다.
include_edp = home_toggle(st.session_state, EDP_TOGGLE_KEY)
# `제품별 비중` 행의 단위. 모르는 값(예전 세션에 남은 값)은 기본 단위로 읽는다.
product_share_basis = str(
    st.session_state.get(PRODUCT_SHARE_BASIS_KEY, PRODUCT_SHARE_BASIS_DEFAULT)
)
if product_share_basis not in PRODUCT_SHARE_BASES:
    product_share_basis = PRODUCT_SHARE_BASIS_DEFAULT
# 기본은 **켬**이다. 끄면 과거 구간을 화면에서 빼고 활성 시나리오의 계산 결과만 남긴다.
# 토글도 `home_state` 의 같은 기본값을 읽어 첫 계산과 첫 위젯 표시를 맞춘다.
include_past = home_toggle(st.session_state, PAST_DATA_TOGGLE_KEY)
# 「선행 B/O」 — 계획 밖 B/O 재공을 부하에 더한다. 키 이름(advance)은 세션 계약이라 그대로다.
show_advance = home_toggle(st.session_state, ADVANCE_TOGGLE_KEY)
# 「선행 입고」 — 계산은 그대로 두고 Density 칸에 선행 입고 실적을 적기만 한다.
show_advance_shipment = home_toggle(st.session_state, ADVANCE_SHIPMENT_TOGGLE_KEY)
show_execution = home_toggle(st.session_state, EXECUTION_TOGGLE_KEY)
plan_detail_customer = home_toggle(st.session_state, PLAN_DETAIL_CUSTOMER_KEY)
# 비교 대상은 공용 프로필이라 새 브라우저 세션에도 남아 있다. 세션 키를 읽기 **전에**
# 심어야 첫 화면부터 「GAP」 토글이 켜진다 — 심는 자리가 Preference 피커 안에만 있으면
# 「HOME 설정」 팝업을 한 번 열어야 켜진다. 그 앞에서 세션 값이 가리키는 시나리오를 다른 곳에서
# 보관·삭제했으면 걷는다 — 피커는 팝업을 연 회차에만 돌아 그 몫을 맡을 수 없다(전에는 숨은
# Preference 탭이 매 회차 걷었다). 목록은 캐시라 회차마다 DB 를 보지 않는다. 걷은 뒤 심으므로 같은
# 회차에 공용 프로필 값(있으면)으로 선다 — 새 세션과 같다.
forget_unlisted_comparison(str(DUCKDB_PATH.resolve()))
seed_comparison_selection(str(DUCKDB_PATH.resolve()))
comparison_scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
comparison_revision_id = st.session_state.get(COMPARISON_REVISION_KEY)
comparison_ready = bool(comparison_scenario_id and comparison_revision_id)
show_comparison = home_toggle(st.session_state, COMPARISON_TOGGLE_KEY) and comparison_ready
plan_detail_dimensions = (
    PRODUCTION_DETAIL_CUSTOMER_DIMENSIONS if plan_detail_customer else PRODUCTION_DETAIL_DIMENSIONS
)
# 공정 표시명은 화면 라벨일 뿐이라 계산 입력이 아니다. `content_token` 을 다시
# 발급하지 않고 Figure 캐시 키에 버전 정수만 접어 넣는다.
process_labels = get_process_labels()
# 공용 라인 그룹 대응 — 사이드바 「라인 그룹」 줄이 이번 선택지에 맞대고 선행 B/O 가 FRONT 공정을
# 고른다(공용 프로필 캐시라 쓰기 세대가 그대로면 DB 를 보지 않는다). 계산이 멈춘 회차에도 줄을
# 잠근 채 세우려고 계산 `try` 앞에서 따로 읽는다 — 읽지 못하면 줄이 빠지고 선행 B/O 는 어느
# 공정 확보율에도 걸지 않는다(DB 를 못 읽으면 본문이 먼저 알린다).
# 공정 필터 팝업은 여는 회차에 다시 읽는다(`_process_filter_dialog` — 호스트만 도는 회차의 인자는
# 직전 앱 전체 회차 것이다).
try:
    process_group_rows = load_global_process_group(str(DUCKDB_PATH.resolve())).assignments
except BOOTSTRAP_ERRORS:
    process_group_rows = ()

try:
    reference_version = get_effective_reference_version()
    reference_tables = get_effective_reference_tables()
    active_scenario = ensure_active_scenario(reference_tables, reference_version)
    selected_start, selected_end = selected_month_range()
    source_start, source_end = available_month_range(reference_tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
    # 과거 구간은 계산 원천의 월 범위 밖에 있다. 원천 범위로만 자르면 넣어 둔 과거가 절대
    # 조회 범위에 들어오지 못한다. 볼 수 있는 범위를 과거 구간만큼 넓힌다.
    # **저장된 것**과 **화면에 그릴 것**을 갈라 둔다. 아래 토글은 대시보드에서 과거를 빼는
    # 표시 설정일 뿐 데이터를 지우는 뜻이 아닌데, 비운 프로필 하나만 들고 다니면 「HOME 설정」
    # 팝업의 Past Data 탭이 그것을 「저장된 값」으로 읽어 저장할 때 덮어쓴다.
    stored_past_profile = load_global_past_data(str(DUCKDB_PATH.resolve()))
    past_profile = stored_past_profile
    if not include_past:
        # 행만 비우고 **컬럼과 dtype 은 그대로 둔다.** 아래 병합·와이드 변환이 컬럼을 보고
        # 돌기 때문에 빈 프레임을 새로 만들면 그 자리에서 깨진다. 이렇게 두면 병합이 전부
        # 무동작이 되어, 과거를 빼는 분기를 화면 코드 곳곳에 심지 않아도 된다.
        #
        # `version` 도 0 이 되어 Figure 캐시 키가 갈린다 — 켠 화면과 끈 화면이 같은 칸을
        # 나눠 쓰지 않는다.
        past_profile = replace(
            stored_past_profile,
            version=0,
            monthly=past_profile.monthly.iloc[:0],
            plan_detail=past_profile.plan_detail.iloc[:0],
            securement=past_profile.securement.iloc[:0],
        )
    past_months = [int(value) for value in past_profile.monthly["생산계획년월"]]
    # 이 범위가 HOME 계산 캐시 키의 달이다. 같은 계획을 보이는 화면(필요 단축 일정)이 같은 함수로
    # 범위를 내야 캐시를 나눈다.
    display_range = display_month_range(
        (selected_start, selected_end), (source_start, source_end), past_months
    )
    available_start, available_end = display_range.available_start, display_range.available_end
    effective_start, effective_end = display_range.start, display_range.end
    if display_range.empty:
        show_month_range_unavailable()
        raise ValueError(
            "선택 범위에 생산계획 데이터가 없습니다 "
            f"(데이터 범위 {month_label(available_start)}–"
            f"{month_label(available_end)})"
        )
    # 고른 범위 밖의 과거 구간은 표에 들어오지 못한다. 넣어 둔 값이 사라진 것처럼 보이므로
    # 시작월을 어디까지 내려야 하는지 알린다. 적용 범위 표시와 같은 자리를 쓴다.
    hidden_past_months = [month for month in past_months if month < effective_start]
    if hidden_past_months:
        show_past_months_outside_range(min(hidden_past_months))
    else:
        show_applied_month_range(effective_start, effective_end)
    home_trace.mark("기준정보·시나리오")
    loading.advance()

    # 부하 예외 선언 판은 이 회차에 한 번 읽는다 — 계산 키(접은 계산 토큰)와 그림 키(판 지문)가 같은
    # 판이다.
    route_exceptions = current_route_exceptions()
    home_simulation_cache_key = build_home_simulation_cache_key(
        reference_version=reference_version,
        scenario_token=active_scenario["content_token"],
        start_month=effective_start,
        end_month=effective_end,
        display_order=reference_tables["RQ_DISPLAY_ORDER"],
        route_exceptions=route_exceptions.declaration,
    )
    home_trace.mark("캐시 키 생성")
    try:
        (
            monthly_density,
            production_detail,
            monthly_wafer,
            securement_rate,
            assumed_capacity_defaults,
            product_volume_with_edp,
        ) = get_home_simulation(
            cache_key=home_simulation_cache_key,
            _tables=active_scenario["tables"],
            _display_order=reference_tables["RQ_DISPLAY_ORDER"],
            _reference_tables=reference_tables,
        )
    except ValueError:
        # 바로 위에서 사이드바에 「✓ 적용」을 썼다. Capa 는 시나리오 전체 기간으로 계산해
        # 조회기간 밖 달의 기준정보 오류로도 멈추므로, 그때 「✓ 적용」을 거둬야 본문
        # 「계산을 멈췄습니다」와 어긋나지 않는다. 본문 안내는 아래 `except` 가 그대로 한다.
        show_calculation_stopped()
        raise
    # 제품별 비중이 그리는 수량. 색 칸은 EDP 를 **포함한** 쪽(`product_volume_with_edp`)에서
    # 정한다 — EDP 를 꺼도 남은 제품의 색이 바뀌지 않는다.
    product_volume = product_volume_with_edp
    if not include_edp:
        # LOB 로 표현되는 값만 EDP 를 뺀다. 확보율과 B/N 공정 순위는 설비가 받는 전체
        # 부하 기준이라 그대로 둔다.
        (
            monthly_density,
            production_detail,
            monthly_wafer,
            product_volume,
        ) = get_home_lob_without_edp(
            cache_key=home_simulation_cache_key,
            _tables=active_scenario["tables"],
            _display_order=reference_tables["RQ_DISPLAY_ORDER"],
        )
    if plan_detail_customer:
        # 기본 조합의 세부수량은 위에서 이미 나왔다. 분류를 바꾼 사람만 다시 만든다.
        production_detail = get_home_plan_detail(
            cache_key=home_simulation_cache_key,
            _tables=active_scenario["tables"],
            _display_order=reference_tables["RQ_DISPLAY_ORDER"],
            include_edp=include_edp,
            include_customer=True,
        )
    comparison_density: pd.DataFrame | None = None
    comparison_wafer: pd.DataFrame | None = None
    comparison_detail: pd.DataFrame | None = None
    # **Figure 캐시 키가 보는 것은 이 값이다.** 고른 리비전이 아니라 실제로 붙은 리비전이다 —
    # 토글은 켜져 있어도 그 리비전이 지워졌거나 DB 를 잠깐 못 읽으면 비교 없이 그린다.
    # 요청한 값을 키에 적으면 그렇게 GAP 없이 그려진 그림이 「GAP 켜짐」 키로 저장되고,
    # 다음 실행에서 DB 가 멀쩡해져도 그 그림이 그대로 나와 GAP 이 조용히 사라진 채로 남는다.
    applied_comparison_revision_id: str | None = None
    if show_comparison:
        owned_revision_id = _owned_comparison_revision(
            str(DUCKDB_PATH.resolve()),
            str(comparison_scenario_id),
            str(comparison_revision_id),
        )
        comparison_plan: pd.DataFrame | None = None
        if owned_revision_id is not None:
            # 비교는 계획 한 장만 쓴다. 확인 뒤 다른 세션이 그 리비전을 지웠으면(`KeyError`)
            # 확인에서 걸린 것과 같이 조용히 비교를 끈다.
            try:
                comparison_plan = load_scenario_plan(str(DUCKDB_PATH.resolve()), owned_revision_id)
            except BOOTSTRAP_ERRORS:
                owned_revision_id = None
        if owned_revision_id is not None and comparison_plan is not None:
            (
                comparison_density,
                comparison_wafer,
                comparison_detail,
            ) = get_home_comparison_plan(
                cache_key=home_simulation_cache_key,
                _tables=active_scenario["tables"],
                _comparison_plan=comparison_plan,
                _display_order=reference_tables["RQ_DISPLAY_ORDER"],
                comparison_revision_id=owned_revision_id,
                include_edp=include_edp,
                detail_dimensions=tuple(plan_detail_dimensions),
            )
            applied_comparison_revision_id = owned_revision_id
    # 과거 구간은 계산에 없는 달만 채운다. 계산 결과가 있는 달은 계산이 이긴다.
    calculated_months = {int(value) for value in monthly_density["생산계획년월"]}
    monthly_density = merge_past_months(
        monthly_density,
        past_profile.monthly,
        value_columns={"Density": "부하량"},
        start_month=effective_start,
        end_month=effective_end,
    )
    monthly_wafer = merge_past_months(
        monthly_wafer,
        past_profile.monthly,
        value_columns={"Wafer Total": "Wafer 부하량"},
        start_month=effective_start,
        end_month=effective_end,
    )
    securement_rate = merge_past_frame(
        securement_rate,
        past_profile.securement,
        start_month=effective_start,
        end_month=effective_end,
    )
    # 상세 B/N 이 요구하는 두 칸은 과거 입력에 없다. 컬럼 자체가 없으면 그 화면이 죽으므로
    # 결측으로 자리만 만든다 — 화면은 빈 칸으로 그린다.
    for equipment_column in ("가용대수", "소요대수"):
        if equipment_column not in securement_rate.columns:
            securement_rate[equipment_column] = pd.NA
    # 표시순서 규칙은 HOME 계산 키의 지문(`home_simulation_cache_key[-1]`)으로 한 번만 준비한다 —
    # 아래 정렬 둘이 날 표를 받으면 회차마다 규칙 검증 · 파생을 두 번 했다. 준비가 실패하면 예전처럼
    # 이 `try` 가 받는다(기억하지 않는다).
    raw_display_order = reference_tables["RQ_DISPLAY_ORDER"]

    def _prepared_order() -> PreparedDisplayOrder | None:
        return _remembered(
            "display_order",
            (home_simulation_cache_key[-1],),
            partial(prepare_display_order, raw_display_order),
        )

    def _product_parts() -> frozenset[str]:
        # 과거 입력에는 부품이 없어, 부품을 가르는 제품(리비전 계획 전체로 판정 — 내용 토큰이
        # 정한다)의 과거 열 · 조각은 「제품 (-)」 이다. 계획 세부수량 과거 열과 제품별 비중 과거
        # 조각이 한 판정을 쓴다.
        return _remembered(
            "product_parts",
            (home_simulation_cache_key[1],),
            partial(multi_part_products, active_scenario["tables"]["RQ_PKG_PLAN"]),
        )

    def _merged_detail(detail: pd.DataFrame) -> pd.DataFrame:
        past_detail = past_plan_detail_to_wide(
            past_profile.plan_detail,
            plan_detail_dimensions,
            start_month=effective_start,
            end_month=effective_end,
            exclude_months=calculated_months,
            multi_part=_product_parts(),
        )
        # 붙일 과거 열이 없으면 합치기가 표를 그대로 돌려주고 정렬하지 않는다(규칙도 보지 않는다).
        return merge_past_plan_detail(
            detail,
            past_detail,
            plan_detail_dimensions,
            None if past_detail.empty else _prepared_order(),
        )

    # 과거 열을 붙인 계획 세부수량은 (HOME 계산 키 · EDP · 거래선 칸 · 과거 구간 프로필 version)이
    # 정한다 — 계산 구간 달(`calculated_months`)도 그 키의 계산에서 나온다. 꺼낸 표는 사본으로 쓴다.
    production_detail = _remembered(
        "plan_detail",
        (home_simulation_cache_key, include_edp, plan_detail_customer, past_profile.version),
        partial(_merged_detail, production_detail),
    ).copy()
    # 과거 구간은 제품별 PKG 만 있다(Wafer 는 월 합계뿐). 그리는 수량에는 잇되, 색 칸을 정하는
    # 목록(`product_volume_with_edp`)에는 섞지 않고 따로 넘긴다 — 과거 전용 제품이 계산 구간
    # 제품의 칸을 밀어내지 않게(`assign_product_slots`).
    past_products = past_product_volume(
        past_profile.plan_detail,
        start_month=effective_start,
        end_month=effective_end,
        exclude_months=calculated_months,
        multi_part=_product_parts(),
    )
    product_volume = combine_product_volume(product_volume, past_products)
    # 확보율 보정은 **원데이터 기준**이다. 기준정보 밖에서 생긴 변수(비가동·UPEH·
    # 재공)를 원 확보율에 퍼센트포인트로 얹은 뒤, 선행은 그렇게 조정된 값 위에 변동률을
    # 곱한다. 조정이 없어도 부른다 — `기준 확보율`·`확보율 증감`·`실행 비고`(내부 이름) 세 컬럼이
    # 항상 있어야 뒤의 순위·Figure 가 컬럼 유무로 갈라지지 않는다.
    execution_profile = load_global_execution_capacity(str(DUCKDB_PATH.resolve()))
    top5_band_profile = load_global_top5_band(str(DUCKDB_PATH.resolve()))
    key_process_profile = load_global_key_process(str(DUCKDB_PATH.resolve()))
    # 판정 기준은 시나리오와 무관한 공용 정책값이다. HOME 설정 → 판정 기준 한 곳에서 정한다.
    threshold_profile = load_global_securement_threshold(str(DUCKDB_PATH.resolve()))
    # Capa 요약은 계산에 들어가지 않는 화면 문구다. 그래서 Figure 캐시 키에도 넣지 않는다 —
    # 넣으면 문구 한 줄을 고칠 때마다 여섯 Figure 를 다시 그린다.
    summary_profile = load_global_summary_note(str(DUCKDB_PATH.resolve()))
    execution_rows = execution_profile.rows if show_execution else empty_execution_capacity()
    unmatched_execution = unmatched_execution_adjustments(securement_rate, execution_rows)
    securement_rate = apply_execution_adjustment(securement_rate, execution_rows)
    clamped_execution = clamped_execution_adjustments(securement_rate)
    advance_profile = load_global_advance_load(str(DUCKDB_PATH.resolve()))
    # 선행 입고 실적은 계산에 들어가지 않는 표시값이다. 편집기는 토글과 무관하게 늘 저장본을 보여
    # 줘야 하므로 늘 읽는다(공용 캐시라 값싸다).
    advance_shipment_profile = load_global_advance_shipment(str(DUCKDB_PATH.resolve()))
    baseline_density = monthly_density
    baseline_wafer = monthly_wafer
    # 선행 전 확보율 — 선행 B/O 를 켜면 B/N 이 바뀔 수 있어(FRONT 공정에만 곱한다) 선행 전 B/N 을
    # 이것으로 따로 매긴다(`lob_tables`).
    baseline_securement = securement_rate
    # 선행 B/O 를 거는 FRONT 공정(공용 라인 그룹 — 읽지 못했으면 빈 묶음). 그림 키에 든다.
    advance_processes = advance_target_processes(process_group_rows) if show_advance else ()
    advance_ratio: pd.DataFrame | None = None
    unapplied_advance_months: list[int] = []
    if show_advance:
        # 변동률은 **화면이 지금 쓰는 계획** 기준이다. EDP 를 뺀 화면이면 뺀 계획이
        # 기준이라야 어느 상태에서든 FRONT 공정의 Capa 가 그대로이고 Density 증감이 입력값과 같다.
        advance_ratio = build_advance_load_ratio(monthly_density, advance_profile.rows)
        unapplied_advance_months = unapplicable_advance_months(advance_ratio)
        monthly_density = apply_advance_to_density(monthly_density, advance_ratio)
        monthly_wafer = apply_advance_to_wafer(monthly_wafer, advance_ratio)
        # 제품별 Wafer 도 같은 변동률로 나눈다. 달 안의 비중은 그대로지만 조각 hover 의 수량과
        # 분모가 `Wafer 계획` 행과 같아지고, 연간 Total 도넛은 선행이 반영된 달 무게로 선다.
        product_volume = apply_advance_to_wafer(product_volume, advance_ratio)
        securement_rate = apply_advance_to_securement(
            securement_rate, advance_ratio, processes=advance_processes
        )
    # 확보율 표와 같은 공용 순서를 먼저 정한 뒤, 선택 dialog가 부족 여부로만 구역을 나눈다.
    # 표시명은 정렬 키나 세션값으로 쓰지 않는다. 규칙 밖의 공정은 기존 이름순으로 남는다.
    # 이 try 안에 둔다 — 잘못 저장된 표시순서 규칙에 `apply_display_order` 가 ValueError 를
    # 내면, 밖에서는 안내 대신 traceback 으로 HOME 전체가 멈추고 진행 막대도 남는다.
    process_names = tuple(
        sorted(securement_rate["공정"].astype("string").str.strip().dropna().unique().tolist())
    )
    # 차례는 (공정 이름들, 표시순서 지문)이 정한다 — 기억한 묶음을 새 목록으로 낸다.
    process_options = list(
        _remembered(
            "process_options",
            (process_names, home_simulation_cache_key[-1]),
            lambda: tuple(
                apply_display_order(
                    pd.DataFrame({"공정": list(process_names)}),
                    _prepared_order(),
                    PAGE_CALCULATION,
                    TAB_SECUREMENT,
                )["공정"]
                .astype(str)
                .tolist()
            ),
        )
    )
    # 「상세 B/N 공정」 제목 줄 끝 「계산 밖 n공정」 — B/N 순위가 소요기준 BOX · PCB 경로 없이
    # 정해지는 자리다. 목록은 산출 결과 표 제목 줄 · 공정 필터 팝업 단추와 같은 칸(선언을 접지
    # 않은 내용 토큰 + 계산 조회기간)이라 n 은 공정 필터와 상관없이 조회기간 전체의 수다. 풍선의
    # 공정 차례는 공정 필터 선택지와 같은 표시순서다.
    outside_processes = get_unimplemented_basis_processes(
        str(active_scenario["content_token"]),
        effective_start,
        effective_end,
        _reqb=active_scenario["tables"]["RQ_REQB"],
    )
    outside_names = tuple(item.process for item in outside_processes)
    outside_order: tuple[str, ...] = (
        _remembered(
            "outside_order",
            (outside_names, home_simulation_cache_key[-1]),
            lambda: tuple(
                apply_display_order(
                    pd.DataFrame({"공정": list(outside_names)}),
                    _prepared_order(),
                    PAGE_CALCULATION,
                    TAB_SECUREMENT,
                )["공정"]
                .astype(str)
                .tolist()
            ),
        )
        if outside_names
        else ()
    )
    bottleneck_mark = outside_calculation_mark(
        outside_processes, label=process_labels.label, order=outside_order
    )
    home_trace.mark("HOME 계산 파이프라인")
    loading.advance()
except BOOTSTRAP_ERRORS as exc:
    # 막대를 남긴 채 멈추면 오류 문구 위에 멈춰 선 진행률이 함께 보인다.
    loading.close()
    # 기준 정보의 빈 칸으로 멈췄으면 알림이 채울 화면을 연다. 같은 `except` 가 받는 DB 오류 · 자료
    # 없는 달은 그 화면이 없어 HOME 줄 그대로다.
    stop = calculation_stop_notice(exc, labels=process_labels)
    stop_message = (
        bootstrap_error_message(exc, labels=process_labels) if stop is None else stop.message
    )
    # 패널의 공정 필터 · 주요공정 히트맵 줄은 계산 뒤에야 채워진다. 멈춘 회차에도 잠긴 줄로 자리를
    # 지켜 패널 높이가 회차마다 흔들리지 않게 한다 — 까닭은 Alarm 의 오류가 말한다. 공식버전이 없는
    # 빈 상태면 값 칸도 본문 회색 줄과 같은 글이다(`stopped_field_value`).
    stopped_value = stopped_field_value(stop_message)
    with page_condition_slot(0).container():
        condition_field(
            PROCESS_FIELD_LABEL,
            stopped_value,
            slug="process_filter",
            key=PROCESS_FIELD_KEY,
            icon=PROCESS_FIELD_ICON,
            status=PROCESS_FIELD_HINT,
            disabled=True,
        )
    with page_condition_slot(1).container():
        render_stopped_key_process_field(stopped_value)
    render_data_error(
        stop_message,
        code="HM-01",
        text=None if stop is None else stop.text,
        goto=None if stop is None else stop.goto,
    )
    # 보는 조건 카드는 멈춘 회차에도 선다. 오류가 시키는 조치(EDP 포함을 켜기·GAP 끄기)가 이 카드의
    # 토글이라 여기서도 그려야 화면에서 따를 수 있다(2026-10-22 사용자 결정). key 가 정상 회차와
    # 같아 바꾼 값으로 다음 회차가 다시 계산한다. 주요 Case 칩도 그대로 선다 — 다른 Case 로 옮기는
    # 것이 멈춘 화면에서 벗어나는 길이기도 하다. 다만 「HOME 설정」 팝업은 본문이 계산 결과(월
    # 축·공정 목록)를 써서 열 수 없다 — 상자를 잠근 채 같은 자리에 세우고(사이드바가 회차마다
    # 흔들리지 않는다) 미지정 칩도 잠그며, 열려 있던 팝업은 닫는다(열림 칸이 남으면 다음 정상 회차에
    # 뜻밖에 다시 뜬다). 「라인 그룹」 줄도 이번 선택지를 몰라 같은 자리에 모두 잠근다.
    close_home_settings()
    render_home_settings_box(pending=past_data_has_pending(), stopped=True)
    render_home_view_card(
        comparison_ready=comparison_ready,
        chips=partial(render_main_case_chips, str(DUCKDB_PATH.resolve()), settings_ready=False),
        line_class=partial(render_line_class, process_group_buttons(process_group_rows, ())),
    )
    st.stop()

# 히트맵이 **실제로 그릴** 목록. 고른 공정이 이 시나리오·조회기간에 없으면 건너뛰되
# 프로필에서 지우지는 않는다 — 공용 설정이라 다른 시나리오에는 그 공정이 있다.
# `resolve_included_processes` 를 쓰지 않는다. 그쪽의 「직전 옵션에 없던 공정은 새 공정
# 이니 포함」 규칙은 B/N 집계용이고, 주요공정은 명시적 선택이라 자동으로 들어오면 안 된다.
# 어느 프리셋을 그릴지는 사이드바 `주요공정 히트맵` 줄의 팝업이 정한다(세션의 보는 조건, 위젯이
# 아닌 세션 값). 고르면 다시 돌아 이 줄부터 새 값이다. 「HOME 설정」 → Capa 요약 · 표시 에서 보던
# 프리셋의 이름을 바꾸면 그 저장이 이 칸을 곧바로 새 이름으로 적는다.
key_process_preset = resolve_preset_name(
    key_process_profile.preset_names, st.session_state.get(KEY_PROCESS_PRESET_KEY)
)
# 실제로 보는 프리셋을 세션에도 남긴다 — 고른 프리셋이 지워졌으면 기본(첫 프리셋)으로 적어, 팝업과
# 다음 회차가 같은 값을 본다.
if key_process_preset is not None:
    st.session_state[KEY_PROCESS_PRESET_KEY] = key_process_preset
applied_key_processes = [
    process
    for process in key_process_profile.processes_of(key_process_preset)
    if process in set(process_options)
]
PROCESS_DIALOG_DRAFT_KEY = "dashboard_bottleneck_process_dialog_draft"
known_processes = st.session_state.get(PROCESS_SEEN_KEY)
# 리비전의 `RQ_REQB` 공정은 기준이 없는 회차(프리셋을 건 직후·새 세션)에만 읽는다 — 그때 아는 공정의
# 출발점이다. 다른 회차는 표를 더 훑지 않는다.
revision_universe = revision_processes(active_scenario["tables"]) if known_processes is None else []
if PROCESS_SELECTION_KEY not in st.session_state:
    # 예전 사이드바 토글 키(dashboard_bottleneck_process_{공정})를 읽던 이관 코드였다.
    # 그 토글은 70ad6d0 에서 지워져 항상 기본값 True — 곧 전체 목록이다.
    st.session_state[PROCESS_SELECTION_KEY] = remember_known_processes(
        None, process_options, revision_universe
    )
else:
    saved_processes = st.session_state[PROCESS_SELECTION_KEY]
    if isinstance(saved_processes, list):
        # 저장된 것은 **포함 목록**이라 "사용자가 끈 공정" 과 "처음 보는 공정" 이 구분되지
        # 않는다. 이 세션이 이미 아는 공정을 함께 들고 있다가, 거기 없던 공정만 새 공정으로
        # 보아 포함한다. 시나리오를 바꾸거나 과거 구간을 넣어 공정이 늘었을 때 그것들이
        # 조용히 빠지면 B/N 이 틀린다. 이번 조회기간에 보이지 않는 공정은 지우지 않는다 —
        # 그대로 리비전 프리셋에 실려야 한다(`services/process_selection`).
        st.session_state[PROCESS_SELECTION_KEY] = resolve_included_processes(
            saved_processes,
            process_options,
            known_processes,
        )
st.session_state[PROCESS_SEEN_KEY] = remember_known_processes(
    known_processes, process_options, revision_universe
)


def set_process_dialog_selection(processes: list[str]) -> None:
    st.session_state[PROCESS_DIALOG_DRAFT_KEY] = list(processes)


def apply_process_selection(chosen: Collection[str], options: list[str]) -> None:
    """판정 대상을 이번 선택지(`options`) 안 `chosen` 으로 바꾼다 — 공정 필터 팝업 「선택 공정
    적용」 과 사이드바 「라인 그룹」 단추(콜백)의 한 길이다.

    이번 조회기간에 보이지 않던 공정은 건드리지 않는다(`apply_dialog_selection`). 팝업 초안은
    걷는다. 좁힌 공정을 다른 화면(기준 정보 · 산출 결과 · 가용설비 Main · Space 등)의 공용 공정
    칸으로 복사만 한다(2026-11-08 사용자 답 P1 · P2-1 — HOME 은 보내기만). 다른 화면에서 고른 값은
    이 판정 대상과 리비전 저장값(`PROCESS_SELECTION_KEY`)에 들지 않는다. 모두 켰으면 공용 값을
    지운다(전체). 팝업 단추 글자(표시명)를 함께 실어 머리 띠 공정 칩이 같은 글자로 읽는다."""
    st.session_state[PROCESS_SELECTION_KEY] = apply_dialog_selection(
        chosen, options, st.session_state[PROCESS_SELECTION_KEY]
    )
    st.session_state.pop(PROCESS_DIALOG_DRAFT_KEY, None)
    shown = process_labels.unique_format_func(options)
    publish_from_home(chosen, options, labels={option: shown(option) for option in options})


def toggle_process_dialog_selection(process: str) -> None:
    selected = list(st.session_state.get(PROCESS_DIALOG_DRAFT_KEY, []))
    if process in selected:
        selected.remove(process)
    else:
        selected.append(process)
    set_process_dialog_selection(selected)


def open_process_filter(included: list[str]) -> None:
    """공정 필터 칸의 콜백 — 초안을 지금 판정 대상으로 적고 HOME 팝업 호스트로 연다(다른 팝업 칸부터
    비운다 — `DialogHost.open`). 호스트만 다시 돌 수 있으면 HOME 은 다시 계산하지 않고 진행 막대도
    뜨지 않는다(2026-11-08 사용자 답 U5 — 설계 규칙 UI-PRF-01, 전에는 칸을 누른 회차가 앱 전체였다).
    `included` 는 칸을 그린 회차의 판정 대상이다."""
    set_process_dialog_selection(included)
    HOME_DIALOG_HOST.open(HOME_PROCESS_FILTER_DIALOG, PROCESS_FIELD_KEY)


# HOME 팝업 호스트가 열림 값 `process_filter` 로 연다. 닫기(X·바깥·Esc)는 호스트만 돈다 — 닫는
# 회차에 HOME 이 할 일이 없다. 초안은 팝업 안에서만 읽히고 열 때마다 `open_process_filter` 가 다시
# 적으며, 판정 대상을 바꾸는 것은 「선택 공정 적용」(열림 칸을 지우고 앱 전체 재실행) 하나다.
# 주요공정 히트맵 팝업도 같다. 호스트만 도는 여는 회차의 인자(선택지 · 확보율 · 기간)는 직전 앱 전체
# 회차의 것이고, 공정 단추 묶음 · 자동 갱신 표지 · 그룹 단추 묶음은 팝업을 여는 회차에만
# 만든다(`_process_filter_dialog`).
@st.dialog(
    PROCESS_FIELD_LABEL,
    width="large",
    icon=PROCESS_FIELD_ICON,
    on_dismiss=HOME_DIALOG_HOST.close,
)
@keeps_app_run_open
def show_process_filter_dialog(
    options: list[str],
    items: tuple[ProcessPickerItem, ...],
    threshold_caption: str,
    start_month: int,
    end_month: int,
    auto_off_marks: Mapping[str, str] | None = None,
    outside_bases: Mapping[str, str] | None = None,
    group_buttons: tuple[tuple[str, tuple[str, ...]], ...] = (),
) -> None:
    draft_selection = st.session_state.get(PROCESS_DIALOG_DRAFT_KEY, [])
    if not isinstance(draft_selection, list):
        draft_selection = []
    selected_set = {str(process) for process in draft_selection if process in options}

    # 머리에는 설명 글을 두지 않는다(2026-11-04 검수 의견 home-20). 고른 수가 머리이고, 무엇을
    # 고르는지(표의 행을 거르는 다른 화면의 「공정 필터」와 달리 판정에 넣을 공정)와 그 기간 · 확보
    # 기준은 그 줄의 풍선이다 — 「확보 기준 미달 · 충족」 묶음을 읽는 데 기준 값이 든다. 기준은
    # 사사오입한 정수 퍼센트(`threshold_percent_label`)이고 기본값과 다른 달이 기간 안에 있으면 그
    # 수를 덧붙인다. 판정 규칙(유효한 월 중 최저 확보율)과 기준을 정하는 자리(HOME 설정 → 판정
    # 기준 탭)는 Guide 가 말한다.
    st.markdown(
        f"**선택 {len(selected_set)} / {len(options)}**",
        help=(
            "B/N·확보율 판정에 넣을 공정 · "
            f"{month_label(start_month)}–{month_label(end_month)} · {threshold_caption}"
        ),
    )
    # 적용은 타일 목록 **위** 작업 줄이다 — 공정이 많으면 목록 아래 버튼이 팝업 밖으로 밀린다.
    with st.container(horizontal=True, gap="small"):
        apply_selection = st.button(
            "선택 공정 적용",
            key="dashboard_bottleneck_process_apply",
            type="primary",
            icon=":material/check:",
            help="눌러야 대시보드에 반영됩니다. 닫으면 고른 초안은 버립니다.",
        )
        st.button(
            "전체 ON",
            icon=":material/select_all:",
            on_click=set_process_dialog_selection,
            args=(options,),
            key="dashboard_bottleneck_process_all_on",
        )
        st.button(
            "전체 OFF",
            icon=":material/deselect:",
            on_click=set_process_dialog_selection,
            args=([],),
            key="dashboard_bottleneck_process_all_off",
        )
        st.button(
            "적용값 복원",
            icon=":material/undo:",
            on_click=set_process_dialog_selection,
            args=(list(st.session_state[PROCESS_SELECTION_KEY]),),
            key="dashboard_bottleneck_process_restore",
        )
    # 그룹 단추는 작업 줄 아래 둘째 줄이다 — 누르면 초안이 그 그룹 공정(선택지 차례)만 남고, 판정
    # 대상은 「전체 ON」 처럼 「선택 공정 적용」 을 눌러야 바뀐다. 대응이 없는 그룹은 단추가 없고
    # 대응이 0행이면 줄째 서지 않는다. 대응은 있는데 이번 선택지에 그 그룹 공정이 없으면 잠그고
    # 까닭 풍선을 단다. 켜진 단추에는 `help` 를 달지 않는다 — 팝업을 다시 그리는 단추의 `help`
    # 풍선은 열린 채 남는다(`components/process_picker`). key 는 그룹 목록 순번이다(한글 그룹 이름).
    if group_buttons:
        with st.container(horizontal=True, gap="small"):
            for process_group, members in group_buttons:
                st.button(
                    process_group,
                    key=f"dashboard_bottleneck_process_group_{PROCESS_GROUPS.index(process_group)}",
                    on_click=set_process_dialog_selection,
                    args=(list(members),),
                    disabled=not members,
                    help=None if members else PROCESS_GROUP_ABSENT_HELP,
                )

    # 버튼에 보이는 글자만 표시명이며 콜백과 선택값은 반드시 원본 `공정` 이다.
    # 값을 표시명으로 바꾸면 아래 세션 되쓰기가 옵션에 없는 값을 만들어 대시보드가 오류
    # 없이 텅 빈다. 표시명이 다른 공정의 글자와 겹치면 「표시명 (원본)」 으로 가른다
    # (`unique_format_func` — 같은 「AVI」 두 단추가 미달 · 충족에 따로 섰다, 2026-11-07 조사).
    render_process_picker(
        items,
        selected_set,
        format_func=process_labels.unique_format_func(options),
        on_toggle=toggle_process_dialog_selection,
        marks=auto_off_marks,
        outside=outside_bases,
    )
    if apply_selection:
        # 이번 조회기간에 보이지 않던 공정은 팝업이 건드리지 않았다 — 그대로 둔다. 공용 공정
        # 보내기까지 사이드바 「라인 그룹」 단추와 같은 길이다.
        apply_process_selection(selected_set, options)
        HOME_DIALOG_HOST.finish()


def _process_filter_dialog(
    options: list[str],
    securement: pd.DataFrame,
    thresholds: SecurementThresholds,
    start_month: int,
    end_month: int,
    content_token: str,
    reqb: pd.DataFrame,
) -> None:
    """공정 필터 팝업을 연다 — 공정 단추 묶음(구역 · 최저 확보율)과 자동 갱신 · 계산 밖 단추 표지,
    그룹 단추 묶음은 여는 회차에만 만든다. 앱 전체 회차마다 만들지 않는다(DB 를 더 열지 않는다).

    그룹 단추 묶음은 공용 라인 그룹 대응(`load_global_process_group` — 공용 프로필이라 직전 앱 전체
    회차의 인자에 싣지 않고 이 회차에 읽는다)을 이번 선택지에 맞댄 것이다. 읽지 못하면 줄이 서지
    않을 뿐이다 — 계산 밖 보기 보조라 팝업을 멈추지 않고, DB 를 못 읽으면 HOME 본문이 먼저 알린다.

    계산 밖 단추 표지는 산출 결과 표 제목 줄 · 「상세 B/N 공정」 제목 줄 표지와 같은 목록 칸
    (`get_unimplemented_basis_processes` — 선언을 접지 않은 내용 토큰 + 계산과 같은 유효 조회기간 —
    앱 전체 회차가 제목 줄 표지로 이미 채운 칸이다)에서 경로가 모두 계산 밖인 공정만 고른다
    (`whole_outside_bases` — 원본 공정 키). `content_token` · `reqb` 는 그 회차 활성 시나리오의
    것이다."""
    try:
        process_group_assignments = load_global_process_group(
            str(DUCKDB_PATH.resolve())
        ).assignments
    except BOOTSTRAP_ERRORS:
        process_group_assignments = ()
    show_process_filter_dialog(
        options,
        build_process_picker_summary(
            securement,
            options,
            start_month=start_month,
            end_month=end_month,
            thresholds=thresholds,
        ),
        securement_threshold_caption(thresholds, start_month=start_month, end_month=end_month),
        start_month,
        end_month,
        # 공식버전 자동 갱신이 이 리비전(과 조상)에서 확보율로 뺀 공정의 표지.
        load_auto_off_marks(str(DUCKDB_PATH.resolve())),
        # 소요기준 BOX · PCB 경로만 있어 계산 밖인 공정의 표지(「확보율 없음」 구역 단추).
        whole_outside_bases(
            get_unimplemented_basis_processes(content_token, start_month, end_month, _reqb=reqb),
            options,
        ),
        group_buttons=process_group_buttons(process_group_assignments, options),
    )


# 화면이 읽는 것은 이번 선택지 안의 포함 공정이다. 보이지 않는 공정은 세션 값에만 남아 리비전을
# 저장할 때 프리셋에 실린다.
included_processes = visible_processes(st.session_state[PROCESS_SELECTION_KEY], process_options)
# 판정 기준은 사이드바 입력이 아니라 HOME 설정 → 판정 기준 의 공용 프로필 한 곳에서 정한다
# (2026-10-06 사용자 결정). 기본값과 월별 예외를 한 값으로 들고 다니며, 판정하는 모든 곳이
# 달마다 그 달의 실효 기준을 쓴다. 거꾸로 된 짝(경고 > 확보)은 저장 단계에서 막는다.
thresholds = threshold_profile.thresholds
# 사이드바 조건 패널의 공정 필터 줄. HOME 에서 늘 선다 — 판정 대상은 HOME 의 결론·Top5·상세
# B/N 이 읽고 리비전을 저장할 때 프리셋에 담긴다. 좁혀 놓은 수가 값 칸에 늘 보여, B/N 결론이 일부
# 공정으로만 계산됐다는 것을 팝업을 열지 않아도 읽는다. 공정을 좁혀도 미저장이 아니다(리비전
# 프리셋이 저장 때 담는다) — 주황을 쓰지 않는다. 다른 화면에서 고른 공용 공정은 이 칸이 읽지
# 않으므로(HOME 은 보내기만) 값 칸 강조도 없다. 팝업은 HOME 팝업 호스트가 연다(아래
# `render_home_dialog_host`). 콜백이 다른 팝업 칸(사이드바의 시나리오·조회기간 팝업)부터 비운다 —
# 한 실행에 팝업은 하나뿐이다.
with page_condition_slot(0).container():
    condition_field(
        PROCESS_FIELD_LABEL,
        process_field_value(
            len(set(included_processes) & set(process_options)), len(process_options)
        ),
        slug="process_filter",
        key=PROCESS_FIELD_KEY,
        icon=PROCESS_FIELD_ICON,
        status=PROCESS_FIELD_HINT,
        disabled=not process_options,
        on_click=open_process_filter,
        args=(list(included_processes),),
    )
# 월 축에 완전한 해의 연간 Total 칸을 끼운다. 표·차트·가로 스크롤 폭이 모두 이 축 하나를
# 본다 — 축을 두 벌로 만들면 칸이 어긋난다.
month_labels, year_total_labels = build_month_axis(
    [int(value) for value in monthly_density["생산계획년월"]]
)
# GAP 은 DB 계산 구간에서만 뜻을 갖는다. 과거 구간은 시나리오와 분리된 공용 프로필
# (`app_meta.global_past_*`)에서 오므로 현재와 비교 시나리오가 같은 값을 받는다 — 그
# 구간의 차이는 언제나 0 이고, 비교 프레임에는 과거가 병합되지 않아 그대로 두면 과거
# 입력 전액이 거짓 증감으로 찍힌다. `calculated_months` 는 과거 병합 **직전**에 잡은
# 집합이라 그 경계가 그대로다.
gap_month_labels = {month_label(month) for month in calculated_months}
# 같은 경계가 면색도 정한다. 과거 구간 열은 한 단계 눌러 지난 이력임을 알린다 — 값은
# 그대로 읽히되 DB 계산 구간과 한눈에 갈린다.
past_month_labels = build_past_month_labels(month_labels, year_total_labels, gap_month_labels)
# 히트맵에 그릴 공정이 없을 때의 안내. 프리셋이 비었으면 고르라고, 프리셋의 공정이 이 화면에
# 없으면 없다고 말한다.
key_process_empty_notice = (
    KEY_PROCESS_ABSENT_NOTICE
    if key_process_profile.processes_of(key_process_preset)
    else KEY_PROCESS_EMPTY_NOTICE
)
# 그림을 바꾸는 화면 조건 전부. 캐시는 묶음(LOB·계획 세부수량·주요공정·상세 B/N)마다 이 가운데
# 제 몫만 골라 키로 쓴다(`home_rendering` 의 의존 표) — 토글 하나에 닿지 않는 묶음은 다시 그리지
# 않는다.
figure_conditions = HomeFigureCacheKey(
    schema_version=HOME_FIGURE_SCHEMA_VERSION,
    process_label_version=process_labels.version,
    reference_version=reference_version,
    content_token=active_scenario["content_token"],
    start_month=effective_start,
    end_month=effective_end,
    display_order_digest=home_simulation_cache_key[-1],
    included_processes=tuple(included_processes),
    threshold_digest=thresholds.digest,
    # 계산 키에 접은 그 판의 지문 — 선언을 저장하면 확보율을 칠하는 세 묶음을 다시 그린다.
    route_exception_digest=route_exceptions.digest,
    include_edp=include_edp,
    plan_detail_customer=plan_detail_customer,
    # 비교는 이 한 값으로 충분하다. 「껐다」와 「켰지만 못 붙였다」는 그림이 똑같으므로
    # 같은 키를 나눠 쓰는 것이 맞다.
    comparison_revision_id=str(applied_comparison_revision_id or ""),
    show_advance=show_advance,
    advance_profile_version=advance_profile.version if show_advance else 0,
    advance_processes=advance_processes,
    show_execution=show_execution,
    execution_profile_version=execution_profile.version if show_execution else 0,
    top5_band_version=top5_band_profile.version,
    top5_min_rate=top5_band_profile.min_rate,
    top5_max_rate=top5_band_profile.max_rate,
    past_profile_version=past_profile.version,
    key_processes=tuple(applied_key_processes),
    key_process_profile_version=key_process_profile.version,
    product_share_basis=product_share_basis,
    # 선행 입고 실적 글자는 Figure 에 구워진다. 토글이 꺼져 있으면 프로필이 바뀌어도 그림이 같으므로
    # version 을 0 으로 접어 같은 칸을 나눠 쓴다(선행 B/O 와 같은 규칙).
    show_advance_shipment=show_advance_shipment,
    advance_shipment_profile_version=(
        advance_shipment_profile.version if show_advance_shipment else 0
    ),
    key_process_empty_notice=key_process_empty_notice,
    month_labels=tuple(month_labels),
    year_total_labels=tuple(year_total_labels),
    past_month_labels=tuple(sorted(past_month_labels)),
    gap_month_labels=tuple(sorted(gap_month_labels)),
)
# 화면이 그리는 프레임 — 그림 묶음(빗나간 묶음만)과 HOME 요약 엑셀(「요약 엑셀 만들기」 를 누른
# 회차만)이 **같은 함수**로 같은 프레임을 받는다. 이 회차에 한 번 지은 것은 다시 짓지 않는다(그림이
# 빗나가 지은 프레임을 엑셀이 그대로 쓴다). 그림이 모두 맞고 누르지 않은 회차는 아무것도 짓지
# 않는다.
home_frames: dict[str, object] = {}


def _home_frame(name: str, build: Callable[[], _Remembered]) -> _Remembered:
    if name not in home_frames:
        home_frames[name] = build()
    return cast(_Remembered, home_frames[name])


def bottleneck_ranking() -> pd.DataFrame:
    """B/N 단일 순위 — LOB(Top 1 · Top 5)와 상세 B/N 이 함께 읽는다."""
    return _home_frame(
        "ranking",
        lambda: build_monthly_bottleneck_ranking(
            securement_rate, included_processes=included_processes
        ),
    )


def lob_tables() -> LobTables:
    """`Capa LOB 현황` 프레임(B/N · Top 5 · LOB 요약 · 선행 전 요약 · 도넛 칸 · 선행 입고 글)."""

    def build() -> LobTables:
        ranking = bottleneck_ranking()
        monthly_bottlenecks = build_monthly_bottlenecks_from_ranking(ranking)
        baseline_lob_summary: pd.DataFrame | None = None
        if advance_ratio is not None:
            # 선행 전 B/N 은 선행 전 확보율로 따로 매긴다 — 선행을 끈 HOME 의 B/N 그대로다(공정이
            # 바뀐 달도 막대 증감이 끈 때와 켠 때의 차이다).
            baseline_lob_summary = build_production_lob_summary(
                baseline_density,
                baseline_wafer,
                build_monthly_bottlenecks_from_ranking(
                    build_monthly_bottleneck_ranking(
                        baseline_securement, included_processes=included_processes
                    )
                ),
            )
        return LobTables(
            lob_summary=build_production_lob_summary(
                monthly_density, monthly_wafer, monthly_bottlenecks
            ),
            bottleneck_capacity=build_bottleneck_capacity(monthly_density, monthly_bottlenecks),
            monthly_top5=build_monthly_bottleneck_top5_from_ranking(
                ranking, monthly_density, monthly_wafer=monthly_wafer
            ),
            year_totals=build_year_totals(monthly_density, monthly_wafer, year_total_labels),
            # 색 칸은 화면에 보이는 기간의 EDP 포함 계산 구간 제품이 먼저, 과거 구간에만 있는 제품이
            # 그 뒤에서 받는다. 모든 도넛·단위·EDP·Past Data 토글이 같은 배정을 쓴다 — 같은 제품은
            # 어디서나 같은 색이다.
            # 색 칸 배정은 (HOME 계산 키 · EDP · 과거 구간 판)이 정한다 — 과거 조각이 빠지는 계산
            # 달(`calculated_months`)이 EDP 를 뺀 계획에서 나온다. 세션 메모에서 꺼낸다(단위 · 선행
            # 토글을 오가거나 엑셀 통만 다시 짓는 회차가 다시 세지 않는다).
            product_share_cells=build_product_share_cells(
                product_volume,
                product_share_basis,
                _remembered(
                    "product_slots",
                    (home_simulation_cache_key, include_edp, past_profile.version),
                    partial(
                        assign_product_slots,
                        product_volume_with_edp,
                        reference_tables["RQ_DISPLAY_ORDER"],
                        past_volume=past_products,
                    ),
                ),
                month_labels=month_labels,
                year_total_labels=year_total_labels,
            ),
            product_share_basis=product_share_basis,
            baseline_lob_summary=baseline_lob_summary,
            comparison_density=comparison_density,
            comparison_wafer=comparison_wafer,
            # 월 축 칸마다의 선행 입고 실적. 연간 Total 칸은 비고, Past Data 달은 축에 있으면
            # 적는다.
            advance_shipment_notes=(
                advance_shipment_notes(advance_shipment_profile.rows, month_labels)
                if show_advance_shipment
                else None
            ),
        )

    return _home_frame("lob", build)


def plan_detail_tables() -> PlanDetailTables:
    """`계획 세부수량` 프레임 — 비교와 행을 맞춘 세부수량(연간 Total 열 포함) · 비교 · 덤벨 줄."""

    def build() -> PlanDetailTables:
        displayed_detail = production_detail
        aligned_comparison_detail: pd.DataFrame | None = None
        comparison_rows: pd.DataFrame | None = None
        if comparison_detail is not None:
            # 비교 시나리오에만 있는 분류 조합도 행으로 남긴다. 빠진 제품을 화면에서 보이게
            # 하는 것이 비교의 목적이다.
            displayed_detail, aligned_comparison_detail = align_detail_with_comparison(
                production_detail,
                comparison_detail,
                plan_detail_dimensions,
                reference_tables["RQ_DISPLAY_ORDER"],
            )
            # 표의 칸마다 붙는 증감은 「이 달 이 분류가 얼마나 달랐나」를 답하지만 「무엇이 가장
            # 크게 달라졌나」는 답하지 못한다. 순서를 만드는 것이 덤벨의 몫이다. 표의 GAP 과 같은
            # 달만 견준다 — 과거 구간은 현재 쪽에만 병합돼 있다.
            comparison_rows = plan_comparison_rows(
                production_detail,
                comparison_detail,
                dimensions=plan_detail_dimensions,
                months=gap_month_labels,
            )
        return PlanDetailTables(
            detail=add_detail_year_totals(
                displayed_detail, plan_detail_dimensions, year_total_labels
            ),
            dimensions=tuple(plan_detail_dimensions),
            comparison_detail=aligned_comparison_detail,
            comparison_rows=comparison_rows,
        )

    # 비교와 맞춘 표 · 덤벨 줄은 (HOME 계산 키 · EDP · 거래선 칸 · 과거 구간 판 · 붙은 비교
    # 리비전)이 정한다 — 세션 메모에서 꺼낸다(꺼낸 표는 고치지 않는다).
    return _home_frame(
        "plan_detail",
        lambda: _remembered(
            "plan_detail_tables",
            (
                home_simulation_cache_key,
                include_edp,
                plan_detail_customer,
                past_profile.version,
                applied_comparison_revision_id,
            ),
            build,
        ),
    )


def bottleneck_details() -> pd.DataFrame:
    """`상세 B/N 공정` 프레임 — 순위 상한까지의 B/N 상세(그 달 Wafer Capa 포함)."""
    return _home_frame(
        "bottleneck_details",
        lambda: build_monthly_bottleneck_details_from_ranking(
            bottleneck_ranking(), monthly_wafer, rank_limit=BOTTLENECK_DETAIL_RANK_LIMIT
        ),
    )


# **「HOME 설정」 팝업이 열린 회차에는 팝업을 열기 전에 그린 그림을 그대로 쓴다.** 팝업 안 저장은 앱
# 범위 `st.rerun()` 이라(팝업은 열어 둔다 — `home_settings`) 그 회차에 공용 프로필 version 이 바뀌어
# 묶음 키가 빗나가는데, 그 회차의 Main 은 모달 뒤라 새로 만든 그림이 보이지 않는다(전에는 HOME 의
# `Preference`·`Past Data` 탭에서 저장한 회차가 숨은 Main 의 그림을 건너뛰었다). 그래서 마지막으로
# 그린 조건(`HOME_DRAWN_CONDITIONS_KEY`)의 네 묶음을 꺼내 그대로 그리고, 팝업을 닫는
# 회차(`on_dismiss` — 앱 전체)에 **현재 조건**(`figure_conditions`)으로 꺼내거나 만든다 — 저장을 N번
# 하고 닫아도 한 번만 만든다. 꺼낼 묶음이 하나라도 없으면(밀려난 칸) 평소처럼 지금 조건으로 만든다.
# 월 축·과거 칸도 그 그림의 조건에서 읽어야 그림과 축이 맞는다.
drawn_conditions = st.session_state.get(HOME_DRAWN_CONDITIONS_KEY)
kept_figures = (
    take_home_figure_set(drawn_conditions)
    if home_settings_open()
    and isinstance(drawn_conditions, HomeFigureCacheKey)
    and drawn_conditions != figure_conditions
    else None
)
view_conditions = figure_conditions
cached_figures: HomeFigureSet | None = None
plan_detail_figures: PlanDetailFigures | None = None
rebuilt_figures: list[str] = []
if kept_figures is not None:
    assert isinstance(drawn_conditions, HomeFigureCacheKey)
    view_conditions = drawn_conditions
    cached_figures, plan_detail_figures = kept_figures
    home_trace.mark("Figure 유지(설정 팝업)")
    # 진행 막대는 어느 경로든 같은 횟수만 넘긴다 — 순위 집계·차트 두 단계를 그대로 지나 끝이 100%
    # 로 맞는다(입장 화면이 `HOME_LOADING_STAGES` 퍼센트를 읽는다).
    loading.advance()
    loading.advance()
else:
    # 묶음마다 따로 꺼낸다. 아래 계산은 **그것을 읽는 묶음을 새로 만들 때만** 돈다 — 적중한
    # 묶음을 위해 순위 집계·도넛 칸·비교 정렬을 다시 돌리지 않는다.
    lob_figures = take_home_figures(LOB_FIGURES, figure_conditions)
    plan_detail_figures = take_home_figures(PLAN_DETAIL_FIGURES, figure_conditions)
    key_process_figures = take_home_figures(KEY_PROCESS_FIGURES, figure_conditions)
    bottleneck_figures = take_home_figures(BOTTLENECK_FIGURES, figure_conditions)
    home_trace.mark("Figure 캐시 조회")
    # B/N 단일 순위는 LOB(Top 1·Top 5)와 상세 B/N 이 함께 읽는다. 둘 다 맞았으면 집계하지 않는다.
    if lob_figures is None or bottleneck_figures is None:
        bottleneck_ranking()
        home_trace.mark("B/N 단일 순위")
    # 진행 막대는 어느 묶음이 맞든 같은 횟수만 넘긴다 — 경로마다 단계 수가 같아야 끝이 100% 로
    # 맞는다.
    loading.advance()
    if lob_figures is None:
        lob = lob_tables()
        label_figure, month_figure = build_lob_summary_figures(
            monthly_density=monthly_density,
            monthly_top5=lob.monthly_top5,
            bottleneck_capacity=lob.bottleneck_capacity,
            lob_summary=lob.lob_summary,
            month_labels=month_labels,
            thresholds=thresholds,
            process_labels=process_labels,
            baseline_lob_summary=lob.baseline_lob_summary,
            comparison_density=lob.comparison_density,
            comparison_wafer=lob.comparison_wafer,
            year_totals=lob.year_totals,
            top5_rate_band=top5_band_profile.band,
            past_month_labels=past_month_labels,
            product_share_cells=lob.product_share_cells,
            product_share_basis=lob.product_share_basis,
            advance_shipment_notes=lob.advance_shipment_notes,
        )
        lob_figures = LobFigures(labels=label_figure, months=month_figure)
        store_home_figures(LOB_FIGURES, figure_conditions, lob_figures)
        rebuilt_figures.append(LOB_FIGURES.title)
    if plan_detail_figures is None:
        detail_tables = plan_detail_tables()
        detail_label_figure, detail_month_figure = build_plan_detail_figures(
            production_detail=detail_tables.detail,
            month_labels=month_labels,
            detail_dimensions=plan_detail_dimensions,
            comparison_detail=detail_tables.comparison_detail,
            year_total_labels=year_total_labels,
            gap_month_labels=gap_month_labels,
            past_month_labels=past_month_labels,
        )
        plan_detail_figures = PlanDetailFigures(
            labels=detail_label_figure,
            months=detail_month_figure,
            # 접힌 상자 안이라도 회차마다 만들지 않도록 덤벨을 이 묶음과 함께 캐시한다. Main 이 숨은
            # 회차에는 이 묶음과 함께 건너뛰고, Main 을 여는 회차에 세부수량 그림과 함께 만든다.
            comparison_dumbbell=(
                plan_comparison_figure(detail_tables.comparison_rows)
                if detail_tables.comparison_rows is not None
                else None
            ),
        )
        store_home_figures(PLAN_DETAIL_FIGURES, figure_conditions, plan_detail_figures)
        rebuilt_figures.append(PLAN_DETAIL_FIGURES.title)
    if key_process_figures is None:
        key_process_label_figure, key_process_month_figure = build_key_process_heatmap_figures(
            securement_rate=securement_rate,
            key_processes=applied_key_processes,
            month_labels=month_labels,
            thresholds=thresholds,
            process_labels=process_labels,
            year_total_labels=year_total_labels,
            past_month_labels=past_month_labels,
            empty_notice=key_process_empty_notice,
        )
        key_process_figures = KeyProcessFigures(
            labels=key_process_label_figure, months=key_process_month_figure
        )
        store_home_figures(KEY_PROCESS_FIGURES, figure_conditions, key_process_figures)
        rebuilt_figures.append(KEY_PROCESS_FIGURES.title)
    if bottleneck_figures is None:
        bottleneck_label_figure, bottleneck_month_figure = build_bottleneck_detail_figures(
            monthly_bottleneck_details=bottleneck_details(),
            month_labels=month_labels,
            thresholds=thresholds,
            process_labels=process_labels,
            year_total_labels=year_total_labels,
            past_month_labels=past_month_labels,
        )
        bottleneck_figures = BottleneckFigures(
            labels=bottleneck_label_figure, months=bottleneck_month_figure
        )
        store_home_figures(BOTTLENECK_FIGURES, figure_conditions, bottleneck_figures)
        rebuilt_figures.append(BOTTLENECK_FIGURES.title)
    if rebuilt_figures:
        home_trace.mark("Figure 생성")
    loading.advance()
    # 순서가 곧 화면 순서다. 주요공정 히트맵은 계획 세부수량과 상세 B/N 사이 구획이다.
    cached_figures = HomeFigureSet(
        lob_labels=lob_figures.labels,
        lob_months=lob_figures.months,
        plan_detail_labels=plan_detail_figures.labels,
        plan_detail_months=plan_detail_figures.months,
        key_process_labels=key_process_figures.labels,
        key_process_months=key_process_figures.months,
        bottleneck_labels=bottleneck_figures.labels,
        bottleneck_months=bottleneck_figures.months,
    )
    # 다음 회차가 팝업이 열린 채 오면 이 조건의 그림을 그대로 쓴다(위 「팝업이 열린 회차」).
    st.session_state[HOME_DRAWN_CONDITIONS_KEY] = figure_conditions

# 보는 조건은 사이드바다(2026-09-29 사용자 결정). HOME 은 탭 없이 한 화면이라 늘 선다(2026-11-02 —
# 전에는 Main 탭에서만 섰다). 주요공정 히트맵은 조건 패널의 둘째 칸이고, 패널 바로 밑에 공용 설정을
# 여는 「HOME 설정」 상자가 따로 서고, 그 밑이 LOB 표시 조건 카드(맨 위가 주요 Case 칩 — 칩 줄은
# 회차마다 DB 를 보지 않는다, `home_main_case_chips` — 그 밑이 「라인 그룹」 줄)다. 상자를 카드
# **위**에 두는 까닭: 카드는 칩 때문에 처음 펼친 채 서서(약 370px) 그 밑이면 1280×800 ·
# 1500×950 에서 상자가 사이드바 첫 화면 밖으로 밀린다 — 팝업에 닿는 길이 이 상자 하나뿐이다. 계산이
# 멈춘 회차의 상자·카드는 위 `except` 가 같은 차례로 그린다.
with page_condition_slot(1).container():
    key_process_dialog = render_key_process_field(
        key_process_profile,
        process_options=process_options,
        database_path=str(DUCKDB_PATH.resolve()),
    )
# 붙여넣기로 읽고 아직 저장하지 않은 과거 구간이 남으면 상자 왼쪽에 주황 띠, 팝업 안 `Past Data` 탭
# 이름 옆에 점을 찍는다 — 다른 화면의 미적용 점과 같은 규칙이다(2026-10-01 브라우저 점검: 대기가
# 남아도 점이 없었다). 찍을 것이 없어도 매 회차 부른다 — 저장한 다음 회차에 앞 회차의 점을 덮는다.
render_home_settings_box(pending=past_data_has_pending())
render_home_view_card(
    comparison_ready=comparison_ready,
    chips=partial(render_main_case_chips, str(DUCKDB_PATH.resolve())),
    # 칩 밑 「라인 그룹」 — 팝업 그룹 단추와 같은 재료(공용 대응 · 이번 선택지)라 계산을 다시 부르지
    # 않는다. 칠함은 지금 그린 판정 대상(`included_processes`)으로 가른다.
    line_class=partial(
        render_line_class,
        process_group_buttons(process_group_rows, process_options),
        options=process_options,
        applied=included_processes,
        on_apply=apply_process_selection,
    ),
)
view_month_labels = list(view_conditions.month_labels)
# 가로 스크롤의 시작 위치는 과거 칸 경계를 본다. 앞머리의 과거 칸을 지나야 DB 계산 구간의 첫 달이
# 화면 왼쪽에 선다. 그린 그림의 조건(월 축·과거 칸)에서 낸다.
leading_past_months = leading_past_column_count(
    view_month_labels, set(view_conditions.past_month_labels)
)
# Capa 요약은 대시보드 상자 **밖**, 화면 맨 위다. 상자 안에 두면 스크롤되는 월 영역과 폭을
# 나눠 가져 문구가 월 칸 너비에 갇힌다.
render_summary_notice(summary_profile.note)
# 가정을 결론보다 **먼저** 말한다. 측정률을 1.0 으로 메운 경로가 있으면 확보율이
# 실제와 다르게 나오므로(측정률이 1 보다 작으면 낮게), 아래 결론을 읽기 전에 알아야 한다.
# 자리에는 그리지 않는다 — 가정이 바뀔 때만 알림창에 뜨고 Alarm 에 남는다(`HM-02`, 산출 결과 대당
# Capa 와 같은 코드 · 같은 범위).
render_capacity_assumption_notice(
    assumed_capacity_defaults, scope=simulation_scope(active_scenario)
)
# 프리셋이 있으면 접두를 「주요공정」으로 줄인다 — 구분 칸(260px)은 한 줄 말줄임이라 긴 접두가
# 프리셋 이름 자리를 먹었다(2026-10-02 사용자 결정). HOME 요약 엑셀 주요공정 시트 제목도 같다.
key_process_title = f"주요공정 - {key_process_preset}" if key_process_preset else "주요공정 확보율"


def _summary_heading(case: MainCaseMark | None) -> tuple[tuple[str, str], ...]:
    """HOME 요약 엑셀 시트 맨 위 조건 줄 — 머리 띠 시나리오 · 조회기간, 칠한 주요 Case 칩 글(있을
    때만 — 보는 리비전의 정체 표지), 공정 필터 칸 값, 주요공정 프리셋, 켠 표시 조건(카드 토글 글 —
    GAP 은 실제로 붙었을 때만), 제품별 비중 단위, 판정 기준."""
    toggles = {
        ADVANCE_TOGGLE_KEY: show_advance,
        ADVANCE_SHIPMENT_TOGGLE_KEY: show_advance_shipment,
        EXECUTION_TOGGLE_KEY: show_execution,
        COMPARISON_TOGGLE_KEY: bool(applied_comparison_revision_id),
        PLAN_DETAIL_CUSTOMER_KEY: plan_detail_customer,
        EDP_TOGGLE_KEY: include_edp,
        PAST_DATA_TOGGLE_KEY: include_past,
    }
    shown = [label for key, label in HOME_TOGGLE_LABELS.items() if toggles[key]]
    return (
        *scenario_period_rows(
            selected=(selected_start, selected_end), applied=(effective_start, effective_end)
        ),
        *((("주요 Case", case.painted),) if case is not None and case.painted else ()),
        (
            PROCESS_FIELD_LABEL,
            process_field_value(
                len(set(included_processes) & set(process_options)), len(process_options)
            ),
        ),
        ("주요공정 프리셋", key_process_preset or "없음"),
        ("표시 조건", " · ".join(shown) if shown else "없음"),
        ("제품별 비중 단위", product_share_basis),
        (
            "판정 기준",
            securement_threshold_caption(
                thresholds, start_month=effective_start, end_month=effective_end
            ),
        ),
    )


def _summary_cautions(case: MainCaseMark | None) -> tuple[tuple[str, str], ...]:
    """HOME 요약 엑셀 조건 줄 아래 주의 줄 — 화면 밖(알림창 · Alarm · 사이드바)에서만 말하는 것
    가운데 해당하는 것만: 측정률 1.0 가정(`HM-02`), 선행 B/O 를 못 붙인 달(`HM-04`), 계산 밖
    공정(「상세 B/N 공정」 줄 표지), 주요 Case 「슬롯 밖」."""
    cautions: list[tuple[str, str]] = []
    if assumption_message(assumed_capacity_defaults.counts, assumed_capacity_defaults.months):
        cautions.append(("측정률 가정", assumption_short(assumed_capacity_defaults.counts)))
    if unapplied_advance_months:
        cautions.append(("선행 B/O", unapplied_advance_text(unapplied_advance_months)))
    if bottleneck_mark is not None:
        names = " · ".join(process_labels.label(name) for name in outside_order)
        cautions.append(("계산 밖", f"{bottleneck_mark.caption} — {names}"))
    if case is not None and case.outside:
        cautions.append(("주요 Case", OUTSIDE_SLOTS_TEXT))
    return tuple(cautions)


def _comparison_revision_name(scenario_id: str, revision_id: str) -> str:
    """조건 줄 「비교 리비전」 값 — 「시나리오 이름 · r3 · 리비전명」. 목록에 없으면 `LookupError`,
    DB 를 못 읽으면 그 오류(`BOOTSTRAP_ERRORS`)를 올린다 — 부르는 쪽이 기억하지 않고 리비전 id 로
    적는다."""
    repository = get_scenario_repository(str(DUCKDB_PATH.resolve()))
    scenario = next(
        (item for item in repository.list_scenarios() if item.scenario_id == scenario_id), None
    )
    revision = next(
        (
            item
            for item in repository.list_revisions(scenario_id)
            if item.revision_id == revision_id
        ),
        None,
    )
    if scenario is None or revision is None:
        raise LookupError(revision_id)
    return f"{scenario.scenario_name} · {revision_label(revision)}"


def _home_summary_bytes(
    heading: tuple[tuple[str, str], ...], cautions: tuple[tuple[str, str], ...]
) -> bytes:
    """HOME 요약 엑셀 통 — 그림 묶음과 같은 프레임 함수로 표를 받는다(이 회차에 이미 지은 것은
    그대로). 「비교 리비전」 이름과 「만든 시각」 은 지을 때 읽는다 — 통은 「요약 엑셀 만들기」 를
    누른 회차에 지으므로 시각은 누른 때다(조건을 바꾸지 않고 나중에 받아도 그 시각)."""
    rows = list(heading)
    if applied_comparison_revision_id:
        # 이름은 비교 짝마다 세션 메모에 한 번 읽는다(DB 목록 둘 — 통을 지을 때마다 읽지 않는다).
        # 못 읽으면 기억하지 않고 리비전 id 로 적는다(다음에 지을 때 다시 읽는다).
        pair = (str(comparison_scenario_id), applied_comparison_revision_id)
        try:
            name = _remembered("comparison_label", pair, partial(_comparison_revision_name, *pair))
        except (LookupError, *BOOTSTRAP_ERRORS):
            name = applied_comparison_revision_id
        rows.append(("비교 리비전", name))
    rows.append(("만든 시각", f"{kst_clock(time.time(), '%Y-%m-%d %H:%M')} KST"))
    return home_summary_workbook(
        HomeSummaryRequest(
            heading=tuple(rows),
            cautions=cautions,
            summary_note=summary_profile.note,
            month_labels=tuple(month_labels),
            year_total_labels=tuple(year_total_labels),
            past_month_labels=frozenset(past_month_labels),
            gap_month_labels=frozenset(gap_month_labels),
            thresholds=thresholds,
            process_labels=process_labels,
            lob=lob_tables(),
            plan_detail=plan_detail_tables(),
            securement_rate=securement_rate,
            key_processes=tuple(applied_key_processes),
            key_process_title=key_process_title,
            key_process_empty_notice=key_process_empty_notice,
            bottleneck_details=bottleneck_details(),
            comparison=bool(applied_comparison_revision_id),
        )
    )


# HOME 요약 엑셀 — 「Capa LOB 현황」 제목 줄 오른쪽 끝 단추 하나(CSV 짝 없음), 누를 때 두
# 걸음이다(규칙 09 예외 — 그림 캐시가 맞은 회차에도 표를 다시 세고 통을 짓는 몫이 문턱 300ms
# 언저리라 평소 HOME 회차를 무겁게 하지 않는다). 평소 회차는 조건 키(그림 조건 · Capa 요약 글 ·
# 조건 · 주의 줄 · 시트 꼴 판)로 기억한 통을 찾기만 하고 — 없으면 첫 걸음 「요약 엑셀 만들기」 —
# 그 단추를 누른 회차에 바로 지어(콜러블 없음 — 실패가 그 회차에 드러난다) 같은 칸에 「요약
# 엑셀」 을 세운다. 조건이 바뀌면 키가 빗나가 다시 첫 걸음이다. 「HOME 설정」 팝업이 열린 회차에는
# 짓지 않는다 — 본문이 모달 뒤라 단추를 누를 수 없고, 그 회차는 그림만 꺼낸다. 그 회차에도 그린
# 조건(`view_conditions`)으로 기억한 통이 있으면 그것을 넘겨 단추 자리를 지킨다 — 팝업 안 저장이
# 앱 전체 회차를 돌려도 제목 줄이 모달 뒤에서 흔들리지 않는다.
summary_bytes: bytes | None
summary_span = (effective_start, effective_end)
if home_settings_open():
    summary_bytes = latest_remembered_bytes(
        HOME_SUMMARY_SHEET_MEMO_KEY,
        lambda key: key[:2] == (HOME_SUMMARY_SCHEMA_VERSION, view_conditions),
    )
    summary_span = (view_conditions.start_month, view_conditions.end_month)
else:
    case_mark = main_case_mark(str(DUCKDB_PATH.resolve()))
    summary_heading = _summary_heading(case_mark)
    summary_cautions = _summary_cautions(case_mark)
    summary_key = (
        HOME_SUMMARY_SCHEMA_VERSION,
        figure_conditions,
        summary_profile.note,
        summary_heading,
        summary_cautions,
    )
    if HOME_SUMMARY_MAKE.get():
        summary_bytes = remembered_bytes(
            HOME_SUMMARY_SHEET_MEMO_KEY,
            summary_key,
            partial(_home_summary_bytes, summary_heading, summary_cautions),
        )
        home_trace.mark("요약 엑셀")
    else:
        summary_bytes = latest_remembered_bytes(
            HOME_SUMMARY_SHEET_MEMO_KEY, lambda key: key == summary_key
        )
home_summary_sheet: SheetFile | SheetMake = (
    SheetMake(key=HOME_SUMMARY_MAKE_KEY, label=HOME_SUMMARY_MAKE_LABEL)
    if summary_bytes is None
    else SheetFile(
        data=summary_bytes,
        file_name=edited_file_name(home_summary_file_name(*summary_span)),
        key=HOME_SUMMARY_XLSX_KEY,
        label=HOME_SUMMARY_DOWNLOAD_LABEL,
    )
)
# 소요대수에 들지 않은 수요와 결론 두 줄(최저 확보율 공정·기준 미달 수)은 HOME 에 두지 않는다 —
# 경고가 HOME 에 줄줄이 달려 읽히지 않았다(2026-10-19 사용자 요청). 계산에서 빠진 행은 시나리오
# 관리 › 목록 관리 「점검」 칸이 리비전 전체 기간으로 센다(2026-11-11 입력 점검 보드 q7).
# 제목 줄과 여덟 Figure 는 한 상자 안이다. 제목 줄(제목·범례)은 fragment 인
# `render_home_figures` 밖에서 그리므로 상자만 여기서 연다.
with home_dashboard_panel():
    # 범례는 이 제목 줄 **안** 오른쪽 끝이다. 제목과 Figure 사이에 독립 블록으로
    # 두면 월 영역 위에 얹힌 가로 스크롤바와 겹친다.
    render_lob_title_row(
        unapplied_months=unapplied_advance_months,
        scope=simulation_scope(active_scenario, (effective_start, effective_end)),
        sheet=home_summary_sheet,
    )
    render_home_figures(
        cached_figures,
        view_month_labels,
        leading_past_month_count=leading_past_months,
        key_process_title=key_process_title,
        bottleneck_mark=bottleneck_mark,
    )
if view_conditions.comparison_revision_id:
    # 덤벨은 계획 세부수량 묶음과 함께 만들어 두었다(비교가 붙은 키에서만). 여기서는 그리기만
    # 한다 — None 이면 두 계획의 차이가 없다는 안내가 선다. 그린 그림의 조건이 정한다(팝업이 열린
    # 회차에는 팝업을 열기 전 그림이다).
    with st.expander("시나리오 비교 · 차이 큰 분류", expanded=False):
        if plan_detail_figures is not None:
            render_plan_comparison_dumbbell(
                plan_detail_figures.comparison_dumbbell,
                key="home_plan_comparison_dumbbell",
            )


def _render_preference_tabs(tabs: Mapping[str, OpenTab]) -> None:
    """「HOME 설정」 팝업의 Preference 네 탭 본문(`tabs` — 라벨 → 탭, 주요 Case 상자가 제 탭을
    본다).

    선행 B/O·선행 입고 실적은 실제 달에만 넣는다. 화면 축에 끼운 연간 Total 칸은 입력할 자리가
    아니다. 달은 `Capa LOB 현황` 월 축 그대로라 Past Data 를 켰으면 과거 구간 달도 든다.

    호스트만 도는 여는 회차에도 불린다 — HOME 계산 결과(달 · 공정 목록 · 확보율 보정 대조 표)는
    앱 전체 회차가 남긴 것(`home_settings_inputs`)을 읽고, 공용 저장값은 여기서 다시 읽는다(그 사이
    다른 세션이 저장한 값을 놓치지 않게 — 캐시라 값싸다).
    """
    inputs = home_settings_inputs()
    if inputs is None:
        return
    database_path = str(DUCKDB_PATH.resolve())
    try:
        dialog_threshold = load_global_securement_threshold(database_path)
        dialog_advance = load_global_advance_load(database_path)
        dialog_shipment = load_global_advance_shipment(database_path)
        dialog_execution = load_global_execution_capacity(database_path)
        dialog_top5 = load_global_top5_band(database_path)
        dialog_summary = load_global_summary_note(database_path)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            bootstrap_error_message(exc), code="HM-01", text="HOME 설정을 읽지 못했습니다"
        )
        return
    render_home_preference(
        tabs=tabs,
        months=list(inputs.months),
        month_labels=[month_label(value) for value in inputs.months],
        threshold_profile=dialog_threshold,
        advance_profile=dialog_advance,
        advance_shipment_profile=dialog_shipment,
        execution_profile=dialog_execution,
        top5_band_profile=dialog_top5,
        summary_profile=dialog_summary,
        # 확보율 보정은 **원본 공정명** 기준이다. 표시명은 고르는 화면에서만 보인다.
        process_options=list(inputs.process_options),
        process_labels=get_process_labels(),
        unmatched_execution=inputs.unmatched,
        clamped_execution=inputs.clamped,
        database_path=database_path,
    )


def _render_past_data_tab() -> None:
    """「HOME 설정」 팝업의 `Past Data` 탭 본문 — **저장된** 프로필을 다시 읽어 넘긴다. 표시용으로
    비운 것(과거 구간을 끈 화면)을 주면 화면이 「저장 0행」으로 보이고, 저장이 그 빈 값을 DB 에
    되쓴다."""
    database_path = str(DUCKDB_PATH.resolve())
    try:
        stored = load_global_past_data(database_path)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            bootstrap_error_message(exc), code="HM-01", text="과거 구간을 읽지 못했습니다"
        )
        return
    render_past_data_management(database_path, stored)


# 「HOME 설정」 팝업이 읽는 계산 결과 — 호스트만 도는 여는 회차는 이 값을 읽는다(`home_settings`).
remember_settings_inputs(
    HomeSettingsInputs(
        months=tuple(int(value) for value in baseline_density["생산계획년월"]),
        process_options=tuple(process_options),
        unmatched=unmatched_execution,
        clamped=clamped_execution,
    )
)
# 팝업 호스트는 본문 끝 한 자리다 — 열림 값이 고른 팝업 하나(「HOME 설정」 · 공정 필터 · 주요공정
# 히트맵), 아니면 닫힌 팝업의 알림 표지(이벤트 칸 자리 수를 회차마다 같게). 매 앱 전체 회차 빠짐없이
# 세운다 — 세우지 않은 회차 뒤의 여는 콜백은 호스트를 찾지 못해 앱 전체로 물러난다.
home_dialogs: dict[str, DialogBody] = {}
if process_options:
    home_dialogs[HOME_PROCESS_FILTER_DIALOG] = partial(
        _process_filter_dialog,
        list(process_options),
        securement_rate,
        thresholds,
        effective_start,
        effective_end,
        str(active_scenario["content_token"]),
        active_scenario["tables"]["RQ_REQB"],
    )
if key_process_dialog is not None:
    home_dialogs[HOME_KEY_PROCESS_DIALOG] = key_process_dialog
render_home_dialog_host(
    preference=_render_preference_tabs,
    past_data=_render_past_data_tab,
    dialogs=home_dialogs,
    widget_keys={HOME_KEY_PROCESS_DIALOG: (KEY_PROCESS_PICK_KEY,)},
    closed_notices=(MAIN_CASE_NOTICE_KEY,),
)
home_trace.mark("Plotly 전달")
loading.close()
render_home_performance(
    home_trace,
    rebuilt=rebuilt_figures,
    enabled=show_home_performance,
    skipped=kept_figures is not None,
)

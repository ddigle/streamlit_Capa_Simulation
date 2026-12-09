# Purpose: 새 서버가 소요대수 제외 목록과 그 상태 알림을 세션 칸 없이 짓는다(지금 앱 짓기의 쌍둥이).

"""소요대수 제외 목록 — 경로 쪽 셋(`ST-15` · `ST-21` · `ST-22`)과 계획 쪽 둘.

지금 앱 함수(`components/required_exclusion_notice` 의 `alert_required_exclusions` ·
`plan_exclusion_lists`)는 목록 파일 이름의 고침 꼬리를 세션 칸으로 정한다(`edit_file_tail.
edited_file_name` → `has_unsaved_scenario_changes`). 새 서버에서 그 칸은 모든 요청 · 사람이 함께
쓰는 프로세스 하나의 모의 칸이라 읽지 않는다(D5) — 꼬리는 부르는 쪽이 계산 대상의 내용 토큰으로
정해 `unsaved` 로 넘긴다. 지금 앱 파일은 고치지 않으므로(보드 6 — 지금 앱 src 0 줄) 같은 짓기를
여기 따로 두고, 알림 표 기억(`memo` — 세션 칸)은 받지 않는다. 글 · 상수 · 표 짓기 부품은 지금 모듈의
것을 그대로 읽는다. `tests/test_web_exclusion_lists.py` 가 두 쪽이 같은 목록 · 같은 알림을 내는지
묶는다 — 지금 모듈의 목록 · 알림 글을 고치면 여기도 같이 고친다.

목록 열쇠(`ExclusionList.key`)는 싣지 않는다(`NO_WIDGET`). 지금 함수의 열쇠(`download_…_csv`)는
큰 목록 본문 펼침 · 내려받기 단추(`render_oversized_lists`)의 Streamlit 위젯 key 인데, 새 서버는
위젯을 세우지 않고 목록을 차례 번호로 내려받는다(`calculation_result_view.list_file`) — 같은 위젯
키를 두 모듈이 적지 않는다(AGENTS 14-5).

이 모듈은 Streamlit 을 들이는 지금 모듈을 읽으므로 부르는 쪽이 함수 안에서 늦게 들인다(기동 ·
껍데기 경로 밖).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

import pandas as pd

from capa_simulation import alerts
from capa_simulation.components.edit_file_tail import with_unsaved_tail
from capa_simulation.components.exclusion_table import exclusion_export
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.components.required_exclusion_notice import (
    _LOAD_EXCLUSION_DIMENSIONS,
    _UNROUTED_DIMENSIONS,
    LOAD_EXCLUSION_HELP,
    LOAD_EXCLUSION_REASON_COLUMN,
    LOAD_EXCLUSION_TITLE,
    PKG_UNCOUNTED_TITLE,
    REQUIRED_EXCLUSION_TITLE,
    ROUTE_BASIS_MISSING_TITLE,
    UNROUTED_HELP,
    UNROUTED_TITLE,
    ExclusionList,
)
from capa_simulation.components.state_alerts import (
    ALARM_ROW_PLACE,
    AlertScope,
    alarm_table_place,
    alert_table,
)
from capa_simulation.services.display_order import DisplayOrderInput
from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_REQUIRED
from capa_simulation.services.required_equipment import (
    PKG_UNCOUNTED_REASON,
    RESULT_DIMENSIONS,
    UNROUTED_REASON_COLUMN,
    counted_unrouted_loads,
)
from capa_simulation.services.route_load_exceptions import ROUTE_LOAD_BASIS_MISSING_REASON

# 쌍둥이 목록의 열쇠 칸 — 새 서버는 목록마다 위젯을 세우지 않는다(위 머리말).
NO_WIDGET: Final = ""


def _exclusion_list(
    frame: pd.DataFrame,
    *,
    title: str,
    dimensions: tuple[str, ...] | list[str],
    file_name: str,
    display_order: DisplayOrderInput,
    labels: ProcessLabels,
    unsaved: bool,
    column_help: Mapping[str, str] | None = None,
) -> ExclusionList:
    helps = column_help or {}
    # 저장하지 않은 고침이 있으면 파일 이름에 고침 꼬리 — 본문 펼침 · Alarm 표가 같은 이름을 쓴다.
    if unsaved:
        file_name = with_unsaved_tail(file_name)
    return ExclusionList(
        title,
        frame,
        dimensions,
        file_name,
        NO_WIDGET,
        helps,
        alert_table(
            exclusion_export(
                frame,
                dimensions=dimensions,
                display_order=display_order,
                page=PAGE_CALCULATION,
                tab=TAB_REQUIRED,
            ),
            title=title,
            file_name=file_name,
            labels=labels,
            column_help=helps,
        ),
    )


def plan_exclusion_lists(
    load_exclusions: object,
    unrouted_loads: object,
    *,
    display_order: DisplayOrderInput,
    labels: ProcessLabels,
    file_suffix: str,
    unsaved: bool,
) -> tuple[ExclusionList, ...]:
    """계획 쪽 목록 둘(있는 것만) — 지금 `plan_exclusion_lists` 와 같고, 고침 꼬리는 `unsaved` 로
    정한다(기억 없음)."""
    lists: list[ExclusionList] = []
    if isinstance(load_exclusions, pd.DataFrame) and not load_exclusions.empty:
        lists.append(
            _exclusion_list(
                load_exclusions,
                title=LOAD_EXCLUSION_TITLE,
                dimensions=_LOAD_EXCLUSION_DIMENSIONS,
                file_name=f"Capa_Load_Exclusions_{file_suffix}.csv",
                display_order=display_order,
                labels=labels,
                unsaved=unsaved,
                column_help={LOAD_EXCLUSION_REASON_COLUMN: LOAD_EXCLUSION_HELP},
            )
        )
    if isinstance(unrouted_loads, pd.DataFrame):
        counted = counted_unrouted_loads(unrouted_loads)
        if not counted.empty:
            lists.append(
                _exclusion_list(
                    counted,
                    title=UNROUTED_TITLE,
                    dimensions=_UNROUTED_DIMENSIONS,
                    file_name=f"Capa_Unrouted_Loads_{file_suffix}.csv",
                    display_order=display_order,
                    labels=labels,
                    unsaved=unsaved,
                    column_help={UNROUTED_REASON_COLUMN: UNROUTED_HELP},
                )
            )
    return tuple(lists)


def alert_required_exclusions(
    required_exclusions: pd.DataFrame,
    *,
    scope: AlertScope,
    tab: str,
    display_order: DisplayOrderInput,
    labels: ProcessLabels,
    file_suffix: str,
    unsaved: bool,
) -> tuple[ExclusionList, ...]:
    """소요대수 산출에서 뺀 경로 셋의 상태 알림과 목록 — 지금 `alert_required_exclusions` 와 같은
    글 · 같은 표이고, 고침 꼬리는 `unsaved` 로 정한다(기억 없음)."""
    if required_exclusions.empty or "제외사유" not in required_exclusions.columns:
        uncounted_pkg = pd.Series(False, index=required_exclusions.index)
        basis_missing = pd.Series(False, index=required_exclusions.index)
    else:
        uncounted_pkg = required_exclusions["제외사유"].eq(PKG_UNCOUNTED_REASON)
        basis_missing = required_exclusions["제외사유"].eq(ROUTE_LOAD_BASIS_MISSING_REASON)
    capacity_missing = required_exclusions.loc[~uncounted_pkg & ~basis_missing]
    capacity_list = (
        _exclusion_list(
            capacity_missing,
            title=REQUIRED_EXCLUSION_TITLE,
            dimensions=RESULT_DIMENSIONS,
            file_name=f"Capa_Required_Equipment_Exclusions_{file_suffix}.csv",
            display_order=display_order,
            labels=labels,
            unsaved=unsaved,
        )
        if not capacity_missing.empty
        else None
    )
    positive = (
        int(capacity_missing["부하량"].gt(0).sum()) if "부하량" in capacity_missing.columns else 0
    )
    capacity_table = capacity_list.table if capacity_list is not None else None
    capacity_page = f"이 탭 「{REQUIRED_EXCLUSION_TITLE}」"
    alerts.state(
        "ST-15",
        scope=scope.scope,
        content=[len(capacity_missing), positive],
        active=not capacity_missing.empty,
        text=(
            f"대당 Capa 가 없어 소요대수에서 뺀 경로 {len(capacity_missing):,}건 — 목록: "
            f"{ALARM_ROW_PLACE if capacity_table is not None else capacity_page}"
        ),
        full=(
            f"대당 Capa가 없어 소요대수 산출에서 {len(capacity_missing):,}건을 제외했습니다(부하량 "
            f"발생 {positive:,}건). 목록은 "
            + (
                alarm_table_place(REQUIRED_EXCLUSION_TITLE)
                if capacity_table is not None
                else capacity_page
            )
            + " 이고 제외사유 칸이 까닭입니다 — 그 경로의 대당 Capa 기준정보를 채우면 소요대수에 "
            "듭니다."
        ),
        scope_label=scope.label,
        tab=tab,
        tables=[capacity_table],
    )
    pkg_rows = required_exclusions.loc[uncounted_pkg]
    pkg_list = (
        _exclusion_list(
            pkg_rows,
            title=PKG_UNCOUNTED_TITLE,
            dimensions=RESULT_DIMENSIONS,
            file_name=f"Capa_Required_PKG_Uncounted_{file_suffix}.csv",
            display_order=display_order,
            labels=labels,
            unsaved=unsaved,
        )
        if not pkg_rows.empty
        else None
    )
    pkg_table = pkg_list.table if pkg_list is not None else None
    pkg_count = len(pkg_rows)
    alerts.state(
        "ST-21",
        scope=scope.scope,
        content=pkg_count,
        active=pkg_count > 0,
        text=f"소요기준 PKG 는 Buffer 로만 셉니다 — Core·Top·Dummy 등 {pkg_count:,}건 뺌",
        full=(
            f"소요기준 PKG 는 Buffer 로만 셉니다. Core·Top·Dummy 등 {pkg_count:,}건은 Buffer 에 "
            "쌓여 있어 소요대수에 넣지 않았습니다(규칙 — 고칠 것이 없습니다). 목록은 "
            + (
                alarm_table_place(PKG_UNCOUNTED_TITLE)
                if pkg_table is not None
                else f"이 탭 「{PKG_UNCOUNTED_TITLE}」"
            )
            + " 입니다."
        ),
        scope_label=scope.label,
        tab=tab,
        tables=[pkg_table],
    )
    basis_rows = required_exclusions.loc[basis_missing]
    basis_list = (
        _exclusion_list(
            basis_rows,
            title=ROUTE_BASIS_MISSING_TITLE,
            dimensions=RESULT_DIMENSIONS,
            file_name=f"Capa_Required_Route_Exception_Basis_{file_suffix}.csv",
            display_order=display_order,
            labels=labels,
            unsaved=unsaved,
        )
        if not basis_rows.empty
        else None
    )
    basis_table = basis_list.table if basis_list is not None else None
    basis_count = len(basis_rows)
    basis_page = f"이 탭 「{ROUTE_BASIS_MISSING_TITLE}」"
    alerts.state(
        "ST-22",
        scope=scope.scope,
        content=basis_count,
        active=basis_count > 0,
        text=(
            f"부하 예외 바탕 없음 {basis_count:,}건 — 목록: "
            f"{ALARM_ROW_PLACE if basis_table is not None else basis_page}"
        ),
        full=(
            "부하 예외 산식의 바탕(Buffer Wafer 부하 · Core 구분_Chip)이 없거나 한 키에 둘이라 "
            f"소요대수 산출에서 {basis_count:,}건을 제외했습니다. 목록은 "
            + (
                alarm_table_place(ROUTE_BASIS_MISSING_TITLE)
                if basis_table is not None
                else basis_page
            )
            + " 입니다 — 그 제품의 수율 · Chip 구성(Buffer 행 · Core 구분_Chip)을 채우면 "
            "소요대수에 듭니다. 수율 · Chip 구성에 그 제품의 같은 WF 구분이 두 표기(대소문자만 "
            "다름)로 있으면 원천을 다시 등록합니다 — 목록의 WF 구분은 경로 쪽 표기라 겹침이 "
            "보이지 않습니다."
        ),
        scope_label=scope.label,
        tab=tab,
        tables=[basis_table],
    )
    return tuple(item for item in (capacity_list, pkg_list, basis_list) if item is not None)

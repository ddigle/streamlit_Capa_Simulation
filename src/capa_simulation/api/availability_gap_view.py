# Purpose: 가용설비 현황 「Static 대비 일정」 탭의 덩이 · 시트 내려받기 창구를 낸다.

"""「Static 대비 일정」 탭 — 지금 `availability_gap_panel.render_availability_gap_panel` 과
페이지의 그 탭 몫(`app_pages/available_equipment_status.py` — Static · 소요대수 · 구간 · 환산비)을
세션 없이 한 요청에서 짓는다(결정 4 — 그림 · 글은 서버가 짓는다). 덩이는 그림 · 9행 시트 · 근거
카드 · 호기 목록 · 확보율 교차검증이다.

- **창구 하나**(`GET /views/available-equipment/gap`) — 세 탭 값 묶음
  (`/views/available-equipment`)과 따로 둔다. 이 탭만 시뮬레이션 DB(Static 세 표 · 소요대수)를
  읽고, 그 실패는 이 탭 안에서만 알린다(지금 페이지와 같은 갈래 — Static 을 못 읽어도 설비 일정
  기준만으로 200).
- **고른 값**(조회 결과 · 표시 · 공정 · 호기 필터 · 분류 · 고른 칸)은 화면 값 칸이 들고 질의에
  싣는다.
  고른 칸은 범위 지문과 함께 온다 — 지금 범위의 것이 아니면 버린다(`open_sheet_cell` 과 같다). 그림
  세대(`GAP_SHEET_GENERATION_KEY`)는 없어진다 — 칸 누름은 이 창구를 다시 불러 새 그림을 받는다.
- **계산**은 지금 패널이 부르는 같은 캐시 함수(`simulation_cache.get_availability_*` ·
  `get_securement_cross_check` · `get_monthly_equipment_contributions`)와 그림 · 캔버스 · 엑셀 짓기
  (`availability_gap_figure` · `availability_sheet_canvas` · `availability_sheet_workbook`)다.
  패널의
  순수 글 함수 · 상수는 그대로 들여 쓴다. 세션을 읽는 함수(`_sheet_heading` · `scenario_line` ·
  `remembered_equipment_suffix` · `viewer_can`)는 부르지 않고 요청 값으로 다시 짓는다.
- **공정**은 조회 조건 패널의 「공정」 줄(`gap.process` — 하나 고름)이다. 판 맨 앞 타일이 「전체
  합계」 고, 공용 공정을 따라 열지는 브라우저가 정해 `process` 로 묻는다(이 탭은 받기만 — 여기서
  고른 공정은 다른 화면에 걸리지 않는다). 선택지 앞에서 멈추면 잠긴 줄이다.
- **설비 표**는 Main 과 같은 계산 사본(`available_equipment_view.calculation_frames` — 저장본
  쪽)이다.
- **상태 알림**은 지금 회차 차례 — 머리 넷(SB-19 · SB-20 · EQ-04 · EQ-12) → EQ-07 → EQ-08 → EQ-06 →
  EQ-20 · EQ-22 → EQ-23, 그리고 그리지 못한 자리의 EQ-09 사건 알림.
- **내려받기**(시트 CSV · 시트 엑셀 · 호기 목록 CSV · 엑셀)는 설비 화면 내려받기 등급(관리자
  부터)만 —
  지금은 메뉴를 그리지 않는 것으로 막고, 창구는 같은 등급을 다시 본다.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Final, Literal

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api.available_equipment_view import (
    PERIOD_ERROR,
    SUMMARY,
    TITLE,
    VIEW,
    Opened,
    ViewError,
    _note,
    calculation_frames,
    common_notes,
    default_period,
    frame_table,
    open_view,
    period_limits,
    unit_notes,
)
from capa_simulation.api.shared_process_row import SINGLE, process_row

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.services.availability_sheet import AvailabilitySheet, SheetView

GAP_PATH: Final = "/views/available-equipment/gap"
GAP_FILE_PATH: Final = "/views/available-equipment/gap/{name}"
GAP: Final = f"{SUMMARY}/gap"
# 「그 화면으로」 가 열 탭 길 — 지금 `tab_name(EQUIPMENT_SUMMARY_TAB, EQUIPMENT_GAP_TAB)`.
GAP_TAB_PATH: Final = "Summary › Static 대비 일정"
# 시트 셈 부호(grid-28 sheet-sum-signs (가)) — 세 묶음 가용 줄 이름. 「+」 는 달지 않는다(대여 값이
# 음수라 「+ 대여」 가 거꾸로 읽힘 — UI-DAT-05). 줄 이름은 시트 그림 라벨 칸에만(근거 카드 제목 ·
# 시트 CSV 「항목」 · 시트 엑셀은 지금 「가용」 그대로).
SHEET_SUM_LABEL: Final = "= 가용"
ALL_PROCESSES: Final = "전체 합계"
# 조회 조건 패널 「공정」 줄의 이름 — Main(「가용설비」 — 여러 개 따라감)과 따로 받는다. 이 탭은
# 받기만 하므로 다른 화면의 출처 글이 되지 않는다.
SHARED_PROCESS_SCREEN: Final = "Static 대비 일정"
RESULT_VIEWS: Final = ("가용대수 비교", "분류별 내역", "확보율 교차검증")
DETAIL_MODES: Final = ("시트", "호기 목록")
FILE_NAMES: Final = ("sheet.csv", "sheet.xlsx", "units.csv", "units.xlsx")
NO_CUTOFF_LINE: Final = "공정별 Cut-off 가 없습니다."
NO_MONTHS_LINE: Final = "조회기간에 월이 없습니다."
NOTHING_LINE: Final = "표시할 값이 없습니다."
EMPTY_SCHEDULE_LINE: Final = (
    "설비 마스터와 기존보유대수가 모두 비어 있어 설비 일정 기준이 0 입니다."
)
NO_FILTERED_UNITS_LINE: Final = "호기 필터에 든 호기가 조회기간에 더할 대수가 없습니다."
NO_UNIT_ROWS_LINE: Final = "표시할 호기가 없습니다."
EVIDENCE_LABEL: Final = "근거"
EVIDENCE_EMPTY_LINE: Final = "고른 칸이 없습니다."
STATIC_SOURCE_LINE: Final = (
    "출처 · RQ_EQP_OWN · RQ_EQP_LENT · RQ_EQP_AVBL — 세션 활성 시나리오의 저장 리비전"
)
STATIC_MISMATCH_LINE: Final = (
    "⚠ 기준정보 가용이 보유 + 대여와 다릅니다 — 기준 정보 화면에서 세 표를 따로 고친 달입니다."
)
DETAIL_LINK_LABEL: Final = "공정 Capa 상세 비가동 일정에서 화살표로 보기"
UNIT_FILTER_LABEL: Final = "호기 필터"
UNIT_FILTER_COLUMNS_LABEL: Final = "필터할 컬럼"
UNIT_FILTER_COLUMNS_PLACEHOLDER: Final = "컬럼 선택 · 공정구분·Model·동 …"
CATEGORY_LABEL: Final = "분류"
CATEGORY_PLACEHOLDER: Final = "전체 분류"
_ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")


def plain(text: str) -> str:
    """마크다운 막음(`literal_markdown` 의 `\\` + 구두점)을 걷은 글 — 새 화면은 글자로만 넣는다."""
    return _ESCAPED.sub(r"\1", text)


def _digest(key: object) -> str:
    """패널 `_key_digest` 와 같은 범위 지문."""
    return hashlib.sha1(repr(key).encode("utf-8")).hexdigest()[:16]


def months_between(start: date, end: date) -> list[int]:
    """지금 페이지 `_months_between` — 조회일 범위가 덮는 달(YYYYMM)."""
    if start > end:
        return []
    months: list[int] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(year * 100 + month)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def _picked_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ViewError(422, "bad_filter", "고른 값이 JSON 목록이 아닙니다.") from error
    if not isinstance(value, list):
        raise ViewError(422, "bad_filter", "고른 값이 JSON 목록이 아닙니다.")
    return [str(item) for item in value]


def _day(raw: str | None, fallback: date) -> date:
    if not raw:
        return fallback
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise ViewError(422, "bad_date", "조회일이 YYYY-MM-DD 가 아닙니다.") from error


@dataclass(frozen=True)
class Asked:
    """질의에서 읽은 고른 값 — 지금 패널의 세션 칸(`PROCESS_FILTER_KEY` 등)."""

    start: date
    end: date
    default_start: date
    default_end: date
    process: str | None
    result: str
    detail: str
    unit_columns: tuple[str, ...]
    unit_values: Mapping[str, tuple[str, ...]]
    categories: tuple[str, ...]
    cell: tuple[str, int, str] | None


def asked(opened: Opened, query: Mapping[str, str]) -> Asked:
    first, last = default_period(opened.today)
    result = query.get("result") or RESULT_VIEWS[0]
    detail = query.get("detail") or DETAIL_MODES[0]
    if result not in RESULT_VIEWS:
        raise ViewError(422, "bad_result", "모르는 조회 결과입니다.")
    if detail not in DETAIL_MODES:
        raise ViewError(422, "bad_detail", "모르는 표시입니다.")
    columns = tuple(_picked_list(query.get("ucols")))
    values = {column: tuple(_picked_list(query.get(f"u.{column}"))) for column in columns}
    cell: tuple[str, int, str] | None = None
    raw_cell = query.get("cell")
    if raw_cell:
        parts = raw_cell.split("|")
        if len(parts) == 3 and parts[1].isdigit():
            cell = (parts[0], int(parts[1]), parts[2])
    process = query.get("process") or None
    return Asked(
        start=_day(query.get("start"), first),
        end=_day(query.get("end"), last),
        default_start=first,
        default_end=last,
        process=None if process == ALL_PROCESSES else process,
        result=result,
        detail=detail,
        unit_columns=columns,
        unit_values=values,
        categories=tuple(_picked_list(query.get("cats"))),
        cell=cell,
    )


# --------------------------------------------------------------------------- 재료
@dataclass
class Sheet:
    """분류별 내역 시트 한 벌 — 그림 · 근거 카드 · 내려받기 재료(패널 `GapSheetBundle` 의 짝)."""

    view: SheetView
    sheet: AvailabilitySheet
    process: str | None
    process_label: str
    scope: frozenset[str]
    fingerprint: str
    schedule_detail: str
    contributions: Callable[[], tuple[pd.DataFrame, pd.DataFrame]]
    unit_filtered: bool
    heading: tuple[tuple[str, str], ...]


@dataclass
class UnitList:
    """호기 목록 한 벌 — 화면 표 · CSV · 시트 엑셀 재료."""

    table: pd.DataFrame
    shown: pd.DataFrame
    stamp: str
    heading: tuple[tuple[str, str], ...]


@dataclass
class Gap:
    """한 요청의 결과 — 덩이 · 알림 · 내려받기 재료."""

    blocks: dict[str, Any] = field(default_factory=dict)
    notes: list[dict[str, Any]] = field(default_factory=list)
    sheet: Sheet | None = None
    units: UnitList | None = None


def _no_units(opened: Opened) -> bool:
    """지금 페이지 `using_dashboard_sample = saved_equipment.empty` — 저장본 설비 마스터가 비었다(새
    앱은 샘플 fleet 을 그리지 않는다 — 가정 AE11 · R12)."""
    snapshot = opened.session.snapshot
    if snapshot is None:
        return True
    return bool(snapshot.equipment.empty)


def _static_source(opened: Opened) -> dict[str, Any]:
    """Static 세 표 · 소요대수 로더 · 그 키 · 빈 소요대수 글 · 실패 글 — 지금 페이지 그 탭의
    `try`."""
    from functools import partial

    from capa_simulation import settings
    from capa_simulation.api.shortening_view import page_context
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        NO_OFFICIAL_MESSAGE,
        bootstrap_error_message,
        no_demand_message,
    )
    from capa_simulation.services.simulation_cache import (
        check_scenario_capacity,
        scenario_cache_key,
        scenario_required_equipment,
    )

    out: dict[str, Any] = {
        "available": None,
        "owned": None,
        "lent": None,
        "required": None,
        "required_key": None,
        "no_demand": None,
        "error": None,
        "error_full": None,
    }
    databases = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        if opened.source is None:
            # 공식버전이 없는 저장소 — 지금 `load_page_context` 가 같은 글로 멈춘다.
            raise ValueError(NO_OFFICIAL_MESSAGE)
        context = page_context(opened.source, opened.selected)
        out["available"] = context.reference_tables["RQ_EQP_AVBL"]
        out["owned"] = context.reference_tables["RQ_EQP_OWN"]
        out["lent"] = context.reference_tables["RQ_EQP_LENT"]
        key = scenario_cache_key(
            context.reference_version,
            context.active_scenario,
            context.selected_start_month,
            context.selected_end_month,
            route_exceptions=context.route_exceptions.declaration,
        )
        demand = scenario_required_equipment(
            key,
            scenario_tables=context.active_scenario["tables"],
            reference_tables=context.reference_tables,
        )
        check_scenario_capacity(
            key,
            _scenario_tables=context.active_scenario["tables"],
            _reference_tables=context.reference_tables,
            _required_equipment=demand,
        )
        out["required"] = demand
        out["required_key"] = key
        out["no_demand"] = partial(no_demand_message, context)
    except BOOTSTRAP_ERRORS as exc:
        out["error"] = bootstrap_error_message(exc, database_paths=databases, labels=None)
        out["error_full"] = bootstrap_error_message(
            exc, database_paths=databases, labels=opened.labels, markdown=False
        )
    return out


def _error_note(message: str, *, text: str | None = None, tab: str = "") -> dict[str, Any]:
    """`render_data_error(..., code="EQ-09")` 의 사건 알림 표지(자리에는 마크만)."""
    from capa_simulation.components.data_error_mark import data_error_note

    note = dict(data_error_note(message, code="EQ-09", tab=tab, text=text))
    if not note.get("page"):
        note["page"], note["href"] = TITLE, VIEW
    return note


def _error_block(gap: Gap, message: str, *, text: str | None = None, tab: str = "") -> None:
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

    gap.notes.append(_error_note(message, text=text, tab=tab))
    gap.blocks[f"{GAP}.error"] = {"code": "EQ-09", "mark": MARK_LABEL, "next": MARK_NEXT}


def _line(gap: Gap, text: str, help_text: str | None = None) -> None:
    """빈 상태 · 멈춤 회색 한 줄(지금 `st.caption`)."""
    item: dict[str, Any] = {"text": plain(text)}
    if help_text:
        item["help"] = help_text
    gap.blocks.setdefault(f"{GAP}.lines", {"items": []})["items"].append(item)


# --------------------------------------------------------------------------- 상태 알림
def _late_start_note(opened: Opened, late: tuple[date, date] | None) -> dict[str, Any]:
    from capa_simulation.components.state_alerts import equipment_scope

    scope = equipment_scope(opened.session)
    return _note(
        "EQ-07",
        scope=scope.scope,
        scope_label=scope.label,
        tab=GAP_TAB_PATH,
        content=None if late is None else [str(late[0]), str(late[1])],
        active=late is not None,
        text=(
            None
            if late is None
            else "Static 대비 일정 첫 달이 모자라게 세어집니다 — 조회기간 시작을 앞당기세요(필요한 "
            f"첫날 {late[0]:%Y-%m-%d})"
        ),
        full=(
            None
            if late is None
            else f"Cut-off 때문에 {late[0]:%Y-%m-%d} 부터의 설비 상태가 필요한데 "
            f"조회기간이 {late[1]:%Y-%m-%d} 부터입니다. 첫 달이 모자라게 세어집니다 — "
            "조회기간의 시작일을 앞당기세요."
        ),
    )


def _static_note(opened: Opened, error: str | None, full: str | None) -> dict[str, Any]:
    from capa_simulation.components.state_alerts import equipment_scope

    scope = equipment_scope(opened.session)
    return _note(
        "EQ-08",
        scope=scope.scope,
        scope_label=scope.label,
        tab=GAP_TAB_PATH,
        content=error or None,
        active=bool(error),
        text="Static 가용대수를 읽지 못해 설비 일정 기준만 보입니다 — 기준 정보 · 시나리오 확인",
        full=f"Static 가용대수를 읽지 못해 설비 일정 기준만 표시합니다 — {full or error}",
        detail=error or "",
    )


def _unmatched_notes(
    opened: Opened, dynamic_only: list[str], static_only: list[str]
) -> list[dict[str, Any]]:
    """`availability_gap_panel._report_unmatched`(EQ-06)를 그대로 불러 표지만 받는다."""
    from capa_simulation.api.alert_capture import captured
    from capa_simulation.components.availability_gap_panel import _report_unmatched
    from capa_simulation.components.state_alerts import equipment_scope

    with captured(TITLE, VIEW) as bucket:
        _report_unmatched(
            dynamic_only,
            static_only,
            opened.labels,
            equipment_scope(opened.session),
            tab=GAP_TAB_PATH,
        )
    return list(bucket)


def _manual_note(
    cells: Sequence[tuple[str, int, float]], months: Sequence[int], opened: Opened
) -> dict[str, Any]:
    """`availability_gap_panel._report_manual_cells`(EQ-23) — 표 CSV 는 내려받기 등급만(세션 대신
    요청의 등급)."""
    import pandas as pd

    from capa_simulation.auth import request_context
    from capa_simulation.components.availability_gap_panel import CROSS_CHECK_MANUAL_HELP
    from capa_simulation.components.state_alerts import alert_table, equipment_scope, tab_name
    from capa_simulation.navigation import EQUIPMENT_PREFERENCE_TAB
    from capa_simulation.services.manual_downtime import MANUAL_DOWNTIME_BAND, manual_units_text
    from capa_simulation.services.month_columns import month_label

    kept = [(process, month, units) for process, month, units in cells if units > 0]
    total = sum(units for _, _, units in kept)
    band = f"{MANUAL_DOWNTIME_BAND}({len(kept)}칸 · 합 {manual_units_text(total)}대)"
    first, last = (months[0], months[-1]) if months else (None, None)
    table = pd.DataFrame(
        {
            "공정": [process for process, _, _ in kept],
            "생산월": [month_label(month) for _, month, _ in kept],
            "입력대수": [units for _, _, units in kept],
        }
    )
    period = (
        f"{month_label(first)}–{month_label(last)}"
        if first is not None and last is not None
        else ""
    )
    return _note(
        "EQ-23",
        # 값이 설비 시나리오마다 따로라 범위 · 이름표가 시나리오를 가른다(리비전은 이름표에만).
        scope={"equipment_scenario": opened.session.scenario_id, "months": [first, last]},
        scope_label=" · ".join(
            part for part in (equipment_scope(opened.session).label, period) if part
        ),
        content=[list(cell) for cell in kept] or None,
        active=bool(kept),
        text=f"{band} — 설비 일정 기준 가용에서 뺌",
        full=f"Static 대비 일정 — 일정기준가용대수는 {band} — {CROSS_CHECK_MANUAL_HELP}",
        tab=tab_name(EQUIPMENT_PREFERENCE_TAB),
        tables=(
            [
                alert_table(
                    table,
                    title="입력 비가동 칸",
                    file_name="manual_downtime_cells.csv",
                    labels=opened.labels,
                    csv=request_context.screen_allowed("equipment.export"),
                )
            ]
            if kept
            else []
        ),
    )


# --------------------------------------------------------------------------- 시트 머리 값 줄
def sheet_heading(
    opened: Opened,
    process_label: str,
    months: Sequence[int],
    *,
    filter_text: str | None,
) -> tuple[tuple[str, str], ...]:
    """패널 `_sheet_heading` 을 요청 값으로 — 공정 · 시나리오(머리 띠 위 줄) · 조회기간 · 설비
    시나리오(머리 띠 꼬리) · 호기 필터."""
    from capa_simulation.api.shell_status import header
    from capa_simulation.components.app_header import EQUIPMENT_HEADER_HEAD, equipment_header_suffix
    from capa_simulation.services.month_columns import month_label

    rows: list[tuple[str, str]] = [("공정", process_label)]
    if opened.source is not None:
        rows.append(("시나리오", str(header(opened.source)["top"])))
    rows.append(("조회기간", f"{month_label(months[0])}–{month_label(months[-1])}"))
    session = opened.session
    if session.snapshot is not None:
        suffix = equipment_header_suffix(session.label())
        if suffix:
            rows.append(("설비 시나리오", suffix.removeprefix(f"{EQUIPMENT_HEADER_HEAD} · ")))
    if filter_text is not None:
        rows.append(("호기 필터", filter_text))
    return tuple(rows)


# --------------------------------------------------------------------------- 호기 필터
def _unit_filters(
    units: pd.DataFrame, scope: set[str], ask: Asked
) -> tuple[dict[str, Any], set[str] | None, list[str], str | None]:
    """패널 `_render_unit_filters` — 카드 재료 · 걸린 호기 · 걸린 값 글(풍선) · 엑셀 머리 글."""
    import pandas as pd

    from capa_simulation.api.react_words import UNIT_FILTER_CLEAR_LABEL
    from capa_simulation.components.availability_gap_panel import (
        UNIT_FILTER_COLUMNS,
        _text_values,
    )
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    columns = [column for column in UNIT_FILTER_COLUMNS if column in units.columns]
    present = {column: _text_values(units[column]) for column in columns}
    offered = [column for column in columns if present[column].notna().any()]
    chosen_columns = [column for column in ask.unit_columns if column in offered]
    card: dict[str, Any] = {
        "label": UNIT_FILTER_LABEL,
        "columns_label": UNIT_FILTER_COLUMNS_LABEL,
        "placeholder": UNIT_FILTER_COLUMNS_PLACEHOLDER,
        "reset": UNIT_FILTER_CLEAR_LABEL,
        "columns": offered,
        "chosen": chosen_columns,
        "values": [],
    }
    if not chosen_columns:
        return card, None, [], None
    in_scope = (
        _text_values(units["공정소분류"]).isin(list(scope)).fillna(False).astype(bool)
        if "공정소분류" in units.columns
        else pd.Series(False, index=units.index)
    )
    kept = pd.Series(True, index=units.index)
    applied: list[str] = []
    heading: list[str] = []
    for column in chosen_columns:
        known = set(present[column].dropna())
        selected_before = [value for value in ask.unit_values.get(column, ()) if value in known]
        options = list(
            dict.fromkeys([*sorted(present[column].loc[in_scope].dropna()), *selected_before])
        )
        card["values"].append({"column": column, "options": options, "picked": selected_before})
        if selected_before:
            kept &= present[column].isin(selected_before).fillna(False).astype(bool)
            applied.append(f"{column}: {', '.join(selected_before)}")
            heading.append(f"{column}: {' · '.join(selected_before)}")
    if not applied:
        return card, None, [], None
    unit_ids = _text_values(units[EQUIPMENT_ID_COLUMN]).loc[kept & in_scope]
    return card, set(unit_ids.dropna()), applied, " / ".join(heading)


# --------------------------------------------------------------------------- 근거 카드
def _table(frame: pd.DataFrame, labels: Any, digits: Mapping[str, int]) -> dict[str, Any]:
    """근거 카드 · 호기 목록 표 — 숫자 칸은 지금 칸 설정 자릿수(`%.nf`), 빈 칸은 「—」."""
    import pandas as pd

    from capa_simulation.components.month_sheet_canvas import EMPTY

    shown = labels.frame(frame)

    def text_of(digit: int) -> Callable[[Any], str]:
        def text(value: Any) -> str:
            if value is None or (not isinstance(value, str) and pd.isna(value)):
                return EMPTY
            return f"{float(value):.{digit}f}"

        return text

    texts = {name: text_of(digit) for name, digit in digits.items() if name in shown.columns}
    block = frame_table(shown, texts=texts, numeric=list(texts))
    for row in block["rows"]:
        for cell in row:
            if cell["text"] == "" and cell["value"] is None:
                cell["text"] = EMPTY
    return block


def _per_process_digits(frame: pd.DataFrame) -> dict[str, int]:
    return {str(column): 3 for column in frame.columns if column != "공정"}


def _evidence(
    sheet: Sheet, cell: tuple[int, str] | None, opened: Opened, months: Sequence[int]
) -> dict[str, Any]:
    """패널 `_render_evidence` — 빈 자리 · 머리 · 식 줄 · 표 · 참고 줄 · 상세 링크."""
    from capa_simulation.components.availability_gap_panel import (
        _UNIT_DIGITS,
        EVIDENCE_EMPTY_HELP,
        GAP_SIGN_HELP,
        IDLE_DOWNTIME_HELP,
        MANUAL_READING_HELP,
        SCHEDULE_READING_HELP,
        STATIC_SOURCE_HELP,
        _gap_line,
        _schedule_available_line,
        _schedule_lines,
        _static_sum_line,
    )
    from capa_simulation.components.availability_sheet_canvas import GROUP_TITLES, reason_text
    from capa_simulation.services.availability_sheet import (
        GAP_PAIRS,
        GAP_ROWS,
        KIND_BASELINE_LINE,
        KIND_UNIT_LINE,
        ROW_GROUPS,
        ROW_ITEMS,
        ROW_SCHEDULE_LENT,
        ROW_SCHEDULE_OWNED,
        STATIC_ROWS,
        downtime_without_loss,
        manual_downtime_lines,
        unit_availability_breakdown,
    )
    from capa_simulation.services.manual_downtime import manual_units_text
    from capa_simulation.services.month_columns import month_label

    if cell is None:
        return {"label": EVIDENCE_LABEL, "help": EVIDENCE_EMPTY_HELP, "empty": EVIDENCE_EMPTY_LINE}
    month, row = cell
    view = sheet.view
    out: dict[str, Any] = {
        "heading": (
            f"{month_label(month)} · {ROW_GROUPS[row]} {ROW_ITEMS[row]} · {sheet.process_label}"
        ),
        "parts": [],
    }
    parts: list[dict[str, Any]] = out["parts"]
    if view.value(row, month) is None:
        reason = reason_text(view.reason(row, month)) or "맞댈 값이 없습니다"
        parts.append({"kind": "line", "text": f"{reason}."})
        return out

    def per_process(rows: Sequence[str], *, sort_by: str, gap: str | None = None) -> None:
        if sheet.process is not None:
            return
        from capa_simulation.components.availability_gap_panel import _per_process

        bundle = _Bundle(sheet)
        frame = _per_process(bundle, month, rows, sort_by=sort_by, gap=gap)  # type: ignore[arg-type]
        parts.append(
            {"kind": "table", "table": _table(frame, opened.labels, _per_process_digits(frame))}
        )

    if row in STATIC_ROWS:
        parts.append({"kind": "formula", "text": plain(_static_sum_line(view, month))})
        if month in view.mismatch:
            parts.append({"kind": "warning", "text": STATIC_MISMATCH_LINE})
        parts.append({"kind": "caption", "text": STATIC_SOURCE_LINE, "help": STATIC_SOURCE_HELP})
        per_process([*STATIC_ROWS], sort_by=row)
        return out

    def schedule(target: str, *, with_formula: bool) -> None:
        actual, free = sheet.contributions()
        actual = actual.loc[actual["생산계획년월"].eq(month)]
        free = free.loc[free["생산계획년월"].eq(month)]
        lines = unit_availability_breakdown(
            actual,
            free,
            conversion_ratios=opened.extra.get("ratios"),
            downtime=opened.extra.get("downtime"),
            cutoff=opened.extra.get("cutoff"),
        )
        units = int(lines["구분"].eq(KIND_UNIT_LINE).sum())
        baseline_lines = int(lines["구분"].eq(KIND_BASELINE_LINE).sum())
        manual_lines = (
            manual_downtime_lines(sheet.sheet, month, sheet.scope)
            if not sheet.unit_filtered
            else lines.iloc[0:0]
        )
        removed, entered = view.manual_at(month) if not sheet.unit_filtered else (0.0, 0.0)
        reading = [SCHEDULE_READING_HELP]
        if round(entered, 9) > 0 and target != ROW_SCHEDULE_OWNED:
            over = (
                f" 넣은 {manual_units_text(entered)}대 가운데 그 달 가용만큼만 "
                "뺐습니다(가용은 0 에서 멈춤)."
                if round(entered - removed, 9) > 0
                else ""
            )
            reading.append(MANUAL_READING_HELP + over)
        if sheet.unit_filtered:
            reading.append("호기 필터 중이라 기존보유·입력 비가동은 들지 않습니다.")
        reading_help = "  \n".join(reading)
        if with_formula:
            parts.append(
                {
                    "kind": "formula",
                    "text": plain(
                        _schedule_available_line(
                            view, month, removed=removed, units=units, baseline_lines=baseline_lines
                        )
                    ),
                    "help": reading_help,
                }
            )
        import pandas as pd

        shown = _schedule_lines(
            pd.concat([lines, manual_lines], ignore_index=True)
            if not manual_lines.empty
            else lines,
            target,
            with_process=sheet.process is None,
        )
        if shown.empty:
            parts.append(
                {
                    "kind": "caption",
                    "text": "이 칸에 기여한 호기가 없습니다."
                    + (
                        " 이 달에는 가용을 깎은 비가동이 없습니다."
                        if target == ROW_SCHEDULE_LENT
                        else ""
                    ),
                }
            )
        else:
            parts.append({"kind": "table", "table": _table(shown, opened.labels, _UNIT_DIGITS)})
        idle = downtime_without_loss(actual, lines)
        if not idle.empty:
            names = ", ".join(str(name) for name in idle["설비명"].head(6))
            more = " …" if len(idle) > 6 else ""
            parts.append(
                {
                    "kind": "caption",
                    "text": f"참고 · 가용을 깎지 않은 비가동 {len(idle)}호기({names}{more})",
                    "help": IDLE_DOWNTIME_HELP,
                }
            )
        if not with_formula:
            parts.append(
                {"kind": "caption", "icon": "info", "text": "읽는 법", "help": reading_help}
            )
        if sheet.process is not None:
            parts.append(
                {
                    "kind": "link",
                    "label": DETAIL_LINK_LABEL,
                    "icon": "troubleshoot",
                    "process": sheet.process,
                    "month": month,
                }
            )

    if row in GAP_ROWS:
        pair_schedule, pair_static = GAP_PAIRS[row]
        parts.append(
            {"kind": "formula", "text": plain(_gap_line(view, month, row)), "help": GAP_SIGN_HELP}
        )
        per_process([pair_schedule, pair_static], sort_by=row, gap=row)
        parts.append(
            {
                "kind": "caption",
                "text": (
                    f"아래는 짝 칸 「{GROUP_TITLES['sched']} {ROW_ITEMS[pair_schedule]}」의 "
                    "호기입니다."
                ),
            }
        )
        schedule(pair_schedule, with_formula=False)
        return out
    schedule(row, with_formula=True)
    return out


class _Bundle:
    """패널 `_per_process` 가 읽는 칸만 — `sheet` · `scope`."""

    def __init__(self, sheet: Sheet) -> None:
        self.sheet = sheet.sheet
        self.scope = sheet.scope


# --------------------------------------------------------------------------- 본몸
def build(opened: Opened, query: Mapping[str, str], mode: str) -> Gap:  # noqa: C901, PLR0912, PLR0915 — 지금 패널 한 함수의 차례 그대로
    """지금 페이지 그 탭 + `render_availability_gap_panel` 의 차례로 덩이를 짓는다."""
    import pandas as pd

    from capa_simulation import settings
    from capa_simulation.api import figures
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.api.space_no_fleet import NO_UNITS_HELP
    from capa_simulation.auth import request_context
    from capa_simulation.components.availability_gap_figure import build_availability_gap_figure
    from capa_simulation.components.availability_gap_panel import (
        DETAIL_MODE_HELP,
        MANUAL_LIST_HELP,
        NO_CUTOFF_HELP,
        RESULT_VIEW_HELP,
        UNIT_FILTER_HELP,
        UNIT_LIST_HELP,
        _cross_check_help,
        _has_manual,
        _one_sided_reason,
        _schedule_detail,
        _scoped_contributions,
        _unit_filtered_sheet,
        _unit_table,
    )
    from capa_simulation.components.home_dimensions import (
        DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        NARROW_LABEL_COLUMN_WIDTH_PX,
        NARROW_VIEWPORT_MAX_PX,
    )
    from capa_simulation.components.literal_markdown import markdown_safe_tildes
    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config
    from capa_simulation.components.sample_data import NO_UNITS_MARK
    from capa_simulation.design import tokens
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        STOPPED_FIELD_VALUE,
        bootstrap_error_message,
    )
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.services.availability_sheet import (
        REASON_STATIC_UNREADABLE,
        REASON_UNIT_FILTER,
        SHEET_ROWS,
        sheet_view,
    )
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.manual_downtime import manual_downtime_key
    from capa_simulation.services.monthly_equipment_availability import (
        processes_in,
        span_date_range,
    )
    from capa_simulation.services.simulation_cache import (
        availability_comparison_cache_key,
        availability_sheet_cache_key,
        dynamic_monthly_cache_key,
        equipment_span_cache_key,
        get_availability_comparison,
        get_availability_sheet,
        get_equipment_lifecycle_spans,
    )

    gap = Gap()
    ask = asked(opened, query)
    picked: Literal["light", "dark"] = "dark" if mode == "dark" else "light"
    can_export = request_context.screen_allowed("equipment.export")
    baseline, equipment, downtime = calculation_frames(opened)
    stored_cutoff = load_process_cutoff(opened.equipment_db)
    gap.notes.extend(common_notes(opened, stored_cutoff))
    card: dict[str, Any] = {
        "period": [ask.start.isoformat(), ask.end.isoformat()],
        "default_period": [ask.default_start.isoformat(), ask.default_end.isoformat()],
        "period_limits": period_limits(ask.start, ask.end, opened.today),
    }
    gap.blocks[f"{GAP}.card"] = card
    # 공정은 조회 조건 패널의 「공정」 줄이다(하나 고름) — 선택지가 서기 전에 돌아가면 잠긴 줄로
    # 남는다. 빈 상태(호기 · Cut-off · 달 없음)는 「고를 공정 없음」, 셈이 멈춘 회차는 「계산 멈춤」
    # 이다.
    gap.blocks[f"{GAP}.process"] = process_row((), screen=SHARED_PROCESS_SCREEN, mode=SINGLE)
    stopped_row = process_row(
        (), screen=SHARED_PROCESS_SCREEN, mode=SINGLE, stopped=STOPPED_FIELD_VALUE
    )
    if _no_units(opened):
        gap.blocks[f"{GAP}.mark"] = {"text": NO_UNITS_MARK, "help": NO_UNITS_HELP}

    if ask.start > ask.end:
        # 새 화면의 조회일은 시작 · 끝 칸 둘이라 거꾸로 고를 수 있다(지금 범위 칸은 거꾸로
        # 서지 않는다) — Main 과 같은 거절 글로 멈춘다(구간 · 비교를 짓지 않는다).
        gap.blocks[f"{GAP}.period_error"] = {"items": [PERIOD_ERROR]}
        gap.blocks[f"{GAP}.process"] = stopped_row
        return gap
    manual_error: str | None = None
    try:
        manual = manual_downtime_of(opened.equipment_db, opened.session)
    except BOOTSTRAP_ERRORS as exc:
        manual = None
        manual_error = bootstrap_error_message(
            exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)
        )
    static_source = _static_source(opened)

    months = months_between(ask.start, ask.end)
    required_span = span_date_range(months, stored_cutoff)
    span_start = min(ask.start, required_span[0]) if required_span else ask.start
    span_end = max(ask.end, required_span[1]) if required_span else ask.end
    try:
        if manual is None:
            raise ValueError(f"입력 비가동대수를 읽지 못했습니다 — {manual_error}")
        spans = get_equipment_lifecycle_spans(
            equipment_span_cache_key(
                equipment=equipment,
                downtime=downtime,
                start_date=span_start,
                end_date=span_end,
            ),
            _equipment=equipment,
            _downtime=downtime,
        )
    except ValueError as exc:
        _error_block(
            gap, markdown_safe_tildes(exc), text="GAP 을 그리지 못했습니다", tab=GAP_TAB_PATH
        )
        gap.blocks[f"{GAP}.process"] = stopped_row
        return gap

    free_downtime = downtime.iloc[0:0]

    def counterfactual() -> pd.DataFrame:
        return get_equipment_lifecycle_spans(
            equipment_span_cache_key(
                equipment=equipment,
                downtime=free_downtime,
                start_date=span_start,
                end_date=span_end,
            ),
            _equipment=equipment,
            _downtime=free_downtime,
        )

    ratios = {
        str(unit).strip(): float(ratio)
        for unit, ratio in zip(
            equipment.get(EQUIPMENT_ID_COLUMN, []), equipment.get("환산비", []), strict=False
        )
        if pd.notna(ratio)
    }
    opened.extra.update({"ratios": ratios, "downtime": downtime, "cutoff": stored_cutoff})

    # ---- 패널 몸
    cutoff = stored_cutoff
    if cutoff.empty:
        _line(gap, NO_CUTOFF_LINE, NO_CUTOFF_HELP)
        return gap
    if not months:
        _line(gap, NO_MONTHS_LINE)
        return gap

    required = span_date_range(months, cutoff)
    late = (required[0], span_start) if required is not None and required[0] < span_start else None
    gap.notes.append(_late_start_note(opened, late))
    static_available = static_source["available"]
    static = pd.DataFrame() if static_available is None else static_available
    owned = pd.DataFrame() if static_source["owned"] is None else static_source["owned"]
    lent = pd.DataFrame() if static_source["lent"] is None else static_source["lent"]
    monthly_key = dynamic_monthly_cache_key(
        spans=spans, baseline=baseline, cutoff=cutoff, months=months, conversion_ratios=ratios
    )
    comparison_key = availability_comparison_cache_key(monthly_key, static=static)
    monthly, comparison = get_availability_comparison(
        comparison_key,
        _spans=spans,
        _baseline=baseline,
        _cutoff=cutoff,
        _static=static,
        _conversion_ratios=ratios,
    )
    gap.notes.append(_static_note(opened, static_source["error"], static_source["error_full"]))
    manual_cells = manual_downtime_key(manual.rows, months)
    gap.notes.extend(_unmatched_notes(opened, comparison.dynamic_only, comparison.static_only))
    gap.notes.extend(unit_notes(opened, equipment))
    gap.notes.append(_manual_note(manual_cells, months, opened))

    row: dict[str, Any] = {"result": ask.result, "marks": []}
    gap.blocks[f"{GAP}.row"] = row
    labels = opened.labels
    processes = set(comparison.rows["공정"].dropna().astype(str))
    known = processes | set(processes_in(spans, baseline))
    for frame in (cutoff, static):
        if "공정" in frame.columns:
            known |= set(frame["공정"].dropna().astype(str))
    process_format = labels.unique_format_func([ALL_PROCESSES, *known], reserved=(ALL_PROCESSES,))
    options = [ALL_PROCESSES, *sorted(processes, key=lambda name: (process_format(name), name))]
    selected = ask.process if ask.process in options else ALL_PROCESSES
    process = None if selected == ALL_PROCESSES else selected
    gap.blocks[f"{GAP}.process"] = process_row(
        options[1:],
        process_format,
        screen=SHARED_PROCESS_SCREEN,
        mode=SINGLE,
        selected=process,
        whole=ALL_PROCESSES,
    )

    if ask.result == RESULT_VIEWS[2]:
        checked = _cross_check(
            gap,
            opened,
            monthly,
            static,
            static_source,
            process,
            manual_cells,
            comparison_key,
            manual,
        )
        row["help"] = _cross_check_help(checked)
        return gap

    scope = (
        processes - (set(comparison.dynamic_only) | set(comparison.static_only))
        if process is None
        else {process}
    )
    if not scope:
        row["help"] = RESULT_VIEW_HELP
        _line(gap, NOTHING_LINE)
        return gap
    if not processes_in(spans, baseline):
        _line(gap, EMPTY_SCHEDULE_LINE)

    static_blocked = REASON_STATIC_UNREADABLE if static_available is None else None
    one_sided = _one_sided_reason(process, comparison, static_missing=static_blocked is not None)
    process_label = ALL_PROCESSES if process is None else labels.label(process)

    def sheet_for(free_spans: pd.DataFrame | None) -> tuple[Any, str]:
        free_key = (
            None
            if free_spans is None
            else dynamic_monthly_cache_key(
                spans=free_spans,
                baseline=baseline,
                cutoff=cutoff,
                months=months,
                conversion_ratios=ratios,
            )
        )
        key = availability_sheet_cache_key(
            monthly_key,
            free_key,
            static_owned=owned,
            static_lent=lent,
            static_available=static,
            manual_downtime=manual,
        )
        built = get_availability_sheet(
            key,
            _actual_monthly=monthly,
            _free_spans=free_spans,
            _baseline=baseline,
            _cutoff=cutoff,
            _conversion_ratios=ratios,
            _static_owned=owned,
            _static_lent=lent,
            _static_available=static,
        )
        return built, _digest(key)

    if ask.result == RESULT_VIEWS[0]:
        row["help"] = RESULT_VIEW_HELP
        if one_sided is not None:
            _line(gap, one_sided)
            return gap
        bare, _ = sheet_for(None)
        figure = figures.build_in_mode(
            picked,
            lambda: build_availability_gap_figure(
                sheet_view(bare, processes=scope, static_blocked=static_blocked)
            ),
        )
        gap.blocks[f"{GAP}.figure"] = figures.figure_payload(
            figure, mode=picked, config=_chart_config(hover_chart_config(), can_export)
        )
        return gap

    row["detail"] = ask.detail
    row["help"] = f"{RESULT_VIEW_HELP}\n\n{DETAIL_MODE_HELP}"
    if one_sided is not None:
        row["marks"].append(
            {"text": "한쪽 공정 · GAP 없음", "help": plain(f"{one_sided} 있는 쪽 값만 보입니다.")}
        )
    unit_card, chosen_units, applied, filter_text = _unit_filters(equipment, scope, ask)
    card["units"] = unit_card
    if chosen_units is not None:
        row["marks"].append(
            {
                "text": "호기 필터",
                "icon": "filter_alt",
                "help": " · ".join(applied)
                + f" — 호기 {len(chosen_units):,}개만 더합니다.\n\n"
                + UNIT_FILTER_HELP,
            }
        )
    if ask.detail == DETAIL_MODES[1]:
        if any(name in scope for name, _, _ in manual_cells):
            row["marks"].append(
                {
                    "text": "입력 비가동 · 이 목록에 없음",
                    "icon": "event_busy",
                    "help": MANUAL_LIST_HELP,
                }
            )
        unit_rows = _scoped_contributions(
            monthly_key, spans, baseline, cutoff, ratios, scope, chosen_units
        )
        if unit_rows.empty:
            _line(gap, NO_UNIT_ROWS_LINE)
            return gap
        from capa_simulation.components.availability_gap_panel import _CATEGORY_NAMES, _UNIT_DIGITS

        present = [name for name in _CATEGORY_NAMES if name in set(unit_rows["분류"].astype(str))]
        chosen = [name for name in ask.categories if name in present]
        card["categories"] = {
            "label": CATEGORY_LABEL,
            "placeholder": CATEGORY_PLACEHOLDER,
            "help": UNIT_LIST_HELP,
            "options": present,
            "picked": chosen,
        }
        rows = unit_rows.loc[unit_rows["분류"].isin(chosen)] if chosen else unit_rows
        table = _unit_table(rows, with_month=True)
        months_in = sorted(int(month) for month in rows["생산계획년월"].unique())
        stamp = f"{months_in[0]}_{months_in[-1]}" if months_in else "empty"
        heading = (
            *sheet_heading(opened, process_label, months, filter_text=filter_text),
            (CATEGORY_LABEL, " · ".join(chosen) or "전체"),
        )
        gap.units = UnitList(table=table, shown=labels.frame(table), stamp=stamp, heading=heading)
        unit_block = _table(table, labels, _UNIT_DIGITS)
        for line in unit_block["rows"]:
            for item in line:
                if item["value"] is None:
                    item["text"] = ""
        gap.blocks[f"{GAP}.units"] = unit_block
        if can_export:
            gap.blocks[f"{GAP}.units.files"] = {
                "csv": f"일정기준_가용대수_호기목록_{stamp}.csv",
                "xlsx": f"일정기준_가용대수_호기목록_{stamp}.xlsx",
            }
        return gap

    free_spans = counterfactual()
    free_key = dynamic_monthly_cache_key(
        spans=free_spans, baseline=baseline, cutoff=cutoff, months=months, conversion_ratios=ratios
    )
    if chosen_units is None:
        built, sheet_digest = sheet_for(free_spans)
        view = sheet_view(built, processes=scope, static_blocked=static_blocked)
    else:
        built = _unit_filtered_sheet(spans, free_spans, cutoff, months, ratios, chosen_units)
        sheet_digest = _digest((monthly_key, free_key, tuple(sorted(chosen_units)), "unit-filter"))
        if not set(built.dynamic_processes) & scope:
            _line(gap, NO_FILTERED_UNITS_LINE)
            return gap
        view = sheet_view(built, processes=scope, static_blocked=REASON_UNIT_FILTER)

    def contributions() -> tuple[pd.DataFrame, pd.DataFrame]:
        return (
            _scoped_contributions(
                monthly_key, spans, baseline, cutoff, ratios, scope, chosen_units
            ),
            _scoped_contributions(
                free_key, free_spans, baseline, cutoff, ratios, scope, chosen_units
            ),
        )

    fingerprint = _digest((process, tuple(months), sheet_digest))
    sheet = Sheet(
        view=view,
        sheet=built,
        process=process,
        process_label=process_label,
        scope=frozenset(scope),
        fingerprint=fingerprint,
        schedule_detail=_schedule_detail(
            process, cutoff, manual=chosen_units is None and _has_manual(view)
        ),
        contributions=contributions,
        unit_filtered=chosen_units is not None,
        heading=sheet_heading(opened, process_label, view.months, filter_text=filter_text),
    )
    gap.sheet = sheet
    stamp = f"{view.months[0]}_{view.months[-1]}"
    if can_export:
        row["files"] = {
            "csv": f"Static_대비_일정_시트_{stamp}.csv",
            "xlsx": f"Static_대비_일정_시트_{stamp}.xlsx",
        }
    cell: tuple[int, str] | None = None
    if (
        ask.cell is not None
        and ask.cell[0] == fingerprint
        and ask.cell[1] in view.months
        and ask.cell[2] in SHEET_ROWS
    ):
        cell = (ask.cell[1], ask.cell[2])

    def draw() -> Any:
        # 시트 그림은 셈 부호를 단 꼴(grid-28) — 지금 앱 그림
        # 함수(build_availability_sheet_canvas)와 같은 행 모델 · 그림 함수를 쓰고 행 모델에만
        # 덧칠한다(지금 앱 그림 · 시트 엑셀 · CSV 는 그대로).
        return signed_sheet_canvas(
            view=view,
            process_label=process_label,
            schedule_detail=sheet.schedule_detail,
            selected=cell,
            generation=0,
            scope=fingerprint,
        )

    canvas = figures.build_in_mode(picked, draw)
    count = len(view.months)
    gap.blocks[f"{GAP}.sheet.labels"] = figures.figure_payload(
        canvas.labels, mode=picked, config=_chart_config(static_chart_config(), can_export)
    )
    gap.blocks[f"{GAP}.sheet.months"] = figures.figure_payload(
        canvas.months, mode=picked, config=_chart_config(hover_chart_config(), can_export)
    )
    gap.blocks[f"{GAP}.sheet.frame"] = {
        "fingerprint": fingerprint,
        "months": [int(month) for month in view.months],
        "label_px": DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        "narrow_label_px": NARROW_LABEL_COLUMN_WIDTH_PX,
        "narrow_max": NARROW_VIEWPORT_MAX_PX,
        "month_px": tokens.MONTH_COLUMN_WIDTH_PX,
        "visible": min(max(count, 1), tokens.DASHBOARD_MONTH_SCROLL_THRESHOLD),
        "height": canvas.height,
        "scrollbar_px": tokens.SCROLLBAR_HEIGHT_PX,
        "cell": None if cell is None else [cell[0], cell[1]],
    }
    gap.blocks[f"{GAP}.evidence"] = _evidence(sheet, cell, opened, view.months)
    return gap


def sheet_sum_signs(rows: Sequence[Any], view: SheetView) -> None:
    """시트 행 모델에 셈 부호를 덧칠한다(grid-28 sheet-sum-signs (가)) — 세 묶음(Static · 기준정보 ·
    설비 일정 기준 · GAP) 가용 줄 이름을 「= 가용」 으로, 그 줄 칸은 화면에 적힌 두 자리 수로
    보유 + 대여를 다시 셈해 적힌 가용과 다르면(반올림) 값 앞 「≈」, 기준정보 가용 ≠ 보유 + 대여인 달
    (`view.mismatch` — Static 가용 칸은 이미 ⚠)은 GAP 가용 칸에도 ⚠(그 달 Static · GAP 은 「≈」 를
    두지 않음 — ⚠ 가 까닭). 설비 일정 기준 줄은 기준정보와 따로 셈하는 줄이라 그 달에도 「≈」 판정을
    그대로 한다. 값이 없는 칸(「—」)은 그대로. 풍선 · 줄 id 는 그대로다."""
    from capa_simulation.components.availability_sheet_canvas import sheet_value_text
    from capa_simulation.components.formula_text import APPROX, equals_mark, written_total
    from capa_simulation.components.month_sheet_canvas import EMPTY
    from capa_simulation.services.availability_sheet import (
        GAP_ROWS,
        ROW_GAP_AVAILABLE,
        ROW_SCHEDULE_AVAILABLE,
        ROW_STATIC_AVAILABLE,
        SCHEDULE_ROWS,
        STATIC_ROWS,
    )

    by_id = {row.row_id: row for row in rows}
    months = [int(month) for month in view.months]
    for owned_id, lent_id, available_id in (STATIC_ROWS, SCHEDULE_ROWS, GAP_ROWS):
        owned, lent, available = by_id[owned_id], by_id[lent_id], by_id[available_id]
        available.label = SHEET_SUM_LABEL
        for index, cell in available.cells.items():
            text = cell.text
            if not text or text == EMPTY:
                continue
            month = months[index] if index < len(months) else None
            # 원천 다른 달 — Static · GAP 만 ⚠ 로 가름(설비 일정 기준은 아래 「≈」 판정으로 흐름).
            static_side = available_id != ROW_SCHEDULE_AVAILABLE
            if static_side and month is not None and month in view.mismatch:
                if available_id == ROW_GAP_AVAILABLE and not text.endswith(" ⚠"):
                    cell.text = f"{text} ⚠"
                continue
            if available_id == ROW_STATIC_AVAILABLE and text.endswith(" ⚠"):
                continue
            owned_cell, lent_cell = owned.cells.get(index), lent.cells.get(index)
            if owned_cell is None or lent_cell is None:
                continue
            total = written_total(owned_cell.text, lent_cell.text)
            if total is None:
                continue
            if equals_mark(text, sheet_value_text(available_id, total)) == APPROX:
                cell.text = f"{APPROX} {text}"


def signed_sheet_canvas(
    *,
    view: SheetView,
    process_label: str,
    schedule_detail: str,
    selected: tuple[int, str] | None,
    generation: int,
    scope: str,
) -> Any:
    """셈 부호를 단 시트 그림 한 쌍(grid-28) — 지금 앱 그림 함수 `build_availability_sheet_canvas`
    를 그대로 부르고 행 모델 갈고리(`rows_hook`)로 `sheet_sum_signs` 덧칠만 얹는다. 쌓기 · 라벨 ·
    월 Figure · 배치 비움 · 고르지 않은 칸 불투명은 그 함수 몫이라 월 시트 엔진을 직접 부르지
    않는다(엔진 `month_figure` 를 쓰는 곳은 지금 앱 셋 그대로)."""
    from capa_simulation.components.availability_sheet_canvas import (
        build_availability_sheet_canvas,
    )

    def signs(rows: list[Any]) -> None:
        sheet_sum_signs(rows, view)

    return build_availability_sheet_canvas(
        view=view,
        process_label=process_label,
        schedule_detail=schedule_detail,
        selected=selected,
        generation=generation,
        scope=scope,
        rows_hook=signs,
    )


def _chart_config(config: Mapping[str, Any], can_export: bool) -> dict[str, Any]:
    """`grade_ui.chart_config("equipment.export", …)` — 내려받기 등급 밖이면 그림 막대를 걷는다."""
    out = dict(config)
    if not can_export:
        out["displayModeBar"] = False
    return out


def _cross_check(
    gap: Gap,
    opened: Opened,
    monthly: pd.DataFrame,
    static: pd.DataFrame,
    source: Mapping[str, Any],
    process: str | None,
    manual_cells: Sequence[tuple[str, int, float]],
    comparison_key: Any,
    manual: Any,
) -> tuple[int, ...]:
    """패널 `_render_securement_cross_check` — 맞대어 본 달을 돌려준다."""
    from capa_simulation.components.availability_gap_panel import _CROSS_CHECK_HEADERS
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        NO_DEMAND_MESSAGE,
        bootstrap_error_message,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.simulation_cache import (
        get_securement_cross_check,
        securement_cross_check_cache_key,
    )

    required = source["required"]
    key = source["required_key"]
    if required is None:
        _error_block(gap, "소요대수를 읽지 못해 확보율을 맞댈 수 없습니다.")
        return ()
    try:
        result = get_securement_cross_check(
            securement_cross_check_cache_key(comparison_key, key, manual_downtime=manual),
            _monthly=monthly,
            _static=static,
            _required_equipment=required,
        )
    except BOOTSTRAP_ERRORS as exc:
        _error_block(
            gap,
            f"확보율을 맞대지 못했습니다 — {bootstrap_error_message(exc)}",
            text="확보율을 맞대지 못했습니다",
        )
        return ()
    if not result.has_demand:
        no_demand = source["no_demand"]
        _line(gap, NO_DEMAND_MESSAGE if no_demand is None else no_demand())
        return ()
    check = result.check
    if check is None:
        _line(gap, "Static 가용대수가 없어 맞댈 대상이 없습니다.")
        return ()
    if process is not None and process in check.dynamic_only_processes:
        _line(gap, f"{quoted(process)} 공정은 기준정보(Static)에 없어 확보율을 맞대지 않습니다.")
        return tuple(check.months)
    rows = check.rows
    if process is not None:
        rows = rows.loc[rows["공정"] == process]
    compared = rows.loc[~rows["Static대체"]]
    if compared.empty:
        _line(gap, "아직 맞대어 볼 수 있는 공정이 없습니다.")
        return tuple(check.months)
    display = compared.loc[
        :,
        [
            "생산계획년월",
            "공정",
            "소요대수",
            "Static가용대수",
            "Dynamic가용대수",
            "Static확보율",
            "Dynamic확보율",
            "확보율차이",
        ],
    ].copy()
    display["생산계획년월"] = display["생산계획년월"].map(lambda month: month_label(int(month)))
    display = display.rename(columns=_CROSS_CHECK_HEADERS).round(3)
    display["확보율차이"] = ((display["일정기준확보율"] - display["Static확보율"]) * 100).round(1)
    shown = opened.labels.frame(display)
    texts = cross_check_texts()
    gap.blocks[f"{GAP}.check"] = frame_table(shown, texts=texts, numeric=list(texts))
    return tuple(check.months)


def cross_check_texts() -> dict[str, Callable[[Any], str]]:
    """확보율 교차검증 표 칸의 보이는 글. 두 확보율은 지금 `percent_table` 의 Styler 글
    (`percent_cell_text` — 소수 첫째 자리 고정 · 천 단위 쉼표 · 반은 0 에서 먼 쪽)이고, 차이는 지금
    칸 설정 꼴 `%+.1f%%`(Streamlit 수 칸 sprintf-js — 쉼표 없음, 0 이상이면 −0 도 「+」, 반은 0 에서
    먼 쪽 — JS toFixed)다."""
    from decimal import ROUND_HALF_UP, Decimal
    from functools import partial

    from capa_simulation.components.availability_gap_panel import _CROSS_CHECK_DIGITS
    from capa_simulation.components.percent_cells import percent_cell_text

    def signed(value: Any) -> str:
        if value is None or value != value:
            return ""
        number = float(value)
        body = Decimal(abs(number)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{'+' if number >= 0 else '-'}{body:f}%"

    texts: dict[str, Callable[[Any], str]] = {
        name: partial(percent_cell_text, digits=digits)
        for name, digits in _CROSS_CHECK_DIGITS.items()
    }
    texts["확보율차이"] = signed
    return texts


# --------------------------------------------------------------------------- 묶음 · 파일
def gap_view(query: Mapping[str, str]) -> dict[str, Any]:
    opened = open_view(query)
    mode = "dark" if query.get("theme") == "dark" else "light"
    gap = build(opened, query, mode)
    blocks = dict(gap.blocks)
    blocks[f"{GAP}.alerts"] = {"items": gap.notes}
    from capa_simulation.api.available_equipment_view import _meta

    return {"blocks": blocks, "meta": _meta(opened)}


def sheet_csv(sheet: Sheet) -> bytes:
    """패널 `_sheet_csv` — 원본 공정명(전체 합계), 그룹 · 항목 · YYYYMM…. 반올림 없음."""
    import pandas as pd

    from capa_simulation.services.availability_sheet import ROW_GROUPS, ROW_ITEMS, SHEET_ROWS
    from capa_simulation.services.excel_csv import excel_csv_bytes

    rows = []
    for row in SHEET_ROWS:
        record: dict[str, object] = {
            "공정": sheet.process if sheet.process is not None else ALL_PROCESSES,
            "그룹": ROW_GROUPS[row],
            "항목": ROW_ITEMS[row],
        }
        for month in sheet.view.months:
            record[str(month)] = sheet.view.value(row, month)
        rows.append(record)
    return excel_csv_bytes(pd.DataFrame(rows))


def gap_file(query: Mapping[str, str], name: str) -> tuple[str, bytes, str]:
    """시트 · 호기 목록 내려받기 — 내려받기 등급만(지금 메뉴를 그리지 않는 등급 밖은 403)."""
    from capa_simulation.api.write_gate import screen_refusal
    from capa_simulation.services.excel_csv import excel_csv_bytes

    if name not in FILE_NAMES:
        raise ViewError(404, "not_found", "없는 파일입니다.")
    # 지금 화면은 메뉴를 그리지 않는 것으로만 막는다(길 줄이기). 창구는 바로 부를 수 있어
    # 메뉴와 같은 화면 판정을 한 번 더 보고, 실제 등급으로도 막힌 읽기는 감사 한 줄을 남긴다(12-02
    # 끝 검토 R6). 「이 등급으로 보기」(R4)로만 막혔으면 줄 없이 보는 등급의 글이다.
    refused = screen_refusal("equipment.export")
    if refused is not None:
        raise ViewError(403, *refused)
    opened = open_view(query)
    if name.startswith("sheet."):
        query = {**query, "result": RESULT_VIEWS[1], "detail": DETAIL_MODES[0]}
    else:
        query = {**query, "result": RESULT_VIEWS[1], "detail": DETAIL_MODES[1]}
    gap = build(opened, query, "light")
    xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    csv = "text/csv; charset=utf-8"
    if name.startswith("sheet."):
        sheet = gap.sheet
        if sheet is None:
            raise ViewError(409, "no_sheet", "그릴 시트가 없습니다.")
        stamp = f"{sheet.view.months[0]}_{sheet.view.months[-1]}"
        if name == "sheet.csv":
            return f"Static_대비_일정_시트_{stamp}.csv", sheet_csv(sheet), csv
        from capa_simulation.components.availability_sheet_workbook import (
            GapWorkbookRequest,
            availability_sheet_workbook,
        )
        from capa_simulation.design import theme

        request = GapWorkbookRequest(
            view=sheet.view,
            process_label=sheet.process_label,
            schedule_detail=sheet.schedule_detail,
            heading=sheet.heading,
        )
        with theme.pinned_mode("light"):
            body = availability_sheet_workbook(request)
        return f"Static_대비_일정_시트_{stamp}.xlsx", body, xlsx
    units = gap.units
    if units is None:
        raise ViewError(409, "no_units", "내려받을 호기 목록이 없습니다.")
    if name == "units.csv":
        return (
            f"일정기준_가용대수_호기목록_{units.stamp}.csv",
            excel_csv_bytes(units.table),
            csv,
        )
    from capa_simulation.components.availability_gap_panel import _UNIT_DIGITS
    from capa_simulation.components.availability_sheet_workbook import (
        UnitListWorkbookRequest,
        unit_list_workbook,
    )

    request_units = UnitListWorkbookRequest(
        table=units.shown,
        digits={
            column: _UNIT_DIGITS[column] for column in units.table.columns if column in _UNIT_DIGITS
        },
        heading=units.heading,
    )
    return f"일정기준_가용대수_호기목록_{units.stamp}.xlsx", unit_list_workbook(request_units), xlsx


# --------------------------------------------------------------------------- 창구
async def gap_route(request: Request) -> JSONResponse:
    """GET /views/available-equipment/gap — 「Static 대비 일정」 탭 덩이 · 알림."""
    from capa_simulation.api.available_equipment_view import (
        EquipmentUnreadable,
        _refuse,
        _reply,
        unreadable_meta,
    )

    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(gap_view, query))
    except ViewError as error:
        return _refuse(error)
    except EquipmentUnreadable as unreadable:
        # 설비 DB 를 읽지 못한 회차 — 화면 값 창구가 「데이터 Error」 자리 · EQ-09 로 알리고 탭을
        # 내린다. 기억한 탭이 이 탭이라 같이 뜬 이 요청은 빈 덩이로(콘솔 · 둘째 알림 없이).
        return _reply({"blocks": {}, "meta": unreadable_meta(unreadable)})


async def gap_file_route(request: Request) -> Response:
    """GET /views/available-equipment/gap/{sheet,units}.{csv,xlsx} — 같은 질의의 시트 ·
    호기 목록."""
    from urllib.parse import quote

    from capa_simulation.api.available_equipment_view import _refuse

    name = str(request.path_params.get("name", ""))
    query = dict(request.query_params)
    try:
        file_name, body, media = await run_in_threadpool(gap_file, query, name)
    except ViewError as error:
        return _refuse(error)
    return Response(
        body,
        media_type=media,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(file_name)}"},
    )


ROUTES: Final[tuple[Route, ...]] = (
    Route(GAP_PATH, gap_route, methods=["GET"]),
    Route(GAP_FILE_PATH, gap_file_route, methods=["GET"]),
)

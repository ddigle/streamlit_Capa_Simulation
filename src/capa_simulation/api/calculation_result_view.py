# Purpose: 산출 결과 화면 값 묶음(탭 셋 덩이)과 CSV · 시트 엑셀을 세션 없이 지금 계산 함수로 짓는다.

"""산출 결과 창구 몫(`GET /api/v1/views/calculation-result/<탭>` · `….csv` · `….xlsx`).

화면이 그리는 덩이는 지문 등록표(`scripts/fp_registry.json`)의 id 그대로다 — 새 화면은 덩이를
그리기만 하고(결정 4), 지문 대조는 같은 덩이를 지금 앱 화면과 견준다.

**계산 차례는 지금 화면(`app_pages/calculation_result.py`)과 같다** — 유효 기간(`RQ_REQB`) → 결과 키
→ 요약 캐시(멈춤이면 「계산 멈춤」) → 판정 기준 → 공정 선택지(표시순서) · 계산 밖 표지 → 열린 탭의
표 · 알림 · 파일. 화면 파일은 import 하면 화면을 그려 부를 수 없어, 화면 쪽 규칙(칸 고르기 · 거름 ·
머리 값 · 파일 이름)과 글은 여기 한 벌을 더 두고 `tests/test_web_calculation_result.py` 가 화면
파일의 같은 함수 · 글과 묶는다(보일 값 떼기 — 아침 물음 m3 「ㄴ」 이 정해지면 한 벌로 합친다).

- **탭마다 창구 하나**(`unit-capacity` · `required` · `securement`) — 지금 화면처럼 열린 탭의 몫만
  짓는다. 세 창구 모두 공통 덩이(제목 · 조회 조건 줄 · 계산 밖 표지 · 멈춤)를 함께 싣는다.
- **알림**은 지금 함수(`render_capacity_assumption_notice` · `alert_capacity_exclusions` ·
  `alert_uncounted_demand`)를 그대로 부르고 표지만 받는다(`alert_capture`). 소요대수 제외 목록
  셋 · 계획 쪽 둘은 세션 칸 없는 쌍둥이(`api/exclusion_lists`)로 짓는다. 범위 이름표 · 파일 고침
  꼬리는 세션 대신 계산 대상에서 짓는다.
- **공용 공정 칸**은 질의 `process`(여러 번 — 원본 이름) · `origin`(값을 보낸 화면 이름)이다.
  화면이 거는 공정은 「이 화면 선택지에 있는 것」 만이다(`shared_process.applied` 와 같은 규칙).
- **소요대수 표 조건 카드 거름**은 질의 `f.<칸 이름>`(여러 번)이다. 선택지에 없는 값은 버린다
  (`prune_list_selection` 과 같다).
- 「표시 범위」(소요대수 상세 60줄씩)는 질의 `page`(0 부터)다. 파일에는 거른 줄 전부가 든다.

히트맵은 이 묶음에 싣지 않는다 — 접힌 상자를 펼 때 화면이 그림 창구(`figures.HEATMAP_PATH`)를
부른다(지금 화면도 펼친 상자 안에만 그린다).

계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import datetime
import logging
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final, Literal

from capa_simulation.api import alert_capture, month_table
from capa_simulation.api.calc_entry import CalcSource

if TYPE_CHECKING:
    import pandas as pd

# 처리 못 한 오류의 원문은 서버 로그로(`unhandled_blocks` — host.UnhandledGate 와 같은 줄).
_LOGGER = logging.getLogger(__name__)

VIEW: Final = "calculation_result"
TITLE: Final = "산출 결과"
# 탭(아이콘 이름 · 탭 글) — 지금 화면 `TAB_NAMES` 와 같은 차례(시험이 묶는다).
TABS: Final[tuple[tuple[str, str], ...]] = (
    ("insights", "대당 Capa"),
    ("precision_manufacturing", "소요대수"),
    ("monitoring", "확보율"),
)
UNIT_CAPACITY_TAB: Final = "대당 Capa"
REQUIRED_TAB: Final = "소요대수"
AVAILABILITY_TAB: Final = "확보율"
TabName = Literal["unit-capacity", "required", "securement"]
TAB_SLUGS: Final[dict[str, str]] = {
    "unit-capacity": UNIT_CAPACITY_TAB,
    "required": REQUIRED_TAB,
    "securement": AVAILABILITY_TAB,
}
# 공용 공정 칸의 출처 이름(다른 화면 칩 · 이름 줄의 「산출 결과 에서」).
SCREEN: Final = "산출 결과"
CARD_LABEL: Final = "표 조건"
CARD_ICON: Final = "filter_alt"
# 화면 글 — `app_pages/calculation_result.py` 와 같은 값(시험이 묶는다).
STEP_VIEW_EMPTY: Final = "STEP별로 그릴 공정이 없습니다."
STEP_VIEW_PROCESS_EMPTY: Final = "공정을 선택하세요"
VIEW_MODE_HELP: Final = (
    "공정별은 공정 단위 대당 Capa(집계 수준으로 나눠 봄), STEP별은 MCP_SEQ · STEP_SEQ 경로마다 "
    "한 줄이라 조회 조건 「공정」 에서 고른 공정만 그립니다."
)
LEVEL_LOCKED_HELP: Final = "STEP별은 경로마다 한 줄이라 집계 수준을 쓰지 않습니다."
CAPACITY_LEVEL_LABELS: Final[dict[str, str]] = {
    "공정": "공정",
    "양산구분": "양산",
    "제품정보": "제품",
    "Stack": "Stack",
    "WF 구분": "WF 속성",
}
VIEW_MODES: Final = ("공정별", "STEP별")
EMPTY_DEMAND_MESSAGE: Final = "선택 범위에 소요대수 산출 기준이 없습니다."
REQUIRED_PAGE_SIZE: Final = 60
REQUIRED_SUMMARY_DIMENSIONS: Final = ("Area_Name", "공정")
ERROR_CODE: Final = "ST-20"
PROCESS_COLUMN: Final = "공정"
DETAIL_LABEL: Final = "상세"
HEATMAP_LABEL: Final = "히트맵"
# 「표시 범위」 칸 이름(지금 표 `render_hierarchical_monthly_table` — 이름은 숨김) · 여러 고름
# 「전체」 자리 글(`render_column_filter_controls`) · Streamlit 1.63 여러 고름의 모두 고름 줄.
PAGE_LABEL: Final = "표시 범위"
FILTER_PLACEHOLDER: Final = "전체"
SELECT_ALL_LABEL: Final = "Select all"
# 공용 공정 팝업 · 판의 글(`components/process_field_assets/process_field.html` · `.js` 와 같다 —
# 시험이 묶는다).
PICKER_TEXTS: Final[dict[str, str]] = {
    "search": "찾기",
    "search_label": "공정 찾기",
    "all": "전체",
    "apply": "적용",
    "none": "찾는 공정이 없습니다",
    "count": "선택 {n} / {total}",
}
CSV_MIME: Final = "text/csv"
XLSX_MIME: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# --------------------------------------------------------------------------- 공통 몫
@dataclass(frozen=True)
class Scope:
    """상태 알림 범위 — `state_alerts.AlertScope` 와 같은 꼴(이름표는 계산 대상 값)."""

    scope: dict[str, object]
    label: str


@dataclass(frozen=True)
class Context:
    """세 탭이 함께 쓰는 한 번의 계산 문맥(지금 화면의 `try` 앞머리)."""

    source: CalcSource
    selected: tuple[int, int]
    labels: Any
    start: int = 0
    end: int = 0
    key: Any = None
    display_order: Any = None
    display_key: str = ""
    summary: Any = None
    thresholds: Any = None
    process_options: tuple[str, ...] = ()
    outside: Any = None
    error: str | None = None
    stage: str | None = None
    alert: dict[str, Any] | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def tables(self) -> Mapping[str, pd.DataFrame]:
        return self.source.active["tables"]  # type: ignore[no-any-return]

    @property
    def references(self) -> dict[str, pd.DataFrame]:
        return dict(self.source.reference_tables)


def _scope(source: CalcSource, period: tuple[int, int] | None) -> Scope:
    """`state_alerts.simulation_scope` 와 같은 꼴 — 이름표는 세션 대신 계산 대상에서."""
    from capa_simulation.components.state_alerts import FULL_PERIOD_LABEL, UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = source.content_token
    scope: dict[str, object] = {"token": token}
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    if period is not None:
        scope["period"] = [int(period[0]), int(period[1])]
        parts.append(f"{month_label(int(period[0]))}–{month_label(int(period[1]))}")
    else:
        parts.append(FULL_PERIOD_LABEL)
    return Scope(scope, " · ".join(parts))


def _alert_scope(scope: Scope) -> Any:
    from capa_simulation.components.state_alerts import AlertScope

    return AlertScope(scope.scope, scope.label)


def _unsaved(source: CalcSource) -> bool:
    from capa_simulation.scenario_state import is_pristine_content_token

    return not is_pristine_content_token(source.content_token)


def file_name(source: CalcSource, name: str) -> str:
    """`edit_file_tail.edited_file_name` 과 같다 — 고침 꼬리는 세션 대신 계산 대상(편집본이면)."""
    from capa_simulation.components.edit_file_tail import with_unsaved_tail

    return with_unsaved_tail(name) if _unsaved(source) else name


def stop_note(message: str, *, stop: Any = None, tab: str = "") -> dict[str, Any]:
    """「데이터 Error」 마크 자리의 ST-20 알림(`data_error_note` — 그리지 않음)."""
    from capa_simulation.components.data_error_mark import data_error_note

    with alert_capture.captured(TITLE, VIEW):
        note = dict(
            data_error_note(
                message,
                code=ERROR_CODE,
                tab=tab,
                text=None if stop is None else stop.text,
                goto=None if stop is None else stop.goto,
            )
        )
    if not note.get("page"):
        note["page"], note["href"] = TITLE, VIEW
    return note


def open_context(source: CalcSource, selected: tuple[int, int]) -> Context:
    """지금 화면 앞머리와 같은 차례로 공통 몫을 짓는다. 멈추면 `error` · `alert`(ST-20)."""
    import pandas as pd

    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components.outside_calculation_mark import outside_calculation_mark
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        bootstrap_error_message,
        calculation_stop_notice,
    )
    from capa_simulation.persistence.cache import (
        load_global_route_load_exceptions,
        load_global_securement_threshold,
    )
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_UNIT_CAPACITY
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.simulation_cache import (
        display_order_digest,
        get_display_ordered_values,
        get_prepared_display_order,
        get_scenario_result_summary,
        get_unimplemented_basis_processes,
        scenario_cache_key,
    )

    database = source.database
    labels = process_labels(database)
    tables = source.active["tables"]
    references = dict(source.reference_tables)
    stage = "unavailable"
    start = end = 0
    try:
        display_order = get_prepared_display_order(references["RQ_DISPLAY_ORDER"])
        first, last = available_month_range(tables["RQ_REQB"], "RQ_REQB")
        start, end = max(selected[0], first), min(selected[1], last)
        if start > end:
            raise ValueError(
                f"{EMPTY_DEMAND_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
            )
        stage = "applied"
        route = load_global_route_load_exceptions(database)
        key = scenario_cache_key(
            source.reference_version, source.active, start, end, route_exceptions=route.declaration
        )
        display_key = display_order_digest(references["RQ_DISPLAY_ORDER"])
        try:
            summary = get_scenario_result_summary(
                key, _scenario_tables=tables, _reference_tables=references
            )
        except ValueError:
            # `stop_calculation_on_error` — 시나리오 계산이 멈추면 「✓ 적용」 을 거둔다.
            stage = "stopped"
            raise
        thresholds = load_global_securement_threshold(database).thresholds
    except BOOTSTRAP_ERRORS as exc:
        stop = calculation_stop_notice(exc, labels=labels)
        message = bootstrap_error_message(exc, labels=labels) if stop is None else stop.message
        return Context(
            source,
            selected,
            labels,
            start=start,
            end=end,
            error=message,
            stage=stage,
            alert=stop_note(message, stop=stop),
        )
    options = get_display_ordered_values(
        summary.processes,
        display_key,
        PAGE_CALCULATION,
        TAB_UNIT_CAPACITY,
        _display_order=display_order,
    )
    outside_processes = get_unimplemented_basis_processes(
        source.content_token, start, end, _reqb=tables["RQ_REQB"]
    )
    outside = outside_calculation_mark(
        outside_processes,
        label=labels.label,
        order=(
            get_display_ordered_values(
                pd.DataFrame({"공정": [item.process for item in outside_processes]}),
                display_key,
                PAGE_CALCULATION,
                TAB_UNIT_CAPACITY,
                _display_order=display_order,
            )
            if outside_processes
            else ()
        ),
    )
    return Context(
        source,
        selected,
        labels,
        start=start,
        end=end,
        key=key,
        display_order=display_order,
        display_key=display_key,
        summary=summary,
        thresholds=thresholds,
        process_options=tuple(str(name) for name in options),
        outside=outside,
    )


def applied(shared: Sequence[str], options: Sequence[object]) -> list[str]:
    """`shared_process.applied` 와 같다 — 공용 값 가운데 이 화면 선택지에 있는 것(선택지 차례)."""
    held = {str(value) for value in shared}
    return [text for text in dict.fromkeys(str(option) for option in options) if text in held]


def missing(shared: Sequence[str], options: Sequence[object]) -> list[str]:
    """`shared_process.missing` 과 같다 — 공용 값 가운데 이 화면 선택지에 없는 것(고른 차례)."""
    allowed = {str(option) for option in options}
    return [str(value) for value in shared if str(value) not in allowed]


def process_row(
    options: Sequence[str],
    hits: Sequence[str],
    labels: Any,
    *,
    shared: Sequence[str] = (),
    origin: str | None = None,
    empty: str | None = None,
    stopped: str | None = None,
) -> dict[str, Any]:
    """조회 조건 패널의 공용 공정 줄(`process_field.render_process_filter` 와 같은 글)."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.process_field import (
        FIELD_LABEL,
        filter_help,
        filter_value,
        origin_status,
    )

    choices = tuple(dict.fromkeys(str(option) for option in options))
    text: Callable[[object], str] = (
        labels.unique_format_func(list(choices)) if labels and choices else str
    )
    if stopped is not None:
        return {
            "slug": "process",
            "name": FIELD_LABEL,
            "screen": SCREEN,
            "status": None,
            "value": stopped,
            "markdown": stopped,
            "icon": "filter_alt",
            "pending": False,
            "disabled": True,
            "accent": False,
            "help": None,
            "options": [],
            "texts": [],
            "selected": [],
        }
    gone = missing(shared, choices)
    source_name = origin if hits and origin and origin != SCREEN else None
    status = origin_status(source_name)
    markdown = filter_value(hits, choices, text, empty=empty)
    plain = markdown if not hits else _first_and_rest([text(value) for value in hits])
    return {
        "slug": "process",
        "name": FIELD_LABEL,
        "screen": SCREEN,
        "status": None if status is None else {"text": status},
        "value": plain,
        "markdown": markdown,
        "icon": "filter_alt_off" if gone and not hits else "filter_alt",
        "pending": False,
        "disabled": not choices,
        "accent": bool(hits),
        # 풍선 — 둘 이상 걸렸으면 전체 목록(`filter_help` 와 같은 갈래 · 평문).
        "help": (
            " · ".join(text(value) for value in hits)
            if filter_help(hits, lambda value: literal_markdown(text(value)))
            else None
        ),
        "options": list(choices),
        "texts": [text(option) for option in choices],
        "selected": list(hits),
        "missing": gone,
    }


def _first_and_rest(names: Sequence[str]) -> str:
    from capa_simulation.components.process_field import first_and_rest

    return first_and_rest(list(names))


def conditions_block(ctx: Context, process: dict[str, Any] | None) -> dict[str, Any]:
    """조회 조건 줄(시나리오 · 조회기간 + 공용 공정) — 「✓ 적용」 표지는 이 계산의 유효 기간."""
    from capa_simulation.api.shell_status import conditions

    if ctx.error is None or ctx.stage == "applied":
        period = ("applied", ctx.start, ctx.end)
    else:
        period = (ctx.stage or "stopped", *ctx.selected)
    out = conditions(ctx.source, ctx.selected, period=period)  # type: ignore[arg-type]
    if process is not None:
        out["rows"].append(process)
        out["items"].extend(
            [
                process["name"],
                *([process["status"]["text"]] if process["status"] else []),
                process["markdown"],
            ]
        )
    return out


def texts_block() -> dict[str, Any]:
    """화면 부품 글(단추 · 칸 이름) — 지금 화면 조각의 상수 그대로(결정 4 — 글은 파이썬)."""
    from capa_simulation.api.react_words import CSV_DOWNLOAD_LABEL, CSV_MENU_ITEM_LABEL
    from capa_simulation.components.process_field import FIELD_LABEL
    from capa_simulation.components.table_toolbar import DOWNLOAD_MENU_LABEL, SHEET_XLSX_LABEL

    return {
        "download": DOWNLOAD_MENU_LABEL,
        "csv": CSV_DOWNLOAD_LABEL,
        "csv_menu": CSV_MENU_ITEM_LABEL,
        "sheet": SHEET_XLSX_LABEL,
        "page": PAGE_LABEL,
        "placeholder": FILTER_PLACEHOLDER,
        "select_all": SELECT_ALL_LABEL,
        "heatmap": HEATMAP_LABEL,
        "picker": {"title": FIELD_LABEL, "icon": "filter_alt", **PICKER_TEXTS},
    }


def _tabs_block(tab: str) -> dict[str, Any]:
    return {
        "items": [label for _icon, label in TABS],
        "icons": [icon for icon, _label in TABS],
        "slugs": list(TAB_SLUGS),
        "open": tab,
    }


def _common(ctx: Context, tab: str, process: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    out[f"{VIEW}/tabs"] = _tabs_block(tab)
    out[f"{VIEW}/texts"] = texts_block()
    out[f"{VIEW}/conditions"] = conditions_block(ctx, process)
    if ctx.outside is not None:
        out[f"{VIEW}/outside"] = {
            "items": [ctx.outside.caption],
            "caption": ctx.outside.caption,
            "help": ctx.outside.help,
        }
    return out


def _error_block(message: str) -> dict[str, Any]:
    """자리에는 「데이터 Error」 마크(빈 상태 글이면 회색 한 줄)만 — 글은 ST-20 알림으로 간다."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(message)
    return {
        "code": ERROR_CODE,
        "message": message,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }


def stopped_blocks(ctx: Context, tab: str) -> dict[str, Any]:
    """공통 몫이 멈춘 회차 — 세 탭에 같은 마크, 잠긴 공정 줄, ST-20 알림 한 번(지금 화면)."""
    from capa_simulation.page_bootstrap import stopped_field_value

    assert ctx.error is not None
    out = _common(ctx, tab, process_row((), (), ctx.labels, stopped=stopped_field_value(ctx.error)))
    out[f"{VIEW}/error"] = _error_block(ctx.error)
    out[f"{VIEW}@{tab}/alerts"] = {"items": [ctx.alert] if ctx.alert else []}
    return out


def no_revision_blocks(database: str, selected: tuple[int, int], tab: str) -> dict[str, Any]:
    """공식버전이 없는 장면 — 빈 상태 회색 줄 · SC-01 · 잠긴 공정 줄(지금 화면의 멈춤 갈래)."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import bootstrap_error_message, stopped_field_value

    labels = process_labels(database)
    message = bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=labels)
    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    out[f"{VIEW}/tabs"] = _tabs_block(tab)
    out[f"{VIEW}/texts"] = texts_block()
    row = process_row((), (), labels, stopped=stopped_field_value(message))
    block = conditions(None, selected, period=("selected", *selected))
    block["rows"].append(row)
    block["items"].extend([row["name"], row["markdown"]])
    out[f"{VIEW}/conditions"] = block
    out[f"{VIEW}/error"] = _error_block(message)
    out[f"{VIEW}@{tab}/alerts"] = {"items": [stop_note(message)]}
    return out


def _heading(title: str, ctx: Context, files: Mapping[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {"items": [title], "title": title, "files": dict(files)}
    if ctx.outside is not None:
        out["items"].append(ctx.outside.caption)
        out["caption"], out["help"] = ctx.outside.caption, ctx.outside.help
    return out


def _header_top(source: CalcSource) -> str:
    from capa_simulation.api.shell_status import header

    return header(source)["top"]


def period_rows(ctx: Context) -> tuple[tuple[str, str], ...]:
    """`sheet_download.scenario_period_rows` 와 같다 — 시나리오 줄은 머리 띠 위 줄 함수."""
    from capa_simulation.services.month_columns import month_label

    chosen = f"{month_label(ctx.selected[0])}–{month_label(ctx.selected[1])}"
    effective = f"{month_label(ctx.start)}–{month_label(ctx.end)}"
    period = chosen if chosen == effective else f"{chosen} · 적용 {effective}"
    return (("시나리오", _header_top(ctx.source)), ("조회기간", period))


def _filtered_rows(data: pd.DataFrame, selections: Mapping[str, Sequence[Any]]) -> pd.DataFrame:
    """`column_filter._filtered_rows` 와 같다 — 빈 선택은 전체, 다 남으면 원본 사본."""
    filtered = data
    for column, selected in selections.items():
        if selected:
            filtered = filtered.loc[filtered[column].isin(list(selected))]
    if len(filtered) == len(data):
        return data.copy()
    return filtered.copy()


# --------------------------------------------------------------------------- 파일 바이트
def capacity_csv(table: pd.DataFrame, classification_columns: Sequence[str]) -> bytes:
    """`_capacity_csv` 와 같다 — 대당 Capa 내려받기 CSV(소수 없이)."""
    from capa_simulation.components.hierarchical_monthly_table import (
        build_hierarchical_monthly_export,
    )
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.excel_csv import excel_csv_bytes

    export = build_hierarchical_monthly_export(
        table,
        classification_columns=list(classification_columns),
        column_labels=COLUMN_LABELS,
        decimal_places=0,
    )
    return excel_csv_bytes(export, float_format="%.0f")


def securement_csv(table: pd.DataFrame) -> bytes:
    """`_securement_csv` 와 같다 — 확보율 CSV(백분율 소수 둘째 자리 꼴)."""
    from capa_simulation.components.hierarchical_monthly_table import (
        build_hierarchical_monthly_export,
    )
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.excel_csv import excel_csv_bytes
    from capa_simulation.services.securement_rate import SECUREMENT_DIMENSIONS

    export = build_hierarchical_monthly_export(
        table,
        classification_columns=SECUREMENT_DIMENSIONS,
        column_labels=COLUMN_LABELS,
        decimal_places=2,
        value_format="percent",
    )
    return excel_csv_bytes(export)


def required_csv(table: pd.DataFrame, classification_columns: Sequence[str]) -> bytes:
    """`_required_export_csv` 와 같다 — 소요대수 CSV(소수 둘째 자리)."""
    from capa_simulation.components.hierarchical_monthly_table import (
        build_hierarchical_monthly_export,
    )
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.excel_csv import excel_csv_bytes

    export = build_hierarchical_monthly_export(
        table,
        classification_columns=list(classification_columns),
        column_labels=COLUMN_LABELS,
        decimal_places=2,
    )
    return excel_csv_bytes(export, float_format="%.2f")


def _workbook(
    *,
    sheet_name: str,
    title: str,
    data: pd.DataFrame,
    classes: Sequence[str],
    decimals: int,
    heading: tuple[tuple[str, str], ...],
    labels: Any,
) -> bytes:
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.components.monthly_table_workbook import (
        MonthlySheetRequest,
        monthly_table_workbook,
    )

    return monthly_table_workbook(
        MonthlySheetRequest(
            sheet_name=sheet_name,
            title=title,
            data=data,
            classification_columns=tuple(classes),
            column_labels=COLUMN_LABELS,
            decimal_places=decimals,
            heading=heading,
            value_labels=labels.value_labels(),
        )
    )


@dataclass(frozen=True)
class FileOut:
    """내려받을 파일 하나 — 이름 · 바이트 · 꼴."""

    name: str
    data: bytes
    media_type: str


# --------------------------------------------------------------------------- 대당 Capa
@dataclass(frozen=True)
class UnitCapacity:
    step_view: bool
    level: str
    level_label: str
    hits: list[str]
    table: pd.DataFrame | None
    classes: list[str]
    title: str
    file_stem: str
    heading: tuple[tuple[str, str], ...]


def parse_level(label: str | None) -> str | None:
    """집계 수준 글(「공정 · 양산 · 제품 · Stack · WF 속성」) → 내부 수준. 비우면 「공정」."""
    wanted = label or "공정"
    return next((level for level, text in CAPACITY_LEVEL_LABELS.items() if text == wanted), None)


def unit_capacity(
    ctx: Context, *, view: str, level_label: str, shared: Sequence[str]
) -> UnitCapacity:
    """대당 Capa 표 — 지금 화면 `open_tab is unit_capacity_tab` 갈래와 같은 차례."""
    from capa_simulation.components.sheet_download import process_filter_text
    from capa_simulation.services.display_order import apply_display_order, reorder_display_columns
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_UNIT_CAPACITY
    from capa_simulation.services.simulation_cache import (
        get_effective_process_capacity_table,
        get_step_unit_capacity_table,
    )
    from capa_simulation.services.weighted_unit_capacity import WEIGHTED_CAPACITY_HIERARCHY

    step_view = view == "STEP별"
    level = parse_level(level_label) or "공정"
    hits = applied(shared, ctx.process_options)
    table: pd.DataFrame | None = None
    classes: list[str] = []
    if step_view:
        title, stem = "STEP별 대당 Capa", "Capa_Step_Unit_Capacity"
    else:
        title, stem = "공정별 대당 Capa", "Capa_Effective_Process_Capacity"
    if not (step_view and not hits):
        if step_view:
            table, classes = get_step_unit_capacity_table(
                ctx.key,
                ctx.display_key,
                PAGE_CALCULATION,
                TAB_UNIT_CAPACITY,
                _scenario_tables=ctx.tables,
                _reference_tables=ctx.references,
                _display_order=ctx.display_order,
            )
        else:
            table = get_effective_process_capacity_table(
                ctx.key,
                _scenario_tables=ctx.tables,
                _reference_tables=ctx.references,
                detail_level=level,
            )
            classes = [
                column
                for column in ["공정", "소요기준", *WEIGHTED_CAPACITY_HIERARCHY[1:]]
                if column in table.columns
            ]
            table = apply_display_order(
                table, ctx.display_order, PAGE_CALCULATION, TAB_UNIT_CAPACITY
            )
            table, classes = reorder_display_columns(
                table, classes, ctx.display_order, PAGE_CALCULATION, TAB_UNIT_CAPACITY
            )
        if hits:
            table = table.loc[table["공정"].isin(hits)].reset_index(drop=True)
    level_text = CAPACITY_LEVEL_LABELS[level]
    heading = (
        *period_rows(ctx),
        ("표시 방식", "STEP별" if step_view else "공정별"),
        *(() if step_view else (("집계 수준", level_text),)),
        ("공정", process_filter_text(hits, ctx.labels.label)),
    )
    return UnitCapacity(
        step_view,
        level,
        level_text,
        hits,
        table,
        list(classes),
        title,
        f"{stem}_{level}_{ctx.start}_{ctx.end}",
        heading,
    )


def unit_capacity_alerts(ctx: Context) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """대당 Capa 탭의 알림(HM-02 · ST-14)과 알림에 싣기 큰 제외 목록(본문 펼침 재료)."""
    from capa_simulation.components.capacity_assumption_notice import (
        render_capacity_assumption_notice,
    )
    from capa_simulation.components.required_exclusion_notice import (
        CAPACITY_EXCLUSION_TITLE,
        alert_capacity_exclusions,
    )
    from capa_simulation.components.state_alerts import alert_table

    exclusions = ctx.summary.capacity_exclusions
    exclusion_file, export = capacity_exclusion_export(ctx)
    with alert_capture.captured(TITLE, VIEW) as notes:
        render_capacity_assumption_notice(
            ctx.summary.capacity_assumptions,
            scope=_alert_scope(_scope(ctx.source, None)),
            tab=UNIT_CAPACITY_TAB,
        )
        table = (
            alert_table(
                export,
                title=CAPACITY_EXCLUSION_TITLE,
                file_name=exclusion_file,
                labels=ctx.labels,
            )
            if export is not None
            else None
        )
        alert_capacity_exclusions(
            exclusions,
            scope=_alert_scope(_scope(ctx.source, (ctx.start, ctx.end))),
            tab=UNIT_CAPACITY_TAB,
            table=table,
        )
    oversized = None
    if table is None and export is not None:
        oversized = _list_block(
            f"{CAPACITY_EXCLUSION_TITLE} 확인", export, exclusion_file, ctx.labels, "unit-capacity"
        )
    return notes, oversized


def capacity_exclusion_export(ctx: Context) -> tuple[str, pd.DataFrame | None]:
    """대당 Capa 제외 기준정보 목록의 (파일 이름, 원본 공정명 표) — 알림 표 · 본문 펼침 · 원본
    CSV 가 같이 쓴다."""
    from capa_simulation.components.exclusion_table import exclusion_export
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_UNIT_CAPACITY
    from capa_simulation.services.unit_capacity import UNIT_CAPACITY_DIMENSIONS

    exclusions = ctx.summary.capacity_exclusions
    name = file_name(ctx.source, f"Capa_Unit_Capacity_Exclusions_{ctx.start}_{ctx.end}.csv")
    if exclusions.empty:
        return name, None
    return name, exclusion_export(
        exclusions,
        dimensions=UNIT_CAPACITY_DIMENSIONS,
        display_order=ctx.display_order,
        page=PAGE_CALCULATION,
        tab=TAB_UNIT_CAPACITY,
    )


def _list_block(
    title: str,
    frame: pd.DataFrame,
    name: str,
    labels: Any,
    tab: str,
    index: int = 0,
    column_help: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """알림에 싣기 큰 제외 목록 하나 — 본문 펼침에 그릴 표(화면은 표시명) · 파일 이름(원본) ·
    칸 머리 풍선(지금 `render_exclusion_table(column_help=…)` — 그 칸의 값을 어디서 고치는지).
    표 도구 막대 CSV 는 지금 그 표가 넘기는 표시명 프레임(공정 칸만 표시명)으로 짓는다."""
    from capa_simulation.api.table_csv import offer

    columns = [str(column) for column in frame.columns]
    displayed = frame.copy()
    if PROCESS_COLUMN in displayed.columns:
        # 지금 `render_exclusion_table` 과 같은 표시명 입히기(`ProcessLabels.series`) — 표시명
        # 표가 아닌 이름표(시험 대역)는 칸마다 `label`.
        series = getattr(labels, "series", None)
        displayed[PROCESS_COLUMN] = (
            series(displayed[PROCESS_COLUMN])
            if series is not None
            else displayed[PROCESS_COLUMN].map(labels.label)
        )
    helps = dict(column_help or {})
    label_of = labels.label
    rows = []
    for record in frame.itertuples(index=False, name=None):
        cells = []
        for column, value in zip(columns, record, strict=True):
            plain = month_table._plain(value)
            text = "" if plain is None else str(plain)
            if column == PROCESS_COLUMN and plain is not None:
                text = str(label_of(plain))
            cells.append({"value": plain, "text": text})
        rows.append(cells)
    block = {
        "title": title,
        "file": name,
        "tab": tab,
        "index": index,
        "columns": [
            {
                "name": column,
                "label": column,
                "kind": "text",
                "align": "left",
                **({"help": helps[column]} if helps.get(column) else {}),
            }
            for column in columns
        ],
        "rows": rows,
        # 지금 render_exclusion_table 의 st.dataframe 은 높이를 주지 않은 기본(`height="auto"` —
        # 열 줄까지는 내용 높이, 넘으면 350px 표 안 스크롤 · 두 앱 장면 w12-screens-misc calclist
        # 의 지금 앱 잰 값).
        "height": "content" if len(rows) <= 10 else 350,
    }
    return offer(block, displayed)


def unit_capacity_blocks(
    ctx: Context, *, view: str, level_label: str, shared: Sequence[str], origin: str | None
) -> dict[str, Any]:
    tab = UNIT_CAPACITY_TAB
    done = unit_capacity(ctx, view=view, level_label=level_label, shared=shared)
    row = process_row(
        ctx.process_options,
        done.hits,
        ctx.labels,
        shared=shared,
        origin=origin,
        empty=STEP_VIEW_PROCESS_EMPTY if done.step_view else None,
    )
    out = _common(ctx, tab, row)
    out[f"{VIEW}@{tab}/card"] = {
        "items": [CARD_LABEL],
        "icon": CARD_ICON,
        "view": {
            "label": "표시 방식",
            "options": list(VIEW_MODES),
            "value": "STEP별" if done.step_view else "공정별",
            "help": VIEW_MODE_HELP,
        },
        "level": {
            "label": "집계 수준",
            "options": list(CAPACITY_LEVEL_LABELS.values()),
            "value": done.level_label,
            "disabled": done.step_view,
            "help": LEVEL_LOCKED_HELP if done.step_view else None,
        },
    }
    notes, oversized = unit_capacity_alerts(ctx)
    out[f"{VIEW}@{tab}/alerts"] = {"items": notes}
    if oversized is not None:
        out[f"{VIEW}@{tab}/lists"] = {"items": [oversized]}
    if done.table is None:
        out[f"{VIEW}@{tab}/empty"] = {"items": [STEP_VIEW_EMPTY]}
        return out
    out[f"{VIEW}@{tab}/heading"] = _heading(
        done.title,
        ctx,
        {
            "csv": file_name(ctx.source, f"{done.file_stem}.csv"),
            "xlsx": file_name(ctx.source, f"{done.file_stem}.xlsx"),
        },
    )
    _put_table(out, tab, _month_block(done.table, done.classes, ctx.labels, decimals=0))
    return out


def _put_table(out: dict[str, Any], tab: str, block: dict[str, Any]) -> None:
    """표 덩이 — 빈 표면 표 자리 대신 지금 표의 빈 결과 글 한 줄(`table.empty`)."""
    if "empty" in block:
        out[f"{VIEW}@{tab}/table.empty"] = {"items": [block["empty"]]}
    else:
        out[f"{VIEW}@{tab}/table"] = block


def _month_block(
    table: pd.DataFrame,
    classes: Sequence[str],
    labels: Any,
    *,
    decimals: int,
    value_format: month_table.ValueFormat = "number",
    page_size: int | None = None,
    page_index: int = 0,
) -> dict[str, Any]:
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS

    return month_table.visible_month_table(
        table,
        classification_columns=list(classes),
        column_labels=COLUMN_LABELS,
        decimal_places=decimals,
        value_format=value_format,
        value_labels=labels.value_labels(),
        page_size=page_size,
        page_index=page_index,
    )


def unit_capacity_file(
    ctx: Context, kind: str, *, view: str, level_label: str, shared: Sequence[str]
) -> FileOut | None:
    done = unit_capacity(ctx, view=view, level_label=level_label, shared=shared)
    if done.table is None:
        return None
    if kind == "csv":
        return FileOut(
            file_name(ctx.source, f"{done.file_stem}.csv"),
            capacity_csv(done.table, done.classes),
            CSV_MIME,
        )
    data = _workbook(
        sheet_name=UNIT_CAPACITY_TAB,
        title=done.title,
        data=done.table,
        classes=done.classes,
        decimals=0,
        heading=done.heading,
        labels=ctx.labels,
    )
    return FileOut(file_name(ctx.source, f"{done.file_stem}.xlsx"), data, XLSX_MIME)


# --------------------------------------------------------------------------- 소요대수
@dataclass(frozen=True)
class Required:
    detail: bool
    dims: list[str]
    view_table: pd.DataFrame
    filtered: pd.DataFrame
    hits: list[str]
    process_options: list[str]
    card_filters: list[dict[str, Any]]
    heading: tuple[tuple[str, str], ...]
    file_stem: str


class TabStopped(Exception):
    """열린 탭의 표가 멈췄다(그 탭에만 마크 · ST-20) — 지금 화면의 탭 안
    `except BOOTSTRAP_ERRORS`."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def required(
    ctx: Context,
    *,
    detail: bool,
    filters: Mapping[str, Sequence[str]],
    shared: Sequence[str],
) -> Required:
    """소요대수 표 — 지금 화면 `open_tab is required_tab` 갈래와 같은 차례."""
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.components.sheet_download import process_filter_text
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_REQUIRED
    from capa_simulation.services.required_equipment import RESULT_DIMENSIONS
    from capa_simulation.services.simulation_cache import get_required_month_table

    try:
        table, detail_dims = get_required_month_table(
            ctx.key,
            ctx.display_key,
            PAGE_CALCULATION,
            TAB_REQUIRED,
            _scenario_tables=ctx.tables,
            _reference_tables=ctx.references,
            _display_order=ctx.display_order,
        )
    except BOOTSTRAP_ERRORS as exc:
        raise TabStopped(bootstrap_error_message(exc)) from exc
    months = [column for column in table.columns if column not in RESULT_DIMENSIONS]
    if detail:
        dims = list(detail_dims)
        view_table = table.copy()
    else:
        dims = list(REQUIRED_SUMMARY_DIMENSIONS)
        view_table = table.groupby(dims, as_index=False, sort=False)[months].sum(min_count=1)
    selections: dict[str, list[Any]] = {}
    process_options: list[str] = []
    hits: list[str] = []
    if PROCESS_COLUMN in dims:
        process_options = [str(v) for v in view_table[PROCESS_COLUMN].dropna().drop_duplicates()]
        hits = applied(shared, process_options)
        selections[PROCESS_COLUMN] = hits
    cards: list[dict[str, Any]] = []
    heading_filters: list[tuple[str, str]] = []
    value_labels = ctx.labels.value_labels()
    for column in dims:
        if column == PROCESS_COLUMN:
            continue
        options = view_table[column].dropna().drop_duplicates().tolist()
        by_text = {str(option): option for option in options}
        wanted = [str(value) for value in filters.get(column, ())]
        chosen = [by_text[value] for value in dict.fromkeys(wanted) if value in by_text]
        selections[column] = chosen
        labels_of = value_labels.get(column)
        if labels_of:
            from capa_simulation.components.process_labels import ProcessLabels

            text: Callable[[object], str] = ProcessLabels(labels=labels_of).unique_format_func(
                options
            )
        else:
            text = str
        cards.append(
            {
                "column": column,
                "label": COLUMN_LABELS.get(column, column),
                "options": [str(option) for option in options],
                "texts": [text(option) for option in options],
                "selected": [str(value) for value in chosen],
            }
        )
        if chosen:
            heading_filters.append(
                (COLUMN_LABELS.get(column, column), " · ".join(str(v) for v in chosen))
            )
    filtered = _filtered_rows(view_table, selections)
    rows: list[tuple[str, str]] = []
    if PROCESS_COLUMN in view_table.columns:
        rows.append(("공정", process_filter_text(hits, ctx.labels.label)))
    heading = (
        *period_rows(ctx),
        ("상세", "켬" if detail else "끔"),
        *rows,
        *heading_filters,
    )
    view_name = "Detail" if detail else "Summary"
    return Required(
        detail,
        dims,
        view_table,
        filtered,
        hits,
        process_options,
        cards,
        heading,
        f"Capa_Required_Equipment_{view_name}_{ctx.start}_{ctx.end}",
    )


def required_alerts(ctx: Context) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """소요대수 탭의 알림(ST-15 · ST-21 · ST-22 · ST-01)과 알림에 싣기 큰 목록(본문 펼침 재료)."""
    from capa_simulation.components.required_exclusion_notice import (
        PERIOD_SCOPE,
        alert_uncounted_demand,
        plan_side_counts,
    )
    from capa_simulation.services.required_equipment import count_required_exclusions

    summary = ctx.summary
    period = _alert_scope(_scope(ctx.source, (ctx.start, ctx.end)))
    with alert_capture.captured(TITLE, VIEW) as notes:
        route_lists, plan_lists = _required_lists(ctx)
        alert_uncounted_demand(
            plan_side_counts(
                count_required_exclusions(
                    summary.load_exclusions, summary.unrouted_loads, summary.required_exclusions
                )
            ),
            code="ST-01",
            scope=period,
            scope_name=PERIOD_SCOPE,
            lists=plan_lists,
            tab=REQUIRED_TAB,
        )
    oversized = []
    for index, item in enumerate((*route_lists, *plan_lists)):
        if item.table is None:
            oversized.append(_oversized(ctx, item, index))
    return notes, oversized


def _required_lists(ctx: Context) -> tuple[list[Any], list[Any]]:
    """소요대수 탭 제외 목록 — (경로 쪽, 계획 쪽). 경로 쪽은 알림(ST-15 · ST-21 · ST-22)을 함께
    내므로 부르는 쪽이 `alert_capture.captured` 안에서 부른다. 본문 펼침 번호는 둘을 이은 차례다."""
    from capa_simulation.api.exclusion_lists import (
        alert_required_exclusions,
        plan_exclusion_lists,
    )

    summary = ctx.summary
    suffix = f"{ctx.start}_{ctx.end}"
    route_lists = alert_required_exclusions(
        summary.required_exclusions,
        scope=_alert_scope(_scope(ctx.source, (ctx.start, ctx.end))),
        tab=REQUIRED_TAB,
        display_order=ctx.display_order,
        labels=ctx.labels,
        file_suffix=suffix,
        unsaved=_unsaved(ctx.source),
    )
    plan_lists = plan_exclusion_lists(
        summary.load_exclusions,
        summary.unrouted_loads,
        display_order=ctx.display_order,
        labels=ctx.labels,
        file_suffix=suffix,
        unsaved=_unsaved(ctx.source),
    )
    return list(route_lists), list(plan_lists)


def _required_export(ctx: Context, item: Any) -> pd.DataFrame:
    """소요대수 제외 목록 하나의 원본 공정명 표 — 본문 펼침 표 · 원본 CSV 가 같이 쓴다."""
    from capa_simulation.components.exclusion_table import exclusion_export
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_REQUIRED

    return exclusion_export(
        item.frame,
        dimensions=item.dimensions,
        display_order=ctx.display_order,
        page=PAGE_CALCULATION,
        tab=TAB_REQUIRED,
    )


def list_file(ctx: Context, tab: str, index: int) -> FileOut | None:
    """제외 목록 원본 CSV(지금 `render_exclusion_table` 의 「CSV 다운로드」 — 파일은 원본 공정명 ·
    `utf-8-sig`). 번호는 본문 펼침 덩이의 `index` 다. 그 목록이 없으면 None."""
    from capa_simulation.services.excel_csv import excel_csv_bytes

    if tab == "unit-capacity":
        if index != 0:
            return None
        name, export = capacity_exclusion_export(ctx)
    elif tab == "required":
        with alert_capture.captured(TITLE, VIEW):
            route_lists, plan_lists = _required_lists(ctx)
        items = [*route_lists, *plan_lists]
        if not 0 <= index < len(items):
            return None
        item = items[index]
        name, export = item.file_name, _required_export(ctx, item)
    else:
        return None
    if export is None:
        return None
    return FileOut(name, excel_csv_bytes(export), CSV_MIME)


def _oversized(ctx: Context, item: Any, index: int) -> dict[str, Any]:
    export = _required_export(ctx, item)
    return _list_block(
        item.title, export, item.file_name, ctx.labels, "required", index, item.column_help
    )


def required_blocks(
    ctx: Context,
    *,
    detail: bool,
    filters: Mapping[str, Sequence[str]],
    shared: Sequence[str],
    origin: str | None,
    page: int,
) -> dict[str, Any]:
    from capa_simulation.api.react_words import FILTER_CLEAR_LABEL
    from capa_simulation.page_bootstrap import STOPPED_FIELD_VALUE

    tab = REQUIRED_TAB
    try:
        done = required(ctx, detail=detail, filters=filters, shared=shared)
    except TabStopped as stopped:
        out = _common(ctx, tab, process_row((), (), ctx.labels, stopped=STOPPED_FIELD_VALUE))
        out[f"{VIEW}@{tab}/error"] = _error_block(stopped.message)
        out[f"{VIEW}@{tab}/alerts"] = {"items": [stop_note(stopped.message, tab=tab)]}
        return out
    row = (
        process_row(done.process_options, done.hits, ctx.labels, shared=shared, origin=origin)
        if PROCESS_COLUMN in done.dims
        else None
    )
    out = _common(ctx, tab, row)
    out[f"{VIEW}@{tab}/card"] = {
        "items": [CARD_LABEL, FILTER_CLEAR_LABEL] if done.card_filters else [CARD_LABEL],
        "icon": CARD_ICON,
        "detail": {"label": DETAIL_LABEL, "value": done.detail},
        "reset": FILTER_CLEAR_LABEL,
        "filters": done.card_filters,
    }
    notes, oversized = required_alerts(ctx)
    out[f"{VIEW}@{tab}/alerts"] = {"items": notes}
    if oversized:
        out[f"{VIEW}@{tab}/lists"] = {"items": oversized}
    out[f"{VIEW}@{tab}/heading"] = _heading(
        "소요대수",
        ctx,
        {
            "csv": file_name(ctx.source, f"{done.file_stem}.csv"),
            "xlsx": file_name(ctx.source, f"{done.file_stem}.xlsx"),
        },
    )
    _put_table(
        out,
        tab,
        _month_block(
            done.filtered,
            done.dims,
            ctx.labels,
            decimals=2,
            page_size=REQUIRED_PAGE_SIZE if done.detail else None,
            page_index=page,
        ),
    )
    return out


def required_file(
    ctx: Context,
    kind: str,
    *,
    detail: bool,
    filters: Mapping[str, Sequence[str]],
    shared: Sequence[str],
) -> FileOut:
    done = required(ctx, detail=detail, filters=filters, shared=shared)
    if kind == "csv":
        return FileOut(
            file_name(ctx.source, f"{done.file_stem}.csv"),
            required_csv(done.filtered, done.dims),
            CSV_MIME,
        )
    data = _workbook(
        sheet_name=REQUIRED_TAB,
        title="소요대수",
        data=done.filtered,
        classes=done.dims,
        decimals=2,
        heading=done.heading,
        labels=ctx.labels,
    )
    return FileOut(file_name(ctx.source, f"{done.file_stem}.xlsx"), data, XLSX_MIME)


# --------------------------------------------------------------------------- 확보율
def securement(ctx: Context, *, shared: Sequence[str]) -> tuple[pd.DataFrame, list[str], list[str]]:
    """확보율 표 — 결과 키 → 확보율 → 월 표 → 표시순서 → 공용 공정 거름(지금 화면 차례)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.scenario_state import ActiveScenario, scenario_month_table
    from capa_simulation.services.display_order import apply_display_order
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.securement_rate import securement_rate_to_month_table
    from capa_simulation.services.simulation_cache import get_scenario_securement_rate

    # 월 표 자르기는 `ActiveScenario` 꼴을 받는다 — 활성 dict 의 네 칸을 그 꼴로 옮겨 넘긴다.
    active = ctx.source.active
    try:
        rate = get_scenario_securement_rate(
            ctx.key,
            _scenario_tables=ctx.tables,
            _reference_tables=ctx.references,
            _available_equipment=scenario_month_table(
                ActiveScenario(
                    reference_version=active["reference_version"],
                    revision=active["revision"],
                    content_token=active["content_token"],
                    tables=active["tables"],
                ),
                "RQ_EQP_AVBL",
                ctx.start,
                ctx.end,
            ),
        )
        table = apply_display_order(
            securement_rate_to_month_table(rate),
            ctx.display_order,
            PAGE_CALCULATION,
            TAB_SECUREMENT,
        )
    except BOOTSTRAP_ERRORS as exc:
        raise TabStopped(bootstrap_error_message(exc)) from exc
    options = [str(v) for v in table[PROCESS_COLUMN].dropna().drop_duplicates()]
    hits = applied(shared, options)
    return _filtered_rows(table, {PROCESS_COLUMN: hits}), options, hits


def securement_blocks(ctx: Context, *, shared: Sequence[str], origin: str | None) -> dict[str, Any]:
    from capa_simulation.page_bootstrap import STOPPED_FIELD_VALUE
    from capa_simulation.services.securement_rate import SECUREMENT_DIMENSIONS

    tab = AVAILABILITY_TAB
    try:
        table, options, hits = securement(ctx, shared=shared)
    except TabStopped as stopped:
        out = _common(ctx, tab, process_row((), (), ctx.labels, stopped=STOPPED_FIELD_VALUE))
        out[f"{VIEW}@{tab}/error"] = _error_block(stopped.message)
        out[f"{VIEW}@{tab}/alerts"] = {"items": [stop_note(stopped.message, tab=tab)]}
        return out
    out = _common(ctx, tab, process_row(options, hits, ctx.labels, shared=shared, origin=origin))
    out[f"{VIEW}@{tab}/alerts"] = {"items": []}
    out[f"{VIEW}@{tab}/heading"] = _heading(
        "확보율",
        ctx,
        {"csv": file_name(ctx.source, f"Capa_Securement_Rate_{ctx.start}_{ctx.end}.csv")},
    )
    block = _month_block(
        table, list(SECUREMENT_DIMENSIONS), ctx.labels, decimals=2, value_format="percent"
    )
    if "empty" not in block and ctx.thresholds is not None:
        # 분류 칸 표 끝 붙박이 칸 「미달 첫 달」(개편 views-07) — 표 덩이 밖 새 키(지문 · CSV
        # 그대로).
        tail = month_table.first_short_tail(
            table,
            classification_columns=list(SECUREMENT_DIMENSIONS),
            thresholds=ctx.thresholds,
            process_column=PROCESS_COLUMN,
        )
        if tail is not None:
            block["tail"] = tail
    _put_table(out, tab, block)
    out[f"{VIEW}@{tab}/heatmap.box"] = {"items": [HEATMAP_LABEL], "processes": hits}
    return out


def securement_file(ctx: Context, *, shared: Sequence[str]) -> FileOut:
    table, _options, _hits = securement(ctx, shared=shared)
    return FileOut(
        file_name(ctx.source, f"Capa_Securement_Rate_{ctx.start}_{ctx.end}.csv"),
        securement_csv(table),
        CSV_MIME,
    )


# --------------------------------------------------------------------------- 질의 읽기
@dataclass(frozen=True)
class Query:
    """탭 창구 질의 — 공용 공정 · 보기 조건."""

    shared: tuple[str, ...]
    origin: str | None
    view: str
    level: str
    detail: bool
    filters: dict[str, tuple[str, ...]]
    page: int


def parse_query(params: Any) -> Query:
    """Starlette 질의 → `Query`. 꼴 밖이면 ValueError(창구가 422)."""
    view = params.get("view") or "공정별"
    if view not in VIEW_MODES:
        raise ValueError("표시 방식이 아닙니다(공정별 · STEP별).")
    level = params.get("level") or "공정"
    if parse_level(level) is None:
        raise ValueError("집계 수준이 아닙니다(공정 · 양산 · 제품 · Stack · WF 속성).")
    detail_text = (params.get("detail") or "0").strip().lower()
    if detail_text not in ("0", "1", "true", "false"):
        raise ValueError("상세 값이 아닙니다(0 · 1).")
    page_text = params.get("page") or "0"
    if not page_text.isdigit():
        raise ValueError("표시 범위 값이 아닙니다(0 부터의 수).")
    filters: dict[str, tuple[str, ...]] = {}
    for name in {key for key in params.keys() if key.startswith("f.")}:
        filters[name[2:]] = tuple(params.getlist(name))
    shared = tuple(value for value in params.getlist("process") if value)
    origin = params.get("origin") or None
    return Query(
        shared,
        origin,
        view,
        level,
        detail_text in ("1", "true"),
        filters,
        int(page_text),
    )


def tab_blocks(ctx: Context, tab: str, query: Query) -> dict[str, Any]:
    """탭 하나의 덩이 — 공통 몫이 멈췄으면 세 탭에 같은 멈춤 덩이."""
    label = TAB_SLUGS[tab]
    if ctx.error is not None:
        return stopped_blocks(ctx, label)
    if tab == "unit-capacity":
        return unit_capacity_blocks(
            ctx, view=query.view, level_label=query.level, shared=query.shared, origin=query.origin
        )
    if tab == "required":
        return required_blocks(
            ctx,
            detail=query.detail,
            filters=query.filters,
            shared=query.shared,
            origin=query.origin,
            page=query.page,
        )
    return securement_blocks(ctx, shared=query.shared, origin=query.origin)


def tab_file(ctx: Context, tab: str, kind: str, query: Query) -> FileOut | None:
    """탭 하나의 파일(CSV · 시트 엑셀). 그 표가 없으면 None."""
    if tab == "unit-capacity":
        return unit_capacity_file(
            ctx, kind, view=query.view, level_label=query.level, shared=query.shared
        )
    if tab == "required":
        return required_file(
            ctx, kind, detail=query.detail, filters=query.filters, shared=query.shared
        )
    if kind != "csv":
        return None
    return securement_file(ctx, shared=query.shared)


def json_safe(value: Any) -> Any:
    """NaN · Infinity 를 null 로(표준 JSON — 브라우저 `JSON.parse` 가 받는 꼴)."""
    if isinstance(value, float):
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    if hasattr(value, "item") and not isinstance(value, (str, bytes)):
        try:
            return json_safe(value.item())
        except (TypeError, ValueError):
            return str(value)
    return value


# --------------------------------------------------------------------------- 창구
VIEW_PATH: Final = "/views/calculation-result/{name}"
FILE_KINDS: Final = ("csv", "xlsx")


def _open(request: Any) -> tuple[Any, ...] | Any:
    """질의 → (계산 대상 또는 None, 고른 조회기간). 거절이면 응답."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import database, refusal

    query = request.query_params
    try:
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
        except calc_entry.NoRevision:
            return None, calc_entry.default_period(query.get("from"), query.get("to"))
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    return source, selected


def calculation_result_route(request: Any) -> Any:
    """`GET /api/v1/views/calculation-result/<탭>[.csv|.xlsx]` — 탭 덩이 또는 그 탭의 파일.

    탭: `unit-capacity` · `required` · `securement`. 질의는 화면 값 묶음과 같다(`source` · `from` ·
    `to`)에 공용 공정(`process` 여러 번 · `origin`) · 대당 Capa 보기(`view` · `level`) · 소요대수
    (`detail` · `f.<칸>` · `page`)."""
    from starlette.responses import Response

    from capa_simulation.api.app import _meta, _versions, database, envelope, refusal

    name = str(request.path_params["name"])
    tab, _, kind = name.partition(".")
    if tab not in TAB_SLUGS or (kind and kind not in FILE_KINDS):
        return refusal(
            404, "not_found", "산출 결과 탭이 아닙니다(unit-capacity · required · securement)."
        )
    try:
        query = parse_query(request.query_params)
    except ValueError as error:
        return refusal(422, "bad_query", str(error))
    opened = _open(request)
    if not isinstance(opened, tuple):
        return opened
    source, selected = opened
    if source is None:
        if kind:
            return refusal(409, "no_official", "공식버전이 없어 표가 없습니다.")
        blocks = no_revision_blocks(database(), selected, TAB_SLUGS[tab])
        return envelope({"blocks": json_safe(blocks), "meta": _meta(request, selected, None)})
    if not kind:
        try:
            ctx = open_context(source, selected)
            blocks = tab_blocks(ctx, tab, query)
        except Exception as error:  # noqa: BLE001 — 처리 못 한 오류는 판으로(아래 unhandled_blocks)
            return envelope(
                {
                    "blocks": json_safe(unhandled_blocks(error, TAB_SLUGS[tab])),
                    "meta": {**_meta(request, selected, source), "tab": TAB_SLUGS[tab]},
                }
            )
        meta = {
            **_meta(request, selected, source),
            "applied": None
            if ctx.error is not None and ctx.stage != "applied"
            else [ctx.start, ctx.end],
            "tab": TAB_SLUGS[tab],
        }
        return envelope({"blocks": json_safe(blocks), "meta": meta}, versions=_versions(source))
    ctx = open_context(source, selected)
    if kind:
        if ctx.error is not None:
            return refusal(409, "stopped", ctx.error)
        try:
            made = tab_file(ctx, tab, kind, query)
        except TabStopped as stopped:
            return refusal(409, "stopped", stopped.message)
        if made is None:
            return refusal(409, "no_table", "이 조건에는 내려받을 표가 없습니다.")
        from urllib.parse import quote

        return Response(
            made.data,
            media_type=made.media_type,
            headers={
                # 이름에 한글(집계 수준 「공정」 등)이 들 수 있어 RFC 5987 꼴을 함께 싣는다 — 머리는
                # latin-1 이라 맨 이름은 한글을 `_` 로 바꾼 꼴이다.
                "Content-Disposition": (
                    f'attachment; filename="{_ascii_name(made.name)}"; '
                    f"filename*=UTF-8''{quote(made.name)}"
                )
            },
        )
    return refusal(404, "not_found", "산출 결과 탭이 아닙니다.")


def unhandled_blocks(error: BaseException, tab: str) -> dict[str, Any]:
    """탭 계산이 처리 못 한 오류로 끝난 회차 — 안쪽 탭 줄(제목 · 탭)과 멈춤 판 재료(오류 종류 ·
    첫 줄)만.

    지금 앱은 st.tabs 를 그린 뒤 탭 본문이 넘어져 page_failure_card 가 탭 줄 **아래** 에 선다
    (두 앱 장면 w12-screens-misc crash — 탭 줄 아래 28px). 새 화면이 그 자리에 공용 멈춤 판을
    세운다(판 글 · 참고 번호는 바깥 틀 — `stop_panel_view.record`). 원문은 서버 로그
    (host.UnhandledGate 와 같은 줄)."""
    from capa_simulation.api.stop_panel_view import unhandled_body

    _LOGGER.error("창구가 처리 못 한 오류 — 산출 결과 %s", tab, exc_info=error)
    return {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/tabs": _tabs_block(tab),
        f"{VIEW}/unhandled": unhandled_body(error)["failure"],
    }


def _ascii_name(name: str) -> str:
    return "".join(char if 32 <= ord(char) < 127 and char != '"' else "_" for char in name)


def list_file_route(request: Any) -> Any:
    """`GET /api/v1/views/calculation-result/<탭>/lists/<번호>` — 알림에 싣기 큰 제외 목록
    하나의 원본 CSV(본문 펼침 「CSV 다운로드」). 질의는 화면 값 묶음(`source` · `from` · `to`)
    뿐이다 — 목록은 조회기간 전체라 공정 · 보기 조건을 따르지 않는다."""
    from capa_simulation.api.app import refusal

    tab = str(request.path_params["name"])
    if tab not in ("unit-capacity", "required"):
        return refusal(
            404, "not_found", "제외 목록이 있는 탭이 아닙니다(unit-capacity · required)."
        )
    opened = _open(request)
    if not isinstance(opened, tuple):
        return opened
    source, selected = opened
    if source is None:
        return refusal(409, "no_official", "공식버전이 없어 표가 없습니다.")
    ctx = open_context(source, selected)
    if ctx.error is not None:
        return refusal(409, "stopped", ctx.error)
    made = list_file(ctx, tab, int(request.path_params["index"]))
    if made is None:
        return refusal(409, "no_table", "이 조건에는 내려받을 목록이 없습니다.")
    return _attachment(made)


def _attachment(made: FileOut) -> Any:
    from urllib.parse import quote

    from starlette.responses import Response

    return Response(
        made.data,
        media_type=made.media_type,
        headers={
            # 이름에 한글이 들 수 있어 RFC 5987 꼴을 함께 싣는다 — 머리는 latin-1 이라 맨 이름은
            # 한글을 `_` 로 바꾼 꼴이다.
            "Content-Disposition": (
                f'attachment; filename="{_ascii_name(made.name)}"; '
                f"filename*=UTF-8''{quote(made.name)}"
            )
        },
    )


def routes() -> list[Any]:
    """`/api/v1` 아래에 꽂는 산출 결과 창구(모르는 주소 404 보다 앞)."""
    from starlette.routing import Route

    return [
        Route(VIEW_PATH, calculation_result_route, methods=["GET"]),
        Route(f"{VIEW_PATH}/lists/{{index:int}}", list_file_route, methods=["GET"]),
    ]

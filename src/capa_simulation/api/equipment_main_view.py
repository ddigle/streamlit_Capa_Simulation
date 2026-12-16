# Purpose: 가용설비 Main 의 가용대수 밖 볼 내용 넷 결과 덩이와 그 회차 알림 창구.

"""Summary › Main 의 볼 내용 넷(호기 현황 · 비가동 호기 · Qual 일정 · 단계 전환) — 지금
`equipment_explorer` 의 그 갈래를 서버가 짓는다(결정 4 — 표 · 그림 · 글은 서버). Qual 일정 ·
단계 전환의 덩이 짓기는 `equipment_explore_views` 다.

- **창구**: `GET /views/available-equipment/main?question=…&view=…&as_of=…` — 「Static 대비 일정」
  처럼 따로 부른다. 화면 값 묶음(`/views/available-equipment` — 세 탭 덩이)은 그대로 두고, 이 결과는
  Main 이 보이고 이 볼 내용을 고른 동안만 부른다(지금 앱도 숨은 Main 에서는 셈하지 않는다 —
  `tab_is_hidden`). 거르는 조건(조회일 · 공정소분류 · 공정구분 · 투자구분 · 공정대분류)은 화면 값
  묶음과 같은 질의 꼴(`start` · `end` · `processes` · `f.<칸>`)이고, 단계 전환 거름은
  `stages` · `schedule` · `confirmations` 다.
- **보기**: 호기 현황 — 상태 분포(Altair 가로 막대 · 표, 「표현」 은 화면 몫이라 둘 다 싣는다) ·
  호기 목록 · 생애주기 일정(Plotly Gantt — `build_equipment_lifecycle_gantt` 그대로), 비가동 호기 —
  기준일 시점 · 그 달 전체. 이 둘은 고른 보기(`view`) 하나만 짓는다. Qual 일정 · 단계 전환은 두
  보기를 함께 싣고(`view` 는 받아도 쓰지 않음) 화면이 고른다. 기준일(`as_of` — 없으면 오늘)은
  생애주기 일정 밖의 보기가 쓰고, 조회일(`start` · `end`)은 생애주기 일정 · 단계 전환이 쓴다(지금
  `uses_period` · `uses_as_of`). 조회일 거꾸로(시작 > 끝)는 조회일을 쓰는 보기에서만 오류다.
- **알림**: 그 회차 Summary 알림 차례 그대로(머리 넷 + `EQ-20` · `EQ-22`) — 호기 현황의 상태 분포 ·
  호기 목록이면 끝에 미확인(`EQ-21` — 없으면 꺼진 표지)을 더한다. 다른 볼 내용 · 보기에서는 `EQ-21`
  을 싣지 않는다(지금 앱은 그 회차에 내지도 닫지도 않는다 — 꺼진 표지를 실으면 껍데기가 닫는다).
  미확인은 오늘 기준이고 가정 설비 시나리오면 공식 스냅샷 일정으로 고른다(지금 페이지
  `official_snapshot` · 「공식 일정 기준」).
- **걸린 조건 줄**: 공정 · 카드 세 칸 몫은 화면 값 묶음(`@Summary/filters`)이고, 단계 전환이면 그
  거름 몫(지금 차례 — 전환단계 · Qual상태 · 일정상태)을 이 창구가 `main.filters` 로 싣는다(화면이
  끝에 잇는다).
- **재료**는 화면 값 묶음과 같은 계산 사본(`available_equipment_view.calculation_frames` —
  저장본)이다.

계산 · 그림 모듈 import 는 함수 안에 둔다(`available_equipment_view` 머리말 — 같은 잠금 안 들임).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import equipment_explore_views as more
from capa_simulation.api.available_equipment_view import (
    AUTO_TABLE_HEIGHT_PX,
    AUTO_TABLE_ROWS,
    FILTER_COLUMNS,
    PERIOD_ERROR,
    SUMMARY,
    TITLE,
    VIEW,
    EquipmentUnreadable,
    Opened,
    ViewError,
    _day,
    _meta,
    _note,
    _picked,
    _refuse,
    _reply,
    calculation_frames,
    common_notes,
    default_period,
    empty_fleet,
    frame_table,
    open_view,
    shared_processes,
    unit_notes,
    unreadable_meta,
)

if TYPE_CHECKING:
    import pandas as pd

MAIN_PATH: Final = "/views/available-equipment/main"
# 볼 내용 → 보기(지금 `render_equipment_explorer` 머리 줄의 selectbox 선택지 · 차례).
VIEWS: Final[Mapping[str, tuple[str, ...]]] = {
    "호기 현황": ("상태 분포", "호기 목록", "생애주기 일정"),
    "비가동 호기": ("기준일 시점", "그 달 전체"),
    more.QUAL: more.QUAL_VIEWS,
    more.TRANSITION: more.TRANSITION_VIEWS,
}
LIFECYCLE_VIEW: Final = "생애주기 일정"
MONTH_VIEW: Final = "그 달 전체"
# 덩이 머리(등록표 `<화면>@Summary/…`).
UNIT: Final = f"{SUMMARY}/unit"
LIFECYCLE: Final = f"{SUMMARY}/lifecycle"
INACTIVE: Final = f"{SUMMARY}/inactive"
ALERTS: Final = f"{SUMMARY}/main.alerts"
ERROR: Final = f"{SUMMARY}/main.error"
# 「볼 내용」 을 그리다 난 ValueError 자리(지금 render_data_error — 「데이터 Error」 마크 + EQ-09
# 사건 알림).
DATA_ERROR: Final = f"{SUMMARY}/main.data_error"
ASKED: Final = f"{SUMMARY}/main.ask"
FILTERS: Final = f"{SUMMARY}/main.filters"
# 지금 `_render_result` 의 빈 결과 · 오류 글.
LIFECYCLE_HEADING: Final = "#### 호기별 생애주기 일정"
LIFECYCLE_EMPTY: Final = "조회 기간에 그릴 호기 일정이 없습니다."
INACTIVE_EMPTY: Final = "선택한 기준일과 조건에 비가동 호기가 없습니다."
INACTIVE_MONTH_EMPTY: Final = "기준일이 든 달과 조건에 비가동 호기가 없습니다."
DATA_ERROR_TEXT: Final = "설비 조회 결과를 그리지 못했습니다"
# 지금 페이지 `OFFICIAL_CONFIRMATION_BASIS`(app_pages 는 부르지 않는다 — 같은 글).
OFFICIAL_CONFIRMATION_BASIS: Final = "공식 일정 기준"


@dataclass(frozen=True)
class Ask:
    """고른 볼 내용 · 보기 · 기준일과 그 보기가 쓰는 조건 칸."""

    question: str
    view: str
    as_of: date
    uses_period: bool
    uses_as_of: bool


def ask_of(query: Mapping[str, str], today: date) -> Ask:
    """질의의 볼 내용 · 보기 · 기준일 — 모르는 값은 422(지금 화면에는 없는 선택지)."""
    question = str(query.get("question") or "")
    if question not in VIEWS:
        raise ViewError(422, "bad_question", f"이 창구가 모르는 볼 내용입니다: {question}")
    views = VIEWS[question]
    view = str(query.get("view") or views[0])
    if view not in views:
        raise ViewError(422, "bad_view", f"{question} 에 없는 보기입니다: {view}")
    # 지금 `uses_period` · `uses_as_of` — 단계 전환은 둘 다(가용대수는 이 창구 밖).
    uses_period = view == LIFECYCLE_VIEW or question == more.TRANSITION
    return Ask(
        question=question,
        view=view,
        as_of=_day(query.get("as_of"), today),
        uses_period=uses_period,
        uses_as_of=not uses_period or question == more.TRANSITION,
    )


@dataclass(frozen=True)
class Filtered:
    """조건 카드까지 거른 표(지금 `render_equipment_explorer` 의 `filtered` · `filtered_downtime`)와
    거르기 전 설비 마스터(알림 재료)."""

    equipment: pd.DataFrame
    downtime: pd.DataFrame
    all_equipment: pd.DataFrame


def filtered_frames(opened: Opened, query: Mapping[str, str]) -> Filtered:
    """화면 값 묶음 `explore_blocks` 와 같은 거르기 — 공정소분류 · 카드 세 칸, 비가동은 남은
    호기."""
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    baseline, equipment, downtime = calculation_frames(opened)
    # 공정소분류는 공용 공정 값 가운데 이 화면 선택지에 있는 것(화면 값 묶음과 같은
    # `shared_processes`).
    _, processes, _ = shared_processes(
        _picked(query.get("processes")), equipment, baseline, opened.labels
    )
    picked = {column: _picked(query.get(f"f.{column}")) for column in FILTER_COLUMNS}
    filtered = equipment
    for column, values in (("공정소분류", processes), *picked.items()):
        if values and column in filtered.columns:
            filtered = filtered.loc[filtered[column].isin(values)]
    filtered = filtered.copy()
    filtered_downtime = downtime.loc[
        downtime[EQUIPMENT_ID_COLUMN].isin(filtered[EQUIPMENT_ID_COLUMN])
    ].copy()
    return Filtered(equipment=filtered, downtime=filtered_downtime, all_equipment=equipment)


# --------------------------------------------------------------------------- 상태 알림
def unconfirmed_note(opened: Opened, equipment: pd.DataFrame) -> dict[str, Any]:
    """`equipment_explorer.report_unconfirmed_units` 의 `EQ-21` — 오늘 기준. 가정 설비 시나리오면
    공식 스냅샷 일정(그대로)으로 고르고 이 화면 호기로 좁힌다(글 끝 「(공식 일정 기준)」)."""
    from capa_simulation.api.equipment_loader import confirmation_official
    from capa_simulation.auth import request_context
    from capa_simulation.components.equipment_explorer import (
        PROCESS_COLUMN,
        UNCONFIRMED_ALERT,
        UNCONFIRMED_TABLE_TITLE,
        _names,
        _unit_ids,
    )
    from capa_simulation.components.state_alerts import alert_table, equipment_scope, tab_name
    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.schedule_confirmation import (
        CONFIRMATION_KIND_COLUMN,
        SCHEDULE_COLUMN,
        STAGE_COLUMN,
        STATUS_COLUMN,
        UNCONFIRMED,
        UNCONFIRMED_HELP,
        schedule_confirmation_mark,
    )
    from capa_simulation.services.simulation_cache import get_schedule_confirmation_issues

    scope = equipment_scope(opened.session)
    official = confirmation_official(opened.equipment_db, opened.session)
    source = equipment if official is None else official.equipment
    issues = get_schedule_confirmation_issues(source, today=opened.today)
    unit_ids = _unit_ids(equipment)
    mark = schedule_confirmation_mark(issues, unit_ids=unit_ids)
    tail = f" ({OFFICIAL_CONFIRMATION_BASIS})" if mark is not None and official is not None else ""
    rows = issues.loc[
        issues[CONFIRMATION_KIND_COLUMN].eq(UNCONFIRMED)
        & issues[EQUIPMENT_ID_COLUMN].astype("string").str.strip().isin(unit_ids).fillna(False)
    ]
    return _note(
        UNCONFIRMED_ALERT,
        scope=scope.scope,
        scope_label=scope.label,
        content=None if mark is None else _names(rows, EQUIPMENT_ID_COLUMN, STAGE_COLUMN),
        active=mark is not None,
        text=f"{mark}{tail} — 일정이 지났는데 실적이 빔 · 설비 마스터",
        full=f"{mark}{tail} — {UNCONFIRMED_HELP} 오늘 기준이라 Main 의 기준일을 옮겨도 같습니다.",
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        tables=(
            [
                alert_table(
                    rows.loc[
                        :,
                        [
                            EQUIPMENT_ID_COLUMN,
                            PROCESS_COLUMN,
                            STAGE_COLUMN,
                            SCHEDULE_COLUMN,
                            STATUS_COLUMN,
                        ],
                    ],
                    title=UNCONFIRMED_TABLE_TITLE,
                    file_name="unconfirmed_units.csv",
                    csv=request_context.screen_allowed("equipment.export"),
                )
            ]
            if mark is not None
            else []
        ),
    )


# --------------------------------------------------------------------------- 표 · 그림
def table_dates(frame: pd.DataFrame) -> list[str]:
    """지금 `equipment_explorer._table` 이 `DateColumn(format="YYYY-MM-DD")` 을 거는 칸 — 설비 날짜
    칸(`DATE_COLUMNS`)과 비가동 시작 · 종료 가운데 프레임에 있는 것(CSV 의 시각이 날만)."""
    from capa_simulation.services.equipment_contract import DATE_COLUMNS

    return [
        column
        for column in (*DATE_COLUMNS, "비가동 시작", "비가동 종료")
        if column in frame.columns
    ]


def read_table(
    frame: pd.DataFrame,
    *,
    labels: Mapping[str, str] | None = None,
    hidden: Sequence[str] = (),
    dates: Sequence[str] | None = None,
) -> dict[str, Any]:
    """지금 `equipment_explorer._table` 의 읽기 표(보이는 칸 차례 그대로) — 높이는 st.dataframe
    기본(열 줄까지는 내용 높이, 넘으면 열 줄 높이에서 표 안 스크롤 — 지금 앱 머리 없는 Chrome
    실측 350px), 칸 폭은 칸 설정 없는 glide 자동 폭(화면이 그려진 글꼴로 다시 잰다 — px 는 재기
    전 어림)."""
    import math

    from capa_simulation.api.equipment_scenarios import _AUTO_PX, _CELL_PAD_PX, _text_px

    table = frame_table(
        frame,
        labels=labels,
        hidden=hidden,
        dates=table_dates(frame) if dates is None else dates,
    )
    low, high = _AUTO_PX
    for index, column in enumerate(table["columns"]):
        widest = max(
            [
                _text_px(str(column["label"])),
                *(_text_px(str(row[index]["text"])) for row in table["rows"]),
            ]
        )
        column["px"] = math.ceil(min(high, max(low, widest + _CELL_PAD_PX)))
        column["auto"] = True
    if len(frame) > AUTO_TABLE_ROWS:
        table["height"] = AUTO_TABLE_HEIGHT_PX
    return table


def count_chart(frame: pd.DataFrame, column: str, colors: Mapping[str, str]) -> Any:
    """상태 분포 가로 막대 — 지금 `equipment_explorer._count_chart` 의 Altair 그림 그대로(상태
    차례 · 상태색 · 범례 없음 · 높이 max(160, 상태 수 × 30)). 토큰 색은 부르는 테마로 읽는다."""
    import altair as alt

    return (
        alt.Chart(frame)
        .mark_bar(cornerRadiusTopRight=3, cornerRadiusBottomRight=3)
        .encode(
            y=alt.Y(f"{column}:N", sort=list(colors), title=None),
            x=alt.X("설비대수:Q", title="설비 (대)", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                f"{column}:N",
                scale=alt.Scale(domain=list(colors), range=list(colors.values())),
                legend=None,
            ),
            tooltip=[f"{column}:N", alt.Tooltip("설비대수:Q", format=",.2~f")],
        )
        .properties(height=max(160, len(colors) * 30))
    )


def status_counts(status: pd.DataFrame) -> pd.DataFrame:
    """상태 분포 — 행이 아니라 설비를 센다(그 시점 보유 지분 합 · 상태 차례 · 반올림)."""
    from capa_simulation.services.equipment_contract import EQUIPMENT_STATUSES
    from capa_simulation.services.equipment_units import UNIT_COUNT_DECIMALS, UNIT_SHARE_COLUMN

    shares = status[UNIT_SHARE_COLUMN]
    return (
        shares.groupby(status["상태"])
        .sum()
        .reindex(EQUIPMENT_STATUSES, fill_value=0.0)
        .round(UNIT_COUNT_DECIMALS)
        .rename_axis("상태")
        .rename("설비대수")
        .reset_index()
    )


def status_figure(counts: pd.DataFrame, mode: str) -> dict[str, Any]:
    """상태 분포 그림 덩이 — 그 테마의 상태색으로 지은 Altair 그림의 Vega-Lite 꼴."""
    from capa_simulation.api import figures, vega_charts
    from capa_simulation.design import tokens

    picked: figures.Mode = "dark" if mode == "dark" else "light"
    chart = figures.build_in_mode(
        picked, lambda: count_chart(counts, "상태", dict(tokens.EQUIPMENT_STAGE_COLORS))
    )
    return vega_charts.altair_payload(chart, mode=picked)


def _unit_blocks(opened: Opened, ask: Ask, rows: Filtered, mode: str) -> dict[str, Any]:
    """호기 현황 › 상태 분포 · 호기 목록 — 제목 줄(제목 · 센 호기 수 값 글 + 풍선)과 결과."""
    from capa_simulation.components.equipment_explorer import (
        PROCESS_COLUMN,
        STATUS_COUNT_HELP,
        _rows_label,
        _with_parent,
    )
    from capa_simulation.services.equipment_contract import (
        ARRIVAL_DATE_COLUMN,
        EQUIPMENT_ID_COLUMN,
    )
    from capa_simulation.services.simulation_cache import get_equipment_status_as_of

    status = get_equipment_status_as_of(rows.equipment, rows.downtime, as_of=ask.as_of)
    out: dict[str, Any] = {
        f"{UNIT}.heading": {"items": [f"#### 호기 생애주기 상태 · {ask.as_of:%Y-%m-%d}"]},
        f"{UNIT}.value": {
            "items": [f"설비 마스터 {_rows_label(status)}"],
            "help": STATUS_COUNT_HELP,
        },
    }
    if ask.view == "호기 목록":
        columns = _with_parent(
            [EQUIPMENT_ID_COLUMN, PROCESS_COLUMN, "상태", ARRIVAL_DATE_COLUMN, "Qual일정"], status
        )
        out[f"{UNIT}.list"] = read_table(
            opened.labels.frame(status, PROCESS_COLUMN).loc[:, columns]
        )
        return out
    counts = status_counts(status)
    out[f"{UNIT}.counts"] = read_table(counts)
    out[f"{UNIT}.figure"] = status_figure(counts, mode)
    return out


def _lifecycle_blocks(
    opened: Opened, start: date, end: date, rows: Filtered, mode: str
) -> dict[str, Any]:
    """호기 현황 › 생애주기 일정 — 지금 `render_equipment_lifecycle_gantt` 의 그림 · 빈 글 · 자른
    줄."""
    from capa_simulation.api import figures
    from capa_simulation.auth import request_context
    from capa_simulation.components.equipment_explorer import PROCESS_COLUMN
    from capa_simulation.components.equipment_lifecycle_gantt import (
        DEFAULT_MAX_UNITS,
        build_equipment_lifecycle_gantt,
    )
    from capa_simulation.services.simulation_cache import get_lifecycle_gantt_spans

    spans = get_lifecycle_gantt_spans(rows.equipment, rows.downtime, start_date=start, end_date=end)
    shown = opened.labels.frame(spans, PROCESS_COLUMN)
    picked: figures.Mode = "dark" if mode == "dark" else "light"
    figure, hidden = figures.build_in_mode(
        picked, lambda: build_equipment_lifecycle_gantt(shown, today=opened.today)
    )
    out: dict[str, Any] = {f"{LIFECYCLE}.heading": {"items": [LIFECYCLE_HEADING]}}
    if figure is None:
        out[f"{LIFECYCLE}.empty"] = {"items": [LIFECYCLE_EMPTY]}
        return out
    # 그림 오른쪽 위 막대(그림 저장 · 표로 보기)는 설비 화면 내려받기 등급만(지금
    # grade_ui.chart_config).
    config: dict[str, Any] = {"staticPlot": False}
    if not request_context.screen_allowed("equipment.export"):
        config["displayModeBar"] = False
    out[f"{LIFECYCLE}.figure"] = figures.figure_payload(figure, mode=picked, config=config)
    if hidden:
        out[f"{LIFECYCLE}.more"] = {
            "items": [f"{DEFAULT_MAX_UNITS:,}행까지 · {hidden:,}행 더 있음"],
            "help": (
                f"호기 이름 순으로 {DEFAULT_MAX_UNITS:,}행만 그렸습니다 — 나머지는 조회 조건을 "
                "좁혀서 봅니다."
            ),
        }
    return out


def _inactive_blocks(opened: Opened, ask: Ask, rows: Filtered) -> dict[str, Any]:
    """비가동 호기 › 기준일 시점 · 그 달 전체(기준일이 든 달)."""
    from capa_simulation.components.equipment_explorer import (
        _INACTIVE_COLUMNS,
        _INACTIVE_MONTH_COLUMNS,
        INACTIVE_MONTH_HELP,
        PROCESS_COLUMN,
        _rows_label,
        _with_parent,
    )
    from capa_simulation.services.simulation_cache import (
        get_inactive_equipment,
        get_inactive_equipment_month,
    )

    out: dict[str, Any] = {}
    columns: Sequence[str]
    if ask.view == MONTH_VIEW:
        _, inactive = get_inactive_equipment_month(rows.equipment, rows.downtime, month=ask.as_of)
        label = _rows_label(inactive, partial=True)
        out[f"{INACTIVE}.heading"] = {
            "items": [f"#### 비가동 호기 · {ask.as_of:%Y-%m} 달 전체 · {label}"],
            "help": INACTIVE_MONTH_HELP,
        }
        columns = _INACTIVE_MONTH_COLUMNS
        empty = INACTIVE_MONTH_EMPTY
    else:
        inactive = get_inactive_equipment(rows.equipment, rows.downtime, as_of=ask.as_of)
        label = _rows_label(inactive, partial=True)
        out[f"{INACTIVE}.heading"] = {
            "items": [f"#### 비가동 호기 · {ask.as_of:%Y-%m-%d} · {label}"]
        }
        columns = _INACTIVE_COLUMNS
        empty = INACTIVE_EMPTY
    if inactive.empty:
        # 목록 구획의 빈 결과는 값(「없음」)이라 평문 한 줄이다.
        out[f"{INACTIVE}.empty"] = {"items": [empty]}
        return out
    shown = list(_with_parent(columns, inactive))
    out[f"{INACTIVE}.table"] = read_table(
        opened.labels.frame(inactive, PROCESS_COLUMN).loc[:, shown]
    )
    return out


def _more_blocks(
    opened: Opened,
    ask: Ask,
    query: Mapping[str, str],
    rows: Filtered,
    start: date,
    end: date,
    mode: str,
) -> dict[str, Any]:
    """Qual 일정 · 단계 전환 — 두 보기 · 두 표현을 함께(`equipment_explore_views`)."""
    from capa_simulation.api import figures

    picked: figures.Mode = "dark" if mode == "dark" else "light"
    if ask.question == more.QUAL:
        return more.qual_blocks(
            SUMMARY,
            rows.equipment,
            rows.downtime,
            as_of=ask.as_of,
            labels=opened.labels,
            mode=picked,
        )
    return more.transition_blocks(
        SUMMARY,
        rows.equipment,
        query,
        start=start,
        end=end,
        as_of=ask.as_of,
        labels=opened.labels,
        mode=picked,
    )


def main_blocks(opened: Opened, query: Mapping[str, str], mode: str) -> dict[str, Any]:
    """그 볼 내용 · 보기 한 결과의 덩이와 그 회차 Summary 알림."""
    from capa_simulation.components.equipment_explorer import UNIT_NAME_VIEWS
    from capa_simulation.components.literal_markdown import markdown_safe_tildes
    from capa_simulation.persistence.equipment_cache import load_process_cutoff

    ask = ask_of(query, opened.today)
    rows = filtered_frames(opened, query)
    # 호기가 없으면 지금 화면은 탐색기를 부르지 않아 호기 알림(EQ-20 · EQ-22 · EQ-21)을 내지도
    # 걷지도 않는다(`empty_fleet`).
    fleet = not empty_fleet(opened)
    notes = [
        *common_notes(opened, load_process_cutoff(opened.equipment_db)),
        *(unit_notes(opened, rows.all_equipment) if fleet else []),
    ]
    if fleet and ask.question == "호기 현황" and ask.view in UNIT_NAME_VIEWS:
        notes.append(unconfirmed_note(opened, rows.all_equipment))
    first, last = default_period(opened.today)
    start, end = _day(query.get("start"), first), _day(query.get("end"), last)
    out: dict[str, Any] = {
        ASKED: {
            "question": ask.question,
            "view": ask.view,
            "as_of": ask.as_of.isoformat(),
            "uses_period": ask.uses_period,
            "uses_as_of": ask.uses_as_of,
        },
        ALERTS: {"items": notes},
    }
    if not fleet:
        # 호기 없는 화면(12-06 물음 1 (가))은 볼 내용 결과 · 조회일 오류 · 거름 표지가 서지 않고
        # 그 회차 알림만이다 — 화면은 이 창구를 부르지 않는다
        # (`available_equipment_view.no_fleet_blocks`).
        return out
    if ask.uses_period and start > end:
        out[ERROR] = {"items": [PERIOD_ERROR]}
        return out
    if ask.question == more.TRANSITION:
        out[FILTERS] = {"items": more.transition_filter_items(query)}
    try:
        if ask.question == "비가동 호기":
            out.update(_inactive_blocks(opened, ask, rows))
        elif ask.question in more.QUESTIONS:
            out.update(_more_blocks(opened, ask, query, rows, start, end, mode))
        elif ask.view == LIFECYCLE_VIEW:
            out.update(_lifecycle_blocks(opened, start, end, rows, mode))
        else:
            out.update(_unit_blocks(opened, ask, rows, mode))
    except ValueError as error:
        # 지금 `render_data_error(markdown_safe_tildes(exc), code="EQ-09", text=…)` — 결과 자리에는
        # 「데이터 Error」 마크(글이 빈 상태 글이면 회색 한 줄 — place_html)만, 오류 글은 사건 알림
        # EQ-09 (data_error_note — 짧은 글 「설비 조회 결과를 그리지 못했습니다」)로 그 회차 알림
        # 끝에.
        out.update(data_error_blocks(markdown_safe_tildes(error), notes))
    return out


def data_error_blocks(message: str, notes: list[dict[str, Any]]) -> dict[str, Any]:
    """`data_error_mark.render_data_error(message, code="EQ-09", text=DATA_ERROR_TEXT)` 의 새 앱 꼴
    — 자리 덩이 `main.data_error`(마크 · 둘째 칸 글, 빈 상태 글이면 회색 한 줄)와 사건 알림 한
    칸(`notes` 끝)."""
    from capa_simulation.api.react_words import data_error_note
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    note = dict(data_error_note(message, code="EQ-09", text=DATA_ERROR_TEXT))
    if not note.get("page"):
        note["page"], note["href"] = TITLE, VIEW
    notes.append(note)
    state = empty_state(message)
    return {
        DATA_ERROR: {
            "code": "EQ-09",
            "mark": None if state is not None else MARK_LABEL,
            "next": None if state is not None else MARK_NEXT,
            "line": None if state is None else state.line,
        }
    }


# 화면 값 묶음이 들이지 않는 무거운 모듈(Gantt 의 plotly.express 등) — 같은 잠금 안에서 한 번.
_LAZY_MODULES: Final = (
    "capa_simulation.api.equipment_loader",
    "capa_simulation.components.equipment_lifecycle_gantt",
    "capa_simulation.components.literal_markdown",
    "capa_simulation.services.schedule_confirmation",
)
_warmed: dict[str, bool] = {"done": False}


def warm_imports() -> None:
    import importlib

    from capa_simulation.api import space_editor

    if _warmed["done"]:
        return
    with space_editor._IMPORT_LOCK:
        if _warmed["done"]:
            return
        for name in _LAZY_MODULES:
            importlib.import_module(name)
        _warmed["done"] = True


def main_view(query: Mapping[str, str]) -> dict[str, Any]:
    opened = open_view(query)
    warm_imports()
    mode = "dark" if query.get("theme") == "dark" else "light"
    return {"blocks": main_blocks(opened, query, mode), "meta": _meta(opened)}


async def main_route(request: Request) -> JSONResponse:
    """GET /views/available-equipment/main — Summary › Main 가용대수 밖 볼 내용 한 결과."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(main_view, query))
    except more.ExploreError as error:
        return _refuse(ViewError(422, error.code, error.message))
    except ViewError as error:
        return _refuse(error)
    except EquipmentUnreadable as unreadable:
        # 설비 DB 를 읽지 못한 회차 — 화면 값 창구가 「데이터 Error」 자리 · EQ-09 로 알리고 탭을
        # 내린다. 기억한 탭이 Summary › Main(가용대수 밖 볼 내용)이라 같이 뜬 이 요청은 빈 덩이로
        # (콘솔 · 둘째 알림 없이 — 「Static 대비 일정」 창구와 같은 꼴).
        return _reply({"blocks": {}, "meta": unreadable_meta(unreadable)})


ROUTES: Final[tuple[Route, ...]] = (Route(MAIN_PATH, main_route, methods=["GET"]),)

__all__ = ["MAIN_PATH", "ROUTES", "TITLE", "VIEWS", "main_blocks", "main_view"]

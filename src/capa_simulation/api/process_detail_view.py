# Purpose: 공정 Capa 상세 화면 값 · 경로 인자 · 호기 CSV · 시트 엑셀을 세션 없이 짓는다.

"""공정 Capa 상세 창구 몫(`GET /api/v1/views/process-capa-detail` · `…/route-factors` ·
`…/units.csv` · `…/sheet.xlsx`).

지금 화면(`app_pages/process_capa_detail.py`)은 페이지 파일 안에서 계산을 조립한다(판정 기준 → 공통
입구 → 유효 기간 → 확보율 → 공정 · 달 → 설비 일정 → 요약 · UPEH 가정 · 계획 → 캔버스 · 근거 카드).
화면 파일은 import 하면 화면을 그려 부를 수 없어, 그 조립을 **세션 칸 없이** 여기 한 벌 다시
짓는다 — 부르는 계산 · 그림 · 글 함수는 지금 화면이 부르는 것 그대로다(`services.*` ·
`process_capa_view` 의 순수 함수 · `process_capa_canvas` · `process_capa_workbook`). 세션을 읽는
갈래는 이렇게 바꾼다.

- 공정 · 달(`resolve_process_and_month`) — 질의 `process` · `month` · `keep` · `from`(브라우저가 든
  지금 공정 · 들어온 길). 비면 기본값(조회기간 최저 확보율 공정 · 그 공정의 첫 확보 기준 미달
  달)이다.
- 설비 시나리오(`resolve_equipment_session`) — 새 세션 기본값(최신 공식 발행 →
  `space_editor.open_session`). 사이드바 설비 시나리오 고르기는 이 판에 없다(가정 — 반환
  assumptions).
- 화면 값(구획 · 비가동 기준 · ④ 보기 · 제품별 소요대수 · 분류 · 제품 거르기 · 더 보기 둘) · UPEH
  가정(% · 구간) — 질의(결정 7 — 브라우저 값, 요청마다 싣는다).
- 「오늘」 — `api.app.served_meta()` 가 읽은 날(서버 시계 자리 한 곳 —
  `tests/test_server_clock_sites.py`).
- 알림 — `alerts.state_note(..., pageless=True)` 로 짓고 화면 · 주소를 붙인다(Static Capa 와 같은
  길).

캔버스는 지금 그림 쌍(라벨 Figure · 월 Figure)을 그대로 싣는다(설계 `screens-calc.md` 8장 「복잡한
시트는 먼저 그대로 얹는다」). 지금 보는 달 표지는 그림에 굽지 않고 화면이 덧칠한다(지금과 같다 —
`header_height` · `height` · 열 폭을 싣는다). 근거 카드는 **모든 달 몫**을 미리 싣는다(달 칸 누름
왕복 0 — 설계 5장 ⑧ 권고).

계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import calc_entry

if TYPE_CHECKING:
    import pandas as pd

VIEW: Final = "process_capa_detail"
TITLE: Final = "공정 Capa 상세"
VIEW_PATH: Final = "/views/process-capa-detail"
ROUTE_FACTORS_PATH: Final = "/views/process-capa-detail/route-factors"
UNITS_CSV_PATH: Final = "/views/process-capa-detail/units.csv"
SHEET_XLSX_PATH: Final = "/views/process-capa-detail/sheet.xlsx"
# 화면 글 — `app_pages/process_capa_detail.py` 와 같은 값(시험이 묶는다).
CARD_LABEL: Final = "공정 상세 조건"
CARD_ICON: Final = "troubleshoot"
OFFICIAL_BADGE: Final = ":gray-badge[Static · Core Data]"
NO_PROCESS_TEXT: Final = "조회기간에 확보율을 낼 공정이 없습니다."
HOME_RATE_TOLERANCE: Final = 1e-9
SHORTENING_LINK_OFFICIAL_HELP: Final = (
    "필요 단축 일정은 사이드바의 설비 시나리오 기준입니다(이 화면은 HOME 칸에서 들어와 공식 설비 "
    "시나리오)."
)
UPEH_SCOPE_HELP: Final = (
    "이 세션만입니다 — Static 확보율·HOME·공식버전은 그대로이고, ② ~ ④·KPI·이 공정 단축 일정 "
    "CSV 는 가정 계획입니다."
)
INVERSE_HELP: Final = (
    "역산은 구간 안 달만 보고 앞 달 단축이 넘겨 주는 몫을 빼서 보수적입니다(실제보다 큰 %)."
)
INVERSE_NONE_MARK: Final = "역산 없음"
INVERSE_NONE_HELP: Final = "적용 구간이 이 화면 기간과 겹치지 않아 역산하지 않습니다."
PRODUCT_FILTER_HELP: Final = (
    "본문 「제품별 소요대수」를 펼친 행에만 걸립니다 — 고르지 않은 제품의 소요는 「그 밖」 한 행에 "
    "합쳐 소요대수 합은 그대로입니다."
)
EXPAND_HELP: Final = (
    "켜면 ① · ② 소요대수 아래에 분류별 행이 펼쳐집니다. 사이드바 제품 거르기는 이 행에만 걸립니다. "
    "① · ② 가 모두 접혀 있으면 쓰지 않습니다."
)
STEPS_HELP: Final = (
    "확보 기준 미달 공정(판정이 확보가 아닌 달이 있는 공정)을 조회기간 최저 확보율이 낮은 차례로 "
    "넘깁니다. 옮기면 그 공정의 첫 미달 달을 엽니다."
)
BACK_TO_SHORTENING_HELP: Final = (
    "필요 단축 일정으로 돌아가 이 공정 카드를 맨 위에 강조합니다(공정 필터는 그대로)."
)
CLOSING_LINK_LABEL: Final = "필요 단축 일정에서 전체 공정·진척 비교 보기"
# 개편 들어오는 길(views-23 Static Capa 줄 · views-08 산출 결과 「미달 첫 달」 칸) — 목록 줄 · 칸을
# 누르면 그 공정 · 그 달로 열리는 길의 주소 `from` 낱말 · 출처 띠 머리 · 돌아가기 단추(지금 앱
# process_detail_state 는 고치지 않고 이 서버에만 둔다). 다시 펴는 구획은 지금 HOME 칸 길처럼
# ① Static(두 목록 모두 Static 확보율 판정).
FROM_STATIC: Final = "static"
FROM_CALC: Final = "calc"
ROUTE_BANDS: Final[Mapping[str, tuple[str, str, str, str]]] = {
    FROM_STATIC: (
        "Static Capa 에서 열었습니다",
        "Static Capa",
        "static_capa",
        "Static Capa 로 돌아갑니다 — 표 정렬 · 스크롤은 떠날 때 그대로입니다.",
    ),
    FROM_CALC: (
        "산출 결과에서 열었습니다",
        "산출 결과",
        "calculation_result",
        "산출 결과로 돌아갑니다 — 가로 스크롤 · 접힘은 떠날 때 그대로입니다.",
    ),
}
ROUTE_SECTIONS: Final[Mapping[str, str]] = {FROM_STATIC: "summary", FROM_CALC: "summary"}
ERROR_CODE: Final = "PD-01"
ERROR_TEXT: Final = "공정 Capa 상세를 준비하지 못했습니다"
# 질의 값 꼴.
_FLAGS: Final = frozenset({"1", "true", "on", "yes"})
# HOME 칸 출처의 구획(`h_section`) — HOME 은 누른 그림 이름(lob · key_process · bottleneck)을
# 싣고 이 화면이 지금 구획 이름(process_detail_state.HOME_*_SECTION — 지금 open_clicked_home_cell
# 이 그림마다 넘기는 이름)으로 읽는다. 모르는 값은 그대로.
_HOME_SECTION_SLUGS: Final = ("lob", "key_process", "bottleneck")


_ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")


def plain(text: str | None) -> str | None:
    """마크다운 자리 글(`literal_markdown` · `quoted` 가 구두점을 막은 글) → 평문 자리 글.

    새 화면은 서버 글을 글자 그대로(마크다운 해석 없이) 그리므로 막은 역슬래시를 걷는다 — 지문
    덩이(`items`)는 지금 화면과 같은 마크다운 글 그대로 둔다."""
    return None if text is None else _ESCAPED.sub(r"\1", text)


class QueryError(ValueError):
    """질의 값이 꼴 밖이다 — 창구가 422 로 거절한다."""


# --------------------------------------------------------------------------- 질의
@dataclass(frozen=True)
class Ask:
    """무엇을 열지 — 브라우저가 든 지금 공정 · 들어온 길(지금 앱의 전달 칸 · 주소 인자 몫)."""

    process: str | None = None
    month: int | None = None
    # 공정 칸으로 공정을 바꾼 회차 — 그 공정의 첫 미달 달, 미달이 없으면 이 달(보던 달).
    keep: int | None = None
    source: str | None = None
    card: Mapping[str, str] = field(default_factory=dict)
    home: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ViewOptions:
    """화면 값(브라우저 — 요청마다 싣는다)."""

    collapsed: frozenset[str] = frozenset()
    basis: str = "static"
    units_view: str = "all"
    expand: bool = False
    split: str = "제품정보"
    products: tuple[str, ...] = ()
    show_all_units: bool = False
    show_all_arrows: bool = False
    upeh_percent: int = 100
    upeh_start: int | None = None
    upeh_end: int | None = None


def _int_month(raw: str | None, name: str) -> int | None:
    value = (raw or "").replace("-", "").strip()
    if not value:
        return None
    if not (value.isdigit() and len(value) == 6 and 1 <= int(value[4:]) <= 12):
        raise QueryError(f"{name} 달 꼴이 아닙니다: {raw}")
    return int(value)


def _flag(raw: str | None) -> bool:
    return (raw or "").strip().lower() in _FLAGS


def _home_section(raw: str | None) -> str:
    """HOME 그림 이름 → 출처 띠의 구획 이름(지금 HOME_LOB_SECTION · HOME_KEY_PROCESS_SECTION ·
    HOME_BOTTLENECK_SECTION)."""
    from capa_simulation.process_detail_state import (
        HOME_BOTTLENECK_SECTION,
        HOME_KEY_PROCESS_SECTION,
        HOME_LOB_SECTION,
    )

    text = (raw or "").strip()
    names = dict(
        zip(
            _HOME_SECTION_SLUGS,
            (HOME_LOB_SECTION, HOME_KEY_PROCESS_SECTION, HOME_BOTTLENECK_SECTION),
            strict=True,
        )
    )
    return names.get(text, text)


def parse_ask(query: Mapping[str, str]) -> Ask:
    """`process` · `month` · `keep` · `from` · 카드 값(`target` · `period` · `shortened` · `new` ·
    `eq`) · HOME 칸 값(`h_*`)."""
    from capa_simulation.process_detail_state import (
        EQUIPMENT_PARAM,
        NEW_PARAM,
        PERIOD_PARAM,
        SHORTENED_PARAM,
        TARGET_PARAM,
    )

    process = (query.get("process") or "").strip() or None
    card = {
        name: str(query[name])
        for name in (TARGET_PARAM, PERIOD_PARAM, SHORTENED_PARAM, NEW_PARAM, EQUIPMENT_PARAM)
        if query.get(name)
    }
    home = {name: str(value) for name, value in query.items() if name.startswith("h_") and value}
    return Ask(
        process=process,
        month=_int_month(query.get("month"), "month"),
        keep=_int_month(query.get("keep"), "keep"),
        source=(query.get("from") or "").strip() or None,
        card=card,
        home=home,
    )


def parse_options(query: Any) -> ViewOptions:
    """`collapsed`(쉼표 구획 id) · `basis` · `units_view` · `expand` · `split` ·
    `product`(여러 번) ·
    `show_all_units` · `show_all_arrows` · `upeh`(%) · `upeh_from` · `upeh_to`."""
    from capa_simulation.components.process_capa_canvas import (
        BASIS_SCHEDULE,
        BASIS_STATIC,
        SECTION_IDS,
        UNITS_ALL,
        UNITS_SHORTENING,
    )
    from capa_simulation.services.process_capa_detail import (
        DEFAULT_PRODUCT_SPLIT,
        PRODUCT_DEMAND_SPLITS,
    )
    from capa_simulation.services.upeh_assumption import PERCENT_MAX, PERCENT_MIN

    collapsed = frozenset(
        part.strip() for part in (query.get("collapsed") or "").split(",") if part.strip()
    )
    unknown = collapsed - set(SECTION_IDS)
    if unknown:
        raise QueryError(f"모르는 구획: {', '.join(sorted(unknown))}")
    basis = (query.get("basis") or BASIS_STATIC).strip()
    if basis not in (BASIS_STATIC, BASIS_SCHEDULE):
        raise QueryError(f"비가동 기준 값이 아닙니다: {basis}")
    units_view = (query.get("units_view") or UNITS_ALL).strip()
    if units_view not in (UNITS_ALL, UNITS_SHORTENING):
        raise QueryError(f"④ 보기 값이 아닙니다: {units_view}")
    split = (query.get("split") or DEFAULT_PRODUCT_SPLIT).strip()
    if split not in PRODUCT_DEMAND_SPLITS:
        raise QueryError(f"분류 값이 아닙니다: {split}")
    raw_percent = (query.get("upeh") or "").strip()
    percent = 100
    if raw_percent:
        if not raw_percent.lstrip("-").isdigit():
            raise QueryError(f"UPEH 가정 % 꼴이 아닙니다: {raw_percent}")
        # 지금 칸(`_settle_percent`)과 같다 — 범위 밖 값은 가까운 끝으로.
        percent = max(PERCENT_MIN, min(PERCENT_MAX, int(raw_percent)))
    getlist = getattr(query, "getlist", None)
    products = tuple(
        str(item).strip()
        for item in (getlist("product") if getlist else [query.get("product") or ""])
        if str(item).strip()
    )
    return ViewOptions(
        collapsed=collapsed,
        basis=basis,
        units_view=units_view,
        expand=_flag(query.get("expand")),
        split=split,
        products=products,
        show_all_units=_flag(query.get("show_all_units")),
        show_all_arrows=_flag(query.get("show_all_arrows")),
        upeh_percent=percent,
        upeh_start=_int_month(query.get("upeh_from"), "upeh_from"),
        upeh_end=_int_month(query.get("upeh_to"), "upeh_to"),
    )


# --------------------------------------------------------------------------- 한 번의 계산
@dataclass
class Done:
    """한 번의 계산 결과 — 덩이 · 경로 인자 · CSV · 엑셀이 함께 쓴다."""

    source: calc_entry.CalcSource
    selected: tuple[int, int]
    today: date
    labels: Any
    options: ViewOptions
    ask: Ask
    thresholds: Any = None
    start: int = 0
    end: int = 0
    stage: str | None = None
    error: str | None = None
    alert: dict[str, Any] | None = None
    months: tuple[int, ...] = ()
    process_options: tuple[str, ...] = ()
    process: str | None = None
    month: int | None = None
    entry: Any = None
    events: list[dict[str, Any]] = field(default_factory=list)
    view: Any = None
    summary: Any = None
    official_kpis: Any = None
    kpis: Any = None
    assumption: Any = None
    upeh_options: tuple[int, ...] = ()
    upeh_token: Any = ()
    assumed_summary: Any = None
    dynamic: Any = None
    readiness: Any = None
    dynamic_error: str = ""
    dynamic_badge: str = ""
    session: Any = None
    shown_session: Any = None
    equipment_here: str | None = None
    equipment_error: str = ""
    legacy_note: dict[str, Any] | None = None
    unmerged_note: dict[str, Any] | None = None
    usage_names: list[str] = field(default_factory=list)
    usage_full: str = ""
    closing_marks: list[tuple[str, str]] = field(default_factory=list)
    shortening_link_help: str | None = None
    steps: Any = None
    constraint_ready: bool = False
    constraint_help: str | None = None
    product_options: tuple[str, ...] = ()
    demand_bases: int = 0
    home_rates: Mapping[int, float | None] | None = None
    capacity_key: Any = None
    order_key: str = ""
    display_order: Any = None
    file_names: Any = None
    units_export: Any = None
    units_csv: bytes | None = None


def today_of_server() -> date:
    """서버가 이 요청에서 본 업무 오늘 — `served_meta` 한 자리(지문 도구가 얼린 날)."""
    from capa_simulation.api.app import served_meta

    return date.fromisoformat(str(served_meta()["today"]))


def _stop(done: Done, message: str, stage: str) -> Done:
    note = _page_error(message, text=ERROR_TEXT)
    done.error, done.stage, done.alert = message, stage, note
    return done


def _home_flags(done: Done) -> tuple[bool, bool, bool]:
    """(확보율 보정, 선행 B/O, EDP 포함) — HOME 에서 왔으면 누른 그때의 조건, 아니면 HOME 토글.

    지금 HOME 토글은 브라우저 값이라 질의 `h_exec` · `h_adv` · `h_edp` 로 받는다(비면 HOME 기본값
    `HOME_TOGGLE_DEFAULTS`)."""
    from capa_simulation.home_state import (
        ADVANCE_TOGGLE_KEY,
        EDP_TOGGLE_KEY,
        EXECUTION_TOGGLE_KEY,
        HOME_TOGGLE_DEFAULTS,
    )

    home = done.ask.home

    def flag(name: str, key: str) -> bool:
        return _flag(home[name]) if name in home else bool(HOME_TOGGLE_DEFAULTS[key])

    return (
        flag("h_exec", EXECUTION_TOGGLE_KEY),
        flag("h_adv", ADVANCE_TOGGLE_KEY),
        flag("h_edp", EDP_TOGGLE_KEY),
    )


def _home_rates(done: Done, securement_rate: pd.DataFrame) -> dict[int, float | None] | None:
    """HOME 표시 확보율 줄 — 화면 파일 `home_rates_or_none` 과 같은 길(같은 캐시 키)."""
    import pandas as pd

    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import (
        load_global_advance_load,
        load_global_execution_capacity,
        load_global_past_data,
        load_global_process_group,
    )
    from capa_simulation.services.advance_load import (
        advance_target_processes,
        build_advance_load_ratio,
    )
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.past_data import display_month_range
    from capa_simulation.services.process_capa_detail import home_display_rates
    from capa_simulation.services.simulation_cache import (
        build_home_simulation_cache_key,
        get_home_lob_without_edp,
        get_home_simulation,
    )

    show_execution, show_advance, include_edp = _home_flags(done)
    if not show_execution and not show_advance:
        return None
    database = done.source.database
    references = done.source.reference_tables
    tables = done.source.active["tables"]

    def advance_ratio() -> pd.DataFrame | None:
        from capa_simulation.home_state import HOME_TOGGLE_DEFAULTS, PAST_DATA_TOGGLE_KEY

        source_range = available_month_range(references["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
        include_past = (
            _flag(done.ask.home["h_past"])
            if "h_past" in done.ask.home
            else bool(HOME_TOGGLE_DEFAULTS[PAST_DATA_TOGGLE_KEY])
        )
        past_months = (
            [int(m) for m in load_global_past_data(database).monthly["생산계획년월"]]
            if include_past
            else []
        )
        shown = display_month_range(done.selected, source_range, past_months)
        if shown.empty:
            return None
        from capa_simulation.persistence.cache import load_global_route_load_exceptions

        key = build_home_simulation_cache_key(
            reference_version=done.source.reference_version,
            scenario_token=done.source.content_token,
            start_month=shown.start,
            end_month=shown.end,
            display_order=references["RQ_DISPLAY_ORDER"],
            route_exceptions=load_global_route_load_exceptions(database).declaration,
        )
        if include_edp:
            density = get_home_simulation(
                key,
                _tables=tables,
                _display_order=references["RQ_DISPLAY_ORDER"],
                _reference_tables=references,
            )[0]
        else:
            density = get_home_lob_without_edp(
                key, _tables=tables, _display_order=references["RQ_DISPLAY_ORDER"]
            )[0]
        return build_advance_load_ratio(density, load_global_advance_load(database).rows)

    try:
        rates = home_display_rates(
            securement_rate,
            process=str(done.process),
            months=list(done.months),
            execution_rows=(
                load_global_execution_capacity(database).rows if show_execution else None
            ),
            advance_ratio=advance_ratio() if show_advance else None,
            advance_processes=(
                advance_target_processes(load_global_process_group(database).assignments)
                if show_advance
                else ()
            ),
        )
    except BOOTSTRAP_ERRORS:
        return None
    raw = dict(
        zip(
            done.summary["생산계획년월"].astype("int64").tolist(),
            pd.to_numeric(done.summary["확보율"], errors="coerce").tolist(),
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


def _entry(done: Done, securement_rate: pd.DataFrame, picker: Sequence[Any]) -> Any:
    """공정 · 달 — 화면 파일 `resolve_process_and_month` 의 세션 없는 꼴(들어온 길 → 브라우저가 든
    공정 → 기본값). 넘겨받은 공정이 목록에 없으면 기본 공정(`PD-02`), 달이 축 밖이면 기본
    달(`PD-03`)."""
    from capa_simulation.process_detail_state import (
        EQUIPMENT_BASIS_OFFICIAL,
        FROM_HOME,
        FROM_SHORTENING,
        ProcessDetailEntry,
        ProcessDetailRequest,
        _finite,
        _shortening_origin,
        first_shortfall_month,
        lowest_rate_process,
    )

    options = list(done.process_options)
    axis = list(done.months)
    process_column = securement_rate["공정"].astype("string").str.strip()

    def default_process() -> str | None:
        chosen = lowest_rate_process(picker)
        return chosen if chosen in options else (options[0] if options else None)

    def named_month(process: str | None) -> int | None:
        if process is None:
            return None
        rows = securement_rate.loc[process_column.eq(process).fillna(False)]
        value = first_shortfall_month(
            zip(rows["생산계획년월"].tolist(), rows["확보율"].tolist(), strict=True),
            done.thresholds,
        )
        return value if value in axis else None

    def default_month(process: str | None) -> int | None:
        value = named_month(process)
        return value if value is not None else (axis[0] if axis else None)

    ask = done.ask
    entered = ask.source is not None or ask.month is not None
    missing = None
    if ask.process is not None and ask.process in options:
        process: str | None = ask.process
    else:
        missing = ask.process
        process = default_process()
    month_outside = None
    if ask.month is not None and ask.month in axis:
        month: int | None = ask.month
    elif ask.month is not None or (entered and missing is None and ask.process is not None):
        month_outside = ask.month
        month = default_month(process)
    elif ask.keep is not None:
        named = named_month(process)
        month = named if named is not None else (ask.keep if ask.keep in axis else None)
        month = month if month is not None else default_month(process)
    else:
        month = default_month(process)
    origin = None
    card = None
    basis = None
    if process is not None and ask.source == FROM_HOME and ask.process == process:
        home = ask.home

        def number(name: str) -> float | None:
            return _finite(home.get(name))

        origin = ProcessDetailRequest(
            process=process,
            month=ask.month,
            source=FROM_HOME,
            section=_home_section(home.get("h_section")),
            displayed_rate=number("h_rate"),
            raw_rate=number("h_raw"),
            available=number("h_avail"),
            required=number("h_req"),
            execution_delta=number("h_delta") or 0.0,
            show_advance=_flag(home.get("h_adv")),
            show_execution=_flag(home.get("h_exec")),
            include_edp=_flag(home.get("h_edp")),
        )
        basis = EQUIPMENT_BASIS_OFFICIAL
    if process is not None and ask.source == FROM_SHORTENING and ask.process == process:
        card = _shortening_origin(process, dict(ask.card))
    return ProcessDetailEntry(
        process=process,
        month=month,
        origin=origin,
        missing_process=missing if ask.process is not None and missing else None,
        month_outside=month_outside,
        scroll_month=month,
        source=ask.source,
        shortening_origin=card,
        equipment_basis=basis,
    )


def compute(
    source: calc_entry.CalcSource,
    selected: tuple[int, int],
    ask: Ask,
    options: ViewOptions,
    *,
    today: date | None = None,
) -> Done:
    """지금 화면과 같은 차례로 계산한다. 멈추면 `error` 에 글 · `alert` 에 PD-01."""
    import pandas as pd

    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        NO_DEMAND_MESSAGE,
        bootstrap_error_message,
        calculation_stop_notice,
    )
    from capa_simulation.persistence.cache import (
        load_global_route_load_exceptions,
        load_global_securement_threshold,
    )
    from capa_simulation.process_detail_state import first_shortfall_month
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.process_picker import build_process_picker_summary
    from capa_simulation.services.simulation_cache import (
        check_scenario_capacity,
        display_order_digest,
        get_display_ordered_values,
        get_prepared_display_order,
        get_scenario_securement_rate,
        scenario_cache_key,
    )

    database = source.database
    day = today or today_of_server()
    done = Done(
        source=source,
        selected=selected,
        today=day,
        labels=process_labels(database),
        options=options,
        ask=ask,
    )
    try:
        done.thresholds = load_global_securement_threshold(database).thresholds
    except BOOTSTRAP_ERRORS as exc:
        # 멈춘 회차에도 설비 시나리오 줄은 잠그지 않고 선다(2026-11-10 답 Q2-29).
        _stopped_equipment(done)
        return _stop(done, bootstrap_error_message(exc), "threshold")
    active = source.active
    tables = active["tables"]
    references = dict(source.reference_tables)
    try:
        first, last = available_month_range(tables["RQ_REQB"], "RQ_REQB")
        start, end = max(selected[0], first), min(selected[1], last)
        if start > end:
            done.stage = "unavailable"
            raise ValueError(
                f"{NO_DEMAND_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
            )
        done.start, done.end = start, end
        done.stage = "applied"
        route = load_global_route_load_exceptions(database)
        key = scenario_cache_key(
            source.reference_version, active, start, end, route_exceptions=route.declaration
        )
        done.capacity_key = key
        try:
            rate = get_scenario_securement_rate(
                key,
                _scenario_tables=tables,
                _reference_tables=references,
                _available_equipment=scenario_month_table(active, "RQ_EQP_AVBL", start, end),  # type: ignore[arg-type]
            )
        except BOOTSTRAP_ERRORS:
            try:
                check_scenario_capacity(key, _scenario_tables=tables, _reference_tables=references)
            except ValueError:
                done.stage = "stopped"
                raise
            raise
        done.months = tuple(
            sorted({int(m) for m in rate["생산계획년월"] if start <= int(m) <= end})
        )
        done.order_key = display_order_digest(references["RQ_DISPLAY_ORDER"])
        done.display_order = get_prepared_display_order(references["RQ_DISPLAY_ORDER"])
        column = rate["공정"].astype("string").str.strip()
        done.process_options = tuple(
            get_display_ordered_values(
                pd.DataFrame({"공정": sorted(column.dropna().unique().tolist())}),
                done.order_key,
                PAGE_CALCULATION,
                TAB_SECUREMENT,
                _display_order=done.display_order,
            )
        )
    except BOOTSTRAP_ERRORS as exc:
        stop = calculation_stop_notice(exc, labels=done.labels)
        message = bootstrap_error_message(exc, labels=done.labels) if stop is None else stop.message
        _stopped_equipment(done)
        return _stop(done, message, done.stage or "stopped")
    picker = build_process_picker_summary(
        rate,
        list(done.process_options),
        start_month=done.start,
        end_month=done.end,
        thresholds=done.thresholds,
    )
    done.entry = _entry(done, rate, picker)
    done.process, done.month = done.entry.process, done.entry.month
    _equipment(done)
    if done.process is None or done.month is None:
        done.stage = "no_process"
        return done
    process = str(done.process)
    try:
        _assemble(done, rate)
    except BOOTSTRAP_ERRORS as exc:
        return _stop(done, bootstrap_error_message(exc), "stopped")

    def month_of(name: str) -> int | None:
        rows = rate.loc[column.eq(name).fillna(False)]
        return first_shortfall_month(
            zip(rows["생산계획년월"].tolist(), rows["확보율"].tolist(), strict=True),
            done.thresholds,
        )

    from capa_simulation.process_detail_state import ProcessSteps, process_steps
    from capa_simulation.services.process_picker import shortfall_order

    try:
        done.steps = process_steps(shortfall_order(picker), process, month_of=month_of)
    except BOOTSTRAP_ERRORS:
        done.steps = ProcessSteps(previous=None, following=None, position=None, total=0)
    return done


def _stopped_equipment(done: Done) -> None:
    """화면 입력(`process_page_inputs`)에서 멈춘 회차의 설비 줄 — 지금 화면은 잠그지 않은 설비
    시나리오 줄(`render_stopped_equipment_scenario_row` — SB-20)만 세우고, 옛 배포 흔적
    경고(SB-19 — `render_legacy_trace_warning`)는 설비를 여는 뒤 갈래 몫이라 서지 않는다(제약
    시뮬레이션과 같다)."""
    _equipment(done)
    done.legacy_note = None


def _equipment(done: Done) -> None:
    """설비 시나리오 · 저장본 · Cut-off · 입력 비가동 — 고른 쌍(없으면 공식). 못 읽으면 까닭."""
    import pandas as pd

    from capa_simulation import settings
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.api.space_editor import open_session
    from capa_simulation.components.equipment_scenario_status import equipment_basis_label
    from capa_simulation.equipment_scenario_activation import (
        official_session,
        official_snapshot_for,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.process_detail_state import EQUIPMENT_BASIS_OFFICIAL
    from capa_simulation.services.manual_downtime import ManualDowntime

    done.extra_cutoff = pd.DataFrame()  # type: ignore[attr-defined]
    done.extra_manual = ManualDowntime()  # type: ignore[attr-defined]
    try:
        path = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
        session = open_session(path)
        done.session = session
        if done.entry is not None and done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL:
            done.shown_session = official_session(session, official_snapshot_for(path, session))
        else:
            done.shown_session = session
        done.extra_cutoff = load_process_cutoff(path)  # type: ignore[attr-defined]
        # 그리는 한 벌(HOME 에서 들어온 방문이면 공식)의 리비전이 든 값.
        done.extra_manual = manual_downtime_of(path, done.shown_session)  # type: ignore[attr-defined]
        done.legacy_note = _legacy_note(session)
        done.unmerged_note = _unmerged_note(session)
    except BOOTSTRAP_ERRORS as exc:
        done.equipment_error = bootstrap_error_message(
            exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)
        )
    shown = done.shown_session
    done.equipment_here = (
        equipment_basis_label(shown) if shown is not None and shown.snapshot is not None else None
    )


def _legacy_note(session: Any) -> dict[str, Any]:
    """`equipment_scenario_status.render_legacy_trace_warning` 과 같은 SB-19(그리지 않음)."""
    from capa_simulation import alerts
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME
    from capa_simulation.persistence.equipment_repository import legacy_trace_message

    count = session.legacy_trace_count
    note = alerts.state_note(
        "SB-19",
        scope=None,
        content=count,
        active=bool(count),
        text=f"옛 배포 설비 리비전 {count}개 — 설비 저장이 막힘. 시나리오 관리 › 설비 시나리오",
        full=legacy_trace_message(count) if count else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
        pageless=True,
    )
    note["page"], note["href"] = LEGACY_TRACE_GOTO
    return dict(note)


def _unmerged_note(session: Any) -> dict[str, Any]:
    """`equipment_scenario_management.report_session_notices` 의 SB-20(그리지 않음)."""
    from capa_simulation import alerts
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME

    note = alerts.state_note(
        "SB-20",
        scope=session.scenario_id or "",
        content=session.notice if session.unmerged else None,
        active=session.unmerged and bool(session.notice),
        text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
        full=session.notice if session.unmerged else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
        pageless=True,
    )
    note["page"], note["href"] = LEGACY_TRACE_GOTO
    return dict(note)


def _product_choices(done: Done) -> tuple[list[str], int]:
    """화면 파일 `product_choices` 와 같다 — 축 안 소요가 있는 제품(산출 결과 · 소요대수 차례)."""
    import pandas as pd

    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_REQUIRED
    from capa_simulation.services.frame_contracts import normalize_demand_basis
    from capa_simulation.services.simulation_cache import (
        get_display_ordered_values,
        get_process_calculation_rows,
    )

    rows = get_process_calculation_rows(
        done.capacity_key,
        str(done.process),
        _scenario_tables=done.source.active["tables"],
        _reference_tables=dict(done.source.reference_tables),
    ).required_equipment
    if rows.empty:
        return [], 0
    in_axis = rows.loc[pd.to_numeric(rows["생산계획년월"], errors="coerce").isin(done.months)]
    names = sorted(
        {str(name).strip() for name in in_axis["제품정보"].dropna().tolist() if str(name).strip()}
    )
    ordered = (
        get_display_ordered_values(
            pd.DataFrame({"제품정보": names}),
            done.order_key,
            PAGE_CALCULATION,
            TAB_REQUIRED,
            _display_order=done.display_order,
        )
        if names
        else []
    )
    bases = int(normalize_demand_basis(in_axis["소요기준"]).dropna().nunique())
    return list(ordered), bases


def _assemble(done: Done, rate: pd.DataFrame) -> None:
    """요약 · UPEH 가정 · HOME 표시 확보율 · 설비 일정 · 배지 · 제약 링크 · 파일 — 화면 파일 562 ~
    1150 줄과 같은 차례."""
    from capa_simulation.components.edit_file_tail import with_unsaved_tail
    from capa_simulation.components.outside_calculation_mark import whole_outside_basis
    from capa_simulation.components.process_capa_view import (
        DynamicView,
        ProcessDetailView,
        detail_file_names,
    )
    from capa_simulation.components.upeh_assumption_controls import assumption_month_options
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.process_detail_state import EQUIPMENT_BASIS_OFFICIAL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.process_capa_detail import (
        PRODUCT_DEMAND_SPLITS,
        build_process_capa_summary,
        process_capa_kpis,
    )
    from capa_simulation.services.process_equipment_timeline import dynamic_readiness
    from capa_simulation.services.simulation_cache import get_unimplemented_basis_processes
    from capa_simulation.services.upeh_assumption import (
        NO_ASSUMPTION,
        UpehAssumption,
        scale_securement_rate,
    )

    process = str(done.process)
    process_label = done.labels.label(process)
    tables = done.source.active["tables"]
    # 고침 꼬리는 세션 칸이 아니라 계산 대상으로 — 저장된 리비전 그대로면 꼬리 없음, 편집본(내용
    # 토큰이 저장 판이 아님)이면 `_unsaved`(Static Capa 창구와 같은 길 — 세션 칸은 모의 칸이다).
    unsaved = not is_pristine_content_token(done.source.content_token)

    def edited_file_name(name: str) -> str:
        return with_unsaved_tail(name) if unsaved else name

    references = dict(done.source.reference_tables)
    column = rate["공정"].astype("string").str.strip()
    try:
        products, bases = _product_choices(done)
    except BOOTSTRAP_ERRORS:
        products, bases = [], 0
    done.product_options, done.demand_bases = tuple(products), bases
    # 공정을 바꾸면 그 공정에 없는 제품은 걷는다(`prune_list_selection`).
    chosen_products = tuple(name for name in done.options.products if name in set(products))
    done.options = replace(done.options, products=chosen_products)
    # UPEH 가정 — 화면 파일 `render_upeh_assumption_controls` 의 값 다지기와 같다.
    done.upeh_options = tuple(
        assumption_month_options(done.selected[0], done.selected[1], today=done.today)
    )
    if done.upeh_options:
        first = done.options.upeh_start
        last = done.options.upeh_end
        first = first if first in done.upeh_options else done.upeh_options[0]
        last = last if last in done.upeh_options else done.upeh_options[-1]
        done.assumption = UpehAssumption(percent=done.options.upeh_percent, start=first, end=last)
        done.upeh_raw_order = (first, last)  # type: ignore[attr-defined]
    else:
        done.assumption = None
    months = list(done.months)
    done.summary = build_process_capa_summary(
        rate,
        tables["RQ_EQP_OWN"],
        tables["RQ_EQP_LENT"],
        process=process,
        months=months,
        thresholds=done.thresholds,
    )
    done.official_kpis = process_capa_kpis(done.summary)
    token = done.assumption.token(months) if done.assumption is not None else NO_ASSUMPTION
    done.upeh_token = token
    if token:
        done.assumed_summary = build_process_capa_summary(
            scale_securement_rate(rate.loc[column.eq(process).fillna(False).to_numpy()], token),
            tables["RQ_EQP_OWN"],
            tables["RQ_EQP_LENT"],
            process=process,
            months=months,
            thresholds=done.thresholds,
        )
    done.kpis = (
        process_capa_kpis(done.assumed_summary)
        if done.assumed_summary is not None
        else done.official_kpis
    )
    done.home_rates = _home_rates(done, rate)
    cutoff = done.extra_cutoff  # type: ignore[attr-defined]
    snapshot = done.shown_session.snapshot if done.shown_session is not None else None
    if done.equipment_error:
        done.dynamic_error = done.equipment_error
    else:
        if (
            done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL
            and done.session is not None
            and not done.session.is_official_pair
        ):
            done.shortening_link_help = SHORTENING_LINK_OFFICIAL_HELP
        done.readiness = dynamic_readiness(
            snapshot.calculation_frames()[1] if snapshot is not None else None,
            snapshot.baseline if snapshot is not None else None,
            cutoff,
            process=process,
        )
    readiness = done.readiness
    if (
        readiness is not None
        and readiness.ready
        and readiness.cutoff_days is not None
        and snapshot is not None
    ):
        _dynamic(done, snapshot, cutoff, DynamicView)
    _badges(done, cutoff)
    _constraint_link(done, cutoff)
    done.file_names = detail_file_names(
        months,
        process_label=done.labels.unique_format_func(list(done.process_options))(process),
        upeh_token=token,
    )
    outside = whole_outside_basis(
        get_unimplemented_basis_processes(
            str(done.source.content_token),
            done.start,
            done.end,
            _reqb=tables["RQ_REQB"],
        ),
        process,
    )
    done.view = ProcessDetailView(
        process=process,
        process_label=process_label,
        months=tuple(months),
        summary=done.summary,
        thresholds=done.thresholds,
        scenario_key=done.capacity_key,
        display_order_key=done.order_key,
        scenario_tables=tables,
        reference_tables=references,
        display_order=done.display_order,
        products=chosen_products,
        splits=tuple(name for name in PRODUCT_DEMAND_SPLITS if name != "소요기준" or bases > 1),
        home_rates=done.home_rates,
        dynamic=done.dynamic,
        readiness=done.readiness,
        dynamic_error=done.dynamic_error,
        assumed_summary=done.assumed_summary,
        upeh_token=token,
        initial_month=done.entry.scroll_month,
        units_csv=done.units_csv,
        units_csv_file_name=edited_file_name(done.file_names.units_csv),
        shortening_link_help=done.shortening_link_help,
        units_export=done.units_export,
        sheet_heading=sheet_heading(done),
        sheet_file_name=edited_file_name(done.file_names.sheet),
        outside_basis=outside,
    )


def _dynamic(done: Done, snapshot: Any, cutoff: pd.DataFrame, dynamic_view: Any) -> None:
    """설비 일정(참고) — 화면 파일 714 ~ 897 줄과 같다(계획 · 가정 계획 · 호기 일정 · 정리 줄 ·
    PD-04 · 호기 CSV)."""
    from capa_simulation import settings
    from capa_simulation.components.process_capa_canvas import DynamicCanvasInput
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_units import format_unit_count
    from capa_simulation.services.excel_csv import excel_csv_bytes
    from capa_simulation.services.manual_downtime import manual_effect_band
    from capa_simulation.services.process_equipment_timeline import (
        keep_released_units,
        unit_events,
    )
    from capa_simulation.services.required_shortening import (
        target_from_thresholds,
        unit_export_frame,
    )
    from capa_simulation.services.simulation_cache import (
        get_process_equipment_timeline,
        get_undated_equipment,
        get_usage_excluded_equipment,
        load_required_shortening_for_target,
        process_timeline_key_from_shortening,
        required_shortening_cache_key,
        required_shortening_target_cache_key,
        scenario_required_equipment,
        with_upeh_token,
    )
    from capa_simulation.services.undated_equipment import undated_counts
    from capa_simulation.services.upeh_assumption import assumption_label, pull_changes
    from capa_simulation.services.usage_basis import usage_excluded_count, usage_exclusion_notice

    process = str(done.process)
    months = list(done.months)
    token = done.upeh_token
    readiness = done.readiness
    baseline, equipment, downtime = snapshot.calculation_frames()
    target = target_from_thresholds(done.thresholds, months)
    manual = done.extra_manual  # type: ignore[attr-defined]
    shortening_key = required_shortening_cache_key(
        done.capacity_key,
        equipment=equipment,
        downtime=downtime,
        baseline=baseline,
        cutoff=cutoff,
        months=tuple(months),
        today=done.today,
        manual_downtime=manual,
    )
    official_target_key = required_shortening_target_cache_key(shortening_key, target)
    target_key = (
        required_shortening_target_cache_key(with_upeh_token(shortening_key, token), target)
        if token
        else official_target_key
    )
    timeline_key = process_timeline_key_from_shortening(shortening_key, process)
    demand_loader = scenario_required_equipment(
        done.capacity_key,
        scenario_tables=done.source.active["tables"],
        reference_tables=dict(done.source.reference_tables),
    )
    try:
        official_plan = load_required_shortening_for_target(
            official_target_key, equipment, downtime, baseline, cutoff,
            required_equipment=demand_loader,
        )  # fmt: skip
        plan = (
            load_required_shortening_for_target(
                target_key,
                equipment,
                downtime,
                baseline,
                cutoff,
                required_equipment=demand_loader,
            )  # fmt: skip
            if token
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
        done.dynamic_error = "설비 일정을 계산하지 못했습니다 — " + bootstrap_error_message(
            exc, database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
        )
        return

    def of_process(frame: pd.DataFrame, name: str = "공정") -> pd.DataFrame:
        mask = frame[name].astype("string").str.strip().eq(process)
        return frame.loc[mask.fillna(False).to_numpy()]

    process_months = of_process(level.process_months)
    process_units = of_process(level.units)
    official_units = of_process(official_level.units)
    official_process_months = of_process(official_level.process_months)
    changes = pull_changes(official_units, process_units, process) if token else {}
    events = unit_events(timeline, level.units)
    if changes:
        events = keep_released_units(events, unit_events(timeline, official_level.units), changes)
    counts = undated_counts(undated, processes=[process])
    undated_total = round(sum(counts.values()), 6)
    undated_line = (
        f"일정 미정 {format_unit_count(undated_total)}대 — 날짜가 들어올 때까지 세지 않습니다"
        if undated_total > 0
        else ""
    )
    done.dynamic = dynamic_view(
        canvas=DynamicCanvasInput(
            cutoff_days=readiness.cutoff_days,
            target=target,
            today=done.today,
            process_months=process_months.reset_index(drop=True),
            bridge=timeline.bridge,
            unit_events=events,
            arrows=timeline.arrows,
            exits=timeline.exits,
            has_units=readiness.has_units,
            steady_units=timeline.steady_units,
            undated_notice=undated_line,
            official_pulls=changes if token else None,
            owned_units=timeline.owned_units,
            unit_months=timeline.unit_months,
        ),
        units=process_units.reset_index(drop=True),
        memo_key=(target_key, timeline_key, undated_line),
        official_units=official_units.reset_index(drop=True) if token else None,
        official_process_months=(official_process_months.reset_index(drop=True) if token else None),
    )
    manual_note = manual_effect_band(plan.manual_downtime, (process,))
    if manual_note:
        place = "⑤ 첫 줄" if readiness.has_units else "③ 끝 줄"
        done.closing_marks.append(
            (
                manual_note,
                "가용설비 현황 › Preference 의 공정 × 달 비가동대수를 ③ 비가동대수에 "
                f"넣었습니다({place} — 호기별 비가동과 별도).",
            )
        )
    if usage_excluded_count(usage_excluded, processes=[process]) > 0:
        in_process = usage_excluded["공정소분류"].astype("string").str.strip().eq(process)
        done.usage_names = sorted(
            {
                str(name)
                for name in usage_excluded.loc[
                    in_process.fillna(False).to_numpy(), EQUIPMENT_ID_COLUMN
                ].tolist()
            }
        )
        done.usage_full = (
            usage_exclusion_notice(usage_excluded, processes=[process]) or ""
        ) + " 단축 후보에도 들지 않습니다."
    export = unit_export_frame(plan, (target,), (process,))
    if token and done.assumption is not None:
        export.insert(0, "UPEH 가정", assumption_label(done.assumption))
    done.units_export = export
    done.units_csv = excel_csv_bytes(export)


def _badges(done: Done, cutoff: pd.DataFrame) -> None:
    """머리 배지 둘째(설비 일정 상태) — 화면 파일 899 ~ 908 줄."""
    from capa_simulation.services.process_cutoff import cutoff_days_words, cutoff_setting

    readiness = done.readiness
    if readiness is None:
        done.dynamic_badge = ":blue-badge[설비 일정 없음: 설비 DB 오류]"
    elif done.dynamic is not None and readiness.cutoff_days is not None:
        setting = cutoff_setting(cutoff, str(done.process))
        words = cutoff_days_words(setting if setting is not None else readiness.cutoff_days)
        done.dynamic_badge = f":gray-badge[{readiness.badge} · Cut-off {words}]"
    elif done.dynamic_error:
        done.dynamic_badge = ":blue-badge[설비 일정 없음: 계산 오류]"
    else:
        done.dynamic_badge = f":blue-badge[{readiness.badge}]"


def _constraint_link(done: Done, cutoff: pd.DataFrame) -> None:
    """「이 공정 제약 시뮬레이션」 켜짐 · 풍선 — 화면 파일 916 ~ 964 줄."""
    from capa_simulation.process_detail_state import EQUIPMENT_BASIS_OFFICIAL
    from capa_simulation.services.process_equipment_timeline import dynamic_readiness

    readiness = done.readiness
    session = done.session
    if (
        done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL
        and session is not None
        and not session.is_official_pair
        and not done.equipment_error
    ):
        own = session.snapshot
        readiness = dynamic_readiness(
            own.calculation_frames()[1] if own is not None else None,
            own.baseline if own is not None else None,
            cutoff,
            process=str(done.process),
        )
    done.constraint_ready = readiness is not None and readiness.ready
    help_text: str | None = (
        None
        if done.constraint_ready
        else "설비 일정이 서야 엽니다 — "
        + (readiness.reason if readiness is not None else "설비 DB 오류")
    )
    if done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL:
        note = "사이드바 설비 시나리오 기준으로 엽니다."
        help_text = note if help_text is None else f"{help_text} · {note}"
    done.constraint_help = help_text


def sheet_heading(done: Done) -> tuple[tuple[str, str], ...]:
    """시트 엑셀 머리 값 줄 — 화면 파일 `sheet_heading` 과 같다(시나리오 줄은 머리 띠 함수)."""
    import re

    from capa_simulation.api.shell_status import header
    from capa_simulation.components.app_header import (
        EQUIPMENT_HEADER_HEAD,
        equipment_header_suffix,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.upeh_assumption import assumption_label

    scenario_line = header(done.source)["top"]
    chosen = f"{month_label(done.selected[0])}–{month_label(done.selected[1])}"
    applied = f"{month_label(done.start)}–{month_label(done.end)}"
    shown = done.shown_session
    equipment_line = (
        equipment_header_suffix(shown.label())
        if shown is not None and shown.snapshot is not None
        else None
    )
    matched = re.fullmatch(r":[a-z]+-badge\[(.*)\]", done.dynamic_badge.strip())
    rows = [
        ("공정", done.labels.label(str(done.process))),
        ("시나리오", scenario_line),
        ("조회기간", chosen if chosen == applied else f"{chosen} · 적용 {applied}"),
        (
            "설비 시나리오",
            equipment_line.removeprefix(f"{EQUIPMENT_HEADER_HEAD} · ") if equipment_line else "—",
        ),
        ("설비 일정", matched.group(1) if matched else done.dynamic_badge),
    ]
    if done.upeh_token and done.assumption is not None:
        rows.append(("UPEH 가정", assumption_label(done.assumption)))
    return tuple(rows)


# --------------------------------------------------------------------------- 덩이 짓기
def header_markdown(done: Done) -> str:
    """머리 한 줄 — 화면 파일 `st.markdown(f"**{표시명}** {배지} {배지}[ {UPEH 배지}]")`."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.upeh_assumption_controls import upeh_badge

    badge = upeh_badge(done.upeh_token)
    label = done.labels.label(str(done.process))
    return f"**{literal_markdown(label)}** {OFFICIAL_BADGE} {done.dynamic_badge}" + (
        f" {badge}" if badge else ""
    )


def _badge_parts(markdown: str) -> list[dict[str, str]]:
    """배지 마크다운(`:gray-badge[글]`) 조각 — 화면이 같은 꼴로 그린다."""
    import re

    return [
        {"color": color, "text": text}
        for color, text in re.findall(r":([a-z]+)-badge\[([^\]]*)\]", markdown)
    ]


def _step(step: Any, mark: str, label_of: Any) -> dict[str, Any]:
    from capa_simulation.components.process_capa_view import step_button_label

    label = step_button_label(mark, step, label_of)
    if step is None:
        return {
            "markdown": label,
            "label": plain(label),
            "help": "이쪽으로 넘길 미달 공정이 없습니다",
            "disabled": True,
        }
    rate = f" · 최저 {step.minimum_rate:.1%}" if step.minimum_rate is not None else ""
    from capa_simulation.components.literal_markdown import literal_markdown

    return {
        "markdown": label,
        "label": plain(label),
        "help": plain(f"{literal_markdown(label_of(step.process))}{rate}"),
        "disabled": False,
        "process": step.process,
        "month": step.month,
        "name": label_of(step.process),
    }


def steps_block(done: Done) -> dict[str, Any] | None:
    """머리 ◀▶ — `render_process_steps` 와 같은 글(미달 공정이 없으면 서지 않는다)."""
    steps = done.steps
    if steps is None or steps.total == 0:
        return None
    label_of = done.labels.label
    position = (
        f"미달 {steps.position}/{steps.total}"
        if steps.position is not None
        else f"미달 공정 {steps.total}개"
    )
    previous = _step(steps.previous, "◀", label_of)
    following = _step(steps.following, "▶", label_of)
    return {
        # 지문은 두 단추 이름표(갈 곳) — 차례 표지는 `position`.
        "items": [previous["markdown"], following["markdown"]],
        "previous": previous,
        "following": following,
        "position": position,
        "help": STEPS_HELP,
    }


# --------------------------------------------------------------------------- 공용 KPI 칸 덩이(개편)
# 판정 글자 — 확보율을 값으로 싣는 KPI 칸이 색 띠와 함께 쓰는 낱말(개편 views-19 — 색만으로
# 말하지 않음, UI-ACC-03). 판정은 `SecurementThresholds.status` 한 길(views-22)이고 화면은 이
# 글 · 갈래만 칠한다.
VERDICT_WORDS: Final = {"shortage": "부족", "warning": "경고", "secure": "확보"}
# 지표마다 좋은 방향(개편 views-21) — 「앞 달 대비」 비교의 ▲ · ▼ 와 유불리 tone 을 정한다.
# tone 낱말은 필요 단축 진척 비교와 같다(`increase` = 불리 · `accent` = 유리 —
# screens/required_shortening/progress.tsx Tone).
GOOD_DIRECTION: Final = {"rate": "higher", "days": "lower"}
_KPI_MINUS: Final = "\u2212"


def signed_percent(delta: float) -> str:
    """퍼센트 차이 한 자리 — 「+1.2%」 · 「−6.2%」 · 「0.0%」.

    차이도 「%」 이고(UI-DAT-01) 빼기는 U+2212 다."""
    value = round(delta * 100, 6)
    text = f"{abs(value):.1f}%"
    if text == "0.0%":
        return text
    return f"+{text}" if value > 0 else f"{_KPI_MINUS}{text}"


def direction_mark(delta: float, good: str) -> tuple[str | None, str | None]:
    """앞 달 대비 차이의 방향 표지 · 유불리 tone.

    늘면 ▲ · 줄면 ▼, 좋은 방향이면 `accent` · 반대면 `increase`. 같으면(소수 한 자리에서
    0.0%) 표지 · tone 이 없다. `good` 은 `GOOD_DIRECTION` 값(higher · lower)."""
    if signed_percent(delta) == "0.0%":
        return None, None
    rising = delta > 0
    favourable = rising if good == "higher" else not rising
    return ("\u25b2" if rising else "\u25bc"), ("accent" if favourable else "increase")


def kpi_verdict(status: str | None) -> dict[str, str] | None:
    """판정 갈래 → KPI 칸 판정 글자 덩이(`{text, tone}`) — 판정이 없으면 None."""
    word = VERDICT_WORDS.get(status or "")
    return None if word is None else {"text": word, "tone": str(status)}


def kpi_compare(label: str, delta: float, *, good: str | None = None) -> dict[str, Any]:
    """비교 줄 하나 — 이름 · 부호 붙은 차이(소수 한 자리 %).

    `good` 을 주면 방향 표지 · 유불리 tone 도 싣는다."""
    item: dict[str, Any] = {"label": label, "value": signed_percent(delta)}
    if good is not None:
        mark, tone = direction_mark(delta, good)
        item["mark"] = mark
        item["tone"] = tone
    return item


def rate_spark(
    rates: Sequence[tuple[int, float]], goal: float | None, *, alt: str
) -> dict[str, Any] | None:
    """달별 확보율 → 옅은 꺾은선 덩이(개편 views-20).

    필요 단축 누적 진척 띠 꺾은선과 같은 꼴 — 점은 0~1 · y 는 위가 0. 목표 점선은 그 확보
    기준. 점이 둘 미만이면 None(선이 서지 않음)."""
    points = [(month, rate) for month, rate in rates if rate == rate]
    if len(points) < 2:
        return None
    values = [rate for _month, rate in points] + ([goal] if goal is not None else [])
    low, high = min(values), max(values)
    span = high - low

    def y(value: float) -> float:
        return 0.5 if span <= 0 else round(1 - (value - low) / span, 4)

    last = len(points) - 1
    return {
        "points": [[round(index / last, 4), y(rate)] for index, (_m, rate) in enumerate(points)],
        "goal": None if goal is None else y(goal),
        "alt": alt,
    }


def _rate_kpi_extras(done: Done) -> dict[str, Any]:
    """「최저 확보율」 칸의 판정 글자 · 비교 셋(앞 달 · 확보 기준 · 경고 기준) · 뒤 꺾은선.

    KPI 와 같은 요약 표(UPEH 가정이면 가정 요약)를 읽는다."""
    import pandas as pd

    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.process_capa_detail import MONTH

    kpis = done.kpis
    rate, month = kpis.lowest_rate, kpis.lowest_rate_month
    if rate is None or month is None:
        return {}
    summary = done.assumed_summary if done.assumed_summary is not None else done.summary
    series: list[tuple[int, float]] = []
    if summary is not None and not summary.empty:
        values = pd.to_numeric(summary["확보율"], errors="coerce")
        series = [
            (int(m), float(v))
            for m, v in zip(summary[MONTH].tolist(), values.tolist(), strict=True)
            if v == v
        ]
    secure, warning = done.thresholds.for_month(month)
    compare: list[dict[str, Any]] = []
    # 「앞 달 대비」 는 바로 앞 달(달력으로 한 달 앞 — YYYY01 이면 앞 해 12월)의 확보율이 있을
    # 때만 — 그 달이 비었으면(소요 0 등 NaN) 두 달 앞과 견준 값에 「앞 달」 이름을 붙이지 않고
    # 줄을 뺀다.
    previous_month = month - 1 if month % 100 > 1 else month - 89
    previous = dict(series).get(previous_month)
    if previous is not None:
        compare.append(kpi_compare("앞 달 대비", rate - previous, good=GOOD_DIRECTION["rate"]))
    compare.append(kpi_compare("확보 기준 대비", rate - secure))
    compare.append(kpi_compare("경고 기준 대비", rate - warning))
    first, last = (month_label(series[0][0]), month_label(series[-1][0])) if series else ("", "")
    alt = f"{first}–{last} 달별 확보율 꺾은선 · 최저 {rate:.1%}({month_label(month)})"
    return {
        "verdict": kpi_verdict(done.thresholds.status(rate, month)),
        "compare": compare,
        "spark": rate_spark(series, secure, alt=alt),
    }


def kpi_block(done: Done) -> dict[str, Any]:
    """KPI 넷 — `render_process_kpis` 와 같은 글 · tone · 회색 줄 · 풍선.

    「최저 확보율」 칸에는 개편 판정 글자 · 비교 셋 · 꺾은선을 새 열쇠(verdict · compare ·
    spark)로 더 싣는다 — 이름 · 값 · 회색 줄 · tone 은 그대로."""
    from capa_simulation.components.process_capa_view import (
        _EMPTY,
        _MINUS,
        CAUSE_HELP,
        cause_caption,
        cause_summary,
        official_prescription,
        prescription,
        prescription_text,
    )
    from capa_simulation.services.month_columns import month_label

    kpis = done.kpis
    official = done.official_kpis if done.upeh_token else None
    tone = "neutral"
    if kpis.lowest_rate is not None and kpis.lowest_rate_month is not None:
        status = done.thresholds.status(kpis.lowest_rate, kpis.lowest_rate_month)
        tone = {"shortage": "critical", "warning": "attention"}.get(status, "neutral")
    plan = prescription(done.dynamic) if done.dynamic is not None else None
    official_plan = official_prescription(done.dynamic) if done.dynamic is not None else None
    lowest_note = (
        f" · 가정 전 {official.lowest_rate:.1%}"
        if official is not None and official.lowest_rate is not None
        else ""
    )
    shortage_note = f" · 가정 전 {official.shortage_months}개월" if official is not None else ""
    prescription_note = (
        f" · 가정 전 {prescription_text(official_plan)}" if official_plan is not None else ""
    )
    items = [
        {
            "label": "최저 확보율",
            "value": f"{kpis.lowest_rate:.1%}" if kpis.lowest_rate is not None else _EMPTY,
            "tone": tone,
            "note": (
                (month_label(kpis.lowest_rate_month) + lowest_note)
                if kpis.lowest_rate_month is not None
                else (lowest_note.removeprefix(" · ") or None)
            ),
            "help": None,
            **_rate_kpi_extras(done),
        },
        {
            "label": "확보 기준 미달",
            "value": f"{kpis.shortage_months}개월" if kpis.shortage_months else "없음",
            "tone": "attention" if kpis.shortage_months else "neutral",
            "note": (
                f"월 최대 {_MINUS}{kpis.max_shortage}대{shortage_note}"
                if kpis.shortage_months
                else (shortage_note.removeprefix(" · ") or None)
            ),
            "help": (
                "판정이 확보가 아닌 달 수와, 그 달들 가운데 확보 기준까지 모자란 대수의 "
                "최댓값입니다. 판정은 달마다의 확보 기준(월별)으로 냅니다. 기간 합이 아닙니다 — "
                "같은 설비가 여러 달에 다시 쓰입니다."
            ),
        },
        {
            "label": "부족 원인",
            "value": cause_summary(kpis, plan),
            "tone": "neutral",
            "note": cause_caption(plan, assumed=official is not None),
            "help": CAUSE_HELP,
        },
        {
            "label": "대책",
            "value": prescription_text(plan),
            "tone": "neutral",
            "note": prescription_note.removeprefix(" · ") or None,
            "help": (
                "설비 일정 기준 — 필요 단축 일정과 같은 계산을 이 공정 하나로 본 것입니다. "
                "단축은 Qual 을 당길 호기, 신규는 당겨도 모자라 더 들여야 하는 추가N 입니다."
            ),
        },
    ]
    return {"items": items}


def _canvas_inputs(done: Done) -> dict[str, Any]:
    """그림 · 시트가 함께 쓰는 화면 값 — `render_process_detail_view` 앞머리와 같다."""
    from capa_simulation.components.process_capa_canvas import (
        SECTION_DYNAMIC,
        SECTION_SUMMARY,
    )
    from capa_simulation.services.simulation_cache import get_process_product_demand

    view = done.view
    options = done.options
    collapsed = options.collapsed
    splits = list(view.splits) or ["제품정보"]
    products_open = SECTION_SUMMARY not in collapsed or (
        view.dynamic is not None and SECTION_DYNAMIC not in collapsed
    )
    expanded = bool(options.expand) and products_open
    split = options.split if options.split in splits else splits[0]
    product_demand = (
        get_process_product_demand(
            view.scenario_key,
            view.display_order_key,
            view.process,
            split,
            view.months,
            _scenario_tables=view.scenario_tables,
            _reference_tables=view.reference_tables,
            _display_order=view.display_order,
            products=view.products,
        )
        if expanded
        else None
    )
    return {
        "expanded": expanded,
        "products_open": products_open,
        "split": split,
        "splits": splits,
        "collapsed": frozenset(collapsed),
        "product_demand": product_demand,
    }


def canvas(done: Done, mode: str) -> tuple[Any, dict[str, Any]]:
    """결합 캔버스 — `remembered_canvas` 와 같은 인자(세대 0 · 고른 달 없음)로 짓는다."""
    from capa_simulation.api import figures
    from capa_simulation.components.process_capa_canvas import (
        AssumptionCanvasInput,
        build_process_capa_canvas,
    )
    from capa_simulation.components.process_capa_view import CANVAS_EPOCH_META
    from capa_simulation.services.upeh_assumption import token_months, token_percent

    view = done.view
    inputs = _canvas_inputs(done)
    options = done.options
    dynamic = (
        replace(
            view.dynamic.canvas,
            show_all_units=options.show_all_units,
            show_all_arrows=options.show_all_arrows,
            downtime_basis=options.basis,
            units_view=options.units_view,
        )
        if view.dynamic is not None
        else None
    )

    def build() -> Any:
        return build_process_capa_canvas(
            process_label=view.process_label,
            months=view.months,
            summary=view.summary,
            thresholds=view.thresholds,
            selected_month=None,
            product_demand=inputs["product_demand"],
            home_rates=view.home_rates,
            dynamic=dynamic,
            collapsed=inputs["collapsed"],
            assumption=(
                AssumptionCanvasInput(
                    percent=token_percent(view.upeh_token),
                    months=token_months(view.upeh_token),
                    summary=view.assumed_summary,
                )
                if view.upeh_token and view.assumed_summary is not None
                else None
            ),
            meta={CANVAS_EPOCH_META: 0},
        )

    return figures.build_in_mode(mode, build), inputs  # type: ignore[arg-type]


def shortage_months(layout: Mapping[str, Any], *, height: float, header_height: float) -> list[int]:
    """월 그림(`canvas.months` 덩이의 layout)에 이미 그린 부족 달 자리 — 머리 아래끝 띠(높이
    `SHORTAGE_STRIP_PX` 의 rect, 달 칸 안 1px 들임이라 x0 의 정수 몫이 그 달 차례)를 읽는다. 띠는
    그림을 지을 때 행 모델(`build_process_capa_rows`)의 판정으로 그렸으므로 같은 셈을 한 벌 더 하지
    않는다. 색은 테마마다 달라 자리로만 고른다."""
    from capa_simulation.components.process_capa_canvas import SHORTAGE_STRIP_PX

    bottom = height - header_height
    return sorted(
        {
            int(shape["x0"])
            for shape in layout.get("shapes") or ()
            if shape.get("type") == "rect"
            and shape.get("y0") == bottom
            and shape.get("y1") == bottom + SHORTAGE_STRIP_PX
        }
    )


def frame_head(done: Done, drawn: Any, shortage: Sequence[int]) -> dict[str, Any]:
    """판 안을 세로로 굴리는 동안 화면이 판 위에 다시 세우는 머리 줄(보드 답 MA-FIT 줄 8 가 — 그림
    안 머리는 붙일 수 없다) — 그림 머리 줄과 같은 글: 라벨 칸은 라벨 그림 첫 줄 글(「구분 · 공정」,
    폭에 맞춰 줄인 그대로), 달 칸은 달 글. 글 크기 · 라벨 왼쪽 들임 · 부족 달 띠 높이도 그림 값."""
    import html

    from capa_simulation.components.month_sheet_canvas import (
        HEADER_FONT_PX,
        LABEL_FONT_PX,
        LABEL_INSET_PX,
    )
    from capa_simulation.components.process_capa_canvas import SHORTAGE_STRIP_PX
    from capa_simulation.services.month_columns import month_label

    first = drawn.labels.layout.annotations[0].text
    return {
        "label": html.unescape(str(first).removeprefix("<b>").removesuffix("</b>")),
        "months": [month_label(int(month)) for month in done.months],
        "label_font": LABEL_FONT_PX,
        "font": HEADER_FONT_PX,
        "inset": LABEL_INSET_PX,
        "shortage": list(shortage),
        "strip_px": SHORTAGE_STRIP_PX,
    }


def evidence_months(done: Done) -> dict[str, Any]:
    """달마다 근거 카드 · 다음 화면 · ◀▶ 달 글 — 달 칸 누름은 브라우저가 이 표에서 고른다."""
    from capa_simulation.components.process_capa_view import (
        evidence_cards,
        evidence_cards_html,
        month_next_screens,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.simulation_cache import get_process_month_trace

    view = done.view
    months = list(view.months)
    out: dict[str, Any] = {}
    for index, month in enumerate(months):
        try:
            trace = get_process_month_trace(
                view.scenario_key,
                view.process,
                month,
                _scenario_tables=view.scenario_tables,
                _reference_tables=view.reference_tables,
            )
        except (KeyError, ValueError):
            trace = None
        cards = evidence_cards(view, month, trace)
        screens = month_next_screens(view, month)
        previous = months[index - 1] if index > 0 else None
        following = months[index + 1] if index + 1 < len(months) else None
        out[str(month)] = {
            "heading": f"산출 근거 · {month_label(month)} · {view.process_label}",
            "previous": f"◀ {month_label(previous)}" if previous is not None else "◀ 첫 달",
            "next": f"{month_label(following)} ▶" if following is not None else "끝 달 ▶",
            "cards": [
                {
                    "title": card.title,
                    "formula": card.formula,
                    "notes": list(card.notes),
                    "reference": bool(card.reference),
                }
                for card in cards
            ],
            "html": evidence_cards_html(cards),
            "next_screens": {
                "owned": screens.owned,
                "mismatch": screens.mismatch,
                "schedule": screens.schedule,
            },
        }
    return out


def card_block(done: Done) -> dict[str, Any]:
    """사이드바 「공정 상세 조건」 카드 — 제품 거르기 · UPEH 가정 · 역산(화면 파일 481 ~ 508 ·
    1124 ~ 1150 줄). `items` 는 지금 카드의 보이는 글 차례(지문)다."""
    from capa_simulation.api.shortening_view import UPEH_MONTHS
    from capa_simulation.components.upeh_assumption_controls import (
        GROUP_CAPTION,
        GROUP_HELP,
        PERCENT_HELP,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.required_shortening import STATUS_EXPIRED
    from capa_simulation.services.upeh_assumption import (
        PERCENT_DEFAULT,
        inverse_text,
        percent_to_clear_securement,
        percent_to_clear_target,
    )

    items: list[str] = [CARD_LABEL]
    inverse: list[dict[str, Any]] = []
    upeh: dict[str, Any] | None = None
    assumption = done.assumption
    items.append(GROUP_CAPTION)
    if not done.upeh_options:
        none_line = "조회기간에 이번 달 이후의 달이 없어 UPEH 가정을 걸 구간이 없습니다."
        items.append(none_line)
        upeh = {"options": [], "none": none_line}
    else:
        swapped = None
        raw = getattr(done, "upeh_raw_order", None)
        if raw is not None and raw[0] > raw[1]:
            swapped = "UPEH 적용 시작이 끝보다 늦어 바꿔 읽었습니다."
            items.append(swapped)
        if assumption is not None and assumption.percent != PERCENT_DEFAULT:
            items.append("100% 로")
        upeh = {
            "options": [[month, month_label(month)] for month in done.upeh_options],
            "percent": done.options.upeh_percent,
            "start": raw[0] if raw else None,
            "end": raw[1] if raw else None,
            "swapped": swapped,
        }
    if assumption is not None:
        window = assumption.months_within(done.months)
        if window:
            pairs = [
                (
                    "확보 기준 미달 0",
                    percent_to_clear_securement(done.summary, done.thresholds, window),
                    "process_detail_upeh_inverse_securement",
                ),
            ]  # fmt: skip
            if done.dynamic is not None:
                official_months = (
                    done.dynamic.official_process_months
                    if done.dynamic.official_process_months is not None
                    else done.dynamic.canvas.process_months
                )
                pairs.append(
                    (
                        "구간 안 단축 0",
                        percent_to_clear_target(
                            official_months, window, skip_states=(STATUS_EXPIRED,)
                        ),
                        "process_detail_upeh_inverse_target",
                    )
                )
            for goal, result, key in pairs:
                text = inverse_text(goal, result)
                value = result.button_value
                button = value is not None and value != assumption.percent
                items.append(text)
                if button:
                    items.append("이 값으로")
                inverse.append(
                    {
                        "key": key,
                        "text": text,
                        "help": INVERSE_HELP,
                        "value": value if button else None,
                        "up": bool(button and value > assumption.percent),
                    }
                )
        else:
            items.append(INVERSE_NONE_MARK)
            inverse.append({"key": "none", "text": INVERSE_NONE_MARK, "help": INVERSE_NONE_HELP})
    return {
        "items": items,
        "label": CARD_LABEL,
        "icon": CARD_ICON,
        "products": {
            "label": "제품 거르기",
            "options": [[name, name] for name in done.product_options],
            "chosen": list(done.options.products),
            "placeholder": "전체 제품",
            "help": PRODUCT_FILTER_HELP,
        },
        "group": {
            "icon": "person",
            "strong": "이 세션만",
            "text": " · UPEH 가정",
            "help": GROUP_HELP,
        },
        "upeh": {
            **(upeh or {}),
            **UPEH_MONTHS,
            "label": "UPEH 가정 (%)",
            "help": PERCENT_HELP,
        },
        "inverse": inverse,
    }


def conditions_block(done: Done) -> dict[str, Any]:
    """조회 조건 패널 — 시나리오 · 조회기간(껍데기 함수) 뒤에 설비 시나리오 · 공정 줄."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.components.equipment_scenario_status import (
        FIXED_LOCK_REASON,
        HOME_VISIT_LOCK_REASON,
        LOCK_REASON_MARK,
        equipment_field_label,
        equipment_status_badge,
    )
    from capa_simulation.process_detail_state import EQUIPMENT_BASIS_OFFICIAL

    if done.error is None or done.stage == "applied":
        period = ("applied", done.start, done.end)
    elif done.stage == "threshold":
        period = ("selected", *done.selected)
    else:
        period = (done.stage or "stopped", *done.selected)
    block = conditions(done.source, done.selected, period=period)  # type: ignore[arg-type]
    rows = list(block["rows"])
    items = list(block["items"])
    shown = done.shown_session
    if shown is not None:
        value = equipment_field_label(shown)
        locked = done.entry is not None and done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL
        if locked:
            value = f"{value} {FIXED_LOCK_REASON}"
        status = _status(equipment_status_badge(shown, unsaved=False))
        rows.append(
            {
                "slug": "equipment_scenario",
                "name": "설비 시나리오",
                "status": status,
                # 껍데기 조건 줄은 글자 그대로 그린다 — 막음 역슬래시를 걷는다(items 는 지금 글).
                "value": plain(value),
                "icon": "precision_manufacturing",
                "pending": False,
                # HOME 칸 방문(공식 고정)은 팝업 없는 잠근 꼴 — 값 칸이 꺼지고 줄 아래 표지
                # 한 마디의 풍선이 까닭 · 푸는 법을 말한다(지금 render_equipment_scenario_row
                # (locked_reason=…)).
                **(
                    {
                        "disabled": True,
                        "mark": {"text": LOCK_REASON_MARK, "help": HOME_VISIT_LOCK_REASON},
                    }
                    if locked
                    else {}
                ),
            }
        )
        items.append("설비 시나리오")
        if status:
            items.append(status["text"])
        items.append(value)
    if done.process is not None:
        # 값 칸 글은 지금 공정 칸(`process_field.render_process_choice` — `text(selected)`)처럼
        # 이 화면 선택지 안에서 겹치지 않게 가른 글자(표시명이 다른 공정 원본과 같으면
        # 「표시명 (원본)」).
        options = [str(name) for name in done.process_options]
        label = (
            done.labels.unique_format_func(options)(str(done.process))
            if str(done.process) in options
            else done.labels.label(str(done.process))
        )
    elif done.error is not None:
        from capa_simulation.page_bootstrap import stopped_field_value

        # 멈춘 회차의 잠긴 공정 칸 — 본문 회색 줄과 같은 글 또는 「계산 멈춤」.
        label = stopped_field_value(done.error)
    else:
        label = "—"
    rows.append(
        {
            "slug": "process",
            "name": "공정",
            "status": None,
            "value": label,
            "icon": "account_tree",
            "pending": False,
        }
    )
    items.extend(["공정", label])
    return {**block, "rows": rows, "items": items}


def _status(badge: Any) -> dict[str, Any] | None:
    """조건 줄 배지(`:green-badge[공식 v3]` 꼴 글 또는 그 묶음) → {text, color}."""
    if badge is None:
        return None
    text = badge if isinstance(badge, str) else getattr(badge, "markdown", None) or str(badge)
    parts = _badge_parts(text)
    if parts:
        return {"text": parts[0]["text"], "color": parts[0]["color"]}
    return {"text": text, "color": None}


def alerts_block(done: Done) -> list[dict[str, Any]]:
    """화면 알림 — 지금 화면 나무의 차례(본문 PD-01 마크 칸 → 이벤트 칸 SB-19 · SB-20 · PD-02 ·
    PD-03 · PD-04)."""
    from capa_simulation import alerts
    from capa_simulation.components.state_alerts import equipment_scope, missing_handover_text
    from capa_simulation.services.korean_particle import with_object_particle, with_topic_particle
    from capa_simulation.services.month_columns import month_label

    notes: list[dict[str, Any]] = []
    if done.legacy_note is not None:
        notes.append(done.legacy_note)
    if done.unmerged_note is not None:
        notes.append(done.unmerged_note)
    entry = done.entry
    if entry is not None and entry.missing_process is not None:
        notes.append(
            _event(
                "PD-02",
                missing_handover_text(
                    done.labels.label(entry.missing_process), None, fallback="기본 공정을"
                ),
            )
        )
    if entry is not None and entry.month_outside is not None and entry.month is not None:
        outside = with_topic_particle(month_label(entry.month_outside))
        opened = with_object_particle(month_label(entry.month))
        notes.append(
            _event(
                "PD-03",
                f"넘겨받은 {outside} 이 화면 기간({month_label(done.start)}–"
                f"{month_label(done.end)}) 밖이라 {opened} 엽니다",
            )
        )
    if done.error is not None and done.alert is not None:
        notes.insert(0, done.alert)
        return notes
    if done.process is None or done.view is None:
        return notes
    # 설비 일정 없음 자리의 PD-01 은 본문(데이터 Error 마크 칸)에 서므로 지금 화면 차례로는
    # 이벤트 칸 알림(SB-19 · SB-20 · PD-02 · PD-03 · PD-04)보다 앞이다.
    if done.dynamic is None and done.readiness is not None and not done.dynamic_error:
        absent = _absent_note(done)
        if absent is not None:
            notes.insert(0, absent)
    elif done.dynamic is None:
        notes.insert(0, _dynamic_error_note(done))
    shown = done.shown_session
    scope = equipment_scope(shown) if shown is not None else None
    label = done.labels.label(str(done.process))
    names = done.usage_names
    active = done.dynamic is not None and bool(names)
    note = alerts.state_note(
        "PD-04",
        scope={**(scope.scope if scope is not None else {}), "process": done.process},
        content=names or None,
        active=active,
        text=f"사용기준 제외 {len(names):,}대 — {label} 가용 · 단축 후보에서 뺌",
        full=done.usage_full or None,
        scope_label=" · ".join(
            part for part in ((scope.label if scope is not None else ""), label) if part
        ),
        pageless=True,
    )
    note["page"], note["href"] = TITLE, VIEW
    notes.append(dict(note))
    return notes


def _event(
    code: str,
    text: str,
    *,
    full: str | None = None,
    cause: str = "",
    tab: str = "",
    alert_id: str | None = None,
    keep: bool = False,
) -> dict[str, Any]:
    """사건 알림 표지(그리지 않음) — `alerts.event_note` 와 같은 칸을 세션 없이 짓는다(그 함수는
    화면 · 주소를 세션 칸에서 읽는다 — 실행 문맥 없는 서버에서는 모든 요청이 함께 쓰는 모의 칸이다).
    화면 · 주소는 이 화면이다. `tests/test_web_process_detail.py` 가 두 벌을 묶는다."""
    from capa_simulation import alerts

    entry = alerts.spec(code)
    long_text = full or text or entry.full or entry.short or entry.title
    note: dict[str, Any] = {
        "code": code,
        "kind": entry.kind,
        "level": entry.level,
        "short": alerts.short_text(text or entry.short or long_text),
        "full": long_text,
        "page": TITLE,
        "href": VIEW,
        "id": alert_id or alerts.new_id(),
    }
    for name, value in (("cause", cause), ("tab", tab)):
        if value:
            note[name] = value
    if keep:
        note["keep"] = True
    return note


def _page_error(
    message: str, *, text: str | None, goto: tuple[str, ...] | None = None
) -> dict[str, Any]:
    """「데이터 Error」 마크 칸의 PD-01 — `data_error_mark.data_error_note` 와 같은 칸.

    빈 상태 글 · 사람이 고칠 수 없는 DB 실패 글(개발자 몫 전문 판정이 세션 · 등급을 읽음)은 그
    함수에 그대로 맡기고, 나머지(설비 일정 없음 · 계산 멈춤 글)는 `alerts.page_error_note` 를 세션
    없이 한 벌 짓는다."""
    from capa_simulation import alerts
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import (
        empty_state,
        screen_error_goto,
        screen_error_short,
    )

    if empty_state(message) is not None or screen_error_short(message) is not None:
        note = dict(data_error_note(message, code=ERROR_CODE, text=text, goto=goto))  # type: ignore[arg-type]
        if not note.get("page"):
            note["page"], note["href"] = TITLE, VIEW
        return note
    goto = goto if goto is not None else screen_error_goto(message)
    plain_message = alerts.plain_text(message)
    lead = text or alerts.plain_text(message.split("\n\n", 1)[0]) or plain_message
    tab = ""
    if goto is not None and len(goto) > 2:
        tab = str(goto[2])
    note = _event(
        ERROR_CODE,
        lead,
        full=plain_message,
        cause=alerts.PAGE_ERROR_CAUSE,
        tab=tab,
        alert_id="page-" + alerts.fingerprint(ERROR_CODE, None, plain_message),
        keep=True,
    )
    if goto is not None:
        note["page"], note["href"] = goto[0], goto[1]
    return note


def _absent_note(done: Done) -> dict[str, Any] | None:
    """설비 일정 없음 자리 — `_render_dynamic_absent` 가 세우는 PD-01(빈 상태 평문이면 없음)."""
    from capa_simulation.components.constraint_equipment_plan import EQUIPMENT_SCREEN, absent_note
    from capa_simulation.components.process_capa_view import DYNAMIC_ABSENT_RULE
    from capa_simulation.services.process_equipment_timeline import (
        NO_COUNTED_UNITS,
        NO_SNAPSHOT,
    )

    readiness = done.readiness
    if readiness.status == NO_COUNTED_UNITS:
        return None
    whole = readiness.status == NO_SNAPSHOT
    absent = absent_note(
        readiness.badge,
        f"{readiness.detail} {DYNAMIC_ABSENT_RULE}",
        screen=TITLE,
        process_label=None if whole else done.labels.label(str(done.process)),
    )
    return _page_error(absent.message, text=absent.text, goto=tuple(EQUIPMENT_SCREEN))


def _dynamic_error_note(done: Done) -> dict[str, Any]:
    from capa_simulation.components.process_capa_view import (
        DYNAMIC_DB_ERROR_TITLE,
        DYNAMIC_ERROR_TITLE,
        DYNAMIC_OFFICIAL_KEPT,
    )

    if done.readiness is None:
        return _page_error(
            done.dynamic_error or "설비 DB 를 열지 못했습니다.", text=DYNAMIC_DB_ERROR_TITLE
        )
    return _page_error(f"{done.dynamic_error} {DYNAMIC_OFFICIAL_KEPT}", text=DYNAMIC_ERROR_TITLE)


def absent_block(done: Done) -> dict[str, Any] | None:
    """설비 일정이 서지 않을 때 그 자리 — 마크(글은 PD-01 알림) 또는 빈 상태 평문 한 줄."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.process_capa_view import NO_COUNTED_UNITS_HELP
    from capa_simulation.services.process_equipment_timeline import NO_COUNTED_UNITS

    if done.dynamic is not None:
        return None
    readiness = done.readiness
    if readiness is not None and not done.dynamic_error and readiness.status == NO_COUNTED_UNITS:
        return {"mark": None, "line": readiness.detail, "help": NO_COUNTED_UNITS_HELP}
    # 마크 곁 「Alarm 확인 필요」 — 지금 마크(data_error_mark_html)의 둘째 칸 글.
    return {"mark": MARK_LABEL, "next": MARK_NEXT, "line": None, "help": None}


def tool_block(done: Done, inputs: Mapping[str, Any], drawn: Any) -> dict[str, Any]:
    """표 도구 줄 — 구획 칩 · 두 고르기 · 제품별 소요대수 · 분류 · 내려받기(`_render_tool_row`)."""
    from capa_simulation.components.process_capa_canvas import (
        SECTION_DOWNTIME,
        SECTION_EFFECT,
        SECTION_IDS,
        SECTION_UNITS,
    )
    from capa_simulation.components.process_capa_view import (
        BASIS_LABEL,
        BASIS_LABELS,
        SECTION_LABELS,
        SECTIONS_HELP,
        UNITS_VIEW_LABEL,
        UNITS_VIEW_LABELS,
        picker_help,
    )

    view = done.view
    collapsed = inputs["collapsed"]
    show_basis = view.dynamic is not None and SECTION_EFFECT not in collapsed
    show_units = (
        view.dynamic is not None
        and view.dynamic.canvas.has_units
        and SECTION_UNITS not in collapsed
    )
    more = [
        {
            "key": "show_all_units",
            "label": "더 보기 — 신규 설비 모두",
            "on": done.options.show_all_units,
        }
        if SECTION_UNITS not in collapsed
        and (drawn.hidden_units > 0 or done.options.show_all_units)
        else None,
        {
            "key": "show_all_arrows",
            "label": "더 보기 — 비가동 호기 모두",
            "on": done.options.show_all_arrows,
        }
        if SECTION_DOWNTIME not in collapsed
        and (drawn.hidden_arrow_units > 0 or done.options.show_all_arrows)
        else None,
    ]
    return {
        "sections": {
            "caption": "구획",
            "options": [[section, SECTION_LABELS[section]] for section in SECTION_IDS],
            "opened": [section for section in SECTION_IDS if section not in collapsed],
            "help": SECTIONS_HELP,
        },
        "basis": (
            {
                "label": BASIS_LABEL,
                "options": [[key, text] for key, text in BASIS_LABELS.items()],
                "value": done.options.basis,
                "help": None if show_units else picker_help(basis=True, units=False),
            }
            if show_basis
            else None
        ),
        "units_view": (
            {
                "label": UNITS_VIEW_LABEL,
                "options": [[key, text] for key, text in UNITS_VIEW_LABELS.items()],
                "value": done.options.units_view,
                "help": picker_help(basis=show_basis, units=True),
            }
            if show_units
            else None
        ),
        "expand": {
            "label": "제품별 소요대수",
            "on": bool(done.options.expand),
            "disabled": not inputs["products_open"],
            "help": EXPAND_HELP,
        },
        "split": (
            {"caption": "분류", "options": list(inputs["splits"]), "value": inputs["split"]}
            if inputs["expanded"]
            else None
        ),
        "downloads": {
            "menu": "내려받기",
            "csv": (
                {"label": "이 공정 단축 일정 CSV", "file_name": view.units_csv_file_name}
                if done.units_csv is not None
                else None
            ),
            "xlsx": {"label": "시트 엑셀", "file_name": view.sheet_file_name},
        },
        "more": [item for item in more if item is not None],
    }


def effect_line(done: Done) -> dict[str, str] | None:
    """머리 아래 UPEH 가정 효과 한 줄 — 화면 파일 `assumption_effect_line`."""
    import pandas as pd

    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.upeh_assumption import (
        AssumptionEffect,
        effect_text,
        plan_counts,
        required_drop,
    )

    assumption = done.assumption
    if assumption is None or not assumption.active:
        return None
    elsewhere = "필요 단축 일정은 이 가정을 걸지 않습니다(늘 가정 전)."
    if not done.upeh_token or done.assumed_summary is None:
        text = effect_text(AssumptionEffect(percent=assumption.percent, applied=False))
        return {"icon": "science", "text": plain(text) or "", "help": elsewhere}
    official_counts = assumed_counts = None
    dynamic = done.dynamic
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
        required_drop=required_drop(done.summary, done.assumed_summary, done.upeh_token[1]),
        official=official_counts,
        assumed=assumed_counts,
        shortage_months=(done.official_kpis.shortage_months, done.kpis.shortage_months),
    )
    basis = (
        "이 화면 단축 목표는 판정 기준의 확보 기준(월별)이고 기간은 "
        f"{month_label(done.start)}–{month_label(done.end)}(RQ_REQB)입니다. "
        f"{UPEH_SCOPE_HELP} {elsewhere}"
    )
    return {"icon": "science", "text": plain(effect_text(effect)) or "", "help": basis}


def bands_block(done: Done) -> dict[str, Any]:
    """출처 띠 — HOME 칸 · 필요 단축 일정 카드에서 들어온 방문(화면 파일 517 ~ 560 줄)."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.process_detail_state import (
        SHORTENING_BAND_HELP,
        equipment_band_tail,
        origin_band_text,
        shortening_band_text,
    )
    from capa_simulation.services.month_columns import month_label

    out: dict[str, Any] = {"origin": None, "card": None}
    entry = done.entry
    if entry is None:
        return out
    route = ROUTE_BANDS.get(entry.source or "")
    if route is not None and entry.process is not None and done.ask.process == entry.process:
        head, label, screen, help_text = route
        month = done.ask.month if done.ask.month is not None else entry.month
        parts = [head, plain(literal_markdown(done.labels.label(str(entry.process)))) or ""]
        if month is not None:
            parts.append(month_label(month))
        out["route"] = {
            "icon": "call_received",
            "text": " · ".join(parts),
            "back": {"label": label, "screen": screen, "help": help_text},
        }
    if entry.origin is not None:
        month = entry.origin.month
        band = origin_band_text(entry.origin, month_text=month_label(month) if month else "-")
        if done.equipment_here is not None:
            band = f"{band} · 설비는 {literal_markdown(done.equipment_here)} 기준"
        out["origin"] = {"icon": "call_received", "text": plain(band)}
    if entry.shortening_origin is not None:
        band = shortening_band_text(entry.shortening_origin)
        tail = equipment_band_tail(entry.shortening_origin.equipment, done.equipment_here)
        if tail is not None:
            band = f"{band} · {tail}"
        out["card"] = {
            "icon": "call_received",
            "text": plain(band),
            "help": SHORTENING_BAND_HELP,
            "back": {"label": "필요 단축 일정", "help": BACK_TO_SHORTENING_HELP},
        }
    return out


def blocks(done: Done, *, mode: str) -> dict[str, Any]:
    """화면 덩이(등록표 id → 자료). 서지 않는 덩이는 키를 두지 않는다(등록표 `contract.absent`)."""
    from capa_simulation.api import figures
    from capa_simulation.components.home_dimensions import (
        DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        NARROW_LABEL_COLUMN_WIDTH_PX,
    )
    from capa_simulation.components.month_sheet_canvas import SELECTED_BORDER_PX
    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config
    from capa_simulation.components.process_capa_canvas import SELECTED_UNDERLINE_PX
    from capa_simulation.components.process_capa_view import (
        ENTRY_SECTIONS,
        shortening_link_needed,
    )
    from capa_simulation.design import tokens

    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    out[f"{VIEW}/conditions"] = conditions_block(done)
    out[f"{VIEW}/alerts"] = {"items": alerts_block(done)}
    if done.error is not None:
        out[f"{VIEW}/error"] = _error_block(done)
        from capa_simulation.sidebar_status import NO_PROCESS_MARK

        # 카드는 멈춘 회차에도 선다 — 「조회 조건」 제목만 남은 빈 구역을 만들지 않는다(화면 파일).
        out[f"{VIEW}/card.condition"] = {
            "items": [CARD_LABEL, NO_PROCESS_MARK],
            "label": CARD_LABEL,
            "icon": CARD_ICON,
        }
        return out
    if done.process is None or done.view is None:
        out[f"{VIEW}/empty"] = {"items": [NO_PROCESS_TEXT]}
        return out
    out[f"{VIEW}/card.condition"] = card_block(done)
    header = header_markdown(done)
    out[f"{VIEW}/header"] = {
        "items": [header],
        "label": done.labels.label(str(done.process)),
        "badges": _badge_parts(header),
    }
    steps = steps_block(done)
    if steps is not None:
        out[f"{VIEW}/steps"] = steps
    from capa_simulation.process_detail_state import EQUIPMENT_BASIS_OFFICIAL

    out[f"{VIEW}/links"] = {
        "constraint": {
            "label": "이 공정 제약 시뮬레이션",
            "icon": "call_split",
            "disabled": not done.constraint_ready,
            "help": done.constraint_help,
            "process": done.process,
            # HOME 칸으로 연 상세(설비 「공식 고정」)에서 넘어가는 링크 — 제약 시뮬레이션이 그 방문
            # 동안 CS-03 을 낸다.
            "locked": done.entry is not None
            and done.entry.equipment_basis == EQUIPMENT_BASIS_OFFICIAL,
        },
        "home": {"label": "HOME", "icon": "arrow_back"},
    }
    line = effect_line(done)
    if line is not None:
        out[f"{VIEW}/effect"] = line
    out[f"{VIEW}/bands"] = bands_block(done)
    out[f"{VIEW}/kpis"] = kpi_block(done)
    drawn, inputs = canvas(done, mode)
    out[f"{VIEW}/tools"] = tool_block(done, inputs, drawn)
    out[f"{VIEW}/canvas.labels"] = figures.figure_payload(
        drawn.labels,
        mode=mode,  # type: ignore[arg-type]
        config=hover_chart_config() if drawn.labels.data else static_chart_config(),
    )
    out[f"{VIEW}/canvas.months"] = figures.figure_payload(
        drawn.months,
        mode=mode,  # type: ignore[arg-type]
        config=hover_chart_config(),
    )
    with_tokens = figures.build_in_mode(
        mode,  # type: ignore[arg-type]
        lambda: {
            "accent": str(tokens.ACCENT),
            "strong": str(tokens.BORDER_STRONG),
            "shortage": str(tokens.STATUS_SHORTAGE),
        },
    )
    out[f"{VIEW}/canvas.frame"] = {
        "months": list(done.months),
        "height": drawn.height,
        "header_height": drawn.header_height,
        "column_px": tokens.MONTH_COLUMN_WIDTH_PX,
        "label_px": DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        "narrow_label_px": NARROW_LABEL_COLUMN_WIDTH_PX,
        "visible_months": tokens.DASHBOARD_MONTH_SCROLL_THRESHOLD,
        "scrollbar_px": tokens.SCROLLBAR_HEIGHT_PX,
        "outer_px": tokens.OUTER_BORDER_WIDTH_PX * 2,
        "border_px": SELECTED_BORDER_PX,
        "underline_px": SELECTED_UNDERLINE_PX,
        "colors": with_tokens,
        "hidden_units": drawn.hidden_units,
        "hidden_arrow_units": drawn.hidden_arrow_units,
        "row_ids": list(drawn.row_ids),
        "head": frame_head(
            done,
            drawn,
            shortage_months(
                out[f"{VIEW}/canvas.months"]["layout"],
                height=drawn.height,
                header_height=drawn.header_height,
            ),
        ),
    }
    absent = absent_block(done)
    if absent is not None:
        out[f"{VIEW}/absent"] = absent
    evidence = evidence_months(done)
    out[f"{VIEW}/evidence.months"] = evidence
    opening = evidence.get(str(done.month))
    if opening is not None:
        out[f"{VIEW}/evidence"] = {"items": [opening["html"]], "month": done.month}
    # 팝업 판 이름표는 지금 공정 팝업(`process_field._text_func`)처럼 이 선택지 안에서 겹치지 않게
    # 가른 글자 — 표시명이 다른 선택지와 같으면 「표시명 (원본)」(지문 entry.options).
    option_text = done.labels.unique_format_func(done.process_options)
    out[f"{VIEW}/entry"] = {
        "process": done.process,
        "month": done.month,
        "scroll_month": done.entry.scroll_month,
        "source": done.entry.source,
        "reopen": ENTRY_SECTIONS.get(done.entry.source or "")
        or ROUTE_SECTIONS.get(done.entry.source or ""),
        "options": [[name, option_text(name)] for name in done.process_options],
        "shortening_link_help": done.shortening_link_help,
    }
    if done.dynamic is not None:
        out[f"{VIEW}/closing"] = {
            "marks": [
                {"icon": "event_busy", "text": plain(m), "help": plain(h)}
                for m, h in done.closing_marks
            ],
            "link": (
                {"label": CLOSING_LINK_LABEL, "help": done.shortening_link_help}
                if shortening_link_needed(
                    arrived_from_card=done.entry.shortening_origin is not None
                )
                else None
            ),
        }
    return out


def _error_block(done: Done) -> dict[str, Any]:
    """멈춘 회차의 자리 — 마크(「데이터 Error」 + 곁 「Alarm 확인 필요」, 지금
    `data_error_mark_html`) 또는 빈 상태 평문 한 줄. 글은 PD-01 알림으로만 간다."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(done.error or "")
    return {
        "code": ERROR_CODE,
        "message": done.error,
        "stage": done.stage,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }


# --------------------------------------------------------------------------- 경로 인자 · 파일
def route_factors(done: Done, month: int) -> dict[str, Any]:
    """「경로별 인자」 — `_render_route_factors` 와 같은 표 · 공통 인자 · 제외 경로."""
    import math

    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.process_capa_view import (
        ROUTE_FACTORS_UPEH_HELP,
        ROUTE_FACTORS_UPEH_MARK,
        ROUTE_LOAD_BASIS_HELP,
        _number,
        _ratio_text,
    )
    from capa_simulation.services.process_capa_detail import (
        ROUTE_COLUMNS,
        ROUTE_LOAD_BASIS_COLUMN,
        with_route_load_basis,
    )
    from capa_simulation.services.simulation_cache import (
        get_process_month_trace,
        token_route_exceptions,
    )

    view = done.view
    out: dict[str, Any] = {
        "upeh": (
            {"text": ROUTE_FACTORS_UPEH_MARK, "help": ROUTE_FACTORS_UPEH_HELP}
            if view.upeh_token
            else None
        ),
        "month": month,
    }
    try:
        trace = get_process_month_trace(
            view.scenario_key,
            view.process,
            month,
            _scenario_tables=view.scenario_tables,
            _reference_tables=view.reference_tables,
        )
    except (KeyError, ValueError):
        trace = None
    if trace is None:
        # 지금 `render_data_error("경로 인자를 읽지 못했습니다.", code="PD-01")` — 마크 두 칸만.
        out.update(
            {
                "error": "경로 인자를 읽지 못했습니다.",
                "mark": MARK_LABEL,
                "next": MARK_NEXT,
            }
        )
        return out
    routes = with_route_load_basis(
        trace.routes.reindex(columns=ROUTE_COLUMNS),
        trace.process,
        token_route_exceptions(view.scenario_key[1]),
    )

    def cell(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, float) and math.isnan(value):
            return None
        if hasattr(value, "item"):
            value = value.item()
            if isinstance(value, float) and math.isnan(value):
                return None
        return value

    if routes.empty:
        out["empty"] = "이 달 이 공정의 경로가 없습니다."
    else:
        labels = {"ST": "ST(분)"}
        out[f"{VIEW}/route_factors"] = _plain_table(
            routes, labels=labels, helps={ROUTE_LOAD_BASIS_COLUMN: ROUTE_LOAD_BASIS_HELP}, cell=cell
        )
    common = trace.common_factors
    parts = []
    if common.run_day is not None:
        parts.append(f"RUN_DAY {common.run_day:g}")
    if common.module_count is not None:
        parts.append(f"모듈수 {common.module_count:g}")
    for row in common.by_class.to_dict("records"):
        run_rate = _number(row.get("CAPA_RUN_RATE"))
        vital = _number(row.get("편중률"))
        parts.append(
            f"{row.get('양산구분')} 효율 {_ratio_text(run_rate)} · "
            f"여유율(편중률) {_ratio_text(vital)}"
        )
    out["common"] = ("공통 인자 — " + " · ".join(parts)) if parts else None
    if not trace.excluded.empty:
        out["excluded"] = {
            "caption": f"제외 경로 {len(trace.excluded)}행(규칙상 제외 포함)",
            "table": _plain_table(trace.excluded, labels={}, helps={}, cell=cell),
        }
    return out


def _cell_text(value: Any) -> str:
    """읽기 표 칸 글 — 빈 값은 빈 글(지금 `placeholder=""`), 실수는 넷째 자리까지(끝 0 걷음)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return (
            f"{value:,.4f}".rstrip("0").rstrip(".") if not value.is_integer() else f"{value:,.0f}"
        )
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def _plain_table(
    frame: pd.DataFrame,
    *,
    labels: Mapping[str, str],
    helps: Mapping[str, str],
    cell: Any,
) -> dict[str, Any]:
    """공용 읽기 표(`DataTable`) 꼴 — 칸마다 {원래 값, 보일 글}. 수 칸은 오른쪽. 표 도구 막대 CSV
    는 이 프레임(지금 `_render_route_factors` 가 `st.dataframe` 에 넘기는 경로 · 제외 경로)으로
    짓는다."""
    import pandas as pd

    from capa_simulation.api.table_csv import offer

    numeric = {
        str(name)
        for name in frame.columns
        if pd.api.types.is_numeric_dtype(frame[name])
        and not pd.api.types.is_bool_dtype(frame[name])
    }
    block = {
        "columns": [
            {
                "name": str(name),
                "label": labels.get(str(name), str(name)),
                "kind": "number" if str(name) in numeric else "text",
                "align": "right" if str(name) in numeric else "left",
                "width": "small",
                "help": helps.get(str(name)),
            }
            for name in frame.columns
        ],
        "rows": [
            [{"value": cell(value), "text": _cell_text(cell(value))} for value in record]
            for record in frame.itertuples(index=False)
        ],
        "height": "content",
    }
    return offer(block, frame)


def units_csv(done: Done) -> tuple[str, bytes] | None:
    """「이 공정 단축 일정 CSV」 — 지금 내려받기와 같은 바이트 · 이름(BOM 붙은 UTF-8)."""
    if done.units_csv is None or done.view is None:
        return None
    return done.view.units_csv_file_name, done.units_csv


def sheet_xlsx(done: Done) -> tuple[str, bytes]:
    """「시트 엑셀」 — `process_capa_workbook(sheet_request(...))`(지금 화면 상태 그대로)."""
    from capa_simulation.components.process_capa_view import sheet_request
    from capa_simulation.components.process_capa_workbook import process_capa_workbook

    inputs = _canvas_inputs(done)
    request = sheet_request(
        done.view,
        expanded=inputs["expanded"],
        split=inputs["split"],
        collapsed=inputs["collapsed"],
        product_demand=inputs["product_demand"],
        show_all_units=done.options.show_all_units,
        show_all_arrows=done.options.show_all_arrows,
        basis=done.options.basis,
        units_view=done.options.units_view,
    )
    return done.view.sheet_file_name, process_capa_workbook(request)


# --------------------------------------------------------------------------- 창구
def view_route(request: Request) -> JSONResponse:
    """`GET /api/v1/views/process-capa-detail` — 화면 값 묶음(E14 · E15 · E16 을 한 창구로).

    질의: `source` · `from` · `to`(화면 값 묶음과 같다 — 조회기간) · `theme` · 공정 · 들어온 길
    (`process` · `month` · `keep` · `entry` · 카드 값 · `h_*`) · 화면 값(`collapsed` · `basis` ·
    `units_view` · `expand` · `split` · `product` · `show_all_units` · `show_all_arrows`) ·
    UPEH 가정
    (`upeh` · `upeh_from` · `upeh_to`). 들어온 길 낱말은 조회기간 `from` 과 겹치므로 `entry` 다."""
    from capa_simulation.api import figures
    from capa_simulation.api.app import _meta, _versions, envelope, refusal
    from capa_simulation.api.app import database as database_path

    query = request.query_params
    mode = figures.parse_mode(query.get("theme"))
    if mode is None:
        return refusal(422, "bad_theme", "테마 값이 아닙니다(light · dark).")
    opened = _opened(request)
    if isinstance(opened, _NoRevision):
        # 공식버전 없음 — 거절이 아니라 「올라온 리비전 없음」 장면(빈 상태 회색 줄 · SC-01 · 잠긴
        # 공정 줄 — 결정 9).
        data = {
            "blocks": no_revision_blocks(database_path(), opened.selected),
            "meta": {**_meta(request, opened.selected, None), "theme": mode},
        }
        return envelope(data)
    if isinstance(opened, JSONResponse):
        return opened
    try:
        out = blocks(opened, mode=mode)
    except figures.FigureError as error:
        return refusal(500, "figure_refused", f"그림을 브라우저 꼴로 싣지 못했습니다 — {error}")
    meta = {
        **_meta(request, opened.selected, opened.source),
        "applied": [opened.start, opened.end],
        "theme": mode,
    }
    return envelope({"blocks": out, "meta": meta}, versions=_versions(opened.source))


class _NoRevision:
    """공식버전이 없어 불러온 리비전이 없는 요청 — 고른(또는 기본) 조회기간을 든다."""

    def __init__(self, selected: tuple[int, int]) -> None:
        self.selected = selected


def _stopped_session() -> Any:
    """멈춘 회차의 설비 세션(새 세션 기본값) — 못 읽으면 None(지금 화면도 그 줄을 건너뜀)."""
    from capa_simulation import settings
    from capa_simulation.api.space_editor import open_session
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        return open_session(str(settings.EQUIPMENT_DUCKDB_PATH.resolve()))
    except BOOTSTRAP_ERRORS:
        return None


def no_revision_blocks(database: str, selected: tuple[int, int]) -> dict[str, Any]:
    """공식버전이 없는 장면 — 지금 화면이 공통 진입에서 멈춘 갈래(빈 상태 회색 줄 · 상태 알림
    `SC-01`
    하나 · 잠긴 공정 줄 「공식버전 없음」 · 카드 표지)."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import (
        bootstrap_error_message,
        empty_state,
        stopped_field_value,
    )
    from capa_simulation.sidebar_status import NO_PROCESS_MARK

    message = bootstrap_error_message(
        NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=process_labels(database)
    )
    shell = conditions(None, selected, period=("selected", *selected))
    value = stopped_field_value(message)
    rows = list(shell["rows"])
    items = list(shell["items"])
    notes = [_page_error(message, text=ERROR_TEXT)]
    # 지금 화면은 공통 진입에서 멈춘 회차에도 설비 시나리오 줄을 세우고 그 줄의 SB-20 을 낸다
    # (`render_stopped_equipment_scenario_row` — `_stopped_equipment` 와 같은 꼴, 반박 F1 (4)).
    session = _stopped_session()
    if session is not None:
        from capa_simulation.components.equipment_scenario_status import (
            equipment_field_label,
            equipment_status_badge,
        )

        label = equipment_field_label(session)
        status = _status(equipment_status_badge(session, unsaved=False))
        rows.append(
            {
                "slug": "equipment_scenario",
                "name": "설비 시나리오",
                "status": status,
                "value": plain(label),
                "icon": "precision_manufacturing",
                "pending": False,
            }
        )
        items.append("설비 시나리오")
        if status:
            items.append(status["text"])
        items.append(label)
        notes.append(_unmerged_note(session))
    rows.append(
        {
            "slug": "process",
            "name": "공정",
            "status": None,
            "value": value,
            "icon": "account_tree",
            "pending": False,
        }
    )
    state = empty_state(message)
    return {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/conditions": {**shell, "rows": rows, "items": [*items, "공정", value]},
        f"{VIEW}/alerts": {"items": notes},
        f"{VIEW}/error": {
            "code": ERROR_CODE,
            "message": message,
            "stage": "entry",
            "mark": None,
            "line": None if state is None else state.line,
        },
        f"{VIEW}/card.condition": {
            "items": [CARD_LABEL, NO_PROCESS_MARK],
            "label": CARD_LABEL,
            "icon": CARD_ICON,
        },
    }


def _opened(request: Request) -> Done | _NoRevision | JSONResponse:
    """질의를 읽고 계산한다 — 들어온 길 낱말은 `entry`(조회기간 `from` 과 겹치지 않게)."""
    from capa_simulation.api.app import database, refusal

    query = request.query_params
    try:
        merged = dict(query)
        merged["from"] = query.get("entry") or ""
        ask = parse_ask(merged)
        options = parse_options(query)
    except QueryError as error:
        return refusal(422, "bad_query", str(error))
    try:
        ref = calc_entry.parse_source(query.get("source"))
        source = calc_entry.open_source(database(), ref)
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.NoRevision:
        return _NoRevision(calc_entry.default_period(query.get("from"), query.get("to")))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    return compute(source, selected, ask, options)


def route_factors_route(request: Request) -> JSONResponse:
    """`GET …/route-factors?month=` — 그 달 경로별 인자(펼칠 때 받는다). 달이 비면 여는 달."""
    from capa_simulation.api.app import _meta, _versions, envelope, refusal

    opened = _opened(request)
    if isinstance(opened, JSONResponse):
        return opened
    if isinstance(opened, _NoRevision):
        return refusal(409, "no_official", "공식버전이 없습니다.")
    if opened.error is not None or opened.view is None:
        return refusal(409, opened.stage or "stopped", opened.error or NO_PROCESS_TEXT)
    try:
        month = _int_month(request.query_params.get("at"), "at") or opened.month
    except QueryError as error:
        return refusal(422, "bad_query", str(error))
    if month not in opened.months:
        return refusal(422, "bad_month", "이 화면 달 축 밖의 달입니다.")
    body = route_factors(opened, int(month))
    table = body.pop(f"{VIEW}/route_factors", None)
    blocks_out: dict[str, Any] = {f"{VIEW}/route_factors.meta": body}
    if table is not None:
        blocks_out[f"{VIEW}/route_factors"] = table
    meta = {**_meta(request, opened.selected, opened.source), "applied": [opened.start, opened.end]}
    return envelope({"blocks": blocks_out, "meta": meta}, versions=_versions(opened.source))


def _file(name: str, body: bytes, media: str) -> Response:
    from urllib.parse import quote

    return Response(
        body,
        media_type=media,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        },
    )


def units_csv_route(request: Request) -> Response:
    from capa_simulation.api.app import refusal

    opened = _opened(request)
    if isinstance(opened, JSONResponse):
        return opened
    if isinstance(opened, _NoRevision):
        return refusal(409, "no_official", "공식버전이 없습니다.")
    if opened.error is not None or opened.view is None:
        return refusal(409, opened.stage or "stopped", opened.error or NO_PROCESS_TEXT)
    made = units_csv(opened)
    if made is None:
        return refusal(409, "no_schedule", "설비 일정이 서지 않아 호기 CSV 가 없습니다.")
    return _file(made[0], made[1], "text/csv; charset=utf-8")


def sheet_xlsx_route(request: Request) -> Response:
    from capa_simulation.api.app import refusal

    opened = _opened(request)
    if isinstance(opened, JSONResponse):
        return opened
    if isinstance(opened, _NoRevision):
        return refusal(409, "no_official", "공식버전이 없습니다.")
    if opened.error is not None or opened.view is None:
        return refusal(409, opened.stage or "stopped", opened.error or NO_PROCESS_TEXT)
    name, body = sheet_xlsx(opened)
    return _file(name, body, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def routes() -> list[Route]:
    """`/api/v1` 아래에 꽂는 창구."""
    return [
        Route(VIEW_PATH, view_route, methods=["GET"]),
        Route(ROUTE_FACTORS_PATH, route_factors_route, methods=["GET"]),
        Route(UNITS_CSV_PATH, units_csv_route, methods=["GET"]),
        Route(SHEET_XLSX_PATH, sheet_xlsx_route, methods=["GET"]),
    ]


__all__ = [
    "Ask",
    "Done",
    "ViewOptions",
    "blocks",
    "compute",
    "parse_ask",
    "parse_options",
    "routes",
    "route_factors",
    "sheet_xlsx",
    "units_csv",
]

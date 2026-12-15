# Purpose: 필요 단축 일정 화면 값 묶음(계획 · 누적 진척 · 기준선)과 내려받기를 세션 없이 짓는다.

"""필요 단축 일정 창구 몫(`GET /api/v1/views/required-shortening` · `…/files/<key>`).

지금 화면(`app_pages/required_shortening.py` → `components/required_shortening_panel.py`)이 세션에서
읽던 화면 값(목표 확보율 · 현재 일정 기준 · 시작 · 끝 월 · 공정 · 진척 비교 · 카드 차례 · 기한 임박
날수)은 요청 질의로 받는다(결정 7 — 화면 값은 브라우저가 든다). 질의가 비면 **새 세션이 처음 연
화면과 같은 값**으로 심는다 — 목표 110%, Static, 공용 조회 조건(0019)의 달 · 공정(지금 고를 수 있는
것만), 비교 안 함, 표시순서, 30일. 지문 대조(`scripts/fp_api.py`)는 질의 없이 부르므로 이 심기가
지금 앱 첫 화면과 같아야 덩이가 같다.

- **계산은 지금 함수 그대로** — 계획은 `shortening_source.load_official_shortening`(두 화면이
  키를 내는 함수 하나), 수요는 같은 키 꼴(`simulation_cache.scenario_cache_key` ·
  `scenario_required_equipment` ·
  `check_scenario_capacity` — 세션 대신 `CalcSource` 로 지은 `PageContext`), CSV 셋은
  `simulation_cache.shortening_csvs`, 진척 보고는 `shortening_report_workbook`. 보드 · 기한 임박은
  `shortening_watch`, 상태 알림 글은 패널의 같은 함수(`_undated_note` · `_usage_note` ·
  `_manual_note` · `static_states_note`)다.
- **보일 값은 서버가 짓는다**(결정 4) — 카드 · KPI · LOB · 호기 줄은 HTML 이 아니라 구조 값(글 ·
  상태
  이름 · 자리 백분율)이고 화면 부품이 같은 모습으로 그린다(나중 물음 L29 권장 「첫 판부터 부품」).
  색은 토큰 이름(상태 이름)이라 테마를 바꿔도 다시 묻지 않는다. 글 규칙은 패널 마크업 함수와 한
  벌이고 `tests/test_web_required_shortening.py` 가 둘의 보이는 글을 묶는다.
- **계획 지문**(`plan.token`) — 다시 세운 계획 키(`KeyedShorteningPlan.key` — 시나리오 키 · 설비
  네 표 ·
  Cut-off 지문 · 달 · 오늘 · 입력 비가동 · 기준)의 해시다. 기준선 저장 · 「이번 주 값 넣기」 는 이
  지문을 실어 보내고 서버가 같은 입력으로 다시 세운 계획의 지문과 다르면 거절한다(「보인 계획 = 얼린
  계획」 — `shortening_writes`). 요청 인자만 해시하면 늘 같아 아무것도 지키지 못하므로 DB 상태가 든
  키를 쓴다.

호기가 없는 설비 DB 는 샘플 fleet 을 그리지 않고 「등록된 호기가 없습니다.」 빈 줄이다(샘플 스위치
끔과 같은 장면 — 가정). 계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말).
"""

from __future__ import annotations

import base64
import hashlib
import importlib
import json
import logging
import os
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import calc_entry
from capa_simulation.api.space_no_fleet import NO_UNITS_HELP as NO_UNITS_HELP

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource

_LOGGER = logging.getLogger(__name__)

VIEW: Final = "required_shortening"
API_VIEW: Final = "required-shortening"
TITLE: Final = "필요 단축 일정"
CARD_LABEL: Final = "필요 단축 일정 조건"
CARD_ICON: Final = "tune"
NO_UNITS_LINE: Final = "등록된 호기가 없습니다."
# 호기 없는 설비 DB 의 조건 카드 「조회할 호기 없음」 표지 풍선은 새 앱 공용 글 하나
# (`NO_UNITS_HELP` — `space_no_fleet` 에서 들임: 새 앱에는 「샘플 데이터」 스위치가 없어 그 구절을
# 뺀 글, 12-07 개편 보드 stale-texts (가) · F14). 지금 앱 글(`sample_data.NO_UNITS_HELP`)은 그대로.
# 「공용 설정」 묶음 — 고른 기간 · 공정은 먼저 그 사람 화면에만 걸고, 모두의 기본은 조건 카드의
# 저장 단추(관리자부터)로만 바뀐다(12-07 개편 보드 shared-default (가)). 지금 앱 풍선
# (`required_shortening_panel.SHARED_FILTER_HELP`)은 그대로 둔다.
SHARED_DEFAULT_HELP: Final = (
    "고른 기간 · 공정은 내 화면에만 걸립니다. 모든 사용자의 기본 조회 조건은 관리자 이상 "
    "등급이 「모두의 기본으로 저장」 을 눌러야 바뀝니다."
)
SHARED_DEFAULT_SAVE: Final = "모두의 기본으로 저장"
# 시작 · 끝 달을 한 벌로 고르는 값 칸의 이름(새 화면만 — 지금 앱은 시작 월 · 끝 월 상자 둘).
MONTHS_LABEL: Final = "기간"
# 저장하지 않은 시나리오 편집으로 기준선 · 넣기를 막는 글 — 지금 `_save_context` 의 글 그대로(시험이
# 원문과 맞댄다).
UNSAVED_SCENARIO_REFUSAL: Final = (
    "저장하지 않은 시나리오 편집이 있어 기준선을 저장하지 않습니다 — 사이드바에서 "
    "시나리오를 저장하거나 편집을 되돌린 뒤 다시 누르세요."
)
STOP_CODE: Final = "RS-01"
# 질의 `today` 를 받는 스위치 — Space 편집기 창구와 같은 환경 값(지문 · 시험 판에서만 켠다).
TODAY_QUERY_ENV: Final = "CAPA_WEB_TODAY_QUERY"
# 내려받기 차례 — 지금 화면 「내려받기 ▾」 메뉴(CSV 셋 + 진척 보고)와 같은 key.
UNITS_CSV: Final = "equipment_shortening_units_csv"
ALL_LEVELS_CSV: Final = "equipment_shortening_units_all_levels_csv"
MONTHS_CSV: Final = "equipment_shortening_months_csv"
REPORT_XLSX: Final = "equipment_shortening_report_xlsx"
# 진척 비교를 고른 질의만 — 지금 `progress_csv_file` 의 key(패널 `_PROGRESS_CSV_KEY`).
PROGRESS_CSV: Final = "equipment_shortening_progress_csv"
FILE_KEYS: Final = (UNITS_CSV, ALL_LEVELS_CSV, MONTHS_CSV, PROGRESS_CSV, REPORT_XLSX)
FILE_BLOCKS: Final[Mapping[str, str]] = {
    UNITS_CSV: f"{VIEW}/download.units_csv",
    ALL_LEVELS_CSV: f"{VIEW}/download.all_levels_csv",
    MONTHS_CSV: f"{VIEW}/download.months_csv",
    PROGRESS_CSV: f"{VIEW}/download.progress_csv",
    REPORT_XLSX: f"{VIEW}/download.report_xlsx",
}
DUE_DAYS_MAX: Final = 365
# 호기 줄 자리 — 패널 `_TRACK_CENTER_PX` 와 같은 값(표지 세로 자리는 화면 CSS 가 같은 수로 그린다).
_MAX_AXIS_LABELS: Final = 12
_EMPTY: Final = "—"

# 처리기 안 무거운 모듈 — 갓 띄운 서버에 첫 요청 여럿이 함께 와도 한 번만 잠금 안에서 들인다
# (Space 편집기 창구 `_warm_imports` 와 같은 까닭 — 바닥 합침 열린 점 「첫 import 경합」).
_LAZY_MODULES: Final = (
    "capa_simulation.services.simulation_cache",
    "capa_simulation.components.required_shortening_panel",
    "capa_simulation.components.shortening_cumulative",
    "capa_simulation.components.shortening_board",
    "capa_simulation.components.shortening_report_workbook",
    "capa_simulation.components.equipment_scenario_status",
    "capa_simulation.persistence.equipment_cache",
)
_IMPORT_LOCK: Final = threading.Lock()
_warmed = threading.Event()


def warm_imports() -> None:
    """처리기 안 무거운 모듈을 한 번은 잠금 안에서 모두 들인다(그 뒤에는 바로 돌아간다)."""
    if _warmed.is_set():
        return
    with _IMPORT_LOCK:
        if _warmed.is_set():
            return
        for name in _LAZY_MODULES:
            importlib.import_module(name)
        _warmed.set()


class ViewRequestError(Exception):
    """요청을 받을 수 없다 — 창구가 그대로 상태 코드 · 짧은 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 질의
@dataclass(frozen=True)
class Ask:
    """요청이 고른 화면 값 — 빈 칸은 새 세션 첫 화면 값으로 심는다."""

    level: float | None = None
    basis: str | None = None
    start: int | None = None
    end: int | None = None
    processes: tuple[str, ...] | None = None
    compare: str | None = None
    compare_name: str | None = None
    highlight: str | None = None
    order: str | None = None
    due_days: int | None = None
    today: date | None = None
    upeh: int = 100
    upeh_from: int | None = None
    upeh_to: int | None = None
    highlight_from: str = "detail"
    highlight_origin: str = ""


# 공용 공정(다른 화면에서 고른 공정 하나 — 새 화면 `state/sharedProcess.ts`)으로 건 강조. 지금 앱은
# 이 길이 없어 강조 출처 표(`shortening_board._HIGHLIGHT_BADGES`)에 두지 않는다. 강조만이다 — 공정
# 선택(0019) · KPI · CSV 에는 들지 않는다.
HIGHLIGHT_FROM_SHARED: Final = "shared"
SHARED_BADGE: Final = "{origin} 에서 고른 공정"
SHARED_BADGE_PLAIN: Final = "다른 화면에서 고른 공정"


def _month(raw: str | None, name: str) -> int | None:
    if not raw:
        return None
    text = raw.replace("-", "").strip()
    if not (text.isdigit() and len(text) == 6 and 1 <= int(text[4:]) <= 12):
        raise ViewRequestError(422, f"bad_{name}", f"달 꼴이 아닙니다: {raw}")
    return int(text)


def parse_ask(query: Mapping[str, str]) -> Ask:
    """질의를 읽는다. 꼴 밖이면 422 — 범위 밖 목표는 받는 범위 거부와 같은 글이다."""
    from capa_simulation.components.shortening_board import (
        _HIGHLIGHT_BADGES as HIGHLIGHT_SOURCES,
    )
    from capa_simulation.components.shortening_board import (
        HIGHLIGHT_FROM_DETAIL,
    )
    from capa_simulation.components.target_level_field import read_level_entry
    from capa_simulation.services.static_qual_schedule import BASES
    from capa_simulation.services.upeh_assumption import clamp_percent

    level: float | None = None
    raw_level = (query.get("level") or "").strip()
    if raw_level:
        read = read_level_entry(raw_level)
        if isinstance(read, str):
            raise ViewRequestError(422, "bad_level", read)
        level = read
    basis = (query.get("basis") or "").strip() or None
    if basis is not None and basis not in BASES:
        raise ViewRequestError(422, "bad_basis", "현재 일정 기준이 아닙니다(Static · 설비 마스터).")
    processes: tuple[str, ...] | None = None
    raw_processes = query.get("processes")
    if raw_processes is not None:
        try:
            parsed = json.loads(raw_processes)
        except ValueError as error:
            raise ViewRequestError(422, "bad_processes", "공정 목록 꼴이 아닙니다.") from error
        if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
            raise ViewRequestError(422, "bad_processes", "공정 목록 꼴이 아닙니다.")
        processes = tuple(dict.fromkeys(parsed))
    due_raw = (query.get("due") or "").strip()
    due: int | None = None
    if due_raw:
        if not due_raw.isdigit() or not 1 <= int(due_raw) <= DUE_DAYS_MAX:
            raise ViewRequestError(422, "bad_due", f"기한 임박 날수는 1 ~ {DUE_DAYS_MAX} 입니다.")
        due = int(due_raw)
    upeh_raw = (query.get("upeh") or "").strip()
    upeh = 100
    if upeh_raw:
        if not upeh_raw.lstrip("-").isdigit():
            raise ViewRequestError(422, "bad_upeh", "UPEH 가정 꼴이 아닙니다.")
        # 지금 칸(`_settle_percent`)과 같다 — 범위 밖 값은 가까운 끝으로(공정 Capa 상세와 같다).
        upeh = clamp_percent(int(upeh_raw))
    highlight_from = (query.get("highlight_from") or "").strip() or HIGHLIGHT_FROM_DETAIL
    if highlight_from not in (*HIGHLIGHT_SOURCES, HIGHLIGHT_FROM_SHARED):
        raise ViewRequestError(422, "bad_highlight_from", "강조 공정을 건 곳이 아닙니다.")
    today: date | None = None
    if os.environ.get(TODAY_QUERY_ENV, "").strip() == "1" and query.get("today"):
        try:
            today = date.fromisoformat(str(query.get("today")))
        except ValueError as error:
            raise ViewRequestError(422, "bad_today", "오늘 꼴이 아닙니다.") from error
    return Ask(
        level=level,
        basis=basis,
        start=_month(query.get("start"), "start"),
        end=_month(query.get("end"), "end"),
        processes=processes,
        compare=(query.get("compare") or "").strip() or None,
        compare_name=(query.get("compare_name") or "").strip() or None,
        highlight=(query.get("highlight") or "").strip() or None,
        order=(query.get("order") or "").strip() or None,
        due_days=due,
        today=today,
        upeh=upeh,
        upeh_from=_month(query.get("upeh_from"), "upeh_from"),
        upeh_to=_month(query.get("upeh_to"), "upeh_to"),
        highlight_from=highlight_from,
        highlight_origin=(query.get("highlight_origin") or "").strip(),
    )


# --------------------------------------------------------------------------- 연 재료
@dataclass
class Opened:
    """한 요청의 재료 — 지금 화면이 머리부터 `_prepare` 까지 모으는 값과 같은 차례."""

    source: CalcSource | None
    selected_period: tuple[int, int]
    today: date
    equipment_db: str
    session: Any = None
    frames: tuple[Any, Any, Any] | None = None
    no_units: bool = False
    cutoff: Any = None
    inactive_floors: frozenset[Any] = frozenset()
    labels: Any = None
    basis: str = "Static"
    level: float = 1.1
    stop: Any = None
    equipment_error: str | None = None
    context: Any = None
    demand: Any = None
    month_options: list[int] = field(default_factory=list)
    profile: Any = None
    months: tuple[int, ...] = ()
    keyed: Any = None
    ordered: tuple[str, ...] = ()
    selected: tuple[str, ...] = ()
    absent: tuple[str, ...] = ()
    manual: Any = None
    plan_for: Callable[[str], Any] | None = None
    upeh: int = 100
    upeh_from: int | None = None
    upeh_to: int | None = None
    # UPEH 가정 칸 — 선택지(조회기간 가운데 이번 달 이후)와 다진 구간(지금 UPEH 칸 규칙).
    upeh_options: tuple[int, ...] = ()
    upeh_raw: tuple[int, int] | None = None
    assumption: Any = None

    @property
    def plan(self) -> Any:
        return None if self.keyed is None else self.keyed.plan

    @property
    def revision(self) -> tuple[str | None, int | None]:
        snapshot = None if self.session is None else self.session.snapshot
        if self.no_units or snapshot is None:
            return None, None
        return snapshot.revision.revision_id, snapshot.revision.revision_no

    @property
    def scope(self) -> list[str]:
        """KPI · 기한 임박 범위 — 고른 공정(표시순서), 없으면 맞댄 공정 전체."""
        chosen = set(self.selected)
        return [p for p in self.ordered if p in chosen] if self.selected else list(self.ordered)


def equipment_database() -> str:
    """이 요청이 여는 설비 DB — DB 폴더 없이 뜬 서버면 503(`app.database()` 와 같은 거절)."""
    from capa_simulation import settings
    from capa_simulation.api.app import database

    try:
        database()
    except calc_entry.SourceError as error:
        raise ViewRequestError(error.status, error.code, error.message) from error
    return str(settings.EQUIPMENT_DUCKDB_PATH.resolve())


def page_context(source: CalcSource, selected: tuple[int, int]) -> Any:
    """`page_bootstrap.load_page_context()` 와 같은 꼴 — 세션 대신 고른 리비전 · 조회기간."""
    from capa_simulation.page_bootstrap import PageContext
    from capa_simulation.persistence.cache import load_global_route_load_exceptions
    from capa_simulation.services.simulation_cache import get_prepared_display_order

    tables = dict(source.reference_tables)
    return PageContext(
        reference_version=source.reference_version,
        reference_tables=tables,
        display_order=get_prepared_display_order(tables["RQ_DISPLAY_ORDER"]),
        active_scenario=source.active,  # type: ignore[arg-type]
        selected_start_month=selected[0],
        selected_end_month=selected[1],
        route_exceptions=load_global_route_load_exceptions(source.database),
    )


def shortening_demand(context: Any) -> Any:
    """`shortening_source.load_shortening_demand` 의 몸 — 문맥만 세션 대신 받는다."""
    from capa_simulation.components.shortening_source import ShorteningDemand
    from capa_simulation.services import simulation_cache

    key = simulation_cache.scenario_cache_key(
        context.reference_version,
        context.active_scenario,
        context.selected_start_month,
        context.selected_end_month,
        route_exceptions=context.route_exceptions.declaration,
    )
    loader = simulation_cache.scenario_required_equipment(
        key,
        scenario_tables=context.active_scenario["tables"],
        reference_tables=context.reference_tables,
    )
    simulation_cache.check_scenario_capacity(
        key,
        _scenario_tables=context.active_scenario["tables"],
        _reference_tables=context.reference_tables,
        _required_equipment=loader,
    )
    return ShorteningDemand(context=context, key=key, loader=loader)


def open_source(query: Mapping[str, str]) -> tuple[CalcSource | None, tuple[int, int]]:
    """고른 리비전 · 조회기간. 공식버전이 없으면 (None, 기본 조회기간)."""
    from capa_simulation.api.app import database

    try:
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
        except calc_entry.NoRevision:
            return None, calc_entry.default_period(query.get("from"), query.get("to"))
        return source, calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        raise ViewRequestError(error.status, error.code, error.message) from error


def open_view(query: Mapping[str, str], ask: Ask | None = None) -> Opened:
    """지금 화면 머리 → 패널 `_prepare` 와 같은 차례로 계획까지 세운다. 멈추면 `stop` 에 까닭."""
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.api.space_editor import open_session
    from capa_simulation.components.process_labels import ProcessLabels
    from capa_simulation.components.required_shortening_panel import (
        _named_stop,
        _ordered_processes,
    )
    from capa_simulation.components.shortening_source import (
        ShorteningStop,
        load_official_shortening,
        shortening_filter_profile_or_default,
        shortening_month_options,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        get_equipment_repository,
        load_floor_states,
        load_process_cutoff,
    )
    from capa_simulation.services.equipment_scenario import calculation_frames
    from capa_simulation.services.required_shortening import DEFAULT_TARGET_LEVEL
    from capa_simulation.services.shortening_filter_profile import (
        absent_filter_processes,
        filter_month_window,
        seeded_filter_month,
    )
    from capa_simulation.services.static_qual_schedule import DEFAULT_BASIS

    warm_imports()
    ask = ask or parse_ask(query)
    from capa_simulation.api.app import business_today

    today = ask.today or business_today()
    equipment_db = equipment_database()
    source, selected_period = open_source(query)
    opened = Opened(
        source=source,
        selected_period=selected_period,
        today=today,
        equipment_db=equipment_db,
        basis=ask.basis or DEFAULT_BASIS,
        level=float(ask.level if ask.level is not None else DEFAULT_TARGET_LEVEL),
        upeh=ask.upeh,
        upeh_from=ask.upeh_from,
        upeh_to=ask.upeh_to,
    )
    opened.labels = ProcessLabels() if source is None else _process_labels(source.database)
    try:
        get_equipment_repository(equipment_db)
        opened.session = open_session(equipment_db)
        opened.cutoff = load_process_cutoff(equipment_db)
        opened.inactive_floors = frozenset(load_floor_states(equipment_db).inactive)
    except BOOTSTRAP_ERRORS as exc:
        from capa_simulation import settings

        opened.equipment_error = "설비 일정을 준비하지 못했습니다. " + bootstrap_error_message(
            exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)
        )
        return opened
    snapshot = opened.session.snapshot
    if snapshot is not None:
        opened.frames = snapshot.calculation_frames()
    else:
        from capa_simulation.services.equipment_contract import (
            empty_downtime_schedule,
            empty_equipment_baseline,
            empty_equipment_master,
        )

        opened.frames = calculation_frames(
            empty_equipment_baseline(), empty_equipment_master(), empty_downtime_schedule(), ()
        )
    if opened.frames[1].empty:
        opened.no_units = True
        return opened
    if source is None:
        # 지금 화면은 활성 시나리오를 못 열어 그 예외의 글(`bootstrap_error_message` — 공식버전
        # 없음 전문)로 멈추고, 그 글이 빈 상태라 마크 대신 회색 「공식버전 없음」 한 줄 · SC-01
        # 이다(`render_data_error`).
        from capa_simulation import settings
        from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision

        opened.stop = ShorteningStop(
            "scenario",
            bootstrap_error_message(
                NoActiveRevision(NO_OFFICIAL_MESSAGE),
                database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH),
                labels=opened.labels,
            ),
        )
        return opened
    context = page_context(source, selected_period)
    opened.context = context
    try:
        opened.demand = shortening_demand(context)
    except BOOTSTRAP_ERRORS as exc:
        from capa_simulation import settings

        message = bootstrap_error_message(
            exc,
            database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH),
            labels=opened.labels,
        )
        opened.stop = ShorteningStop("scenario", message)
        return opened
    options = shortening_month_options(opened.demand, opened.cutoff)
    if isinstance(options, ShorteningStop):
        opened.stop = _named_stop(options, opened.labels)
        return opened
    opened.month_options = list(options)
    profile = shortening_filter_profile_or_default(equipment_db)
    opened.profile = profile
    start = ask.start if ask.start in options else None
    end = ask.end if ask.end in options else None
    start = (
        start
        if start is not None
        else seeded_filter_month(profile.start_month, options, options[0])
    )
    end = end if end is not None else seeded_filter_month(profile.end_month, options, options[-1])
    opened.months = tuple(filter_month_window(int(start), int(end), options))
    try:
        opened.manual = manual_downtime_of(equipment_db, opened.session)
    except BOOTSTRAP_ERRORS as exc:
        opened.stop = ShorteningStop(
            "error", f"입력 비가동대수를 읽지 못했습니다 — {bootstrap_error_message(exc)}"
        )
        return opened
    frames = opened.frames
    demand, cutoff, months, manual = opened.demand, opened.cutoff, opened.months, opened.manual

    def plan_for(chosen: str) -> Any:
        return load_official_shortening(
            demand, frames, cutoff, tuple(months), today, manual_downtime=manual, basis=chosen
        )

    opened.plan_for = plan_for
    try:
        opened.keyed = load_official_shortening(
            demand,
            frames,
            cutoff,
            tuple(months),
            today,
            manual_downtime=manual,
            level=opened.level,
            basis=opened.basis,
        )
    except ValueError as exc:
        opened.stop = ShorteningStop(
            "error", f"필요 단축 일정을 계산하지 못했습니다 — {bootstrap_error_message(exc)}"
        )
        return opened
    ordered = _ordered_processes(opened.keyed.plan, context)
    opened.ordered = tuple(ordered)
    allowed = set(ordered)
    chosen = ask.processes if ask.processes is not None else tuple(profile.processes)
    opened.selected = tuple(process for process in chosen if process in allowed)
    opened.absent = tuple(absent_filter_processes(profile.processes, allowed))
    settle_assumption(opened, context)
    return opened


def settle_assumption(opened: Opened, context: Any) -> None:
    """UPEH 가정 칸 값을 다진다 — 지금 `render_upeh_assumption_controls` 와 같은 규칙(선택지는
    사이드바 조회기간 가운데 이번 달 이후 · 선택지 밖 달은 끝 달로 · 시작이 끝보다 늦으면 바꿔
    읽음). 이 화면은
    가정을 계획에 걸지 않는다 — 기준선 저장 거절(`baseline_refusal`)만 이 값을 본다."""
    from capa_simulation.components.upeh_assumption_controls import assumption_month_options
    from capa_simulation.services.upeh_assumption import UpehAssumption

    options = tuple(
        assumption_month_options(
            context.selected_start_month, context.selected_end_month, today=opened.today
        )
    )
    opened.upeh_options = options
    if not options:
        opened.assumption = None
        return
    first = opened.upeh_from if opened.upeh_from in options else options[0]
    last = opened.upeh_to if opened.upeh_to in options else options[-1]
    opened.upeh_raw = (int(first), int(last))
    opened.assumption = UpehAssumption(percent=opened.upeh, start=first, end=last)


def _process_labels(database: str) -> Any:
    from capa_simulation.api.static_capa_view import process_labels

    return process_labels(database)


# --------------------------------------------------------------------------- 계획 지문
def plan_token(keyed: Any) -> str:
    """계획 키의 해시 — 같은 입력 · 같은 DB 상태면 같다(키는 지문 · 날짜 · 달로만 된 튜플)."""
    return hashlib.sha256(repr(keyed.key).encode("utf-8")).hexdigest()[:24]


def screen_token(keyed: Any, *, level: float, scope: Sequence[str], selected: bool) -> str:
    """「이번 주 값 넣기」 의 화면 합계 지문 — 계획 키 + 목표 + 범위 공정 + 고름 여부."""
    body = repr((keyed.key, round(float(level), 6), tuple(scope), bool(selected)))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:24]


# --------------------------------------------------------------------------- 알림
@dataclass(frozen=True)
class _Scope:
    scope: dict[str, object]
    label: str


def sim_scope(source: CalcSource, months: Sequence[int]) -> _Scope:
    """`state_alerts.simulation_scope` 와 같은 범위 — 시나리오 이름표를 세션 대신 리비전에서."""
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = source.content_token
    scope: dict[str, object] = {"token": token}
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append("저장 안 함")
    if months:
        start, end = int(months[0]), int(months[-1])
        scope["period"] = [start, end]
        parts.append(f"{month_label(start)}–{month_label(end)}")
    else:
        from capa_simulation.components.state_alerts import FULL_PERIOD_LABEL

        parts.append(FULL_PERIOD_LABEL)
    return _Scope(scope, " · ".join(parts))


def _paged(note: Mapping[str, Any], href: str = VIEW, title: str = TITLE) -> dict[str, Any]:
    out = dict(note)
    if not out.get("page"):
        out["page"], out["href"] = title, href
    return out


def _state(code: str, **kwargs: Any) -> dict[str, Any]:
    from capa_simulation import alerts

    goto = kwargs.pop("goto", None)
    note = alerts.state_note(code, pageless=True, **kwargs)
    if goto is not None:
        return _paged(note, href=goto[1], title=goto[0])
    return _paged(note)


def session_notes(session: Any) -> list[dict[str, Any]]:
    """설비 시나리오 줄이 내는 상태 알림 둘(`SB-19` · `SB-20`) — 지금 사이드바 줄과 같은 인자."""
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME
    from capa_simulation.persistence.equipment_repository import legacy_trace_message

    count = session.legacy_trace_count
    legacy = _state(
        "SB-19",
        scope=None,
        content=count,
        active=bool(count),
        text=f"옛 배포 설비 리비전 {count}개 — 설비 저장이 막힘. 시나리오 관리 › 설비 시나리오",
        full=legacy_trace_message(count) if count else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
    )
    unmerged = _state(
        "SB-20",
        scope=session.scenario_id or "",
        content=session.notice if session.unmerged else None,
        active=session.unmerged and bool(session.notice),
        text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
        full=session.notice if session.unmerged else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
    )
    return [legacy, unmerged]


def plan_notes(opened: Opened) -> list[dict[str, Any]]:
    """`RS-02` · `RS-07` · `RS-03` · `RS-04` · `RS-05` · `RS-08` — 지금 화면이 내는 차례 그대로."""
    from capa_simulation.components import required_shortening_panel as panel
    from capa_simulation.components.state_alerts import (
        ALARM_ROW_PLACE,
        alarm_table_place,
        alert_table,
        equipment_scope,
        tab_name,
    )
    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB, EQUIPMENT_PREFERENCE_TAB
    from capa_simulation.services.static_qual_schedule import BASIS_STATIC

    if opened.plan is None:
        return [
            _state(code, scope=None, content=None, active=False)
            for code in ("RS-02", "RS-07", "RS-03", "RS-04", "RS-05", "RS-08")
        ]
    assert opened.source is not None
    plan = opened.plan
    months = opened.months
    sim = sim_scope(opened.source, months)
    equipment_id, equipment_no = opened.revision
    label = sim.label + (f" · 설비 r{equipment_no}" if equipment_no is not None else "")
    import pandas as pd

    uncut = set(plan.missing_cutoff)
    groups = (
        (panel.UNMATCHED_SCENARIO_ONLY, plan.required_only),
        (panel.UNMATCHED_EQUIPMENT_ONLY, plan.availability_only),
        (panel.UNMATCHED_STATIC_MISSING, plan.static_missing),
    )
    rows = [(group, name) for group, names in groups for name in names]
    frame = pd.DataFrame(rows, columns=["구분", panel.UNMATCHED_NAME_COLUMN])
    if uncut:
        frame["Cut-off"] = [panel.CUTOFF_MISSING if name in uncut else "" for _, name in rows]
    parts = [f"{group} {len(names)}개" for group, names in groups if names]
    if uncut:
        parts.append(f"그 가운데 Cut-off 미기재 {len(uncut)}개")
    unmatched = _state(
        "RS-02",
        scope={**sim.scope, "equipment": equipment_id},
        content=[
            sorted(plan.required_only),
            sorted(plan.availability_only),
            sorted(uncut),
            *([sorted(plan.static_missing)] if plan.static_missing else []),
        ],
        active=bool(rows),
        text=f"맞대지 못한 공정 {len(rows)}개 — 비교에서 뺌. 목록: {ALARM_ROW_PLACE}",
        full=(
            f"맞대지 못한 공정을 비교에서 뺐습니다 — {' · '.join(parts)}. 그만큼 부족이 작아 보일 "
            f"수 있습니다. 목록은 {alarm_table_place(panel.UNMATCHED_TITLE)} 이고, 설비 마스터 · "
            "시나리오 · Cut-off 에서 그 이름을 맞춥니다."
        ),
        scope_label=label,
        tables=[
            alert_table(
                frame,
                title=panel.UNMATCHED_TITLE,
                file_name="Capa_Shortening_Unmatched_Processes.csv",
                column_help={
                    panel.UNMATCHED_NAME_COLUMN: (
                        panel.MATCH_RULE_HELP + " 이 이름은 공정 표시명이 아니라 원본 공정명입니다."
                    )
                },
            )
        ],
    )
    static = _static_states(opened)
    selected = set(opened.selected)
    scope = opened.scope
    chosen = scope if selected else None
    fleet_label = (f"설비 r{equipment_no}" if equipment_no is not None else "설비 합성 샘플") + (
        f" · 공정 {len(selected)}개" if selected else " · 공정 전체"
    )
    fleet = {"equipment": equipment_id, "processes": sorted(selected) or None}
    assert opened.frames is not None
    equipment = opened.frames[1]
    reversed_ids = (
        plan.static_schedule.reversed_ids
        if plan.basis == BASIS_STATIC and plan.static_schedule is not None
        else frozenset[str]()
    )
    undated = panel._undated_note(equipment, chosen, reversed_ids=reversed_ids)
    fix = (panel._FIX_SCREEN[0], panel._FIX_SCREEN[1])
    rs03 = _state(
        "RS-03",
        scope={**fleet, "basis": plan.basis},
        content=None if undated is None else undated.content,
        active=undated is not None,
        text=None if undated is None else undated.text,
        full=None if undated is None else undated.full,
        scope_label=fleet_label,
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        goto=fix,
    )
    usage = panel._usage_note(equipment, chosen)
    rs04 = _state(
        "RS-04",
        scope=fleet,
        content=None if usage is None else usage.content,
        active=usage is not None,
        text=None if usage is None else usage.text,
        full=None if usage is None else usage.full,
        scope_label=fleet_label,
    )
    manual = panel._manual_note(plan, scope=scope, labels=opened.labels)
    # 입력 비가동은 설비 시나리오마다 따로다 — 범위 · 이름표가 시나리오를 가른다(리비전은 이름표에만
    # 실어 같은 시나리오의 저장은 같은 알림의 바뀜으로 남는다).
    rs05 = _state(
        "RS-05",
        scope={
            **sim.scope,
            "equipment": equipment_id,
            "equipment_scenario": opened.session.scenario_id,
            "processes": sorted(selected) or None,
        },
        content=None if manual is None else manual.content,
        active=manual is not None,
        text=None if manual is None else manual.text,
        full=None if manual is None else manual.full,
        scope_label=f"{sim.label} · {equipment_scope(opened.session).label or '설비 합성 샘플'}",
        tab=tab_name(EQUIPMENT_PREFERENCE_TAB),
        goto=fix,
    )
    return [unmatched, static, rs03, rs04, rs05, snapshot_note(opened.equipment_db)]


def _static_states(opened: Opened) -> dict[str, Any]:
    """`static_states_note` 의 몸 — 시나리오 이름표만 세션 대신 리비전에서(`sim_scope`)."""
    import pandas as pd

    from capa_simulation.components import required_shortening_panel as panel
    from capa_simulation.components.state_alerts import (
        ALARM_ROW_PLACE,
        alarm_table_place,
        alert_table,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.static_qual_schedule import BASIS_STATIC

    assert opened.source is not None
    plan = opened.plan
    sim = sim_scope(opened.source, opened.months)
    equipment_id, equipment_no = opened.revision
    schedule = plan.static_schedule if plan.basis == BASIS_STATIC else None
    rows: list[tuple[str, str, str, str]] = []
    counts = {panel.STATIC_SHORTAGE: 0, panel.STATIC_PAST: 0, panel.STATIC_SPARE: 0}
    if schedule is not None:
        wanted = set(plan.processes)
        for check in schedule.shortages():
            if check.process in wanted:
                counts[panel.STATIC_SHORTAGE] += 1
                rows.append(
                    (
                        panel.STATIC_SHORTAGE,
                        check.process,
                        month_label(check.month),
                        f"{check.shortfall:,.2f}대",
                    )
                )
        for item in schedule.past_assignments():
            if item.process in wanted:
                counts[panel.STATIC_PAST] += 1
                rows.append(
                    (
                        panel.STATIC_PAST,
                        item.process,
                        month_label(item.month),
                        f"{item.unit} 마감 {item.deadline:%Y-%m-%d} → 현재 {item.current:%Y-%m-%d}",
                    )
                )
        for unit in schedule.leftovers:
            if unit.process in wanted:
                counts[panel.STATIC_SPARE] += 1
                rows.append((panel.STATIC_SPARE, unit.process, "", unit.unit))
    parts = []
    if counts[panel.STATIC_SHORTAGE]:
        parts.append(f"{panel.STATIC_SHORTAGE} {counts[panel.STATIC_SHORTAGE]}칸")
    if counts[panel.STATIC_PAST]:
        parts.append(f"{panel.STATIC_PAST} {counts[panel.STATIC_PAST]}대")
    if counts[panel.STATIC_SPARE]:
        parts.append(f"{panel.STATIC_SPARE} {counts[panel.STATIC_SPARE]}대")
    frame = pd.DataFrame(rows, columns=["구분", panel.UNMATCHED_NAME_COLUMN, "월", "내용"])
    return _state(
        "RS-07",
        scope={**sim.scope, "equipment": equipment_id, "basis": plan.basis},
        content=rows,
        active=bool(rows),
        text=f"{' · '.join(parts)} — 목록: {ALARM_ROW_PLACE}",
        full=(
            f"{panel._here()} — Static 기준 현재 일정(Static 월별 가용대수 · Cut-off · Qual 순서로 "
            f"역산)의 상태입니다 — {' · '.join(parts)}. 호기 부족은 Static 을 채울 신규 호기가 "
            "모자란 달이고(그 몫은 단축 · 추가N 으로 이어집니다), 마감 지남은 역산 마감이 오늘보다 "
            "앞이라 현재 일정을 오늘로 미룬 호기, 남는 호기는 Static 을 채우고 남아 현재 일정이 "
            "없는 호기입니다(모자라면 추가N 보다 먼저 씁니다). 목록은 "
            f"{alarm_table_place(panel.STATIC_STATE_TITLE)} 입니다."
        ),
        scope_label=sim.label + (f" · 설비 r{equipment_no}" if equipment_no is not None else ""),
        tables=[
            alert_table(
                frame,
                title=panel.STATIC_STATE_TITLE,
                file_name="Capa_Shortening_Static_States.csv",
                column_help={
                    panel.UNMATCHED_NAME_COLUMN: "공정 표시명이 아니라 원본 공정명입니다."
                },
            )
        ]
        if rows
        else [],
    )


def snapshot_note(database_path: str) -> dict[str, Any]:
    """`RS-08` — 넣기 스냅숏을 못 읽는 동안(`_report_snapshot_alert` 와 같은 글)."""
    from capa_simulation.components import required_shortening_panel as panel
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        load_shortening_progress_log,
        load_shortening_progress_snapshots,
    )

    message = None
    try:
        load_shortening_progress_log(database_path)
    except BOOTSTRAP_ERRORS:
        pass
    else:
        try:
            load_shortening_progress_snapshots(database_path)
        except BOOTSTRAP_ERRORS as exc:
            message = bootstrap_error_message(exc)
    return _state(
        panel.REPORT_SNAPSHOT_ALERT,
        scope=None,
        content=message,
        active=message is not None,
        text=None if message is None else "넣기 스냅숏을 읽지 못함 — 진척 보고는 기록만으로 지음",
        full=(
            None
            if message is None
            else f"{panel._here()} — 「이번 주 값 넣기」 로 남긴 화면 호기 표(설비 DB)를 읽지 못해 "
            "「진척 보고」 엑셀을 기록만으로 짓습니다 — 「누적 진척」 의 넣기 주가 「손으로 적음」 "
            f"으로 서고 「지난 주 대비」 는 견주지 않습니다. {message}"
        ),
        detail=message or "",
    )


def stop_note(
    opened: Opened, text: str, brief: str, goto: tuple[str, str] | None
) -> dict[str, Any]:
    """멈춤 마크의 알림(`RS-01` 사건 — `data_error_mark.data_error_note` 와 같은 꼴)."""
    from capa_simulation.components.data_error_mark import data_error_note

    note = dict(data_error_note(text, code=STOP_CODE, text=brief, goto=goto))
    return _paged(note)


# --------------------------------------------------------------------------- 그릴 값
def _status(rate: float, month: int, thresholds: Any) -> str:
    return str(thresholds.status(rate, month))


def _chip(rate: float, month: int, thresholds: Any) -> dict[str, Any] | None:
    import pandas as pd

    if pd.isna(rate):
        return None
    return {"text": f"{round(rate * 100):,}%", "status": _status(rate, month, thresholds)}


def kpis(opened: Opened, level_plan: Any) -> list[dict[str, str]]:
    """`_kpi_markup` 의 넷 — 라벨 · 값."""
    import pandas as pd

    from capa_simulation.components.required_shortening_panel import _short_processes
    from capa_simulation.services.required_shortening import KIND_NEW

    scope = opened.scope
    short = _short_processes(level_plan)
    units = level_plan.units.loc[level_plan.units["공정"].isin(list(scope))]
    moved = units.loc[units["구분"].ne(KIND_NEW)]
    new = units.loc[units["구분"].eq(KIND_NEW)]
    days = pd.to_numeric(moved["단축일수"], errors="coerce")
    longest = int(days.max()) if not days.dropna().empty else 0
    short_count = sum(1 for process in scope if process in short)
    return [
        {"label": "부족 공정", "value": f"{short_count} / {len(scope)}"},
        {"label": "단축 대상 호기", "value": f"{len(moved)}대"},
        {"label": "최대 단축", "value": f"{longest}일"},
        {"label": "신규 필요", "value": f"{len(new)}대"},
    ]


def lob(opened: Opened, level_plan: Any, thresholds: Any) -> dict[str, Any]:
    """`_lob_markup` 의 줄 넷 — 계획 둘(HOME 과 같은 캐시 키, Past Data 토글은 새 세션 기본값)과
    일정 기준 B/N 둘."""
    from capa_simulation.components.required_shortening_panel import _bottlenecks, _LobRows
    from capa_simulation.services.month_columns import month_label

    months = list(opened.months)
    rows = _lob_rows(opened)
    if not isinstance(rows, _LobRows):  # pragma: no cover — 꼴 지킴
        raise TypeError(rows)
    frame = level_plan.process_months.loc[
        level_plan.process_months["공정"].isin(list(opened.scope))
    ]
    out_rows: list[dict[str, Any]] = [
        {
            "label": "Density (억Gb)",
            "cells": [
                {"num": f"{rows.density[m]:,.2f}"} if m in rows.density else None for m in months
            ],
        },
        {
            "label": "Wafer 계획",
            "cells": [
                {"num": f"{rows.wafer[m] / 1_000:,.0f}K"} if m in rows.wafer else None
                for m in months
            ],
        },
    ]
    for label, column in (
        ("일정 기준 B/N 확보율 현재", "가용대수"),
        ("일정 기준 B/N 확보율 단축 후", "단축후가용대수"),
    ):
        found = _bottlenecks(frame, months, column)
        cells: list[dict[str, Any] | None] = []
        for month in months:
            hit = found.get(int(month))
            if hit is None:
                cells.append(None)
                continue
            rate, process = hit
            cells.append(
                {"chip": _chip(rate, month, thresholds), "name": opened.labels.label(process)}
            )
        out_rows.append({"label": label, "cells": cells, "bn": True})
    return {
        "title": "계획 · LOB 요약",
        "months": [month_label(m) for m in months],
        "rows": out_rows,
        "error": None if not rows.error else f"계획 값을 읽지 못했습니다 — {rows.error}",
    }


def _lob_rows(opened: Opened) -> Any:
    """`_lob_rows` 의 몸 — HOME 「Past Data 포함」 은 새 세션 기본값(세션을 읽지 않는다)."""
    from capa_simulation.components.required_shortening_panel import _LobRows, _month_values
    from capa_simulation.home_state import PAST_DATA_TOGGLE_KEY, home_toggle
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence import cache as persistence_cache
    from capa_simulation.services import simulation_cache
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.past_data import display_month_range

    context = opened.context
    months = opened.months
    try:
        source = available_month_range(context.reference_tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
        include_past = home_toggle({}, PAST_DATA_TOGGLE_KEY)
        past_months = (
            [
                int(month)
                for month in persistence_cache.load_global_past_data(
                    opened.source.database  # type: ignore[union-attr]
                ).monthly["생산계획년월"]
            ]
            if include_past
            else []
        )
        display_range = display_month_range(
            (context.selected_start_month, context.selected_end_month), source, past_months
        )
        if display_range.empty:
            return _LobRows({}, {}, "조회기간에 생산계획이 없습니다.")
        home_key = simulation_cache.build_home_simulation_cache_key(
            reference_version=context.reference_version,
            scenario_token=str(context.active_scenario["content_token"]),
            start_month=display_range.start,
            end_month=display_range.end,
            display_order=context.reference_tables["RQ_DISPLAY_ORDER"],
            route_exceptions=context.route_exceptions.declaration,
        )
        density, _, wafer, *_ = simulation_cache.get_home_simulation(
            cache_key=home_key,
            _tables=context.active_scenario["tables"],
            _display_order=context.reference_tables["RQ_DISPLAY_ORDER"],
            _reference_tables=context.reference_tables,
        )
    except BOOTSTRAP_ERRORS as exc:
        return _LobRows({}, {}, str(exc))
    wanted = set(months)
    return _LobRows(
        density=_month_values(density, "부하량", wanted),
        wafer=_month_values(wafer, "Wafer 부하량", wanted),
    )


def _signed(value: float) -> str:
    return ("+" if value >= 0 else "−") + f"{abs(value):,.2f}"


def card_table(
    by_month: Mapping[int, Mapping[str, Any]], months: Sequence[int], level: float, thresholds: Any
) -> list[dict[str, Any]]:
    """`_card_table` 의 줄 넷 — 칸마다 큰 수 · 작은 줄 · 칩 · 부족 표지."""
    from capa_simulation.components.required_shortening_panel import _STATUS_NOTES

    available: list[dict[str, Any] | None] = []
    for month in months:
        row = by_month.get(month)
        if row is None:
            available.append(None)
            continue
        before, after = float(str(row["가용대수"])), float(str(row["단축후가용대수"]))
        sub = f"→ {after:,.2f}" if round(after - before, 6) != 0 else ""
        available.append({"num": f"{before:,.2f}", "subs": [sub]})
    required: list[dict[str, Any] | None] = [
        {"num": "—" if by_month.get(m) is None else f"{float(str(by_month[m]['소요대수'])):,.2f}"}
        for m in months
    ]
    rates: list[dict[str, Any] | None] = []
    for month in months:
        row = by_month.get(month)
        rate = float("nan") if row is None else float(str(row["확보율"]))
        chip = _chip(rate, month, thresholds)
        rates.append(None if chip is None else {"chip": chip})
    status_line = any(
        float(str(row["과부족"])) < 0 and str(row["상태"]) in _STATUS_NOTES
        for row in (by_month.get(month) for month in months)
        if row is not None
    )
    gaps: list[dict[str, Any] | None] = []
    for month in months:
        row = by_month.get(month)
        if row is None:
            gaps.append(None)
            continue
        gap, after_gap = float(str(row["과부족"])), float(str(row["단축후과부족"]))
        status = str(row["상태"])
        if gap < 0:
            subs = [f"→ {_signed(after_gap)}"]
            pad = False
            if status in _STATUS_NOTES:
                subs.append(_STATUS_NOTES[status])
            elif status_line:
                pad = True
            gaps.append(
                {"num": _signed(gap), "short": True, "subs": subs, "pad": pad, "title": status}
            )
        else:
            gaps.append({"num": _signed(gap)})
    return [
        {"label": "가용대수", "cells": available},
        {"label": "소요대수", "cells": required},
        {"label": "확보율", "cells": rates},
        {"label": f"과부족 (목표 {round(level * 100)}%)", "cells": gaps},
    ]


def _position(day: date, axis: tuple[date, date]) -> float:
    from capa_simulation.components.shortening_timeline import timeline_position

    return round(timeline_position(day, axis), 3)


def unit_rows(
    units: Any,
    months: Sequence[int],
    *,
    today: date,
    short: bool,
    managers: Mapping[str, str],
    other_dates: Mapping[str, date],
    basis: str,
) -> dict[str, Any]:
    """`_units_markup` · `_unit_row` 의 값 — 축 · 격자선 · 오늘 · 호기 줄(표지 자리 백분율)."""
    from capa_simulation.components.required_shortening_panel import _whole
    from capa_simulation.components.shortening_basis_switch import other_mark_label
    from capa_simulation.components.shortening_timeline import month_day, timeline_axis
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.required_shortening import KIND_NEW

    if not months:
        return {"axis": [], "lines": [], "today": None, "rows": [], "empty": None}
    axis = timeline_axis(months)
    lines = [_position(date(m // 100, m % 100, 1), axis) for m in months[1:]]
    today_left = _position(today, axis) if axis[0] <= today < axis[1] else None
    if units.empty:
        message = (
            "부족한 달이 모두 지난 구간이라 당길 수 있는 호기가 없습니다."
            if short
            else "이 목표에서는 부족한 달이 없어 단축할 호기가 없습니다."
        )
        return {"axis": [], "lines": lines, "today": today_left, "rows": [], "empty": message}
    step = max(1, -(-len(months) // _MAX_AXIS_LABELS))
    labels = [
        {"text": month_label(m), "left": _position(date(m // 100, m % 100, 1), axis)}
        for m in list(months)[::step]
    ]
    rows: list[dict[str, Any]] = []
    for record in units.to_dict("records"):
        row = {str(k): v for k, v in record.items()}
        target = row["목표 Qual"]
        assert isinstance(target, date)
        start = target + timedelta(days=1)
        gain = f"+{float(str(row['늘어난 환산대수'])):,.2f}대"
        modules = _whole(row["모듈 수"]) or 1
        left = _position(target, axis)
        details = [str(row["호기"])]
        original = row["기존 Qual"]
        item: dict[str, Any] = {"name": str(row["호기"])}
        if row["구분"] == KIND_NEW or not isinstance(original, date):
            spare = row["구분"] != KIND_NEW
            item["dates"] = [["필요", month_day(target, today=today)]]
            details.append(
                ("남는 호기 — 현재 일정 없음 · " if spare else "신규 ")
                + f"필요 Qual {target:%Y-%m-%d}"
            )
            item["kind"] = "spare" if spare else "new"
            item["result"] = "남는 호기" if spare else "신규"
            item["marks"] = {"need": left}
        else:
            right = _position(original, axis)
            cut = _whole(row["단축일수"]) or 0
            item["dates"] = [
                ["현재", month_day(original, today=today)],
                ["단축", month_day(target, today=today)],
            ]
            details += [
                f"현재 Qual {original:%Y-%m-%d} → 목표 Qual {target:%Y-%m-%d}",
                f"−{cut}일",
            ]
            item["kind"] = "cut"
            item["result"] = f"−{cut}일"
            item["marks"] = {
                "target": left,
                "current": right,
                "width": round(max(right - left, 0), 3),
            }
        other = other_dates.get(str(row["호기"]))
        if other is not None:
            details.append(f"{other_mark_label(basis)} {other:%Y-%m-%d}")
            if axis[0] <= other < axis[1]:
                item["marks"]["other"] = _position(other, axis)
        manager = managers.get(str(row["호기"]))
        details += [
            f"기여 시작 {start:%Y-%m-%d}",
            f"늘어난 환산대수 {gain}",
            *([f"모듈 {modules}"] if modules > 1 else []),
            f"해소 기여 월 {row['해소 기여 월'] or '-'}",
            *([f"담당자 {manager}"] if manager else []),
        ]
        item["title"] = " · ".join(details)
        rows.append(item)
    return {"axis": labels, "lines": lines, "today": today_left, "rows": rows, "empty": None}


def cards(
    opened: Opened,
    level_plan: Any,
    order: Sequence[str],
    thresholds: Any,
    *,
    highlight: str | None,
    highlight_badge: str | None = None,
) -> list[dict[str, Any]]:
    """`_card_markup` 의 공정 카드들 — 강조 공정이 맨 앞(맞댄 공정이면). `highlight_badge` 는 그
    강조를 건 곳의 배지 글(`shortening_board.highlight_badge` — 카드 테두리 · 배지)이다."""
    from capa_simulation.components.required_shortening_panel import other_basis_dates
    from capa_simulation.components.shortening_board import detail_link_params, space_link_params
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.required_shortening import KIND_NEW
    from capa_simulation.services.shortening_watch import detail_numbers, unit_managers
    from capa_simulation.services.space_shortening_layer import shortening_space_floors

    plan = opened.plan
    months = list(opened.months)
    managers = unit_managers(plan.unit_master)
    others = other_basis_dates(plan)
    ranked = list(order)
    if highlight is not None:
        matched = highlight in set(plan.processes)
        ranked = [highlight, *[p for p in ranked if p != highlight]] if matched else ranked
    link_details = not opened.no_units
    assert opened.frames is not None
    floors = (
        shortening_space_floors(
            level_plan, plan.unit_master, opened.frames[1], inactive=opened.inactive_floors
        )
        if link_details
        else {}
    )
    numbers = detail_numbers(level_plan, months) if link_details else None
    basis_label = _equipment_basis(opened)
    out: list[dict[str, Any]] = []
    frame = level_plan.process_months
    for process in ranked:
        rows = frame.loc[frame["공정"].eq(process) & frame["생산계획년월"].isin(months)]
        by_month = {
            int(str(row["생산계획년월"])): {str(k): v for k, v in row.items()}
            for row in rows.to_dict("records")
        }
        units = level_plan.units.loc[level_plan.units["공정"].eq(process)]
        moved = units.loc[units["구분"].ne(KIND_NEW)]
        new = units.loc[units["구분"].eq(KIND_NEW)]
        worst = min((float(r["과부족"]) for r in by_month.values()), default=0.0)
        badge = (
            {
                "status": "shortage",
                "text": f"최대 부족 {abs(worst):,.2f}대 · 단축 {len(moved)}대 · 신규 {len(new)}대",
            }
            if worst < 0
            else {"status": "secure", "text": "목표 충족"}
        )
        name = opened.labels.label(process)
        card: dict[str, Any] = {
            "process": process,
            "name": name,
            "original": process if name != process else None,
            "cutoff": f"Cut-off {plan.cutoff_days.get(process, 0)}일",
            "badge": badge,
            "rail": rail_mark(units, short=worst < 0),
            "highlight": highlight_badge if process == highlight else None,
            "months": [month_label(m) for m in months],
            "rows": card_table(by_month, months, opened.level, thresholds),
            "units": unit_rows(
                units,
                months,
                today=plan.today,
                short=worst < 0,
                managers=managers,
                other_dates=others,
                basis=plan.basis,
            ),
            "links": None,
        }
        if link_details and months:
            card["links"] = {
                "detail": detail_link_params(
                    level_plan,
                    process,
                    level=opened.level,
                    months=months,
                    theme=None,
                    equipment=basis_label,
                    numbers=numbers,
                ),
                "space": space_link_params(process, floors=floors, level=opened.level, theme=None),
            }
        out.append(card)
    return out


def rail_mark(units: Any, *, short: bool) -> str:
    """오른쪽 차례 줄 값(D3-Q4 가 — 공정 이름 · 점 곁 값 하나).

    카드 호기 줄 갈래(`unit_rows` — 당김 · 신규 · 남는 호기)를 이 차례로 하나만 고른다.
    부족하지 않으면 「충족」, 당길 호기가 있으면 그 줄 「−N일」 의 가장 긴 값,
    당길 호기 없이 신규가 있으면 「신규 N대」, 남는 호기(현재 일정 없음)만이면 「남는 N대」
    (차례 152px 줄에서 공정 이름을 가리지 않게 「신규 N대」 와 같은 길이), 호기 줄이 하나도
    없으면(부족한 달이 모두 지남) 「부족」."""
    from capa_simulation.components.required_shortening_panel import _whole
    from capa_simulation.services.required_shortening import KIND_NEW

    if not short:
        return "충족"
    records = units.to_dict("records")
    cuts = [
        _whole(record["단축일수"]) or 0
        for record in records
        if record["구분"] != KIND_NEW and isinstance(record["기존 Qual"], date)
    ]
    if cuts:
        return f"\u2212{max(cuts)}일"
    new = sum(record["구분"] == KIND_NEW for record in records)
    if new:
        return f"신규 {new}대"
    spare = len(records)
    return f"남는 {spare}대" if spare else "부족"


HIGHLIGHT_OFF_LABEL: Final = "강조 끄기"


def highlight_badge_text(ask: Ask) -> str | None:
    """강조 공정 배지 글 — 그 강조를 건 곳(공정 Capa 상세 · 진척 보드 · Space 도면 · 공용 공정을
    고른 화면)."""
    from capa_simulation.components.shortening_board import (
        ShorteningHighlight,
        highlight_badge,
    )

    if ask.highlight is None:
        return None
    if ask.highlight_from == HIGHLIGHT_FROM_SHARED:
        if not ask.highlight_origin:
            return SHARED_BADGE_PLAIN
        return SHARED_BADGE.format(origin=ask.highlight_origin)
    return highlight_badge(ShorteningHighlight(process=ask.highlight, source=ask.highlight_from))


def shared_process_block(opened: Opened, ask: Ask) -> dict[str, Any]:
    """공용 공정을 가르는 재료 — 이 화면이 강조할 수 있는 공정(맞댄 공정 · 표시순서)과 글자. 머리
    칩 · 탭 표지와 「강조할 수 있나」 판단은 브라우저가 이 목록으로 한다(사이드바 줄은 없다)."""
    from capa_simulation.api.shared_process_row import SINGLE, process_row

    return process_row(
        opened.ordered,
        opened.labels.unique_format_func(opened.ordered) if opened.ordered else str,
        screen=TITLE,
        mode=SINGLE,
        selected=ask.highlight,
    )


def highlight_notice(opened: Opened, ask: Ask, plan: Any = None) -> dict[str, Any] | None:
    """강조 카드 위 한 줄 — 지금 `render_highlight_notice` 와 같은 글(맞대지 못한 공정 · 공용 설정
    밖)과
    「강조 끄기」. 강조가 없으면 None."""
    from capa_simulation.services.korean_particle import topic_particle

    process = ask.highlight
    plan = plan if plan is not None else opened.plan
    if process is None or plan is None:
        return None
    # 진척 비교는 견준 계획(기준선의 기준)으로 맞댄다(지금 `_card_order(plan=그 계획)`).
    matched = process in set(plan.processes)
    in_scope = process in set(opened.scope)
    label = opened.labels.label(process)
    # 화면은 글 그대로 그린다(마크다운 아님) — 사람이 적은 표시명을 escape 하지 않는다.
    name = f"「{label}」"
    text: str | None = None
    icon: str | None = None
    if not matched:
        icon = "link_off"
        particle = topic_particle(label)
        text = (
            f"강조 공정 {name}{particle} 지금 시나리오·설비 일정에서 맞댄 공정이 아니라 카드가 "
            "없습니다."
        )
    elif not in_scope:
        icon = "filter_alt_off"
        text = f"{name} — 공용 설정의 공정 선택 밖 — KPI·CSV 에 들지 않음"
    return {
        "process": process,
        "matched": matched,
        "inScope": in_scope,
        "icon": icon,
        "text": text,
        "off": HIGHLIGHT_OFF_LABEL,
    }


def _equipment_basis(opened: Opened) -> str | None:
    from capa_simulation.components.equipment_scenario_status import shortening_equipment_basis

    if opened.no_units or opened.session is None:
        return None
    return shortening_equipment_basis(opened.session).label


def board(
    opened: Opened,
    level_plan: Any,
    shown: Sequence[str],
    ask: Ask,
    *,
    progress_rows: Any = None,
    delayed: Any = None,
    plan: Any = None,
    managers: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """공정 진척 보드 · 기한 임박 · 이행 지연 — `render_progress_board` 의 값. 진척 비교를 고른
    회차(`progress_rows` · `delayed` — 그 기준선과 같은 기준의 계획 `plan`)에는 「기준선 대비」 ·
    「이행 지연」 칸과 이행 지연 표가 서고, 아니면 이행 지연은 「—」 한 줄이다."""
    from capa_simulation.components.shortening_board import (
        BOARD_TITLE,
        DEFAULT_DUE_DAYS,
        DELAYED_HELP,
        IMMINENT_KIND_HELP,
        ORDER_FALLBACK_HELP,
        _board_view,
    )
    from capa_simulation.services.shortening_watch import (
        BOARD_ORDERS,
        ORDER_DISPLAY,
        ORDER_WORSENED_FIRST,
        board_order,
        imminent_units,
        process_board,
        unit_managers,
    )

    if not shown:
        return {"shown": False, "order": [], "title": BOARD_TITLE}
    plan = plan if plan is not None else opened.plan
    compared = progress_rows is not None
    order_name = ask.order if ask.order in BOARD_ORDERS else ORDER_DISPLAY
    due = ask.due_days or DEFAULT_DUE_DAYS
    frame = process_board(
        level_plan,
        list(shown),
        today=plan.today,
        months=list(opened.months),
        progress_rows=progress_rows,
        delayed=delayed,
    )
    order = board_order(frame, order_name, compared=compared)
    ranked = frame.set_index("공정").loc[order].reset_index()
    view = _board_view(ranked, opened.labels, compared=compared)
    managers = managers if managers is not None else unit_managers(plan.unit_master)
    imminent = imminent_units(
        level_plan, opened.scope, today=plan.today, days=due, managers=managers
    )
    imminent_view = imminent.copy()
    if not imminent.empty:
        imminent_view["공정"] = [opened.labels.label(p) for p in imminent["공정"]]
        imminent_view["목표 Qual"] = [f"{day:%Y-%m-%d}" for day in imminent["목표 Qual"]]
    return {
        "shown": True,
        "title": BOARD_TITLE,
        "order": [str(p) for p in order],
        "orderName": order_name,
        "orders": list(BOARD_ORDERS),
        "orderFallback": (
            {"text": "지금 표시순서", "help": ORDER_FALLBACK_HELP}
            if order_name == ORDER_WORSENED_FIRST and not compared
            else None
        ),
        # 줄 → 원본 공정(보드 줄을 누르면 그 공정을 강조 — 지금 `_pick_board_row`). 표 칸은 표시명.
        "rowProcesses": [[opened.labels.label(p), str(p)] for p in order],
        "dueDays": due,
        "dueMax": DUE_DAYS_MAX,
        "table": table_payload(view, number_formats={"월 최대 부족": "{:.2f}"}),
        "imminent": {
            "title": f"기한 임박 {len(imminent)}대 — 목표 Qual 이 오늘부터 {due}일 안",
            "empty": (
                "오늘부터 그 날수 안에 목표 Qual 이 드는 호기가 없습니다."
                if imminent.empty
                else None
            ),
            "table": (
                None
                if imminent.empty
                else table_payload(
                    imminent_view, placeholder=_EMPTY, helps={"구분": IMMINENT_KIND_HELP}
                )
            ),
            "kindHelp": IMMINENT_KIND_HELP,
        },
        "delayed": delayed_view(opened, delayed)
        if compared
        else {"text": f"이행 지연 {_EMPTY}", "help": DELAYED_HELP},
    }


def delayed_view(opened: Opened, delayed: Any) -> dict[str, Any]:
    """이행 지연 상자(진척 비교) — 지금 `_render_delayed` 의 제목 · 빈 줄 · 표 꼴(날짜 글 · 빈 칸
    「—」)."""
    import pandas as pd

    frame = delayed if delayed is not None else pd.DataFrame()
    out: dict[str, Any] = {
        "title": f"이행 지연 {len(frame)}대 — 기준선 목표 Qual 이 지났는데 Qual 미완료",
        "empty": None,
        "table": None,
    }
    if frame.empty:
        out["empty"] = "기준선 목표 Qual 이 지난 당긴 호기는 모두 Qual 을 마쳤습니다."
        return out

    def day(value: object) -> str:
        return f"{value:%Y-%m-%d}" if isinstance(value, date) else _EMPTY

    view = frame.copy()
    view["공정"] = [opened.labels.label(process) for process in frame["공정"]]
    for column in ("기준선 목표 Qual", "Qual일정", "Qual실적"):
        view[column] = [day(value) for value in frame[column]]
    for column in view.columns:
        view[column] = pd.Series(
            [_EMPTY if pd.isna(value) else value for value in view[column]],
            index=view.index,
            dtype="object",
        )
    out["table"] = table_payload(view)
    return out


def _plain(value: Any) -> Any:
    """JSON 칸 값 — numpy 수는 파이썬 수로, 빈 값은 None."""
    import numpy as np
    import pandas as pd

    if value is None or value is pd.NA:
        return None
    if isinstance(value, float) and value != value:
        return None
    if isinstance(value, np.generic):
        value = value.item()
        if isinstance(value, float) and value != value:
            return None
    if isinstance(value, (date,)):
        return value.isoformat()
    return value


def table_payload(
    frame: pd.DataFrame,
    *,
    number_formats: Mapping[str, str] | None = None,
    placeholder: str = "",
    helps: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """표 덩이 `{columns, rows}` — 칸마다 {value, text}(보일 글은 서버가 — 결정 4). `helps` 는 열
    머리 풍선(열 이름 → 글 — 지금 표 칸 설정의 help). 표 도구 막대 CSV 는 이 프레임(지금 보드 ·
    기한 임박 · 이행 지연이 `st.dataframe` 에 넘기는 것)으로 짓는다."""
    import pandas as pd

    from capa_simulation.api.table_csv import offer

    formats = number_formats or {}
    tips = helps or {}
    numeric = {
        str(name): bool(pd.api.types.is_numeric_dtype(frame[name])) for name in frame.columns
    }
    columns = [
        {
            "name": str(name),
            "label": str(name),
            "kind": "number" if numeric[str(name)] else "text",
            "align": "right" if numeric[str(name)] else "left",
            **({"help": tips[str(name)]} if tips.get(str(name)) else {}),
        }
        for name in frame.columns
    ]
    rows: list[list[dict[str, Any]]] = []
    for record in frame.itertuples(index=False, name=None):
        cells = []
        for name, raw in zip(frame.columns, record, strict=True):
            value = _plain(raw)
            if value is None:
                text = placeholder
            elif str(name) in formats and isinstance(value, (int, float)):
                text = formats[str(name)].format(value)
            else:
                text = str(value)
            cells.append({"value": value, "text": text})
        rows.append(cells)
    return offer({"columns": columns, "rows": rows, "height": _auto_height(len(rows))}, frame)


# 읽기 표 높이 — 지금 보드 · 기한 임박 · 이행 지연 st.dataframe 은 높이를 주지 않은 기본
# (`height="auto"` — 열 줄까지는 내용 높이, 넘으면 350px 표 안 스크롤 · 두 앱 장면
# w12-screens-misc board 의 지금 앱 잰 값 — 가용설비 `AUTO_TABLE_HEIGHT_PX` 와 같은 값).
AUTO_TABLE_ROWS: Final = 10
AUTO_TABLE_HEIGHT_PX: Final = 350


def _auto_height(rows: int) -> int | str:
    return AUTO_TABLE_HEIGHT_PX if rows > AUTO_TABLE_ROWS else "content"


# --------------------------------------------------------------------------- 내려받기
def scenario_unsaved(opened: Opened) -> bool:
    """계산 대상이 적용한 편집이 있는 탭 편집본(`draft:<번호>`)인가 — 지금
    `has_unsaved_scenario_changes`(저장하지 않은 기준 정보 · 생산 계획 고침). 내려받기 이름 꼬리
    `_unsaved` · 「진척 보고」 조건 표지 · 기준선 · 넣기 거절이 함께 읽는다."""
    from capa_simulation.scenario_state import is_pristine_content_token

    source = opened.source
    return source is not None and not is_pristine_content_token(source.content_token)


def edited_name(opened: Opened, name: str) -> str:
    """`edit_file_tail.edited_file_name` 과 같다 — 고침 꼬리는 세션 대신 계산 대상(편집본이면)."""
    from capa_simulation.components.edit_file_tail import with_unsaved_tail

    return with_unsaved_tail(name) if scenario_unsaved(opened) else name


def file_names(opened: Opened) -> dict[str, str]:
    """내려받기 이름 — 지금 화면과 같은 꼴(저장하지 않은 기준 정보 · 생산 계획 고침이 있으면 꼬리
    `_unsaved` — 지금 `edited_file_name`)."""
    from capa_simulation.components.shortening_report_workbook import report_file_name
    from capa_simulation.services.required_shortening import level_percent
    from capa_simulation.services.shortening_progress_log import ProgressWeek

    months = opened.months
    span = f"{months[0]}_{months[-1]}" if months else "empty"
    percent = level_percent(opened.level)
    names = {
        UNITS_CSV: f"required_shortening_units_{percent}pct_{span}.csv",
        ALL_LEVELS_CSV: f"required_shortening_units_all_levels_{span}.csv",
        MONTHS_CSV: f"required_shortening_process_months_{percent}pct_{span}.csv",
    }
    if opened.plan is not None and _log_readable(opened):
        names[REPORT_XLSX] = report_file_name(ProgressWeek.of(opened.plan.today))
    return {key: edited_name(opened, name) for key, name in names.items()}


def _log_readable(opened: Opened) -> bool:
    """누적 진척 기록을 읽을 수 있는가 — 못 읽으면 「진척 보고」 는 메뉴에 없다(지금
    `_report_file` 이 None — 띠 자리 마크 · RS-01 이 알린다)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import load_shortening_progress_log

    try:
        load_shortening_progress_log(opened.equipment_db)
    except BOOTSTRAP_ERRORS:
        return False
    return True


FILE_LABELS: Final[Mapping[str, str]] = {
    UNITS_CSV: "호기별 단축 일정 CSV",
    ALL_LEVELS_CSV: "호기별 단축 일정 CSV · 목표 전체",
    MONTHS_CSV: "공정·월 CSV",
    REPORT_XLSX: "진척 보고",
}


def file_bytes(opened: Opened, key: str, ask: Ask | None = None) -> tuple[str, bytes] | None:
    """내려받기 한 벌 — 지금 화면 단추와 같은 함수로(CSV 셋 · 진척 비교 CSV · 진척 보고). 진척
    비교를
    고른 질의(`ask.compare`)면 지금 `_render_progress` 처럼 기준선의 기준으로 견준 계획의 CSV 셋에
    「진척 비교 CSV」 를 더하고 「진척 보고」 에 진척 비교 · 이행 지연 시트를 싣는다. 못 지으면
    None."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services import simulation_cache

    if opened.keyed is None or not opened.plan.processes:
        return None
    names = file_names(opened)
    built = _progress_built(opened, ask)
    keyed = opened.keyed if built is None else built.keyed
    if key == PROGRESS_CSV:
        if built is None:
            return None
        from capa_simulation.api.shortening_progress_view import progress_csv

        return progress_csv(built, opened)
    if key in (UNITS_CSV, ALL_LEVELS_CSV, MONTHS_CSV):
        units, all_levels, process_months = simulation_cache.shortening_csvs(
            keyed,
            float(opened.level),
            tuple(opened.scope),
            tuple(int(month) for month in opened.months),
        )
        data = {UNITS_CSV: units, ALL_LEVELS_CSV: all_levels, MONTHS_CSV: process_months}[key]
        return names[key], data
    if key == REPORT_XLSX:
        from capa_simulation.components.shortening_report_workbook import (
            ReportRequest,
            shortening_report_workbook,
        )
        from capa_simulation.persistence.equipment_cache import (
            load_shortening_progress_log,
            load_shortening_progress_snapshots,
        )

        try:
            log = load_shortening_progress_log(opened.equipment_db)
        except BOOTSTRAP_ERRORS:
            return None
        unread = False
        try:
            snapshots = load_shortening_progress_snapshots(opened.equipment_db)
        except BOOTSTRAP_ERRORS:
            snapshots, unread = {}, True
        request = ReportRequest(
            today=opened.plan.today,
            log=log,
            snapshots=snapshots,
            label=opened.labels.label,
            progress=None if built is None else built.part,
            snapshots_unread=unread,
        )
        return names[key], shortening_report_workbook(request)
    return None


def _progress_built(opened: Opened, ask: Ask | None) -> Any:
    """질의가 고른 기준선과 견준 진척 비교 한 벌(내려받기 재료) — 비교 안 함 · 못 견줌이면 None."""
    from capa_simulation.api import shortening_progress_view as progress
    from capa_simulation.components.equipment_scenario_status import shortening_equipment_basis

    if ask is None or ask.compare is None:
        return None
    chosen = progress.compared_plan(opened, baselines(opened, ask)["compare"])
    if chosen is None or chosen.keyed is None:
        return None
    basis = None if opened.no_units else shortening_equipment_basis(opened.session)
    return progress.build(
        opened,
        ask,
        chosen,
        equipment_label=None if basis is None else basis.label,
        highlight_badge=None,
    )


# --------------------------------------------------------------------------- 누적 진척
CUMULATIVE_UNREAD_BRIEF: Final = "누적 진척 기록을 읽지 못했습니다(설비 DB)"


def put_cumulative(
    out: dict[str, Any],
    notes: list[dict[str, Any]],
    opened: Opened,
    *,
    total: dict[str, Any] | None,
) -> None:
    """머리 띠 덩이를 싣는다. 기록을 못 읽은 회차는 띠 자리 마크의 `RS-01` 사건을 알림 맨 앞에 둔다
    (지금 `_strip_body` 의 render_data_error — 띠가 본문 맨 위라 다른 알림보다 앞)."""
    block = cumulative(opened, total=total)
    out[f"{VIEW}/cumulative"] = block
    if block.get("error"):
        notes.insert(0, stop_note(opened, str(block["error"]), CUMULATIVE_UNREAD_BRIEF, None))


def cumulative(opened: Opened, *, total: dict[str, Any] | None) -> dict[str, Any]:
    """머리 띠 · 「누적 진척 설정」 팝업의 값 — 기록 기준(화면 조건과 상관없음)."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.shortening_cumulative import CUMULATIVE_HELP, CUMULATIVE_TITLE
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_shortening_progress_log
    from capa_simulation.services.shortening_progress_log import (
        PROGRESS_DAYS_MAX,
        ProgressWeek,
        goal_week_options,
        record_week_options,
        summarize_log,
    )

    base = {
        "title": CUMULATIVE_TITLE,
        "help": CUMULATIVE_HELP,
        "canLog": request_context.screen_allowed("shortening.progress_log"),
        "canGoal": request_context.screen_allowed("shortening.progress_goal"),
        "daysMax": PROGRESS_DAYS_MAX,
    }
    try:
        log = load_shortening_progress_log(opened.equipment_db)
    except BOOTSTRAP_ERRORS as exc:
        return {
            **base,
            "error": "누적 진척 기록을 읽지 못했습니다. " + bootstrap_error_message(exc),
            "mark": MARK_LABEL,
            "next": MARK_NEXT,
        }
    today = opened.today
    headline = summarize_log(log, today)
    this_week = ProgressWeek.of(today)
    changes = log.changes()
    records = [
        {
            "week": entry.week.label,
            "days": entry.days,
            "daysText": f"{entry.days:,}일",
            "change": None if change is None else _signed_days(change),
            "savedBy": entry.recorded_by or None,
        }
        for entry, change in zip(log.entries, changes, strict=True)
    ][::-1]
    recorded = {entry.week.label: entry.days for entry in log.entries}
    goal = log.goal.goal
    return {
        **base,
        "error": None,
        "strip": strip(log, headline),
        "records": records,
        "thisWeek": this_week.label,
        "weeks": [
            {"week": week.label, "days": recorded.get(week.label)}
            for week in record_week_options(today, log.entries)
        ],
        "goal": None if goal is None else {"days": goal.days, "week": goal.week.label},
        "goalText": "미지정" if goal is None else f"{goal.days:,}일 · {goal.week.label}",
        "goalVersion": log.goal.version,
        "goalWeeks": [week.label for week in goal_week_options(today, goal)],
        "fill": fill(total, this_week),
    }


def _signed_days(change: int) -> str:
    if change > 0:
        return f"+{change:,}일"
    if change < 0:
        return f"−{-change:,}일"
    return "0일"


def strip(log: Any, headline: Any) -> dict[str, Any]:
    """`strip_markup` 의 값 — 작은 꺾은선 점(0~1) · 지금 일수 · 지난 기록 대비 · 목표 길."""
    entries = log.entries
    spark = None
    goal = log.goal.goal
    if len(entries) >= 2:
        values = [entry.days for entry in entries] + ([goal.days] if goal is not None else [])
        high = max(max(values), 1)
        first = entries[0].week
        span = max(first.weeks_until(entries[-1].week), 1)
        spark = {
            "points": [
                [round(first.weeks_until(e.week) / span, 4), round(1 - e.days / high, 4)]
                for e in entries
            ],
            "goal": None if goal is None else round(1 - goal.days / high, 4),
            "alt": f"주차별 기록 {len(entries)}개",
        }
    latest = headline.latest
    change = headline.change
    if change is None:
        change_view = None
    else:
        tone = "down" if change < 0 else "up" if change > 0 else "same"
        glyph = "▼ " if change < 0 else "▲ " if change > 0 else ""
        change_view = {"text": f"지난 기록 대비 {glyph}{_signed_days(change)}", "tone": tone}
    goal_view: dict[str, Any] | None = None
    target = headline.goal
    if target is not None:
        target_text = f"최종 목표 {target.days:,}일({target.week.label})"
        first_entry = headline.first
        if first_entry is None or headline.remaining is None:
            goal_view = {"target": target_text, "route": None}
        else:
            start = f"첫 기록 {first_entry.days:,}일({first_entry.week.label}) →"
            share = 0.0 if headline.progress is None else headline.progress * 100
            if headline.reached:
                left = {"text": "목표 도달", "note": None, "tone": "reached"}
            else:
                left = {
                    "text": f"남은 {headline.remaining:,}일",
                    "note": "목표 주차 지남" if headline.overdue else None,
                    "tone": "overdue" if headline.overdue else "plain",
                }
            goal_view = {
                "target": target_text,
                "route": {"from": start, "share": round(share, 1), "left": left},
            }
    return {
        "label": "누적 진척",
        "spark": spark,
        "latest": None
        if latest is None
        else {"days": f"{latest.days:,}일", "week": latest.week.label},
        "change": change_view,
        "goal": goal_view,
        "weeksDisabled": not entries,
        "weeksHelp": None if entries else "기록이 없습니다 — 「누적 진척 설정」 에서 적습니다.",
        "weeksSlot": weekly_slot(),
    }


# 「주차별」 그림 자리의 빈 글 — 지금 앱 「누적 진척 설정」 기록 표의 빈 글(`_render_records`)
# 그대로.
WEEKLY_EMPTY: Final = "기록이 없습니다."


def weekly_slot() -> dict[str, Any]:
    """「주차별」 그림 자리(views-25) — 화면 값 묶음(띠)과 그림 창구 답 모두에 먼저 싣는 높이 ·
    빈 글 · 마크 글. 높이는 `weekly_figure` 가 쓰는 그림 높이 그대로(지금 앱 상수 — 읽기만)."""
    from capa_simulation.api import figures
    from capa_simulation.components.shortening_cumulative import _CHART_HEIGHT_PX

    return figures.figure_slot(_CHART_HEIGHT_PX, code=STOP_CODE, empty=WEEKLY_EMPTY)


def screen_total(opened: Opened, level_plan: Any, *, refusal: str | None) -> dict[str, Any]:
    """「이번 주 값 넣기」 의 지금 화면 합계(`remember_screen_total` 의 값) — 고른 기준 · 목표 ·
    범위 공정. 넣기 지문(`token`)을 싣는다."""
    from capa_simulation.services.required_shortening import level_percent
    from capa_simulation.services.shortening_progress_log import screen_shortening_days

    scope = opened.scope
    return {
        "days": screen_shortening_days(level_plan.units, scope),
        "levelPercent": level_percent(opened.level),
        "processCount": len(scope),
        "selected": bool(opened.selected),
        "basis": opened.plan.basis,
        "refusal": refusal,
        "token": screen_token(
            opened.keyed, level=opened.level, scope=scope, selected=bool(opened.selected)
        ),
    }


def fill(total: dict[str, Any] | None, this_week: Any) -> dict[str, Any]:
    """`_fill_help` · `_fill_locked` 의 값."""
    from capa_simulation.services.korean_particle import (
        with_object_particle,
        with_subject_particle,
    )
    from capa_simulation.services.shortening_progress_log import PROGRESS_DAYS_MAX

    if total is None:
        return {
            "locked": True,
            "help": "지금 화면의 단축 필요일수 합계가 없습니다 — 계획이 서면 넣습니다.",
            "days": None,
            "token": None,
        }
    days = int(total["days"])
    if total["refusal"] is not None:
        return {
            "locked": True,
            "help": "기준선과 같은 까닭으로 지금 화면 값은 넣지 않습니다 — " + total["refusal"],
            "days": days,
            "token": None,
        }
    if not 0 <= days <= PROGRESS_DAYS_MAX:
        return {
            "locked": True,
            "help": (
                f"지금 화면 합계 {with_subject_particle(f'{days:,}일')} 적을 수 있는 위끝 "
                f"{with_object_particle(f'{PROGRESS_DAYS_MAX:,}일')} 넘어 넣지 않습니다 — "
                "손으로 적습니다."
            ),
            "days": days,
            "token": None,
        }
    scope = "고른 공정" if total["selected"] else "맞댄 공정"
    return {
        "locked": False,
        "help": (
            f"{this_week.label} 칸을 지금 화면 합계 {days:,}일({total['basis']} 기준 · "
            f"목표 {total['levelPercent']}% · {scope} {total['processCount']}개)로 채웁니다. "
            "고쳐 적을 수 있습니다."
        ),
        "days": days,
        "token": total["token"],
    }


# --------------------------------------------------------------------------- 기준선
def baseline_refusal(opened: Opened) -> str | None:
    """기준선 · 넣기를 막을 까닭 — 화면 `_baseline_refusal` · 패널 `_save_context` 와 같은 차례(샘플
    fleet → 공식 발행 쌍 아님 → UPEH 가정 켜짐 → 저장하지 않은 시나리오 편집). 계산 화면이 탭
    편집본(`draft:<번호>`)으로 돌므로 그 편집이 있으면 지금처럼 거절한다 — 기준선은 모두가 보는 고칠
    수 없는 기록인데 그 편집은 이 탭에만 있다. UPEH 가정은 걸 구간이 있을 때만 든다(지금
    `_save_context` 의 `assumption.active`)."""
    from capa_simulation.api.admin_area import caption_text
    from capa_simulation.components.equipment_scenario_status import baseline_equipment_refusal

    if opened.no_units:
        return (
            "샘플 데이터를 보는 중이라 기준선을 저장하지 않습니다 — 공용 기록은 저장된 호기 "
            "마스터에서만 만듭니다."
        )
    refusal = baseline_equipment_refusal(opened.session)
    if refusal is not None:
        # 지금 까닭은 마크다운 자리 몫이라 시나리오 이름을 막아 둔다 — 새 화면은 단추 풍선 · 넣기
        # 풍선 · 저장 거절 글을 평글로 그린다.
        refusal = caption_text(refusal)
    if refusal is None and opened.assumption is not None and opened.assumption.active:
        refusal = (
            f"UPEH 가정 {opened.assumption.percent}% 가 켜져 있어 기준선을 저장하지 않습니다 — "
            "조건 카드의 "
            "「UPEH 가정」을 100% 로 되돌린 뒤 저장하세요. 기준선·진척 비교는 늘 공식 계획입니다."
        )
    if refusal is None and scenario_unsaved(opened):
        refusal = UNSAVED_SCENARIO_REFUSAL
    return refusal


def provenance(opened: Opened, saved_by: str | None = None) -> Any:
    """기준선 · 넣기 스냅숏 머리의 출처 — 패널 `_save_context` 와 같은 칸(시나리오 이름표는
    리비전)."""
    from capa_simulation.components.equipment_scenario_status import shortening_equipment_basis
    from capa_simulation.services.shortening_baseline import BaselineProvenance

    source = opened.source
    assert source is not None
    basis = None if opened.no_units else shortening_equipment_basis(opened.session)
    equipment_id, equipment_no = opened.revision
    return BaselineProvenance(
        saved_by=saved_by,
        equipment_revision_id=equipment_id,
        equipment_revision_no=equipment_no,
        reference_version=source.reference_version,
        scenario_id=source.scenario_id,
        scenario_name=source.scenario_name,
        scenario_revision_id=source.revision_id,
        scenario_revision_no=source.revision_no,
        scenario_content_token=source.content_token,
        equipment_schedule_revision_ref=None if basis is None else basis.schedule_revision_id,
        equipment_schedule_revision_no=None if basis is None else basis.schedule_revision_no,
        equipment_scenario_name=None if basis is None else basis.scenario_name,
        equipment_release_no=None if basis is None else basis.release_no,
    )


def baselines(opened: Opened, ask: Ask) -> dict[str, Any]:
    """「진척 비교」 선택지 · 고른 기준선 · 「기준선 저장」 팝오버 값."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.shortening_progress_panel import (
        BASELINE_SAVE_HELP,
        NO_COMPARISON,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines
    from capa_simulation.services.shortening_baseline import (
        BASELINE_NAME_MAX_LENGTH,
        BASELINE_SAVED_BY_MAX_LENGTH,
        baseline_label,
        default_baseline_name,
    )

    try:
        listed = load_shortening_baselines(opened.equipment_db)
        read = True
    except BOOTSTRAP_ERRORS:
        listed, read = (), False
    ids = [summary.baseline_id for summary in listed]
    compare = ask.compare if ask.compare in ids else NO_COMPARISON
    chosen = next((s for s in listed if s.baseline_id == compare), None)
    gone = None
    if read and ask.compare not in (None, NO_COMPARISON) and compare == NO_COMPARISON:
        gone = gone_baseline_note(ask.compare_name or str(ask.compare))
    return {
        "gone": gone,
        "read": read,
        "options": [
            {"id": NO_COMPARISON, "label": "비교 안 함"},
            *({"id": s.baseline_id, "label": baseline_label(s), "name": s.name} for s in listed),
        ],
        "compare": compare,
        "compareHelp": (
            "저장해 둔 기준선(과거 시점의 계획 결과)을 고르면 지금 결과와 호기마다 두 줄로 "
            "견줍니다."
        ),
        "selected": None if chosen is None else {"id": chosen.baseline_id, "name": chosen.name},
        "canSave": request_context.screen_allowed("shortening.baseline"),
        "defaultName": default_baseline_name(opened.today),
        "nameMax": BASELINE_NAME_MAX_LENGTH,
        "savedByMax": BASELINE_SAVED_BY_MAX_LENGTH,
        "saveHelp": BASELINE_SAVE_HELP,
        "nameHelp": "목록에서 이 이름으로 고릅니다. 비우거나 이미 있는 이름이면 저장하지 않습니다.",
    }


def gone_baseline_note(name: str) -> dict[str, Any]:
    """`RS-06` — 보던 기준선이 목록에서 사라져(다른 사용자나 다른 탭에서 지움) 진척 비교를 껐다(지금
    `_report_gone_baseline` 과 같은 글). 화면이 비교 칸을 「비교 안 함」 으로 돌리고 알림창에
    보낸다. 이름은 화면이 보던 선택지 이름(질의 `compare_name`)이다 — 지운 기준선은 서버가 더
    읽을 수 없다."""
    from capa_simulation import alerts
    from capa_simulation.components.shortening_progress_panel import (
        BASELINE_GONE_ALERT,
        gone_baseline_text,
    )
    from capa_simulation.services.korean_particle import subject_particle

    label = f"「{name}」"
    full = (
        f"「진척 비교」 에서 보던 기준선 {label}{subject_particle(label)} 목록에서 사라져(다른 "
        "사용자나 다른 탭에서 지움) 진척 비교를 「비교 안 함」 으로 돌렸습니다. 다른 기준선을 "
        "고르면 다시 견줍니다."
    )
    return {
        "id": alerts.new_id(),
        "code": BASELINE_GONE_ALERT,
        "kind": "event",
        "level": alerts.spec(BASELINE_GONE_ALERT).level,
        "short": gone_baseline_text(name),
        "full": full,
        "page": TITLE,
        "href": VIEW,
    }


# --------------------------------------------------------------------------- 조건 카드
def card_values(opened: Opened, ask: Ask) -> dict[str, Any]:
    """조건 카드의 칸 — 현재 일정 기준 · 진척 비교(따로) · 공용 설정(시작 · 끝 월 · 공정)."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.literal_markdown import literal_names
    from capa_simulation.components.required_shortening_panel import (
        PROCESS_CLEAR_LABEL,
        PROCESS_FIELD_EMPTY,
        PROCESS_FIELD_NAME,
    )
    from capa_simulation.components.shortening_basis_switch import BASIS_SWITCH_HELP
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.static_qual_schedule import BASES

    labels = opened.labels
    shown = labels.unique_format_func(list(opened.ordered)) if opened.ordered else str
    months = opened.months
    absent = list(opened.absent)
    return {
        "basis": opened.basis,
        "bases": list(BASES),
        "basisHelp": BASIS_SWITCH_HELP,
        "sharedHelp": SHARED_DEFAULT_HELP,
        "canShare": request_context.screen_allowed("shortening.filter_default"),
        "shareLabel": SHARED_DEFAULT_SAVE,
        "monthsLabel": MONTHS_LABEL,
        "monthOptions": [{"value": m, "label": month_label(m)} for m in opened.month_options],
        "start": months[0] if months else None,
        "end": months[-1] if months else None,
        "swapped": ask.start is not None
        and ask.end is not None
        and ask.start in opened.month_options
        and ask.end in opened.month_options
        and ask.start > ask.end,
        "processName": PROCESS_FIELD_NAME,
        "processEmpty": PROCESS_FIELD_EMPTY,
        "processClear": PROCESS_CLEAR_LABEL,
        "processes": [{"value": p, "label": shown(p)} for p in opened.ordered],
        "selected": list(opened.selected),
        "upeh": upeh_field(opened),
        "absent": None
        if not absent
        else {
            "text": f"고를 수 없는 공용 설정 공정 {len(absent)}개",
            "help": (
                "공용 설정의 공정 가운데 지금 맞댄 공정에 없어 고를 수 없는 것: "
                + literal_names(labels.label(process) for process in absent)
                + " — 공용 설정에는 남습니다."
            ),
        },
    }


UPEH_NONE_LINE: Final = "조회기간에 이번 달 이후의 달이 없어 UPEH 가정을 걸 구간이 없습니다."
UPEH_SWAPPED_LINE: Final = "UPEH 적용 시작이 끝보다 늦어 바꿔 읽었습니다."
UPEH_RESET_LABEL: Final = "100% 로"
# 적용 구간 값 칸(시작 · 끝 달 한 벌 — 새 화면만). 공정 Capa 상세 카드와 같은 글이다.
UPEH_MONTHS: Final[Mapping[str, str]] = {
    "monthsLabel": "UPEH 적용 기간",
    "lockedHelp": ("UPEH 가정이 100%(꺼짐)라 걸 구간을 고르지 않습니다 — % 를 바꾸면 고릅니다."),
}


def upeh_field(opened: Opened) -> dict[str, Any]:
    """「이 세션만」 묶음 — % 칸 · 적용 구간 · 「이 화면 미반영」 표지 · 「100% 로」(지금
    `render_upeh_assumption_controls(applied_here=False)` 와 같은 글 · 같은 갈래). 값은 공정 Capa
    상세와 나눠 쓰는 브라우저 값이고 이 화면 숫자에는 걸지 않는다."""
    from capa_simulation.components.upeh_assumption_controls import (
        GROUP_CAPTION,
        GROUP_HELP,
        NOT_APPLIED_HELP,
        NOT_APPLIED_MARK,
        PERCENT_HELP,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.upeh_assumption import PERCENT_DEFAULT

    raw = opened.upeh_raw
    swapped = raw is not None and raw[0] > raw[1]
    on = opened.upeh != PERCENT_DEFAULT
    return {
        "group": {"text": GROUP_CAPTION, "help": GROUP_HELP},
        "label": "UPEH 가정 (%)",
        "help": f"{PERCENT_HELP} {NOT_APPLIED_HELP}",
        "percent": opened.upeh,
        "options": [[month, month_label(month)] for month in opened.upeh_options],
        "start": None if raw is None else raw[0],
        "end": None if raw is None else raw[1],
        **UPEH_MONTHS,
        "none": None if opened.upeh_options else UPEH_NONE_LINE,
        "swapped": UPEH_SWAPPED_LINE if swapped else None,
        "notApplied": (
            {"text": NOT_APPLIED_MARK, "help": NOT_APPLIED_HELP}
            if on and opened.upeh_options
            else None
        ),
        "reset": (
            {
                "label": UPEH_RESET_LABEL,
                "help": "UPEH 가정을 끕니다(기준정보 그대로). 적용 구간은 그대로 둡니다.",
            }
            if on and opened.upeh_options
            else None
        ),
    }


def card_items(opened: Opened) -> dict[str, Any]:
    """지문용 조건 카드 글 — 지금 카드 안의 보이는 글(캡션 · 단추 이름표) 차례."""
    items = [CARD_LABEL]
    if opened.no_units:
        from capa_simulation.components.sample_data import NO_UNITS_MARK

        items.append(NO_UNITS_MARK)
    elif opened.plan is None:
        from capa_simulation.sidebar_status import NO_PROCESS_MARK

        items.append(NO_PROCESS_MARK)
    else:
        from capa_simulation.auth import request_context

        items.append("공용 설정")
        if opened.absent:
            items.append(f"고를 수 없는 공용 설정 공정 {len(opened.absent)}개")
        # 「공용 설정」 묶음 끝 저장 단추 — 관리자부터만 선다(shared-default (가)). 화면 차례
        # 그대로 공정 판 · 고를 수 없는 공정 줄 뒤, UPEH 가정 묶음 앞.
        if request_context.screen_allowed("shortening.filter_default"):
            items.append(SHARED_DEFAULT_SAVE)
        items.append("**이 세션만** · UPEH 가정")
        field = upeh_field(opened)
        for line in (field["none"], field["swapped"]):
            if line:
                items.append(line)
        if field["notApplied"] is not None:
            items.append(field["notApplied"]["text"])
        if field["reset"] is not None:
            items.append(field["reset"]["label"])
    return {"items": items, "icon": CARD_ICON}


def conditions(opened: Opened) -> dict[str, Any]:
    """조회 조건 패널 줄 — 시나리오 · 조회기간(「선택 · …」 — 이 화면은 유효 기간을 세우지 않는다) ·
    설비 시나리오 · 목표 확보율."""
    from capa_simulation.alerts import plain_text
    from capa_simulation.api.shell_status import _badge, _icon_text
    from capa_simulation.api.shell_status import conditions as shell_conditions
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_FIELD_ICON,
        EQUIPMENT_SCENARIO_FIELD_LABEL,
        equipment_field_label,
        equipment_status_badge,
    )
    from capa_simulation.components.target_level_field import LEVEL_ICON, LEVEL_LABEL, level_text

    base = shell_conditions(opened.source, opened.selected_period)
    rows = list(base["rows"])
    if opened.session is not None and opened.equipment_error is None:
        rows.append(
            {
                "slug": "equipment_scenario",
                "name": EQUIPMENT_SCENARIO_FIELD_LABEL,
                "status": _badge(equipment_status_badge(opened.session, unsaved=False)),
                # 지금 값 칸은 마크다운이라 이름을 막아 둔다 — 새 화면은 평문으로 그린다.
                "value": plain_text(equipment_field_label(opened.session)),
                "icon": _icon_text(EQUIPMENT_SCENARIO_FIELD_ICON + " ").get("icon"),
                "pending": False,
            }
        )
    rows.append(
        {
            "slug": "equipment_shortening_level",
            "name": LEVEL_LABEL,
            "status": None,
            "value": level_text(opened.level),
            "icon": _icon_text(LEVEL_ICON + " ").get("icon"),
            "pending": False,
        }
    )
    items: list[str] = []
    for row in rows:
        items.append(row["name"])
        if row["status"]:
            items.append(row["status"]["text"])
        items.append(row["value"])
    return {"items": items, "rows": rows, "selected": list(opened.selected_period)}


def level_field(opened: Opened) -> dict[str, Any]:
    """목표 확보율 팝업 — 다섯 값 라디오(지금 목표가 다섯 가운데 하나면 켬)와 직접 입력 칸."""
    from capa_simulation.components.target_level_field import (
        ENTRY_UNIT_LABEL,
        LEVEL_LABEL,
        level_text,
    )
    from capa_simulation.services.required_shortening import TARGET_LEVELS, target_preset

    preset = target_preset(opened.level)
    return {
        "label": LEVEL_LABEL,
        "value": opened.level,
        "text": level_text(opened.level),
        "options": [{"value": level, "text": level_text(level)} for level in TARGET_LEVELS],
        "preset": preset,
        "entryLabel": ENTRY_UNIT_LABEL,
        "entry": round(opened.level * 100),
    }


# --------------------------------------------------------------------------- 덩이
def blocks(opened: Opened, ask: Ask) -> dict[str, Any]:
    """화면 값 묶음 — 지문 등록표 덩이 + 그릴 값."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.required_shortening_panel import (
        _empty_plan_line,
        _short_processes,
        basis_text,
    )
    from capa_simulation.components.sample_data import NO_UNITS_MARK
    from capa_simulation.components.shortening_source import ShorteningStop

    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    notes: list[dict[str, Any]] = []
    if opened.session is not None:
        notes.extend(session_notes(opened.session))
    out[f"{VIEW}/conditions"] = conditions(opened)
    out[f"{VIEW}/level"] = level_field(opened)
    out[f"{VIEW}/card.conditions"] = card_items(opened)
    total: dict[str, Any] | None = None
    if opened.equipment_error is not None:
        out[f"{VIEW}/stop"] = {
            "kind": "error",
            "mark": MARK_LABEL,
            "next": MARK_NEXT,
            "line": None,
            "basis": None,
        }
        notes.append(
            stop_note(
                opened,
                opened.equipment_error,
                "필요 단축 일정을 준비하지 못했습니다(설비 DB)",
                None,
            )
        )
        out[f"{VIEW}/alerts"] = {"items": notes}
        return out
    out[f"{VIEW}/cumulative"] = None  # 아래에서 채운다(화면 합계를 알아야 한다)
    if opened.no_units:
        out[f"{VIEW}/card.values"] = {"mark": {"text": NO_UNITS_MARK, "help": NO_UNITS_HELP}}
        out[f"{VIEW}/empty"] = {"line": NO_UNITS_LINE, "help": None, "basis": None}
        put_cumulative(out, notes, opened, total=None)
        out[f"{VIEW}/alerts"] = {"items": notes}
        return out
    notes.extend(plan_notes(opened))
    basis_line = basis_text(opened.today, opened.basis)
    if opened.plan is None:
        from capa_simulation.components.shortening_basis_switch import BASIS_SWITCH_HELP
        from capa_simulation.services.static_qual_schedule import BASES

        stop: ShorteningStop = opened.stop
        # 카드 맨 위 「현재 일정 기준」 전환은 멈춘 회차에도 같은 자리에 선다(지금
        # `render_required_shortening_tab` 이 `_prepare` 앞에서 그린다) — 그 밑에 표지 한 줄.
        out[f"{VIEW}/card.values"] = {
            "basis": opened.basis,
            "bases": list(BASES),
            "basisHelp": BASIS_SWITCH_HELP,
            "mark": {"text": card_items(opened)["items"][1], "help": None},
        }
        if stop.kind == "info":
            out[f"{VIEW}/empty"] = {"line": stop.message or "", "help": None, "basis": basis_line}
        else:
            from capa_simulation.components.required_shortening_panel import _stop_text
            from capa_simulation.page_bootstrap import empty_state

            # 빈 상태 글(공식버전 없음 등)이면 마크 대신 회색 한 줄(지금 render_data_error ·
            # place_html).
            state = empty_state(_stop_text(stop))
            out[f"{VIEW}/stop"] = {
                "kind": stop.kind,
                "mark": MARK_LABEL if state is None else None,
                "next": MARK_NEXT if state is None else None,
                "line": None if state is None else state.line,
                "basis": basis_line,
                "goto": None
                if stop.goto is None
                else {"title": stop.goto[0], "href": stop.goto[1]},
            }
            # 본문 머리 마크 칸의 RS-01 은 지금 화면 나무에서 상태 알림(SB-19 · SB-20 · RS-02 …)보다
            # 앞이다(마크가 본문 자리 · 상태 알림은 그 뒤 이벤트 칸).
            notes.insert(
                0,
                stop_note(
                    opened,
                    _stop_text(stop),
                    stop.brief("필요 단축 일정을 계산하지 못했습니다"),
                    stop.goto,
                ),
            )
        put_cumulative(out, notes, opened, total=None)
        out[f"{VIEW}/alerts"] = {"items": notes}
        return out
    plan = opened.plan
    out[f"{VIEW}/card.values"] = card_values(opened, ask)
    out[f"{VIEW}/shared_process"] = shared_process_block(opened, ask)
    out[f"{VIEW}/baselines"] = baselines(opened, ask)
    refusal = baseline_refusal(opened)
    out[f"{VIEW}/save"] = {"refusal": refusal, "token": plan_token(opened.keyed)}
    if not plan.processes:
        line, help_text = _empty_plan_line(plan)
        out[f"{VIEW}/empty"] = {
            "line": line,
            "help": help_text,
            "basis": basis_text(opened.today, plan.basis),
        }
        put_cumulative(out, notes, opened, total=None)
        out[f"{VIEW}/alerts"] = {"items": notes}
        return out
    level_plan = plan.at(opened.level)
    thresholds = _thresholds_of(opened)
    scope = opened.scope
    short = _short_processes(level_plan)
    shown = scope if opened.selected else [p for p in opened.ordered if p in short]
    total = screen_total(opened, level_plan, refusal=refusal)
    if progress_branch(opened, ask, out, notes, total=total):
        return out
    out[f"{VIEW}/kpis"] = {"items": kpis(opened, level_plan)}
    out[f"{VIEW}/basis"] = {"text": basis_text(opened.today, plan.basis)}
    names = file_names(opened)
    out[f"{VIEW}/downloads"] = {
        "label": "내려받기",
        "items": [
            {"key": key, "label": FILE_LABELS[key], "fileName": names[key]}
            for key in FILE_KEYS
            if key in names
        ],
    }
    board_view = board(opened, level_plan, shown, ask)
    out[f"{VIEW}/board"] = board_view
    if board_view.get("shown"):
        out[f"{VIEW}/board.table"] = board_view["table"]
        if board_view["imminent"]["table"] is not None:
            out[f"{VIEW}/board.imminent"] = board_view["imminent"]["table"]
    out[f"{VIEW}/lob"] = lob(opened, level_plan, thresholds)
    out[f"{VIEW}/highlight"] = highlight_notice(opened, ask)
    out[f"{VIEW}/cards"] = {
        "items": cards(
            opened,
            level_plan,
            board_view.get("order") or [],
            thresholds,
            highlight=ask.highlight,
            highlight_badge=highlight_badge_text(ask),
        ),
        "empty": None
        if shown
        else f"목표 {round(opened.level * 100)}% 에서 모자란 달이 있는 공정이 없습니다.",
    }
    put_cumulative(out, notes, opened, total=total)
    out[f"{VIEW}/alerts"] = {"items": notes}
    return out


def progress_branch(
    opened: Opened,
    ask: Ask,
    out: dict[str, Any],
    notes: list[dict[str, Any]],
    *,
    total: dict[str, Any] | None,
) -> bool:
    """진척 비교 갈래(지금 `_render_body` 의 `compared is not None`) — 그렸으면 참. 기준선을 못
    읽었으면 데이터 Error 마크와 알림만 싣고 거짓(일반 보기로 이어 그린다 — 지금
    `load_selected_baseline`)."""
    from capa_simulation.api import shortening_progress_view as progress
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.equipment_scenario_status import shortening_equipment_basis
    from capa_simulation.components.required_shortening_panel import (
        MISSING_BASELINE_LEVEL_HELP,
        basis_text,
    )

    chosen = progress.compared_plan(opened, out[f"{VIEW}/baselines"]["compare"])
    if chosen is None:
        return False
    if chosen.error is not None:
        out[f"{VIEW}/progress.error"] = {"mark": MARK_LABEL, "next": MARK_NEXT}
        notes.append(
            stop_note(opened, chosen.error, "기준선을 읽지 못해 진척 비교를 하지 않았습니다", None)
        )
        return False
    basis_info = None if opened.no_units else shortening_equipment_basis(opened.session)
    out[f"{VIEW}/progress.compareNote"] = (
        None if basis_info is None or basis_info.compare_note is None else basis_info.compare_note
    )
    put_cumulative(out, notes, opened, total=total)
    out[f"{VIEW}/alerts"] = {"items": notes}
    if chosen.missing_level:
        out[f"{VIEW}/empty"] = {
            "line": f"기준선에 목표 {round(opened.level * 100)}% 결과가 없습니다.",
            "help": MISSING_BASELINE_LEVEL_HELP,
            "basis": basis_text(opened.today),
        }
        return True
    if chosen.stop is not None:
        out[f"{VIEW}/stop"] = {
            "kind": "error",
            "mark": MARK_LABEL,
            "next": MARK_NEXT,
            "line": None,
            "basis": basis_text(opened.today),
            "goto": None,
        }
        notes.append(stop_note(opened, chosen.stop, "필요 단축 일정을 계산하지 못했습니다", None))
        return True
    built = progress.build(
        opened,
        ask,
        chosen,
        equipment_label=None if basis_info is None else basis_info.label,
        highlight_badge=highlight_badge_text(ask),
    )
    out.update(built.blocks)
    board_view = built.blocks[f"{VIEW}/board"]
    if board_view.get("shown"):
        out[f"{VIEW}/board.table"] = board_view["table"]
        if board_view["imminent"]["table"] is not None:
            out[f"{VIEW}/board.imminent"] = board_view["imminent"]["table"]
        if board_view["delayed"].get("table") is not None:
            out[f"{VIEW}/board.delayed"] = board_view["delayed"]["table"]
    # 이 보기의 숫자 · CSV · 「기준선 저장」 은 견준 계획(기준선의 기준)이다.
    out[f"{VIEW}/save"] = {
        "refusal": out[f"{VIEW}/save"]["refusal"],
        "token": plan_token(built.keyed),
    }
    out[f"{VIEW}/basis"] = {"text": basis_text(opened.today, built.keyed.plan.basis)}
    names = file_names(opened)
    progress_name, _ = progress.progress_csv(built, opened)
    items = [
        {"key": key, "label": FILE_LABELS[key], "fileName": names[key]}
        for key in (UNITS_CSV, ALL_LEVELS_CSV, MONTHS_CSV)
    ]
    items.append(
        {
            "key": progress.PROGRESS_CSV,
            "label": progress.PROGRESS_CSV_LABEL,
            "fileName": progress_name,
        }
    )
    if REPORT_XLSX in names:
        items.append(
            {"key": REPORT_XLSX, "label": FILE_LABELS[REPORT_XLSX], "fileName": names[REPORT_XLSX]}
        )
    out[f"{VIEW}/downloads"] = {"label": "내려받기", "items": items}
    return True


def _thresholds_of(opened: Opened) -> Any:
    """공용 판정 기준(HOME 과 같음 — 못 읽으면 코드 기본값). 패널 `_thresholds` 는 설정의 DB
    를 읽는다."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence import cache as persistence_cache
    from capa_simulation.services.securement_threshold import (
        DEFAULT_SECURE_THRESHOLD,
        DEFAULT_WARNING_THRESHOLD,
        SecurementThresholds,
    )

    try:
        assert opened.source is not None
        profile = persistence_cache.load_global_securement_threshold(opened.source.database)
    except BOOTSTRAP_ERRORS:
        return SecurementThresholds(DEFAULT_SECURE_THRESHOLD, DEFAULT_WARNING_THRESHOLD)
    return profile.thresholds


def meta(opened: Opened) -> dict[str, Any]:
    from capa_simulation.api.app import served_meta

    source = opened.source
    return {
        **served_meta(),
        "today": opened.today.isoformat(),
        "period": list(opened.selected_period),
        "revision": None if source is None else source.revision_id,
        "source": None if source is None else source.source.text,
        "level": opened.level,
        "basis": opened.basis,
        "months": list(opened.months),
    }


# --------------------------------------------------------------------------- 창구
def _answer(build: Callable[[], JSONResponse | Response]) -> JSONResponse | Response:
    from capa_simulation.api.app import refusal

    try:
        return build()
    except ViewRequestError as error:
        return refusal(error.status, error.code, error.message)


def view_route(request: Request) -> JSONResponse | Response:
    """필요 단축 일정 화면 값 묶음."""
    from capa_simulation.api.app import envelope

    def build() -> JSONResponse:
        query = request.query_params
        ask = parse_ask(query)
        opened = open_view(query, ask)
        versions = {} if opened.source is None else {"content_token": opened.source.content_token}
        return envelope({"blocks": blocks(opened, ask), "meta": meta(opened)}, versions=versions)

    return _answer(build)


def _download_tab(request: Request) -> Any:
    """내려받기 요청의 신원 칸 — 화면의 `<a download>` 는 탭 머리(`X-Capa-Tab`)를 싣지 못해 탭
    표지를 질의 `tab` 으로 싣는다. 머리가 없고 질의 표지가 꼴에 맞으면 그 탭을 칸에 담는다(사람은
    그대로 — 탭 표지는 신원이 아니라 편집본 열쇠다). 「진척 보고」 조건 표지가 이 탭의 설비 편집본을
    보고, 계산 대상 편집본도 머리를 실은 요청처럼 그 탭 것만 읽는다."""
    from contextlib import nullcontext

    from capa_simulation.api.identity_gate import tab_mark
    from capa_simulation.auth import request_context

    held = request_context.current()
    asked = tab_mark(request.query_params.get("tab"))
    if asked is None or (held is not None and held.tab):
        return nullcontext()
    return request_context.bound(
        request_context.RequestIdentity(
            identity=None if held is None else held.identity,
            tab=asked,
            renewals=False if held is None else held.renewals,
        )
    )


def file_route(request: Request) -> JSONResponse | Response:
    """내려받기 한 벌(CSV · 진척 보고) — 누를 때 서버가 짓는다."""
    from capa_simulation.api.app import refusal

    def build() -> JSONResponse | Response:
        key = str(request.path_params["key"])
        if key not in FILE_KEYS:
            return refusal(404, "no_file", "그 내려받기가 없습니다.")
        ask = parse_ask(request.query_params)
        with _download_tab(request):
            opened = open_view(request.query_params, ask)
            made = file_bytes(opened, key, ask)
        if made is None:
            return refusal(409, "no_plan", "계획이 서지 않아 파일이 없습니다.")
        name, data = made
        media = (
            "text/csv; charset=utf-8"
            if name.endswith(".csv")
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        from urllib.parse import quote

        return Response(
            data,
            media_type=media,
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            },
        )

    return _answer(build)


def files_view_route(request: Request) -> JSONResponse | Response:
    """지문 대조용 — 내려받기 넷을 같은 함수로 지어 base64 덩이로(`fp_api` 의 파일 갈래)."""
    from capa_simulation.api.app import envelope

    def build() -> JSONResponse:
        ask = parse_ask(request.query_params)
        opened = open_view(request.query_params, ask)
        out: dict[str, Any] = {}
        for key in FILE_KEYS:
            made = file_bytes(opened, key, ask)
            if made is not None:
                out[FILE_BLOCKS[key]] = {
                    "file_name": made[0],
                    "base64": base64.b64encode(made[1]).decode("ascii"),
                }
        return envelope({"blocks": out, "meta": meta(opened)})

    return _answer(build)


# 「주차별」 그림 오늘 주 칸 띠의 낱말 — 아직 바뀔 값임을 흑백에서도 낱말로 읽게(12-07 views-26).
WEEK_BAND_TEXT: Final = "진행 중"
# 띠 면 — 중립 옅은 면(판정 · 강조 색 아님): 테두리 토큰을 반쯤 비친 면, 선은 없음.
_WEEK_BAND_OPACITY: Final = 0.5


def request_today(query: Mapping[str, str]) -> date:
    """요청의 업무 오늘 — 시험 판 스위치(`TODAY_QUERY_ENV`)가 켜졌으면 질의 `today`(`parse_ask` 와
    같은 규칙), 아니면 요청 문맥의 업무 오늘(`business_today`)."""
    from capa_simulation.api.app import business_today

    if os.environ.get(TODAY_QUERY_ENV, "").strip() == "1" and query.get("today"):
        try:
            return date.fromisoformat(str(query.get("today")))
        except ValueError as error:
            raise ViewRequestError(422, "bad_today", "오늘 꼴이 아닙니다.") from error
    return business_today()


def this_week_band(figure: Any, log: Any, today: date) -> bool:
    """「주차별」 그림에 오늘이 든 주 칸의 옅은 세로 띠 + 「진행 중」 을 덧그린다(12-07 views-26 ·
    보드 weekly-bars (가) — 꺾은선 · 세로축 · 꼬리표는 그대로). 지금 앱 그림 함수(`weekly_figure`)는
    고치지 않고 새 서버가 받은 그림에만 shape · 글 하나씩을 더한다(trace 는 그대로).

    가로축은 첫 기록(또는 목표 주)부터 마지막 기록 · 목표 주까지 모든 주의 차례 자리(0, 1, …)다
    (`weekly_figure` 의 축과 같은 셈 — 공개 `ProgressWeek` 차례로 센다). 오늘 주가 그 밖이면 띠가
    없다. 글은 그림 칸 위 여백(띠 머리 위)에 흐린 글자로 선다. 띠를 그렸으면 참."""
    from capa_simulation.design import tokens
    from capa_simulation.services.shortening_progress_log import ProgressWeek

    weeks = [entry.week for entry in log.entries]
    if log.goal.goal is not None:
        weeks.append(log.goal.goal.week)
    if not weeks:
        return False
    first, last = min(weeks), max(weeks)
    current = ProgressWeek.of(today)
    if not first <= current <= last:
        return False
    position = first.weeks_until(current)
    figure.add_vrect(
        x0=position - 0.5,
        x1=position + 0.5,
        fillcolor=tokens.BORDER,
        opacity=_WEEK_BAND_OPACITY,
        layer="below",
        line_width=0,
    )
    figure.add_annotation(
        x=position,
        y=1,
        xref="x",
        yref="paper",
        text=WEEK_BAND_TEXT,
        showarrow=False,
        xanchor="center",
        yanchor="bottom",
        font={"color": tokens.TEXT_MUTED, "size": 12},
    )
    return True


def weekly_route(request: Request) -> JSONResponse | Response:
    """「주차별」 그림 — 기록 · 목표 · 넣기 스냅숏 까닭으로 지금 화면과 같은 그림(`weekly_figure`)을
    요청 테마로 굽고 오늘 주 칸 「진행 중」 띠를 덧그린다(`this_week_band`). 기록이 없으면 덩이 없이
    답한다."""
    from capa_simulation.api import figures
    from capa_simulation.api.app import envelope, refusal, served_meta

    def build() -> JSONResponse:
        from capa_simulation.components.plotly_layout import hover_chart_config
        from capa_simulation.components.shortening_cumulative import weekly_figure
        from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
        from capa_simulation.persistence.equipment_cache import (
            load_shortening_progress_log,
            load_shortening_progress_reasons,
        )

        warm_imports()
        mode = figures.parse_mode(request.query_params.get("theme"))
        if mode is None:
            return refusal(422, "bad_theme", "테마 값이 아닙니다(light · dark).")
        database = equipment_database()
        try:
            log = load_shortening_progress_log(database)
        except BOOTSTRAP_ERRORS as exc:
            # 거절 글은 지금 띠(`shortening_cumulative._strip_body`)와 같은 감싸개 — 날 원문은
            # 서버 로그로만(개발자 진단).
            _LOGGER.warning("주차별 그림 — 누적 진척 기록을 읽지 못했습니다", exc_info=exc)
            message = "누적 진척 기록을 읽지 못했습니다. " + bootstrap_error_message(
                exc, database_paths=(Path(database),), markdown=False
            )
            raise ViewRequestError(500, "log_unread", message) from exc
        # 그림 자리 높이는 그림이 없는 답에도 먼저 싣는다(views-25).
        out: dict[str, Any] = {f"{VIEW}/weekly.slot": weekly_slot()}
        if log.entries:
            changes: Any = {}
            if len(log.entries) >= 2:
                try:
                    changes = load_shortening_progress_reasons(database)
                except BOOTSTRAP_ERRORS:
                    changes = {}
            source, _period = open_source(request.query_params)
            label = (
                _process_labels(source.database).label if changes and source is not None else str
            )
            today = request_today(request.query_params)

            def themed() -> dict[str, Any]:
                figure = weekly_figure(log, changes, label=label)
                this_week_band(figure, log, today)
                return figures.figure_payload(figure, mode=mode, config=hover_chart_config())

            out[f"{VIEW}/weekly"] = figures.build_in_mode(mode, themed)
        return envelope({"blocks": out, "meta": served_meta()})

    return _answer(build)


def level_route(request: Request) -> JSONResponse | Response:
    """목표 확보율 직접 입력 판정 — 받으면 그 목표, 아니면 칸 곁 거부 글(`read_level_entry` 규칙 ·
    글 그대로 — 받는 범위 · 사사오입은 서버가)."""
    from capa_simulation.api.app import envelope
    from capa_simulation.components.target_level_field import level_text, read_level_entry

    read = read_level_entry(request.query_params.get("value"))
    if isinstance(read, str):
        return envelope({"level": None, "refusal": read})
    return envelope({"level": read, "text": level_text(read), "refusal": None})


def routes() -> list[Route]:
    from capa_simulation.api import qual_deadline_tool, shortening_writes

    return [
        *qual_deadline_tool.routes(),
        Route(f"/views/{API_VIEW}", view_route, methods=["GET"]),
        Route(f"/views/{API_VIEW}/weekly", weekly_route, methods=["GET"]),
        Route(f"/views/{API_VIEW}/level", level_route, methods=["GET"]),
        Route(f"/views/{API_VIEW}/files", files_view_route, methods=["GET"]),
        Route(f"/views/{API_VIEW}/files/{{key}}", file_route, methods=["GET"]),
        *shortening_writes.routes(),
    ]

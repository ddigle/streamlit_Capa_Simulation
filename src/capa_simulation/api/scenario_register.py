# Purpose: 새 서버 「DB 등록」 탭 창구 — BigDataQuery 상태 · 원천 CSV 올림 · 등록을 낸다.

"""시나리오 관리 › DB 등록 창구(React 판 시험 빌드 — 결정 1 · 4 · 7 · 9).

지금 화면(`components/bigdataquery_registration.py` · `components/source_csv_registration.py`)은
원천 종류 단추(`DB 조회 · CSV 파일`)로 두 길을 가른다. 새 서버는 **같은 판정 · 저장 함수**를 부른다.

- **탭 값**(`GET /scenario-mgmt/register`): 원천 종류 · 칸 글 · 잠금 풍선과 BigDataQuery 설정 상태
  알림 `AD-04`(지금 `_report_configuration` 을 그대로 불러 표지만 받는다 — `alert_capture`).
  부대공정 판 칩.
- **DB 조회 길**(장부 H3): 「시뮬레이션 코드 조회」(`POST …/catalog`)는 지금
  `_run_catalog_query` 와 같은 `fetch_simulation_catalog` · 정리(`normalize_catalog` ·
  `first_registration_dates`)를 부르고, 조회 결과는 그 탭의 목록 칸 하나(사람 · 탭마다 한 벌 —
  지금 세션의 `CatalogResult`)에 든다. 실패하면 지금 화면의 거부 글(`diagnostic_message`)을 곁
  거부로 주고 직전 목록은 그대로 둔다. 검색 · 표시 범위(`…/catalog/view`)는 그 칸을 지금
  `filter_catalog` 로 좁혀 표 칸(`build_display_frame`)을 낸다. 행 고르기(`…/catalog/pick`)는
  지금 `_apply_pick` 처럼 등록 칸 처음 값(`registration_prefill`) · 상세 조회 기본
  창(`registration_detail_window` — 끝은 업무 오늘) · 등록일 값 줄을 짓고 「고른 코드에 딸린
  값」(`PickedFields`)을 칸에 적는다. 「선택 해제 · 폼 초기화」(`…/catalog/reset`)는 목록은 두고
  고름 · 딸린 값을 비운다. DB 저장(`POST …/db/save`)은 지금 `_save_scenario` 와 같은
  차례(등급 → 같은 이름 → 등록시점 꼴 → 빈 필수 칸 → 상세 조회 기간 → 상세 조회 · 정규화 ·
  부대공정 → 프리셋 → 저장)로 같은 함수를 부르고, 저장 뒤 알림은 CSV 길과 같은 짓기에 CUSTOM
  원천 대조(`SC-05` · `SC-06`)를 더한다. 조회 · 저장 판정의 몸은 지금 화면
  조각(`components/bigdataquery_registration` — Streamlit 을 들임)의 순수 함수 · 상수를 처리기
  안에서 들여 쓴다(떼어 내지 않는다 — 보드 6).
- **CSV 파일 길**: 올림(`POST …/csv/inspect`, 본문 = 파일 바이트)은 지금 `_sync_upload` 처럼 한 번
  흘려 읽어 요약(`summarize_source_csv`)하고, 바이트는 그 탭의 올림 칸 하나(사람 · 탭마다 한 벌 —
  지금 업로드 관리자가 세션마다 쥔 한 벌과 같은 꼴)에 든다. 질의의 파일 수정 시각(`modified` —
  브라우저 `File.lastModified`)도 그 칸에 들어 리비전 메모의 원천 파일 기록이 된다(지금 화면은
  받지 못해 「모름」). 저장(`POST …/csv/save`)은 지금
  `_save_source_csv_scenario` 와 같은 차례(등급 → 같은 이름 → 빈 필수 칸 → 등록시점 꼴 → 올린 파일 ·
  고른 코드 → 공급자 → 정규화 · 부대공정 → 프리셋 → 저장)로 같은 함수를 부르고, 저장 뒤
  처리(`finish_registration`)의 알림 글을 같은 함수 · 상수로 짓는다. 활성화(새 리비전 올리기)는
  브라우저가 이 탭의 리비전을 바꾸는 것으로 한다(결정 7). 놓기(`POST …/csv/drop`)는 길을 바꾸거나
  칸을 비운 때 그 바이트를 지운다.

등급 벽은 누른 순간 실제 등급으로 다시 본다(`grades.require("scenario.db_register")` — 거절 한 번 =
감사 한 줄)이고, 저장소 벽(`@audited`)이 그 뒤에 선다.
"""

from __future__ import annotations

import hashlib
import io
import threading
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import unquote

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from capa_simulation.api.scenario_mgmt import (
    Refused,
    _database,
    _envelope,
    _handled,
    _note_loaded,
    _notice,
    _plain,
    _posting,
    _refusal,
    _repository,
    _text,
)

if TYPE_CHECKING:
    from capa_simulation.components.bigdataquery_registration import (
        CatalogPick,
        CatalogResult,
        PickedFields,
    )
    from capa_simulation.io.company_bigdataquery_adapter import QueryWindow
    from capa_simulation.io.source_csv import SourceCsvSummary
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.custom_source_check import CustomSourceCheck

VIEW: Final = "scenario_management"
TAB: Final = "DB 등록"
ALERTS_BLOCK: Final = f"{VIEW}@{TAB}/alerts"
# 올림 칸 상한 — 지금 칸 고유 상한(`SOURCE_CSV_UPLOAD_LIMIT_MB`)과 같다.
UPLOAD_LIMIT_BYTES: Final = 50 * 1024 * 1024
# 올린 바이트를 쥐는 칸 — 사람 · 탭마다 한 벌이고 30분 쓰지 않으면 놓는다(지금 앱은 세션마다 쥔다).
# 전체 끝은 동시 사용자(20명 — 다중 사용자 방향) · 탭 여럿보다 크게 칸 수로, 메모리 끝은 바이트로
# 둔다 — 넘칠 때만 오래 쓰지 않은 칸부터 놓는다(다른 사람의 올림이 내 칸을 밀어내지 않게).
HELD_TTL_SECONDS: Final = 30 * 60
HELD_LIMIT: Final = 64
HELD_BYTES_LIMIT: Final = 1024 * 1024 * 1024


@dataclass(frozen=True)
class Held:
    """그 탭이 올린 원천 CSV 한 벌 — 파일 id(바이트 sha256 — 메모의 해시) · 이름 · 바이트 · 요약 ·
    파일 수정 시각(UTC — 브라우저가 보내지 않았으면 None)."""

    file_id: str
    file_name: str
    data: bytes
    summary: SourceCsvSummary
    modified_at: datetime | None = None


class _Uploads:
    """사람 · 탭마다 올린 파일 한 벌(지금 업로드 관리자가 세션마다 쥔 바이트와 같은 꼴)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: OrderedDict[tuple[str, str], Held] = OrderedDict()
        self._touched: dict[tuple[str, str], float] = {}

    def _expire(self, now: float) -> None:
        """잠금을 쥔 채 — 30분 쓰지 않은 칸을 놓는다(차례가 쓴 차례라 앞에서부터)."""
        while self._items:
            who = next(iter(self._items))
            if now - self._touched.get(who, now) <= HELD_TTL_SECONDS:
                break
            self._items.pop(who)
            self._touched.pop(who, None)

    def put(self, who: tuple[str, str], held: Held) -> None:
        import time

        with self._lock:
            now = time.monotonic()
            self._expire(now)
            self._items.pop(who, None)
            self._items[who] = held
            self._touched[who] = now
            size = sum(len(item.data) for item in self._items.values())
            while len(self._items) > 1 and (
                len(self._items) > HELD_LIMIT or size > HELD_BYTES_LIMIT
            ):
                gone, item = self._items.popitem(last=False)
                self._touched.pop(gone, None)
                size -= len(item.data)

    def get(self, who: tuple[str, str]) -> Held | None:
        import time

        with self._lock:
            now = time.monotonic()
            self._expire(now)
            held = self._items.get(who)
            if held is not None:
                self._items.move_to_end(who)
                self._touched[who] = now
            return held

    def drop(self, who: tuple[str, str]) -> bool:
        with self._lock:
            self._touched.pop(who, None)
            return self._items.pop(who, None) is not None


UPLOADS = _Uploads()


@dataclass(frozen=True)
class Listed:
    """그 탭의 DB 목록 한 벌 — 지금 세션의 조회 결과(`CatalogResult`) · 고른 행(`CatalogPick`) ·
    고른 코드에 딸린 값(`PickedFields` — 코드만 바꿔 적은 저장을 막는 재료) · 고른 코드의 원천
    등록일 범위(상세 조회 기간 칸 위 값 줄). 지금처럼 다시 조회하면 고른 행만 버리고, 「선택 해제 ·
    폼 초기화」 · 저장이 나머지 둘을 비운다."""

    result: CatalogResult
    pick: CatalogPick | None = None
    picked: PickedFields | None = None
    span: tuple[date, date] | None = None


class _Catalogs:
    """사람 · 탭마다 DB 목록 한 벌(지금 세션이 쥔 조회 결과와 같은 꼴) — 올림 칸과 같은 끝(30분 ·
    칸 수)으로 놓는다."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: OrderedDict[tuple[str, str], Listed] = OrderedDict()
        self._touched: dict[tuple[str, str], float] = {}

    def _expire(self, now: float) -> None:
        while self._items:
            who = next(iter(self._items))
            if now - self._touched.get(who, now) <= HELD_TTL_SECONDS:
                break
            self._items.pop(who)
            self._touched.pop(who, None)

    def put(self, who: tuple[str, str], listed: Listed) -> None:
        import time

        with self._lock:
            now = time.monotonic()
            self._expire(now)
            self._items.pop(who, None)
            self._items[who] = listed
            self._touched[who] = now
            while len(self._items) > HELD_LIMIT:
                gone, _item = self._items.popitem(last=False)
                self._touched.pop(gone, None)

    def get(self, who: tuple[str, str]) -> Listed | None:
        import time

        with self._lock:
            now = time.monotonic()
            self._expire(now)
            listed = self._items.get(who)
            if listed is not None:
                self._items.move_to_end(who)
                self._touched[who] = now
            return listed

    def drop(self, who: tuple[str, str]) -> bool:
        with self._lock:
            self._touched.pop(who, None)
            return self._items.pop(who, None) is not None


CATALOGS = _Catalogs()


def _who() -> tuple[str, str]:
    from capa_simulation.api import scenario_edits

    return scenario_edits.request_who()


# --------------------------------------------------------------------------- 탭 값
def _registered(repository: DuckDBScenarioRepository) -> tuple[frozenset[str], frozenset[str]]:
    """(등록된 원천 코드 — 보관본까지, 쓰인 시나리오명) — 지금 `_registered_scenarios` 의 CSV 길
    몫."""
    scenarios = repository.list_scenarios(include_archived=True)
    return (
        frozenset(str(item.source_simulation_code) for item in scenarios),
        frozenset(str(item.scenario_name) for item in scenarios),
    )


def configuration() -> dict[str, Any]:
    """BigDataQuery 설정 판정 한 벌(지금 탭 머리와 같은 차례 — 한 번 읽어 알림 · 단추가 함께
    쓴다)."""
    from capa_simulation.io.bigdataquery_catalog import is_bigdataquery_catalog_configured
    from capa_simulation.io.company_bigdataquery_adapter import (
        custom_source_problem,
        is_bigdataquery_adapter_configured,
        is_bigdataquery_package_available,
    )

    return {
        "catalog_ready": is_bigdataquery_catalog_configured(),
        "detail_ready": is_bigdataquery_adapter_configured(),
        "package_ready": is_bigdataquery_package_available(),
        "custom_problem": custom_source_problem(),
    }


def tab_alerts(config: Mapping[str, Any]) -> list[dict[str, Any]]:
    """`AD-04` — 지금 `_report_configuration` 을 그대로 불러 표지만 받는다(그리지 않는다)."""
    from capa_simulation.api.alert_capture import captured
    from capa_simulation.components.bigdataquery_registration import _report_configuration
    from capa_simulation.components.scenario_management_tabs import QUERY_TAB_NAME

    with captured("시나리오 관리", "scenario_management") as bucket:
        _report_configuration(
            catalog_ready=bool(config["catalog_ready"]),
            detail_ready=bool(config["detail_ready"]),
            package_ready=bool(config["package_ready"]),
            custom_problem=config["custom_problem"],
            alert_tab=QUERY_TAB_NAME,
        )
    return bucket


def _extra_chip(repository: DuckDBScenarioRepository) -> dict[str, str] | None:
    from capa_simulation.components.bigdataquery_registration import (
        EXTRA_CHIP_HELP,
        EXTRA_CHIP_TEMPLATE,
        _active_extra_version,
    )

    version = _active_extra_version(repository)
    if version is None:
        return None
    return {"text": EXTRA_CHIP_TEMPLATE.format(version=version), "help": EXTRA_CHIP_HELP}


def save_lock(config: Mapping[str, Any]) -> str | None:
    """DB 저장 단추 잠금 까닭 — 지금 `_render_registration_form` 의 차례(상세 조회 SQL → CUSTOM 원천
    표)에서 고른 행 몫을 뺀 것. 고른 행이 저장 불가면 화면이 `unsavable` 글로 잠근다(고름은
    브라우저가 쥔다) — 저장 창구도 같은 까닭으로 다시 본다."""
    from capa_simulation.components import bigdataquery_registration as bq

    problem = config["custom_problem"]
    if not config["detail_ready"]:
        return bq.DETAIL_LOCKED_HELP
    if problem is not None:
        return bq._custom_locked_help_for_viewer(problem)
    return None


def tab_texts(config: Mapping[str, Any]) -> dict[str, Any]:
    """칸 글 · 풍선 · 잠금 까닭 — 지금 두 길의 상수 그대로(결정 4)."""
    from capa_simulation.api.react_words import REGISTER_RESET_LABEL
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components import source_csv_registration as sc
    from capa_simulation.design import tokens
    from capa_simulation.io.company_bigdataquery_adapter import (
        DETAIL_WINDOW_DAYS_AFTER,
        DETAIL_WINDOW_DAYS_BEFORE,
    )
    from capa_simulation.services.bigdataquery_catalog_view import (
        DEFAULT_REVISION_NAME,
        SCOPE_OPTIONS,
        UNSAVABLE_REASON,
    )
    from capa_simulation.services.source_csv_view import REGISTERED_AT_FIELD_ERROR

    save_locked = save_lock(config)
    from capa_simulation.api.app import business_today

    # 조회일 처음 값은 지금 화면의 「오늘 − 30일 ~ 오늘」 — 새 서버의 업무 오늘 한 자리(D9)를 쓴다.
    today = business_today()
    return {
        "route_label": "원천",
        "routes": list(bq.SOURCE_ROUTES),
        "db": {
            "date_label": "조회일",
            "default_window": [
                (today - timedelta(days=bq.DEFAULT_CATALOG_DAYS)).isoformat(),
                today.isoformat(),
            ],
            "query": "시뮬레이션 코드 조회",
            "query_locked": None if config["catalog_ready"] else bq.CATALOG_LOCKED_HELP,
            "query_spinner": "DB에서 {label} 구간의 시뮬레이션 코드를 조회하는 중입니다...",
            "empty": "조회한 시뮬레이션 코드 목록이 없습니다.",
            # 목록(조회 뒤) — 표 위 작업 줄의 찾기 칸 · 표시 범위, 행 수 표지 · 숨은 고름 표지,
            # 표 높이(지금 `CATALOG_LIST_HEIGHT_PX` · 행 높이) · 초기화 단추.
            "search_label": "검색",
            "search_help": bq.CATALOG_KEYWORD_HELP,
            "scope_label": "표시 범위",
            "scopes": list(SCOPE_OPTIONS),
            "busy_label": "표시 행",
            "hidden_label": "선택한 행",
            "hidden_value": "검색 결과 밖",
            "hidden_help": bq.PICK_HIDDEN_HELP,
            "list_height": bq.CATALOG_LIST_HEIGHT_PX,
            "row_height": tokens.CATALOG_LIST_ROW_HEIGHT_PX,
            "reset": REGISTER_RESET_LABEL,
            "detail_label": "상세 조회 기간",
            "detail_help": bq.DETAIL_WINDOW_HELP,
            "detail_empty": "비어 있음",
            # 상세 조회 기간이 빈 저장의 기본 창(원천 DB 등록시점 앞뒤 날 수) — 저장 중 글의 기간만
            # 짓는다(창 판정은 저장 창구가 한다).
            "detail_days": [DETAIL_WINDOW_DAYS_BEFORE, DETAIL_WINDOW_DAYS_AFTER],
            "fields": {
                "code": "조회할 시뮬레이션 코드",
                "source_name": "원천 시뮬레이션명",
                "scenario_name": "저장할 시나리오명",
                "revision_name": "초기 리비전명",
                "registered_at": "원천 DB 등록시점 (선택)",
                "note": "등록 메모",
            },
            "save": "DB 조회 후 시나리오 저장",
            "save_locked": save_locked,
            "unsavable": UNSAVABLE_REASON,
            "spinner": (
                "DB에서 Core Data를 조회하고 검증하는 중입니다 — 상세 조회 {label}({days}일)..."
            ),
        },
        "csv": {
            "upload_label": sc.SOURCE_CSV_UPLOAD_LABEL,
            "limit_mb": sc.SOURCE_CSV_UPLOAD_LIMIT_MB,
            "limit_text": f"{sc.SOURCE_CSV_UPLOAD_LIMIT_MB}MB per file • CSV",
            "fields": {
                "code": "시뮬레이션 코드",
                "source_name": "원천 시뮬레이션명",
                "scenario_name": "저장할 시나리오명",
                "revision_name": "초기 리비전명",
                "registered_at": "원천 등록시점 (선택)",
                "note": "등록 메모",
            },
            "save": sc.SOURCE_CSV_SAVE_LABEL,
            "no_file": sc.NO_FILE_HELP,
            "unreadable": sc.UNREADABLE_HELP,
            "no_pick": sc.NO_PICK_HELP,
            "unsavable": UNSAVABLE_REASON,
            "too_large": f"파일이 {sc.SOURCE_CSV_UPLOAD_LIMIT_MB}MB 를 넘습니다.",
            "spinner": "CSV 파일을 읽고 검증하는 중입니다 — {rows}행...",
        },
        "revision_default": DEFAULT_REVISION_NAME,
        "registered_at_placeholder": "2026-08-29 14:30:00",
        "registered_at_pattern": r"^\s*\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?\s*$",
        "registered_at_error": REGISTERED_AT_FIELD_ERROR,
    }


@_handled
def tab_route(request: Request) -> Response:
    """「DB 등록」 탭 값 — 실무자부터(지금 탭이 숨는 등급이면 403). 막힌 읽기도 감사 한 줄을
    남긴다(`read_gate` — 끝 검토 R6)."""
    from capa_simulation.api import app, read_gate
    from capa_simulation.auth import grades

    if read_gate.refused("scenario.db_register"):
        return _refusal(403, "grade", grades.refusal_text("scenario.db_register"))
    repository = _repository()
    config = configuration()
    who = _who()
    held = UPLOADS.get(who)
    return _envelope(
        {
            "meta": app.served_meta(),
            "blocks": {ALERTS_BLOCK: {"items": tab_alerts(config)}},
            "texts": tab_texts(config),
            "extra_chip": _extra_chip(repository),
            "held": None if held is None else inspect_payload(repository, held),
            # 이 탭이 DB 목록 칸을 쥐었나 — 새로고침으로 화면이 목록을 잃었으면 화면이 놓는다
            # (`…/catalog/drop` — 화면에 없는 고름 · 딸린 값으로 저장을 거부하지 않게).
            "listed": CATALOGS.get(who) is not None,
        }
    )


# --------------------------------------------------------------------------- DB 조회 길
def _day(raw: object, name: str) -> date:
    if not isinstance(raw, str):
        raise Refused(422, f"bad_{name}", "시작일과 종료일을 모두 지정하세요.")
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise Refused(422, f"bad_{name}", "시작일과 종료일을 모두 지정하세요.") from error


def _db_registered(repository: DuckDBScenarioRepository) -> frozenset[str]:
    """DB 목록이 「등록됨」 으로 셀 코드 — 보관본까지, 원천 CSV 로만 받은 다리 원천은 뺀다(지금
    `_registered_scenarios` 의 둘째 값)."""
    from capa_simulation.services.source_bridge import settled_source_codes

    return settled_source_codes(repository.list_scenarios(include_archived=True))


def listing_payload(
    repository: DuckDBScenarioRepository, listed: Listed, keyword: str, scope: str
) -> dict[str, Any]:
    """목록 한 벌 — 지금 `_render_catalog_list` 가 그리는 것(조회 결과 줄 · 빈 목록 글 · 검색 결과
    없음 · 표 칸 · 행 수 표지 · 고른 행 자리 또는 검색 결과 밖 표지). 「등록됨」 은 부를 때마다 다시
    센다(지금도 회차마다 — 저장 뒤 목록이 낡지 않게)."""
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.services.bigdataquery_catalog_view import (
        SCOPE_ALL,
        SCOPE_OPTIONS,
        build_display_frame,
        catalog_rows,
        filter_catalog,
        row_position,
    )

    result = listed.result
    scope = scope if scope in SCOPE_OPTIONS else SCOPE_ALL
    payload: dict[str, Any] = {
        "caption": (
            f"{result.window.label()} · {result.queried_at:%H:%M:%S} 조회 · "
            f"코드·PLAN 기준 {len(result.frame):,}건"
        ),
        "window": [result.window.start_date.isoformat(), result.window.end_date.isoformat()],
        "keyword": keyword,
        "scope": scope,
        # 찾기 칸 · 표시 범위는 조회 결과에 행이 있을 때만 작업 줄에 선다.
        "searchable": not result.frame.empty,
        "empty": None,
        "table": None,
        "signatures": [],
        "savable": [],
        "busy": None,
        "picked": None,
        "hidden": False,
    }
    if result.frame.empty:
        return {**payload, "empty": "이 기간에는 시뮬레이션 코드가 없습니다."}
    registered = _db_registered(repository)
    visible = filter_catalog(
        result.frame, keyword=keyword, scope=scope, registered_codes=registered
    )
    if visible.empty:
        return {**payload, "empty": "검색 조건에 맞는 코드가 없습니다."}
    frame = build_display_frame(visible, registered_codes=registered)
    rows = catalog_rows(visible)
    pick = listed.pick
    position = None if pick is None else row_position(visible, pick.row.signature)
    return {
        **payload,
        "table": {
            "columns": [{"name": str(name), "label": str(name)} for name in frame.columns],
            "rows": [[_cell(value) for value in row] for row in frame.itertuples(index=False)],
        },
        "signatures": [row.signature for row in rows],
        "savable": [row.savable for row in rows],
        "busy": f"{len(visible):,}행 — 많음" if len(visible) > bq.CATALOG_BUSY_ROWS else None,
        "picked": position,
        "hidden": pick is not None and position is None,
    }


def _search(body: Mapping[str, Any]) -> tuple[str, str]:
    return _text(body, "keyword"), _text(body, "scope")


def catalog_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「시뮬레이션 코드 조회」 — 지금 `_submitted_window` · `_run_catalog_query` 와 같은 판정 ·
    함수. 조회 결과를 그 탭의 목록 칸에 두고(고른 행만 버린다 — 지금 `_clear_pick`) 목록 한 벌을
    낸다. 실패하면 직전 목록을 그대로 둔다."""
    from capa_simulation.auth import grades
    from capa_simulation.components.bigdataquery_registration import CatalogResult
    from capa_simulation.components.grade_hooks import diagnostic_message
    from capa_simulation.io.bigdataquery_catalog import fetch_simulation_catalog
    from capa_simulation.io.company_bigdataquery_adapter import QueryWindow
    from capa_simulation.korea_time import KST
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.bigdataquery_catalog_view import (
        first_registration_dates,
        normalize_catalog,
        view_token,
    )

    grades.require("scenario.db_register")
    start = _day(body.get("start"), "start")
    end = _day(body.get("end"), "end")
    if start > end:
        raise Refused(422, "bad_window", "시작일은 종료일보다 늦을 수 없습니다.")
    window = QueryWindow(start_date=start, end_date=end)
    try:
        frame = fetch_simulation_catalog(window)
        catalog = normalize_catalog(frame)
        first_registered = first_registration_dates(frame)
    except BOOTSTRAP_ERRORS as error:
        raise Refused(
            502, "catalog_failed", diagnostic_message(bootstrap_error_message(error))
        ) from error
    # 목록 줄의 「HH:MM:SS 조회」 는 사람이 읽는 시각이라 KST 다(`korea_time`).
    queried_at = datetime.now(KST)
    result = CatalogResult(
        frame=catalog,
        window=window,
        queried_at=queried_at,
        token=view_token(window.label(), queried_at.isoformat(timespec="microseconds")),
        first_registered=first_registered,
    )
    who = _who()
    before = CATALOGS.get(who)
    # 결과셋이 바뀌었으니 고른 행만 버린다 — 등록 칸 · 딸린 값 · 등록일 줄은 그대로(지금과 같다).
    listed = Listed(result=result) if before is None else replace(before, result=result, pick=None)
    CATALOGS.put(who, listed)
    keyword, scope = _search(body)
    return _envelope({"listing": listing_payload(_repository(), listed, keyword, scope)})


def catalog_view_route(request: Request, body: Mapping[str, Any]) -> Response:
    """검색 · 표시 범위를 바꾼 목록(지금 찾기 칸 · 표시 범위가 회차를 다시 돌린 것). 쥔 목록이
    없으면 `listing` None(「조회한 시뮬레이션 코드 목록이 없습니다.」)."""
    from capa_simulation.auth import grades

    # 숨김만으로는 막히지 않는다 — 목록 칸을 읽는 창구도 조회와 같은 등급 벽(실무자부터).
    grades.require("scenario.db_register")
    listed = CATALOGS.get(_who())
    if listed is None:
        return _envelope({"listing": None})
    keyword, scope = _search(body)
    return _envelope({"listing": listing_payload(_repository(), listed, keyword, scope)})


def _registered_span_line(span: tuple[date, date] | None) -> str | None:
    """상세 조회 기간 칸 위 값 줄 — 지금 `_registered_span_line` 과 같은 글(평문 — 첫 낱말을 화면이
    굵게)."""
    if span is None:
        return None
    first, last = span
    seen = f"{first:%Y-%m-%d}" if first == last else f"{first:%Y-%m-%d} ~ {last:%Y-%m-%d}"
    return _plain(f"**고른 코드의 원천 등록일** · {seen}")


def catalog_pick_route(request: Request, body: Mapping[str, Any]) -> Response:
    """목록 행 고르기 · 풀기 — 지금 `_apply_pick` · `_clear_pick`. 고르면 등록 칸 처음 값 · 상세
    조회 기본 창 · 등록일 값 줄을 내고 고른 코드에 딸린 값(`PickedFields`)을 칸에 적는다. 같은 행이
    계속 골라져 있으면 처음 값을 내지 않는다(사용자가 고친 값을 덮지 않음). 풀면(`signature` 빈
    글) 고름만 버린다 — 등록 칸 · 딸린 값 · 등록일 줄은 그대로다."""
    from capa_simulation.api.app import business_today
    from capa_simulation.auth import grades
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.io.company_bigdataquery_adapter import registration_detail_window
    from capa_simulation.services.bigdataquery_catalog_view import (
        catalog_row_at,
        registration_prefill,
        row_position,
    )

    grades.require("scenario.db_register")
    who = _who()
    listed = CATALOGS.get(who)
    if listed is None:
        raise Refused(409, "no_catalog", "조회한 시뮬레이션 코드 목록이 없습니다.")
    signature = _text(body, "signature")
    if not signature:
        CATALOGS.put(who, replace(listed, pick=None))
        return _envelope({"pick": None})
    result = listed.result
    position = row_position(result.frame, signature)
    row = None if position is None else catalog_row_at(result.frame, position)
    if row is None:
        raise Refused(409, "changed_catalog", "목록이 바뀌었습니다 — 행을 다시 고르세요.")
    if listed.pick is not None and listed.pick.row.signature == signature:
        return _envelope({"pick": {"signature": signature, "savable": row.savable, "fresh": False}})
    pick = bq.catalog_pick(result, row)
    prefill = registration_prefill(pick.row, catalog_window_label=pick.window.label())
    # 목록 정리는 (코드, PLAN) 의 최신 행만 남기므로 행의 등록일이 가장 늦은 날이고, 가장 이른 날은
    # 정리 전에 구해 둔 것이다(지금 `_apply_pick` 과 같은 몸).
    last = pick.last_registered_on or bq._registered_day(pick.row.registered_at)
    first = pick.first_registered_on or last
    span = None if first is None else (first, last or first)
    window = None if span is None else registration_detail_window(*span, today=business_today())
    picked = bq.PickedFields(
        code=pick.row.simulation_code,
        start=None if window is None else window.start_date,
        end=None if window is None else window.end_date,
        registered_at=prefill.registered_at,
    )
    CATALOGS.put(who, replace(listed, pick=pick, picked=picked, span=span))
    return _envelope(
        {
            "pick": {
                "signature": signature,
                "savable": row.savable,
                "fresh": True,
                "prefill": {
                    "simulation_code": prefill.simulation_code,
                    "source_name": prefill.source_name,
                    "scenario_name": prefill.scenario_name,
                    "revision_name": prefill.revision_name,
                    "registered_at": prefill.registered_at,
                    "note": prefill.note,
                },
                "detail": (
                    None
                    if window is None
                    else [window.start_date.isoformat(), window.end_date.isoformat()]
                ),
                "span_line": _registered_span_line(span),
            }
        }
    )


def catalog_reset_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「선택 해제 · 폼 초기화」 — 목록은 두고 고름 · 딸린 값 · 등록일 줄을 비운다(지금
    `_consume_reset_request` — 등록 칸 · 상세 조회 기간은 화면이 처음 값으로 되돌린다)."""
    from capa_simulation.auth import grades

    grades.require("scenario.db_register")
    who = _who()
    listed = CATALOGS.get(who)
    if listed is not None:
        CATALOGS.put(who, replace(listed, pick=None, picked=None, span=None))
    return _envelope({"reset": listed is not None})


def catalog_drop_route(request: Request, body: Mapping[str, Any]) -> Response:
    """그 탭의 DB 목록 칸을 놓는다 — 새로고침으로 화면이 목록 · 고름을 잃은 때(지금 앱은
    새로고침이면 세션이 새로 서 아무것도 쥐지 않는다). 올린 파일 놓기(`…/csv/drop`)와 같은 꼴."""
    return _envelope({"dropped": CATALOGS.drop(_who())})


def _optional_day(body: Mapping[str, Any], name: str) -> date | None:
    raw = body.get(name)
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str):
        raise Refused(422, f"bad_{name}", f"{name} 칸은 날짜(YYYY-MM-DD)여야 합니다.")
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise Refused(422, f"bad_{name}", f"{name} 칸은 날짜(YYYY-MM-DD)여야 합니다.") from error


# 상세 조회 기간 판정의 거부 글 — 지금 `_submitted_detail_window` 의 `st.error` 글 그대로(시험이
# 원문과 맞댄다). 굵게 표지는 곁 거부가 평문이라 걷어 낸다(`_plain`).
OTHER_REGISTERED_AT_TEXT: Final = (
    "「원천 DB 등록시점」이 목록에서 고른 **다른 코드**의 값 그대로입니다. 코드를 "
    "바꿨으면 이 코드의 등록시점으로 고치거나 비우세요."
)
DETAIL_ORDER_TEXT: Final = "상세 조회 시작일은 종료일보다 늦을 수 없습니다."
OTHER_WINDOW_TEXT: Final = (
    "상세 조회 기간이 목록에서 고른 **다른 코드**의 원천 등록일로 채워진 그대로입니다. "
    "코드를 바꿨으면 기간을 이 코드에 맞는 날짜로 고치거나, 기간을 비우고 「원천 DB "
    "등록시점」을 이 코드의 값으로 적으세요."
)
DETAIL_HALF_TEXT: Final = "상세 조회 시작일과 종료일을 모두 지정하거나 둘 다 비우세요."
DETAIL_MISSING_TEXT: Final = "상세 조회 기간을 지정하거나 「원천 DB 등록시점」을 적으세요."


def submitted_detail_window(
    start: date | None,
    end: date | None,
    registered_at: datetime | None,
    *,
    simulation_code: str,
    typed_registered_at: str,
    picked: PickedFields | None,
) -> QueryWindow:
    """저장 때 조회할 상세 기간 — 지금 `_submitted_detail_window` 와 같은 차례 · 글. 칸의 값이
    먼저이고, 비었으면 원천 DB 등록시점으로 정한다(끝은 업무 오늘). 목록에서 고른 코드와 다른 코드를
    적었는데 그 코드에 딸린 값(등록시점 · 기간)을 손대지 않았으면 막는다. 둘 다 없으면 막는다."""
    from capa_simulation.api.app import business_today
    from capa_simulation.io.company_bigdataquery_adapter import (
        QueryWindow,
        registration_detail_window,
    )

    typed = simulation_code.strip()
    other = picked if picked is not None and typed and typed != picked.code else None
    if other is not None:
        if other.registered_at.strip() and typed_registered_at.strip() == (
            other.registered_at.strip()
        ):
            raise Refused(422, "other_registered_at", _plain(OTHER_REGISTERED_AT_TEXT))
    if start is not None and end is not None:
        if start > end:
            raise Refused(422, "bad_detail_window", DETAIL_ORDER_TEXT)
        if other is not None and (start, end) == (other.start, other.end):
            raise Refused(422, "other_detail_window", _plain(OTHER_WINDOW_TEXT))
        return QueryWindow(start_date=start, end_date=end)
    if start is not None or end is not None:
        raise Refused(422, "half_detail_window", DETAIL_HALF_TEXT)
    if registered_at is None:
        raise Refused(422, "missing_detail_window", DETAIL_MISSING_TEXT)
    return registration_detail_window(registered_at.date(), today=business_today())


def db_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「DB 조회 후 시나리오 저장」 — 지금 `_save_scenario` 와 같은 차례 · 같은 함수. 저장하면
    목록은 두고 고름 · 딸린 값을 비운다(지금 `_request_reset`)."""
    from capa_simulation.api.scenario_mgmt import _forget_rechecks
    from capa_simulation.auth import grades
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components.grade_hooks import diagnostic_message
    from capa_simulation.components.source_csv_registration import SAME_NAME_TEXT
    from capa_simulation.io.company_bigdataquery_adapter import BigDataQueryCoreDataProvider
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.scenario_preset_state import full_data_scenario_preset
    from capa_simulation.scenario_registration import (
        load_active_extra_pack,
        registration_note,
        save_bigdataquery_scenario,
    )
    from capa_simulation.services.bigdataquery_catalog_view import (
        DEFAULT_REVISION_NAME,
        UNSAVABLE_REASON,
    )
    from capa_simulation.services.core_data_pipeline import fetch_registration_dataset

    grades.require("scenario.db_register")
    # 지금 화면은 잠긴 단추로 누르지 못한다 — 창구는 같은 까닭으로 다시 본다(사내 조회 앞).
    locked = save_lock(configuration())
    who = _who()
    listed = CATALOGS.get(who)
    if locked is None and listed is not None and listed.pick is not None:
        locked = None if listed.pick.row.savable else UNSAVABLE_REASON
    if locked is not None:
        raise Refused(409, "save_locked", locked)
    repository = _repository()
    _registered_codes, names = _registered(repository)
    scenario_name = _text(body, "scenario_name").strip()
    if scenario_name in names:
        # 같은 이름이 둘이면 사이드바에서 구분되지 않는다 — 사내 조회 한 번을 아끼려고 조회 앞에서.
        raise Refused(409, "same_name", SAME_NAME_TEXT)
    simulation_code = _text(body, "code")
    source_name = _text(body, "source_name")
    revision_name = _text(body, "revision_name") or DEFAULT_REVISION_NAME
    note = _text(body, "note")
    typed_registered_at = _text(body, "registered_at")
    try:
        registered_at = bq._optional_datetime(typed_registered_at)
    except ValueError as error:
        raise Refused(422, "bad_registered_at", bootstrap_error_message(error)) from error
    start = _optional_day(body, "detail_start")
    end = _optional_day(body, "detail_end")
    # 빈 칸을 한 번에 모두 알린다 — 사내 조회 앞에서 막고, 기간만 빈 저장은 기간 판정이 말한다.
    missing = [
        label
        for label, value in (
            ("조회할 시뮬레이션 코드", simulation_code),
            ("원천 시뮬레이션명", source_name),
            ("저장할 시나리오명", scenario_name),
        )
        if not value.strip()
    ]
    if missing:
        if registered_at is None and start is None and end is None:
            missing.append(bq.DETAIL_WINDOW_FIELDS)
        raise Refused(422, "missing_fields", f"필수 칸이 비어 있습니다: {', '.join(missing)}")
    window = submitted_detail_window(
        start,
        end,
        registered_at,
        simulation_code=simulation_code,
        typed_registered_at=typed_registered_at,
        picked=None if listed is None else listed.picked,
    )
    try:
        display_order = load_global_display_order(_database()).rules
        provider = BigDataQueryCoreDataProvider(
            simulation_name=source_name,
            source_registered_at=registered_at,
            window=window,
        )
        # 부대공정은 DB 에 적용된 활성 판을 프리셋을 만들기 전에 합친다(지금과 같다).
        registration_data = fetch_registration_dataset(
            provider, simulation_code, display_order, load_active_extra_pack(repository)
        )
        prepared = registration_data.prepared
        # CSV 길과 같다 — 지금 `capture_full_data_scenario_preset` 의 세션 없는 몸.
        preset = full_data_scenario_preset(prepared.reference_tables)
        registration = save_bigdataquery_scenario(
            repository,
            prepared,
            preset,
            scenario_name=scenario_name,
            revision_name=revision_name,
            note=registration_note(note, window),
            extra=registration_data.extra,
        )
    except grades.REFUSALS:
        raise
    except BOOTSTRAP_ERRORS as error:
        # 목록 조회 실패와 같은 판정 — 개발자가 아니면 원문 · 서버 단계 안내를 걷는다.
        raise Refused(
            422, "save_failed", diagnostic_message(bootstrap_error_message(error))
        ) from error
    _forget_rechecks()
    # 목록은 남긴다 — 고름과 딸린 값만 비워 다음 코드를 이어서 등록할 수 있게(지금
    # `_request_reset`).
    after = CATALOGS.get(who)
    if after is not None:
        CATALOGS.put(who, replace(after, pick=None, picked=None, span=None))
    # 새 리비전을 올린다 — CSV 길과 같이 그 탭의 편집본을 버린다.
    from capa_simulation.api import scenario_save

    discarded = bool(scenario_save.discard()["discarded"])
    snapshot = registration.snapshot
    # 화면은 새 시나리오의 리비전으로 선다 — 그 탭의 「불러올 때 본 최신」 을 적는다.
    _note_loaded(snapshot)
    return _envelope(
        {
            "scenario_id": snapshot.scenario.scenario_id,
            "revision_id": snapshot.revision.revision_id,
            "period": [int(snapshot.preset.start_month), int(snapshot.preset.end_month)],
            "notices": _finish_notices(
                registration,
                registration_data,
                custom=prepared.batch.custom_check,
            ),
            "discarded_edit": discarded,
        }
    )


# --------------------------------------------------------------------------- CSV 파일 길
def _cell(value: Any) -> dict[str, Any]:
    if hasattr(value, "item"):
        value = value.item()
    return {"value": value, "text": f"{value:,}" if isinstance(value, int) else str(value)}


def inspect_payload(repository: DuckDBScenarioRepository, held: Held) -> dict[str, Any]:
    """올린 파일 요약 — 값 줄 · 코드 목록(등록여부 · 저장가능 · 코드 · PLAN · 행 수) · 처음 고른 행
    · 코드마다 등록 칸 처음 값(지금 `_render_code_list` · `_apply_pick` 의 재료)."""
    from capa_simulation.io.company_bigdataquery_adapter import is_valid_simulation_code
    from capa_simulation.services.source_csv_view import (
        build_source_csv_display_frame,
        code_rows,
        default_pick,
        source_csv_prefill,
        source_csv_value_line,
    )

    registered, _names = _registered(repository)
    frame = build_source_csv_display_frame(held.summary, registered)
    codes = list(dict.fromkeys(entry.code for entry in held.summary.codes))
    return {
        "file_id": held.file_id,
        "file_name": held.file_name,
        "size": len(held.data),
        "value_line": _plain(source_csv_value_line(held.summary)),
        "table": {
            "columns": [{"name": str(name), "label": str(name)} for name in frame.columns],
            "rows": [[_cell(value) for value in row] for row in frame.itertuples(index=False)],
        },
        "codes": [entry.code for entry in held.summary.codes],
        "pick": default_pick(held.summary),
        "prefill": {
            code: {
                "simulation_code": prefill.simulation_code,
                "source_name": prefill.source_name,
                "scenario_name": prefill.scenario_name,
                "revision_name": prefill.revision_name,
                "registered_at": prefill.registered_at,
                "note": prefill.note,
            }
            for code in codes
            for prefill in (source_csv_prefill(held.summary, code),)
        },
        "savable": {code: is_valid_simulation_code(code) for code in codes},
        "rows": {code: code_rows(held.summary, code) for code in codes},
    }


async def inspect_route(request: Request) -> Response:
    """올림 — 본문 = 파일 바이트(질의 `name` = 파일 이름 · `modified` = 파일 수정 시각 UNIX 밀리초).
    못 읽으면 `refusal`(올림 칸 아래 거부 한 줄)."""
    length = request.headers.get("content-length")
    if length is not None and length.isdigit() and int(length) > UPLOAD_LIMIT_BYTES:
        return _refusal(413, "too_large", "파일이 50MB 를 넘습니다.")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > UPLOAD_LIMIT_BYTES:
            return _refusal(413, "too_large", "파일이 50MB 를 넘습니다.")
        chunks.append(chunk)
    data = b"".join(chunks)
    name = unquote(request.query_params.get("name") or "upload.csv")[:200]
    modified = request.query_params.get("modified")
    who = _who()

    def run(_request: Request) -> Response:
        from capa_simulation.auth import grades
        from capa_simulation.io.source_csv import SourceCsvError, summarize_source_csv
        from capa_simulation.page_bootstrap import bootstrap_error_message
        from capa_simulation.services.source_csv_view import file_modified_at

        grades.require("scenario.db_register")
        file_id = hashlib.sha256(data).hexdigest()
        try:
            summary = summarize_source_csv(io.BytesIO(data), file_id=file_id)
        except SourceCsvError as error:
            UPLOADS.drop(who)
            return _envelope(
                {
                    "file_id": file_id,
                    "file_name": name,
                    "size": len(data),
                    "refusal": bootstrap_error_message(error),
                }
            )
        held = Held(
            file_id=file_id,
            file_name=name,
            data=data,
            summary=summary,
            modified_at=file_modified_at(modified),
        )
        UPLOADS.put(who, held)
        return _envelope(inspect_payload(_repository(), held))

    answer: Response = await run_in_threadpool(_handled(run), request)
    return answer


def drop_route(request: Request, body: Mapping[str, Any]) -> Response:
    """올린 파일을 놓는다 — 길을 바꾸거나 칸의 × 로 지운 때(지금 `forget_source_csv`)."""
    return _envelope({"dropped": UPLOADS.drop(_who())})


def _custom_notices(check: CustomSourceCheck | None, simulation_code: str) -> list[dict[str, Any]]:
    """저장한 등록의 CUSTOM 원천 대조 — 지금 `_queue_custom_source_check` 와 같은 글 · 코드 · 표.
    대조가 없거나(CSV · 시드) 어긋난 칸이 없으면 없다. 끄개로 묻지 않은 등록은 `SC-06`(표 없이 끄개
    이름 · 코드), 어긋난 칸이 있으면 `SC-05`(표 「CUSTOM 대조」 — 크면 표 없이 수만)."""
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components.state_alerts import alarm_table_place, alert_table
    from capa_simulation.io.company_bigdataquery_adapter import (
        BDQ_CUSTOM_SOURCE_ENV,
        CUSTOM_SOURCE_OFF,
    )
    from capa_simulation.korea_time import KST

    if check is None or not check.warns:
        return []
    if not check.attached:
        return [
            _notice(
                "warning",
                _plain(
                    f"{check.notice()} 끄개 {BDQ_CUSTOM_SOURCE_ENV}={CUSTOM_SOURCE_OFF} · "
                    f"시뮬레이션 코드 {simulation_code}"
                ),
                code="SC-06",
            )
        ]
    table = alert_table(
        check.cells,
        title=bq.CUSTOM_CELLS_TITLE,
        file_name=(
            f"CUSTOM_대조_{bq._file_code(simulation_code)}_"
            f"{datetime.now(KST).strftime('%Y%m%d%H%M')}.csv"
        ),
    )
    message = check.notice()
    if table is not None:
        message = f"{message} 칸마다의 행 수: {alarm_table_place(bq.CUSTOM_CELLS_TITLE)}"
    return [
        _notice(
            "warning",
            _plain(message),
            code="SC-05",
            tables=[table] if table is not None else [],
        )
    ]


def _finish_notices(
    registration: Any, registration_data: Any, *, custom: CustomSourceCheck | None = None
) -> list[dict[str, Any]]:
    """저장 뒤 알림 — 지금 `finish_registration` 이 담는 성공 · 경고와 같은 글 · 차례(활성화 · 목록
    따라감은 브라우저 몫). CUSTOM 대조(`custom` — DB 조회 길의 원천 묶음 칸)는 업무 키 충돌 뒤다 —
    CSV 길에는 없다(None)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components.extra_process_notice import extra_report_message
    from capa_simulation.components.state_alerts import alarm_table_place, alert_table
    from capa_simulation.components.stop_examples import markdown_examples
    from capa_simulation.korea_time import KST
    from capa_simulation.services.core_data_derivation import unread_change_notice
    from capa_simulation.services.core_data_pipeline import summarize_reference_conflicts
    from capa_simulation.services.korean_particle import with_object_particle

    prepared = registration_data.prepared
    snapshot = registration.snapshot
    notices = [
        _notice(
            "success",
            _plain(
                f"{with_object_particle(snapshot.scenario.scenario_name)} 저장하고 "
                f"{with_object_particle(f'r{snapshot.revision.revision_no}')} 올렸습니다."
            ),
        )
    ]
    conflicts = prepared.reference_conflicts
    if not conflicts.empty:
        code = bq._file_code(prepared.batch.simulation_code)
        stamp = datetime.now(KST).strftime("%Y%m%d%H%M")
        summary = alert_table(
            summarize_reference_conflicts(conflicts),
            title=bq.CONFLICT_SUMMARY_TITLE,
            file_name=f"RQ_업무키_충돌_요약_{code}_{stamp}.csv",
        )
        detail = alert_table(
            conflicts,
            title=bq.CONFLICT_DETAIL_TITLE,
            file_name=f"RQ_업무키_충돌_{code}_{stamp}.csv",
            labels=process_labels(_database()),
        )
        notices.append(
            _notice(
                "warning",
                _plain(
                    f"기준정보 업무 키 충돌 {len(conflicts):,}개 그룹"
                    f"{bq._conflict_cause_note(conflicts)} — 표 「임시처리」 규칙대로 한 행씩 "
                    f"골라 등록했습니다. 규칙: {alarm_table_place(bq.CONFLICT_SUMMARY_TITLE)} · "
                    f"행마다의 값: {alarm_table_place(bq.CONFLICT_DETAIL_TITLE)}"
                ),
                code="SC-04",
                tables=[table for table in (summary, detail) if table is not None],
            )
        )
    notices.extend(_custom_notices(custom, prepared.batch.simulation_code))
    if prepared.blank_cs.dropped:
        notices.append(_notice("warning", _plain(prepared.blank_cs.notice())))
    if prepared.unread_changes:
        notices.append(_notice("warning", _plain(unread_change_notice(prepared.unread_changes))))
    extra = registration_data.extra
    if extra.version is not None:
        if extra.dropped or extra.graduated or extra.failed is not None:
            notices.append(_notice("warning", _plain(extra_report_message(extra))))
        else:
            notices.append(_notice("info", _plain(extra.flash_text())))
    if registration.capacity.stopped:
        notices.append(
            _notice(
                "warning",
                _plain(
                    markdown_examples(
                        registration.capacity.notice(snapshot.revision.revision_no),
                        process_labels(_database()),
                    )
                ),
            )
        )
    return notices


def csv_save_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「CSV 파일로 시나리오 저장」 — 지금 `_save_source_csv_scenario` 와 같은 차례 · 같은 함수."""
    from capa_simulation.api.scenario_mgmt import _forget_rechecks
    from capa_simulation.auth import grades
    from capa_simulation.components.source_csv_registration import SAME_NAME_TEXT
    from capa_simulation.io.source_csv import CHANGED_FILE_TEXT, SourceCsvCoreDataProvider
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import load_global_display_order
    from capa_simulation.scenario_preset_state import full_data_scenario_preset
    from capa_simulation.scenario_registration import (
        load_active_extra_pack,
        save_bigdataquery_scenario,
    )
    from capa_simulation.services.bigdataquery_catalog_view import DEFAULT_REVISION_NAME
    from capa_simulation.services.core_data_pipeline import fetch_registration_dataset
    from capa_simulation.services.source_csv_view import optional_registered_at, source_csv_note

    grades.require("scenario.db_register")
    repository = _repository()
    _registered_codes, names = _registered(repository)
    scenario_name = _text(body, "scenario_name").strip()
    if scenario_name in names:
        raise Refused(409, "same_name", SAME_NAME_TEXT)
    source_name = _text(body, "source_name")
    revision_name = _text(body, "revision_name") or DEFAULT_REVISION_NAME
    note = _text(body, "note")
    missing = [
        label
        for label, value in (
            ("원천 시뮬레이션명", source_name),
            ("저장할 시나리오명", scenario_name),
        )
        if not value.strip()
    ]
    if missing:
        raise Refused(422, "missing_fields", f"필수 칸이 비어 있습니다: {', '.join(missing)}")
    try:
        registered_at = optional_registered_at(_text(body, "registered_at"))
    except ValueError as error:
        raise Refused(422, "bad_registered_at", bootstrap_error_message(error)) from error
    who = _who()
    held = UPLOADS.get(who)
    file_id = _text(body, "file_id")
    code = _text(body, "code")
    if held is None or held.file_id != file_id or not code:
        raise Refused(409, "changed_file", CHANGED_FILE_TEXT)
    database = _database()
    try:
        display_order = load_global_display_order(database).rules
        provider = SourceCsvCoreDataProvider(
            lambda: io.BytesIO(held.data),
            held.summary,
            simulation_name=source_name,
            source_registered_at=registered_at,
        )
        registration_data = fetch_registration_dataset(
            provider, code, display_order, load_active_extra_pack(repository)
        )
        prepared = registration_data.prepared
        # 지금 `capture_full_data_scenario_preset` 은 레거시 확보 · 경고 값만 세션에서 실어 나른다 —
        # 새 세션 기본값과 같은 세션 없는 몸(`full_data_scenario_preset`)을 쓴다.
        preset = full_data_scenario_preset(prepared.reference_tables)
        registration = save_bigdataquery_scenario(
            repository,
            prepared,
            preset,
            scenario_name=scenario_name,
            revision_name=revision_name,
            note=source_csv_note(
                note,
                held.file_name,
                provider.custom_kinds or 0,
                file_hash=held.file_id,
                modified_at=held.modified_at,
            ),
            extra=registration_data.extra,
        )
    except grades.REFUSALS:
        raise
    except BOOTSTRAP_ERRORS as error:
        raise Refused(422, "save_failed", bootstrap_error_message(error)) from error
    _forget_rechecks()
    # 저장했으면 올린 파일을 놓는다(지금 `forget_source_csv` · 올림 칸 새로).
    UPLOADS.drop(who)
    # 새 리비전을 올린다 — 지금 `finish_registration` 의 활성화는 확인 없이 세션 활성 시나리오를
    # 갈아 끼워 저장하지 않은 편집을 버린다. 새 서버도 그 탭의 편집본을 버린다(남기면 화면이 새
    # 리비전으로 바꾼 뒤 편집 화면이 옛 리비전 편집본 때문에 409 에 멈춘다).
    from capa_simulation.api import scenario_save

    discarded = bool(scenario_save.discard()["discarded"])
    snapshot = registration.snapshot
    # 화면은 새 시나리오의 리비전으로 선다 — 그 탭의 「불러올 때 본 최신」 을 적는다.
    _note_loaded(snapshot)
    return _envelope(
        {
            "scenario_id": snapshot.scenario.scenario_id,
            "revision_id": snapshot.revision.revision_id,
            "period": [int(snapshot.preset.start_month), int(snapshot.preset.end_month)],
            "notices": _finish_notices(registration, registration_data),
            "discarded_edit": discarded,
        }
    )


def routes() -> list[Route]:
    """`scenario_mgmt.routes()` 가 함께 싣는 경로(공용 등록 자리에 줄을 더하지 않는다)."""
    return [
        Route("/scenario-mgmt/register", tab_route, methods=["GET"]),
        Route("/scenario-mgmt/register/catalog", _posting(catalog_route), methods=["POST"]),
        Route(
            "/scenario-mgmt/register/catalog/view", _posting(catalog_view_route), methods=["POST"]
        ),
        Route(
            "/scenario-mgmt/register/catalog/pick", _posting(catalog_pick_route), methods=["POST"]
        ),
        Route(
            "/scenario-mgmt/register/catalog/reset",
            _posting(catalog_reset_route),
            methods=["POST"],
        ),
        Route(
            "/scenario-mgmt/register/catalog/drop", _posting(catalog_drop_route), methods=["POST"]
        ),
        Route("/scenario-mgmt/register/db/save", _posting(db_save_route), methods=["POST"]),
        Route("/scenario-mgmt/register/csv/inspect", inspect_route, methods=["POST"]),
        Route("/scenario-mgmt/register/csv/drop", _posting(drop_route), methods=["POST"]),
        Route("/scenario-mgmt/register/csv/save", _posting(csv_save_route), methods=["POST"]),
    ]

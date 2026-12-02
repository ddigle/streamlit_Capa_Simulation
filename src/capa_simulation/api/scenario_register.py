# Purpose: 새 서버 「DB 등록」 탭 창구 — BigDataQuery 상태 · 원천 CSV 올림 · 등록을 낸다.

"""시나리오 관리 › DB 등록 창구(React 판 시험 빌드 — 결정 1 · 4 · 7 · 9).

지금 화면(`components/bigdataquery_registration.py` · `components/source_csv_registration.py`)은
원천 종류 단추(`DB 조회 · CSV 파일`)로 두 길을 가른다. 새 서버는 **같은 판정 · 저장 함수**를 부른다.

- **탭 값**(`GET /scenario-mgmt/register`): 원천 종류 · 칸 글 · 잠금 풍선과 BigDataQuery 설정 상태
  알림 `AD-04`(지금 `_report_configuration` 을 그대로 불러 표지만 받는다 — `alert_capture`).
  부대공정 판 칩.
- **DB 조회 길**: 「시뮬레이션 코드 조회」(`POST …/catalog`)는 지금 `_run_catalog_query` 와 같은
  `fetch_simulation_catalog` 를 부르고, 실패하면 지금 화면의 거부 글(`diagnostic_message`)을 곁
  거부로 준다. 고른 행 · 상세 조회 · DB 저장은 사내 BigDataQuery 가 있어야 도는 길이라 이 시험
  빌드(합성 표본 — BigDataQuery 없음)에는 짓지 않았다(저장 단추는 지금 화면과 같은 까닭 풍선으로
  잠긴다).
- **CSV 파일 길**: 올림(`POST …/csv/inspect`, 본문 = 파일 바이트)은 지금 `_sync_upload` 처럼 한 번
  흘려 읽어 요약(`summarize_source_csv`)하고, 바이트는 그 탭의 올림 칸 하나(사람 · 탭마다 한 벌 —
  지금 업로드 관리자가 세션마다 쥔 한 벌과 같은 꼴)에 든다. 저장(`POST …/csv/save`)은 지금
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
from dataclasses import dataclass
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
    _notice,
    _plain,
    _posting,
    _refusal,
    _repository,
    _text,
)

if TYPE_CHECKING:
    from capa_simulation.io.source_csv import SourceCsvSummary
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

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
    """그 탭이 올린 원천 CSV 한 벌 — 파일 id(바이트 sha256) · 이름 · 바이트 · 요약."""

    file_id: str
    file_name: str
    data: bytes
    summary: SourceCsvSummary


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


def tab_texts(config: Mapping[str, Any]) -> dict[str, Any]:
    """칸 글 · 풍선 · 잠금 까닭 — 지금 두 길의 상수 그대로(결정 4)."""
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components import source_csv_registration as sc
    from capa_simulation.services.bigdataquery_catalog_view import (
        DEFAULT_REVISION_NAME,
        UNSAVABLE_REASON,
    )
    from capa_simulation.services.source_csv_view import REGISTERED_AT_FIELD_ERROR

    problem = config["custom_problem"]
    if not config["detail_ready"]:
        save_locked: str | None = bq.DETAIL_LOCKED_HELP
    elif problem is not None:
        save_locked = bq._custom_locked_help_for_viewer(problem)
    else:
        # 사내 BigDataQuery 가 다 선 회차 — 이 판은 DB 목록 고르기 · 상세 조회 저장을 짓지 않아 고를
        # 행이 없다는 까닭(지금 CSV 길의 같은 낱말)으로 잠근다(시험 빌드 가정).
        save_locked = sc.NO_PICK_HELP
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
            "empty": "조회한 시뮬레이션 코드 목록이 없습니다.",
            "detail_label": "상세 조회 기간",
            "detail_help": bq.DETAIL_WINDOW_HELP,
            "detail_empty": "비어 있음",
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
    held = UPLOADS.get(_who())
    return _envelope(
        {
            "meta": app.served_meta(),
            "blocks": {ALERTS_BLOCK: {"items": tab_alerts(config)}},
            "texts": tab_texts(config),
            "extra_chip": _extra_chip(repository),
            "held": None if held is None else inspect_payload(repository, held),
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


def catalog_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「시뮬레이션 코드 조회」 — 지금 `_submitted_window` · `_run_catalog_query` 와 같은 판정 ·
    함수."""
    from capa_simulation.auth import grades
    from capa_simulation.components.grade_hooks import diagnostic_message
    from capa_simulation.io.bigdataquery_catalog import fetch_simulation_catalog
    from capa_simulation.io.company_bigdataquery_adapter import QueryWindow
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.bigdataquery_catalog_view import normalize_catalog

    grades.require("scenario.db_register")
    start = _day(body.get("start"), "start")
    end = _day(body.get("end"), "end")
    if start > end:
        raise Refused(422, "bad_window", "시작일은 종료일보다 늦을 수 없습니다.")
    window = QueryWindow(start_date=start, end_date=end)
    try:
        frame = fetch_simulation_catalog(window)
        catalog = normalize_catalog(frame)
    except BOOTSTRAP_ERRORS as error:
        raise Refused(
            502, "catalog_failed", diagnostic_message(bootstrap_error_message(error))
        ) from error
    return _envelope({"caption": f"{window.label()} · 코드·PLAN 기준 {len(catalog):,}건"})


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
    """올림 — 본문 = 파일 바이트(질의 `name` = 파일 이름). 못 읽으면 `refusal`(올림 칸 아래 거부 한
    줄)."""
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
    who = _who()

    def run(_request: Request) -> Response:
        from capa_simulation.auth import grades
        from capa_simulation.io.source_csv import SourceCsvError, summarize_source_csv
        from capa_simulation.page_bootstrap import bootstrap_error_message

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
        held = Held(file_id=file_id, file_name=name, data=data, summary=summary)
        UPLOADS.put(who, held)
        return _envelope(inspect_payload(_repository(), held))

    answer: Response = await run_in_threadpool(_handled(run), request)
    return answer


def drop_route(request: Request, body: Mapping[str, Any]) -> Response:
    """올린 파일을 놓는다 — 길을 바꾸거나 칸의 × 로 지운 때(지금 `forget_source_csv`)."""
    return _envelope({"dropped": UPLOADS.drop(_who())})


def _finish_notices(registration: Any, registration_data: Any) -> list[dict[str, Any]]:
    """저장 뒤 알림 — 지금 `finish_registration` 이 담는 성공 · 경고와 같은 글 · 차례(활성화 · 목록
    따라감은 브라우저 몫). CUSTOM 대조는 CSV 길에 없다(`custom_check` None)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components import bigdataquery_registration as bq
    from capa_simulation.components.extra_process_notice import extra_report_message
    from capa_simulation.components.state_alerts import alarm_table_place, alert_table
    from capa_simulation.components.stop_examples import markdown_examples
    from capa_simulation.korea_time import KST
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
    if prepared.blank_cs.dropped:
        notices.append(_notice("warning", _plain(prepared.blank_cs.notice())))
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
            note=source_csv_note(note, held.file_name, provider.custom_kinds or 0),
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
        Route("/scenario-mgmt/register/csv/inspect", inspect_route, methods=["POST"]),
        Route("/scenario-mgmt/register/csv/drop", _posting(drop_route), methods=["POST"]),
        Route("/scenario-mgmt/register/csv/save", _posting(csv_save_route), methods=["POST"]),
    ]

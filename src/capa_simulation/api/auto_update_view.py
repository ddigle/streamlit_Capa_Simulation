# Purpose: 새 서버 「자동 갱신」 탭 창구 — 지금 상태 · 설정 · 지금 실행 · 기록을 낸다.

"""시나리오 관리 › 자동 갱신 창구(React 판 시험 빌드 — 결정 1 · 4 · 7 · 9).

지금 화면(`components/auto_official_update_tab.py`)과 **같은 함수 · 상수**를 부른다.

- **탭 값**(`GET /scenario-mgmt/auto-update`): 「지금 상태」 값 줄(예약 · 다음 실행 · 현재 공식버전
  — 지금 `_render_status` 와 같은 갈래), 상태 알림 `AU-01` · `AU-02`(지금 `_report_scheduler` 를
  그대로 불러 표지만 받는다), 「설정」 칸 값 · 공용 버전 줄 · 풍선, 실행 기록 · off 공정 · 설정 변경
  기록 표(지금 `run_history_frame` · `off_process_frame` · `setting_history_frame`). 관리자부터(지금
  탭이 숨는 등급이면 403).
- **설정 저장**(`POST …/settings`): 지금 `_render_settings_form` 의 제출 몫과 같은 차례 — 개발자만 ·
  편집을 시작할 때 본 version 대조(`expected_version` — 남의 저장이면 거절) · 바뀐 것 없음 · 켤 때
  현재 공식버전 주차 확인 · `replace_auto_official_update_settings`. 글은 지금 상수 ·
  `describe_config_change`.
- **지금 실행**(`POST …/run`): 지금 `_render_run_now` 와 같이 주차를 먼저 보고
  `run_auto_official_update` (수동 회차 · 회차 표 · 발행 뒤 판정 기준 캐시 비움)를 돌린 뒤 결과
  글(`_run_result_text` · `markdown_examples`)과 발행 회차의 소요대수 밖 수요 경고(목록 관리
  「점검」 칸 대상)를 준다. 감사 한 줄은 지금 화면과 같다. 회차는 요청 안에서 끝까지 돈다(지금
  화면도 그 회차에서 돈다 — 끊긴 회차를 기록에서 찾는 몫은 요청이 끊기지 않아 없다).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, time
from typing import TYPE_CHECKING, Any, Final
from uuid import uuid4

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
from capa_simulation.api.write_gate import tab_wrote

if TYPE_CHECKING:
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

VIEW: Final = "scenario_management"
TAB: Final = "자동 갱신"
ALERTS_BLOCK: Final = f"{VIEW}@{TAB}/alerts"
# 설정 칸 풍선 글 — 지금 탭 칸의 help= 글 그대로(Markdown — `**미만**` 은 굵게 보인다).
SETTINGS_HELPS: Final = {
    "time": "PC 시계(OS 시각) 기준입니다. 매일 이 시각에 한 번 돕니다.",
    "keyword": "시뮬레이션명에 이 글자(대소문자 무시)와 주차(W##)가 함께 있는 코드만 받습니다.",
    "threshold": (
        "리비전 전체 기간에서 한 달이라도 원 확보율(가용 ÷ 소요)이 이 값 **미만**인 공정을 공정 "
        "필터에서 끕니다. 같으면 남깁니다. 소요가 0 인 달과 소요는 있는데 가용이 0 인 달(그 달 "
        "미적용 — HOME B/N 과 같음)은 보지 않습니다."
    ),
    "changed_by": "이름을 적으면 설정 변경 기록에 남습니다.",
}


def _wall_clock() -> datetime:
    """예약 판정의 벽시계 — 지금 화면 `render_auto_official_update(clock=datetime.now)` 와 같은
    기준(한 자리)."""
    return datetime.now()


def _gate_view() -> Response | None:
    """탭을 볼 수 있는 등급(관리자부터)이 아니면 403 봉투 — 막힌 읽기도 감사 한 줄(`read_gate` — 끝
    검토 R6. 지금 탭은 그 등급에게 숨으므로 주소 · 기억된 값으로 부른 때만 선다)."""
    from capa_simulation.api import read_gate
    from capa_simulation.auth import grades

    if not read_gate.refused("auto_update.view"):
        return None
    return _refusal(403, "grade", grades.refusal_text("auto_update.view"))


# --------------------------------------------------------------------------- 지금 상태
def status_payload(
    repository: DuckDBScenarioRepository, settings: Any, now: datetime
) -> dict[str, Any]:
    """「지금 상태」 값 줄 — 지금 `_render_status` 와 같은 갈래 · 글(마크다운 꼴은 평문 + 색
    표지로)."""
    from capa_simulation.auto_official_update_runner import current_official_baseline
    from capa_simulation.auto_update_scheduler import (
        ENV_VAR,
        running_scheduler,
        scheduler_opted_in,
    )
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.components.grade_hooks import diagnostic_message
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.auto_official_update import (
        MissingOfficialWeek,
        missing_official_message,
        scheduled_run_key,
    )

    config = settings.config
    scheduler = running_scheduler()
    ticked = scheduler.status() if scheduler is not None else None
    stall = tab.scheduler_stall_message(ticked, now) if ticked is not None else None
    missing_thread = scheduler is None and scheduler_opted_in()
    lines: list[dict[str, Any]] = []
    caption: str | None = None
    if scheduler is not None and ticked is not None:
        lines.append(
            {"label": "예약", "value": "켜짐"}
            if stall is None
            else {"label": "예약", "value": "켜짐 · 멈춘 것 같음", "tone": "orange"}
        )
        parts = [
            f"배경 확인 {ticked.tick_seconds:.0f}초마다",
            f"시작 {format(ticked.started_at, tab.DATETIME_FORMAT)}",
        ]
        if ticked.last_tick_at is not None and ticked.last_outcome is not None:
            last = ticked.last_outcome
            detail = f" — {diagnostic_message(last.message)}" if last.message else ""
            parts.append(
                f"마지막 확인 {format(ticked.last_tick_at, '%Y-%m-%d %H:%M:%S')} "
                f"{last.label}{detail}"
            )
        if ticked.pending_day is not None:
            parts.append(f"{ticked.pending_day.isoformat()} 회차를 다시 시도하는 중")
        caption = _plain(" · ".join(parts))
        try:
            claimed = repository.auto_official_update_run_key_exists(scheduled_run_key(now.date()))
        except BOOTSTRAP_ERRORS:
            claimed = False
        lines.append(
            {"label": "다음 실행", "value": tab.next_run_line(config, now, claimed_today=claimed)}
        )
    elif missing_thread:
        lines.append(
            {
                "label": "예약",
                "value": "스레드 없음",
                "tone": "red",
                "tail": f" — 실행 줄은 허락했습니다({ENV_VAR}=1).",
            }
        )
    else:
        lines.append(
            {
                "label": "예약",
                "value": "이 서버에서는 꺼짐",
                "help": (
                    f"실행 줄에 {ENV_VAR}=1 을 더해 앱을 띄워야 지정 시각에 돕니다. "
                    "「지금 실행」은 이 서버에서도 됩니다."
                ),
            }
        )
    error: str | None = None
    try:
        baseline = current_official_baseline(repository)
    except MissingOfficialWeek as exc:
        message = bootstrap_error_message(exc)
        if str(exc) == missing_official_message():
            lines.append({"label": "현재 공식버전", "value": "없음", "help": message})
        elif config.enabled:
            error = message
        else:
            lines.append(
                {"label": "현재 공식버전", "value": "주차 없음", "tone": "red", "help": message}
            )
    except BOOTSTRAP_ERRORS as exc:
        error = "현재 공식버전을 읽지 못했습니다: " + bootstrap_error_message(exc)
    else:
        lines.append(
            {
                "label": "현재 공식버전",
                "value": f"{baseline.label} · {baseline.release_name} "
                f"({baseline.week_source}에서 읽은 주차)",
            }
        )
    return {"lines": lines, "caption": caption, "error": error}


def tab_alerts(now: datetime) -> list[dict[str, Any]]:
    """`AU-01` · `AU-02` — 지금 `_report_scheduler` 를 그대로 불러 표지만 받는다(그리지 않는다)."""
    from capa_simulation.api.alert_capture import captured
    from capa_simulation.auto_update_scheduler import running_scheduler, scheduler_opted_in
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.components.scenario_management_tabs import AUTO_UPDATE_TAB_NAME

    scheduler = running_scheduler()
    ticked = scheduler.status() if scheduler is not None else None
    stall = tab.scheduler_stall_message(ticked, now) if ticked is not None else None
    with captured("시나리오 관리", "scenario_management") as bucket:
        tab._report_scheduler(
            ticked,
            stall,
            missing_thread=scheduler is None and scheduler_opted_in(),
            tab=AUTO_UPDATE_TAB_NAME,
        )
    return bucket


# --------------------------------------------------------------------------- 설정 · 기록
def _time_text(value: time) -> str:
    return value.strftime("%H:%M")


def settings_payload(settings: Any) -> dict[str, Any]:
    """「설정」 칸 — 공용 버전 줄 · 칸 값 · 풍선 · 상한 · 값만 보는 등급."""
    from capa_simulation.auth import request_context
    from capa_simulation.auto_update_scheduler import ENV_VAR
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.components.profile_caption import profile_version_caption
    from capa_simulation.services.auto_official_update import (
        DEFAULT_CONFIG,
        MAX_KEYWORD_LENGTH,
        MAX_THRESHOLD,
        MIN_THRESHOLD,
    )

    config = settings.config
    return {
        "version": int(settings.version),
        "version_line": _plain(
            profile_version_caption(
                settings,
                empty=f"아직 저장하지 않아 기본값({tab._config_line(DEFAULT_CONFIG)})을 씁니다",
            )
        ),
        "read_only": not request_context.screen_allowed("auto_update.edit"),
        "config": {
            "enabled": bool(config.enabled),
            "check_time": _time_text(config.check_time),
            "keyword": str(config.keyword),
            "threshold_percent": round(float(config.threshold) * 100, 4),
        },
        "limits": {
            "keyword": MAX_KEYWORD_LENGTH,
            "min": MIN_THRESHOLD * 100,
            "max": MAX_THRESHOLD * 100,
        },
        "helps": {
            **SETTINGS_HELPS,
            # 지금 st.toggle(help=) 글 그대로(Markdown — 환경변수는 `코드`).
            "enabled": (
                "켜 두면 매일 확인 시각에 새 코드를 받아 등록·판정하고 공식버전으로 지정합니다. "
                f"실행 줄에 `{ENV_VAR}=1` 이 있는 앱에서만 돕니다."
            ),
        },
    }


def _table(
    frame: Any, widths: Mapping[str, int] | None = None, helps: Mapping[str, str] | None = None
) -> dict[str, Any]:
    from capa_simulation.api.scenario_mgmt import _cell_text

    columns = []
    for name in frame.columns:
        column: dict[str, Any] = {"name": str(name), "label": str(name)}
        if widths and name in widths:
            column["px"] = widths[name]
        if helps and name in helps:
            column["help"] = helps[name]
        columns.append(column)
    rows = [
        [{"value": _cell_text(value), "text": _cell_text(value)} for value in row]
        for row in frame.itertuples(index=False)
    ]
    from capa_simulation.api.table_csv import offer

    # 표 도구 막대 CSV — 지금 탭이 `st.dataframe` 에 넘기는 프레임.
    return offer({"columns": columns, "rows": rows}, frame)


def history_payload(repository: DuckDBScenarioRepository) -> dict[str, Any]:
    """실행 기록 · off 공정 · 설정 변경 기록 — 지금 표 함수 그대로(사유는 개발자가 아니면 화면 공용
    꼴)."""
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.components.grade_hooks import diagnostic_message

    runs = repository.list_auto_official_update_runs(limit=tab.RUN_HISTORY_LIMIT)
    exclusions = repository.list_auto_official_update_exclusions(
        run_ids=[run.run_id for run in runs]
    )
    changes = repository.list_auto_official_update_setting_changes(limit=tab.SETTING_HISTORY_LIMIT)
    labels = process_labels(_database())
    runs_table: dict[str, Any] | None = None
    if runs:
        frame = tab.run_history_frame(runs, exclusions, labels)
        frame["사유"] = frame["사유"].map(diagnostic_message)
        runs_table = _table(
            frame,
            widths={"경고": tab.RUN_WARNING_WIDTH_PX, "받은 코드": tab.RUN_RECEIVED_WIDTH_PX},
            helps={"사유": tab.RUN_REASON_HELP},
        )
    offs = tab.off_process_frame(runs, exclusions, labels)
    return {
        "runs": runs_table,
        "runs_caption": f"최근 {tab.RUN_HISTORY_LIMIT}회차까지 · 최근 것이 위",
        "runs_empty": "아직 돈 회차가 없습니다.",
        "off": {
            "label": f"off 공정 목록 · {len(offs):,}건",
            "table": None if offs.empty else _table(offs),
            "empty": "off 한 공정이 없습니다.",
        },
        "changes": None if not changes else _table(tab.setting_history_frame(changes)),
        "changes_empty": "아직 설정을 바꾼 적이 없습니다.",
    }


@_handled
def tab_route(request: Request) -> Response:
    """「자동 갱신」 탭 값. 예약 「스레드 없음」 을 읽기 전에 지금 앱 회차의 차례대로 부트스트랩을
    거치고, 지난 뒤에만 예약을 (없을 때만) 세운다(`calc_entry._ensure_bootstrapped` 끝의
    `auto_update_boot`) — 탭 값이 계산 요청보다 먼저 와도 같은 답이다. 부트스트랩이 넘어지면 예약을
    세우지 않고 그 오류가 이 창구의 거절 갈래(`_handled` — 저장소 준비 오류는 503)로 간다(지금 앱은
    부트스트랩이 넘어지면 시작 실패 판에서 멈춰 탭도 예약도 서지 않는다). 등급 밖 사람은 부트스트랩
    없이 먼저 403 — 막힌 읽기는 감사 한 줄(`read_gate`)만 남긴다."""
    from capa_simulation.api import app, calc_entry
    from capa_simulation.auth import request_context
    from capa_simulation.components.auto_official_update_tab import RUN_NOW_HELP

    refused = _gate_view()
    if refused is not None:
        return refused
    calc_entry._ensure_bootstrapped(_database())
    repository = _repository()
    settings = repository.load_auto_official_update_settings()
    now = _wall_clock()
    return _envelope(
        {
            "meta": app.served_meta(),
            "blocks": {ALERTS_BLOCK: {"items": tab_alerts(now)}},
            "status": status_payload(repository, settings, now),
            "settings": settings_payload(settings),
            "run": {
                "can": request_context.screen_allowed("auto_update.edit"),
                "help": _plain(RUN_NOW_HELP),
            },
            "history": history_payload(repository),
        }
    )


# --------------------------------------------------------------------------- 쓰기
def _parse_time(raw: str) -> time:
    try:
        hour, minute = (int(part) for part in raw.split(":")[:2])
        return time(hour, minute)
    except (ValueError, TypeError) as error:
        raise Refused(422, "bad_check_time", "확인 시각은 HH:MM 꼴이어야 합니다.") from error


def settings_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「설정 저장」 — 지금 `_render_settings_form` 제출 몫과 같은 차례 · 글."""
    from capa_simulation.auth import grades
    from capa_simulation.auto_official_update_runner import current_official_baseline
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.auto_official_update_store import (
        AutoOfficialUpdateSettingsConflict,
    )
    from capa_simulation.services.auto_official_update import (
        AutoUpdateConfig,
        MissingOfficialWeek,
        describe_config_change,
    )

    grades.require("auto_update.edit")
    expected = body.get("expected_version")
    if isinstance(expected, bool) or not isinstance(expected, int):
        from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE

        raise Refused(409, "seen_missing", _plain(SEEN_MISSING_MESSAGE))
    repository = _repository()
    settings = repository.load_auto_official_update_settings()
    config = settings.config
    threshold = body.get("threshold_percent")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise Refused(422, "bad_threshold", "기준 확보율은 수여야 합니다.")
    try:
        updated = AutoUpdateConfig(
            enabled=bool(body.get("enabled")),
            check_time=_parse_time(_text(body, "check_time")),
            keyword=_text(body, "keyword"),
            threshold=round(float(threshold), 4) / 100,
        )
    except ValueError as error:
        raise Refused(422, "bad_settings", bootstrap_error_message(error)) from error
    if updated == config and expected == settings.version:
        return _envelope(
            {"saved": False, "notice": _notice("info", _plain(tab.SETTINGS_UNCHANGED_MESSAGE))}
        )
    if updated.enabled and not config.enabled:
        try:
            current_official_baseline(repository)
        except MissingOfficialWeek as error:
            raise Refused(409, "missing_week", bootstrap_error_message(error)) from error
        except BOOTSTRAP_ERRORS as error:
            raise Refused(503, "store_unavailable", bootstrap_error_message(error)) from error
    try:
        saved = repository.replace_auto_official_update_settings(
            updated,
            expected_version=expected,
            changed_by=_text(body, "changed_by"),
            source=tab.SETTINGS_SOURCE,
        )
        tab_wrote()
    except AutoOfficialUpdateSettingsConflict as error:
        raise Refused(409, "settings_conflict", _plain(bootstrap_error_message(error))) from error
    message = f"{tab.SETTINGS_SAVED_PREFIX} — {describe_config_change(config, updated)}"
    return _envelope(
        {
            "saved": True,
            "version": int(saved.version),
            "notice": _notice("success", _plain(message)),
        }
    )


def run_route(request: Request, body: Mapping[str, Any]) -> Response:
    """「지금 실행」 — 지금 `_render_run_now` · `_hold_run_result` 와 같은 판정 · 함수 · 글."""
    from capa_simulation.api.scenario_mgmt import _forget_rechecks
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.auth import grades
    from capa_simulation.auto_official_update_runner import (
        current_official_baseline,
        run_auto_official_update,
        split_published_reason,
    )
    from capa_simulation.components import auto_official_update_tab as tab
    from capa_simulation.components.required_exclusion_notice import REQUIRED_TAB_GOTO
    from capa_simulation.components.stop_examples import markdown_examples
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import clear_global_securement_threshold_cache
    from capa_simulation.services.auto_official_update import (
        STATUS_PUBLISHED,
        TRIGGER_MANUAL,
        MissingOfficialWeek,
    )

    grades.require("auto_update.edit")
    repository = _repository()
    try:
        current_official_baseline(repository)
    except MissingOfficialWeek as error:
        raise Refused(409, "missing_week", bootstrap_error_message(error)) from error
    try:
        result = run_auto_official_update(
            repository,
            trigger=TRIGGER_MANUAL,
            after_publish=clear_global_securement_threshold_cache,
            manual_token=uuid4().hex[:12],
        )
        tab_wrote()
    except BOOTSTRAP_ERRORS as error:
        audit_recorder.record("admin_auto_update_run", out="fail", det={"status": "error"})
        raise Refused(500, "run_failed", bootstrap_error_message(error)) from error
    _forget_rechecks()
    run = result.run
    if run is None:
        audit_recorder.record("admin_auto_update_run", out="fail", det={"status": "not_run"})
        reason = result.not_run_reason or "회차를 잡지 못했습니다."
        return _envelope({"notices": [_notice("warning", _plain(reason), place="beside")]})
    audit_recorder.record(
        "admin_auto_update_run", det={"run_id": run.run_id, "status": str(run.status)}
    )
    reason, warning = run.reason or "", ""
    if run.status == STATUS_PUBLISHED:
        reason, warning = split_published_reason(reason)
    kind, _icon = tab._RUN_RESULT_STYLES.get(run.status, ("info", None))
    text = markdown_examples(tab._run_result_text(run, reason), process_labels(_database()))
    notices = [
        _notice(kind, _plain(text), **({"place": "beside"} if kind in ("warning", "error") else {}))
    ]
    if warning:
        notices.append(
            _notice(
                "warning",
                _plain(warning),
                goto=list(REQUIRED_TAB_GOTO),
                target=[run.created_scenario_id, run.filtered_revision_id]
                if run.created_scenario_id and run.filtered_revision_id
                else None,
            )
        )
    return _envelope({"notices": notices, "status": str(run.status)})


def routes() -> list[Route]:
    """`scenario_mgmt.routes()` 가 함께 싣는 경로(공용 등록 자리에 줄을 더하지 않는다)."""
    return [
        Route("/scenario-mgmt/auto-update", tab_route, methods=["GET"]),
        Route("/scenario-mgmt/auto-update/settings", _posting(settings_route), methods=["POST"]),
        Route("/scenario-mgmt/auto-update/run", _posting(run_route), methods=["POST"]),
    ]

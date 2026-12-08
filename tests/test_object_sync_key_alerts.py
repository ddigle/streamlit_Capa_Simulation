# Purpose: 올리기 거절이 이어질 때의 키 만료 의심 · 키 기한 알림과 시작 점검 줄 · SY-02 글을 지킨다.

"""`components/object_sync_status.py` — 키 만료 의심(`SY-07`) · 키 기한(`SY-08`) · `SY-02` 전문.

- 올리기 실패 갈래가 「저장소가 거절」 로 이어지면(`SY-02` 가 그 갈래로 섰을 때) 개발자에게만 키
  만료 의심과 표를 고치기 전 할 차례가 선다. 다른 갈래 · 일반 사용자에게는 서지 않는다.
- `SY-02` 전문은 CI/CD 와 함께 C-DEP 환경변수 표를 고쳐도 pod 가 다시 떠 그 저장이 사라진다고
  말한다.
- 키 기한 칸(`CAPA_S3_KEY_EXPIRES` — KST `YYYY-MM-DD`)을 적으면 7일 전부터(지난 뒤도) 개발자에게
  남은 날이 서고, Admin 「서버 시작 점검」 의 「S3 키 기한」 줄이 같은 판정을 지금 환경에서 읽는다.
  꼴이 틀리면 그 줄만 「실패」(`AD-01`)이고 값은 어디에도 실리지 않는다.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
from alert_marks import active_state, states
from streamlit.testing.v1 import AppTest

import capa_simulation.settings as settings
from capa_simulation import alerts, object_sync_worker, sync_boot
from capa_simulation.auth import names as sso_names
from capa_simulation.components import container_start_check, object_sync_status
from capa_simulation.components.container_start_check import (
    CUSTOM_TABLE_STEP_LABEL,
    live_failed_steps,
    start_verdict,
)
from capa_simulation.components.memory_diagnostic import MEMORY_LIMIT_STEP_LABEL
from capa_simulation.components.object_sync_status import (
    KEY_EXPIRY_STEP_LABEL,
    KEY_EXPIRY_WARNING_DAYS,
    KeyExpiry,
    key_expiry,
    key_expiry_alert,
    key_expiry_step,
)
from capa_simulation.io.container_start_report import read_container_start_report
from capa_simulation.io.object_storage import KEY_EXPIRES_ENV, SETTINGS_ENVIRONMENT
from capa_simulation.korea_time import KST
from capa_simulation.object_sync_worker import WorkerStatus
from capa_simulation.persistence import sync_state
from capa_simulation.services.object_storage_manifest import (
    FAILURE_DENIED,
    FAILURE_LABELS,
    FAILURE_WORKER_ABSENT,
)
from capa_simulation.sync_boot import SyncBoot

ALERTS = """
from capa_simulation.components.object_sync_status import render_object_sync_alerts

render_object_sync_alerts()
"""


@pytest.fixture(autouse=True)
def _isolated() -> Iterator[None]:
    sync_state.clear_all()
    sync_boot.forget_boot_result()
    yield
    sync_state.clear_all()
    sync_boot.forget_boot_result()


def _managed(monkeypatch: pytest.MonkeyPatch) -> None:
    decided = SyncBoot(True, None, None, False, ())
    monkeypatch.setattr(sync_boot, "_boot", lambda: decided)


def _worker(monkeypatch: pytest.MonkeyPatch, **values: object) -> None:
    idle = WorkerStatus(alive=True, phase=object_sync_worker.PHASE_IDLE, last_tick=time.monotonic())
    status = replace(idle, **values)  # type: ignore[arg-type]
    monkeypatch.setattr(object_sync_worker, "current_status", lambda: status)


def _view(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> None:
    monkeypatch.setattr(object_sync_status, "developer_alerts_visible", lambda: admin)


def _registry_fallback(code: str) -> tuple[str, str]:
    """글을 주지 않은 표지의 (짧은 글, 전문) — 등록부 이름(`alerts._base` 의 떨어지는 자리). 개발자
    몫 알림의 해소 표지는 이 꼴이어야 한다(`tests/test_admin_alert_resolved_markers.py` 와 같은
    그물)."""
    entry = alerts.spec(code)
    full = entry.full or entry.short or entry.title
    return alerts.short_text(entry.short or full), full


def _denied(monkeypatch: pytest.MonkeyPatch, *, failures: int = 3) -> None:
    _worker(
        monkeypatch,
        failures=failures,
        failure_kind=FAILURE_DENIED,
        last_success_utc="2026-12-01T15:04:59Z",
    )


def test_the_code_is_a_registered_state_for_action() -> None:
    spec = alerts.REGISTRY[object_sync_status.KEY_DENIED_CODE]
    assert (spec.kind, spec.level) == ("state", "action")
    assert len(object_sync_status.KEY_DENIED_SHORT) <= alerts.SHORT_LIMIT


def test_denials_that_keep_coming_raise_the_key_alert_for_the_admin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """세 번 이어진 「저장소가 거절」 — `SY-02` 는 그 갈래로, `SY-07` 은 키 만료 의심과 표를 고치기
    전 할 차례로 선다. 마지막 올림은 KST 분까지이고 「그 화면으로」 는 Admin 「DB 동기화」
    펼침이다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch)

    app = AppTest.from_string(ALERTS).run()

    assert not list(app.exception), [element.message for element in app.exception]
    overdue = active_state(app, "SY-02")
    assert overdue is not None
    assert overdue["short"] == f"저장이 정본에 올라가지 못함 — {FAILURE_LABELS[FAILURE_DENIED]}"
    note = active_state(app, object_sync_status.KEY_DENIED_CODE)
    assert note is not None
    assert note["short"] == "키 만료 의심 — 표를 고치기 전 할 차례"
    full = str(note["full"])
    assert "어느 칸이든 고치면 pod 가 다시 떠" in full
    assert "마지막 올림(2026-12-02 00:04)" in full
    assert "사본 받기로 먼저 시험" in full
    assert note["href"] == "admin_area"
    assert note["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND


def test_fewer_denials_or_another_kind_do_not_raise_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """「이어지면」 은 `SY-02` 의 문턱(세 번 · 5분)이다 — 한 번의 거절이나 다른 갈래의 실패에는 서지
    않는다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch, failures=1)

    app = AppTest.from_string(ALERTS).run()
    assert active_state(app, "SY-02") is None
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None

    _worker(monkeypatch, failures=3, failure_kind="unreachable")
    app.run()
    assert active_state(app, "SY-02") is not None
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None


def test_the_key_alert_clears_once_an_upload_goes_through(monkeypatch: pytest.MonkeyPatch) -> None:
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch)
    app = AppTest.from_string(ALERTS).run()
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is not None

    _worker(monkeypatch, last_success_utc="2026-12-02T01:00:00Z")
    app.run()

    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None
    [*_, last] = states(app, object_sync_status.KEY_DENIED_CODE)
    assert last["active"] is False


def test_a_user_gets_no_key_alert_and_no_admin_words(monkeypatch: pytest.MonkeyPatch) -> None:
    """일반 사용자는 할 일이 없다 — 같은 수의 표지(해소)이고 표 · 키 낱말이 실리지 않는다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=False)
    _denied(monkeypatch)

    app = AppTest.from_string(ALERTS).run()

    [note] = states(app, object_sync_status.KEY_DENIED_CODE)
    assert note["active"] is False
    code = object_sync_status.KEY_DENIED_CODE
    assert (note["short"], note["full"]) == _registry_fallback(code)
    overdue = active_state(app, "SY-02")
    assert overdue is not None
    assert "서버 설정을 바꾸면 그 저장은 사라집니다" in str(overdue["full"])
    assert "C-DEP" not in str(overdue["full"])


def test_the_overdue_text_says_editing_the_table_also_drops_the_saves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`SY-02` 개발자 전문 — CI/CD 만이 아니라 환경변수 표를 고쳐도 pod 가 다시 떠 그 저장이
    사라진다."""
    text = object_sync_status._overdue_full(FAILURE_DENIED, admin=True)
    assert "CI/CD 를 누르거나 C-DEP 환경변수 표를 고치면" in text
    assert "어느 칸이든 pod 가 다시 뜸" in text
    absent = object_sync_status._overdue_full(FAILURE_WORKER_ABSENT, admin=True)
    assert absent.endswith(object_sync_status.WORKER_ABSENT_LINE)


# --------------------------------------------------------------------------- 키 기한(`SY-08`)
TODAY = date(2026, 12, 8)
# 틀린 꼴 — 전각 숫자 · 다른 구분자 · 붙여 씀 · 없는 날 · 칸을 잘못 붙여 넣은 키 꼴 합성 값.
MALFORMED = (
    "２０２６-12-10",
    "2026/12/10",
    "20261210",
    "2026-13-01",
    "2026-12-1",
    "DEMOKEY0123456789",
)


def _kst_today() -> date:
    return datetime.now(KST).date()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("   ", None),
        ("2026-12-15", KeyExpiry(date(2026, 12, 15), 7)),
        ("  2026-12-08 ", KeyExpiry(date(2026, 12, 8), 0)),
        ("2026-12-05", KeyExpiry(date(2026, 12, 5), -3)),
        *((value, KeyExpiry(None, None)) for value in MALFORMED),
    ],
)
def test_the_expiry_is_read_as_a_kst_day_in_plain_digits(
    value: str | None, expected: KeyExpiry | None
) -> None:
    environ = {} if value is None else {KEY_EXPIRES_ENV: value}
    assert key_expiry(environ, today=TODAY) == expected


def test_the_variable_is_cleared_for_tests_and_reaches_the_app() -> None:
    """칸은 오브젝트 스토리지 설정 환경변수 묶음에 들어 시험마다 지워지고(사내 PC 창의 값을 읽지
    않게), 비밀이 아니라 시작 스크립트가 앱 환경에서 빼지 않는다."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import container_start

    assert KEY_EXPIRES_ENV == "CAPA_S3_KEY_EXPIRES"
    assert KEY_EXPIRES_ENV in SETTINGS_ENVIRONMENT
    environ = {KEY_EXPIRES_ENV: "2027-03-31"}
    mark = {sso_names.ENV_CDEP_CONTAINER: sso_names.CDEP_CONTAINER_VALUE}
    assert container_start.app_environment(environ) == {**environ, **mark}


@pytest.mark.parametrize(
    ("value", "status", "reason"),
    [
        (None, "건너뜀", f"{KEY_EXPIRES_ENV} 없음 — 키 기한을 보지 않음"),
        ("2027-03-31", "정상", "기한 2027-03-31 · 남은 날 113일"),
        ("2026-12-10", "정상", "기한 2026-12-10 · 남은 날 2일"),
        ("2026-12-08", "정상", "기한 2026-12-08 · 오늘 만료"),
        ("2026-12-01", "정상", "기한 2026-12-01 · 만료 7일 지남"),
        *(
            (value, "실패", f"{KEY_EXPIRES_ENV} 꼴이 틀림(YYYY-MM-DD) — 키 기한을 보지 않음")
            for value in MALFORMED
        ),
    ],
)
def test_the_start_row_names_the_day_and_the_days_left(
    value: str | None, status: str, reason: str
) -> None:
    """기한이 가까워도 · 지나도 「정상」 이다(알림은 `SY-08` 몫 — 실패면 `AD-01` 이 「표를 고치고
    CI/CD」 를 말한다). 틀린 꼴만 「실패」 이고 까닭에 값을 싣지 않는다."""
    environ = {} if value is None else {KEY_EXPIRES_ENV: value}
    assert key_expiry_step(environ, today=TODAY) == (KEY_EXPIRY_STEP_LABEL, status, reason)
    if status == "실패":
        assert str(value) not in reason


@pytest.mark.parametrize(
    ("days", "active"),
    [(KEY_EXPIRY_WARNING_DAYS + 1, False), (KEY_EXPIRY_WARNING_DAYS, True), (0, True), (-3, True)],
)
def test_the_alert_stands_from_seven_days_before_and_after_the_day(days: int, active: bool) -> None:
    until = TODAY + timedelta(days=days)
    alert = key_expiry_alert(KeyExpiry(until, days))
    assert (alert is not None) is active
    if alert is not None:
        content, short, full = alert
        assert content == [until.isoformat(), days]
        assert short.startswith(f"S3 키 기한 {until.isoformat()} — ")
        assert len(short) <= alerts.SHORT_LIMIT
        assert KEY_EXPIRES_ENV in full and "어느 칸이든 고치면 pod 가 다시 뜹니다" in full
    assert key_expiry_alert(None) is None
    assert key_expiry_alert(KeyExpiry(None, None)) is None


def test_the_code_is_registered_for_action() -> None:
    spec = alerts.REGISTRY[object_sync_status.KEY_EXPIRY_CODE]
    assert (spec.kind, spec.level) == ("state", "action")


def test_a_near_expiry_tells_the_admin_the_days_left(monkeypatch: pytest.MonkeyPatch) -> None:
    """적어 둔 날까지 사흘 — 개발자에게 남은 날과 차례가 서고 「그 화면으로」 는 「DB 동기화」 다.
    멀면 서지 않는다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _worker(monkeypatch)
    until = _kst_today() + timedelta(days=3)
    monkeypatch.setenv(KEY_EXPIRES_ENV, until.isoformat())

    app = AppTest.from_string(ALERTS).run()

    assert not list(app.exception), [element.message for element in app.exception]
    note = active_state(app, object_sync_status.KEY_EXPIRY_CODE)
    assert note is not None
    assert note["short"] == f"S3 키 기한 {until.isoformat()} — 남은 날 3일 · 새 키로 바꿀 차례"
    assert "「올릴 것 없음」 · 「감사 미전송」 0 일 때" in str(note["full"])
    assert note["href"] == "admin_area"
    assert note["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND

    monkeypatch.setenv(KEY_EXPIRES_ENV, (_kst_today() + timedelta(days=30)).isoformat())
    app.run()
    assert active_state(app, object_sync_status.KEY_EXPIRY_CODE) is None


def test_a_user_gets_no_expiry_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    _managed(monkeypatch)
    _view(monkeypatch, admin=False)
    _worker(monkeypatch)
    monkeypatch.setenv(KEY_EXPIRES_ENV, _kst_today().isoformat())

    app = AppTest.from_string(ALERTS).run()

    [note] = states(app, object_sync_status.KEY_EXPIRY_CODE)
    assert note["active"] is False
    code = object_sync_status.KEY_EXPIRY_CODE
    assert (note["short"], note["full"]) == _registry_fallback(code)


# --------------------------------------------------------------------------- 「서버 시작 점검」 줄
START_CHECK = """
from capa_simulation.components.container_start_check import (
    render_container_start_check,
    render_start_check_alert,
)

render_start_check_alert()
render_container_start_check()
"""


def _report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, s3: bool) -> None:
    """모든 단계가 정상인 시작 결과 파일 — `s3` 면 S3 점검을 돈 서버(동기화 칸에 프로필 줄)."""
    ok = {"status": "ok", "reason": "정상"}
    body: dict[str, object] = {
        "version": 1,
        "written_at": "2026-12-08T09:00:00+09:00",
        "steps": {"install": ok, "token": ok, "user_name": ok},
    }
    if s3:
        body["sync"] = {
            "steps": {name: ok for name in ("aws_profile", "aws_cli", "ecs", "bucket")},
            "started_at_utc": "2026-12-08T00:00:00Z",
        }
    report = tmp_path / "container_start.json"
    report.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", report)
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "scenario.duckdb")
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment.duckdb")


def _start_check(app: AppTest) -> tuple[str, pd.DataFrame]:
    labels = [item.label for item in app.expander] + [item.label for item in app.status]
    [title] = [label for label in labels if "서버 시작 점검" in label]
    [steps] = [frame for frame in app.dataframe if "단계" in getattr(frame.value, "columns", [])]
    return title, steps.value


def test_an_s3_server_shows_the_row_before_the_two_tail_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S3 점검을 돈 서버는 칸이 없어도 「건너뜀」 줄이 동기화 줄 뒤 · 끝 두 줄 앞에 선다 — 칸을 적어
    두라는 자리다. 적으면 남은 날이고, 가까워도 제목 판정 · `AD-01` 은 그대로다."""
    _report(tmp_path, monkeypatch, s3=True)

    app = AppTest.from_string(START_CHECK).run(timeout=60)

    assert not list(app.exception), [element.message for element in app.exception]
    title, steps = _start_check(app)
    assert steps["단계"].tolist()[-3:] == [
        KEY_EXPIRY_STEP_LABEL,
        CUSTOM_TABLE_STEP_LABEL,
        MEMORY_LIMIT_STEP_LABEL,
    ]
    assert steps.iloc[-3].tolist() == [
        KEY_EXPIRY_STEP_LABEL,
        "건너뜀",
        f"{KEY_EXPIRES_ENV} 없음 — 키 기한을 보지 않음",
    ]
    assert title == "서버 시작 점검 · 모두 정상"

    until = _kst_today() + timedelta(days=2)
    monkeypatch.setenv(KEY_EXPIRES_ENV, until.isoformat())
    app.run()
    title, steps = _start_check(app)
    assert steps.iloc[-3].tolist() == [
        KEY_EXPIRY_STEP_LABEL,
        "정상",
        f"기한 {until.isoformat()} · 남은 날 2일",
    ]
    assert title == "서버 시작 점검 · 모두 정상"
    assert active_state(app, container_start_check.START_CHECK_ALERT_CODE) is None


def test_a_server_without_s3_has_no_row_until_the_variable_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _report(tmp_path, monkeypatch, s3=False)

    app = AppTest.from_string(START_CHECK).run(timeout=60)
    _, steps = _start_check(app)
    assert KEY_EXPIRY_STEP_LABEL not in steps["단계"].tolist()

    monkeypatch.setenv(KEY_EXPIRES_ENV, "2027-03-31")
    app.run()
    _, steps = _start_check(app)
    assert KEY_EXPIRY_STEP_LABEL in steps["단계"].tolist()


def test_a_malformed_value_fails_the_row_and_raises_ad01_without_the_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """칸을 잘못 붙여 넣으면 값이 키일 수 있다 — 줄 · 제목 판정 · `AD-01` 이 이름만 대고 값은
    싣지 않는다."""
    _report(tmp_path, monkeypatch, s3=True)
    value = "DEMOKEY0123456789"
    monkeypatch.setenv(KEY_EXPIRES_ENV, value)
    report = read_container_start_report()
    assert report is not None
    reason = f"{KEY_EXPIRES_ENV} 꼴이 틀림(YYYY-MM-DD) — 키 기한을 보지 않음"
    assert live_failed_steps() == [(KEY_EXPIRY_STEP_LABEL, reason)]
    assert start_verdict(report) == "실패 있음"

    app = AppTest.from_string(START_CHECK).run(timeout=60)

    assert not list(app.exception), [element.message for element in app.exception]
    note = active_state(app, container_start_check.START_CHECK_ALERT_CODE)
    assert note is not None
    assert note["short"] == f"서버 시작 점검 실패 — {KEY_EXPIRY_STEP_LABEL}"
    assert note["full"] == container_start_check.start_check_failed_full(
        f"{KEY_EXPIRY_STEP_LABEL}: {reason}"
    )
    title, steps = _start_check(app)
    assert title == "서버 시작 점검 · 실패 있음"
    assert value not in json.dumps(note, ensure_ascii=False)
    assert value not in steps.to_csv()


def test_the_ad01_full_text_empties_uploads_before_the_table_is_edited() -> None:
    """`AD-01` 이 「환경변수를 고친 뒤 CI/CD」 만 말하면 표를 고쳐 pod 가 다시 떠 올리지 못한 저장 ·
    감사 줄이 사라진다 — 표 고침 · CI/CD 앞에 `SY-02` · 런북 6-4 · 7-6 과 같은 비우기 차례(올릴 것
    없음 · 감사 미전송 0)와 못 비울 때의 갈래(올리기가 이어서 거절 — `SY-07` 의 차례)를 싣고, 표
    고침 · CI/CD 는 그 뒤다."""
    full = container_start_check.start_check_failed_full("S3 키 기한: 꼴이 틀림")
    empty = "CI/CD 를 누르기 전에 Admin 「DB 동기화」 가 「올릴 것 없음」 · 「감사 미전송」 0 인지"

    assert full.startswith("서버 시작 점검에 실패한 단계가 있습니다 — S3 키 기한: 꼴이 틀림. ")
    assert "어느 칸이든 고치면 pod 가 다시 떠(CI/CD 와 같다)" in full
    assert empty in full
    assert f"「{object_sync_status.KEY_DENIED_SHORT}」 의 차례를 먼저" in full
    assert full.endswith("그 뒤 환경변수를 고치고 CI/CD 를 다시 누르세요.")
    assert full.index(empty) < full.index("그 뒤 환경변수를 고치고")

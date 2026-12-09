# Purpose: 새 서버 바깥 틀 운영 알림이 S3 키 만료 의심(SY-07) · 키 기한(SY-08) · 키 기한 칸 꼴
# 틀림의 시작 점검 실패(AD-01)를 지금 알림 함수 글 그대로 요청 칸 신원의 개발자에게만 싣는지 본다.

"""새 서버 S3 키 알림(포팅 틈 P4 — `api.ops_alerts` 가 지금 `object_sync_status` ·
`container_start_check` 함수를 그대로 빌림).

- 판정 · 글은 지금 함수 하나다(`render_object_sync_alerts` 의 `key_denied_full` ·
  `key_expiry_alert`, `render_start_check_alert` 의 `live_failed_steps`). 새 서버가 바꾸는 것은
  「누가 보나」 하나 — 통합인증 켜짐에서 요청 칸에 묶은 개발자만 할 차례 글을 받고, 다른 사람은
  등록부 이름의 해소 표지다. Streamlit 쿠키 판정은 부르지 않는다(`no_cookies`).
- 지금 앱 시험(`test_object_sync_key_alerts`)과 같은 합성 장면(거절 세 번 · 기한 사흘 · 키 꼴 값)을
  쓴다.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import sso_support
from test_web_ops_alerts import (  # noqa: F401 — 들인 픽스처(자동 `_fresh` · 통합인증 · 쿠키 막기)
    _fresh,
    _identity,
    no_cookies,
    sso_on,
)

from capa_simulation import alerts, object_sync_worker, settings, sync_boot
from capa_simulation.api import ops_alerts
from capa_simulation.auth.request_context import RequestIdentity, bound
from capa_simulation.components import container_start_check, object_sync_status
from capa_simulation.components.object_sync_status import KEY_EXPIRY_STEP_LABEL
from capa_simulation.io.object_storage import KEY_EXPIRES_ENV
from capa_simulation.korea_time import KST
from capa_simulation.object_sync_worker import WorkerStatus
from capa_simulation.persistence import sync_state
from capa_simulation.services.object_storage_manifest import FAILURE_DENIED
from capa_simulation.sync_boot import SyncBoot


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


def _notes(loginid: str) -> dict[str, dict[str, Any]]:
    with bound(RequestIdentity(identity=_identity(loginid), tab="tab-a")):
        return {str(note["code"]): note for note in ops_alerts.frame_notes()}


def _registry_fallback(code: str) -> tuple[str, str]:
    entry = alerts.spec(code)
    full = entry.full or entry.short or entry.title
    return alerts.short_text(entry.short or full), full


def test_denials_and_a_near_expiry_reach_only_the_developer(
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    """거절 세 번(`SY-02` 의 문턱) · 기한 사흘 — 개발자는 키 만료 의심 · 기한 알림과 할 차례(마지막
    올림 KST 분 · 비우기 차례)를 받고 「그 화면으로」 는 Admin 「DB 동기화」 다. 다른 사람은 같은 두
    표지가 해소(등록부 이름)이고 키 · 표 낱말이 실리지 않는다."""
    _managed(monkeypatch)
    _worker(
        monkeypatch,
        failures=3,
        failure_kind=FAILURE_DENIED,
        last_success_utc="2026-12-01T15:04:59Z",
    )
    until = datetime.now(KST).date() + timedelta(days=3)
    monkeypatch.setenv(KEY_EXPIRES_ENV, until.isoformat())

    developer = _notes(sso_support.LOGINID)
    other = _notes(sso_support.OTHER_LOGINID)

    denied = developer[object_sync_status.KEY_DENIED_CODE]
    assert denied["active"] is True
    assert denied["short"] == "키 만료 의심 — 표를 고치기 전 할 차례"
    assert "어느 칸이든 고치면 pod 가 다시 떠" in denied["full"]
    assert "마지막 올림(2026-12-02 00:04)" in denied["full"]
    assert denied["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND
    expiring = developer[object_sync_status.KEY_EXPIRY_CODE]
    assert expiring["active"] is True
    assert expiring["short"] == f"S3 키 기한 {until.isoformat()} — 남은 날 3일 · 새 키로 바꿀 차례"
    assert "「올릴 것 없음」 · 「감사 미전송」 0 일 때" in expiring["full"]
    assert expiring["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND
    assert developer["SY-02"]["active"] is True

    for code in (object_sync_status.KEY_DENIED_CODE, object_sync_status.KEY_EXPIRY_CODE):
        assert other[code]["active"] is False
        assert (other[code]["short"], other[code]["full"]) == _registry_fallback(code)
    assert "C-DEP" not in other["SY-02"]["full"]


def test_a_far_expiry_or_one_denial_raises_neither(
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    _managed(monkeypatch)
    _worker(monkeypatch, failures=1, failure_kind=FAILURE_DENIED)
    monkeypatch.setenv(KEY_EXPIRES_ENV, (datetime.now(KST).date() + timedelta(days=30)).isoformat())

    developer = _notes(sso_support.LOGINID)

    assert developer[object_sync_status.KEY_DENIED_CODE]["active"] is False
    assert developer[object_sync_status.KEY_EXPIRY_CODE]["active"] is False


def test_a_malformed_expiry_fails_the_start_check_for_the_developer_without_the_value(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    """S3 점검을 돈 서버(결과 파일 동기화 칸)에서 키 기한 칸을 잘못 붙여 넣으면 값이 키일 수 있다 —
    `AD-01` 은 줄 이름만 대고 값은 싣지 않으며, 전문은 지금 글(표 고침 · CI/CD 앞에 비우기 차례)
    그대로다."""
    ok = {"status": "ok", "reason": "정상"}
    report = {
        "version": 1,
        "written_at": "2026-12-09T09:00:00+09:00",
        "steps": {"install": ok, "token": ok, "user_name": ok},
        "sync": {
            "steps": {name: ok for name in ("aws_profile", "aws_cli", "ecs", "bucket")},
            "started_at_utc": "2026-12-09T00:00:00Z",
        },
    }
    path = tmp_path / "container_start.json"
    path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    value = "DEMOKEY0123456789"
    monkeypatch.setenv(KEY_EXPIRES_ENV, value)

    developer = _notes(sso_support.LOGINID)

    start = developer[container_start_check.START_CHECK_ALERT_CODE]
    assert start["active"] is True
    assert start["short"] == f"서버 시작 점검 실패 — {KEY_EXPIRY_STEP_LABEL}"
    reason = f"{KEY_EXPIRES_ENV} 꼴이 틀림(YYYY-MM-DD) — 키 기한을 보지 않음"
    assert start["full"] == container_start_check.start_check_failed_full(
        f"{KEY_EXPIRY_STEP_LABEL}: {reason}"
    )
    assert value not in json.dumps(developer, ensure_ascii=False)

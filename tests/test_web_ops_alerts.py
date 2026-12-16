# Purpose: 새 서버 바깥 틀 운영 알림이 지금 알림 함수의 글 그대로 요청 칸 신원으로 개발자 몫을
# 가르고, 표본에서는 비며, 넘어져도 상태 창구를 막지 않는지 본다.

"""새 서버 운영 알림(`api.ops_alerts` — 장부 F6 · F2 의 AD-20).

- 통합인증 켜짐 + 운영 설정에서 요청 칸에 묶은 개발자는 시작 점검 실패 `AD-01` · 동기화 `SY-01`
  의 개발자 글을, 개발자가 아닌 사람은 해소 · 일반 글을 받는다. Streamlit 쿠키 판정은 부르지 않는다
  (`sso_identity.session_cookies` 를 터뜨려 둔다) — 빌린 함수의 판정 자리는 끝나면 원래대로다.
- 표본(결과 파일 · CD 환경변수 · 동기화 설정 · 신원 없음)에서는 빈 목록 — 지문 덩이 `shell/alerts`
  가 그대로다.
- 부하 `AD-26` 은 창구 요청 탭 수로 판정한다. 로그인 최대 시간 `AD-20` 은 고정 id 사건 하나.
- 서버 재시작 `GL-07` 재료와 끝 줄 셈은 지금 `alert_center` 와 묶는다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import sso_support

from capa_simulation import settings, sync_boot
from capa_simulation.api import ops_alerts, start_check_view
from capa_simulation.auth import request_context, runtime
from capa_simulation.auth.identity import Identity
from capa_simulation.auth.request_context import RequestIdentity, bound
from capa_simulation.components import (
    admin_view,
    container_start_check,
    object_sync_status,
    page_failure_card,
    sso_identity,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

REPORT: dict[str, Any] = {
    "version": 1,
    "written_at": "2026-12-09T09:00:00+09:00",
    "steps": {
        "install": {"status": "failed", "reason": "설치 시도 실패 — pip 종료 코드 1"},
        "token": {"status": "ok", "reason": "토큰 파일을 씀"},
        "user_name": {"status": "ok", "reason": "있음"},
    },
    "bigdataquery_version": None,
    "token_file": {"exists": True, "modified_at": "2026-12-09T09:00:00+09:00"},
    "user_name": {"present": True, "masked": "de***"},
    "missing_environment": [],
    "pip_tail": [],
}


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    request_context.install_api_judge()
    start_check_view.reset()
    ops_alerts.reset()
    yield
    start_check_view.reset()
    ops_alerts.reset()


@pytest.fixture
def no_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    """지금 앱 판정의 쿠키 길 — 새 서버 알림이 부르면 시험이 넘어진다."""

    def refuse() -> Any:
        raise AssertionError("새 서버 알림은 Streamlit 쿠키를 읽지 않는다")

    monkeypatch.setattr(sso_identity, "session_cookies", refuse)


@pytest.fixture
def sso_on() -> Iterator[None]:
    sso_support.use_config()
    yield
    runtime.reset()


def _identity(loginid: str, *, auth_ago: int = 60) -> Identity:
    now = int(time.time())
    return Identity(
        loginid=loginid,
        name="데모",
        dept=None,
        iat=now - 60,
        exp=now + 3600,
        jti=f"jti-{loginid}",
        sid=f"sid-{loginid}",
        auth_time=now - auth_ago,
    )


def _report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "container_start.json"
    path.write_text(json.dumps(REPORT, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)


def _by_code(notes: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(note["code"]): note for note in notes}


def test_the_sample_server_has_no_operations_alerts() -> None:
    assert ops_alerts.frame_notes() == []


def test_a_developer_gets_the_start_check_alert_without_streamlit_cookies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sso_on: None, no_cookies: None
) -> None:
    _report(tmp_path, monkeypatch)

    with bound(RequestIdentity(identity=_identity(sso_support.LOGINID), tab="tab-a")):
        notes = _by_code(ops_alerts.frame_notes())

    start = notes["AD-01"]
    assert start["active"] is True
    assert start["short"] == "서버 시작 점검 실패 — bigdataquery 설치"
    assert start["page"] == "Admin Area"
    assert start["target"]["kind"] == container_start_check.START_CHECK_TARGET_KIND
    assert list(notes)[:7] == ["AD-01", "AD-22", "AD-26", "AD-10", "AD-11", "AD-23", "AD-24"]
    # 빌린 함수의 판정 자리는 끝나면 원래대로다.
    for module in (container_start_check, object_sync_status, page_failure_card):
        assert vars(module)["developer_alerts_visible"] is admin_view.developer_alerts_visible
    assert vars(container_start_check)["load_signal"].__module__.endswith("load_diagnostic")
    assert sso_identity.viewer_is_developer.__module__ == sso_identity.__name__


def test_someone_else_gets_the_start_check_alert_resolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sso_on: None, no_cookies: None
) -> None:
    _report(tmp_path, monkeypatch)

    with bound(RequestIdentity(identity=_identity(sso_support.OTHER_LOGINID), tab="tab-a")):
        notes = _by_code(ops_alerts.frame_notes())

    assert notes["AD-01"]["active"] is False
    assert notes["AD-01"]["short"] != "서버 시작 점검 실패 — bigdataquery 설치"
    assert notes["AD-01"]["fp"] == ""


def _sync_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sync_boot, "sync_alerts_possible", lambda: True)
    monkeypatch.setattr(sync_boot, "sync_disabled_reason", lambda: "설정 파일 꼴이 틀림(데모)")
    monkeypatch.setattr(sync_boot, "is_managed", lambda: False)
    monkeypatch.setattr(sync_boot, "handed_over_utc", lambda: None)
    monkeypatch.setattr(sync_boot, "head_ignored", lambda: False)
    monkeypatch.setattr(sync_boot, "head_unchecked", lambda: ())


def test_the_sync_alerts_carry_the_developer_text_only_for_a_developer(
    monkeypatch: pytest.MonkeyPatch, sso_on: None, no_cookies: None
) -> None:
    _sync_disabled(monkeypatch)

    with bound(RequestIdentity(identity=_identity(sso_support.LOGINID), tab="tab-a")):
        developer = _by_code(ops_alerts.frame_notes())
    with bound(RequestIdentity(identity=_identity(sso_support.OTHER_LOGINID), tab="tab-b")):
        other = _by_code(ops_alerts.frame_notes())

    assert [code for code in developer if code.startswith("SY-")] == [
        f"SY-0{number}" for number in range(1, 10)
    ]
    assert developer["SY-01"]["active"] is True and other["SY-01"]["active"] is True
    assert "CAPA_S3_SYNC_MODE" in developer["SY-01"]["full"]
    assert "개발자에게 알려 주세요" in other["SY-01"]["full"]
    # 화면이 없는 알림은 화면 칸을 걷는다 — 바깥 틀이 지금 화면을 단다.
    assert "page" not in developer["SY-01"] and "href" not in developer["SY-01"]


def test_a_failing_alert_branch_is_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _report(tmp_path, monkeypatch)

    def broken() -> None:
        raise RuntimeError("데모 고장")

    monkeypatch.setattr(container_start_check, "render_start_check_alert", broken)

    notes = _by_code(ops_alerts.frame_notes())

    assert "AD-01" not in notes
    assert "AD-10" in notes
    assert "start_check" in caplog.text


def test_a_failure_before_any_branch_still_leaves_the_status_answer_standing(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> list[Any]:
        raise ImportError("데모 — 빌린 모듈을 들이다 넘어짐")

    monkeypatch.setattr(ops_alerts, "_borrowed", broken)

    assert ops_alerts.frame_notes() == []
    assert "state_notes" in caplog.text


def test_the_load_alert_reads_the_recent_tabs_of_api_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation import load_metrics

    _report(tmp_path, monkeypatch)
    now = time.monotonic()
    for number in range(load_metrics.SESSION_SIGNAL + 1):
        start_check_view.TABS.touch(f"tab-{number}", now)

    load = _by_code(ops_alerts.frame_notes())["AD-26"]

    assert load["active"] is True
    assert load["short"] == f"서버 부하 신호 — 동시 세션 {load_metrics.SESSION_SIGNAL + 1}"


def test_the_login_cap_alert_is_one_event_with_a_fixed_id(sso_on: None) -> None:
    from capa_simulation.components import sso_expiry

    cfg = runtime.config()
    near = _identity(sso_support.LOGINID, auth_ago=cfg.session_max_seconds - 300)
    far = _identity(sso_support.LOGINID)

    with bound(RequestIdentity(identity=near, tab="tab-a")):
        [note] = ops_alerts.expiry_notes()
    with bound(RequestIdentity(identity=far, tab="tab-a")):
        assert ops_alerts.expiry_notes() == []
    assert ops_alerts.expiry_notes() == []

    assert note["code"] == sso_expiry.ALERT_CODE
    assert note["kind"] == "event"
    assert note["id"] == sso_expiry.expiry_alert_id(near)
    assert note["short"] == sso_expiry.SHORT_TEXT.format(minutes=5)
    assert "page" not in note


def test_the_restart_payload_keeps_one_mark_per_process() -> None:
    first = ops_alerts.restart_payload()
    second = ops_alerts.restart_payload()

    assert first == second
    assert first["notice"]["code"] == "GL-07"
    assert first["notice"]["id"] == f"restart-{first['mark']}"
    assert "page" not in first["notice"]


@pytest.mark.parametrize(
    ("saved", "restarted"),
    [
        ("2026-12-09T01:02:00Z", "2026-12-09T03:00:00Z"),
        ("2026-12-08T14:59:00Z", "2026-12-09T00:10:00Z"),
        ("2026-12-09T01:02:00", "2026-12-09T03:00:00Z"),
        ("아님", "2026-12-09T03:00:00Z"),
    ],
)
def test_the_last_save_line_matches_the_current_alert_center(saved: str, restarted: str) -> None:
    from capa_simulation.components import alert_center

    assert ops_alerts.LAST_SAVE_PREFIX == alert_center.LAST_SAVE_PREFIX
    assert ops_alerts.last_save_line(saved, restarted) == alert_center.last_save_line(
        saved, restarted
    )


def test_the_ops_alerts_do_not_bring_streamlit() -> None:
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    code = (
        "import json, sys\n"
        "import capa_simulation.api.ops_alerts\n"
        "print(json.dumps(sorted(n for n in sys.modules if n.split('.')[0] == 'streamlit')))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=PROJECT_ROOT,
        timeout=120,
        check=True,
    )

    assert json.loads(done.stdout.strip().splitlines()[-1]) == []

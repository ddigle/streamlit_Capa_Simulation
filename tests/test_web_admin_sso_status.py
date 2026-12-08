# Purpose: 새 서버 Admin 「통합인증 점검」 창구와 접속 운영 틀 알림 표지가 지금 펼침 · 알림과 같은
# 값을 비밀값 없이 싣는지 본다.

"""새 서버 「통합인증 점검」(`api.admin_access` — 장부 E2 go-blocker).

- 펼침 값은 지금 `components/sso_status.py` 의 같은 함수가 짓는다 — 보임 판정(꺼짐 + 개발이면
  없음) · 결론 · 표 · 사실 줄 · 사건 고리 · 감사가 켜진 서버의 갈래를 본다.
- 응답 어디에도 비밀값 · client id · 계정 원문 · 인증서 바이트가 없다(「복사」 글에는 포털
  등록값도 없다).
- 틀 알림 표지(`shell_notes`)는 지금 `render_access_alerts` · `render_refresh_alert` 가 그리는
  표지와 같은 값이다 — 개발자 회차에만 글이 서고, 다른 회차는 글 없는 해소 표지다.
- 이 시험 빌드는 통합인증 켜짐 설정으로 뜨지 않으므로(`host._check_startable`) 꺼짐으로 띄운 뒤
  설정을 바꾸고 문지기가 넘길 신원 자리(`identity_gate.gate_identity`)를 바꿔 끼운다.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from grade_support import DEMO_DEVELOPER, DEMO_EDITOR, current_world, operational_grades
from sso_support import CLIENT_ID, LOGINID, OTHER_LOGINID, signing, sso_secret, use_config

from capa_simulation import alerts, settings
from capa_simulation.api import admin_access, calc_entry, identity_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import access_store, names, request_context, runtime
from capa_simulation.auth.identity import Identity

V = "/api/v1"
ROOT = Path(__file__).resolve().parents[1]


def _identity(loginid: str) -> Identity:
    now = int(time.time())
    return Identity(
        loginid=loginid,
        name=None,
        dept=None,
        iat=now - 10,
        exp=now + 3_600,
        jti="jti-demo",
        sid="sid-demo",
        auth_time=now - 10,
    )


@pytest.fixture(autouse=True)
def _judges() -> Iterator[None]:
    runtime.reset()
    request_context.install_api_judge()
    yield
    runtime.reset()
    request_context.install_api_judge()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("ssodb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _as(monkeypatch: pytest.MonkeyPatch, loginid: str) -> None:
    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity(loginid))


def _get(served: Any, target: str) -> tuple[int, dict[str, Any], str]:
    response = http(served, "GET", V + target, headers={"x-capa-tab": "tab-sso"})
    raw = response.body.decode("utf-8")
    return response.status, json.loads(raw), raw


def _section(served: Any) -> tuple[dict[str, Any], str]:
    status, body, raw = _get(served, "/admin/sso-status")
    assert status == 200, body
    return body["data"]["blocks"][admin_access.SSO_BLOCK], raw


def _secrets() -> list[str]:
    return [sso_secret(), CLIENT_ID, signing().der_b64[:40]]


# --------------------------------------------------------------------------- 보임 · 잠금
def test_off_in_development_serves_nothing_but_an_invisible_mark(host: Any) -> None:
    """개발 PC · 이 시험 빌드(꺼짐 + 운영 아님)는 지금처럼 펼침이 없다."""
    section, _raw = _section(host)

    assert section == {"visible": False}


def test_below_developer_the_read_is_locked_with_one_audit_line(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_config()
    _as(monkeypatch, OTHER_LOGINID)
    lines: list[str] = []
    monkeypatch.setattr("capa_simulation.audit.recorder.record", lambda ev, **_kw: lines.append(ev))

    status, body, raw = _get(host, "/admin/sso-status")

    assert status == 403 and body["error"] == "admin_locked"
    assert len(lines) == 1, lines
    assert "통합인증 점검" not in raw


# --------------------------------------------------------------------------- 펼침 값
def test_off_in_production_says_who_gets_in_and_what_would_block(host: Any) -> None:
    """꺼진 운영 서버에는 개발자 신원이 없어 Admin Area 가 모두에게 잠긴다(지금과 같다 — 그 서버의
    알림은 `AD-02`) — 펼침 값 자체는 지금 펼침과 같은 결론 · 「켜면 막힐 문제」 다."""
    from capa_simulation.components import sso_status

    runtime.start({names.ENV_APP_ENV: "prod", names.ENV_PUBLIC_URL: "http://capa.example.invalid"})
    status, _body, _raw = _get(host, "/admin/sso-status")
    assert status == 403

    section = admin_access.sso_section()

    assert section["visible"] and section["title"] == "통합인증 점검 · 꺼짐(운영)"
    assert section["conclusion"] == {
        "kind": "caption",
        "icon": "lock_open",
        "text": sso_status.OFF_IN_PRODUCTION_CONCLUSION,
        "help": sso_status.OFF_IN_PRODUCTION_HELP,
    }
    assert section["readiness"].startswith("**켜면 막힐 문제** · ")
    assert f"`{names.ENV_ISSUER}` — 값이 없음" in section["readiness"]
    assert section["flow"] is None and section["refresh"] is None and section["claims"] is None


def test_on_serves_the_facts_and_the_event_ring_without_any_secret(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import sso_status

    cfg = use_config()
    runtime.mark_gate_installed()
    _as(monkeypatch, LOGINID)
    runtime.record_event("login_ok", loginid=LOGINID, hours="12", jti="abcdefgh")
    runtime.record_event(
        "login_fail", level=logging.WARNING, reason="aud_mismatch", loginid=LOGINID
    )

    section, raw = _section(host)

    for secret in (*_secrets(), LOGINID):
        assert secret not in raw, secret
    assert section["title"] == "통합인증 점검 · 켜짐"
    assert section["conclusion"] == {"kind": "caption", "text": sso_status.ON_CAPTION_LISTED}
    environment = section["environment"]
    names_column = [row[0] for row in environment["rows"]]
    assert names_column[: len(names.SSO_ENVIRONMENT)] == list(names.SSO_ENVIRONMENT)
    secret_row = next(row for row in environment["rows"] if row[0] == names.ENV_SECRET)
    assert secret_row[1:] == ["있음", sso_status.SECRET_CHECKS_PASSED]
    widths = {column["name"]: column["px"] for column in environment["columns"]}
    assert widths == admin_access.ENVIRONMENT_WIDTHS
    assert section["redirect"]["text"].startswith("**redirect\\_uri** · ")
    assert section["redirect"]["help"] == sso_status.REDIRECT_HELP
    expected_redirect, *expected_facts = sso_status.fact_lines(cfg)
    assert section["redirect"]["text"] == expected_redirect
    assert section["facts"] == expected_facts
    assert section["flow"] == {
        "text": sso_status.login_flow_line(),
        "help": sso_status.LOGIN_FLOW_HELP,
    }
    assert section["refresh"]["help"] == sso_status.REFRESH_HELP
    assert section["claims"] == sso_status.last_claims_line()
    events = section["events"]
    assert events["caption"] == "최근 사건(새것 먼저)" and events["empty"] is None
    rows = events["table"]["rows"]
    assert [row[1] for row in rows] == ["login_fail", "login_ok", "config"]
    assert rows[0][2] == "aud_mismatch"
    assert {row[3] for row in rows[:2]} == {"de***"}
    assert section["boot"] is None


def test_the_copy_text_is_the_status_text_without_the_portal_values(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components import sso_status

    cfg = use_config()
    _as(monkeypatch, LOGINID)
    now = dt.datetime.now(dt.timezone.utc)

    section = admin_access.sso_section(now)

    assert section["copy"] == sso_status.status_text(section["title"], cfg, now=now)
    for value in (*_secrets(), cfg.redirect_uri, cfg.issuer, signing().x5t):
        assert value and value not in section["copy"], value


def test_with_the_audit_log_on_the_ring_moves_to_the_record_tab_but_boot_failures_stay(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.audit import recorder
    from capa_simulation.components import sso_status

    use_config()
    runtime.mark_gate_installed()
    recorder.start(env="cdep", version="test", inst="b0b0b0b0b0b0")
    _as(monkeypatch, LOGINID)
    runtime.record_event(runtime.DENIED_EVENT, level=logging.WARNING, loginid="demo.gone")
    assert runtime.note_boot_failure("db_locked", "IOException")
    for _ in range(3):
        runtime.record_event("idp_error", level=logging.WARNING, error="access_denied")

    section, raw = _section(host)

    assert section["events"] is None, "사람 단위 사건 표는 「접속 · 작업 기록」 탭이 보인다"
    assert section["boot"] == sso_status.boot_failure_line()
    assert section["boot"].startswith(sso_status.BOOT_FAILURE_LABEL)
    assert section["denied"]["text"] == sso_status.denied_account_line()
    assert section["denied"]["table"] is None
    anonymous = section["anonymous"]
    assert anonymous["text"] == sso_status.anonymous_failure_line()
    assert anonymous["help"] == sso_status.ANONYMOUS_HELP
    assert anonymous["table"]["rows"], "로그인 전 실패 표는 늘 그린다"
    assert "demo.gone" not in raw


def test_without_the_audit_log_no_events_is_one_caption(monkeypatch: pytest.MonkeyPatch) -> None:
    """사건 고리가 빈 회차 — 지금 「최근 사건 없음」 캡션 한 줄의 짝(표 없음)."""
    from capa_simulation.components import sso_status

    runtime.start({names.ENV_APP_ENV: "prod", names.ENV_PUBLIC_URL: "http://capa.example.invalid"})
    monkeypatch.setattr(runtime, "recent_events", lambda *_args, **_kwargs: [])
    assert sso_status.recent_event_table().empty

    section = admin_access.sso_section()

    assert section["events"] == {"empty": "최근 사건 없음", "caption": None, "table": None}


# --------------------------------------------------------------------------- 틀 알림
def _captured_access_states(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> list[Any]:
    """지금 `render_access_alerts` 가 그릴 표지(그리지 않고 모은다)."""
    from capa_simulation.components import sso_status

    captured: list[Any] = []
    monkeypatch.setattr(
        alerts,
        "state",
        lambda code, **kwargs: captured.append(alerts.state_note(code, **kwargs)),
    )
    monkeypatch.setattr(sso_status, "_viewer_is_developer", lambda: admin)
    sso_status.render_access_alerts()
    return captured


def _strip(note: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in note.items() if key not in {"page", "href"}}


@pytest.mark.parametrize("admin", [True, False])
def test_the_access_list_notes_are_the_current_alerts(
    monkeypatch: pytest.MonkeyPatch, admin: bool
) -> None:
    """S3 명단이 켜진 서버 — 못 읽음 · 새 스스로 등록 · 등급 파일 못 읽음이 선 장면에서 지금 표지와
    같다(개발자 회차는 글이 서고, 그 밖은 글 없는 해소 표지)."""
    from capa_simulation.auth import grade_store

    cfg = operational_grades(monkeypatch)
    world = current_world()
    assert world is not None
    world.bucket.fail("get", cfg.access_object_key)
    world.bucket.fail("get", grade_store.object_key(cfg))
    access_store.read_at_start(cfg, now=int(time.time()))
    grade_store.read_at_start(cfg, now=int(time.time()))
    request_context.install_api_judge()
    now = int(time.time())

    mine = admin_access.access_notes(admin=admin, now=now)
    current = _captured_access_states(monkeypatch, admin=admin)

    assert [note["code"] for note in mine] == ["AD-08", "AD-09", "AD-19", "AD-25"]
    assert [_strip(note) for note in mine] == [_strip(note) for note in current]
    assert all(note["page"] == "Admin Area" and note["href"] == "admin_area" for note in mine)
    if admin:
        assert any(note["active"] for note in mine), "헛통과 막음 — 선 알림이 있어야"
        assert all(
            note["target"]["kind"] == admin_access.ACCESS_LIST_TARGET_KIND
            for note in mine
            if note["active"]
        )
    else:
        assert not any(note["active"] for note in mine)
        texts = [str(note.get("full", "")) for note in mine if note["active"]]
        assert texts == []


def test_the_refresh_note_is_the_current_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import sso_refresh_alert

    cfg = use_config()
    runtime.count_refresh("forbidden")
    assert sso_refresh_alert.refresh_refused(), "헛통과 막음 — 조건이 선 장면"
    captured: list[Any] = []
    monkeypatch.setattr(
        alerts,
        "state",
        lambda code, **kwargs: captured.append(alerts.state_note(code, **kwargs)),
    )
    monkeypatch.setattr(sso_refresh_alert, "developer_alerts_visible", lambda: True)
    sso_refresh_alert.render_refresh_alert()

    (mine,) = admin_access.refresh_note(admin=True)

    assert mine["active"] and _strip(mine) == _strip(captured[0])
    assert mine["full"] == sso_refresh_alert.FULL_TEXT.format(hours=cfg.session_seconds // 3600)
    assert mine["target"]["kind"] == admin_access.SSO_STATUS_TARGET_KIND
    (resolved,) = admin_access.refresh_note(admin=False)
    assert not resolved["active"] and sso_refresh_alert.SHORT_TEXT not in json.dumps(
        resolved, ensure_ascii=False
    )


def test_shell_notes_follow_the_real_developer(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import sso_refresh_alert

    operational_grades(monkeypatch)
    request_context.install_api_judge()
    monkeypatch.setattr(sso_refresh_alert, "refresh_refused", lambda: True)

    def notes_of(loginid: str) -> list[Any]:
        held = request_context.RequestIdentity(_identity(loginid))
        with request_context.bound(held):
            return admin_access.shell_notes()

    developer, editor = notes_of(DEMO_DEVELOPER), notes_of(DEMO_EDITOR)

    assert [note["code"] for note in developer] == ["AD-08", "AD-09", "AD-19", "AD-25", "AD-21"]
    assert [note["active"] for note in developer][-1] is True
    assert not any(note["active"] for note in editor)
    assert sso_refresh_alert.SHORT_TEXT not in json.dumps(editor, ensure_ascii=False)


def test_shell_notes_are_empty_where_sso_is_off() -> None:
    assert admin_access.shell_notes() == []
    runtime.start({names.ENV_APP_ENV: "prod"})
    assert admin_access.shell_notes() == []


def test_the_target_kinds_are_the_current_receivers() -> None:
    from capa_simulation.components import access_list_admin, sso_status

    assert admin_access.SSO_STATUS_TARGET_KIND == sso_status.SSO_STATUS_TARGET_KIND
    assert admin_access.ACCESS_LIST_TARGET_KIND == access_list_admin.ACCESS_LIST_TARGET_KIND
    widths = {
        name: column["width"] for name, column in sso_status.environment_column_config().items()
    }
    assert widths == admin_access.ENVIRONMENT_WIDTHS


# --------------------------------------------------------------------------- 들임 경계
def test_the_module_head_brings_in_no_streamlit_and_the_streamlit_entry_no_api() -> None:
    """새 창구 모듈 머리는 Streamlit 을 들이지 않고(처리기 안에서 들인다), 지금 Streamlit 입구
    (`capa_server.py`)는 새 서버(`capa_simulation.api`)를 들이지 않는다."""
    probe = (
        "import sys\n"
        "import capa_simulation.api.admin_access\n"
        "assert 'streamlit' not in sys.modules, 'admin_access'\n"
    )
    entry = (
        "import sys\n"
        "import capa_server\n"
        "bad = sorted(name for name in sys.modules if name.startswith('capa_simulation.api'))\n"
        "assert not bad, bad\n"
    )
    for code in (probe, entry):
        done = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env={"PYTHONPATH": f"{ROOT / 'src'}:{ROOT}", "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert done.returncode == 0, done.stderr[-2000:]

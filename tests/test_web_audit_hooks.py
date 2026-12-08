# Purpose: 새 서버 감사 훅 — 요청 칸 해석기 소문자 · 탭 첫 요청 세션 줄 · local 큐 타이머 ·
# import 경계를 지킨다.

"""새 서버 감사 훅(`api.audit_hooks`).

- 해석기는 요청 칸 신원을 지금 해석기(`components.audit_actor.resolve`)와 같이 다듬는다 — 대문자가
  섞인 loginid 도 소문자 행위자 · 그 소문자 값의 등급이다.
- 세션 시작 줄은 (sid, 탭) 첫 요청에만, 신원 · 탭 표지가 모두 있을 때만 선다. `tab8` 셈은 지금
  해석기의 셈과 묶는다.
- 큐 비우기 타이머는 기록기가 켜진 local 서버에만 서고, 한 번만 서며, 멈추면 남은 줄을 스풀에
  적는다.
- 지금 앱(Streamlit) 길과 새 서버 길은 서로를 들이지 않는다 — 하위 프로세스로 잰다(이 시험
  프로세스는 이미 Streamlit 을 들였다).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from capa_simulation.api import audit_hooks, identity_gate
from capa_simulation.audit import recorder, spool
from capa_simulation.auth.identity import Identity
from capa_simulation.auth.request_context import RequestIdentity, bound

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INST = "0123456789ab"


def _identity(loginid: str = "Demo.User", sid: str = "sid-demo-0001") -> Identity:
    return Identity(
        loginid=loginid,
        name="데모 사용자",
        dept=None,
        iat=1_700_000_000,
        exp=1_700_086_400,
        jti="jti-demo",
        sid=sid,
        auth_time=1_700_000_000,
    )


@pytest.fixture()
def on() -> Iterator[None]:
    moment = datetime(2026, 12, 9, 1, 2, 3, tzinfo=timezone.utc)
    recorder.start(env="cdep", version="202612090000", inst=INST, clock=lambda: moment)
    recorder.set_grader(lambda loginid: "developer" if loginid == "demo.user" else "viewer")
    yield
    audit_hooks.reset()


@pytest.fixture(autouse=True)
def _fresh_hooks() -> Iterator[None]:
    audit_hooks.reset()
    yield
    audit_hooks.reset()


def test_the_resolver_lowercases_the_identity_and_grades_the_lowercased_id(on: None) -> None:
    with bound(RequestIdentity(identity=_identity("Demo.User"), tab="tab-a")):
        found = audit_hooks.api_resolver()

    assert found == recorder.Actor("demo.user", True, "developer")


def test_the_resolver_is_empty_without_a_request_identity(on: None) -> None:
    assert audit_hooks.api_resolver() is None
    with bound(RequestIdentity(identity=None, tab="tab-a")):
        assert audit_hooks.api_resolver() is None


def test_an_off_recorder_installs_nothing_and_writes_no_session_line() -> None:
    assert audit_hooks.install_audit_hooks() is False
    assert audit_hooks.drain_timer_running() is False
    with bound(RequestIdentity(identity=_identity(), tab="tab-a")):
        assert audit_hooks.note_session() is False
    assert recorder.take_pending() == []


def test_installed_hooks_name_the_request_person_on_work_lines(
    on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation import sync_boot

    monkeypatch.setattr(sync_boot, "is_managed", lambda: True)
    assert audit_hooks.install_audit_hooks() is True

    with bound(RequestIdentity(identity=_identity("DEMO.User"), tab="tab-a")):
        recorder.note_work("data_scenario_delete", tgt={"type": "scenario", "id": "s-1"})
    recorder.note_work("data_scenario_delete", tgt={"type": "scenario", "id": "s-2"})

    first, second = recorder.take_pending()
    assert (first["actor"], first["verified"], first["grade"]) == ("demo.user", True, "developer")
    assert (second["actor"], second["verified"], second["grade"]) == ("", False, "none")


def _app() -> Any:
    async def ok(request: Request) -> PlainTextResponse:
        return PlainTextResponse("ok")

    return Starlette(
        routes=[Route("/api/v1/me", ok, methods=["GET"])],
        middleware=[
            Middleware(identity_gate.RequestIdentityGate),
            Middleware(audit_hooks.AuditSessionNote),
        ],
    )


def test_the_first_request_of_each_tab_writes_one_session_line(
    on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.components.audit_actor import tab_tag

    monkeypatch.setattr(identity_gate, "gate_identity", lambda scope: _identity("Demo.User"))
    app = _app()

    for tab in ("tab-a", "tab-a", "tab-b", "tab-a"):
        assert http(app, "GET", "/api/v1/me", headers={"x-capa-tab": tab}).status == 200
    assert http(app, "GET", "/api/v1/me").status == 200

    lines = [line for line in recorder.take_pending() if line["ev"] == "session_created"]
    assert [line["tab8"] for line in lines] == [tab_tag("tab-a"), tab_tag("tab-b")]
    assert {(line["actor"], line["sid8"], line["ip"]) for line in lines} == {
        ("demo.user", "sid-demo", "")
    }
    assert all(line["verified"] for line in lines)


def test_no_identity_means_no_session_line(on: None) -> None:
    app = _app()

    assert http(app, "GET", "/api/v1/me", headers={"x-capa-tab": "tab-a"}).status == 200

    assert recorder.take_pending() == []


def test_a_new_login_bundle_in_the_same_tab_writes_a_new_session_line(on: None) -> None:
    for sid in ("sid-one-0001", "sid-one-0001", "sid-two-0002"):
        with bound(RequestIdentity(identity=_identity(sid=sid), tab="tab-a")):
            audit_hooks.note_session()

    assert [line["sid8"] for line in recorder.take_pending()] == ["sid-one-", "sid-two-"]


def test_the_session_memory_is_bounded() -> None:
    memory = audit_hooks._SessionMemory(limit=2)

    assert [memory.first("s", tab) for tab in ("a", "b", "a", "c", "b")] == [
        True,
        True,
        False,
        True,
        True,
    ]


def test_the_drain_timer_stands_once_on_a_local_server_and_writes_on_stop(
    on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation import sync_boot

    monkeypatch.setattr(sync_boot, "is_managed", lambda: False)
    assert audit_hooks.start_drain_timer(seconds=60.0) is True
    assert audit_hooks.start_drain_timer(seconds=60.0) is True
    names = [thread.name for thread in threading.enumerate()]
    assert names.count(audit_hooks.DRAIN_THREAD_NAME) == 1

    recorder.record("session_created", actor="demo.user", verified=True)
    audit_hooks.stop_drain_timer()

    assert audit_hooks.drain_timer_running() is False
    assert recorder.pending_count() == 0
    written = list(spool.spool_dir().glob("*.jsonl"))
    assert written
    texts = "".join(path.read_text(encoding="utf-8") for path in written)
    assert '"ev":"session_created"' in texts


def test_the_drain_timer_leaves_managed_servers_to_the_sync_worker(
    on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation import sync_boot

    monkeypatch.setattr(sync_boot, "is_managed", lambda: True)

    assert audit_hooks.start_drain_timer(seconds=60.0) is False
    assert audit_hooks.drain_timer_running() is False


def _child(code: str) -> list[str]:
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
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
    return list(json.loads(done.stdout.strip().splitlines()[-1]))


def test_the_audit_hooks_do_not_bring_streamlit() -> None:
    loaded = _child(
        "import json, sys\n"
        "import capa_simulation.api.audit_hooks\n"
        "print(json.dumps(sorted(n for n in sys.modules if n.split('.')[0] == 'streamlit')))\n"
    )

    assert loaded == []


def test_the_streamlit_entry_does_not_bring_the_new_server() -> None:
    loaded = _child(
        "import json, sys\n"
        "import capa_server\n"
        "print(json.dumps(sorted(n for n in sys.modules if n.startswith('capa_simulation.api'))))\n"
    )

    assert loaded == []

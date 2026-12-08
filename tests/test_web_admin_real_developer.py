# Purpose: 새 서버 Admin 창구가 문지기 신원으로 실제 개발자에게만 열리고 관리자에게 막히는지 본다.

"""Admin 몫 창구 — 장부 C6.

운영 + 통합인증 켜짐 서버에서 Admin 창구(`/views/admin-area` · `/admin/…`)를 문지기를 꽂은 새 서버로
부른다. 신원은 서명 쿠키(실제 기동 `start_sso` 가 읽은 명단 · 등급 파일)에서 온다.

- 관리자(`demo.manager`)는 모두 403(Admin 은 개발자 등급).
- 실제 개발자(`demo.dev` — 환경변수 개발자)는 모두 지난다 — 그 가운데 **실제 개발자 신원**이 한 번
  더 있어야 하는 창구(접속 기록 · 동기화 올리기 · 사내 DB 계정 셋 · 부하 예외 · 부대공정 끄기 ·
  다시 켜기 · 운영의 공지 셋)도. 신원이 칸에 오기 전에는 개발자 등급도 그 창구에서 403 이었다
  (route-grades 실측 `not_admin` · `locked`).

빈 본문이라 벽 뒤 본문 검사(422) · 업무 거절(409)에서 끝나는 창구가 많다 — 이 시험은 벽만 본다.
네트워크 · 파일에 닿는 안쪽(사내 DB 계정 지우기)은 기록하는 대역으로 바꾸고, 운영 자리 판정
(`production_place` — 동기화 `managed` + S3)과 감사 기록 켜짐은 참으로 둔다(신원 벽만 남긴다).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any, Final

import pytest
from asgi_driver import http
from grade_support import GRADE_ACCOUNTS
from starlette.routing import Route
from web_sso_support import (
    API,
    api_headers,
    plugged,
    session_cookie,
    start_operational,
    warm,
    write_www,
)

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.app import api_app
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, runtime

# 개발자 등급 위에 실제 개발자 신원이 한 번 더 있어야 하는 창구(운영 + 켜짐).
REAL_DEVELOPER: Final = frozenset(
    {
        ("GET", "/admin/audit"),
        ("POST", "/admin/sync/upload"),
        ("PUT", "/admin/bdq-login"),
        ("DELETE", "/admin/bdq-login"),
        ("PUT", "/admin/bdq-login/token"),
        ("POST", "/admin/route-exceptions"),
        ("POST", "/admin/extra-process/off"),
        ("POST", "/admin/extra-process/resume"),
        ("POST", "/admin/notice/check"),
        ("POST", "/admin/notice"),
        ("POST", "/admin/notice/withdraw"),
    }
)
GRADE_CODES: Final = frozenset({"grade", "admin_locked", "not_admin", "locked"})


def _admin_routes() -> list[tuple[str, str]]:
    node: Any = api_app()
    while not hasattr(node, "routes"):
        node = node.app
    found: list[tuple[str, str]] = []
    for route in node.routes:
        if not isinstance(route, Route):
            continue
        if not (route.path.startswith("/admin") or route.path == "/views/admin-area"):
            continue
        for method in sorted(route.methods or ()):
            if method != "HEAD":
                found.append((method, route.path))
    return found


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("admindb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = plugged(create_host(write_www(tmp_path_factory.mktemp("www")), data_dir=folder))
    warm(built)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


@pytest.fixture
def inner_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """벽 뒤 안쪽 대역 — 운영 자리 · 감사 켜짐은 참, 사내 DB 계정 지우기는 부름만 적는다."""
    from capa_simulation import extra_process_intake
    from capa_simulation.audit import recorder
    from capa_simulation.io import bdq_login
    from capa_simulation.io import bdq_login_store as store

    calls: list[str] = []

    def forget(target: Any = None) -> Any:
        calls.append("forget_login")
        return store.WriteResult(False, "시험 대역")

    monkeypatch.setattr(extra_process_intake, "production_place", lambda: True)
    monkeypatch.setattr(recorder, "enabled", lambda: True)
    monkeypatch.setattr(bdq_login, "forget_login", forget)
    return calls


def _call(served: Any, method: str, path: str, cookie: str) -> tuple[int, str | None]:
    target = API + re.sub(r"\{(\w+)(?::\w+)?\}", "x", path)
    body = b"" if method == "GET" else b"{}"
    response = http(served, method, target, headers=api_headers(cookie), body=body)
    try:
        code = json.loads(response.body).get("error")
    except ValueError:
        code = None
    return response.status, code


def test_every_real_developer_route_is_an_admin_route() -> None:
    assert REAL_DEVELOPER <= set(_admin_routes())


def test_a_manager_is_refused_on_every_admin_route(
    served: Any, monkeypatch: pytest.MonkeyPatch, inner_calls: list[str]
) -> None:
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.MANAGER])

    results = {key: _call(served, *key, cookie) for key in _admin_routes()}

    open_ones = {key: got for key, got in results.items() if got[0] != 403}
    assert open_ones == {}
    assert {code for _status, code in results.values()} <= GRADE_CODES
    assert inner_calls == []


def test_the_real_developer_passes_every_admin_wall(
    served: Any, monkeypatch: pytest.MonkeyPatch, inner_calls: list[str]
) -> None:
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.DEVELOPER])

    results = {key: _call(served, *key, cookie) for key in _admin_routes()}

    walled = {key: got for key, got in results.items() if got[0] == 403 or got[1] in GRADE_CODES}
    assert walled == {}
    assert results[("GET", "/admin/audit")][0] == 200
    assert inner_calls == ["forget_login"], "사내 DB 계정 지우기가 벽을 지나 안쪽까지 갔다"

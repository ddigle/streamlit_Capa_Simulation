# Purpose: 새 서버 신원 칸이 쿠키를 다시 검증해 등급 넷을 지금 앱과 같게 가르고 섞지 않는지 본다.

"""신원 칸(`api/identity_gate.py`) — 장부 C2.

- 켜짐 + 문지기 있음이면 요청마다 세션 쿠키를 다시 검증한 신원이 칸에 담기고, 새 서버 판정기
  (`request_context.api_caller`)의 등급이 지금 앱 판정기(`components/sso_identity.real_caller` —
  같은 쿠키)와 같다. 등급 벽은 판정 결과(`Caller`) 하나만 보므로 같은 `Caller` 면 모든 동작의
  거절 · 통과가 같다.
- 꺼짐 · 문지기 없이 뜬 서버 · 신원이 아닌 쿠키는 칸이 빈다(열람 — 지금 앱 「문지기 없이 시작됨」
  멈춤의 짝).
- 서로 다른 계정의 요청 30건을 한꺼번에 보내도 신원 · 탭 표지가 섞이지 않고, 끝나면 칸이 빈다.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import _http, http
from grade_support import GRADE_ACCOUNTS
from sso_support import tamper_signature
from web_sso_support import API, api_headers, session_cookie, start_operational, warm, write_www

from capa_simulation import settings
from capa_simulation.api import calc_entry, identity_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context, runtime
from capa_simulation.auth.identity import Identity
from capa_simulation.auth.tokens import issue_session


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("identitydb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    # 문지기 없이 새 서버 신원 칸만 — 칸의 몫(쿠키 다시 검증)만 잰다. 문지기를 꽂은 길은
    # `test_web_session_gate` 가 본다.
    built = create_host(write_www(tmp_path_factory.mktemp("www")), data_dir=folder)
    warm(built)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _scope(cookie: str | None) -> dict[str, Any]:
    headers = [] if cookie is None else [(b"cookie", cookie.encode("latin-1"))]
    return {"type": "http", "headers": headers}


def _me(served: Any, cookie: str | None, tab: str = "tab-me") -> tuple[int, dict[str, Any]]:
    response = http(served, "GET", f"{API}/me", headers=api_headers(cookie, x_capa_tab=tab))
    return response.status, json.loads(response.body)


def test_the_slot_stays_empty_while_sso_is_off() -> None:
    """꺼짐 개발 길은 지금처럼 신원이 없다(쿠키가 있어도 보지 않는다)."""
    runtime.mark_gate_installed()
    assert identity_gate.gate_identity(_scope("capa_session=anything")) is None


def test_without_the_gate_no_identity_is_handed_over(monkeypatch: pytest.MonkeyPatch) -> None:
    """켜짐인데 문지기가 서지 않았으면(진입 파일 밖에서 뜸) 유효한 쿠키도 넘기지 않는다 — 열람."""
    cfg = start_operational(monkeypatch, gate_built=False)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.DEVELOPER])
    assert not runtime.gate_installed()

    assert identity_gate.gate_identity(_scope(cookie)) is None

    runtime.mark_gate_installed()
    found = identity_gate.gate_identity(_scope(cookie))
    assert isinstance(found, Identity) and found.loginid == GRADE_ACCOUNTS[grades.DEVELOPER]


def test_split_cookie_headers_are_joined_like_the_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 이름의 쿠키 머리가 여럿(HTTP/2 앞단)이어도 문지기와 같이 이어 읽는다."""
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR])
    scope = {"type": "http", "headers": [(b"cookie", b"other=1"), (b"cookie", cookie.encode())]}

    found = identity_gate.gate_identity(scope)

    assert isinstance(found, Identity) and found.loginid == GRADE_ACCOUNTS[grades.EDITOR]


@pytest.mark.parametrize("grade", grades.GRADES)
def test_four_grades_are_judged_like_the_current_app(
    served: Any, grade: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 쿠키로 새 서버 「나」 의 등급 · 판정기와 지금 앱 판정기(`real_caller`)가 같다."""
    from capa_simulation.components import sso_identity

    cfg = start_operational(monkeypatch)
    account = GRADE_ACCOUNTS[grade]
    token, _claims = issue_session(cfg, loginid=account, name=None, dept=None, now=int(time.time()))
    cookie = f"{cfg.session_cookie}={token}"

    status, body = _me(served, cookie)
    assert status == 200, body
    me = body["data"]
    assert me["signed_in"] is True and me["loginid"] == account
    assert me["grade"] == grade and me["unrestricted"] is False and me["sign_in_ended"] is None

    held = request_context.RequestIdentity(identity_gate.gate_identity(_scope(cookie)))
    with request_context.bound(held):
        new_caller = request_context.api_caller()
    monkeypatch.setattr(sso_identity, "session_cookies", lambda: {cfg.session_cookie: token})
    monkeypatch.setattr(sso_identity, "script_context_present", lambda: True)
    current_caller = sso_identity.real_caller()
    assert new_caller == current_caller == grades.Caller(grade)

    def allowed(who: grades.Caller) -> set[str]:
        return {name for name in grades.ACTIONS if grades.at_least(who.grade, grades.need_of(name))}

    assert allowed(new_caller) == allowed(current_caller)


def test_a_cookie_that_is_not_an_identity_leaves_the_slot_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """끝난 · 위조 · 명단 밖 쿠키는 칸이 빈다(판정기는 열람)."""
    cfg = start_operational(monkeypatch)
    long_ago = int(time.time()) - 3 * 24 * 3600
    expired = session_cookie(cfg, GRADE_ACCOUNTS[grades.MANAGER], now=long_ago)
    stranger = session_cookie(cfg, "demo.stranger")
    name, _, token = session_cookie(cfg, GRADE_ACCOUNTS[grades.MANAGER]).partition("=")
    forged = f"{name}={tamper_signature(token)}"

    for cookie in (expired, stranger, forged):
        assert identity_gate.gate_identity(_scope(cookie)) is None, cookie[:24]
        with request_context.bound(request_context.RequestIdentity(None)):
            assert request_context.api_caller() == grades.Caller(grades.VIEWER)


def test_thirty_mixed_requests_never_swap_identities(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계정 넷의 요청 30건을 한꺼번에 — 응답마다 제 쿠키의 신원 · 등급 · 탭이고 끝나면 칸이 빈다."""
    cfg = start_operational(monkeypatch)
    accounts = list(GRADE_ACCOUNTS.items())
    plan = [(accounts[index % 4], f"tab-mix-{index:02d}") for index in range(30)]
    cookies = {account: session_cookie(cfg, account) for _grade, account in accounts}

    async def fire() -> list[Any]:
        return await asyncio.gather(
            *[
                _http(
                    served,
                    "GET",
                    f"{API}/me",
                    api_headers(cookies[account], x_capa_tab=tab),
                    [b""],
                )
                for (_grade, account), tab in plan
            ]
        )

    responses = asyncio.run(fire())

    for ((grade, account), tab), response in zip(plan, responses, strict=True):
        assert response.status == 200, response.text
        me = json.loads(response.body)["data"]
        assert (me["loginid"], me["grade"], me["tab"]) == (account, grade, tab)
    assert request_context.current() is None


def test_the_identity_slot_imports_no_streamlit(tmp_path: Path) -> None:
    """신원 칸은 Streamlit 을 들이지 않는다(하위 프로세스)."""
    import subprocess
    import sys

    from child_env import narrow_child_env

    root = Path(__file__).resolve().parents[1]
    code = (
        "import sys\n"
        "import capa_simulation.api.identity_gate\n"
        "raise SystemExit(1 if any(m == 'streamlit' or m.startswith('streamlit.')"
        " for m in sys.modules) else 0)\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(root / "src")}),
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stdout + done.stderr

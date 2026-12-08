# Purpose: 새 서버 통합인증 묶음의 경로 · 문지기 · 창구 401 · 저장 출처 · 쿠키 잇기 · 꽂힘을 본다.

"""새 서버 통합인증 묶음(`api/session_gate.py`) — 장부 C1 · C3 · C4 · C5.

새 서버를 꺼짐으로 지은 뒤(`host._check_startable` 는 통합 뒤 걷는다) 묶음을 꽂을 줄과 같은 차례로
두르고(`web_sso_support.plugged`) 운영 + 켜짐으로 기동한다(`session_gate.start_sso`).

- C1 문지기는 맨 바깥 — 상태 검사만 공개, 쿠키 없는 최상위 탐색은 IdP 302, 그 밖 401, 모듈 창
  (`/m`)의 http · websocket 도 덮는다. 경로 여섯 · 공지 물음이 선다. 막힘은 설정 화면. 켜짐인데
  문지기 · 경로가 없으면 기동 거절 까닭(`plug_problem`).
- C3 창구는 탐색이 아니다 — `Sec-Fetch-*` 가 없어도 401 + 까닭 머리 + JSON 봉투(`X-Capa-Api: 1`).
  화면 주소는 그대로 IdP 로.
- C4 저장 요청 출처 — 탭 표지가 없거나 Origin · `Sec-Fetch-Site` 가 다른 출처면 403(쿠키보다 먼저),
  같은 출처 + 탭 표지면 통과, 꺼짐은 보지 않는다.
- C5 지금 입구(`auth.server` 경로 + 문지기 — `capa_server.py` 가 붙이는 것)가 발급한 세션 쿠키를
  새 서버가 받고, 새 서버 로그아웃 뒤 같은 쿠키는 401.
- 지금 Streamlit 입구(`capa_server.py`)는 새 서버 꾸러미(`capa_simulation.api`)를 들이지 않는다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from asgi_driver import AsgiResponse, http, websocket_connect
from grade_support import GRADE_ACCOUNTS
from sso_support import AUTHORIZE_URL, PUBLIC_URL, id_token_claims, make_id_token
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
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
from capa_simulation.api import calc_entry, session_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, names, runtime
from capa_simulation.auth import server as auth_server
from capa_simulation.auth.config import SsoMode

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NAVIGATE = {"sec-fetch-mode": "navigate", "sec-fetch-dest": "document", "sec-fetch-site": "none"}
FORM = {"content-type": "application/x-www-form-urlencoded"}
# 창구 쓰기 가운데 등급 없이 누구나 닿는 것(화면 오류 한 줄 — 지금 앱도 서버 로그 한 줄).
OPEN_WRITE = f"{API}/shell/screen-failure"


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("sessiondb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = plugged(create_host(write_www(tmp_path_factory.mktemp("www")), data_dir=folder))
    warm(built)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _envelope(response: AsgiResponse) -> dict[str, Any]:
    assert response.header("x-capa-api") == "1", response.headers
    assert response.header("cache-control") == "no-store"
    body: dict[str, Any] = json.loads(response.body)
    assert set(body) >= {"data", "alerts", "versions", "error", "message"}
    return body


def _post(served: Any, target: str, headers: dict[str, str]) -> AsgiResponse:
    return http(served, "POST", target, headers=headers, body=b"{}")


# --------------------------------------------------------------------------- C1 문지기 · 경로
def test_only_health_is_public_and_navigation_goes_to_the_idp(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    start_operational(monkeypatch)

    health = http(served, "GET", "/_stcore/health")
    assert (health.status, health.text) == (200, "ok")
    screen = http(served, "GET", "/static_capa?tab=1", headers=NAVIGATE)
    assert screen.status == 302
    assert (screen.header("location") or "").startswith(AUTHORIZE_URL)
    asset = http(served, "GET", "/assets/index-abc.js", headers={"sec-fetch-mode": "no-cors"})
    assert asset.status == 401
    assert asset.header(names.REASON_HEADER) == names.REASON_OTHER


def test_login_routes_and_the_notice_stand_on_the_new_server(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """경로 여섯 · 공지 물음이 새 서버의 평문 404 보다 앞에 선다."""
    cfg = start_operational(monkeypatch)

    login = http(served, "GET", f"{names.LOGIN_PATH}?next=%2Fstatic_capa")
    assert login.status == 302
    query = parse_qs(urlsplit(login.header("location") or "").query)
    assert query["redirect_uri"] == [f"{PUBLIC_URL}{names.CALLBACK_PATH}"], (
        "콜백 주소는 지금과 같다"
    )
    assert http(served, "GET", names.ERROR_PATH).status != 404
    assert http(served, "GET", names.REFRESH_PATH).status == 405
    # 공지 물음은 탐색으로 보지 않는다(Sec-Fetch 가 없어도) — 신원이 없으면 401, 있으면 공지.
    bare = http(served, "GET", names.NOTICE_PATH)
    assert bare.status == 401 and bare.header(names.REASON_HEADER) == names.REASON_OTHER
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])
    notice = http(served, "GET", names.NOTICE_PATH, headers={"cookie": cookie})
    assert notice.status == 200 and notice.header("cache-control") == "no-store"
    assert isinstance(json.loads(notice.body), dict)


def test_the_module_window_http_and_websocket_are_covered(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`/m` 아래(모듈 창 손님)도 문지기 안 — 쿠키 없는 websocket 은 수락 전 닫힌다."""
    start_operational(monkeypatch)

    socket = websocket_connect(served, "/m/_stcore/stream", headers={"origin": PUBLIC_URL})
    assert socket == ("closed", 1008)
    config = http(served, "GET", "/m/_stcore/host-config", headers={"sec-fetch-mode": "cors"})
    assert config.status == 401
    navigation = http(served, "GET", "/m/", headers=NAVIGATE)
    assert navigation.status == 302


def test_broken_settings_show_the_setup_page_and_the_api_a_json_503(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sso_support import use_config

    cfg = use_config(drop=[names.ENV_SIGNING_CERT])
    runtime.mark_gate_installed()
    assert cfg.mode is SsoMode.BROKEN

    assert http(served, "GET", "/_stcore/health").status == 200
    page = http(served, "GET", "/")
    assert page.status == 200 and "text/html" in (page.header("content-type") or "")
    refused = http(served, "GET", f"{API}/me")
    assert refused.status == 503
    assert _envelope(refused)["error"] == session_gate.UNAVAILABLE_CODE


def test_off_mode_keeps_todays_development_path(served: Any) -> None:
    """꺼짐은 지금과 같다 — 로그인 없이 창구가 열리고 출처를 보지 않으며 경로는 404, 공지는 낸다."""
    assert runtime.config().mode is SsoMode.OFF

    me = http(served, "GET", f"{API}/me", headers={"x-capa-tab": "tab-off"})
    assert me.status == 200 and json.loads(me.body)["data"]["signed_in"] is False
    no_tab = _post(served, OPEN_WRITE, {"content-type": "application/json"})
    assert no_tab.status != 403
    assert http(served, "GET", names.LOGIN_PATH).status == 404
    assert http(served, "GET", names.NOTICE_PATH).status == 200


def test_plug_problem_refuses_a_server_without_the_gate_or_the_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """켜짐 · 막힘에서 문지기나 콜백 경로가 빠지면 까닭 한 줄 — 꺼짐은 늘 None."""
    gate = session_gate.sso_middleware()
    routes = session_gate.sso_routes()
    assert session_gate.plug_problem([], []) is None

    start_operational(monkeypatch)
    assert "문지기" in (session_gate.plug_problem(routes, []) or "")
    assert "로그인 경로" in (session_gate.plug_problem([], gate) or "")
    other = [Middleware(GZipMiddleware)]
    assert session_gate.plug_problem(routes, other) is not None
    assert session_gate.plug_problem(routes, gate) is None


# --------------------------------------------------------------------------- C3 창구 401
def test_api_requests_are_never_navigation(served: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """앞단이 Sec-Fetch-* 를 떼도 창구 GET 은 401 봉투 — 화면 주소 GET 은 그대로 IdP 로."""
    start_operational(monkeypatch)

    for target in (f"{API}/me", f"{API}/shell/status", "/api/unknown", "/api"):
        refused = http(served, "GET", target)
        assert refused.status == 401, target
        assert refused.header("location") is None
        assert refused.header(names.REASON_HEADER) == names.REASON_OTHER
        assert _envelope(refused)["error"] == session_gate.LOGIN_REQUIRED_CODE
    assert http(served, "GET", "/static_capa").status == 302


def test_the_api_401_carries_the_same_reason_words_as_the_gate(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """명단 밖은 `denied`, 끝난 쿠키는 `other` — 띠가 글을 고른다."""
    import time

    cfg = start_operational(monkeypatch)
    stranger = session_cookie(cfg, "demo.stranger")
    expired = session_cookie(cfg, GRADE_ACCOUNTS[grades.EDITOR], now=int(time.time()) - 3 * 86400)

    denied = http(served, "GET", f"{API}/me", headers={"cookie": stranger})
    assert denied.status == 401 and denied.header(names.REASON_HEADER) == names.REASON_DENIED
    ended = http(served, "GET", f"{API}/me", headers={"cookie": expired})
    assert ended.status == 401 and ended.header(names.REASON_HEADER) == names.REASON_OTHER


# --------------------------------------------------------------------------- C4 저장 출처
@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"x_capa_tab": None}, session_gate.REFUSED_TAB),
        ({"x_capa_tab": "bad tab!"}, session_gate.REFUSED_TAB),
        ({"origin": "https://evil.example.invalid"}, session_gate.REFUSED_ORIGIN),
        ({"origin": "null"}, session_gate.REFUSED_ORIGIN),
        ({"origin": "http://capa.example.invalid"}, session_gate.REFUSED_ORIGIN),
        ({"sec_fetch_site": "cross-site"}, session_gate.REFUSED_SITE),
        ({"sec_fetch_site": "same-site"}, session_gate.REFUSED_SITE),
    ],
)
def test_writes_from_elsewhere_are_refused_before_the_cookie(
    served: Any, monkeypatch: pytest.MonkeyPatch, change: dict[str, str | None], reason: str
) -> None:
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.DEVELOPER])

    for method in ("POST", "PUT", "PATCH", "DELETE"):
        refused = http(
            served, method, OPEN_WRITE, headers=api_headers(cookie, **change), body=b"{}"
        )
        assert refused.status == 403, (method, change)
        assert _envelope(refused)["error"] == session_gate.CROSS_ORIGIN_CODE
    # 쿠키가 없어도 같은 403 — 교차 출처 시도가 세션 유효 여부를 응답 차이로 알아내지 못한다.
    anonymous = _post(served, OPEN_WRITE, api_headers(None, **change))
    assert anonymous.status == 403
    events = runtime.recent_events()
    assert events[0].event == session_gate.WRITE_REFUSED_EVENT
    assert dict(events[0].fields) == {"reason": reason}, "까닭 낱말만 — 신원 · 경로 · 머리 값 없음"


def test_same_origin_writes_with_the_tab_mark_pass(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 출처 + 탭 표지면 지난다 — 앞단이 Origin · Sec-Fetch 를 떼도(탭 표지만) 지난다."""
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])

    full = _post(served, OPEN_WRITE, api_headers(cookie))
    assert full.status == 200, full.text
    stripped = _post(
        served,
        OPEN_WRITE,
        api_headers(
            cookie, origin=None, sec_fetch_site=None, sec_fetch_mode=None, sec_fetch_dest=None
        ),
    )
    assert stripped.status == 200, stripped.text
    no_cookie = _post(served, OPEN_WRITE, api_headers(None))
    assert no_cookie.status == 401


def test_reads_are_not_held_to_the_write_origin_rule(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])

    read = http(served, "GET", f"{API}/me", headers={"cookie": cookie})
    assert read.status == 200


# ------------------------------------------------------------------- C5 쿠키 · 콜백 · 로그아웃
def _today_entry() -> Starlette:
    """지금 입구가 붙이는 것 — `capa_server.py` 의 `st.App(routes=…, middleware=…)`."""
    return Starlette(routes=auth_server.sso_routes(), middleware=auth_server.sso_middleware())


def _sign_in(app: Any) -> str:
    """로그인 시작 → IdP(가짜 서명) → 콜백 — 받은 세션 쿠키 머리 값."""
    cfg = runtime.config()
    start = http(app, "GET", f"{names.LOGIN_PATH}?next=%2F")
    assert start.status == 302, start.text
    query = {
        key: values[0]
        for key, values in parse_qs(urlsplit(start.header("location") or "").query).items()
    }
    state_cookie = start.cookie(cfg.state_cookie(query["state"]))
    assert state_cookie is not None
    token = make_id_token(id_token_claims(query["nonce"], loginid=GRADE_ACCOUNTS[grades.EDITOR]))
    from urllib.parse import urlencode

    back = http(
        app,
        "POST",
        names.CALLBACK_PATH,
        headers={**FORM, "cookie": f"{state_cookie.name}={state_cookie.value}"},
        body=urlencode({"id_token": token, "state": query["state"]}).encode(),
    )
    assert back.status == 303, back.text
    issued = back.cookie(cfg.session_cookie)
    assert issued is not None and issued.value
    return f"{issued.name}={issued.value}"


def test_a_cookie_from_todays_entry_is_taken_by_the_new_server(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 비밀값 · 공개 주소 · 쿠키 이름 — 입구를 바꿔도 다시 로그인하지 않는다."""
    cfg = start_operational(monkeypatch)
    assert cfg.session_cookie == f"{names.HOST_PREFIX}{names.SESSION_COOKIE}"

    cookie = _sign_in(_today_entry())
    me = http(served, "GET", f"{API}/me", headers=api_headers(cookie))
    assert me.status == 200, me.text
    data = json.loads(me.body)["data"]
    assert (data["loginid"], data["grade"]) == (GRADE_ACCOUNTS[grades.EDITOR], grades.EDITOR)

    again = _sign_in(served)
    assert http(served, "GET", f"{API}/me", headers=api_headers(again)).status == 200
    assert http(_today_entry(), "GET", names.NOTICE_PATH, headers={"cookie": again}).status == 200


def test_after_logout_the_same_cookie_is_refused(
    served: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.MANAGER])
    assert http(served, "GET", f"{API}/me", headers=api_headers(cookie)).status == 200

    out = http(served, "GET", names.LOGOUT_PATH, headers={"cookie": cookie, **NAVIGATE})
    assert out.status == 200
    cleared = out.cookie(cfg.session_cookie)
    assert cleared is not None and cleared.deleted

    refused = http(served, "GET", f"{API}/me", headers=api_headers(cookie))
    assert refused.status == 401
    assert http(served, "GET", "/static_capa", headers={"cookie": cookie, **NAVIGATE}).status == 302


# --------------------------------------------------------------------------- 지금 입구 그대로
_ENTRY_PROBE = """
import json
import sys

import capa_server

print(json.dumps(sorted(name for name in sys.modules if name.startswith("capa_simulation.api"))))
"""


def test_the_streamlit_entry_never_imports_the_new_server_package() -> None:
    """`capa_server.py` 를 그대로 import(꺼짐 기동)한 뒤 `capa_simulation.api` 가 없다."""
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("CAPA_", "ADFS_"))
    }
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    done = subprocess.run(
        [sys.executable, "-c", _ENTRY_PROBE],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=PROJECT_ROOT,
        timeout=120,
        check=True,
    )
    assert json.loads(done.stdout.strip().splitlines()[-1]) == []


def test_the_sso_bundle_imports_no_streamlit(tmp_path: Path) -> None:
    """통합인증 묶음은 Streamlit 을 들이지 않는다(하위 프로세스)."""
    from child_env import narrow_child_env

    code = (
        "import sys\n"
        "import capa_simulation.api.session_gate\n"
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
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stdout + done.stderr

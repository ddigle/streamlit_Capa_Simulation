# Purpose: 저장소 가짜 IdP 로 새 서버에 로그인해 등급 넷의 「나」 · 쓰기 벽 · 로그아웃을 본다.

"""가짜 IdP 끝까지 — 장부 C1 · C2 · C5 를 한 길로.

저장소의 가짜 IdP(`scripts/sso_mock_idp.py` — `build_app` · `env_lines`, 합성 계정 고르기 ·
`--operational` · `--developer`)가 쓰는 환경변수 한 벌에 S3 명단(가짜 버킷 — 명단 · 등급 파일)을
더해 **실제 기동 함수**(`session_gate.start_sso`)로 띄운 새 서버(문지기를 꽂은 꼴)에 브라우저가 하는
차례 그대로 간다.

화면 주소 탐색 → IdP 302(상태 쿠키) → 가짜 IdP authorize(`as=<계정>`) → 자동 제출 폼의 숨은 칸 →
`POST /auth/callback` → 303 + 세션 쿠키 → 창구.

- 「나」 의 등급이 넷으로 갈린다(열람 · 실무자 · 관리자 · 개발자).
- 쓰기 — 실무자 벽(`PUT /equipment/manual-downtime`) · 관리자 벽(`PUT /profiles/comparison`) ·
  개발자 벽(`PUT /admin/display-order`) · 실제 개발자 벽(`POST /admin/sync/upload`)을 등급마다
  부른다: 등급 아래는 403, 위는 벽을 지난다(빈 본문이라 본문 검사 422 · 업무 409 에서 끝나는
  것도 있다 — 관리자 벽은 실제로 써서 200).
- 로그아웃 뒤 같은 쿠키는 401.

포트를 열지 않는다(ASGI 를 바로 부른다). 값은 모두 합성(`demo.*` · `*.invalid` · 루프백)이다.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Final
from urllib.parse import urlencode, urlsplit

import pytest
from asgi_driver import AsgiResponse, http
from grade_support import (
    GRADE_ACCOUNTS,
    S3_ENVIRON,
    demo_grade_document,
    demo_list_document,
    install_fake_bucket,
)
from sso_support import environ_from_lines, hidden_field, sso_secret
from web_sso_support import API, plugged, warm, write_www

from capa_simulation import settings
from capa_simulation.api import calc_entry, session_gate
from capa_simulation.api.host import create_host
from capa_simulation.auth import access_store, grade_store, grades, names, request_context, runtime
from capa_simulation.auth.config import SsoConfig, SsoMode, load_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from sso_mock_idp import MockOptions, build_app, env_lines, make_signing_identity  # noqa: E402

APP_URL: Final = "http://127.0.0.1:8722"
NAVIGATE: Final = {"sec-fetch-mode": "navigate", "sec-fetch-dest": "document"}
# 등급마다 쓰기 벽 넷 — (방법, 경로, 본문, 그 벽의 최소 등급).
WALLS: Final[tuple[tuple[str, str, dict[str, Any], str], ...]] = (
    ("PUT", "/equipment/manual-downtime", {}, grades.EDITOR),
    ("PUT", "/profiles/comparison", {}, grades.MANAGER),
    ("PUT", "/admin/display-order", {}, grades.DEVELOPER),
    ("POST", "/admin/sync/upload", {}, grades.DEVELOPER),
)
GRADE_CODES: Final = frozenset({"grade", "admin_locked", "not_admin", "locked"})


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("e2edb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    runtime.reset()
    built = plugged(create_host(write_www(tmp_path_factory.mktemp("www")), data_dir=folder))
    warm(built)
    yield built
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


@pytest.fixture(scope="module")
def idp() -> tuple[MockOptions, Any]:
    options = MockOptions(
        port=8721,
        app_url=APP_URL,
        accounts=tuple(GRADE_ACCOUNTS.values()),
        developer=GRADE_ACCOUNTS[grades.DEVELOPER],
        operational=True,
    )
    return options, make_signing_identity()


def _start(monkeypatch: pytest.MonkeyPatch, idp: tuple[MockOptions, Any]) -> SsoConfig:
    """가짜 IdP 의 env 줄 + S3 명단 · 등급 파일로 실제 기동한다."""
    options, identity = idp
    environ = {**environ_from_lines(env_lines(options, identity, sso_secret())), **S3_ENVIRON}
    planned = load_config(environ)
    bucket = install_fake_bucket(monkeypatch)
    bucket.put(None, planned.access_object_key, access_store.render_document(demo_list_document()))
    bucket.put(
        None, grade_store.object_key(planned), grade_store.render_document(demo_grade_document())
    )
    bucket.put(None, grade_store.mark_key(planned), b'{"format": 1}')
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    runtime.reset()
    cfg = session_gate.start_sso()
    request_context.install_api_judge()
    runtime.mark_gate_installed()  # 모듈 앱은 문지기를 이미 지었다(`web_sso_support` 설명)
    assert cfg.mode is SsoMode.ON and cfg.operational
    return cfg


def _sign_in(served: Any, idp: tuple[MockOptions, Any], account: str) -> str:
    """브라우저 차례 그대로 로그인 — 세션 쿠키 머리 값."""
    cfg = runtime.config()
    options, identity = idp
    start = http(served, "GET", "/static_capa?tab=1", headers=NAVIGATE)
    assert start.status == 302, start.text
    location = start.header("location") or ""
    assert location.startswith(options.authorize_url), location
    parts = urlsplit(location)
    chosen = http(build_app(options, identity), "GET", f"{parts.path}?{parts.query}&as={account}")
    assert chosen.status == 200, chosen.text
    state = hidden_field(chosen.text, "state")
    state_cookie = start.cookie(cfg.state_cookie(state))
    assert state_cookie is not None
    back = http(
        served,
        "POST",
        names.CALLBACK_PATH,
        headers={
            "content-type": "application/x-www-form-urlencoded",
            "cookie": f"{state_cookie.name}={state_cookie.value}",
        },
        body=urlencode(
            {"id_token": hidden_field(chosen.text, "id_token"), "state": state}
        ).encode(),
    )
    assert back.status == 303, back.text
    assert (back.header("location") or "").startswith(f"{APP_URL}/static_capa")
    issued = back.cookie(cfg.session_cookie)
    assert issued is not None and issued.value
    return f"{issued.name}={issued.value}"


def _api(served: Any, method: str, path: str, cookie: str, body: Any = None) -> AsgiResponse:
    headers = {
        "cookie": cookie,
        "x-capa-tab": "tab-e2e",
        "origin": APP_URL,
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "content-type": "application/json",
    }
    raw = b"" if body is None else json.dumps(body).encode("utf-8")
    return http(served, method, API + path, headers=headers, body=raw)


@pytest.mark.parametrize("grade", grades.GRADES)
def test_sign_in_through_the_mock_idp_and_meet_the_walls_of_each_grade(
    served: Any, idp: tuple[MockOptions, Any], grade: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _start(monkeypatch, idp)
    account = GRADE_ACCOUNTS[grade]
    cookie = _sign_in(served, idp, account)

    me = _api(served, "GET", "/me", cookie)
    assert me.status == 200, me.text
    data = json.loads(me.body)["data"]
    assert (data["signed_in"], data["loginid"], data["grade"]) == (True, account, grade)

    for method, path, body, need in WALLS:
        response = _api(served, method, path, cookie, body)
        code = json.loads(response.body).get("error")
        if grades.at_least(grade, need):
            assert response.status != 403 and code not in GRADE_CODES, (grade, path, code)
        else:
            assert response.status == 403 and code in GRADE_CODES, (grade, path, code)
    if grades.at_least(grade, grades.MANAGER):
        assert _api(served, "PUT", "/profiles/comparison", cookie, {}).status == 200

    out = http(served, "GET", names.LOGOUT_PATH, headers={"cookie": cookie, **NAVIGATE})
    assert out.status == 200
    assert _api(served, "GET", "/me", cookie).status == 401

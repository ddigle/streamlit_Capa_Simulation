# Purpose: 새 서버 통합인증 시험 도우미 — 문지기를 꽂은 새 서버 · 운영 + 켜짐 등급 · 쿠키 · 머리.

"""새 서버(`capa_simulation.api`) 통합인증 시험 재료.

- `plugged` — 새 서버 앱(`host.create_host`)에 통합인증 묶음(`api/session_gate`)을 **꽂을 줄과 같은
  차례**로 두른다: 경로 여섯 · 공지 물음이 새 서버의 `/auth/*` · `/capa/*` 평문 404 보다 앞, 문지기
  `SessionGate` 가 맨 바깥(그 안쪽에 새 서버의 압축 · 신원 칸). `host.py` 에 꽂는 줄은 입구 갈래가
  쓰므로, 그 전에는 이 두름으로 같은 길을 잰다.
- `start_operational` — 운영(`APP_ENV=prod`) + 통합인증 켜짐 + S3 명단(가짜 버킷)에 명단 · 등급 파일
  한 벌을 올린 환경변수로 **실제 기동 함수**(`session_gate.start_sso`)를 부르고, 새 서버 판정기를
  꽂는다. 넷 계정(`grade_support.GRADE_ACCOUNTS` — 합성 `demo.*`)의 등급 · 판정기 꽂힘 · 비밀값이
  환경에서 빠진 것을 단언한다(헛돌기 막음 — 환경변수 명단이면 실무자 · 관리자가 열람으로 읽힌다).
- `session_cookie` · `api_headers` — 그 계정의 세션 쿠키와 같은 출처 화면이 싣는 창구 머리 한 벌.

시험 빌드 입구(`host.create_host`)는 켜짐 설정이면 뜨지 않으므로(`host._check_startable` — C-DEP
입구만 지난다) 꺼짐으로 지은 뒤 켜짐으로 바꾼다(`test_web_grade_preview` 와 같은 차례). 값은 모두
합성이다(네트워크 없음).
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

import pytest
from asgi_driver import http
from grade_support import (
    GRADE_ACCOUNTS,
    S3_ENVIRON,
    demo_grade_document,
    demo_list_document,
    install_fake_bucket,
)
from sso_support import AUTHORIZE_URL, CLIENT_ID, ISSUER, PUBLIC_URL, signing, sso_secret
from starlette.applications import Starlette
from starlette.routing import Mount

from capa_simulation.api import session_gate
from capa_simulation.auth import access_store, grade_store, grades, names, request_context
from capa_simulation.auth.config import SsoConfig, SsoMode, load_config
from capa_simulation.auth.tokens import issue_session

INDEX: Final = "<!doctype html><title>Capa</title><div id=root></div>"
TAB: Final = "tab-sso-1"
API: Final = "/api/v1"


def write_www(root: Path) -> Path:
    """가짜 빌드 결과물(`index.html` 하나)."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


def plugged(host_app: Any) -> Starlette:
    """새 서버 앱에 통합인증 묶음을 꽂은 꼴(모듈 설명) — 바깥 → 안: 문지기 → 압축 → 신원 칸."""
    return Starlette(
        routes=[*session_gate.sso_routes(), Mount("/", app=host_app)],
        middleware=session_gate.sso_middleware(),
    )


def operational_environ(overrides: Mapping[str, str] | None = None) -> dict[str, str]:
    """운영 + 켜짐 + S3 명단 환경변수 한 벌(합성) — 개발자는 환경변수 개발자이기도 하다."""
    environ = {
        names.ENV_CLIENT_ID: CLIENT_ID,
        names.ENV_SECRET: sso_secret(),
        names.ENV_APP_ENV: "prod",
        names.ENV_AUTHORIZE_URL: AUTHORIZE_URL,
        names.ENV_ISSUER: ISSUER,
        names.ENV_SIGNING_CERT: signing().der_b64,
        names.ENV_PUBLIC_URL: PUBLIC_URL,
        names.ENV_ACCESS_ADMINS: GRADE_ACCOUNTS[grades.DEVELOPER],
        **S3_ENVIRON,
    }
    environ.update(overrides or {})
    return environ


def start_operational(
    monkeypatch: pytest.MonkeyPatch,
    overrides: Mapping[str, str] | None = None,
    *,
    gate_built: bool = True,
) -> SsoConfig:
    """명단 · 등급 파일을 가짜 버킷에 올리고 환경변수를 세운 뒤 `session_gate.start_sso()` 로
    기동한다(모듈 설명의 단언까지).

    `gate_built` 면 「문지기 있음」 표지를 다시 세운다 — 실제 서버는 기동 뒤 첫 요청에서 문지기를
    짓지만, 모듈 하나가 함께 쓰는 앱은 문지기를 이미 지었고 기동(`runtime.reset`)이 표지를
    지운다."""
    from capa_simulation.auth import runtime

    environ = operational_environ(overrides)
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
    assert cfg.operational and cfg.mode is SsoMode.ON, "운영 + 통합인증 켜짐이어야 한다"
    assert access_store.is_on(cfg), "S3 명단이 켜져야 등급 파일을 읽는다"
    assert grades.caller_source() is request_context.api_caller, "새 서버 판정기가 꽂혀야 한다"
    import os

    for name in names.WITHHELD_ENVIRONMENT:
        assert name not in os.environ, f"기동이 {name} 을 환경에서 빼야 한다"
    for grade, account in GRADE_ACCOUNTS.items():
        assert grade_store.grade_of(cfg, account) == grade, (account, grade)
    if gate_built:
        runtime.mark_gate_installed()
    return cfg


def session_cookie(cfg: SsoConfig, loginid: str, *, now: int | None = None) -> str:
    """그 계정의 세션 쿠키 머리 값(`이름=토큰`)."""
    moment = int(time.time()) if now is None else now
    token, _ = issue_session(cfg, loginid=loginid, name=None, dept=None, now=moment)
    return f"{cfg.session_cookie}={token}"


def api_headers(cookie: str | None = None, **overrides: str | None) -> dict[str, str]:
    """같은 출처 화면이 창구에 싣는 머리 한 벌 — 탭 표지 · Origin(공개 주소) · Sec-Fetch(같은 출처
    fetch) · JSON. `overrides` 의 이름은 밑줄을 줄표로 바꾸고, None 이면 그 머리를 뺀다."""
    headers: dict[str, str] = {
        "x-capa-tab": TAB,
        "origin": PUBLIC_URL,
        "sec-fetch-site": "same-origin",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "content-type": "application/json",
    }
    if cookie is not None:
        headers["cookie"] = cookie
    for key, value in overrides.items():
        name = key.replace("_", "-").lower()
        if value is None:
            headers.pop(name, None)
        else:
            headers[name] = value
    return headers


def warm(app: Any) -> None:
    """꺼짐 · 운영 아님에서 첫 계산 요청을 한 번 — 빈 합성 DB 에 내장 시드를 세운다(운영 서버는
    시드를 쓰지 않는다 — `route-grades` 실측과 같은 차림)."""
    response = http(app, "GET", f"{API}/shell/status", headers={"x-capa-tab": "warm0"})
    assert response.status == 200, response.text

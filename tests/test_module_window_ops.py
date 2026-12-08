# Purpose: 모듈 창 운영 꼴 — 문지기의 /m http · websocket 덮기와 손님 행위자 · 오류 창 넘김을 잰다.

"""모듈 창의 운영 꼴(통합인증 켜짐 — `module_window` 머리 「운영 꼴」).

- **문지기는 바깥 하나.** 새 서버 앱(`api.host.create_host`)을 지금 문지기(`auth.gate.SsoGate`)로
  감싸면 `/m` 아래 화면 문서 · host-config · websocket 이 모두 쿠키를 요구한다. 쿠키 없는
  websocket 은 손님(Streamlit)을 깨우기 전에 닫힌다. 새 서버에 문지기를 꽂는 일은 입구 갈래
  몫이라 여기서는 감싼 꼴을 손으로 짓는다(지금 `capa_server.py` 가 Streamlit 앱을 감싸는 것과 같은
  자리).
- **손님 회차 행위자.** 요청 칸이 빈 손님 스크립트 스레드에서도 모듈 올리기 · 조회 줄의 「누가」 가
  쿠키를 다시 검증한 사람이다(`with_guest`). 손님 회차가 아니면 묻지 않는다.
- **띠는 바깥 틀 하나.** host-config 가 창 안 오류 창을 막는다(`blockErrorDialogs`).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http, websocket_connect
from child_env import narrow_child_env
from sso_support import LOGINID, PUBLIC_URL, use_config
from starlette.types import Receive, Scope, Send
from streamlit.testing.v1 import AppTest

from capa_simulation import module_registry, module_window
from capa_simulation.api import host
from capa_simulation.audit import recorder
from capa_simulation.auth import runtime
from capa_simulation.auth.config import SsoConfig
from capa_simulation.auth.gate import SsoGate
from capa_simulation.auth.tokens import issue_session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT_ROOT / "tests" / "fixtures" / "modules"
GUEST_SCRIPT = PROJECT_ROOT / "src" / "capa_simulation" / "module_window_page.py"
INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
ORIGIN = {"origin": PUBLIC_URL}
# 창(iframe)이 화면 문서를 받는 요청의 머리 — 401 이어야 한다(창 안에서 IdP 로 가지 않음).
IFRAME = {"sec-fetch-mode": "navigate", "sec-fetch-dest": "iframe", "sec-fetch-site": "same-origin"}
NAVIGATE = {"sec-fetch-mode": "navigate", "sec-fetch-dest": "document", "sec-fetch-site": "none"}


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    root.mkdir()
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


class _FakeGuest:
    """손님 대역 — 받은 연결 종류만 적고 websocket 은 받아 곧 닫는다(Streamlit 을 띄우지 않는다)."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self.calls.append(f"{scope['type']} {scope['path']}")
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.accept"})
            await send({"type": "websocket.close", "code": 1000})
            return
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"guest"})


@pytest.fixture
def gated(
    www: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[Any, _FakeGuest, SsoConfig]]:
    """꺼짐으로 지은 새 서버를 지금 문지기로 감싼 뒤 켜짐 설정으로 바꾼 꼴(입구 갈래가 꽂을 꼴)."""
    app = host.create_host(www)
    guest = _FakeGuest()
    monkeypatch.setattr(module_window, "guest_app", lambda: guest)
    cfg = use_config()
    yield SsoGate(app), guest, cfg
    runtime.reset()


def _cookie(cfg: SsoConfig) -> dict[str, str]:
    token, _ = issue_session(cfg, loginid=LOGINID, name=None, dept=None, now=int(time.time()))
    return {"cookie": f"{cfg.session_cookie}={token}"}


# ------------------------------------------------------------------ 문지기가 /m 을 덮는다


def test_a_window_websocket_without_a_cookie_is_closed_before_the_guest_wakes(
    gated: tuple[Any, _FakeGuest, SsoConfig],
) -> None:
    app, guest, _cfg = gated

    assert websocket_connect(app, "/m/_stcore/stream", headers=ORIGIN) == ("closed", 1008)
    assert guest.calls == []


def test_a_window_websocket_with_a_cookie_and_the_origin_reaches_the_guest(
    gated: tuple[Any, _FakeGuest, SsoConfig],
) -> None:
    app, guest, cfg = gated

    result = websocket_connect(app, "/m/_stcore/stream", headers={**ORIGIN, **_cookie(cfg)})

    assert result == "accepted"
    assert guest.calls == ["websocket /m/_stcore/stream"]


def test_a_window_websocket_from_another_origin_is_closed_even_with_a_cookie(
    gated: tuple[Any, _FakeGuest, SsoConfig],
) -> None:
    app, guest, cfg = gated
    headers = {"origin": "https://elsewhere.example.invalid", **_cookie(cfg)}

    assert websocket_connect(app, "/m/_stcore/stream", headers=headers) == ("closed", 1008)
    assert guest.calls == []


@pytest.mark.parametrize(
    "path",
    ["/m/mod-demo_ok-main", "/m/_stcore/host-config", "/m/_stcore/health", "/m/app/static/x"],
)
def test_window_http_without_a_cookie_is_401_inside_the_frame(
    gated: tuple[Any, _FakeGuest, SsoConfig], path: str
) -> None:
    """창 안 요청은 401 — 창 안에서 통합인증 서버로 가지 않는다. `/m/_stcore/health` 는 공개가
    아니다(공개는 뿌리 `/_stcore/health` 정확 일치뿐)."""
    app, guest, _cfg = gated

    assert http(app, "GET", path, headers=IFRAME).status == 401
    assert guest.calls == []


def test_a_window_address_opened_in_the_address_bar_goes_to_the_idp(
    gated: tuple[Any, _FakeGuest, SsoConfig],
) -> None:
    app, _guest, _cfg = gated

    response = http(app, "GET", "/m/mod-demo_ok-main", headers=NAVIGATE)

    assert response.status == 302


def test_the_root_health_stays_public_and_the_window_passes_with_a_cookie(
    gated: tuple[Any, _FakeGuest, SsoConfig],
) -> None:
    app, guest, cfg = gated

    assert http(app, "GET", "/_stcore/health").text == "ok"
    config = http(app, "GET", "/m/_stcore/host-config", headers={**IFRAME, **_cookie(cfg)})
    page = http(app, "GET", "/m/mod-demo_ok-main", headers={**IFRAME, **_cookie(cfg)})

    assert config.status == 200
    assert json.loads(config.body)["blockErrorDialogs"] is True
    assert page.status == 200 and "window.__streamlit" in page.text
    assert guest.calls == [], "화면 문서 · host-config 는 손님을 깨우지 않는다"


# ------------------------------------------------------------------ 띠는 바깥 틀 하나


def test_the_window_hands_its_error_dialogs_to_the_outer_frame(www: Path) -> None:
    body = json.loads(http(host.create_host(www), "GET", "/m/_stcore/host-config").body)

    assert body["blockErrorDialogs"] is True
    assert body["allowedOrigins"] == ["http://127.0.0.1:8581"]


# ------------------------------------------------------------------ 손님 회차 행위자


def test_outside_a_guest_run_the_guest_actor_is_not_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.components import audit_actor

    asked: list[str] = []
    monkeypatch.setattr(module_window, "_guest_run", lambda: False)
    monkeypatch.setattr(audit_actor, "resolve", lambda: asked.append("asked"))

    assert module_window.guest_actor() is None
    assert asked == []


def test_the_request_actor_comes_first_and_the_guest_fills_only_an_empty_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from capa_simulation.components import audit_actor

    request_actor = recorder.Actor("req.user", True, "editor")
    guest_actor = recorder.Actor("guest.user", True, "viewer")
    monkeypatch.setattr(module_window, "_guest_run", lambda: True)
    monkeypatch.setattr(audit_actor, "resolve", lambda: guest_actor)

    assert module_window.with_guest(lambda: request_actor)() is request_actor
    assert module_window.with_guest(lambda: None)() is guest_actor


_NO_STREAMLIT = r"""
import sys
from capa_simulation import module_window
from capa_simulation.audit import recorder

chained = module_window.with_guest(lambda: None)
assert chained() is None
assert module_window.guest_actor() is None
assert "streamlit" not in sys.modules, sorted(m for m in sys.modules if m.startswith("streamlit"))
print("ok")
"""


def test_before_the_guest_stands_the_actor_chain_does_not_bring_in_streamlit() -> None:
    result = subprocess.run(
        [sys.executable, "-c", _NO_STREAMLIT],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}),
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().splitlines()[-1] == "ok"


@pytest.fixture
def _fixtures(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, str(FIXTURES))
    module_registry.clear_discovery_cache()
    yield
    module_registry.clear_discovery_cache()


def test_inside_a_guest_run_the_actor_is_the_cookie_verified_person(
    monkeypatch: pytest.MonkeyPatch, _fixtures: None
) -> None:
    """손님 스크립트(`module_window_page.py`)의 회차 안에서 감사 기록기가 물은 행위자는 쿠키를
    지금 다시 검증한 사람(소문자)이다 — 새 서버 해석기(요청 칸)는 그 스레드에서 비어 있다. 같은
    프로세스의 다른 스레드(요청 밖)에서는 빈 행위자다."""
    from capa_simulation import module_runtime
    from capa_simulation.auth.request_context import api_actor
    from capa_simulation.components import sso_identity

    cfg = use_config()
    try:
        token, _ = issue_session(
            cfg, loginid=LOGINID.upper(), name=None, dept=None, now=int(time.time())
        )
        monkeypatch.setattr(sso_identity, "session_cookies", lambda: {cfg.session_cookie: token})
        recorder.start(env="test", version="0", inst="t")
        recorder.set_resolver(module_window.with_guest(api_actor))
        seen: list[recorder.Actor] = []
        original = module_runtime.run_module_page

        def run_and_see(run: Any, spec: Any) -> Any:
            seen.append(recorder.resolve_actor())
            return original(run, spec)

        monkeypatch.setattr(module_runtime, "run_module_page", run_and_see)
        app = AppTest.from_file(str(GUEST_SCRIPT), default_timeout=120).run()
        app.switch_page(str(FIXTURES / "demo_ok" / "demo_ok_page.py")).run()

        assert not app.exception, [str(item.value) for item in app.exception]
        assert [actor.actor for actor in seen] == [LOGINID.lower()]
        assert seen[0].verified is True
        assert recorder.resolve_actor() == recorder.NOBODY
    finally:
        runtime.reset()


def test_the_guest_writes_no_session_line_of_its_own(
    monkeypatch: pytest.MonkeyPatch, _fixtures: None
) -> None:
    """창마다 Streamlit 세션이 서도 「세션 시작」 줄은 바깥 탭 몫이다 — 손님 회차는 그 줄을 남기지
    않는다(지금 앱도 모듈 화면은 앱 세션 하나 안)."""
    recorder.start(env="test", version="0", inst="t")
    app = AppTest.from_file(str(GUEST_SCRIPT), default_timeout=120).run()
    app.switch_page(str(FIXTURES / "demo_ok" / "demo_ok_page.py")).run()
    next(button for button in app.button if button.label == "하나 더").click().run()

    assert not app.exception
    assert [line for line in recorder.take_pending() if line.get("ev") == "session_created"] == []

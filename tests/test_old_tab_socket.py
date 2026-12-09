# Purpose: 바꾸는 날 열려 있던 옛 Streamlit 탭의 websocket 을 새 서버가 깨끗이 닫는지 지킨다.

"""옛 탭 websocket 닫기(반박 X3 · 장부 L8 과 맞물림).

입구를 바꾸는 날 열려 있던 지금 화면(Streamlit) 탭은 `/_stcore/stream` 으로 다시 붙어 본다.
새 서버에는 그 경로가 없어 뿌리 마운트(파일 내주기)까지 오는데, 파일 내주기는 http 만 받아 단언
오류로 넘어지고 uvicorn 로그에 traceback 이 쌓였다. 이제는 받고 곧바로 close 코드 1012(서버 바뀜 —
다시 붙어도 됨)로 닫는다. 그 탭을 새로 읽으면 점 없는 주소라 새 화면(`index.html`)이 선다.
통합인증 켜짐이면 쿠키 없는 websocket 은 지금처럼 문지기가 수락 전에 닫는다(1008).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http, websocket_connect, websocket_talk
from grade_support import GRADE_ACCOUNTS
from sso_support import PUBLIC_URL
from web_sso_support import plugged, session_cookie, start_operational

from capa_simulation.api import host
from capa_simulation.auth import grades, runtime

INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
# 지금 Streamlit 1.63 탭이 붙는 주소와, 같은 뿌리로 떨어지는 그 밖 짝 없는 주소.
OLD_STREAM = "/_stcore/stream"
STRAY = ("/_stcore/other", "/static_capa", "/")


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


@pytest.fixture
def gated(www: Path) -> Iterator[Any]:
    runtime.reset()
    yield plugged(host.create_host(www))
    runtime.reset()


def _closed_cleanly(messages: tuple[Any, ...]) -> None:
    assert [message["type"] for message in messages] == ["websocket.accept", "websocket.close"]
    close = messages[1]
    assert close["code"] == host.STALE_SOCKET_CLOSE == 1012
    assert close["reason"] == host.STALE_SOCKET_REASON
    assert len(close["reason"].encode("utf-8")) <= 123 and close["reason"].isascii()


@pytest.mark.parametrize("target", [OLD_STREAM, *STRAY])
def test_an_old_tab_socket_is_accepted_and_closed_with_a_code(www: Path, target: str) -> None:
    """꺼짐(시험 빌드 · 사내 PC 사본) — 짝 없는 websocket 은 단언 오류 없이 1012 로 닫힌다."""
    app = host.create_host(www)

    _closed_cleanly(websocket_talk(app, target, frames=[b"rerun"]))


def test_reloading_the_old_tab_stands_the_new_screen(www: Path) -> None:
    """닫힌 뒤 그 탭을 새로 읽으면(같은 주소 · 지금 화면 주소) 새 화면 껍데기가 선다(L8)."""
    app = host.create_host(www)
    _closed_cleanly(websocket_talk(app, OLD_STREAM, frames=[]))

    for target in ("/", "/static_capa", "/process_detail?scenario=X"):
        response = http(app, "GET", target)
        assert (response.status, response.text) == (200, INDEX), target
        assert response.header("cache-control") == "no-cache"


def test_with_sso_on_the_gate_still_closes_a_socket_without_a_cookie(
    gated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    start_operational(monkeypatch)

    assert websocket_connect(gated, OLD_STREAM, headers={"origin": PUBLIC_URL}) == ("closed", 1008)


def test_with_sso_on_a_signed_in_old_tab_is_closed_with_the_code(
    gated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """쿠키 · 출처가 맞는 옛 탭만 문지기를 지나 여기까지 온다 — 그 탭도 1012 로 깨끗이 닫힌다."""
    cfg = start_operational(monkeypatch)
    cookie = session_cookie(cfg, GRADE_ACCOUNTS[grades.VIEWER])

    messages = websocket_talk(
        gated, OLD_STREAM, headers={"origin": PUBLIC_URL, "cookie": cookie}, frames=[]
    )

    _closed_cleanly(messages)


def test_the_http_routes_are_unchanged_for_the_same_paths(www: Path) -> None:
    """websocket 갈래만 더했다 — 같은 앞머리의 http 는 지금 그대로(평문 404 · 상태 검사)."""
    app = host.create_host(www)

    assert http(app, "GET", OLD_STREAM).status == 404
    assert http(app, "GET", "/_stcore/health").text == "ok"

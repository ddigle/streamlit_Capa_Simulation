# Purpose: 새 서버의 요청 본문 전체 상한(머리 먼저 · 흘려 세기 · 413)이 지금 앱과 같은 값인지 본다.

"""요청 본문 상한(`host.BodyLimit` — 장부 B8).

지금 앱은 Streamlit 이 앱 전체 200MB 를 건다(`.streamlit/config.toml` 의 `maxUploadSize`). 새
서버는 Starlette 에 전체 상한이 없어 `request.body()` 가 통째로 읽으므로 서버가 직접 건다 —
`Content-Length` 가 넘으면 읽지 않고 413, 머리 없이 흘려 보내면 읽는 만큼 세어 넘는 순간 413. 창구
쪽은 처리 못 한 오류 봉투(500)가 아니라 413 봉투다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, Route

from capa_simulation.api import host
from capa_simulation.api.app import ApiHeaders

PROJECT_ROOT = Path(__file__).resolve().parents[1]


async def _echo_size(request: Request) -> PlainTextResponse:
    return PlainTextResponse(str(len(await request.body())))


def _shaped(limit: int) -> host.BodyLimit:
    """새 서버와 같은 꼴 — 바깥 상한 → 창구 머리 → 처리 못 한 오류 봉투 → 안쪽 Starlette."""
    inner = Starlette(routes=[Route("/read", _echo_size, methods=["POST"])])
    outer = Starlette(
        routes=[
            Mount("/api/v1", app=ApiHeaders(host.UnhandledGate(inner))),
            Route("/plain", _echo_size, methods=["POST"]),
        ]
    )
    return host.BodyLimit(outer, limit=limit)


def test_the_limit_is_the_current_apps_upload_limit() -> None:
    config = (PROJECT_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    [megabytes] = re.findall(r"^maxUploadSize\s*=\s*(\d+)\s*$", config, flags=re.MULTILINE)

    assert host.MAX_REQUEST_BYTES == int(megabytes) * 1024 * 1024


def test_a_declared_size_over_the_limit_is_refused_before_reading(tmp_path: Path) -> None:
    """300MB 를 말한 요청은 본문을 읽지 않고 413 이다 — 창구는 JSON 봉투, 그 밖은 글 한 줄."""
    app = host.create_host(tmp_path / "no-build")
    declared = {"content-length": str(300 * 1024 * 1024)}

    api = http(app, "POST", "/api/v1/none", headers=declared)
    page = http(app, "POST", "/", headers=declared)

    assert api.status == 413
    assert json.loads(api.body)["error"] == "too_large"
    # 화면이 창구 거절로 읽게(머리 없는 답은 「서버가 바뀌었다」) — 창구 공통 머리와 글을 싣는다.
    assert api.header("x-capa-api") == "1"
    assert json.loads(api.body)["message"] == host.TOO_LARGE_TEXT
    assert page.status == 413 and page.text == host.TOO_LARGE_TEXT


@pytest.mark.parametrize("target", ["/api/v1/read", "/plain"])
def test_a_streamed_body_is_counted_and_cut_with_413(target: str) -> None:
    """머리 없이 흘려 보내도 읽는 만큼 세어 넘는 순간 413 이다 — 창구 쪽도 500 봉투가 아니다."""
    app = _shaped(limit=10)

    cut = http(app, "POST", target, chunks=[b"12345", b"67890", b"X"])
    kept = http(app, "POST", target, chunks=[b"12345", b"67890"])

    assert cut.status == 413
    if target.startswith("/api/"):
        assert json.loads(cut.body)["error"] == "too_large"
    assert (kept.status, kept.text) == (200, "10")


def test_a_lying_content_length_is_still_counted() -> None:
    app = _shaped(limit=10)

    response = http(app, "POST", "/plain", headers={"content-length": "3"}, body=b"x" * 11)

    assert response.status == 413


def test_the_host_puts_the_limit_outside_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(host, "MAX_REQUEST_BYTES", 5)
    app = host.create_host(tmp_path / "no-build")

    assert http(app, "POST", "/", headers={"content-length": "6"}).status == 413
    assert http(app, "GET", host.HEALTH_PATH).status == 200

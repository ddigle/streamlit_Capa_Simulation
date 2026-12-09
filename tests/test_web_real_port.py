# Purpose: 실 포트(uvicorn)로 띄운 새 서버가 점 조각 주소 · 다른 사이트의 창구 쓰기를 막는지 본다.

"""실 포트 시험 — ASGI 를 직접 부르는 시험(`test_web_server.py`)이 흉내 내는 주소 풀기를 uvicorn 이
실제로 하는 꼴로 잰다(퍼센트 점 · 퍼센트 빗금 · 겹친 빗금 · 점 조각을 날 주소 그대로 보낸다 —
`curl --path-as-is` 와 같은 꼴, `http.client` 는 주소를 정리하지 않는다). 다른 사이트 페이지가
보내는 text/plain 창구 쓰기도 실 포트에서 잰다(통합인증 꺼짐 · 문지기 없는 입구).

진입 스크립트(`scripts/run_web_server.py` — 시험 빌드 입구, 통합인증 꺼짐)를 자식 프로세스로 한 번
띄우고 모듈 안 시험이 함께 쓴다. 결과물은 가짜(`index.html` · 지문 자산 하나 · `.vite/` 이름표).
"""

from __future__ import annotations

import http.client
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from child_env import narrow_child_env
from test_web_server import DOT_SEGMENT_TARGETS

from capa_simulation.api import host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "run_web_server.py"
INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
LABEL = '{"demo": "build-label"}'
BOOT_SECONDS = 120


@dataclass(frozen=True)
class Served:
    port: int
    log: Path


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _ask(
    port: int, method: str, target: str, headers: dict[str, str] | None = None, body: bytes = b""
) -> tuple[int, bytes]:
    """새 연결 하나로 요청 — 주소는 날 그대로 보낸다."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request(method, target, body=body or None, headers=headers or {})
        answer = connection.getresponse()
        return int(answer.status), answer.read()
    finally:
        connection.close()


def _wait_ready(port: int, server: subprocess.Popen[bytes], log: Path) -> None:
    deadline = time.monotonic() + BOOT_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            pytest.fail("새 서버가 끝남:\n" + log.read_text(encoding="utf-8", errors="replace"))
        try:
            if _ask(port, "GET", host.HEALTH_PATH)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(0.2)
    pytest.fail("새 서버가 서지 않음:\n" + log.read_text(encoding="utf-8", errors="replace"))


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Served]:
    import duckdb

    base = tmp_path_factory.mktemp("realport")
    www = base / "release"
    (www / "assets").mkdir(parents=True)
    (www / ".vite").mkdir()
    (www / "index.html").write_text(INDEX, encoding="utf-8")
    (www / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (www / ".vite" / "manifest.json").write_text(LABEL, encoding="utf-8")
    store = base / "db"
    store.mkdir()
    duckdb.connect(str(store / host.SIMULATION_DB_NAME)).close()
    home = base / "home"
    home.mkdir()
    log = base / "server.log"
    port = _free_port()
    env = narrow_child_env(
        {
            "PYTHONPATH": str(PROJECT_ROOT / "src"),
            "HOME": str(home),
            "CAPA_SSO": "off",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    command = [sys.executable, str(SCRIPT), "--port", str(port), "--www", str(www)]
    with log.open("wb") as sink:
        server = subprocess.Popen(
            [*command, "--data-dir", str(store)],
            stdout=sink,
            stderr=subprocess.STDOUT,
            cwd=base,
            env=env,
        )
    try:
        _wait_ready(port, server, log)
        yield Served(port=port, log=log)
    finally:
        server.terminate()
        try:
            server.wait(timeout=30)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=30)


def test_the_real_port_serves_the_build(served: Served) -> None:
    """견줌 — 같은 서버가 지문 자산과 화면 껍데기는 낸다(아래 404 가 빈 서버 탓이 아니다)."""
    assert _ask(served.port, "GET", "/assets/index-abc123.js") == (200, b"console.log(1)")
    assert _ask(served.port, "GET", "/static_capa") == (200, INDEX.encode())


@pytest.mark.parametrize("target", DOT_SEGMENT_TARGETS)
def test_dot_segments_on_the_real_port_never_reach_the_build_label(
    served: Served, target: str
) -> None:
    for method in ("GET", "HEAD"):
        status, body = _ask(served.port, method, target)
        assert status == 404, (method, target, status)
        assert LABEL.encode() not in body, (method, target)


def test_a_text_plain_write_from_another_site_is_refused_on_the_real_port(served: Served) -> None:
    """다른 사이트 페이지가 보내는 꼴(text/plain · 다른 Origin · 탭 표지 없음)은 403, 새 화면 꼴(탭
    표지 + 같은 출처)과 머리 없는 도구는 지난다 — 통합인증 꺼짐 · 문지기 없는 입구."""
    target = "/api/v1/shell/screen-failure"
    elsewhere = {"Origin": "https://evil.example", "Content-Type": "text/plain"}
    status, body = _ask(served.port, "POST", target, elsewhere, b"{}")
    assert status == 403 and b"cross_origin" in body, (status, body)
    screen = {
        "Origin": f"http://127.0.0.1:{served.port}",
        "Sec-Fetch-Site": "same-origin",
        "X-Capa-Tab": "tab-real1",
        "Content-Type": "application/json",
    }
    assert _ask(served.port, "POST", target, screen, b"{}")[0] == 200
    tool = {"Content-Type": "application/json"}
    assert _ask(served.port, "POST", target, tool, b"{}")[0] == 200

# Purpose: 새 서버의 uvicorn 접근 기록이 모듈 창 손님(Streamlit)이 선 뒤에도 꺼진 채인지 지킨다.

"""새 서버 접근 기록 끔(`scripts/run_web_server.py` 머리글 「접근 기록 끔」).

uvicorn 은 접근 기록에 질의까지 적는다(로그인 콜백의 `code` 가 남는다). 그래서 진입 스크립트는
`access_log=False` 로 띄운다. 그런데 uvicorn 은 **새 연결마다** 접근 기록기(`uvicorn.access`)에
처리기가 있는지 보고 적을지 정한다. 모듈 창 손님(Streamlit)은 설정을 읽을 때마다(설정 읽기 신호 →
`_update_logger` → `init_uvicorn_logs`) 그 기록기에 처리기를 다시 붙인다. 그래서 처리기를 비우는
것만으로는 손님이 선 뒤의 새 연결이 다시 적힌다.

- 진짜 포트 — 새 서버를 자식 프로세스로 띄워 `/m/_stcore/health` 로 손님을 세운 뒤 새 연결로 질의
  붙은 요청을 보낸다. 로그에 그 줄이 없어야 한다(uvicorn 이 적는 줄이라 ASGI 를 직접 부르는
  시험으로는 잡지 못한다).
- 손님 · 신호 여러 번 — 손님을 여러 번 세우고 설정을 여러 번 다시 읽어도 기록기로 간 줄이 나오지
  않는다(Streamlit 설정은 프로세스 전역이라 자식 프로세스에서).
"""

from __future__ import annotations

import http.client
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from child_env import narrow_child_env

from capa_simulation.api import host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "run_web_server.py"
INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
# 질의에 실린 표지(합성) — 로그인 콜백의 `code` 꼴.
MARK = "demo-callback-code-0001"
STARTED = "Application startup complete"
BOOT_SECONDS = 120


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _ask(port: int, target: str) -> int:
    """새 연결 하나로 GET — 연결은 요청마다 새로 연다(uvicorn 이 연결마다 적을지 정한다)."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        connection.request("GET", target)
        answer = connection.getresponse()
        answer.read()
        return int(answer.status)
    finally:
        connection.close()


def _wait_ready(port: int, server: subprocess.Popen[bytes], log: Path) -> None:
    deadline = time.monotonic() + BOOT_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            pytest.fail("새 서버가 끝남:\n" + log.read_text(encoding="utf-8", errors="replace"))
        try:
            if _ask(port, host.HEALTH_PATH) == 200:
                return
        except OSError:
            pass
        time.sleep(0.2)
    pytest.fail("새 서버가 서지 않음:\n" + log.read_text(encoding="utf-8", errors="replace"))


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    root.mkdir()
    (root / "index.html").write_text(INDEX, encoding="utf-8")
    return root


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """빈 시뮬레이션 DB 하나만 든 사본 폴더(마이그레이션 전의 새 디스크)."""
    import duckdb

    folder = tmp_path / "db"
    folder.mkdir()
    duckdb.connect(str(folder / host.SIMULATION_DB_NAME)).close()
    return folder


def test_a_new_connection_after_the_guest_stands_leaves_no_request_line(
    tmp_path: Path, www: Path, store: Path
) -> None:
    port = _free_port()
    home = tmp_path / "home"
    home.mkdir()
    log = tmp_path / "server.log"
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
            cwd=tmp_path,
            env=env,
        )
    try:
        _wait_ready(port, server, log)
        before = _ask(port, f"/api/v1/me?code={MARK}-before")
        guest = _ask(port, "/m/_stcore/health")
        after = _ask(port, f"/api/v1/me?code={MARK}-after")
        again = _ask(port, f"/m/_stcore/health?code={MARK}-guest")
    finally:
        server.terminate()
        try:
            server.wait(timeout=30)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=30)
    text = log.read_text(encoding="utf-8", errors="replace")

    assert (before, guest, after, again) == (200, 200, 200, 200), text
    # 기록 자체는 산다(uvicorn 기동 줄) — 로그가 비어 지나는 것이 아니다.
    assert STARTED in text, text
    assert MARK not in text, text
    assert 'HTTP/1.1" ' not in text, text


# 손님을 여러 번 세우고 설정을 여러 번 다시 읽는다 — 그때마다 Streamlit 이 처리기를 다시 붙이는지
# (붙으면 uvicorn 은 새 연결을 적으려 든다)와, 기록기로 보낸 줄이 나오는지 적는다.
_SIGNALS = r"""
import json
import logging
import sys

sys.path.insert(0, sys.argv[1])
import run_web_server
import uvicorn

run_web_server.keep_access_log_off()
uvicorn.Config(app="x:y", access_log=False, log_level="info")
access = logging.getLogger("uvicorn.access")
from streamlit import config
from streamlit.web import bootstrap

from capa_simulation import module_window

attached = []
for round in range(3):
    module_window._GUEST.clear()
    module_window.guest_app()
    config.get_config_options(force_reparse=True)
    bootstrap.load_config_options({})
    attached.append(access.hasHandlers())
    target = f"/auth/callback?code={sys.argv[2]}-{round}"
    access.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", target, "1.1", 200)
logging.getLogger("uvicorn.error").info("기록은 산다")
print(json.dumps(attached))
"""


def test_the_access_log_stays_off_however_often_the_guest_rereads_its_settings(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    result = subprocess.run(
        [sys.executable, "-c", _SIGNALS, str(PROJECT_ROOT / "scripts"), MARK],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=180,
        cwd=tmp_path,
        env=narrow_child_env(
            {
                "PYTHONPATH": str(PROJECT_ROOT / "src"),
                "HOME": str(home),
                "PYTHONIOENCODING": "utf-8",
            }
        ),
    )
    output = result.stdout + result.stderr

    assert result.returncode == 0, output
    # Streamlit 이 매번 처리기를 다시 붙인다 — 시험이 결함 길을 탄다.
    assert json.loads(result.stdout.strip().splitlines()[-1]) == [True, True, True], output
    assert "기록은 산다" in output
    assert MARK not in output, output

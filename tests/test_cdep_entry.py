# Purpose: C-DEP 새 입구의 판정 · 물러서기 · 기동 차례 · 임시 응답 · 지금 입구와의 분리를 지킨다.

"""C-DEP 새 입구(`api/cdep_entry.py` · `scripts/run_web_server.py --cdep`).

- 띄울지 판정은 비밀값 · 명단을 환경에서 빼기 **전**이고, 거절이면 진입 스크립트가 처음 받은 환경
  그대로 지금 입구로 갈아 끼운다(반박 A1). 그 뒤의 실패는 물러서지 않고 「점검 중」 을 쥔다.
- 기동 차례는 `capa_server.py` 와 같다(그 파일의 모듈 수준 부름을 AST 로 읽어 맞댄다).
- 지금 입구(Streamlit)는 새 서버 꾸러미(`capa_simulation.api`)를 들이지 않고, 새 입구는 Streamlit
  을 들이지 않는다 — 둘 다 하위 프로세스로 본다.

다른 갈래가 꽂을 자리(통합인증 묶음 · 감사 해석기 · 데이터 자리 판정)는 대역으로 부른다.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from child_env import narrow_child_env

from capa_simulation import settings, sync_boot
from capa_simulation.api import cdep_entry, host
from capa_simulation.api.app import remember_data_dir
from capa_simulation.auth import names as sso_names
from capa_simulation.services.object_storage_manifest import FAILURE_CONFIG

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import container_stage  # noqa: E402
import container_start  # noqa: E402
import run_web_server  # noqa: E402

INDEX = "<!doctype html><title>Capa</title><div id=root></div>"
FAKE_JWT_SECRET = "FAKE-jwt-secret-for-the-new-entry-0123456789-abcdefghijklmnop"


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    (root / "assets").mkdir(parents=True)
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


@pytest.fixture
def cdep_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """C-DEP 표지가 선 프로세스의 저장소 `data/` — tmp 로 옮긴다(`settings` 의 세 자리와 동기화 등록
    자리를 함께, `test_cdep_data_place.place` 와 같은 꼴). 빈 디스크이고 통합인증은 꺼짐 칸으로
    끈다(표지가 서면 꺼짐 칸이 없을 때 막힘이다)."""
    data = tmp_path / "data"
    simulation = data / host.SIMULATION_DB_NAME
    equipment = data / host.EQUIPMENT_DB_NAME
    monkeypatch.setattr(settings, "DATA_DIR", data)
    monkeypatch.setattr(settings, "DUCKDB_PATH", simulation)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", equipment)
    monkeypatch.setattr(
        sync_boot, "MANAGED_PATHS", {simulation: "simulation", equipment: "equipment"}
    )
    monkeypatch.setenv(sso_names.ENV_CDEP_CONTAINER, sso_names.CDEP_CONTAINER_VALUE)
    monkeypatch.setenv(sso_names.ENV_SSO, "off")
    return data


@pytest.fixture(autouse=True)
def _restore_data_place() -> Iterator[None]:
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    remember_data_dir(None)


@pytest.fixture
def report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """시작 스크립트가 남긴 결과 파일(입구 칸 react — 새 입구로 넘김)."""
    path = tmp_path / "data" / "temp" / "container_start.json"
    path.parent.mkdir(parents=True)
    cell = container_start.entry_cell("react", "react", None)
    path.write_text(json.dumps({"steps": {}, "entry": cell}), encoding="utf-8")
    monkeypatch.setattr(settings, "CONTAINER_START_REPORT_PATH", path)
    return path


class FakeStage:
    """임시 응답 대역 — 받은 알림을 차례대로 적는다."""

    def __init__(self, events: list[str]) -> None:
        self.events = events

    def step(self, name: str) -> None:
        self.events.append(f"stage.step {name}")

    def attempt(self, number: int) -> None:
        self.events.append(f"stage.attempt {number}")

    def fail(self, number: int, kind: str, *, wait_seconds: float) -> None:
        self.events.append(f"stage.fail {number} {kind} {wait_seconds:g}")

    def close(self) -> None:
        self.events.append("stage.close")


def _recording_calls(
    events: list[str], *, fail: Mapping[str, int] | None = None
) -> dict[str, Callable[..., object]]:
    """기동 차례 대역 — 부른 이름 · 받은 값을 적는다. `fail` 은 이름 → 실패할 횟수."""
    left = dict(fail or {})

    def make(name: str) -> Callable[..., object]:
        def call(*args: object) -> object:
            shown = ",".join(type(arg).__name__ for arg in args)
            events.append(f"{name}({shown})")
            if left.get(name, 0) > 0:
                left[name] -= 1
                raise RuntimeError(f"{name} 실패")
            return "cfg" if name == "start_sso" else None

        return call

    return {name: make(name) for name in cdep_entry.BOOT_ORDER}


def _args(*extra: str) -> Any:
    return run_web_server.build_parser().parse_args(
        ["--cdep", "--host", "0.0.0.0", "--port", "8080", *extra]
    )


# ---------------------------------------------------------------- 이름 · 차례 맞대기
def test_the_fallback_line_is_the_current_entry_line() -> None:
    assert cdep_entry.fallback_command("8080") == container_start.app_command("8080")
    assert list(run_web_server.FALLBACK_COMMAND_HEAD) == list(cdep_entry.FALLBACK_COMMAND_HEAD)
    assert cdep_entry.ENTRY_CELL == container_start.ENTRY_CELL
    assert run_web_server.DATA_DIR_ENV == host.DATA_DIR_ENV
    assert run_web_server.DEFAULT_WWW == host.DEFAULT_WWW


def _capa_server_tree() -> ast.Module:
    return ast.parse((PROJECT_ROOT / "capa_server.py").read_text(encoding="utf-8"))


def _capa_server_order() -> list[str]:
    """`capa_server.py` 모듈 수준에서 부르는 기동 함수 이름(차례 그대로 — 끝 표는 뺌)."""
    called: list[str] = []
    for node in _capa_server_tree().body:
        value = node.value if isinstance(node, (ast.Expr, ast.Assign)) else None
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            called.append(value.func.id)
    return [name for name in called if name != "note_app_ready"]


def _capa_server_imports() -> dict[str, tuple[str, str]]:
    """`capa_server.py` 의 `from X import Y as Z` → Z: (X, Y)."""
    found: dict[str, tuple[str, str]] = {}
    for node in _capa_server_tree().body:
        if isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                found[alias.asname or alias.name] = (node.module, alias.name)
    return found


def test_the_boot_order_is_the_capa_server_order() -> None:
    """새 입구의 기동 차례는 지금 입구(`capa_server.py`)와 같고 같은 함수를 부른다 — 행위자 해석기
    자리만 새 서버 쪽(`install_audit_hooks` — Streamlit 스크립트 스레드 쿠키 대신 요청마다 신원)."""
    import importlib

    swapped = {"install_audit_actor": "install_audit_hooks"}
    order = _capa_server_order()
    assert [swapped.get(name, name) for name in order] == list(cdep_entry.BOOT_ORDER)
    calls = cdep_entry.default_calls()
    imports = _capa_server_imports()
    for local in order:
        if local in swapped:
            continue
        module, attr = imports[local]
        assert calls[local] is getattr(importlib.import_module(module), attr), local
    assert calls["install_audit_hooks"] is cdep_entry.install_audit_hooks


# ---------------------------------------------------------------- 판정(비밀값을 빼기 전)
def test_the_preflight_takes_nothing_out_of_the_environment(
    cdep_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """띄울지 판정은 환경에서 아무것도 빼지 않는다 — 비밀값 · 명단은 기동 차례(start_sso)가 뺀다.
    표지가 선 빈 디스크의 저장소 `data/` 를 받고 두 DB 는 판정 안의 마이그레이션이 만든다."""
    monkeypatch.setenv(sso_names.ENV_SECRET, FAKE_JWT_SECRET)
    monkeypatch.setenv(sso_names.ENV_ACCESS_USERS, "someone")
    before = dict(os.environ)

    plan = cdep_entry.preflight(os.environ)

    assert dict(os.environ) == before
    assert plan.data_dir == cdep_data
    assert (cdep_data / host.SIMULATION_DB_NAME).is_file(), "두 DB 마이그레이션은 판정 안이다"
    assert (cdep_data / host.EQUIPMENT_DB_NAME).is_file()


def test_the_cdep_data_place_needs_the_mark_and_ignores_a_copy_folder(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-DEP 입구의 데이터 자리는 표지가 선 저장소 `data/` 하나다 — 표지가 없으면 거절하고, 사본
    폴더(`CAPA_WEB_DATA_DIR` — 시험 빌드 입구의 칸)는 받지 않는다."""
    monkeypatch.delenv(sso_names.ENV_CDEP_CONTAINER, raising=False)
    with pytest.raises(host.HostStartError, match="C-DEP 표지"):
        cdep_entry.preflight({})
    with pytest.raises(host.HostStartError, match="C-DEP 표지"):
        cdep_entry.preflight({host.DATA_DIR_ENV: str(store)})


def test_the_app_data_folder_is_taken_only_under_the_mark(
    cdep_data: Path, store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """저장소 `data/` 는 표지가 선 프로세스만 연다(`data_place.judge_place` — 판정은 하나) — 표지가
    없으면 지금 거절 글 그대로, 표지가 서면 `data/` 밖 사본 폴더를 거절한다."""
    simulation, _equipment = host.data_paths(cdep_data)
    assert simulation == (cdep_data / host.SIMULATION_DB_NAME).resolve()
    with pytest.raises(host.HostStartError, match="C-DEP 입구는 저장소 data/ 만"):
        host.data_paths(store)

    monkeypatch.delenv(sso_names.ENV_CDEP_CONTAINER)
    with pytest.raises(host.HostStartError, match="지금 앱과 같은 DB 폴더"):
        host.data_paths(cdep_data)


# ---------------------------------------------------------------- 기동 차례
def test_the_boot_calls_in_order_and_hands_the_config_and_environ() -> None:
    events: list[str] = []
    environ = {"PATH": "/usr/bin", "CAPA_WEB_TODAY_QUERY": "1"}

    failed = cdep_entry.start_services(_recording_calls(events), environ=environ)

    assert failed == []
    assert events == [
        "start_sso()",
        "start_bdq_login(dict)",
        "start_audit(str)",
        "install_audit_hooks()",
        "start_object_sync()",
        "install_drive_source()",
    ]
    assert "CAPA_WEB_TODAY_QUERY" not in environ, "운영 입구는 시험 칸을 읽지 않는다(B6)"


def test_a_failing_step_after_the_sso_start_is_kept_and_the_rest_still_run() -> None:
    events: list[str] = []
    calls = _recording_calls(events, fail={"start_bdq_login": 1, "start_object_sync": 1})

    failed = cdep_entry.start_services(calls, environ={})

    assert failed == ["start_bdq_login", "start_object_sync"]
    assert len(events) == len(cdep_entry.BOOT_ORDER)


def test_a_failing_sso_start_stops_the_boot() -> None:
    events: list[str] = []

    with pytest.raises(RuntimeError, match="start_sso 실패"):
        cdep_entry.start_services(_recording_calls(events, fail={"start_sso": 1}), environ={})
    assert events == ["start_sso()"]


# ---------------------------------------------------------------- 진입 스크립트(--cdep)
def test_a_refused_start_falls_back_with_the_untouched_environment(
    store: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """통합인증이 막힘(C-DEP 표지 · 꺼짐 칸 없음)이면 판정이 거절한다 — 진입 스크립트는 비밀값을
    빼기 전에 처음 받은 환경 그대로 지금 입구로 갈아 끼우고, 결과 파일 `entry` 칸에 남긴다."""
    monkeypatch.setenv(sso_names.ENV_CDEP_CONTAINER, sso_names.CDEP_CONTAINER_VALUE)
    monkeypatch.setenv(sso_names.ENV_SECRET, FAKE_JWT_SECRET)
    monkeypatch.setenv(host.DATA_DIR_ENV, str(store))
    monkeypatch.chdir(store)
    events: list[str] = []
    execs: list[tuple[str, list[str], dict[str, str]]] = []
    before = dict(os.environ)

    code = run_web_server.serve_cdep(
        _args(),
        exec_app=lambda file, args, env: execs.append((file, args, env)),
        open_stage=lambda _port, _env: FakeStage(events),
        serve=lambda *_a, **_k: pytest.fail("물러서면 새 서버를 띄우지 않는다"),
        calls=_recording_calls(events),
    )

    assert code == 0
    [(file, args, env)] = execs
    assert (file, args) == ("streamlit", container_start.app_command("8080"))
    assert env == before
    assert env[sso_names.ENV_SECRET] == FAKE_JWT_SECRET, "물러선 입구는 비밀값을 그대로 받는다"
    assert os.environ.get(sso_names.ENV_SECRET) == FAKE_JWT_SECRET
    assert set(events) == {"stage.close"}, "기동 차례를 부르지 않는다"
    assert Path.cwd() == PROJECT_ROOT
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert cell["used"] == "streamlit"
    assert cell["reason"] == cdep_entry.REASON_START_REFUSED
    assert "통합인증이" in cell["detail"]


def test_a_broken_new_entry_import_also_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """판정 앞(import · 뜻밖의 예외)에서 깨져도 비밀값을 빼기 전이라 같은 길로 물러선다."""

    def broken(_environ: object) -> object:
        raise ImportError("깨진 꾸러미")

    monkeypatch.setattr(cdep_entry, "preflight", broken)
    monkeypatch.setenv(sso_names.ENV_SECRET, FAKE_JWT_SECRET)
    monkeypatch.chdir(PROJECT_ROOT / "tests")
    execs: list[tuple[str, list[str], dict[str, str]]] = []

    run_web_server.serve_cdep(
        _args(),
        exec_app=lambda file, args, env: execs.append((file, args, env)),
        open_stage=lambda _port, _env: FakeStage([]),
    )

    [(file, _args_, env)] = execs
    assert file == "streamlit"
    assert env[sso_names.ENV_SECRET] == FAKE_JWT_SECRET


def test_the_new_entry_boots_in_order_and_serves_on_all_addresses(
    cdep_data: Path, www: Path, report: Path
) -> None:
    """판정 → 기동 차례 → 앱 → 임시 응답 닫음 → uvicorn(0.0.0.0 · 같은 포트 · 일꾼 1 · 접근 기록
    끔). 상태 검사 · 화면 주소는 지금 꼴(200 · 임시 응답 표지 없음)이다."""
    events: list[str] = []
    served: list[tuple[Any, dict[str, Any]]] = []

    def serve(app: Any, **options: Any) -> None:
        events.append("serve")
        served.append((app, options))

    code = run_web_server.serve_cdep(
        _args("--www", str(www)),
        exec_app=lambda *_a: pytest.fail("판정을 지나면 물러서지 않는다"),
        open_stage=lambda _port, _env: FakeStage(events),
        serve=serve,
        calls=_recording_calls(events),
    )

    assert code == 0
    assert events == [
        "start_sso()",
        "start_bdq_login(_Environ)",
        "start_audit(str)",
        "install_audit_hooks()",
        "start_object_sync()",
        "install_drive_source()",
        "stage.close",
        "serve",
    ]
    [(app, options)] = served
    assert options["host"] == "0.0.0.0" and options["port"] == 8080
    assert options["workers"] == 1 and options["access_log"] is False
    for method in ("GET", "HEAD"):
        health = http(app, method, host.HEALTH_PATH)
        assert health.status == 200 and health.header("x-capa-stage") is None
    root = http(app, "GET", "/")
    assert root.status == 200 and root.text == INDEX
    assert settings.DUCKDB_PATH == (cdep_data / host.SIMULATION_DB_NAME).resolve()
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["used"], cell["reason"], cell["boot_failed"]) == ("react", None, [])


def test_a_boot_failure_holds_the_stage_and_tries_again_without_falling_back(
    cdep_data: Path, www: Path, report: Path
) -> None:
    """통합인증 기동 뒤의 실패는 물러서지 않는다(비밀값이 빠졌다) — 「점검 중」(설정 갈래)을 쥐고
    `HOLD_SECONDS` 뒤 다시 해 본다. 프로세스는 끝나지 않는다."""
    events: list[str] = []
    slept: list[float] = []

    run_web_server.serve_cdep(
        _args("--www", str(www)),
        exec_app=lambda *_a: pytest.fail("기동 뒤에는 물러서지 않는다"),
        open_stage=lambda _port, _env: FakeStage(events),
        serve=lambda *_a, **_k: events.append("serve"),
        calls=_recording_calls(events, fail={"start_sso": 1}),
        sleep=slept.append,
    )

    hold = f"stage.fail 1 {FAILURE_CONFIG} {run_web_server.HOLD_SECONDS}"
    assert events[:3] == ["start_sso()", hold, "stage.attempt 2"]
    assert events[-2:] == ["stage.close", "serve"]
    assert slept == [run_web_server.HOLD_SECONDS]
    assert FAILURE_CONFIG in container_stage.HUMAN_SCREENS


def test_the_cdep_branch_refuses_a_data_folder_argument(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        run_web_server.main(["--cdep", "--port", "8080", "--data-dir", "x"])
    assert "--cdep" in capsys.readouterr().err


def test_the_stage_answers_the_health_check_while_the_entry_decides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """무거운 import · 판정 · 마이그레이션 동안 포트는 시작 임시 응답이 쥔다(시작 1분 한도) —
    상태 검사는 200 `ok` + 임시 응답 표지다."""
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    seen: list[tuple[int, str, str | None]] = []

    def deciding(_environ: object) -> object:
        url = f"http://127.0.0.1:{port}{host.HEALTH_PATH}"
        with urllib.request.urlopen(url, timeout=5) as answer:  # noqa: S310 — 시험의 루프백
            seen.append((answer.status, answer.read().decode(), answer.headers.get("X-Capa-Stage")))
        raise host.HostStartError("시험 — 판정 거절")

    monkeypatch.setattr(cdep_entry, "preflight", deciding)
    monkeypatch.chdir(PROJECT_ROOT / "tests")
    execs: list[str] = []

    run_web_server.serve_cdep(
        _args().__class__(**{**vars(_args()), "port": port}),
        exec_app=lambda file, _args_, _env: execs.append(file),
    )

    assert seen == [(200, "ok", "1")]
    assert execs == ["streamlit"]
    with socket.socket() as again:
        # 닫힌 뒤 같은 포트를 다시 잡는다(앱이 잡을 자리 — 끝난 연결의 TIME_WAIT 는 넘는다).
        again.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        again.bind(("127.0.0.1", port))


# ---------------------------------------------------------------- 결과 파일 · 끝 표
def test_the_entry_cell_is_written_only_where_the_start_script_left_a_report(
    tmp_path: Path, report: Path
) -> None:
    cdep_entry.note_entry({"reason": "start_refused"}, path=tmp_path / "없는.json")
    assert not (tmp_path / "없는.json").exists()

    cdep_entry.note_entry({"used": "streamlit", "reason": "start_refused"})

    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["steps"] == {}
    assert payload["entry"] == {
        "asked": "react",
        "used": "streamlit",
        "reason": "start_refused",
        "detail": "",
    }


def test_the_ready_mark_is_left_once_inside_the_inner_lifespan(report: Path) -> None:
    import asyncio
    from contextlib import asynccontextmanager

    from capa_simulation.io import container_start_report as report_contract

    order: list[str] = []

    @asynccontextmanager
    async def inner(_app: object) -> Any:
        order.append("inner")
        yield

    async def run() -> None:
        async with cdep_entry.ready_lifespan(inner)(None):
            order.append("ready" if report_contract.app_ready_path().is_file() else "not ready")

    asyncio.run(run())

    assert order == ["inner", "ready"]


# ---------------------------------------------------------------- 두 입구 분리
_STREAMLIT_ENTRY = """
import json, sys
import capa_server
print(json.dumps(sorted(name for name in sys.modules if name.startswith("capa_simulation.api"))))
"""

_NEW_ENTRY = """
import json, os, sys
from pathlib import Path
from capa_simulation import settings, sync_boot
from capa_simulation.api import cdep_entry
data = Path(sys.argv[1])
settings.DATA_DIR = data
settings.DUCKDB_PATH = data / "capa_simulation.duckdb"
settings.EQUIPMENT_DUCKDB_PATH = data / "equipment_availability.duckdb"
sync_boot.MANAGED_PATHS = {
    settings.DUCKDB_PATH: "simulation",
    settings.EQUIPMENT_DUCKDB_PATH: "equipment",
}
os.environ.update({"CAPA_CDEP_CONTAINER": "1", "CAPA_SSO": "off"})
plan = cdep_entry.preflight(os.environ)
failed = cdep_entry.start_services()
app = cdep_entry.build_app(plan, www=Path(sys.argv[2]))
print(json.dumps([failed, sorted(n for n in sys.modules if n.split(".")[0] == "streamlit")]))
"""


def _child(code: str, *args: str) -> str:
    env = {
        key: value
        for key, value in narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src")}).items()
        if not key.startswith(("CAPA_", "ADFS_", "JWT_"))
    }
    env["PYTHONIOENCODING"] = "utf-8"
    done = subprocess.run(
        [sys.executable, "-c", code, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=PROJECT_ROOT,
        timeout=180,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout.strip().splitlines()[-1]


def test_the_streamlit_entry_never_loads_the_new_server_package() -> None:
    """지금 입구(`capa_server.py` — 모듈 수준 기동 전부)는 새 서버 꾸러미를 들이지 않는다."""
    assert json.loads(_child(_STREAMLIT_ENTRY)) == []


def test_the_new_entry_boots_without_streamlit(tmp_path: Path, www: Path) -> None:
    """새 입구의 판정 · 실제 기동 차례(통합인증 꺼짐) · 앱 세우기 뒤에도 Streamlit 이 없다(표지가
    선 빈 디스크 — 저장소 `data/` 자리는 tmp 로 옮긴다)."""
    failed, loaded = json.loads(_child(_NEW_ENTRY, str(tmp_path / "data"), str(www)))

    assert failed == []
    assert loaded == []

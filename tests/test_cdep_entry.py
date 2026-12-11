# Purpose: C-DEP 새 입구의 판정 · 점검 중 쥐기 · 기동 차례 · 지금 입구와의 분리를 지킨다.

"""C-DEP 새 입구(`api/cdep_entry.py` · `scripts/run_web_server.py --cdep`).

- 띄울지 판정은 비밀값 · 명단을 환경에서 빼기 **전**이다. 판정 거절 · 불러오기 실패 · 기동 실패
  어디서도 지금 입구(Streamlit)로 물러서지 않고 「점검 중」 을 쥔 채 다시 해 본다(사용자 12-09
  「React 로만 구성」).
- 기동 차례는 `capa_server.py` 와 같다(그 파일의 모듈 수준 부름을 AST 로 읽어 맞댄다).
- 지금 입구(Streamlit)는 새 서버 꾸러미(`capa_simulation.api`)를 들이지 않고, 새 입구는 Streamlit
  을 들이지 않는다 — 둘 다 하위 프로세스로 본다.

다른 갈래가 꽂을 자리(통합인증 묶음 · 감사 해석기 · 데이터 자리 판정)는 대역으로 부른다.
"""

from __future__ import annotations

import ast
import json
import logging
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
from sso_support import use_config

from capa_simulation import settings, sync_boot
from capa_simulation.api import cdep_entry, host
from capa_simulation.api.app import remember_data_dir
from capa_simulation.auth import names as sso_names
from capa_simulation.auth import runtime as sso_runtime
from capa_simulation.auth.config import SsoMode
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
        # 「점검 중」 을 쥔 까닭(`container_stage.EntryHold`) — 차례 글과 따로 적는다.
        self.entries: list[Any] = []

    def step(self, name: str) -> None:
        self.events.append(f"stage.step {name}")

    def attempt(self, number: int) -> None:
        self.events.append(f"stage.attempt {number}")

    def fail(self, number: int, kind: str, *, wait_seconds: float, entry: Any = None) -> None:
        self.events.append(f"stage.fail {number} {kind} {wait_seconds:g}")
        self.entries.append(entry)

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
class _Stop(Exception):
    """「점검 중」 쥐기 되풀이를 시험에서 끊는 표지(잠 대역이 던진다)."""


def _stop_sleep(slept: list[float]) -> Callable[[float], None]:
    def sleep(seconds: float) -> None:
        slept.append(seconds)
        raise _Stop

    return sleep


def test_the_shared_names_match() -> None:
    assert cdep_entry.ENTRY_CELL == container_start.ENTRY_CELL
    assert run_web_server.REASON_START_REFUSED == cdep_entry.REASON_START_REFUSED
    assert not hasattr(run_web_server, "FALLBACK_COMMAND_HEAD"), "지금 입구로 물러서는 줄은 없다"
    assert not hasattr(cdep_entry, "fallback_command")
    assert run_web_server.DATA_DIR_ENV == host.DATA_DIR_ENV
    assert run_web_server.DEFAULT_WWW == host.DEFAULT_WWW


def _capa_server_tree() -> ast.Module:
    return ast.parse((PROJECT_ROOT / "capa_server.py").read_text(encoding="utf-8"))


# `capa_server.py` 모듈 수준 부름 가운데 기동 차례 밖 — 생애 표지 시작(새 입구는 `start_services`
# 맨 앞) · 앱 준비 끝 표(새 입구는 수명 훅).
_OUTSIDE_THE_BOOT_ORDER = ("begin_server_life", "note_app_ready")


def _capa_server_calls() -> list[str]:
    """`capa_server.py` 모듈 수준에서 부르는 함수 이름(차례 그대로)."""
    called: list[str] = []
    for node in _capa_server_tree().body:
        value = node.value if isinstance(node, (ast.Expr, ast.Assign)) else None
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            called.append(value.func.id)
    return called


def _capa_server_order() -> list[str]:
    """`capa_server.py` 모듈 수준에서 부르는 기동 함수 이름(차례 그대로 — 차례 밖 둘은 뺌)."""
    return [name for name in _capa_server_calls() if name not in _OUTSIDE_THE_BOOT_ORDER]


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


def test_both_entries_begin_the_server_life_mark_first_and_end_it_in_the_lifespan() -> None:
    """두 입구는 같은 생애 표지(`server_life`)를 쓴다 — 지금 입구는 모듈 수준 첫 부름 · `st.App` 의
    수명 훅, 새 입구는 기동 차례 맨 앞(`start_services`) · `ready_lifespan` 의 끝."""
    import importlib

    from capa_simulation import server_life

    calls = _capa_server_calls()
    imports = _capa_server_imports()
    assert calls[0] == "begin_server_life"
    module, attr = imports["begin_server_life"]
    assert getattr(importlib.import_module(module), attr) is server_life.begin
    app_call = next(
        node.value
        for node in _capa_server_tree().body
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and any(isinstance(target, ast.Name) and target.id == "app" for target in node.targets)
    )
    hook = next(keyword.value for keyword in app_call.keywords if keyword.arg == "lifespan")
    assert isinstance(hook, ast.Name)
    module, attr = imports[hook.id]
    assert getattr(importlib.import_module(module), attr) is server_life.lifespan


def test_the_new_entry_begins_the_life_mark_before_the_boot_order_and_once(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """새 입구는 기동 차례 앞에서 생애 표지를 연다 — 통합인증 기동이 멈춰 차례를 다시 돌아도 처음
    판정(앞 표지 없음)을 쥐고 제 「도는 중」 을 앞 실행으로 읽지 않는다."""
    from capa_simulation import server_life

    events: list[str] = []
    real_begin = server_life.begin

    def begin(**kwargs: Any) -> object:
        events.append("begin")
        return real_begin(**kwargs)

    monkeypatch.setattr(server_life, "begin", begin)
    calls = _recording_calls(events, fail={"start_sso": 1})
    with pytest.raises(RuntimeError):
        cdep_entry.start_services(calls, environ={})
    cdep_entry.start_services(calls, environ={})

    assert events[0] == "begin" and events[1] == "start_sso()"
    state = server_life.current()
    assert state is not None and state.previous.kind == server_life.END_NONE
    marker = json.loads(server_life.life_path().read_text(encoding="utf-8"))
    assert marker["state"] == server_life.STATE_RUNNING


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


# ---------------------------------------------------------------- 통합인증 · 운영 설정
def _blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    """C-DEP 표지 · 꺼짐 칸 없음 · IdP 칸 없음 — 막힘."""
    monkeypatch.delenv(sso_names.ENV_SSO)
    sso_runtime.reset()
    assert sso_runtime.config().mode is SsoMode.BROKEN


def _operational_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """꺼짐 + 운영(APP_ENV)."""
    monkeypatch.setenv(sso_names.ENV_APP_ENV, "prod")
    sso_runtime.reset()
    assert sso_runtime.config().mode is SsoMode.OFF and sso_runtime.config().operational


def _on(_monkeypatch: pytest.MonkeyPatch) -> None:
    """켜짐(합성 IdP 설정으로 기동한 것처럼)."""
    assert use_config().mode is SsoMode.ON


@pytest.mark.parametrize(
    ("setting", "refusal"),
    [(_blocked, "CAPA_SSO=off"), (_operational_off, "운영 설정"), (_on, "CAPA_SSO=off")],
    ids=["blocked", "operational-off", "on"],
)
def test_the_cdep_entry_passes_the_sso_and_operational_refusals_of_the_test_build(
    cdep_data: Path,
    www: Path,
    monkeypatch: pytest.MonkeyPatch,
    setting: Callable[[pytest.MonkeyPatch], None],
    refusal: str,
) -> None:
    """통합인증 켜짐 · 막힘 · 꺼짐 + 운영은 시험 빌드 입구(`create_host`)가 거절하고 C-DEP 입구는
    띄운다(지금 `capa_server.py` 처럼) — 문지기 묶음은 C-DEP 앱이 꽂고, 묶음 없이 세우면
    거절한다."""
    setting(monkeypatch)

    with pytest.raises(host.HostStartError, match=refusal):
        host.prepare_host(data_dir=cdep_data)
    with pytest.raises(host.HostStartError, match=refusal):
        host.create_host(www, data_dir=cdep_data)

    plan = cdep_entry.preflight(os.environ)
    assert plan.data_dir == cdep_data
    cdep_entry.build_app(plan, www=www)
    if sso_runtime.config().mode is not SsoMode.OFF:
        with pytest.raises(host.HostStartError, match="문지기"):
            host.build_host(plan, www, require_data_dir=True)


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
def test_a_refused_start_holds_the_stage_and_never_falls_back(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """판정이 거절하면(여기서는 데이터 자리 — C-DEP 표지 없음) 지금 입구로 물러서지 않는다 — 결과
    파일 `entry` 칸에 까닭을 남기고(뜬 입구는 그대로 react) 「점검 중」 을 쥔 채 다시 해 본다.
    비밀값은 환경에 그대로이고 기동 차례는 부르지 않는다."""
    monkeypatch.delenv(sso_names.ENV_CDEP_CONTAINER, raising=False)
    monkeypatch.setenv(sso_names.ENV_SECRET, FAKE_JWT_SECRET)
    events: list[str] = []
    slept: list[float] = []

    with pytest.raises(_Stop):
        run_web_server.serve_cdep(
            _args(),
            open_stage=lambda _port, _env: FakeStage(events),
            serve=lambda *_a, **_k: pytest.fail("판정이 거절하면 새 서버를 띄우지 않는다"),
            calls=_recording_calls(events),
            sleep=_stop_sleep(slept),
        )

    hold = f"stage.fail 1 {FAILURE_CONFIG} {run_web_server.HOLD_SECONDS}"
    assert events == [hold, "stage.close"], "기동 차례를 부르지 않는다"
    assert slept == [run_web_server.HOLD_SECONDS]
    assert os.environ.get(sso_names.ENV_SECRET) == FAKE_JWT_SECRET
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert cell["used"] == "react"
    assert cell["reason"] == cdep_entry.REASON_START_REFUSED
    assert "C-DEP 표지" in cell["detail"]


def test_a_broken_new_entry_import_also_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    """판정 앞(import · 뜻밖의 예외)에서 깨져도 같은 「점검 중」 을 쥔다 — 물러서지 않는다."""

    def broken(_environ: object) -> object:
        raise ImportError("깨진 꾸러미")

    monkeypatch.setattr(cdep_entry, "preflight", broken)
    events: list[str] = []
    slept: list[float] = []

    with pytest.raises(_Stop):
        run_web_server.serve_cdep(
            _args(),
            open_stage=lambda _port, _env: FakeStage(events),
            serve=lambda *_a, **_k: pytest.fail("깨지면 새 서버를 띄우지 않는다"),
            sleep=_stop_sleep(slept),
        )

    assert events == [f"stage.fail 1 {FAILURE_CONFIG} {run_web_server.HOLD_SECONDS}", "stage.close"]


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
    assert cell["attempts"] == 1


def test_the_new_entry_mutes_the_access_log_before_it_serves(
    cdep_data: Path, www: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """C-DEP 갈래도 띄우기 전에 접근 기록기에 거르개를 단다 — 모듈 창 손님(Streamlit)이 처리기를
    다시 붙여도 질의 붙은 요청 줄이 나가지 않는다(진짜 포트로 재는 시험은
    `test_web_access_log.py`)."""
    access = logging.getLogger(run_web_server.ACCESS_LOGGER)
    monkeypatch.setattr(access, "filters", [])
    seen: list[bool] = []

    run_web_server.serve_cdep(
        _args("--www", str(www)),
        open_stage=lambda _port, _env: FakeStage([]),
        serve=lambda *_a, **_k: seen.append(run_web_server.drop_access_line in access.filters),
        calls=_recording_calls([]),
    )

    assert seen == [True]


def test_a_boot_failure_holds_the_stage_and_tries_again_without_falling_back(
    cdep_data: Path, www: Path, report: Path
) -> None:
    """통합인증 기동 뒤의 실패는 물러서지 않는다(비밀값이 빠졌다) — 「점검 중」(설정 갈래)을 쥐고
    `HOLD_SECONDS` 뒤 다시 해 본다. 프로세스는 끝나지 않는다."""
    events: list[str] = []
    slept: list[float] = []

    run_web_server.serve_cdep(
        _args("--www", str(www)),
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
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["used"], cell["reason"], cell["attempts"]) == ("react", None, 2)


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
        # 루프백 — 프록시 없는 요청기로.
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direct.open(url, timeout=5) as answer:
            seen.append((answer.status, answer.read().decode(), answer.headers.get("X-Capa-Stage")))
        raise host.HostStartError("시험 — 판정 거절")

    monkeypatch.setattr(cdep_entry, "preflight", deciding)
    slept: list[float] = []

    with pytest.raises(_Stop):
        run_web_server.serve_cdep(
            _args().__class__(**{**vars(_args()), "port": port}), sleep=_stop_sleep(slept)
        )

    assert seen == [(200, "ok", "1")]
    assert slept == [run_web_server.HOLD_SECONDS]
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

    cdep_entry.note_entry({"reason": "start_refused", "detail": "까닭"})

    payload = json.loads(report.read_text(encoding="utf-8"))
    assert payload["steps"] == {}
    assert payload["entry"] == {
        "asked": "react",
        "used": "react",
        "reason": "start_refused",
        "detail": "까닭",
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


def test_the_ready_lifespan_marks_a_clean_end_only_when_it_finishes(report: Path) -> None:
    """받기를 마치고 끝난 수명 훅만 생애 표지를 「끝남」 으로 쓴다 — 예외로 끝나면 「도는 중」 이
    남아 다음 시작이 갑자기 끝으로 읽는다."""
    import asyncio

    from capa_simulation import server_life

    async def run(fail: bool) -> None:
        async with cdep_entry.ready_lifespan()(None):
            if fail:
                raise RuntimeError("끝 전에 넘어짐")

    server_life.begin()
    with pytest.raises(RuntimeError):
        asyncio.run(run(True))
    assert server_life.read_previous().kind == server_life.END_SUDDEN

    asyncio.run(run(False))
    assert server_life.read_previous().kind == server_life.END_CLEAN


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


# ---------------------------------------------------------------- 다시 해 보기는 앱만(반박 X4)
def _flaky_build(times: int, built: list[str]) -> Callable[..., object]:
    """앞 `times` 번은 넘어지고 그 뒤 앱 자리 표 하나를 돌려주는 앱 세우기 대역."""

    def build(*_args: object, **_kwargs: object) -> object:
        built.append("build")
        if len(built) <= times:
            raise RuntimeError("앱 세우기 실패")
        return "app"

    return build


def test_a_build_failure_retries_only_the_app_and_boots_the_services_once(
    cdep_data: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """기동 차례가 선 뒤 앱 세우기가 넘어지면 「점검 중」 을 쥐고 앱 세우기만 다시 한다 — 기동
    차례(통합인증 · 키 · 감사 · 동기화)는 한 번이다. 실패한 기동 단계 목록은 끝 칸까지 간다."""
    events: list[str] = []
    built: list[str] = []
    slept: list[float] = []
    monkeypatch.setattr(cdep_entry, "build_app", _flaky_build(2, built))
    served: list[object] = []

    code = run_web_server.serve_cdep(
        _args(),
        open_stage=lambda _port, _env: FakeStage(events),
        serve=lambda app, **_k: served.append(app),
        calls=_recording_calls(events, fail={"start_object_sync": 1}),
        sleep=slept.append,
    )

    assert code == 0 and served == ["app"]
    assert built == ["build"] * 3
    assert slept == [run_web_server.HOLD_SECONDS] * 2
    for name in cdep_entry.BOOT_ORDER:
        assert sum(event.startswith(f"{name}(") for event in events) == 1, name
    cell = json.loads(report.read_text(encoding="utf-8"))["entry"]
    assert (cell["reason"], cell["attempts"]) == (None, 3)
    assert cell["boot_failed"] == ["start_object_sync"]


def test_a_stopped_sso_start_runs_the_boot_again_from_the_start(
    cdep_data: Path, report: Path
) -> None:
    """통합인증 기동(`MUST_PASS`)에서 멈췄으면 뒤 단계는 돌지 않았다 — 다시 해 볼 때 기동 차례부터
    한 번 더 돌고, 그 뒤 단계는 모두 한 번씩이다."""
    events: list[str] = []

    run_web_server.serve_cdep(
        _args(),
        open_stage=lambda _port, _env: FakeStage(events),
        serve=lambda *_a, **_k: None,
        calls=_recording_calls(events, fail={"start_sso": 1}),
        sleep=lambda _seconds: None,
    )

    assert sum(event == "start_sso()" for event in events) == 2
    for name in cdep_entry.BOOT_ORDER[1:]:
        assert sum(event.startswith(f"{name}(") for event in events) == 1, name


def test_retrying_the_app_leaves_one_audit_start_and_one_bdq_stop_mark(
    cdep_data: Path, report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """실제 감사 기동(`audit.boot.start` — 통합인증 켜짐)과 실제 BDQ 기동
    (`bdq_login.start_in_app` — 시작이 거절한 로그인을 넘겨받아 멈춤 표시를 쓰는 길)을 앱 세우기가
    두 번 넘어지는 동안 돌려도 감사 시작 줄(`sys_startup` · `authz_admin_config`)과 S3 멈춤 표시
    쓰기는 한 번씩이다."""
    from types import SimpleNamespace

    from capa_simulation.audit import boot as audit_boot
    from capa_simulation.audit import recorder
    from capa_simulation.io import bdq_login
    from capa_simulation.io import bdq_login_store as login_store
    from capa_simulation.io.container_start_report import LOGIN_REJECTED

    cfg = use_config()
    assert cfg.mode is SsoMode.ON
    rejected = SimpleNamespace(status=LOGIN_REJECTED, reason="", entered_at="t1")
    monkeypatch.setattr(login_store, "take_secret_key", lambda _environ: None)
    monkeypatch.setattr(
        bdq_login, "read_container_start_report", lambda: SimpleNamespace(bdq_login=rejected)
    )
    stored = SimpleNamespace(entered_at="t1", stopped=False)
    monkeypatch.setattr(login_store, "load_state", lambda: SimpleNamespace(stored=stored))
    marks: list[str] = []

    def persist_stop(_stored: object, reason: str, _target: object) -> str:
        marks.append(reason)
        return ""

    monkeypatch.setattr(bdq_login, "_persist_stop", persist_stop)

    def noop(*_args: object) -> None:
        return None

    calls: dict[str, Callable[..., object]] = {
        "start_sso": lambda: cfg,
        "start_bdq_login": bdq_login.start_in_app,
        "start_audit": audit_boot.start,
        "install_audit_hooks": noop,
        "start_object_sync": noop,
        "install_drive_source": noop,
    }
    built: list[str] = []
    monkeypatch.setattr(cdep_entry, "build_app", _flaky_build(2, built))

    run_web_server.serve_cdep(
        _args(),
        open_stage=lambda _port, _env: FakeStage([]),
        serve=lambda *_a, **_k: None,
        calls=calls,
        sleep=lambda _seconds: None,
    )

    assert built == ["build"] * 3
    events = [line["ev"] for line in recorder.take_pending()]
    assert events.count("sys_startup") == 1
    assert events.count("authz_admin_config") == 1
    assert marks == [bdq_login.REASON_TOKEN_UNCHANGED]

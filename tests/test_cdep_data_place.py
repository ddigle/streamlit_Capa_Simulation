# Purpose: 새 서버 데이터 자리 판정(C-DEP 입구 표지일 때만 저장소 data/)과 그 꽂기 연습을 지킨다.

"""`api.data_place` 시험(장부 G1).

판정표(표지 × 폴더 × 파일):

| 표지 | 폴더 | DB 파일 | 판정 |
|---|---|---|---|
| 없음 | 저장소 `data/` · 사본 | 있음 · 없음 | 지금 판(`host.data_paths` 의 두 거절 그대로) |
| 있음 | 저장소 `data/` | 있음 · 없음 | 받음 — 두 DB 자리(없으면 마이그레이션이 만든다) |
| 있음 | `data/` 밖 | — | 거절(저장 표시가 올라가지 않는 자리) |
| 있음 | `data/` 인데 DB 자리가 동기화 등록과 어긋남 | — | 거절 |

저장소 `data/` 는 시험마다 `tmp_path` 로 옮긴다(`settings` 의 자리 · 동기화 등록 자리를 함께) —
진짜 `data/` 는 열지도 만들지도 않는다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from asgi_driver import http
from child_env import narrow_child_env

from capa_simulation import settings, sync_boot
from capa_simulation.api import data_place, host
from capa_simulation.api.app import remember_data_dir
from capa_simulation.auth import names, runtime
from capa_simulation.persistence import sync_state

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MARK = {names.ENV_CDEP_CONTAINER: names.CDEP_CONTAINER_VALUE}


@pytest.fixture
def place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """저장소 `data/` 를 tmp 로 — `settings` 의 세 자리와 동기화 등록 자리(import 때 굳은 값)를
    함께 옮긴다. 폴더는 만들지 않는다(빈 디스크)."""
    data = tmp_path / "data"
    simulation = data / host.SIMULATION_DB_NAME
    equipment = data / host.EQUIPMENT_DB_NAME
    monkeypatch.setattr(settings, "DATA_DIR", data)
    monkeypatch.setattr(settings, "DUCKDB_PATH", simulation)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", equipment)
    monkeypatch.setattr(
        sync_boot, "MANAGED_PATHS", {simulation: "simulation", equipment: "equipment"}
    )
    return SimpleNamespace(data=data, simulation=simulation, equipment=equipment)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", True), (" 1 ", True), ("", False), ("0", False), ("true", False), ("yes", False)],
)
def test_the_mark_is_read_the_way_the_sso_setting_reads_it(value: str, expected: bool) -> None:
    """표지는 시작 스크립트가 세우는 「1」 하나다 — 통합인증 설정(`auth/config.py`)과 같은 꼴."""
    assert data_place.on_cdep({names.ENV_CDEP_CONTAINER: value}) is expected
    assert data_place.on_cdep({}) is False


def test_without_the_mark_every_folder_keeps_the_current_judgement(
    place: SimpleNamespace, tmp_path: Path
) -> None:
    """표지가 없으면(개발 PC · 사내 PC 사본 · 지문) 판정은 「지금 판」 만 돌려준다 — 같은 DB 폴더 ·
    파일 없음 거절은 `host.data_paths` 가 지금 글 그대로 한다(조건 ⑤)."""
    for folder in (place.data, tmp_path / "copy", settings.PROJECT_ROOT / "data"):
        assert data_place.judge_place(folder, {}) == data_place.PlaceVerdict(data_place.COPY)
    assert data_place.entry_data_dir({}) is None


def test_the_mark_takes_the_repository_data_even_on_an_empty_disk(
    place: SimpleNamespace,
) -> None:
    """표지 + 저장소 `data/` 는 받는다 — DB 파일이 없어도(조건 ⑥). 판정은 폴더 · 파일을 만들지
    않고 프로세스에 한 번인 동기화 판정도 내리지 않는다(조건 ④)."""
    sync_boot.forget_boot_result()
    verdict = data_place.judge_place(place.data, MARK)

    assert verdict.kind == data_place.REPOSITORY
    assert verdict.refusal is None
    assert verdict.paths == (place.simulation.resolve(), place.equipment.resolve())
    assert not place.data.exists()
    assert sync_boot._BOOT is None
    assert data_place.entry_data_dir(MARK) == place.data


def test_the_mark_refuses_a_folder_outside_data(place: SimpleNamespace, tmp_path: Path) -> None:
    """표지가 선 자리에서 `data/` 밖을 열면 저장 표시가 올라가지 않는 자리에 남는다 — 거절."""
    copy = tmp_path / "copy"
    verdict = data_place.judge_place(copy, MARK)

    assert verdict.kind == data_place.REFUSED and verdict.paths is None
    assert verdict.refusal == data_place.OUTSIDE_DATA_REFUSAL.format(folder=copy.resolve())


def test_the_mark_refuses_when_the_db_places_left_the_registered_place(
    place: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """앞서 DB 자리를 옮긴 프로세스(`use_data_dir`) · 동기화 등록이 다른 자리 — 둘 다 거절."""
    monkeypatch.setattr(settings, "DUCKDB_PATH", tmp_path / "copy" / host.SIMULATION_DB_NAME)
    moved = data_place.judge_place(place.data, MARK)
    assert moved.kind == data_place.REFUSED
    assert moved.refusal == data_place.DIVERGED_REFUSAL

    monkeypatch.setattr(settings, "DUCKDB_PATH", place.simulation)
    other = tmp_path / "elsewhere"
    monkeypatch.setattr(
        sync_boot,
        "MANAGED_PATHS",
        {other / host.SIMULATION_DB_NAME: "simulation", place.equipment: "equipment"},
    )
    registered = data_place.judge_place(place.data, MARK)
    assert registered.kind == data_place.REFUSED
    assert registered.refusal == data_place.DIVERGED_REFUSAL


def test_marks_of_a_foreign_folder_never_reach_the_registered_place(
    place: SimpleNamespace, tmp_path: Path
) -> None:
    """거절하는 까닭 — 동기화 등록은 `data/` 자리에 굳어, 다른 폴더의 저장은 표시를 남기지 않는다
    (그 저장은 버킷에 안 올라가고 다음 CI/CD 에 사라진다). 같은 저장을 등록 자리에 하면 남는다."""
    from capa_simulation.audit.recorder import as_system
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    copy = tmp_path / "copy" / host.SIMULATION_DB_NAME
    sync_state.clear_all()
    try:
        sync_state.enable(sync_boot.MANAGED_PATHS)
        for path in (copy, place.simulation):
            with as_system("system:app"):
                DuckDBScenarioRepository(path).initialize()
        DuckDBScenarioRepository(copy).create_voc_post(
            category="질문", title="DEMO 사본 글", body="합성", author="demo"
        )
        assert not sync_state.is_enabled(copy)
        assert sync_state.read_dirty_mark(place.simulation).dirty_seq == 0

        DuckDBScenarioRepository(place.simulation).create_voc_post(
            category="질문", title="DEMO 자리 글", body="합성", author="demo"
        )
        assert sync_state.read_dirty_mark(place.simulation).dirty_seq == 1
    finally:
        sync_state.clear_all()


def _plugged_data_paths(folder: Path) -> tuple[Path, Path]:
    """W5 가 `host.data_paths` 맨 앞(`resolved` 다음)에 꽂을 줄의 연습 — plug spec 원문과
    같다."""
    resolved = folder.expanduser().resolve()
    place = data_place.judge_place(resolved)
    if place.refusal is not None:
        raise host.HostStartError(place.refusal)
    if place.paths is not None:
        return place.paths
    return _ORIGINAL_DATA_PATHS(folder)


_ORIGINAL_DATA_PATHS = host.data_paths


@pytest.fixture
def www(tmp_path: Path) -> Path:
    root = tmp_path / "release"
    root.mkdir()
    (root / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    return root


def test_the_plugged_host_opens_data_under_the_mark_and_migrates_an_empty_disk(
    place: SimpleNamespace, www: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """꽂기 연습 — 표지(+ `CAPA_SSO=off`)로 진입 폴더(`entry_data_dir`)를 주면 새 서버가 저장소
    `data/` 를 열고, 빈 디스크의 두 DB 는 서버 시작의 마이그레이션이 만든다. DB 창구가 그 자리를
    연다."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import database

    monkeypatch.setattr(host, "data_paths", _plugged_data_paths)
    monkeypatch.setenv(names.ENV_CDEP_CONTAINER, names.CDEP_CONTAINER_VALUE)
    monkeypatch.setenv(names.ENV_SSO, "off")
    runtime.reset()
    calc_entry.forget_rechecks()
    try:
        app = host.create_host(www, data_dir=data_place.entry_data_dir())

        assert place.simulation.is_file() and place.equipment.is_file()
        assert Path(database()) == place.simulation.resolve()
        assert http(app, "GET", "/api/v1/views/voc").status == 200
    finally:
        remember_data_dir(None)
        calc_entry.forget_rechecks()


def test_the_plugged_host_keeps_todays_refusals_without_the_mark(
    place: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표지가 없으면 꽂은 판도 지금 판과 같은 글로 거절한다 — 같은 DB 폴더 · 파일 없는 사본."""
    for folder in (place.data, tmp_path / "copy"):
        with pytest.raises(host.HostStartError) as today:
            _ORIGINAL_DATA_PATHS(folder)
        with pytest.raises(host.HostStartError) as plugged:
            _plugged_data_paths(folder)
        assert str(plugged.value) == str(today.value)

    monkeypatch.setenv(names.ENV_CDEP_CONTAINER, names.CDEP_CONTAINER_VALUE)
    with pytest.raises(host.HostStartError, match="C-DEP 입구는 저장소 data/ 만"):
        _plugged_data_paths(tmp_path / "copy")


def _child(code_or_args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *code_or_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=180,
        cwd=PROJECT_ROOT,
        env=narrow_child_env(env),
    )


def test_importing_what_the_cdep_entry_needs_opens_no_database(tmp_path: Path) -> None:
    """조건 ④ — 입구를 미리 import 해 보는 물러서기(ops 4-1)가 DB 를 열지 않는다. 새 프로세스가
    `data/` 를 빈 tmp 로 옮긴 뒤 판정 · 진입 폴더 · 일꾼 · Drive 원천 · 새 서버 집을 들인다 —
    `duckdb.connect` 0 번, 폴더도 생기지 않고, 프로세스에 한 번인 동기화 판정도 내리지 않는다."""
    data = tmp_path / "data"
    result = _child(
        [str(PROJECT_ROOT / "tests" / "cdep_pod.py"), "probe", str(data)],
        {"PYTHONPATH": str(PROJECT_ROOT / "src"), "HOME": str(tmp_path), **MARK},
    )

    assert result.returncode == 0, result.stdout + result.stderr
    probe = json.loads(result.stdout.strip().splitlines()[-1])
    assert probe == {
        "kind": data_place.REPOSITORY,
        "entry": str(data.resolve()),
        "connects": [],
        "data_dir_exists": False,
        "boot_decided": False,
    }


_STREAMLIT_ENTRY = """
import sys
import capa_server  # noqa: F401
loaded = sorted(name for name in sys.modules if name.startswith("capa_simulation.api"))
print(loaded)
raise SystemExit(1 if loaded else 0)
"""


def test_the_streamlit_entry_never_imports_the_new_server_or_the_data_place(
    tmp_path: Path,
) -> None:
    """지금 입구(`capa_server.py`)는 새 서버 쪽(`capa_simulation.api` — 이 판정을 포함)을 들이지
    않는다 — 입구 칸이 없는 지금 앱 길은 이 판정과 무관하다."""
    result = _child(
        ["-c", _STREAMLIT_ENTRY],
        {
            "PYTHONPATH": os.pathsep.join([str(PROJECT_ROOT), str(PROJECT_ROOT / "src")]),
            "HOME": str(tmp_path),
        },
    )

    assert result.returncode == 0, result.stdout + result.stderr

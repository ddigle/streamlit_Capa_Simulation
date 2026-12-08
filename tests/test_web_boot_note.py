# Purpose: 새 서버 첫 계산 요청의 저장소 열기 결과가 최근 사건 고리에 지금 앱과 같은 한 줄로
# 남는지 본다.

"""첫 저장소 열기 사건(`api.calc_entry._ensure_bootstrapped` — 장부 F5).

지금 앱은 첫 회차 부트스트랩이 실패하면 시작 실패 판을 세우고 `runtime.note_boot_failure` 로
통합인증 점검 최근 사건 고리에 한 줄(같은 갈래가 이어지면 처음 한 번), 성공하면 `note_boot_success`
로 이어짐을 끊는다. 새 서버는 첫 계산 요청이 그 자리다 — 같은 판정(`boot_stop`)으로 같은 줄을 남기고
원래 예외는 그대로 올린다.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

from capa_simulation import application_bootstrap
from capa_simulation.api import calc_entry
from capa_simulation.auth import runtime
from capa_simulation.components import boot_stop

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _boot_lines() -> list[tuple[str, str]]:
    return [
        (item.value("reason"), item.value("kind"))
        for item in runtime.recent_events()
        if item.event == runtime.BOOT_FAIL_EVENT
    ]


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    calc_entry.forget_rechecks()
    runtime.note_boot_success()
    yield
    calc_entry.forget_rechecks()
    runtime.note_boot_success()


def test_a_failed_first_open_notes_its_branch_once_and_raises_the_same_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raised = PermissionError(13, "Permission denied")

    def refuse(*args: object, **kwargs: object) -> None:
        raise raised

    monkeypatch.setattr(application_bootstrap, "ensure_initial_scenario", refuse)
    database = str((tmp_path / "capa_simulation.duckdb").resolve())

    for _ in range(2):
        with pytest.raises(PermissionError) as caught:
            calc_entry._ensure_bootstrapped(database)
        assert caught.value is raised

    assert _boot_lines() == [(boot_stop.PERMISSION, "PermissionError")]


def test_a_later_success_breaks_the_run_so_the_next_failure_is_noted_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = application_bootstrap.ensure_initial_scenario
    failing = {"on": True}

    def flaky(*args: object, **kwargs: object) -> object:
        if failing["on"]:
            raise duckdb.IOException("IO Error: No space left on device")
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(application_bootstrap, "ensure_initial_scenario", flaky)
    database = str((tmp_path / "capa_simulation.duckdb").resolve())

    with pytest.raises(duckdb.IOException):
        calc_entry._ensure_bootstrapped(database)
    failing["on"] = False
    calc_entry._ensure_bootstrapped(database)
    calc_entry._ensure_bootstrapped(database)
    calc_entry.forget_rechecks()
    failing["on"] = True
    with pytest.raises(duckdb.IOException):
        calc_entry._ensure_bootstrapped(database)

    assert _boot_lines() == [
        (boot_stop.DISK_FULL, "IOException"),
        (boot_stop.DISK_FULL, "IOException"),
    ]


def test_a_database_held_by_another_process_is_noted_as_locked(tmp_path: Path) -> None:
    database = (tmp_path / "capa_simulation.duckdb").resolve()
    holder = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import duckdb, sys, time\n"
            f"connection = duckdb.connect({str(database)!r})\n"
            "print('ready', flush=True)\n"
            "sys.stdin.read()\n",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        cwd=PROJECT_ROOT,
    )
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "ready"
        with pytest.raises(duckdb.IOException):
            calc_entry._ensure_bootstrapped(str(database))
    finally:
        assert holder.stdin is not None
        holder.stdin.close()
        holder.wait(timeout=30)

    assert _boot_lines() == [(boot_stop.LOCKED, "IOException")]

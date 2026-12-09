# Purpose: 새 서버 첫 계산 요청의 저장소 열기 결과가 최근 사건 고리에 지금 앱과 같은 한 줄로
# 남는지 본다.

"""첫 저장소 열기 사건(`api.calc_entry._ensure_bootstrapped` — 장부 F5).

지금 앱은 첫 회차 부트스트랩이 실패하면 시작 실패 판을 세우고 `runtime.note_boot_failure` 로
통합인증 점검 최근 사건 고리에 한 줄(같은 갈래가 이어지면 처음 한 번), 성공하면 `note_boot_success`
로 이어짐을 끊는다. 새 서버는 첫 계산 요청이 그 자리다 — 같은 판정(`boot_stop`)으로 같은 줄을 남기고
원래 예외는 그대로 올린다.
"""

from __future__ import annotations

import os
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
from capa_simulation.persistence._sql_helpers import lock_holder_pid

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


def test_a_database_held_by_another_process_is_noted_with_the_current_apps_verdict(
    tmp_path: Path,
) -> None:
    """다른 프로세스가 쥔 저장소 — 남는 한 줄은 잡은 예외에 지금 앱 판정(`boot_stop`)이 내는 갈래다.

    DuckDB 글이 쥔 프로세스를 적으면(`(PID n)` — Windows 밖에서는 늘 적는다) 잠김(`LOCKED`)이다.
    Windows 공유 위반은 쥔 프로세스 없이 「Cannot open file」 만 올 때가 있고(`_sql_helpers` 주석),
    지금 앱도 그 글을 「열 수 없음」(`CANNOT_OPEN`)으로 읽는다. 두 갈래를 다 받지 않는다 — 잡은
    예외의 꼴이 기대 하나를 정한다.
    """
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
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=PROJECT_ROOT,
    )
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "ready"
        with pytest.raises(duckdb.IOException) as caught:
            calc_entry._ensure_bootstrapped(str(database))
    finally:
        assert holder.stdin is not None
        holder.stdin.close()
        holder.wait(timeout=30)

    named = lock_holder_pid(caught.value) is not None
    if sys.platform != "win32":
        assert named, f"Windows 밖의 DuckDB 잠금 글은 쥔 프로세스를 적는다: {caught.value}"
    if not named:
        assert "Cannot open file" in str(caught.value), f"Windows 공유 위반 꼴 아님: {caught.value}"
    expected = boot_stop.LOCKED if named else boot_stop.CANNOT_OPEN
    assert boot_stop.classify_boot_failure(caught.value).code == expected
    assert _boot_lines() == [(expected, "IOException")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            'IO Error: Could not set lock on file "/demo/capa_simulation.duckdb": Conflicting'
            " lock is held in /demo/python (PID 424242) by user demo.",
            boot_stop.LOCKED,
        ),
        (
            'IO Error: Cannot open file "D:\\a\\_temp\\capa_simulation.duckdb": The process cannot'
            " access the file because it is being used by another process.",
            boot_stop.CANNOT_OPEN,
        ),
    ],
    ids=["holder-named", "windows-sharing-violation"],
)
def test_each_held_database_message_is_noted_with_the_current_apps_verdict_on_every_os(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str, expected: str
) -> None:
    """쥔 저장소 글의 두 꼴을 어느 OS 에서나 잰다 — 쥔 프로세스를 적은 글은 잠김, 적지 않은 Windows
    공유 위반은 열 수 없음(지금 앱 판정 그대로). 진짜 프로세스로 재는 위 시험은 OS 가 내는 꼴 하나만
    닿으므로, Windows 에서도 잠김 갈래가 새 서버 길을 지나는지 여기서 본다."""
    raised = duckdb.IOException(text)

    def refuse(*args: object, **kwargs: object) -> None:
        raise raised

    monkeypatch.setattr(application_bootstrap, "ensure_initial_scenario", refuse)
    database = str((tmp_path / "capa_simulation.duckdb").resolve())

    with pytest.raises(duckdb.IOException) as caught:
        calc_entry._ensure_bootstrapped(database)

    assert caught.value is raised
    assert _boot_lines() == [(expected, "IOException")]


def test_the_first_seed_is_the_apps_own_write_even_for_a_viewer_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """빈 저장소의 첫 시드는 앱 자신의 쓰기다(지금 `app.py` 의 `as_system("system:app")`) — 첫 계산
    요청을 보낸 사람이 열람이어도 저장소 등급 벽(`@audited`)에 막히지 않고, 안쪽 쓰기의 행위자는
    `system:app` 이다. 운영 서버는 지금 시드를 쓰지 않으므로(`builtin_seed_allowed`) 그 판정만 풀어
    벽이 닿는 길(운영 + 통합인증 켜짐 판정기)을 잰다."""
    from web_sso_support import start_operational

    from capa_simulation import scenario_activation
    from capa_simulation.audit import recorder
    from capa_simulation.auth import grades
    from capa_simulation.persistence.cache import get_scenario_repository

    start_operational(monkeypatch)
    monkeypatch.setattr(scenario_activation, "builtin_seed_allowed", lambda: True)
    assert not grades.allowed("scenario.create"), "요청 밖 첫 요청은 열람으로 읽는다"
    actors: list[str | None] = []
    real = application_bootstrap.ensure_initial_scenario

    def watched(*args: object, **kwargs: object) -> object:
        held = recorder.system_actor()
        actors.append(None if held is None else held.actor)
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(application_bootstrap, "ensure_initial_scenario", watched)
    database = str((tmp_path / "capa_simulation.duckdb").resolve())

    calc_entry._ensure_bootstrapped(database)

    assert actors == ["system:app"]
    assert get_scenario_repository(database).latest_official_release() is not None
    assert _boot_lines() == []

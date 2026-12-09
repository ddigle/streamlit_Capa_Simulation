# Purpose: 새 서버가 공식버전 자동 갱신 예약을 지금 앱과 같은 조건 · 같은 때에 세우는지 지킨다.

"""새 서버의 자동 갱신 예약 자리(`api.auto_update_boot` — 장부 K1 · 반박 X2).

- 지금 앱은 회차마다 부트스트랩 뒤에 `ensure_auto_update_scheduler` 를 부른다. 새 서버는 계산 입구의
  부트스트랩(`calc_entry._ensure_bootstrapped`)이 성공한 부름마다 같은 함수를 부르고, 「자동 갱신」
  탭 값도 「스레드 없음」 을 읽기 전에 그 부트스트랩을 지난다 — 실패한 부트스트랩 뒤에는 (탭 값
  자리도) 부르지 않고, 세우다 넘어지면 다음 요청이 다시 해 본다.
- 끝-끝은 가짜 시계 · 가짜 BigDataQuery(`auto_update_fakes`)로 첫 요청이 세운 **실제 스레드**가
  지정 시각을 지나 회차 하나를 끝까지 도는지 본다(사외에는 BigDataQuery 가 없다).
- 「스레드 없음」(`AU-02`)은 세 갈래 — 허락 없음(이 서버에서는 꺼짐) · 허락 + 섬(켜짐) · 허락 + 못
  섬(스레드 없음).
- 예약 스레드 안의 쓰기는 운영 + 켜짐 서버에서도 등급 벽을 지난다 — 새 서버 판정기 · 기록기가 스레드
  이름으로 먼저 가른다(요청 칸이 없는 스레드).

허락 칸은 모든 시험에서 conftest 가 지운다 — 여기서는 시험 안에서 다시 넣고, 세운 스레드는 끝에
멈춘다(다른 시험의 「스레드 없음」 단언을 지키려고).
"""

from __future__ import annotations

import json
import threading
import time as wall_time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from asgi_driver import http
from auto_update_fakes import FakeBigDataQuery, catalog_frame, new_repository, official_w40

import capa_simulation.auto_update_scheduler as scheduler_module
from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import create_host
from capa_simulation.auto_official_update_runner import AutoUpdateRunResult
from capa_simulation.auto_update_scheduler import (
    ENV_VAR,
    THREAD_NAME,
    AutoUpdateScheduler,
    running_scheduler,
)
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.auto_official_update import (
    STATUS_PUBLISHED,
    TRIGGER_SCHEDULED,
    AutoUpdateConfig,
)

TAB = "/api/v1/scenario-mgmt/auto-update"
SUMMARY = "/api/v1/intro/summary"
VIEW = "/api/v1/views/scenario-management"
ALERTS = "scenario_management@자동 갱신/alerts"
DAY = date(2026, 10, 15)
SLOT = time(7, 0)


@dataclass
class Clock:
    """손으로 돌리는 시계 — 배경 스레드도 같은 값을 읽는다."""

    now: datetime

    def __call__(self) -> datetime:
        return self.now


def _no_round(repository: DuckDBScenarioRepository, **kwargs: Any) -> AutoUpdateRunResult:
    """회차 함수 대역 — 돌지 않는다(켜짐 · 스레드만 보는 시험)."""
    return AutoUpdateRunResult(None, "가짜 회차")


@pytest.fixture
def stopped() -> Iterator[list[AutoUpdateScheduler]]:
    """세운 예약을 끝에 멈춘다 — 프로세스에 하나라 남으면 다른 시험이 그것을 찾는다."""
    made: list[AutoUpdateScheduler] = []
    yield made
    for scheduler in made:
        scheduler.stop(timeout=30)
    assert running_scheduler() is None


def _factory(
    made: list[AutoUpdateScheduler], **options: Any
) -> Callable[[DuckDBScenarioRepository], AutoUpdateScheduler]:
    """`ensure_auto_update_scheduler` 가 부르는 생성자 자리 — 시계 · 회차 · 간격만 바꾼 실제
    예약."""
    original = AutoUpdateScheduler

    def build(repository: DuckDBScenarioRepository) -> AutoUpdateScheduler:
        scheduler = original(repository, **options)
        made.append(scheduler)
        return scheduler

    return build


def _refused(repository: DuckDBScenarioRepository) -> AutoUpdateScheduler:
    raise RuntimeError("예약 저장소를 열지 못함(시험)")


def _host(folder: Path, www: Path) -> Any:
    calc_entry.forget_rechecks()
    return create_host(www, data_dir=folder)


@pytest.fixture
def restored_paths() -> Iterator[None]:
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


# --------------------------------------------------------------------------- 부르는 자리
def test_every_successful_bootstrap_calls_the_hook_and_a_failed_one_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, restored_paths: None
) -> None:
    """지금 앱 회차의 차례 — 부트스트랩이 지나야 예약을 부르고, 지날 때마다 부른다(대역)."""
    import capa_simulation.application_bootstrap as bootstrap_module

    calls: list[str] = []
    monkeypatch.setattr(
        scheduler_module, "ensure_auto_update_scheduler", lambda path, **_: calls.append(path)
    )
    calc_entry.forget_rechecks()
    good = str((tmp_path / "good.duckdb").resolve())
    new_repository(Path(good))

    calc_entry._ensure_bootstrapped(good)
    calc_entry._ensure_bootstrapped(good)
    assert calls == [good, good]

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("부트스트랩 실패(시험)")

    monkeypatch.setattr(bootstrap_module, "ensure_initial_scenario", broken)
    bad = str((tmp_path / "bad.duckdb").resolve())
    with pytest.raises(RuntimeError):
        calc_entry._ensure_bootstrapped(bad)
    assert calls == [good, good]


def test_a_start_that_fails_is_tried_again_by_the_next_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stopped: list[AutoUpdateScheduler],
    restored_paths: None,
) -> None:
    """지금 앱은 세우다 넘어지면 다음 회차가 다시 해 본다 — 새 서버는 다음 요청이 다시 해 본다."""
    monkeypatch.setenv(ENV_VAR, "1")
    calc_entry.forget_rechecks()
    path = str((tmp_path / "retry.duckdb").resolve())
    new_repository(Path(path))
    monkeypatch.setattr(scheduler_module, "AutoUpdateScheduler", _refused)

    calc_entry._ensure_bootstrapped(path)
    assert running_scheduler() is None

    monkeypatch.setattr(
        scheduler_module,
        "AutoUpdateScheduler",
        _factory(stopped, run=_no_round, tick_seconds=3600.0),
    )
    calc_entry._ensure_bootstrapped(path)
    assert len(stopped) == 1 and running_scheduler() is stopped[0]


def test_no_opt_in_means_no_thread_and_no_scheduler_import_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, restored_paths: None
) -> None:
    """허락 칸이 없으면 환경변수만 보고 돌아간다 — 생성자를 부르지 않는다."""
    made: list[AutoUpdateScheduler] = []
    monkeypatch.setattr(scheduler_module, "AutoUpdateScheduler", _factory(made, run=_no_round))
    calc_entry.forget_rechecks()
    path = str((tmp_path / "off.duckdb").resolve())
    new_repository(Path(path))

    calc_entry._ensure_bootstrapped(path)
    calc_entry._ensure_bootstrapped(path)

    assert made == [] and running_scheduler() is None


# --------------------------------------------------------------------------- 끝-끝(가짜 시계)
def test_the_first_request_stands_one_thread_and_a_fake_clock_round_publishes(
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
    stopped: list[AutoUpdateScheduler],
    restored_paths: None,
) -> None:
    """허락이 있으면 첫 요청이 예약 하나를 세우고(다시 와도 하나), 지정 시각을 지나면 그 스레드가
    예약 회차를 끝까지 돌아 새 공식버전을 낸다."""
    folder = tmp_path_factory.mktemp("bootdb")
    repository = new_repository(folder / "capa_simulation.duckdb")
    official_w40(repository)
    current = repository.load_auto_official_update_settings()
    repository.replace_auto_official_update_settings(
        AutoUpdateConfig(
            enabled=True,
            check_time=SLOT,
            keyword=current.config.keyword,
            threshold=current.config.threshold,
        ),
        expected_version=current.version,
    )
    fake = FakeBigDataQuery(catalog_frame(("PSM W41", "SIM-W41", "2026-10-12 09:00:00")))
    clock = Clock(datetime.combine(DAY, time(6, 59, 40)))
    cleared: list[str] = []
    monkeypatch.setenv(ENV_VAR, "1")
    monkeypatch.setattr(
        scheduler_module,
        "AutoUpdateScheduler",
        _factory(
            stopped,
            clock=clock,
            sources=fake.sources,
            after_publish=lambda: cleared.append("cleared"),
            tick_seconds=0.05,
        ),
    )
    app = _host(folder, tmp_path_factory.mktemp("www"))
    assert running_scheduler() is None, "서버를 세우는 것만으로는 서지 않는다(첫 접속 때 선다)"

    for target in (SUMMARY, SUMMARY, VIEW):
        assert http(app, "GET", target).status == 200

    assert len(stopped) == 1
    scheduler = stopped[0]
    assert running_scheduler() is scheduler
    threads = [item for item in threading.enumerate() if item.name == THREAD_NAME]
    assert len(threads) == 1 and threads[0].daemon
    assert scheduler._repository.database_path.resolve() == settings.DUCKDB_PATH.resolve()

    clock.now = datetime.combine(DAY, time(7, 0, 10))
    deadline = wall_time.monotonic() + 120
    runs: list[Any] = []
    while wall_time.monotonic() < deadline:
        runs = [run for run in repository.list_auto_official_update_runs() if run.status]
        if runs and runs[0].status == STATUS_PUBLISHED:
            break
        wall_time.sleep(0.1)
    assert len(runs) == 1, runs
    assert (runs[0].status, runs[0].trigger_kind) == (STATUS_PUBLISHED, TRIGGER_SCHEDULED)
    assert runs[0].run_key == f"scheduled:{DAY.isoformat()}"
    assert cleared == ["cleared"]
    assert repository.latest_official_release().release_no == 2  # type: ignore[union-attr]

    # 탭은 벽시계로 마지막 확인을 견주므로 가짜 시계의 회차는 「멈춘 것 같음」 꼬리가 붙는다 — 서
    # 있다는 갈래(켜짐)만 본다.
    status, body = _get(app, TAB)
    assert status == 200
    line = body["data"]["status"]["lines"][0]
    assert line["label"] == "예약" and line["value"].startswith("켜짐")


# ------------------------------------------------------------------------ 「스레드 없음」 세 갈래
@pytest.fixture
def warm_host(tmp_path_factory: pytest.TempPathFactory, restored_paths: None) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("au2db")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    return _host(folder, tmp_path_factory.mktemp("www"))


def _tab(app: Any) -> tuple[dict[str, Any], dict[str, bool]]:
    status, body = _get(app, TAB)
    assert status == 200, body
    data = body["data"]
    alerts = {note["code"]: note["active"] for note in data["blocks"][ALERTS]["items"]}
    return data["status"]["lines"][0], alerts


def test_without_opt_in_the_tab_says_off_here(warm_host: Any) -> None:
    line, alerts = _tab(warm_host)
    assert line["value"] == "이 서버에서는 꺼짐"
    assert alerts == {"AU-01": False, "AU-02": False}
    assert running_scheduler() is None


def test_opted_in_and_standing_the_tab_says_on(
    warm_host: Any, monkeypatch: pytest.MonkeyPatch, stopped: list[AutoUpdateScheduler]
) -> None:
    """탭 값이 다른 요청보다 먼저 와도 그 자리에서 세우고 「켜짐」 을 읽는다."""
    monkeypatch.setenv(ENV_VAR, "1")
    monkeypatch.setattr(
        scheduler_module,
        "AutoUpdateScheduler",
        _factory(stopped, run=_no_round, tick_seconds=3600.0),
    )
    line, alerts = _tab(warm_host)
    assert line == {"label": "예약", "value": "켜짐"}
    assert alerts == {"AU-01": False, "AU-02": False}
    assert len(stopped) == 1


def test_opted_in_but_not_standing_the_tab_says_no_thread(
    warm_host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """허락은 있는데 세우지 못했다 — 「스레드 없음」 값 줄과 `AU-02` 가 선다(지금 앱과 같은
    판정)."""
    monkeypatch.setenv(ENV_VAR, "1")
    monkeypatch.setattr(scheduler_module, "AutoUpdateScheduler", _refused)
    line, alerts = _tab(warm_host)
    assert (line["value"], line["tone"]) == ("스레드 없음", "red")
    assert ENV_VAR in line["tail"]
    assert alerts == {"AU-01": False, "AU-02": True}
    assert running_scheduler() is None


def test_the_tab_does_not_stand_the_scheduler_before_a_bootstrap_passes(
    warm_host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """탭 값이 먼저 와도 지금 앱 회차의 차례 — 부트스트랩이 넘어지면 예약을 부르지 않고(지금 앱은
    시작 실패 판에서 멈춤) 저장소 준비 오류로 답한다. 부트스트랩이 지나면 그 끝에서 한 번 부른다."""
    import capa_simulation.application_bootstrap as bootstrap_module

    calls: list[str] = []
    monkeypatch.setattr(
        scheduler_module, "ensure_auto_update_scheduler", lambda path, **_: calls.append(path)
    )

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("부트스트랩 실패(시험)")

    original = bootstrap_module.ensure_initial_scenario
    monkeypatch.setattr(bootstrap_module, "ensure_initial_scenario", broken)
    status, body = _get(warm_host, TAB)
    assert calls == []
    # 이 창구 묶음의 저장소 준비 오류 갈래(`scenario_mgmt._handled` — 지금 앱 시작 실패 판과 같은
    # `BOOTSTRAP_ERRORS` · 같은 글)로 간다.
    assert (status, body["error"]) == (503, "store_unavailable")

    monkeypatch.setattr(bootstrap_module, "ensure_initial_scenario", original)
    status, _body = _get(warm_host, TAB)
    assert status == 200
    assert calls == [str(settings.DUCKDB_PATH)]


# --------------------------------------------------------------------------- 스레드 안의 신원
def test_the_scheduler_thread_passes_the_new_server_grade_wall_by_its_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """운영 + 켜짐의 새 서버 판정기 · 기록기는 요청 칸이 없는 예약 스레드를 그 이름으로 가른다 —
    회차의 쓰기(`claim_auto_official_update_run` · 발행)가 등급 벽에 막히지 않는다. 다른 이름의 낯선
    스레드는 열람이다(넓어지지 않는다)."""
    from capa_simulation.audit import recorder
    from capa_simulation.auth import grades, request_context, runtime
    from capa_simulation.auth.config import SsoMode

    monkeypatch.setattr(
        runtime, "config", lambda: SimpleNamespace(operational=True, mode=SsoMode.ON)
    )
    seen: dict[str, tuple[bool, str, str]] = {}

    def look(label: str) -> None:
        who = request_context.api_caller()
        actor = recorder.resolve_actor()
        seen[label] = (who.unrestricted, who.grade, actor.actor)

    for label, name in (("scheduler", THREAD_NAME), ("stranger", "capa-test-stranger")):
        worker = threading.Thread(target=look, args=(label,), name=name, daemon=True)
        worker.start()
        worker.join(timeout=10)

    assert seen["scheduler"][0] is True
    assert seen["scheduler"][2] == recorder.SYSTEM_THREADS[THREAD_NAME]
    assert seen["stranger"][:2] == (False, grades.VIEWER)

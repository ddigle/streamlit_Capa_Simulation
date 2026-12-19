# Purpose: 동기화 일꾼의 개선 하루 정리 갈래 — 회차 때 · S3 0 · 감사 한 줄 · SY-02 그대로를 본다.

"""`object_sync_worker` 의 개선 정리 갈래.

스레드 없이 `tick` 을 가짜 시계로 돌린다. 정리 회차는 진짜 `improve_cleanup.run_scheduled` 를
메모리 저장소(`improve_fakes.MemoryDrive`) 위에서 부르거나, 회차 하나를 대역으로 바꿔 본다. 감사
줄은 기록기 `record` 를 받아 적는 대역으로 본다(사건 표에 줄이 없어도 부름 꼴을 본다). 값은 모두
합성이다.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from improve_fakes import MemoryDrive
from object_store_fakes import seed_pair

from capa_simulation import object_sync_worker as worker_module
from capa_simulation.audit import events as audit_events
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.io import bucket_place, improve_cleanup, improve_store
from capa_simulation.io.bucket_place import PlaceInfo
from capa_simulation.io.s3_small import S3Target
from capa_simulation.object_sync_engine import PruneOutcome, PublishOutcome, SyncPaths, WatchResult
from capa_simulation.object_sync_worker import (
    IMPROVE_ROUND_SECONDS,
    TICK_STALE_SECONDS,
    WAKE_SECONDS,
    ObjectSyncWorker,
    SyncHealth,
    assess,
)
from capa_simulation.persistence import sync_state
from capa_simulation.persistence.sync_state import MarkClock
from capa_simulation.services.object_storage_manifest import PrunePlan, PushDecision

FIRST = improve_cleanup.FIRST_SECONDS
EVERY = improve_cleanup.EVERY_SECONDS
NOW = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
TARGET = S3Target("http://127.0.0.1:9", "demo-bucket", "us-east-1", "demo-key", "demo-secret")
EVENT = "sys_improve_cleanup"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


@dataclass
class QuietEngine:
    """DB 올리기 · HEAD · 정리가 늘 깨끗한 가짜(개선 갈래만 본다)."""

    paths: SyncPaths
    uploads: int = 0
    watched: int = 0
    pruned: int = 0

    def upload(self) -> PublishOutcome:
        self.uploads += 1
        return PublishOutcome(decision=PushDecision.UP_TO_DATE)

    def watch(self) -> WatchResult:
        self.watched += 1
        return WatchResult(PushDecision.UP_TO_DATE, 1)

    def prune(self, should_stop: Any) -> PruneOutcome:
        del should_stop
        self.pruned += 1
        return PruneOutcome(plan=PrunePlan(), deleted=0)


@dataclass
class Rig:
    clock: FakeClock
    worker: ObjectSyncWorker
    lines: list[dict[str, Any]] = field(default_factory=list)

    def tick_at(self, offset: float) -> float:
        self.clock.now = 1_000.0 + offset
        return self.worker.tick()

    def improve_lines(self) -> list[dict[str, Any]]:
        return [line for line in self.lines if line["ev"] == EVENT]


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Rig]:
    sync_state.clear_all()
    clock = FakeClock()
    monkeypatch.setattr(sync_state, "_monotonic", clock)
    paths = seed_pair(tmp_path)
    sync_state.enable(paths.registry)
    for name, path in paths.databases.items():
        sync_state.adopt_clean(path, dataset=name)
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    improve_store.reset()
    improve_cleanup.forget()
    made = Rig(clock, ObjectSyncWorker(QuietEngine(paths), clock=clock))

    def record(ev: str, **kwargs: Any) -> None:
        made.lines.append({"ev": ev, **kwargs})

    monkeypatch.setattr(audit_recorder, "record", record)
    yield made
    improve_store.reset()
    improve_cleanup.forget()
    sync_state.clear_all()


def _count_rounds(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """회차 대역 — 부를 때마다 하나를 적고 S3 를 부르지 않는다(셈 없음)."""
    called: list[int] = []

    def scheduled(should_stop: Any = None) -> None:
        del should_stop
        called.append(1)

    monkeypatch.setattr(improve_cleanup, "run_scheduled", scheduled)
    return called


def _tick_until(rig: Rig, offset: float, done: Any) -> None:
    """같은 때에 몇 번 깨운다 — 앞 갈래(HEAD 확인 · 정리)가 먼저 돌고 개선은 빈 때만 돈다."""
    for _ in range(4):
        rig.tick_at(offset)
        if done():
            return


def _settle(rig: Rig) -> None:
    """시작 HEAD 확인과 첫 정리를 지나 보낸다(개선 첫 회차 전)."""
    rig.tick_at(0)
    rig.tick_at(worker_module.PRUNE_FIRST_SECONDS)
    rig.tick_at(worker_module.PRUNE_FIRST_SECONDS + 1)


def _ready(monkeypatch: pytest.MonkeyPatch, drive: MemoryDrive) -> None:
    """자리 ready — 저장소 한 벌은 메모리 저장소 위."""
    store = improve_store.ImproveStore(drive, conditional_put=True, clock=lambda: NOW)
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("ready", TARGET, True))
    monkeypatch.setattr(improve_store, "store", lambda: store)


# --------------------------------------------------------------------------- 시계
def test_the_first_round_comes_fifteen_minutes_after_start_then_daily(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rounds = _count_rounds(monkeypatch)
    _settle(rig)
    rig.tick_at(FIRST - 1)
    assert rounds == []

    _tick_until(rig, FIRST, lambda: rounds)
    assert len(rounds) == 1

    rig.tick_at(FIRST + 1)
    _tick_until(rig, FIRST + EVERY - 1, lambda: len(rounds) > 1)
    assert len(rounds) == 1

    _tick_until(rig, FIRST + EVERY, lambda: len(rounds) > 1)
    assert len(rounds) == 2


def test_the_round_waits_while_another_branch_is_due(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """개선은 사슬 맨 끝 — 같은 때 HEAD 확인이 밀려 있으면 그것이 먼저고 개선은 다음 깸이다."""
    rounds = _count_rounds(monkeypatch)
    rig.tick_at(0)
    rig.tick_at(FIRST + 2 * worker_module.WATCH_SECONDS)  # HEAD 확인 · 정리 · 개선이 모두 밀림

    assert rounds == []
    _tick_until(rig, FIRST + 2 * worker_module.WATCH_SECONDS, lambda: rounds)
    assert len(rounds) == 1


def test_the_wake_time_counts_the_next_round(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    _count_rounds(monkeypatch)
    _settle(rig)

    assert rig.tick_at(FIRST - 20) == pytest.approx(20)


# --------------------------------------------------------------------------- 저장소 · 감사
@pytest.mark.parametrize(("switch", "place"), [("off", "ready"), ("read", "ready"), ("on", "off")])
def test_a_resting_round_makes_no_storage_call_and_no_audit_line(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, switch: str, place: bucket_place.Place
) -> None:
    drive = MemoryDrive()
    _ready(monkeypatch, drive)
    target = TARGET if place == "ready" else None
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo(place, target, True))
    monkeypatch.setenv(improve_store.SWITCH_ENV, switch)
    _settle(rig)

    _tick_until(rig, FIRST, lambda: False)

    assert drive.calls == []
    assert rig.improve_lines() == []
    assert improve_cleanup.last_tally() is None


def test_a_ready_round_is_the_deleting_round_and_leaves_one_system_line(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    drive = MemoryDrive()
    _ready(monkeypatch, drive)
    _settle(rig)
    assert drive.calls == []

    _tick_until(rig, FIRST, lambda: rig.improve_lines())

    assert drive.calls, "자리 ready 에서는 요약을 읽는다"
    assert drive.count("DELETE") == 0, "31일 넘은 카드가 없으면 지움 회차도 DELETE 0"
    assert rig.improve_lines() == [
        {
            "ev": EVENT,
            "out": "success",
            "actor": "system:object_sync",
            "det": {"cards": 0, "photos": 0, "objects": 0, "skipped": 0},
        }
    ]
    tally = improve_cleanup.last_tally()
    assert tally is not None and tally.deleted is True
    spec = audit_events.spec_of(EVENT)
    assert spec is not None and spec.cat == "system"
    assert set(rig.improve_lines()[0]["det"]) == spec.det_keys


def test_a_stopped_round_is_a_failed_line_and_leaves_the_db_failure_count_alone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    stopped = improve_cleanup.CleanupTally(NOW, False, 0, 0, 0, 0, "store_down")
    monkeypatch.setattr(improve_cleanup, "run_scheduled", lambda *_args: stopped)
    _settle(rig)

    _tick_until(rig, FIRST, lambda: rig.improve_lines())

    assert [line["out"] for line in rig.improve_lines()] == ["fail"]
    status = rig.worker.status()
    assert status.failures == 0 and status.failure_kind is None


def test_a_round_that_raises_is_one_log_line_and_moves_to_tomorrow(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rounds: list[int] = []

    def broken(*_args: Any) -> None:
        rounds.append(1)
        raise RuntimeError("demo")

    monkeypatch.setattr(improve_cleanup, "run_scheduled", broken)
    _settle(rig)

    with caplog.at_level("WARNING", logger=worker_module.__name__):
        _tick_until(rig, FIRST, lambda: rounds)

    assert len(rounds) == 1
    status = rig.worker.status()
    assert status.failures == 0 and status.failure_kind is None
    assert [line["ev"] for line in rig.lines if line["ev"].startswith("sys_sync")] == []
    assert rig.improve_lines() == []
    logged = [r.getMessage() for r in caplog.records if r.name == worker_module.__name__]
    assert logged == ["개선 하루 정리 실패 — RuntimeError"]
    _tick_until(rig, FIRST + 1, lambda: len(rounds) > 1)
    assert len(rounds) == 1


def test_a_long_round_is_not_a_missing_worker_but_a_hung_one_is(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """회차 동안은 회차 마감으로 판정한다 — 3분을 넘겨도 진행이고, 마감을 넘기면 멈춘 것이다."""
    seen: list[SyncHealth] = []

    def slow(*_args: Any) -> None:
        rig.clock.now += TICK_STALE_SECONDS + 100
        seen.append(_health(rig))
        rig.clock.now += IMPROVE_ROUND_SECONDS
        seen.append(_health(rig))

    monkeypatch.setattr(improve_cleanup, "run_scheduled", slow)
    _settle(rig)
    _tick_until(rig, FIRST, lambda: seen)

    assert seen[0].overdue is None
    assert seen[1].overdue == "worker_absent"
    assert _health(rig, extra=WAKE_SECONDS - 1).overdue is None


def test_a_round_gives_way_to_an_upload_and_picks_up_the_rest_soon(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """올리기 요청이 서면 회차가 카드 사이에서 멈추고(`should_stop` 참), 남은 몫은 하루가 아니라
    `IMPROVE_LEFTOVER_SECONDS` 뒤에 잇는다. 그 사이 올리기가 먼저 돈다."""
    asked: list[bool] = []
    tally = improve_cleanup.CleanupTally(NOW, False, 0, 0, 0, 0, None)

    def scheduled(should_stop: Any) -> improve_cleanup.CleanupTally:
        assert should_stop() is False
        if not asked:
            sync_state.request_upload()
        asked.append(should_stop())
        return tally

    monkeypatch.setattr(improve_cleanup, "run_scheduled", scheduled)
    _settle(rig)
    _tick_until(rig, FIRST, lambda: asked)
    assert asked == [True]
    uploads = rig.worker._engine.uploads  # type: ignore[attr-defined]
    rig.tick_at(FIRST + 1)
    assert rig.worker._engine.uploads == uploads + 1  # type: ignore[attr-defined]

    leftover = worker_module.IMPROVE_LEFTOVER_SECONDS
    assert leftover < EVERY
    _tick_until(rig, FIRST + leftover - 1, lambda: len(asked) > 1)
    assert len(asked) == 1
    _tick_until(rig, FIRST + leftover, lambda: len(asked) > 1)
    assert asked == [True, False]
    assert len(rig.improve_lines()) == 2


def _health(rig: Rig, *, extra: float = 0.0) -> SyncHealth:
    alive = replace(rig.worker.status(), alive=True)
    return assess(alive, MarkClock(), rig.clock.now + extra)

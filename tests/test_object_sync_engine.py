# Purpose: 세대 게시·받기·되돌리기의 차례와 어느 단계에서 끊겨도 정본을 잃지 않음을 검증한다.

"""유실을 막는 차례를 지키는 시험.

조각 시험(판정 · 사이드카 · 스냅샷)이 지키지 못하는 것이 여기 있다 — **포인터는 들어갔는데 실패로
끝난 뒤의 같은 프로세스 다음 회차**, 두 사이드카 사이의 실패, 회차 중 이어 적은 DB 에 든 저장,
끝나는 옛 pod 의 늦은 게시. 저장 전 실패만 흉내 내면 이 길이 모두 통과한다.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from child_env import narrow_child_env
from object_store_fakes import (
    CONNECT_TEXT,
    Failure,
    FakeStore,
    add_row,
    fake_client,
    row_count,
    seed_database,
    seed_pair,
)

from capa_simulation import object_sync_engine as engine
from capa_simulation import settings as app_settings
from capa_simulation.io.object_storage import ObjectStorageError
from capa_simulation.object_sync_engine import ExportedSnapshot, PublishStop
from capa_simulation.object_sync_worker import (
    FAILURE_BACKOFF_SECONDS,
    WATCH_SECONDS,
    ObjectSyncWorker,
    StorageEngine,
)
from capa_simulation.persistence import snapshot_export, sync_state
from capa_simulation.persistence._sql_helpers import connect
from capa_simulation.services import object_storage_manifest as manifest
from capa_simulation.services.object_storage_manifest import (
    BLOCKING_PUSH,
    DatasetName,
    Member,
    PullDecision,
    PushDecision,
)


@pytest.fixture()
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """임시 자리의 두 DB + 가짜 저장소 + 첫 세대까지."""
    sync_state.clear_all()
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    sync_state.enable(paths.registry)
    store = FakeStore()
    client = fake_client(store)
    exporter = engine.offline_exporter(paths)
    first = engine.init_generation(
        client, paths, exporter=exporter, note="첫 세대", keep_writer=True
    )
    assert first.published
    yield SimpleNamespace(
        paths=paths,
        store=store,
        client=client,
        exporter=exporter,
        simulation=paths.databases["simulation"],
        equipment=paths.databases["equipment"],
        folder=tmp_path,
    )
    sync_state.clear_all()


def _save(rig: SimpleNamespace, dataset: DatasetName = "simulation", value: int = 321) -> None:
    path = rig.paths.databases[dataset]
    add_row(path, value)
    sync_state.mark_dirty(path)


def _publish(rig: SimpleNamespace) -> engine.PublishOutcome:
    return engine.publish_generation(
        rig.client, rig.paths, exporter=rig.exporter, origin="app", note="앱 저장"
    )


def _state(rig: SimpleNamespace) -> sync_state.GenerationState:
    return sync_state.read_generation(rig.paths.generation)


def _head_seq(rig: SimpleNamespace) -> int:
    return manifest.seq_from_pointer_key(rig.store.pointer_keys()[0])


def _wipe_disk(rig: SimpleNamespace) -> None:
    """CI/CD 를 흉내 낸다 — 새 pod 의 빈 디스크."""
    for path in rig.paths.databases.values():
        path.unlink(missing_ok=True)
        snapshot_export.wal_path(path).unlink(missing_ok=True)
        sync_state.sidecar_path(path).unlink(missing_ok=True)
    rig.paths.generation.unlink(missing_ok=True)


def _another_writer_publishes(rig: SimpleNamespace, *, seq: int | None = None) -> str:
    """남이 세대를 낸다. 키만 넣어도 목록 판정에는 그것으로 족하다."""
    head = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    pointer = manifest.next_pointer(
        head,
        members=head.members,
        origin="app",
        token="abcdef01",
        app_version="demo",
        author="demo@other",
        created_at_utc="2026-11-07T00:00:00Z",
        note="",
    )
    key = pointer.pointer_key
    rig.store.objects[key] = manifest.pointer_to_json(pointer).encode("utf-8")
    return key


# --------------------------------------------------------------------------- 올리기
def test_the_first_generation_holds_both_members(rig: SimpleNamespace) -> None:
    pointer = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])

    assert pointer.seq == 1
    assert pointer.origin == "init"
    assert {member.seq for member in pointer.members.values()} == {1}


def test_only_the_changed_database_is_uploaded(rig: SimpleNamespace) -> None:
    """바뀌지 않은 DB 는 앞 세대의 멤버를 그대로 이어 적는다 — 그래서 키에 멤버 세대를 싣는다."""
    _save(rig)

    outcome = _publish(rig)

    assert outcome.published
    assert list(outcome.uploaded) == ["simulation"]
    pointer = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    assert pointer.members["simulation"].seq == 2
    assert pointer.members["equipment"].seq == 1
    assert manifest.member_seqs_from_pointer_key(pointer.pointer_key) == {
        "simulation": 2,
        "equipment": 1,
    }
    assert len(rig.store.keys("equipment/snapshots/")) == 1


def test_publishing_follows_the_order(rig: SimpleNamespace) -> None:
    """목록 → 스냅샷(시뮬 → 설비) → 목록 → 포인터 → 목록. 이 차례가 유실 방지의 전부다."""
    _save(rig, "simulation")
    _save(rig, "equipment")
    rig.store.calls.clear()

    _publish(rig)

    kinds = [
        ("list" if op == "list-objects-v2" else key.split("/")[0])
        for op, key in rig.store.operations()
    ]
    assert kinds == ["list", "simulation", "equipment", "list", "generations", "list"]


def test_a_carried_member_is_checked_in_the_store_before_its_snapshot_is_taken(
    rig: SimpleNamespace,
) -> None:
    """이어 적을 멤버가 저장소에 있는지 스냅샷을 뜨기 앞에 본다. 있으면 그대로 이어 적는다."""
    _save(rig, "simulation")
    rig.store.calls.clear()

    outcome = _publish(rig)

    kinds = [
        ("list" if op == "list-objects-v2" else f"{op.split('-')[0]} {key.split('/')[0]}")
        for op, key in rig.store.operations()
    ]
    assert kinds == [
        "list",
        "head equipment",
        "put simulation",
        "list",
        "put generations",
        "list",
    ]
    assert outcome.published and list(outcome.uploaded) == ["simulation"]
    assert outcome.restored == ()


@pytest.mark.parametrize("damage", ["gone", "resized"])
def test_a_carried_member_missing_from_the_store_is_exported_again(
    rig: SimpleNamespace, damage: str
) -> None:
    """지워졌거나 다른 크기로 바뀐 앞 세대 멤버를 이어 적으면 다음 받기가 깨진 세대로 멈춘다."""
    old_key = rig.store.keys("equipment/snapshots/")[0]
    if damage == "gone":
        del rig.store.objects[old_key]
    else:
        rig.store.objects[old_key] = b"x"
    _save(rig, "simulation")

    outcome = _publish(rig)

    assert outcome.published
    assert list(outcome.uploaded) == ["simulation", "equipment"]
    assert outcome.restored == ("equipment",)
    pointer = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    assert {name: member.seq for name, member in pointer.members.items()} == {
        "simulation": 2,
        "equipment": 2,
    }
    assert pointer.members["equipment"].snapshot_key in rig.store.objects
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok
    assert row_count(rig.simulation) == 11
    assert row_count(rig.equipment) == 10


def test_an_unclear_carried_member_check_exports_it_again(rig: SimpleNamespace) -> None:
    """없는 객체에 403 을 주는 저장소도 있다 — 확인이 애매하면 다시 떠서 올리는 쪽으로 간다."""
    old_key = rig.store.keys("equipment/snapshots/")[0]
    rig.store.failures.append(
        Failure(
            "head-object",
            "equipment/snapshots/",
            times=10,
            stderr="An error occurred (403) when calling the HeadObject operation: Forbidden\n",
            returncode=254,
        )
    )
    _save(rig, "simulation")

    outcome = _publish(rig)

    assert outcome.published
    assert outcome.restored == ("equipment",)
    pointer = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    assert pointer.members["equipment"].seq == 2
    assert old_key in rig.store.objects
    assert len(rig.store.keys("equipment/snapshots/")) == 2


def test_nothing_changed_uploads_nothing(rig: SimpleNamespace) -> None:
    before = dict(rig.store.objects)

    outcome = _publish(rig)

    assert outcome.decision is PushDecision.UP_TO_DATE
    assert rig.store.objects == before


def test_a_save_during_the_upload_keeps_its_mark(rig: SimpleNamespace) -> None:
    """스냅샷 뒤 저장은 그 세대에 없다. 게시는 성공하고 표시는 남아 다음 회차가 싣는다."""
    _save(rig)
    saved: list[str] = []

    def save_during_put(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith("simulation/") and not saved:
            saved.append(key)
            _save(rig, "simulation", 777)

    rig.store.before = save_during_put

    assert _publish(rig).published
    assert sync_state.treat_as_dirty(rig.simulation) is True

    rig.store.before = None
    assert _publish(rig).published
    assert sync_state.treat_as_dirty(rig.simulation) is False
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok
    assert row_count(rig.simulation) == 12


def test_a_save_to_the_carried_database_during_the_upload_keeps_its_mark(
    rig: SimpleNamespace,
) -> None:
    """이번 세대가 담지 않은 DB 의 표시는 건드리지 않는다. 지우면 그 저장이 영영 안 올라간다."""
    _save(rig, "simulation")
    saved: list[str] = []

    def save_during_put(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith("simulation/") and not saved:
            saved.append(key)
            _save(rig, "equipment", 777)

    rig.store.before = save_during_put

    assert _publish(rig).published
    assert sync_state.treat_as_dirty(rig.simulation) is False
    assert sync_state.treat_as_dirty(rig.equipment) is True

    rig.store.before = None
    assert _publish(rig).published
    assert sync_state.treat_as_dirty(rig.equipment) is False


def test_pending_is_written_before_the_pointer_put(rig: SimpleNamespace) -> None:
    """적기 전에 PUT 하면, 답이 끊긴 포인터를 다음 회차가 남의 것으로 읽는다."""
    _save(rig)
    seen = []

    def look(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            seen.append(_state(rig).pending)

    rig.store.before = look

    assert _publish(rig).published
    assert seen[0] is not None
    assert seen[0].pointer_key == rig.store.pointer_keys()[0]
    assert _state(rig).pending is None


def test_a_pointer_that_landed_without_an_answer_is_finished_next_cycle(
    rig: SimpleNamespace,
) -> None:
    """포인터는 들어갔는데 답이 끊겼다. 자기 포인터를 남의 것으로 읽으면 영원히 못 올린다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))

    with pytest.raises(ObjectStorageError):
        _publish(rig)

    assert _head_seq(rig) == 2
    assert _state(rig).base_seq == 1
    assert _state(rig).pending is not None

    second = _publish(rig)

    assert second.settled is not None and second.settled.seq == 2
    assert second.decision is PushDecision.UP_TO_DATE
    assert _state(rig).base_seq == 2
    assert sync_state.treat_as_dirty(rig.simulation) is False

    _save(rig, value=555)
    assert _publish(rig).published
    assert _head_seq(rig) == 3


def test_a_head_check_knows_its_own_unanswered_pointer(rig: SimpleNamespace) -> None:
    """HEAD 가 답 끊긴 자기 포인터면 남이 앞선 것이 아니다. 판정은 올리기 회차가 마무리한다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))
    with pytest.raises(ObjectStorageError):
        _publish(rig)

    result = engine.watch_head(rig.client, rig.paths)

    assert result.decision not in BLOCKING_PUSH
    assert result.head_seq == 2


def test_a_head_check_on_a_first_generation_without_an_answer_is_not_an_empty_remote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """base 가 아직 없는 자리도 같다. 자기 포인터를 base 로 바꿔 읽으면 「원격이 빔」 이 된다."""
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    store = FakeStore()
    client = fake_client(store)
    store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))
    with pytest.raises(ObjectStorageError):
        engine.init_generation(
            client, paths, exporter=engine.offline_exporter(paths), note="최초 이관"
        )

    assert engine.watch_head(client, paths).decision not in BLOCKING_PUSH


def test_a_head_check_still_sees_someone_else_past_a_pending_pointer(
    rig: SimpleNamespace,
) -> None:
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    with pytest.raises(ObjectStorageError):
        _publish(rig)
    _another_writer_publishes(rig)

    assert engine.watch_head(rig.client, rig.paths).decision is PushDecision.PARENT_MOVED


def test_an_unanswered_pointer_and_a_due_head_check_do_not_delay_the_retry(
    rig: SimpleNamespace,
) -> None:
    """거짓 `SY-03` 을 내고 30초 재시도를 300초로 밀면 유실 창이 그만큼 는다."""
    moment = [1_000.0]
    worker = ObjectSyncWorker(
        StorageEngine(rig.client, rig.paths, rig.exporter), clock=lambda: moment[0]
    )
    worker.tick()
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))
    moment[0] += WATCH_SECONDS
    sync_state.request_upload()

    worker.tick()
    assert worker.status().failures == 1
    assert _state(rig).pending is not None

    worker.tick()
    assert worker.status().blocked is None

    moment[0] += FAILURE_BACKOFF_SECONDS[0]
    worker.tick()

    assert worker.status().blocked is None
    assert worker.status().seq == 2
    assert _state(rig).pending is None


def test_a_lost_confirmation_is_not_a_failed_publish(rig: SimpleNamespace) -> None:
    """포인터 뒤 목록이 실패해도 게시는 끝난 것이다. 다음 회차가 확인만 마저 한다."""
    _save(rig)
    pointers = []

    def fail_after_pointer(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            pointers.append(key)
            rig.store.failures.append(Failure("list-objects-v2", manifest.HEAD_PREFIX))

    rig.store.before = fail_after_pointer

    outcome = _publish(rig)

    assert outcome.published is False
    assert outcome.confirm_deferred is True
    assert _head_seq(rig) == 2

    rig.store.before = None
    rig.store.failures.clear()
    settled = _publish(rig)

    assert settled.settled is not None
    assert _state(rig).base_seq == 2
    assert len(pointers) == 1


def test_a_pointer_that_never_landed_is_sent_again_under_the_same_key(
    rig: SimpleNamespace,
) -> None:
    """스냅샷을 다시 올리지 않고 같은 키로 다시 PUT 한다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))

    with pytest.raises(ObjectStorageError):
        _publish(rig)

    assert _head_seq(rig) == 1
    pending = _state(rig).pending
    assert pending is not None
    snapshots = len(rig.store.keys("simulation/snapshots/"))

    outcome = _publish(rig)

    assert outcome.settled is not None
    assert rig.store.pointer_keys()[0] == pending.pointer_key
    assert len(rig.store.keys("simulation/snapshots/")) == snapshots


def test_a_dry_run_push_leaves_a_pending_pointer_alone(rig: SimpleNamespace) -> None:
    """`--dry-run` 은 앞 회차의 포인터도 내지 않는다. 있다는 사실만 돌려준다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    with pytest.raises(ObjectStorageError):
        _publish(rig)
    before = _state(rig)
    assert before.pending is not None
    rig.store.calls.clear()

    outcome = engine.publish_generation(
        rig.client, rig.paths, exporter=rig.exporter, origin="manual", note="", dry_run=True
    )

    assert outcome.dry_run and outcome.settled is None and outcome.pointer is None
    assert outcome.pending_pointer == before.pending.pointer_key
    assert _head_seq(rig) == 1
    assert rig.store.puts() == []
    assert _state(rig) == before
    assert sync_state.treat_as_dirty(rig.simulation) is True


def test_a_failed_generation_write_after_landing_is_recovered(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """게시는 끝났는데 상태 파일을 못 썼다. 스스로 「세대 모름」 을 만들지 않는다."""
    _save(rig)
    original = sync_state.write_generation
    calls = []

    def full_on_the_second_write(path: Path, state: sync_state.GenerationState) -> None:
        calls.append(state)
        if len(calls) == 2:
            raise OSError(28, "No space left on device")
        original(path, state)

    monkeypatch.setattr(sync_state, "write_generation", full_on_the_second_write)

    with pytest.raises(OSError, match="No space left"):
        _publish(rig)

    monkeypatch.setattr(sync_state, "write_generation", original)
    assert _head_seq(rig) == 2

    outcome = _publish(rig)

    assert outcome.decision is PushDecision.UP_TO_DATE
    assert _state(rig).base_seq == 2
    assert sync_state.treat_as_dirty(rig.simulation) is False


def test_a_failed_mark_clear_only_uploads_once_more(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """base 를 옮긴 뒤에 표시를 지운다. 사이에서 끊기면 같은 내용을 한 번 더 올릴 뿐이다."""
    _save(rig)
    original = sync_state.clear_dirty

    def full(*_args: object, **_kwargs: object) -> bool:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(sync_state, "clear_dirty", full)

    with pytest.raises(OSError, match="No space left"):
        _publish(rig)

    monkeypatch.setattr(sync_state, "clear_dirty", original)
    assert _state(rig).base_seq == 2

    assert _publish(rig).published
    assert _head_seq(rig) == 3


@pytest.mark.parametrize(
    "failure",
    [
        Failure("put-object", "simulation/snapshots/"),
        Failure("put-object", "equipment/snapshots/"),
        Failure("put-object", manifest.HEAD_PREFIX),
    ],
    ids=["simulation-snapshot", "equipment-snapshot", "pointer"],
)
def test_a_crash_at_any_upload_step_leaves_the_previous_generation_whole(
    rig: SimpleNamespace, failure: Failure
) -> None:
    """포인터가 없으면 HEAD 는 앞 세대 그대로다. 새 pod 는 앞 세대를 온전히 받는다."""
    _save(rig, "simulation")
    _save(rig, "equipment")
    rig.store.failures.append(failure)

    with pytest.raises(ObjectStorageError):
        _publish(rig)

    assert _head_seq(rig) == 1
    rig.store.failures.clear()
    _wipe_disk(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.ok
    assert outcome.action == engine.ACTION_DOWNLOADED
    assert row_count(rig.simulation) == 10
    assert row_count(rig.equipment) == 10


def test_a_crash_while_exporting_touches_nothing_remote(rig: SimpleNamespace) -> None:
    _save(rig)
    before = dict(rig.store.objects)

    def broken(_dataset: DatasetName, _destination: Path) -> ExportedSnapshot:
        raise OSError(5, "복사 실패")

    with pytest.raises(OSError, match="복사 실패"):
        engine.publish_generation(
            rig.client, rig.paths, exporter=broken, origin="app", note="앱 저장"
        )

    assert rig.store.objects == before
    assert sync_state.treat_as_dirty(rig.simulation) is True


def test_a_generation_state_that_cannot_be_written_stops_before_the_pointer(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """적지 못하면 PUT 하지 않는다. 고아 스냅샷만 남고 다음 회차가 다시 한다."""
    _save(rig)

    def full(_path: Path, _state: sync_state.GenerationState) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(sync_state, "write_generation", full)

    with pytest.raises(OSError, match="No space left"):
        _publish(rig)

    assert _head_seq(rig) == 1


def test_work_files_are_removed_after_a_cycle(rig: SimpleNamespace) -> None:
    _save(rig)
    _publish(rig)

    leftovers = [
        path.name for path in snapshot_export.scratch_dir().iterdir() if path.suffix == ".duckdb"
    ]

    assert leftovers == []


def test_a_head_that_moves_during_the_upload_stops_the_pointer(rig: SimpleNamespace) -> None:
    """올린 스냅샷은 지우지 않는다. 그 세대가 곧 복구 수단이다."""
    _save(rig)
    moved: list[str] = []

    def move_after_snapshot(operation: str, key: str) -> None:
        if operation == "list-objects-v2" and rig.store.puts("simulation/snapshots/000000000002"):
            if not moved:
                moved.append(_another_writer_publishes(rig))

    rig.store.before = move_after_snapshot

    outcome = _publish(rig)

    assert outcome.stop is PublishStop.REMOTE_MOVED
    state = _state(rig)
    assert state.unpublished is not None and state.unpublished.reason == engine.UNPUBLISHED_MOVED
    assert len(rig.store.keys("simulation/snapshots/")) == 2
    assert sync_state.treat_as_dirty(rig.simulation) is True

    rig.store.before = None
    assert _publish(rig).decision is PushDecision.BLOCKED_UNPUBLISHED


def test_a_fork_found_after_the_pointer_is_parked(rig: SimpleNamespace) -> None:
    _save(rig)

    def fork_on_pointer(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            _another_writer_publishes(rig)

    rig.store.before = fork_on_pointer

    outcome = _publish(rig)

    assert outcome.stop is PublishStop.FORKED
    state = _state(rig)
    assert state.unpublished is not None and state.unpublished.reason == engine.UNPUBLISHED_FORKED
    assert state.pending is None


def test_a_moved_remote_blocks_and_an_unknown_base_blocks(rig: SimpleNamespace) -> None:
    _save(rig)
    _another_writer_publishes(rig)

    assert _publish(rig).decision is PushDecision.PARENT_MOVED

    sync_state.write_generation(rig.paths.generation, sync_state.GenerationState())

    assert _publish(rig).decision is PushDecision.UNKNOWN_BASE


def test_an_empty_remote_is_not_filled_by_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    store = FakeStore()

    outcome = engine.publish_generation(
        fake_client(store),
        paths,
        exporter=engine.offline_exporter(paths),
        origin="app",
        note="앱 저장",
    )

    assert outcome.decision is PushDecision.REMOTE_EMPTY
    assert store.objects == {}


def test_a_missing_database_stops_the_publish(rig: SimpleNamespace) -> None:
    _save(rig)
    rig.simulation.unlink()

    assert _publish(rig).stop is PublishStop.LOCAL_MISSING


def test_an_interrupted_init_is_finished_by_running_it_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """이관 포인터의 답이 끊겨도 다시 돌리면 끝난다. 그 PC 도 그때 넘긴 쪽이 된다."""
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    store = FakeStore()
    client = fake_client(store)
    store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))
    exporter = engine.offline_exporter(paths)

    with pytest.raises(ObjectStorageError):
        engine.init_generation(client, paths, exporter=exporter, note="최초 이관")

    outcome = engine.init_generation(client, paths, exporter=exporter, note="최초 이관")

    assert outcome.settled is not None
    assert sync_state.read_generation(paths.generation).handed_over_utc is not None
    assert len(store.pointer_keys()) == 1


def test_a_dry_run_init_neither_finishes_nor_hands_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """끊긴 첫 세대가 남아 있어도 `--dry-run init` 은 게시하지 않고 넘긴 표시도 찍지 않는다."""
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    store = FakeStore()
    client = fake_client(store)
    store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    exporter = engine.offline_exporter(paths)
    with pytest.raises(ObjectStorageError):
        engine.init_generation(client, paths, exporter=exporter, note="최초 이관")
    before = sync_state.read_generation(paths.generation)
    assert before.pending is not None
    store.calls.clear()

    outcome = engine.init_generation(client, paths, exporter=exporter, note="", dry_run=True)

    assert outcome.dry_run and outcome.pending_pointer == before.pending.pointer_key
    assert store.pointer_keys() == []
    assert store.puts() == []
    assert sync_state.read_generation(paths.generation) == before


# --------------------------------------------------------------------------- 받기
def test_a_new_pod_receives_both_databases_and_raises_a_fence(rig: SimpleNamespace) -> None:
    _save(rig)
    assert _publish(rig).published
    _wipe_disk(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.ok
    assert outcome.action == engine.ACTION_DOWNLOADED
    assert row_count(rig.simulation) == 11
    head = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    assert head.origin == "boot"
    assert head.seq == 3
    assert outcome.seq == 3
    assert _state(rig).base_pointer_key == head.pointer_key
    assert sync_state.treat_as_dirty(rig.simulation) is False
    assert sync_state.treat_as_dirty(rig.equipment) is False


def test_the_fence_stops_a_late_upload_from_the_old_pod(rig: SimpleNamespace) -> None:
    """끝나는 옛 pod 의 게시는 「HEAD 그대로인가」 에서 멈춘다. 벽이 없으면 새 pod 가 옛 세대다."""
    _save(rig)
    old_state = _state(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok

    sync_state.write_generation(rig.paths.generation, old_state)

    outcome = _publish(rig)

    assert outcome.decision is PushDecision.PARENT_MOVED
    assert len(rig.store.keys("simulation/snapshots/")) == 1


def test_a_fence_without_an_answer_is_dropped_when_the_head_moves(rig: SimpleNamespace) -> None:
    """펜스는 잃을 것이 없다. 미게시로 옮기면 변경 없는 새 pod 가 `diverged` 로 영영 머문다."""
    _wipe_disk(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_TIMEOUT
    assert _state(rig).pending is not None
    rig.store.failures.clear()
    _another_writer_publishes(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.ok
    assert outcome.action == engine.ACTION_DOWNLOADED
    assert _state(rig).unpublished is None
    assert _state(rig).pending is None


def test_a_fence_without_an_answer_is_dropped_in_a_fork_too(rig: SimpleNamespace) -> None:
    _wipe_disk(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    assert not engine.boot_pull(rig.client, rig.paths).ok
    rig.store.failures.clear()
    _another_writer_publishes(rig)
    head = rig.store.pointer_keys()[0]
    rig.store.objects[head.replace("abcdef01", "abcdef02")] = rig.store.objects[head]

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_FORKED
    assert _state(rig).unpublished is None


def test_a_real_generation_without_an_answer_is_still_parked(rig: SimpleNamespace) -> None:
    """저장을 든 세대는 그대로 미게시다 — 버리면 사람이 고를 자리가 사라진다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    with pytest.raises(ObjectStorageError):
        _publish(rig)
    rig.store.failures.clear()
    _another_writer_publishes(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DIVERGED
    assert _state(rig).unpublished is not None


def test_a_clean_local_on_the_same_generation_is_kept(rig: SimpleNamespace) -> None:
    calls_before = len(rig.store.keys())

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.action == engine.ACTION_KEPT
    assert len(rig.store.keys()) == calls_before + 1
    assert ("get-object", rig.store.keys("simulation/snapshots/")[0]) not in rig.store.operations()


def test_a_dirty_local_on_the_same_generation_is_kept_for_the_worker(rig: SimpleNamespace) -> None:
    """같은 디스크로 다시 뜬 pod — 일꾼이 올린다. 덮으면 그 저장이 사라진다."""
    _save(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.action == engine.ACTION_KEPT
    assert row_count(rig.simulation) == 11
    assert sync_state.treat_as_dirty(rig.simulation) is True


def test_the_last_save_is_the_newest_member_snapshot_not_the_fence(rig: SimpleNamespace) -> None:
    """서버 재시작 알림의 「마지막으로 정본에 올라간 저장」 — 펜스 · 되돌리기는 같은 멤버를 다시
    가리켜 세대 시각이 저장 시각이 아니다. 멤버 스냅샷 키의 만든 시각 가운데 늦은 것이다."""
    _another_writer_publishes(rig)
    head = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    expected = engine.last_member_save_utc(head)

    first = engine.boot_pull(rig.client, rig.paths)
    again = engine.boot_pull(rig.client, rig.paths)

    assert expected is not None and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", expected)
    assert first.last_save_utc == again.last_save_utc == expected
    assert first.previous_upload_utc == "2026-11-07T00:00:00Z" != expected


def test_a_clean_local_behind_the_remote_is_replaced_and_kept_as_a_backup(
    rig: SimpleNamespace,
) -> None:
    _another_writer_publishes(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.action == engine.ACTION_DOWNLOADED
    assert list(snapshot_export.backup_dir().glob("capa_simulation.duckdb.*"))


def test_a_dirty_local_behind_the_remote_stays(rig: SimpleNamespace) -> None:
    """변경이 있는데 어긋났다. 덮지 않고 머문다 — CI/CD 로 디스크를 비우면 풀린다."""
    _save(rig)
    _another_writer_publishes(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DIVERGED
    assert row_count(rig.simulation) == 11
    # 다시 누르면 사라질 변경이 든 DB 이름(진단).
    assert outcome.datasets == ("simulation",)


def test_a_local_without_a_generation_is_replaced(rig: SimpleNamespace) -> None:
    """컨테이너에서 세대 없는 DB 는 빈 시드뿐이다. 옛 파일은 superseded 로 물러난다."""
    expected = row_count(rig.simulation)
    add_row(rig.simulation)
    rig.paths.generation.unlink()
    for path in rig.paths.databases.values():
        sync_state.sidecar_path(path).unlink()

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.action == engine.ACTION_DOWNLOADED
    assert row_count(rig.simulation) == expected


def test_an_empty_remote_stays(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """이관 전. 빈 DB 로 떠서 정본을 덮는 길을 막는다."""
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)

    outcome = engine.boot_pull(fake_client(FakeStore()), paths)

    assert outcome.kind == manifest.FAILURE_REMOTE_EMPTY


def test_a_forked_remote_stays(rig: SimpleNamespace) -> None:
    _another_writer_publishes(rig)
    head = rig.store.pointer_keys()[0]
    rig.store.objects[head.replace("abcdef01", "abcdef02")] = rig.store.objects[head]

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_FORKED


def test_an_unreadable_generation_file_stays(rig: SimpleNamespace) -> None:
    rig.paths.generation.write_text("{ 깨진", encoding="utf-8")

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DIVERGED


def test_one_broken_member_installs_nothing(rig: SimpleNamespace) -> None:
    """한쪽이라도 실패하면 아무것도 안 건드린다 — 두 DB 는 한 쌍이다."""
    _wipe_disk(rig)
    seed_database(rig.simulation, "simulation", rows=3)
    seed_database(rig.equipment, "equipment", rows=3)
    key = rig.store.keys("equipment/snapshots/")[0]
    rig.store.objects[key] = b"broken"

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_CORRUPT
    assert row_count(rig.simulation) == 3
    assert row_count(rig.equipment) == 3


def test_a_generation_carrying_a_persistent_view_is_not_installed(rig: SimpleNamespace) -> None:
    """포인터의 크기 · 해시와 맞는 스냅샷이라도 영속 뷰가 들었으면 새 pod 는 설치하지 않는다."""
    with connect(rig.simulation) as connection:
        connection.execute("CREATE VIEW demo_view AS SELECT 1 AS one")
    sync_state.mark_dirty(rig.simulation)
    assert _publish(rig).published
    _wipe_disk(rig)
    seed_database(rig.simulation, "simulation", rows=3)
    seed_database(rig.equipment, "equipment", rows=3)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_CORRUPT
    assert row_count(rig.simulation) == 3
    assert row_count(rig.equipment) == 3
    with connect(rig.simulation) as connection:
        assert snapshot_export.user_catalog_counts(connection) == (0, 0)
    scratch = rig.folder / "temp" / snapshot_export.SCRATCH_DIRNAME
    assert (scratch / "simulation-download.duckdb.rejected").exists()
    assert not rig.paths.generation.exists()


def test_a_generation_carrying_a_builtin_named_macro_is_rejected_as_corrupt(
    rig: SimpleNamespace,
) -> None:
    """내장과 같은 이름의 매크로가 든 세대도 포인터에는 진짜 판이 적히고, 새 pod 는 그 세대를
    「DB 판이 코드보다 새로움」 이 아니라 깨진 것으로 거절한다."""
    with connect(rig.simulation) as connection:
        connection.execute("CREATE MACRO max(a) AS 99999")
    sync_state.mark_dirty(rig.simulation)
    assert _publish(rig).published
    pointer = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    assert pointer.seq == 2
    assert pointer.members["simulation"].migration_version == 1
    _wipe_disk(rig)
    seed_database(rig.simulation, "simulation", rows=3)
    seed_database(rig.equipment, "equipment", rows=3)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_CORRUPT
    assert row_count(rig.simulation) == 3
    assert row_count(rig.equipment) == 3
    scratch = rig.folder / "temp" / snapshot_export.SCRATCH_DIRNAME
    assert (scratch / "simulation-download.duckdb.rejected").exists()
    assert not rig.paths.generation.exists()


def test_a_failed_second_install_restores_the_first(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    _another_writer_publishes(rig)
    add_row(rig.simulation)
    original = snapshot_export.install_snapshot

    def second_fails(source: Path, database: Path) -> snapshot_export.InstallResult:
        if "equipment" in database.name:
            raise OSError(5, "둘째 설치 실패")
        return original(source, database)

    monkeypatch.setattr(snapshot_export, "install_snapshot", second_fails)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_OTHER
    assert row_count(rig.simulation) == 11


def test_a_snapshot_newer_than_the_code_stays(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """옛 코드가 새 스키마를 고쳐 정본을 더럽히는 길을 막는다. 받기 전에 포인터로 가른다."""
    monkeypatch.setattr(snapshot_export, "code_migration_version", lambda _dataset: 0)
    _wipe_disk(rig)
    rig.store.calls.clear()

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_SCHEMA_NEWER
    assert not any(op == "get-object" and "snapshots" in key for op, key in rig.store.operations())
    # 시작 임시 화면의 접힌 진단 — 어느 DB 의 판이 몇이고 코드 판은 몇인가(이름 · 수).
    assert outcome.datasets == ("simulation",)
    assert outcome.code_version == 0 and (outcome.file_version or 0) > 0


def test_a_snapshot_gone_from_the_store_is_a_broken_generation(rig: SimpleNamespace) -> None:
    """손으로 지웠거나 정리 사고다. 「그 밖의 실패」 면 임시 화면에서 되돌리기로 닿지 못한다."""
    for key in rig.store.keys("equipment/snapshots/"):
        del rig.store.objects[key]
    _wipe_disk(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_CORRUPT
    # 되돌릴 세대를 고를 단서 — 멈춘 HEAD 세대.
    assert outcome.seq is not None and outcome.seq >= 1


def test_too_little_disk_stays_before_downloading(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(_folder: Path, _needed: int) -> None:
        raise snapshot_export.DiskSpaceShort(100, 1)

    monkeypatch.setattr(snapshot_export, "require_free_space", full)
    _wipe_disk(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DISK_FULL
    assert (outcome.needed_bytes, outcome.free_bytes) == (100, 1)


def _member_gets(rig: SimpleNamespace) -> int:
    return sum(
        1
        for operation, key in rig.store.operations()
        if operation == "get-object" and "/snapshots/" in key
    )


def _boot_noting(rig: SimpleNamespace) -> tuple[engine.BootOutcome, list[int]]:
    """`on_download` 를 부를 때마다 그때까지 받은 멤버 수를 적는다 — 받기 직전인지 본다."""
    noted: list[int] = []
    outcome = engine.boot_pull(
        rig.client, rig.paths, on_download=lambda: noted.append(_member_gets(rig))
    )
    return outcome, noted


def test_a_real_download_tells_the_start_screen_just_before_the_members(
    rig: SimpleNamespace,
) -> None:
    """확인이 실제 내려받기로 넘어가는 순간 한 번 알린다 — 시작 임시 화면이 그때부터 「n번째 받는
    중」 을 보인다(처음 올리기 · 되돌리기 뒤 다음 확인). 멤버를 받기 전이다."""
    _wipe_disk(rig)
    before = _member_gets(rig)

    outcome, noted = _boot_noting(rig)

    assert outcome.action == engine.ACTION_DOWNLOADED
    assert noted == [before]
    assert _member_gets(rig) > before


def test_a_check_that_stays_or_keeps_never_tells_a_download(rig: SimpleNamespace) -> None:
    """원격이 갈라짐 · 어긋남 · 그대로 둠 · 디스크 부족은 받기가 아니다 — 알리지 않는다(이관 전
    빈 원격은 아래 시험)."""
    kept, kept_noted = _boot_noting(rig)
    assert kept.action == engine.ACTION_KEPT and kept_noted == []

    _save(rig)
    _another_writer_publishes(rig)
    diverged, diverged_noted = _boot_noting(rig)
    assert diverged.kind == manifest.FAILURE_DIVERGED and diverged_noted == []

    head = rig.store.pointer_keys()[0]
    rig.store.objects[head.replace("abcdef01", "abcdef02")] = rig.store.objects[head]
    forked, forked_noted = _boot_noting(rig)
    assert forked.kind == manifest.FAILURE_FORKED and forked_noted == []


def test_a_broken_member_shows_up_while_downloading_so_it_is_a_pull(rig: SimpleNamespace) -> None:
    """깨진 멤버(없음 · 크기 · 해시)는 받는 도중에 드러난다 — 되돌리기 전의 300초 확인도 멤버를
    받기 시작하면 실제 받기라 임시 화면은 그동안 「n번째 받는 중」 이다(받기를 마치고 깨짐으로
    머문다). 깨진 포인터 · 갈라짐은 받기 전에 머문다(아래 · 위 시험)."""
    _wipe_disk(rig)
    key = rig.store.keys("equipment/snapshots/")[0]
    rig.store.objects[key] = b"broken"
    before = _member_gets(rig)

    outcome, noted = _boot_noting(rig)

    assert outcome.kind == manifest.FAILURE_CORRUPT
    assert noted == [before]


def test_a_broken_pointer_never_tells_a_download(rig: SimpleNamespace) -> None:
    _wipe_disk(rig)
    head = rig.store.pointer_keys()[0]
    rig.store.objects[head] = b"{"

    outcome, noted = _boot_noting(rig)

    assert outcome.kind == manifest.FAILURE_CORRUPT and noted == []


def test_too_little_disk_never_tells_a_download(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(_folder: Path, _needed: int) -> None:
        raise snapshot_export.DiskSpaceShort(100, 1)

    monkeypatch.setattr(snapshot_export, "require_free_space", full)
    _wipe_disk(rig)

    outcome, noted = _boot_noting(rig)

    assert outcome.kind == manifest.FAILURE_DISK_FULL and noted == []


def test_an_empty_remote_never_tells_a_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """이관 전의 1분 확인은 받기가 아니다."""
    monkeypatch.setattr(app_settings, "DATA_DIR", tmp_path)
    paths = seed_pair(tmp_path)
    noted: list[str] = []

    outcome = engine.boot_pull(
        fake_client(FakeStore()), paths, on_download=lambda: noted.append("받기")
    )

    assert outcome.kind == manifest.FAILURE_REMOTE_EMPTY and noted == []


def test_an_unreachable_store_is_a_word_not_a_trace(rig: SimpleNamespace) -> None:
    rig.store.failures.append(Failure("list-objects-v2", stderr=CONNECT_TEXT))

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_UNREACHABLE


def test_a_head_that_moves_during_the_download_starts_over(rig: SimpleNamespace) -> None:
    """받는 시간이 틈이다. 재확인이 없으면 옛 세대로 뜨고 HEAD 와 어긋난 채 돈다."""
    _wipe_disk(rig)
    moved: list[str] = []

    def move_after_download(operation: str, key: str) -> None:
        if operation == "get-object" and "equipment/snapshots/" in key and not moved:
            moved.append(_another_writer_publishes(rig))

    rig.store.before = move_after_download

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.ok
    assert outcome.seq == 3
    assert engine.read_pointer(rig.client, moved[0]).seq == 2


def test_a_fence_that_forks_stays(rig: SimpleNamespace) -> None:
    def fork_on_fence(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            _another_writer_publishes(rig)

    rig.store.before = fork_on_fence

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_FORKED


def test_leftover_work_files_do_not_fail_the_disk_check(rig: SimpleNamespace) -> None:
    """앞 시도가 끊기며 남긴 파일이 디스크를 차지하면 받기가 거짓으로 실패한다."""
    leftover = snapshot_export.prepare_scratch() / "simulation-download-old.duckdb"
    leftover.write_bytes(b"x")
    _wipe_disk(rig)

    assert engine.boot_pull(rig.client, rig.paths).ok
    assert not leftover.exists()


def test_a_pending_pointer_on_a_kept_disk_is_finished_at_boot(rig: SimpleNamespace) -> None:
    """같은 디스크로 다시 뜬 pod — 앞 프로세스가 끝내지 못한 게시를 마저 한다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=True))
    with pytest.raises(ObjectStorageError):
        _publish(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.action == engine.ACTION_KEPT
    assert sync_state.treat_as_dirty(rig.simulation) is False


def test_the_watch_sees_a_head_that_moved_while_idle(rig: SimpleNamespace) -> None:
    """변경이 없으면 일꾼은 안 올린다. 보지 않으면 옛 데이터로 도는 줄 아무도 모른다."""
    assert engine.watch_head(rig.client, rig.paths).decision is PushDecision.UP_TO_DATE

    _another_writer_publishes(rig)

    assert engine.watch_head(rig.client, rig.paths).decision is PushDecision.PARENT_MOVED


# --------------------------------------------------------------------------- 사내 PC
def test_rollback_points_at_the_old_members_and_a_new_pod_receives_them(
    rig: SimpleNamespace,
) -> None:
    """망가진 세대가 게시돼도 앞 세대로 돌아갈 길이 있다. 지우지 않고 앞으로 간다."""
    _save(rig)
    assert _publish(rig).published

    pointer = engine.rollback(rig.client, to_seq=1, note="되돌림")

    assert pointer.seq == 3
    assert pointer.origin == "rollback"
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok
    assert row_count(rig.simulation) == 10


def test_rollback_resolves_a_fork(rig: SimpleNamespace) -> None:
    """갈라져도 맨 위 seq + 1 이라 풀린다."""
    _another_writer_publishes(rig)
    head = rig.store.pointer_keys()[0]
    rig.store.objects[head.replace("abcdef01", "abcdef02")] = rig.store.objects[head]

    with pytest.raises(ValueError, match="둘 이상"):
        engine.rollback(rig.client, to_seq=2, note="되돌림")

    pointer = engine.rollback(rig.client, to_seq=2, token="abcdef01", note="되돌림")

    assert pointer.seq == 3
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok


def test_rollback_refuses_a_generation_whose_snapshot_is_gone(rig: SimpleNamespace) -> None:
    del rig.store.objects[rig.store.keys("equipment/snapshots/")[0]]

    with pytest.raises(ValueError, match="저장소에 없습니다"):
        engine.rollback(rig.client, to_seq=1, note="되돌림")


def test_rollback_refuses_a_generation_newer_than_the_code_unless_allowed(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """옛 코드로 되돌린 날 새 판 세대를 고르면 그 서버가 「점검 중」 에 묶인다 — 받기가 머무는
    대조(`FAILURE_SCHEMA_NEWER`)를 되돌릴 때 먼저 한다. 덮개는 운영 코드가 그 판 이상일 때 몫."""
    _save(rig)
    assert _publish(rig).published
    heads = rig.store.pointer_keys()
    monkeypatch.setattr(snapshot_export, "code_migration_version", lambda _dataset: 0)

    refusal = "seq 1 의 DB 판이 이 코드보다"
    with pytest.raises(engine.RollbackNewerThanCode, match=refusal) as refused:
        engine.rollback(rig.client, to_seq=1, note="되돌림")

    assert rig.store.pointer_keys() == heads
    assert [item.dataset for item in refused.value.newer] == ["simulation", "equipment"]
    assert all(item.code_version == 0 for item in refused.value.newer)
    assert "--allow-newer" in str(refused.value)
    pointer = engine.rollback(rig.client, to_seq=1, note="되돌림", allow_newer=True)
    assert pointer.seq == 3
    assert engine.members_newer_than_code(pointer.members) == refused.value.newer


def test_rollback_takes_a_generation_older_than_the_code(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """새 코드가 마이그레이션 전 세대로 되돌리는 것(받은 뒤 마이그레이션이 다시 건다)은 막지 않는다
    — 거절은 코드보다 새 판에만이다. 같은 판(되돌림 판 + 지킨 세대)은 위 시험들이 본다."""
    monkeypatch.setattr(snapshot_export, "code_migration_version", lambda _dataset: 10_000)

    pointer = engine.rollback(rig.client, to_seq=1, note="되돌림")

    assert pointer.seq == 2
    assert engine.members_newer_than_code(pointer.members) == ()


def test_a_rollback_keeps_the_writer_mark(rig: SimpleNamespace) -> None:
    """되돌린 HEAD 도 운영 앱의 정본이다. `manual` 이면 표지 없는 PC 가 그 위로 올린다."""
    _save(rig)
    assert _publish(rig).published

    pointer = engine.rollback(rig.client, to_seq=1, note="되돌림")

    assert pointer.origin == "rollback"
    assert manifest.writer_taken_over(pointer) is True


def _newer_equipment_generation(rig: SimpleNamespace) -> manifest.Pointer:
    """남이 설비 DB 를 올려 HEAD 를 옮긴다 — 내 미게시 세대의 이어 적은 멤버보다 앞선다."""
    head = engine.read_pointer(rig.client, rig.store.pointer_keys()[0])
    body = b"newer equipment"
    member = Member(
        seq=head.seq + 1,
        snapshot_key=manifest.snapshot_key(
            "equipment", head.seq + 1, created_at_utc="2026-11-07T00:00:00Z", sha256="ab" * 32
        ),
        sha256="ab" * 32,
        md5_base64="",
        size_bytes=len(body),
        source_db_bytes=len(body),
        migration_version=1,
    )
    rig.store.objects[member.snapshot_key] = body
    pointer = manifest.next_pointer(
        head,
        members={**head.members, "equipment": member},
        origin="app",
        token="abcdef02",
        app_version="demo",
        author="demo@other",
        created_at_utc="2026-11-07T00:00:00Z",
        note="",
    )
    rig.store.objects[pointer.pointer_key] = manifest.pointer_to_json(pointer).encode("utf-8")
    return pointer


def _park_with_a_newer_equipment(rig: SimpleNamespace) -> manifest.Pointer:
    """시뮬레이션 DB 만 바꾼 내 세대가 미게시로 남고, 그 사이 설비 DB 가 앞서 있다."""
    _save(rig)
    moved: list[manifest.Pointer] = []

    def move_after_snapshot(operation: str, key: str) -> None:
        if operation == "list-objects-v2" and rig.store.puts("simulation/snapshots/000000000002"):
            if not moved:
                moved.append(_newer_equipment_generation(rig))

    rig.store.before = move_after_snapshot
    assert _publish(rig).stop is PublishStop.REMOTE_MOVED
    rig.store.before = None
    return moved[0]


def test_promoting_does_not_undo_the_other_databases_newer_save(rig: SimpleNamespace) -> None:
    """이어 적은 멤버는 그때의 앞 세대 값이다. 그대로 적으면 앞선 설비 저장이 HEAD 에서 빠진다."""
    moved = _park_with_a_newer_equipment(rig)

    promoted = engine.resolve_keep_mine(rig.client, rig.paths)

    assert promoted.members["equipment"] == moved.members["equipment"]
    assert promoted.members["simulation"].seq == 2
    assert promoted.members["simulation"] != moved.members["simulation"]


def test_promoting_does_not_let_a_reexported_carried_member_undo_a_newer_save(
    rig: SimpleNamespace,
) -> None:
    """다시 떠서 올린 멤버는 바뀐 것이 아니다 — 세대 번호가 같아도 승격은 앞선 HEAD 멤버를 쓴다."""
    for key in rig.store.keys("equipment/snapshots/"):
        del rig.store.objects[key]

    moved = _park_with_a_newer_equipment(rig)

    parked = _state(rig).unpublished
    assert parked is not None and set(parked.observed) == {"simulation"}
    mine = manifest.pointer_from_json(parked.pointer_json, pointer_key="unpublished")
    assert mine.members["equipment"].seq == mine.seq
    promoted = engine.resolve_keep_mine(rig.client, rig.paths)
    assert promoted.members["equipment"] == moved.members["equipment"]
    assert promoted.members["simulation"] == mine.members["simulation"]


def test_a_promotion_that_took_the_remote_member_leaves_the_pc_behind_on_purpose(
    rig: SimpleNamespace,
) -> None:
    """이 PC 의 설비 DB 는 그 멤버가 아니다. base 가 HEAD 면 `pull` 이 받지 않는다."""
    _park_with_a_newer_equipment(rig)

    promoted = engine.resolve_keep_mine(rig.client, rig.paths)

    state = _state(rig)
    assert state.base_pointer_key != promoted.pointer_key
    assert engine.plan_pull(rig.client, rig.paths, force=False).decision is PullDecision.DOWNLOAD


def test_a_promotion_of_a_snapshot_that_is_gone_publishes_nothing(rig: SimpleNamespace) -> None:
    """확인 없이 게시하면 HEAD 가 없는 객체를 가리켜 새 pod 가 뜨지 못한다."""
    _park_with_a_newer_equipment(rig)
    for key in rig.store.keys("simulation/snapshots/000000000002"):
        del rig.store.objects[key]
    before = rig.store.pointer_keys()

    with pytest.raises(ValueError, match="스냅샷이 저장소에 없습니다"):
        engine.resolve_keep_mine(rig.client, rig.paths)

    assert rig.store.pointer_keys() == before
    assert _state(rig).unpublished is not None


def test_a_promotion_with_nothing_newer_keeps_every_member(rig: SimpleNamespace) -> None:
    """앞선 멤버가 없으면 내 세대 그대로다. 그때는 이 PC 의 파일이 HEAD 와 같다."""
    _save(rig)
    moved: list[str] = []

    def move_after_snapshot(operation: str, key: str) -> None:
        if operation == "list-objects-v2" and rig.store.puts("simulation/snapshots/000000000002"):
            if not moved:
                moved.append(_another_writer_publishes(rig))

    rig.store.before = move_after_snapshot
    assert _publish(rig).stop is PublishStop.REMOTE_MOVED
    rig.store.before = None

    promoted = engine.resolve_keep_mine(rig.client, rig.paths)

    assert _state(rig).base_pointer_key == promoted.pointer_key


def test_dropping_my_generation_leaves_the_pull_open(rig: SimpleNamespace) -> None:
    """내 세대를 버리면 표시도 함께 내린다 — 남기면 `pull` 이 변경이 있다며 막는다. 차례가 거꾸로면
    표시를 내리다 죽을 때 다시 돌릴 미게시 표지가 사라진다."""
    _park_with_a_newer_equipment(rig)
    assert sync_state.treat_as_dirty(rig.simulation) is True

    engine.resolve_keep_remote(rig.paths)

    state = _state(rig)
    assert state.unpublished is None and state.pending is None
    assert not any(sync_state.treat_as_dirty(path) for path in rig.paths.databases.values())
    assert engine.plan_pull(rig.client, rig.paths, force=False).proceeds


def test_a_failed_mark_clear_keeps_the_generation_to_drop(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """표시를 내리다 실패하면 미게시 표지를 그대로 두어 `resolve` 를 다시 돌릴 수 있다."""
    _park_with_a_newer_equipment(rig)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(sync_state, "adopt_clean", fail)

    with pytest.raises(OSError):
        engine.resolve_keep_remote(rig.paths)

    assert _state(rig).unpublished is not None


def test_rollback_refuses_an_unknown_generation(rig: SimpleNamespace) -> None:
    with pytest.raises(ValueError, match="찾지 못했습니다"):
        engine.rollback(rig.client, to_seq=99, note="되돌림")


def test_prune_deletes_snapshots_before_pointers_and_can_yield(rig: SimpleNamespace) -> None:
    for value in range(8):
        _save(rig, value=value)
        assert _publish(rig).published
    for key in rig.store.keys():
        if "__s000000000001__" in key or "/000000000001__" in key:
            rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[rig.store.keys("equipment/snapshots/")[0]] = rig.store.now
    rig.store.calls.clear()

    stopped = engine.prune(rig.client, keep_days=1, should_stop=lambda: True)
    assert stopped.interrupted and stopped.deleted == 0

    outcome = engine.prune(rig.client, keep_days=1)

    deleted = [key for op, key in rig.store.operations() if op == "delete-object"]
    assert deleted[0].startswith("simulation/snapshots/000000000001__")
    assert deleted[-1].startswith(manifest.HEAD_PREFIX)
    assert outcome.deleted == len(deleted)
    assert rig.store.keys("equipment/snapshots/")


def _ten_aged_generations(rig: SimpleNamespace) -> None:
    """세대 열 개 — 정리가 앞 세대를 지울 만큼 앞선 것들을 낡게 둔다."""
    for value in range(9):
        _save(rig, value=value)
        assert _publish(rig).published
    head = rig.store.pointer_keys()[0]
    for key in rig.store.keys():
        rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[head] = rig.store.now
    rig.store.calls.clear()


def test_a_rollback_during_the_prune_stops_the_deletions(rig: SimpleNamespace) -> None:
    """정리가 판정한 뒤 들어온 rollback 이 보존 밖 세대를 HEAD 로 되살린다. 옛 판정대로 끝까지
    지우면 그 HEAD 의 멤버가 사라지고 새 pod 가 `corrupt` 로 머문다."""
    _ten_aged_generations(rig)
    rolled: list[manifest.Pointer] = []

    def roll_back_on_first_delete(operation: str, key: str) -> None:
        if operation == "delete-object" and not rolled:
            rolled.append(engine.rollback(rig.client, to_seq=5, note="되돌림"))

    rig.store.before = roll_back_on_first_delete

    outcome = engine.prune(rig.client, keep_days=1)

    rig.store.before = None
    assert outcome.interrupted
    assert outcome.deleted == 1
    assert rolled[0].pointer_key == rig.store.pointer_keys()[0]
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok

    # 다음 정리는 새 HEAD 로 다시 판정해 그 멤버를 지킨다.
    assert not engine.prune(rig.client, keep_days=1).interrupted
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok


def test_a_fork_during_the_prune_stops_the_deletions(rig: SimpleNamespace) -> None:
    """갈라진 원격은 사람이 볼 물증이다 — 판정 뒤에 갈라져도 더 지우지 않는다."""
    _ten_aged_generations(rig)
    forked: list[str] = []

    def fork_on_first_delete(operation: str, key: str) -> None:
        if operation == "delete-object" and not forked:
            head = rig.store.pointer_keys()[0]
            token = head.rsplit("__", 1)[-1].removesuffix(".json")
            forked.append(head.replace(token, "abcdef09"))
            rig.store.objects[forked[0]] = rig.store.objects[head]

    rig.store.before = fork_on_first_delete

    outcome = engine.prune(rig.client, keep_days=1)

    rig.store.before = None
    assert outcome.interrupted
    assert outcome.deleted == 1


def test_a_rollback_says_so_when_a_member_went_away_after_its_pointer(
    rig: SimpleNamespace,
) -> None:
    """포인터를 낸 뒤 멤버가 사라졌으면 성공으로 끝내지 않는다 — 그 HEAD 로는 새 pod 가 못 뜬다."""
    _save(rig)
    assert _publish(rig).published
    member = rig.store.keys("simulation/snapshots/000000000001")[0]

    def lose_the_member(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            rig.store.objects.pop(member, None)

    rig.store.before = lose_the_member

    with pytest.raises(ValueError, match="다른 세대로 다시 rollback"):
        engine.rollback(rig.client, to_seq=1, note="되돌림")

    rig.store.before = None
    assert _head_seq(rig) == 3


def _pin_in_store(rig: SimpleNamespace, seq: int, *, until: date = date(2026, 12, 7)) -> str:
    """지킴 표지를 버킷에 바로 둔다. 판정은 키만 보므로 본문은 비어 있어도 된다."""
    key = manifest.pin_marker_key(seq, until=until, token="0000abcd")
    rig.store.objects[key] = b"{}"
    return key


def _pointers_at(rig: SimpleNamespace, seq: int) -> list[str]:
    return [key for key in rig.store.pointer_keys() if manifest.seq_from_pointer_key(key) == seq]


def test_plan_prune_reads_pin_markers_in_one_listing(rig: SimpleNamespace) -> None:
    """표지는 목록 한 번으로 읽고 GET 하지 않는다 — 판정은 지금처럼 목록만으로 선다."""
    _ten_aged_generations(rig)
    marker = _pin_in_store(rig, 3)
    pinned = _pointers_at(rig, 3)
    unpinned = _pointers_at(rig, 2)

    plan = engine.plan_prune(rig.client, keep_last=1, keep_days=0)

    operations = rig.store.operations()
    assert [key for op, key in operations if key == manifest.KEEP_PREFIX] == [manifest.KEEP_PREFIX]
    assert {op for op, _key in operations} == {"list-objects-v2"}
    assert pinned and not set(pinned) & set(plan.pointers)
    assert set(unpinned) <= set(plan.pointers)
    assert marker not in plan.pointers and marker not in plan.snapshots


def test_a_failed_pin_listing_deletes_nothing(rig: SimpleNamespace) -> None:
    """표지를 못 읽은 채 판정하면 지킨 세대가 지울 거리에 든다. 그때는 정리 전체가 실패한다."""
    _ten_aged_generations(rig)
    _pin_in_store(rig, 3)
    before = set(rig.store.objects)
    rig.store.failures.append(
        Failure("list-objects-v2", manifest.KEEP_PREFIX, stderr=CONNECT_TEXT, times=10)
    )

    with pytest.raises(ObjectStorageError):
        engine.prune(rig.client, keep_last=1, keep_days=0)

    assert set(rig.store.objects) == before
    assert not [key for op, key in rig.store.operations() if op == "delete-object"]


def test_rollback_reaches_a_pinned_generation_after_aggressive_prune(rig: SimpleNamespace) -> None:
    """보존 창을 끝까지 줄인 정리(1세대 · 0일)도 지킨 세대와 그 멤버는 남긴다 — 그래서 그 세대로
    되돌려 새 pod 가 받는다. 지키지 않은 옛 세대는 지운다(대조군)."""
    for value in range(6):
        _save(rig, value=value)
        assert _publish(rig).published
    marker = _pin_in_store(rig, 3)
    head = rig.store.pointer_keys()[0]
    for key in rig.store.keys():
        rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[head] = rig.store.now
    rig.store.calls.clear()

    outcome = engine.prune(rig.client, keep_last=1, keep_days=0)

    assert not outcome.interrupted and outcome.deleted > 0
    remaining = {manifest.seq_from_pointer_key(key) for key in rig.store.pointer_keys()}
    assert remaining == {3, 7}
    assert not rig.store.keys("simulation/snapshots/000000000002")
    assert rig.store.keys("simulation/snapshots/000000000003")
    assert marker in rig.store.objects
    deleted = [key for op, key in rig.store.operations() if op == "delete-object"]
    assert not any(key.startswith(manifest.KEEP_PREFIX) for key in deleted)

    pointer = engine.rollback(rig.client, to_seq=3, note="되돌림")

    assert pointer.seq == 8
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).ok
    assert row_count(rig.simulation) == 12


def _bump_simulation_migration(rig: SimpleNamespace, version: int) -> None:
    """시뮬레이션 DB 의 마이그레이션 판을 올린 저장 — 두 멤버의 판이 달라 칸을 가를 수 있다."""
    with connect(rig.simulation) as connection:
        connection.execute(
            "INSERT INTO app_meta.schema_migration VALUES (?, 'demo', 'x')", [version]
        )
    sync_state.mark_dirty(rig.simulation)


def test_keep_generation_reports_member_migration_versions(rig: SimpleNamespace) -> None:
    """지킴은 포인터를 한 번 받아 두 멤버의 세대 · 판을 돌려주고 표지 하나만 둔다 — 포인터는
    그대로다. 기한은 준 날(UTC)에서 일수 뒤이고, 메모는 표지 본문에만 남는다."""
    _bump_simulation_migration(rig, 7)
    assert _publish(rig).published
    pointers = rig.store.pointer_keys()
    rig.store.calls.clear()

    outcome = engine.keep_generation(
        rig.client, seq=None, note="1.0 앞 세대", days=30, today=date(2026, 11, 24)
    )

    pointer = outcome.pointer
    assert pointer.seq == 2
    assert {name: member.seq for name, member in pointer.members.items()} == {
        "simulation": 2,
        "equipment": 1,
    }
    assert {name: member.migration_version for name, member in pointer.members.items()} == {
        "simulation": 7,
        "equipment": 1,
    }
    assert (outcome.marker.seq, outcome.marker.until) == (2, date(2026, 12, 24))
    assert rig.store.pointer_keys() == pointers
    assert rig.store.keys(manifest.KEEP_PREFIX) == [outcome.marker.key]
    operations = [op for op, _key in rig.store.operations()]
    assert (operations.count("get-object"), operations.count("put-object")) == (1, 1)
    body = json.loads(rig.store.objects[outcome.marker.key].decode("utf-8"))
    assert set(body) == {"note", "author", "created_at_utc"}
    assert body["note"] == "1.0 앞 세대"
    assert body["author"].endswith("***") and "@" not in body["author"]


def test_keep_generation_by_seq_and_the_requests_it_refuses(rig: SimpleNamespace) -> None:
    """세대 번호로도 지킨다. 없는 세대 · 갈라진 세대 · 범위 밖 일수는 표지를 두지 않는다."""
    _save(rig)
    assert _publish(rig).published

    kept = engine.keep_generation(rig.client, seq=1, note="", days=1, today=date(2026, 11, 24))

    assert (kept.pointer.seq, kept.marker.until) == (1, date(2026, 11, 25))
    for days in (0, 91):
        with pytest.raises(ValueError, match="지킴 일수"):
            engine.keep_generation(rig.client, seq=1, note="", days=days)
    with pytest.raises(ValueError, match="seq 9를 원격에서 찾지 못했습니다"):
        engine.keep_generation(rig.client, seq=9, note="")
    forked = _another_writer_publishes(rig)
    rig.store.objects[forked.replace("abcdef01", "abcdef02")] = rig.store.objects[forked]
    with pytest.raises(ValueError, match="갈라"):
        engine.keep_generation(rig.client, seq=3, note="")
    with pytest.raises(ValueError, match="갈라"):
        engine.keep_generation(rig.client, seq=None, note="")
    assert rig.store.keys(manifest.KEEP_PREFIX) == [kept.marker.key]


def test_unkeep_removes_only_that_seq(rig: SimpleNamespace) -> None:
    """풀기는 그 seq 의 표지만 — 기한이 다른 둘 다 — 지운다. 다른 seq 의 표지 · 모르는 꼴의 키 ·
    포인터 · 스냅샷은 그대로다."""
    _save(rig)
    assert _publish(rig).published
    mine = [
        engine.keep_generation(rig.client, seq=1, note="", days=days).marker.key
        for days in (10, 40)
    ]
    other = engine.keep_generation(rig.client, seq=2, note="").marker.key
    stray = f"{manifest.KEEP_PREFIX}notes.txt"
    rig.store.objects[stray] = b"x"
    before = set(rig.store.objects) - set(mine)

    removed = engine.release_generation(rig.client, seq=1)

    assert sorted(removed) == sorted(mine)
    assert set(rig.store.objects) == before
    assert [marker.key for marker in engine.list_pins(rig.client)] == [other]
    assert engine.release_generation(rig.client, seq=1) == ()


def test_prune_never_lists_outside_its_prefixes(rig: SimpleNamespace) -> None:
    rig.store.objects["access/access_list.json"] = b"{}"
    rig.store.calls.clear()

    engine.prune(rig.client, include_orphans=True)

    prefixes = {key for op, key in rig.store.operations() if op == "list-objects-v2"}
    assert prefixes == {
        *manifest.PRUNE_PREFIXES,
        manifest.KEEP_PREFIX,
        manifest.UNPUBLISHED_PREFIX,
    }
    assert "access/access_list.json" in rig.store.objects


def test_the_engine_loads_without_streamlit() -> None:
    """일꾼 · 시작 스크립트가 부른다. Streamlit 이 딸려 오면 경계가 무너진다."""
    code = (
        "import sys; import capa_simulation.object_sync_engine; "
        "import capa_simulation.object_sync_worker; "
        "raise SystemExit(1 if 'streamlit' in sys.modules else 0)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        env=narrow_child_env({"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}),
    )

    assert result.returncode == 0, result.stderr

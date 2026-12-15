# Purpose: 미게시 세대가 버킷 사본으로도 남고 사본이 판정 · 정리 · 회차 결과를 바꾸지 않는다.

"""미게시 세대의 버킷 사본(`generations/unpublished/`).

운영 서버는 디스크가 없다. 스냅샷은 올렸는데 포인터를 게시하지 못한 세대(남이 앞섬 · 갈라짐)가
로컬 게시 상태 파일에만 있으면, 그 서버가 내려가는 순간 그 세대를 가리키는 것이 아무것도 남지
않는다(올린 스냅샷은 고아로 남지만 어느 것이 그 세대인지 모른다). 그래서 미게시로 옮길 때 버킷에도
사본을 남긴다.

- 사본은 덤이다 — 못 올려도 회차 결과(멈춤 · 막힘)는 그대로이고, 막힌 동안 다시 판정마다(일꾼) ·
  시도마다(시작 받기) 있는지 보고 없으면 다시 올린다. `dry_run` 은 올리지 않는다.
- 담은 저장이 없는 펜스는 미게시로 옮기지 않으므로 사본도 없다.
- 사본은 포인터 키 꼴이 아니라 HEAD 고르기 · 갈라짐 판정 · 받기가 보지 않고, 정리 접두 밖이라 어느
  정리도 지우지 않는다. 포인터가 들어가지 않은 세대의 스냅샷은 고아라 하루 한 번 정리가 지키고,
  사람이 고아까지 지우는 정리는 사본 목록을 읽어 사본이 가리키는 스냅샷을 비켜 간다.
"""

from __future__ import annotations

import errno
import json
import logging
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from object_store_fakes import CONNECT_TEXT, TIMEOUT_TEXT, Failure, row_count, seed_pair
from test_object_sync_engine import (
    _another_writer_publishes,
    _publish,
    _save,
    _state,
    _wipe_disk,
    rig,  # noqa: F401 — 임시 자리의 두 DB + 가짜 저장소 + 첫 세대
)

from capa_simulation import object_sync_engine as engine
from capa_simulation.io.object_storage import ObjectStorageError
from capa_simulation.object_sync_engine import PublishStop
from capa_simulation.object_sync_worker import ObjectSyncWorker
from capa_simulation.persistence import sync_state
from capa_simulation.services import object_storage_manifest as manifest
from capa_simulation.services.object_storage_manifest import PushDecision

PREFIX = manifest.UNPUBLISHED_PREFIX


def _park_on_a_moved_head(rig: SimpleNamespace) -> engine.PublishOutcome:  # noqa: F811
    """스냅샷을 올린 뒤 남이 먼저 세대를 낸다 — 포인터를 게시하지 않고 미게시로 남는다."""
    _save(rig)
    moved: list[str] = []

    def move_after_snapshot(operation: str, key: str) -> None:
        if operation == "list-objects-v2" and rig.store.puts("simulation/snapshots/000000000002"):
            if not moved:
                moved.append(_another_writer_publishes(rig))

    rig.store.before = move_after_snapshot
    outcome = _publish(rig)
    rig.store.before = None
    assert outcome.stop is PublishStop.REMOTE_MOVED
    return outcome


def _park_on_a_fork(rig: SimpleNamespace) -> engine.PublishOutcome:  # noqa: F811
    """포인터를 게시하는 순간 남이 같은 번호의 세대를 낸다 — 갈라져 미게시로 남는다."""
    _save(rig)

    def fork_on_pointer(operation: str, key: str) -> None:
        if operation == "put-object" and key.startswith(manifest.HEAD_PREFIX):
            _another_writer_publishes(rig)

    rig.store.before = fork_on_pointer
    outcome = _publish(rig)
    rig.store.before = None
    assert outcome.stop is PublishStop.FORKED
    return outcome


def _leave_a_pending_that_lost_the_race(rig: SimpleNamespace) -> None:  # noqa: F811
    """포인터 PUT 의 답이 끊긴 채 회차가 끝나고(포인터는 안 들어갔다) 그 사이 남이 세대를 냈다 —
    다음에 도는 쪽이 그 pending 을 미게시로 옮긴다."""
    _save(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    with pytest.raises(ObjectStorageError):
        _publish(rig)
    rig.store.failures.clear()
    _another_writer_publishes(rig)


def _copy(rig: SimpleNamespace) -> manifest.UnpublishedCopy:  # noqa: F811
    (key,) = rig.store.keys(PREFIX)
    return manifest.unpublished_copy_from_json(rig.store.objects[key].decode("utf-8"), key=key)


def test_a_generation_parked_on_a_moved_head_leaves_its_copy_in_the_bucket(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    outcome = _park_on_a_moved_head(rig)

    parked = _state(rig).unpublished
    assert parked is not None
    copy = _copy(rig)
    assert outcome.unpublished_copy == engine.ParkedCopy(key=copy.key, stored=True)
    assert copy.reason == engine.UNPUBLISHED_MOVED
    assert copy.own == ("simulation",)
    assert copy.pointer_json == parked.pointer_json
    assert copy.pointer.members["simulation"].seq == 2
    assert copy.pointer.members["simulation"].snapshot_key in rig.store.objects
    # 1.0 꼴 포인터 키도 지킴 표지도 아니다 — 다음 받기 · 정리가 보지 않는다.
    assert manifest.select_head_key([copy.key]) is None
    assert manifest.read_pin_markers([copy.key]) == ()


def test_a_fork_found_after_the_pointer_leaves_its_copy_too(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    outcome = _park_on_a_fork(rig)

    assert outcome.unpublished_copy is not None and outcome.unpublished_copy.stored
    assert _copy(rig).reason == engine.UNPUBLISHED_FORKED


def test_a_failed_copy_keeps_the_parked_outcome_and_the_blocked_recheck_puts_it(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """사본을 못 올려도 미게시는 로컬에 그대로이고 회차는 지금처럼 멈춤이다. 다음 판정이 올린다."""
    rig.store.failures.append(Failure("put-object", PREFIX, times=3))

    outcome = _park_on_a_moved_head(rig)

    assert outcome.unpublished_copy is not None
    assert outcome.unpublished_copy.stored is False
    assert outcome.unpublished_copy.failure == manifest.FAILURE_TIMEOUT
    assert _state(rig).unpublished is not None
    assert rig.store.keys(PREFIX) == []

    recheck = _publish(rig)

    assert recheck.decision is PushDecision.BLOCKED_UNPUBLISHED
    assert recheck.unpublished_copy is not None and recheck.unpublished_copy.stored
    assert rig.store.keys(PREFIX) == [recheck.unpublished_copy.key]


def test_a_copy_already_there_is_not_written_again_and_one_removed_by_hand_comes_back(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    first = _park_on_a_moved_head(rig).unpublished_copy
    assert first is not None
    rig.store.calls.clear()

    again = _publish(rig)

    assert again.unpublished_copy == first
    assert rig.store.puts(PREFIX) == []

    del rig.store.objects[first.key]
    restored = _publish(rig)

    assert restored.unpublished_copy == first
    assert rig.store.keys(PREFIX) == [first.key]


def test_a_refused_head_check_writes_the_same_bytes_again(rig: SimpleNamespace) -> None:  # noqa: F811
    """없는 객체에 403 을 주는 저장소에서는 있는지 모른다 — 같은 바이트를 다시 올린다."""
    first = _park_on_a_moved_head(rig).unpublished_copy
    assert first is not None
    before = rig.store.objects[first.key]
    rig.store.calls.clear()
    rig.store.failures.append(
        Failure(
            "head-object",
            PREFIX,
            times=3,
            stderr="An error occurred (403) when calling the HeadObject operation: Forbidden",
            returncode=254,
        )
    )

    recheck = _publish(rig)

    assert recheck.unpublished_copy == first
    assert rig.store.puts(PREFIX) == [first.key]
    assert rig.store.objects[first.key] == before


@pytest.mark.parametrize(
    ("stderr", "kind"),
    [(TIMEOUT_TEXT, manifest.FAILURE_TIMEOUT), (CONNECT_TEXT, manifest.FAILURE_UNREACHABLE)],
)
def test_a_store_that_does_not_answer_the_check_is_not_asked_to_write(
    rig: SimpleNamespace,  # noqa: F811
    stderr: str,
    kind: str,
) -> None:
    """답 없는 저장소에 올리기까지 부르면 다시 판정 한 번이 회차 제한 시간을 넘긴다 — 다음 판정으로
    미룬다."""
    first = _park_on_a_moved_head(rig).unpublished_copy
    assert first is not None
    del rig.store.objects[first.key]
    rig.store.calls.clear()
    rig.store.failures.append(Failure("head-object", PREFIX, times=3, stderr=stderr))

    recheck = _publish(rig)

    assert recheck.decision is PushDecision.BLOCKED_UNPUBLISHED
    assert recheck.unpublished_copy == engine.ParkedCopy(key=first.key, stored=False, failure=kind)
    assert rig.store.puts(PREFIX) == []
    assert _publish(rig).unpublished_copy == first


def test_a_dry_run_never_writes_the_copy(rig: SimpleNamespace) -> None:  # noqa: F811
    first = _park_on_a_moved_head(rig).unpublished_copy
    assert first is not None
    del rig.store.objects[first.key]

    outcome = engine.publish_generation(
        rig.client, rig.paths, exporter=rig.exporter, origin="app", note="앱 저장", dry_run=True
    )

    assert outcome.decision is PushDecision.BLOCKED_UNPUBLISHED
    assert outcome.unpublished_copy is None
    assert rig.store.keys(PREFIX) == []


def test_nothing_parked_means_no_copy_and_no_extra_call(rig: SimpleNamespace) -> None:  # noqa: F811
    _save(rig)
    rig.store.calls.clear()

    outcome = _publish(rig)

    assert outcome.published and outcome.unpublished_copy is None
    assert not [key for _op, key in rig.store.operations() if key.startswith(PREFIX)]


def test_a_dropped_fence_leaves_no_copy(rig: SimpleNamespace) -> None:  # noqa: F811
    """펜스는 담은 저장이 없어 미게시로 옮기지 않는다 — 사본도 없다."""
    _wipe_disk(rig)
    rig.store.failures.append(Failure("put-object", manifest.HEAD_PREFIX, stored=False))
    assert not engine.boot_pull(rig.client, rig.paths).ok
    rig.store.failures.clear()
    _another_writer_publishes(rig)

    assert engine.boot_pull(rig.client, rig.paths).ok
    assert rig.store.keys(PREFIX) == []


def test_a_generation_parked_at_boot_leaves_its_copy(rig: SimpleNamespace) -> None:  # noqa: F811
    """같은 디스크로 다시 뜬 자리 — 앞 회차가 답을 못 받은 포인터를 시작 받기가 미게시로 옮긴다."""
    _leave_a_pending_that_lost_the_race(rig)

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DIVERGED
    assert _copy(rig).own == ("simulation",)


def test_a_failed_copy_at_boot_does_not_change_the_boot_outcome(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    _leave_a_pending_that_lost_the_race(rig)
    rig.store.failures.append(Failure("put-object", PREFIX, times=3))

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == manifest.FAILURE_DIVERGED
    assert _state(rig).unpublished is not None
    assert rig.store.keys(PREFIX) == []


def test_the_next_boot_attempt_puts_the_copy_the_first_one_could_not(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """「원격과 어긋남」 에 머무는 동안은 일꾼이 없다 — 시작 받기의 다음 시도가 못 올린 사본을
    올리고, 이미 있으면 다시 쓰지 않는다."""
    _leave_a_pending_that_lost_the_race(rig)
    rig.store.failures.append(Failure("put-object", PREFIX, times=3))
    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_DIVERGED
    assert rig.store.keys(PREFIX) == []

    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_DIVERGED

    assert _copy(rig).own == ("simulation",)
    rig.store.calls.clear()
    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_DIVERGED
    assert rig.store.puts() == []


@pytest.mark.parametrize("forked", [False, True], ids=["moved", "forked"])
def test_a_boot_on_the_same_disk_puts_the_copy_the_worker_could_not(
    rig: SimpleNamespace,  # noqa: F811
    forked: bool,
) -> None:
    """일꾼이 사본을 못 올린 채 컨테이너만 다시 섰다 — 게시 상태에는 pending 이 아니라 미게시가 있다."""
    rig.store.failures.append(Failure("put-object", PREFIX, times=3))
    parked = _park_on_a_fork(rig) if forked else _park_on_a_moved_head(rig)
    assert parked.unpublished_copy is not None and not parked.unpublished_copy.stored
    assert _state(rig).pending is None
    assert rig.store.keys(PREFIX) == []

    outcome = engine.boot_pull(rig.client, rig.paths)

    assert outcome.kind == (manifest.FAILURE_FORKED if forked else manifest.FAILURE_DIVERGED)
    assert _copy(rig).key == parked.unpublished_copy.key


def test_a_boot_with_nothing_parked_never_asks_for_a_copy(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    rig.store.calls.clear()
    assert engine.boot_pull(rig.client, rig.paths).action == engine.ACTION_KEPT
    _wipe_disk(rig)
    assert engine.boot_pull(rig.client, rig.paths).action == engine.ACTION_DOWNLOADED

    assert not [key for _op, key in rig.store.operations() if key.startswith(PREFIX)]


def test_a_check_that_cannot_start_aws_changes_neither_the_boot_nor_the_round(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """있는지 보는 호출이 `aws` 를 띄우지 못해(메모리 · 열린 파일 한도) `OSError` 로 끝나도 시작
    받기 · 회차의 갈래는 그대로이고, 같은 바이트를 다시 올린다."""
    _leave_a_pending_that_lost_the_race(rig)

    def cannot_start_aws(operation: str, key: str) -> None:
        if operation == "head-object" and key.startswith(PREFIX):
            raise OSError(errno.ENOMEM, "Cannot allocate memory")

    rig.store.before = cannot_start_aws

    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_DIVERGED
    first = _copy(rig).key
    del rig.store.objects[first]
    recheck = _publish(rig)

    assert recheck.decision is PushDecision.BLOCKED_UNPUBLISHED
    assert recheck.unpublished_copy == engine.ParkedCopy(key=first, stored=True)


def test_an_unreadable_parked_pointer_neither_raises_nor_changes_the_boot_outcome(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """미게시 칸의 포인터 본문이 이 코드가 못 읽는 꼴이어도 회차 · 시작 받기 결과는 그대로다."""
    _park_on_a_moved_head(rig)
    state = _state(rig)
    assert state.unpublished is not None
    odd = json.loads(state.unpublished.pointer_json)
    odd["schema"] = 99
    sync_state.write_generation(
        rig.paths.generation,
        replace(
            state,
            unpublished=replace(state.unpublished, pointer_json=json.dumps(odd)),
        ),
    )

    recheck = _publish(rig)

    assert recheck.decision is PushDecision.BLOCKED_UNPUBLISHED
    assert recheck.unpublished_copy == engine.ParkedCopy(
        key="", stored=False, failure=manifest.FAILURE_OTHER
    )
    assert engine.boot_pull(rig.client, rig.paths).kind == manifest.FAILURE_DIVERGED


def test_the_copy_is_invisible_to_the_head_and_survives_the_daily_prune(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """하루 한 번 정리(기본 — 고아는 지킴)는 사본을 나열 · 삭제하지 않고 그 세대의 스냅샷도
    남긴다."""
    copy = _park_on_a_moved_head(rig).unpublished_copy
    assert copy is not None
    head = rig.store.pointer_keys()[0]
    assert engine.read_remote_head(rig.client).head_key == head
    assert engine.read_remote_head(rig.client).forked == ()
    for _ in range(6):
        _another_writer_publishes(rig)
    for key in rig.store.keys():
        rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[rig.store.pointer_keys()[0]] = rig.store.now
    parked = _copy(rig).pointer.members["simulation"].snapshot_key
    rig.store.calls.clear()

    engine.prune(rig.client)

    assert not [key for _op, key in rig.store.operations() if key.startswith(PREFIX)]
    assert rig.store.keys(PREFIX) == [copy.key]
    assert parked in rig.store.objects


@pytest.mark.parametrize("forked", [False, True], ids=["moved", "forked"])
def test_after_a_rollback_and_a_lost_disk_the_copy_still_leads_to_the_parked_save(
    rig: SimpleNamespace,  # noqa: F811
    forked: bool,
) -> None:
    """막힌 서버가 내려간 뒤 — 사람이 앞 세대로 되돌리고 새 서버가 빈 디스크로 뜬다. 사본이 있어도
    되돌리기 · 받기는 그대로이고, 사본만으로 막혔던 저장이 든 스냅샷을 찾아 열 수 있다."""
    before = row_count(rig.simulation)
    if forked:
        _park_on_a_fork(rig)
    else:
        _park_on_a_moved_head(rig)
    assert row_count(rig.simulation) == before + 1

    engine.rollback(rig.client, to_seq=1, note="되돌림")
    _wipe_disk(rig)
    booted = engine.boot_pull(rig.client, rig.paths)

    assert booted.ok and booted.action == engine.ACTION_DOWNLOADED
    assert row_count(rig.simulation) == before
    assert _state(rig).unpublished is None
    copy = _copy(rig)
    assert copy.own == ("simulation",)
    found = rig.folder / "parked.duckdb"
    found.write_bytes(rig.store.objects[copy.pointer.members["simulation"].snapshot_key])
    assert row_count(found) == before + 1


def test_a_manual_orphan_prune_keeps_the_snapshot_while_its_copy_stands(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """사람이 고아까지 지우는 정리(`--include-orphans`)도 사본이 가리키는 스냅샷은 지킨다 — 지우면
    사본이 없는 것을 가리킨다. 사본이 없으면 지금처럼 기한 지난 고아로 지운다(지킨 까닭이 사본임을
    본다)."""
    copy = _park_on_a_moved_head(rig).unpublished_copy
    assert copy is not None
    for _ in range(6):
        _another_writer_publishes(rig)
    for key in rig.store.keys():
        rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[rig.store.pointer_keys()[0]] = rig.store.now
    parked = _copy(rig).pointer.members["simulation"].snapshot_key

    engine.prune(rig.client, keep_days=1, include_orphans=True)

    assert parked in rig.store.objects
    assert rig.store.keys(PREFIX) == [copy.key]

    del rig.store.objects[copy.key]
    engine.prune(rig.client, keep_days=1, include_orphans=True)

    assert parked not in rig.store.objects


def test_an_orphan_prune_that_cannot_list_the_copies_deletes_nothing(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    _park_on_a_moved_head(rig)
    for key in rig.store.keys():
        rig.store.modified[key] = "2026-10-01T00:00:00+00:00"
    rig.store.modified[rig.store.pointer_keys()[0]] = rig.store.now
    before = set(rig.store.objects)
    rig.store.failures.append(Failure("list-objects-v2", PREFIX, times=3))

    with pytest.raises(ObjectStorageError):
        engine.prune(rig.client, keep_days=1, include_orphans=True)

    assert set(rig.store.objects) == before


def test_a_first_generation_that_lost_the_race_leaves_its_copy(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """최초 이관(`init`)이 스냅샷을 올리는 사이 남이 첫 세대를 냈다 — 부모 없는 세대도 남는다."""
    first = {key: rig.store.objects.pop(key) for key in rig.store.pointer_keys()}
    rig.paths.generation.unlink()
    rig.store.calls.clear()

    def land_after_snapshots(operation: str, _key: str) -> None:
        if operation == "list-objects-v2" and rig.store.puts("equipment/snapshots/"):
            rig.store.objects.update(first)

    rig.store.before = land_after_snapshots
    outcome = engine.init_generation(
        rig.client, rig.paths, exporter=rig.exporter, note="첫 세대", keep_writer=True
    )
    rig.store.before = None

    assert outcome.stop is PublishStop.REMOTE_MOVED
    assert outcome.unpublished_copy is not None and outcome.unpublished_copy.stored
    assert _copy(rig).own == manifest.DATASET_NAMES


def test_an_init_run_again_over_a_lost_race_leaves_the_copy(
    rig: SimpleNamespace,  # noqa: F811
) -> None:
    """답이 끊긴 pending 을 둔 채 남이 세대를 냈고 사람이 `init` 을 다시 돌린다 — 이미 있는 HEAD 는
    건드리지 않고, 그 자리에서 미게시로 옮긴 세대의 사본을 남긴다."""
    _leave_a_pending_that_lost_the_race(rig)
    heads = rig.store.pointer_keys()

    outcome = engine.init_generation(
        rig.client, rig.paths, exporter=rig.exporter, note="첫 세대", keep_writer=True
    )

    assert outcome.decision is PushDecision.UP_TO_DATE and not outcome.published
    assert rig.store.pointer_keys() == heads
    assert _state(rig).unpublished is not None
    copy = _copy(rig)
    assert outcome.unpublished_copy == engine.ParkedCopy(key=copy.key, stored=True)
    assert copy.own == ("simulation",)


def test_the_copy_body_names_the_databases_the_generation_holds() -> None:
    pointer = manifest.next_pointer(
        None,
        members={
            name: manifest.Member(
                seq=1,
                snapshot_key=f"{name}/snapshots/000000000001__20261107T000000Z__abcdef01.duckdb",
                sha256="ab" * 32,
                md5_base64="",
                size_bytes=10,
                source_db_bytes=10,
                migration_version=1,
            )
            for name in manifest.DATASET_NAMES
        },
        origin="app",
        token="abcdef01",
        app_version="demo",
        author="demo@pc",
        created_at_utc="2026-11-07T00:00:00Z",
        note="",
    )
    pointer_json = manifest.pointer_to_json(pointer)
    key = manifest.unpublished_copy_key(pointer_json)
    body = manifest.unpublished_copy_to_json(pointer_json, reason="moved", own=("equipment",))

    assert key.startswith(PREFIX)
    assert key == manifest.unpublished_copy_key(pointer_json)
    assert key.removeprefix(PREFIX).startswith("000000000001__s000000000001__e000000000001__")
    assert json.loads(body)["own"] == ["equipment"]
    read = manifest.unpublished_copy_from_json(body, key=key)
    assert read.own == ("equipment",) and read.pointer.members == pointer.members
    with pytest.raises(ValueError):
        manifest.unpublished_copy_from_json(body, key=key.replace(PREFIX, PREFIX + "x"))
    with pytest.raises(ValueError):
        manifest.unpublished_copy_from_json(body.replace('"equipment"', '"other"'), key=key)


def test_the_copy_prefix_is_outside_every_prefix_the_engine_lists_or_deletes() -> None:
    assert not PREFIX.startswith(manifest.HEAD_PREFIX)
    assert not PREFIX.startswith(manifest.KEEP_PREFIX)
    assert not any(PREFIX.startswith(prefix) for prefix in manifest.PRUNE_PREFIXES)
    assert not any(prefix.startswith(PREFIX) for prefix in manifest.PRUNE_PREFIXES)


@pytest.mark.parametrize("stored", [True, False])
def test_the_worker_still_blocks_and_logs_only_a_copy_it_could_not_leave(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, stored: bool
) -> None:
    """일꾼은 사본 결과로 막힘 판정을 바꾸지 않는다. 못 남긴 사본만 서버 로그 한 줄(갈래
    낱말)이다."""
    from test_object_sync_worker import FakeClock, FakeEngine

    sync_state.clear_all()
    clock = FakeClock()
    monkeypatch.setattr(sync_state, "_monotonic", clock)
    paths = seed_pair(tmp_path)
    sync_state.enable(paths.registry)
    for name, path in paths.databases.items():
        sync_state.adopt_clean(path, dataset=name)
    fake = FakeEngine(paths)
    worker = ObjectSyncWorker(fake, clock=clock)
    try:
        worker.tick()
        copy = engine.ParkedCopy(
            key=f"{PREFIX}x.json",
            stored=stored,
            failure=None if stored else manifest.FAILURE_TIMEOUT,
        )
        fake.results.append(
            engine.PublishOutcome(
                decision=PushDecision.PUBLISH,
                stop=PublishStop.REMOTE_MOVED,
                unpublished_copy=copy,
            )
        )
        sync_state.request_upload()
        with caplog.at_level(logging.WARNING, logger="capa_simulation.object_sync_worker"):
            worker.tick()
    finally:
        sync_state.clear_all()

    assert worker.status().blocked == PushDecision.BLOCKED_UNPUBLISHED.value
    lines = [
        record.getMessage() for record in caplog.records if "미게시 세대" in record.getMessage()
    ]
    assert lines == ([] if stored else ["미게시 세대를 버킷에 남기지 못했습니다 — timeout"])

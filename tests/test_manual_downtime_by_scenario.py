# Purpose: 설비 시나리오마다 따로인 입력 비가동이 저장 · 복제 · 되돌리기 · 발행을 따라가는지
# 검증한다.

"""입력 비가동 대수를 일정 리비전이 든다(설비 `0039`).

- 저장은 그 시나리오 최신 위의 새 리비전이다 — 다른 시나리오는 그대로이고, 공식이면 바로 발행한다.
- 리비전을 만드는 다른 길(설비 저장 · 함께 넣기 · 복제 · 되돌리기 · 배치 정리 둘)은 값을 잃지
  않는다.
- 두 편집이 서로를 막지 않는다 — 남의 입력 비가동 저장은 설비 저장을 막지 않고, 남의 설비 저장은
  입력 비가동 저장을 막지 않는다.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any

import duckdb
import pytest
from pandas.testing import assert_frame_equal
from test_equipment_layout_overlay_repository import _moved
from test_equipment_scenario_repository import (
    OPERATIONS,
    _add_unmergeable_trace,
    _clone,
    _migrated,
    _request,
    _scenario,
    _seeded,
    _session,
    _set,
    _with_unit,
)

from capa_simulation.persistence import equipment_repository, equipment_scenario_store
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentLegacyTraceError,
    EquipmentReleaseMoved,
    EquipmentRevisionConflict,
    EquipmentSnapshot,
    ManualDowntimeConflict,
    ManualDowntimeRoleChanged,
    ManualDowntimeSaveResult,
)
from capa_simulation.services.manual_downtime import ManualRow, manual_downtime_hash

PROCESS = "Process-A"
AUGUST, SEPTEMBER = 202608, 202609


def _rows(repository: DuckDBEquipmentRepository, scenario_id: str) -> tuple[ManualRow, ...]:
    """그 시나리오 최신이 든 값."""
    latest = _scenario(repository, scenario_id).latest_schedule_revision_id
    return repository.load_schedule_manual_downtime(latest)


def _save(
    repository: DuckDBEquipmentRepository,
    scenario_id: str,
    units: float,
    *,
    month: int = AUGUST,
    **options: Any,
) -> ManualDowntimeSaveResult:
    options.setdefault("expected_hash", manual_downtime_hash(_rows(repository, scenario_id)))
    saved = repository.save_schedule_manual_downtime(
        scenario_id,
        {(PROCESS, month): units},
        processes=[PROCESS],
        months=[month],
        **options,
    )
    assert saved is not None
    return saved


def _same_frames(left: EquipmentSnapshot, right: EquipmentSnapshot) -> None:
    for name in ("baseline", "equipment", "downtime"):
        assert_frame_equal(getattr(left, name), getattr(right, name))
    assert left.unscheduled_units == right.unscheduled_units
    assert left.layout_official_places == right.layout_official_places


# ── 저장 ─────────────────────────────────────────────────────────────────────────────


def test_saving_an_assumption_leaves_the_official_value_alone(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    _save(repository, OPERATIONS, 2.0)
    scenario_id = _clone(repository, "셋업 가속안").equipment_scenario_id
    release = repository.latest_equipment_release()
    assert release is not None

    saved = _save(repository, scenario_id, 4.0, saved_by=" 담당 A ", note=" PM ")

    assert (saved.schedule.revision_no, saved.schedule.origin) == (2, "manual")
    assert (saved.schedule.saved_by, saved.schedule.note) == ("담당 A", "PM")
    assert (saved.release_no, saved.release_withheld) == (None, False)
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 4.0),)
    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0),)
    assert repository.latest_equipment_release() == release


def test_saving_the_official_scenario_publishes_the_new_revision(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)

    saved = _save(repository, OPERATIONS, 2.0, saved_by="담당 A")

    release = repository.latest_equipment_release()
    assert release is not None
    assert (saved.release_no, release.release_no) == (2, 2)
    assert release.schedule_revision_id == saved.schedule.schedule_revision_id
    assert release.released_by == "담당 A"


def test_an_unpublished_newer_revision_holds_the_release_back(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"),
            publish_official=False,
        )
    )

    saved = _save(repository, OPERATIONS, 2.0)

    assert (saved.release_no, saved.release_withheld) == (None, True)
    release = repository.latest_equipment_release()
    assert release is not None and release.release_no == 1
    assert repository.load_schedule_manual_downtime(release.schedule_revision_id) == ()


def test_saving_changes_only_the_shown_cells_and_the_same_value_writes_nothing(
    tmp_path: Path,
) -> None:
    repository = _seeded(tmp_path)
    _save(repository, OPERATIONS, 2.0)
    _save(repository, OPERATIONS, 1.5, month=SEPTEMBER)
    before = _scenario(repository, OPERATIONS).revision_count

    again = repository.save_schedule_manual_downtime(
        OPERATIONS,
        {(PROCESS, SEPTEMBER): 1.5},
        processes=[PROCESS],
        months=[SEPTEMBER],
        expected_hash=None,
    )

    assert again is None
    assert _scenario(repository, OPERATIONS).revision_count == before
    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0), (PROCESS, SEPTEMBER, 1.5))


def test_a_manual_revision_keeps_the_schedule_side_as_it_was(tmp_path: Path) -> None:
    """일정 · 비가동 · 가정 배치가 그대로다 — 토큰이 같아 설비 편집본이 버려지지 않는다."""
    repository = _seeded(tmp_path)
    scenario_id = _clone(repository).equipment_scenario_id
    session = _session(repository, scenario_id)
    repository.save_equipment(_request(session, scenario_id, equipment=_moved(session)))
    before = _session(repository, scenario_id)

    _save(repository, scenario_id, 3.0)
    _save(repository, scenario_id, 3.5)

    after = _session(repository, scenario_id)
    assert before.schedule is not None and after.schedule is not None
    assert after.schedule.schedule_revision_id != before.schedule.schedule_revision_id
    assert after.schedule.layout_hash == before.schedule.layout_hash
    assert after.schedule.content_id == before.schedule.content_id == before.token.split("|")[1]
    assert after.token == before.token
    assert after.layout_official_places
    _same_frames(before, after)
    summary = _scenario(repository, scenario_id)
    assert summary.latest_content_id == before.schedule.content_id
    assert summary.latest_manual_hash == manual_downtime_hash(_rows(repository, scenario_id))


def test_a_manual_revision_on_a_migrated_revision_reads_the_same_schedule(tmp_path: Path) -> None:
    """이관 리비전(일정이 옛 표에 있음) 위의 저장도 일정이 그대로다."""
    repository = _migrated(tmp_path)
    before = _session(repository)

    _save(repository, OPERATIONS, 1.0)

    after = _session(repository)
    assert before.schedule is not None and before.schedule.origin == "legacy"
    assert after.token == before.token
    _same_frames(before, after)


# ── 값이 따라가는 길 ─────────────────────────────────────────────────────────────────


def test_every_other_way_of_writing_a_revision_carries_the_value(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    _save(repository, OPERATIONS, 2.0)
    clone = _clone(repository)
    scenario_id = clone.equipment_scenario_id
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 2.0),)
    _save(repository, scenario_id, 4.0)

    # 설비 저장 + 함께 넣기(새 호기) — 저장한 시나리오도 받는 시나리오도 자기 값을 잇는다.
    session = _session(repository)
    result = repository.save_equipment(
        _request(session, equipment=_with_unit(session.equipment, "EQ-09", 60.0))
    )
    assert result.schedule is not None and result.release_no is not None
    assert [item.revision_no for item in result.propagated] == [3]
    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0),)
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 4.0),)

    # 배치 차이 모두 지우기
    session = _session(repository, scenario_id)
    moved = repository.save_equipment(_request(session, scenario_id, equipment=_moved(session)))
    assert moved.schedule is not None
    cleared = repository.clear_layout_overlay(
        scenario_id, expected_latest_schedule_revision_id=moved.schedule.schedule_revision_id
    )
    assert cleared is not None and cleared.origin == "layout_clear"
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 4.0),)


def test_cloning_an_older_revision_carries_the_value_of_that_revision(tmp_path: Path) -> None:
    """「여기서 새 시나리오」 — 고른 리비전의 값이지 그 시나리오 최신의 값이 아니다."""
    repository = _seeded(tmp_path)
    older = _save(repository, OPERATIONS, 2.0).schedule
    _save(repository, OPERATIONS, 5.0)

    clone = repository.clone_equipment_scenario(
        older.schedule_revision_id, name="r2 에서", created_by=None
    )

    assert _rows(repository, clone.equipment_scenario_id) == ((PROCESS, AUGUST, 2.0),)
    assert clone.latest_manual_hash == older.manual_hash


def test_publishing_a_cleaned_layout_keeps_the_value(tmp_path: Path) -> None:
    """공식과 같아진 배치 차이를 걷고 발행하는 길 — 새로 쓰는 정리 리비전도 값을 잇는다."""
    repository = _seeded(tmp_path)
    scenario_id = _clone(repository).equipment_scenario_id
    session = _session(repository, scenario_id)
    repository.save_equipment(_request(session, scenario_id, equipment=_moved(session)))
    _save(repository, scenario_id, 4.0)
    official = _session(repository)
    repository.save_equipment(_request(official, equipment=_moved(official)))
    latest = _scenario(repository, scenario_id).latest_schedule_revision_id
    release = repository.latest_equipment_release()
    assert latest is not None and release is not None

    published = repository.publish_equipment_release(
        latest, released_by=None, note=None, expected_latest_release_no=release.release_no
    )

    assert published.schedule_revision_id != latest
    assert repository.load_schedule_manual_downtime(published.schedule_revision_id) == (
        (PROCESS, AUGUST, 4.0),
    )


def test_restoring_brings_back_the_value_of_that_revision(tmp_path: Path) -> None:
    """일정이 같고 입력 비가동만 다른 리비전으로도 되돌릴 수 있다."""
    repository = _seeded(tmp_path)
    scenario_id = _clone(repository).equipment_scenario_id
    first = _save(repository, scenario_id, 4.0).schedule
    second = _save(repository, scenario_id, 6.0).schedule
    common = repository.latest_revision_id()
    assert common is not None

    preview = repository.preview_schedule_restore(
        first.schedule_revision_id,
        common_revision_id=common,
        current_schedule_revision_id=second.schedule_revision_id,
    )
    assert (preview.changed_units, preview.manual_changed_cells) == (0, 1)
    restored = repository.restore_schedule_revision(
        first.schedule_revision_id,
        expected_common_revision_id=common,
        expected_latest_schedule_revision_id=second.schedule_revision_id,
    )

    assert restored.schedule is not None and restored.schedule.origin == "restore"
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 4.0),)
    again = repository.restore_schedule_revision(
        first.schedule_revision_id,
        expected_common_revision_id=common,
        expected_latest_schedule_revision_id=restored.schedule.schedule_revision_id,
    )
    assert again.schedule is None


def test_schedule_inserts_must_name_their_manual_downtime() -> None:
    """`_insert_schedule` 의 `manual` 은 기본값 없는 키워드다 — 빠뜨린 길을 mypy 가 잡는다."""
    for function in (
        equipment_repository._insert_schedule,
        equipment_scenario_store.insert_schedule_revision,
    ):
        parameter = inspect.signature(function).parameters["manual"]
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
        assert parameter.default is inspect.Parameter.empty


# ── 겹친 저장 ────────────────────────────────────────────────────────────────────────


def test_a_manual_save_by_someone_else_does_not_block_an_equipment_save(tmp_path: Path) -> None:
    """공식 시나리오 — 입력 비가동 저장 두 번이 리비전과 공식 번호를 올려도 그 전에 연 설비 편집이
    저장되고, 새 리비전은 최신 입력 비가동을 잇는다."""
    repository = _seeded(tmp_path)
    session = _session(repository)
    _save(repository, OPERATIONS, 2.0)
    _save(repository, OPERATIONS, 3.0)

    result = repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"),
            expected_release_no=1,
        )
    )

    assert result.schedule is not None
    assert (result.schedule.revision_no, result.release_no) == (4, 4)
    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 3.0),)


def test_an_equipment_save_by_someone_else_still_blocks_after_a_manual_save(tmp_path: Path) -> None:
    """끼어든 것 가운데 일정 저장이 있으면 지금처럼 막는다."""
    repository = _seeded(tmp_path)
    session = _session(repository)
    other = _session(repository)
    repository.save_equipment(
        _request(other, equipment=_set(other.equipment, "EQ-02", "Qual일정", "2026-08-22"))
    )
    _save(repository, OPERATIONS, 2.0)
    edited = _set(session.equipment, "EQ-01", "Qual일정", "2026-08-20")

    with pytest.raises(EquipmentRevisionConflict):
        repository.save_equipment(_request(session, equipment=edited))
    fresh = _session(repository)
    edited = _set(fresh.equipment, "EQ-01", "Qual일정", "2026-08-20")
    with pytest.raises(EquipmentReleaseMoved):
        repository.save_equipment(_request(fresh, equipment=edited, expected_release_no=1))


def test_an_equipment_save_by_someone_else_does_not_block_a_manual_save(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    seen = manual_downtime_hash(_rows(repository, OPERATIONS))
    session = _session(repository)
    saved = repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"))
    )
    assert saved.schedule is not None

    result = _save(repository, OPERATIONS, 2.0, expected_hash=seen)

    # 남이 저장한 일정 위에 선다.
    assert result.schedule.content_id == saved.schedule.schedule_revision_id


def test_a_manual_save_by_someone_else_is_a_conflict(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    seen = manual_downtime_hash(_rows(repository, OPERATIONS))
    _save(repository, OPERATIONS, 2.0)

    with pytest.raises(ManualDowntimeConflict, match="「운영 일정」 r2에 입력 비가동을"):
        _save(repository, OPERATIONS, 5.0, expected_hash=seen)

    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0),)


def test_a_role_that_changed_since_the_screen_was_drawn_stops_the_save(tmp_path: Path) -> None:
    """가정 값으로 알고 누른 저장이 공식을 바꾸지 않는다."""
    repository = _seeded(tmp_path)
    clone = _clone(repository)
    assert clone.latest_schedule_revision_id is not None
    repository.publish_equipment_release(
        clone.latest_schedule_revision_id,
        released_by=None,
        note=None,
        expected_latest_release_no=1,
    )

    with pytest.raises(ManualDowntimeRoleChanged, match="공식이 됐습니다"):
        _save(repository, clone.equipment_scenario_id, 2.0, expected_official=False)
    with pytest.raises(ManualDowntimeRoleChanged, match="공식에서 내려왔습니다"):
        _save(repository, OPERATIONS, 2.0, expected_official=True)
    assert _rows(repository, clone.equipment_scenario_id) == ()


def test_an_archived_scenario_cannot_take_a_value(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    scenario_id = _clone(repository, "보관안").equipment_scenario_id
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_scenario SET status = 'ARCHIVED' "
            "WHERE equipment_scenario_id = ?",
            [scenario_id],
        )

    with pytest.raises(ValueError, match="「보관안」은 보관한 설비 시나리오라 저장"):
        _save(repository, scenario_id, 2.0)

    assert _rows(repository, scenario_id) == ()


def test_a_legacy_trace_blocks_both_ways_of_saving_until_it_is_settled(tmp_path: Path) -> None:
    """이관 경계 뒤에 옛 배포가 저장한 흔적이 있으면 설비 저장처럼 막는다 — 새 화면의 길과 공식 값만
    보는 길 모두."""
    repository = _seeded(tmp_path)
    _add_unmergeable_trace(repository)
    count = _scenario(repository, OPERATIONS).revision_count

    with pytest.raises(EquipmentLegacyTraceError):
        _save(repository, OPERATIONS, 2.0)
    with pytest.raises(EquipmentLegacyTraceError):
        repository.save_manual_downtime(
            {(PROCESS, AUGUST): 2.0}, processes=[PROCESS], months=[AUGUST], expected_version=None
        )

    assert _scenario(repository, OPERATIONS).revision_count == count
    assert _rows(repository, OPERATIONS) == ()


def test_a_scenario_without_a_saved_schedule_cannot_take_a_value(tmp_path: Path) -> None:
    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    repository.initialize()

    with pytest.raises(ValueError, match="설비 마스터를 먼저 저장하세요"):
        _save(repository, OPERATIONS, 2.0)


def test_a_scenario_cloned_by_older_code_still_has_a_fingerprint(tmp_path: Path) -> None:
    """앞 판으로 되돌린 동안 복제한 시나리오 — 같은 시나리오에 이을 앞 리비전이 없어 출처에서
    잰다."""
    repository = _seeded(tmp_path)
    _save(repository, OPERATIONS, 2.0)
    clone = _clone(repository)
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_schedule_revision SET manual_downtime_hash = NULL "
            "WHERE equipment_scenario_id = ?",
            [clone.equipment_scenario_id],
        )
        connection.execute(
            "DELETE FROM equipment_ops.equipment_schedule_manual_downtime "
            "WHERE schedule_revision_id = ?",
            [clone.latest_schedule_revision_id],
        )

    expected = manual_downtime_hash(((PROCESS, AUGUST, 2.0),))
    assert _scenario(repository, clone.equipment_scenario_id).latest_manual_hash == expected
    (revision,) = repository.list_schedule_revisions(clone.equipment_scenario_id)
    assert revision.manual_hash == expected
    _save(repository, clone.equipment_scenario_id, 4.0)
    assert _rows(repository, clone.equipment_scenario_id) == ((PROCESS, AUGUST, 4.0),)

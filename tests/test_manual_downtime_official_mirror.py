# Purpose: 시나리오를 고르지 않는 옛 길(지금 앱)과 공용 표가 공식 입력 비가동을 비추는지 검증한다.

"""공식 입력 비가동의 옛 길 — 지금 앱(Streamlit)과 앞 판 코드.

- 시나리오를 고르지 않는 `load_manual_downtime` · `save_manual_downtime` 은 **공식** 값을 읽고 쓴다.
- 공용 표(설비 `0032`)는 최신 공식 발행의 값을 비춘다 — 앞 판 코드로 되돌려도 공식 값이 같다.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _scenario,
    _seeded,
    _session,
    _set,
)
from test_manual_downtime_by_scenario import AUGUST, PROCESS, SEPTEMBER, _rows, _save

from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    ManualDowntimeWithheld,
)
from capa_simulation.persistence.manual_downtime_store import read_manual_downtime
from capa_simulation.services.manual_downtime import ManualDowntime, ManualRow


def _mirror(repository: DuckDBEquipmentRepository) -> ManualDowntime:
    """앞 판 코드가 읽는 값 — 공용 표 그대로."""
    with duckdb.connect(str(repository.database_path), read_only=True) as connection:
        return read_manual_downtime(connection)


def _old_save(
    repository: DuckDBEquipmentRepository, units: float, *, version: int | None, note: str = ""
) -> int | None:
    return repository.save_manual_downtime(
        {(PROCESS, AUGUST): units},
        processes=[PROCESS],
        months=[AUGUST],
        expected_version=version,
        saved_by="담당 A",
        note=note,
    )


def test_the_old_way_saves_a_new_official_revision(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)

    assert _old_save(repository, 2.0, version=0, note="PM") == 1

    release = repository.latest_equipment_release()
    newest = repository.list_schedule_revisions(OPERATIONS)[0]
    assert release is not None and release.release_no == 2
    assert release.schedule_revision_id == newest.schedule_revision_id
    assert (newest.origin, newest.saved_by, newest.note) == ("manual", "담당 A", "PM")
    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0),)
    profile = repository.load_manual_downtime()
    assert (profile.version, profile.rows) == (1, ((PROCESS, AUGUST, 2.0),))
    assert (profile.saved_by, profile.note) == ("담당 A", "PM")
    assert [save.version for save in repository.load_manual_downtime_saves()] == [1]
    # 겹친 저장은 지금처럼 version 으로 가른다 — 새 화면이 저장한 것도 같다.
    _save(repository, OPERATIONS, 3.0, month=SEPTEMBER)
    with pytest.raises(ProfileVersionConflict):
        _old_save(repository, 5.0, version=1)
    assert _old_save(repository, 2.0, version=2) is None


def test_the_shared_table_mirrors_whatever_is_official(tmp_path: Path) -> None:
    """공식 값이 바뀌는 길마다 — 새 화면 저장 · 다른 시나리오를 공식으로 · 되돌리기."""
    repository = _seeded(tmp_path)
    first = _save(repository, OPERATIONS, 2.0, saved_by="담당 A", note="PM").schedule
    assert _mirror(repository).rows == ((PROCESS, AUGUST, 2.0),)
    assert (_mirror(repository).saved_by, _mirror(repository).note) == ("담당 A", "PM")
    clone = _clone(repository, "셋업 가속안")
    changed = _save(repository, clone.equipment_scenario_id, 4.0)
    # 가정 시나리오의 저장은 공식을 바꾸지 않는다.
    assert _mirror(repository).version == 1
    assert repository.load_manual_downtime().rows == ((PROCESS, AUGUST, 2.0),)

    repository.publish_equipment_release(
        changed.schedule.schedule_revision_id,
        released_by="담당 B",
        note=None,
        expected_latest_release_no=2,
    )

    mirrored = _mirror(repository)
    assert (mirrored.version, mirrored.rows) == (2, ((PROCESS, AUGUST, 4.0),))
    assert (mirrored.saved_by, mirrored.note) == ("담당 B", "공식 v3 — 「셋업 가속안」 r2")
    assert repository.load_manual_downtime() == mirrored
    # 같은 값의 리비전을 공식으로 지정하면 version 이 그대로다.
    repository.publish_equipment_release(
        first.schedule_revision_id,
        released_by=None,
        note=None,
        expected_latest_release_no=3,
    )
    assert _mirror(repository).version == 3
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"))
    )
    assert _mirror(repository).version == 3


def test_the_old_way_stops_when_the_value_would_not_become_official(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"),
            publish_official=False,
        )
    )

    with pytest.raises(ManualDowntimeWithheld, match="「운영 일정」 r2가 아직 공식이 아니라"):
        _old_save(repository, 2.0, version=0)

    assert _scenario(repository, OPERATIONS).revision_count == 2
    assert _mirror(repository).version == 0


def test_values_the_older_code_wrote_while_rolled_back_do_not_come_back(tmp_path: Path) -> None:
    """앞 판으로 되돌린 동안 공용 표에 고친 값은 다시 올린 뒤 공식 값이 아니고, 다음 공식 발행이
    공용 표를 공식 값으로 다시 맞춘다."""
    repository = _seeded(tmp_path)
    _save(repository, OPERATIONS, 2.0)
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute("UPDATE equipment_ops.manual_downtime SET units = 9.0")
        connection.execute("UPDATE equipment_ops.manual_downtime_profile SET version = 7")
    official: tuple[ManualRow, ...] = ((PROCESS, AUGUST, 2.0),)
    assert _mirror(repository).rows == ((PROCESS, AUGUST, 9.0),)
    assert (repository.load_manual_downtime().version, repository.load_manual_downtime().rows) == (
        7,
        official,
    )

    _save(repository, OPERATIONS, 1.0, month=SEPTEMBER)

    expected = (*official, (PROCESS, SEPTEMBER, 1.0))
    assert (_mirror(repository).version, _mirror(repository).rows) == (8, expected)


def test_a_database_without_a_schedule_keeps_the_value_until_the_first_save(tmp_path: Path) -> None:
    """일정 리비전이 없는 DB — 공용 표에만 쓰고, 첫 설비 저장의 리비전이 그 값을 싣고 태어난다."""
    from test_equipment_availability import _baseline, _downtime, _equipment

    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    repository.initialize()
    assert _old_save(repository, 2.0, version=0) == 1

    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")

    assert _rows(repository, OPERATIONS) == ((PROCESS, AUGUST, 2.0),)
    assert repository.load_manual_downtime().version == 1

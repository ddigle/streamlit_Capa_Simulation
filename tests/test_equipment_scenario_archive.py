# Purpose: 보관한 설비 시나리오가 다른 쓰기에 끼지 않는지와 보관 · 되살리기 · 영구 삭제를 지킨다.

"""설비 시나리오 보관 · 되살리기 · 영구 삭제(`DuckDBEquipmentRepository`).

- 보관한 시나리오는 쓰기의 대상이 되지 않는다 — 저장 · 되돌리기 · 이름 · 리비전명 · 배치 차이
  지우기 · 공식 지정 · 입력 비가동을 모두 거절한다. 다른 시나리오의 저장에도 끼지 않는다 — 함께
  넣기를 받지 않고 교차 검증을 막지 않는다(보관본 하나가 모두의 저장을 막지 않게).
- 이름은 보관한 동안에도 그 시나리오의 것이다.
- **보관** — 목록과 고르기에서 빠진다. 지금 공식은 보관하지 않는다.
- **되살리기** — 보관한 사이 지키지 않은 것(공통 대장과 합쳐지는가 · 가정 배치 요소가 층 캔버스
  안인가)을 먼저 보고, 맞지 않으면 되살리지 않고 까닭을 낸다.
- **영구 삭제** — 보관본만, 이름을 그대로 적어야 지운다. 미리 보인 양이 곧 지운 양이고 남은
  시나리오의 값은 그대로다.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pytest
from test_equipment_layout_overlay_repository import FLOOR, _floor_base, _mark, _moved
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _scenario,
    _seeded,
    _session,
    _set,
    _value,
    _with_downtime,
    _with_unit,
)

from capa_simulation.persistence import equipment_scenario_store, sync_state
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentScenarioExtent,
    EquipmentScenarioGuardError,
    EquipmentScenarioIncompatible,
)


def _mark_archived(repository: DuckDBEquipmentRepository, scenario_id: str) -> None:
    """DB 의 상태 칸만 바꾼다 — 보관이 만드는 DB 모양이다(저장소 함수의 규칙과 따로 본다)."""
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_scenario SET status = 'ARCHIVED' "
            "WHERE equipment_scenario_id = ?",
            [scenario_id],
        )


def _archived(tmp_path: Path) -> tuple[DuckDBEquipmentRepository, str]:
    """「운영 일정」(공식)과, 두 리비전을 쌓고 보관한 「셋업 실무」."""
    repository = _seeded(tmp_path)
    setup = _clone(repository).equipment_scenario_id
    session = _session(repository, setup)
    repository.save_equipment(
        _request(
            session, setup, equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-09-04")
        )
    )
    _mark_archived(repository, setup)
    return repository, setup


# ── 보관한 시나리오에는 쓰지 않는다 ───────────────────────────────────────────────────


def _save_schedule(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    session = _session(repository, scenario_id)
    return repository.save_equipment(
        _request(
            session,
            scenario_id,
            equipment=_set(session.equipment, "EQ-02", "Qual일정", "2026-10-01"),
        )
    )


def _restore_first(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    latest, first = repository.list_schedule_revisions(scenario_id)
    common = repository.latest_revision_id()
    assert common is not None
    return repository.restore_schedule_revision(
        first.schedule_revision_id,
        expected_common_revision_id=common,
        expected_latest_schedule_revision_id=latest.schedule_revision_id,
    )


def _name_revision(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    latest = repository.list_schedule_revisions(scenario_id)[0]
    return repository.rename_schedule_revision(
        latest.schedule_revision_id, name="새 이름", expected_name=None
    )


def _rename(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    return repository.rename_equipment_scenario(
        scenario_id, name="새 이름", expected_name="셋업 실무"
    )


def _clear_layout(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    return repository.clear_layout_overlay(
        scenario_id,
        expected_latest_schedule_revision_id=_scenario(
            repository, scenario_id
        ).latest_schedule_revision_id,
    )


def _publish(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    latest = _scenario(repository, scenario_id).latest_schedule_revision_id
    assert latest is not None
    return repository.publish_equipment_release(
        latest, released_by=None, note=None, expected_latest_release_no=1
    )


def _save_manual(repository: DuckDBEquipmentRepository, scenario_id: str) -> Any:
    return repository.save_schedule_manual_downtime(
        scenario_id, {("P-A", 202608): 1.0}, processes=["P-A"], months=[202608], expected_hash=None
    )


@pytest.mark.parametrize(
    "write",
    [
        _save_schedule,
        _restore_first,
        _name_revision,
        _rename,
        _clear_layout,
        _publish,
        _save_manual,
    ],
)
def test_an_archived_scenario_takes_no_write(
    tmp_path: Path, write: Callable[[DuckDBEquipmentRepository, str], Any]
) -> None:
    repository, setup = _archived(tmp_path)

    with pytest.raises(ValueError, match="「셋업 실무」는 보관한 설비 시나리오라"):
        write(repository, setup)

    kept = _scenario(repository, setup)
    assert (kept.scenario_name, kept.revision_count) == ("셋업 실무", 2)
    release = repository.latest_equipment_release()
    assert release is not None and release.equipment_scenario_id == OPERATIONS


def test_the_name_of_an_archived_scenario_stays_taken(tmp_path: Path) -> None:
    repository, _setup = _archived(tmp_path)

    with pytest.raises(ValueError, match="보관본 포함"):
        _clone(repository, " 셋업 실무 ")


# ── 보관한 시나리오는 남의 저장에 끼지 않는다 ─────────────────────────────────────────


def test_new_units_and_downtime_do_not_go_into_an_archived_scenario(tmp_path: Path) -> None:
    repository, setup = _archived(tmp_path)
    session = _session(repository)

    result = repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-NEW", 70),
            downtime=_with_downtime(session.downtime, "EQ-02", "PM", "2026-11-02"),
        )
    )

    assert result.propagated == ()
    assert _scenario(repository, setup).revision_count == 2
    held = _session(repository, setup)
    assert held.unscheduled_units == {"EQ-NEW"}


def test_an_archived_scenario_does_not_block_anyone_elses_common_save(tmp_path: Path) -> None:
    """살아 있는 시나리오라면 막힐 공통 저장(그 시나리오에만 Qual일정이 있는 호기의 Qual상태를
    비움)이 보관한 뒤에는 된다."""
    repository = _seeded(tmp_path)
    setup = _clone(repository).equipment_scenario_id
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-02", "Qual일정", None))
    )
    session = _session(repository)
    blanked = _set(session.equipment, "EQ-02", "Qual상태", None)

    with pytest.raises(EquipmentScenarioGuardError, match="「셋업 실무」 r1"):
        repository.save_equipment(_request(session, equipment=blanked))
    _mark_archived(repository, setup)
    result = repository.save_equipment(_request(session, equipment=blanked))

    assert result.common is not None
    official = repository.load_official_snapshot()
    assert official is not None and not isinstance(_value(official, "EQ-02", "Qual상태"), str)


# ── 보관 ──────────────────────────────────────────────────────────────────────────────


def _setup(repository: DuckDBEquipmentRepository, name: str = "셋업 실무") -> str:
    return _clone(repository, name).equipment_scenario_id


def test_archiving_takes_a_scenario_out_of_the_list_and_keeps_every_row(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    setup = _setup(repository)

    archived = repository.archive_equipment_scenario(setup)

    assert (archived.scenario_name, archived.status) == ("셋업 실무", "ARCHIVED")
    catalog = repository.load_scenario_catalog()
    assert [item.equipment_scenario_id for item in catalog.scenarios] == [OPERATIONS]
    assert [item.equipment_scenario_id for item in catalog.archived] == [setup]
    assert catalog.scenario(setup) is None
    assert catalog.archived_scenario(setup) == archived
    assert len(repository.list_schedule_revisions(setup)) == 1
    with pytest.raises(ValueError, match="이미 보관한"):
        repository.archive_equipment_scenario(setup)


def test_the_cached_list_carries_the_archive_too(tmp_path: Path) -> None:
    """캐시는 모델을 기본형으로 풀어 들고 되짓는다 — 새 칸이 그 길에서 빠지지 않는다."""
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_repository,
        load_equipment_scenario_catalog,
    )

    repository = _seeded(tmp_path)
    repository.archive_equipment_scenario(_setup(repository))
    clear_equipment_repository()
    try:
        cached = load_equipment_scenario_catalog(str(repository.database_path))
    finally:
        clear_equipment_repository()

    assert cached == repository.load_scenario_catalog()
    assert [item.scenario_name for item in cached.archived] == ["셋업 실무"]


def test_the_official_scenario_is_neither_archived_nor_purged(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    _setup(repository)

    with pytest.raises(ValueError, match="「운영 일정」은 지금 공식이라 보관할 수 없습니다"):
        repository.archive_equipment_scenario(OPERATIONS)
    _mark_archived(repository, OPERATIONS)
    with pytest.raises(ValueError, match="「운영 일정」은 지금 공식이라 영구 삭제할 수 없습니다"):
        repository.purge_equipment_scenario(OPERATIONS, typed_name="운영 일정")

    assert _scenario(repository, OPERATIONS).revision_count == 1


def test_without_a_release_the_scenario_read_as_official_is_kept(tmp_path: Path) -> None:
    """발행이 없는 DB 는 「운영 일정」(없으면 목록 첫 시나리오)을 공식으로 본다 — 그것도 지키고,
    보관본은 공식으로 보지 않는다."""
    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    repository.initialize()
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            "INSERT INTO equipment_ops.equipment_scenario "
            "(equipment_scenario_id, scenario_name, list_order) VALUES ('extra', '셋업 실무', 1)"
        )

    with pytest.raises(ValueError, match="지금 공식이라"):
        repository.archive_equipment_scenario(OPERATIONS)
    _mark_archived(repository, OPERATIONS)

    catalog = repository.load_scenario_catalog()
    assert repository.official_scenario_id() == "extra"
    assert catalog.effective_official_scenario_id == "extra"


# ── 되살리기 ──────────────────────────────────────────────────────────────────────────


def test_a_scenario_comes_back_with_the_units_registered_meanwhile_unscheduled(
    tmp_path: Path,
) -> None:
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    repository.archive_equipment_scenario(setup)
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_with_unit(session.equipment, "EQ-NEW", 70))
    )

    restored = repository.unarchive_equipment_scenario(setup)

    assert restored.status == "ACTIVE" and restored.revision_count == 1
    assert repository.load_scenario_catalog().scenario(setup) == restored
    assert _session(repository, setup).unscheduled_units == {"EQ-NEW"}
    with pytest.raises(ValueError, match="보관한 설비 시나리오가 아닙니다"):
        repository.unarchive_equipment_scenario(setup)


def test_a_scenario_that_no_longer_fits_the_unit_ledger_stays_archived(tmp_path: Path) -> None:
    """되살린 시나리오 하나가 모두의 공통 저장을 막지 않게 먼저 합쳐 본다."""
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    repository.archive_equipment_scenario(setup)
    session = _session(repository)
    for column in ("Qual일정", "Qual상태"):
        repository.save_equipment(
            _request(session, equipment=_set(session.equipment, "EQ-02", column, None))
        )
        session = _session(repository)

    with pytest.raises(EquipmentScenarioIncompatible, match="「셋업 실무」 r1.*Qual상태"):
        repository.unarchive_equipment_scenario(setup)

    assert _scenario(repository, setup).status == "ARCHIVED"


def test_a_layout_outside_the_shrunken_canvas_keeps_a_scenario_archived(tmp_path: Path) -> None:
    """보관한 사이 줄인 캔버스 밖에 가정 배치 요소가 있으면 되살리지 않는다 — 되살리면 그 층
    캔버스를 아무도 고칠 수 없다."""
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    session = _session(repository, setup)
    assert session.schedule is not None
    repository.save_equipment(
        _request(
            session,
            setup,
            floor_marks={FLOOR: [_mark("MK-FAR", x=90.0).editor_payload()]},
            floor_layout_bases={
                FLOOR: _floor_base(repository, session.schedule.schedule_revision_id)
            },
        )
    )
    repository.archive_equipment_scenario(setup)
    repository.save_floor_layout_canvas(*FLOOR, 80.0, 60.0)

    with pytest.raises(ValueError, match="「셋업 실무」 의 가정 배치에서 .* 요소 1개가 지금 층"):
        repository.unarchive_equipment_scenario(setup)
    repository.save_floor_layout_canvas(*FLOOR, 95.0, 60.0)

    assert repository.unarchive_equipment_scenario(setup).status == "ACTIVE"


# ── 영구 삭제 ─────────────────────────────────────────────────────────────────────────


def _rows_by_table(repository: DuckDBEquipmentRepository) -> dict[str, int]:
    """설비 DB 표마다의 행 수."""
    with duckdb.connect(str(repository.database_path), read_only=True) as connection:
        names = [
            str(row[0])
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'equipment_ops' AND table_type = 'BASE TABLE'"
            ).fetchall()
        ]
        counts: dict[str, int] = {}
        for name in names:
            row = connection.execute(f"SELECT COUNT(*) FROM equipment_ops.{name}").fetchone()
            assert row is not None
            counts[name] = int(row[0])
    return counts


def _rich_scenario(repository: DuckDBEquipmentRepository) -> str:
    """지울 표마다 행이 있는 시나리오 — 배치 차이 · 입력 비가동 · 예전 공식 지정 이력까지."""
    setup = _setup(repository)
    released = repository.publish_equipment_release(
        _scenario(repository, setup).latest_schedule_revision_id or "",
        released_by=None,
        note=None,
        expected_latest_release_no=1,
    )
    operations = _scenario(repository, OPERATIONS).latest_schedule_revision_id
    assert operations is not None
    repository.publish_equipment_release(
        operations, released_by=None, note=None, expected_latest_release_no=released.release_no
    )
    session = _session(repository, setup)
    assert session.schedule is not None
    repository.save_equipment(
        _request(
            session,
            setup,
            equipment=_moved(session),
            floor_marks={FLOOR: [_mark("MK-NEW").editor_payload()]},
            floor_group_labels={FLOOR: {"APW1": "bottom"}},
            floor_layout_bases={
                FLOOR: _floor_base(repository, session.schedule.schedule_revision_id)
            },
        )
    )
    _save_manual(repository, setup)
    return setup


def test_purging_removes_exactly_what_the_preview_counted(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    keep = _setup(repository, "남길 시나리오")
    before = _rows_by_table(repository)
    kept = _session(repository, keep)
    purged = _rich_scenario(repository)
    full = _rows_by_table(repository)
    repository.archive_equipment_scenario(purged)
    extent = repository.equipment_scenario_extent(purged)

    removed = repository.purge_equipment_scenario(purged, typed_name="셋업 실무", expected=extent)

    after = _rows_by_table(repository)
    assert removed == extent
    # 공식으로 돌려놓은 「운영 일정」 발행 한 줄만 남은 시나리오의 것이다.
    assert after == {**before, "equipment_official_release": 2}
    gone = {name: full[name] - after[name] for name in full if full[name] != after[name]}
    assert gone == {
        "equipment_scenario": 1,
        "equipment_schedule_revision": extent.revisions,
        "equipment_official_release": extent.releases,
        "equipment_schedule_snapshot": extent.schedule_rows,
        "equipment_schedule_downtime_snapshot": extent.downtime_rows,
        "equipment_schedule_layout_unit": extent.layout_units,
        "equipment_schedule_layout_mark": extent.layout_marks,
        "equipment_schedule_layout_label": extent.layout_labels,
        "equipment_schedule_manual_downtime": extent.manual_cells,
    }
    assert min(gone.values()) > 0
    assert _session(repository, keep).token == kept.token
    release = repository.latest_equipment_release()
    assert release is not None and release.equipment_scenario_id == OPERATIONS
    catalog = repository.load_scenario_catalog()
    assert catalog.archived == () and len(catalog.scenarios) == 2
    # 이름이 풀려 같은 이름으로 다시 만든다.
    assert _clone(repository, "셋업 실무").latest_revision_no == 1


def test_every_table_that_names_a_scenario_is_purged_with_it(tmp_path: Path) -> None:
    repository = DuckDBEquipmentRepository(tmp_path / "equipment.duckdb")
    repository.initialize()
    with duckdb.connect(str(repository.database_path), read_only=True) as connection:
        holding = {
            str(row[0])
            for row in connection.execute(
                "SELECT table_name FROM information_schema.columns "
                "WHERE table_schema = 'equipment_ops' AND column_name = 'equipment_scenario_id'"
            ).fetchall()
        }
    assert holding - {"equipment_scenario"} == set(equipment_scenario_store.SCENARIO_OWNED_TABLES)


def test_only_an_archived_scenario_with_its_exact_name_is_purged(tmp_path: Path) -> None:
    repository = _seeded(tmp_path)
    setup = _setup(repository)

    with pytest.raises(ValueError, match="보관한 설비 시나리오만"):
        repository.purge_equipment_scenario(setup, typed_name="셋업 실무")
    repository.archive_equipment_scenario(setup)
    with pytest.raises(ValueError, match="이름을 그대로"):
        repository.purge_equipment_scenario(setup, typed_name="셋업")
    with pytest.raises(ValueError, match="지울 양이 바뀌었습니다"):
        repository.purge_equipment_scenario(
            setup, typed_name="셋업 실무", expected=EquipmentScenarioExtent(revisions=9)
        )

    assert _scenario(repository, setup).revision_count == 1
    repository.purge_equipment_scenario(setup, typed_name=" 셋업 실무 ")
    with pytest.raises(ValueError, match="찾을 수 없습니다"):
        repository.equipment_scenario_extent(setup)


def test_a_migrated_scenario_is_purged_without_the_ledger_it_points_to(tmp_path: Path) -> None:
    """이관 리비전은 옛 공통 표를 가리킬 뿐이다 — 공통 대장의 행은 남는다."""
    from test_equipment_scenario_repository import _migrated

    repository = _migrated(tmp_path)
    setup = _setup(repository)
    latest = _scenario(repository, setup).latest_schedule_revision_id
    assert latest is not None
    repository.publish_equipment_release(
        latest, released_by=None, note=None, expected_latest_release_no=1
    )
    before = _rows_by_table(repository)
    repository.archive_equipment_scenario(OPERATIONS)

    extent = repository.purge_equipment_scenario(OPERATIONS, typed_name="운영 일정")

    assert (extent.revisions, extent.schedule_rows, extent.releases) == (3, 0, 1)
    after = _rows_by_table(repository)
    for table in ("revision", "equipment_master_snapshot", "equipment_snapshot"):
        assert after[table] == before[table]
    assert repository.official_scenario_id() == setup
    assert repository.load_official_snapshot() is not None


def test_a_clone_keeps_the_manual_downtime_it_read_from_the_purged_source(tmp_path: Path) -> None:
    """앞 판이 복제한 시나리오는 제 값을 적지 않고 출처 리비전에서 잇는다 — 출처를 지워도 보이던
    값 그대로다."""
    repository = _seeded(tmp_path)
    source = _setup(repository)
    _save_manual(repository, source)
    latest = _scenario(repository, source).latest_schedule_revision_id
    assert latest is not None
    clone = repository.clone_equipment_scenario(latest, name="이어받은 것", created_by=None)
    clone_revision = clone.latest_schedule_revision_id
    assert clone_revision is not None
    with duckdb.connect(str(repository.database_path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_schedule_revision SET manual_downtime_hash = NULL "
            "WHERE schedule_revision_id = ?",
            [clone_revision],
        )
        connection.execute(
            "DELETE FROM equipment_ops.equipment_schedule_manual_downtime "
            "WHERE schedule_revision_id = ?",
            [clone_revision],
        )
    expected = (("P-A", 202608, 1.0),)
    assert repository.load_schedule_manual_downtime(clone_revision) == expected
    seen = _scenario(repository, clone.equipment_scenario_id).latest_manual_hash
    repository.archive_equipment_scenario(source)

    repository.purge_equipment_scenario(source, typed_name="셋업 실무")

    assert repository.load_schedule_manual_downtime(clone_revision) == expected
    assert _scenario(repository, clone.equipment_scenario_id).latest_manual_hash == seen


def test_a_refused_purge_or_archive_marks_nothing_to_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    calls: list[Path] = []
    monkeypatch.setattr(sync_state, "mark_dirty", calls.append)

    with pytest.raises(ValueError):
        repository.archive_equipment_scenario(OPERATIONS)
    with pytest.raises(ValueError):
        repository.purge_equipment_scenario(setup, typed_name="셋업 실무")
    assert calls == []
    repository.archive_equipment_scenario(setup)
    repository.purge_equipment_scenario(setup, typed_name="셋업 실무")
    assert len(calls) == 2


# ── 지금 앱의 세션 ────────────────────────────────────────────────────────────────────


def test_a_current_app_session_on_an_archived_scenario_opens_the_official_one(
    tmp_path: Path,
) -> None:
    from test_equipment_scenario_session import _app, _seen, _select

    from capa_simulation.persistence.equipment_cache import clear_equipment_repository

    clear_equipment_repository()
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    app = _app(repository)
    _select(app, setup, _scenario(repository, setup).latest_schedule_revision_id)
    assert _seen(app.run())["scenario"] == setup
    repository.archive_equipment_scenario(setup)
    clear_equipment_repository()

    seen = _seen(app.run())

    assert seen["scenario"] == OPERATIONS and seen["official_pair"]
    clear_equipment_repository()


def test_the_value_frames_stay_comparable(tmp_path: Path) -> None:
    """보관 → 되살리기는 내용을 건드리지 않는다."""
    repository = _seeded(tmp_path)
    setup = _setup(repository)
    before = _session(repository, setup)
    repository.archive_equipment_scenario(setup)
    repository.unarchive_equipment_scenario(setup)
    after = _session(repository, setup)
    pd.testing.assert_frame_equal(after.equipment, before.equipment)
    assert after.token == before.token

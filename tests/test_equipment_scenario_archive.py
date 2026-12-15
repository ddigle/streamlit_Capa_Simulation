# Purpose: 보관한 설비 시나리오가 다른 쓰기에 끼지 않는지와 보관 · 되살리기 · 영구 삭제를 지킨다.

"""설비 시나리오 보관 · 되살리기 · 영구 삭제(`DuckDBEquipmentRepository`).

- 보관한 시나리오는 쓰기의 대상이 되지 않는다 — 저장 · 되돌리기 · 리비전명 · 배치 차이 지우기 ·
  공식 지정 · 입력 비가동을 모두 거절한다. 다른 시나리오의 저장에도 끼지 않는다 — 함께 넣기를 받지
  않고 교차 검증을 막지 않는다(보관본 하나가 모두의 저장을 막지 않게).
- 이름은 보관한 동안에도 그 시나리오의 것이다.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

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
    _value,
    _with_downtime,
    _with_unit,
)

from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentScenarioGuardError,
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
    [_save_schedule, _restore_first, _name_revision, _clear_layout, _publish, _save_manual],
)
def test_an_archived_scenario_takes_no_write(
    tmp_path: Path, write: Callable[[DuckDBEquipmentRepository, str], Any]
) -> None:
    repository, setup = _archived(tmp_path)

    with pytest.raises(ValueError, match="「셋업 실무」는 보관한 설비 시나리오라"):
        write(repository, setup)

    assert _scenario(repository, setup).revision_count == 2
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

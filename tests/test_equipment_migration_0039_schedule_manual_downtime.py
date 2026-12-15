# Purpose: 설비 DB 0039 이관이 공용 입력 비가동을 모든 일정 리비전에 복사하고 수를 지키는지 본다.

"""설비 DB 마이그레이션 `0039_schedule_manual_downtime`.

0037 까지의 DB 에서 입력 비가동은 공용 값 하나다. 0039 는 그 값을 **모든** 설비 시나리오의 **모든**
일정 리비전에 복사한다(이관 리비전 · 보관 시나리오 포함) — 그래서 이관 앞뒤로 어느 (시나리오,
리비전) 쌍의 가용대수도 바뀌지 않는다. 다른 표의 행은 그대로다.

`rewind_0039` 는 지금 코드로 지은 DB 를 0037 DB 로 되돌린다 — 시나리오 여럿 · 출처 여럿이 든 0037 DB
를 옛 코드 없이 얻는 길이다.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_migration_0027_scenarios import LEGACY_REVISIONS, build_legacy_database
from test_equipment_migration_0029_floor_state import _apply_through, _table_counts
from test_required_shortening import _cutoff

from capa_simulation.persistence import equipment_scenario_store
from capa_simulation.persistence._sql_helpers import copy_database
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository, read_merged
from capa_simulation.persistence.manual_downtime_store import (
    manual_source_revision,
    read_manual_downtime,
    read_schedule_manual,
)
from capa_simulation.services.equipment_availability import build_equipment_lifecycle_spans
from capa_simulation.services.manual_downtime import (
    EMPTY_MANUAL_HASH,
    ManualRow,
    apply_manual_downtime,
    manual_downtime_hash,
)
from capa_simulation.services.monthly_equipment_availability import (
    build_monthly_equipment_availability,
)
from capa_simulation.services.securement_cross_check import dynamic_available_equipment

MIGRATION_VERSION = 39
TABLE = "equipment_schedule_manual_downtime"
SHARED: tuple[ManualRow, ...] = (
    ("Process-A", 202608, 0.5),
    ("Process-A", 202609, 1.25),
    ("공정 나", 202612, 16.0),
)


def rewind_0039(path: Path) -> None:
    """지금 코드로 지은 DB 를 0037 DB 로 되돌린다 — 0039 가 만든 표 · 칸 · 적용 기록을 걷는다."""
    with duckdb.connect(str(path)) as connection:
        connection.execute(f"DROP TABLE equipment_ops.{TABLE}")
        for column in ("manual_downtime_hash", "manual_downtime_shared_version"):
            connection.execute(
                f"ALTER TABLE equipment_ops.equipment_schedule_revision DROP COLUMN {column}"
            )
        connection.execute(
            "DELETE FROM equipment_meta.schema_migration WHERE version = ?", [MIGRATION_VERSION]
        )


def put_shared(path: Path, rows: tuple[ManualRow, ...] = SHARED, *, version: int = 3) -> None:
    """0037 코드의 공용 저장이 남긴 꼴 — 머리 · 칸."""
    with duckdb.connect(str(path)) as connection:
        for table in ("manual_downtime", "manual_downtime_profile"):
            connection.execute(f"DELETE FROM equipment_ops.{table}")
        connection.execute(
            "INSERT INTO equipment_ops.manual_downtime_profile (profile_id, version, saved_by) "
            "VALUES (1, ?, '담당 A')",
            [version],
        )
        connection.executemany(
            "INSERT INTO equipment_ops.manual_downtime (process_name, production_month, units) "
            "VALUES (?, ?, ?)",
            [list(row) for row in rows],
        )


def _scenario_database(path: Path) -> DuckDBEquipmentRepository:
    """설비 시나리오 셋 · 리비전 여섯 — 공식(저장 둘) · 가정(복제 + 되돌리기) · 보관한 가정."""
    repository = DuckDBEquipmentRepository(path)
    repository.initialize()
    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")
    first = repository.list_schedule_revisions("operations")[0].schedule_revision_id
    moved = _equipment()
    moved["Qual일정"] = "2026-08-20"
    repository.save_snapshot(_baseline(), moved, _downtime(), note="미룸")
    for name in ("셋업 가속안", "보관안"):
        repository.clone_equipment_scenario(first, name=name, created_by=None)
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "UPDATE equipment_ops.equipment_scenario SET status = 'ARCHIVED' "
            "WHERE scenario_name = '보관안'"
        )
    return repository


def _pairs(path: Path) -> list[tuple[str, str]]:
    with duckdb.connect(str(path), read_only=True) as connection:
        return [
            (str(scenario), str(revision))
            for scenario, revision in connection.execute(
                "SELECT equipment_scenario_id, schedule_revision_id "
                "FROM equipment_ops.equipment_schedule_revision "
                "ORDER BY equipment_scenario_id, revision_no"
            ).fetchall()
        ]


def _available(
    repository: DuckDBEquipmentRepository, schedule_id: str, rows: tuple[ManualRow, ...]
) -> pd.DataFrame:
    """그 리비전의 달마다 가용대수에서 입력 비가동을 뺀 것 — 공정 Capa 상세 ③ 의 식."""
    common = repository.latest_revision_id()
    assert common is not None
    baseline, equipment, downtime = repository.load_merged_snapshot(
        common, schedule_id
    ).calculation_frames()
    cutoff = _cutoff(0, "Process-A")
    spans = build_equipment_lifecycle_spans(
        equipment,
        downtime,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        with_unit_share=True,
    )
    monthly = build_monthly_equipment_availability(
        spans, baseline, cutoff, (202608, 202609, 202610)
    )
    adjusted, _ = apply_manual_downtime(dynamic_available_equipment(monthly), rows)
    return adjusted


def test_a_new_database_gets_the_empty_table_and_the_two_revision_columns(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    assert DuckDBEquipmentRepository(path).initialize()[-1] == MIGRATION_VERSION

    assert _table_counts(path)[TABLE] == 0
    assert TABLE in equipment_scenario_store.SCHEDULE_REVISION_OWNED_TABLES
    insert = (
        f"INSERT INTO equipment_ops.{TABLE} "
        "(schedule_revision_id, process_name, production_month, units) VALUES (?, ?, ?, ?)"
    )
    with duckdb.connect(str(path)) as connection:
        keys = connection.execute(
            "SELECT constraint_type, constraint_column_names FROM duckdb_constraints() "
            "WHERE schema_name = 'equipment_ops' AND table_name = ? "
            "AND constraint_type IN ('PRIMARY KEY', 'UNIQUE', 'FOREIGN KEY')",
            [TABLE],
        ).fetchall()
        assert keys == [
            ("PRIMARY KEY", ["schedule_revision_id", "process_name", "production_month"])
        ]
        columns = [
            str(row[0])
            for row in connection.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = "
                "'equipment_ops' AND table_name = 'equipment_schedule_revision' "
                "ORDER BY ordinal_position"
            ).fetchall()
        ]
        assert columns[-2:] == ["manual_downtime_hash", "manual_downtime_shared_version"]
        connection.execute(insert, ["r", "Final Test", 202607, 1.5])
        for bad in (
            ["r", "Final Test", 202607, 2.0],
            ["r", "Final Test", 202608, 0.0],
            ["r", "", 202608, 1.0],
            ["r", "Final Test", 202613, 1.0],
        ):
            with pytest.raises(duckdb.ConstraintException):
                connection.execute(insert, bad)


def test_a_legacy_database_copies_the_shared_cells_to_every_revision(tmp_path: Path) -> None:
    path = tmp_path / "legacy.duckdb"
    build_legacy_database(path)
    _apply_through(path, 37)
    put_shared(path)
    before = _table_counts(path)
    assert TABLE not in before

    assert DuckDBEquipmentRepository(path).initialize() == (MIGRATION_VERSION,)

    after = _table_counts(path)
    assert after.pop(TABLE) == len(LEGACY_REVISIONS) * len(SHARED)
    assert after == before
    with duckdb.connect(str(path), read_only=True) as connection:
        # 이관 SQL 의 지문이 파이썬 식과 같다 — 새로 쓴 리비전과 이관한 리비전이 값으로 견줘진다.
        assert connection.execute(
            "SELECT DISTINCT manual_downtime_hash, manual_downtime_shared_version "
            "FROM equipment_ops.equipment_schedule_revision"
        ).fetchall() == [(manual_downtime_hash(SHARED), 3)]
        for revision_id in LEGACY_REVISIONS:
            assert read_schedule_manual(connection, f"legacy-{revision_id}") == SHARED
            # 이관 리비전의 일정은 옛 표에서 그대로 읽힌다.
            assert read_merged(connection, revision_id, f"legacy-{revision_id}").equipment.shape[0]
    assert DuckDBEquipmentRepository(path).initialize() == ()


def test_every_scenario_and_revision_counts_the_same_before_and_after(tmp_path: Path) -> None:
    """받아들임 조건 — 이관 앞뒤로 모든 (시나리오, 리비전) 쌍의 입력 비가동 칸과 가용대수가 같다."""
    path = tmp_path / "equipment.duckdb"
    repository = _scenario_database(path)
    rewind_0039(path)
    put_shared(path)
    pairs = _pairs(path)
    assert len({scenario for scenario, _ in pairs}) == 3 and len(pairs) == 4
    with duckdb.connect(str(path), read_only=True) as connection:
        shared = tuple(
            (str(process), int(month), float(units))
            for process, month, units in connection.execute(
                "SELECT process_name, production_month, units FROM equipment_ops.manual_downtime "
                "ORDER BY process_name, production_month"
            ).fetchall()
        )
    repository.initialize()
    expected = {pair: _available(repository, pair[1], shared) for pair in pairs}
    # 입력이 실제로 걸리는 달이 있어야 견줌이 뜻이 있다.
    assert any(
        not frame.equals(_available(repository, pair[1], ())) for pair, frame in expected.items()
    )

    with duckdb.connect(str(path), read_only=True) as connection:
        stored = {pair: read_schedule_manual(connection, pair[1]) for pair in pairs}

    assert set(stored.values()) == {shared}
    for pair in pairs:
        assert_frame_equal(_available(repository, pair[1], stored[pair]), expected[pair])
    assert _table_counts(path)[TABLE] == len(pairs) * len(shared)


def test_a_database_that_never_saved_the_input_migrates_to_the_empty_set(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    repository = _scenario_database(path)
    rewind_0039(path)

    assert repository.initialize() == (MIGRATION_VERSION,)

    assert _table_counts(path)[TABLE] == 0
    with duckdb.connect(str(path), read_only=True) as connection:
        assert connection.execute(
            "SELECT DISTINCT manual_downtime_hash, manual_downtime_shared_version "
            "FROM equipment_ops.equipment_schedule_revision"
        ).fetchall() == [(EMPTY_MANUAL_HASH, 0)]


# 파이썬 `str.strip()` 이 떼는 글자 모두 — 앞 판은 공용 표의 공정 이름을 이것으로 다듬어 읽었다.
BLANKS = "".join(chr(code) for code in range(0x110000) if chr(code).isspace())
BLANK_ONLY = " \t\u3000"
HAND_WRITTEN: tuple[ManualRow, ...] = (
    (" Process-A", 202608, 0.25),
    ("Process-A", 202608, 0.5),
    (f"{BLANKS}Process-A{BLANKS}", 202609, 1.25),
    ("공정 나\u3000", 202612, 1.2345674),
    ("공정 다", 202610, 0.0000001),
    (BLANK_ONLY, 202608, 3.0),
    ("공정 라", 202611, 0.0),
)
CLEANED: tuple[ManualRow, ...] = (
    ("Process-A", 202608, 0.75),
    ("Process-A", 202609, 1.25),
    ("공정 나", 202612, 1.234567),
)


def test_hand_written_shared_rows_are_cleaned_as_the_older_code_read_them(tmp_path: Path) -> None:
    """앱이 쓰지 않은 공용 행 — 앞 판이 읽던 대로 이름 앞뒤 빈칸을 떼고 빈 이름을 버린다. 떼면
    겹치는 이름은 앞 판이 두 줄을 모두 뺐으므로 더한다. 값은 저장 자리(소수 여섯째)로 맞추고 0 이
    되는 칸은 두지 않는다. 이관한 지문이 파이썬 식과 같아 첫 저장이 겹침으로 거절되지 않는다."""
    path = tmp_path / "equipment.duckdb"
    repository = _scenario_database(path)
    rewind_0039(path)
    put_shared(path, HAND_WRITTEN)
    with duckdb.connect(str(path), read_only=True) as connection:
        older = read_manual_downtime(connection).rows
    assert older != CLEANED

    assert repository.initialize() == (MIGRATION_VERSION,)

    with duckdb.connect(str(path), read_only=True) as connection:
        stored = {read_schedule_manual(connection, revision) for _, revision in _pairs(path)}
        hashes = connection.execute(
            "SELECT DISTINCT manual_downtime_hash FROM equipment_ops.equipment_schedule_revision"
        ).fetchall()
    assert stored == {CLEANED}
    assert hashes == [(manual_downtime_hash(CLEANED),)]
    for _, revision in _pairs(path):
        assert_frame_equal(
            _available(repository, revision, CLEANED), _available(repository, revision, older)
        )


def test_a_revision_written_by_older_code_inherits_the_value_before_it(tmp_path: Path) -> None:
    """앞 판으로 되돌린 동안 쓴 리비전은 지문이 NULL 이고 칸이 없다 — 값이 0 이 된 것이 아니라 그 앞
    리비전의 값을 잇는다. 그 리비전에서 복제한 시나리오도 같다."""
    path = tmp_path / "equipment.duckdb"
    repository = _scenario_database(path)
    rewind_0039(path)
    put_shared(path)
    repository.initialize()
    latest = repository.list_schedule_revisions("operations")[0]
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO equipment_ops.equipment_schedule_revision (schedule_revision_id, "
            "equipment_scenario_id, revision_no, origin) VALUES ('old', 'operations', ?, 'save')",
            [latest.revision_no + 1],
        )
        connection.execute(
            "INSERT INTO equipment_ops.equipment_scenario (equipment_scenario_id, scenario_name, "
            "source_schedule_revision_id) VALUES ('copied', '되돌린 동안 복제', 'old')"
        )
        connection.execute(
            "INSERT INTO equipment_ops.equipment_schedule_revision (schedule_revision_id, "
            "equipment_scenario_id, revision_no, origin) VALUES ('copied-1', 'copied', 1, 'clone')"
        )
        assert manual_source_revision(connection, "old") == latest.schedule_revision_id
        assert manual_source_revision(connection, "copied-1") == latest.schedule_revision_id
        assert read_schedule_manual(connection, "old") == SHARED
        assert read_schedule_manual(connection, "copied-1") == SHARED


def test_copy_database_carries_the_table(tmp_path: Path) -> None:
    path = tmp_path / "equipment.duckdb"
    repository = _scenario_database(path)
    rewind_0039(path)
    put_shared(path)
    repository.initialize()
    target = tmp_path / "copied.duckdb"
    with duckdb.connect(":memory:") as connection:
        connection.execute(f"ATTACH '{path}' AS source_db (READ_ONLY)")
        connection.execute(f"ATTACH '{target}' AS target_db")
        copy_database(connection, "source_db", "target_db")
        rows = [
            connection.execute(
                f"SELECT * FROM {name}.equipment_ops.{TABLE} ORDER BY ALL"
            ).fetchall()
            for name in ("source_db", "target_db")
        ]
    assert rows[0] == rows[1] and len(rows[0]) == 4 * len(SHARED)

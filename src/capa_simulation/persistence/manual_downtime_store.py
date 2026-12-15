# Purpose: 일정 리비전이 든 입력 비가동(설비 0039)과 공용 표(0032)의 머리·칸·이력을 읽고 쓰는 SQL.

"""입력 비가동 대수의 SQL.

연결은 부르는 쪽(`DuckDBEquipmentRepository`)이 열고 쓰기는 그 쓰기 트랜잭션 안에서만 부른다
(`floor_state_store.py` 와 같은 꼴). 모델과 값 규칙은 `services/manual_downtime.py` 다.

**일정 리비전이 든 값**(설비 `0039`)은 넣기만 한다 — 리비전 내용은 고치지 않는다. 지문
(`manual_downtime_hash`)이 NULL 인 리비전은 0039 를 모르는 코드(앞 판으로 되돌린 동안)가 쓴 것이라
값이 없다는 뜻이 아니다 — 같은 설비 시나리오의 가장 가까운 앞 리비전, 없으면 복제 출처, 그것도
없으면 공용 표의 값을 잇는다(`manual_source_revision`). 그 출처 시나리오를 영구 삭제할 때만 이어
읽던 값을 그 리비전에 적어 둔다(`settle_inherited_manual` — 보이는 값은 그대로다).

**공용 표**(0032) 쓰기는 **바뀐 칸만** 고친다 — 비운 칸은 DELETE, 값만 바꾼 칸은 키 아닌 칸 UPDATE,
새 칸은 INSERT 다. 칸마다 셋 가운데 하나만 내므로 한 트랜잭션에서 같은 키(공정, 달)를 지웠다 다시
넣지 않는다(0032 의 PK). 저장마다 이력 한 행을 더한다.
"""

from __future__ import annotations

import duckdb
import pandas as pd

from capa_simulation.persistence._sql_helpers import insert_by_name
from capa_simulation.services.manual_downtime import (
    EMPTY_MANUAL_HASH,
    ManualDowntime,
    ManualDowntimeChange,
    ManualDowntimeSave,
    ManualRow,
    changed_cell_count,
    manual_downtime_hash,
)

__all__ = [
    "insert_schedule_manual",
    "manual_source_revision",
    "read_manual_changes",
    "read_manual_downtime",
    "read_manual_downtime_saves",
    "read_schedule_manual",
    "settle_inherited_manual",
    "write_manual_downtime",
]


def manual_source_revision(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str
) -> str | None:
    """그 일정 리비전의 입력 비가동을 실제로 든 리비전 — 지문이 있으면 자기 자신이다.

    지문이 NULL 이면 같은 시나리오에서 번호가 더 작은 것 가운데 지문이 있는 가장 큰 번호, 없으면 그
    시나리오를 복제한 출처 리비전에서 같은 차례로 찾는다. 끝까지 없으면(없는 리비전 포함) None —
    부르는 쪽이 공용 표를 읽는다."""
    current: str | None = schedule_revision_id
    seen: set[str] = set()
    while current is not None and current not in seen:
        seen.add(current)
        row = connection.execute(
            """
            SELECT (
                SELECT p.schedule_revision_id
                FROM equipment_ops.equipment_schedule_revision p
                WHERE p.equipment_scenario_id = s.equipment_scenario_id
                  AND p.revision_no <= s.revision_no
                  AND p.manual_downtime_hash IS NOT NULL
                ORDER BY p.revision_no DESC LIMIT 1
            ), (
                SELECT c.source_schedule_revision_id
                FROM equipment_ops.equipment_scenario c
                WHERE c.equipment_scenario_id = s.equipment_scenario_id
            )
            FROM equipment_ops.equipment_schedule_revision s
            WHERE s.schedule_revision_id = ?
            """,
            [current],
        ).fetchone()
        if row is None:
            return None
        if row[0] is not None:
            return str(row[0])
        current = str(row[1]) if row[1] is not None else None
    return None


def read_schedule_manual(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str | None
) -> tuple[ManualRow, ...]:
    """일정 리비전 하나의 입력 비가동 칸, (공정, 달) 차례. 일정 리비전이 없는 DB(None)와 값을 이을
    리비전이 없는 리비전은 공용 표(0032)의 칸이다 — 첫 리비전이 그 값을 싣고 태어난다."""
    source = (
        manual_source_revision(connection, schedule_revision_id)
        if schedule_revision_id is not None
        else None
    )
    if source is None:
        return read_manual_downtime(connection).rows
    rows = connection.execute(
        """
        SELECT process_name, production_month, units
        FROM equipment_ops.equipment_schedule_manual_downtime
        WHERE schedule_revision_id = ?
        ORDER BY process_name, production_month
        """,
        [source],
    ).fetchall()
    return tuple((str(process), int(month), float(units)) for process, month, units in rows)


def insert_schedule_manual(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str, rows: tuple[ManualRow, ...]
) -> None:
    """새 일정 리비전의 입력 비가동 칸을 넣는다(넣기만 — 지문은 리비전 머리를 넣는 쪽이 적는다)."""
    if not rows:
        return
    insert_by_name(
        connection,
        schema="equipment_ops",
        table_name="equipment_schedule_manual_downtime",
        frame=pd.DataFrame(
            {
                "schedule_revision_id": [schedule_revision_id] * len(rows),
                "process_name": [process for process, _, _ in rows],
                "production_month": pd.Series([month for _, month, _ in rows], dtype="int64"),
                "units": pd.Series([units for _, _, units in rows], dtype="float64"),
            }
        ),
    )


def settle_inherited_manual(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str
) -> int:
    """지울 설비 시나리오의 리비전에서 입력 비가동을 이어 읽는 복제본의 첫 리비전에 그 값과 지문을
    적고, 그런 복제본 수를 돌려준다.

    지문이 NULL 인 첫 리비전(앞 판이 복제한 시나리오)은 값이 출처 리비전에 있다 — 그대로 지우면 그
    복제본의 값이 말없이 공용 표 값으로 바뀐다. 적는 값은 지금 읽히는 값이라 그 리비전의 내용은
    그대로이고(리비전 id 를 키로 든 캐시도 맞는다), 뒤 리비전은 첫 리비전에서 잇는다."""
    first_revisions = connection.execute(
        """
        SELECT r.schedule_revision_id
        FROM equipment_ops.equipment_scenario c
        JOIN equipment_ops.equipment_schedule_revision r
          ON r.equipment_scenario_id = c.equipment_scenario_id
        JOIN equipment_ops.equipment_schedule_revision s
          ON s.schedule_revision_id = c.source_schedule_revision_id
        WHERE s.equipment_scenario_id = ? AND c.equipment_scenario_id <> ?
        QUALIFY row_number() OVER (
            PARTITION BY c.equipment_scenario_id ORDER BY r.revision_no
        ) = 1
        """,
        [equipment_scenario_id, equipment_scenario_id],
    ).fetchall()
    settled = 0
    for (revision_id,) in first_revisions:
        source = manual_source_revision(connection, str(revision_id))
        if source is None or source == str(revision_id):
            continue
        rows = read_schedule_manual(connection, str(revision_id))
        insert_schedule_manual(connection, str(revision_id), rows)
        connection.execute(
            """
            UPDATE equipment_ops.equipment_schedule_revision
            SET manual_downtime_hash = ?
            WHERE schedule_revision_id = ? AND manual_downtime_hash IS NULL
            """,
            [manual_downtime_hash(rows), str(revision_id)],
        )
        settled += 1
    return settled


def read_manual_downtime(connection: duckdb.DuckDBPyConnection) -> ManualDowntime:
    """머리와 칸. 머리가 없으면 version 0 이다 — 머리 없이 칸만 있는 DB(손으로 넣은 행)도 version 0
    으로 읽고 칸은 그대로 싣는다. 0 이하·빈 공정 칸은 버린다(셀 것이 없다)."""
    header = connection.execute(
        """
        SELECT version, saved_by, note, updated_at
        FROM equipment_ops.manual_downtime_profile
        WHERE profile_id = 1
        """
    ).fetchone()
    rows = connection.execute(
        """
        SELECT process_name, production_month, units
        FROM equipment_ops.manual_downtime
        ORDER BY process_name, production_month
        """
    ).fetchall()
    cells = tuple(
        (str(process).strip(), int(month), float(units))
        for process, month, units in rows
        if str(process).strip() and units is not None and float(units) > 0
    )
    if header is None:
        return ManualDowntime(rows=cells)
    return ManualDowntime(
        rows=cells,
        version=int(header[0]),
        saved_by=str(header[1] or ""),
        note=str(header[2] or ""),
        updated_at=header[3],
    )


def read_manual_downtime_saves(
    connection: duckdb.DuckDBPyConnection, *, limit: int
) -> tuple[ManualDowntimeSave, ...]:
    """저장 이력 — 최근 것부터 `limit` 행."""
    rows = connection.execute(
        """
        SELECT version, saved_at, saved_by, note, changed_cells, filled_cells, total_units
        FROM equipment_ops.manual_downtime_save
        ORDER BY version DESC
        LIMIT ?
        """,
        [int(limit)],
    ).fetchall()
    return tuple(
        ManualDowntimeSave(
            version=int(version),
            saved_at=saved_at,
            saved_by=str(saved_by or ""),
            note=str(note or ""),
            changed_cells=int(changed),
            filled_cells=int(filled),
            total_units=float(total),
        )
        for version, saved_at, saved_by, note, changed, filled, total in rows
    )


# 공용 값을 일정 리비전에 복사한 설비 DB 번호(이관 줄의 시각을 그 적용 기록에서 읽는다).
_SPLIT_MIGRATION = 39


def _total(rows: tuple[ManualRow, ...]) -> float:
    return round(sum(units for _, _, units in rows), 6)


def read_manual_changes(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str
) -> tuple[ManualDowntimeChange, ...]:
    """한 설비 시나리오에서 입력 비가동이 바뀐 자리, 최근 것부터 — 값 지문이 바로 앞 리비전과 다른
    일정 리비전마다 한 줄.

    이관한 리비전(`manual_downtime_shared_version` 이 있음)은 모두 같은 공용 값을 들었으므로 이관 줄
    하나로 접고, 그 뒤에 이관 앞의 공용 저장 이력(0032)을 잇는다. 지문이 NULL 인 리비전(0039 를
    모르는 코드)은 앞 값을 이은 것이라 줄이 없다."""
    revisions = connection.execute(
        """
        SELECT schedule_revision_id, revision_no, created_at, saved_by, note,
               manual_downtime_hash, manual_downtime_shared_version
        FROM equipment_ops.equipment_schedule_revision
        WHERE equipment_scenario_id = ? AND manual_downtime_hash IS NOT NULL
        ORDER BY revision_no
        """,
        [equipment_scenario_id],
    ).fetchall()
    found: list[ManualDowntimeChange] = []
    shared: int | None = None
    before: tuple[ManualRow, ...] = ()
    before_hash = EMPTY_MANUAL_HASH
    for revision_id, number, created_at, saved_by, note, value_hash, shared_version in revisions:
        if shared_version is not None:
            if shared is None:
                shared = int(shared_version)
                before = read_schedule_manual(connection, str(revision_id))
                before_hash = str(value_hash)
            continue
        if str(value_hash) == before_hash:
            continue
        rows = read_schedule_manual(connection, str(revision_id))
        found.append(
            ManualDowntimeChange(
                saved_at=created_at,
                saved_by=str(saved_by or ""),
                note=str(note or ""),
                changed_cells=changed_cell_count(before, rows),
                filled_cells=len(rows),
                total_units=_total(rows),
                revision_no=int(number),
            )
        )
        before, before_hash = rows, str(value_hash)
    found.reverse()
    if shared is None:
        return tuple(found)
    return (*found, *_shared_changes(connection, equipment_scenario_id, shared))


def _shared_changes(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str, version: int
) -> tuple[ManualDowntimeChange, ...]:
    """이관 줄과 그 앞의 공용 저장 이력. 한 번도 저장한 적이 없는 공용 값(version 0)을 옮긴 것이면
    줄이 없다."""
    if version <= 0:
        return ()
    source = connection.execute(
        """
        SELECT MIN(schedule_revision_id), (
            SELECT applied_at FROM equipment_meta.schema_migration WHERE version = ?
        )
        FROM equipment_ops.equipment_schedule_revision
        WHERE equipment_scenario_id = ? AND manual_downtime_shared_version = ?
        """,
        [_SPLIT_MIGRATION, equipment_scenario_id, version],
    ).fetchone()
    assert source is not None
    rows = read_schedule_manual(connection, str(source[0]))
    copied = ManualDowntimeChange(
        saved_at=source[1],
        filled_cells=len(rows),
        total_units=_total(rows),
        shared_version=version,
        migrated=True,
    )
    older = connection.execute(
        """
        SELECT version, saved_at, saved_by, note, changed_cells, filled_cells, total_units
        FROM equipment_ops.manual_downtime_save
        WHERE version <= ?
        ORDER BY version DESC
        """,
        [version],
    ).fetchall()
    return (
        copied,
        *(
            ManualDowntimeChange(
                saved_at=saved_at,
                saved_by=str(saved_by or ""),
                note=str(note or ""),
                changed_cells=int(changed),
                filled_cells=int(filled),
                total_units=float(total),
                shared_version=int(number),
            )
            for number, saved_at, saved_by, note, changed, filled, total in older
        ),
    )


def write_manual_downtime(
    connection: duckdb.DuckDBPyConnection,
    current: ManualDowntime,
    rows: tuple[ManualRow, ...],
    *,
    saved_by: str,
    note: str,
) -> int:
    """`current`(같은 트랜잭션에서 읽은 저장본)와 견줘 바뀐 칸만 고치고 머리를 다음 version 으로
    쓴 뒤 이력 한 행을 더한다. 새 version 을 돌려준다. `rows` 는 `prepare_manual_downtime` 을 지난
    값이다."""
    before = current.cells
    after = {(process, month): units for process, month, units in rows}
    for key in [key for key in before if key not in after]:
        connection.execute(
            """
            DELETE FROM equipment_ops.manual_downtime
            WHERE process_name = ? AND production_month = ?
            """,
            [key[0], key[1]],
        )
    for key, units in after.items():
        if key in before and before[key] != units:
            connection.execute(
                """
                UPDATE equipment_ops.manual_downtime
                SET units = ?, updated_at = current_timestamp
                WHERE process_name = ? AND production_month = ?
                """,
                [units, key[0], key[1]],
            )
    added = [(key, units) for key, units in after.items() if key not in before]
    if added:
        insert_by_name(
            connection,
            schema="equipment_ops",
            table_name="manual_downtime",
            frame=pd.DataFrame(
                {
                    "process_name": [key[0] for key, _ in added],
                    "production_month": pd.Series([key[1] for key, _ in added], dtype="int64"),
                    "units": pd.Series([units for _, units in added], dtype="float64"),
                }
            ),
        )
    version = current.version + 1
    if current.version == 0:
        connection.execute(
            """
            INSERT INTO equipment_ops.manual_downtime_profile (profile_id, version, saved_by, note)
            VALUES (1, 1, ?, ?)
            """,
            [saved_by or None, note or None],
        )
    else:
        connection.execute(
            """
            UPDATE equipment_ops.manual_downtime_profile
            SET version = ?, saved_by = ?, note = ?, updated_at = current_timestamp
            WHERE profile_id = 1
            """,
            [version, saved_by or None, note or None],
        )
    connection.execute(
        """
        INSERT INTO equipment_ops.manual_downtime_save
            (version, saved_by, note, changed_cells, filled_cells, total_units)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            version,
            saved_by or None,
            note or None,
            changed_cell_count(current.rows, rows),
            len(rows),
            round(sum(units for _, _, units in rows), 6),
        ],
    )
    return version

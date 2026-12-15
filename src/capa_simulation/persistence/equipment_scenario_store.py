# Purpose: 설비 시나리오 표(0027 여섯·0031 배치 차이 셋)와 일정 리비전 넣기의 SQL 을 둔다.

"""설비 시나리오 표의 SQL.

연결은 늘 받는다 — 열고 닫기·트랜잭션·쓰기 잠금·동기화 표시는 `DuckDBEquipmentRepository` 몫이다
(`shortening_baseline_store.py` 와 같은 꼴). 여기서는 값을 계약 이름(한글 칸·모델 필드
이름)으로 돌려줄 뿐 모델을 만들지 않는다 — 모델은 `equipment_repository.py` 에 있고 그 모듈이
이 모듈을 부른다.

표에는 외래 키가 없다(설비 DB `0027`·`0031`). 소유·정합은 저장소가 같은 트랜잭션에서 지킨다.

일정 리비전의 **내용**(일정·비가동·배치 차이 세 표·입력 비가동)은 넣기만 한다 — 이 모듈에 그 표들의
UPDATE 가 없다(설비 0031 불변식 I1 — 합친 본문 캐시가 (공통, 일정) 쌍 키를 믿는 근거다). 고치는 것은
이름표(시나리오 이름·리비전명)와 보관 상태뿐이고, 지우는 것은 시나리오째 영구 삭제
(`delete_scenario`)뿐이다. 입력 비가동(설비 0039) 칸의 SQL 은 `manual_downtime_store` 다.

**일정이 같은 리비전 무리** — 출처가 `manual` 인 리비전은 바로 앞 리비전의 일정·비가동·배치 차이를
그대로 들고 입력 비가동만 다르다. 리비전 줄의 `content_revision_id` 는 그런 리비전을 걷어 낸 바닥
리비전이라, 둘이 같으면 일정 쪽 내용이 같다(남의 입력 비가동 저장이 설비 편집을 막거나 버리지 않게
하는 판정 재료다).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from uuid import uuid4

import duckdb
import pandas as pd

from capa_simulation.persistence._sql_helpers import insert_by_name
from capa_simulation.persistence.manual_downtime_store import (
    insert_schedule_manual,
    read_schedule_manual,
)
from capa_simulation.services.equipment_contract import (
    ARRIVAL_DATE_COLUMN,
    QUAL_DATE_COLUMN,
    RELOCATION_DATE_COLUMN,
    SCENARIO_MEMO_COLUMN,
    STOP_DATE_COLUMN,
)
from capa_simulation.services.equipment_scenario import (
    SCHEDULE_DOWNTIME_COLUMNS,
    SCHEDULE_FRAME_COLUMNS,
    UNIT_KEY_COLUMN,
)
from capa_simulation.services.floor_layout_mark import (
    ZONE_BORDER_STYLES,
    ZONE_LABEL_ALIGNS,
    FloorLayoutMark,
)
from capa_simulation.services.layout_overlay import (
    EMPTY_LAYOUT_DIGEST,
    LabelChange,
    LayoutOverlay,
    MarkChange,
    Place,
    UnitChange,
    make_layout_overlay,
)
from capa_simulation.services.manual_downtime import ManualRow, manual_downtime_hash

# 일정 일곱 칸(한글) ↔ `equipment_schedule_snapshot` 칸(영문). 날짜 여섯의 DB 이름은 설비 마스터
# 표(`EQUIPMENT_MASTER_DB_COLUMNS`)와 같다 — 정지일정 `removal_date`,
# 반출/이설일정 `relocation_date`.
SCENARIO_SCHEDULE_DB_COLUMNS: Mapping[str, str] = MappingProxyType(
    {
        "제진대일정": "vibration_table_date",
        "물류일정": "logistics_date",
        ARRIVAL_DATE_COLUMN: "arrival_date",
        QUAL_DATE_COLUMN: "qual_date",
        STOP_DATE_COLUMN: "removal_date",
        RELOCATION_DATE_COLUMN: "relocation_date",
        SCENARIO_MEMO_COLUMN: "scenario_memo",
    }
)

# 시나리오 쪽 비가동 다섯 칸(한글) ↔ `equipment_schedule_downtime_snapshot` 칸.
SCHEDULE_DOWNTIME_DB_COLUMNS: Mapping[str, str] = MappingProxyType(
    {
        "비가동유형": "downtime_type",
        "시작일": "start_date",
        "종료일": "end_date",
        "상세사유": "detail",
        "비고": "note",
    }
)

# 일정 리비전 하나가 소유하는 내용 표(소유 칸 `schedule_revision_id`) — 일정·비가동(0027)과 배치
# 차이 셋(0031), 입력 비가동(0039). 영구 삭제(`delete_scenario`)가 자식 먼저 지울 목록이고, 시험이
# `information_schema` 로 소유 칸을 가진 표를 모두 찾아 이 목록과 견준다.
SCHEDULE_REVISION_OWNED_TABLES = (
    "equipment_schedule_snapshot",
    "equipment_schedule_downtime_snapshot",
    "equipment_schedule_layout_unit",
    "equipment_schedule_layout_mark",
    "equipment_schedule_layout_label",
    "equipment_schedule_manual_downtime",
)
# 설비 시나리오 하나가 가지는 머리 표(소유 칸 `equipment_scenario_id`) — 일정 리비전과 공식 지정
# 이력. 영구 삭제가 위 내용 표 다음에 이 차례로 지운다. 시험이 같은 꼴로 견준다.
SCENARIO_OWNED_TABLES = ("equipment_schedule_revision", "equipment_official_release")

# 이관(0027)이 넣는 「운영 일정」 시나리오의 결정적 id. 동기화로 받은 DB 를 다른 PC 가 다시 이관해도
# 같은 행이 나온다.
OPERATIONS_SCENARIO_ID = "operations"

# 시나리오 일정 리비전 한 줄의 투영 — 별칭이 곧 `EquipmentScheduleRevisionSummary` 필드 이름이다.
# 이관 리비전(`legacy_revision_id`)은 옛 마스터·비가동 표의 행 수를 센다 — 공통 리비전
# 요약과 같은 표다. 함께 본 공통 대장의 번호(`common_revision_no` — 화면 「공통 rN」)도 싣는다 —
# 리비전 표는 한도 없이 전부라 공통 대장 이력 목록(최신 50개)에 없는 공통도 번호가 선다.
_SCHEDULE_REVISION_PROJECTION = """
    s.schedule_revision_id AS schedule_revision_id,
    s.equipment_scenario_id AS equipment_scenario_id,
    s.revision_no AS revision_no,
    s.origin AS origin,
    s.created_at AS created_at,
    s.revision_name AS revision_name,
    s.note AS note,
    s.saved_by AS saved_by,
    s.common_revision_id AS common_revision_id,
    (SELECT r.revision_no FROM equipment_ops.revision r
     WHERE r.revision_id = s.common_revision_id) AS common_revision_no,
    s.legacy_revision_id AS legacy_revision_id,
    CASE
        WHEN s.legacy_revision_id IS NULL
        THEN (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_snapshot x
              WHERE x.schedule_revision_id = s.schedule_revision_id)
        WHEN (SELECT COALESCE(MAX(r.equipment_contract_version), 2) FROM equipment_ops.revision r
              WHERE r.revision_id = s.legacy_revision_id) = 3
        THEN (SELECT COUNT(*) FROM equipment_ops.equipment_master_snapshot e
              WHERE e.revision_id = s.legacy_revision_id)
        WHEN (SELECT COUNT(*) FROM equipment_ops.equipment_snapshot e
              WHERE e.revision_id = s.legacy_revision_id) > 0
        THEN (SELECT COUNT(*) FROM equipment_ops.equipment_snapshot e
              WHERE e.revision_id = s.legacy_revision_id)
        ELSE (SELECT COUNT(*) FROM equipment_ops.schedule_snapshot e
              WHERE e.revision_id = s.legacy_revision_id)
    END AS unit_row_count,
    CASE
        WHEN s.legacy_revision_id IS NULL
        THEN (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_downtime_snapshot x
              WHERE x.schedule_revision_id = s.schedule_revision_id)
        WHEN (SELECT COALESCE(MAX(r.equipment_contract_version), 2) FROM equipment_ops.revision r
              WHERE r.revision_id = s.legacy_revision_id) = 3
        THEN (SELECT COUNT(*) FROM equipment_ops.downtime_schedule_snapshot d
              WHERE d.revision_id = s.legacy_revision_id)
        ELSE (SELECT COUNT(*) FROM equipment_ops.downtime_snapshot d
              WHERE d.revision_id = s.legacy_revision_id)
    END AS downtime_row_count,
    s.layout_hash AS layout_hash,
    (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_unit u
     WHERE u.schedule_revision_id = s.schedule_revision_id) AS layout_unit_count,
    (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_mark m
     WHERE m.schedule_revision_id = s.schedule_revision_id) AS layout_mark_count,
    (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_label g
     WHERE g.schedule_revision_id = s.schedule_revision_id) AS layout_label_count,
    COALESCE(s.manual_downtime_hash, (
        SELECT arg_max(p.manual_downtime_hash, p.revision_no)
        FROM equipment_ops.equipment_schedule_revision p
        WHERE p.equipment_scenario_id = s.equipment_scenario_id
          AND p.revision_no < s.revision_no AND p.manual_downtime_hash IS NOT NULL
    )) AS manual_hash,
    s.manual_downtime_shared_version AS manual_shared_version,
    COALESCE((
        SELECT arg_max(b.schedule_revision_id, b.revision_no)
        FROM equipment_ops.equipment_schedule_revision b
        WHERE b.equipment_scenario_id = s.equipment_scenario_id
          AND b.revision_no <= s.revision_no AND b.origin <> 'manual'
    ), s.schedule_revision_id) AS content_revision_id
"""

# 공식 발행 한 줄 — 발행한 일정 리비전의 번호(`revision_no` — 화면의 「rN」)를 함께 싣는다.
# 사이드바 팝업 라디오는 최근 n 개까지라(`equipment_cache.SCHEDULE_REVISION_LIST_LIMIT`) 공식이 그
# 밖으로 밀릴 수 있고, 시나리오 표·발행 확인 글은 리비전 목록을 읽지 않는다 — 발행 줄이 늘 번호를
# 들고 온다. 일정 쪽 내용 이름(`content_revision_id`)도 싣는다 — 두 발행 사이가 입력 비가동만 바꾼
# 것인지 목록만으로 가른다.
_RELEASE_PROJECTION = """
    o.release_no AS release_no,
    o.equipment_scenario_id AS equipment_scenario_id,
    o.schedule_revision_id AS schedule_revision_id,
    o.released_at AS released_at,
    o.released_by AS released_by,
    o.note AS note,
    (SELECT s.revision_no FROM equipment_ops.equipment_schedule_revision s
     WHERE s.schedule_revision_id = o.schedule_revision_id) AS revision_no,
    COALESCE((
        SELECT arg_max(b.schedule_revision_id, b.revision_no)
        FROM equipment_ops.equipment_schedule_revision b
        JOIN equipment_ops.equipment_schedule_revision r
          ON r.schedule_revision_id = o.schedule_revision_id
        WHERE b.equipment_scenario_id = r.equipment_scenario_id
          AND b.revision_no <= r.revision_no AND b.origin <> 'manual'
    ), o.schedule_revision_id) AS content_revision_id
"""


def _rows(
    connection: duckdb.DuckDBPyConnection, sql: str, parameters: Sequence[object] = ()
) -> list[dict[str, object]]:
    """한 조회의 행을 (칸 이름 → 값) 으로 돌려준다."""
    cursor = connection.execute(sql, list(parameters))
    names = [str(column[0]) for column in cursor.description or ()]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def _with_manual_hash(
    connection: duckdb.DuckDBPyConnection,
    rows: list[dict[str, object]],
    *,
    id_column: str = "schedule_revision_id",
    hash_column: str = "manual_hash",
) -> list[dict[str, object]]:
    """같은 시나리오 안에서 이을 앞 리비전이 없어 지문이 빈 줄(앞 판이 복제한 시나리오 — 설비
    0039)은 값을 이은 출처에서 지문을 잰다. 그런 줄이 없으면 질의하지 않는다."""
    for row in rows:
        revision_id = row[id_column]
        if row[hash_column] is None and revision_id is not None:
            row[hash_column] = manual_downtime_hash(
                read_schedule_manual(connection, str(revision_id))
            )
    return rows


def schedule_revision_row(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str
) -> dict[str, object] | None:
    """일정 리비전 한 줄(요약 필드 이름). 없으면 None."""
    found = _rows(
        connection,
        f"""
        SELECT {_SCHEDULE_REVISION_PROJECTION}
        FROM equipment_ops.equipment_schedule_revision s
        WHERE s.schedule_revision_id = ?
        """,
        [schedule_revision_id],
    )
    return _with_manual_hash(connection, found)[0] if found else None


def schedule_revision_rows(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str, *, limit: int | None = None
) -> list[dict[str, object]]:
    """한 시나리오의 일정 리비전, 번호 큰 것부터. `limit` 이 None 이면 전부."""
    parameters: list[object] = [equipment_scenario_id]
    if limit is not None:
        parameters.append(limit)
    return _with_manual_hash(
        connection,
        _rows(
            connection,
            f"""
            SELECT {_SCHEDULE_REVISION_PROJECTION}
            FROM equipment_ops.equipment_schedule_revision s
            WHERE s.equipment_scenario_id = ?
            ORDER BY s.revision_no DESC
            {"LIMIT ?" if limit is not None else ""}
            """,
            parameters,
        ),
    )


def schedule_origins_after(
    connection: duckdb.DuckDBPyConnection, base_revision_id: str, target_revision_id: str
) -> tuple[str, ...] | None:
    """같은 시나리오에서 `base_revision_id` 뒤부터 `target_revision_id` 까지의 일정 리비전 출처(번호
    차례). 같은 리비전이면 빈 튜플, 둘 가운데 하나가 없거나 시나리오가 다르거나 `target` 이 앞
    리비전이면 None."""
    found = _rows(
        connection,
        """
        SELECT b.revision_no AS base_no, t.revision_no AS target_no,
               b.equipment_scenario_id AS scenario_id
        FROM equipment_ops.equipment_schedule_revision b
        JOIN equipment_ops.equipment_schedule_revision t
          ON t.equipment_scenario_id = b.equipment_scenario_id
        WHERE b.schedule_revision_id = ? AND t.schedule_revision_id = ?
          AND b.revision_no <= t.revision_no
        """,
        [base_revision_id, target_revision_id],
    )
    if not found:
        return None
    (span,) = found
    rows = _rows(
        connection,
        """
        SELECT origin FROM equipment_ops.equipment_schedule_revision
        WHERE equipment_scenario_id = ? AND revision_no > ? AND revision_no <= ?
        ORDER BY revision_no
        """,
        [span["scenario_id"], span["base_no"], span["target_no"]],
    )
    return tuple(str(row["origin"]) for row in rows)


def scenario_rows(connection: duckdb.DuckDBPyConnection) -> list[dict[str, object]]:
    """설비 시나리오 목록 — 각 최신(`MAX(revision_no)`)·리비전 수와 함께, `list_order`·이름 차례.

    배치 차이(0031)는 함께 낸다 — 최신의 저장된 호기·요소·이름표 차이 행 수
    (`latest_layout_unit_count`·`_mark_count`·`_label_count`), 최신의 배치 지문
    (`latest_layout_hash`), **옛 코드 흔적**(`layout_trace_count` — 차이가 있는 리비전보다 번호가
    큰데 지문이 NULL 인 리비전 수: 0031 을 모르는 코드가 저장해 배치안이 빠졌다). 최신의 입력 비가동
    지문(`latest_manual_hash`)과 일정이 같은 무리의 바닥 리비전(`latest_content_revision_id`)도
    낸다.
    """
    found = _rows(
        connection,
        """
        WITH latest AS (
            SELECT s.equipment_scenario_id, s.schedule_revision_id, s.revision_no, s.layout_hash
            FROM equipment_ops.equipment_schedule_revision s
            QUALIFY row_number() OVER (
                PARTITION BY s.equipment_scenario_id ORDER BY s.revision_no DESC
            ) = 1
        )
        SELECT c.equipment_scenario_id AS equipment_scenario_id,
               c.scenario_name AS scenario_name,
               c.status AS status,
               c.list_order AS list_order,
               l.schedule_revision_id AS latest_schedule_revision_id,
               l.revision_no AS latest_revision_no,
               (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_revision s
                WHERE s.equipment_scenario_id = c.equipment_scenario_id) AS revision_count,
               (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_unit u
                WHERE u.schedule_revision_id = l.schedule_revision_id) AS latest_layout_unit_count,
               (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_mark m
                WHERE m.schedule_revision_id = l.schedule_revision_id) AS latest_layout_mark_count,
               (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_layout_label g
                WHERE g.schedule_revision_id = l.schedule_revision_id) AS latest_layout_label_count,
               l.layout_hash AS latest_layout_hash,
               (SELECT arg_max(p.manual_downtime_hash, p.revision_no)
                FROM equipment_ops.equipment_schedule_revision p
                WHERE p.equipment_scenario_id = c.equipment_scenario_id
                  AND p.manual_downtime_hash IS NOT NULL) AS latest_manual_hash,
               COALESCE((
                   SELECT arg_max(b.schedule_revision_id, b.revision_no)
                   FROM equipment_ops.equipment_schedule_revision b
                   WHERE b.equipment_scenario_id = c.equipment_scenario_id
                     AND b.origin <> 'manual'
               ), l.schedule_revision_id) AS latest_content_revision_id,
               (SELECT COUNT(*) FROM equipment_ops.equipment_schedule_revision t
                WHERE t.equipment_scenario_id = c.equipment_scenario_id
                  AND t.layout_hash IS NULL
                  AND t.revision_no > (
                      SELECT MIN(d.revision_no) FROM equipment_ops.equipment_schedule_revision d
                      WHERE d.equipment_scenario_id = c.equipment_scenario_id
                        AND d.layout_hash IS NOT NULL AND d.layout_hash <> ?
                  )) AS layout_trace_count
        FROM equipment_ops.equipment_scenario c
        LEFT JOIN latest l ON l.equipment_scenario_id = c.equipment_scenario_id
        ORDER BY c.list_order NULLS LAST, c.scenario_name, c.equipment_scenario_id
        """,
        [EMPTY_LAYOUT_DIGEST],
    )
    return _with_manual_hash(
        connection,
        found,
        id_column="latest_schedule_revision_id",
        hash_column="latest_manual_hash",
    )


def scenario_name(connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str) -> str | None:
    row = connection.execute(
        "SELECT scenario_name FROM equipment_ops.equipment_scenario "
        "WHERE equipment_scenario_id = ?",
        [equipment_scenario_id],
    ).fetchone()
    return str(row[0]) if row is not None else None


def latest_release_row(connection: duckdb.DuckDBPyConnection) -> dict[str, object] | None:
    """최신 공식 발행 한 줄(`release_no` 가 가장 큰 것 — 발행한 리비전 번호 `revision_no` 와 함께).
    발행이 없으면 None."""
    found = _rows(
        connection,
        f"""
        SELECT {_RELEASE_PROJECTION}
        FROM equipment_ops.equipment_official_release o
        ORDER BY o.release_no DESC LIMIT 1
        """,
    )
    return found[0] if found else None


def release_row(connection: duckdb.DuckDBPyConnection, release_no: int) -> dict[str, object] | None:
    """공식 발행 한 줄(번호로). 없으면 None."""
    found = _rows(
        connection,
        f"""
        SELECT {_RELEASE_PROJECTION}
        FROM equipment_ops.equipment_official_release o
        WHERE o.release_no = ?
        """,
        [release_no],
    )
    return found[0] if found else None


def legacy_trace_count(connection: duckdb.DuckDBPyConnection) -> int:
    """이관 경계 뒤에 쌓인 계약 v3 이하 공통 리비전 수 — 옛 배포로 저장한 흔적이다.

    경계는 마지막 경계 행(`boundary_no` 가 가장 큰 것)의 `through_revision_no` 다. 차례는 번호로만
    정하고 시각(`created_at`)으로 정하지 않는다 — PC 시계에 흔들린다. 경계 행이 없으면 0 으로 본다.
    """
    row = connection.execute(
        """
        SELECT COUNT(*)
        FROM equipment_ops.revision r
        WHERE COALESCE(r.equipment_contract_version, 2) <= 3
          AND r.revision_no > COALESCE(
              (SELECT b.through_revision_no FROM equipment_ops.equipment_legacy_boundary b
               ORDER BY b.boundary_no DESC LIMIT 1),
              0
          )
        """
    ).fetchone()
    return int(row[0]) if row is not None else 0


def official_scenario_id(connection: duckdb.DuckDBPyConnection) -> str | None:
    """공식 설비 시나리오 — 최신 발행의 시나리오. 발행이 없으면 「운영 일정」(있으면), 그것도
    없으면 목록 첫 시나리오. 시나리오가 하나도 없으면 None. 보관본은 보지 않는다(목록 쪽 같은 판정
    `EquipmentScenarioCatalog.effective_official_scenario_id` 와 맞는다)."""
    release = latest_release_row(connection)
    if release is not None:
        return str(release["equipment_scenario_id"])
    rows = [row for row in scenario_rows(connection) if row["status"] == "ACTIVE"]
    ids = [str(row["equipment_scenario_id"]) for row in rows]
    if OPERATIONS_SCENARIO_ID in ids:
        return OPERATIONS_SCENARIO_ID
    return ids[0] if ids else None


def paired_schedule_revision_id(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str, common_revision_id: str
) -> str | None:
    """그 시나리오에서 저장 때 이 공통 리비전을 함께 본 일정 리비전 가운데 번호가 가장 큰 것."""
    row = connection.execute(
        """
        SELECT schedule_revision_id
        FROM equipment_ops.equipment_schedule_revision
        WHERE equipment_scenario_id = ? AND common_revision_id = ?
        ORDER BY revision_no DESC
        LIMIT 1
        """,
        [equipment_scenario_id, common_revision_id],
    ).fetchone()
    return str(row[0]) if row is not None else None


def scenario_name_taken(
    connection: duckdb.DuckDBPyConnection, name: str, *, except_scenario_id: str | None = None
) -> bool:
    """같은 이름의 설비 시나리오가 있는가(보관본까지 — 앞뒤 공백·대소문자만 다른 이름도 같다).

    호기 이름과 같은 규칙이다 — 선택 상자에 「가정 R3」·「가정 r3」 처럼 헷갈리는 두 이름이 서지
    않게. 제 이름의 대소문자만 바꾸는 것은 `except_scenario_id` 로 받는다."""
    row = connection.execute(
        """
        SELECT 1 FROM equipment_ops.equipment_scenario
        WHERE lower(trim(scenario_name)) = lower(trim(?))
          AND equipment_scenario_id IS DISTINCT FROM ?
        LIMIT 1
        """,
        [name, except_scenario_id],
    ).fetchone()
    return row is not None


def insert_scenario(
    connection: duckdb.DuckDBPyConnection,
    *,
    equipment_scenario_id: str,
    name: str,
    source_schedule_revision_id: str | None,
    created_by: str | None,
) -> None:
    """설비 시나리오 한 행 — 목록 차례는 지금 끝 다음."""
    connection.execute(
        """
        INSERT INTO equipment_ops.equipment_scenario (
            equipment_scenario_id, scenario_name, list_order, source_schedule_revision_id,
            created_by
        )
        SELECT ?, ?, COALESCE(MAX(list_order), -1) + 1, ?, ?
        FROM equipment_ops.equipment_scenario
        """,
        [equipment_scenario_id, name, source_schedule_revision_id, created_by],
    )


def rename_scenario(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str, name: str
) -> None:
    connection.execute(
        """
        UPDATE equipment_ops.equipment_scenario
        SET scenario_name = ?, updated_at = current_timestamp
        WHERE equipment_scenario_id = ?
        """,
        [name, equipment_scenario_id],
    )


def set_scenario_status(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str, status: str
) -> None:
    """시나리오의 상태 칸(`ACTIVE`·`ARCHIVED`)만 바꾼다 — 리비전·발행 행은 그대로다."""
    connection.execute(
        """
        UPDATE equipment_ops.equipment_scenario
        SET status = ?, updated_at = current_timestamp
        WHERE equipment_scenario_id = ?
        """,
        [status, equipment_scenario_id],
    )


# 그 시나리오의 행만 고르는 조건 — 지울 양 세기(`scenario_row_counts`)와 지우기(`delete_scenario`)가
# 같은 글을 쓴다(미리 보인 양이 곧 지울 양이다).
_OWNED_BY_REVISION = """schedule_revision_id IN (
    SELECT schedule_revision_id FROM equipment_ops.equipment_schedule_revision
    WHERE equipment_scenario_id = ?
)"""
_OWNED_BY_SCENARIO = "equipment_scenario_id = ?"
_PURGE_ORDER = (
    *((table, _OWNED_BY_REVISION) for table in SCHEDULE_REVISION_OWNED_TABLES),
    *((table, _OWNED_BY_SCENARIO) for table in SCENARIO_OWNED_TABLES),
)


def scenario_row_counts(
    connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str
) -> dict[str, int]:
    """영구 삭제가 지울 행 수 — 표 이름 → 수. 이관 리비전의 일정은 공통 대장의 옛 표를 가리킬 뿐이라
    세지 않는다(지우지도 않는다)."""
    counts: dict[str, int] = {}
    for table, owned in _PURGE_ORDER:
        row = connection.execute(
            f"SELECT COUNT(*) FROM equipment_ops.{table} WHERE {owned}", [equipment_scenario_id]
        ).fetchone()
        counts[table] = int(row[0]) if row is not None else 0
    return counts


def delete_scenario(connection: duckdb.DuckDBPyConnection, equipment_scenario_id: str) -> None:
    """시나리오 한 줄과 그것이 가진 행을 자식부터 모두 지운다. 공통 대장·다른 시나리오의 행은
    건드리지 않는다. 지워도 되는지(보관본·공식 아님·이름)와, 지울 리비전에서 값을 잇는 복제본
    챙기기(`manual_downtime_store.settle_inherited_manual`)는 부르는 쪽 몫이다."""
    for table, owned in _PURGE_ORDER:
        connection.execute(
            f"DELETE FROM equipment_ops.{table} WHERE {owned}", [equipment_scenario_id]
        )
    connection.execute(
        "DELETE FROM equipment_ops.equipment_scenario WHERE equipment_scenario_id = ?",
        [equipment_scenario_id],
    )


def insert_schedule_revision(
    connection: duckdb.DuckDBPyConnection,
    *,
    equipment_scenario_id: str,
    origin: str,
    common_revision_id: str | None,
    note: str | None,
    saved_by: str | None,
    schedule: pd.DataFrame,
    downtime: pd.DataFrame,
    schedule_hash: str,
    downtime_hash: str,
    layout: LayoutOverlay,
    manual: tuple[ManualRow, ...],
    revision_name: str | None = None,
) -> str:
    """일정 리비전 하나(머리 + 키별 일곱 칸 + 비가동 + 배치 차이 + 입력 비가동)를 넣고 id 를
    돌려준다.

    번호는 그 시나리오의 `MAX(revision_no) + 1` 이다(E6 — 시나리오마다 r1 부터). `schedule` 은
    키 + 일곱 칸(`SCHEDULE_FRAME_COLUMNS`), `downtime` 은 키 + 다섯 칸이고 검증을 마친 값이다.
    `layout` 은 정규화한 배치 차이다(빈 것도 — 지문 `layout_hash` 는 늘 적는다, 설비 0031). `manual`
    은 입력 비가동 칸이다(빈 것도 — 지문 `manual_downtime_hash` 는 늘 적는다, 설비 0039).
    리비전명(이름표, E7)은 넣을 때 함께 적는다 — 같은 트랜잭션에서 넣은 행을 다시 고치지 않는다.
    """
    schedule_revision_id = uuid4().hex
    connection.execute(
        """
        INSERT INTO equipment_ops.equipment_schedule_revision (
            schedule_revision_id, equipment_scenario_id, revision_no, revision_name, note,
            saved_by, origin, common_revision_id, schedule_hash, downtime_hash, layout_hash,
            manual_downtime_hash
        )
        SELECT ?, ?, COALESCE(MAX(revision_no), 0) + 1, ?, ?, ?, ?, ?, ?, ?, ?, ?
        FROM equipment_ops.equipment_schedule_revision
        WHERE equipment_scenario_id = ?
        """,
        [
            schedule_revision_id,
            equipment_scenario_id,
            revision_name,
            note,
            saved_by,
            origin,
            common_revision_id,
            schedule_hash,
            downtime_hash,
            layout.digest(),
            manual_downtime_hash(manual),
            equipment_scenario_id,
        ],
    )
    _insert_layout(connection, schedule_revision_id, layout)
    insert_schedule_manual(connection, schedule_revision_id, manual)
    if not schedule.empty:
        rows = schedule.loc[:, list(SCHEDULE_FRAME_COLUMNS)].rename(
            columns={
                UNIT_KEY_COLUMN: "unit_key",
                **dict(SCENARIO_SCHEDULE_DB_COLUMNS),
            }
        )
        rows.insert(0, "schedule_revision_id", schedule_revision_id)
        insert_by_name(
            connection,
            schema="equipment_ops",
            table_name="equipment_schedule_snapshot",
            frame=rows,
        )
    if not downtime.empty:
        events = downtime.loc[:, list(SCHEDULE_DOWNTIME_COLUMNS)].rename(
            columns={
                UNIT_KEY_COLUMN: "unit_key",
                **dict(SCHEDULE_DOWNTIME_DB_COLUMNS),
            }
        )
        events.insert(0, "source_row_no", range(1, len(events) + 1))
        events.insert(0, "schedule_revision_id", schedule_revision_id)
        insert_by_name(
            connection,
            schema="equipment_ops",
            table_name="equipment_schedule_downtime_snapshot",
            frame=events,
        )
    return schedule_revision_id


def rename_schedule_revision(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str, name: str | None
) -> None:
    """일정 리비전의 이름표(`revision_name`)만 고친다(None 이면 지운다). 내용·번호·메모·저장자·
    시각은 그대로다 — 리비전 내용은 append-only 다(AGENTS 5장 8)."""
    connection.execute(
        """
        UPDATE equipment_ops.equipment_schedule_revision
        SET revision_name = ?
        WHERE schedule_revision_id = ?
        """,
        [name, schedule_revision_id],
    )


def insert_release(
    connection: duckdb.DuckDBPyConnection,
    *,
    equipment_scenario_id: str,
    schedule_revision_id: str,
    released_by: str | None,
    note: str | None,
) -> int:
    """공식 발행 한 행(append-only)을 넣고 그 번호(`MAX(release_no) + 1`)를 돌려준다."""
    row = connection.execute(
        "SELECT COALESCE(MAX(release_no), 0) + 1 FROM equipment_ops.equipment_official_release"
    ).fetchone()
    if row is None:
        raise RuntimeError("공식 번호를 만들지 못했습니다.")
    release_no = int(row[0])
    connection.execute(
        """
        INSERT INTO equipment_ops.equipment_official_release (
            release_id, release_no, equipment_scenario_id, schedule_revision_id, released_by,
            note
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        [uuid4().hex, release_no, equipment_scenario_id, schedule_revision_id, released_by, note],
    )
    return release_no


def latest_boundary_no(connection: duckdb.DuckDBPyConnection) -> int:
    row = connection.execute(
        "SELECT COALESCE(MAX(boundary_no), 0) FROM equipment_ops.equipment_legacy_boundary"
    ).fetchone()
    return int(row[0]) if row is not None else 0


def insert_boundary(
    connection: duckdb.DuckDBPyConnection, *, through_revision_no: int, note: str | None
) -> int:
    """이관 경계 한 행을 덧붙이고 그 번호를 돌려준다."""
    boundary_no = latest_boundary_no(connection) + 1
    connection.execute(
        """
        INSERT INTO equipment_ops.equipment_legacy_boundary (
            boundary_no, through_revision_no, note
        ) VALUES (?, ?, ?)
        """,
        [boundary_no, through_revision_no, note],
    )
    return boundary_no


def schedule_frame(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str
) -> pd.DataFrame:
    """새 표의 일정 행(키 + 일곱 칸), 키 차례. 형은 맞추지 않는다(`normalize_schedule_frame`)."""
    projection = ", ".join(
        [f'unit_key AS "{UNIT_KEY_COLUMN}"']
        + [f'{db} AS "{column}"' for column, db in SCENARIO_SCHEDULE_DB_COLUMNS.items()]
    )
    frame = connection.execute(
        f"""
        SELECT {projection}
        FROM equipment_ops.equipment_schedule_snapshot
        WHERE schedule_revision_id = ?
        ORDER BY unit_key
        """,
        [schedule_revision_id],
    ).fetchdf()
    return frame.reindex(columns=list(SCHEDULE_FRAME_COLUMNS))


def schedule_downtime_frame(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str
) -> pd.DataFrame:
    """새 표의 비가동 행(키 + 다섯 칸), 저장 차례(`source_row_no`)."""
    projection = ", ".join(
        [f'unit_key AS "{UNIT_KEY_COLUMN}"']
        + [f'{db} AS "{column}"' for column, db in SCHEDULE_DOWNTIME_DB_COLUMNS.items()]
    )
    frame = connection.execute(
        f"""
        SELECT {projection}
        FROM equipment_ops.equipment_schedule_downtime_snapshot
        WHERE schedule_revision_id = ?
        ORDER BY source_row_no
        """,
        [schedule_revision_id],
    ).fetchdf()
    return frame.reindex(columns=list(SCHEDULE_DOWNTIME_COLUMNS))


# ------------------------------------------------------------------ 배치 차이(0031)

# 호기 배치 일곱 칸 ↔ `equipment_schedule_layout_unit` 칸. 이름은 공통 대장 마스터 표와 같다.
_LAYOUT_UNIT_DB_COLUMNS = (
    "building",
    "floor_name",
    "x_coordinate",
    "y_coordinate",
    "x_size",
    "y_size",
    "layout_display_flag",
)
# 도면 요소 내용 칸 — 층 현행값 `floor_layout_mark` 와 같은 이름(`set` 행만 채운다).
_LAYOUT_MARK_DB_COLUMNS = (
    "mark_kind",
    "x_coordinate",
    "y_coordinate",
    "x_size",
    "y_size",
    "rotation_deg",
    "label",
    "color_key",
    "hatch",
    "keep_out",
    "font_size",
    "font_color",
    "border_style",
    "label_align",
    "look_json",
)


def _mark_row(mark: FloorLayoutMark | None) -> list[object]:
    if mark is None:
        return [None] * len(_LAYOUT_MARK_DB_COLUMNS)
    zone = mark.kind == "zone"
    return [
        mark.kind,
        mark.x,
        mark.y,
        mark.w,
        mark.h,
        mark.rotation,
        mark.label or None,
        mark.color or None,
        mark.hatch,
        mark.keep_out,
        mark.font_size,
        mark.font_color or None,
        mark.border_style if zone else None,
        mark.label_align if zone else None,
        mark.look or None,
    ]


def _insert_layout(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str, layout: LayoutOverlay
) -> None:
    """배치 차이 세 표에 그 리비전의 행을 넣는다(넣기만 — 같은 키를 다시 쓰지 않는다)."""
    if layout.units:
        connection.executemany(
            f"""
            INSERT INTO equipment_ops.equipment_schedule_layout_unit (
                schedule_revision_id, unit_key, parent_equipment_id,
                {", ".join(_LAYOUT_UNIT_DB_COLUMNS)}
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [[schedule_revision_id, key, parent, *place] for key, parent, place in layout.units],
        )
    mark_rows: list[list[object]] = []
    for (building, floor), changes in layout.marks:
        for row_no, change in enumerate(changes, start=1):
            mark_rows.append(
                [
                    schedule_revision_id,
                    building,
                    floor,
                    change.mark_id,
                    change.kind,
                    row_no,
                    *_mark_row(change.mark if change.kind == "set" else None),
                ]
            )
    if mark_rows:
        connection.executemany(
            f"""
            INSERT INTO equipment_ops.equipment_schedule_layout_mark (
                schedule_revision_id, building, floor_name, mark_id, change_kind,
                source_row_no, {", ".join(_LAYOUT_MARK_DB_COLUMNS)}
            ) VALUES ({", ".join(["?"] * (6 + len(_LAYOUT_MARK_DB_COLUMNS)))})
            """,
            mark_rows,
        )
    label_rows = [
        [schedule_revision_id, building, floor, parent, spot]
        for (building, floor), changes in layout.labels
        for parent, spot in changes
    ]
    if label_rows:
        connection.executemany(
            """
            INSERT INTO equipment_ops.equipment_schedule_layout_label (
                schedule_revision_id, building, floor_name, parent_equipment_id, label_position
            ) VALUES (?, ?, ?, ?, ?)
            """,
            label_rows,
        )


def _optional_float(value: object) -> float | None:
    return None if value is None else float(value)  # type: ignore[arg-type]


def layout_overlay(
    connection: duckdb.DuckDBPyConnection, schedule_revision_id: str
) -> LayoutOverlay:
    """그 리비전의 배치 차이 세 표를 읽는다(부르는 쪽이 지문을 보고 빈 차이면 부르지 않는다)."""
    unit_rows = connection.execute(
        f"""
        SELECT unit_key, parent_equipment_id, {", ".join(_LAYOUT_UNIT_DB_COLUMNS)}
        FROM equipment_ops.equipment_schedule_layout_unit
        WHERE schedule_revision_id = ?
        ORDER BY unit_key
        """,
        [schedule_revision_id],
    ).fetchall()
    units: list[UnitChange] = []
    for row in unit_rows:
        place: Place = (
            None if row[2] is None else str(row[2]),
            None if row[3] is None else str(row[3]),
            _optional_float(row[4]),
            _optional_float(row[5]),
            _optional_float(row[6]),
            _optional_float(row[7]),
            str(row[8]),
        )
        units.append((str(row[0]), None if row[1] is None else str(row[1]), place))
    mark_rows = connection.execute(
        f"""
        SELECT building, floor_name, mark_id, change_kind, {", ".join(_LAYOUT_MARK_DB_COLUMNS)}
        FROM equipment_ops.equipment_schedule_layout_mark
        WHERE schedule_revision_id = ?
        ORDER BY building, floor_name, source_row_no
        """,
        [schedule_revision_id],
    ).fetchall()
    marks: dict[tuple[str, str], list[MarkChange]] = {}
    for row in mark_rows:
        kind = str(row[3])
        mark = (
            FloorLayoutMark(
                mark_id=str(row[2]),
                kind=str(row[4]),
                x=float(row[5]),
                y=float(row[6]),
                w=float(row[7]),
                h=float(row[8]),
                rotation=int(row[9]),
                label=str(row[10]) if row[10] is not None else "",
                color=str(row[11]) if row[11] is not None else "",
                hatch=bool(row[12]),
                keep_out=bool(row[13]),
                font_size=int(row[14]) if row[14] is not None else None,
                font_color=str(row[15]) if row[15] is not None else "",
                border_style=str(row[16]) if row[16] is not None else ZONE_BORDER_STYLES[0],
                label_align=str(row[17]) if row[17] is not None else ZONE_LABEL_ALIGNS[0],
                look=str(row[18]) if row[18] is not None else "",
            )
            if kind == "set"
            else None
        )
        marks.setdefault((str(row[0]), str(row[1])), []).append(
            MarkChange(mark_id=str(row[2]), kind=kind, mark=mark)
        )
    label_rows = connection.execute(
        """
        SELECT building, floor_name, parent_equipment_id, label_position
        FROM equipment_ops.equipment_schedule_layout_label
        WHERE schedule_revision_id = ?
        ORDER BY building, floor_name, parent_equipment_id
        """,
        [schedule_revision_id],
    ).fetchall()
    labels: dict[tuple[str, str], list[LabelChange]] = {}
    for row in label_rows:
        labels.setdefault((str(row[0]), str(row[1])), []).append(
            (str(row[2]), None if row[3] is None else str(row[3]))
        )
    return make_layout_overlay(units, marks, labels)


def layout_marks_outside(
    connection: duckdb.DuckDBPyConnection,
    schedule_revision_ids: Sequence[str],
    building: str,
    floor: str,
    width: float,
    height: float,
) -> dict[str, int]:
    """그 리비전들의 그 층 요소 `set` 가운데 캔버스(`width` × `height`) 밖인 것의 수(리비전마다,
    0 인 리비전은 빠진다). 캔버스를 줄이는 저장이 가정 배치의 요소를 밖에 두지 않게 본다."""
    if not schedule_revision_ids:
        return {}
    placeholders = ", ".join(["?"] * len(schedule_revision_ids))
    rows = connection.execute(
        f"""
        SELECT schedule_revision_id, COUNT(*)
        FROM equipment_ops.equipment_schedule_layout_mark
        WHERE schedule_revision_id IN ({placeholders})
          AND building = ? AND floor_name = ? AND change_kind = 'set'
          AND (x_coordinate + x_size > ? + 1e-9 OR y_coordinate + y_size > ? + 1e-9)
        GROUP BY schedule_revision_id
        """,
        [*schedule_revision_ids, building, floor, width, height],
    ).fetchall()
    return {str(row[0]): int(row[1]) for row in rows}

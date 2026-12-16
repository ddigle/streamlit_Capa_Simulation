# Purpose: 사내 실데이터 확인 스크립트가 읽기만 하고 집계만 찍어 식별값을 내보내지 않는지 본다.

"""`scripts/inspect_real_data_checks.py` 의 약속은 셋이다 — 읽기만 한다, 집계만 찍는다, 실패도
종류만 적는다. 출력은 리뷰 문서를 거쳐 사외로 나가는 유일한 것이라 **새면 그대로 밖으로 나간다.**

그래서 합성 DB 에 눈에 띄는 표지값(`ZZSENTINEL…`)을 심고 — 제품·고객·공정·시나리오·원천 코드·설비명·
Main 설비·메모, 그리고 자릿수가 많은 기존 결과 값 — 출력 어디에도 그것이 없는지 본다. 일부러 오류를
내 그 문구에 표지값이 실려도 나가지 않는지도 본다.

BigDataQuery 는 사내 전용 패키지라 가짜 `bigdataquery` 모듈을 `sys.modules` 에 넣는다. 스크립트는
앱과 같은 어댑터 경로(`load_bigdataquery_module` → `call_get_data`)로 그것을 부른다.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.machinery
import re
import runpy
import shutil
import sys
import time
import types
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, cast

import duckdb
import pandas as pd
import pytest
from before_custom_copy import (
    database_before_custom,
    database_before_route_exceptions,
    database_marked_after_custom,
    database_with_route_exceptions,
    seed_route_declaration,
)
from custom_key_tables import PART_A, PART_B, custom_keyed_tables

from capa_simulation import application_bootstrap
from capa_simulation.application_bootstrap import ensure_initial_scenario
from capa_simulation.io.bigdataquery_catalog import CATALOG_COLUMNS
from capa_simulation.io.company_bigdataquery_adapter import (
    BDQ_USER_NAME_ENV,
    BigDataQueryCallError,
    QueryWindow,
)
from capa_simulation.io.core_data_source import load_core_data_contract
from capa_simulation.persistence.equipment_repository import (
    EQUIPMENT_MASTER_DB_COLUMNS,
    DuckDBEquipmentRepository,
    EquipmentSaveRequest,
)
from capa_simulation.persistence.migration_runner import load_migrations
from capa_simulation.persistence.repository import REVISION_TABLES, DuckDBScenarioRepository
from capa_simulation.services import builtin_seed
from capa_simulation.services.core_data_derivation import (
    CUSTOM_BLANK,
    EQUIPMENT_CHANGE_COLUMN,
    build_q_core_data,
    plan_row_mask,
)
from capa_simulation.services.dashboard import home_aggregation_wafer_load
from capa_simulation.services.equipment_contract import (
    EQUIPMENT_COLUMNS,
    PARENT_EQUIPMENT_COLUMN,
)
from capa_simulation.services.legacy_comparison import (
    AGREE_GROUP,
    COMPARISON_KEYS,
    COMPARISONS,
    GRID_UNITS,
    OTHER_GROUP,
    SUSPECT_GROUP,
    ChipOutlierShape,
    ChipTailKey,
    ChipTailMix,
    Quantiles,
    ZeroLegacySplit,
    plan_row_frame,
)
from capa_simulation.services.load_calculator import calculate_wafer_load
from capa_simulation.services.product_type import (
    BUFFER_DIVISION,
    EDP_PRODUCT_TYPE,
    HBM_PRODUCT_TYPE,
    TOP_DUMMY_DIVISION,
)
from capa_simulation.services.required_equipment import (
    LOAD_KEYS,
    REQB_COLUMNS,
    UNROUTED_KEY_MISMATCH_REASON,
    UNROUTED_UNKNOWN_PRODUCT_REASON,
    UNROUTED_UNUSED_REASON,
    calculate_required_equipment,
)
from capa_simulation.services.revision_compatibility import CUSTOM_MIGRATION
from capa_simulation.services.route_load_exceptions import (
    NO_ROUTE_LOAD_EXCEPTIONS,
    route_load_targets,
)
from capa_simulation.settings import DUCKDB_PATH

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import check_deploy_screens  # noqa: E402
import inspect_real_data_checks as checks  # noqa: E402
import inspect_revision_calculations as revisions_script  # noqa: E402
from test_equipment_migration_0027_scenarios import _database_before  # noqa: E402

SENTINEL = "ZZSENTINEL"
# 기존 결과 컬럼에 심는 값. 출력은 비율을 4자리 유효숫자로만 찍으므로 이 자릿수가 보이면 샌 것이다.
LEGACY_VALUES = {
    "소요대수": 98765.4321,
    "PCB수(K매)": 87654.3219,
    "GOOD_DIE": 76543.2198,
}
RENAMED_COLUMNS = {
    "제품정보": f"{SENTINEL}X ",
    "공정": f"{SENTINEL}P-",
    "Customer": f"{SENTINEL}C-",
    "Capa Code": f"{SENTINEL}K-",
    "Pack Code": f"{SENTINEL}PK-",
}
TODAY = date(2026, 10, 7)
ST_DEFINITION_LINE = (
    "- ST 정의 대조(참고) — 리비전 1 `RQ_UPEH` 의 UPEH × ST ÷ 60(ST 는 분 단위라 기대 1)"
)


@pytest.fixture(autouse=True)
def _no_user_app(monkeypatch: pytest.MonkeyPatch) -> None:
    """사용자 앱 프로세스 훑기는 이 기계에 무엇이 떠 있는지에 달렸다 — 기본은 「없음」으로
    막고, 그 갈래를 보는 시험만 바꾼다. `--only env` 처럼 설비 DB 를 기본 경로로 두는 시험도
    훑기를 탄다."""
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 0)
    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", lambda *_a, **_k: 0)


@pytest.fixture(autouse=True)
def _equipment_default_outside_the_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """`--equipment-database` 를 주지 않은 시험의 기본 설비 DB 를 없는 tmp 자리로 옮긴다.

    저장소 `data/` 에 운영 설비 DB 가 있는 사내 저장소에서도 사외 CI 처럼 「그 파일 없음」 꼴로
    돌아, 운영 DB 자리 문지기에 걸리지 않는다."""
    monkeypatch.setattr(checks, "EQUIPMENT_DUCKDB_PATH", tmp_path / "equipment_not_given.duckdb")


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def _plant_sentinels(path: Path) -> None:
    """내장 시드의 이름을 표지값으로 바꾼다. 모든 표를 같이 바꿔 계산의 조인은 그대로 선다."""
    with duckdb.connect(str(path)) as connection:
        columns = connection.execute(
            "SELECT table_schema, table_name, column_name FROM information_schema.columns "
            "WHERE table_schema IN ('raw_data', 'rev_data', 'ref_data')"
        ).fetchall()
        for schema, table, column in columns:
            prefix = RENAMED_COLUMNS.get(str(column))
            if prefix is None:
                continue
            connection.execute(
                f'UPDATE {schema}.{table} SET "{column}" = ? || "{column}" '
                f'WHERE "{column}" IS NOT NULL',
                [prefix],
            )
        for column, value in LEGACY_VALUES.items():
            connection.execute(f'UPDATE raw_data.core_data SET "{column}" = ?', [value])
        connection.execute(
            "UPDATE app_meta.scenario SET scenario_name = ?, source_simulation_code = ?, "
            "source_simulation_name = ?",
            [f"{SENTINEL}SCEN", f"{SENTINEL}CODE", f"{SENTINEL}SNAME"],
        )
        connection.execute(
            "UPDATE app_meta.scenario_revision SET revision_name = ?, note = ?",
            [f"{SENTINEL}REV", f"{SENTINEL}NOTE"],
        )


@pytest.fixture(scope="module")
def simulation_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("simulation") / "capa_simulation.duckdb"
    repository = DuckDBScenarioRepository(path)
    repository.initialize()
    ensure_initial_scenario(repository)
    _plant_sentinels(path)
    return path


def _equipment_row(
    unit: str,
    parent: str | None,
    ratio: float,
    *,
    arrival: str | None = "2026-01-05",
    qual: str | None = "2026-01-20",
    status: str | None = "완료",
    usage: str | None = "HBM",
    area: str | None = "main",
    line: str = "L1",
    stop: str | None = None,
    relocation: str | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {column: None for column in EQUIPMENT_COLUMNS}
    row.update(
        {
            "설비명": unit,
            "Area Code": area,
            "공정소분류": f"{SENTINEL}PROC",
            "공정대분류": "B/N",
            "공정구분": line,
            "투자구분": "양산",
            # 일정 미정 알림은 일정 기준 가용이 세는 호기(사용기준 HBM·EDP)만 센다(2026-10-08 결정).
            "사용기준": usage,
            "동": "C1",
            "층": "1F",
            "반입일정": arrival,
            "Qual일정": qual,
            "Qual상태": status,
            "정지일정": stop,
            "반출/이설일정": relocation,
            "보관유무": "N",
            "기존설비여부": "N",
            "레이아웃표시": "N",
            "환산비": ratio,
            "메모1": f"{SENTINEL}MEMO",
            "설비이력": f"{SENTINEL}HISTORY",
            PARENT_EQUIPMENT_COLUMN: parent,
        }
    )
    return row


# 옛 판이 쓴 계약 v3 리비전의 날짜 칸 — 넣을 때 날짜로 바꾼다.
_LEGACY_DATE_COLUMNS = tuple(
    column for column in EQUIPMENT_MASTER_DB_COLUMNS if "일정" in column or "실적" in column
)


def _legacy_equipment_database(
    path: Path, revisions: Sequence[tuple[int, str | None, list[dict[str, object]]]]
) -> None:
    """옛 판(설비 마이그레이션 25 까지)이 저장한 계약 v3 리비전을 넣은 뒤 지금 판으로 연다(0027
    이관).

    옛 Qual 자리표 2262-04-11 은 옛 판의 마스터 표에만 있을 수 있다 — 0027 뒤의 저장은 계약 v4 라
    마스터 표에 일정 칸을 쓰지 않는다. 그래서 그런 리비전은 0027 전에 옛 꼴로 넣는다. `revisions` 는
    (번호, 저장 시각 — None 이면 지금, 마스터 행)이다.
    """
    _database_before(path, 25)
    with duckdb.connect(str(path)) as connection:
        for number, created_at, rows in revisions:
            revision_id = f"legacy-r{number}"
            connection.execute(
                """
                INSERT INTO equipment_ops.revision (
                    revision_id, revision_no, note, baseline_hash, schedule_hash,
                    equipment_hash, downtime_hash, equipment_contract_version, created_at
                ) VALUES (?, ?, '옛 판', 'b', 's', 'e', 'd', 3,
                          COALESCE(CAST(? AS TIMESTAMP), current_timestamp))
                """,
                [revision_id, number, created_at],
            )
            frame = pd.DataFrame(rows, columns=list(EQUIPMENT_COLUMNS))
            frame = frame.loc[:, list(EQUIPMENT_MASTER_DB_COLUMNS)]
            for column in _LEGACY_DATE_COLUMNS:
                frame[column] = pd.to_datetime(frame[column])
            frame = frame.rename(columns=dict(EQUIPMENT_MASTER_DB_COLUMNS))
            frame.insert(0, "source_row_no", range(1, len(frame) + 1))
            frame.insert(0, "revision_id", revision_id)
            columns = ", ".join(frame.columns)
            connection.register("legacy_rows", frame)
            connection.execute(
                f"INSERT INTO equipment_ops.equipment_master_snapshot ({columns}) "
                f"SELECT {columns} FROM legacy_rows"
            )
            connection.unregister("legacy_rows")
    DuckDBEquipmentRepository(path).initialize()


@pytest.fixture(scope="module")
def equipment_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Main 설비 묶음 하나(모듈 넷, 환산비 0.2 로 잘림), 옛 자리표 Qual 한 대, 반입 미정 한 대.

    옛 판이 저장한 계약 v3 리비전 하나를 0027 로 옮긴 DB 다 — 공통 r1 · 「운영 일정」 r1 · 공식 v1.
    """
    path = tmp_path_factory.mktemp("equipment") / "equipment_availability.duckdb"
    rows = [_equipment_row(f"{SENTINEL}EQ-M{index}", f"{SENTINEL}MAIN", 0.2) for index in range(4)]
    # 38열 개편 분포(Area Code·공정구분·정지/반출이설) — 목록 밖 값은 표지값이라 찍히면 누출이다.
    rows.append(
        _equipment_row(
            f"{SENTINEL}EQ-Q",
            None,
            1.0,
            arrival="2026-02-01",
            qual="2262-04-11",
            area="MI",
        )
    )
    rows.append(
        _equipment_row(
            f"{SENTINEL}EQ-A", None, 1.0, arrival=None, qual=None, status=None, area="부대"
        )
    )
    # 사용기준이 EDP 인 호기는 HBM 과 함께 센다(2026-10-08 사용자 결정) — 줄에 따로 센다.
    rows.append(
        _equipment_row(
            f"{SENTINEL}EQ-E",
            None,
            1.0,
            usage="EDP",
            area=f"{SENTINEL}AREA",
            line=" pkg ",
            relocation="2099-01-01",
        )
    )
    # 사용기준이 HBM·EDP 가 아닌 호기 — 값은 표지값이라 찍히면 누출이다.
    rows.append(
        _equipment_row(
            f"{SENTINEL}EQ-U", None, 1.0, usage=f"{SENTINEL}USAGE", area=None, line=f"{SENTINEL}LT"
        )
    )
    # 일정 미정 셈에 들지 않는(사용기준 빈 칸) 호기에 정지일정을 둔다 — 그 셈을 흔들지 않는다.
    rows.append(
        _equipment_row(f"{SENTINEL}EQ-B", None, 1.0, usage=None, area=None, stop="2026-03-01")
    )
    _legacy_equipment_database(path, [(1, None, rows)])
    return path


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = checks.main([*argv, "--today", TODAY.isoformat()])
    return code, capsys.readouterr().out


def _assert_no_leak(output: str) -> None:
    assert SENTINEL not in output
    for value in LEGACY_VALUES.values():
        assert f"{value}" not in output
        assert f"{value:,}" not in output
        assert f"{value:.2f}" not in output


def test_db_checks_print_aggregates_and_never_the_planted_names(
    simulation_db: Path, equipment_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = (_md5(simulation_db), _md5(equipment_db))

    code, output = _run(
        capsys,
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(equipment_db),
    )

    assert code == 0
    _assert_no_leak(output)
    # 읽기만 했다 — 파일이 한 바이트도 바뀌지 않는다.
    assert (_md5(simulation_db), _md5(equipment_db)) == before
    for heading in ("### 8-1.", "### 8-2.", "### 8-3.", "### 8-4.", "### 8-11."):
        assert heading in output
    assert "### 8-5." not in output  # BigDataQuery 는 따로 부를 때만
    assert "### 8-9." not in output  # HOME 월 축 블록은 걷었다
    # 경로는 찍지 않고 파일 이름만.
    assert str(simulation_db.parent) not in output
    assert "`capa_simulation.duckdb`" in output
    # 소요대수는 원천에 값이 차면 대조까지 간다.
    assert "신규 경로 키 72 중 원천 경로에 있는 키 72 (100.00%)" in output
    # 저장·발행 검사가 알리고 목록 관리 「점검」 이 세는 「소요대수에 들지 않은 수요」를 같은 셈으로
    # 센다.
    assert "- 소요대수에 들지 않은 수요(리비전 1 전체 기간) — " in output
    assert f"| 경로 키 {len(REQB_COLUMNS)} · 같은 경로 반복을 접음 | 72 |" in output
    # 기존 값이 표지값 하나라 60 배 무리가 없다 — 가르기는 한 줄로 끝난다.
    assert "- ≈60 배 가르기 — 비율이 정의된 경로 키 72 가운데 ≈60 이 없어 건너뛴다" in output
    # ST 정의 대조는 ≈60 무리와 무관하게 늘 찍힌다. 내장 시드는 Main 은 UPEH, MI 는 ST 만 적는다.
    assert f"{ST_DEFINITION_LINE} — UPEH·ST 가 둘 다 양수인 행 0" in output
    # Chip 부하량은 정식 대조 표의 한 줄이다. 답이 난 탐색 비율(GOOD_DIE 등)은 더 찍지 않는다.
    assert "| Chip `Plan_Chip(K개)` | 24 |" in output
    assert "GOOD_DIE` ÷" not in output
    assert "Plan_Chip(K개) · GOOD_DIE" not in output
    assert "계획 줄×WF 구분" in output  # PCB 절
    # PCB 한 매당 Unit 분포는 두 계산의 차가 아니라 원천 값의 분포라 찍지 않는다.
    assert "한 매당" not in output
    # 설비 — 잘린 환산비·옛 자리표·일정 미정.
    assert "| **모듈 행 환산비 0.2** — 다시 입력할 행 | 4 |" in output
    assert "| Main 설비 묶음 / 그 가운데 모듈 환산비 합이 1 이 아닌 묶음(±0.01) | 1 / 1 |" in output
    assert "| Qual일정 = 2262-04-11 (공식 일정 리비전의 원천, 이제 빈 Qual 로 읽음) | 1 |" in output
    assert "반입 미정 1대(1행) · Qual 미정 1대(1행)" in output
    assert "옛 자리표 2262-04-11 에서 온 것 1행" in output
    assert (
        "HBM 6행 · EDP 1행 · 다른 값 1행 · 빈 칸 1행 / 가용대수에서 빠지는 설비 2대(설비 6대 중)"
        in output
    )
    # 38열 개편 분포 — 계약 이름만 적고 목록 밖 값은 종류 수로 접는다(대소문자·공백은 무시).
    assert "| Area Code(classification_1) = Main | 4 |" in output
    assert "| Area Code(classification_1) = MI | 1 |" in output
    assert "| Area Code(classification_1) = 부대 | 1 |" in output
    assert "| Area Code(classification_1) 빈 칸 | 2 |" in output
    assert "| Area Code(classification_1) 그 밖 — 행 / 종류 | 1 / 1 |" in output
    assert "| 공정구분(line_type) = PKG | 1 |" in output
    assert "| 공정구분(line_type) 그 밖 — 행 / 종류 | 8 / 2 |" in output
    assert "| 설비가동현황(classification_3, 계약에서 빠짐) 값 있는 행 | 0 |" in output
    assert "| 정지일정(removal_date) 값 있는 행 / 오늘 전 | 1 / 1 |" in output
    assert "| 반출/이설일정(relocation_date) 값 있는 행 / 오늘 전 | 1 / 0 |" in output
    # 픽스처는 마이그레이션 23 까지 올린 뒤 저장했다 — 개편 전 리비전이 없다.
    assert "| 개편 전 마지막 리비전(설비 마이그레이션 23 적용 전 저장) 번호 | 없음 |" in output
    assert (
        "| **개편 전 마지막 리비전의 정지일정·반출/이설일정 둘 다 있는 행** — 0 이어야 함 | - |"
        in output
    )
    assert (
        "| 공식 일정 리비전의 정지일정·반출/이설일정 둘 다 있는 행 (개편 뒤 저장 가능 — 정보) | 0 |"
        in output
    )
    assert "| Qual상태(qual_confirmation_status) = 완료 | 8 |" in output
    assert "| Qual상태 빈 칸 | 1 |" in output
    # 설비 시나리오 이관 확인(0027) — 이관 직후: 시나리오 하나, 이관 리비전 = 이관 전 리비전.
    assert "| 공식 일정 리비전 | 공식 v1 → 이관 시나리오 r1 |" in output
    assert "| 공식 일정 리비전 비가동 일정 | 0 |" in output
    assert "| 설비 시나리오 | 1 |" in output
    assert "| 이관 시나리오(operations) 리비전 / 그 가운데 이관(legacy) | 1 / 1 |" in output
    assert "| 이관 전 설비 리비전(이관 경계 1행) — 이관 리비전 수와 같아야 함 | 1 |" in output
    assert "| **경계 뒤 계약 v3 공통(옛 배포로 저장한 흔적)** — 0 이어야 함 | 0 |" in output
    assert "| 공식 일정 리비전의 일정 없음 호기 / 고아 일정 행(이관 직후 0) | 0 / 0 |" in output


def test_the_both_dates_check_looks_at_the_last_revision_saved_before_0023(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """「0 이어야 함」은 개편 전 마지막 리비전만 잰다 — 개편 뒤에는 정지·반출/이설을 함께 저장할
    수 있어(2026-10-16 결정) 최신 리비전의 수는 정보 줄이다. 시각만 옮겨 r1 을 0023 전, r2 를
    뒤로 둔다."""
    path = tmp_path / "equipment_availability.duckdb"
    both = {"stop": "2026-03-01", "relocation": "2026-04-01"}
    _legacy_equipment_database(
        path,
        [
            (
                count,
                created_at,
                [
                    _equipment_row(f"{SENTINEL}EQ-{index}", None, 1.0, **both)
                    for index in range(count)
                ],
            )
            for count, created_at in ((1, "2026-01-01"), (2, "2026-03-01"))
        ],
    )
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "UPDATE equipment_meta.schema_migration SET applied_at = TIMESTAMP '2026-02-01' "
            "WHERE version = 23"
        )

    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(path),
    )

    assert code == 0
    _assert_no_leak(output)
    assert "| 개편 전 마지막 리비전(설비 마이그레이션 23 적용 전 저장) 번호 | 1 |" in output
    assert (
        "| **개편 전 마지막 리비전의 정지일정·반출/이설일정 둘 다 있는 행** — 0 이어야 함 | 1 |"
        in output
    )
    assert (
        "| 공식 일정 리비전의 정지일정·반출/이설일정 둘 다 있는 행 (개편 뒤 저장 가능 — 정보) | 2 |"
        in output
    )


def _summary_keys(
    capsys: pytest.CaptureFixture[str], simulation: Path, equipment: Path
) -> dict[str, str]:
    """`--only env,equipment` 요약의 키별 줄(확인 코드 포함)."""
    code, output = _run(
        capsys,
        "--only",
        "env,equipment",
        "--database",
        str(simulation),
        "--equipment-database",
        str(equipment),
    )
    assert code == 0
    _assert_no_leak(output)
    return {line.split(" ", 2)[1]: line for line in _summary(output)}


def test_a_common_only_v4_save_keeps_the_8_1_and_8_4_keys(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """회귀(설계 5장) — 일정은 그대로 두고 공통만 계약 v4 로 저장한 직후에도 8-1·8-4 요약 키가 저장
    전과 같다. 공통 칸 수는 공통 최신(이제 v4 r2)에서, 일정 칸 수(Q 자리표·D·일정 미정·비가동)는
    공식 일정 리비전(아직 이관 리비전 「운영 일정」 r1 — 그 원천 옛 r1)에서 센다."""
    copied = tmp_path / "equipment_availability.duckdb"
    shutil.copyfile(equipment_db, copied)
    before = _summary_keys(capsys, simulation_db, copied)

    repository = DuckDBEquipmentRepository(copied)
    official = repository.load_official_snapshot()
    assert official is not None and official.schedule is not None
    equipment = official.equipment.copy()
    # 담당자는 모듈 묶음이 저장 때 같아야 하는 칸이라(2026-11-12 답 3-3) 0번 줄의 묶음 모든 줄을
    # 함께 바꾼다 — 한 모듈만 바꾸면 저장이 묶음 갈림으로 막힌다.
    parents = equipment["Main 설비"].astype("string")
    group = parents.eq(parents.iloc[0]).fillna(False).astype(bool)
    group.iloc[0] = True
    equipment.loc[group, "담당자"] = "담당 바뀜"
    result = repository.save_equipment(
        EquipmentSaveRequest(
            baseline=official.baseline,
            equipment=equipment,
            downtime=official.downtime,
            equipment_scenario_id="operations",
            base_common_revision_id=official.revision.revision_id,
            base_schedule_revision_id=official.schedule.schedule_revision_id,
        )
    )
    assert result.common is not None and result.common.revision_no == 2
    assert result.schedule is None and result.release_no is None
    after = _summary_keys(capsys, simulation_db, copied)

    assert after["8-1"] == before["8-1"]
    assert after["8-4"] == before["8-4"]
    assert after["8-4"].startswith("- 8-4 M 9 = ")
    assert after["8-4s"] == before["8-4s"]


def test_the_usage_line_counts_rows_starting_with_the_watched_prefix_but_prints_no_value(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """2026-11-05 사용자 답 — 셈 규칙은 그대로(정확히 같은 값만 센다)이고 앞글자만 같은 줄의 수를
    받는다. 공백 · 대소문자는 셈과 같이 접고, 뒤에 붙은 것만 앞글자로 치지 않는다. 값은 찍지 않고,
    요약 8-4u 는 사내 자가 점검에 걸리는 글자를 싣지 않으며 칸의 합이 스스로 선다."""
    path = tmp_path / "equipment_availability.duckdb"
    _legacy_equipment_database(
        path,
        [
            (
                1,
                None,
                [
                    _equipment_row(f"{SENTINEL}EQ-1", None, 1.0),
                    _equipment_row(f"{SENTINEL}EQ-2", None, 1.0, usage=f"HBM{SENTINEL}"),
                    _equipment_row(f"{SENTINEL}EQ-3", None, 1.0, usage=f" hbm{SENTINEL} "),
                    _equipment_row(f"{SENTINEL}EQ-4", None, 1.0, usage=f"{SENTINEL}HBM"),
                    _equipment_row(f"{SENTINEL}EQ-5", None, 1.0, usage="EDP"),
                    _equipment_row(f"{SENTINEL}EQ-6", None, 1.0, usage=None),
                ],
            )
        ],
    )

    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(path),
    )

    assert code == 0
    _assert_no_leak(output)
    assert (
        "HBM 1행 · EDP 1행 · 다른 값 3행 · 빈 칸 1행 / 가용대수에서 빠지는 설비 4대(설비 6대 중) · "
        "다른 값 가운데 HBM 으로 시작하는 줄 2행"
    ) in output
    lines = _summary(output)
    usage = next(line for line in lines if line.startswith("- 8-4u "))
    assert _uncoded([usage]) == ["- 8-4u 행 6 = H 1 + E 1 + 앞 2 + 다른 1 + 빈 1 · 뺌 4/6"]
    assert not _self_check_pattern().search(usage)
    assert checks.check_transcript([usage]) == []
    assert checks.check_transcript([usage.replace("앞 2", "앞 3")]) != []


def test_the_usage_note_says_why_when_it_could_not_count() -> None:
    """세지 못한 까닭은 8-4u 칸에 그대로 선다 — 줄이 빠지면 옮겨 적는 쪽이 못 알아본다."""
    assert checks._usage_basis_note({"skip": "건너뜀"}) == "- 8-4u 건너뜀"
    assert checks._usage_basis_note({"skip": "실패(ValueError)"}) == "- 8-4u 실패(ValueError)"


def test_the_migration_check_line_is_carried_and_checked(
    simulation_db: Path, equipment_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """8-4s(설비 시나리오 이관 확인)도 확인 코드가 붙고 `--check-summary` 가 키로 알아본다 — 코드를
    떼면 「확인 코드가 없다」, 수 하나를 바꾸면 「맞지 않는다」."""
    line = _summary_keys(capsys, simulation_db, equipment_db)["8-4s"]
    assert checks.check_transcript([line]) == []
    body = line.rsplit(" #", 1)[0]
    assert "확인 코드(`#NN`)가 없다" in checks.check_transcript([body])[0]
    assert checks.check_transcript([line.replace("G0", "G8")]) != []


def test_a_copy_below_the_code_is_not_sent_to_the_app(tmp_path: Path) -> None:
    """8-1 — 버킷 사본이 코드보다 낮으면(운영 앱의 첫 저장 전) 앱을 띄우라고 하지 않는다. 운영 DB
    자리가 낮을 때만 4-2 의 「앱을 띄워 …」 다(런북 7-8 · 8장)."""
    copy = tmp_path / "capa_simulation.duckdb"
    copy.write_bytes(b"")
    lower = checks._migration_line("시뮬레이션 DB", copy, [1, 36], [1, 36, 37, 38])
    assert "(최고 36 · 코드 38, **코드보다 낮다** — 사본이라 앱을 띄워 올리지 않는다" in lower
    assert "4-2" not in lower

    operational = checks._migration_line("시뮬레이션 DB", DUCKDB_PATH, [36], [36, 38])
    assert "**코드보다 낮다** — 앱을 띄워 그 DB 를 여는 화면을 연 뒤 다시(4-2)" in operational
    assert "코드와 같다" in checks._migration_line("시뮬레이션 DB", copy, [36, 38], [36, 38])


def test_an_error_message_carrying_names_is_reported_by_kind_only(
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """이 앱의 검증 오류 문구에는 설비명·공정명이 실린다. 스크립트는 예외 종류만 적는다."""

    def broken(*_args: object, **_kwargs: object) -> pd.DataFrame:
        raise ValueError(f"{SENTINEL}EQ-M0 의 일정이 틀렸습니다")

    monkeypatch.setattr(checks, "read_merged", broken)
    monkeypatch.setattr(checks, "calculate_unit_capacity", broken)

    code, output = _run(
        capsys,
        "--only",
        "legacy,equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(equipment_db),
    )

    assert code == 0
    _assert_no_leak(output)
    # 원천 데이터셋이 하나뿐이라 건너뛸 곳이 없다 — 그것으로 돌아와 멈춘 단계와 종류, 6-3 a 와
    # 같은 자리만 적는다. 기준정보 연결 오류가 아니라 꼴은 `-` 다(본문 줄에는 붙이지 않는다).
    with duckdb.connect(str(simulation_db), read_only=True) as connection:
        [(seed,)] = connection.execute("SELECT dataset_id FROM app_meta.dataset").fetchall()
    place = _revision_one_place(simulation_db, str(seed))
    assert (
        f"- 신규 소요대수 계산이 멈췄다 — 대당 Capa 실패(ValueError) · {place}. 대조하지 않았다"
    ) in output
    assert "(리비전 1 계산이 서는 것이 없어 가장 최근 것으로 돌아왔다)" in output
    assert re.search(
        rf"^- 8-2R 대당 Capa 실패\(ValueError\) {place} - #\d\d$", output, re.MULTILINE
    )
    assert "- 일정 미정 — 실패(ValueError)" in output


def test_unrouted_load_branches_name_only_the_contract_vocabulary() -> None:
    """경로 없는 부하의 갈래는 사유와 계약 어휘만 이름으로 찍는다. 그 밖의 WF 구분은 「그 밖」으로
    묶고, 규칙상 미사용(EDP-TSV 의 PKG 같은 것)은 갈래에는 찍되 건수에는 넣지 않는다."""
    required = pd.DataFrame()
    required.attrs["unrouted_required_loads"] = pd.DataFrame(
        {
            **{key: ["X"] * 4 for key in LOAD_KEYS},
            "소요기준": ["CHIP", "CHIP", "PKG", "PKG"],
            "WF 구분": ["BUFFER", SENTINEL, "", ""],
            "부하량": [1.0, 2.0, 3.0, 4.0],
            "제외사유": [
                UNROUTED_KEY_MISMATCH_REASON,
                UNROUTED_UNKNOWN_PRODUCT_REASON,
                UNROUTED_KEY_MISMATCH_REASON,
                UNROUTED_UNUSED_REASON,
            ],
        }
    )

    notes: list[str] = []
    lines = checks._left_out_lines(required, notes)
    text = "\n".join(lines)

    assert "경로에 닿지 않은 계획 부하 3" in lines[0]
    assert "키 어긋남 · CHIP · BUFFER 1" in text
    assert "REQB 에 없는 제품 · CHIP · 그 밖 1" in text
    assert "키 어긋남 · PKG · (PKG) 1" in text
    assert "규칙상 미사용 · PKG · (PKG) 1" in text
    assert SENTINEL not in text
    # 전송용 요약 — 세는 갈래만 짧은 이름으로 더한 줄 안 식(합 = 경로에 닿지 않음)과 규칙상 미사용.
    assert notes == [
        "- 8-2X 0 · 0 · 3 · 0",
        "- 8-2B 3 = K·CHIP·BUFFER 1 + K·PKG·(PKG) 1 + P·CHIP·? 1 · U 1",
    ]
    assert checks.check_transcript(checks.summary_lines(notes)) == []
    assert SENTINEL not in "\n".join(notes)


def test_many_unrouted_branches_keep_the_summary_line_short() -> None:
    """갈래가 많아도 요약 줄은 큰 갈래 셋과 「그 밖 n갈래 m」 뿐이고 줄 안 식의 합은 그대로 선다."""
    reasons = [UNROUTED_KEY_MISMATCH_REASON, UNROUTED_UNKNOWN_PRODUCT_REASON]
    divisions = ["BUFFER", "CORE", "TOP", "DUMMY", "MASTER"]
    rows = [
        (reason, division)
        for index, division in enumerate(divisions)
        for reason in reasons
        for _ in range(index + 1)
    ]
    required = pd.DataFrame()
    required.attrs["unrouted_required_loads"] = pd.DataFrame(
        {
            **{key: ["X"] * len(rows) for key in LOAD_KEYS},
            "소요기준": ["CHIP"] * len(rows),
            "WF 구분": [division for _, division in rows],
            "부하량": [1.0] * len(rows),
            "제외사유": [reason for reason, _ in rows],
        }
    )

    notes: list[str] = []
    checks._left_out_lines(required, notes)

    assert notes[1] == (
        "- 8-2B 30 = K·CHIP·MASTER 5 + P·CHIP·MASTER 5 + K·CHIP·DUMMY 4 + 그 밖 7갈래 16 · U 0"
    )
    assert checks.check_transcript(checks.summary_lines(notes)) == []


def test_an_unknown_demand_basis_is_counted_not_named(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_reqb SET "소요기준" = ? WHERE source_row_no = 1',
            [f"{SENTINEL}BASIS"],
        )

    code, output = _run(capsys, "--only", "reqb", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert "- 그 밖의 소요기준 1종 1행 1공정(값은 적지 않는다)" in output


def test_the_withdrawn_home_block_is_no_longer_a_choice(capsys: pytest.CaptureFixture[str]) -> None:
    """8-9(`home`)는 닫을 조건이 리뷰마다 서서 걷었다 — 고르면 모르는 블록으로 멈추고 DB 를 열지
    않는다. 지난 압축본의 `8-9` 줄은 다른 요약 줄처럼 그대로 셈한다(리뷰 202611131000 의 꼴)."""
    code, output = _run(capsys, "--only", "home")

    assert code == 2
    assert "모르는 블록: ['home']" in output
    assert "home" not in checks.CHECKS and "home" not in checks.DEFAULT_CHECKS
    old = "- 8-9 14 · 포함 0 = 0 + 0 · 뺌 0"
    coded = f"{old} #{checks.summary_code(checks._summary_body(old))}"
    assert checks.check_transcript([coded]) == []
    assert checks.check_transcript([coded.replace("포함 0 = 0", "포함 1 = 0")]) != []


def _plant_sixty_fold(path: Path) -> tuple[int, int, int]:
    """원천 `소요대수` 를 신규 × 60(MI 공정 전부 · WF 공정의 202607 이후) 또는 × 1 로 다시 싣는다.

    표지값도 더 심는다 — 계약 밖 `WF 구분`(내장 시드의 `Base`)과 원천에만 있는 `메이커`·`모델명`.
    돌려주는 것은 (≈60 키, MI 키, WF 공정의 ≈1 키).
    """
    with duckdb.connect(str(path)) as connection:
        tables = connection.execute(
            "SELECT table_schema, table_name FROM information_schema.columns "
            "WHERE column_name = 'WF 구분' AND table_schema IN ('raw_data', 'rev_data', 'ref_data')"
        ).fetchall()
        for schema, table in tables:
            connection.execute(
                f'UPDATE {schema}.{table} SET "WF 구분" = ? WHERE "WF 구분" = ?',
                [f"{SENTINEL}WF", "Base"],
            )
        connection.execute(
            'UPDATE raw_data.core_data SET "메이커" = ?, "모델명" = ?',
            [f"{SENTINEL}MAKER", f"{SENTINEL}MODEL"],
        )
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation, _, _ = checks._open_read_only(path)
    source = checks.load_source(session)
    session.close()
    assert source is not None
    core = build_q_core_data(source.raw, load_core_data_contract())
    required = checks._required_equipment(source.tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)

    def keyed(frame: pd.DataFrame) -> pd.DataFrame:
        keys = pd.DataFrame(
            {key: frame[key].astype("string").str.strip() for key in REQB_COLUMNS},
            index=frame.index,
        )
        keys["생산계획년월"] = pd.to_numeric(frame["생산계획년월"]).astype("Int64").astype("string")
        return keys

    route = keyed(core.loc[core["Area_Name"].notna()])
    route["_행"] = route.index
    fresh = keyed(required).assign(신규=required["소요대수"].to_numpy())
    merged = route.merge(fresh, on=REQB_COLUMNS, how="inner")
    sixty = merged["Area_Name"].eq("MI") | (
        merged["소요기준"].eq("WF") & merged["생산계획년월"].ge("202607")
    )
    merged["기존"] = merged["신규"] * sixty.map({True: 60.0, False: 1.0})
    with duckdb.connect(str(path)) as connection:
        row_numbers = [
            int(row[0])
            for row in connection.execute(
                "SELECT source_row_no FROM raw_data.core_data ORDER BY source_row_no"
            ).fetchall()
        ]
        connection.execute('UPDATE raw_data.core_data SET "소요대수" = NULL')
        connection.executemany(
            'UPDATE raw_data.core_data SET "소요대수" = ? WHERE source_row_no = ?',
            [
                [float(value), row_numbers[int(index)]]
                for index, value in zip(merged["_행"], merged["기존"], strict=True)
            ],
        )
    wf_agree = int((merged["소요기준"].eq("WF") & ~sixty).sum())
    return int(sixty.sum()), int(merged["Area_Name"].eq("MI").sum()), wf_agree


def test_the_sixty_fold_group_is_localized_by_counts_only(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """일부러 만든 ×60 무리(MI 공정 전부 · WF 공정의 뒤 여섯 달)를 가르기가 찾는다. 값은 안 샌다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    suspects, mi_keys, wf_agree = _plant_sixty_fold(path)
    total = 72
    assert 0 < wf_agree < suspects < total

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert "Base" not in output
    assert "**소요대수 ≈60 배 가르기**" in output
    assert (
        f"- 비율이 정의된 경로 키 {total} — ≈60 {suspects}(그 가운데 60 ±0.1% 안 {suspects}) · "
        f"≈1 {total - suspects} · 그 밖 0 · 비율이 정의되지 않은 키 0"
    ) in output
    # 속성 — MI 경로는 전부 ≈60 이다. 계약 밖 WF 구분은 이름 없이 종류 수만.
    assert f"| MI 경로 | {mi_keys} | 0 | 0 |" in output
    assert "| WF 구분 CORE |" in output
    assert "| WF 구분 그 밖(1종) |" in output
    # 공정 — WF 공정 하나가 섞였고, 달이 그것을 가른다. 설비 칸은 값이 하나라 못 가른다.
    assert "**≈60 과 ≈1 이 섞임 1**" in output
    assert "| `생산계획년월` | 1 | 0 | 0 |" in output
    assert "| `제품정보` | 0 | 1 | 0 |" in output
    assert "| `메이커` | 0 | 1 | 0 |" in output
    # 인자 — ST(MI)·RUN_DAY(달×공정)는 ≈1 을 건드리지 않고 고치고, 공정 단위 모듈수는 WF 공정의
    # ≈1 키를 같이 어긋나게 한다.
    assert re.search(rf"\| ST \| MI \| {mi_keys} / 0 \|.*\| {mi_keys} / {mi_keys} \| 0 \|", output)
    assert re.search(rf"\| RUN_DAY \| 전부 \|.*\| {suspects} / {suspects} \| 0 \|", output)
    assert re.search(rf"\| 모듈수 \| 전부 \|.*\| {mi_keys} / {suspects} \| {wf_agree} \|", output)
    # 원천 범주 칸 — 표지값 모델명 하나를 두 무리가 같이 쓴다(값은 적지 않는다).
    assert "| `모델명` | 1 / 1 / 0 | 1 | 0 (0키) | 0 | - |" in output


def test_the_st_definition_line_reads_upeh_times_minutes_st_over_sixty(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """두 칸이 다 있는 행을 심는다 — MI 는 정의대로(UPEH = 60 ÷ ST → 1), Main 은 초로 적은 ST(→ 60).

    MI 와 Main 은 따로 찍힌다 — 계산에 쓰지 않는 Main 의 ST 가 MI 분포를 가리지 않는다. 분포·개수만
    찍고 판정하지 않는다. 값은 새지 않는다.
    """
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_upeh SET "UPEH" = 60.0 / "ST" WHERE "Area_Name" = ? AND "ST" > 0',
            ["MI"],
        )
        connection.execute(
            'UPDATE rev_data.rq_upeh SET "ST" = 3600.0 / "UPEH" '
            'WHERE "Area_Name" = ? AND "UPEH" > 0',
            ["Main"],
        )
        mi, main = (
            int(
                connection.execute(
                    "SELECT count(*) FROM rev_data.rq_upeh AS u "
                    "JOIN app_meta.scenario_revision AS r USING (revision_id) "
                    'WHERE r.revision_no = 1 AND u."Area_Name" = ?',
                    [area],
                ).fetchone()[0]  # type: ignore[index]
            )
            for area in ("MI", "Main")
        )
    assert mi > 0 and main > mi

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    lines = [line for line in output.splitlines() if line.startswith(ST_DEFINITION_LINE)]
    assert lines == [
        f"{ST_DEFINITION_LINE} — MI {mi} · p5 · 중앙 · p95 1 · 1 · 1 · 1 ±5% 안 {mi} / "
        f"Main(계산에 쓰지 않음) {main} · p5 · 중앙 · p95 60 · 60 · 60 · 1 ±5% 안 0"
    ]
    # 리비전 1 에 MI 행이 있으면 대신 보지 않고 요약 꼴도 예전 그대로다.
    assert ST_FALLBACK_LINE not in output
    assert re.search(rf"^- 8-2T {mi} · 1 · {mi} #\d\d$", output, re.MULTILINE)


ST_FALLBACK_LINE = (
    "- ST 정의 대조(대신) — 리비전 1 에 UPEH·ST 가 둘 다 양수인 MI 행이 없어 가장 최근에 "
    "저장한 리비전 가운데 그런 MI 행이 있는 것"
)


def _add_upeh_revision(path: Path, *, mi_area: str = "MI") -> int:
    """리비전 1 은 그대로 두고(내장 시드는 MI 행에 ST 만 적는다) 같은 시나리오에 리비전 하나를
    더한다 — `RQ_UPEH` 만 싣고 MI 행 UPEH 를 `60 ÷ ST`(정의대로 → 1)로 채운다. `mi_area` 를 바꾸면
    그 행의 Area 를 그 글로 적는다(MI 행이 없는 리비전). 그 행 수를 낸다.

    대신 볼 리비전은 `RQ_UPEH` 만 읽으므로 나머지 표는 싣지 않는다 — 표지값 이름을 심은 시드는
    프리셋 공정과 맞지 않아 저장소의 리비전 저장을 지나지 못한다."""
    table = REVISION_TABLES["RQ_UPEH"]
    mi = """lower(trim("Area_Name")) = 'mi' AND "ST" > 0"""
    with duckdb.connect(str(path)) as connection:
        row = connection.execute(
            "SELECT scenario_id, min_by(revision_id, revision_no), max(revision_no) "
            "FROM app_meta.scenario_revision GROUP BY scenario_id"
        ).fetchone()
        assert row is not None
        scenario_id, parent, number = str(row[0]), str(row[1]), int(row[2])
        revision_id = f"st-{number + 1}"
        # 만든 시각은 앞 리비전보다 늘 뒤다(같은 시각이면 차례가 id 로 갈린다).
        connection.execute(
            "INSERT INTO app_meta.scenario_revision (revision_id, scenario_id, revision_no, "
            "revision_name, parent_revision_id, reference_hash, created_at) "
            "SELECT ?, ?, ?, ?, ?, reference_hash, created_at + to_seconds(?) "
            "FROM app_meta.scenario_revision WHERE revision_id = ?",
            [revision_id, scenario_id, number + 1, f"ST {number + 1}", parent, number, parent],
        )
        connection.execute(
            f"INSERT INTO rev_data.{table} SELECT * REPLACE (? AS revision_id, "
            f'CASE WHEN {mi} THEN 60.0 / "ST" ELSE "UPEH" END AS "UPEH", '
            f'CASE WHEN {mi} THEN ? ELSE "Area_Name" END AS "Area_Name") '
            f"FROM rev_data.{table} WHERE revision_id = ?",
            [revision_id, mi_area, parent],
        )
        count = connection.execute(
            f"SELECT count(*) FROM rev_data.{table} WHERE revision_id = ? AND {mi}", [parent]
        ).fetchone()
        assert count is not None
        return int(count[0])


def test_the_st_definition_falls_back_to_the_latest_revision_with_mi_rows(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`202610231430` 리뷰 사외 요청 5 — 리비전 1 `RQ_UPEH` 에 UPEH·ST 가 둘 다 양수인 MI 행이 없어
    정의 대조가 판정 불가였다. 가장 최근에 저장한 리비전 가운데 그런 MI 행이 있는 것을 대신 보고
    그 차례(저장 차례 k/N — 이름·번호는 찍지 않는다)를 함께 찍는다. 요약 첫 칸은 늘 리비전 1 의
    수다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    mi = _add_upeh_revision(path)
    assert mi > 0

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert f"{ST_DEFINITION_LINE} — UPEH·ST 가 둘 다 양수인 행 0" in output
    fallback = [line for line in output.splitlines() if line.startswith(ST_FALLBACK_LINE)]
    assert fallback == [
        f"{ST_FALLBACK_LINE}(저장 차례 2/2)의 `RQ_UPEH` — MI {mi} · p5 · 중앙 · p95 1 · 1 · 1 · "
        f"1 ±5% 안 {mi} / Main(계산에 쓰지 않음) 0"
    ]
    summary = next(line for line in _summary(output) if line.startswith("- 8-2T "))
    assert re.fullmatch(rf"- 8-2T 0 · 대신 2/2 · {mi} · 1 · {mi} #\d\d", summary)
    # 확인 코드는 그 줄의 수(대신 칸의 k/N 포함)로 다시 셈한다 — 사외 `--check-summary` 가 잡는다.
    assert checks.check_transcript([summary]) == []
    assert checks.check_transcript([summary.replace("2/2", "1/2")]) != []


def test_the_st_definition_says_when_no_revision_has_mi_rows(
    simulation_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """리비전이 하나뿐이고 그것에 MI 행이 없으면 대신 볼 것이 「없음」 이라고 찍는다."""
    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    assert f"{ST_FALLBACK_LINE} — 없음" in output
    summary = next(line for line in _summary(output) if line.startswith("- 8-2T "))
    assert re.fullmatch(r"- 8-2T 0 · 대신 없음 #\d\d", summary)


def test_the_st_reference_skips_revisions_without_mi_rows(
    simulation_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """후보는 UPEH·ST 가 둘 다 양수인 MI 행이 있을 법한 리비전이고, MI 행이 없으면 건너뛴다 — 그보다
    앞에 저장한 MI 행 리비전을 고른다. 리비전 1 은 고르지 않는다. Main 행만 양수인 리비전은 후보
    SQL 이 걸러 `RQ_UPEH` 를 읽지도 않는다(사내 리비전 수십 개마다 큰 표를 읽던 비용 — 8장 시간
    예산)."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    _add_upeh_revision(path)
    _add_upeh_revision(path, mi_area="Main")
    loaded: list[str] = []
    from capa_simulation.persistence._sql_helpers import load_frame as real_load_frame

    def counting_load_frame(*args: Any, **kwargs: Any) -> pd.DataFrame:
        loaded.append(str(kwargs.get("owner_id")))
        return real_load_frame(*args, **kwargs)

    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation = duckdb.connect(str(path), read_only=True)
    try:
        assert checks.load_source(session) is not None
        loaded.clear()
        monkeypatch.setattr(checks, "load_frame", counting_load_frame)
        picked = checks.load_st_reference(session)
    finally:
        session.close()
    assert isinstance(picked, checks.StReference)
    assert (picked.order, picked.total) == (2, 3)
    assert len(loaded) == 1


@pytest.mark.parametrize("area", [" mi ", "Mi", "MI"])
def test_the_st_candidates_keep_every_area_the_python_match_reads_as_mi(
    simulation_db: Path, tmp_path: Path, area: str
) -> None:
    """후보 SQL 의 MI 거름은 파이썬 맞춤(`match_key` — 앞뒤 공백 · 대소문자)보다 넓어야 한다 —
    좁으면 대신 볼 리비전을 「없음」 으로 놓친다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    _add_upeh_revision(path, mi_area=area)
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation = duckdb.connect(str(path), read_only=True)
    try:
        assert checks.load_source(session) is not None
        picked = checks.load_st_reference(session)
    finally:
        session.close()
    assert isinstance(picked, checks.StReference)
    assert (picked.order, picked.total) == (2, 2)


def _plant_route_wafers(path: Path) -> int:
    """경로 행의 `WF수(매)` 를 신규 계획 줄 Wafer 부하량 × `Step수` 로 다시 싣는다(STEP 마다 2·3·4).

    계획 행은 그대로 둔다 — 사내처럼 같은 계획 줄 × WF 구분 안에서 경로마다 값이 갈린다. 계획 줄
    값을 신규 계산으로 두므로 경로 키 맞대기의 기존÷신규가 그 경로의 Step수 가 된다. 돌려주는 것은
    갈리는 계획 줄 × WF 구분 칸 수.
    """
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation, _, _ = checks._open_read_only(path)
    source = checks.load_source(session)
    session.close()
    assert source is not None
    core = build_q_core_data(source.raw, load_core_data_contract())
    required = checks._required_equipment(source.tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    plan = [key for key in LOAD_KEYS if key != "소요기준"]
    wafer = required.loc[required["소요기준"].eq("WF")]
    loads = _keyed(wafer, plan).assign(부하량=wafer["부하량"].to_numpy()).drop_duplicates(plan)
    routes = core.loc[core["Area_Name"].notna()]
    merged = _keyed(routes, plan).assign(_행=routes.index).merge(loads, on=plan, how="inner")
    steps = {step: count for count, step in enumerate(sorted(routes["STEP_SEQ"].unique()), 2)}
    merged["Step수"] = routes.loc[merged["_행"], "STEP_SEQ"].map(steps).to_numpy()
    with duckdb.connect(str(path)) as connection:
        row_numbers = [
            int(row[0])
            for row in connection.execute(
                "SELECT source_row_no FROM raw_data.core_data ORDER BY source_row_no"
            ).fetchall()
        ]
        connection.executemany(
            'UPDATE raw_data.core_data SET "Step수" = ?, "WF수(매)" = ? WHERE source_row_no = ?',
            [
                [str(step), float(load) * step, row_numbers[int(index)]]
                for index, load, step in zip(
                    merged["_행"], merged["부하량"], merged["Step수"], strict=True
                )
            ],
        )
    return int(merged.loc[merged["부하량"].gt(0), plan].drop_duplicates().shape[0])


def _keyed(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """맞대기용 키 — 글자는 앞뒤 공백을 떼고 월은 정수 글자로."""
    keyed = pd.DataFrame(
        {key: frame[key].astype("string").str.strip() for key in keys}, index=frame.index
    )
    keyed["생산계획년월"] = pd.to_numeric(frame["생산계획년월"]).astype("Int64").astype("string")
    return keyed


def test_route_wafer_values_are_split_by_the_column_that_carries_them(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """원천 경로 `WF수(매)` 가 Step수 를 따라 갈리면 가르기 표와 신규 맞대기가 그 칸을 짚는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    cells = _plant_route_wafers(path)

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert "**Wafer `WF수(매)` 경로 값**" in output
    # 계획 줄 대조는 그대로 남고, 이제 값 불일치로 떨어진다.
    assert re.search(r"\| Wafer `WF수\(매\)` \| 0 \|.*\| \d+ \| 0 \| 0 \|", output)
    assert (
        f"- 계획 줄 × WF 구분 칸 {cells} 가운데 값이 갈리는 칸 {cells}(위 `값 불일치` 가 여기서 "
        f"난다) · 경로 행(Area_Name 있음)·양수만 남기면 칸 {cells} 가운데 ±0.1% 를 넘게 갈리는 칸 "
        f"**{cells}**"
    ) in output
    # Step수 는 경로마다 하나라 「자명」이고, 계획 줄 칸 안에서 한 값인 Para 는 가르지 못한다.
    assert f"| `Step수` | 0 | 0 | {cells} |" in output
    assert f"| `Para` | 0 | {cells} | 0 |" in output
    # Step수 로 나누면 모든 칸이 한 값이 된다. 칸 안에서 한 값인 Side반영률 은 가를 수 없다.
    assert f"| `Step수` | {cells} | 0 | {cells} | 0 |" in output
    assert f"| `Side반영률` | {cells} | {cells} | 0 | 0 |" in output
    assert "| `Lot 측정률` | " in output
    # 신규(계획 줄 Wafer)와 경로 키로 맞대면 기존÷신규가 WF 경로의 Step수 를 따라간다. 측정률은
    # 1 이 아니어도 따라가지 않는다.
    assert f"| WF 경로 키 {len(REQB_COLUMNS)} · 신규 `부하량` |" in output
    assert re.search(r"\| `Step수` \| (\d+) \| \1 \| \1 \| 0 \| 0 \|", output)
    assert re.search(r"\| `WF측정률` \| (\d+) \| \1 \| 0 \| 0 \| 0 \|", output)
    # 전송용 요약 — Wafer 경로 줄은 갈리는 칸 · 맞대기 중앙 · 가장 잘 따라가는 칸과 그 ≈ 칸 / 칸 ≠1.
    assert re.search(
        rf"^- 8-2W {cells}/{cells} · [\d.]+% · Step수 (\d+)/\1 #\d\d$",
        output,
        flags=re.MULTILINE,
    )


def test_the_legacy_block_counts_blank_cs_rows_dropped_like_the_registration(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """원천에 CS 가 빈 행이 있으면 대조도 등록과 같이 그 행을 빼고 본다 — 뺀 수만 찍는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        for flag, value in (("Y", None), ("N", "  ")):
            connection.execute(
                'UPDATE raw_data.core_data SET "CS" = ? WHERE source_row_no = ('
                "SELECT min(source_row_no) FROM raw_data.core_data "
                'WHERE "계획기초정보여부" = ?)',
                [value, flag],
            )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert (
        "- CS 가 빈 원천 행 2 (계획 1 · 경로 1 · 경로 일부 빠진 남은 계획 줄 0) — 파생에서 뺐다"
        "(등록과 같은 규칙)." in output
    )
    assert "파생 프레임을 만들지 못함" not in output


def test_a_constant_source_custom_under_a_blank_revision_counts_like_a_blank_source(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """0039 전 등록분 — 리비전 표는 모두 빈 값 표지(`-`)인데 원천 `CUSTOM` 칸에 그때 값이 남아 있다.

    대조는 원천을 리비전에 맞춰(`source_custom_aligned`) 원천도 빈 칸인 사본과 같은 수를 찍는다.
    맞추지 않으면 모든 키가 한쪽에만 남는다."""
    paths = {name: tmp_path / name / "capa_simulation.duckdb" for name in ("blank", "constant")}
    for path in paths.values():
        path.parent.mkdir()
        path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(paths["constant"])) as connection:
        assert connection.execute(
            'SELECT count(*) FROM raw_data.core_data WHERE "CUSTOM" IS NOT NULL'
        ).fetchone() == (0,)
        connection.execute('UPDATE raw_data.core_data SET "CUSTOM" = ?', ["DEMO_CUSTOM_A"])
        assert connection.execute(
            'SELECT DISTINCT "CUSTOM" FROM rev_data.rq_pkg_plan'
        ).fetchall() == [("-",)]

    outputs = {}
    for name, path in paths.items():
        code, outputs[name] = _run(capsys, "--only", "legacy", "--database", str(path))
        assert code == 0

    legacy = [line for line in _summary(outputs["blank"]) if line.startswith("- 8-2")]
    assert any(line.startswith("- 8-2L ") for line in legacy)
    assert (
        outputs["constant"].replace(str(paths["constant"]), str(paths["blank"])) == outputs["blank"]
    )


def _summary_line(output: str, key: str) -> str:
    """요약에서 그 키의 줄(확인 코드 뗌) 하나."""
    (line,) = [line for line in _uncoded(_summary(output)) if line.startswith(f"- {key} ")]
    return line


def _seed_copy(simulation_db: Path, tmp_path: Path, name: str) -> Path:
    path = tmp_path / name / "capa_simulation.duckdb"
    path.parent.mkdir()
    path.write_bytes(simulation_db.read_bytes())
    return path


def test_the_plan_row_line_reads_plan_rows_only_where_route_rows_split(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """사용자 요청 F — 원천 경로 행의 `WF수(매)` 가 갈려 정식 Wafer 대조가 그 칸을 `값 불일치` 로
    떨어뜨려도 계획 행(계획기초정보여부 Y · 공정 빈)만 읽는 「계획 행으로 접음」 은 모든 키를 맞대
    요약 `8-2P` 의 `불일치` 가 0 이다(계획 행 값은 그대로 둔 표본)."""
    path = _seed_copy(simulation_db, tmp_path, "routes")
    _plant_route_wafers(path)

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert re.search(r"^\| Wafer `WF수\(매\)` \| 0 \|.*\| [1-9]\d* \| 0 \| 0 \|$", output, re.M)
    assert re.search(
        r"^\| Wafer `WF수\(매\)` · 계획 행 \| [1-9]\d* \|.*\| 0 \| 0 \| 0 \| 0 \|$", output, re.M
    )
    assert "- 계획 행 진단 — 접은 행 24 · 계획 행인데 공정 있음 0행 · " in output
    assert _summary_line(output, "8-2P").startswith("- 8-2P 종류 1 · 불일치 0 · 달 ")


def test_the_custom_kinds_are_counted_on_the_source_before_it_is_aligned(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """원천 CUSTOM 종류 · Capa Code 하나에 둘 이상(8-2P · 8-2K 머리)은 리비전에 맞추기
    (`source_custom_aligned`) **앞**의 원천으로 센다 — 리비전이 모두 빈 값 표지라 대조는 원천을
    표지로 맞춰 보지만(다른 줄은 빈 원천과 같다), 머리 칸은 원천에 실린 값의 수다. 대소문자 · 앞뒤
    공백만 다른 값은 하나로 센다. 값은 찍지 않는다."""
    paths = {name: _seed_copy(simulation_db, tmp_path, name) for name in ("blank", "parts")}
    with duckdb.connect(str(paths["parts"])) as connection:
        first_month = 'SELECT min("생산계획년월") FROM raw_data.core_data'
        for product, value, first in (
            ("%PRODUCT_A", f"{SENTINEL}CU-A", f" {SENTINEL.lower()}cu-a "),
            ("%PRODUCT_B", f"{SENTINEL}CU-B", f"{SENTINEL}CU-C"),
        ):
            connection.execute(
                'UPDATE raw_data.core_data SET "CUSTOM" = ? WHERE "제품정보" LIKE ?',
                [value, product],
            )
            connection.execute(
                'UPDATE raw_data.core_data SET "CUSTOM" = ? WHERE "제품정보" LIKE ? '
                f'AND "생산계획년월" = ({first_month})',
                [first, product],
            )
        assert connection.execute(
            'SELECT DISTINCT "CUSTOM" FROM rev_data.rq_pkg_plan'
        ).fetchall() == [(CUSTOM_BLANK,)]

    outputs = {}
    for name, path in paths.items():
        code, outputs[name] = _run(capsys, "--only", "legacy", "--database", str(path))
        assert code == 0
        _assert_no_leak(outputs[name])

    blank, parts = outputs["blank"], outputs["parts"]
    assert _summary_line(parts, "8-2K") == "- 8-2K 종류 3 · 충돌 0 · Capa둘이상 1"
    assert _summary_line(blank, "8-2K") == "- 8-2K 종류 1 · 충돌 0 · Capa둘이상 0"
    plan_parts = _summary_line(parts, "8-2P").split(" · ", 1)
    plan_blank = _summary_line(blank, "8-2P").split(" · ", 1)
    assert (plan_parts[0], plan_blank[0]) == ("- 8-2P 종류 3", "- 8-2P 종류 1")
    assert plan_parts[1] == plan_blank[1]
    assert (
        "- 원천 CUSTOM 종류 3(Capa Code 가 빈 행 뺌) · Capa Code 하나에 CUSTOM 이 둘 이상인 부품 1"
        in parts
    )

    def without_heads(output: str, path: Path) -> list[str]:
        heads = ("- 8-2P ", "- 8-2K ", "- 원천 CUSTOM 종류 ")
        text = output.replace(str(path), "<db>")
        return [line for line in text.splitlines() if not line.startswith(heads)]

    assert without_heads(parts, paths["parts"]) == without_heads(blank, paths["blank"])


def test_source_custom_counts_skip_blank_codes_and_fold_spellings() -> None:
    """종류는 Capa Code 가 빈 행을 빼고 `normalize_custom_values` 로 센다 — 빈 값은 표지 하나, 앞뒤
    공백 · 대소문자만 다른 것은 하나. 둘 이상은 빈 값이 아닌 CUSTOM 이 갈린 Capa Code 수다."""
    raw = pd.DataFrame(
        {
            "Capa Code": ["K1", "K1", "K2", "K2", "K3", " ", None],
            "CUSTOM": ["A", " a ", "B", "B2", None, "C", "D"],
        }
    )

    assert checks.source_custom_counts(raw) == checks.SourceCustom(kinds=4, split_codes=1)
    assert checks.source_custom_counts(raw.drop(columns="Capa Code")) == checks.SourceCustom(
        kinds=6
    )
    assert checks.source_custom_counts(raw.drop(columns="CUSTOM")) == checks.SourceCustom()


def test_dummy_series_rows_follow_the_app_list_and_count_the_spellings_it_misses() -> None:
    """Dummy 계열은 HOME 집계와 같은 목록 · 게이트로 센다(제품타입이 빈 행은 이름으로). dummy 꼴
    (대소문자 · 공백 · 밑줄 · 붙임표 무시)인데 앱이 보지 않은 행은 `못봄` 이고, EDP-TSV 의 「Dummy」
    이름 행만 뺀다."""
    core = pd.DataFrame(
        {
            "제품타입": ["HBM", "", "HBM", "HBM", "HBM", "EDP-TSV", "EDP-TSV", "DEMO"],
            "WF 구분": [
                "DUMMY",
                "Dummy",
                "Top_Dummy",
                "Top Dummy",
                "top-dummy",
                "Dummy",
                "Top_Dummy",
                "Core",
            ],
        }
    )

    assert checks.dummy_series_rows(core) == checks.DummyRows(dummy=2, top_dummy=1, unrecognized=3)


def test_dummy_rows_of_the_source_reach_the_plan_row_line(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """원천의 Dummy · Top_Dummy 행과 앱 목록 밖 표기(`TOP DUMMY` — 공백) 행이 요약 `8-2P` 의
    `D` · `T` · `못봄` 칸에 행 수로 선다. 이름은 계약 어휘만 찍는다."""
    path = _seed_copy(simulation_db, tmp_path, "dummy")
    picks = (
        ("%PRODUCT_A", "min", "Dummy", "HBM"),
        ("%PRODUCT_B", "min", "Top_Dummy", "HBM"),
        ("%PRODUCT_B", "max", "TOP DUMMY", None),
    )
    counts = []
    with duckdb.connect(str(path)) as connection:
        for product, edge, division, product_type in picks:
            where = (
                f'"제품정보" LIKE ? AND "생산계획년월" = (SELECT {edge}("생산계획년월") '
                "FROM raw_data.core_data)"
            )
            row = connection.execute(
                f"SELECT count(*) FROM raw_data.core_data WHERE {where}", [product]
            ).fetchone()
            assert row is not None and row[0] > 0
            counts.append(int(row[0]))
            connection.execute(
                f'UPDATE raw_data.core_data SET "WF 구분" = ?, '
                f'"제품타입" = coalesce(?, "제품타입") WHERE {where}',
                [division, product_type, product],
            )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert not _self_check_pattern().search(_summary_line(output, "8-2P"))
    dummy, top, missed = counts
    assert _summary_line(output, "8-2P").endswith(f" · D {dummy} · T {top} · 못봄 {missed}")
    assert (
        f"- `WF 구분` Dummy 계열(앱 목록) — Dummy {dummy}행 · Top_Dummy {top}행 · dummy 꼴인데 "
        f"앱이 Dummy 계열로 보지 않은 행 {missed}(EDP 의 Dummy 이름 행 뺌)"
    ) in output
    # 원천만 바꿔 그 키는 한쪽에만 남는다 — 맞대진 꼬리 키가 아니라 8-2C5 `못봄` 에는 들지 않는다.
    assert _summary_line(output, "8-2C5").startswith("- 8-2C5 못봄 0/")


def test_the_tail_keys_count_unseen_dummy_rows_and_the_eds_they_cannot_compare(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """요약 `8-2C5` — 원천 · 리비전 표 모두에서 한 `WF 구분` 을 앱 목록 밖 dummy 꼴(표지 +
    ` DUMMY`)로 바꾸면 그 계획 줄 키는 맞대진 채 꼬리에 남고 그 파생 행은 8-2P `못봄` 이라,
    `못봄` 이 그 꼬리 키 수(8-2C3 `그밖`)만큼 선다. 다른 `WF 구분` 의 첫 세 달 EDS 를 1 로
    두면 Chip 신규는 그대로이고(일반 산식은 EDS 를 쓰지 않는다) (1 − EDS) ÷ EDS 를 견줄 수
    없어 `EDS못견줌` 이 그 키 수다. 이름 · 값은 새지 않고 확인 코드 · `--check-summary` 가
    선다."""
    path = _seed_copy(simulation_db, tmp_path, "unseen-tail")
    with duckdb.connect(str(path)) as connection:
        # 계약 어휘 밖 `WF 구분` 을 dummy 꼴로 바꾼다 — 8-2C3 `그밖` 이 곧 바꾼 꼬리 키다.
        vocabulary = {name.casefold() for name in (*checks.DECLARED_DIVISIONS, TOP_DUMMY_DIVISION)}
        divisions = [
            str(row[0])
            for row in connection.execute(
                'SELECT DISTINCT "WF 구분" FROM raw_data.core_data ORDER BY 1'
            ).fetchall()
        ]
        (renamed,) = [name for name in divisions if name.casefold() not in vocabulary]
        (kept,) = [name for name in divisions if name.casefold() in vocabulary]
        tables = connection.execute(
            "SELECT table_schema, table_name FROM information_schema.columns WHERE column_name = "
            "'WF 구분' AND table_schema IN ('raw_data', 'rev_data', 'ref_data')"
        ).fetchall()
        for schema, table in tables:
            connection.execute(
                f'UPDATE {schema}.{table} SET "WF 구분" = ? WHERE "WF 구분" = ?',
                [f"{SENTINEL} DUMMY", renamed],
            )
        first = 'SELECT min("생산계획년월") + 2 FROM raw_data.core_data'
        connection.execute(
            'UPDATE rev_data.rq_yld SET "EDS_수율" = 1.0 WHERE "WF 구분" = ? '
            f'AND "생산계획년월" <= ({first})',
            [kept],
        )
        row = connection.execute(
            'SELECT count(DISTINCT "생산계획년월") FROM raw_data.core_data WHERE "WF 구분" = ? '
            f'AND "생산계획년월" <= ({first})',
            [kept],
        ).fetchone()
    assert row is not None
    planted = int(row[0])

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    tail = re.search(r"· 밖 (\d+) ·", _summary_line(output, "8-2C"))
    other = re.search(r" \+ 그밖 (\d+)$", _summary_line(output, "8-2C3"))
    missed = re.search(r" · 못봄 (\d+)$", _summary_line(output, "8-2P"))
    assert tail is not None and other is not None and missed is not None
    assert int(missed.group(1)) > 0 and int(other.group(1)) not in {0, planted}
    n = tail.group(1)
    assert (
        _summary_line(output, "8-2C5")
        == f"- 8-2C5 못봄 {other.group(1)}/{n} · EDS못견줌 {planted}/{n} · EDS없음 0/{n}"
    )
    assert (
        "- dummy 꼴인데 앱이 Dummy 계열로 보지 않은 행(8-2P `못봄`)을 가진 밖 키 "
        f"{other.group(1)} · (1 − EDS) ÷ EDS 를 견주지 못한 밖 키(EDS 못 읽음 · 0 이하 · 1 이상 · "
        "신규 0 이하) "
        f"{planted}(그 가운데 EDS 를 읽지 못한 키 0)"
    ) in output

    (line,) = [line for line in _summary(output) if line.startswith("- 8-2C5 ")]
    assert not _self_check_pattern().search(line)
    transcript = tmp_path / "transcript.md"
    transcript.write_text(line, encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 0
    assert capsys.readouterr().out.splitlines() == ["확인 코드가 있는 줄 1 · 맞지 않는 것 0"]
    slipped = line.replace(f"못봄 {other.group(1)}/", f"못봄 {int(other.group(1)) + 1}/", 1)
    transcript.write_text(slipped, encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 1


def test_the_conflict_line_puts_out_of_key_groups_before_the_rest(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """요약 `8-2K` 의 충돌은 리비전에 맞춘 원천을 등록과 같은 길로 다시 파생해 센 묶음이고, 키밖
    (업무 키 밖 구분 칸 하나로 갈림)과 그 밖(재적재 등)을 그 차례로 둔다.

    제품 A 의 첫 달 행은 Capa Code 를 새로 달고 `구분_Chip` 을 두 배로 — `RQ_CHIP_QTY` ·
    `RQ_CHIP_EQ` 에서 한 묶음씩 Capa Code 로 갈린다(키밖 2). 제품 B 의 한 행은 `Net Die` 만 바꿔
    같은 코드 안에서 갈린다(`RQ_CHIP_QTY` 그 밖 1). 두 수가 달라 칸이 뒤바뀌면 드러난다."""
    path = _seed_copy(simulation_db, tmp_path, "conflicts")
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE raw_data.core_data SET "Capa Code" = "Capa Code" || \'X\', '
            '"구분_Chip" = "구분_Chip" * 2 WHERE "제품정보" LIKE \'%PRODUCT_A\' AND '
            '"생산계획년월" = (SELECT min("생산계획년월") FROM raw_data.core_data)'
        )
        connection.execute(
            'UPDATE raw_data.core_data SET "Net Die" = "Net Die" + 1 WHERE source_row_no = ('
            "SELECT min(source_row_no) FROM raw_data.core_data "
            "WHERE \"제품정보\" LIKE '%PRODUCT_B')"
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert (
        _summary_line(output, "8-2K") == "- 8-2K 종류 1 · 충돌 3 = 키밖 2 + 그밖 1 · Capa둘이상 0"
    )
    assert checks.check_transcript(_summary(output)) == []
    assert "- 업무 키 충돌 3묶음 — 키밖 2 · 그 밖 1" in output
    assert "| `RQ_CHIP_QTY` | 2 | 1 | 1 | " in output
    assert "| `RQ_CHIP_EQ` | 1 | 1 | 0 | " in output


def test_the_plan_row_and_conflict_lines_stay_short_and_check_at_real_widths() -> None:
    """손으로 옮기는 줄이라 실데이터 꼴의 큰 수(여섯 자리 행 수 · 두 해 넘는 달)에서도 확인 코드까지
    90 자 안이고, 확인 코드 · 줄 안 식이 다시 셈과 맞는다. 원천 `WF수(매)` 가 빈 꼴도 같다."""
    wide = checks.PlanRowNote(
        custom=checks.SourceCustom(kinds=2),
        home=checks.SameMonths(same=36, months=36),
        total=checks.SameMonths(same=36, months=36),
        dummy=checks.DummyRows(dummy=123_456, top_dummy=12_345, unrecognized=0),
        mismatch=0,
        largest=0.0005,
        off=0,
    )
    notes = [
        wide.line(),
        replace(wide, mismatch=None).line(),
        checks.custom_key_note(checks.SourceCustom(kinds=2, split_codes=0), 12_345, (12_000, 345)),
        checks.custom_key_note(checks.SourceCustom(kinds=1), 0, None),
    ]
    lines = [line for line in checks.summary_lines(notes) if line.startswith("- 8-2")]

    assert len(lines) == 4
    assert max(len(line) for line in lines) <= 90, lines
    assert checks.check_transcript(lines) == []
    assert _uncoded(lines) == [
        "- 8-2P 종류 2 · 불일치 0 · 달 0.05% · 넘음 0 · G 36/36 · 총 36/36 · D 123,456 · T 12,345 "
        "· 못봄 0",
        "- 8-2P 종류 2 · 빔 · G 36/36 · 총 36/36 · D 123,456 · T 12,345 · 못봄 0",
        "- 8-2K 종류 2 · 충돌 12,345 = 키밖 12,000 + 그밖 345 · Capa둘이상 0",
        "- 8-2K 종류 1 · 충돌 0 · Capa둘이상 0",
    ]


def _month_comparison(*rows: tuple[float | None, float | None, bool]) -> pd.DataFrame:
    """(기존값, 신규값, 값 불일치) 줄로 지은, 키가 생산계획년월 하나인 `compare_metric` 꼴."""
    frame = _route_comparison(*(("-", legacy, fresh, mismatch) for legacy, fresh, mismatch in rows))
    months = [str(202601 + offset) for offset in range(len(rows))]
    return frame.drop(columns="WF 구분").assign(생산계획년월=months)


def test_months_off_counts_every_month_outside_the_tolerance() -> None:
    """`넘음` 은 ±0.1% 안에 들지 못한 달 수다 — 한쪽에만 있는 달 · 접지 못한 달 · 원천 0 인데 앱이
    있는 달도 넘고, 두 쪽 모두 0 인 달은 든다. 허용 오차는 넘겨받는다."""
    monthly = _month_comparison(
        (100.0, 100.0, False),
        (100.0, 100.05, False),
        (0.0, 0.0, False),
        (100.0, 101.0, False),
        (None, 50.0, False),
        (50.0, None, False),
        (0.0, 5.0, False),
        (100.0, 100.0, True),
    )

    assert checks.months_off(monthly) == 5
    assert checks.months_off(monthly, tolerance=0.02) == 4
    assert checks.months_off(monthly.iloc[:3]) == 0
    assert checks.months_off(monthly.iloc[0:0]) == 0


def test_same_months_counts_equal_months_over_the_union_of_both_sides() -> None:
    """`G` · `총` 은 두 달 합이 같은 달 수 / 두 쪽 달의 합집합 수다 — 값이 다른 달과 한쪽에만 있는
    달은 같지 않고, 더한 차례에 따른 반올림만 다르면 같다."""
    left = pd.Series({"202601": 0.1 + 0.2, "202602": 2.0, "202603": 3.0})
    right = pd.Series({"202601": 0.3, "202602": 2.5, "202604": 4.0})

    assert checks.same_months(left, right) == checks.SameMonths(same=1, months=4)
    assert checks.same_months(left, right).cell("G") == "G 1/4"
    assert checks.same_months(left, left) == checks.SameMonths(same=3, months=3)
    empty = pd.Series(dtype="float64")
    assert checks.same_months(empty, empty) == checks.SameMonths(same=0, months=0)


def _seed_variant(path: Path, change: Callable[[pd.DataFrame], pd.DataFrame]) -> Path:
    """내장 합성 시드 원천을 `change` 로 고쳐 앱과 같은 길(파생 → 리비전 1 → 공식)로 등록하고 이름을
    표지값으로 바꾼 DB — 원천과 리비전 표가 함께 바뀐다. 모듈 범위 `simulation_db` 는 건드리지
    않는다."""
    frame = change(builtin_seed.build_builtin_core_data())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtin_seed, "build_builtin_core_data", lambda: frame.copy())
        prepared = builtin_seed.build_builtin_seed_dataset()
        assert prepared.reference_conflicts.empty
        patch.setattr(application_bootstrap, "build_builtin_seed_dataset", lambda: prepared)
        path.parent.mkdir(parents=True)
        repository = DuckDBScenarioRepository(path)
        repository.initialize()
        assert ensure_initial_scenario(repository).status == "created_builtin_seed"
    _plant_sentinels(path)
    return path


def _product_rows(frame: pd.DataFrame, product: str) -> pd.Series:
    return frame["제품정보"].astype("string").str.endswith(product).fillna(False).astype(bool)


def _with_divisions(
    frame: pd.DataFrame, product: str, product_type: str, divisions: Sequence[str]
) -> pd.DataFrame:
    """`product` 로 끝나는 제품의 행(계획 행 · 경로 행)을 `product_type` 으로 바꾸고, 그 행을
    `WF 구분` 만 `divisions` 로 바꿔 하나씩 더 싣는다 — 원천처럼 계획 줄마다 `WF 구분` 줄이
    여럿이다."""
    chosen = _product_rows(frame, product)
    changed = frame.copy()
    changed.loc[chosen, "제품타입"] = product_type
    copies = [changed.loc[chosen].assign(**{"WF 구분": division}) for division in divisions]
    return pd.concat([changed, *copies], ignore_index=True)


def _set_source_wafers(path: Path, values: Sequence[tuple[int, float]]) -> None:
    """(파생 프레임 행 번호, 값) 마다 원천 행 `WF수(매)` 를 고친다 — 파생 행 번호는 원천 행
    차례다."""
    with duckdb.connect(str(path)) as connection:
        row_numbers = [
            int(row[0])
            for row in connection.execute(
                "SELECT source_row_no FROM raw_data.core_data ORDER BY source_row_no"
            ).fetchall()
        ]
        connection.executemany(
            'UPDATE raw_data.core_data SET "WF수(매)" = ? WHERE source_row_no = ?',
            [[value, row_numbers[index]] for index, value in values],
        )


def _source_of(path: Path) -> checks.SourceData:
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation, _, _ = checks._open_read_only(path)
    source = checks.load_source(session)
    session.close()
    assert source is not None
    return source


def _app_wafer(source: checks.SourceData) -> pd.DataFrame:
    tables = source.tables
    return calculate_wafer_load(tables["RQ_PKG_PLAN"], tables["RQ_YLD"], tables["RQ_CHIP_QTY"])


def _plant_plan_row_wafers(path: Path) -> int:
    """계획 행(계획기초정보여부 Y · 공정 빈)의 `WF수(매)` 를 앱 Wafer 부하량(같은 계획 줄 × WF
    구분 — `COMPARISON_KEYS`)으로 다시 싣는다 — 원천 계획 행 집계와 앱 계산이 같은 표본. 시드 원천
    값은 수율을 나누지 않아 앱 값과 늘 달라 `넘음 0` 을 만들지 못한다. 돌려주는 것은 다시 실은 행
    수."""
    source = _source_of(path)
    wafer = _app_wafer(source)
    keys = list(COMPARISON_KEYS)
    loads = (
        _keyed(wafer, keys)
        .assign(물량=pd.to_numeric(wafer["물량"]).to_numpy())
        .groupby(keys, as_index=False)["물량"]
        .sum()
    )
    plan_rows = plan_row_frame(build_q_core_data(source.raw, load_core_data_contract()))
    merged = (
        _keyed(plan_rows, keys)
        .assign(_행=plan_rows.index)
        .merge(loads, on=keys, how="inner", validate="one_to_one")
    )
    assert len(merged) == len(plan_rows)
    _set_source_wafers(
        path,
        [(int(row), float(load)) for row, load in zip(merged["_행"], merged["물량"], strict=True)],
    )
    return len(merged)


def _hbm_dummy_and_edp_source(frame: pd.DataFrame) -> pd.DataFrame:
    """제품 A 는 HBM 으로 `Dummy` · `Top_Dummy` 줄을 더 싣고, 제품 B 는 EDP-TSV 로 — 달 대조의 두
    빼기(Dummy 계열 · EDP)와 환산 두 기준(HOME 집계 · 총량)이 갈리는 표본."""
    hbm = _with_divisions(frame, "PRODUCT_A", HBM_PRODUCT_TYPE, ["Dummy", TOP_DUMMY_DIVISION])
    hbm.loc[_product_rows(hbm, "PRODUCT_B"), "제품타입"] = EDP_PRODUCT_TYPE
    return hbm


def _division_count(path: Path, division: str) -> int:
    with duckdb.connect(str(path), read_only=True) as connection:
        row = connection.execute(
            'SELECT count(*) FROM raw_data.core_data WHERE "WF 구분" = ?', [division]
        ).fetchone()
    assert row is not None
    return int(row[0])


def test_the_plan_row_line_sums_months_without_dummy_series_and_edp_on_both_sides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """사용자 요청 F · 답 Q8 ② — 원천과 리비전에 HBM `Dummy` · `Top_Dummy` 줄과 EDP-TSV 제품이 함께
    있고 계획 행 값이 앱 Wafer 부하량과 같으면 요약 `8-2P` 는 `달 0.00% · 넘음 0` 이다(달 대조가 두
    쪽 모두 Dummy 계열과 EDP 를 뺀다 — 한쪽만 빼면 모든 달이 넘는다). 총량 ≠ HOME 집계인 표본에서
    `G` · `총` 은 모든 달이 같다(환산 「HOME 집계 기준」 은 HOME Wafer 계획과, 「산출 기준 총량」 은
    신규 Wafer 부하량 합과). 한 계획 행을 1% 틀면 그 달 하나만 넘는다."""
    path = _seed_variant(tmp_path / "dummy" / "capa_simulation.duckdb", _hbm_dummy_and_edp_source)
    _plant_plan_row_wafers(path)
    wafer = _app_wafer(_source_of(path))
    total = checks._monthly_sums(wafer)
    home = checks._monthly_sums(home_aggregation_wafer_load(wafer))
    # 표본이 설계대로인지 — 달마다 총량과 HOME 집계가 다르고, 앱 Wafer 에 EDP 행이 있다.
    months = len(total)
    assert months > 1 and set(total.index) == set(home.index)
    assert all(abs(total[month] - home[month]) > 1 for month in total.index)
    assert checks._edp_rows(wafer).any()
    dummy, top = _division_count(path, "Dummy"), _division_count(path, TOP_DUMMY_DIVISION)
    assert dummy > 0 and top > 0
    nudged = tmp_path / "nudged" / "capa_simulation.duckdb"
    nudged.parent.mkdir()
    shutil.copyfile(path, nudged)
    with duckdb.connect(str(nudged)) as connection:
        connection.execute(
            'UPDATE raw_data.core_data SET "WF수(매)" = "WF수(매)" * 1.01 WHERE source_row_no = ('
            "SELECT min(source_row_no) FROM raw_data.core_data WHERE "
            "\"계획기초정보여부\" = 'Y' AND coalesce(trim(\"공정\"), '') = '' "
            "AND \"WF 구분\" = 'Core')"
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))
    nudged_code, nudged_output = _run(capsys, "--only", "legacy", "--database", str(nudged))

    assert (code, nudged_code) == (0, 0)
    _assert_no_leak(output)
    tail = f"G {months}/{months} · 총 {months}/{months} · D {dummy} · T {top} · 못봄 0"
    assert _summary_line(output, "8-2P") == f"- 8-2P 종류 1 · 불일치 0 · 달 0.00% · 넘음 0 · {tail}"
    assert _summary_line(nudged_output, "8-2P") == (
        f"- 8-2P 종류 1 · 불일치 0 · 달 0.99% · 넘음 1 · {tail}"
    )
    assert f"- 달 비 — 달 {months} 가운데 ±0.1% 안에 들지 못한 달 0(" in output
    assert checks.check_transcript(_summary(nudged_output)) == []


def test_the_route_key_label_counts_the_route_keys() -> None:
    """경로 키로 맞댄 대조의 이름은 `RQ_REQB` 업무 키(`REQB_COLUMNS`)의 칸 수를 따른다 — CUSTOM 이
    키가 되며 13 이 14 가 됐다. 스크립트에 수를 박은 「경로 키 n」 글은 남지 않는다."""
    source = (PROJECT_ROOT / "scripts" / "inspect_real_data_checks.py").read_text(encoding="utf-8")

    assert checks.ROUTE_KEY_LABEL == f"경로 키 {len(REQB_COLUMNS)}"
    assert "CUSTOM" in REQB_COLUMNS
    assert re.findall(r"경로 키 \d+", source) == []


def _route_comparison(*rows: tuple[str, float | None, float | None, bool]) -> pd.DataFrame:
    """(WF 구분, 기존값, 신규값, 값 불일치) 줄로 지은 `compare_metric` 꼴의 합성 결과."""
    frame = pd.DataFrame(rows, columns=["WF 구분", "기존값", "신규값", "값 불일치"])
    frame["기존값"] = pd.to_numeric(frame["기존값"])
    frame["신규값"] = pd.to_numeric(frame["신규값"])
    frame["차이"] = frame["신규값"] - frame["기존값"]
    denominator = frame["기존값"].abs()
    frame["차이율"] = (frame["차이"].abs() / denominator).where(denominator.gt(0))
    return frame


def test_the_route_exception_line_counts_each_wf_division_within_a_tenth_of_a_percent() -> None:
    """`8-2E` — 선언 공정의 WF 경로 키를 `Core` · `Top_Dummy` · 그 밖으로 가르고 ±0.1% 안에 든
    키를 센다. 두 쪽 모두 0 인 Top_Dummy 키는 들고, 한쪽에만 있는 키(바탕 없음으로 신규에서 빠진
    Core 줄)와 접지 못한 키는 들지 못한다. `Top비` 는 그 밖 가운데 Top 키의 기존 ÷ 신규 중앙이다.
    `WF 구분` 은 대소문자를 가리지 않는다."""
    comparison = _route_comparison(
        ("Core", 100.0, 100.0, False),
        ("CORE", 100.0, 100.05, False),
        ("Core", 100.0, 101.0, False),
        ("Core", 100.0, None, False),
        ("TOP_DUMMY", 0.0, 0.0, False),
        ("Top_Dummy", 5.0, 0.0, False),
        ("Buffer", 50.0, 50.0, False),
        ("Buffer", None, 50.0, True),
        ("DUMMY", 10.0, 10.0, False),
        ("TOP", 30.0, 30.0, False),
        ("Top", 31.0, 30.0, False),
        ("Top", 20.0, 20.0, False),
    )

    note = checks.route_exception_note(comparison, 2)

    assert note.line() == "- 8-2E 선언 2 · Core 2/4 · TD0 1/2 · 그밖 4/6 · Top비 1.000(3)"
    assert checks._route_exception_rows(comparison) == [
        ["`Core`", "4", "2", "1", "0", "0"],
        ["`Top_Dummy`", "2", "1", "0", "0", "0"],
        ["그 밖", "6", "4", "0", "0", "1"],
        ["그 밖 가운데 `Top`", "3", "2", "0", "0", "0"],
    ]
    empty = checks.route_exception_note(comparison.iloc[0:0], 1)
    assert empty.line() == "- 8-2E 선언 1 · Core 0/0 · TD0 0/0 · 그밖 0/0 · Top비 -(0)"


def test_the_route_exception_line_stays_short_and_checks_at_real_widths() -> None:
    """손으로 옮기는 줄이라 실데이터 꼴의 네 자리 키 수에서도 확인 코드까지 90 자 안이고, 확인
    코드가 다시 셈과 맞으며 줄 안 식(` = `)이 없다. 선언이 없거나 멈춘 꼴도 같다."""
    wide = checks.RouteExceptionNote(
        declared=1,
        core=checks.KeyAgreement(within=9_998, keys=9_999),
        top_dummy=checks.KeyAgreement(within=9_999, keys=9_999),
        other=checks.KeyAgreement(within=9_997, keys=9_999),
        top_ratio=1.0004,
        top_keys=9_999,
    )
    notes = [
        wide.line(),
        checks._note("8-2E", "선언 없음"),
        checks._note("8-2E", "선언 1", "빔"),
        checks._note("8-2E", "선언 1", "실패(KeyError)"),
    ]
    lines = [line for line in checks.summary_lines(notes) if line.startswith("- 8-2E")]

    assert len(lines) == 4
    assert max(len(line) for line in lines) <= 90, lines
    assert checks.check_transcript(lines) == []
    assert not any(" = " in line for line in lines)
    assert _uncoded(lines)[0] == (
        "- 8-2E 선언 1 · Core 9,998/9,999 · TD0 9,999/9,999 · 그밖 9,997/9,999 · Top비 1.000(9,999)"
    )


def _plant_declared_route_wafers(path: Path, declaration: dict[str, str]) -> int:
    """선언 공정의 소요기준 WF 경로 행 `WF수(매)` 를 선언을 건 신규 `부하량` 으로 다시 싣는다(같은
    계획 줄 × WF 구분). 신규 쪽에 없는 줄(바탕 없음으로 빠진 Core)은 그대로 둔다. 돌려주는 것은
    다시 실은 원천 행 수."""
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation, _, _ = checks._open_read_only(path)
    source = checks.load_source(session)
    session.close()
    assert source is not None
    core = build_q_core_data(source.raw, load_core_data_contract())
    required = checks._required_equipment(source.tables, route_exceptions=declaration)
    plan = [key for key in LOAD_KEYS if key != "소요기준"]
    wafer = required.loc[route_load_targets(required, declaration)]
    loads = _keyed(wafer, plan).assign(부하량=wafer["부하량"].to_numpy()).drop_duplicates(plan)
    routes = core.loc[core["Area_Name"].notna()]
    routes = routes.loc[route_load_targets(routes, declaration)]
    merged = _keyed(routes, plan).assign(_행=routes.index).merge(loads, on=plan, how="inner")
    with duckdb.connect(str(path)) as connection:
        row_numbers = [
            int(row[0])
            for row in connection.execute(
                "SELECT source_row_no FROM raw_data.core_data ORDER BY source_row_no"
            ).fetchall()
        ]
        connection.executemany(
            'UPDATE raw_data.core_data SET "WF수(매)" = ? WHERE source_row_no = ?',
            [
                [float(load), row_numbers[int(index)]]
                for index, load in zip(merged["_행"], merged["부하량"], strict=True)
            ],
        )
    return len(merged)


def _nudge_one_route_wafer(path: Path, process: str, division: str) -> None:
    """선언 공정의 그 `WF 구분` 경로 행 하나(가장 이른 달)의 `WF수(매)` 를 1% 키운다."""
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE raw_data.core_data SET "WF수(매)" = "WF수(매)" * 1.01 WHERE source_row_no = ('
            'SELECT min(source_row_no) FROM raw_data.core_data WHERE "공정" = ? '
            'AND "WF 구분" = ? AND "생산계획년월" = ('
            'SELECT min("생산계획년월") FROM raw_data.core_data WHERE "공정" = ?))',
            [process, division, process],
        )


def _touching_declaration() -> dict[str, str]:
    """시드 선언을 이 DB 의 표지값 붙은 공정 이름으로 — 시드의 WF 경로에 실제로 닿는다."""
    prefix = RENAMED_COLUMNS["공정"]
    return {f"{prefix}{process}": formula for process, formula in seed_route_declaration().items()}


def test_the_route_exception_block_follows_the_source_formula_on_the_declared_routes(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """사용자 요청 E · 답 Q8 ③ — 선언 공정의 WF 경로를 원천 `WF수(매)` 와 선언을 건 신규
    `부하량` 으로 맞댄다. 원천 경로 값을 신규 값으로 실으면 그 밖(시드의 Base)이 들고 한 키를 1%
    틀면 그 키만 빠진다. 시드에는 Buffer 가 없어 선언 공정의 Core 줄이 바탕 없음으로 신규에서
    빠지므로 Core 는 모두 `기존에만` 이다. 공정 이름은 찍지 않는다."""
    declaration = _touching_declaration()
    (process,) = declaration
    target = tmp_path / "declared" / "capa_simulation.duckdb"
    target.parent.mkdir()
    path = database_with_route_exceptions(simulation_db, target, declaration)
    assert _plant_declared_route_wafers(path, declaration) == 12
    _nudge_one_route_wafer(path, process, "Base")

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert (
        _summary_line(output, "8-2E")
        == "- 8-2E 선언 1 · Core 0/12 · TD0 0/0 · 그밖 11/12 · Top비 -(0)"
    )
    assert "| `Core` | 12 | 0 | 12 | 0 | 0 |" in output
    assert "| 그 밖 | 12 | 11 | 0 | 0 | 0 |" in output
    assert checks.check_transcript(_summary(output)) == []


def _buffer_and_second_wf_process_source(frame: pd.DataFrame) -> pd.DataFrame:
    """제품 A 는 HBM 으로 `Buffer` · `Top_Dummy` 줄을 더 싣고(선언 공정의 Core 줄이 바탕을 얻는다),
    소요기준이 WF 가 아닌 공정 하나를 WF 로 — 선언 밖에도 소요기준 WF 경로가 있는 표본."""
    hbm = _with_divisions(
        frame, "PRODUCT_A", HBM_PRODUCT_TYPE, [BUFFER_DIVISION, TOP_DUMMY_DIVISION]
    )
    basis = hbm["소요기준"].astype("string").str.strip().str.upper()
    process = hbm["공정"].astype("string")
    (other, *_) = sorted(set(process.loc[basis.ne("WF").fillna(False)].dropna()))
    hbm.loc[process.eq(other).fillna(False).astype(bool), "소요기준"] = "WF"
    return hbm


def test_the_route_exception_block_reads_only_the_declared_process_where_core_has_a_buffer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """선언 공정에 Buffer 줄이 있으면 Core 줄이 바탕(Buffer Wafer × Core 구분_Chip)을 얻어 신규에
    서고 Top_Dummy 는 0 이다 — 원천 경로 값을 신규 값으로 실으면 `Core` · `TD0` · 그 밖(Buffer ·
    시드의 Base)이 모두 든다. 선언 밖 공정의 소요기준 WF 경로는 원천 쪽에서도 빠진다 — 섞이면 그
    키가 `기존에만` 으로 무리의 수를 부풀린다."""
    declaration = _touching_declaration()
    seeded = _seed_variant(
        tmp_path / "seed" / "capa_simulation.duckdb", _buffer_and_second_wf_process_source
    )
    target = tmp_path / "declared" / "capa_simulation.duckdb"
    target.parent.mkdir()
    path = database_with_route_exceptions(seeded, target, declaration)
    reqb = _source_of(path).tables["RQ_REQB"]
    declared = route_load_targets(reqb, declaration)
    wafer_routes = reqb["소요기준"].astype("string").str.strip().str.upper().eq("WF")
    # 표본이 설계대로인지 — 선언 밖 공정에도 소요기준 WF 경로가 있고, 선언 경로에 세 무리가 있다.
    assert (wafer_routes & ~declared).fillna(False).astype(bool).any()
    divisions = reqb.loc[declared, "WF 구분"].astype("string").str.casefold().value_counts()
    core, top_dummy = int(divisions["core"]), int(divisions[TOP_DUMMY_DIVISION.casefold()])
    other = int(divisions.sum()) - core - top_dummy
    assert min(core, top_dummy, int(divisions[BUFFER_DIVISION.casefold()])) > 0
    assert _plant_declared_route_wafers(path, declaration) == int(divisions.sum())

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert _summary_line(output, "8-2E") == (
        f"- 8-2E 선언 1 · Core {core}/{core} · TD0 {top_dummy}/{top_dummy} · 그밖 {other}/{other}"
        " · Top비 -(0)"
    )
    assert f"| `Core` | {core} | {core} | 0 | 0 | 0 |" in output
    assert f"| `Top_Dummy` | {top_dummy} | {top_dummy} | 0 | 0 | 0 |" in output
    assert f"| 그 밖 | {other} | {other} | 0 | 0 | 0 |" in output
    assert checks.check_transcript(_summary(output)) == []


def test_raw_columns_rejoin_the_derived_frame_by_row_number_after_a_drop() -> None:
    """파생 프레임은 CS 가 빈 행을 빼되 원천 행 번호를 그대로 둔다 — 원천 칸은 행 번호로 붙는다."""
    raw = pd.DataFrame({"메이커": ["A", "B", "C", "D"]})
    core = pd.DataFrame({"공정": ["P0", "P2", "P3"]}, index=[0, 2, 3])

    joined = checks._with_raw_columns(core, raw, ["메이커"])

    assert joined["메이커"].tolist() == ["A", "C", "D"]
    assert checks._rows_in_raw(core, raw)
    assert not checks._rows_in_raw(pd.DataFrame({"공정": ["P9"]}, index=[9]), raw)


def test_every_formal_comparison_has_a_new_calculation() -> None:
    assert {metric.legacy_column for metric in COMPARISONS} == set(checks.LOAD_BUILDERS)


def test_a_newer_clone_dataset_is_not_taken_for_the_source(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """복제·월 병합·연도 이동은 리비전 1 이 원천 그대로가 아니다. 더 최근이어도 고르지 않는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO app_meta.dataset (dataset_id, scenario_id, source_type, imported_at, "
            "pipeline_version, status) "
            "SELECT 'clone-dataset', 'clone-scenario', 'DUCKDB_SCENARIO_CLONE', "
            "imported_at + INTERVAL 1 DAY, pipeline_version, status FROM app_meta.dataset"
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert "데이터셋(전체 2개 · 원천에서 온 것 1개) · 원천 종류 `BUILTIN_SYNTHETIC_SEED`" in output
    assert "⚠" not in output


def _add_source_dataset(path: Path, dataset_id: str, *, days_later: int, stop: bool) -> None:
    """내장 시드 데이터셋을 통째로 베껴 `days_later` 일 뒤에 적재한 원천 데이터셋 하나를
    더한다(새 시나리오 · 리비전 1). `stop` 이면 그 리비전 1 의 `RQ_RUN_RATE` 를 비워 대당 Capa 가
    멈추게 한다 — 사내 리뷰 `202610271800` 의 꼴(`RQ_RUN_RATE` ValueError). ID 는 표지값이라
    찍히면 누출이다."""
    scenario_id, revision_id = f"{dataset_id}-SC", f"{dataset_id}-R1"
    with duckdb.connect(str(path)) as connection:
        row = connection.execute(
            "SELECT d.dataset_id, d.scenario_id, r.revision_id FROM app_meta.dataset AS d "
            "JOIN app_meta.scenario_revision AS r ON r.scenario_id = d.scenario_id "
            "AND r.revision_no = 1 ORDER BY d.imported_at LIMIT 1"
        ).fetchone()
        assert row is not None
        base_dataset, base_scenario, base_revision = (str(value) for value in row)
        connection.execute(
            "INSERT INTO app_meta.scenario SELECT * REPLACE (? AS scenario_id) "
            "FROM app_meta.scenario WHERE scenario_id = ?",
            [scenario_id, base_scenario],
        )
        connection.execute(
            "INSERT INTO app_meta.dataset SELECT * REPLACE (? AS dataset_id, ? AS scenario_id, "
            "imported_at + to_days(CAST(? AS INTEGER)) AS imported_at) "
            "FROM app_meta.dataset WHERE dataset_id = ?",
            [dataset_id, scenario_id, days_later, base_dataset],
        )
        connection.execute(
            "INSERT INTO app_meta.scenario_revision SELECT * REPLACE (? AS revision_id, "
            "? AS scenario_id) FROM app_meta.scenario_revision WHERE revision_id = ?",
            [revision_id, scenario_id, base_revision],
        )
        owned = connection.execute(
            "SELECT table_schema, table_name, column_name FROM information_schema.columns "
            "WHERE table_schema IN ('raw_data', 'ref_data', 'rev_data') "
            "AND column_name IN ('dataset_id', 'revision_id')"
        ).fetchall()
        for schema, table, column in owned:
            owner = base_dataset if column == "dataset_id" else base_revision
            copy = dataset_id if column == "dataset_id" else revision_id
            connection.execute(
                f"INSERT INTO {schema}.{table} SELECT * REPLACE (? AS {column}) "
                f"FROM {schema}.{table} WHERE {column} = ?",
                [copy, owner],
            )
        if stop:
            connection.execute(
                f"DELETE FROM rev_data.{REVISION_TABLES['RQ_RUN_RATE']} WHERE revision_id = ?",
                [revision_id],
            )


def _imported(path: Path, dataset_id: str) -> str:
    with duckdb.connect(str(path), read_only=True) as connection:
        row = connection.execute(
            "SELECT imported_at FROM app_meta.dataset WHERE dataset_id = ?", [dataset_id]
        ).fetchone()
    assert row is not None
    return str(row[0])[:10]


SKIP_HEAD = (
    "- 리비전 1 계산(대당 Capa → 소요대수)이 서지 않아 건너뛴 더 최근 원천 데이터셋 1(런북 8-2):"
)


def _revision_one_row(
    connection: duckdb.DuckDBPyConnection, dataset_id: str
) -> revisions_script.RevisionRow:
    """6-3 a(`inspect_revision_calculations.list_revisions`)가 매긴 그 데이터셋 시나리오의
    리비전 1."""
    [revision] = [
        revision
        for revision in revisions_script.list_revisions(connection, active_only=False)
        if revision.dataset_id == dataset_id and revision.revision_no == 1
    ]
    return revision


def _revision_one_place(path: Path, dataset_id: str) -> str:
    """6-3 a 가 그 데이터셋 시나리오의 리비전 1 에 매기는 자리 `S<n> r1`(계산은 돌리지 않는다)."""
    with duckdb.connect(str(path), read_only=True) as connection:
        revision = _revision_one_row(connection, dataset_id)
    return f"S{revision.scenario_no} r{revision.revision_no}"


def _six_three_a(path: Path, dataset_id: str) -> tuple[str, str]:
    """6-3 a(`inspect_revision_calculations`)가 그 데이터셋 시나리오의 리비전 1 에 적는 자리와 꼴
    이름 — 8-2D 가 건너뛴 원천 · 8-2R 이 돌아온 원천에 붙이는 `S<n> r1` · 꼴과 같아야 한다(꼴이
    없으면 `-`). 꼴 이름은 6-3 a 갈래 표 `꼴` 칸의 글자다."""
    with duckdb.connect(str(path), read_only=True) as connection:
        revision = _revision_one_row(connection, dataset_id)
        outcome = revisions_script.inspect_revision(
            connection, revision, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
        )
    assert outcome.status == revisions_script.STOPPED
    shape = "-" if outcome.problem is None else outcome.problem.label
    return f"S{revision.scenario_no} r{revision.revision_no}", shape


def test_a_newer_source_whose_revision_one_stops_is_skipped_for_the_next(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """사내 리뷰 `202610271800` 사외 요청 2 — 가장 최근 원천의 리비전 1 계산이 멈춰 8-2
    맞대기가 비었다. 리비전 1 계산이 서는 가장 최근 원천을 고르고, 건너뛴 것은 차례 · 원천 종류 ·
    적재일 · 까닭(단계와 예외 종류) · 6-3 a 와 같은 자리 · 꼴만 찍는다. 8-3 도 같은 데이터셋을
    본다. 요약에는 8-2D 한 줄이 더해지고 확인 코드 꼴은 그대로다. 고른 것은 서므로 8-2R 은 옛
    꼴 그대로다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    stopped = f"{SENTINEL}DS-NEW"
    _add_source_dataset(path, stopped, days_later=1, stop=True)

    code, output = _run(capsys, "--only", "legacy,reqb", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    picked = (
        "- 원천에서 온 것 가운데 리비전 1 계산이 서는 가장 최근(최근부터 2번째) 데이터셋"
        "(전체 2개 · 원천에서 온 것 2개) · 원천 종류 `BUILTIN_SYNTHETIC_SEED`"
    )
    # 자리 · 꼴은 6-3 a 가 그 리비전에 적는 것과 같다 — `RQ_RUN_RATE` 를 비우면 연결값이 없다.
    place, shape = _six_three_a(path, stopped)
    assert shape == "연결값 없음"
    skipped = (
        f"  - 최근부터 1번째 · {place} · 원천 종류 `BUILTIN_SYNTHETIC_SEED` · 적재 "
        f"{_imported(path, stopped)} — 대당 Capa 실패(ValueError) · 꼴 {shape}\n"
    )
    # 8-2 · 8-3 두 블록 머리가 같은 데이터셋과 건너뛴 줄을 찍는다.
    assert output.count(picked) == 2
    assert output.count(SKIP_HEAD) == 2
    assert output.count(skipped) == 2
    # 고른 데이터셋의 계산은 선다 — 소요대수 대조까지 간다.
    assert "신규 경로 키 72 중 원천 경로에 있는 키 72 (100.00%)" in output
    summary = _summary(output)
    assert re.fullmatch(
        rf"- 8-2D 고름 2/2 · 건너뜀 1 · 1번째 대당 Capa 실패\(ValueError\) {place} {shape} #\d\d",
        summary[0],
    ), summary[0]
    assert next(line for line in summary if line.startswith("- 8-2R ")).startswith(
        "- 8-2R 100.00% · "
    )
    assert checks.check_transcript(summary) == []
    assert checks.check_transcript([summary[0].replace("1번째", "2번째")]) != []


def test_a_named_dataset_is_never_skipped(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--dataset-id` 로 고른 데이터셋은 계산이 멈춰도 건너뛰지 않는다 — 멈춘 단계와 종류를 찍는다
    (사내가 보충 줄을 그 길로 얻었다). 고른 것이 ID 로 정해져 있어 8-2R 에 자리 · 꼴을 붙이지
    않는다 — 옛 꼴 그대로다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    stopped = f"{SENTINEL}DS-NEW"
    _add_source_dataset(path, stopped, days_later=1, stop=True)

    code, output = _run(
        capsys, "--only", "legacy", "--database", str(path), "--dataset-id", stopped
    )

    assert code == 0
    _assert_no_leak(output)
    assert "- `--dataset-id` 로 고른 데이터셋(전체 2개 · 원천에서 온 것 2개)" in output
    assert SKIP_HEAD not in output
    assert "- 신규 소요대수 계산이 멈췄다 — 대당 Capa 실패(ValueError). 대조하지 않았다" in output
    summary = _summary(output)
    assert not any(line.startswith("- 8-2D ") for line in summary)
    assert re.search(r"^- 8-2R 대당 Capa 실패\(ValueError\) #\d\d$", output, re.MULTILINE)


def test_when_no_recent_source_stands_the_newest_is_taken_back(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """최근 후보가 모두 서지 않으면 가장 최근 것으로 돌아간다 — 그 실패가 8-2R 에 6-3 a 와 같은
    자리 · 꼴과 함께 찍히고, 8-2D 는 「선 것 없음」 과 고른 것 말고 본 것을 적는다 — 멈춘 원천
    둘이 모두 번호로 6-3 a 와 맞대어진다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        connection.execute(f"DELETE FROM rev_data.{REVISION_TABLES['RQ_RUN_RATE']}")
    _add_source_dataset(path, f"{SENTINEL}DS-NEW", days_later=1, stop=True)

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert (
        "- 원천에서 온 것 가운데 최근부터 1번째(리비전 1 계산이 서는 것이 없어 가장 최근 것으로 "
        "돌아왔다) 데이터셋"
    ) in output
    assert (
        "- 원천에서 온 최근 데이터셋 2개 모두 리비전 1 계산(대당 Capa → 소요대수)이 서지 않아 가장 "
        "최근 것으로 돌아왔다(런북 8-2). 그 밖에 본 것:"
    ) in output
    summary = _summary(output)
    with duckdb.connect(str(path), read_only=True) as connection:
        [(seed,)] = connection.execute(
            "SELECT dataset_id FROM app_meta.dataset WHERE dataset_id <> ?", [f"{SENTINEL}DS-NEW"]
        ).fetchall()
    place, shape = _six_three_a(path, str(seed))
    assert re.fullmatch(
        rf"- 8-2D 고름 1/2 · 선 것 없음 2 · 2번째 대당 Capa 실패\(ValueError\) {place} {shape} "
        r"#\d\d",
        summary[0],
    ), summary[0]
    # 돌아온 가장 최근 것(1번째)의 자리 · 꼴은 8-2R 에 — 8-2D 의 2번째와 다른 시나리오다.
    taken_place, taken_shape = _six_three_a(path, f"{SENTINEL}DS-NEW")
    assert (taken_shape, taken_place != place) == ("연결값 없음", True)
    taken = f"8-2R 대당 Capa 실패(ValueError) {taken_place} {taken_shape}"
    assert f"- {taken} #{checks.summary_code(taken)}" in summary
    assert (
        f"- 신규 소요대수 계산이 멈췄다 — 대당 Capa 실패(ValueError) · {taken_place} · 꼴 "
        f"{taken_shape}. 대조하지 않았다\n"
    ) in output
    assert not _self_check_pattern().search(output)
    assert checks.check_transcript(summary) == []


def test_a_skipped_source_carries_the_six_three_a_place_and_shape(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """리뷰 202611131000 정할 것 11 (가) — 8-2D 는 건너뛴 원천마다 6-3 a 와 같은 `S<n> r1` 과 멈춤
    꼴을 줄 끝에 붙인다(사내 S33 r1 의 `0 이하(ST)` 꼴). S 번호는 데이터셋 적재 차례가 아니라 6-3 a
    처럼 시나리오를 만든 차례다 — 가장 최근 원천이 먼저 만든 시나리오에 있으면 S1 이다. 값 · 이름은
    찍지 않고, 줄 앞쪽은 옛 꼴 그대로라 옛 압축본의 8-2D 줄도 다시 셈이 맞는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    stopped = f"{SENTINEL}DS-NEW"
    _add_source_dataset(path, stopped, days_later=1, stop=False)
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "UPDATE app_meta.scenario SET created_at = created_at - INTERVAL 1 DAY "
            "WHERE scenario_id = ?",
            [f"{stopped}-SC"],
        )
        upeh = REVISION_TABLES["RQ_UPEH"]
        connection.execute(
            f'UPDATE rev_data.{upeh} SET "ST" = 0 WHERE rowid IN (SELECT rowid '
            f"FROM rev_data.{upeh} WHERE revision_id = ? AND \"Area_Name\" = 'MI' "
            "ORDER BY rowid LIMIT 2)",
            [f"{stopped}-R1"],
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert _six_three_a(path, stopped) == ("S1 r1", "0 이하(ST)")
    assert (
        f"  - 최근부터 1번째 · S1 r1 · 원천 종류 `BUILTIN_SYNTHETIC_SEED` · 적재 "
        f"{_imported(path, stopped)} — 대당 Capa 실패(ValueError) · 꼴 0 이하(ST)\n"
    ) in output
    summary = _summary(output)
    body = "8-2D 고름 2/2 · 건너뜀 1 · 1번째 대당 Capa 실패(ValueError) S1 r1 0 이하(ST)"
    assert summary[0] == f"- {body} #{checks.summary_code(body)}"
    assert not _self_check_pattern().search(output)
    assert checks.check_transcript(summary) == []
    # 손으로 옮기며 칸 가름을 바꿔도 같고, S 번호 · 꼴의 수를 잘못 옮기면 잡힌다.
    assert checks.check_transcript([summary[0].replace(" · ", "; ")]) == []
    assert checks.check_transcript([summary[0].replace("S1 r1", "S2 r1")]) != []
    assert checks.check_transcript([summary[0].replace("0 이하", "1 이하")]) != []


def test_a_lone_taken_back_source_carries_its_place_and_shape_in_the_requirement_note(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """원천이 하나뿐인데 그 리비전 1 이 멈추면 건너뛴 것이 없어 8-2D 줄이 서지 않는다. 돌아온 것의
    자리 · 꼴은 8-2R 이 6-3 a 와 같은 `S<n> r1` · 꼴 이름으로 싣는다(사내 S33 r1 의 `0 이하(ST)`
    꼴) — 멈춘 원천이 하나도 빠지지 않고 6-3 a 와 번호로 맞대어진다. 값 · 이름은 찍지 않고, 다시
    셈은 S 번호 · 꼴의 수를 잘못 옮긴 것을 잡는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        [(seed, revision_id)] = connection.execute(
            "SELECT d.dataset_id, r.revision_id FROM app_meta.dataset AS d "
            "JOIN app_meta.scenario_revision AS r ON r.scenario_id = d.scenario_id "
            "AND r.revision_no = 1"
        ).fetchall()
        upeh = REVISION_TABLES["RQ_UPEH"]
        connection.execute(
            f'UPDATE rev_data.{upeh} SET "ST" = 0 WHERE rowid IN (SELECT rowid '
            f"FROM rev_data.{upeh} WHERE revision_id = ? AND \"Area_Name\" = 'MI' "
            "ORDER BY rowid LIMIT 2)",
            [revision_id],
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    place, shape = _six_three_a(path, str(seed))
    assert shape == "0 이하(ST)"
    assert "(리비전 1 계산이 서는 것이 없어 가장 최근 것으로 돌아왔다)" in output
    assert (
        f"- 신규 소요대수 계산이 멈췄다 — 대당 Capa 실패(ValueError) · {place} · 꼴 0 이하(ST). "
        "대조하지 않았다\n"
    ) in output
    summary = _summary(output)
    assert not any(line.startswith("- 8-2D ") for line in summary)
    body = f"8-2R 대당 Capa 실패(ValueError) {place} 0 이하(ST)"
    [line] = [line for line in summary if line.startswith("- 8-2R ")]
    assert line == f"- {body} #{checks.summary_code(body)}"
    assert not _self_check_pattern().search(output)
    assert checks.check_transcript([line]) == []
    assert checks.check_transcript([line.replace(place, "S9 r1")]) != []
    assert checks.check_transcript([line.replace("0 이하", "1 이하")]) != []


@pytest.mark.parametrize(
    ("revision_no", "place"),
    [(2, "S2"), (None, "S-")],
    ids=["no-revision-one", "no-revision"],
)
def test_a_source_without_revision_one_has_no_r_and_no_shape(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    revision_no: int | None,
    place: str,
) -> None:
    """리비전 1 이 없으면 `r1` 을 지어내지 않는다 — 시나리오에 다른 리비전이 있으면 6-3 a 의 번호
    `S<n>` 만, 리비전이 하나도 없으면 6-3 a 가 번호를 매기지 않으므로 `S-`. 꼴 칸은 `-` 다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    stopped = f"{SENTINEL}DS-NEW"
    _add_source_dataset(path, stopped, days_later=1, stop=False)
    with duckdb.connect(str(path)) as connection:
        # 베낀 시나리오는 만든 때가 같아 차례가 ID 로 갈린다 — 나중에 만든 것으로 둬 S2 로 둔다.
        connection.execute(
            "UPDATE app_meta.scenario SET created_at = created_at + INTERVAL 1 DAY "
            "WHERE scenario_id = ?",
            [f"{stopped}-SC"],
        )
        if revision_no is None:
            connection.execute(
                "DELETE FROM app_meta.scenario_revision WHERE revision_id = ?", [f"{stopped}-R1"]
            )
        else:
            connection.execute(
                "UPDATE app_meta.scenario_revision SET revision_no = ? WHERE revision_id = ?",
                [revision_no, f"{stopped}-R1"],
            )
        listed = {
            f"S{revision.scenario_no}"
            for revision in revisions_script.list_revisions(connection, active_only=False)
            if revision.dataset_id == stopped
        }
    assert listed == (set() if revision_no is None else {place})

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    assert f"  - 최근부터 1번째 · {place} · 원천 종류 `BUILTIN_SYNTHETIC_SEED` · " in output
    assert "— 리비전 1 없음\n" in output
    summary = _summary(output)
    assert re.fullmatch(
        rf"- 8-2D 고름 2/2 · 건너뜀 1 · 1번째 리비전 1 없음 {place} - #\d\d", summary[0]
    ), summary[0]
    assert checks.check_transcript(summary) == []


def test_a_stop_without_a_join_shape_gets_a_dash(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """기준정보 연결 오류(`ReferenceJoinError`)가 아닌 멈춤은 꼴이 없다 — 꼴 칸은 `-` 이고 블록
    줄에는 `· 꼴` 을 붙이지 않는다. 문구는 찍지 않는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    stopped = f"{SENTINEL}DS-NEW"
    _add_source_dataset(path, stopped, days_later=1, stop=False)
    calculate = checks._unit_capacity
    calls: list[int] = []

    def newest_stops(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
        # 후보는 최근 것부터 계산한다 — 첫 계산이 가장 최근 원천의 리비전 1 이다.
        calls.append(1)
        if len(calls) == 1:
            raise ValueError(f"{SENTINEL} 문구")
        return calculate(tables)

    monkeypatch.setattr(checks, "_unit_capacity", newest_stops)

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    with duckdb.connect(str(path), read_only=True) as connection:
        [place] = {
            f"S{revision.scenario_no} r{revision.revision_no}"
            for revision in revisions_script.list_revisions(connection, active_only=False)
            if revision.dataset_id == stopped
        }
    assert f"적재 {_imported(path, stopped)} — 대당 Capa 실패(ValueError)\n" in output
    summary = _summary(output)
    assert re.fullmatch(
        rf"- 8-2D 고름 2/2 · 건너뜀 1 · 1번째 대당 Capa 실패\(ValueError\) {place} - #\d\d",
        summary[0],
    ), summary[0]


def test_an_old_skipped_source_line_still_checks() -> None:
    """지난 압축본(1500 · 1000)의 자리 · 꼴 없는 8-2D 줄도 `--check-summary` 가 받는다
    (수만 셈한다)."""
    assert (
        checks.check_transcript(["8-2D 고름 2/7; 건너뜀 1; 1번째 대당 Capa 실패(ValueError) #52"])
        == []
    )


def test_source_candidates_stop_at_the_limit(
    simulation_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """후보마다 리비전 표를 읽고 계산하므로 최근 `SOURCE_CANDIDATES` 개까지만 본다 — 그 안에 서는
    것이 없으면 그보다 오래된 서는 데이터셋이 있어도 가장 최근 것으로 돌아간다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    for index in range(2):
        _add_source_dataset(path, f"{SENTINEL}DS-{index}", days_later=index + 1, stop=True)
    monkeypatch.setattr(checks, "SOURCE_CANDIDATES", 2)
    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation = duckdb.connect(str(path), read_only=True)
    try:
        source = checks.load_source(session)
    finally:
        session.close()
    assert source is not None
    assert (source.order, source.sources, source.fell_back) == (1, 3, True)
    assert [item.order for item in source.skipped] == [2]
    assert source.required is not None and source.required.step == "대당 Capa"


def test_derived_source_types_are_the_ones_the_app_writes() -> None:
    """이름이 바뀌면 복제가 원천으로 잘못 골린다. 앱 코드에 같은 글자가 있어야 한다."""
    sources = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (PROJECT_ROOT / "src" / "capa_simulation").rglob("*.py")
    )
    for source_type in checks.DERIVED_SOURCE_TYPES:
        assert f'"{source_type}"' in sources


def test_output_file_holds_the_same_markdown(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "real_data_check.md"

    code, output = _run(
        capsys, "--only", "env,reqb", "--database", str(simulation_db), "--output", str(target)
    )

    assert code == 0
    written = target.read_bytes().decode("utf-8")
    assert b"\r" not in target.read_bytes()
    assert written.strip() == output.strip()
    assert SENTINEL not in written


def test_a_block_that_stops_does_not_take_the_others_with_it(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """한 블록이 예상 밖으로 멈춰도 종류만 적고 다음 블록을 잰다. 멈춘 실행도 앞 블록은 파일에
    남는다."""

    def broken(*_args: object, **_kwargs: object) -> list[str]:
        raise RuntimeError(f"{SENTINEL} 문구")

    def interrupted(*_args: object, **_kwargs: object) -> list[str]:
        raise KeyboardInterrupt

    monkeypatch.setattr(checks, "check_reqb", broken)
    target = tmp_path / "real_data_check.md"
    argv = ["--database", str(simulation_db), "--equipment-database", str(equipment_db)]

    code, output = _run(capsys, "--only", "env,reqb,equipment", *argv, "--output", str(target))

    assert code == 0
    _assert_no_leak(output)
    assert "- `8-3` 블록이 멈췄다 — 실패(RuntimeError)" in output
    assert "### 8-1." in output and "### 8-4." in output
    assert target.read_text(encoding="utf-8").strip() == output.strip()

    monkeypatch.setattr(checks, "check_equipment", interrupted)
    with pytest.raises(KeyboardInterrupt):
        checks.main(["--only", "env,equipment", *argv, "--output", str(target)])
    written = target.read_text(encoding="utf-8")
    assert "### 8-1." in written
    assert "### 8-4." not in written


def test_a_failing_wafer_route_section_leaves_the_rest_of_the_legacy_block(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> object:
        raise ValueError(f"{SENTINEL} cannot reindex on an axis with duplicate labels")

    monkeypatch.setattr(checks, "route_cells", broken)

    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    assert "- Wafer `WF수(매)` 경로 값 — 실패(ValueError)" in output
    assert "reindex" not in output and "Traceback" not in output
    assert "**소요대수**" in output
    assert "**PCB수(K매)**" in output


def test_a_failing_ratio_grouping_stays_inside_the_requirement_section(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """≈60 무리를 세는 `ratio_groups` 가 멈춰도 그 실패는 소요대수 절 안에 머문다 — PCB 절과 8-2
    의 나머지는 그대로 찍히고, 요약 8-2R 줄에는 무리 칸만 「실패(종류)」 다."""

    def broken(*_args: object, **_kwargs: object) -> object:
        raise ValueError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, "ratio_groups", broken)

    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    assert "블록이 멈췄다" not in output
    assert "- ≈60 배 가르기 실패(ValueError)" in output
    assert "**PCB수(K매)**" in output
    bare = _uncoded(_summary(output))
    (requirement,) = [line for line in bare if line.startswith("- 8-2R ")]
    assert re.fullmatch(r"- 8-2R 100\.00% · [\d.]+% · 실패\(ValueError\) · Σ \S+", requirement), (
        bare
    )


# ---------------------------------------------------------------------------------- 8-2C
#
# Chip 꼬리 키 모양(`legacy_comparison.chip_outlier_shape`) — 부하량 표 바로 뒤의 정보 줄 둘. 모양이
# 세 꼴을 가르는지는 `tests/test_legacy_comparison.py` 가 보고, 여기서는 블록 자리 · 요약 줄 꼴 ·
# 확인 코드 · `--check-summary` · 값이 새지 않는지를 본다.

CHIP_SHAPE_LINE: Final = re.compile(
    r"- 8-2C 격자 (?P<unit>[\d.]+|-) (?P<on>[\d,]+)/(?P<cells>[\d,]+) · 밖 (?P<tail>[\d,]+) · "
    r"신규큼 [\d,]+ · 안 (?:[\d,]+|-) · 몫 (?:[\d.]+%|<0\.01%|-) · 하위5% [\d,]+"
)
CHIP_ROUTE_LINE: Final = re.compile(
    r"- 8-2C2 (?:PKG [\d,]+/[\d,]+ · CHIP [\d,]+/[\d,]+ · WF [\d,]+/[\d,]+|경로 \S+) · "
    r"형제 [\d,]+/[\d,]+ (?:[\d.]+%|-)"
)


def _grid(*counts: int) -> tuple[tuple[float, int], ...]:
    """`GRID_UNITS` 차례의 (격자, 그 위 칸)."""
    return tuple(zip(GRID_UNITS, counts, strict=True))


def _chip_row(output: str) -> list[str]:
    """8-2 부하량 표의 Chip 줄 칸."""
    (row,) = [line for line in output.splitlines() if line.startswith("| Chip `Plan_Chip(K개)` |")]
    return [cell.strip() for cell in row.strip("|").split("|")]


def test_the_chip_tail_lines_follow_the_load_table_and_their_codes_hold(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """요약 `8-2C` · `8-2C2` 는 `8-2L` 바로 뒤에 서고, 밖 수는 부하량 표 Chip 줄의 `>1%` 와 같다.
    본문은 부하량 표 바로 뒤다. 두 줄의 확인 코드가 서고 `--check-summary` 가 두 줄을 센다 — 한
    자리를 바꾸면 그 줄을 잡는다."""
    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    lines = _summary(output)
    keys = [line.split(" ", 2)[1] for line in lines]
    assert keys[keys.index("8-2L") + 1 : keys.index("8-2L") + 3] == ["8-2C", "8-2C2"]
    chip = _summary_line(output, "8-2C")
    found = CHIP_SHAPE_LINE.fullmatch(chip)
    assert found is not None, chip
    assert found.group("tail") == _chip_row(output)[6]
    # 합성 표본은 원천 소요대수를 표지값으로 채워 경로 키 대조가 선다.
    route = _summary_line(output, "8-2C2")
    assert CHIP_ROUTE_LINE.fullmatch(route), route
    assert route.startswith("- 8-2C2 PKG ")
    assert output.index("| Chip `Plan_Chip(K개)` |") < output.index("**Chip 꼬리 키**")
    assert output.index("**Chip 꼬리 키**") < output.index("**Wafer `WF수(매)` 경로 값**")

    carried = [line for line in lines if line.startswith(("- 8-2C ", "- 8-2C2 "))]
    assert checks.check_transcript(carried) == []
    transcript = tmp_path / "transcript.md"
    transcript.write_text("\n".join(carried), encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 0
    assert capsys.readouterr().out.splitlines() == ["확인 코드가 있는 줄 2 · 맞지 않는 것 0"]
    slipped = carried[0].replace("밖 ", "밖 9", 1)
    transcript.write_text("\n".join([slipped, carried[1]]), encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "확인 코드가 있는 줄 2 · 맞지 않는 것 1"
    assert out[1].startswith("- 줄 1 — 확인 코드가 맞지 않는다")


def test_a_quantized_legacy_chip_sits_on_its_grid_and_its_values_stay_out(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """기존 `Plan_Chip(K개)` 칸을 0.001K 로 올리면 격자가 그 단위로 서고 모든 칸이 그 위에 놓인다.
    칸 값 · 키별 값은 찍지 않는다(값을 심어 본다)."""
    path = _seed_copy(simulation_db, tmp_path, "quantized")
    planted = 4321.987
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE raw_data.core_data SET "Plan_Chip(K개)" = ceil("Plan_Chip(K개)" * 1000) / 1000'
        )
        connection.execute(
            'UPDATE raw_data.core_data SET "Plan_Chip(K개)" = ? WHERE "Plan_Chip(K개)" = ('
            'SELECT max("Plan_Chip(K개)") FROM raw_data.core_data)',
            [planted],
        )

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    for shown in (f"{planted}", f"{planted:,}", f"{planted:.2f}", f"{planted:,.2f}"):
        assert shown not in output
    found = CHIP_SHAPE_LINE.fullmatch(_summary_line(output, "8-2C"))
    assert found is not None
    assert found.group("unit") == "0.001"
    assert found.group("on") == found.group("cells")


def test_the_chip_tail_lines_without_a_tail_or_a_chip_comparison() -> None:
    """꼬리가 없어도 두 줄은 같은 칸 차례로 서고(빈 칸은 `-`), Chip 대조가 없으면 `8-2C` 한 줄에
    까닭만 남고 `8-2C2` 는 서지 않는다(런북 8-6 범례)."""
    empty = ChipOutlierShape(
        cells=2_345,
        grid=_grid(0, 3, 40, 400, 1_000, 2_000, 2_340, 2_342, 2_343, 2_344),
        unit=0.001,
        keys=1_234,
        tail=(),
        routes=(("PKG", 0, 0), ("CHIP", 0, 0), ("WF", 0, 0)),
    )
    lines = [
        line for line in checks.summary_lines(checks.chip_shape_notes(empty)) if "8-2C" in line
    ]
    assert _uncoded(lines) == [
        "- 8-2C 격자 0.001 2,340/2,345 · 밖 0 · 신규큼 0 · 안 0 · 몫 - · 하위5% 0",
        "- 8-2C2 PKG 0/0 · CHIP 0/0 · WF 0/0 · 형제 0/0 -",
    ]
    assert checks.check_transcript(lines) == []

    contract = load_core_data_contract()
    for chip, shown in (
        (checks.ComparisonResult(label="Chip", failure="원천이 비어 대조 불가"), "빔"),
        (checks.ComparisonResult(label="Chip", failure="실패(KeyError)"), "실패(KeyError)"),
        (None, "-"),
    ):
        notes: list[str] = []
        body = checks._chip_shape_section(
            pd.DataFrame(), chip, checks.Required(frame=None), contract, notes
        )
        assert notes == [f"- 8-2C {shown}"]
        assert f"- Chip 대조가 없어 재지 않았다 — {shown}" in body


# ---------------------------------------------------------------------------------- 8장 정보 줄 넷
#
# 운영환경 리뷰 R2-13 의 정보 칸 — 8-2R 끝 칸 Σ, 8-2Z(기존 0 · 신규 있음 가름), 8-2C3 · 8-2C4(Chip
# 꼬리 키 덧칸), 8-2P2(공정 빈 행의 생산수량), 8-4m(모듈 환산비 합). 판정 · 기대 없이 수만 낸다.
# 합성 DEMO 사본에 꼴을 심어 칸 값이 따라 움직이는지 본다.


def _shapes_copy(simulation_db: Path, tmp_path: Path) -> Path:
    """한 공정의 경로 행 기존 소요대수를 0 으로, 그 공정의 Lot 측정률을 빈 값으로, WF측정률 행을
    지운 사본 — 계획 행 일곱의 `계획기초정보여부` 를 N 셋 · 빈칸 둘 · 다른표기 하나 · (생산 0 인) N
    하나로 바꾼다. 측정률 값 0 은 계산이 그 경로 소요 0 으로 세어 「기존 0 · 신규 있음」 에 들지
    않으므로 빈 값(→ 1.0)으로 심는다."""
    path = _seed_copy(simulation_db, tmp_path, "info-shapes")
    blank = "nullif(trim(\"공정\"), '') IS NULL"
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE raw_data.core_data SET "소요대수" = 0 WHERE "공정" LIKE \'%Final_Test\''
        )
        connection.execute(
            'UPDATE rev_data.rq_lot_ratio SET "Lot 측정률" = NULL WHERE "공정" LIKE \'%Final_Test\''
        )
        connection.execute("DELETE FROM rev_data.rq_wf_ratio WHERE \"공정\" LIKE '%Final_Test'")
        rows = [
            row[0]
            for row in connection.execute(
                f"SELECT rowid FROM raw_data.core_data WHERE {blank} ORDER BY rowid"
            ).fetchall()
        ]
        for rowid, flag in zip(rows[:7], ["N", "N", "N", None, "  ", "x", "N"], strict=True):
            connection.execute(
                'UPDATE raw_data.core_data SET "계획기초정보여부" = ? WHERE rowid = ?',
                [flag, rowid],
            )
        connection.execute(
            'UPDATE raw_data.core_data SET "생산수량" = 0 WHERE rowid = ?', [rows[6]]
        )
    return path


def _route_row(output: str) -> list[str]:
    """8-2R 소요대수 표의 경로 키 첫 줄 칸."""
    head = f"| {checks.ROUTE_KEY_LABEL} · 같은 경로 반복을 접음 |"
    (row,) = [line for line in output.splitlines() if line.startswith(head)]
    return [cell.strip() for cell in row.strip("|").split("|")]


def test_the_info_lines_follow_their_blocks_and_move_with_the_planted_shapes(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """8-2Z 는 8-2R 바로 뒤, 8-2C3 · 8-2C4 는 8-2C2 뒤에 선다. 8-2Z 키는 경로 키 표의 「기존
    0·신규 있음」 과 같고 심은 측정률 꼴(Lot 빈 값 · WF 행 없음)이 칸을 옮긴다. 8-2R 끝 칸은 표의
    Σ신규÷Σ기존 이다. 공정 빈 행의 생산수량은 본문에만 심은 표기 갈래 그대로 서고 요약 줄(8-2P2)은
    걷었다. 확인 코드 · 줄 안 식이 서고 값은 새지 않는다."""
    path = _shapes_copy(simulation_db, tmp_path)

    code, output = _run(capsys, "--only", "legacy", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    lines = _summary(output)
    keys = [line.split(" ", 2)[1] for line in lines]
    for before, after in (
        ("8-2C2", "8-2C3"),
        ("8-2C3", "8-2C4"),
        ("8-2C4", "8-2C5"),
        ("8-2R", "8-2Z"),
    ):
        assert keys[keys.index(before) + 1] == after, keys
    route = _route_row(output)
    zero = re.fullmatch(
        r"- 8-2Z 키 (?P<n>[\d,]+) · 몫 [\d.]+% · L (?P<lot>\S+) · W (?P<wf>\S+)",
        _summary_line(output, "8-2Z"),
    )
    assert zero is not None
    assert zero.group("n") == route[8] and int(route[8].replace(",", "")) > 0
    assert (zero.group("lot"), zero.group("wf")) == (f"0/{route[8]}/0", f"0/0/{route[8]}")
    assert _summary_line(output, "8-2R").endswith(f" · Σ {route[7]}")
    assert "8-2P2" not in keys
    assert (
        "- 공정 빈데 계획 행 아님 7행 · 그 가운데 `생산수량` > 0 6행(85.71%) — "
        "`계획기초정보여부` N 3 · 빈칸 2 · 다른표기 1"
    ) in output
    tail = re.search(r"· 밖 (\d+) ·", _summary_line(output, "8-2C"))
    assert tail is not None
    assert _summary_line(output, "8-2C3").startswith(f"- 8-2C3 밖 {tail.group(1)} = ")
    assert _summary_line(output, "8-2C5") == (
        f"- 8-2C5 못봄 0/{tail.group(1)} · EDS못견줌 0/{tail.group(1)} · EDS없음 0/{tail.group(1)}"
    )
    assert "**기존 0 · 신규 있음 키**" in output and "**공정 빈 행의 생산수량**" in output
    assert output.index("**Chip 꼬리 키 덧칸**") < output.index("**Wafer `WF수(매)` 경로 값**")

    carried = [
        line
        for line in lines
        if line.split(" ", 2)[1] in {"8-2C3", "8-2C4", "8-2C5", "8-2Z", "8-2R"}
    ]
    assert checks.check_transcript(carried) == []
    transcript = tmp_path / "transcript.md"
    transcript.write_text("\n".join(carried), encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 0
    assert capsys.readouterr().out.splitlines() == ["확인 코드가 있는 줄 5 · 맞지 않는 것 0"]
    slipped = [line.replace("키 ", "키 1", 1) if " 8-2Z " in line else line for line in carried]
    transcript.write_text("\n".join(slipped), encoding="utf-8")
    assert checks.main(["--check-summary", str(transcript)]) == 1
    assert capsys.readouterr().out.splitlines()[0] == "확인 코드가 있는 줄 5 · 맞지 않는 것 1"


def test_each_info_line_carries_its_own_count_and_stays_short() -> None:
    """칸마다 제 수를 싣는다(모든 수가 서로 달라 칸끼리 바뀌면 잡는다). 줄 안 식은 스스로 서고 한
    항을 바꾸면 잡힌다. 확인 코드까지 90 자 안 — 8-2Z · 8-4m · 8-2C4 · 8-2C5 는 네 자리,
    8-2C3 은 무리 여덟이 다 있을 때 네 자리 키 · 가장 긴 이름 셋 + 외 + 그밖까지 잰다(이름은
    셋까지만 서고 나머지는 `외` 로 모이므로 무리 수는 줄 길이를 바꾸지 않는다)."""
    split = ZeroLegacySplit(
        keys=1_234,
        share=0.1234,
        lot=(("zero", 11), ("blank", 22), ("missing", 33), ("positive", 44), ("negative", 5)),
        wf=(("zero", 66), ("blank", 77), ("missing", 88), ("positive", 99), ("negative", 6)),
        groups=(),
        other_divisions=0,
    )
    mix = ChipTailMix(
        tail=395,
        divisions=(("Buffer", 12), ("Core", 340), ("Dummy", 8), ("Top_Dummy", 30)),
        other=5,
        other_kinds=2,
        eds_ratio=31,
        eds_unusable=44,
        eds_missing=2,
        custom_split=17,
    )
    sums = checks.ModuleSums(groups=57, off=6, low=4, high=2, blank=1)
    notes = [
        checks.zero_legacy_note(split),
        *checks.chip_mix_notes(mix),
        checks.chip_miss_note(mix, 26),
        checks.module_sum_note(sums),
        checks.module_sum_note("실패(CatalogException)"),
    ]
    lines = [line for line in checks.summary_lines(notes) if line.startswith("- 8-")]
    assert checks.check_transcript(lines) == []
    assert _uncoded(lines) == [
        "- 8-2Z 키 1,234 · 몫 12.34% · L 11/22/33 · W 66/77/88",
        "- 8-2C3 밖 395 = Core 340 + Top_Dummy 30 + Buffer 12 + 외 8 + 그밖 5",
        "- 8-2C4 EDS비 31/395 · CUSTOM뺌 378/395",
        "- 8-2C5 못봄 26/395 · EDS못견줌 44/395 · EDS없음 2/395",
        "- 8-4m 묶음 57 · 어긋남 6 = 작음 4 + 큼 2 · 빈칸 1",
        "- 8-4m 실패(CatalogException)",
    ]
    broken = [line.replace("작음 4", "작음 5", 1) for line in lines if "8-4m 묶음" in line]
    assert checks.check_transcript(broken) != []
    bare_mix = ChipTailMix(
        tail=0,
        divisions=(),
        other=0,
        other_kinds=0,
        eds_ratio=None,
        eds_unusable=None,
        eds_missing=None,
        custom_split=0,
    )
    assert _uncoded(
        [
            line
            for line in checks.summary_lines(
                [*checks.chip_mix_notes(bare_mix), checks.chip_miss_note(bare_mix, 0)]
            )
            if line.startswith("- 8-")
        ]
    ) == [
        "- 8-2C3 밖 0 = 그밖 0",
        "- 8-2C4 EDS비 -/0 · CUSTOM뺌 0/0",
        "- 8-2C5 못봄 0/0 · EDS못견줌 -/0 · EDS없음 -/0",
    ]
    # 이름이 셋 이하면 `외` 가 없고, 같은 수는 어휘 차례로 선다.
    three = replace(mix, tail=18, divisions=(("Buffer", 6), ("Core", 6), ("Top_Dummy", 6)), other=0)
    assert _uncoded(
        [
            line
            for line in checks.summary_lines(checks.chip_mix_notes(three))
            if line.startswith("- 8-2C3 ")
        ]
    ) == ["- 8-2C3 밖 18 = Buffer 6 + Core 6 + Top_Dummy 6"]

    # 8-2C3 최악 꼴 — 계약 어휘 · Top_Dummy 여덟이 다 있고 가장 긴 이름 셋이 위에 서며, 밖 · 셋 ·
    # 외 · 그밖이 모두 네 자리다(식도 선다).
    every = (*checks.DECLARED_DIVISIONS, TOP_DUMMY_DIVISION)
    longest = {TOP_DUMMY_DIVISION: 1_999, "Buffer": 1_998, "Master": 1_997}
    assert {len(name) for name in longest} == {len(name) for name in sorted(every, key=len)[-3:]}
    widest_mix = replace(
        mix,
        tail=9_999,
        divisions=tuple((name, longest.get(name, 400)) for name in every),
        other=2_005,
        eds_ratio=9_998,
        eds_unusable=9_997,
        eds_missing=9_995,
        custom_split=1_234,
    )
    widest = [
        line
        for line in checks.summary_lines(checks.chip_mix_notes(widest_mix))
        if line.startswith("- 8-2C3 ")
    ]
    assert _uncoded(widest) == [
        "- 8-2C3 밖 9,999 = Top_Dummy 1,999 + Buffer 1,998 + Master 1,997 + 외 2,000 + 그밖 2,005"
    ]
    assert checks.check_transcript(widest) == []
    assert checks.check_transcript([widest[0].replace("외 2,000", "외 2,001", 1)]) != []

    wide = [
        checks.zero_legacy_note(
            replace(
                split,
                keys=9_999,
                share=0.9999,
                lot=tuple((state, 9_999) for state, _ in split.lot),
                wf=tuple((state, 9_999) for state, _ in split.wf),
            )
        ),
        *checks.chip_mix_notes(widest_mix),
        checks.chip_miss_note(widest_mix, 9_996),
        checks.module_sum_note(
            checks.ModuleSums(groups=9_999, off=9_998, low=4_999, high=4_999, blank=9_999)
        ),
    ]
    coded = [line for line in checks.summary_lines(wide) if line.startswith("- 8-")]
    assert len(coded) == 5 and max(len(line) for line in coded) <= 90, coded
    # 무리 이름은 계약 어휘 전부 · Top_Dummy 를 실어도 런북 5장 자가 점검 그물에 걸리지 않는다 — 한
    # 줄에 셋까지 서므로 셋씩 나눠 모든 이름이 한 번은 찍히게 한다.
    size = checks.CHIP_MIX_SUMMARY_NAMES
    named = [
        line
        for start in range(0, len(every), size)
        for line in checks.chip_mix_notes(
            replace(mix, divisions=tuple((name, 1) for name in every[start : start + size]))
        )
    ]
    assert all(any(name in line.split() for line in named) for name in every), named
    pattern = _self_check_pattern()
    assert not any(pattern.search(line) for line in [*coded, *named]), named


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("zero_legacy_split", "8-2Z"),
        ("chip_tail_mix", "8-2C3"),
        ("chip_tail_keys_with", "8-2C5"),
    ],
)
def test_a_failing_info_line_stays_inside_its_cell(
    simulation_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    key: str,
) -> None:
    """정보 칸 하나가 멈춰도 그 실패는 그 키 칸에 종류만 남고(문구는 찍지 않는다) 8-2R · 8-2P ·
    8-2K 와 Wafer 경로 · 소요대수 절은 그대로다. 덧칸(8-2C3)이 멈추면 8-2C4 · 8-2C5 는 서지 않고,
    8-2C5 만 멈추면 8-2C3 · 8-2C4 는 선다."""

    def broken(*_args: object, **_kwargs: object) -> object:
        raise ValueError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, name, broken)

    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    bare = _uncoded(_summary(output))
    assert f"- {key} 실패(ValueError)" in bare
    assert any(line.startswith("- 8-2R 100.00% · ") for line in bare)
    assert any(line.startswith("- 8-2P 종류 ") for line in bare)
    assert any(line.startswith("- 8-2K 종류 ") for line in bare)
    assert "**Wafer `WF수(매)` 경로 값**" in output and "**PCB수(K매)**" in output
    if key == "8-2C3":
        assert not any(line.startswith(("- 8-2C4 ", "- 8-2C5 ")) for line in bare)
    if key == "8-2C5":
        assert any(line.startswith("- 8-2C3 밖 ") for line in bare)
        assert any(line.startswith("- 8-2C4 EDS비 ") for line in bare)


def test_the_module_sum_line_splits_the_off_groups(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Main 설비 묶음의 모듈 환산비 합이 ±0.01 밖이면 작음 · 큼으로 가르고, 빈 환산비(1.0 으로 셈)가
    든 어긋난 묶음을 따로 센다 — 요약 `8-4m` 과 본문 줄이 같은 수다. 이름은 찍지 않는다."""
    path = tmp_path / "module-sums" / "equipment_availability.duckdb"
    path.parent.mkdir()
    low = [_equipment_row(f"{SENTINEL}EQ-L{i}", f"{SENTINEL}MAIN-L", 0.2) for i in range(4)]
    high = [
        _equipment_row(f"{SENTINEL}EQ-H0", f"{SENTINEL}MAIN-H", 0.5),
        _equipment_row(f"{SENTINEL}EQ-H1", f"{SENTINEL}MAIN-H", cast(float, None)),
    ]
    even = [_equipment_row(f"{SENTINEL}EQ-E{i}", f"{SENTINEL}MAIN-E", 0.5) for i in range(2)]
    _legacy_equipment_database(path, [(1, None, [*low, *high, *even])])

    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(path),
    )

    assert code == 0
    _assert_no_leak(output)
    assert _summary_line(output, "8-4m") == "- 8-4m 묶음 3 · 어긋남 2 = 작음 1 + 큼 1 · 빈칸 1"
    assert "| └ 합이 1 보다 작은 묶음 | 1 |" in output
    assert "| └ 합이 1 보다 큰 묶음 | 1 |" in output
    assert "| └ 그 가운데 환산비 빈 모듈 행이 든 묶음(빈 값은 1.0 으로 셈) | 1 |" in output
    keys = [line.split(" ", 2)[1] for line in _summary(output)]
    assert keys[keys.index("8-4") + 1] == "8-4m"


def test_a_boundary_module_sum_is_split_like_the_body(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """DOUBLE 합이 경계에 선 묶음(0.33 × 3 · 0.5 + 0.51 · 빈 값 + 0.01)도 본문 「합이 1 이 아닌
    묶음」 과 같은 술어로 작음 · 큼에 가른다 — 본문의 어긋남 수와 8-4m `어긋남` 이 같고, 빈칸은
    어긋남을 넘지 않는다."""
    path = tmp_path / "module-edges" / "equipment_availability.duckdb"
    path.parent.mkdir()
    thirds = [_equipment_row(f"{SENTINEL}EQ-T{i}", f"{SENTINEL}MAIN-T", 0.33) for i in range(3)]
    over = [
        _equipment_row(f"{SENTINEL}EQ-O0", f"{SENTINEL}MAIN-O", 0.5),
        _equipment_row(f"{SENTINEL}EQ-O1", f"{SENTINEL}MAIN-O", 0.51),
    ]
    blank = [
        _equipment_row(f"{SENTINEL}EQ-B0", f"{SENTINEL}MAIN-B", cast(float, None)),
        _equipment_row(f"{SENTINEL}EQ-B1", f"{SENTINEL}MAIN-B", 0.01),
    ]
    even = [_equipment_row(f"{SENTINEL}EQ-E{i}", f"{SENTINEL}MAIN-E", 0.5) for i in range(2)]
    _legacy_equipment_database(path, [(1, None, [*thirds, *over, *blank, *even])])

    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(path),
    )

    assert code == 0
    _assert_no_leak(output)
    body = re.search(r"\| Main 설비 묶음 / [^|]*\(±0\.01\) \| ([\d,]+) / ([\d,]+) \|", output)
    assert body is not None, output
    groups, off = (int(value.replace(",", "")) for value in body.groups())
    line = _summary_line(output, "8-4m")
    assert line == "- 8-4m 묶음 4 · 어긋남 3 = 작음 1 + 큼 2 · 빈칸 1"
    assert line.startswith(f"- 8-4m 묶음 {groups} · 어긋남 {off} = ")
    assert "| └ 합이 1 보다 작은 묶음 | 1 |" in output
    assert "| └ 합이 1 보다 큰 묶음 | 2 |" in output


def test_a_failing_chip_shape_stays_inside_its_section(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """꼬리 모양을 재다 멈춰도 그 실패는 8-2C 칸에 머문다 — 문구는 찍지 않고, 8-2C2 는 서지 않으며
    Wafer 경로 · 소요대수 절과 8-2R 은 그대로다."""

    def broken(*_args: object, **_kwargs: object) -> object:
        raise ValueError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, "chip_outlier_shape", broken)

    code, output = _run(capsys, "--only", "legacy", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    assert "- Chip 꼬리 키 모양 — 실패(ValueError)" in output
    assert "**Wafer `WF수(매)` 경로 값**" in output and "**소요대수**" in output
    bare = _uncoded(_summary(output))
    assert bare[1] == "- 8-2C 실패(ValueError)"
    assert not any(line.startswith("- 8-2C2 ") for line in bare)
    assert any(line.startswith("- 8-2R 100.00% · ") for line in bare)


def _tail_key(
    rate: float,
    rising: bool,
    share: float,
    rank: float,
    within: bool,
    siblings: int,
    sibling_rate: float,
) -> ChipTailKey:
    return ChipTailKey(
        rate=rate,
        rising=rising,
        share=share,
        rank=rank,
        cells=1,
        within_grid=within,
        siblings=siblings,
        sibling_rate=sibling_rate,
        routes=(("PKG", 0, 1), ("CHIP", 1, 1), ("WF", 0, 1)),
    )


def test_each_chip_tail_cell_carries_its_own_count() -> None:
    """두 줄의 칸마다 제 수를 싣는다 — 모든 수가 서로 다른 모양을 글자 그대로 맞대 칸끼리 바뀌면
    잡는다. 가장 큰 몫과 가장 큰 형제 합 차이율은 꼬리 가운데(첫 · 끝 아님)의 서로 다른 키에
    있다."""
    tail = (
        _tail_key(0.31, True, 0.0123, 0.40, True, 2, 0.0456),
        _tail_key(0.27, False, 0.0234, 0.03, False, 1, 0.27),
        _tail_key(0.22, True, 5.4321, 0.97, False, 3, 0.0789),
        _tail_key(0.18, False, 0.0345, 0.50, True, 2, 0.0012),
        _tail_key(0.15, False, 0.0456, 0.60, False, 4, 0.4567),
        _tail_key(0.12, True, 0.0567, 0.70, False, 1, 0.12),
        _tail_key(0.09, False, 0.0678, 0.80, False, 1, 0.09),
    )
    shape = ChipOutlierShape(
        cells=4_321,
        grid=_grid(0, 12, 105, 987, 2_100, 3_456, 4_300, 4_310, 4_314, 4_318),
        unit=0.001,
        keys=1_234,
        tail=tail,
        routes=(("PKG", 1, 5), ("CHIP", 6, 7), ("WF", 2, 9)),
    )

    def bare(sample: ChipOutlierShape, state: str | None = None) -> list[str]:
        lines = [
            line
            for line in checks.summary_lines(checks.chip_shape_notes(sample, state))
            if line.startswith("- 8-2C")
        ]
        assert checks.check_transcript(lines) == []
        return _uncoded(lines)

    assert bare(shape) == [
        "- 8-2C 격자 0.001 4,300/4,321 · 밖 7 · 신규큼 3 · 안 2 · 몫 543.21% · 하위5% 1",
        "- 8-2C2 PKG 1/5 · CHIP 6/7 · WF 2/9 · 형제 4/7 45.67%",
    ]
    # 단위가 없으면 n 은 가장 잔 격자 위 칸이고 안은 `-`, 경로 대조가 없으면 그 까닭 한 칸이다.
    assert bare(replace(shape, unit=None), None)[0] == (
        "- 8-2C 격자 - 4,318/4,321 · 밖 7 · 신규큼 3 · 안 - · 몫 543.21% · 하위5% 1"
    )
    assert bare(replace(shape, routes=None), "빔")[1] == "- 8-2C2 경로 빔 · 형제 4/7 45.67%"
    # 본문의 묶음 줄도 같은 수다(맞대진 키는 본문에만).
    body = checks._chip_shape_lines(shape, None)
    assert body[1] == (
        "- 밖(차이율 > 1%) 7 / 맞대진 키 1,234 · 신규 > 기존 3 · |신규 − 기존| < 격자 × 칸 2 · "
        "형제 계획 줄이 있는 키 4"
    )


def test_the_chip_tail_lines_stay_short_at_large_counts() -> None:
    """요약 줄은 손으로 옮기므로 확인 코드까지 90 자 안이다 — 칸 · 맞대진 키 다섯 자리, 꼬리 키 세
    자리, 경로 키 네 자리까지 잰다(그보다 크면 넘칠 수 있다)."""
    many = ChipTailKey(
        rate=0.6,
        rising=True,
        share=12.3456,
        rank=0.01,
        cells=9,
        within_grid=True,
        siblings=9,
        sibling_rate=0.99,
        routes=(("PKG", 9, 9), ("CHIP", 9, 9), ("WF", 9, 9)),
    )
    shape = ChipOutlierShape(
        cells=99_999,
        grid=tuple((unit, 99_999) for unit in GRID_UNITS),
        unit=GRID_UNITS[-1],
        keys=99_999,
        tail=(many,) * 999,
        routes=(("PKG", 9_999, 9_999), ("CHIP", 9_999, 9_999), ("WF", 9_999, 9_999)),
    )
    tiny = replace(shape, unit=None, tail=(replace(many, share=1e-7, within_grid=None),))

    for state, sample in ((None, shape), ("실패(ValueError)", replace(shape, routes=None))):
        lines = checks.summary_lines(checks.chip_shape_notes(sample, state))
        notes = [line for line in lines if line.startswith("- 8-2C")]
        assert len(notes) == 2 and max(len(line) for line in notes) <= 90, notes
        assert checks.check_transcript(notes) == []
        assert CHIP_SHAPE_LINE.fullmatch(_uncoded(notes)[0]), notes
        assert CHIP_ROUTE_LINE.fullmatch(_uncoded(notes)[1]), notes
    # 칸은 그 수에서 온다 — 밖은 꼬리 키 수(맞대진 키 수가 아니다), 경로는 소요기준 차례대로.
    first, second = _uncoded(
        [n for n in checks.summary_lines(checks.chip_shape_notes(shape)) if n.startswith("- 8")]
    )
    assert first == (
        "- 8-2C 격자 0.000001 99,999/99,999 · 밖 999 · 신규큼 999 · 안 999 · 몫 1234.56% · "
        "하위5% 999"
    )
    assert second == (
        "- 8-2C2 PKG 9,999/9,999 · CHIP 9,999/9,999 · WF 9,999/9,999 · 형제 999/999 99.00%"
    )
    (line, _route) = _uncoded(
        [n for n in checks.summary_lines(checks.chip_shape_notes(tiny)) if n.startswith("- 8")]
    )
    # 지수 표기를 옮기지 않는다 — 아주 작은 몫은 `<0.01%`, 단위가 없으면 격자 `-` · 안 `-`.
    assert " 격자 - " in line and " 안 - " in line and " 몫 <0.01% " in line and "e-" not in line


def test_a_failing_summary_line_keeps_the_block(
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """요약 줄을 짓다 멈춰도(칸이 비는 등) 블록 출력은 그대로 남고 요약에는 그 키와 종류만
    적는다."""
    shape = checks._column_shape_lines

    def without_facts(
        connection: duckdb.DuckDBPyConnection,
        revision_id: str,
        facts: dict[str, str] | None = None,
        *,
        official: object = None,
    ) -> list[str]:
        return shape(connection, revision_id)

    monkeypatch.setattr(checks, "_column_shape_lines", without_facts)

    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(equipment_db),
    )

    assert code == 0
    assert "블록이 멈췄다" not in output
    assert "| Area Code(classification_1) = Main | 4 |" in output
    # 이관 확인 줄(8-4s)은 따로 지어 8-4 줄이 멈춰도 남는다.
    assert _uncoded(_summary(output)) == [
        "- 8-4 요약 실패(KeyError)",
        "- 8-4m 묶음 1 · 어긋남 1 = 작음 1 + 큼 0 · 빈칸 0",
        "- 8-4s G0 · Y0",
        "- 8-4u 행 9 = H 6 + E 1 + 앞 0 + 다른 1 + 빈 1 · 뺌 2/6",
    ]


def test_a_locked_database_stops_with_the_app_running_message(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(*_args: object, **_kwargs: object) -> duckdb.DuckDBPyConnection:
        raise duckdb.IOException(f"Could not set lock on file {SENTINEL}")

    monkeypatch.setattr(duckdb, "connect", locked)

    code, output = _run(capsys, "--only", "env", "--database", str(simulation_db))

    assert code == 1
    assert "앱이 떠 있으면 먼저 끄세요" in output
    assert SENTINEL not in output


def _record_opens(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """`duckdb.connect` 가 연 파일 이름. 여는 것은 그대로 연다."""
    opened: list[str] = []
    connect = duckdb.connect

    def recording(database: str, *args: object, **kwargs: object) -> duckdb.DuckDBPyConnection:
        opened.append(Path(database).name)
        return connect(database, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(duckdb, "connect", recording)
    return opened


def _point_defaults_at(monkeypatch: pytest.MonkeyPatch, simulation: Path, equipment: Path) -> None:
    """앱의 운영 DB 경로(인자 기본값)를 바꿔 끼운다 — 그 경로를 열 때만 앱 프로세스를 훑는다."""
    monkeypatch.setattr(checks, "DUCKDB_PATH", simulation)
    monkeypatch.setattr(checks, "EQUIPMENT_DUCKDB_PATH", equipment)


@pytest.mark.parametrize(
    "argv",
    [(), ("--only", "equipment"), ("--only", "env", "--database", "copy.duckdb")],
    ids=["both-defaults", "equipment-default", "simulation-copy-equipment-default"],
)
def test_a_resting_user_app_stops_the_run_before_any_database_opens(
    argv: tuple[str, ...],
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """앱은 rerun 동안만 DB 를 쥔다 — 쉬는 앱은 잠금 확인을 지나쳐, 그대로 돌면 그동안
    사용자 화면이 「데이터베이스를 열지 못했습니다」가 된다. 운영 DB 를 열 때는 프로세스를 먼저
    보고 멈춘다."""
    _point_defaults_at(monkeypatch, simulation_db, equipment_db)
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: 1)
    opened = _record_opens(monkeypatch)

    code, output = _run(capsys, *argv)

    assert code == 1
    assert "사용자 앱이 떠 있습니다" in output
    assert "### 8-" not in output
    assert opened == []


@pytest.mark.parametrize("scan", [0, None], ids=["no-app", "scan-failed"])
def test_with_no_app_seen_the_run_goes_on_and_says_when_it_could_not_look(
    scan: int | None,
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """프로세스를 살피지 못하면 지금처럼 잠금 확인으로 넘어가되, 잠금만 봤다는 것을 한 줄 남긴다."""
    _point_defaults_at(monkeypatch, simulation_db, equipment_db)
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: scan)

    code, output = _run(capsys, "--only", "env")

    assert code == 0
    assert "### 8-1." in output
    assert ("DB 잠금만 봤다" in output) is (scan is None)


def test_a_resting_new_entry_app_also_stops_the_run_before_any_database_opens(
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """새 진입(`run_web_server.py` — 바꾼 뒤의 새 화면)도 사용자 앱이다 — 화면 확인 스크립트의
    같은 함수(`running_web_app_count`)로 세고, 지금 진입과 같은 줄로 멈춘다."""
    _point_defaults_at(monkeypatch, simulation_db, equipment_db)
    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", lambda *_a, **_k: 1)
    opened = _record_opens(monkeypatch)

    code, output = _run(capsys)

    assert code == 1
    assert "사용자 앱이 떠 있습니다" in output
    assert "### 8-" not in output
    assert opened == []


@pytest.mark.parametrize(
    ("current", "web", "noted"),
    [(0, None, True), (None, None, True), (None, 0, True), (0, 0, False)],
    ids=["web-scan-failed", "both-failed", "current-failed", "none"],
)
def test_the_could_not_look_line_is_said_once_for_either_entry(
    current: int | None,
    web: int | None,
    noted: bool,
    simulation_db: Path,
    equipment_db: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _point_defaults_at(monkeypatch, simulation_db, equipment_db)
    monkeypatch.setattr(check_deploy_screens, "running_app_count", lambda *_a, **_k: current)
    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", lambda *_a, **_k: web)

    code, output = _run(capsys, "--only", "env")

    assert code == 0
    assert "### 8-1." in output
    assert output.count("DB 잠금만 봤다") == (1 if noted else 0)


def test_copies_do_not_look_for_the_new_entry_either(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _point_defaults_at(monkeypatch, tmp_path / "app.duckdb", tmp_path / "app_equipment.duckdb")

    def must_not_look(*_args: object, **_kwargs: object) -> int:
        raise AssertionError("사본만 볼 때는 앱 프로세스를 훑지 않는다")

    monkeypatch.setattr(check_deploy_screens, "running_web_app_count", must_not_look)
    argv = ("--only", "env", "--database", str(simulation_db))
    code, _ = _run(capsys, *argv, "--equipment-database", str(equipment_db))

    assert code == 0


@pytest.mark.parametrize(
    "argv",
    [
        ("--only", "env", "--database", "{sim}", "--equipment-database", "{eq}"),
        ("--only", "legacy", "--database", "{sim}"),
        ("--only", "bdq"),
    ],
    ids=["both-copies", "simulation-copy-only", "bigdataquery-only"],
)
def test_copies_and_the_bigdataquery_block_do_not_look_for_the_app(
    argv: tuple[str, ...],
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """사본만 열거나 DB 를 열지 않는 블록은 사용자 앱과 겹치지 않는다 — 앱이 떠 있어도 돈다."""
    _point_defaults_at(monkeypatch, tmp_path / "app.duckdb", tmp_path / "app_equipment.duckdb")
    monkeypatch.setitem(sys.modules, "bigdataquery", None)

    def must_not_look(*_args: object, **_kwargs: object) -> int:
        raise AssertionError("사본·BigDataQuery 만 볼 때는 앱 프로세스를 훑지 않는다")

    monkeypatch.setattr(check_deploy_screens, "running_app_count", must_not_look)
    filled = [part.format(sim=simulation_db, eq=equipment_db) for part in argv]

    code, output = _run(capsys, *filled)

    assert code == 0
    assert "사용자 앱이 떠 있습니다" not in output


def test_the_ref_data_copy_line_says_whether_0033_has_run(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`0033` 이 걸렸으면 남은 사본은 「리비전 1 과 달라 남긴 것」, 아직이면 「적용 전」이다.

    적용 전 DB 에서 「0033 이 남긴 사본」이라고 찍으면 지울 사본을 결함 아닌 것으로 읽게 된다."""
    code, applied = _run(capsys, "--only", "env", "--database", str(simulation_db))
    assert code == 0
    assert "리비전 1 과 달라 `0033` 이 남긴 사본" in applied

    before = tmp_path / "capa_simulation.duckdb"
    before.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(before)) as connection:
        connection.execute("DELETE FROM app_meta.schema_migration WHERE version = 33")

    code, pending = _run(capsys, "--only", "env", "--database", str(before))
    assert code == 0
    assert "`0033` 적용 전 — 앱을 띄우면 리비전 1 과 같은 사본은 지워진다" in pending
    assert "이 남긴 사본" not in pending


def test_unknown_block_names_are_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, output = _run(capsys, "--only", "env,nope")

    assert code == 2
    assert "nope" in output


def test_catalog_defaults_match_the_registration_screen() -> None:
    from capa_simulation.components import bigdataquery_registration
    from capa_simulation.io.bigdataquery_catalog import MAX_CATALOG_WINDOW_DAYS

    assert checks.CATALOG_DEFAULT_DAYS == bigdataquery_registration.DEFAULT_CATALOG_DAYS
    assert checks.CATALOG_BUSY_ROWS == bigdataquery_registration.CATALOG_BUSY_ROWS
    assert checks.CATALOG_MAX_DAYS == MAX_CATALOG_WINDOW_DAYS


def test_value_shapes_keep_the_form_and_drop_the_letters() -> None:
    assert checks._value_shape("2026-09-02 03:04:05") == "9999-99-99 99:99:99"
    assert checks._value_shape("Sim_한글 7") == "AAA_?? 9"
    assert checks._ranges([1, 4, 5, 6, 9, 10]) == "1, 4–6, 9–10"


# ------------------------------------------------------------------------------- BigDataQuery

# 가짜 원천 — 코드마다 원천 등록일과, 그 코드의 행이 적재된 날(등록일 기준 며칠 뒤)·행 수·내용 판.
# 같은 판이면 같은 행이다(날마다 통째로 다시 적재한 사본). 판이 바뀌면 값이 바뀐 재적재다.
VALID_A = f"{SENTINEL}OK-A"
VALID_B = f"{SENTINEL}OK-B"
VALID_C = f"{SENTINEL}OK-C"
INVALID = f"{SENTINEL} BAD CODE"
Loads = dict[str, dict[int, tuple[int, int]]]
REGISTERED = {
    VALID_A: date(2026, 9, 1),
    VALID_B: date(2026, 9, 20),
    VALID_C: date(2026, 8, 20),
    INVALID: date(2026, 9, 25),
}
LOADS: Loads = {
    # +5 일 적재분 20행은 기본 창(−7~+3) 밖이고 값도 바뀌었다(판 1).
    VALID_A: {0: (100, 0), 5: (20, 1)},
    VALID_B: {0: (50, 0)},
    # 사내 리뷰 202610081500 8-5 의 꼴 — 등록 며칠 전부터 같은 내용을 매일 다시 적재한다(날 수는
    # 합성).
    VALID_C: {offset: (40, 0) for offset in range(-3, 31)},
    INVALID: {0: (10, 0)},
}


def _window_of(sql: str) -> tuple[date, date]:
    start, end = re.findall(r"impala_insert_time\s*[<>]=?\s*'(\d{4}-\d{2}-\d{2})'", sql)
    return date.fromisoformat(start), date.fromisoformat(end)


def _loaded(
    code: str, sql: str, registered: dict[str, date], loads: Loads
) -> dict[date, tuple[int, int]]:
    start, end = _window_of(sql)
    days = {registered[code] + timedelta(days=offset): load for offset, load in loads[code].items()}
    return {day: load for day, load in days.items() if start <= day < end}


def _detail_rows(
    code: str, rows: int, version: int, *, first: int = 0, lines: int = 4
) -> list[dict[str, object]]:
    """상세 SQL 이 돌려줄 행 — 경로 `first` 부터 `rows` 개. 계획 줄 키는 `제품정보` 로 `lines` 개로
    갈리고 경로 키는 행마다 다르다. 이름은 표지값이다."""
    return [
        {
            "시뮬레이션 ID": code,
            "생산계획년월": 202610,
            "CS": "MP",
            "제품정보": f"{SENTINEL}P{index % lines}",
            "Stack": "8H",
            "CUSTOM": CUSTOM_BLANK,
            "Capa Code": f"{SENTINEL}CAPA",
            "Customer": f"{SENTINEL}CUST",
            "Pack Code": f"{SENTINEL}PK",
            "WF 구분": "Core",
            "Area_Name": "Main",
            "공정": f"{SENTINEL}S{index}",
            "STEP_SEQ": f"{SENTINEL}T{index}",
            "MCP_SEQ": "1A",
            "소요기준": "WF",
            "UPEH": float(index + version),
            "WF수(매)": float(index * 10 + version),
        }
        for index in range(first, first + rows)
    ]


def _fake_bigdataquery(
    *,
    fail_load_days: bool = False,
    fail_code_days: bool = False,
    need_user: bool = False,
    registered: dict[str, date] | None = None,
    loads: Loads | None = None,
    calls: Counter[str] | None = None,
    interrupt_day_detail: bool = False,
    flaky_day_details: int = 0,
    fail_wide_catalog: bool = False,
) -> types.ModuleType:
    module = types.ModuleType("bigdataquery")
    module.__spec__ = importlib.machinery.ModuleSpec("bigdataquery", None)
    codes = REGISTERED if registered is None else registered
    source = LOADS if loads is None else loads
    counted: Counter[str] = Counter() if calls is None else calls

    def getData(  # noqa: N802 — 사내 패키지의 이름 그대로
        *, param: str, convert_type: bool, verbose: bool, user_name: str = ""
    ) -> pd.DataFrame:
        if need_user and not user_name:
            raise Exception("parameter user_name is necessary.")
        if "SELECT DISTINCT" in param:
            counted["catalog"] += 1
            start, end = _window_of(param)
            if fail_wide_catalog and (end - start).days > 100:
                raise RuntimeError(f"Error executing SQL near {SENTINEL}")
            rows = [
                {
                    "simulation_name": f"{SENTINEL}NAME {index}",
                    "simulation_code": code,
                    "plan_name": f"{SENTINEL}PLAN",
                    "plan_code": f"{SENTINEL}PLANCODE",
                    "regist_data": f"{day:%Y-%m-%d} 09:00:00",
                }
                for index, (code, day) in enumerate(codes.items())
                if start <= day < end
            ]
            return pd.DataFrame(rows, columns=list(CATALOG_COLUMNS))
        if "GROUP BY catb_sim_info_id" in param:
            counted["group_by"] += 1
            if fail_code_days:
                raise RuntimeError(f"AnalysisException near {SENTINEL}")
            spans: list[dict[str, object]] = []
            for code in codes:
                loaded = _loaded(code, param, codes, source)
                if loaded:
                    spans.append(
                        {
                            "simulation_code": code,
                            "load_days": len(loaded),
                            "first_day": f"{min(loaded):%Y-%m-%d}",
                            "last_day": f"{max(loaded):%Y-%m-%d}",
                            "row_count": sum(rows for rows, _ in loaded.values()),
                        }
                    )
            return pd.DataFrame(spans)
        found = re.search(r"catb_sim_info_id = '([^']+)'", param)
        assert found is not None
        loaded = _loaded(found.group(1), param, codes, source)
        if "load_day" in param:
            counted["load_days"] += 1
            if fail_load_days:
                raise RuntimeError(f"AnalysisException near {SENTINEL}")
            return pd.DataFrame(
                {
                    "load_day": [f"{day:%Y-%m-%d}" for day in loaded],
                    "row_count": [rows for rows, _ in loaded.values()],
                }
            )
        start, end = _window_of(param)
        if (end - start).days == 1:
            counted["day_detail"] += 1
            if interrupt_day_detail:
                raise KeyboardInterrupt
            if counted["day_detail"] <= flaky_day_details:
                raise RuntimeError(f"Error executing SQL near {SENTINEL}")
        else:
            counted["detail"] += 1
        return pd.DataFrame(
            [
                row
                for rows, version in loaded.values()
                for row in _detail_rows(found.group(1), rows, version)
            ]
        )

    module.getData = getData  # type: ignore[attr-defined]
    return module


def test_bigdataquery_absent_is_skipped_with_a_clear_line(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "bigdataquery", None)

    code, output = _run(capsys, "--only", "bdq")

    assert code == 0
    assert "`bigdataquery` 패키지가 없다" in output
    assert "이 절은 건너뛴다" in output


def test_bigdataquery_block_measures_windows_without_naming_codes(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery())
    monkeypatch.setenv(BDQ_USER_NAME_ENV, f"{SENTINEL}USER")

    code, output = _run(capsys, "--only", "bdq", "--bdq-sample", "5")

    assert code == 0
    _assert_no_leak(output)
    assert "요청자 계정(`CAPA_BDQ_USER_NAME`) 있음" in output
    # 기본 목록(오늘−30일 ~ 오늘, 화면과 같다)은 9-20·9-25 두 코드, 366일 목록은 넷.
    assert re.search(
        r"\| 기본\(오늘−30일 ~ 오늘\) \| 31일 \| 성공 \| [\d.]+ \| 2 \| 2 \| 2 \| 아니오 \|",
        output,
    )
    assert re.search(
        r"\| 상한 366일 \| 366일 \| 성공 \| [\d.]+ \| 4 \| 4 \| 4 \| 아니오 \|", output
    )
    assert "- `reg_date` dtype `object` · 빈 값 0 / 4" in output
    assert "`9999-99-99 99:99:99` 4" in output
    assert "코드 4개 중 1개 (빈 값 0 · 가운데 공백 1" in output
    # 전 코드 적재일 — 1일(B)·2일(A)·34일(C), 규칙 위반 코드는 수로만.
    assert re.search(
        r"\| 조회\(목록 창 366일 전체를 GROUP BY 한 번, 사외에서 돌려 보지 못한 SQL\) \| "
        r"성공 · [\d.]+초 \|",
        output,
    )
    assert (
        "| 코드 | 규칙을 지키고 적재일을 읽은 코드 3 (결과 코드 4 · 규칙 위반 1 · "
        "적재일을 읽지 못함 0) |"
    ) in output
    assert "| 적재일 1일 · 2–5일 · 6일 이상 | 1 · 1 · 1 |" in output
    assert "| 적재일 폭 — 여러 날 코드 | 중앙 20 · p95 32.6 · 최대 34 |" in output
    assert (
        "| 여러 날 코드의 적재일 수 ÷ 폭(1 이면 하루도 빠짐없이 적재) | 중앙 0.6667 · 최소 0.3333 |"
    ) in output
    assert "| 여러 날 코드가 차지하는 행 | 전체의 96.73% |" in output
    assert "| 여러 날 코드 가운데 끝 적재일이 목록 창 끝날(오늘)인 코드 | 0 / 2 |" in output
    # 규칙을 지키는 세 코드가 표본이다. A 는 +5 일 적재분 20행을, C 는 34일 가운데 27일을 기본 창이
    # 놓친다(79.41% = 1 − 7/34).
    assert "| 기본 창(−7~+3일) 행 = 넓은 창(±30일) 행 | 1 / 3 |" in output
    assert "| 기본 창이 놓친 행 | 전체의 71.90% · 코드별 최대 79.41% |" in output
    assert "| 여러 날에 나눠 적재된 코드 | 2 / 3 |" in output
    assert "| 기본 창(−7~+3일) 밖 적재일이 있는 코드 | 2 / 3 |" in output
    assert "| 끝 적재일 − 끝 원천 등록일(일) | 최소 0 · 최대 30 |" in output
    # 사본 확인 — 표본의 여러 날 코드 둘(적재일이 많은 C 먼저). 판정 없이 날마다 사실만 찍는다.
    # C 는 고른 넷이 모두 기준 날과 같고, A 의 앞 날은 경로 80개를 더 갖고 겹치는 20개의 값이
    # 다르다.
    assert "**여러 날 적재 — 날마다 무엇이 같고 다른가**" in output
    assert (
        "- 코드 1 · 표본 — 적재일 34일 · 날별 행 최소 · 중앙 · 최대 40 · 40 · 40 · "
        "기준 날 = 끝 적재일"
    ) in output
    assert "| 첫 적재일 (1/34) | 40 | 40 | 4 | 40 | 0 · 0 | 0 · 0 | 0 | 0 | 0 |" in output
    assert "| 가운데 (17/34) | 40 |" in output and "| 끝 앞날 (33/34) | 40 |" in output
    assert "| 기준 날 (34/34) | 40 | 40 | 4 | 40 | - | - | - | - | 0 |" in output
    assert "- 코드 2 · 표본 — 적재일 2일 · 날별 행 최소 · 중앙 · 최대 20 · 60 · 100" in output
    assert "| 첫 적재일 (1/2) | 100 | 100 | 4 | 100 | 0 · 80 | 0 · 0 | 20 | 0 | 0 |" in output
    assert "여러 날 코드 더함" not in output
    assert "| 판정 |" not in output and "통째 사본" not in output
    # 전송용 요약 — 목록 · 전 코드 적재일(줄 안 식) · 표본 · 사본 코드마다 네 칸(과 기준 날에만)의
    # 합.
    summary = _uncoded(_summary(output))
    assert re.match(r"- 8-5L 31일 2행 [\d.]+초 · 366일 4행 [\d.]+초 · 위반 1/4$", summary[0])
    assert summary[1:] == [
        "- 8-5D 3 = 1 + 1 + 1",
        "- 8-5S 1/3 · 71.90%",
        "- 8-5C1 표본 34일 · 3 · 0 · 0 · 0 · 0 · 0",
        "- 8-5C2 표본 2일 · 1 · 80 · 0 · 20 · 0 · 0",
    ]
    assert checks.check_transcript(_summary(output)) == []
    assert not [line for line in output.splitlines() if _self_check_pattern().search(line)]
    # 런북 8-6 「늘 옮기는 줄」 에는 BigDataQuery 키가 없다 — 런북은 이 블록을 부르지 않는다(8-5).
    assert not [key for key in _carried_keys() if key.startswith("8-5")]


def test_multi_day_codes_outside_the_sample_fill_the_copy_check(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """표본 하나(A)만 골라도 전 코드 조회가 찾은 여러 날 코드(C)로 둘을 채운다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery())

    code, output = _run(capsys, "--only", "bdq", "--bdq-sample", "1")

    assert code == 0
    _assert_no_leak(output)
    assert "| 표본 | 1 코드 (" in output
    assert "- 코드 1 · 표본 — 적재일 2일" in output
    # 더한 코드의 창은 등록일 ±30 이 아니라 전 코드 조회의 첫·끝 적재일이다 — 34일을 다 센다.
    assert "- 코드 2 · 여러 날 코드 더함 — 적재일 34일" in output


def test_bigdataquery_failures_are_named_by_kind_only(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """새 적재일 SQL 이 사내 엔진에서 돌지 않아도 나머지는 계속하고, 엔진 문구는 내보내지 않는다."""
    monkeypatch.setitem(
        sys.modules,
        "bigdataquery",
        _fake_bigdataquery(fail_load_days=True, fail_code_days=True),
    )

    code, output = _run(capsys, "--only", "bdq", "--bdq-no-max-window")

    assert code == 0
    _assert_no_leak(output)
    assert "상한 366일" not in output
    assert (
        "| 조회(목록 창 31일 전체를 GROUP BY 한 번, 사외에서 돌려 보지 못한 SQL) | "
        "조회 실패(RuntimeError · SQL:analysis) |"
    ) in output
    # 갈래 뒤 `:낱말` 은 갈래를 정한 어댑터 목록의 낱말이다 — 문구(표지값)는 나가지 않는다.
    assert "0 / 1 성공 · 조회 실패(RuntimeError · SQL:analysis)" in output
    assert "| 상세 조회(앱과 같은 SQL) | 1 / 1 성공 |" in output
    assert "- 적재일 조회가 실패해 건너뛴다." in output


def test_a_failed_wide_list_says_every_line_below_is_the_narrow_window(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """366일 목록만 실패하면 31일 목록으로 이어 간다 — 그 뒤 수는 좁은 창의 것이라 직전 리뷰의 넓은
    창 값과 견줄 수 없다. 8-5C 처럼 따로 옮기는 줄에도 그 창이 붙고, 다시 셈은 그대로 선다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery(fail_wide_catalog=True))

    code, output = _run(capsys, "--only", "bdq")

    assert code == 0
    _assert_no_leak(output)
    assert "| 상한 366일 | 366일 | 조회 실패(RuntimeError · 그 밖:sql) |" in output
    assert "- 아래는 `기본(오늘−30일 ~ 오늘)` 목록 기준" in output
    assert "- `상한 366일` 목록이 실패해 전 코드 적재일 · 표본 · 사본도 31일 창에서 잰다" in output
    summary = _uncoded(_summary(output))
    assert summary[0].startswith("- 8-5L 31일 ")
    assert "366일 조회 실패(RuntimeError · 그 밖:sql)" in summary[0]
    assert summary[0].endswith(" · 기준 31일")
    assert all(line.endswith(" · 기준 31일") for line in summary), summary
    assert {line.split(" ", 2)[1][:4] for line in summary} >= {"8-5L", "8-5D", "8-5S"}
    assert checks.check_transcript(_summary(output)) == []


def test_the_wide_window_can_be_narrowed_for_a_rerun(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """넓은 창이 서버에서 또 실패하면 창을 줄여 한 판 더 돈다 — 사내는 코드를 고칠 수 없다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery())

    code, output = _run(capsys, "--only", "bdq", "--bdq-wide-days", "100")

    assert code == 0
    assert "| 넓은 창 100일 | 100일 | 성공 |" in output and "상한 366일" not in output
    assert "- 아래는 `넓은 창 100일` 목록 기준" in output
    summary = _uncoded(_summary(output))
    assert re.match(r"- 8-5L 31일 2행 [\d.]+초 · 100일 4행 [\d.]+초 · 위반 1/4$", summary[0])
    assert checks.check_transcript(_summary(output)) == []


@pytest.mark.parametrize("days", ["31", "367"])
def test_a_wide_window_out_of_range_is_refused(days: str) -> None:
    with pytest.raises(SystemExit):
        checks.parse_args(["--only", "bdq", "--bdq-wide-days", days])


def test_a_full_run_and_a_narrow_run_by_choice_carry_no_window_cell(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """요약의 「기준」 칸은 넓은 창이 실패했을 때만이다 — 고른 좁은 창은 8-5L 이 이미 말한다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery())

    for argv in (("--only", "bdq"), ("--only", "bdq", "--bdq-no-max-window")):
        code, output = _run(capsys, *argv)
        assert code == 0
        assert "기준 31일" not in output and "목록이 실패해" not in output


def test_without_the_all_code_query_a_last_load_on_the_window_edge_is_flagged(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """전 코드 조회가 없으면 넓은 창(등록일 ±30)으로만 센다 — 끝 적재일이 창 끝날이면 그렇다고
    적는다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery(fail_code_days=True))

    code, output = _run(capsys, "--only", "bdq", "--bdq-sample", "5")

    assert code == 0
    _assert_no_leak(output)
    assert "기준 날 = 끝 적재일 · 기준 날이 창 끝날에 닿음(창 밖에도 적재가 있을 수 있다)" in output


def _many_daily_codes(count: int) -> tuple[dict[str, date], Loads]:
    registered = {
        f"{SENTINEL}D{index:02d}": date(2026, 8, 1) + timedelta(days=index)
        for index in range(count)
    }
    loads: Loads = {code: {offset: (12, 0) for offset in range(-3, 31)} for code in registered}
    return registered, loads


@pytest.mark.parametrize(
    ("flags", "day_details", "group_by", "codes"),
    [
        ((), 8, 1, 2),
        (("--bdq-sample", "2"), 8, 1, 2),
        (("--bdq-copy-codes", "1", "--bdq-copy-days", "2"), 2, 1, 1),
        (("--bdq-copy-codes", "0"), 0, 1, 0),
        (("--bdq-copy-days", "0", "--bdq-no-code-days"), 0, 0, 0),
    ],
)
def test_the_copy_check_has_a_small_fixed_query_budget(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    flags: tuple[str, ...],
    day_details: int,
    group_by: int,
    codes: int,
) -> None:
    """열 코드가 매일 다시 적재돼도 하루치 상세 조회는 기본 8번(코드 둘 × 날 넷)이다."""
    registered, loads = _many_daily_codes(10)
    calls: Counter[str] = Counter()
    monkeypatch.setitem(
        sys.modules,
        "bigdataquery",
        _fake_bigdataquery(registered=registered, loads=loads, calls=calls),
    )

    code, output = _run(capsys, "--only", "bdq", *flags)

    assert code == 0
    _assert_no_leak(output)
    assert (calls["day_detail"], calls["group_by"]) == (day_details, group_by)
    assert len(re.findall(r"^- 코드 \d+ · ", output, flags=re.MULTILINE)) == codes


def test_a_stopped_run_keeps_the_parts_already_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """사본 확인 도중 멈춰도(시간 제한·Ctrl+C) 앞 조각은 화면과 `--output` 파일에 남는다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery(interrupt_day_detail=True))
    target = tmp_path / "bdq.md"

    with pytest.raises(KeyboardInterrupt):
        checks.main(["--only", "bdq", "--today", TODAY.isoformat(), "--output", str(target)])

    written = target.read_text(encoding="utf-8")
    assert "| 상한 366일 |" in written
    assert "| 적재일 1일 · 2–5일 · 6일 이상 |" in written
    assert "| 표본 적재일 | 값 |" in written
    assert "**여러 날 적재 — 날마다 무엇이 같고 다른가**" in written
    # 멈춤 줄 뒤에 잰 데까지의 요약이 「(중단 — 여기까지)」 와 함께 붙는다.
    stop = written.index("블록이 멈췄다 — 중단(KeyboardInterrupt)")
    assert stop < written.index(checks.SUMMARY_HEADING)
    summary = _summary(written)
    assert summary[0] == "(중단 — 여기까지)"
    assert _uncoded(summary[1:])[-1] == "- 8-5 멈춤 중단"
    assert SENTINEL not in written
    assert written.strip() in capsys.readouterr().out


def test_the_script_runs_as_a_program_and_empties_a_stale_output_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """사내는 `python scripts/inspect_real_data_checks.py` 로 부른다 — 파일 끝의 `__main__` 이
    있어야
    돈다. `--output` 은 시작할 때 비운다(지난 배포의 파일이 새것처럼 붙여지지 않게)."""
    script = PROJECT_ROOT / "scripts" / "inspect_real_data_checks.py"
    monkeypatch.setattr(sys, "argv", [str(script), "--help"])
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(script), run_name="__main__")
    assert stopped.value.code == 0
    assert "--bdq-copy-codes" in capsys.readouterr().out

    target = tmp_path / "bdq.md"
    target.write_text("STALE 지난 배포의 출력", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery())
    monkeypatch.setattr(
        sys,
        "argv",
        [str(script), "--only", "bdq", "--bdq-sample", "0", "--today", TODAY.isoformat()]
        + ["--output", str(target)],
    )
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(script), run_name="__main__")
    assert stopped.value.code == 0
    written = target.read_text(encoding="utf-8")
    assert "STALE" not in written
    assert written.startswith("<!-- inspect_real_data_checks.py")
    assert "| 상한 366일 | 366일 | 성공 |" in written
    assert "사본 확인(전 코드 조회로 더하는 코드 포함)은 `--bdq-sample 0`" in written
    assert "**여러 날 적재" not in written


def test_an_early_stop_still_empties_the_output_file(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def locked(*_args: object, **_kwargs: object) -> duckdb.DuckDBPyConnection:
        raise duckdb.IOException("Could not set lock")

    monkeypatch.setattr(duckdb, "connect", locked)
    target = tmp_path / "real_data_check.md"
    target.write_text("STALE 지난 배포의 출력", encoding="utf-8")

    code, _ = _run(
        capsys, "--only", "env", "--database", str(simulation_db), "--output", str(target)
    )

    assert code == 1
    written = target.read_text(encoding="utf-8")
    assert "STALE" not in written
    assert "앱이 떠 있으면 먼저 끄세요" in written


class _StopAtSecondCatalog:
    """두 번째 목록 조회에서 멈춘다(시간 제한·Ctrl+C 를 흉내 낸다)."""

    def __init__(self, error: BaseException) -> None:
        self.error = error
        self.calls = 0

    def catalog(self, window: QueryWindow) -> pd.DataFrame:
        self.calls += 1
        if self.calls == 2:
            raise self.error
        return pd.DataFrame(columns=list(CATALOG_COLUMNS))

    def detail_rows(self, code: str, window: QueryWindow) -> int:
        raise AssertionError("부르지 않는다")

    def detail_frame(self, code: str, window: QueryWindow) -> pd.DataFrame:
        raise AssertionError("부르지 않는다")

    def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
        raise AssertionError("부르지 않는다")

    def code_load_days(self, window: QueryWindow) -> pd.DataFrame:
        raise AssertionError("부르지 않는다")


def test_a_stop_inside_the_catalog_keeps_the_heading_and_closes_the_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """머리말·준비 줄과 끝난 목록 행은 조회 전·직후에 찍힌다. 멈춤 줄은 열린 표에 붙지 않는다."""
    target = tmp_path / "bdq.md"
    argv = ["--only", "bdq", "--today", TODAY.isoformat(), "--output", str(target)]

    with pytest.raises(KeyboardInterrupt):
        checks.main(argv, probe=_StopAtSecondCatalog(KeyboardInterrupt()))

    written = target.read_text(encoding="utf-8")
    assert "### 8-5." in written
    assert "- 준비 — 패키지 있음" in written
    assert "| 기본(오늘−30일 ~ 오늘) | 31일 | 성공 |" in written
    assert "아니오 |\n\n- `8-5` 블록이 멈췄다 — 중단(KeyboardInterrupt)" in written

    def broken(*_args: object, **_kwargs: object) -> list[str]:
        raise ValueError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, "describe_registered_at", broken)
    assert checks.main(argv, probe=_StopAtSecondCatalog(RuntimeError())) == 0
    written = target.read_text(encoding="utf-8")
    assert "| 상한 366일 | 366일 | 조회 실패(RuntimeError · 그 밖) | 0.0 |" in written
    assert (
        "조회 실패(RuntimeError · 그 밖) | 0.0 | - | - | - | - |\n\n- `8-5` 블록이 멈췄다 — "
        "실패(ValueError)"
    ) in written
    assert SENTINEL not in written


class _DayProbe:
    """`check_copies` 만 부르는 가짜 — 날마다 정해 둔 프레임을 돌려준다."""

    def __init__(self, frames: dict[date, pd.DataFrame]) -> None:
        self.frames = frames
        self.asked: list[date] = []

    def catalog(self, window: QueryWindow) -> pd.DataFrame:
        raise AssertionError("부르지 않는다")

    def detail_rows(self, code: str, window: QueryWindow) -> int:
        raise AssertionError("부르지 않는다")

    def code_load_days(self, window: QueryWindow) -> pd.DataFrame:
        raise AssertionError("부르지 않는다")

    def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
        days = [day for day in sorted(self.frames) if window.start_date <= day <= window.end_date]
        return pd.DataFrame(
            {
                "load_day": [f"{day:%Y-%m-%d}" for day in days],
                "row_count": [max(len(self.frames[day]), 1) for day in days],
            }
        )

    def detail_frame(self, code: str, window: QueryWindow) -> pd.DataFrame:
        assert window.start_date == window.end_date  # 하루씩 받는다
        self.asked.append(window.start_date)
        return self.frames[window.start_date].copy()


def _day(
    lines: Sequence[int] = (0, 1, 2, 3),
    routes: Sequence[int] = (0, 1, 2),
    *,
    bump: float = 0.0,
    bumped: Sequence[int] | None = None,
    legacy: float = 0.0,
    pack: str = "PK",
    copies: int = 1,
    **extra: object,
) -> pd.DataFrame:
    """계획 줄 `lines` × 경로 `routes` 하루치. `bump` 는 업무 칸(`UPEH`)을, `legacy` 는 계산에 들지
    않는 기존 결과 칸(`WF수(매)`)을 바꾼다. `bumped` 를 주면 그 계획 줄만 바꾼다. 이름은
    표지값이다."""
    rows = [
        {
            "시뮬레이션 ID": f"{SENTINEL}SIM",
            "기준정보년월": 202609,
            "계획기초정보여부": "N",
            "생산계획년월": 202610,
            "CS": "MP",
            "제품정보": f"{SENTINEL}P{line}",
            "Stack": "8H",
            "CUSTOM": CUSTOM_BLANK,
            "Capa Code": f"{SENTINEL}CAPA",
            "Customer": f"{SENTINEL}CUST",
            "Pack Code": f"{SENTINEL}{pack}",
            "WF 구분": "Core",
            "Area_Name": "Main",
            "공정": f"{SENTINEL}S{route}",
            "STEP_SEQ": f"T{route}",
            "MCP_SEQ": "1A",
            "소요기준": "WF",
            "생산수량": 100.0 + line,
            "UPEH": 10.0 + route + (bump if bumped is None or line in bumped else 0.0),
            "WF수(매)": float(line * 100 + route) + legacy,
            **extra,
        }
        for line in lines
        for route in routes
    ]
    return pd.DataFrame(rows * copies)


DAYS = [date(2026, 9, 1) + timedelta(days=offset) for offset in range(34)]


def _facts(
    frames: Sequence[pd.DataFrame], *, today: date | None = None, max_days: int = 4
) -> list[checks.DayFacts]:
    probe = _DayProbe(dict(zip(DAYS, frames, strict=False)))
    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[len(frames) - 1])
    result = checks.check_copies(
        probe, VALID_A, window, extra=False, today=today, max_days=max_days
    )
    assert result.failure is None
    return result.days


def _compared(facts: checks.DayFacts) -> tuple[object, ...]:
    """(그날에만 계획 줄·잘게, 기준 날에만 계획 줄·잘게, 행이 다른 키, 그 밖 칸만 다른 행)."""
    return (
        facts.only_day_plan,
        facts.only_day_finest,
        facts.only_reference_plan,
        facts.only_reference_finest,
        facts.changed,
        facts.other_only,
    )


@pytest.mark.parametrize(
    ("frames", "first", "reference_conflicts"),
    [
        # 날마다 같은 내용을 통째로 다시 적재했다 — 모든 칸이 0 이다.
        ([_day(), _day(), _day(), _day()], (0, 0, 0, 0, 0, 0), 0),
        # 기준 날이 경로 S1·S2 를 잃었고 S0 의 값도 바뀌었다(재검증 VL-1) — 키 손실이 가려지지
        # 않는다.
        ([_day(), _day(routes=(0,), bump=5)], (0, 8, 0, 0, 4, 0), 0),
        # 기준 날이 계획 줄 2·3 을 잃었고 남은 줄의 값도 바뀌었다(VL-3).
        ([_day(), _day(lines=(0, 1), bump=5)], (2, 6, 0, 0, 6, 0), 0),
        # 겹치는 계획 줄의 값이 바뀐 나눠 적재(7a) — 나눠진 줄과 바뀐 값이 둘 다 보인다.
        (
            [_day(lines=(0, 1, 2)), _day(lines=(1, 2, 3), bump=7, bumped=(1, 2))],
            (1, 3, 1, 3, 6, 0),
            0,
        ),
        # 날마다 다른 경로를 실었다 — 그날에만·기준 날에만 있는 키가 같이 나온다.
        ([_day(routes=(0,)), _day(routes=(1,)), _day(routes=(2,))], (0, 4, 0, 4, 0, 0), 0),
        # 앞 날은 기준 날의 일부다(누적).
        ([_day(lines=(0, 1)), _day()], (0, 0, 2, 6, 0, 0), 0),
        # 뒤 적재에서 계획 줄이 빠졌다.
        ([_day(), _day(lines=(0, 1))], (2, 6, 0, 0, 0, 0), 0),
        # 기준 날에 같은 키를 다른 값으로 두 번 적재했다(15b) — 하루 안 충돌로 보인다.
        ([_day(), pd.concat([_day(), _day(bump=9)], ignore_index=True)], (0, 0, 0, 0, 12, 0), 12),
        # 계산에 들지 않는 칸만 흔들렸다(기준정보년월·기존 결과 WF수) — 값 바뀜이 아니다.
        ([_day(), _day(기준정보년월=202610)], (0, 0, 0, 0, 0, 12), 0),
        ([_day(), _day(legacy=5)], (0, 0, 0, 0, 0, 12), 0),
    ],
)
def test_copy_facts_count_each_direction_without_a_verdict(
    frames: list[pd.DataFrame], first: tuple[int, ...], reference_conflicts: int
) -> None:
    facts = _facts(frames)

    assert _compared(facts[0]) == first
    assert facts[-1].label.startswith("기준 날")
    assert not facts[-1].compared
    assert facts[-1].conflicts == reference_conflicts


def test_the_in_day_conflict_cell_of_the_copy_line_sums_every_received_day() -> None:
    """요약 줄 끝 「하루 안 충돌」 은 받은 날 전부(기준 날 포함)의 합이다 — 날마다 같은 꼴로
    충돌하면 하루 값의 날 수 배가 찍힌다(사내 리뷰 2227 · 1430 요약의 꼴 — 아래는 하루 12 가
    네 날이라 48). 앞 네 칸은 견준 날만 더한다."""
    twice = pd.concat([_day(), _day(bump=9)], ignore_index=True)
    probe = _DayProbe(dict.fromkeys(DAYS[:4], twice))
    result = checks.check_copies(
        probe, VALID_A, QueryWindow(start_date=DAYS[0], end_date=DAYS[3]), extra=False
    )

    assert [facts.conflicts for facts in result.days] == [12, 12, 12, 12]
    assert sum(1 for facts in result.days if facts.compared) == 3
    assert checks.copy_note(1, result) == "- 8-5C1 표본 4일 · 3 · 0 · 0 · 0 · 0 · 48"


def test_the_reference_row_carries_its_own_counts() -> None:
    reference = _facts([_day(), _day(lines=(0, 1))])[-1]

    assert (reference.rows, reference.distinct, reference.plan_keys, reference.finest_keys) == (
        6,
        6,
        2,
        6,
    )
    assert checks.day_fact_row(reference) == [
        "기준 날 (2/2)",
        "6",
        "6",
        "2",
        "6",
        "-",
        "-",
        "-",
        "-",
        "0",
    ]


def test_long_numeric_looking_codes_stay_apart() -> None:
    """글자 칸은 숫자로 읽지 않는다 — 끝자리만 다른 긴 코드가 한 계획 줄로 합쳐지지 않는다."""
    facts = _facts(
        [
            _day().assign(**{"Capa Code": "12345678901234567"}),
            _day().assign(**{"Capa Code": "12345678901234568"}),
        ]
    )

    assert _compared(facts[0])[:4] == (4, 12, 4, 12)


def test_numeric_business_columns_compare_as_numbers() -> None:
    """숫자 칸은 숫자 글자·Decimal·정수·빈 글자·소문자 칸 이름이 날마다 갈려 와도 같은 값이다."""
    base = _day()
    drifted = base.assign(
        생산수량=[str(int(value)) for value in base["생산수량"]],
        UPEH=pd.Series([Decimal(str(value)) for value in base["UPEH"]], dtype=object),
        ST="",
    ).rename(columns={"CS": "cs", "Stack": "stack", "Customer": "customer"})
    steady = base.assign(ST=None)

    facts = _facts([drifted, steady.astype({"UPEH": "float64"}), steady])

    assert [_compared(day) for day in facts[:-1]] == [(0, 0, 0, 0, 0, 0)] * 2


def test_a_missing_key_column_is_reported_not_replaced() -> None:
    """키 칸이 하나라도 없으면 그 키로 세지 않는다 — 있는 칸만으로 대신 세지 않는다."""
    facts = _facts([_day().drop(columns=["MCP_SEQ"]), _day()])

    assert facts[0].finest_keys is None
    assert _compared(facts[0]) == (0, None, 0, None, None, 0)
    row = checks.day_fact_row(facts[0])
    assert row[4] == "칸 없음" and row[5] == "0 · 칸 없음" and row[7] == "칸 없음"


def test_a_day_without_rows_is_shown_as_it_is() -> None:
    facts = _facts([_day().iloc[:0], pd.DataFrame(), _day()])

    assert (facts[0].rows, facts[0].plan_keys, _compared(facts[0])) == (0, 0, (0, 0, 4, 12, 0, 0))
    assert (facts[1].rows, facts[1].plan_keys) == (0, None)


@pytest.mark.parametrize(
    ("count", "today", "max_days", "picked", "reference", "labels"),
    [
        # 기본 넷 — 첫 적재일·가운데·끝 앞날·기준 날.
        (
            34,
            None,
            4,
            [0, 16, 32, 33],
            33,
            ["첫 적재일 (1/34)", "가운데 (17/34)", "끝 앞날 (33/34)", "기준 날 (34/34)"],
        ),
        # 둘이면 끝 앞날과 기준 날 — 가운데를 고르지 않는다.
        (34, None, 2, [32, 33], 33, ["끝 앞날 (33/34)", "기준 날 (34/34)"]),
        # 끝 날이 오늘이면 오늘을 먼저 빼고 기준 날은 오늘 전 마지막 적재일이다.
        (34, 33, 2, [31, 32], 32, ["끝 앞날 (32/34)", "기준 날 (33/34)"]),
        # 셋 이상이면 오늘도 견주되 적재 중일 수 있다고 적는다.
        (
            34,
            33,
            3,
            [31, 32, 33],
            32,
            ["끝 앞날 (32/34)", "기준 날 (33/34)", "오늘 — 적재 중일 수 있음 (34/34)"],
        ),
        (
            34,
            33,
            4,
            [0, 31, 32, 33],
            32,
            [
                "첫 적재일 (1/34)",
                "끝 앞날 (32/34)",
                "기준 날 (33/34)",
                "오늘 — 적재 중일 수 있음 (34/34)",
            ],
        ),
        # 적재일 둘에 끝 날이 오늘 — 기준 날은 그 앞 하루다.
        (2, 1, 4, [0, 1], 0, ["기준 날 (1/2)", "오늘 — 적재 중일 수 있음 (2/2)"]),
    ],
)
def test_day_picks_keep_the_reference_and_name_real_positions(
    count: int,
    today: int | None,
    max_days: int,
    picked: list[int],
    reference: int,
    labels: list[str],
) -> None:
    probe = _DayProbe({day: _day() for day in DAYS[:count]})
    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[count - 1])

    result = checks.check_copies(
        probe,
        VALID_A,
        window,
        extra=False,
        today=None if today is None else DAYS[today],
        max_days=max_days,
    )

    assert sorted(probe.asked) == [DAYS[index] for index in picked]
    assert [facts.label for facts in result.days] == labels
    assert sum(1 for facts in result.days if not facts.compared) == 1
    assert (
        checks.pick_copy_days(
            DAYS[:count], today=None if today is None else DAYS[today], max_days=max_days
        ).reference
        == DAYS[reference]
    )


def test_copy_lines_render_one_head_and_a_day_table_per_code() -> None:
    check = checks.CopyCheck(
        extra=True, load_days=3, day_rows=(29_460, 29_461, 29_470), note="기준 날 = 끝 적재일"
    )
    check.days = _facts([_day(), _day()])

    lines = checks.copy_lines(2, check)

    assert lines[0] == (
        "- 코드 2 · 여러 날 코드 더함 — 적재일 3일 · 날별 행 최소 · 중앙 · 최대 "
        "29,460 · 29,461 · 29,470 · 기준 날 = 끝 적재일"
    )
    assert lines[2].startswith("| 자리(적재일 차례) | 행 |")
    assert lines[4] == "| 첫 적재일 (1/2) | 12 | 12 | 4 | 12 | 0 · 0 | 0 · 0 | 0 | 0 | 0 |"
    assert checks.copy_lines(1, checks.CopyCheck(extra=False, failure="조회 실패(X)"))[0] == (
        "- 코드 1 · 표본 — 조회 실패(X)"
    )


class _ShakyDayProbe(_DayProbe):
    """`_DayProbe` 에 실패를 심는다 — `fails[날]` 번만큼 그날 하루치 상세가 먼저 실패한다(`None` 은
    적재일 조회). 어댑터가 패키지 예외를 싸 올리는 꼴(`BigDataQueryCallError`)로 던지고 그 문구에는
    표지값을 싣는다."""

    def __init__(
        self,
        frames: dict[date, pd.DataFrame],
        fails: dict[date | None, int],
        error: BaseException | None = None,
    ) -> None:
        super().__init__(frames)
        self.fails = dict(fails)
        self.error = error or Exception(f"Error executing SQL near {SENTINEL}")
        self.calls: Counter[date | None] = Counter()

    def _maybe_fail(self, day: date | None) -> None:
        self.calls[day] += 1
        if self.calls[day] <= self.fails.get(day, 0):
            raise BigDataQueryCallError(self.error)

    def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
        self._maybe_fail(None)
        return super().load_days(code, window)

    def detail_frame(self, code: str, window: QueryWindow) -> pd.DataFrame:
        self._maybe_fail(window.start_date)
        return super().detail_frame(code, window)


@pytest.fixture
def _no_retry_pause(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """다시 묻기 전 쉼을 재지 않고 적어 둔다."""
    paused: list[float] = []
    monkeypatch.setattr(time, "sleep", paused.append)
    return paused


def _shaky_copy(
    fails: dict[date | None, int], error: BaseException | None = None
) -> tuple[checks.CopyCheck, _ShakyDayProbe]:
    probe = _ShakyDayProbe({day: _day() for day in DAYS[:4]}, fails, error)
    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[3])
    return checks.check_copies(probe, VALID_A, window, extra=False), probe


def test_a_day_detail_that_fails_once_is_asked_again(_no_retry_pause: list[float]) -> None:
    """사내 리뷰 `202610271800` 사외 요청 3 — 하루치 상세가 판마다 다른 코드에서 간헐로 「SQL」
    실패했다. 한 번 쉬고 다시 묻고, 다시 물어 받은 수만 요약 끝 「다시 n」 으로 남긴다."""
    result, probe = _shaky_copy({DAYS[1]: 1, None: 1})

    assert result.failure is None and not result.failed_days
    assert result.retried == 2
    assert _no_retry_pause == [checks.RETRY_PAUSE_SECONDS] * 2
    assert probe.calls[DAYS[1]] == 2
    assert checks.copy_note(1, result) == "- 8-5C1 표본 4일 · 3 · 0 · 0 · 0 · 0 · 0 · 다시 2"
    lines = checks.copy_lines(1, result)
    assert "- 코드 1 첫 번이 실패해 2초 뒤 다시 물어 받은 조회 2" in lines


def test_a_day_that_fails_twice_is_left_out_and_named_by_kind(
    _no_retry_pause: list[float],
) -> None:
    """기준 날이 아닌 날이 두 번 다 실패하면 그날만 빼고 견준다 — 자리와 실패 꼴(종류 · 갈래 ·
    갈래를 정한 낱말)만 적고 문구는 내보내지 않는다."""
    result, _ = _shaky_copy({DAYS[0]: 2})

    assert result.failure is None
    assert result.failed_days == [
        ("첫 적재일 (1/4)", "상세 조회 실패(Exception · 그 밖:sql) 두 번")
    ]
    assert [facts.label for facts in result.days] == [
        "가운데 (2/4)",
        "끝 앞날 (3/4)",
        "기준 날 (4/4)",
    ]
    note = checks.copy_note(1, result)
    assert note == (
        "- 8-5C1 표본 4일 · 2 · 0 · 0 · 0 · 0 · 0 · "
        "못 받음 1 상세 조회 실패(Exception · 그 밖:sql) 두 번"
    )
    lines = "\n".join(checks.copy_lines(1, result))
    assert (
        "- 코드 1 견주지 못한 날 — 첫 적재일 (1/4): 상세 조회 실패(Exception · 그 밖:sql) 두 번"
        in lines
    )
    assert SENTINEL not in lines and SENTINEL not in note
    # 요약 줄은 확인 코드를 달아도 그대로 다시 셈이 선다.
    assert checks.check_transcript(checks.summary_lines([note])) == []


def test_a_reference_day_that_fails_twice_stops_the_code_before_other_days(
    _no_retry_pause: list[float],
) -> None:
    """기준 날을 먼저 받는다 — 두 번 다 실패하면 견줄 수 없어 다른 날은 묻지 않는다."""
    result, probe = _shaky_copy({DAYS[3]: 2})

    assert result.failure == "기준 날 상세 조회 실패(Exception · 그 밖:sql) 두 번"
    assert probe.asked == []
    assert probe.calls[DAYS[3]] == 2 and sum(probe.calls.values()) == 3  # 적재일 1 + 기준 날 2
    assert checks.copy_note(1, result) == (
        "- 8-5C1 표본 기준 날 상세 조회 실패(Exception · 그 밖:sql) 두 번"
    )


def test_a_load_day_query_that_fails_in_two_ways_names_both(
    _no_retry_pause: list[float],
) -> None:
    """두 번의 실패 꼴이 다르면 둘 다 적는다 — 「첫 꼴 뒤 둘째 꼴」."""

    class Twice(_DayProbe):
        def __init__(self) -> None:
            super().__init__({})
            self.errors = [Exception("Error executing SQL"), Exception("Connection reset")]

        def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
            raise BigDataQueryCallError(self.errors.pop(0))

    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[3])
    result = checks.check_copies(Twice(), VALID_A, window, extra=False)

    assert result.failure == (
        "적재일 조회 실패(Exception · 그 밖:sql) 뒤 조회 실패(Exception · 연결:connect)"
    )


@pytest.mark.parametrize(
    "error",
    [TimeoutError(), Exception("Read timed out")],
    ids=["type", "word"],
)
def test_a_timeout_is_not_asked_again(_no_retry_pause: list[float], error: BaseException) -> None:
    """시간 초과는 다시 묻지 않는다 — 한 번 더 기다리면 8-5 가 호출 제한을 넘겨 요약까지 잃을 수
    있다."""
    result, probe = _shaky_copy({DAYS[3]: 1}, error)

    assert result.failure is not None and result.failure.startswith("기준 날 상세 조회 실패(")
    assert "· 시간 초과" in result.failure and "두 번" not in result.failure
    assert probe.calls[DAYS[3]] == 1
    assert _no_retry_pause == []


@pytest.mark.parametrize(
    "error",
    [Exception("HTTP 500 invalid token"), ConnectionError("500 invalid token")],
    ids=["word", "inside-a-connection-error"],
)
def test_a_token_failure_is_not_asked_again(
    _no_retry_pause: list[float], error: BaseException
) -> None:
    """토큰 실패는 다시 물어도 같다 — 토큰을 새로 넣어야 풀린다(리뷰 202611111500 사외요청 3).
    `ConnectionError` 사슬이어도 「연결」 로 다시 묻지 않는다."""
    result, probe = _shaky_copy({DAYS[3]: 1}, error)

    assert result.failure is not None
    assert "· 토큰:invalid token" in result.failure and "두 번" not in result.failure
    assert probe.calls[DAYS[3]] == 1
    assert _no_retry_pause == []


def test_a_failure_after_a_long_wait_is_not_asked_again(_no_retry_pause: list[float]) -> None:
    """까닭을 말하지 않는 실패도 오래 기다린 뒤라면 시간 초과처럼 다시 묻지 않는다 — 그만큼을 한
    번 더 기다리면 8-5 가 호출 제한을 넘긴다."""

    class Slow(_DayProbe):
        calls = 0

        def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
            Slow.calls += 1
            raise BigDataQueryCallError(Exception(f"Error SQL {SENTINEL}"), seconds=600.0)

    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[3])
    result = checks.check_copies(Slow({}), VALID_A, window, extra=False)

    assert Slow.calls == 1 and _no_retry_pause == []
    assert result.failure == "적재일 조회 실패(Exception · 시간 초과:오래 걸림 sql)"
    assert SENTINEL not in result.failure


def test_our_adapter_guidance_is_not_asked_again(_no_retry_pause: list[float]) -> None:
    """요청자 계정 · 패키지 없음 같은 어댑터 안내(`RuntimeError`)는 다시 물어도 같다."""

    class Guidance(_DayProbe):
        calls = 0

        def load_days(self, code: str, window: QueryWindow) -> pd.DataFrame:
            Guidance.calls += 1
            raise RuntimeError(f"... {BDQ_USER_NAME_ENV} 환경변수에 ...")

    window = QueryWindow(start_date=DAYS[0], end_date=DAYS[3])
    result = checks.check_copies(Guidance({}), VALID_A, window, extra=False)

    assert Guidance.calls == 1 and _no_retry_pause == []
    assert result.failure is not None and "요청자 계정 필요" in result.failure


def test_a_flaky_day_detail_is_retried_through_the_company_adapter(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    _no_retry_pause: list[float],
) -> None:
    """앱과 같은 어댑터 길(`call_get_data`)로 — 첫 하루치 상세가 한 번 실패해도 사본 확인이 끝까지
    가고, 요약의 8-5C 줄은 「다시 1」 을 달고 다시 셈이 선다."""
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery(flaky_day_details=1))

    code, output = _run(capsys, "--only", "bdq")

    assert code == 0
    _assert_no_leak(output)
    copies = [line for line in _summary(output) if line.startswith("- 8-5C")]
    assert len(copies) == 2
    assert re.fullmatch(r"- 8-5C1 표본 \d+일( · \d+){6} · 다시 1 #\d\d", copies[0]), copies
    assert " · 다시" not in copies[1]
    assert checks.check_transcript(_summary(output)) == []
    assert _no_retry_pause == [checks.RETRY_PAUSE_SECONDS]


def test_rq_source_columns_are_the_columns_the_rq_tables_read() -> None:
    """사본 확인의 업무 칸은 `reference_transformer` 가 읽는 칸과 같아야 한다(파생 셋은
    원천으로 — 보유대수에는 변화대수가 들어 있다)."""
    source = (
        PROJECT_ROOT / "src" / "capa_simulation" / "services" / "reference_transformer.py"
    ).read_text(encoding="utf-8")
    literals = {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    columns = {column.name for column in load_core_data_contract().columns}
    expected = literals & columns
    if "양산구분" in literals:
        expected.add("CS")
    if "가용대수" in literals:
        expected |= {"설비보유", "설비대여평가"}
    if "설비보유" in literals:
        expected.add(EQUIPMENT_CHANGE_COLUMN)

    assert set(checks.RQ_SOURCE_COLUMNS) == expected


def test_a_changed_equipment_change_count_is_a_business_change_in_the_copy_check() -> None:
    """사본 확인은 변화대수가 바뀐 행을 값 바뀜으로 보고, 같은 수의 글자 꼴(`2` · `2.0`)은 같은
    행으로 본다 — 파생이 수로 읽어 보유대수에 더하는 칸이라서다."""
    frame = builtin_seed.build_builtin_core_data().head(1)

    def signature(change: object) -> int:
        row = frame.assign(**{EQUIPMENT_CHANGE_COLUMN: pd.Series([change], index=frame.index)})
        return int(checks._signatures(row, checks.RQ_SOURCE_COLUMNS).iloc[0])

    assert signature("2") == signature("2.0") == signature(2)
    assert signature("2") != signature("3")
    assert signature("") == signature(None) != signature("2")


def test_bigdataquery_without_an_account_says_what_to_set(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "bigdataquery", _fake_bigdataquery(need_user=True))
    monkeypatch.delenv(BDQ_USER_NAME_ENV, raising=False)

    code, output = _run(capsys, "--only", "bdq")

    assert code == 0
    assert "요청자 계정 필요 — `CAPA_BDQ_USER_NAME` 을 넣고" in output
    assert "목록 조회가 모두 실패해 나머지는 건너뛴다" in output


def test_code_rule_counts_do_not_rely_on_pandas_string_reductions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`describe_codes` 는 위반 수를 파이썬으로 센다. pandas 2.2 는 문자열 Series 의 `.map` 결과를
    문자열로 돌려줘 `.sum()` 이 `Cannot perform reduction 'sum' with string dtype` 으로 죽었다(사내
    리뷰 202610070927·202610071831 의 8-5). 그 판의 동작을 흉내 내도 같은 줄이 나와야 한다."""
    codes = pd.Series(["GOOD_CODE1", "가나다", "bad code", None, "  "], dtype="string")
    expected = checks.describe_codes(codes)

    def _string_map(self: pd.Series, *args: object, **kwargs: object) -> pd.Series:
        raise TypeError("Cannot perform reduction 'sum' with string dtype")

    monkeypatch.setattr(pd.Series, "map", _string_map)
    assert checks.describe_codes(codes) == expected
    assert "코드 5개 중 4개" in expected
    assert "빈 값 2" in expected and "비ASCII 1" in expected


# ------------------------------------------------------------------- 8-10 센서스 · 전송용 요약

# 센서스 줄 이름 → 요약 키. 표 줄은 `| 키 | 항목 | 근거 | 걸림 / 봄 | 수 |` 다.
CENSUS_KEYS = {
    "ratio": "C1",
    "negative": "C2",
    "run_day": "C3",
    "plan": "C4",
    "own": "C5",
    "lent": "C6",
    "division": "C7",
    "fold": "C8",
    "blank": "C9",
    "merge": "C10",
    "flag": "C11",
    "names": "C12",
}


# 요약 `8-10T` — 객체 칸 수 식(글자만 + 섞임 + 빈)과 섞인 칸이 있는 리비전 / 본 리비전. 칸 수는 합성
# 표본의 표 꼴에 달려 고정하지 않고 「섞임 0 · 빈 0 이면 칸 = 글자만」 만 본다.
OBJECT_SUMMARY: Final = r"- 8-10T 칸 (\d+) = 글자만 \1 \+ 섞임 0 \+ 빈 0 · 걸림 {hit}/{seen}"


def _census_row(output: str, key: str) -> str:
    """센서스 표에서 그 키 줄의 `걸림 / 봄 | 수 |` 부분."""
    rows = [line for line in output.splitlines() if line.startswith(f"| {CENSUS_KEYS[key]} | ")]
    assert len(rows) == 1, (key, rows)
    cells = rows[0].split(" | ")
    return " | ".join(cells[3:]).strip()


# 원천 `계획기초정보여부` 에 심는 값 — 다른 표기 하나 · 빈칸 넷(NULL · 빈 글 · 스페이스뿐 · 탭뿐) ·
# 공백 · 대소문자를 무시하면 `Y` 인 것 하나 · 앱이 `Y` · `N` 으로 받는 탭 · 줄바꿈 꼬리 둘.
PLANTED_PLAN_FLAGS: Final = ("x", None, " y ", "", "  ", "\t", "Y\t", "n\n")


def _plant_census(simulation: Path, equipment: Path) -> None:
    """센서스 줄마다 하나씩(대여평가·계획기초정보여부는 둘) 꼴을 심는다. 달을 갈라 줄끼리 섞이지
    않게 하고, 머지 공백 달(202606)에는 아무것도 심지 않는다.

    결정 7 은 202601 의 Main 공정 하나 — 그 (월·공정·양산구분) 의 Main UPEH 를 0 으로(뒤에서
    빠질 경로) 두고 효율 칸을 비운다. 같은 공정의 202602 편중률도 비우지만 그 경로는 살아 있어
    세지 않는다.
    """
    with duckdb.connect(str(simulation)) as connection:
        month, process, kind = connection.execute(
            'SELECT "생산계획년월", "공정", "양산구분" FROM rev_data.rq_upeh '
            'WHERE "Area_Name" = \'Main\' AND "생산계획년월" = 202601 AND "공정" NOT IN '
            '(SELECT "공정" FROM rev_data.rq_upeh WHERE "Area_Name" = \'MI\') '
            'ORDER BY "공정" LIMIT 1'
        ).fetchone()  # type: ignore[misc]
        key = 'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = ?'
        connection.execute(f'UPDATE rev_data.rq_upeh SET "UPEH" = 0 {key}', [month, process, kind])
        connection.execute(
            f'UPDATE rev_data.rq_run_rate SET "CAPA_RUN_RATE" = NULL {key}', [month, process, kind]
        )
        connection.execute(
            f'UPDATE rev_data.rq_vital SET "편중률" = NULL {key}', [202602, process, kind]
        )

        def one(table: str, assignment: str, month: int, *, rows: int = 1) -> None:
            connection.execute(
                f"UPDATE rev_data.{table} SET {assignment} WHERE source_row_no IN ("
                f'SELECT source_row_no FROM rev_data.{table} WHERE "생산계획년월" = ? '
                f"ORDER BY source_row_no LIMIT {rows})",
                [month],
            )

        one("rq_lot_ratio", '"Lot 측정률" = 1.5', 202603)
        one("rq_run_day", '"RUN_DAY" = 0', 202604)
        one("rq_pkg_plan", '"생산수량" = NULL', 202604)
        one("rq_eqp_avbl", '"가용대수" = -1', 202605)
        one("rq_eqp_own", '"설비보유" = NULL', 202607)
        one("rq_eqp_lent", '"설비대여평가" = NULL', 202608, rows=2)
        connection.execute(
            "INSERT INTO rev_data.rq_yld SELECT revision_id, source_row_no + 100000, "
            '"생산계획년월", "제품정보", "Stack", upper("WF 구분"), "EDS_수율", "BE_수율", '
            '"CUSTOM" '
            'FROM rev_data.rq_yld WHERE "WF 구분" = \'Core\' AND "생산계획년월" = 202609 '
            "ORDER BY source_row_no LIMIT 1"
        )
        quoted = [f'"{column}"' for column in REQB_COLUMNS]
        padded = ["' ' || \"공정\" || ' '" if column == '"공정"' else column for column in quoted]
        connection.execute(
            f"INSERT INTO rev_data.rq_reqb (revision_id, source_row_no, {', '.join(quoted)}) "
            f"SELECT revision_id, source_row_no + 100000, {', '.join(padded)} "
            'FROM rev_data.rq_reqb WHERE "생산계획년월" = 202610 ORDER BY source_row_no LIMIT 1'
        )
        for table in (
            "rq_eqp_avbl",
            "rq_eqp_lent",
            "rq_eqp_own",
            "rq_lot_ratio",
            "rq_pkg_plan",
            "rq_reqb",
            "rq_run_day",
            "rq_run_rate",
            "rq_upeh",
            "rq_vital",
            "rq_wf_ratio",
            "rq_yld",
        ):
            connection.execute(f'DELETE FROM rev_data.{table} WHERE "생산계획년월" = 202606')
        connection.execute("UPDATE app_meta.dataset SET source_type = 'SCENARIO_MONTH_MERGE'")
        flags = connection.execute(
            "SELECT source_row_no FROM raw_data.core_data ORDER BY source_row_no LIMIT 8"
        ).fetchall()
        for (row,), value in zip(flags, PLANTED_PLAN_FLAGS, strict=True):
            connection.execute(
                'UPDATE raw_data.core_data SET "계획기초정보여부" = ? WHERE source_row_no = ?',
                [value, row],
            )
    with duckdb.connect(str(equipment)) as connection:
        columns = [
            str(row[0])
            for row in connection.execute(
                "SELECT column_name FROM duckdb_columns() WHERE schema_name = 'equipment_ops' "
                "AND table_name = 'equipment_master_snapshot' ORDER BY column_index"
            ).fetchall()
        ]
        picked = ", ".join(
            {
                "source_row_no": "source_row_no + 100000",
                "equipment_id": "lower(equipment_id) || ' '",
            }.get(column, column)
            for column in columns
        )
        connection.execute(
            f"INSERT INTO equipment_ops.equipment_master_snapshot SELECT {picked} "
            "FROM equipment_ops.equipment_master_snapshot ORDER BY source_row_no LIMIT 1"
        )


def test_the_census_counts_each_planted_shape_without_names(
    simulation_db: Path, equipment_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """「지금대로」 결정마다 심은 꼴을 개수로만 센다 — 리비전·이름·값은 찍지 않는다."""
    simulation = tmp_path / "capa_simulation.duckdb"
    equipment = tmp_path / "equipment_availability.duckdb"
    simulation.write_bytes(simulation_db.read_bytes())
    equipment.write_bytes(equipment_db.read_bytes())
    _plant_census(simulation, equipment)
    before = (_md5(simulation), _md5(equipment))

    code, output = _run(
        capsys,
        "--only",
        "census",
        "--database",
        str(simulation),
        "--equipment-database",
        str(equipment),
    )

    assert code == 0
    _assert_no_leak(output)
    assert (_md5(simulation), _md5(equipment)) == before
    assert "### 8-10. 센서스 — 「지금대로」 결정의 실데이터 유병률 (`census`)" in output
    assert "- 본 리비전 1 — 시나리오마다 활성 리비전과 공식버전 대상" in output
    expected = {
        "ratio": "1 / 1 리비전 | 칸 1 |",
        "negative": "1 / 1 리비전 | 칸 1 |",
        "run_day": "1 / 1 리비전 | 칸 1 |",
        "plan": "1 / 1 리비전 | 행 1 |",
        "own": "1 / 1 리비전 | 칸 1 |",
        "lent": "1 / 1 리비전 | 칸 2 |",
        "division": "1 / 1 리비전 | 키 1 |",
        "fold": "1 / 1 리비전 | 행 1 |",
        "blank": "1 / 1 리비전 | 칸 1 |",
        "merge": "1 / 1 머지 리비전 | 달 1 |",
        "flag": "1 / 1 원천 데이터셋 | 행 5 = 빈칸 4 + 다른표기 1 |",
        "names": "1 / 1 설비 리비전 | 묶음 1 |",
    }
    assert {key: _census_row(output, key) for key in expected} == expected
    # 근거 칸은 「근거 · 결정 n(잰 부분)」 이고, 옛 리비전이 대상인 결정 6 · 9 는 그것을 밝힌다.
    basis = {item.key: item.basis for item in checks.CENSUS_ITEMS}
    assert all(
        text.startswith(("근거 · 결정 ", "근거 · 사내 확인 요청", "참고 · 고침 "))
        for text in basis.values()
    )
    assert "--census-all-revisions" in basis["C7"] and "--census-all-revisions" in basis["C10"]
    assert "지금대로" not in "".join(basis.values())
    # 요약 — 본문은 열두 줄을 모두 세지만 요약은 C11 한 줄이다(나머지 C 줄은 걷고 머리는 이
    # 줄에 접었다 — 2026-12-12 보드 답). C11 은 빈 칸(None · 빈 글 · 스페이스뿐 · 탭뿐)과 다른
    # 표기("x")를 나눠 센다 — " y " 는 공백 · 대소문자를 무시하면 Y 다. 탭뿐인 칸은 DuckDB `trim`
    # 이 떼지 않아도 앱 판정처럼 빈칸이고, 「Y」 뒤 탭 · 「n」 뒤 줄바꿈은 앱이 Y · N 으로 받아 세지
    # 않는다(보드 ②-8 (가)).
    summary = _uncoded(_summary(output))
    assert summary[0] == "- 8-10 C11 5 = 빈칸 4 + 다른표기 1"
    # 객체 칸 줄은 C11 줄 뒤 따로다. 합성 표본의 객체 칸은 글자뿐이다.
    assert len(summary) == 2
    assert re.fullmatch(OBJECT_SUMMARY.format(hit=0, seen=1), summary[-1]), summary[-1]
    assert "- 객체 칸(메모리 줄이기 R1 의 「글자 칸만」 조건 — 요약 키 `8-10T`) — " in output
    assert checks.check_transcript(_summary(output)) == []
    # 거르는 식만으로 센 수(지난 리뷰의 C11)는 앱이 받는 탭 · 줄바꿈 꼬리 둘도 세어 합보다 크다.
    with duckdb.connect(str(simulation), read_only=True) as connection:
        before_split = connection.execute(
            "SELECT count(*) FROM raw_data.core_data "
            "WHERE upper(trim(coalesce(\"계획기초정보여부\", ''))) NOT IN ('Y', 'N')"
        ).fetchone()
    assert before_split == (7,)


def test_the_plan_flag_kinds_follow_the_apps_plan_row_judgment() -> None:
    """C11 은 앱의 계획 행 판정 그대로 가른다 — 앱이 `Y` 로 받는 꼴은 `Y` 다(보드 ②-8 (가))."""
    flags = ["Y", "Y\t", " y\n", "N", "n\t", None, "", " \t\n", "x", "Yes", "Ｙ"]

    kinds = checks._plan_flag_kind(flags)

    assert kinds == [
        "Y",
        "Y",
        "Y",
        "N",
        "N",
        "빈칸",
        "빈칸",
        "빈칸",
        "다른표기",
        "다른표기",
        "다른표기",
    ]
    frame = pd.DataFrame({"계획기초정보여부": pd.Series(flags, dtype="object")})
    assert [kind == "Y" for kind in kinds] == plan_row_mask(frame).tolist()


def test_the_census_counts_every_revision_only_when_asked(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """기본은 활성·공식 리비전만 센다(6-3 a `--active-only` 와 같은 묶음). 옛 리비전의 꼴은
    `--census-all-revisions` 에서만 잡힌다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO app_meta.scenario_revision (revision_id, scenario_id, revision_no, "
            "revision_name, parent_revision_id, note, reference_hash, created_at) "
            "SELECT 'old-revision', scenario_id, 2, revision_name, NULL, note, reference_hash, "
            "created_at FROM app_meta.scenario_revision"
        )
        connection.execute(
            "INSERT INTO rev_data.rq_run_day SELECT 'old-revision', source_row_no, "
            '"생산계획년월", "공정", 0 FROM rev_data.rq_run_day ORDER BY source_row_no LIMIT 2'
        )
    argv = (
        "--only",
        "census",
        "--database",
        str(path),
        "--equipment-database",
        str(tmp_path / "none.duckdb"),
    )

    code, active = _run(capsys, *argv)
    assert code == 0
    assert "- 본 리비전 1 — " in active
    assert _census_row(active, "run_day") == "0 / 1 리비전 | 칸 0 |"

    code, every = _run(capsys, *argv, "--census-all-revisions")
    assert code == 0
    assert "- 본 리비전 2 — 저장된 모든 리비전(`--census-all-revisions`)" in every
    assert _census_row(every, "run_day") == "1 / 2 리비전 | 칸 2 |"
    # 설비 DB 가 없으면 그 줄만 이 스크립트의 문구로 멈춘다.
    assert _census_row(every, "names") == "- | 설비 DB를 열지 못함 |"
    # 요약은 C11 한 줄이다(그 줄은 원천 데이터셋을 센다 — 범위와 상관없다).
    bare = _uncoded(_summary(every))
    assert bare[0] == "- 8-10 C11 0 = 빈칸 0 + 다른표기 0"
    # 객체 칸 줄도 같은 범위(전부 2)를 본다 — 옛 리비전은 행이 든 표 하나만 센다.
    (objects,) = bare[1:]
    assert re.fullmatch(OBJECT_SUMMARY.format(hit=0, seen=2), objects), objects
    assert checks.check_transcript(_summary(every)) == []


def test_an_object_column_is_text_only_when_every_value_left_is_a_string() -> None:
    """객체 칸의 값 종류는 R1 이 모으는 판정(`infer_dtype(skipna=True)`) 그대로 — 빈 값(None ·
    NaN)을 빼고 모두 글자면 `글자만`, 빈 값뿐이면 `빈`, 글자 아닌 값이 하나라도 있으면 `섞임`(글자가
    하나도 없어도). DuckDB 글자 칸은 글자 · 빈 값만 내므로 섞인 칸은 손으로 만든 칸으로 본다."""
    kinds = [
        checks.object_column_kind(pd.Series(values, dtype="object"))
        for values in (
            ["A", None, "B", float("nan")],
            [None, None],
            ["1", 1],
            ["A", True],
            [1.0, None],
            [b"x", "y"],
        )
    ]

    assert kinds == ["글자만", "빈", "섞임", "섞임", "섞임", "섞임"]


def test_the_object_column_census_counts_kinds_per_revision_table_and_column(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """리비전 · 표 · 칸마다 한 번 세고, 행 없는 표 · 숫자 칸은 세지 않으며, 섞인 칸이 있는 리비전
    수를 따로 센다. 요약 `8-10T` 의 식은 `--check-summary` 가 다시 셈한다."""
    first = next(iter(REVISION_TABLES.values()))

    def fake_load_frame(_connection: object, **kwargs: str) -> pd.DataFrame:
        table, owner = kwargs["table_name"], kwargs["owner_id"]
        if owner == "r1" and table == first:
            return pd.DataFrame(
                {"a": pd.Series(["x", 1], dtype="object"), "b": [None, None], "n": [1.0, 2.0]}
            )
        if owner == "r1" or table == first:
            return pd.DataFrame({"a": ["x", "y"]})
        return pd.DataFrame({"a": pd.Series([], dtype="object")})

    monkeypatch.setattr(checks, "load_frame", fake_load_frame)
    scope = checks.CensusScope(
        picked="picked AS (SELECT * FROM (VALUES ('r1'), ('r2')) AS t(revision_id))",
        revisions=2,
        label="시험",
    )
    with duckdb.connect() as connection:
        measured = checks.census_object_columns(connection, scope)

    tables = len(REVISION_TABLES)
    assert measured == checks.ObjectColumns(text=(tables - 1) + 1, mixed=1, empty=1, hit=1, seen=2)
    note = checks._object_columns_note(measured)
    assert note == f"- 8-10T 칸 {tables + 2} = 글자만 {tables} + 섞임 1 + 빈 1 · 걸림 1/2"
    coded = checks.summary_lines([note])
    assert checks.check_transcript(coded) == []
    typo = [line.replace(f"글자만 {tables} ", f"글자만 {tables - 1} ") for line in coded]
    assert checks.check_transcript(typo)


def test_the_census_value_ranges_follow_the_reference_editor() -> None:
    """상한 1·하한 0 은 기준 정보 편집 표의 범위다 — 편집 표 아홉의 값 형식
    (`reference_grid.GRID_FORMATS`). 편집 표가 늘면 센서스도 늘린다."""
    from capa_simulation.components import reference_grid
    from capa_simulation.reference_grid_keys import EDIT_TABLES

    tops = {table: fmt.max_value for table, fmt in reference_grid.GRID_FORMATS.items()}
    assert set(tops) == set(EDIT_TABLES)
    assert all(fmt.min_value == 0.0 for fmt in reference_grid.GRID_FORMATS.values())

    assert {table for table, *_ in checks.CENSUS_VALUE_COLUMNS} == set(tops)
    assert {table for table, *_ in checks.CENSUS_RATIO_COLUMNS} == {
        table for table, top in tops.items() if top == 1.0
    }


def test_the_census_division_tables_are_every_revision_table_with_a_wf_division(
    simulation_db: Path,
) -> None:
    with duckdb.connect(str(simulation_db), read_only=True) as connection:
        tables = {
            str(row[0])
            for row in connection.execute(
                "SELECT table_name FROM duckdb_columns() WHERE schema_name = 'rev_data' "
                "AND column_name = 'WF 구분'"
            ).fetchall()
        }
    assert {REVISION_TABLES[name] for name in checks.CENSUS_DIVISION_TABLES} == tables


# 상한 안의 8-11 요약 줄 — 칸 · 본문 최대의 표 꼬리표와 비율은 표본에 달려 꼴만 본다.
GRID_SUMMARY_IN_RANGE = (
    r"- 8-11 활성 1 · 걸림 0 = 칸 0 \+ 본문 0 · 칸 [\d,]+ \w+ [\d.]+%"
    r" · 본문 [\d.,]+KB \w+ [\d.]+%"
)
RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
DUAL_ENV = PROJECT_ROOT / "docs" / "dual_env_workflow.md"


def _self_check_pattern() -> re.Pattern[str]:
    """런북 5장 자가 점검(`Select-String … -Pattern '…'`)의 그물. PowerShell 은 대소문자를 가리지
    않는다. 점검은 이번 리뷰의 두 파일만 본다 — `review\\*.md` 는 지난 전문마다 남은 8-4 사용기준
    줄까지 잡아 「예외 말고는 없음」 이 늘 거짓이 된다."""
    runbook = RUNBOOK.read_text(encoding="utf-8")
    found = re.search(
        r"Select-String -Path review\\<ZIP 파일명>\.md, review\\<ZIP 파일명>\.full\.md "
        r"-Pattern '([^']+)'",
        runbook,
    )
    assert found is not None
    assert "Select-String -Path review\\*.md" not in runbook
    return re.compile(found.group(1), re.IGNORECASE)


def _carried_keys() -> list[str]:
    """런북 8-6 「늘 옮기는 줄」 이 적은 요약 키(`8-5C<i>` 꼴 포함) — 결정 대기의 근거라 압축본에서
    `=` 로 접지 않는 줄."""
    runbook = RUNBOOK.read_text(encoding="utf-8")
    section = runbook[runbook.index("### 8-6.") :]
    found = re.search(r"\*\*늘 옮기는 줄 — [^\n]*\n(?:  [^\n]*\n)*", section)
    assert found is not None
    return re.findall(r"`(8-[^`\s]+)`", found.group(0))


def _matches_a_key(carried: str, keys: Sequence[str]) -> bool:
    pattern = re.escape(carried).replace(re.escape("<i>"), r"\d+")
    return any(re.fullmatch(pattern, key) for key in keys)


def _summary(output: str) -> list[str]:
    """요약 머리 아래의 줄(빈 줄 뺌)."""
    assert output.count(checks.SUMMARY_HEADING) == 1
    return [
        line for line in output.split(checks.SUMMARY_HEADING, 1)[1].splitlines() if line.strip()
    ]


def _uncoded(lines: Sequence[str]) -> list[str]:
    """줄 끝 확인 코드(` #NN`)를 뗀 줄 — 코드가 줄의 수로 셈한 값인지도 함께 본다."""
    bare = []
    for line in lines:
        body, code = line.rsplit(" #", 1)
        assert code == checks.summary_code(body[2:]), line
        bare.append(body)
    return bare


def test_the_report_and_its_summary_stay_clear_of_the_review_self_check(
    simulation_db: Path, equipment_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """사내는 블록을 고치지 못한다(런북 8-6 · 8-7). 그래서 출력이 5장 자가 점검에 걸리는 줄은 런북이
    적은 예외 하나(8-4 사용기준 줄 — 계약 상수)뿐이어야 하고, 전송용 요약에는 하나도 없어야 한다."""
    pattern = _self_check_pattern()

    code, output = _run(
        capsys, "--database", str(simulation_db), "--equipment-database", str(equipment_db)
    )

    assert code == 0
    caught = [line for line in output.splitlines() if pattern.search(line)]
    assert caught and all(
        line.startswith("- 사용기준(`equipment_contract.counts_for_capacity`") for line in caught
    ), caught
    assert not [line for line in _summary(output) if pattern.search(line)]


def _without_timings(output: str) -> list[str]:
    """`걸린 시간` 줄과 분 단위 `실행` 시각 줄을 뗀 출력 줄 — 같은 표를 두 번 잰 출력을 견준다
    (두 번 사이에 분이 바뀌어도 같다)."""
    return [
        line for line in output.splitlines() if not line.startswith(("- 걸린 시간 ", "- 실행 "))
    ]


def test_a_copy_before_the_custom_column_reads_like_the_migrated_copy(
    simulation_db: Path, equipment_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """0039 전 사본(CUSTOM 칸 · 0039 기록 없음)도 마이그레이션하지 않고 읽는다 — 리비전 표는
    0039 와 같은 뜻으로 채우고(8-2 · 8-3 계산 · 8-10T · 8-11 · 8-12) 손 SQL(8-10 C8 · C9 · 8-12
    목록)은 CUSTOM 조건 없이 맞대, 블록 앞 `사본 0039 전` 한 줄과 마이그레이션 번호(8-1 줄 ·
    요약 `8-1`) 말고는 0039 뒤 사본과 출력이 같다. 채우지 않으면 대조 · 소요대수가 「컬럼
    없음(CUSTOM)」 으로, 손 SQL 이 `BinderException` 으로 멈춘다."""
    before = database_before_custom(simulation_db, tmp_path / "capa_simulation.duckdb")
    digest = _md5(before)
    arguments = ("--equipment-database", str(equipment_db))

    code, old = _run(capsys, "--database", str(before), *arguments)
    _, new = _run(capsys, "--database", str(simulation_db), *arguments)

    assert code == 0
    assert _md5(before) == digest
    _assert_no_leak(old)
    marker = (
        "- 사본 0039 전 — 시뮬레이션 마이그레이션 최고 38 · 리비전 표의 CUSTOM 키 표는 0039 와 "
        "같이 모든 행을 빈 값 표지(`-`)로 채워 읽고, 손 SQL 은 CUSTOM 조건 없이 맞댔다(사본은 "
        "고치지 않는다)"
    )
    old_lines = _without_timings(old)
    assert old_lines.count(marker) == 1
    at = old_lines.index(marker)
    # 블록 앞 한 줄 — 빈 줄 하나를 두고 첫 블록 머리가 선다.
    assert old_lines[at + 1] == "" and old_lines[at + 2].startswith("### 8-1.")
    assert "사본 0039 전" not in new
    assert not _self_check_pattern().search(marker)
    assert all("사본 0039 전" not in line for line in _summary(old))
    moved = ("- 시뮬레이션 DB `", "- 8-1 S ")
    old_moved = [line for line in old_lines if line.startswith(moved)]
    code_max = max(migration.version for migration in load_migrations())
    assert f"(최고 38 · 코드 {code_max}, **코드보다 낮다** — 사본이라" in old_moved[0]
    assert old_moved[1].startswith(f"- 8-1 S 38/{code_max} · ")
    rest = [*old_lines[:at], *old_lines[at + 2 :]]
    assert [line for line in rest if not line.startswith(moved)] == [
        line for line in _without_timings(new) if not line.startswith(moved)
    ]


def test_the_session_reads_the_copy_declaration_once_and_a_copy_without_the_table_is_empty(
    simulation_db: Path, tmp_path: Path
) -> None:
    """소요대수를 셈하는 블록은 사본의 지금 부하 예외 선언을 나눠 쓴다(`Session.route_exceptions` —
    같은 `read_only` 연결로 한 번 읽음). 선언 표가 없는 사본(0039 뒤 · 0040 전)은 빈 선언이다."""
    declaration = seed_route_declaration()
    declared = database_with_route_exceptions(
        simulation_db, tmp_path / "declared.duckdb", declaration
    )
    before = database_before_route_exceptions(simulation_db, tmp_path / "before.duckdb")
    for path, expected, missing in ((declared, declaration, False), (before, {}, True)):
        session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
        with duckdb.connect(str(path), read_only=True) as connection:
            session.simulation = connection
            assert dict(session.route_exceptions()) == expected
            assert (session.route_state() is None) is missing
            session.simulation = None
            # 한 번 읽은 판을 나눠 쓴다 — 연결을 거둬도 다시 읽지 않는다.
            assert dict(session.route_exceptions()) == expected


def test_a_copy_before_the_declaration_table_counts_with_an_empty_declaration(
    simulation_db: Path, equipment_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """0039 뒤 · 0040 전 사본은 소요대수를 빈 선언으로 세고 블록 앞에 `사본 0040 전` 한 줄을 찍는다
    — 그 줄 말고는 0040 뒤 사본과 출력이 같다."""
    before = database_before_route_exceptions(simulation_db, tmp_path / "capa_simulation.duckdb")
    arguments = ("--equipment-database", str(equipment_db), "--only", "legacy,reqb,blank")

    code, old = _run(capsys, "--database", str(before), *arguments)
    _, new = _run(capsys, "--database", str(simulation_db), *arguments)

    assert code == 0
    marker = (
        f"- 사본 0040 전 — 시뮬레이션 마이그레이션 최고 {CUSTOM_MIGRATION} · 부하 예외 선언 표가 "
        "없어 소요대수를 빈 선언으로 셈했다(사본은 고치지 않는다)"
    )
    old_lines = _without_timings(old)
    assert old_lines.count(marker) == 1
    at = old_lines.index(marker)
    assert old_lines[at + 1] == ""
    assert "사본 0040 전" not in new and "사본 0039 전" not in old
    assert [*old_lines[:at], *old_lines[at + 2 :]] == _without_timings(new)


def test_the_copy_declaration_is_named_only_by_count(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """선언이 있는 사본은 블록 앞에 판 · 공정 수 한 줄을 찍고 공정 이름은 찍지 않는다 — 기존 결과
    대조 · 소요대수 블록의 소요대수 계산은 모두 그 선언을 받는다."""
    declaration = seed_route_declaration()
    declared = database_with_route_exceptions(
        simulation_db, tmp_path / "capa_simulation.duckdb", declaration
    )
    seen: list[dict[str, str]] = []
    real = calculate_required_equipment

    def spy(*args: Any, **kwargs: Any) -> pd.DataFrame:
        seen.append(dict(kwargs["route_exceptions"]))
        return real(*args, **kwargs)

    monkeypatch.setattr(checks, "calculate_required_equipment", spy)
    arguments = ("--equipment-database", str(equipment_db), "--only", "legacy,reqb")

    code, with_declaration = _run(capsys, "--database", str(declared), *arguments)

    assert code == 0
    assert seen and all(item == declaration for item in seen)
    _assert_no_leak(with_declaration)
    assert not any(process in with_declaration for process in declaration)
    marker = (
        "- 부하 예외 선언 판 1 · 공정 1 — 소요대수를 그 선언으로 셈했다(앱과 같다 · 공정 이름은 "
        "찍지 않는다)"
    )
    lines = _without_timings(with_declaration)
    assert lines.count(marker) == 1
    assert lines[lines.index(marker) + 1] == ""


def test_the_summary_is_short_ordered_by_block_and_its_check_lines_add_up(
    simulation_db: Path, equipment_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """전송용 요약 — 사람이 손으로 옮겨 적을 몫이라 블록마다 짧은 키와 수만 실은 한 줄이 블록
    차례로 서고(8-10 은 0 이 아닌 줄만 더한다), 줄마다 확인 코드가 붙으며 줄 안 식은 스스로 선다.
    블록 출력은 요약 앞에 그대로 있고, 요약 머리 아래에는 옮겨 적을 줄만 있다(안내문 없음)."""
    code, output = _run(
        capsys, "--database", str(simulation_db), "--equipment-database", str(equipment_db)
    )

    assert code == 0
    _assert_no_leak(output)
    assert output.index("### 8-11.") < output.index(checks.SUMMARY_HEADING)
    lines = _summary(output)
    keys = [line.split(" ", 2)[1] for line in lines]
    assert keys == [
        "8-1",
        "8-2L",
        "8-2C",
        "8-2C2",
        "8-2C3",
        "8-2C4",
        "8-2C5",
        "8-2W",
        "8-2T",
        "8-2R",
        "8-2Z",
        "8-2X",
        "8-2P",
        "8-2K",
        "8-2E",
        "8-4",
        "8-4m",
        "8-4s",
        "8-4u",
        "8-10",
        "8-10T",
        "8-11",
        "8-12",
    ]
    # 런북 8-6 「늘 옮기는 줄」 의 키는 스크립트가 실제로 찍는 키다.
    carried = _carried_keys()
    assert carried and all(_matches_a_key(key, keys) for key in carried), carried
    assert all(line.startswith("- ") and re.search(r" #\d\d$", line) for line in lines)
    # 손으로 옮겨 적는 줄이라 짧다 — 범례(런북 8-6)가 키의 뜻을 맡는다.
    assert max(len(line) for line in lines) <= 90, lines
    bare = _uncoded(lines)
    assert re.fullmatch(r"- 8-1 S (\d+)/\1 · E (\d+)/\2 · R 1 · O 1", bare[0]), bare[0]
    assert bare[9].startswith("- 8-2R 100.00% · ")
    # 경로에 닿지 않은 부하가 0 이면 갈래 줄(8-2B)은 서지 않는다 — 8-2X 셋째 칸이 같은 수다.
    assert bare[11].split(" · ")[2] == "0"
    # 합성 표본은 CUSTOM 이 빈 값 하나 · Dummy 계열 없음 · 충돌 없음이라 그 칸이 0 · 1 이다.
    assert re.fullmatch(
        r"- 8-2P 종류 1 · 불일치 0 · 달 [\d.]+% · 넘음 \d+ · G (\d+)/\1 · 총 (\d+)/\2 · D 0 · T 0 "
        r"· 못봄 0",
        bare[12],
    ), bare[12]
    assert bare[13] == "- 8-2K 종류 1 · 충돌 0 · Capa둘이상 0"
    # 합성 표본 사본에는 부하 예외 선언이 없다.
    assert bare[14] == "- 8-2E 선언 없음"
    assert bare[17] == "- 8-4s G0 · Y0"
    assert bare[18] == "- 8-4u 행 9 = H 6 + E 1 + 앞 0 + 다른 1 + 빈 1 · 뺌 2/6"
    assert bare[19] == "- 8-10 C11 0 = 빈칸 0 + 다른표기 0"
    assert re.fullmatch(OBJECT_SUMMARY.format(hit=0, seen=1), bare[20]), bare[20]
    assert re.fullmatch(
        GRID_SUMMARY_IN_RANGE,
        bare[21],
    ), bare[21]
    assert bare[22] == "- 8-12 전부 1 · 걸림 0"
    assert checks.check_transcript(lines) == []
    assert (
        sum(1 for line in lines if " = " in line) == 7
    )  # 8-2C3 · 8-4 · 8-4m · 8-4u · 8-10 C11 · 8-10T · 8-11 (충돌 0 인 8-2K 는 식 없음)


def test_a_check_code_catches_a_one_digit_slip_and_a_swap() -> None:
    """확인 코드는 줄의 숫자 한 자리를 바꾸거나 한 수 안의 이웃한 두 자리를 바꾸면 늘 달라진다 —
    「(기대 0)」 칸의 0 을 8 로 잘못 쳐도, 마이그레이션 번호를 바꿔 써도 잡힌다. 수 하나를
    빼먹거나 쪼갠 것은 97 가운데 96 꼴로 잡힌다(빼먹기는 이 표본 줄에서 모두 — 쪼개기는 보장이
    아니라 고정하지 않는다). 글자·쉼표·목록 표지·칸 가름은 코드에 들지 않는다."""
    lines = [
        "8-1 S 35/35 · E 23/23 · R 12 · O 3",
        "8-2R 100.00% · 0.01% · 0",
        "8-4 r6 · M 1,020 = 계획 700 + 확정 300 + 완료 0 + 지연 0 + 빈 20 + ? 0 · T 0 · Q 0 · D 0",
        "8-5C1 표본 34일 · 3 · 0 · 0 · 0 · 0 · 0",
    ]
    for line in lines:
        code = checks.summary_code(line)
        for index, char in enumerate(line):
            if not char.isdigit():
                continue
            for other in "0123456789":
                if other != char:
                    slipped = line[:index] + other + line[index + 1 :]
                    assert checks.summary_code(slipped) != code, (line, slipped)
        for index in range(len(line) - 1):
            pair = line[index : index + 2]
            # 한 수 안의 이웃한 두 자리(소수점 포함) 자리바꿈.
            if pair[0] != pair[1] and all(char.isdigit() or char == "." for char in pair):
                swapped = line[:index] + pair[::-1] + line[index + 2 :]
                assert checks.summary_code(swapped) != code, (line, swapped)
        # 수 하나를 빼먹은(` 0 ·` 하나) 전사.
        for found in re.finditer(r"\d+", line):
            dropped = line[: found.start()] + line[found.end() :]
            assert checks.summary_code(dropped) != code, (line, dropped)
    # 손으로 옮길 때 바뀌는 것 — 쉼표 빠짐·칸 가름(` · ` → `;`)·글자 바뀜은 코드를 바꾸지 않는다.
    assert checks.summary_code("8-4 r6 · M 1020 = 계획 700") == checks.summary_code(
        "8-4 r6 · M 1,020 = 계획 700"
    )
    coded = checks.summary_lines(["- 8-2R 100.00% · 0.01% · 0"])[2]
    assert checks.check_transcript([coded[2:]]) == []
    assert checks.check_transcript([coded[2:].replace(" · ", "; ")]) == []
    assert checks.check_transcript([coded.replace("0.01%", "0.10%")]) != []


def test_a_dropped_or_shifted_census_line_is_caught() -> None:
    """지난 리뷰의 8-10(머리 + 0 이 아닌 줄)은 그대로 다시 센다 — 줄 하나를 빼거나 겹쳐 적으면
    머리의 `0 아님 k` · `합` 과 어긋나고, 수를 다른 키 줄로 옮겨 적으면 확인 코드가 어긋난다. 이
    판의 꼴은 머리 없는 `C11` 한 줄이라 머리 없는 수 줄은 맞지 않는 것으로 세지 않는다."""
    lines = _coded(
        "8-10 활성 5 · 0 아님 2/12 · 합 7",
        "8-10 C1 3",
        "8-10 C8 4",
    )
    assert checks.check_transcript(lines) == []

    dropped = checks.check_transcript([lines[0], lines[2]])
    assert len(dropped) == 1 and "줄이 빠졌거나 겹쳤다" in dropped[0]
    doubled = checks.check_transcript([*lines, lines[2]])
    assert len(doubled) == 1 and "줄이 빠졌거나 겹쳤다" in doubled[0]
    shifted = lines[1].replace("C1 3", "C2 3")
    assert checks.check_transcript([lines[0], shifted, lines[2]]) != []

    # 요약이 둘 이상 든 파일(다시 돌린 블록을 함께 붙인 리뷰 전문 같은 것)도 8-10 은 머리마다
    # 따로 센다.
    assert checks.check_transcript([*lines, "판정 — 손으로 쓴 줄", *lines]) == []
    assert checks.check_transcript([lines[1]]) == []
    assert checks.check_transcript(_coded("8-10 전부 5 · 모두 0 (12/12)")) == []


def test_the_census_summary_is_the_plan_flag_line_alone() -> None:
    """요약의 8-10 은 C11 한 줄이다 — 다른 C 줄이 0 이 아니어도 싣지 않는다(걷음). 멈췄으면 그
    키 칸에 까닭, C11 까지 세지 못하고 멈췄으면 잰 수를 둔다."""
    rows = [
        checks.CensusRow(key=item.key, label=item.label, basis=item.basis, unit=item.unit)
        for item in checks.CENSUS_ITEMS
    ]
    rows[0] = replace(rows[0], count=3)
    rows[10] = replace(rows[10], count=0, parts=(("빈칸", 0), ("다른표기", 0)))
    lines = [line for line in checks.summary_lines(checks._census_notes(rows)) if line[:2] == "- "]
    assert _uncoded(lines) == ["- 8-10 C11 0 = 빈칸 0 + 다른표기 0"]
    assert checks.check_transcript(lines) == []

    failed = [*rows[:10], replace(rows[10], failure="실패(CatalogException)"), *rows[11:]]
    assert checks._census_notes(failed) == ["- 8-10 C11 실패(CatalogException)"]
    assert checks._census_notes(rows[:3]) == ["- 8-10 C11 중단 잰 3/12"]
    assert checks.check_transcript(checks.summary_lines(checks._census_notes(rows[:3]))) == []


def test_the_plan_flag_line_carries_its_split_and_is_checked_by_its_sum() -> None:
    """C11 은 빈칸 · 다른표기 두 수로 나눠 센다(보드 N6 (가)). 줄의 수(키 뒤 첫 수)는 그 합이고,
    나눈 두 수를 잘못 옮기면 줄 안 식이 잡는다. 나누기 전 꼴(`8-10 C11 318`)로 옮긴 지난 리뷰도
    머리와 맞대는 수 줄로 그대로 읽는다."""
    rows = [
        checks.CensusRow(key=item.key, label=item.label, basis=item.basis, unit=item.unit)
        for item in checks.CENSUS_ITEMS
    ]
    rows[8] = replace(rows[8], count=3)
    rows[10] = replace(rows[10], count=318, parts=(("빈칸", 311), ("다른표기", 7)))
    assert rows[10].cells()[-1] == "행 318 = 빈칸 311 + 다른표기 7"
    lines = [
        line for line in checks.summary_lines(checks._census_notes(rows)) if line.startswith("- ")
    ]

    assert _uncoded(lines) == ["- 8-10 C11 318 = 빈칸 311 + 다른표기 7"]
    assert checks.check_transcript(lines) == []
    # 손으로 옮기며 칸 가름 · 띄어쓰기를 바꿔도 같다.
    assert checks.check_transcript([line.replace("빈칸 ", "빈 칸 ") for line in lines]) == []
    slipped = [lines[0].replace("빈칸 311", "빈칸 312")]
    assert any("검산 식이 서지 않는다" in problem for problem in checks.check_transcript(slipped))
    # 나누기 전 꼴은 머리와 맞대는 수 줄로 그대로 읽는다.
    before = ["8-10 활성 7 · 0 아님 2/12 · 합 321", "8-10 C9 3", "8-10 C11 318"]
    assert checks.check_transcript(_coded(*before)) == []


def test_check_summary_reads_a_transcript_without_opening_a_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--check-summary` 는 사외가 받은 리뷰 압축본에 돌린다 — DB 를 열지 않고 맞지 않는 줄 번호만
    찍는다."""

    def must_not_open(*_args: object, **_kwargs: object) -> duckdb.DuckDBPyConnection:
        raise AssertionError("압축본 확인은 DB 를 열지 않는다")

    monkeypatch.setattr(duckdb, "connect", must_not_open)
    good = checks.summary_lines(
        ["- 8-1 S 35/35 · E 23/23 · R 12 · O 3", "- 8-9 12 · 포함 1 = 1 + 0 · 뺌 0"]
    )
    transcript = tmp_path / "transcript.txt"
    transcript.write_text(
        "202610300900 (가); 적용 ok; 관문 ok; 권한 ok; 발견 0; 사외요청 0; 식별값 없음 확인\n"
        + "\n".join(line[2:] for line in good if line.startswith("- ")),
        encoding="utf-8",
    )
    assert checks.main(["--check-summary", str(transcript)]) == 0
    assert capsys.readouterr().out.splitlines() == ["확인 코드가 있는 줄 2 · 맞지 않는 것 0"]

    transcript.write_text(
        transcript.read_text(encoding="utf-8").replace("S 35/35", "S 35/36"), encoding="utf-8"
    )
    assert checks.main(["--check-summary", str(transcript)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "확인 코드가 있는 줄 2 · 맞지 않는 것 1"
    assert out[1].startswith("- 줄 2 — 확인 코드가 맞지 않는다")


def test_the_formula_input_table_prints_ratios_to_the_agreeing_median_not_raw_values() -> None:
    """8-2 산식 인자 표의 분포 칸은 ≈1 무리 중앙에 견준 비다 — 인자의 원 값(UPEH · Net Die 같은
    것)은 찍지 않는다(8-2 도 사내 에이전트가 직접 돌린다). 정의상 1 근처인 비 줄(`as_is`)만
    그대로 싣는다."""
    spread = {
        SUSPECT_GROUP: Quantiles(keys=3, p5=6_060.0, median=12_120.0, p95=18_180.0),
        AGREE_GROUP: Quantiles(keys=5, p5=101.0, median=202.0, p95=303.0),
        OTHER_GROUP: Quantiles(keys=2, p5=None, median=505.0, p95=None),
    }

    row = checks._input_row("UPEH", "MI", spread)

    assert row[2:7] == ["3 / 5", "30 · 60 · 90", "0.5 · 1 · 1.5", "2.5", "60"]
    for raw in ("6060", "6,060", "1.212e+04", "101", "202", "303", "505"):
        assert not any(raw in cell for cell in row), (raw, row)
    as_is = checks._input_row("UPEH × ST ÷ 60", "-", spread, as_is=True)
    assert as_is[3:6] == ["6060 · 1.212e+04 · 1.818e+04", "101 · 202 · 303", "505"]


# 접힌 줄(2026-12-12 보드 답 fold-rule (가)) — 합성 압축본 두 판. 앞 판은 8장 줄을 모두 값으로
# 옮겼고, 이 판은 정보 · 안전 줄을 `=` 로 접고 판정 · 열린 물음 줄만 값으로 옮겼다.
_FOLD_CLASSES: Final = {
    "8-1": "same",
    "8-2L": "value",
    "8-2K": "value",
    "8-4s": "same",
    "8-4u": "same",
    "8-10C11": "same",
    "8-11": "same",
    "8-12": "same",
    "8-12K": "same",
}


_REVIEW_HEAD_TAIL: Final = "모듈 없음; 발견 0; 사외요청 0; 식별값 없음 확인"


def _previous_review() -> list[str]:
    return [
        f"202612110030 (가); 적용 ok; 관문 ok; 권한 ok; {_REVIEW_HEAD_TAIL}",
        *_coded(
            "8-2L W 0.01% · D 0.02% · C 0.40%",
            "8-2K 종류 2 · 충돌 0 · Capa둘이상 0",
            "8-12 전부 3 · 걸림 1",
            "8-12K S1 r2 RUN_RATE · 실패(ValueError)",
            "8-1 S 41/41 · E 37/37 · R 9 · O 2",
            "8-4s G0 · Y0",
            "8-10 C11 318 = 빈칸 311 + 다른표기 7",
            "8-11 활성 4 · 걸림 0 = 칸 0 + 본문 0",
        ),
    ]


def _this_review(*folded: str) -> list[str]:
    return [
        f"202612190000 (가); 적용 ok; 관문 ok; 권한 ok; {_REVIEW_HEAD_TAIL}",
        *_coded("8-2L W 0.01% · D 0.02% · C 0.41%", "8-2K 종류 2 · 충돌 0 · Capa둘이상 0"),
        *folded,
    ]


def test_folded_lines_are_filled_from_the_previous_review_and_counted_again() -> None:
    """정보 · 안전 줄은 앞 판 압축본에 값으로 있던 것과 같으면 `=` 로 접어 옮긴다 — 모은 줄
    `8장 =<stamp> <키> …` 와 한 줄 `<키> =` 둘 다. 앞 판을 주면 접힌 키를 그 판의 같은 키 줄로 채워
    확인 코드 · 줄 안 식 · 8-12 머리 맞춤을 그대로 다시 센다 — 앞 판 줄이 틀렸으면 접은 줄 번호로
    나온다."""
    previous = checks.previous_summary(_previous_review())
    assert previous.stamp == "202612110030"
    assert sorted(previous.lines) == sorted(
        ["8-2L", "8-2K", "8-12", "8-12K", "8-1", "8-4s", "8-10C11", "8-11"]
    )
    review = _this_review("8장 =202612110030 8-1 8-4s 8-11 8-12 8-12K", "8-10 C11 =")

    checked = checks.review_transcript(review, previous=previous, classes=_FOLD_CLASSES)
    assert checked.problems == []
    # 앞 판을 주지 않으면 채우지 않고 늘 값 줄만 본다.
    assert checks.review_transcript(review, classes=_FOLD_CLASSES).problems == []

    # 앞 판의 그 줄이 틀렸으면(확인 코드) 채운 줄로 다시 셀 때 접은 줄 번호로 나온다.
    broken = [
        line.replace("G0", "G3") if line.startswith("8-4s") else line for line in _previous_review()
    ]
    found = checks.review_transcript(
        review, previous=checks.previous_summary(broken), classes=_FOLD_CLASSES
    ).problems
    assert found == ["줄 4 — 확인 코드가 맞지 않는다(그 줄의 수를 다시 본다)"]
    # 8-12 머리만 접고 아래 줄을 빼면 머리 맞춤이 잡는다.
    head_only = _this_review("8장 =202612110030 8-12")
    found = checks.review_transcript(head_only, previous=previous, classes=_FOLD_CLASSES).problems
    assert len(found) == 1 and "줄이 빠졌거나 겹쳤다" in found[0]
    # 모은 줄의 8-10 수 줄은 한 줄 꼴처럼 띄어 적어도(`8-10 C11`) 그 키(`8-10C11`)로 읽는다.
    spaced = _this_review("8장 =202612110030 8-1 8-10 C11 8-11")
    assert checks.review_transcript(spaced, previous=previous, classes=_FOLD_CLASSES).problems == []


@pytest.mark.parametrize(
    ("folded", "previous", "needle"),
    [
        # 판정 줄 · 열린 물음 줄은 늘 값이다 — 앞 판이 없어도 잡는다.
        ("8-2L =", None, "늘 값으로 옮기는 줄(판정 · 열린 물음)을 `=` 로 접었다: `8-2L`"),
        (
            "8장 =202612110030 8-1 8-2K",
            None,
            "늘 값으로 옮기는 줄(판정 · 열린 물음)을 `=` 로 접었다: `8-2K`",
        ),
        # 앞 판에 값으로 없던 줄은 접을 수 없다 — 앞 판에서도 접혔던 줄도 값이 없는 것이다.
        ("8-4u =", "앞 판", "앞 판 압축본에 값으로 없던 줄을 `=` 로 접었다: `8-4u`"),
        (
            "8-1 =",
            "앞 판에서도 접힘",
            "앞 판 압축본에 값으로 없던 줄을 `=` 로 접었다: `8-1`",
        ),
        # 적은 stamp 가 앞 판과 다르면 다른 판에서 채운 것이다.
        ("8장 =202612040000 8-1", "앞 판", "stamp 가 앞 판 압축본의 stamp 와 다르다"),
        ("8장 =202612110030", "앞 판", "`=` 로 접은 줄인데 키가 없다"),
    ],
)
def test_a_value_line_or_a_line_without_a_previous_value_may_not_be_folded(
    folded: str, previous: str | None, needle: str
) -> None:
    lines = {
        "앞 판": _previous_review(),
        "앞 판에서도 접힘": [_previous_review()[0], "8장 =202612040000 8-1"],
    }
    before = None if previous is None else checks.previous_summary(lines[previous])
    found = checks.review_transcript(
        _this_review(folded), previous=before, classes=_FOLD_CLASSES
    ).problems
    assert len(found) == 1 and found[0].startswith("줄 4 — ") and needle in found[0], found


def test_fold_classes_follow_the_registry_and_fall_back_by_kind() -> None:
    """접기 갈래의 정본은 등록부 항목의 `fold` 칸이다. 칸이 없으면 물음(open) 항목의 키와 판정 키
    (`JUDGMENT_KEYS`)만 늘 값이고 나머지는 접어도 된다. 한 줄에 걸린 항목 가운데 하나라도 늘 값이면
    그 줄이 늘 값이다(칸 몫 키 포함)."""
    registry = {
        "items": [
            {"kind": "guard", "keys": ["summary:8-1"]},
            {"kind": "open", "keys": ["summary:8-4#M", "summary:8-4#D"]},
            {"kind": "conditional", "keys": ["summary:8-4#Q"]},
            {"kind": "guard", "keys": ["summary:8-2R"]},
            {"kind": "guard", "keys": ["summary:8-11"], "fold": "value"},
            {"kind": "open", "keys": ["summary:8-2Z"], "fold": "same"},
            {"kind": "guard", "keys": ["count:migration", "step:counts"]},
        ]
    }
    classes = checks.fold_classes(registry)
    assert classes == {
        "8-1": "same",
        "8-4": "value",
        "8-2R": "value",
        "8-11": "value",
        "8-2Z": "same",
    }
    assert checks.fold_class("8-2L", classes) == "value"
    assert checks.fold_class("8-4u", classes) == "same"
    # 저장소 등록부 — 열린 물음(8-2K · 8-4 의 M · D · 8-4m)과 판정 키는 늘 값, 안전 줄은 접는다.
    real = checks.registry_fold_classes()
    assert real is not None
    assert {
        key: checks.fold_class(key, real) for key in ("8-2K", "8-4", "8-4m", "8-2L")
    } == dict.fromkeys(("8-2K", "8-4", "8-4m", "8-2L"), "value")
    assert {
        key: checks.fold_class(key, real) for key in ("8-1", "8-4u", "8-11", "8-10C11")
    } == dict.fromkeys(("8-1", "8-4u", "8-11", "8-10C11"), "same")


def test_check_summary_fills_folded_lines_from_the_previous_review_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--check-summary <이 판> --prev-summary <앞 판>` — DB 를 열지 않고 접힌 줄을 앞 판 값으로
    채워 센다. 채운 줄 수는 첫 줄 괄호에 단다. 늘 값 줄을 접었으면 종료 1 이다."""

    def must_not_open(*_args: object, **_kwargs: object) -> duckdb.DuckDBPyConnection:
        raise AssertionError("압축본 확인은 DB 를 열지 않는다")

    monkeypatch.setattr(duckdb, "connect", must_not_open)
    before = tmp_path / "before.md"
    before.write_text("\n".join(_previous_review()), encoding="utf-8")
    review = tmp_path / "review.md"
    review.write_text("\n".join(_this_review("8장 =202612110030 8-1 8-4s")), encoding="utf-8")

    assert checks.main(["--check-summary", str(review), "--prev-summary", str(before)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "확인 코드가 있는 줄 4(앞 판에서 채움 2) · 맞지 않는 것 0"
    ]
    review.write_text("\n".join(_this_review("8-2K =")), encoding="utf-8")
    assert checks.main(["--check-summary", str(review), "--prev-summary", str(before)]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "확인 코드가 있는 줄 2 · 맞지 않는 것 1"
    assert out[1].startswith(
        "- 줄 4 — 늘 값으로 옮기는 줄(판정 · 열린 물음)을 `=` 로 접었다: `8-2K`"
    )
    assert checks.main(["--check-summary", str(review), "--prev-summary", str(tmp_path / "x")]) == 2
    capsys.readouterr()
    # 앞 판 없이 치면 접힌 줄은 셀 수 없다 — 다 센 것처럼 보이지 않게 그 줄 수를 단다(종료는
    # 그대로).
    review.write_text("\n".join(_this_review("8장 =202612110030 8-1 8-4s")), encoding="utf-8")
    assert checks.main(["--check-summary", str(review)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "확인 코드가 있는 줄 2 · 접힌 줄 1 못 셈(--prev-summary 없음) · 맞지 않는 것 0"
    ]
    # `--prev-summary` 홀로는 DB 확인(인자 없으면 운영 DB)으로 넘어가지 않고 열기 전에 멈춘다.
    with pytest.raises(SystemExit) as stopped:
        checks.main(["--prev-summary", str(before)])
    assert stopped.value.code == 2


@pytest.mark.parametrize(
    ("line", "problems", "forms"),
    [
        # 띄어쓰기가 빠진 `3+ x`(사내 리뷰 202610271800 줄 4 · 202610231430 줄 28)는 그대로 읽는다.
        (
            "관문수 fmt 793; 실패 16 = 경로구분자 6 + 명령줄길이 6 + 권한비트 3+ "
            "bigdataquery설치 1",
            [],
            [],
        ),
        ("리비전 73 = 됨 72 + 멈춤 1+ 확보율멈춤 0 + 막힘 0", [], []),
        ("리비전 73 = 됨 72 + 멈춤 1+ 확보율멈춤 1 + 막힘 0", ["식"], []),
        # 마지막 항 뒤 괄호 덧말은 떼고 읽는다(T09).
        ("A 28 = 기록 28 + 미기록 0 + 안함 0 (다른 칸 2)", [], []),
        ("A 28 = 기록 27 + 미기록 0 + 안함 0 (다른 칸 1)", ["식"], []),
        ("A 28 = 기록 28 + 미기록 0 + 안함 0 (다른 칸 2 + 1)", [], []),
        # 수가 괄호에만 있는 항은 덧말이 아니다 — 그 수를 항 값으로 셈한다(떼면 틀린 수가 지나간다).
        ("B 11 = 기록 11 + 미기록 (3)", ["식"], []),
        ("B 11 = 기록 8 + 미기록 (3)", [], []),
        # `=+`(1430 줄 11 · T05)는 ` + ` 로 읽어 셈하고 꼴로 알린다 — 틀리면 맞지 않는다.
        ("B 11 = 기록 11 =+ 미기록 0; u4 a11", [], ["`=+`"]),
        ("B 11 = 기록 10 =+ 미기록 0; u4 a11", ["식"], []),
        ("B 11 =+ 기록 11 + 미기록 0", [], ["읽지 못했다"]),
        # 손으로 쓴 줄의 항 하나짜리 — ` + ` 가 빠진 꼴로 수가 맞을 때만 꼴로 알린다(1800 줄 26).
        (
            "A 바뀐 꼴 space_drawer 서랍 495 = 이 층 486 + 층 미정 9, "
            "이 층 486 = 표 342 묶음 넘침 144",
            [],
            ["빠진"],
        ),
        ("이 층 486 = 표 342 묶음 넘침 145", [], []),
        ("8장 = 202610200720 8-3 8-9", [], []),
        # 글자 없는 키로 시작하는 손 메모(T08)는 확인 코드를 요구하지 않고 꼴로 알린다.
        ("8-2 CS 빈 원천 행 0 (계획 0; 경로 0; 남은 계획 0)", [], ["메모"]),
        ("8-1 에서 리비전 7→8", [], ["메모"]),
        # 스크립트가 찍는 꼴은 코드가 빠지면 그대로 잡는다.
        ("8-1 S 5/5; E 4/4; R 9; O 2", ["코드"], []),
        ("8-2 원천 못 읽음 실패(IOException)", ["코드"], []),
        ("8-3 4,350 = PKG 1,200 + CHIP 3,150 + ? 0; P 12; M 0", ["코드"], []),
        ("8-4 r12; M 2,190 = 계획 640 + 확정 70 + 빈 1,480", ["코드"], []),
        ("8-5 건너뜀 — 패키지 없음", ["코드"], []),
        ("8-2W 610/1,050; 실패(ValueError)", ["코드"], []),
    ],
)
def test_hand_copy_forms_are_told_apart_from_mismatches(
    line: str, problems: list[str], forms: list[str]
) -> None:
    """사내 리뷰 `202610271800` 처리에서 본 검산기 위험 셋 — 수가 맞는 손 전사 꼴(`3+ x` · `=+` ·
    항 사이 ` + ` 빠짐 · 괄호 덧말 · `8-2 …` 메모)은 맞지 않는 것으로 세지 않는다. `=+` 는 이제
    건너뛰지 않고 셈한다. 꼴은 `forms` 에 따로 남는다."""
    checked = checks.review_transcript([line])

    assert len(checked.problems) == len(problems), checked.problems
    for found, expected in zip(checked.problems, problems, strict=True):
        assert expected in found
    assert len(checked.forms) == len(forms), checked.forms
    for found, expected in zip(checked.forms, forms, strict=True):
        assert expected in found


def test_a_dropped_plus_in_a_coded_line_is_a_form_only_when_the_code_holds() -> None:
    """확인 코드가 있는 줄의 항 사이 ` + ` 가 빠진 식(사내 리뷰 202610271800 줄 61 의 꼴 —
    `확정 n 완료 0`)은 코드가 맞으면 꼴이다. 숫자를 잘못 옮긴 것은 코드와 식이 함께 잡는다."""
    printed = checks.summary_lines(
        [
            "- 8-4 r12 · M 2,190 = 계획 640 + 확정 70 + 완료 0 + 지연 0 + 빈 1,480 + ? 0"
            " · T 0 · Q 0 · D 0"
        ]
    )[2][2:]
    copied = printed.replace(" · ", "; ").replace("확정 70 + 완료 0", "확정 70 완료 0")

    checked = checks.review_transcript([copied])
    assert checked.problems == []
    assert checked.forms == ["줄 1 — 줄 안 식: 항 사이 ` + ` 가 빠진 것으로 읽으면 수가 맞다"]

    slipped = checks.review_transcript([copied.replace("확정 70", "확정 71")])
    assert slipped.problems == [
        "줄 1 — 확인 코드가 맞지 않는다(그 줄의 수를 다시 본다)",
        "줄 1 — 줄 안 검산 식이 서지 않는다",
    ]


def test_every_bare_key_the_script_prints_is_read_as_a_summary_line() -> None:
    """글자 없는 키(`8-2` · `8-4` …)로 찍는 요약 줄은 확인 코드가 빠지면 잡혀야 한다 — 메모로
    읽히면 안 된다. 스크립트의 `_note("8-<수>", …)` 첫 칸과 멈춤 · 요약 실패 · 8-10 머리 꼴을 모두
    지나 본다."""
    source = (PROJECT_ROOT / "scripts" / "inspect_real_data_checks.py").read_text(encoding="utf-8")
    leads: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_note"
            and len(node.args) >= 2
            and isinstance(node.args[0], ast.Constant)
        ):
            continue
        key = str(node.args[0].value)
        if not re.fullmatch(r"8-\d+", key):
            continue
        first = node.args[1]
        if isinstance(first, ast.Constant):
            leads.append(f"{key} {first.value!s}")
        elif isinstance(first, ast.JoinedStr):
            # 채우는 자리(`{len(reqb):,}` · `{mi_count:,}` 같은 것)는 수로 놓는다.
            text = "".join(
                str(part.value) if isinstance(part, ast.Constant) else "0" for part in first.values
            )
            leads.append(f"{key} {text}")
    assert len(leads) >= 15, leads
    leads += [
        *(f"{title} 멈춤 실패(ValueError)" for title in checks._BLOCK_TITLES.values()),
        "8-3 요약 실패(KeyError)",
        "8-1 S - · E - · R - · O -",  # 두 DB 를 다 못 읽은 8-1(`_migration_note`)
        "8-10 활성 5 · 0 아님 2/12 · 합 7",
        "8-10 전부 5 · 모두 0 (12/12)",
        "8-10 C1 3",
    ]
    for lead in leads:
        assert (
            checks.check_transcript([lead])
            and "확인 코드(`#NN`)가 없다" in (checks.check_transcript([lead])[0])
        ), lead


def test_check_summary_prints_forms_after_mismatches_and_keeps_exit_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """수는 맞는 손 전사 꼴만 있으면 종료 코드 0 — 첫 줄 끝에 `꼴 n` 이 붙고 `(꼴)` 줄로 찍힌다."""
    coded = checks.summary_lines(["- 8-9 12 · 포함 1 = 1 + 0 · 뺌 0"])[2][2:]
    transcript = tmp_path / "transcript.md"
    transcript.write_text(
        "\n".join([coded, "B 11 = 기록 11 =+ 미기록 0", "8-2 CS 빈 원천 행 0 (계획 0)"]),
        encoding="utf-8",
    )

    assert checks.main(["--check-summary", str(transcript)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "확인 코드가 있는 줄 1 · 맞지 않는 것 0 · 꼴 2",
        "- (꼴) 줄 2 — 줄 안 식: `=+` 를 ` + ` 로 읽으면 수가 맞다",
        "- (꼴) 줄 3 — `8-` 키로 시작하지만 요약 줄 꼴이 아니라 메모로 읽었다"
        "(확인 코드를 보지 않는다 — 메모는 `8장 메모` 로 시작한다)",
    ]


def _sample_compressed_review() -> list[str]:
    """런북 5장 차례 · `docs/dual_env_workflow.md` 4장 양식대로 쓴 압축본 표본. 8장 줄은 스크립트가
    찍은 그대로(확인 코드째)이고, 늘 옮기는 줄은 판정 · B · A 바로 아래, 나머지는 끝이다.
    지난 리뷰의 꼴(B 대행 표지 `@a` · `@ua` 와 `a<n>`, `탐색` 줄, BigDataQuery 의 `8-5C<i>`)도
    담는다 — 런북은 그 줄을 더 쓰지 않지만 `--check-summary` 는 받은 지난 압축본을 그대로 다시
    센다."""
    eighth = [
        line[2:]
        for line in checks.summary_lines(
            [
                "- 8-1 S 35/35 · E 23/23 · R 12 · O 3",
                "- 8-2W 0/12 · 0.00% · -",
                "- 8-2B 3 = K·CHIP·BUFFER 1 + K·PKG·(PKG) 1 + P·CHIP·? 1 · U 1",
                "- 8-5C1 표본 34일 · 3 · 0 · 0 · 0 · 0 · 0",
                "- 8-10 활성 5 · 0 아님 2/12 · 합 7",
                "- 8-10 C1 3",
                "- 8-10 C8 4",
                "- 8-4 r6 · M 1,020 = 계획 700 + 확정 300 + 완료 0 + 지연 0 + 빈 20 + ? 0"
                " · T 0 · Q 0 · D 0",
            ]
        )
        if line.startswith("- ")
    ]
    return [
        "202610300900 (가); 적용 ok; 관문 ok; 권한 ng 복사함; 발견 1; 사외요청 1; 식별값 없음 확인",
        "권한 템플릿 복사함; 모드 기본",
        "적용먼저 확인 1030",
        "모델 sonnet 1,5",
        "wf TOP 0",
        "B 6 = 기록 4 + 미기록 2; u3 a3; na칸 4; 빈칸 0",
        "B 1)ok@u 2)ok,a3,b0@ua 3)na 시간 없음 4)ng 칸2 다름@u 5)12초@a 6)na 인쇄 못 함@a",
        "A 15 = 기록 14 + 미기록 1 + 안함 0; ng a7 TimeoutError(PageUp)",
        *eighth[1:7],
        "6-3a 사본 1030 0910; 리비전 54 = 됨 52 + 멈춤 2 + 확보율멈춤 0 + 막힘 0 + 읽지못함 0;"
        " 겹친키 0; 최신공식Density ok",
        "탐색 1; 1) Buffer 표기 2종",
        "발견 1) 멈춘 리비전 둘; 증상 계산 멈춤; 재현 DEMO_ 두 행, 표기만 다름; 관측 꼴 2종, 5행;"
        " 제안 모름",
        "사외요청 1) 6-3 b 시간 상한",
        "7-8 ok",
        "7장요청 9 = 했음 8 + 안함 1; 안함 4) 시간",
        "데이터변화 리비전 +1; 호기 0; 사내커밋 0; 임시수정 0; 남은사본 0",
        "6-3 b cold 12.3초; c 17/17; 8501 ok",
        "8장 =202610200720 8-3 8-9",
        eighth[0],
        eighth[7],
    ]


def _recount_b(items: str) -> tuple[int, int, int, int]:
    """B 항목 줄에서 N · n · u · a 를 다시 센다(런북 5장 「B 세는 법」) — 사외가 하는 셈."""
    entries = re.findall(r"(\d+)\)(\S.*?)(?=\s\d+\)|$)", items.removeprefix("B "))
    values = [value for _, value in entries]
    marks = [value.rsplit("@", 1)[1] if "@" in value else "" for value in values]
    recorded = sum(not value.startswith("na") for value in values)
    return (
        len(values),
        recorded,
        sum("u" in mark for mark in marks),
        sum("a" in mark for mark in marks),
    )


def test_a_compressed_review_in_the_template_form_checks_clean() -> None:
    """양식대로 쓴 압축본은 `--check-summary` 에 맞지 않는 것이 없다 — 8장 줄의 확인 코드와 8-10 줄
    수, 손으로 쓴 줄(B · A · 6-3a · 7장요청)의 합계 식을 다시 센다. 손으로 쓴 식이 틀리거나 8장
    줄의 확인 코드가 빠지면 그 줄 번호가 나온다. B 셈 줄의 수는 항목 줄의 표지로 다시 셀 수 있다."""
    review = _sample_compressed_review()
    assert checks.check_transcript(review) == []

    count_line = review.index("B 6 = 기록 4 + 미기록 2; u3 a3; na칸 4; 빈칸 0")
    assert _recount_b(review[count_line + 1]) == (6, 4, 3, 3)

    slipped = [*review]
    slipped[count_line] = slipped[count_line].replace("미기록 2", "미기록 1")
    assert checks.check_transcript(slipped) == [
        f"줄 {count_line + 1} — 줄 안 검산 식이 서지 않는다"
    ]
    revisions = next(n for n, line in enumerate(review) if line.startswith("6-3a "))
    slipped = [*review]
    slipped[revisions] = slipped[revisions].replace("멈춤 2", "멈춤 1")
    assert checks.check_transcript(slipped) == [f"줄 {revisions + 1} — 줄 안 검산 식이 서지 않는다"]

    census = next(n for n, line in enumerate(review) if line.startswith("8-10 C1 "))
    uncoded = [*review]
    uncoded[census] = uncoded[census].rsplit(" #", 1)[0]
    assert checks.check_transcript(uncoded) == [
        f"줄 {census + 1} — 8장 요약 줄인데 확인 코드(`#NN`)가 없다"
    ]


@pytest.mark.parametrize("line", ["모델 sonnet 1,5", "모델 sonnet 1, 5", "모델 sonnet 5"])
def test_the_model_line_passes_the_transcript_check_as_it_is(line: str) -> None:
    """런북 0-2 · 5장 차례 3 — Opus 구간을 Sonnet 으로 했을 때 압축본에 적는
    `모델 sonnet <구간 번호>` 는 식도 확인 코드도 없는 줄이라 `--check-summary` 가 맞지 않는
    것으로도 꼴로도 세지 않는다."""
    checked = checks.review_transcript(["202611030900 (가); 적용 ok; 관문 ok", line])
    assert checked.problems == []
    assert checked.forms == []


@pytest.mark.parametrize("separator", [" · ", "; ", ";", ", "])
def test_the_screen_drawer_line_checks_its_own_sums_in_a_transcript(separator: str) -> None:
    """화면 확인 `space_drawer` 줄은 손으로 옮긴 압축본의 A 칸에 그대로 실린다 — 그 줄 안의
    `서랍 M = 이 층 a + 층 미정 f` 와 묶음 설명 식 `이 층 a = 표 N + 묶음 넘침 e` 를
    `--check-summary` 가 다시 셈한다(TODO 「다음 배포 — 화면 확인 항목」 의 기대 꼴). 칸 가름을 바꿔
    쓰거나 천 단위 쉼표를 넣어도 맞는 줄은 통과하고 수 하나를 잘못 옮긴 줄은 걸린다."""
    tail = " · 칩 7개 오름차순 위반 0 · 검색 됨(2/7대) · 빈 알림 있음 · Esc 지움"
    plain = check_deploy_screens.summarize_drawer_counts(6, 160.0, 549, 389, 0, 0) + tail
    bundled = check_deploy_screens.summarize_drawer_counts(2, 1340.0, 1549, 200, 12, 3) + tail
    assert "이 층 1349대 = 표 1340대 + 묶음 넘침 9대" in bundled
    for line, slip in (
        (plain, ("이 층 160대", "이 층 150대")),
        (bundled, ("서랍 1549대", "서랍 1,594대")),
        (bundled, ("묶음 넘침 9대", "묶음 넘침 8대")),
    ):
        typed = f"A ok space_drawer {line.replace(' · ', separator)}"
        assert checks.check_transcript([typed]) == [], separator
        assert checks.check_transcript([typed.replace("1549", "1,549")]) == [], separator
        assert checks.check_transcript([typed.replace(*slip)]) == [
            "줄 1 — 줄 안 검산 식이 서지 않는다"
        ], (separator, slip)


def test_summary_lines_copied_with_keyboard_separators_still_check() -> None:
    """손으로 옮기며 칸 가름 ` · ` 을 `;` 나 `, ` 로, 갈래 이름 안의 `·` 을 `.` 으로 바꿔 써도 확인
    코드 · 줄 안 식 · 8-10 머리와 수 줄이 그대로 맞는다(런북 5장 · 8-6). 바꿔 쓴 줄에서도 숫자 한
    자리는 잡힌다."""
    review = _sample_compressed_review()
    for separator in ("; ", ";", ", "):
        typed = [
            line.replace(" · ", separator).replace("·", ".") if re.match(r"8-\d", line) else line
            for line in review
        ]
        assert typed != review
        assert checks.check_transcript(typed) == [], separator
        head = next(n for n, line in enumerate(typed) if line.startswith("8-10 활성"))
        slipped = [*typed]
        slipped[head] = slipped[head].replace("합 7", "합 8")
        assert checks.check_transcript(slipped), separator


def _compressed_template() -> list[str]:
    """`docs/dual_env_workflow.md` 4장 압축본 양식 코드블록의 줄."""
    text = DUAL_ENV.read_text(encoding="utf-8")
    section = text[text.index("### 양식") :]
    block = section[section.index("```text\n") + len("```text\n") :]
    return [line for line in block[: block.index("```")].splitlines() if line.strip()]


def _runbook_line_keys() -> list[list[str]]:
    """런북 5장 「압축본 줄 — 이 차례로」 의 번호마다 줄 앞 백틱 키."""
    text = RUNBOOK.read_text(encoding="utf-8")
    section = text[text.index("**압축본 줄 — 이 차례로**") : text.index("**B 세는 법**")]
    items = re.findall(r"^(\d+)\. ((?:`[^`]+`(?: · )?)+)", section, re.MULTILINE)
    assert [int(number) for number, _ in items] == list(range(1, len(items) + 1))
    return [re.findall(r"`([^`]+)`", keys) for _, keys in items]


def test_the_compressed_review_template_follows_the_runbook_order() -> None:
    """적는 꼴의 정본은 런북 5장이고 dual_env 4장은 양식만 둔다 — 양식의 줄은 런북 번호의 키로
    시작하고 그 차례를 지키며 번호를 모두 덮는다. 결정 근거 줄의 키는 런북 8-6 「늘 옮기는 줄」 과
    같다."""
    keys = _runbook_line_keys()
    positions = []
    for line in _compressed_template():
        found = [
            index
            for index, item in enumerate(keys)
            if any(line == key or line.startswith(f"{key} ") for key in item)
        ]
        assert len(found) == 1, line
        positions.append(found[0])
    assert positions == sorted(positions), positions
    assert set(positions) == set(range(len(keys)))
    assert next(item for item in keys if "8-2L" in item) == _carried_keys()


def test_a_block_that_stops_is_named_in_the_summary(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> list[str]:
        raise RuntimeError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, "check_reqb", broken)

    code, output = _run(capsys, "--only", "env,reqb", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    assert "- 8-3 멈춤 실패(RuntimeError)" in _uncoded(_summary(output))


def test_an_interrupted_run_still_prints_the_summary_so_far(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`Ctrl+C` 로 멈춰도 멈춤 줄 뒤에 잰 데까지의 요약이 「(중단 — 여기까지)」 와 함께
    남는다 — 사외로 가는 것은 이 요약뿐이다. 센서스는 그 줄까지 센 수를 남긴다."""
    calls = {"n": 0}
    measure = checks.CensusItem.measure

    def stop_after_three(
        self: checks.CensusItem, session: checks.Session, scope: checks.CensusScope
    ) -> checks.CensusRow:
        calls["n"] += 1
        if calls["n"] > 3:
            raise KeyboardInterrupt
        return measure(self, session, scope)

    monkeypatch.setattr(checks.CensusItem, "measure", stop_after_three)
    target = tmp_path / "out.md"
    argv = ["--database", str(simulation_db), "--equipment-database", str(equipment_db)]

    with pytest.raises(KeyboardInterrupt):
        checks.main(["--only", "env,census", *argv, "--output", str(target)])

    written = target.read_text(encoding="utf-8")
    stop = written.index("- `8-10` 블록이 멈췄다 — 중단(KeyboardInterrupt)")
    assert stop < written.index(checks.SUMMARY_HEADING)
    summary = _summary(written)
    assert summary[0] == "(중단 — 여기까지)"
    bare = _uncoded(summary[1:])
    assert bare[0].startswith("- 8-1 S ")
    assert bare[1:] == ["- 8-10 C11 중단 잰 3/12", "- 8-10 멈춤 중단"]
    assert written.strip() in capsys.readouterr().out


def test_a_copy_before_equipment_0031_is_named_as_such_and_skips_the_official_read(
    tmp_path: Path,
) -> None:
    """검토 F19 — 0027 뒤 0031 전 사본은 「0027 전」 이 아니라 「설비 0031 전」 으로 적고 리비전
    투영(배치 차이 셈 칸)을 부르지 않는다."""
    path = tmp_path / "equipment_availability.duckdb"
    _database_before(path, 29)
    with duckdb.connect(str(path), read_only=True) as connection:
        found = checks._read_official_equipment(connection)
    assert isinstance(found, str) and found.startswith("설비 0031 전")
    assert "0027 전" not in found


def test_the_equipment_block_counts_hypothetical_layout_rows_and_old_code_traces(
    simulation_db: Path,
    equipment_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """설비 시나리오 2단계 S4 — 8-4 이관 확인 표에 「가정 배치 차이」(ACTIVE 시나리오 최신의 저장된
    행: 시나리오 / 호기 / 요소 / 이름표)·「배치 옛 코드 흔적」 줄, 요약 8-4s 끝에 `Y{호기 행}`. 0031
    직후는 0 이고, 가정 시나리오에서 호기 하나를 옮겨 저장하면 시나리오 1 · 호기 1 · `Y1`. 값·이름은
    찍지 않는다."""
    copied = tmp_path / "equipment_availability.duckdb"
    shutil.copyfile(equipment_db, copied)
    before = _summary_keys(capsys, simulation_db, copied)
    assert _uncoded([before["8-4s"]])[0].endswith(" · Y0")

    repository = DuckDBEquipmentRepository(copied)
    clone = repository.clone_equipment_scenario(
        repository.list_equipment_scenarios()[0].latest_schedule_revision_id or "",
        name="가정",
        created_by=None,
    )
    mine = repository.load_merged_snapshot(
        repository.latest_revision_id() or "", clone.latest_schedule_revision_id
    )
    assert mine.schedule is not None
    equipment = mine.equipment.copy()
    moved = equipment["설비명"].eq(f"{SENTINEL}EQ-Q")
    for column, value in (("X좌표", 77.0), ("Y좌표", 5.0), ("Xsize", 4.0), ("Ysize", 3.0)):
        equipment.loc[moved, column] = value
    repository.save_equipment(
        EquipmentSaveRequest(
            baseline=mine.baseline,
            equipment=equipment,
            downtime=mine.downtime,
            equipment_scenario_id=clone.equipment_scenario_id,
            base_common_revision_id=mine.revision.revision_id,
            base_schedule_revision_id=mine.schedule.schedule_revision_id,
        )
    )
    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(copied),
    )

    assert code == 0
    _assert_no_leak(output)
    assert (
        "| 가정 배치 차이(0031 — ACTIVE 시나리오 최신의 저장된 행): 시나리오 / 호기 / 요소 / "
        in output
    )
    assert "| 1 / 1 / 0 / 0 |" in output
    trace_row = (
        "| **배치 옛 코드 흔적(차이가 있는 리비전 뒤 지문 없이 저장된 리비전)** — 0 이어야 함 |"
    )
    assert f"{trace_row} 0 |" in output
    line = next(item for item in _summary(output) if item.startswith("- 8-4s "))
    assert _uncoded([line])[0].endswith(" · Y1")
    assert checks.check_transcript([line]) == []

    # 0031 을 모르는 옛 판이 차이 있는 리비전 뒤에 저장하면(지문 NULL) 흔적 수가 찍힌다(S4 리뷰 —
    # 라벨만 보던 시험은 0 을 박아 넣어도 통과했다). 그 최신에는 저장된 차이가 없다.
    with duckdb.connect(str(copied)) as connection:
        connection.execute(
            "INSERT INTO equipment_ops.equipment_schedule_revision (schedule_revision_id, "
            "equipment_scenario_id, revision_no, origin) VALUES ('old-code', ?, 9, 'save')",
            [clone.equipment_scenario_id],
        )
    code, output = _run(
        capsys,
        "--only",
        "equipment",
        "--database",
        str(simulation_db),
        "--equipment-database",
        str(copied),
    )

    assert code == 0
    _assert_no_leak(output)
    assert f"{trace_row} 1 |" in output
    assert "| 0 / 0 / 0 / 0 |" in output


def test_an_old_summary_line_without_the_layout_cell_still_checks() -> None:
    """검토 F19 — 0031 앞 판이 찍은 `Y` 없는 8-4s 줄도 `--check-summary` 가 받는다(수만 셈한다)."""
    body = "- 8-4s S1 · L1/1 · O v1→r1 · X0 · U0 · G0"
    line = f"{body} #{checks.summary_code(body)}"
    assert checks.check_transcript([line]) == []


# ---------------------------------------------------------------------------------- 8-11 grid


def _grid_rows(output: str) -> dict[str, list[str]]:
    """8-11 표의 줄 — 표 이름(RQ) → 나머지 칸."""
    section = output[output.index("### 8-11.") : output.index(checks.SUMMARY_HEADING)]
    rows: dict[str, list[str]] = {}
    for line in section.splitlines():
        found = re.match(r"^\| [^|]*\(`(RQ_\w+)`\) \|(.*)\|$", line)
        if found is not None:
            rows[found.group(1)] = [cell.strip() for cell in found.group(2).split("|")]
    return rows


def _page_grid_sources() -> dict[str, tuple[tuple[str, ...], str | None, tuple[str, str] | None]]:
    """기준 정보 화면이 편집 표 아홉에 쓰는 (분류 칸, 값 칸, 설비대수 구분) — 화면 스크립트
    (streamlit)를 돌리지 않고 소스의 리터럴에서 읽는다."""
    from capa_simulation.services.capacity_reference_editor import PERFORMANCE_EDITOR_DIMENSIONS
    from capa_simulation.services.equipment_count import EQUIPMENT_DIMENSIONS

    source = (PROJECT_ROOT / "app_pages" / "reference_data.py").read_text(encoding="utf-8")
    lists: dict[str, list[str]] = {
        "PERFORMANCE_EDITOR_DIMENSIONS": list(PERFORMANCE_EDITOR_DIMENSIONS),
        "EQUIPMENT_DIMENSIONS": list(EQUIPMENT_DIMENSIONS),
    }
    sources: dict[str, tuple[str, str | None]] = {}
    equipment: dict[str, tuple[str, str]] = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.endswith("_DIMENSIONS") and isinstance(node.value, ast.List):
                lists[name] = ast.literal_eval(node.value)
            elif name == "EQUIPMENT_EDITORS":
                equipment = {row[0]: (row[1], row[2]) for row in ast.literal_eval(node.value)}
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "TABLE_SOURCES"
            and isinstance(node.value, ast.Dict)
        ):
            for key, value in zip(node.value.keys, node.value.values, strict=True):
                assert key is not None and isinstance(value, ast.Tuple)
                dims_node, column_node, _tab_node = value.elts
                assert isinstance(dims_node, ast.Name)
                sources[ast.literal_eval(key)] = (dims_node.id, ast.literal_eval(column_node))
    found: dict[str, tuple[tuple[str, ...], str | None, tuple[str, str] | None]] = {
        table: (tuple(lists[dims]), column, None) for table, (dims, column) in sources.items()
    }
    for table, (category, count_column) in equipment.items():
        found[table] = (
            tuple(lists["EQUIPMENT_DIMENSIONS"]),
            count_column,
            (category, count_column),
        )
    return found


def test_the_grid_tables_mirror_the_reference_screen() -> None:
    """8-11 은 화면 모듈(streamlit)을 부르지 않고 규격을 옮겨 둔다 — 표 차례 · 상한 · 값 형식은
    `reference_grid` 와, 분류 칸 · 값 칸 · 설비대수 구분은 기준 정보 화면과 같아야 한다."""
    from capa_simulation.components import reference_grid
    from capa_simulation.reference_grid_keys import EDIT_TABLES

    assert [spec.table for spec in checks.GRID_TABLES] == list(EDIT_TABLES)
    assert (checks.GRID_CAP_CELLS, checks.GRID_CAP_BYTES, checks.GRID_CAP_ROWS) == (
        reference_grid.CAP_CELLS,
        reference_grid.CAP_BYTES,
        reference_grid.CAP_ROWS,
    )
    assert {spec.table: spec.fmt for spec in checks.GRID_TABLES} == dict(
        reference_grid.GRID_FORMATS
    )
    assert {
        spec.table: (spec.dimensions, spec.value_column, spec.equipment)
        for spec in checks.GRID_TABLES
    } == _page_grid_sources()


def test_the_grid_sizes_match_the_screen_path_whatever_the_row_order(
    simulation_db: Path, tmp_path: Path
) -> None:
    """스크립트는 원천 그대로의 프레임을 표시순서 없이 펴지만, 줄 · 달 수와 본문 바이트는 화면
    길(저장소가 읽은 활성 리비전 · 공용 표시순서를 입힌 양식 · `reference_grid.grid_spec`)과 같다 —
    본문은 줄마다 고정 폭 코드와 RLE 라 줄 차례와 상관없다."""
    from capa_simulation.components import reference_grid
    from capa_simulation.reference_grid_keys import DATASETS
    from capa_simulation.services.capacity_reference_editor import build_reference_edit_table
    from capa_simulation.services.display_order import apply_display_order
    from capa_simulation.services.display_order_scopes import (
        PAGE_REFERENCE,
        TAB_EQUIPMENT_COUNT,
        TAB_LOT_RATIO,
        TAB_RUN_DAY,
        TAB_RUN_RATE,
        TAB_UPEH,
        TAB_VITAL,
        TAB_WF_RATIO,
    )
    from capa_simulation.services.edit_grid_payload import build_base
    from capa_simulation.services.equipment_count import equipment_count_to_edit_table
    from capa_simulation.services.month_filter import available_month_range, filter_month_range

    tabs = {
        "RQ_UPEH": TAB_UPEH,
        "RQ_RUN_RATE": TAB_RUN_RATE,
        "RQ_VITAL": TAB_VITAL,
        "RQ_RUN_DAY": TAB_RUN_DAY,
        "RQ_LOT_RATIO": TAB_LOT_RATIO,
        "RQ_WF_RATIO": TAB_WF_RATIO,
    }
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(path), read_only=True) as connection:
        (revision_id,) = connection.execute(
            "SELECT active_revision_id FROM app_meta.scenario"
        ).fetchone() or ("",)
        tallies = [checks.GridTally(spec) for spec in checks.GRID_TABLES]
        assert checks._measure_grid_revision(connection, str(revision_id), tallies) is None
    tables = DuckDBScenarioRepository(path).load_revision(str(revision_id)).tables
    order = tables["RQ_DISPLAY_ORDER"]
    start, end = available_month_range(tables["RQ_UPEH"], "RQ_UPEH")
    for tally in tallies:
        spec = tally.spec
        sliced = filter_month_range(tables[spec.table], start, end, spec.table)
        if spec.equipment is not None:
            screen = apply_display_order(
                equipment_count_to_edit_table(sliced, *spec.equipment),
                order,
                PAGE_REFERENCE,
                TAB_EQUIPMENT_COUNT,
            )
        else:
            screen = build_reference_edit_table(
                sliced,
                table_name=spec.table,
                dimensions=list(spec.dimensions),
                value_column=spec.value_column,
                display_order=order,
                page=PAGE_REFERENCE,
                tab=tabs[spec.table],
            )
        grid = reference_grid.grid_spec(spec.table, DATASETS[spec.table], screen, spec.dimensions)
        (size,) = tally.sizes
        assert (size.rows, size.months, size.body_bytes) == (
            len(screen),
            len(grid.value_columns),
            build_base(screen, grid, None).size,
        ), spec.table
        assert size.rows and size.months, spec.table


def test_the_grid_block_sizes_each_edit_table_without_names(
    simulation_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """8-11 — 편집 표 아홉의 줄 · 달 · 칸 수와 본문 바이트를 큰 표 상한에 견준다. 읽기만 하고 이름 ·
    값은 찍지 않는다. 내장 시드는 상한에 한참 못 미친다."""
    before = _md5(simulation_db)

    code, output = _run(capsys, "--only", "grid", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    assert _md5(simulation_db) == before
    assert "### 8-11. 기준 정보 편집 표 크기 — 큰 표 상한 대비 (`grid`)" in output
    assert "- 본 리비전 1 — 시나리오마다 활성 리비전과 공식버전 대상" in output
    rows = _grid_rows(output)
    assert list(rows) == [spec.table for spec in checks.GRID_TABLES]
    for table, cells in rows.items():
        measured, row_count, months, cell_count, *_rest, over_cells, over_bytes, failed = cells
        assert measured == "1", table
        assert int(cell_count.replace(",", "")) == int(row_count) * int(months), table
        assert (over_cells, over_bytes, failed) == ("0", "0", "0"), table
    summary = _uncoded(_summary(output))
    assert len(summary) == 1
    assert re.fullmatch(
        GRID_SUMMARY_IN_RANGE,
        summary[0],
    ), summary[0]
    assert checks.check_transcript(_summary(output)) == []


def test_the_grid_summary_counts_tables_over_either_cap(
    simulation_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """칸이 상한을 넘는 표는 본문을 짓지 않고(앱과 같다) `칸 넘음`, 칸은 안인데 본문이 넘는 표는
    `본문 넘음` 이다 — 둘은 겹치지 않아 요약의 `걸림 = 칸 + 본문` 이 선다. 내장 시드의 편집 표는
    UPEH · 효율 · 여유율 · 측정률 둘이 72칸, 설비대수 셋 · 일수가 36칸이다(샘플 관측)."""
    monkeypatch.setattr(checks, "GRID_CAP_CELLS", 50)
    monkeypatch.setattr(checks, "GRID_CAP_BYTES", 1)

    code, output = _run(capsys, "--only", "grid", "--database", str(simulation_db))

    assert code == 0
    rows = _grid_rows(output)
    wide = {"RQ_UPEH", "RQ_RUN_RATE", "RQ_VITAL", "RQ_LOT_RATIO", "RQ_WF_RATIO"}
    for table, cells in rows.items():
        body, over_cells, over_bytes = cells[5], cells[7], cells[8]
        if table in wide:
            assert (body, over_cells, over_bytes) == ("-", "1", "0"), table
        else:
            assert body != "-" and (over_cells, over_bytes) == ("0", "1"), table
    (line,) = _uncoded(_summary(output))
    assert line.startswith("- 8-11 활성 1 · 걸림 9 = 칸 5 + 본문 4 · 칸 72 UPEH 144.0% · 본문 ")
    assert checks.check_transcript(_summary(output)) == []
    typed = _summary(output)[0].replace("칸 5", "칸 6")
    assert checks.check_transcript([typed]) != []


def test_a_grid_table_that_stops_or_a_revision_without_upeh_is_counted_by_kind(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """양식을 펴다 멈춘 표는 그 표의 `실패` 칸에 종류만, 기간(UPEH 첫 달 ~ 끝 달)을 정하지 못한
    리비전은 건너뛴 수와 종류만 적는다 — 오류 문구(식별값이 실린다)는 찍지 않는다."""

    def broken(*_args: object, **_kwargs: object) -> pd.DataFrame:
        raise ValueError(f"{SENTINEL} 문구")

    monkeypatch.setattr(checks, "build_reference_edit_table", broken)
    code, output = _run(capsys, "--only", "grid", "--database", str(simulation_db))

    assert code == 0
    _assert_no_leak(output)
    rows = _grid_rows(output)
    for table, cells in rows.items():
        expected = "0" if table.startswith("RQ_EQP_") else "1 ValueError"
        assert cells[-1] == expected, table
    (line,) = _uncoded(_summary(output))
    assert line.endswith(" · 실패 6"), line
    monkeypatch.undo()

    empty = tmp_path / "capa_simulation.duckdb"
    empty.write_bytes(simulation_db.read_bytes())
    with duckdb.connect(str(empty)) as connection:
        connection.execute("DELETE FROM rev_data.rq_upeh")
    code, output = _run(capsys, "--only", "grid", "--database", str(empty))

    assert code == 0
    assert "- 기간을 정하지 못해 건너뛴 리비전 1 — 1 ValueError" in output
    assert _uncoded(_summary(output)) == [
        "- 8-11 활성 1 · 걸림 0 = 칸 0 + 본문 0 · 칸 - · 본문 - · 건너뜀 1"
    ]
    assert checks.check_transcript(_summary(output)) == []


def test_the_runbook_lists_every_block_and_its_summary_key() -> None:
    """런북 8장 머리 표 · 블록 절 · 8-6 범례가 스크립트의 블록과 같다 — 블록을 더하면 셋을 함께
    고친다(AGENTS 10-1)."""
    runbook = RUNBOOK.read_text(encoding="utf-8")
    head = runbook[runbook.index("## 8. 실데이터 확인") : runbook.index("### 8-0.")]
    listed = dict(re.findall(r"^\| (8-\d+) \| `(\w+)` \|", head, re.MULTILINE))
    assert listed == {title: name for name, title in checks._BLOCK_TITLES.items()}
    for name, title in checks._BLOCK_TITLES.items():
        assert f"### {title}. `{name}` — " in runbook, name
    legend = runbook[runbook.index("**전송용 요약 범례**") : runbook.index("**확인 코드와")]
    keys = re.findall(r"^\| `([^`]+)` \|", legend, re.MULTILINE)
    assert "8-11" in keys and "8-10" in keys
    assert {"8-12", "8-12K", "8-12D", "8-12R", "8-12S", "8-12L"} <= set(keys)
    assert {"8-2L", "8-2C", "8-2C2"} <= set(keys)


# ---------------------------------------------------------------------------------- 8-12 blank
#
# 사내 리뷰 202611041000 발견 1 — S27 r1 이 2026-11-01 고침(빠질 경로의 빈 칸) 뒤에도 `RQ_RUN_RATE`
# 빈 값(키 · 경로 수는 그 리뷰 전문)으로 멈췄고 8-10 `C9` 와는 다른 수였다. 두 수는 다른 칸을
# 센다 — `C9` 는 붙은 경로가 모두 빠지는 칸(이제 멈추지 않는다), 키 · 경로는 남는 경로에 붙은
# 칸이다. 그 칸이 왜 비었는지는 값 없이 꼴로 재야 사외가 가른다.


def _rate_cells(path: Path) -> pd.DataFrame:
    """합성 표본 `RQ_RUN_RATE` 의 키 — 달 · 공정 차례. 찍지 않고 심는 자리를 고르는 데만 쓴다."""
    with duckdb.connect(str(path), read_only=True) as connection:
        return connection.execute(
            'SELECT "생산계획년월", "공정", "양산구분" FROM rev_data.rq_run_rate '
            'ORDER BY "생산계획년월", "공정", "양산구분"'
        ).fetch_df()


def _blank_rate(connection: duckdb.DuckDBPyConnection, month: int, process: str) -> None:
    connection.execute(
        'UPDATE rev_data.rq_run_rate SET "CAPA_RUN_RATE" = NULL '
        'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'양산\'',
        [month, process],
    )


def _raw_filter(month: int, process: str) -> str:
    return (
        f'"생산계획년월" = {month} AND "공정" = \'{process}\' AND upper(trim("CS")) <> \'ER\' '
        'AND "CAPA_RUN_RATE" IS NOT NULL'
    )


def _plant_blank_stop(path: Path) -> None:
    """빈 효율 네 꼴(원천 형제)과 빠질 경로만 붙은 칸 · 안 붙은 칸을 심는다.

    달 M0 의 세 공정과 달 M1 의 첫 공정이 남는 경로의 빈 칸이다 — 원천 형제가 모두 빈 값 · 0 과 빈
    값 · 실값 그대로 · 행 없음. 달 M2 의 첫 공정은 Main UPEH 0 으로 경로가 빠진다(`C9`). 안 붙는
    칸은 그 공정 이름이 경로에 없다. 첫 공정의 달 M0 은 경로 행(`RQ_REQB`)까지 지워 부하가 닿지
    않는다.
    """
    keys = _rate_cells(path)
    months = sorted(keys["생산계획년월"].unique().tolist())
    processes = sorted(keys["공정"].unique().tolist())
    first, second, third = processes
    with duckdb.connect(str(path)) as connection:
        for month, process in (
            (months[0], first),
            (months[0], second),
            (months[0], third),
            (months[1], first),
            (months[2], first),
        ):
            _blank_rate(connection, int(month), process)
        connection.execute(
            'UPDATE rev_data.rq_upeh SET "UPEH" = 0, "Area_Name" = \'Main\' '
            'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'양산\'',
            [int(months[2]), first],
        )
        connection.execute(
            'DELETE FROM rev_data.rq_reqb WHERE "생산계획년월" = ? AND "공정" = ? '
            "AND \"양산구분\" = '양산'",
            [int(months[0]), first],
        )
        connection.execute(
            "INSERT INTO rev_data.rq_run_rate SELECT * REPLACE ("
            '"공정" || \'-NOROUTE\' AS "공정", NULL AS "CAPA_RUN_RATE", '
            "source_row_no + 100000 AS source_row_no) FROM rev_data.rq_run_rate "
            'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'ER\'',
            [int(months[0]), first],
        )
        # 원천 — 첫 공정은 모두 빈 값, 둘째는 빈 값 행 + 0 형제, 셋째는 그대로, 달 M1 은 행 없음.
        connection.execute(
            f'UPDATE raw_data.core_data SET "CAPA_RUN_RATE" = NULL '
            f"WHERE {_raw_filter(int(months[0]), first)}"
        )
        connection.execute(
            'INSERT INTO raw_data.core_data SELECT * REPLACE (0.0 AS "CAPA_RUN_RATE", '
            "source_row_no + 100000 AS source_row_no, row_hash || '-Z' AS row_hash) "
            f"FROM raw_data.core_data WHERE {_raw_filter(int(months[0]), second)}"
        )
        connection.execute(
            'UPDATE raw_data.core_data SET "CAPA_RUN_RATE" = NULL '
            f'WHERE {_raw_filter(int(months[0]), second)} AND "CAPA_RUN_RATE" <> 0'
        )
        connection.execute(
            f"DELETE FROM raw_data.core_data WHERE {_raw_filter(int(months[1]), first)}"
        )


@pytest.fixture
def blank_stop_db(simulation_db: Path, tmp_path: Path) -> Path:
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    _plant_blank_stop(path)
    return path


def _plant_route_fold(path: Path) -> None:
    """`RQ_REQB` 첫 행을 공정 끝 공백만 다르게 한 줄 더 심는다 — 계산이 앞 행으로 접는 `C8`
    한 행."""
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO rev_data.rq_reqb SELECT * REPLACE ("
            '"공정" || \' \' AS "공정", source_row_no + 200000 AS source_row_no) '
            "FROM rev_data.rq_reqb WHERE rowid = (SELECT min(rowid) FROM rev_data.rq_reqb)"
        )


def _census_and_blank(capsys: pytest.CaptureFixture[str], database: Path) -> tuple[int, str]:
    return _run(capsys, "--only", "census,blank", "--database", str(database))


def test_a_copy_before_the_custom_column_counts_the_hand_sql_like_the_migrated_copy(
    blank_stop_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """0039 전 사본에서 CUSTOM 조건을 뺀 손 SQL(8-10 `C8` 접기 · `C9` 측정률 조인 · 8-12
    목록)도 0039 뒤 사본과 같은 수를 낸다 — 0 이 아닌 칸이 있는 사본으로 견준다(시드 사본은 셋 다
    0 이라 빼고 맞댄 길이 「멈추지 않음」 만 보인다). 다른 것은 블록 앞 `사본 0039 전` 한
    줄뿐이다."""
    _plant_route_fold(blank_stop_db)
    (tmp_path / "before").mkdir()
    before = database_before_custom(blank_stop_db, tmp_path / "before" / "capa_simulation.duckdb")

    code, old = _census_and_blank(capsys, before)
    _, new = _census_and_blank(capsys, blank_stop_db)

    assert code == 0
    for output in (old, new):
        assert _census_row(output, "fold") == "1 / 1 리비전 | 행 1 |"
        assert _census_row(output, "blank") == "1 / 1 리비전 | 칸 1 |"
        assert "- 8-12 전부 1 · 걸림 1" in _uncoded(_summary(output))
    old_lines = _without_timings(old)
    [at] = [index for index, line in enumerate(old_lines) if line.startswith("- 사본 0039 전 ")]
    assert old_lines[at + 1] == ""
    assert [*old_lines[:at], *old_lines[at + 2 :]] == _without_timings(new)


def test_a_copy_marked_after_the_custom_migration_stops_the_hand_sql_too(
    blank_stop_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """손 SQL 의 CUSTOM 조건도 리비전 표 채우기와 같이 마이그레이션 번호로만 가른다 — 0039 를
    건 것으로 적힌 사본에 칸이 없으면 `C8` · `C9` · 8-12 가 CUSTOM 없이 센 수를 말없이 내지 않고
    실패로 드러난다. `사본 0039 전` 한 줄도 없다."""
    _plant_route_fold(blank_stop_db)
    (tmp_path / "marked").mkdir()
    marked = database_marked_after_custom(
        blank_stop_db, tmp_path / "marked" / "capa_simulation.duckdb"
    )

    code, output = _census_and_blank(capsys, marked)

    assert code == 0
    _assert_no_leak(output)
    assert "사본 0039 전" not in output
    for key in ("fold", "blank"):
        assert _census_row(output, key) == "- | 실패(BinderException) |"
    assert "- 8-12 리비전 목록 실패(BinderException)" in _uncoded(_summary(output))


def _plant_two_part_drops(path: Path) -> None:
    """양산 제품(합성 표본에 하나)을 리비전 표 여덟에서 두 부품으로 가르고, 첫 달 첫 공정의
    `RQ_RUN_RATE` 를 비운 뒤 그 칸에 붙은 경로를 부품마다 다른 측정률로 뺀다 — 부품 A 는 Lot 측정률
    음수, 부품 B 는 WF 측정률 음수. 그 칸에 붙은 경로는 그 제품의 두 부품뿐이다."""
    with duckdb.connect(str(path)) as connection:
        [(product,)] = connection.execute(
            'SELECT DISTINCT "제품정보" FROM rev_data.rq_upeh WHERE "양산구분" = \'양산\''
        ).fetchall()
        for logical in custom_keyed_tables():
            table = REVISION_TABLES[logical]
            connection.execute(
                f'UPDATE rev_data.{table} SET "CUSTOM" = ? WHERE "제품정보" = ?', [PART_A, product]
            )
            connection.execute(
                f'INSERT INTO rev_data.{table} SELECT * REPLACE (? AS "CUSTOM", '
                f"source_row_no + 300000 AS source_row_no) FROM rev_data.{table} "
                'WHERE "제품정보" = ?',
                [PART_B, product],
            )
        cell = connection.execute(
            'SELECT "생산계획년월", "공정" FROM rev_data.rq_upeh WHERE "제품정보" = ? '
            "AND upper(trim(\"소요기준\")) NOT IN ('BOX', 'PCB') ORDER BY 1, 2 LIMIT 1",
            [product],
        ).fetchone()
        assert cell is not None
        month, process = cell
        connection.execute(
            'UPDATE rev_data.rq_run_rate SET "CAPA_RUN_RATE" = NULL WHERE "생산계획년월" = ? '
            'AND "공정" = ? AND "양산구분" = \'양산\'',
            [month, process],
        )
        for table, column, part in (
            ("rq_lot_ratio", "Lot 측정률", PART_A),
            ("rq_wf_ratio", "WF측정률", PART_B),
        ):
            connection.execute(
                f'UPDATE rev_data.{table} SET "{column}" = -1 WHERE "생산계획년월" = ? '
                'AND "공정" = ? AND "제품정보" = ? AND "CUSTOM" = ?',
                [month, process, product, part],
            )


def test_the_hand_sql_joins_the_ratios_of_each_part_only(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """8-10 `C9` · 8-12 의 측정률 조인(`_performance_join`)은 계산처럼 CUSTOM 까지 맞댄다. 빈
    칸에 붙은 두 부품 경로가 저마다 자기 측정률로 빠지면 그 칸은 「빠질 경로만」(`C9` 칸 1)이고
    8-12 에는 걸리지 않는다. CUSTOM 조건이 빠지면 부품 A 경로가 부품 B 의 (음수 아닌) Lot 측정률 ·
    자기 WF 측정률과도 짝지어 빠지지 않는 줄이 생겨, 그 칸이 「남는 경로」 로 뒤집힌다(`C9` 이
    말없이 준다)."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    _plant_two_part_drops(path)

    code, output = _census_and_blank(capsys, path)

    assert code == 0
    assert _census_row(output, "blank") == "1 / 1 리비전 | 칸 1 |"
    assert "- 8-12 전부 1 · 걸림 0" in _uncoded(_summary(output))


def test_the_blank_block_splits_the_stopping_cells_by_the_shape_of_their_source(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """남는 경로의 빈 칸을 원천 형제 넷 · 부하 · 이웃 값으로 가르고, 값 · 이름은 찍지 않는다. `남음`
    은 6-3 a 의 `빈 값 키`, `빠짐` 은 8-10 `C9` 와 같은 수다 — 두 수가 다른 칸을 센다."""
    code, output = _run(capsys, "--only", "census,blank", "--database", str(blank_stop_db))

    assert code == 0
    _assert_no_leak(output)
    lines = _uncoded(_summary(output))
    blank_lines = [line for line in lines if line.startswith("- 8-12")]
    assert blank_lines == [
        "- 8-12 전부 1 · 걸림 1",
        "- 8-12K S1 r1 RUN_RATE · 칸 6 = 남음 4 + 빠짐 1 + 측정0 0 + 안붙음 1 · 쓰는키 71 · "
        "경로 4/71",
        "- 8-12D S1 r1 · 달 2/12 온 0 앞 0 · 공정 3/3 온 0 · 양산 4/35 · ER 0/36",
        "- 8-12R S1 r1 · Main 3/47 · MI 1/24 · CHIP 3/47 · WF 1/24",
        "- 8-12S S1 r1 · 원천 4 = 빈만 1 + 영빈 1 + 값 1 + 없음 1 · 원천행 빈 2/72",
        "- 8-12L S1 r1 · 부하 4 = 있음 3 + 없음 1 · 다른양산 4 · 다른달 4",
    ]
    assert checks.check_transcript(_summary(output)) == []
    section = output[output.index("### 8-12.") : output.index(checks.SUMMARY_HEADING)]
    assert "`xx..........`" in section
    assert _census_row(output, "blank") == "1 / 1 리비전 | 칸 1 |"
    # 6-3 a 가 적는 수와 같다.
    with duckdb.connect(str(blank_stop_db), read_only=True) as connection:
        [revision] = revisions_script.list_revisions(connection, active_only=False)
        outcome = revisions_script.inspect_revision(
            connection, revision, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
        )
        places = checks._blank_stop_places(
            connection, checks._census_scope(connection, all_revisions=False)
        )
    assert outcome.problem is not None
    assert outcome.problem.summary() == "빈 값 키 4 · 경로 4"
    assert [place.label for place in places] == [f"S{revision.scenario_no} r{revision.revision_no}"]


def test_a_revision_whose_upeh_table_stops_first_is_noted_by_that_shape(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """빈 효율이 남는 리비전이라도 경로의 바탕 표(`RQ_UPEH`)가 먼저 멈추면 빈 칸을 메워도 계산이
    서지 않는다 — 8-12 는 재지 않고 그 꼴과 수를 `8-12K` 한 줄로 적는다(값 · 이름 없음). UPEH 표
    자체의 멈춤도 꼴을 들기 때문이다(사내 리뷰 202611111500 발견 3)."""
    with duckdb.connect(str(blank_stop_db)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_upeh SET "UPEH" = NULL WHERE rowid = (SELECT min(rowid) '
            'FROM rev_data.rq_upeh WHERE "Area_Name" = \'Main\' AND "UPEH" > 0 '
            "AND \"소요기준\" IN ('CHIP', 'WF', 'PKG'))"
        )

    code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    assert code == 0
    _assert_no_leak(output)
    lines = _uncoded(_summary(output))
    assert [line for line in lines if line.startswith("- 8-12")] == [
        "- 8-12 전부 1 · 걸림 1",
        "- 8-12K S1 r1 · UPEH 빈 값(UPEH) 키 1 · 경로 1",
    ]
    assert checks.check_transcript(_summary(output)) == []


def test_a_slipped_figure_on_the_blank_lines_is_caught(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """옮겨 적은 수를 다시 셈한다 — 줄 안 식과 확인 코드."""
    _code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))
    lines = _summary(output)
    assert checks.check_transcript(lines) == []
    assert checks.check_transcript([line.replace("빈만 1", "빈만 2") for line in lines]) != []


def _coded(*bodies: str) -> list[str]:
    """스크립트가 찍는 꼴 — 줄 끝에 그 줄의 확인 코드."""
    return [f"{body} #{checks.summary_code(body)}" for body in bodies]


_BLANK_REVISION_LINES: Final = (
    "8-12K S1 r1 RUN_RATE · 칸 6 = 남음 4 + 빠짐 1 + 안붙음 1 · 쓰는키 71 · 경로 4/71",
    "8-12D S1 r1 · 달 2/12 온 0 앞 0 · 공정 3/3 온 0",
    "8-12R S1 r1 · Main 3/47 · MI 1/24",
    "8-12S S1 r1 · 원천 4 = 빈만 1 + 영빈 1 + 값 1 + 없음 1 · 원천행 빈 2/72",
    "8-12L S1 r1 · 부하 4 = 있음 3 + 없음 1 · 다른양산 4 · 다른달 4",
)


def test_a_transcript_of_the_blank_lines_with_all_its_lines_passes() -> None:
    assert checks.check_transcript(_coded("8-12 전부 77 · 걸림 1", *_BLANK_REVISION_LINES)) == []
    # 손으로 칸 가름을 바꿔 써도 같다.
    assert (
        checks.check_transcript(
            _coded(
                "8-12 전부 77; 걸림 1",
                *(text.replace(" · ", "; ") for text in _BLANK_REVISION_LINES),
            )
        )
        == []
    )


@pytest.mark.parametrize(
    ("dropped", "expected"),
    [
        ((3, 4), "8-12S · 8-12L 줄이 없다"),
        ((1,), "8-12D 줄이 없다"),
        ((0, 1, 2, 3, 4), "8-12K 줄(0줄)이 다르다"),
        ((0,), "8-12K 줄(0줄)이 다르다"),
    ],
)
def test_a_missing_blank_line_is_caught_by_its_head(
    dropped: tuple[int, ...], expected: str
) -> None:
    """머리 · 다섯 줄이 결정 근거라 하나도 빠지면 안 된다 — 빠져도 남은 줄의 확인 코드는 맞는다."""
    kept = [line for k, line in enumerate(_BLANK_REVISION_LINES) if k not in dropped]

    [problem] = checks.check_transcript(_coded("8-12 전부 77 · 걸림 1", *kept))[:1]

    assert expected in problem


def test_a_doubled_blank_stop_line_is_caught() -> None:
    lines = _coded("8-12 전부 77 · 걸림 1", *_BLANK_REVISION_LINES, _BLANK_REVISION_LINES[0])

    [problem] = checks.check_transcript(lines)

    assert "8-12K 줄(2줄)이 다르다" in problem


def test_a_blank_line_above_its_head_is_caught() -> None:
    [problem] = checks.check_transcript(_coded(_BLANK_REVISION_LINES[3]))

    assert "위에 8-12 머리 줄이 없다" in problem


@pytest.mark.parametrize(
    "reason",
    [
        "됨",
        "VITAL 연결값 없음 키 71 · 경로 71",
        "UPEH 빈 값(UPEH) 키 1 · 경로 1",
        "실패(ValueError)",
    ],
)
def test_a_stop_measured_only_by_its_reason_has_a_single_line(reason: str) -> None:
    """꼴을 재지 못한 리비전은 `8-12K` 한 줄뿐이다(런북 8-6 범례)."""
    assert checks.check_transcript(_coded("8-12 전부 77 · 걸림 1", f"8-12K S1 r1 · {reason}")) == []


def test_the_head_counts_the_measured_revisions_when_more_were_found() -> None:
    """걸림이 재는 상한을 넘으면 `잰 k` 가 아래 줄 수다. 머리는 요약마다 따로 센다."""
    revisions = [
        line.replace("S1 r1", f"S1 r{number}")
        for number in (1, 2, 3)
        for line in _BLANK_REVISION_LINES
    ]

    assert checks.check_transcript(_coded("8-12 전부 77 · 걸림 5 · 잰 3", *revisions)) == []
    assert checks.check_transcript(_coded("8-12 전부 77 · 걸림 5 · 잰 3", *revisions[:10])) != []
    assert checks.check_transcript(_coded("8-12 전부 77 · 걸림 0", "8-12 전부 77 · 걸림 0")) == []
    assert (
        checks.check_transcript(
            _coded("8-12 전부 77 · 걸림 1", "8-12 전부 77 · 걸림 1", *_BLANK_REVISION_LINES)
        )
        != []
    )


def test_a_transcript_of_an_interrupted_run_does_not_count_the_blank_lines() -> None:
    """멈춘 실행은 머리까지만 찍고 끝날 수 있다 — 줄이 빠진 것이 아니다."""
    lines = _coded("8-12 전부 77 · 걸림 2")

    assert checks.check_transcript(lines) != []
    assert checks.check_transcript([checks._INTERRUPTED, *lines]) == []


def test_the_blank_block_sees_a_stopped_revision_that_is_not_active(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """6-3 a 는 모든 리비전을 본다 — 활성이 아닌 리비전이 멈춰 있어도 8-12 가 `걸림 0` 으로 비지
    않는다. 옵션을 붙이지 않아도 같고, 8-10 묶음은 그대로다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    keys = _rate_cells(path)
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO app_meta.scenario_revision (revision_id, scenario_id, revision_no, "
            "revision_name, parent_revision_id, note, reference_hash, created_at) "
            "SELECT 'old-revision', scenario_id, 2, revision_name, NULL, note, reference_hash, "
            "created_at FROM app_meta.scenario_revision"
        )
        tables = connection.execute(
            "SELECT table_name FROM information_schema.columns "
            "WHERE table_schema = 'rev_data' AND column_name = 'revision_id'"
        ).fetchall()
        for (table,) in tables:
            connection.execute(
                f"INSERT INTO rev_data.{table} SELECT * REPLACE ('old-revision' AS revision_id) "
                f"FROM rev_data.{table} WHERE revision_id <> 'old-revision'"
            )
        connection.execute(
            'UPDATE rev_data.rq_run_rate SET "CAPA_RUN_RATE" = NULL '
            'WHERE revision_id = \'old-revision\' AND "생산계획년월" = ? AND "공정" = ?',
            [int(keys["생산계획년월"].iloc[0]), str(keys["공정"].iloc[0])],
        )

    code, output = _run(capsys, "--only", "census,blank", "--database", str(path))

    assert code == 0
    lines = _uncoded(_summary(output))
    assert "- 8-12 전부 2 · 걸림 1" in lines
    assert "- 본 리비전 1 — 시나리오마다 활성 리비전과 공식버전 대상" in output
    assert any(line.startswith("- 8-10 C11 ") for line in lines)
    assert any(line.startswith("- 8-12K S1 r2 RUN_RATE") for line in lines)
    with duckdb.connect(str(path), read_only=True) as connection:
        outcomes = [
            revisions_script.inspect_revision(
                connection, revision, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
            )
            for revision in revisions_script.list_revisions(connection, active_only=False)
        ]
    assert [outcome.problem is not None for outcome in outcomes] == [False, True]


@pytest.mark.parametrize(
    ("months_blank", "classes", "shape", "summary"),
    [
        (
            12,
            ("양산", "ER"),
            "XXXXXXXXXXXX",
            "달 12/12 온 12 앞 0 · 공정 3/3 온 3 · 양산 36/36 · ER 36/36",
        ),
        (
            12,
            ("ER",),
            "xxxxxxxxxxxx",
            "달 12/12 온 0 앞 0 · 공정 3/3 온 0 · 양산 0/36 · ER 36/36",
        ),
        (
            4,
            ("양산", "ER"),
            "........XXXX",
            "달 4/12 온 4 앞 8 · 공정 3/3 온 0 · 양산 12/36 · ER 12/36",
        ),
    ],
)
def test_the_spread_tells_a_whole_table_from_one_class_and_from_late_months(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    months_blank: int,
    classes: tuple[str, ...],
    shape: str,
    summary: str,
) -> None:
    """표 전체가 빈 꼴 · 한 양산구분만 빈 꼴 · 뒤쪽 달만 빈 꼴(먼 달을 안 채운 꼴)이 갈린다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    months = sorted(_rate_cells(path)["생산계획년월"].unique().tolist())[-months_blank:]
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_run_rate SET "CAPA_RUN_RATE" = NULL '
            'WHERE list_contains(?, "생산계획년월") AND list_contains(?, "양산구분")',
            [[int(month) for month in months], list(classes)],
        )

    code, output = _run(capsys, "--only", "blank", "--database", str(path))

    assert code == 0
    assert f"`{shape}`" in output
    assert next(line for line in _uncoded(_summary(output)) if line.startswith("- 8-12D ")) == (
        f"- 8-12D S1 r1 · {summary}"
    )


def test_a_healthy_revision_has_only_the_head_line(
    simulation_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, output = _run(capsys, "--only", "blank", "--database", str(simulation_db))

    assert code == 0
    assert _uncoded(_summary(output)) == ["- 8-12 전부 1 · 걸림 0"]
    assert "- 남는 경로에 빈 칸이 붙은 리비전 0" in output
    assert "원천 형제" not in output


def test_blank_cells_only_on_dropped_routes_are_not_a_stop(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """붙은 경로가 모두 빠지는 칸은 멈추지 않으니(`C9`) 이 블록에 오지 않는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    keys = _rate_cells(path)
    month, process = int(keys["생산계획년월"].iloc[0]), str(keys["공정"].iloc[0])
    with duckdb.connect(str(path)) as connection:
        _blank_rate(connection, month, process)
        connection.execute(
            'UPDATE rev_data.rq_upeh SET "UPEH" = 0, "Area_Name" = \'Main\' '
            'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'양산\'',
            [month, process],
        )

    _code, output = _run(capsys, "--only", "census,blank", "--database", str(path))

    assert "- 8-12 전부 1 · 걸림 0" in _uncoded(_summary(output))
    assert _census_row(output, "blank") == "1 / 1 리비전 | 칸 1 |"


def _zero_lot_ratio(path: Path, month: int, process: str) -> None:
    """그 달 · 공정의 양산 경로를 측정률 값 0(「측정 0%」 — 소요 0) 경로로 만든다."""
    with duckdb.connect(str(path)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_lot_ratio SET "Lot 측정률" = 0 '
            'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'양산\'',
            [month, process],
        )


def test_blank_cells_only_on_zero_measured_routes_are_not_a_stop(
    simulation_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """측정률 값 0 경로에만 붙은 빈 칸은 계산을 멈추지 않으니(앱과 같음 — 소요 0) 이 블록에 오지
    않는다. 그 경로는 빠지는 경로가 아니라 `C9` 에도 들지 않는다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    keys = _rate_cells(path)
    month, process = int(keys["생산계획년월"].iloc[0]), str(keys["공정"].iloc[0])
    with duckdb.connect(str(path)) as connection:
        _blank_rate(connection, month, process)
    _zero_lot_ratio(path, month, process)

    _code, output = _run(capsys, "--only", "census,blank", "--database", str(path))

    assert "- 8-12 전부 1 · 걸림 0" in _uncoded(_summary(output))
    assert _census_row(output, "blank") == "0 / 1 리비전 | 칸 0 |"
    with duckdb.connect(str(path), read_only=True) as connection:
        [revision] = revisions_script.list_revisions(connection, active_only=False)
        outcome = revisions_script.inspect_revision(
            connection, revision, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
        )
    assert outcome.problem is None


def test_the_remaining_keys_and_routes_leave_out_zero_measured_routes_like_6_3_a(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """측정률 값 0 경로는 남는 경로가 아니다 — 계산이 그 경로의 빈 칸을 보지 않는다(사내 리뷰
    202612110030 발견 3). 그 경로에만 붙은 빈 칸은 `측정0` 으로 따로 세고, `남음` · 경로는 6-3 a 의
    `빈 값 키` · `경로` 와 같다. `빠짐` 은 그대로 `C9` 다."""
    keys = _rate_cells(blank_stop_db)
    months = sorted(keys["생산계획년월"].unique().tolist())
    first = sorted(keys["공정"].unique().tolist())[0]
    _zero_lot_ratio(blank_stop_db, int(months[1]), first)

    code, output = _run(capsys, "--only", "census,blank", "--database", str(blank_stop_db))

    assert code == 0
    _assert_no_leak(output)
    lines = _uncoded(_summary(output))
    assert "- 8-12 전부 1 · 걸림 1" in lines
    assert (
        "- 8-12K S1 r1 RUN_RATE · 칸 6 = 남음 3 + 빠짐 1 + 측정0 1 + 안붙음 1 · 쓰는키 70 · "
        "경로 3/70"
    ) in lines
    assert "- 8-12S S1 r1 · 원천 3 = 빈만 1 + 영빈 1 + 값 1 + 없음 0 · 원천행 빈 2/72" in lines
    assert checks.check_transcript(_summary(output)) == []
    assert _census_row(output, "blank") == "1 / 1 리비전 | 칸 1 |"
    with duckdb.connect(str(blank_stop_db), read_only=True) as connection:
        [revision] = revisions_script.list_revisions(connection, active_only=False)
        outcome = revisions_script.inspect_revision(
            connection, revision, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
        )
    assert outcome.problem is not None
    assert outcome.problem.summary() == "빈 값 키 3 · 경로 3"


def test_a_revision_without_source_rows_leaves_the_source_cell_empty(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """복제 · 월 병합처럼 원천 행이 없는 데이터셋은 원천 칸만 비운다."""
    with duckdb.connect(str(blank_stop_db)) as connection:
        connection.execute("DELETE FROM raw_data.core_data")

    code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    assert code == 0
    assert "- 8-12S S1 r1 · 원천 - · 원천행 빈 -" in _uncoded(_summary(output))


def test_a_stop_of_another_shape_after_the_blanks_is_named_by_shape_only(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """빈 칸을 메워도 다른 꼴로 멈추면 그 꼴과 개수만 적는다 — 칸 분포는 못 잰다."""
    with duckdb.connect(str(blank_stop_db)) as connection:
        connection.execute("DELETE FROM rev_data.rq_vital")

    code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    assert code == 0
    _assert_no_leak(output)
    assert "- 8-12K S1 r1 · VITAL 연결값 없음 키 71 · 경로 71" in _uncoded(_summary(output))
    assert "원천 형제" not in output


def test_a_blank_in_a_later_table_is_carried_on_the_first_line(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """효율을 메운 뒤 다음 표의 빈 칸으로도 멈추면 그 꼴 · 개수를 잇는다 — 고칠 칸이 더 있다."""
    keys = _rate_cells(blank_stop_db)
    last_month, process = int(keys["생산계획년월"].iloc[-1]), str(keys["공정"].iloc[-1])
    with duckdb.connect(str(blank_stop_db)) as connection:
        connection.execute(
            'UPDATE rev_data.rq_vital SET "편중률" = NULL '
            'WHERE "생산계획년월" = ? AND "공정" = ? AND "양산구분" = \'양산\'',
            [last_month, process],
        )

    _code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    first = next(line for line in _uncoded(_summary(output)) if line.startswith("- 8-12K "))
    assert first.endswith(" · 이어서 VITAL 빈 값 키 1 · 경로 1"), first


def test_a_nonpositive_stop_after_the_blanks_is_named_by_its_shape_only(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """메운 뒤 0 이하 검사(문구에 공정 이름이 실린다)로 멈추면 꼴과 수만 적고(다른 연결 꼴과 같은
    `<표> 0 이하 키 n · 경로 m` — 문구 · 종류 이름은 싣지 않는다) 블록은 끝까지 간다."""
    with duckdb.connect(str(blank_stop_db)) as connection:
        connection.execute('UPDATE rev_data.rq_vital SET "편중률" = 0')

    code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    assert code == 0
    _assert_no_leak(output)
    lines = [line for line in _uncoded(_summary(output)) if line.startswith("- 8-12K S1 r1 · ")]
    assert len(lines) == 1, lines
    assert lines[0].startswith("- 8-12K S1 r1 · VITAL 0 이하 키 ") and " · 경로 " in lines[0]


@pytest.mark.parametrize(
    ("sql", "first", "spread", "load"),
    [
        (
            'UPDATE rev_data.rq_run_day SET "RUN_DAY" = NULL WHERE "공정" = ? '
            'AND "생산계획년월" = (SELECT min("생산계획년월") FROM rev_data.rq_run_day)',
            "- 8-12K S1 r1 RUN_DAY · 칸 1 = 남음 1 + 빠짐 0 + 측정0 0 + 안붙음 0 · 쓰는키 36 · "
            "경로 2/72",
            "- 8-12D S1 r1 · 달 1/12 온 0 앞 0 · 공정 1/3 온 0 · 양산 -",
            "- 8-12L S1 r1 · 부하 1 = 있음 1 + 없음 0 · 다른양산 - · 다른달 1",
        ),
        (
            'UPDATE ref_data.rq_module SET "모듈수" = NULL WHERE "공정" = ?',
            "- 8-12K S1 r1 MODULE · 칸 1 = 남음 1 + 빠짐 0 + 측정0 0 + 안붙음 0 · 쓰는키 3 · "
            "경로 24/72",
            "- 8-12D S1 r1 · 달 - · 공정 1/3 온 1 · 양산 -",
            "- 8-12L S1 r1 · 부하 1 = 있음 1 + 없음 0 · 다른양산 - · 다른달 -",
        ),
    ],
)
def test_tables_without_a_month_or_class_key_leave_those_cells_empty(
    simulation_db: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    sql: str,
    first: str,
    spread: str,
    load: str,
) -> None:
    """일수 표 키에는 양산구분이, 모듈수 표 키에는 달 · 양산구분도 없다 — 그 칸은 `-` 다."""
    path = tmp_path / "capa_simulation.duckdb"
    path.write_bytes(simulation_db.read_bytes())
    process = str(_rate_cells(path)["공정"].iloc[0])
    with duckdb.connect(str(path)) as connection:
        connection.execute(sql, [process])

    code, output = _run(capsys, "--only", "blank", "--database", str(path))

    assert code == 0
    _assert_no_leak(output)
    lines = _uncoded(_summary(output))
    assert first in lines and spread in lines and load in lines, lines
    assert checks.check_transcript(_summary(output)) == []


def test_only_a_few_stopped_revisions_are_measured(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """손으로 옮기는 줄이라 리비전 수를 묶고 머리에 걸린 수와 잰 수를 함께 적는다."""
    _add_source_dataset(blank_stop_db, f"{SENTINEL}DS-NEW", days_later=1, stop=False)
    monkeypatch.setattr(checks, "BLANK_STOP_LIMIT", 1)

    code, output = _run(
        capsys, "--only", "blank", "--database", str(blank_stop_db), "--census-all-revisions"
    )

    assert code == 0
    _assert_no_leak(output)
    lines = _uncoded(_summary(output))
    assert lines[0] == "- 8-12 전부 2 · 걸림 2 · 잰 1"
    assert sum(line.startswith("- 8-12K ") for line in lines) == 1


def test_the_blank_block_stays_clear_of_the_review_self_check(
    blank_stop_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pattern = _self_check_pattern()

    _code, output = _run(capsys, "--only", "blank", "--database", str(blank_stop_db))

    assert not [line for line in output.splitlines() if pattern.search(line)]


def test_the_blank_stop_tables_are_the_tables_calculation_stops_on() -> None:
    """값 칸 · 연결 키는 계산이 붙이는 것과 같다 — 측정률 둘은 빈 값을 1.0 으로 잇는다."""
    inputs = {
        "RQ_RUN_RATE": ("CAPA_RUN_RATE", ("생산계획년월", "공정", "양산구분")),
        "RQ_VITAL": ("편중률", ("생산계획년월", "공정", "양산구분")),
        "RQ_MODULE": ("모듈수", ("공정",)),
        "RQ_RUN_DAY": ("RUN_DAY", ("생산계획년월", "공정")),
    }
    assert checks.BLANK_STOP_TABLES == inputs


def test_extra_process_rows_are_stripped_from_revision_one_and_labelled(tmp_path: Path) -> None:
    """부대공정(BDQ 밖)을 합친 원천 데이터셋 — 리비전 1 표에서 그 행을 걷어 대조 · 계산이 원천
    공정만 보고, 데이터셋 줄은 「원천 + 부대공정 n」 이다(설계 A12). 0037 전 DB 사본(출처 표 없음)은
    부대공정이 없는 것으로 본다."""
    from auto_update_fakes import new_repository
    from extra_process_fixtures import AOI, BOND
    from test_extra_process_registration import apply_template, register

    path = tmp_path / "extra_source.duckdb"
    repository = new_repository(path)
    apply_template(repository)
    snapshot, _ = register(repository)
    dataset_id = snapshot.scenario.dataset_id
    del repository

    session = checks.Session(simulation_path=path, equipment_path=path, dataset_id=None)
    session.simulation, _, _ = checks._open_read_only(path)
    try:
        assert session.simulation is not None
        assert checks._extra_processes(session.simulation, dataset_id) == (AOI, BOND)
        source = checks.load_source(session)
    finally:
        session.close()

    assert source is not None
    assert "(원천 + 부대공정 2 — 부대공정 행은 대조 · 계산에서 뺌)" in source.dataset_label
    for name in ("RQ_REQB", "RQ_UPEH", "RQ_MODULE", "RQ_EQP_AVBL"):
        assert not source.tables[name]["공정"].isin([BOND, AOI]).any(), name
    with duckdb.connect(":memory:") as bare:
        bare.execute("CREATE SCHEMA app_meta")
        assert checks._extra_processes(bare, dataset_id) == ()

# Purpose: 지문 대조 1단 — 사본 DB 의 모든 리비전을 앱 계산 함수로 돌려 결과 지문을 뜬다.

"""지문 대조 1단(계산 결과) 뜨기.

    PYTHONPATH=src python scripts/fp_service.py --db <사본>/data/capa_simulation.duckdb \\
        --eq <사본>/data/equipment_availability.duckdb --work <임시 폴더> --out <지문.json> \\
        [--today 2026-11-02] [--keep-values]

Streamlit 실행 문맥 없이 서비스 함수를 직접 부른다(설계 `fingerprint.md` 5-1). 리비전 목록 · 16표
읽기 ·
불러오기 막힘 판정 · Density 환산은 `inspect_revision_calculations.py` 의 함수를 빌린다(리비전
목록을 이
도구가 따로 짜지 않는다 — 설계 1-1 「15번과 잇기」). 계산 사슬은 앱의 캐시 없는 코어
(`simulation_cache.full_capacity_outcome` → `calculate_securement_rate`, HOME Wafer 달 합)와 같다.

리비전마다 덩이(`calc/S<차례>r<번호>/<이름>`): 대당 Capa · 소요대수 · 확보율 · HOME Wafer 달 합 ·
Density
판정, 그리고 결과에 붙은 칸(`attrs`) 7종 전부(표는 표 덩이, 사전 · 튜플은 값 덩이). 멈춘 리비전은
단계 · 예외 종류 · 문구 속 계약 표 이름만 적는다(사내 판에서 공정 · 제품 이름이 실리지 않게).

**지키는 것.** `--db` 는 늘 사본이다 — 운영 DB
자리(`inspect_revision_calculations.operational_path`)는
받지 않고, 받은 파일도 `--work` 아래로 한 번 더 복사해 그 사본만 읽기 전용으로 연다. 값은 싣지
않는다
— `--keep-values` 는 입력이 합성 표본(제품 이름이 모두 `DEMO` 꼴)일 때만 열린다.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fp_core  # noqa: E402
import fp_today  # noqa: E402
import inspect_revision_calculations as inspect  # noqa: E402

from capa_simulation.services.dashboard import (  # noqa: E402
    build_monthly_wafer_load_from_load,
    home_aggregation_wafer_load,
)
from capa_simulation.services.load_calculator import calculate_chip_and_wafer_loads  # noqa: E402
from capa_simulation.services.revision_compatibility import (  # noqa: E402
    route_key_incompatible_tables,
)
from capa_simulation.services.route_load_exceptions import (  # noqa: E402
    NO_ROUTE_LOAD_EXCEPTIONS,
    RouteLoadDeclaration,
)
from capa_simulation.services.securement_rate import calculate_securement_rate  # noqa: E402
from capa_simulation.services.simulation_cache import full_capacity_outcome  # noqa: E402

# 검수용 합성 표본은 오늘이 이날 이후라고 전제한다(`scripts/review_sample_story.py`) — 대조 판은 늘
# 이 날로.
DEFAULT_TODAY: Final = "2026-11-02"
SYNTHETIC_PREFIX: Final = "DEMO"
_CHUNK: Final = 1 << 20


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_identity(sim: Path, eq: Path | None = None) -> str:
    """머리의 입력 정체 — DB 원본 바이트 해시. 두 판이 같은 원본의 사본을 읽어야 견준다(설계
    3장)."""
    parts = [file_digest(sim)] + ([file_digest(eq)] if eq is not None else [])
    return fp_core.h("+".join(parts))


def _official_revision(revisions: Sequence[inspect.RevisionRow]) -> inspect.RevisionRow | None:
    official = [revision for revision in revisions if revision.official]
    return max(official, key=lambda revision: max(revision.official)) if official else None


def synthetic_input(sim: Path) -> bool:
    """합성 표본인가 — 최신 공식버전의 생산 계획 제품 이름이 모두 `DEMO` 꼴이면 참. 못 읽으면
    거짓."""
    try:
        connection = duckdb.connect(str(sim), read_only=True)
    except duckdb.Error:
        return False
    try:
        revision = _official_revision(inspect.list_revisions(connection, active_only=True))
        if revision is None or revision.dataset_id is None:
            return False
        plan = inspect.load_tables(connection, revision)["RQ_PKG_PLAN"]
    except Exception:  # noqa: BLE001 — 못 읽으면 값을 싣지 않는 쪽으로
        return False
    finally:
        connection.close()
    products = plan["제품정보"].dropna().astype(str) if "제품정보" in plan.columns else pd.Series()
    return bool(len(products)) and bool(products.str.startswith(SYNTHETIC_PREFIX).all())


def _attr_blocks(tag: str, name: str, frame: pd.DataFrame, keep: bool) -> dict[str, fp_core.Block]:
    """결과에 붙은 칸(`attrs`) — 표는 표 덩이, 사전 · 튜플 · 낱값은 값 덩이(설계 5-1 의 빠진 셋
    포함)."""
    return {
        f"{tag}/{name}@{attr}": fp_core.value_block(value, keep_values=keep)
        for attr, value in sorted(frame.attrs.items())
    }


def _status(tag: str, **fields: Any) -> dict[str, fp_core.Block]:
    return {f"{tag}/status": fp_core.value_block(fields)}


def revision_blocks(
    tag: str,
    tables: Mapping[str, pd.DataFrame],
    declaration: RouteLoadDeclaration,
    *,
    keep: bool,
) -> dict[str, fp_core.Block]:
    """리비전 하나의 1단 덩이."""
    blocked = route_key_incompatible_tables(dict(tables))
    if blocked:
        return _status(tag, status=inspect.BLOCKED, tables=sorted(blocked))
    outcome = full_capacity_outcome(tables, tables, route_exceptions=declaration)
    if (
        outcome.error is not None
        or outcome.unit_capacity is None
        or outcome.required_equipment is None
    ):
        problem = outcome.problem
        return _status(
            tag,
            status=inspect.STOPPED,
            tables=list(inspect.contract_tables_in(outcome.error or "")),
            problem=None if problem is None else type(problem).__name__,
            shape=None if problem is None else _problem_shape(problem),
        )
    unit, required = outcome.unit_capacity, outcome.required_equipment
    blocks: dict[str, fp_core.Block] = {
        f"{tag}/unit_capacity": fp_core.table_block(unit, keep_values=keep),
        f"{tag}/required_equipment": fp_core.table_block(required, keep_values=keep),
        **_attr_blocks(tag, "unit_capacity", unit, keep),
        **_attr_blocks(tag, "required_equipment", required, keep),
    }
    try:
        rate = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    except Exception as exc:  # noqa: BLE001 — 종류만
        blocks.update(_status(tag, status=inspect.SECUREMENT_STOPPED, kind=type(exc).__name__))
    else:
        blocks[f"{tag}/securement_rate"] = fp_core.table_block(rate, keep_values=keep)
    density, kind, density_tables = inspect.density_check(tables)
    blocks[f"{tag}/density"] = fp_core.value_block(
        {"status": density, "kind": kind, "tables": list(density_tables)}
    )
    chip, wafer = calculate_chip_and_wafer_loads(
        tables["RQ_PKG_PLAN"], tables["RQ_YLD"], tables["RQ_CHIP_QTY"]
    )
    blocks.update(_attr_blocks(tag, "chip_load", chip, keep))
    blocks.update(_attr_blocks(tag, "wafer_load", wafer, keep))
    months = build_monthly_wafer_load_from_load(home_aggregation_wafer_load(wafer))
    blocks[f"{tag}/home_wafer_months"] = fp_core.table_block(months, keep_values=keep)
    return blocks


def _problem_shape(problem: object) -> Any:
    """기준정보 연결 오류의 꼴 — 값 없는 dataclass(이름 · 개수)만."""
    if dataclasses.is_dataclass(problem) and not isinstance(problem, type):
        return fp_core.canon(dataclasses.asdict(problem))
    return type(problem).__name__


def capture(path: Path, *, keep: bool) -> tuple[dict[str, fp_core.Block], dict[str, Any]]:
    """사본 하나의 모든 리비전 — (덩이, 재기). 읽기 전용으로 연다."""
    started = time.perf_counter()
    connection = duckdb.connect(str(path), read_only=True)
    blocks: dict[str, fp_core.Block] = {}
    timings: dict[str, float] = {}
    try:
        revisions = inspect.list_revisions(connection, active_only=False)
        level = inspect.migration_level(connection)
        fill_custom = inspect.before_custom_migration(level)
        state = inspect.copy_route_exceptions(connection)
        # 선언은 사본의 지금 판이다. 선언 표가 없는 사본(0039 뒤 · 0040 전)만 확인 스크립트의
        # 같은 갈래처럼 빈 선언으로 세고, 그 사실(`route_exceptions_missing`)을 지문 머리 ·
        # 재기에 싣는다.
        declaration = NO_ROUTE_LOAD_EXCEPTIONS if state is None else state.declaration
        for revision in revisions:
            tag = f"calc/S{revision.scenario_no:02d}r{revision.revision_no}"
            began = time.perf_counter()
            try:
                tables = inspect.load_tables(connection, revision, fill_custom=fill_custom)
            except Exception as exc:  # noqa: BLE001 — 읽지 못한 리비전도 다음은 뜬다
                blocks.update(_status(tag, status=inspect.UNREADABLE, kind=type(exc).__name__))
                continue
            blocks.update(revision_blocks(tag, tables, declaration, keep=keep))
            timings[tag] = round(time.perf_counter() - began, 3)
    finally:
        connection.close()
    report = {
        "revisions": len(timings),
        "migration_level": level,
        "fill_custom": fill_custom,
        "route_exceptions_missing": state is None,
        "seconds": round(time.perf_counter() - started, 2),
        "revision_seconds": timings,
    }
    return blocks, report


# 재기 가운데 지문 머리에도 싣는 칸 — 선언 표가 없는 사본이었는지(`route_exceptions_missing`)도
# 결과 본체(지문 목록)에 싣는다.
REPORT_IN_HEADER: Final = (
    "revisions",
    "migration_level",
    "fill_custom",
    "route_exceptions_missing",
    "seconds",
)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="지문 대조 1단 — 모든 리비전의 계산 결과 지문")
    parser.add_argument("--db", type=Path, required=True, help="합성 시뮬레이션 DB(사본)")
    parser.add_argument("--eq", type=Path, help="설비 DB(사본) — 입력 정체에만 쓴다")
    parser.add_argument("--work", type=Path, required=True, help="한 번 더 복사할 임시 폴더")
    parser.add_argument("--out", type=Path, required=True, help="지문 목록 json")
    parser.add_argument("--today", default=DEFAULT_TODAY, help="얼릴 「오늘」(YYYY-MM-DD)")
    parser.add_argument("--keep-values", action="store_true", help="합성 표본일 때만 값도 싣는다")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    source = Path(args.db)
    if inspect.operational_path(source) or inspect.operational_path(Path(args.work)):
        print("멈춤 — 운영 DB 자리나 저장소 안은 받지 않는다(DB 를 열지 않았다)", file=sys.stderr)
        return 2
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    copy = work / "fp-service.duckdb"
    shutil.copy2(source, copy)
    keep = bool(args.keep_values)
    if keep and not synthetic_input(copy):
        print(
            "멈춤 — 합성 표본이 아니라 값을 싣지 않는다(--keep-values 빼고 다시)", file=sys.stderr
        )
        return 2
    today = dt.date.fromisoformat(args.today)
    restore = fp_today.freeze(today)
    try:
        blocks, report = capture(copy, keep=keep)
    finally:
        restore()
    header = {
        "route": "service",
        "input": input_identity(source, None if args.eq is None else Path(args.eq)),
        "today": today.isoformat(),
        "synthetic": synthetic_input(copy),
        "keep_values": keep,
        "libs": {"pandas": pd.__version__, "duckdb": duckdb.__version__},
        **{k: report[k] for k in REPORT_IN_HEADER},
    }
    out = Path(args.out)
    out.write_text(
        json.dumps(fp_core.manifest(header, blocks), ensure_ascii=False), encoding="utf-8"
    )
    out.with_suffix(".report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    seconds = report["seconds"]
    print(f"1단 덩이 {len(blocks):,} · 리비전 {report['revisions']} · {seconds}초 → {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

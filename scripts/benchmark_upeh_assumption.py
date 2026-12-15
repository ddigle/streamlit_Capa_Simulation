# Purpose: 실 DB 사본으로 공식·UPEH 가정 단축 계획의 1회 시간을 재어 초·개수만 찍는다.

"""「가정 계획 1회 시간」 — 사내 런북 6-3 b 가 실 DB 사본으로 잰다.

UPEH 가정 % 칸은 1 단위로 바꾸면 곧바로 반영한다(2026-10-22 사용자 결정). 공정 Capa 상세는 % 를
바꿀 때마다 가정 계획을 새로 세운다(가정 칸 캐시가 빗나간 회차 — 필요 단축 일정은 가정 계획을
세우지 않는다). 그 한 번이 실데이터에서 얼마나 걸리는지를 잰다 — **1초를 넘으면 % 입력을 「적용」
단추 폼으로 바꾼다**(설계 D4 조건). 계획은 필요 단축 일정과 같은 다섯 목표 한 벌로 잰다(공정 Capa
상세는 목표 하나다). 합성 시드와 샘플 fleet 은 공정이 겹치지 않아 사외에서는 잴 수 없다.

    uv run --no-sync python scripts/benchmark_upeh_assumption.py --data-dir <사본 폴더> \\
        --output <저장소 밖 파일>

사내에서는 출력이 초 · 수 · 판정뿐이라 사내 에이전트가 사본으로 친다 — 확인 묶음
(`run_deploy_checks.py`)의 한 단계다(런북 0장 · 6-3 b).

**하는 일.** 사본의 최신 공식버전 리비전으로 대당 Capa → 소요대수(시나리오 전체 기간)를 세고, 설비
DB 사본의 공식 설비 시나리오(공통 최신 + 최신 공식 발행 — 그 시나리오에 일정이 없는 호기는 뺀다)·
Cut-off 로 이번 달부터 시나리오 끝 달까지 다섯 목표 계획을 세운다 — 앱의 필요 단축 일정과 같은
함수(`plan_required_shortening`)이고, 호기 구간은 앱처럼 한 번 만들어 두 계획이 나눈다(앱의 구간
캐시). 그다음 같은 달에 `--percent`(기본 110) 가정을 건 소요대수로 한 번 더 세운다.
두 계획 시간과 ÷f 를 거는 시간을 찍는다.

**지키는 것** — `inspect_revision_calculations.py` 와 같다. 사본에만 돌린다(`--data-dir` 은 기본값이
없고, 저장소 안(`data/` 와 그 아래 포함)은 `benchmark_home.py` 처럼 거절한다 —
`settings.is_operational_database_place`). 저장소(Repository)는 읽기만 하고
`initialize()`(마이그레이션 — 쓰기)를 부르지 않는다. 설비 DB 사본이 설비 시나리오 표(`0027`) 전이면
— 사용자 앱이 새 배포로 설비 화면을 아직 열지 않은 사본 — 그 파일을 임시 폴더에 한 번 더 복사해
거기에만 마이그레이션을 걸고 읽는다(앱이 처음 설비 화면을 열 때 거는 것과 같은 한 벌이다. 받은 사본
폴더는 그대로 두고, 임시 사본은 끝나면 지운다 — JSON 의 `equipment_migrated_copy`).
시뮬레이션 사본의 마이그레이션 최고 번호가 `0039`(CUSTOM 칸) 전이면 — 적용 전 운영 DB 사본이나
첫 저장 전 버킷 사본 — CUSTOM 키 표에 칸이 없다. 그 표는 0039 와 같은 뜻(모든 행이 빈 값
표지)으로 채워 읽는다(`revision_compatibility.custom_blank_filled` — 확인 스크립트들과 같은 판정,
JSON 의 `scenario_custom_filled` 가 참이면 `사본 0039 전` 이다). 0039 뒤로 적힌 사본은 채우지
않는다 — 칸이 없으면 계산이 그대로 멈춰 드러난다. 소요대수는 앱처럼 사본의 지금 부하 예외 선언
(`0040` 판 이력의 마지막 줄)으로 센다 — JSON 의 `route_exception_seq` · `route_exception_processes`
가 그 판 · 공정 수이고(이름 없음), 선언 표가 없는 사본(0039 뒤 · 0040 전)은 빈 선언으로 세며
`scenario_route_exceptions_missing` 이 참이다(`사본 0040 전`). 값을 찍지 않는다 — 초·달 수·공정
수·호기 수만 찍고, 실패는 단계와 예외 종류 한 줄이다(문구에는 공정·제품 이름이 실린다). 사외에서
돌린 수는 합성 표본의 `샘플 관측` 일 뿐 업무 사실이 아니다(AGENTS.md 10-1).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import TextIO

import duckdb
import pandas as pd

from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentSnapshot,
)
from capa_simulation.persistence.models import RouteLoadExceptionState
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.persistence.route_load_exception_store import read_route_load_exceptions
from capa_simulation.services.equipment_availability import build_equipment_lifecycle_spans
from capa_simulation.services.monthly_equipment_availability import span_date_range
from capa_simulation.services.required_equipment import calculate_required_equipment
from capa_simulation.services.required_shortening import TARGET_LEVELS, plan_required_shortening
from capa_simulation.services.revision_compatibility import CUSTOM_MIGRATION, custom_blank_filled
from capa_simulation.services.route_load_exceptions import NO_ROUTE_LOAD_EXCEPTIONS
from capa_simulation.services.unit_capacity import calculate_unit_capacity, failure_kind
from capa_simulation.services.upeh_assumption import (
    PERCENT_MAX,
    PERCENT_MIN,
    UpehAssumption,
    scale_required_equipment,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIO_DATABASE = "capa_simulation.duckdb"
EQUIPMENT_DATABASE = "equipment_availability.duckdb"
LIMIT_SECONDS = 1.0
"""가정 계획 1회가 이보다 길면 % 입력을 「적용」 단추 폼으로 바꾼다."""


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data-dir",
        required=True,
        help=(
            f"DB 사본 폴더({SCENARIO_DATABASE}·{EQUIPMENT_DATABASE}). 운영 data 폴더를 주지 않는다."
        ),
    )
    parser.add_argument(
        "--percent",
        type=int,
        default=110,
        help=f"잴 UPEH 가정 %%({PERCENT_MIN}~{PERCENT_MAX}, 기본 110).",
    )
    parser.add_argument("--output", help="결과 JSON 을 쓸 파일(먼저 비운다). 없으면 표준 출력만.")
    return parser.parse_args(argv)


def read_official_equipment(path: Path) -> tuple[EquipmentSnapshot | None, pd.DataFrame, bool]:
    """(공식 설비 시나리오, Cut-off, 임시 사본에 마이그레이션을 걸었나).

    사본에 설비 시나리오 표가 없으면(`0027` 전 — 표·칸이 없다는 DuckDB 오류) 임시 폴더에 사본을 한
    번 더 만들어 거기에만 `initialize()` 를 걸고 읽는다. 받은 사본 파일은 읽기만 한다.
    """
    repository = DuckDBEquipmentRepository(path)
    try:
        return repository.load_official_snapshot(), repository.load_process_cutoff(), False
    except (duckdb.CatalogException, duckdb.BinderException):
        pass
    with tempfile.TemporaryDirectory(prefix="upeh-bench-") as folder:
        copy = Path(folder) / path.name
        shutil.copy2(path, copy)
        wal = path.with_name(f"{path.name}.wal")
        if wal.exists():
            shutil.copy2(wal, copy.with_name(f"{copy.name}.wal"))
        migrated = DuckDBEquipmentRepository(copy)
        migrated.initialize()
        return migrated.load_official_snapshot(), migrated.load_process_cutoff(), True


def scenario_migration_level(path: Path) -> int | None:
    """시뮬레이션 사본의 마이그레이션 최고 번호. 기록 표를 읽지 못하면 None 이다.

    저장소 연결과 설정이 다른 `read_only` 연결이라, 저장소가 그 파일을 열기 **전에** 열고 닫는다
    (DuckDB 는 한 프로세스에서 같은 파일을 다른 설정으로 함께 열지 않는다).
    """
    try:
        with duckdb.connect(str(path), read_only=True) as connection:
            row = connection.execute(
                "SELECT max(version) FROM app_meta.schema_migration"
            ).fetchone()
    except duckdb.Error:
        return None
    return None if row is None or row[0] is None else int(row[0])


def scenario_route_exceptions(path: Path) -> RouteLoadExceptionState | None:
    """시뮬레이션 사본의 부하 예외 선언 판 이력 — 표가 없으면(0040 전 사본) None 이다.

    `scenario_migration_level` 처럼 저장소가 그 파일을 열기 **전에** `read_only` 로 열고 닫는다.
    읽지 못하면 그대로 올린다 — 부르는 쪽이 「시나리오 읽기」 실패로 줄인다.
    """
    with duckdb.connect(str(path), read_only=True) as connection:
        return read_route_load_exceptions(connection)


def measure(data_dir: Path, *, percent: int, today: date) -> dict[str, object]:
    """두 계획의 시간과 개수. 실패는 `RuntimeError(단계 · 예외 종류)` 로 줄여 올린다."""
    stage = "시나리오 읽기"
    try:
        level = scenario_migration_level(data_dir / SCENARIO_DATABASE)
        # 0039 전 사본 — 마이그레이션하지 않고 0039 와 같은 뜻으로 채워 읽는다. 번호를 읽지 못하면
        # 채우지 않는다.
        custom_filled = level is not None and level < CUSTOM_MIGRATION
        # 소요대수는 앱처럼 사본의 지금 부하 예외 선언으로 센다. 선언 표가 없는 사본(0040 전)은 빈
        # 선언이다 — 0039 전 사본이면 `scenario_custom_filled` 가 그 사실까지 말한다.
        route_state = scenario_route_exceptions(data_dir / SCENARIO_DATABASE)
        route_exceptions = (
            NO_ROUTE_LOAD_EXCEPTIONS if route_state is None else route_state.declaration
        )
        scenario = DuckDBScenarioRepository(data_dir / SCENARIO_DATABASE)
        release = scenario.latest_official_release()
        if release is None:
            raise LookupError("공식버전 없음")
        tables = scenario.load_revision(release.revision_id).tables
        if custom_filled:
            tables = custom_blank_filled(tables)
        stage = "대당 Capa·소요대수"
        unit_capacity = calculate_unit_capacity(
            upeh=tables["RQ_UPEH"],
            run_rate=tables["RQ_RUN_RATE"],
            vital=tables["RQ_VITAL"],
            module=tables["RQ_MODULE"],
            run_day=tables["RQ_RUN_DAY"],
            lot_ratio=tables["RQ_LOT_RATIO"],
            wf_ratio=tables["RQ_WF_RATIO"],
        )
        required = calculate_required_equipment(
            reqb=tables["RQ_REQB"],
            plan=tables["RQ_PKG_PLAN"],
            yield_data=tables["RQ_YLD"],
            chip_qty=tables["RQ_CHIP_QTY"],
            unit_capacity=unit_capacity,
            route_exceptions=route_exceptions,
        )
        this_month = today.year * 100 + today.month
        months = sorted(
            {int(month) for month in required["생산계획년월"] if int(month) >= this_month}
        )
        if not months:
            raise LookupError("이번 달 이후 소요 없음")
        stage = "설비 읽기"
        # 공식 설비 시나리오(공통 최신 + 최신 공식 발행) — 앱 화면이 새 세션에 여는 한 벌이다.
        official, cutoff, migrated_copy = read_official_equipment(data_dir / EQUIPMENT_DATABASE)
        if official is None:
            raise LookupError("설비 저장본 없음")
        # 계산은 그 시나리오에 일정이 없는 호기와 그 비가동을 뺀 세 표다(앱 계산과 같다).
        baseline_frame, equipment_frame, downtime_frame = official.calculation_frames()
        stage = "호기 구간"
        span = span_date_range(months, cutoff)
        spans = (
            build_equipment_lifecycle_spans(
                equipment_frame,
                downtime_frame,
                start_date=span[0],
                end_date=span[1],
                with_unit_share=True,
            )
            if span is not None
            else None
        )

        def plan(demand: pd.DataFrame) -> tuple[float, int, int]:
            started = time.perf_counter()
            result = plan_required_shortening(
                equipment=equipment_frame,
                downtime=downtime_frame,
                baseline=baseline_frame,
                cutoff=cutoff,
                required_equipment=demand,
                months=months,
                today=today,
                spans=spans,
            )
            seconds = time.perf_counter() - started
            units = sum(len(level.units) for level in result.levels)
            return seconds, len(result.processes), units

        stage = "공식 계획"
        official_seconds, processes, official_units = plan(required)
        stage = "가정 계획"
        token = UpehAssumption(percent, months[0], months[-1]).token(months)
        started = time.perf_counter()
        scaled = scale_required_equipment(required, token)
        scale_seconds = time.perf_counter() - started
        assumed_seconds, _, assumed_units = plan(scaled)
    except Exception as exc:  # 사본의 문구에는 공정·제품 이름이 실린다 — 단계와 종류만 남긴다
        # 종류 이름은 앱 집계와 같이 적는다 — 기준정보 연결 오류도 `ValueError`(`failure_kind`).
        raise RuntimeError(f"{stage} 실패 — {failure_kind(exc)}") from None
    assumed_total = scale_seconds + assumed_seconds
    return {
        "percent": percent,
        "months": len(months),
        "processes": processes,
        "levels": len(TARGET_LEVELS),
        "official_seconds": round(official_seconds, 3),
        "scale_seconds": round(scale_seconds, 3),
        "assumed_seconds": round(assumed_total, 3),
        "official_unit_rows": official_units,
        "assumed_unit_rows": assumed_units,
        "equipment_migrated_copy": migrated_copy,
        "scenario_custom_filled": custom_filled,
        # 0039 뒤 · 0040 전 사본(선언 표 없음 — 빈 선언으로 셈)이면 참. 0039 전 사본은 거짓이다.
        "scenario_route_exceptions_missing": route_state is None and not custom_filled,
        "route_exception_seq": 0 if route_state is None else route_state.seq,
        "route_exception_processes": len(route_exceptions),
        "verdict": (
            f"{LIMIT_SECONDS:g}초 이하 — 1 단위 곧바로 반영 그대로"
            if assumed_total <= LIMIT_SECONDS
            else f"{LIMIT_SECONDS:g}초 넘음 — % 입력을 「적용」 단추 폼으로 바꾼다"
            "(정본 개발 에이전트에게 알린다)"
        ),
    }


def copy_folder_refused(data_dir: Path) -> bool:
    """`--data-dir` 가 운영 DB 자리인가 — 저장소의 `data/` 와 그 아래, git 저장소 안.

    `benchmark_home.py`·`inspect_revision_calculations.py` 와 같은 판정이다
    (`settings.is_operational_database_place` — 운영 DB 옆에 둔 사본은 경로 한 글자 틀림이 곧 운영
    DB 다).
    """
    from capa_simulation.settings import is_operational_database_place

    folder = data_dir.expanduser().resolve()
    return is_operational_database_place(
        folder,
        (PROJECT_ROOT / "data" / SCENARIO_DATABASE, PROJECT_ROOT / "data" / EQUIPMENT_DATABASE),
    )


def _emit(text: str, output: Path | None, stream: TextIO) -> None:
    stream.write(text + "\n")
    if output is not None:
        with output.open("a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def _use_utf8_output() -> None:
    # 사내 Windows 콘솔·파이프의 기본 코드페이지(cp949)는 「—」 같은 기호를 못 쓴다.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8_output()
    args = parse_args(argv)
    output = Path(args.output) if args.output else None
    if output is not None:
        output.write_text("", encoding="utf-8")
    data_dir = Path(args.data_dir)
    if copy_folder_refused(data_dir):
        # 저장소 연결은 읽기 전용이 아니다 — 재는 동안 사용자 앱의 운영 DB 연결을 막는다.
        _emit(
            "저장소 안(data/ 포함)은 쓰지 않는다 — 저장소 밖 사본 폴더를 준다(런북 6-3)",
            output,
            sys.stderr,
        )
        return 2
    if not PERCENT_MIN <= int(args.percent) <= PERCENT_MAX:
        _emit(f"--percent 는 {PERCENT_MIN}~{PERCENT_MAX} 입니다", output, sys.stderr)
        return 2
    missing = [
        name for name in (SCENARIO_DATABASE, EQUIPMENT_DATABASE) if not (data_dir / name).exists()
    ]
    if missing:
        _emit(f"사본 폴더에 없는 파일: {', '.join(missing)}", output, sys.stderr)
        return 2
    try:
        result = measure(data_dir, percent=int(args.percent), today=date.today())
    except RuntimeError as exc:
        _emit(str(exc), output, sys.stderr)
        return 1
    _emit(json.dumps(result, ensure_ascii=False, indent=2), output, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

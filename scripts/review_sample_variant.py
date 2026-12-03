# Purpose: 검수용 합성 샘플 사본에 지문 대조 변형 장면(알림 · 멈춤 · 넉넉한 가용)을 얹는다.

"""검수용 합성 샘플의 **지문 대조 변형 표본** — 첫 표본(`generate_review_sample.py` 산출)의
두 DB 를 사본으로 옮기고 갈래마다 몇 칸만 고친다. 값을 새로 짓지 않는다(있는 합성 행을 빼거나
겹치거나 비운다).

    .venv/bin/python scripts/review_sample_variant.py --source <첫 표본>/data \\
        --out <새 뿌리>/data --variant alerts|stop|wide [--replace]

- `alerts` — 계산은 서고 알림이 서는 판. 공식 최신 리비전의 이야기 첫 칸(달 · 공정 — 소요가
  있는 칸) 가용대수 행을 빼고(확보율만 멈춤 — 산출 결과 「확보율」 탭 ST-20 · HOME HM-01 ·
  Static Capa ST-20 · 공정 Capa 상세 · 제약 시뮬레이션 멈춤), VOC 글 표의 작성자 칸 이름을
  바꾼다(VOC VO-01).
- `stop` — 계산이 멈추는 판. 공식 최신 리비전 첫 유효 달의 수율 한 행을 겹치고(생산 계획 수율
  표 멈춤 — 어느 탭이든 ST-20 · 계산 멈춤), UPEH 한 행의 CUSTOM 을 비운다(기준 정보 편집표 ·
  STEP 멈춤 ST-20).
- `wide` — 모든 리비전 · 바닥 자료의 가용대수를 50배(Static Capa 빈 결과 상자 — 둘째 표본).

**지키는 것.** 산출은 늘 저장소 밖이다(뿌리가 git 작업 트리 안이면 2). 첫 표본은 읽기만
한다(사본에서 고친다). 이미 있는 산출 DB 는 `--replace` 일 때만 덮는다. 고친 칸 수가 기대와
다르면 1 로 끝낸다.

종료 코드: 0 통과 · 1 고친 칸 수 어긋남 · 2 준비 안 됨(자리 거절 · 원본 없음 · 덮기 없음).
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

import duckdb
import review_sample_story as story

EXIT_OK: Final = 0
EXIT_CHECK_FAILED: Final = 1
EXIT_NOT_READY: Final = 2
SIMULATION_DB_NAME: Final = "capa_simulation.duckdb"
EQUIPMENT_DB_NAME: Final = "equipment_availability.duckdb"
VARIANTS: Final = ("alerts", "stop", "wide")
# VOC 글 표에서 이름을 바꿀 칸과 바꾼 이름 — 읽는 쪽(`voc_store.load_voc_posts`)이 그 칸을
# 찾지 못한다.
VOC_COLUMN: Final = "author"
VOC_COLUMN_RETIRED: Final = "author_retired"
# `wide` 의 가용대수 배수(Static Capa 의 모든 공정 · 달 확보율이 확보 기준을 넘는다).
WIDE_FACTOR: Final = 50.0


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="검수용 합성 샘플의 지문 대조 변형 표본을 만든다.")
    parser.add_argument("--source", type=Path, required=True, help="첫 표본 data 폴더(두 DB)")
    parser.add_argument("--out", type=Path, required=True, help="새 data 폴더(저장소 밖)")
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--replace", action="store_true", help="이미 있는 산출 DB 를 덮는다")
    return parser.parse_args(argv)


def official_revision(connection: duckdb.DuckDBPyConnection) -> str:
    """새 세션이 여는 리비전 — 최신 공식버전의 리비전."""
    row = connection.execute(
        "SELECT revision_id FROM app_meta.official_release ORDER BY release_no DESC LIMIT 1"
    ).fetchone()
    if row is None:
        raise SystemExit("공식버전이 없는 DB 다 — 첫 표본이 아니다")
    return str(row[0])


def first_effective_month(connection: duckdb.DuckDBPyConnection, table: str, revision: str) -> int:
    """그 리비전 프리셋 조회기간 안에서 그 표가 가진 첫 달(화면 편집표 · 계산의 첫 유효 달)."""
    row = connection.execute(
        f"""
        SELECT min(t.생산계획년월) FROM rev_data.{table} t, app_meta.scenario_preset p
        WHERE t.revision_id = ? AND p.revision_id = t.revision_id
          AND t.생산계획년월 BETWEEN p.start_month AND p.end_month
        """,
        [revision],
    ).fetchone()
    if row is None or row[0] is None:
        raise SystemExit(f"{table} 에 조회기간 안 행이 없다")
    return int(row[0])


def first_row(connection: duckdb.DuckDBPyConnection, table: str, revision: str, month: int) -> int:
    row = connection.execute(
        f"SELECT min(source_row_no) FROM rev_data.{table} "
        "WHERE revision_id = ? AND 생산계획년월 = ?",
        [revision, month],
    ).fetchone()
    assert row is not None and row[0] is not None
    return int(row[0])


def apply_alerts(connection: duckdb.DuckDBPyConnection) -> list[tuple[str, int, int]]:
    """(무엇, 고친 칸 수, 기대) — 이야기 첫 칸 가용대수 행을 빼고 VOC 작성자 칸 이름을 바꾼다."""
    revision = official_revision(connection)
    month, process = story.STORY_CELLS[0][:2]
    where = "revision_id = ? AND 생산계획년월 = ? AND 공정 = ?"
    count = connection.execute(
        f"SELECT count(*) FROM rev_data.rq_eqp_avbl WHERE {where}", [revision, month, process]
    ).fetchone()
    removed = int(count[0]) if count else 0
    connection.execute(
        f"DELETE FROM rev_data.rq_eqp_avbl WHERE {where}", [revision, month, process]
    )
    connection.execute(
        f"ALTER TABLE app_meta.voc_post RENAME COLUMN {VOC_COLUMN} TO {VOC_COLUMN_RETIRED}"
    )
    renamed = len(
        connection.execute(
            "SELECT 1 FROM information_schema.columns WHERE table_schema = 'app_meta' "
            "AND table_name = 'voc_post' AND column_name = ?",
            [VOC_COLUMN_RETIRED],
        ).fetchall()
    )
    return [
        (f"가용대수 행 뺌 {month} {process}", removed, 1),
        (f"VOC 글 칸 {VOC_COLUMN} → {VOC_COLUMN_RETIRED}", renamed, 1),
    ]


def apply_stop(connection: duckdb.DuckDBPyConnection) -> list[tuple[str, int, int]]:
    """수율 첫 유효 달 첫 행을 한 번 더 넣고(연결 키 겹침) UPEH 첫 유효 달 첫 행의 CUSTOM 을
    비운다."""
    revision = official_revision(connection)
    yield_month = first_effective_month(connection, "rq_yld", revision)
    yield_row = first_row(connection, "rq_yld", revision, yield_month)
    top = connection.execute(
        "SELECT max(source_row_no) FROM rev_data.rq_yld WHERE revision_id = ?", [revision]
    ).fetchone()
    assert top is not None
    connection.execute(
        "INSERT INTO rev_data.rq_yld SELECT * REPLACE (? AS source_row_no) FROM rev_data.rq_yld "
        "WHERE revision_id = ? AND source_row_no = ?",
        [int(top[0]) + 1, revision, yield_row],
    )
    # 수율 연결 키(`load_calculator.YIELD_KEYS` — 달 · 제품 · Stack · CUSTOM · WF 구분)가 겹친 묶음.
    doubled = connection.execute(
        "SELECT count(*) FROM (SELECT 1 FROM rev_data.rq_yld WHERE revision_id = ? "
        'GROUP BY 생산계획년월, 제품정보, Stack, CUSTOM, "WF 구분" HAVING count(*) > 1)',
        [revision],
    ).fetchone()
    upeh_month = first_effective_month(connection, "rq_upeh", revision)
    upeh_row = first_row(connection, "rq_upeh", revision, upeh_month)
    connection.execute(
        "UPDATE rev_data.rq_upeh SET CUSTOM = NULL WHERE revision_id = ? AND source_row_no = ?",
        [revision, upeh_row],
    )
    blank = connection.execute(
        "SELECT count(*) FROM rev_data.rq_upeh WHERE revision_id = ? AND CUSTOM IS NULL",
        [revision],
    ).fetchone()
    return [
        (f"수율 연결 키 겹침 {yield_month}", int(doubled[0]) if doubled else 0, 1),
        (f"UPEH CUSTOM 빈칸 {upeh_month}", int(blank[0]) if blank else 0, 1),
    ]


def apply_wide(connection: duckdb.DuckDBPyConnection) -> list[tuple[str, int, int]]:
    """모든 리비전 · 바닥 자료의 가용대수를 `WIDE_FACTOR` 배로(빈 결과 상자 — 둘째 표본)."""
    out: list[tuple[str, int, int]] = []
    for table in ("rev_data.rq_eqp_avbl", "ref_data.rq_eqp_avbl"):
        rows = connection.execute(f"SELECT count(*) FROM {table}").fetchone()
        connection.execute(f'UPDATE {table} SET "가용대수" = "가용대수" * ?', [WIDE_FACTOR])
        total = int(rows[0]) if rows else 0
        out.append((f"{table} 가용대수 ×{WIDE_FACTOR:g}", total, total))
    return out


APPLY: Final[dict[str, Callable[[duckdb.DuckDBPyConnection], list[tuple[str, int, int]]]]] = {
    "alerts": apply_alerts,
    "stop": apply_stop,
    "wide": apply_wide,
}


def build(source: Path, out: Path, *, variant: str, replace: bool) -> int:
    refusal = story.refuse_place(out)
    if refusal is not None:
        print("멈춤 — " + refusal, file=sys.stderr)
        return EXIT_NOT_READY
    names = (SIMULATION_DB_NAME, EQUIPMENT_DB_NAME)
    missing = [name for name in names if not (source / name).is_file()]
    if missing:
        print(f"멈춤 — 첫 표본 DB 가 없다: {missing} ({source})", file=sys.stderr)
        return EXIT_NOT_READY
    present = [name for name in names if (out / name).exists()]
    if present and not replace:
        print(f"멈춤 — 이미 있다(--replace 로 덮는다): {present}", file=sys.stderr)
        return EXIT_NOT_READY
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        for leftover in (out / name, out / f"{name}.wal"):
            leftover.unlink(missing_ok=True)
        shutil.copy2(source / name, out / name)
    connection = duckdb.connect(str(out / SIMULATION_DB_NAME))
    try:
        done = APPLY[variant](connection)
        connection.execute("CHECKPOINT")
    finally:
        connection.close()
    failed = False
    for what, count, expected in done:
        mark = "OK  " if count == expected else "어긋남"
        failed = failed or count != expected
        print(f"{mark} {what} — {count}(기대 {expected})")
    return EXIT_CHECK_FAILED if failed else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    return build(
        args.source.expanduser(),
        args.out.expanduser(),
        variant=str(args.variant),
        replace=bool(args.replace),
    )


if __name__ == "__main__":
    raise SystemExit(main())

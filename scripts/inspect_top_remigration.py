# Purpose: `Top` 재이관 마이그레이션을 쓰기 전에 실데이터의 전제를 읽기 전용으로 측정한다.

"""재이관을 **쓰기 전에** 재야 하는 것들.

마이그레이션 `0014` 는 `trim("WF 구분") = 'Top'` 으로 비교했는데 원천 표기가 대문자 `TOP`
이라 **운영 데이터에서 한 행도 걸리지 않았다.** 로컬 합성 표본만 `Top` 이라 검사도 조용히
통과했다. 적용된 마이그레이션은 버전 번호로 체크섬을 대조하므로 고칠 수 없고, 후속 번호로
다시 해야 한다.

**같은 실수를 번호만 태우고 반복하지 않으려고 이 스크립트를 먼저 만든다.** 후속
마이그레이션이 기대는 전제가 넷인데, 넷 다 코드가 보장하지 못하고 실데이터만 답할 수 있다.

1. `제품타입` 의 실제 표기가 `EDP-TSV` 인가. 원천 컬럼을 그대로 옮긴 값이라 코드가 정하지
   않는다. 다르면 `0014` 와 똑같은 자리에서 또 0행이 된다.
2. `제품정보` 가 **두 표기로 갈려 있다.** `build_q_core_data` 는 RQ 표를 만들기 전에
   언더스코어를 공백으로 바꾸는데(`core_data_derivation.py`) `raw_data.core_data` 는 원천을
   그대로 둔다. 둘을 글자로 맞대는 조인은 이름에 `_` 가 있는 제품에서 영영 빗나간다.
3. 한 제품이 데이터셋마다 다른 `제품타입` 을 갖거나 한쪽이 비어 있으면, 제품 단위 판별이
   HBM 행까지 끌고 간다.
4. 실제로 몇 행이 바뀌는가. 0 이면 전제가 틀린 것이고, 너무 많으면 범위를 잘못 잡은 것이다.

**읽기만 한다.** `read_only=True` 로 열어 쓰기 경로를 막았다. 제품명·고객명은 찍지 않고
**개수만** 보고한다 — `제품타입`(`HBM`·`EDP-TSV`)은 제품군 이름이라 그대로 적는다.

`ref_data` 는 데이터셋 단위, `rev_data` 는 리비전 단위다. 2026-10-06 사용자 결정(B3) 뒤 만든
데이터셋은 리비전 표(이 스크립트가 보는 표 전부)를 **`rev_data` 에만** 적고 `ref_data` 에는 사본이
없다 — 그 데이터셋은 `ref_data` 줄에서 0 이다. 그 전 데이터셋의 사본도 리비전 1 과 행 단위로
같으면 마이그레이션 `0033` 이 지웠다(2026-10-10 사용자 승인). 그래서 2·3번은 두 스키마를 따로
세고, 출력 첫머리에 사본이 남은 데이터셋 수를 함께 찍는다.

사용:

    uv run --no-sync python scripts/inspect_top_remigration.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.settings import DUCKDB_PATH  # noqa: E402

# `0014` 가 손댄 표. 두 스키마에 같은 이름으로 있다.
TABLES: tuple[str, ...] = (
    "rq_chip_eq",
    "rq_chip_qty",
    "rq_lot_ratio",
    "rq_reqb",
    "rq_upeh",
    "rq_wf_ratio",
    "rq_yld",
)

# `core_data_derivation.build_q_core_data` 의 `제품정보` 정리를 SQL 로 옮긴 것. 파생 표기와
# 원천 표기를 맞대려면 같은 규칙으로 줄여야 한다. `chr(160)` 은 RE2 의 `\s` 가 ASCII 공백만
# 뜻해 NBSP 를 잡지 못하기 때문에 따로 바꾼다 — 파이썬 `re` 는 잡으므로 그 한 글자에서 갈린다.
# **`0026_edp_top_division_retry.sql` 이 쓰는 식과 글자까지 같아야 한다.** 여기서 잰 수와
# 실제로 바뀌는 수가 갈리면 「크게 다르면 멈춘다」는 사전 점검이 쓸모없어진다.
NORMALIZED_PRODUCT = (
    "trim(regexp_replace("
    "replace(replace(replace(\"제품정보\", chr(160), ' '), '*_', ' '), '_', ' '), "
    r"'\s+', ' ', 'g'))"
)


def _rows(connection: duckdb.DuckDBPyConnection, sql: str) -> list[tuple[Any, ...]]:
    try:
        return connection.execute(sql).fetchall()
    except duckdb.Error as exc:
        print(f"    읽지 못함 — {str(exc).splitlines()[0]}")
        return []


def _scalar(connection: duckdb.DuckDBPyConnection, sql: str) -> int:
    rows = _rows(connection, sql)
    return int(rows[0][0]) if rows and rows[0][0] is not None else 0


def _ref_data_coverage(connection: duckdb.DuckDBPyConnection) -> None:
    """`ref_data` 에 리비전 표 사본이 남은 데이터셋 수 — 이 스크립트가 읽는 표 가운데 하나라도.

    결정 B3 뒤 만든 데이터셋은 사본이 없고, 그 전 것도 리비전 1 과 같은 사본은 `0033` 이 지웠다.
    `0033` 은 표마다 따로 지우므로 한 표만 세면 남은 사본을 놓친다.
    """
    total = _scalar(connection, "SELECT count(*) FROM app_meta.dataset")
    datasets = " UNION ".join(
        f"SELECT dataset_id FROM ref_data.{table}" for table in ("rq_pkg_plan", *TABLES)
    )
    covered = _scalar(connection, f"SELECT count(*) FROM ({datasets})")
    print(
        f"ref_data 에 리비전 표 사본이 남은 데이터셋 {covered:,} / 전체 {total:,} — "
        "남은 것은 리비전 1 과 달라 0033 이 남긴 사본(결함 아님), "
        "나머지는 rev_data(리비전)에만 있다"
    )
    print()


def _product_type_shapes(connection: duckdb.DuckDBPyConnection) -> None:
    print("1) `제품타입` 의 실제 표기 — 재이관이 맞대는 리터럴이 이 중에 있어야 한다")
    rows = _rows(
        connection,
        "SELECT coalesce(upper(trim(\"제품타입\")), '(비어 있음)') AS k, count(*) "
        "FROM raw_data.core_data GROUP BY 1 ORDER BY 2 DESC",
    )
    for key, count in rows:
        mark = "  <- 재이관이 찾는 값" if key == "EDP-TSV" else ""
        print(f"    {str(key):20} {int(count):>10,}행{mark}")
    if not any(str(key) == "EDP-TSV" for key, _ in rows):
        print("    ** `EDP-TSV` 가 없다. 이대로 재이관하면 또 0행이 된다. **")
    print()


def _product_name_drift(connection: duckdb.DuckDBPyConnection) -> None:
    print("2) `제품정보` 표기 어긋남 — 원천과 파생이 다른 제품이 있으면 조인이 빗나간다")
    drifted = _scalar(
        connection,
        'SELECT count(*) FROM (SELECT DISTINCT "제품정보" FROM raw_data.core_data '
        f'WHERE "제품정보" IS NOT NULL AND "제품정보" <> {NORMALIZED_PRODUCT})',
    )
    total = _scalar(
        connection,
        'SELECT count(DISTINCT "제품정보") FROM raw_data.core_data WHERE "제품정보" IS NOT NULL',
    )
    print(f"    원천 제품 {total:,}종 중 정리하면 이름이 달라지는 것 {drifted:,}종")
    if drifted:
        print("    ** 0 이 아니다. 원천 이름으로 맞대는 조인은 그 제품에서 빗나간다 —")
        print("       재이관 SQL 이 파생과 같은 규칙으로 줄여서 조인해야 한다. **")
    for schema in ("ref_data", "rev_data"):
        orphan = _scalar(
            connection,
            f'SELECT count(*) FROM {schema}.rq_pkg_plan WHERE "제품타입" IS NULL',
        )
        print(f"    {schema}.rq_pkg_plan.제품타입 빈 행 {orphan:,}개 (0013 백필이 놓친 자리)")
    print()


def _conflicting_types(connection: duckdb.DuckDBPyConnection) -> None:
    print("3) 제품 단위 판별이 위험한 자리 — 있으면 HBM 행까지 끌려간다")
    mixed = 0
    for schema, scope, unit in (
        ("ref_data", "dataset_id", "데이터셋"),
        ("rev_data", "revision_id", "리비전"),
    ):
        count = _scalar(
            connection,
            f'SELECT count(*) FROM (SELECT {scope}, "제품정보" FROM {schema}.rq_pkg_plan '
            'WHERE "제품타입" IS NOT NULL AND trim("제품타입") <> \'\' '
            f'GROUP BY {scope}, "제품정보" '
            'HAVING count(DISTINCT upper(trim("제품타입"))) > 1)',
        )
        mixed += count
        print(f"    한 {unit} 안에서 `제품타입` 이 갈리는 제품 {count:,}종 ({schema})")
    # 빈 문자열도 센다. `0026` 이 `IS NULL` 과 `trim(...) = ''` 을 같이 거르므로 여기서
    # `IS NULL` 만 보면 사전 점검과 마이그레이션의 조건이 갈린다.
    unset = _scalar(
        connection,
        "SELECT count(*) FROM raw_data.core_data "
        'WHERE "제품타입" IS NULL OR trim("제품타입") = \'\'',
    )
    print(f"    원천에 `제품타입` 이 비어 있는 행 {unset:,}개")
    if mixed or unset:
        print("    ** 0 이 아니다. 재이관이 제품 단위로 판별하면 그 제품의 HBM 행도 바뀐다 —")
        print("       가드를 두 UPDATE 에 모두 걸어야 한다. **")
    print()


def _would_change(connection: duckdb.DuckDBPyConnection) -> None:
    """`0026` 이 실제로 바꿀 행을 **두 형태 모두** 센다.

    `0026` 은 표마다 두 번 훑는다 — 계획(`rq_pkg_plan`)의 `제품타입` 으로 한 번, 계획에
    없는 제품을 원천 매핑으로 한 번. **여기서 계획 형태만 세면 실제보다 적게 나온다.**
    2026-09-21 사내 모의 계산 40,484행이 그렇게 나온 수다.

    두 형태를 따로 찍고 합계도 찍는다. 합계가 `0026` 적용 뒤 실제 변경분과 같아야 한다.
    """
    print("4) 재이관이 실제로 바꿀 행 수 (모의 계산 — 아무것도 쓰지 않는다)")
    print(
        "   계획 = `rq_pkg_plan.제품타입` 으로 찾는 행 / 원천 = 계획에 없어 원천 매핑으로 찾는 행"
    )
    print()
    plan_total = 0
    grand = 0
    for schema, scope in (("ref_data", "dataset_id"), ("rev_data", "revision_id")):
        for table in TABLES:
            plan_count = _scalar(connection, _plan_form_sql(schema, table, scope))
            both_count = _scalar(connection, _either_form_sql(schema, table, scope))
            plan_total += plan_count
            grand += both_count
            extra = both_count - plan_count
            print(
                f"    {schema}.{table:14} 계획 {plan_count:>9,}  "
                f"원천 +{extra:>8,}  합 {both_count:>9,}"
            )
        print()
    print(f"    계획 형태만 {plan_total:,}행 — 2026-09-21 사내 모의 계산(40,484)과 맞대는 수")
    print(
        f"    합계 {grand:,}행이 `TOP` 에서 `Top_e` 로 바뀐다 — "
        "**적용 뒤 실제 변경분이 이 수여야 한다**"
    )
    if grand == 0:
        print()
        print("    0 이다. **로컬 합성 DB 에서는 정상이다** — 표본의 `WF 구분` 이 원천과")
        print("    달리 `Top` 이라 `0014` 가 로컬에서는 실제로 바꿨고, 남은 `TOP` 은 HBM 이다.")
        print("    (표본이 원천과 달라 검사가 결함을 덮은 바로 그 자리다.)")
        print("    **사내에서 0 이면 전제가 틀린 것이므로** 재이관을 적용하지 말고")
        print("    1~3 번 결과를 먼저 리뷰 문서로 낸다.")
    print()


def _plan_form_sql(schema: str, table: str, scope: str) -> str:
    """`0026` 의 첫 번째 형태 — 계획의 `제품타입` 으로 찾는다."""
    return (
        f"SELECT count(*) FROM {schema}.{table} AS target WHERE "
        f"upper(trim(target.\"WF 구분\")) = 'TOP' AND {_plan_exists(schema, scope)}"
    )


def _either_form_sql(schema: str, table: str, scope: str) -> str:
    """`0026` 의 두 형태 중 **하나라도** 걸리는 행. 두 UPDATE 는 같은 행을 겹쳐 집는다."""
    return (
        f"SELECT count(*) FROM {schema}.{table} AS target WHERE "
        f"upper(trim(target.\"WF 구분\")) = 'TOP' "
        f"AND ({_plan_exists(schema, scope)} OR {_source_exists()})"
    )


def _plan_exists(schema: str, scope: str) -> str:
    """`0026` 의 `_edp_plan_products` 뷰와 같은 조건 — 한 타입뿐인 EDP-TSV 제품만."""
    return (
        f"EXISTS (SELECT 1 FROM {schema}.rq_pkg_plan AS plan "
        f"  WHERE plan.{scope} = target.{scope} "
        '    AND plan."제품정보" = target."제품정보" '
        '    AND plan."제품타입" IS NOT NULL AND trim(plan."제품타입") <> \'\' '
        f'  GROUP BY plan.{scope}, plan."제품정보" '
        '  HAVING count(DISTINCT upper(trim(plan."제품타입"))) = 1 '
        "     AND min(upper(trim(plan.\"제품타입\"))) = 'EDP-TSV')"
    )


def _source_exists() -> str:
    """`0026` 의 `_edp_source_products` 뷰와 같은 조건.

    **파생과 같은 규칙으로 줄여서** 맞댄다 — `0014` 가 여기서 또 빗나갔다.
    """
    return (
        'target."제품정보" IN ('
        f"  SELECT {NORMALIZED_PRODUCT} "
        "  FROM raw_data.core_data "
        '  WHERE "제품타입" IS NOT NULL AND trim("제품타입") <> \'\' '
        "  GROUP BY 1 "
        '  HAVING count(DISTINCT upper(trim("제품타입"))) = 1 '
        "     AND min(upper(trim(\"제품타입\"))) = 'EDP-TSV')"
    )


def main() -> int:
    # 경로는 찍지 않는다 — 이름과 예외 종류만. 출력은 리뷰 문서로 그대로 나가는데 DB 경로와
    # DuckDB 잠금 문구에는 사용자 폴더 이름이 든다.
    if not DUCKDB_PATH.exists():
        print(f"DB 파일이 없습니다: {DUCKDB_PATH.name}")
        return 1
    try:
        connection = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    except duckdb.Error as exc:
        print("DB 를 열지 못했습니다. 앱이 떠 있으면 먼저 끄세요 — DuckDB 는 배타 잠금입니다.")
        print(f"  {type(exc).__name__}")
        return 1

    print(f"파일 {DUCKDB_PATH.name}")
    print("재이관 전제 점검 — 읽기만 하고 제품명·고객명은 찍지 않는다\n")
    try:
        _ref_data_coverage(connection)
        _product_type_shapes(connection)
        _product_name_drift(connection)
        _conflicting_types(connection)
        _would_change(connection)
    finally:
        connection.close()

    print(
        "네 항목을 그대로 리뷰 문서에 옮긴다. 이 결과를 보고 정본 개발 에이전트가 재이관 "
        "SQL 을 쓴다."
    )
    print("**여기서 고치지 않는다** — 리비전은 append-only 이고, 되돌릴 수 없는 변경이다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

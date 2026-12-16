# Purpose: Bootstrap or safely replace the development Core Data initial scenario.

"""Bootstrap or safely replace the development Core Data initial scenario."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from capa_simulation.io.core_data_source import read_core_data_csv
from capa_simulation.io.excel_reader import load_reference_tables
from capa_simulation.persistence import (
    DuckDBScenarioRepository,
    ScenarioCreate,
    ScenarioPreset,
)
from capa_simulation.services.core_data_derivation import unread_change_memo, unread_change_notice
from capa_simulation.services.month_filter import available_month_range
from capa_simulation.services.reference_transformer import build_reference_tables_with_conflicts
from capa_simulation.settings import CORE_DATA_CSV_PATH, DUCKDB_PATH, PROJECT_ROOT

DEFAULT_SOURCE_CODE = "LOCAL-CORE-DATA-INITIAL"
PIPELINE_VERSION = "core-data-pandas-v5"


def _free_scenario_name(repository: DuckDBScenarioRepository, name: str) -> str:
    """시나리오명이 이미 있으면(보관본 포함) 만든 시각을 붙인다.

    저장소가 이름 중복을 막는다(2026-10-01). `--replace-existing` 의 기본 이름은 첫 실행이 만든
    시나리오 이름과 같아, 그대로 두면 README 의 교체 명령이 늘 「같은 이름」으로 멈췄다.
    """
    taken = {
        scenario.scenario_name for scenario in repository.list_scenarios(include_archived=True)
    }
    if name not in taken:
        return name
    return f"{name} ({datetime.now():%Y-%m-%d %H:%M})"


def _virtual_product_block(repository: DuckDBScenarioRepository, revision_id: str) -> str | None:
    """공식버전으로 지정할 리비전에 가상 제품이 있으면 멈추는 까닭을, 없으면 `None` 을 돌려준다.

    화면(시나리오 관리 → 공식버전 지정)은 가상 제품이 든 리비전을 확인 체크 뒤에야 지정한다.
    가상 제품은 실적과 대조할 수 없는 값이라, 이 CLI 도 같은 확인을 `--allow-virtual-products`
    로 따로 받는다.
    """
    products = repository.list_virtual_products(revision_id)
    if products.empty:
        return None
    labels = ", ".join(
        f"{product} · {stack}"
        for product, stack in zip(products["제품정보"], products["Stack"], strict=True)
    )
    return (
        f"이 리비전에는 가상 제품 {len(products):,}건이 포함되어 있습니다({labels}). "
        "실적과 대조할 수 없는 값입니다. 공식버전으로 지정하지 않았습니다 — 그대로 지정하려면 "
        "--allow-virtual-products 를 붙여 다시 실행하세요."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=DUCKDB_PATH)
    parser.add_argument("--core-data", type=Path, default=CORE_DATA_CSV_PATH)
    parser.add_argument(
        "--workbook",
        type=Path,
        default=PROJECT_ROOT / "templates" / "structure_template.xlsb",
        help="초기 RQ_DISPLAY_ORDER를 한 번 읽는 이관 전용 XLSB",
    )
    parser.add_argument("--scenario-name", default="Core Data 초기 시나리오")
    parser.add_argument("--source-code", default=DEFAULT_SOURCE_CODE)
    parser.add_argument("--source-name", default="Core_Data.csv 개발 원천")
    parser.add_argument("--revision-name", default="초기 이관 리비전")
    parser.add_argument("--release-name", default="초기 공식버전")
    parser.add_argument(
        "--replace-existing",
        action="store_true",
        help=(
            "현재 변환 계약으로 대체 시나리오를 생성·공식 발행한다 "
            "(같은 원천 코드의 기존 시나리오는 지우지 않고 목록에 남긴다)"
        ),
    )
    parser.add_argument(
        "--allow-virtual-products",
        action="store_true",
        help=(
            "기존 시나리오의 활성 리비전에 가상 제품이 있어도 공식버전으로 지정한다 "
            "(화면의 「가상 제품이 포함된 것을 확인했습니다」 체크에 해당)"
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repository = DuckDBScenarioRepository(args.database.resolve())
    applied = repository.initialize()
    if applied:
        print(f"Applied migrations: {applied}")

    existing = [
        scenario
        for scenario in repository.list_scenarios()
        if scenario.source_simulation_code == args.source_code
    ]
    if existing and not args.replace_existing:
        scenario = existing[0]
        latest = repository.latest_official_release()
        if latest is not None and latest.revision_id == scenario.active_revision_id:
            print(
                f"Already bootstrapped: {scenario.scenario_name} "
                f"r{scenario.active_revision_no}, official v{latest.release_no}"
            )
            return
        blocked = _virtual_product_block(repository, scenario.active_revision_id)
        if blocked is not None and not args.allow_virtual_products:
            print(blocked, file=sys.stderr)
            raise SystemExit(1)
        release = repository.publish_official_revision(
            scenario.scenario_id,
            scenario.active_revision_id,
            release_name=args.release_name,
            note="기존 초기 이관 시나리오의 활성 리비전을 공식버전으로 지정",
        )
        print(f"Published existing scenario as official v{release.release_no}")
        return

    core_data = read_core_data_csv(args.core_data.resolve())
    if existing:
        display_source = next(
            (scenario for scenario in existing if scenario.status == "ACTIVE"),
            existing[0],
        )
        display_order = repository.load_revision(display_source.active_revision_id).tables[
            "RQ_DISPLAY_ORDER"
        ]
    else:
        display_order = load_reference_tables(args.workbook.resolve())["RQ_DISPLAY_ORDER"]
    built = build_reference_tables_with_conflicts(core_data, display_order)
    reference_tables = built.tables
    start_month, end_month = available_month_range(
        reference_tables["RQ_PKG_PLAN"],
        "RQ_PKG_PLAN",
    )
    processes = tuple(
        sorted(
            reference_tables["RQ_REQB"]["공정"]
            .astype("string")
            .str.strip()
            .dropna()
            .unique()
            .tolist()
        )
    )
    snapshot = repository.create_scenario(
        ScenarioCreate(
            scenario_name=_free_scenario_name(repository, args.scenario_name),
            source_simulation_code=args.source_code,
            source_simulation_name=args.source_name,
            source_type=(
                "CSV_CORE_DATA_INITIAL_REFRESH" if existing else "CSV_CORE_DATA_INITIAL_BOOTSTRAP"
            ),
            pipeline_version=PIPELINE_VERSION,
        ),
        reference_tables,
        ScenarioPreset(start_month, end_month, processes),
        source_data=core_data,
        revision_name=args.revision_name,
        note=" · ".join(
            part
            for part in (
                (
                    "Core_Data.csv를 현재 RQ 경로 키 계약으로 재생성"
                    if existing
                    else "Core_Data.csv와 XLSB 표시순서의 일회성 DuckDB 초기 이관"
                ),
                unread_change_memo(built.unread_changes),
                built.blank_cs.memo(),
            )
            if part
        ),
    )
    if built.blank_cs.dropped:
        # 화면 등록과 같은 규칙 — 막지 않고 빼되, 몇 행을 뺐는지는 알리고 리비전 메모에 남긴다.
        # 「빼고 저장했습니다」 라 저장이 끝난 뒤에 찍는다.
        print(built.blank_cs.notice())
    if built.unread_changes:
        print(unread_change_notice(built.unread_changes))
    release = repository.publish_official_revision(
        snapshot.scenario.scenario_id,
        snapshot.revision.revision_id,
        release_name=args.release_name,
        note=(
            "Area·STEP·MCP 경로 키 계약을 적용한 초기 공식버전"
            if existing
            else "DuckDB 전용 런타임 전환을 위한 초기 공식버전"
        ),
    )
    # 같은 원천 코드의 이전 시나리오를 스크립트가 스스로 지우지 않는다. 무엇이 필요
    # 없는지는 사람이 판단할 일이고, 삭제는 되돌릴 수 없다.
    leftover = [
        previous for previous in existing if previous.scenario_id != snapshot.scenario.scenario_id
    ]
    print(
        f"Created {snapshot.scenario.scenario_name}: "
        f"{len(core_data):,} raw rows, {len(reference_tables['RQ_DISPLAY_ORDER']):,} "
        f"display-order rows, official v{release.release_no}, "
        f"{len(leftover)} previous scenario(s) left in the list"
    )
    if leftover:
        print("Remove them in 시나리오 관리 > Capa 시나리오 탭 > 목록 관리 if unnecessary.")


if __name__ == "__main__":
    main()

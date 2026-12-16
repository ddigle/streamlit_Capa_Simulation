# Purpose: core data pipeline 관련 정상·예외·회귀 동작을 검증한다.

import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest
from custom_key_tables import PART_A, PART_B

from capa_simulation.io.core_data_source import (
    CoreDataBatch,
    build_source_column_profile,
    core_data_hash,
    load_core_data_contract,
    normalize_core_data,
    read_core_data_csv,
)
from capa_simulation.services.core_data_derivation import (
    EQUIPMENT_CHANGE_COLUMN,
    BlankCsDrop,
    derive_q_core_data,
    plan_row_mask,
    reject_unmapped_cs_codes,
    unread_change_memo,
    unread_change_notice,
)
from capa_simulation.services.core_data_pipeline import (
    PreparedCoreDataset,
    fetch_core_data_dataset,
    prepare_core_data_dataset,
    reference_conflict_memo,
    reference_conflicts_to_csv,
    summarize_reference_conflicts,
)
from capa_simulation.services.reference_transformer import build_reference_tables
from capa_simulation.services.route_load_exceptions import NO_ROUTE_LOAD_EXCEPTIONS


def _core_data_row() -> pd.DataFrame:
    contract = load_core_data_contract()
    values: dict[str, object] = {
        column.name: (
            "기준값" if column.dtype == "string" else 1 if column.dtype == "integer" else 1.0
        )
        for column in contract.columns
    }
    values.update(
        {
            "시뮬레이션 ID": "SIM-001",
            "PLAN ID": "PLAN-001",
            "생산계획년월": 202608,
            "제품정보": "Product-A",
            "생산수량": 100.0,
            "Stack": "8H",
            "Customer": "Customer-A",
            "CS": "MP",
            "WF 구분": "Core",
            "Capa Code": "C1",
            "계획기초정보여부": "Y",
            "Area_Name": "Main",
            "공정": "Process-A",
            "소요기준": "CHIP",
            "STEP_SEQ": "P100",
            "MCP_SEQ": "1A",
            EQUIPMENT_CHANGE_COLUMN: "",
        }
    )
    return pd.DataFrame([values], columns=[column.name for column in contract.columns])


def _display_order() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "페이지 구분": ["HOME"],
            "탭 구분": ["계획"],
            "정렬우선순위": [1],
            "분류컬럼": ["제품정보"],
            "정렬방식": ["사용자지정"],
            "분류값": ["Product-A"],
            "값표시순서": [1],
            "활성여부": ["Y"],
        }
    )


def test_normalize_core_data_applies_exact_nullable_contract() -> None:
    contract = load_core_data_contract()

    normalized = normalize_core_data(_core_data_row(), contract)
    profile = build_source_column_profile(normalized)

    assert list(normalized.columns) == [column.name for column in contract.columns]
    assert len(normalized.columns) == 78
    assert str(normalized["시뮬레이션 ID"].dtype) == "string"
    assert str(normalized["생산계획년월"].dtype) == "Int64"
    assert str(normalized["생산수량"].dtype) == "Float64"
    assert len(profile) == 78
    assert profile["null_count"].sum() == 0


@dataclass(frozen=True)
class _CsvProvider:
    """`CoreDataProvider` 규약을 채우는 최소 CSV 공급자. 운영에는 CSV 공급자가 없다."""

    path: Path

    def fetch(self, simulation_code: str) -> CoreDataBatch:
        return CoreDataBatch(
            simulation_code=simulation_code,
            simulation_name="테스트 시뮬레이션",
            source_type="CSV_CORE_DATA",
            frame=read_core_data_csv(self.path),
        )


def test_csv_adapter_and_dataframe_adapter_share_the_same_pipeline(tmp_path: Path) -> None:
    csv_path = tmp_path / "Core_Data.csv"
    _core_data_row().to_csv(
        csv_path,
        index=False,
        encoding="cp949",
        quoting=csv.QUOTE_NONE,
        escapechar="\\",
    )
    provider = _CsvProvider(csv_path)

    prepared = fetch_core_data_dataset(provider, "SIM-001", _display_order())

    assert prepared.batch.source_type == "CSV_CORE_DATA"
    assert len(prepared.source_data) == 1
    assert len(prepared.reference_tables) == 16
    assert all(len(frame) == 1 for frame in prepared.reference_tables.values())
    assert prepared.reference_tables["RQ_EQP_AVBL"].loc[0, "가용대수"] == pytest.approx(0.0)


def test_dataframe_batch_does_not_depend_on_csv() -> None:
    batch = CoreDataBatch(
        simulation_code="SIM-001",
        simulation_name="사내 조회 결과",
        source_type="BIGDATAQUERY",
        frame=_core_data_row(),
    )

    prepared = prepare_core_data_dataset(batch, _display_order())

    assert prepared.batch.source_type == "BIGDATAQUERY"
    assert prepared.reference_tables["RQ_PKG_PLAN"].loc[0, "생산수량"] == pytest.approx(100.0)


def test_product_information_marker_is_normalized_before_rq_derivation() -> None:
    source = _core_data_row()
    source.loc[0, "제품정보"] = "Product*_A"

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    assert prepared.source_data.loc[0, "제품정보"] == "Product*_A"
    assert prepared.reference_tables["RQ_PKG_PLAN"].loc[0, "제품정보"] == "Product A"
    assert prepared.reference_tables["RQ_REQB"].loc[0, "제품정보"] == "Product A"


def test_product_information_underscores_are_normalized_before_rq_derivation() -> None:
    source = _core_data_row()
    source.loc[0, "제품정보"] = "Product_A__SE"

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    assert prepared.source_data.loc[0, "제품정보"] == "Product_A__SE"
    assert prepared.reference_tables["RQ_PKG_PLAN"].loc[0, "제품정보"] == "Product A SE"
    assert prepared.reference_tables["RQ_REQB"].loc[0, "제품정보"] == "Product A SE"


def test_area_name_is_normalized_before_rq_derivation() -> None:
    source = _core_data_row()
    source.loc[0, "Area_Name"] = " MAIN "

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    for table_name in ("RQ_UPEH", "RQ_LOT_RATIO", "RQ_WF_RATIO", "RQ_REQB"):
        assert prepared.reference_tables[table_name].loc[0, "Area_Name"] == "Main"


def test_a_process_name_that_differs_only_by_spaces_is_one_process_before_derivation() -> None:
    """원천의 `P1`·`P1 ` 은 계산에서 같은 공정이다 — 등록도 표를 만들기 전에 한 공정으로 맞춘다.

    표는 원래 글자로 접고 계산(`unit_capacity._join_reference`)은 공백을 떼고 붙인다. 같은 달·공정·
    양산구분을 두 제품이 공백만 다르게 적으면 `RQ_RUN_RATE` 가 같은 키 두 행으로 저장돼, 등록은
    되는데 그 리비전의 대당 Capa 가 「연결 키가 중복되었습니다」 로 늘 멈췄다(샘플 관측 — 합성
    시드를 복제).
    """
    from capa_simulation.services.builtin_seed import (
        builtin_seed_processes,
        load_builtin_display_order,
    )
    from capa_simulation.services.unit_capacity import calculate_unit_capacity

    source = _seed_source()
    copy = source.loc[source["제품정보"].eq("DEMO_PRODUCT_A")].copy()
    copy["제품정보"] = "DEMO_PRODUCT_C"
    copy["공정"] = copy["공정"] + " "
    tables = build_reference_tables(
        pd.concat([source, copy], ignore_index=True), load_builtin_display_order()
    )

    for table_name in ("RQ_RUN_RATE", "RQ_VITAL", "RQ_MODULE", "RQ_RUN_DAY", "RQ_UPEH"):
        assert set(tables[table_name]["공정"]) == set(builtin_seed_processes()), table_name
    result = calculate_unit_capacity(
        upeh=tables["RQ_UPEH"],
        run_rate=tables["RQ_RUN_RATE"],
        vital=tables["RQ_VITAL"],
        module=tables["RQ_MODULE"],
        run_day=tables["RQ_RUN_DAY"],
        lot_ratio=tables["RQ_LOT_RATIO"],
        wf_ratio=tables["RQ_WF_RATIO"],
    )
    # 제품정보의 `_` 는 파생 경계에서 빈칸이 된다.
    assert {"DEMO PRODUCT A", "DEMO PRODUCT C"} <= set(result["제품정보"])


def test_wf_division_spellings_that_differ_only_in_case_become_one_value_before_derivation() -> (
    None
):
    """P8 — 대소문자·앞뒤 공백만 다른 `WF 구분` 은 파생 경계에서 한 표기로 맞춘다.

    계산의 조인은 표기를 글자 그대로 맞대는 곳(부하량 ↔ `RQ_REQB`, 수율)과 대소문자를 없애고
    맞대는 곳(Dummy·PKG Buffer 판정)이 섞여 있다. 원천 한 벌에 `Core`·`CORE` 가 함께 오면
    `RQ_CHIP_QTY` 가 두 줄이 되어 계획이 두 번 펼쳐지고, 한쪽 표기의 부하량은 경로에 닿지 않는다.
    고르는 표기는 가장 많이 쓰인 것이다(같으면 글자 차례 앞) — 원천 표기를 지어내지 않는다.
    """
    from capa_simulation.services.required_equipment import calculate_required_equipment
    from capa_simulation.services.unit_capacity import calculate_unit_capacity

    source = pd.concat([_core_data_row()] * 3, ignore_index=True)
    source["계획기초정보여부"] = ["Y", "N", "N"]
    source["WF 구분"] = pd.array(["Core", "CORE", " CORE "], dtype="string")
    source["공정"] = pd.array(["Process-A", "Process-B", "Process-C"], dtype="string")

    tables = build_reference_tables(source, _display_order())

    for table_name in (
        "RQ_YLD",
        "RQ_CHIP_QTY",
        "RQ_CHIP_EQ",
        "RQ_UPEH",
        "RQ_LOT_RATIO",
        "RQ_WF_RATIO",
        "RQ_REQB",
    ):
        assert set(tables[table_name]["WF 구분"]) == {"CORE"}, table_name
    assert len(tables["RQ_CHIP_QTY"]) == 1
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
        tables["RQ_REQB"],
        tables["RQ_PKG_PLAN"],
        tables["RQ_YLD"],
        tables["RQ_CHIP_QTY"],
        unit_capacity,
        route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS,
    )
    # 세 공정 모두 같은 계획 100 의 부하를 받는다(구분_Chip·수율 1.0). 두 번 펼쳐지지도 않는다.
    assert required["부하량"].tolist() == [100.0, 100.0, 100.0]


def test_a_plan_flag_with_blanks_or_lowercase_still_marks_a_plan_row() -> None:
    """P8 — `계획기초정보여부` 는 앞뒤 공백을 떼고 대문자로 맞춘 뒤 `Y` 를 본다.

    글자 그대로 `Y` 만 보면 ` y ` 로 온 계획 행이 PKG PLAN 에서 말없이 빠진다.
    """
    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["생산계획년월"] = [202608, 202609]
    source["계획기초정보여부"] = pd.array([" y ", "Y"], dtype="string")

    tables = build_reference_tables(source, _display_order())

    assert sorted(tables["RQ_PKG_PLAN"]["생산계획년월"].tolist()) == [202608, 202609]


def test_cs_codes_map_to_the_two_production_classes_after_trimming_and_casing() -> None:
    """MP·CS 는 양산, ER 은 ER — 앞뒤 공백·소문자는 맞춘 뒤 대조하고 CS 키도 그 값으로 남긴다."""
    source = pd.concat([_core_data_row()] * 6, ignore_index=True)
    source["생산계획년월"] = [202608, 202609, 202610, 202611, 202612, 202701]
    source["CS"] = ["MP", " cs ", "er", "ER ", "CB", " cb"]

    tables = build_reference_tables(source, _display_order())

    plan = tables["RQ_PKG_PLAN"].sort_values("생산계획년월")
    assert plan["CS"].tolist() == ["MP", "CS", "ER", "ER", "CB", "CB"]
    # `CB` 는 사내 1월 시나리오에 새로 온 코드로 양산이다(2026-09-30 사용자 결정).
    assert plan["양산구분"].tolist() == ["양산", "양산", "ER", "ER", "양산", "양산"]


@pytest.mark.parametrize(
    ("codes", "expected"),
    [
        # 규칙에 없는 새 코드는 코드 이름과 행 수(계획 행 수)를 알린다 — 사내 1월 시나리오의 `CB`
        # 가 이 문구 없이 막혔다(2026-09-30). CB 자체는 이제 규칙에 있다(양산).
        (["MP", "ZX", "ZX"], "`ZX` 2행(계획 2행)"),
        # 빈 CS 는 막지 않고 빼므로(2026-10-27) 함께 와도 규칙 밖 코드만 센다.
        (["MP", "", "ZX", None, "  "], "`ZX` 1행(계획 1행)"),
    ],
)
def test_an_unmapped_cs_code_is_named_before_any_table_is_built(
    codes: list[str | None], expected: str
) -> None:
    """예전에는 첫 표 검사에서 「업무 키에 null 또는 빈값이 있습니다: 양산구분」으로만 멈췄다."""
    source = pd.concat([_core_data_row()] * len(codes), ignore_index=True)
    source["생산계획년월"] = [202608 + index for index in range(len(codes))]
    source["CS"] = pd.array(codes, dtype="string")

    with pytest.raises(ValueError, match="양산구분\\(양산·ER\\) 규칙에 없는") as caught:
        build_reference_tables(source, _display_order())

    message = str(caught.value)
    assert expected in message
    assert "MP, CS, CB, ER" in message
    assert "업무 키에 null" not in message
    assert "(빈값)" not in message


def _blank_cs_source(codes: list[str | None], plan_flags: list[str]) -> pd.DataFrame:
    """행마다 다른 달·CS·계획 표시를 단 원천. 키가 겹치지 않아 충돌 없이 표가 선다."""
    source = pd.concat([_core_data_row()] * len(codes), ignore_index=True)
    source["생산계획년월"] = [202608 + index for index in range(len(codes))]
    source["CS"] = pd.array(codes, dtype="string")
    source["계획기초정보여부"] = pd.array(plan_flags, dtype="string")
    return source


def test_rows_with_a_blank_cs_are_dropped_and_counted_instead_of_blocking() -> None:
    """CS 가 빈 행(빈 글자·공백뿐·NULL)은 양산구분을 정할 수 없어 표에서 빼고 등록을 잇는다.

    사내 원천에 CS 가 빈 행이 와서 양산구분이 비고 저장이 막혔다(2026-10-27 사용자 결정 — 그 행은
    빼고 저장). 뺀 수와 그 가운데 계획 행 수는 결과 알림·리비전 메모로 올라가고, 원천 스냅샷에는
    받은 행이 그대로 남는다.
    """
    source = _blank_cs_source(["MP", "", "  ", None, "ER"], ["Y", "Y", "N", "Y", "N"])

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    assert prepared.blank_cs == BlankCsDrop(rows=3, plan_rows=2)
    tables = prepared.reference_tables
    assert tables["RQ_PKG_PLAN"]["생산계획년월"].tolist() == [202608]
    assert sorted(tables["RQ_REQB"]["생산계획년월"].tolist()) == [202608, 202612]
    for name in ("RQ_PKG_PLAN", "RQ_UPEH", "RQ_RUN_RATE", "RQ_VITAL", "RQ_REQB"):
        assert tables[name]["양산구분"].notna().all(), name
        assert set(tables[name]["양산구분"]) <= {"양산", "ER"}, name
    # 원천 스냅샷은 받은 그대로다 — 빼는 것은 표를 만드는 작업 프레임뿐이다.
    assert len(prepared.source_data) == 5
    assert prepared.source_data["CS"].isna().sum() == 1
    assert prepared.blank_cs.route_rows == 1
    assert prepared.blank_cs.notice() == (
        "CS 가 빈 행 3개(계획 2행 · 경로 1행)는 양산구분(양산·ER)을 정할 수 없어 빼고 "
        "저장했습니다. 뺀 계획 행의 생산수량은 부하량·소요대수에 들지 않습니다. 계산 표에서만 "
        "뺐고, 받은 원천 행(Admin Area 「원천 품질」)은 그대로 남습니다."
    )
    assert prepared.blank_cs.memo() == "CS 빈 행 3개(계획 2행 · 경로 1행) 뺌"


def test_without_a_blank_cs_nothing_is_dropped_or_said() -> None:
    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=_core_data_row(),
        ),
        _display_order(),
    )

    assert prepared.blank_cs == BlankCsDrop()
    assert not prepared.blank_cs.dropped
    assert (prepared.blank_cs.notice(), prepared.blank_cs.memo()) == ("", "")


def test_conflict_row_numbers_still_name_the_source_rows_after_a_blank_cs_drop() -> None:
    """빼도 행 번호를 다시 매기지 않는다 — 충돌 보고서의 원천행번호가 받은 원천의 행을 가리킨다."""
    source = pd.concat([_core_data_row()] * 3, ignore_index=True)
    source["CS"] = pd.array([None, "MP", "MP"], dtype="string")
    source.loc[2, "생산수량"] = 200.0

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    plan_conflicts = prepared.reference_conflicts.loc[
        prepared.reference_conflicts["RQ테이블"].eq("RQ_PKG_PLAN")
    ]
    assert plan_conflicts["후보원천행번호"].tolist() == ["2 | 3"]
    assert plan_conflicts["선택원천행번호"].tolist() == [2]
    assert prepared.blank_cs == BlankCsDrop(rows=1, plan_rows=1)


def _seed_source() -> pd.DataFrame:
    """내장 합성 시드의 원천(샘플 관측 — 제품 둘 × 12달, 계획 행 하나에 CHIP·WF 경로 행 셋)."""
    from capa_simulation.services.builtin_seed import build_builtin_seed_dataset

    return build_builtin_seed_dataset().source_data.copy()


def _product_routes(source: pd.DataFrame, product: str, basis: str) -> pd.Series:
    return source["제품정보"].eq(product) & source["소요기준"].eq(basis).fillna(False)


def test_dropping_only_route_rows_names_the_plan_lines_that_lose_a_route() -> None:
    """계획 행을 하나도 빼지 않아도 경로 행을 빼면 남은 계획의 소요대수가 줄 수 있다.

    합성 시드에서 `DEMO_PRODUCT_A` 의 WF 경로 행 12개만 CS 를 비우면 계획은 12줄 그대로인데
    `DEMO_Wafer_Inspect` 로 가는 그 제품의 부하가 경로를 잃는다. 계산은 이 부하를 「그 소요기준·WF
    구분 경로 없음」(세지 않는 사유)으로 두어 소요대수 밖 수요 경고에 잡히지 않으므로, 등록 알림·
    메모가 그 계획 줄 수를 따로 적는다.
    """
    source = _seed_source()
    source.loc[_product_routes(source, "DEMO_PRODUCT_A", "WF"), "CS"] = None

    blank_cs = derive_q_core_data(source).blank_cs

    assert blank_cs == BlankCsDrop(rows=12, plan_rows=0, plans_missing_routes=12)
    assert blank_cs.route_rows == 12
    assert blank_cs.memo() == "CS 빈 행 12개(계획 0행 · 경로 12행) 뺌 · 경로 일부 빠진 계획 12줄"
    notice = blank_cs.notice()
    assert (
        "남은 계획 12줄은 같은 달·제품의 경로 행이 함께 빠져, 그 경로 공정의 소요대수가 줄 수"
        in notice
    )
    assert "「소요대수에 들지 않은 수요」 경고에 잡히지 않을 수 있습니다" in notice
    # 계획 행을 빼지 않았으면 생산수량 문장은 없다.
    assert "뺀 계획 행의 생산수량" not in notice


def test_the_routes_that_lose_their_plan_demand_stay_silent_in_the_exclusion_counts() -> None:
    """위 경우를 계산에 돌리면 그 공정의 소요대수가 줄어도 소요대수 밖 수요 건수는 모두 0 이다.

    등록 알림이 경로 일부 빠진 계획 줄을 따로 세는 까닭이다(합성 시드 — 샘플 관측).
    """
    from capa_simulation.services.builtin_seed import load_builtin_display_order
    from capa_simulation.services.required_equipment import (
        RequiredExclusionCounts,
        required_exclusion_counts,
    )
    from capa_simulation.services.simulation_cache import full_capacity_outcome

    def wafer_inspect_total(source: pd.DataFrame) -> tuple[float, RequiredExclusionCounts]:
        tables = build_reference_tables(source, load_builtin_display_order())
        outcome = full_capacity_outcome(tables, tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
        required = outcome.required_equipment
        assert outcome.error is None and required is not None
        total = float(required.loc[required["공정"].eq("DEMO_Wafer_Inspect"), "소요대수"].sum())
        return total, required_exclusion_counts(required)

    source = _seed_source()
    before, _ = wafer_inspect_total(source)
    source.loc[_product_routes(source, "DEMO_PRODUCT_A", "WF"), "CS"] = " "
    after, counts = wafer_inspect_total(source)

    assert 0 < after < before
    assert counts == RequiredExclusionCounts()


def test_blank_cs_copies_of_routes_the_plans_still_have_lose_nothing() -> None:
    """같은 경로가 CS 있는 행으로 남아 있으면 경로를 잃은 계획이 아니다 — 경고 문장을 붙이지 않는다.

    맞대기는 계산처럼 앞뒤 공백·대소문자를 무시하고 소요기준 `Wafer` 를 `WF` 로 본다.
    """
    source = _seed_source()
    copies = source.loc[_product_routes(source, "DEMO_PRODUCT_A", "WF")].assign(
        CS="  ", 소요기준="Wafer", Area_Name=" MAIN ", **{"WF 구분": "CORE"}
    )
    source = pd.concat([source, copies], ignore_index=True)

    blank_cs = derive_q_core_data(source).blank_cs

    assert blank_cs == BlankCsDrop(rows=12, plan_rows=0, plans_missing_routes=0)
    assert blank_cs.memo() == "CS 빈 행 12개(계획 0행 · 경로 12행) 뺌"
    assert "남은 계획" not in blank_cs.notice()


def test_a_blank_cs_route_of_one_part_is_not_covered_by_the_other_part() -> None:
    """경로를 잃은 계획 줄은 부품(CUSTOM)마다 맞댄다 — 한 제품의 부품 A 경로 행만 CS 가 비고 부품 B
    는 같은 경로를 CS 있는 행으로 가지면, A 의 계획 줄은 그대로 경로를 잃은 줄이다. 맞대는 키
    (`_ROUTE_OWNER_KEYS`)에서 CUSTOM 이 빠지면 A 의 줄이 B 의 경로를 제 것으로 보아 셈에서 빠진다
    (합성 시드의 한 제품을 두 부품으로 — 샘플 관측)."""
    source = _seed_source()
    product = source["제품정보"].eq("DEMO_PRODUCT_A")
    source = pd.concat(
        [
            source.loc[~product],
            source.loc[product].assign(CUSTOM=PART_A),
            source.loc[product].assign(CUSTOM=PART_B),
        ],
        ignore_index=True,
    )
    part_a_routes = _product_routes(source, "DEMO_PRODUCT_A", "WF") & source["CUSTOM"].eq(PART_A)
    source.loc[part_a_routes, "CS"] = None

    blank_cs = derive_q_core_data(source).blank_cs

    part_a_plans = plan_row_mask(source) & source["CUSTOM"].eq(PART_A)
    assert blank_cs == BlankCsDrop(
        rows=int(part_a_routes.sum()), plan_rows=0, plans_missing_routes=int(part_a_plans.sum())
    )


def test_a_whole_plan_line_with_a_blank_cs_is_counted_as_plan_not_as_lost_routes() -> None:
    """계획 행과 경로 행이 함께 비면 「계획 m행」에 들 뿐, 경로 일부 빠진 계획으로 세지 않는다.

    그 달·제품의 계획 줄이 통째로 빠져 맞댈 남은 계획 줄이 없다(합성 시드 — 샘플 관측).
    """
    source = _seed_source()
    line = source["제품정보"].eq("DEMO_PRODUCT_A") & source["생산계획년월"].eq(202601)
    source.loc[line, "CS"] = ""

    blank_cs = derive_q_core_data(source).blank_cs

    assert blank_cs == BlankCsDrop(rows=4, plan_rows=1, plans_missing_routes=0)
    assert blank_cs.memo() == "CS 빈 행 4개(계획 1행 · 경로 3행) 뺌"


def test_an_underived_frame_with_a_blank_cs_still_names_the_blank_code() -> None:
    """파생을 거치지 않은 프레임이 오면 빈 CS 를 `(빈값)` 으로 적는다 — 코드 자리가 비지 않게."""
    core = pd.DataFrame(
        {
            "CS": pd.array([None, "  ", "MP", "ZX"], dtype="string"),
            "양산구분": pd.array([None, None, "양산", None], dtype="string"),
            "계획기초정보여부": pd.array(["Y", "N", "Y", "Y"], dtype="string"),
        }
    )

    with pytest.raises(ValueError) as caught:
        reject_unmapped_cs_codes(core)

    message = str(caught.value)
    assert "`(빈값)` 2행(계획 1행)" in message
    assert "`ZX` 1행(계획 1행)" in message


@pytest.mark.parametrize(
    ("codes", "plan_flags", "expected"),
    [
        # 모든 행의 CS 가 비면 빼고 남는 행이 없다 — 빈 시나리오 대신 까닭을 알리고 막는다.
        ([None, "", "  "], ["Y", "N", "N"], "원천 3행의 CS 가 모두 비어"),
        # 경로 행은 남아도 계획 행이 모두 비면 생산계획이 남지 않는다.
        ([None, " ", "MP"], ["Y", "Y", "N"], "계획 행(계획기초정보여부 = Y) 2행의 CS 가 모두 비어"),
    ],
)
def test_a_blank_cs_drop_that_leaves_nothing_to_save_is_refused(
    codes: list[str | None], plan_flags: list[str], expected: str
) -> None:
    source = _blank_cs_source(codes, plan_flags)

    with pytest.raises(ValueError, match="CS 가 모두 비어") as caught:
        build_reference_tables(source, _display_order())

    message = str(caught.value)
    assert expected in message
    assert "저장하지 않았습니다" in message
    assert "업무 키에 null" not in message


def _prepare(source: pd.DataFrame) -> PreparedCoreDataset:
    return prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_conflicting_business_keys_keep_the_ranked_row_in_either_order_and_report_all_tables(
    reverse: bool,
) -> None:
    """같은 키의 두 원천 행은 원천 행 순위 하나로 고른다 — 정순 · 역순 어느 차례로 와도 같은 행이다.

    두 행은 `생산수량`(100 · 200)에서 먼저 갈린다(구분 칸이 같고, 그다음 칸 차례에서 앞선다). 그래서
    `RQ_YLD` 도 그 행(수율 1.0)을 고른다 — 표마다 작은 값을 고르는 것이 아니라 행 하나를 고른다.
    """
    source = pd.concat([_core_data_row(), _core_data_row()], ignore_index=True)
    source.loc[1, "생산수량"] = 200.0
    source.loc[1, "EDS_수율"] = 0.8
    if reverse:
        source = source.iloc[::-1].reset_index(drop=True)
    winner_row = 2 if reverse else 1

    prepared = _prepare(source)
    conflicts = prepared.reference_conflicts
    summary = summarize_reference_conflicts(conflicts)

    assert prepared.reference_tables["RQ_PKG_PLAN"].loc[0, "생산수량"] == pytest.approx(100.0)
    assert prepared.reference_tables["RQ_YLD"].loc[0, "EDS_수율"] == pytest.approx(1.0)
    assert conflicts["RQ테이블"].tolist() == ["RQ_PKG_PLAN", "RQ_YLD"]
    assert conflicts["선택원천행번호"].tolist() == [winner_row, winner_row]
    assert conflicts["후보원천행번호"].tolist() == [
        f"{winner_row} | {3 - winner_row}",
        f"{winner_row} | {3 - winner_row}",
    ]
    assert conflicts["임시제외행수"].tolist() == [1, 1]
    # 같은 부품(구분 칸이 모두 같음)이 두 번 실린 재적재라 원인은 「그 밖」이다.
    assert conflicts["키밖구분"].tolist() == ["그 밖", "그 밖"]
    assert summary[["RQ테이블", "충돌 업무키 그룹수"]].to_dict("records") == [
        {"RQ테이블": "RQ_PKG_PLAN", "충돌 업무키 그룹수": 1},
        {"RQ테이블": "RQ_YLD", "충돌 업무키 그룹수": 1},
    ]
    csv_bytes = reference_conflicts_to_csv(conflicts)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    assert "RQ_PKG_PLAN" in csv_bytes.decode("utf-8-sig")


def test_exact_duplicate_business_keys_are_removed_without_conflict_report() -> None:
    source = pd.concat([_core_data_row(), _core_data_row()], ignore_index=True)

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    assert len(prepared.reference_tables["RQ_PKG_PLAN"]) == 1
    assert prepared.reference_conflicts.empty


def test_route_sequences_distinguish_step_specific_capacity_references() -> None:
    source = pd.concat([_core_data_row(), _core_data_row()], ignore_index=True)
    source.loc[1, "STEP_SEQ"] = "P200"
    source.loc[1, "MCP_SEQ"] = "2A"
    source.loc[1, "UPEH"] = 2.0
    source.loc[1, "Lot 측정률"] = 0.8
    source.loc[1, "WF측정률"] = 0.9

    tables = build_reference_tables(source, _display_order())

    assert tables["RQ_UPEH"][["STEP_SEQ", "MCP_SEQ", "UPEH"]].to_dict("records") == [
        {"STEP_SEQ": "P100", "MCP_SEQ": "1A", "UPEH": 1.0},
        {"STEP_SEQ": "P200", "MCP_SEQ": "2A", "UPEH": 2.0},
    ]
    assert len(tables["RQ_LOT_RATIO"]) == 2
    assert len(tables["RQ_WF_RATIO"]) == 2


def test_reqb_rows_that_differ_only_in_spelling_are_registered_once() -> None:
    """등록도 계산과 같은 정규화로 경로를 접는다(사내 감사 P4).

    원래 글자 그대로만 접으면 `WF`·`Wafer`, 앞뒤 공백만 다른 행이 둘로 남고, 계산이 그 둘을 같은
    경로로 세어 소요대수가 두 배가 된다. 남는 행은 원천 행 순위가 앞선 행의 원래 표기다.
    """
    source = pd.concat([_core_data_row()] * 3, ignore_index=True)
    source["소요기준"] = pd.array(["WF", "Wafer", "WF"], dtype="string")
    source["공정"] = pd.array(["Process-A", "Process-A", " Process-A "], dtype="string")

    reqb = build_reference_tables(source, _display_order())["RQ_REQB"]

    assert reqb[["공정", "소요기준"]].to_dict("records") == [
        {"공정": "Process-A", "소요기준": "WF"}
    ]


@pytest.mark.parametrize("spellings", [["WF", "Wafer"], ["Wafer", "WF"]])
def test_reqb_spelling_variants_store_the_same_spelling_in_either_source_order(
    spellings: list[str],
) -> None:
    """표기만 다른 경로 형제는 원천 행 순위로 하나가 남는다 — 정순 · 역순이 같은 표기를 저장한다."""
    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["소요기준"] = pd.array(spellings, dtype="string")

    reqb = build_reference_tables(source, _display_order())["RQ_REQB"]

    assert reqb["소요기준"].tolist() == ["WF"]


def test_reqb_route_keeps_its_first_appearance_slot_when_a_later_sibling_ranks_first() -> None:
    """같은 경로가 Pack Code 만 다른 원천 행으로 두 번 오면 경로 자리는 처음 나온 차례다."""
    source = pd.concat([_core_data_row()] * 3, ignore_index=True)
    source["Pack Code"] = pd.array(["P2", "P9", "P1"], dtype="string")
    source["STEP_SEQ"] = pd.array(["P100", "P200", "P100"], dtype="string")

    reqb = build_reference_tables(source, _display_order())["RQ_REQB"]

    assert reqb["STEP_SEQ"].tolist() == ["P100", "P200"]


def _equipment_counts(source: pd.DataFrame) -> list[tuple[float | None, ...]]:
    """달마다 (월, 보유, 대여, 가용) — 세 표를 달 차례로 세운 값이고 빈 값은 None 이다."""
    tables = build_reference_tables(source, _display_order())
    merged = (
        tables["RQ_EQP_OWN"]
        .merge(tables["RQ_EQP_LENT"], on=["생산계획년월", "공정"])
        .merge(tables["RQ_EQP_AVBL"], on=["생산계획년월", "공정"])
        .sort_values("생산계획년월")
    )
    columns = ["생산계획년월", "설비보유", "설비대여평가", "가용대수"]
    return [
        tuple(None if pd.isna(value) else float(value) for value in row)
        for row in merged[columns].itertuples(index=False, name=None)
    ]


def test_the_equipment_change_count_is_added_to_owned_and_available() -> None:
    """원천 변화대수는 총 보유에 더하고 가용은 그 보유에서 대여를 뺀다 — 늘면 양수, 줄면 음수다.

    빈 값(NULL · 빈 글자 · 공백뿐)과 0 은 더하지 않은 것과 같고, 수를 글자로 받아도 같다. 빈 대여는
    0 대라 가용이 변화대수를 더한 보유 그대로다. 빈 보유는 변화대수가 있어도 모르는 값이다.
    """
    changes = ["2", "-1.5", None, "", "  ", "0", " 3.0 ", "4"]
    source = pd.concat([_core_data_row()] * len(changes), ignore_index=True)
    source["생산계획년월"] = [202601 + index for index in range(len(changes))]
    source["설비보유"] = [10.0] * 7 + [None]
    source["설비대여평가"] = [3.0] * 6 + [None, 3.0]
    source[EQUIPMENT_CHANGE_COLUMN] = pd.array(changes, dtype="string")

    assert _equipment_counts(source) == [
        (202601, 12.0, 3.0, 9.0),
        (202602, 8.5, 3.0, 5.5),
        (202603, 10.0, 3.0, 7.0),
        (202604, 10.0, 3.0, 7.0),
        (202605, 10.0, 3.0, 7.0),
        (202606, 10.0, 3.0, 7.0),
        (202607, 13.0, 0.0, 13.0),
        (202608, None, 3.0, None),
    ]


def test_a_source_without_change_counts_derives_the_same_sixteen_tables() -> None:
    """변화대수 칸이 빈 원천은 0 을 적은 원천과 16표가 글자 하나 다르지 않다 — 빈 글자로 받아 둔
    코드를 다시 파생해도 숫자가 바뀌지 않는다. 변화대수가 들면 보유 · 가용 두 표만 바뀐다."""
    source = _seed_source()

    def tables(change: object) -> dict[str, pd.DataFrame]:
        changed = source.assign(
            **{EQUIPMENT_CHANGE_COLUMN: pd.Series(change, index=source.index, dtype="string")}
        )
        return build_reference_tables(changed, _display_order())

    blank, zero, two = tables(""), tables("0"), tables("2")

    for name, table in blank.items():
        pd.testing.assert_frame_equal(zero[name], table, obj=name)
    changed_tables = {name for name, table in blank.items() if not two[name].equals(table)}
    assert changed_tables == {"RQ_EQP_OWN", "RQ_EQP_AVBL"}
    for name, column in (("RQ_EQP_OWN", "설비보유"), ("RQ_EQP_AVBL", "가용대수")):
        assert (two[name][column] - blank[name][column]).tolist() == pytest.approx(
            [2.0] * len(blank[name])
        ), name


def test_an_unreadable_equipment_change_count_is_zero_and_counted() -> None:
    """수로 못 읽는 글자(무한대 포함)는 0 대로 보고 그 칸 수를 센다 — 등록 알림 · 메모가 그 수를
    적고 값은 싣지 않는다. CS 가 비어 빠지는 행의 글자는 세지 않는다(표에 들지 않는 행이다)."""
    changes = ["1", "DEMO_글자", "inf", "nan", "", None, "2"]
    source = pd.concat([_core_data_row()] * len(changes), ignore_index=True)
    source["생산계획년월"] = [202601 + index for index in range(len(changes))]
    source["설비보유"] = 10.0
    source["설비대여평가"] = 3.0
    source[EQUIPMENT_CHANGE_COLUMN] = pd.array(changes, dtype="string")

    assert [row[1] for row in _equipment_counts(source)] == [
        11.0,
        10.0,
        10.0,
        10.0,
        10.0,
        10.0,
        12.0,
    ]
    derived = derive_q_core_data(source)
    assert derived.unread_changes == 3
    for text in (unread_change_notice(3), unread_change_memo(3)):
        assert "3칸" in text and "DEMO_글자" not in text
    assert unread_change_notice(0) == unread_change_memo(0) == ""

    source["CS"] = ["MP", "", "MP", "MP", "MP", "MP", "MP"]
    assert derive_q_core_data(source).unread_changes == 2


def test_a_change_count_that_pushes_available_below_zero_stops_the_securement_rate() -> None:
    """변화대수를 더한 대수가 음수여도 0 으로 자르지 않는다 — 대여가 보유보다 큰 원천과 같은 자리
    (확보율 계산)에서 같은 글로 멈춘다."""
    from capa_simulation.services.securement_rate import calculate_securement_rate

    source = _core_data_row()
    source["설비보유"] = 2.0
    source["설비대여평가"] = 1.0
    source[EQUIPMENT_CHANGE_COLUMN] = "-4"

    assert _equipment_counts(source) == [(202608, -2.0, 1.0, -3.0)]
    required = pd.DataFrame({"생산계획년월": [202608], "공정": ["Process-A"], "소요대수": [1.0]})
    with pytest.raises(ValueError, match="가용대수 값은 0 이상이어야 합니다"):
        calculate_securement_rate(
            build_reference_tables(source, _display_order())["RQ_EQP_AVBL"], required
        )


@pytest.mark.parametrize(
    ("owned", "change", "lent"),
    [
        (10.1, "0.2", 10.3),
        (0.3, "-0.1", 0.2),
        (10 / 3, "0.2", 53 / 15),
        (0.1 + 0.2, "-0.3", 0.0),
        (0.7 - 0.4, "-0.3", 0.0),
    ],
)
def test_fractional_counts_that_cancel_out_leave_exactly_zero_available(
    owned: float, change: str, lent: float
) -> None:
    """보유 + 변화대수 = 대여인 소수 대수는 가용이 딱 0 이다 — 더하기의 이진 찌꺼기로 음수가 되어
    확보율이 멈추지 않는다. 소수가 9자리보다 긴 대여(3 으로 나눈 값)도 같고 `-0.0` 도 없다."""
    from capa_simulation.services.securement_rate import calculate_securement_rate

    source = _core_data_row()
    source["설비보유"] = owned
    source["설비대여평가"] = lent
    source[EQUIPMENT_CHANGE_COLUMN] = change

    tables = build_reference_tables(source, _display_order())
    counted = float(tables["RQ_EQP_AVBL"]["가용대수"].iloc[0])
    total = float(tables["RQ_EQP_OWN"]["설비보유"].iloc[0])
    assert repr(counted) == "0.0"
    assert repr(total) == repr(round(lent, 9))

    required = pd.DataFrame({"생산계획년월": [202608], "공정": ["Process-A"], "소요대수": [1.0]})
    rate = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    assert len(rate) == 1


@pytest.mark.parametrize("change", [None, "", "0", "0.0"])
def test_counts_without_a_change_keep_every_source_digit(change: str | None) -> None:
    """변화대수가 비었거나 0 인 행은 맞추지 않는다 — 소수가 긴 보유 · 가용도 끝자리까지 그대로다."""
    owned, lent = 10 / 3, 0.1 + 0.2
    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["생산계획년월"] = [202608, 202609]
    source["설비보유"] = [owned, 10.0]
    source["설비대여평가"] = [lent, 3.0]
    source[EQUIPMENT_CHANGE_COLUMN] = pd.array([change, "2"], dtype="string")

    assert _equipment_counts(source) == [
        (202608, owned, lent, owned - lent),
        (202609, 12.0, 3.0, 9.0),
    ]


def test_a_blank_lent_evaluation_counts_as_zero_lent_equipment() -> None:
    """대여평가가 비면 0 대로 본다 — 가용대수가 보유대수 그대로다(사내 감사 P7).

    `가용대수 = 설비보유 − 설비대여평가` 가 빈 값을 그대로 옮겨 가용대수가 비면 확보율 계산이
    멈추고 설비대수 편집기도 열리지 않는다. 설비대수 편집기는 「빈칸은 0 대」로 읽는다
    (`equipment_count`) — 등록도 같은 규칙이다. 보유대수가 빈 것은 0 으로 보지 않는다.
    """
    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["생산계획년월"] = [202608, 202609]
    source["설비보유"] = [12.0, 12.0]
    source["설비대여평가"] = [2.0, None]

    tables = build_reference_tables(source, _display_order())

    lent = tables["RQ_EQP_LENT"].sort_values("생산계획년월")
    available = tables["RQ_EQP_AVBL"].sort_values("생산계획년월")
    assert lent["설비대여평가"].astype("float64").tolist() == pytest.approx([2.0, 0.0])
    assert available["가용대수"].astype("float64").tolist() == pytest.approx([10.0, 12.0])


def test_a_blank_lent_sibling_does_not_split_own_lent_and_available() -> None:
    """같은 (월, 공정)에 대여평가가 빈 형제 행과 값이 있는 형제 행이 섞이면 값이 있는 행을 쓴다.

    빈 칸을 원천 행에서 먼저 0 으로 메우면 가용대수 형제가 둘 다 값이 되어 보유 12 · 대여 2 인데
    가용 12 를 고를 수 있다. 접은 뒤에 메우므로 세 표가 `보유 − 대여 = 가용` 으로 맞는다.
    """
    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["STEP_SEQ"] = ["P100", "P200"]
    source["설비보유"] = [12.0, 12.0]
    source["설비대여평가"] = [None, 2.0]

    tables = build_reference_tables(source, _display_order())

    assert tables["RQ_EQP_LENT"]["설비대여평가"].astype("float64").tolist() == [2.0]
    assert tables["RQ_EQP_AVBL"]["가용대수"].astype("float64").tolist() == [10.0]


def test_invalid_month_is_rejected_at_source_boundary() -> None:
    source = _core_data_row()
    source.loc[0, "생산계획년월"] = 202613

    with pytest.raises(ValueError, match="YYYYMM"):
        normalize_core_data(source)


def test_source_hash_ignores_query_row_order_but_preserves_row_multiplicity() -> None:
    first = _core_data_row()
    second = _core_data_row()
    second.loc[0, "시뮬레이션 ID"] = "SIM-002"
    source = normalize_core_data(pd.concat([first, second], ignore_index=True))
    reordered = source.iloc[::-1].reset_index(drop=True)
    duplicated = pd.concat([source, source.iloc[[0]]], ignore_index=True)

    assert core_data_hash(source) == core_data_hash(reordered)
    assert core_data_hash(source) != core_data_hash(duplicated)


def test_source_rows_that_differ_only_by_pack_code_stay_two_plan_rows() -> None:
    """Pack Code 가 업무 키라 등록에서 접히지 않는다. 합산은 계산 계층의 몫이다."""
    source = pd.concat([_core_data_row(), _core_data_row()], ignore_index=True)
    source.loc[1, "Pack Code"] = "PACK-2"
    source.loc[1, "생산수량"] = 72.51

    prepared = prepare_core_data_dataset(
        CoreDataBatch(
            simulation_code="SIM-001",
            simulation_name="사내 조회 결과",
            source_type="BIGDATAQUERY",
            frame=source,
        ),
        _display_order(),
    )

    plan = prepared.reference_tables["RQ_PKG_PLAN"]
    assert len(plan) == 2
    assert sorted(plan["생산수량"]) == [72.51, 100.0]
    assert sorted(plan["Pack Code"]) == ["PACK-2", "기준값"]
    assert "RQ_PKG_PLAN" not in prepared.reference_conflicts["RQ테이블"].tolist()


@pytest.mark.parametrize("reverse", [False, True], ids=["0 먼저", "빈 값 먼저"])
def test_a_zero_and_a_blank_run_rate_sibling_build_the_same_table_in_either_source_order(
    reverse: bool,
) -> None:
    """같은 (월, 공정, 양산구분) 효율의 0 행과 빈 값 행은 원천 차례와 상관없이 0 으로 저장된다.

    BigDataQuery 조회에는 차례가 없다. 예전에는 빈 값이 먼저 온 원천만 그 리비전의 대당 Capa 가
    「값이 빈 대당 Capa 기준」 으로 멈췄다(2026-11-01 사용자 결정 — 효율·UPEH 부터 고정).
    """
    from capa_simulation.services.unit_capacity import (
        CAPACITY_EXCLUSIONS_ATTR,
        calculate_unit_capacity,
    )

    source = pd.concat([_core_data_row()] * 2, ignore_index=True)
    source["STEP_SEQ"] = ["P100", "P200"]
    source["CAPA_RUN_RATE"] = [0.0, None]
    if reverse:
        source = source.iloc[::-1].reset_index(drop=True)

    tables = build_reference_tables(source, _display_order())

    assert tables["RQ_RUN_RATE"]["CAPA_RUN_RATE"].astype("float64").tolist() == [0.0]
    result = calculate_unit_capacity(
        tables["RQ_UPEH"],
        tables["RQ_RUN_RATE"],
        tables["RQ_VITAL"],
        tables["RQ_MODULE"],
        tables["RQ_RUN_DAY"],
        tables["RQ_LOT_RATIO"],
        tables["RQ_WF_RATIO"],
    )
    assert result.empty
    assert set(result.attrs[CAPACITY_EXCLUSIONS_ATTR]["제외사유"]) == {"CAPA_RUN_RATE 0 이하"}


def _sibling_source() -> pd.DataFrame:
    """같은 달 · 공정 · 제품에 형제 원천 행 다섯 — 다른 부품(Capa Code) 둘과 같은 부품의 재적재 셋.

    보유 · 대여는 모두 0 이 아닌 실값이라 「값이 있는 칸 수」 로는 가르지 못하고 원천 행 순위가
    가른다. 표기만 다른 경로(`WF` · `Wafer`)는 두지 않는다 — 그것은 경로 표의 표기 접기 몫이다.
    """
    rows = []
    for capa_code, own, lent, eds in (
        ("C2", 12.0, 3.0, 0.97),
        ("C1", 10.0, 2.0, 0.95),
        ("C1", 11.0, 4.0, 0.95),
        ("C3", 9.0, 1.0, 0.99),
        ("C1", 10.0, 2.0, 0.95),
    ):
        row = _core_data_row()
        row["Capa Code"] = capa_code
        row["설비보유"] = own
        row["설비대여평가"] = lent
        row["EDS_수율"] = eds
        rows.append(row)
    return pd.concat(rows, ignore_index=True)


def _sorted_tables(prepared: PreparedCoreDataset) -> dict[str, pd.DataFrame]:
    """그룹 자리(첫 등장 차례)는 원천 차례를 따르므로 업무 키 차례로 세워 견준다."""
    contract = load_core_data_contract()
    sorted_tables: dict[str, pd.DataFrame] = {}
    for name, table in prepared.reference_tables.items():
        keys = [k for k in contract.derived_keys.get(name, ()) if k in table.columns]
        ordered = table.sort_values(keys or list(table.columns), kind="stable")
        sorted_tables[name] = ordered.reset_index(drop=True)
    return sorted_tables


def test_shuffled_copies_of_one_source_store_the_same_reference_values() -> None:
    """같은 원천을 차례만 무작위로 섞은 열 벌이 모두 같은 RQ 값을 낸다(요청 D)."""
    source = _sibling_source()
    expected = _sorted_tables(_prepare(source))

    for seed in range(10):
        shuffled = source.sample(frac=1.0, random_state=seed).reset_index(drop=True)
        actual = _sorted_tables(_prepare(shuffled))
        for name, table in expected.items():
            pd.testing.assert_frame_equal(actual[name], table, check_dtype=False, obj=name)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_sibling_equipment_tables_pick_the_same_source_row_in_any_order(seed: int) -> None:
    """값 있는 칸 수가 같은 형제면 보유 · 대여 · 가용이 같은 원천 행을 골라 맞물림이 선다."""
    source = _sibling_source().sample(frac=1.0, random_state=seed).reset_index(drop=True)

    tables = _prepare(source).reference_tables

    own = float(tables["RQ_EQP_OWN"]["설비보유"].iloc[0])
    lent = float(tables["RQ_EQP_LENT"]["설비대여평가"].iloc[0])
    available = float(tables["RQ_EQP_AVBL"]["가용대수"].iloc[0])
    assert own - lent == pytest.approx(available)
    # 구분 칸(Capa Code)이 가장 앞선 C1 가운데 보유가 작은 행(10 · 2)이다.
    assert (own, lent) == pytest.approx((10.0, 2.0))


def test_a_zero_lent_sibling_keeps_each_tables_real_value_in_either_source_order() -> None:
    """한 형제만 대여 0 이면 표마다 값이 있는 행을 고른다 — 정순 · 역순이 같은 세 값을 저장한다.

    값 있는 칸 수가 표마다 달라 세 표가 같은 행을 고른다고 보장하지 않는다(맞물림은 답 대기 —
    TODO 2장). 여기서는 차례와 상관없음과 대여 표가 0 대신 실값을 남기는 것만 고정한다.
    """
    rows = []
    for capa_code, own, lent in (("C1", 10.0, 0.0), ("C2", 10.0, 2.0)):
        row = _core_data_row()
        row["Capa Code"] = capa_code
        row["설비보유"] = own
        row["설비대여평가"] = lent
        rows.append(row)
    source = pd.concat(rows, ignore_index=True)

    stored = []
    for ordered in (source, source.iloc[::-1].reset_index(drop=True)):
        tables = _prepare(ordered).reference_tables
        stored.append(
            (
                float(tables["RQ_EQP_OWN"]["설비보유"].iloc[0]),
                float(tables["RQ_EQP_LENT"]["설비대여평가"].iloc[0]),
                float(tables["RQ_EQP_AVBL"]["가용대수"].iloc[0]),
            )
        )

    assert stored[0] == stored[1]
    assert stored[0][:2] == pytest.approx((10.0, 2.0))


def test_conflict_causes_split_out_of_key_class_columns_from_reloads() -> None:
    """수율은 Capa Code 마다 하나로 맞아 「Capa Code」, 보유는 같은 C1 안에서도 갈려 「그 밖」."""
    conflicts = _prepare(_sibling_source()).reference_conflicts.set_index("RQ테이블")

    assert conflicts.loc["RQ_YLD", "키밖구분"] == "Capa Code"
    assert conflicts.loc["RQ_EQP_OWN", "키밖구분"] == "그 밖"


def test_the_conflict_summary_splits_out_of_key_from_other_and_takes_old_reports() -> None:
    """요약은 표마다 「키밖 갈림 그룹수」 · 「그 밖 갈림 그룹수」 를 센다. 원인 칸이 없는 옛 꼴
    보고서도 받고 그때 두 칸은 빈 값이다."""
    conflicts = _prepare(_sibling_source()).reference_conflicts

    summary = summarize_reference_conflicts(conflicts)
    old_form = summarize_reference_conflicts(conflicts.drop(columns="키밖구분"))
    counts = {
        str(row["RQ테이블"]): (int(row["키밖 갈림 그룹수"]), int(row["그 밖 갈림 그룹수"]))
        for row in summary.to_dict("records")
    }

    assert counts["RQ_YLD"] == (1, 0)
    assert counts["RQ_EQP_OWN"] == (0, 1)
    assert [a + b for a, b in counts.values()] == summary["충돌 업무키 그룹수"].tolist()
    assert old_form["키밖 갈림 그룹수"].isna().all()
    assert old_form["그 밖 갈림 그룹수"].isna().all()


def test_the_conflict_memo_names_the_group_count_and_its_two_causes() -> None:
    conflicts = _prepare(_sibling_source()).reference_conflicts
    other = int(conflicts["키밖구분"].eq("그 밖").sum())
    out_of_key = len(conflicts) - other

    memo = reference_conflict_memo(conflicts)

    assert memo == f"업무 키 충돌 {len(conflicts)}그룹(키밖 {out_of_key} · 그 밖 {other})"
    assert reference_conflict_memo(conflicts.drop(columns="키밖구분")) == (
        f"업무 키 충돌 {len(conflicts)}그룹"
    )
    assert reference_conflict_memo(conflicts.iloc[0:0]) == ""

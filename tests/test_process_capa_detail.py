# Purpose: 공정 Capa 상세의 요약·제품별 소요대수·경로 추적이 계산 결과와 같은 숫자를 내는지 본다.

"""공정 Capa 상세 서비스(`process_capa_detail`)와 그 캐시 래퍼의 계약.

지키는 것은 넷이다.

- **같은 숫자** — 요약의 가용·소요·확보율은 `calculate_securement_rate` 그대로이고, 제품 행을 다
  더하면 부모(공정 소요대수)와 같다(허용오차 1e-9).
- **경로 인자의 곱 = 대당 Capa** — 기준정보 표에서 꺼낸 인자로 식을 다시 곱하면 계산 결과와 같다.
- **원수요는 한 번** — STEP 이 여럿이어도 원수요 부하량을 STEP 수만큼 세지 않는다(합성 표본은
  공정·월당 STEP 이 하나라 STEP 을 하나 더 붙인 픽스처로 본다).
- **캐시** — 래퍼는 순수 함수와 같은 값을 내고, 적중이면 시나리오 전체 프레임을 풀지 않는다.

HOME 표시 확보율(`home_display_rates`)은 HOME 과 같은 함수·차례로 얹는다(확보율 보정 → 선행 B/O).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from uuid import uuid4

import pandas as pd
import pytest
from before_custom_copy import seed_route_declaration
from custom_key_tables import PART_A, PART_B, TWO_PART_PRODUCT, two_part_tables, with_blank_custom

from capa_simulation.services import simulation_cache as sc
from capa_simulation.services.builtin_seed import build_builtin_seed_dataset, builtin_seed_processes
from capa_simulation.services.constraint_simulation import (
    constraint_month_inputs,
    constraint_product_choices,
)
from capa_simulation.services.display_order import prepare_display_order
from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_REQUIRED
from capa_simulation.services.process_capa_detail import (
    CAUSE_AVAILABILITY_MISMATCH,
    FILTERED_OUT_LABEL,
    GROUPED_COUNT_COLUMN,
    MISMATCH_COLUMN,
    OTHER_ROW_COLUMN,
    PRODUCT_DEMAND_SPLITS,
    PRODUCT_LABEL_COLUMN,
    RATIO_ASSUMED_MISSING_ROW,
    RATIO_BLANK,
    RATIO_ZERO,
    ROUTE_COLUMNS,
    ROUTE_LOAD_BASIS_COLUMN,
    RULE_EXCLUDED_COLUMN,
    ProcessMonthTrace,
    build_process_capa_summary,
    build_process_month_trace,
    build_process_product_demand,
    home_display_rates,
    judge_supply,
    month_column,
    process_calculation_rows,
    process_capa_kpis,
    route_factor_product,
    with_route_load_basis,
)
from capa_simulation.services.product_parts import PART_NOT_SPLIT, multi_part_products
from capa_simulation.services.required_equipment import PKG_UNCOUNTED_REASON
from capa_simulation.services.route_load_exceptions import (
    BUFFER_X_CORE_CHIP,
    NO_ROUTE_LOAD_EXCEPTIONS,
    ROUTE_LOAD_BASIS_MISSING_REASON,
)
from capa_simulation.services.securement_rate import (
    BALANCE_COLUMN,
    CAUSE_OWNED_SHORT,
    CAUSE_RENTAL,
    STATUS_COLUMN,
    calculate_securement_rate,
)
from capa_simulation.services.securement_threshold import SecurementThresholds
from capa_simulation.services.simulation_cache import CAPACITY_INPUT_TABLES, get_capacity_and_demand

START, END = 202602, 202605
TRACE_MONTH = 202603
WAFER_PROCESS = "DEMO_Wafer_Inspect"
THRESHOLDS = SecurementThresholds(1.095, 0.995, ((202603, 1.2, None),))
TOLERANCE = 1e-9


@pytest.fixture(scope="module")
def tables() -> dict[str, pd.DataFrame]:
    """Git 에 있는 내장 시드(로컬 표시순서 CSV 는 `tests/conftest.py` 가 늘 없는 자리로 돌린다)."""
    return dict(build_builtin_seed_dataset().reference_tables)


def _months(required: pd.DataFrame) -> list[int]:
    return sorted({int(month) for month in pd.to_numeric(required["생산계획년월"])})


def _capacity_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    return {name: tables[name] for name in CAPACITY_INPUT_TABLES}


def _trace(tables: dict[str, pd.DataFrame], process: str, month: int) -> ProcessMonthTrace:
    unit, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    rows = process_calculation_rows(unit, required, process=process)
    return build_process_month_trace(rows, _capacity_tables(tables), process=process, month=month)


def _process_rows_of(table: pd.DataFrame, process: str) -> pd.Series:
    return table["공정"].astype("string").str.strip().eq(process).fillna(False).astype("bool")


# ------------------------------------------------------------------ 월별 요약


def test_summary_carries_the_securement_numbers_unchanged(tables: dict[str, pd.DataFrame]) -> None:
    """가용·소요·확보율은 확보율 계산 그대로다.

    산출 결과·Static Capa 와 다른 숫자를 내면 안 된다.
    """
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    months = _months(required)

    for process in builtin_seed_processes():
        summary = build_process_capa_summary(
            securement,
            tables["RQ_EQP_OWN"],
            tables["RQ_EQP_LENT"],
            process=f"  {process} ",
            months=months,
            thresholds=THRESHOLDS,
        )
        expected = (
            securement.loc[securement["공정"].eq(process)]
            .sort_values("생산계획년월")
            .reset_index(drop=True)
        )
        assert summary["생산계획년월"].tolist() == months
        assert summary["공정"].astype(str).eq(process).all()
        for column in ("가용대수", "소요대수", "확보율"):
            pd.testing.assert_series_equal(
                summary[column].reset_index(drop=True),
                expected[column].astype("float64").reset_index(drop=True),
                check_names=False,
            )
        owned = (
            tables["RQ_EQP_OWN"]
            .loc[_process_rows_of(tables["RQ_EQP_OWN"], process)]
            .assign(month=lambda frame: pd.to_numeric(frame["생산계획년월"]))
            .sort_values("month")
        )
        assert summary["총보유대수"].tolist() == pd.to_numeric(owned["설비보유"]).tolist()
        assert not summary[MISMATCH_COLUMN].any()
        assert summary.loc[summary["생산계획년월"].eq(202603), "확보기준"].tolist() == [1.2]
        # `확보기준` 칸은 정수 % 기준이다 — 옛 저장값 1.095 도 1.1(110%)로 읽는다(2026-11-01).
        assert set(summary.loc[summary["생산계획년월"].ne(202603), "확보기준"]) == {1.1}


def test_summary_marks_months_where_owned_minus_lent_is_not_available(
    tables: dict[str, pd.DataFrame],
) -> None:
    available = tables["RQ_EQP_AVBL"].copy()
    edited = _process_rows_of(available, WAFER_PROCESS) & pd.to_numeric(
        available["생산계획년월"]
    ).eq(202604)
    available.loc[edited, "가용대수"] = pd.to_numeric(available.loc[edited, "가용대수"]) + 1
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(available, required)

    summary = build_process_capa_summary(
        securement,
        tables["RQ_EQP_OWN"],
        tables["RQ_EQP_LENT"],
        process=WAFER_PROCESS,
        months=_months(required),
        thresholds=THRESHOLDS,
    )

    assert summary.loc[summary[MISMATCH_COLUMN], "생산계획년월"].tolist() == [202604]


def test_months_without_rows_are_zero_and_keep_the_given_order(
    tables: dict[str, pd.DataFrame],
) -> None:
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)

    summary = build_process_capa_summary(
        securement,
        tables["RQ_EQP_OWN"],
        tables["RQ_EQP_LENT"],
        process=WAFER_PROCESS,
        months=[202703, 202602, 202602],
        thresholds=THRESHOLDS,
    )

    assert summary["생산계획년월"].tolist() == [202703, 202602]
    later = summary.iloc[0]
    assert (later["가용대수"], later["소요대수"], later["총보유대수"]) == (0.0, 0.0, 0.0)
    assert math.isnan(float(later["확보율"]))
    assert later["판정"] is None
    assert later["확보기준 과부족"] == 0


def test_kpis_read_the_lowest_rate_shortages_and_causes() -> None:
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202602, 202603, 202604],
            "공정": ["P"] * 4,
            "가용대수": [12.0, 8.0, 9.0, 0.0],
            "소요대수": [10.0, 10.0, 10.0, 0.0],
        }
    )
    owned = pd.DataFrame(
        {
            "생산계획년월": [202601, 202602, 202603],
            "공정": ["P"] * 3,
            "설비보유": [12.0, 10.0, 12.0],
        }
    )
    lent = pd.DataFrame(
        {"생산계획년월": [202602, 202603], "공정": ["P"] * 2, "설비대여평가": [2.0, 3.0]}
    )

    summary = build_process_capa_summary(
        securement,
        owned,
        lent,
        process="P",
        months=[202601, 202602, 202603, 202604],
        thresholds=SecurementThresholds(1.1, 0.9),
    )
    kpis = process_capa_kpis(summary)

    assert summary["판정"].tolist() == ["secure", "shortage", "warning", None]
    assert summary["확보기준 과부족"].tolist() == [1, -3, -2, 0]
    assert summary["부족 원인"].tolist() == ["", "보유로도 부족", "대여 영향", ""]
    assert kpis.lowest_rate == pytest.approx(0.8)
    assert kpis.lowest_rate_month == 202602
    assert kpis.shortage_months == 2
    assert kpis.max_shortage == 3
    assert (kpis.owned_short_months, kpis.rental_months, kpis.mismatch_months) == (1, 1, 0)


def test_a_shortage_from_an_edited_available_count_is_not_called_rental() -> None:
    """가용만 따로 낮춘 달(대여 0)은 「대여 영향」이 아니라 「가용 불일치」다.

    - 202601: 총보유 12 · 대여 0 · 가용 8 — 총보유 − 대여로는 확보(1.2)라 대여 탓이 아니다.
    - 202602: 총보유 12 · 대여 3 · 가용 8 — 어긋나지만(12 − 3 ≠ 8) 총보유 − 대여(0.9)로도 미달이라
      대여가 부족에 들어간다 → 「대여 영향」 그대로.
    - 202603: 총보유 12 · 대여 4 · 가용 8 — 어긋남 없음 → 「대여 영향」.
    - 202604: 총보유 9 · 대여 0 · 가용 8 — 총보유로도 미달 → 「보유로도 부족」.
    """
    months = [202601, 202602, 202603, 202604]
    securement = pd.DataFrame(
        {
            "생산계획년월": months,
            "공정": ["P"] * 4,
            "가용대수": [8.0] * 4,
            "소요대수": [10.0] * 4,
        }
    )
    owned = pd.DataFrame(
        {"생산계획년월": months, "공정": ["P"] * 4, "설비보유": [12.0, 12.0, 12.0, 9.0]}
    )
    lent = pd.DataFrame(
        {"생산계획년월": months, "공정": ["P"] * 4, "설비대여평가": [0.0, 3.0, 4.0, 0.0]}
    )

    summary = build_process_capa_summary(
        securement,
        owned,
        lent,
        process="P",
        months=months,
        thresholds=SecurementThresholds(1.1, 0.9),
    )
    kpis = process_capa_kpis(summary)

    assert summary[MISMATCH_COLUMN].tolist() == [True, True, False, True]
    assert summary["부족 원인"].tolist() == [
        CAUSE_AVAILABILITY_MISMATCH,
        CAUSE_RENTAL,
        CAUSE_RENTAL,
        CAUSE_OWNED_SHORT,
    ]
    assert (kpis.owned_short_months, kpis.rental_months, kpis.mismatch_months) == (1, 2, 1)
    assert kpis.owned_short_months + kpis.rental_months + kpis.mismatch_months == (
        kpis.shortage_months
    )


# ------------------------------------------------------------------ 제품별 소요대수


@pytest.mark.parametrize("split", list(PRODUCT_DEMAND_SPLITS))
def test_product_rows_add_up_to_the_process_demand(
    tables: dict[str, pd.DataFrame], split: str
) -> None:
    """자식 행을 다 더하면 부모(공정 소요대수)다.

    「그 밖」·거르기를 걸어도 아무것도 버리지 않는다.
    """
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    months = _months(required)
    display_order = prepare_display_order(tables["RQ_DISPLAY_ORDER"])

    for process in builtin_seed_processes():
        summary = build_process_capa_summary(
            securement,
            tables["RQ_EQP_OWN"],
            tables["RQ_EQP_LENT"],
            process=process,
            months=months,
            thresholds=THRESHOLDS,
        )
        parent = summary["소요대수"].tolist()
        for products, classes, limit in (
            ((), (), 12),
            ((), (), 1),
            (("DEMO PRODUCT A",), (), 12),
            ((), ("양산",), 1),
        ):
            demand = build_process_product_demand(
                required,
                process=process,
                split=split,
                months=months,
                display_order=display_order,
                products=products,
                production_classes=classes,
                limit=limit,
            )
            children = [float(demand[month_column(month)].sum()) for month in months]
            assert children == pytest.approx(parent, abs=TOLERANCE, rel=0)


def test_judging_another_supply_takes_the_summarys_path(tables: dict[str, pd.DataFrame]) -> None:
    """「② 일정 가용」 · 「③ 비가동」 의 판정 칸은 요약과 같은 길이다 — 요약의 가용 · 소요를 넣으면
    요약과 같은 확보율 · 판정 · 과부족이 나온다(월별 예외 기준 달 포함)."""
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    months = _months(required)
    for process in builtin_seed_processes():
        summary = build_process_capa_summary(
            securement,
            tables["RQ_EQP_OWN"],
            tables["RQ_EQP_LENT"],
            process=process,
            months=months,
            thresholds=THRESHOLDS,
        )
        available = {
            int(month): float(value)
            for month, value in zip(summary["생산계획년월"], summary["가용대수"], strict=True)
        }
        demand = {
            int(month): float(value)
            for month, value in zip(summary["생산계획년월"], summary["소요대수"], strict=True)
        }
        judged = judge_supply(
            dict(available),
            dict(demand),
            process=process,
            months=months,
            thresholds=THRESHOLDS,
        )
        assert judged["생산계획년월"].tolist() == months
        for column in ("가용대수", "소요대수", "확보율", STATUS_COLUMN, BALANCE_COLUMN):
            pd.testing.assert_series_equal(
                judged[column].reset_index(drop=True),
                summary[column].reset_index(drop=True),
                check_names=False,
                check_dtype=False,
            )


def test_judging_another_supply_skips_months_without_both_numbers() -> None:
    """가용이나 소요가 없는 달은 행이 없다 — 칸은 빈칸으로 남는다. 음수 소요는 0 으로 본다."""
    judged = judge_supply(
        {202601: 10.0, 202602: None, 202603: 3.0},
        {202601: 8.0, 202602: 5.0, 202603: -1.0, 202604: 2.0},
        process="DEMO",
        months=[202601, 202602, 202603, 202604],
        thresholds=THRESHOLDS,
    )
    assert judged["생산계획년월"].tolist() == [202601, 202603]
    assert judged[STATUS_COLUMN].tolist()[1] is None
    empty = judge_supply({}, {}, process="DEMO", months=[202601], thresholds=THRESHOLDS)
    assert empty.empty and list(empty.columns)[0] == "생산계획년월"


def _many_products(count: int) -> pd.DataFrame:
    """공정 하나에 제품 `count` 개. 제품 번호가 클수록 소요가 크다."""
    names = [f"P{index:02d}" for index in range(1, count + 1)]
    return with_blank_custom(
        pd.DataFrame(
            {
                "생산계획년월": [202601] * count + [202602] * count,
                "공정": ["Proc"] * (2 * count),
                "양산구분": ["양산"] * (2 * count),
                "제품정보": names * 2,
                "Stack": ["8H"] * (2 * count),
                "WF 구분": ["Core"] * (2 * count),
                "소요기준": ["WF"] * (2 * count),
                "소요대수": [float(index) for index in range(1, count + 1)]
                + [float(index) / 10 for index in range(1, count + 1)],
            }
        )
    )


def test_more_than_twelve_products_fold_the_smallest_into_one_other_row() -> None:
    demand = build_process_product_demand(
        _many_products(15), process="Proc", split="제품정보", months=[202601, 202602]
    )

    assert demand[PRODUCT_LABEL_COLUMN].tolist() == [
        *(f"P{index:02d}" for index in range(4, 16)),
        "그 밖 3개",
    ]
    other = demand.iloc[-1]
    assert bool(other[OTHER_ROW_COLUMN]) and other[GROUPED_COUNT_COLUMN] == 3
    assert other["202601"] == pytest.approx(1.0 + 2.0 + 3.0)
    assert demand["202601"].sum() == pytest.approx(sum(range(1, 16)))
    assert not demand[OTHER_ROW_COLUMN].iloc[:-1].any()


def test_product_rows_follow_the_required_equipment_display_order() -> None:
    rules = pd.DataFrame(
        {
            "페이지 구분": [PAGE_CALCULATION] * 2,
            "탭 구분": [TAB_REQUIRED] * 2,
            "정렬우선순위": [1, 1],
            "분류컬럼": ["제품정보", "제품정보"],
            "정렬방식": ["사용자지정", "사용자지정"],
            "분류값": ["P02", "P05"],
            "값표시순서": [1, 2],
            "활성여부": ["Y", "Y"],
        }
    )

    demand = build_process_product_demand(
        _many_products(5),
        process="Proc",
        split="제품정보",
        months=[202601],
        display_order=prepare_display_order(rules),
    )

    assert demand[PRODUCT_LABEL_COLUMN].tolist() == ["P02", "P05", "P01", "P03", "P04"]


def test_filtered_out_products_land_in_the_other_row() -> None:
    demand = build_process_product_demand(
        _many_products(4),
        process="Proc",
        split="제품정보",
        months=[202601, 202602],
        products=["P01", "P04"],
    )

    assert demand[PRODUCT_LABEL_COLUMN].tolist() == ["P01", "P04", "그 밖 2개 (거르기 밖 포함)"]
    assert demand["202601"].tolist() == pytest.approx([1.0, 4.0, 5.0])
    assert demand[GROUPED_COUNT_COLUMN].tolist() == [1, 1, 2]


def test_the_other_row_does_not_recount_values_shown_above() -> None:
    """제품으로 거르고 Stack 으로 나누면 거르기 밖 제품이 위에 보이는 Stack 값을 실을 수 있다.

    「그 밖」의 수는 위에 안 보이는 분류값만 센다. 안 보이는 값이 없으면 이름이 「거르기 밖」이다.
    """
    frame = _many_products(3)
    frame["Stack"] = frame["제품정보"].map({"P01": "8H", "P02": "8H", "P03": "12H"})

    split_by_stack = build_process_product_demand(
        frame, process="Proc", split="Stack", months=[202601], products=["P01"]
    )
    only_shared = build_process_product_demand(
        frame.loc[frame["제품정보"].ne("P03")],
        process="Proc",
        split="Stack",
        months=[202601],
        products=["P01"],
    )

    assert split_by_stack[PRODUCT_LABEL_COLUMN].tolist() == ["8H", "그 밖 1개 (거르기 밖 포함)"]
    assert split_by_stack[GROUPED_COUNT_COLUMN].tolist() == [1, 1]
    assert split_by_stack["202601"].tolist() == pytest.approx([1.0, 2.0 + 3.0])
    assert only_shared[PRODUCT_LABEL_COLUMN].tolist() == ["8H", FILTERED_OUT_LABEL]
    assert only_shared[GROUPED_COUNT_COLUMN].tolist() == [1, 0]
    assert only_shared["202601"].tolist() == pytest.approx([1.0, 2.0])


def test_two_level_split_labels_and_zero_rows() -> None:
    frame = _many_products(3)
    frame.loc[frame["제품정보"].eq("P02"), "소요대수"] = 0.0
    frame.loc[frame["제품정보"].eq("P03"), "양산구분"] = "ER"

    demand = build_process_product_demand(
        frame, process="Proc", split="양산구분·제품", months=[202601, 202602]
    )

    assert demand[PRODUCT_LABEL_COLUMN].tolist() == ["ER · P03", "양산 · P01"]
    assert list(demand.columns[:2]) == ["양산구분", "제품정보"]


def test_an_unknown_split_is_refused() -> None:
    with pytest.raises(ValueError, match="분류"):
        build_process_product_demand(
            _many_products(2), process="Proc", split="공정", months=[202601]
        )


# ------------------------------------------------------------------ 제품별 소요대수 — 부품


PART_SPLITS = ("제품정보", "양산구분·제품")


def _part_label(part: str) -> str:
    return f"{TWO_PART_PRODUCT} ({part})"


def _process_demand(required: pd.DataFrame, process: str, months: list[int]) -> list[float]:
    rows = required.loc[_process_rows_of(required, process)]
    totals = rows.groupby(pd.to_numeric(rows["생산계획년월"]))["소요대수"].sum()
    return [float(totals.get(month, 0.0)) for month in months]


@pytest.mark.parametrize("split", PART_SPLITS)
def test_two_part_rows_split_one_product_and_add_up_to_the_parent(split: str) -> None:
    """부품이 둘인 제품만 부품마다 한 행(이름표 「제품 (부품)」 — 이웃하고 부품 차례)이고, 두
    행의 합은 접은 표의 그 제품 한 행과 같다. 다른 제품의 행은 그대로이고 모든 행의 합은 공정
    소요대수다."""
    split_tables = two_part_tables()
    _, required = get_capacity_and_demand(split_tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    months = _months(required)
    multi_part = multi_part_products(split_tables["RQ_PKG_PLAN"])
    display_order = prepare_display_order(split_tables["RQ_DISPLAY_ORDER"])
    assert multi_part == {TWO_PART_PRODUCT}

    for process in builtin_seed_processes():

        def demand(parts: frozenset[str], process: str = process) -> pd.DataFrame:
            return build_process_product_demand(
                required,
                process=process,
                split=split,
                months=months,
                display_order=display_order,
                multi_part=parts,
            )

        parted, folded = demand(multi_part), demand(frozenset())
        mine = parted["제품정보"].eq(TWO_PART_PRODUCT).to_numpy()
        if not mine.any():
            continue
        assert parted.loc[mine, "CUSTOM"].tolist() == [PART_A, PART_B]
        labels = parted.loc[mine, PRODUCT_LABEL_COLUMN].tolist()
        assert [label.split(" · ")[-1] for label in labels] == [
            _part_label(PART_A),
            _part_label(PART_B),
        ]
        positions = [int(position) for position in parted.index[mine]]
        assert positions == list(range(positions[0], positions[0] + 2))
        assert parted.loc[~mine, "CUSTOM"].eq(PART_NOT_SPLIT).all()
        assert folded["CUSTOM"].eq(PART_NOT_SPLIT).all()

        columns = [month_column(month) for month in months]
        whole = folded.loc[folded["제품정보"].eq(TWO_PART_PRODUCT), columns]
        assert parted.loc[mine, columns].sum().tolist() == pytest.approx(
            whole.sum().tolist(), abs=TOLERANCE, rel=0
        )
        others = parted.loc[~mine].drop(columns="CUSTOM").reset_index(drop=True)
        pd.testing.assert_frame_equal(
            others,
            folded.loc[folded["제품정보"].ne(TWO_PART_PRODUCT)]
            .drop(columns="CUSTOM")
            .reset_index(drop=True),
        )
        assert [float(parted[column].sum()) for column in columns] == pytest.approx(
            _process_demand(required, process, months), abs=TOLERANCE, rel=0
        )


@pytest.mark.parametrize("split", PART_SPLITS)
def test_one_custom_value_per_product_keeps_the_rows_of_the_blank_marker(
    tables: dict[str, pd.DataFrame], split: str
) -> None:
    """제품마다 CUSTOM 이 실값 하나뿐인 데이터는 부품을 가르지 않는다 — 분류 · 숫자 · 차례가 표지
    `-` 하나인 데이터와 같고 CUSTOM 칸은 접힌 값이다."""
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    months = _months(required)
    display_order = prepare_display_order(tables["RQ_DISPLAY_ORDER"])
    names = sorted(required["제품정보"].dropna().astype(str).unique())
    real = {name: f"DEMO_CUSTOM_{index}" for index, name in enumerate(names)}
    one_value = required.assign(CUSTOM=required["제품정보"].map(real))
    plan = tables["RQ_PKG_PLAN"].assign(CUSTOM=tables["RQ_PKG_PLAN"]["제품정보"].map(real))
    assert multi_part_products(plan) == frozenset()

    for process in builtin_seed_processes():
        blank = build_process_product_demand(
            required, process=process, split=split, months=months, display_order=display_order
        )
        valued = build_process_product_demand(
            one_value,
            process=process,
            split=split,
            months=months,
            display_order=display_order,
            multi_part=multi_part_products(plan),
        )
        pd.testing.assert_frame_equal(valued, blank)
        assert valued["CUSTOM"].eq(PART_NOT_SPLIT).all()


def _many_products_with_two_parts(count: int, product: str) -> pd.DataFrame:
    """`_many_products` 에서 제품 하나를 두 부품(소요 반씩)으로 가른 표."""
    frame = _many_products(count)
    mine = frame["제품정보"].eq(product)
    halves = frame.loc[mine].assign(소요대수=frame.loc[mine, "소요대수"] / 2)
    return pd.concat(
        [frame.loc[~mine], halves.assign(CUSTOM=PART_A), halves.assign(CUSTOM=PART_B)],
        ignore_index=True,
    )


def test_each_part_counts_as_one_row_for_the_limit_and_the_other_count() -> None:
    """12행 상한은 부품 하나를 한 행으로 세고, 「그 밖」 의 묶은 수도 부품(이름표) 단위다 — 한
    제품의 부품 하나만 「그 밖」 으로 넘어갈 수 있다. 제품 거르기는 고른 제품의 부품을 모두
    담는다."""
    frame = _many_products_with_two_parts(12, "P01")

    demand = build_process_product_demand(
        frame, process="Proc", split="제품정보", months=[202601], multi_part={"P01"}
    )
    assert demand[PRODUCT_LABEL_COLUMN].tolist() == [
        f"P01 ({PART_A})",
        *(f"P{index:02d}" for index in range(2, 13)),
        "그 밖 1개",
    ]
    assert demand[GROUPED_COUNT_COLUMN].iloc[-1] == 1
    assert demand["202601"].iloc[-1] == pytest.approx(0.5)
    assert demand["202601"].sum() == pytest.approx(sum(range(1, 13)))

    chosen = build_process_product_demand(
        frame,
        process="Proc",
        split="제품정보",
        months=[202601],
        products=["P01"],
        multi_part={"P01"},
    )
    assert chosen[PRODUCT_LABEL_COLUMN].tolist() == [
        f"P01 ({PART_A})",
        f"P01 ({PART_B})",
        "그 밖 11개 (거르기 밖 포함)",
    ]


# ------------------------------------------------------------------ 경로 추적


def test_route_factors_multiply_back_to_the_unit_capacity(tables: dict[str, pd.DataFrame]) -> None:
    """기준정보 표에서 꺼낸 인자로 식을 다시 곱하면 계산 결과의 대당 Capa 다.

    대당 Capa 식이나 인자 연결 키가 바뀌었는데 이 서비스만 남으면 여기서 갈린다.
    """
    for process in builtin_seed_processes():
        for month in (202601, TRACE_MONTH, 202612):
            trace = _trace(tables, process, month)
            routes = trace.routes

            assert list(routes.columns) == ROUTE_COLUMNS
            assert not routes.empty
            assert route_factor_product(routes).tolist() == pytest.approx(
                routes["대당 Capa"].tolist(), rel=1e-12
            )
            assert (routes["부하량"] / routes["대당 Capa"]).tolist() == pytest.approx(
                routes["소요대수"].tolist(), rel=1e-12
            )
            assert trace.evidence.required == pytest.approx(
                float(routes["소요대수"].sum()), abs=TOLERANCE
            )
            assert trace.common_factors.run_day is not None
            assert trace.common_factors.module_count is not None
            assert set(trace.common_factors.by_class["양산구분"]) == set(routes["양산구분"])
            assert routes["Lot 측정률 근거"].eq("").all()
            assert routes["WF측정률 근거"].eq("").all()


def test_route_trace_matches_the_securement_demand(tables: dict[str, pd.DataFrame]) -> None:
    _, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    securement = calculate_securement_rate(tables["RQ_EQP_AVBL"], required)
    row = securement.loc[
        securement["공정"].eq(WAFER_PROCESS) & securement["생산계획년월"].eq(TRACE_MONTH)
    ]

    trace = _trace(tables, WAFER_PROCESS, TRACE_MONTH)

    assert trace.evidence.required == pytest.approx(float(row["소요대수"].iloc[0]), abs=TOLERANCE)
    assert trace.evidence.route_count == len(trace.routes)
    assert trace.evidence.excluded_route_count == 0
    top = trace.evidence.top_products
    assert top["소요대수"].is_monotonic_decreasing
    assert float(top["비중"].sum()) == pytest.approx(1.0)


def test_two_parts_of_one_product_trace_as_two_route_rows() -> None:
    """한 제품이 두 부품(CUSTOM)이면 경로 추적이 부품마다 한 줄이고, 줄마다 검산이 맞는다.

    경로 키에 CUSTOM 이 빠지면 두 부품이 "first" 로 한 줄에 접혀 한 부품의 인자로 다른 부품의
    부하를 나누게 된다. 견본은 B 부품의 UPEH 만 바꿔 두 줄의 대당 Capa 가 갈린다.
    """
    trace = _trace(two_part_tables(), WAFER_PROCESS, TRACE_MONTH)
    routes = trace.routes
    parts = routes.loc[routes["제품정보"].eq(TWO_PART_PRODUCT)].sort_values("CUSTOM")

    assert parts["CUSTOM"].tolist() == [PART_A, PART_B]
    assert parts["REQB 행 수"].tolist() == [1, 1]
    assert parts["대당 Capa"].nunique() == 2
    assert route_factor_product(parts).tolist() == pytest.approx(
        parts["대당 Capa"].tolist(), rel=1e-12
    )
    assert (parts["부하량"] / parts["대당 Capa"]).tolist() == pytest.approx(
        parts["소요대수"].tolist(), rel=1e-12
    )
    assert trace.evidence.route_count == len(routes)
    assert trace.evidence.required == pytest.approx(float(routes["소요대수"].sum()), abs=TOLERANCE)


def _with_second_step(tables: dict[str, pd.DataFrame], process: str) -> dict[str, pd.DataFrame]:
    """공정 하나에 STEP 을 하나 더 붙인다. 둘째 STEP 은 UPEH 가 두 배라 소요가 절반이다."""
    edited = dict(tables)
    for name in ("RQ_REQB", "RQ_UPEH", "RQ_LOT_RATIO", "RQ_WF_RATIO"):
        table = tables[name]
        added = table.loc[_process_rows_of(table, process)].copy()
        added["STEP_SEQ"] = "DEMO-P201"
        added["MCP_SEQ"] = "DEMO-2B"
        if name == "RQ_UPEH":
            added["UPEH"] = pd.to_numeric(added["UPEH"]) * 2
        edited[name] = pd.concat([table, added], ignore_index=True)
    return edited


def test_the_top_products_name_the_parts_like_the_product_rows() -> None:
    """① 근거 카드의 상위 제품은 제품별 소요대수 분류 행과 같은 판정 · 같은 이름표 · 같은 숫자다
    (PRC-01). 제품 수도 이름표 단위로 센다."""
    split_tables = two_part_tables()
    unit, required = get_capacity_and_demand(
        split_tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS
    )
    multi_part = multi_part_products(split_tables["RQ_PKG_PLAN"])
    rows = process_calculation_rows(unit, required, process=WAFER_PROCESS)
    trace = build_process_month_trace(
        rows,
        _capacity_tables(split_tables),
        process=WAFER_PROCESS,
        month=TRACE_MONTH,
        multi_part=multi_part,
    )
    demand = build_process_product_demand(
        required,
        process=WAFER_PROCESS,
        split="제품정보",
        months=[TRACE_MONTH],
        multi_part=multi_part,
        limit=10_000,
    )

    top = trace.evidence.top_products
    shown = dict(zip(demand[PRODUCT_LABEL_COLUMN], demand[month_column(TRACE_MONTH)], strict=True))
    assert {_part_label(PART_A), _part_label(PART_B)} <= set(top[PRODUCT_LABEL_COLUMN])
    for label, value in zip(top[PRODUCT_LABEL_COLUMN], top["소요대수"], strict=True):
        assert value == pytest.approx(shown[label], abs=TOLERANCE, rel=0)
    assert top.loc[top["제품정보"].eq(TWO_PART_PRODUCT), "CUSTOM"].tolist() == [PART_A, PART_B]
    assert trace.evidence.product_count == len(shown)
    assert float(top["비중"].sum()) == pytest.approx(1.0)

    whole = _trace(split_tables, WAFER_PROCESS, TRACE_MONTH).evidence
    assert TWO_PART_PRODUCT in set(whole.top_products[PRODUCT_LABEL_COLUMN])
    assert whole.product_count == trace.evidence.product_count - 1


def test_unique_demand_is_counted_once_across_steps(tables: dict[str, pd.DataFrame]) -> None:
    """STEP 마다 같은 부하량을 나눠 받는다. 원수요 부하량은 STEP 수만큼 부풀지 않는다."""
    single = _trace(tables, WAFER_PROCESS, TRACE_MONTH)
    double = _trace(_with_second_step(tables, WAFER_PROCESS), WAFER_PROCESS, TRACE_MONTH)

    assert double.evidence.route_count == 2 * single.evidence.route_count
    assert set(double.routes["STEP_SEQ"]) == {"DEMO-P200", "DEMO-P201"}
    assert double.evidence.unique_demand_load == pytest.approx(single.evidence.unique_demand_load)
    assert float(double.routes["부하량"].sum()) == pytest.approx(
        2 * single.evidence.unique_demand_load
    )
    assert double.evidence.required == pytest.approx(1.5 * single.evidence.required)
    assert route_factor_product(double.routes).tolist() == pytest.approx(
        double.routes["대당 Capa"].tolist(), rel=1e-12
    )


def _with_ratio_gaps(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """제품 A 는 Lot 측정률 행을 빼고 WF측정률을 빈칸으로, 제품 B 는 WF측정률을 0 으로 둔다."""
    edited = dict(tables)
    lot = tables["RQ_LOT_RATIO"]
    here = _process_rows_of(lot, WAFER_PROCESS) & pd.to_numeric(lot["생산계획년월"]).eq(TRACE_MONTH)
    edited["RQ_LOT_RATIO"] = lot.loc[~(here & lot["제품정보"].eq("DEMO PRODUCT A"))].reset_index(
        drop=True
    )
    wf = tables["RQ_WF_RATIO"].copy()
    wf["WF측정률"] = pd.to_numeric(wf["WF측정률"]).astype("float64")
    wf_here = _process_rows_of(wf, WAFER_PROCESS) & pd.to_numeric(wf["생산계획년월"]).eq(
        TRACE_MONTH
    )
    wf.loc[wf_here & wf["제품정보"].eq("DEMO PRODUCT A"), "WF측정률"] = float("nan")
    wf.loc[wf_here & wf["제품정보"].eq("DEMO PRODUCT B"), "WF측정률"] = 0.0
    edited["RQ_WF_RATIO"] = wf
    return edited


def test_measurement_ratio_defaults_are_marked_by_kind(tables: dict[str, pd.DataFrame]) -> None:
    """측정률 칸의 세 꼴 — 행이 없어 이어 간 가정 · 빈칸을 1.0 으로 쓴 것 · 값 0(그 경로 소요 0) —
    을 가른다. 값 0 경로는 대당 Capa 칸이 비고 검산도 같은 빈 값이다."""
    trace = _trace(_with_ratio_gaps(tables), WAFER_PROCESS, TRACE_MONTH)
    routes = trace.routes.set_index("제품정보")

    assert routes.loc["DEMO PRODUCT A", "Lot 측정률"] == 1.0
    assert routes.loc["DEMO PRODUCT A", "Lot 측정률 근거"] == RATIO_ASSUMED_MISSING_ROW
    assert routes.loc["DEMO PRODUCT A", "WF측정률"] == 1.0
    assert routes.loc["DEMO PRODUCT A", "WF측정률 근거"] == RATIO_BLANK
    assert routes.loc["DEMO PRODUCT B", "WF측정률"] == 0.0
    assert routes.loc["DEMO PRODUCT B", "WF측정률 근거"] == RATIO_ZERO
    assert routes.loc["DEMO PRODUCT B", "Lot 측정률 근거"] == ""
    assert pd.isna(routes.loc["DEMO PRODUCT B", "대당 Capa"])
    assert routes.loc["DEMO PRODUCT B", "소요대수"] == 0.0
    assert routes.loc["DEMO PRODUCT A", "소요대수"] > 0
    assert trace.evidence.assumed_ratio_routes == 1
    assert trace.evidence.blank_ratio_routes == 1
    assert trace.evidence.zero_ratio_routes == 1
    assert trace.evidence.excluded_route_count == 0
    assert route_factor_product(trace.routes).tolist() == pytest.approx(
        trace.routes["대당 Capa"].tolist(), rel=1e-12, nan_ok=True
    )


def test_excluded_routes_carry_the_unit_capacity_reason(tables: dict[str, pd.DataFrame]) -> None:
    edited = dict(tables)
    upeh = tables["RQ_UPEH"].copy()
    upeh["UPEH"] = pd.to_numeric(upeh["UPEH"]).astype("float64")
    target = (
        _process_rows_of(upeh, WAFER_PROCESS)
        & pd.to_numeric(upeh["생산계획년월"]).eq(TRACE_MONTH)
        & upeh["제품정보"].eq("DEMO PRODUCT A")
    )
    upeh.loc[target, "UPEH"] = 0.0
    edited["RQ_UPEH"] = upeh

    trace = _trace(edited, WAFER_PROCESS, TRACE_MONTH)

    assert trace.routes["제품정보"].tolist() == ["DEMO PRODUCT B"]
    assert trace.excluded["제품정보"].tolist() == ["DEMO PRODUCT A"]
    assert trace.excluded["제외사유"].tolist() == ["대당 Capa 없음 (UPEH 0 이하)"]
    assert trace.excluded[RULE_EXCLUDED_COLUMN].tolist() == [False]
    assert trace.evidence.excluded_route_count == 1
    assert trace.evidence.rule_excluded_route_count == 0


def _month_rows_of(rows: pd.DataFrame, process: str, month: int) -> pd.DataFrame:
    here = _process_rows_of(rows, process) & pd.to_numeric(rows["생산계획년월"]).eq(month)
    return rows.loc[here].reset_index(drop=True)


def test_rule_exclusions_are_counted_apart_from_errors(tables: dict[str, pd.DataFrame]) -> None:
    """PKG 의 Buffer 아닌 행(규칙상 제외)은 오류 제외 수에 들지 않는다 — 정상 공정이 늘 「제외 경로
    n」을 띄우지 않게."""
    unit, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    rows = process_calculation_rows(unit, required, process=WAFER_PROCESS)
    base = _month_rows_of(rows.required_equipment, WAFER_PROCESS, TRACE_MONTH)
    pkg = base.copy()
    pkg["소요기준"] = "PKG"
    pkg["WF 구분"] = "Top"
    pkg["제외사유"] = PKG_UNCOUNTED_REASON
    pkg["부하량"] = 0.0
    broken = base.head(1).assign(STEP_SEQ="DEMO-P999", 제외사유="대당 Capa 없음")
    exclusions = pd.concat([pkg, broken], ignore_index=True)

    trace = build_process_month_trace(
        rows._replace(required_exclusions=exclusions),
        _capacity_tables(tables),
        process=WAFER_PROCESS,
        month=TRACE_MONTH,
    )

    assert trace.evidence.rule_excluded_route_count == len(base)
    assert trace.evidence.excluded_route_count == 1
    assert trace.excluded[RULE_EXCLUDED_COLUMN].sum() == len(base)
    assert set(trace.excluded.loc[trace.excluded[RULE_EXCLUDED_COLUMN], "제외사유"]) == {
        PKG_UNCOUNTED_REASON
    }


def test_a_process_with_two_demand_bases_still_gives_its_evidence(
    tables: dict[str, pd.DataFrame],
) -> None:
    """공정당 소요기준 하나는 본 계산이 강제하지 않는다. 그 데이터에서도 근거 요약은 멈추지 않고
    원수요 키로 중복을 뺀 부하량을 낸다."""
    unit, required = get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    rows = process_calculation_rows(unit, required, process=WAFER_PROCESS)
    base = _month_rows_of(rows.required_equipment, WAFER_PROCESS, TRACE_MONTH)
    second_step = base.assign(STEP_SEQ="DEMO-P201")
    other_basis = base.head(1).assign(소요기준="CHIP", 부하량=7.0, STEP_SEQ="DEMO-P202")
    edited = pd.concat([base, second_step, other_basis], ignore_index=True)

    trace = build_process_month_trace(
        rows._replace(required_equipment=edited),
        _capacity_tables(tables),
        process=WAFER_PROCESS,
        month=TRACE_MONTH,
    )

    single_load = float(pd.to_numeric(base["부하량"]).sum())
    assert trace.evidence.unique_demand_load == pytest.approx(single_load + 7.0)


def test_a_month_without_rows_gives_an_empty_trace(tables: dict[str, pd.DataFrame]) -> None:
    trace = _trace(tables, WAFER_PROCESS, 209912)

    assert trace.routes.empty and list(trace.routes.columns) == ROUTE_COLUMNS
    assert trace.evidence.route_count == 0
    assert trace.evidence.required == 0.0
    assert trace.evidence.effective_capacity is None


def test_the_load_basis_column_stands_only_for_a_declared_process() -> None:
    """「부하량 근거」 칸은 공정이 부하 예외 선언에 있을 때만 「부하량」 바로 뒤에 선다 — 산식이
    바꾼 줄만 글이 있다. 결과 프레임 칸(`ROUTE_COLUMNS`)은 그대로이고 받은 표를 고치지 않는다."""
    routes = pd.DataFrame(
        [
            {"WF 구분": "Core", "소요기준": "WF", "부하량": 1.0},
            {"WF 구분": "TOP_DUMMY", "소요기준": "WF", "부하량": 0.0},
            {"WF 구분": "Buffer", "소요기준": "WF", "부하량": 2.0},
            {"WF 구분": "Core", "소요기준": "CHIP", "부하량": 3.0},
        ]
    ).reindex(columns=ROUTE_COLUMNS)
    declaration = {" demo-exc": BUFFER_X_CORE_CHIP}

    shown = with_route_load_basis(routes, "DEMO-EXC", declaration)

    load = ROUTE_COLUMNS.index("부하량") + 1
    assert list(shown.columns) == [
        *ROUTE_COLUMNS[:load],
        ROUTE_LOAD_BASIS_COLUMN,
        *ROUTE_COLUMNS[load:],
    ]
    assert shown[ROUTE_LOAD_BASIS_COLUMN].tolist() == [
        "Buffer Wafer × Core 구분_Chip",
        "부하 0",
        "",
        "",
    ]
    assert list(routes.columns) == ROUTE_COLUMNS
    assert with_route_load_basis(routes, "DEMO-OTHER", declaration) is routes
    assert with_route_load_basis(routes, "DEMO-EXC", NO_ROUTE_LOAD_EXCEPTIONS) is routes
    empty = routes.iloc[0:0]
    assert with_route_load_basis(empty, "DEMO-EXC", declaration) is empty


# ------------------------------------------------------------------ 캐시 래퍼


@pytest.fixture
def key() -> sc.ScenarioCacheKey:
    # st.cache_data 는 프로세스 전역이다. 테스트마다 토큰을 새로 만들어 칸을 나눠 쓰지 않는다.
    return (1, f"test-process-detail-{uuid4().hex}", START, END)


@pytest.fixture
def counted(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[sc.ScenarioCacheKey]]:
    """`get_scenario_capacity_and_demand` 를 부른 키를 적는다(계산은 그대로 한다)."""
    calls: list[sc.ScenarioCacheKey] = []
    original = sc.get_scenario_capacity_and_demand

    def recording(
        cache_key: sc.ScenarioCacheKey, **kwargs: object
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        calls.append(cache_key)
        return original(cache_key, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(sc, "get_scenario_capacity_and_demand", recording)
    yield calls


def test_the_trace_of_a_folded_key_carries_the_declaration_to_the_basis_column(
    tables: dict[str, pd.DataFrame], key: sc.ScenarioCacheKey
) -> None:
    """경로 추적 칸은 계산 키의 계산 토큰으로 선언을 받는다 — 화면이 같은 토큰에서 푼 선언으로
    근거 칸을 그리면 숫자와 글이 같은 판이다. 내장 시드의 WF Core 경로는 Buffer 바탕이 없어 선언하면
    그 줄이 「부하 예외 바탕 없음」 제외로 옮겨 가고 경로 표에는 근거 칸이 선다(바뀐 줄이 없어 빈
    글)."""
    declaration = {WAFER_PROCESS: BUFFER_X_CORE_CHIP}
    folded: sc.ScenarioCacheKey = (
        key[0],
        sc.calculation_token(key[1], declaration),
        key[2],
        key[3],
    )

    plain = sc.get_process_month_trace(
        key, WAFER_PROCESS, TRACE_MONTH, _scenario_tables=tables, _reference_tables=tables
    )
    declared = sc.get_process_month_trace(
        folded, WAFER_PROCESS, TRACE_MONTH, _scenario_tables=tables, _reference_tables=tables
    )

    def basis_missing(trace: ProcessMonthTrace) -> int:
        if trace.excluded.empty:
            return 0
        return int(trace.excluded["제외사유"].eq(ROUTE_LOAD_BASIS_MISSING_REASON).sum())

    assert basis_missing(plain) == 0
    assert basis_missing(declared) > 0
    assert len(declared.routes) < len(plain.routes)
    unfolded = sc.token_route_exceptions(folded[1])
    assert (
        ROUTE_LOAD_BASIS_COLUMN
        in with_route_load_basis(declared.routes, declared.process, unfolded).columns
    )
    assert (
        with_route_load_basis(plain.routes, plain.process, sc.token_route_exceptions(key[1]))
        is plain.routes
    )


def _period_months() -> tuple[int, ...]:
    return tuple(range(START, END + 1))


def test_wrappers_match_the_pure_functions(
    key: sc.ScenarioCacheKey, tables: dict[str, pd.DataFrame]
) -> None:
    unit, required = sc.get_scenario_capacity_and_demand(
        key, _scenario_tables=tables, _reference_tables=tables
    )
    rows = process_calculation_rows(unit, required, process=WAFER_PROCESS)
    display_order = prepare_display_order(tables["RQ_DISPLAY_ORDER"])
    digest = sc.display_order_digest(tables["RQ_DISPLAY_ORDER"])

    for split in PRODUCT_DEMAND_SPLITS:
        expected = build_process_product_demand(
            rows.required_equipment,
            process=WAFER_PROCESS,
            split=split,
            months=_period_months(),
            display_order=display_order,
            products=("DEMO PRODUCT B",),
        )
        cached = sc.get_process_product_demand(
            key,
            digest,
            WAFER_PROCESS,
            split,
            _period_months(),
            _scenario_tables=tables,
            _reference_tables=tables,
            _display_order=display_order,
            products=("DEMO PRODUCT B",),
        )
        pd.testing.assert_frame_equal(cached, expected)

    expected_trace = build_process_month_trace(
        rows, _capacity_tables(tables), process=WAFER_PROCESS, month=TRACE_MONTH
    )
    cached_trace = sc.get_process_month_trace(
        key, WAFER_PROCESS, TRACE_MONTH, _scenario_tables=tables, _reference_tables=tables
    )
    pd.testing.assert_frame_equal(cached_trace.routes, expected_trace.routes)
    pd.testing.assert_frame_equal(cached_trace.excluded, expected_trace.excluded)
    pd.testing.assert_frame_equal(
        cached_trace.common_factors.by_class, expected_trace.common_factors.by_class
    )
    assert cached_trace.common_factors[1:] == expected_trace.common_factors[1:]
    pd.testing.assert_frame_equal(
        cached_trace.evidence.top_products, expected_trace.evidence.top_products
    )
    # 근거 요약의 숫자 칸(상위 제품 표 밖).
    blank = pd.DataFrame()
    assert cached_trace.evidence._replace(top_products=blank) == expected_trace.evidence._replace(
        top_products=blank
    )


def test_the_wrappers_judge_parts_from_the_scenario_plan(key: sc.ScenarioCacheKey) -> None:
    """두 캐시 래퍼는 받은 시나리오 계획 전체로 부품을 판정한다 — 순수 함수에 그 판정을 준 값과
    같다."""
    split_tables = two_part_tables()
    multi_part = multi_part_products(split_tables["RQ_PKG_PLAN"])
    unit, required = sc.get_scenario_capacity_and_demand(
        key, _scenario_tables=split_tables, _reference_tables=split_tables
    )
    rows = process_calculation_rows(unit, required, process=WAFER_PROCESS)

    for split in PART_SPLITS:
        cached = sc.get_process_product_demand(
            key,
            "no-order",
            WAFER_PROCESS,
            split,
            _period_months(),
            _scenario_tables=split_tables,
            _reference_tables=split_tables,
            _display_order=None,
        )
        expected = build_process_product_demand(
            rows.required_equipment,
            process=WAFER_PROCESS,
            split=split,
            months=_period_months(),
            multi_part=multi_part,
        )
        pd.testing.assert_frame_equal(cached, expected)
        assert cached["CUSTOM"].isin([PART_A, PART_B]).sum() == 2

    trace = sc.get_process_month_trace(
        key,
        WAFER_PROCESS,
        TRACE_MONTH,
        _scenario_tables=split_tables,
        _reference_tables=split_tables,
    )
    assert {_part_label(PART_A), _part_label(PART_B)} <= set(
        trace.evidence.top_products[PRODUCT_LABEL_COLUMN]
    )


def test_splitting_parts_keeps_the_constraint_demand_of_the_whole_product() -> None:
    """제약 시뮬레이션은 같은 분류 「제품정보」 표를 읽는다 — 부품 행으로 갈라도 제품정보로 맞대므로
    그 제품의 제약 소요는 접은 표와 같다(부품 단위 고르기는 제약 화면의 몫)."""
    split_tables = two_part_tables()
    _, required = get_capacity_and_demand(split_tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)
    months = _months(required)
    parent = _process_demand(required, WAFER_PROCESS, months)
    process_months = pd.DataFrame(
        {
            "공정": WAFER_PROCESS,
            "생산계획년월": months,
            "소요대수": parent,
            "가용대수": [1.0] * len(months),
        }
    )

    def constrained(parts: frozenset[str]) -> list[float]:
        table = build_process_product_demand(
            required,
            process=WAFER_PROCESS,
            split="제품정보",
            months=months,
            limit=10_000,
            multi_part=parts,
        )
        inputs = constraint_month_inputs(
            process_months,
            table,
            process=WAFER_PROCESS,
            product=TWO_PART_PRODUCT,
            months=months,
            general_target=lambda month: 1.1,
        )
        return [row.constrained_demand for row in inputs]

    parted = constrained(multi_part_products(split_tables["RQ_PKG_PLAN"]))
    assert parted == pytest.approx(constrained(frozenset()), abs=TOLERANCE, rel=0)
    assert all(value > 0 for value in parted)


def test_changing_split_filter_or_month_does_not_unpickle_the_scenario_frames(
    key: sc.ScenarioCacheKey,
    tables: dict[str, pd.DataFrame],
    counted: list[sc.ScenarioCacheKey],
) -> None:
    """공정 조각이 캐시되므로 같은 공정에서 분류·거르기·달을 바꿔도 전체 프레임을 풀지 않는다."""
    display_order = prepare_display_order(tables["RQ_DISPLAY_ORDER"])
    digest = sc.display_order_digest(tables["RQ_DISPLAY_ORDER"])

    def demand(split: str, products: tuple[str, ...] = ()) -> pd.DataFrame:
        return sc.get_process_product_demand(
            key,
            digest,
            WAFER_PROCESS,
            split,
            _period_months(),
            _scenario_tables=tables,
            _reference_tables=tables,
            _display_order=display_order,
            products=products,
        )

    demand("제품정보")
    assert counted == [key], "첫 호출만 계산 결과를 받는다"
    counted.clear()

    demand("Stack")
    demand("제품정보", ("DEMO PRODUCT A",))
    for month in _period_months():
        sc.get_process_month_trace(
            key, WAFER_PROCESS, month, _scenario_tables=tables, _reference_tables=tables
        )
    demand("제품정보")

    assert counted == []


def test_a_new_content_token_recomputes(tables: dict[str, pd.DataFrame]) -> None:
    before_key: sc.ScenarioCacheKey = (1, f"test-process-before-{uuid4().hex}", START, END)
    after_key: sc.ScenarioCacheKey = (1, f"test-process-after-{uuid4().hex}", START, END)
    edited = dict(tables)
    upeh = tables["RQ_UPEH"].copy()
    upeh["UPEH"] = pd.to_numeric(upeh["UPEH"]) * 0.5
    edited["RQ_UPEH"] = upeh

    def demand(cache_key: sc.ScenarioCacheKey, scenario: dict[str, pd.DataFrame]) -> pd.DataFrame:
        return sc.get_process_product_demand(
            cache_key,
            "no-order",
            WAFER_PROCESS,
            "제품정보",
            _period_months(),
            _scenario_tables=scenario,
            _reference_tables=scenario,
            _display_order=None,
        )

    before = demand(before_key, tables)
    after = demand(after_key, edited)
    month = month_column(TRACE_MONTH)

    assert after[month].tolist() == pytest.approx([2 * value for value in before[month]])
    before_trace = sc.get_process_month_trace(
        before_key, WAFER_PROCESS, TRACE_MONTH, _scenario_tables=tables, _reference_tables=tables
    )
    after_trace = sc.get_process_month_trace(
        after_key, WAFER_PROCESS, TRACE_MONTH, _scenario_tables=edited, _reference_tables=edited
    )
    assert after_trace.routes["UPEH"].tolist() == pytest.approx(
        [0.5 * value for value in before_trace.routes["UPEH"]]
    )


def test_the_period_slice_bounds_the_product_months(
    key: sc.ScenarioCacheKey, tables: dict[str, pd.DataFrame]
) -> None:
    """캐시 키의 조회기간 밖 달을 물으면 그 달 칸은 0 이다(계산 결과가 그 기간으로 잘려 있다)."""
    outside = 202606
    demand = sc.get_process_product_demand(
        key,
        "no-order",
        WAFER_PROCESS,
        "제품정보",
        (START, outside),
        _scenario_tables=tables,
        _reference_tables=tables,
        _display_order=None,
    )

    assert outside > END
    assert demand[month_column(outside)].eq(0.0).all()
    assert demand[month_column(START)].gt(0).all()


def test_home_display_rates_follow_the_home_chain() -> None:
    """확보율 보정(%)을 얹은 뒤 선행 B/O 변동률을 곱한다 — HOME 과 같은 함수·같은 차례다."""
    securement = pd.DataFrame(
        {
            "생산계획년월": [202611, 202612, 202611],
            "공정": [" Mold ", "Mold", "Saw"],
            "가용대수": [10.0, 10.0, 5.0],
            "소요대수": [10.0, 8.0, 5.0],
            "확보율": [1.0, 1.25, 1.0],
        }
    )
    execution = pd.DataFrame(
        {"생산계획년월": [202611], "공정": ["Mold"], "증감 확보율": [5.0], "비고": ["점검"]}
    )
    advance = pd.DataFrame({"생산계획년월": [202611, 202612], "변동률": [0.5, 1.0]})

    assert home_display_rates(
        securement, process="Mold", months=[202611, 202612, 202701], advance_processes=()
    ) == {
        202611: 1.0,
        202612: 1.25,
        202701: None,
    }
    with_execution = home_display_rates(
        securement,
        process="Mold",
        months=[202611, 202612],
        execution_rows=execution,
        advance_processes=(),
    )
    assert with_execution[202611] == pytest.approx(1.05)
    assert with_execution[202612] == pytest.approx(1.25)
    both = home_display_rates(
        securement,
        process="Mold",
        months=[202611, 202612],
        execution_rows=execution,
        advance_ratio=advance,
        advance_processes=("Mold",),
    )
    assert both[202611] == pytest.approx(1.05 * 0.5)
    assert both[202612] == pytest.approx(1.25)
    # 선행 B/O 는 라인 그룹 FRONT 공정에만 곱한다 — FRONT 밖 공정은 보정만 얹힌다.
    outside = home_display_rates(
        securement,
        process="Mold",
        months=[202611, 202612],
        execution_rows=execution,
        advance_ratio=advance,
        advance_processes=("Saw",),
    )
    assert outside[202611] == pytest.approx(1.05)


# ------------------------------------------------------------------ 부품 × 부하 예외 선언

# 두 부품 견본에 더하는 그 제품의 Buffer 칩 구성 · 수율(합성 값). EDS 수율은 부품마다 다르게 두고
# Core 의 B 배율(`PART_B_EDS_YIELD_FACTOR`)과도 다르게 두어 두 부품의 산식 배율이 갈린다.
BUFFER_NET_DIE = 600
BUFFER_BE_YIELD = 0.97
BUFFER_EDS_YIELD = {PART_A: 0.9, PART_B: 0.75}


def _two_part_tables_with_buffer() -> dict[str, pd.DataFrame]:
    """두 부품 견본에 그 제품의 Buffer 칩 구성 · 수율 행을 부품마다 더한 표.

    견본은 두 부품이 Capa Code 를 함께 쓰는 꼴이라(`split_capa_code=False`) 부하 키가 `CUSTOM`
    으로만 갈린다. 그래서 선언 산식의 바탕(부하 키마다 Buffer Wafer 부하 × Core `구분_Chip`)이
    부품마다 따로 서는 것은 바탕 키에 `CUSTOM` 이 들 때뿐이다 — 빠지면 두 부품의 바탕이 한 키에
    겹쳐 그 Core 줄이 「부하 예외 바탕 없음」 으로 빠진다(AGENTS 6장 「공정별 부하 산출 예외」 (e)).
    """
    tables = two_part_tables(split_capa_code=False)
    chip = tables["RQ_CHIP_QTY"]
    buffer_chip = chip.loc[chip["제품정보"].eq(TWO_PART_PRODUCT)].copy()
    buffer_chip["WF 구분"] = "Buffer"
    buffer_chip["구분_Chip"] = 1
    buffer_chip["Net Die"] = BUFFER_NET_DIE
    tables["RQ_CHIP_QTY"] = pd.concat([chip, buffer_chip], ignore_index=True)
    yields = tables["RQ_YLD"]
    buffer_yields = yields.loc[yields["제품정보"].eq(TWO_PART_PRODUCT)].copy()
    buffer_yields["WF 구분"] = "Buffer"
    buffer_yields["EDS_수율"] = buffer_yields["CUSTOM"].map(BUFFER_EDS_YIELD)
    buffer_yields["BE_수율"] = BUFFER_BE_YIELD
    tables["RQ_YLD"] = pd.concat([yields, buffer_yields], ignore_index=True)
    return tables


def _hand_exception_ratio(tables: dict[str, pd.DataFrame], part: str, month: int) -> float:
    """선언 공정 Core 경로 부하량의 손 산식 배율 — (Buffer Wafer × Core `구분_Chip`) ÷ 일반 Core
    Wafer.

    Wafer = 생산수량 × 1000 × `구분_Chip` ÷ EDS ÷ BE ÷ Net Die 라 생산수량이 지워진다. 대당 Capa 는
    선언과 무관하므로 소요대수(= 부하량 ÷ 대당 Capa)도 같은 배율로 바뀐다.
    """

    def value(name: str, division: str, column: str) -> float:
        frame = tables[name]
        picked = (
            frame["제품정보"].eq(TWO_PART_PRODUCT)
            & frame["CUSTOM"].eq(part)
            & frame["WF 구분"].eq(division)
        )
        if "생산계획년월" in frame.columns:
            picked &= pd.to_numeric(frame["생산계획년월"]).eq(month)
        values = pd.to_numeric(frame.loc[picked.fillna(False).to_numpy(), column])
        assert len(values) == 1, (name, division, column)
        return float(values.sum())

    def wafer(division: str) -> float:
        return (
            value("RQ_CHIP_QTY", division, "구분_Chip")
            / value("RQ_YLD", division, "EDS_수율")
            / value("RQ_YLD", division, "BE_수율")
            / value("RQ_CHIP_QTY", division, "Net Die")
        )

    return wafer("Buffer") * value("RQ_CHIP_QTY", "Core", "구분_Chip") / wafer("Core")


def test_a_route_load_declaration_flows_into_the_part_rows_and_their_cache_cells() -> None:
    """부품이 둘인 제품이 부하 예외 선언 공정을 지날 때 — 선언(계산 토큰)과 부품 갈라 보임(Q7)이
    함께 닿는 자리다. 선언은 내장 시드 견본의 선언(`seed_route_declaration` — 시드 첫 WF Core
    공정)이다.

    - (a) 같은 선언에서 부품 행의 합은 접은 표의 그 제품 행과 같다(제품 두 분류 모두).
    - (b) 선언이 있으면 부품 행이 부품마다 그 부품의 Buffer Wafer × Core `구분_Chip` 으로 바뀐다 —
      선언 없는 부품 행에 견준 배율이 손으로 푼 산식 배율이고 두 부품의 배율이 다르다.
    - (c) 계산 키는 빌더(`scenario_cache_key`)로만 짓는다. 선언 판이 바뀌면 키가 바뀌고(비움 판은
      선언 없음과 같은 키), 공정 Capa 상세 두 래퍼와 제약 시뮬레이션이 같은 길로 읽는 표가 그 판의
      숫자다 — 근거 ① 상위 제품과 제약 어댑터의 부품 Rc 가 같은 판의 부품 행과 같고, 두 판의 칸이
      섞이지 않는다.
    """
    tables = _two_part_tables_with_buffer()
    declaration = seed_route_declaration()
    ((process, formula),) = declaration.items()
    assert process == WAFER_PROCESS
    # 판이 바뀜 — 이번 데이터에 없는 공정 하나를 더한 판. 이 공정의 숫자는 같아도 키는 다르다.
    widened = {**declaration, "DEMO-예외 공정": formula}
    months = _months(tables["RQ_PKG_PLAN"])
    columns = [month_column(month) for month in months]
    scenario = {"content_token": f"test-parts-route-exception-{uuid4().hex}"}

    def key(route_exceptions: Mapping[str, str]) -> sc.ScenarioCacheKey:
        return sc.scenario_cache_key(
            1, scenario, months[0], months[-1], route_exceptions=route_exceptions
        )

    plain_key, declared_key, widened_key = (
        key(NO_ROUTE_LOAD_EXCEPTIONS),
        key(declaration),
        key(widened),
    )
    assert key({}) == plain_key
    assert len({plain_key, declared_key, widened_key}) == 3
    assert {(item[0], item[2], item[3]) for item in (plain_key, declared_key, widened_key)} == {
        (plain_key[0], plain_key[2], plain_key[3])
    }

    display_order = prepare_display_order(tables["RQ_DISPLAY_ORDER"])
    digest = sc.display_order_digest(tables["RQ_DISPLAY_ORDER"])

    def demand(cache_key: sc.ScenarioCacheKey, split: str = "제품정보") -> pd.DataFrame:
        return sc.get_process_product_demand(
            cache_key,
            digest,
            process,
            split,
            tuple(months),
            _scenario_tables=tables,
            _reference_tables=tables,
            _display_order=display_order,
            limit=10_000,
        )

    def part_values(table: pd.DataFrame) -> dict[str, list[float]]:
        """부품 → 보이는 달마다 그 부품 행의 값(표 차례)."""
        mine = table.loc[table["제품정보"].eq(TWO_PART_PRODUCT).to_numpy()]
        return {
            str(part): [float(item) for item in values]
            for part, values in zip(
                mine["CUSTOM"].tolist(), mine[columns].to_numpy().tolist(), strict=True
            )
        }

    plain, declared = demand(plain_key), demand(declared_key)

    # (a) 같은 선언 — 부품 행의 합 = 접은 제품 행.
    rows = sc.get_process_calculation_rows(
        declared_key, process, _scenario_tables=tables, _reference_tables=tables
    )
    for split in PART_SPLITS:
        parted = demand(declared_key, split)
        folded = build_process_product_demand(
            rows.required_equipment,
            process=process,
            split=split,
            months=months,
            display_order=display_order,
            limit=10_000,
        )
        mine = parted["제품정보"].eq(TWO_PART_PRODUCT).to_numpy()
        assert parted.loc[mine, "CUSTOM"].tolist() == [PART_A, PART_B], split
        assert folded["CUSTOM"].eq(PART_NOT_SPLIT).all(), split
        whole = folded.loc[folded["제품정보"].eq(TWO_PART_PRODUCT), columns]
        assert parted.loc[mine, columns].sum().tolist() == pytest.approx(
            whole.sum().tolist(), abs=TOLERANCE, rel=0
        ), split

    # (b) 선언이 부품 갈래까지 — 부품마다 손 산식 배율.
    plain_parts, declared_parts = part_values(plain), part_values(declared)
    assert list(declared_parts) == [PART_A, PART_B]
    ratios: dict[str, set[float]] = {PART_A: set(), PART_B: set()}
    for part in (PART_A, PART_B):
        for month, base, value in zip(months, plain_parts[part], declared_parts[part], strict=True):
            if base <= 0:
                continue
            ratio = _hand_exception_ratio(tables, part, month)
            ratios[part].add(round(ratio, 12))
            assert value == pytest.approx(base * ratio, rel=1e-9), (part, month)
    assert ratios[PART_A] and ratios[PART_B]
    assert ratios[PART_A].isdisjoint(ratios[PART_B])

    # (c) 판마다 제 칸 — 같은 숫자의 판(widened)도 제 칸이고, 앞 판의 칸은 그대로 남는다.
    pd.testing.assert_frame_equal(demand(widened_key), declared)
    pd.testing.assert_frame_equal(demand(plain_key), plain)
    month = next(
        month
        for index, month in enumerate(months)
        if all(plain_parts[part][index] > 0 for part in (PART_A, PART_B))
    )
    for cache_key, table in ((plain_key, plain), (declared_key, declared), (widened_key, declared)):
        trace = sc.get_process_month_trace(
            cache_key, process, month, _scenario_tables=tables, _reference_tables=tables
        )
        top = dict(
            zip(
                trace.evidence.top_products[PRODUCT_LABEL_COLUMN].tolist(),
                trace.evidence.top_products["소요대수"].tolist(),
                strict=True,
            )
        )
        shown = dict(
            zip(
                table[PRODUCT_LABEL_COLUMN].tolist(),
                table[month_column(month)].tolist(),
                strict=True,
            )
        )
        for part in (PART_A, PART_B):
            assert float(top[_part_label(part)]) == pytest.approx(
                float(shown[_part_label(part)]), abs=TOLERANCE, rel=0
            ), (cache_key[1], part)

        process_months = pd.DataFrame(
            {
                "공정": process,
                "생산계획년월": months,
                "소요대수": [float(table[column].sum()) for column in columns],
                "가용대수": [1.0] * len(months),
            }
        )
        choices = constraint_product_choices(table)
        for part in (PART_A, PART_B):
            choice = choices[_part_label(part)]
            inputs = constraint_month_inputs(
                process_months,
                table,
                process=process,
                product=choice.product,
                part=choice.part,
                months=months,
                general_target=lambda _month: 1.1,
            )
            assert [item.constrained_demand for item in inputs] == pytest.approx(
                part_values(table)[part], abs=TOLERANCE, rel=0
            ), (cache_key[1], part)

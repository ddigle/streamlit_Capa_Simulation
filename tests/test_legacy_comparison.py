# Purpose: 기존 결과 대조의 집계 단위가 뒤집히지 않게 고정한다.

"""원천의 기존 결과와 신규 계산을 맞춰 보는 규칙.

**접는 층을 어디서 잡느냐가 전부다.** 원천은 경로(공정·STEP·MCP)별로 행이 펼쳐져 있고
기존 결과 컬럼은 그 경로 행마다 같은 값이 반복된다. 그래서 기존 쪽은 계획 한 줄
(`RQ_PKG_PLAN` 업무 키) × `WF 구분` 을 한 칸으로 보고 그 안의 반복만 접은 뒤 대조 키로
합산한다.

처음에는 접는 층을 한 단계 위(대조 키)에서 잡았다. 그러자 같은 대조 키에 계획 줄이
여럿인 경우 — Capa Code·Customer·CS 가 다른 줄들 — 이 "값이 갈린다" 로 분류돼 대조에서
통째로 빠졌고, 샘플에서 Wafer 270키 중 121키만 보고 "완전 일치" 라는 거짓 결론이 났다.
`test_separate_plan_rows_are_summed_not_treated_as_a_conflict` 가 그 회귀를 막는다.

`기존 0·신규 있음` 을 따로 세는 것도 같은 이유다. 기존값이 0 이면 비율을 구할 수 없는데
예전에는 `fillna(0.0)` 으로 통과 처리해 59건을 놓쳤다.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from typing import cast

import pandas as pd
import pytest

from capa_simulation.io.core_data_source import load_core_data_contract
from capa_simulation.services.core_data_derivation import CUSTOM_BLANK
from capa_simulation.services.legacy_comparison import (
    AGREE_GROUP,
    CHIP_TAIL_RATE,
    COMPARISON_KEYS,
    COMPARISONS,
    FORMULA_INPUTS,
    GROUP_COLUMN,
    MANY_VALUES,
    OTHER_GROUP,
    PLAN_ROW_METRIC,
    RATIO_COLUMN,
    SUSPECT_GROUP,
    WAFER_ROUTE_FACTORS,
    WAFER_ROUTE_RESULTS,
    ChipOutlierShape,
    ChipTailMix,
    FactorAgreement,
    FactorFold,
    FormulaInput,
    LegacyMetric,
    PlanRowDiagnostics,
    ProcessConsistency,
    ResultFold,
    RouteCells,
    RouteFactor,
    RouteLink,
    RouteValueSpread,
    ScalingCheck,
    attach_formula_inputs,
    blank_process_volume,
    chip_outlier_shape,
    chip_tail_keys_with,
    chip_tail_mix,
    compare_metric,
    describe_ratios,
    difference_distribution,
    factor_agreement,
    fold_route_cells,
    fold_route_result,
    folded_route_totals,
    group_spread,
    hourly_rate,
    input_applies,
    legacy_grain,
    measured_wafer_load,
    median_ratio,
    plan_line_keys,
    plan_row_diagnostics,
    plan_row_frame,
    process_consistency,
    ratio_distribution,
    ratio_groups,
    route_cells,
    route_factor_by_key,
    route_factor_values,
    scaling_check,
    source_custom_aligned,
    split_mixed_processes,
    split_route_cells,
    summarize_comparison,
    time_agreement,
    zero_legacy_split,
)
from capa_simulation.services.required_equipment import REQB_COLUMNS
from capa_simulation.services.unit_capacity import PERFORMANCE_KEYS, calculate_unit_capacity

METRIC = LegacyMetric(label="Wafer 부하량 (매)", legacy_column="WF수(매)")
CONTRACT = load_core_data_contract()

# 대조 키 밖에 있으면서 계획 줄을 가르는 컬럼들. 이것이 다르면 서로 다른 계획이다.
_PLAN_DEFAULTS = {
    "양산구분": "양산",
    "CS": "MP",
    "Capa Code": "CAPA-1",
    "Customer": "고객가",
    "Pack Code": "PACK-1",
}


def _plan_row(value: float, *, routes: int = 31, **overrides: object) -> pd.DataFrame:
    """계획 한 줄이 경로 `routes` 개로 펼쳐진 원천 조각.

    기존 결과 컬럼은 그 경로 행마다 같은 값으로 반복된다 — 실제 원천이 그렇다.
    """
    fields: dict[str, object] = {
        "생산계획년월": 202608,
        "제품정보": "Product-A",
        "Stack": "8H",
        "CUSTOM": CUSTOM_BLANK,
        "WF 구분": "Core",
        **_PLAN_DEFAULTS,
        **overrides,
    }
    return pd.DataFrame(
        {**{k: [v] * routes for k, v in fields.items()}, "WF수(매)": [value] * routes}
    )


def _core(*rows: pd.DataFrame) -> pd.DataFrame:
    return pd.concat(rows, ignore_index=True)


def _calculated(*values: float, **overrides: object) -> pd.DataFrame:
    fields: dict[str, object] = {
        "생산계획년월": 202608,
        "제품정보": "Product-A",
        "Stack": "8H",
        "CUSTOM": CUSTOM_BLANK,
        "WF 구분": "Core",
        **overrides,
    }
    return pd.DataFrame({**{k: [v] * len(values) for k, v in fields.items()}, "물량": list(values)})


def _compare(core: pd.DataFrame, calculated: pd.DataFrame) -> pd.DataFrame:
    return compare_metric(core, calculated, METRIC, CONTRACT)


def test_repeated_route_rows_are_folded_not_summed() -> None:
    """한 계획 줄의 경로 31행에 같은 값이 반복돼도 기존값은 그 값 하나여야 한다."""
    comparison = _compare(_core(_plan_row(100.0)), _calculated(100.0))

    assert len(comparison) == 1
    assert comparison["기존값"].iloc[0] == 100.0
    assert comparison["차이"].iloc[0] == 0.0
    assert summarize_comparison(comparison)["허용 초과"] == 0


def test_separate_plan_rows_are_summed_not_treated_as_a_conflict() -> None:
    """같은 대조 키의 서로 다른 계획 줄은 **합산**이다. 값이 갈린 것이 아니다.

    이것을 값 불일치로 처리했다가 실제로 270키 중 149키를 대조에서 빠뜨렸다.
    """
    core = _core(
        _plan_row(100.0).assign(**{"Capa Code": "CAPA-1"}),
        _plan_row(60.0).assign(**{"Capa Code": "CAPA-2"}),
    )

    comparison = _compare(core, _calculated(160.0))
    summary = summarize_comparison(comparison)

    assert comparison["기존값"].iloc[0] == 160.0
    assert bool(comparison["값 불일치"].iloc[0]) is False
    assert summary["대조 건수"] == 1
    assert summary["값 불일치"] == 0


def test_a_real_difference_still_shows_up() -> None:
    """집계를 고쳤다고 진짜 차이까지 가려지면 안 된다."""
    comparison = _compare(_core(_plan_row(100.0)), _calculated(110.0))

    assert comparison["차이"].iloc[0] == 10.0
    assert comparison["차이율"].iloc[0] == 0.1
    assert summarize_comparison(comparison)["허용 초과"] == 1


def test_conflict_inside_one_plan_row_is_reported_not_picked() -> None:
    """한 계획 줄의 경로 행끼리 값이 갈리면 접을 수 없다. 조용히 고르지 않는다."""
    core = _plan_row(100.0, routes=2)
    core.loc[1, "WF수(매)"] = 200.0

    comparison = _compare(core, _calculated(100.0))
    summary = summarize_comparison(comparison)

    assert pd.isna(comparison["기존값"].iloc[0])
    assert bool(comparison["값 불일치"].iloc[0]) is True
    assert summary["값 불일치"] == 1
    assert summary["대조 건수"] == 0
    # 집계 실패를 "기존이 비워 둔 자리" 로 흘려보내면 안 된다.
    assert summary["신규에만 있음"] == 0


def test_one_sided_keys_are_counted_by_direction() -> None:
    """기존이 비워 둔 자리와 신규가 놓친 자리는 뜻이 정반대다."""
    calculated = pd.concat(
        [_calculated(100.0), _calculated(50.0, 제품정보="Product-B")], ignore_index=True
    )

    summary = summarize_comparison(_compare(_core(_plan_row(100.0)), calculated))

    assert summary["대조 건수"] == 1
    assert summary["신규에만 있음"] == 1
    assert summary["기존에만 있음"] == 0


def test_zero_legacy_value_is_counted_apart_from_a_ratio_breach() -> None:
    """기존값 0 은 비율이 없다. 통과로 세면 안 되고 허용 초과와 뭉쳐도 안 된다."""
    comparison = _compare(_core(_plan_row(0.0)), _calculated(5.0))
    summary = summarize_comparison(comparison)

    assert comparison["차이"].iloc[0] == 5.0
    assert pd.isna(comparison["차이율"].iloc[0])
    assert summary["기존 0·신규 있음"] == 1
    assert summary["허용 초과"] == 0
    assert summary["최대 차이율"] is None


def test_grain_follows_the_pkg_plan_business_key() -> None:
    """기존값이 한 번 기록되는 단위는 계약의 계획 업무 키다. 키가 늘면 대조도 따라간다."""
    assert legacy_grain(CONTRACT) == [*CONTRACT.derived_keys["RQ_PKG_PLAN"], "WF 구분"]
    assert COMPARISON_KEYS == ["생산계획년월", "제품정보", "Stack", "CUSTOM", "WF 구분"]


def test_plan_rows_that_differ_only_by_pack_code_are_summed_in_the_grain() -> None:
    """Pack Code 가 업무 키가 되면 두 줄은 각각의 그레인이라 대조 키에서 더해진다.

    승격 전에는 같은 그레인 안에서 값이 갈린 것으로 보여 `값 불일치` 가 되고 기존값이
    비워졌다 — 대조에서 통째로 빠지는 자리다.
    """
    core = _core(
        _plan_row(100.0).assign(**{"Pack Code": "PACK-1"}),
        _plan_row(60.0).assign(**{"Pack Code": "PACK-2"}),
    )

    comparison = _compare(core, _calculated(160.0))

    assert len(comparison) == 1
    assert comparison["기존값"].iloc[0] == 160.0
    assert bool(comparison["값 불일치"].iloc[0]) is False
    assert summarize_comparison(comparison)["값 불일치"] == 0


def test_two_custom_parts_stay_apart_in_the_comparison_keys() -> None:
    """한 제품의 두 부품(`CUSTOM`)은 대조 키에서 더하지 않는다 — 부품마다 한 줄로 맞댄다."""
    core = _core(_plan_row(100.0, CUSTOM="DEMO_CUSTOM_A"), _plan_row(60.0, CUSTOM="DEMO_CUSTOM_B"))
    calculated = pd.concat(
        [_calculated(100.0, CUSTOM="DEMO_CUSTOM_A"), _calculated(60.0, CUSTOM="DEMO_CUSTOM_B")],
        ignore_index=True,
    )

    comparison = _compare(core, calculated)

    assert comparison["CUSTOM"].tolist() == ["DEMO_CUSTOM_A", "DEMO_CUSTOM_B"]
    assert comparison["기존값"].tolist() == [100.0, 60.0]
    assert comparison["차이"].tolist() == [0.0, 0.0]


def _custom_tables(*values: object) -> dict[str, pd.DataFrame]:
    """리비전 표 묶음 — `RQ_PKG_PLAN` 의 `CUSTOM` 이 `values`, 다른 CUSTOM 키 표는 빈 표 ·
    칸 없음."""
    return {
        "RQ_PKG_PLAN": pd.DataFrame({"CUSTOM": list(values)}),
        "RQ_YLD": pd.DataFrame(columns=["CUSTOM"]),
        # 0039 전 사본처럼 칸이 없는 표는 표지뿐으로 본다.
        "RQ_UPEH": pd.DataFrame({"제품정보": ["Product-A"]}),
    }


def test_a_source_custom_follows_a_revision_that_never_split_parts() -> None:
    """리비전의 CUSTOM 키 표가 모두 표지(빈 값 포함)뿐이면 원천 `CUSTOM` 을 표지로 바꾼 사본으로
    맞댄다 — 0039 전 등록분은 원천 칸에 그때 값이 남아 있어 그대로면 키가 두 쪽에 갈린다. 원천은
    고치지 않는다."""
    raw = _core(_plan_row(100.0, CUSTOM="DEMO_CUSTOM_A"))
    unaligned = summarize_comparison(_compare(raw, _calculated(100.0)))
    assert (unaligned["대조 건수"], unaligned["기존에만 있음"], unaligned["신규에만 있음"]) == (
        0,
        1,
        1,
    )

    aligned = source_custom_aligned(raw, _custom_tables(CUSTOM_BLANK, " - ", None, ""))

    assert aligned is not raw
    assert aligned["CUSTOM"].eq(CUSTOM_BLANK).all()
    assert raw["CUSTOM"].eq("DEMO_CUSTOM_A").all()
    assert aligned.drop(columns=["CUSTOM"]).equals(raw.drop(columns=["CUSTOM"]))
    summary = summarize_comparison(_compare(aligned, _calculated(100.0)))
    assert (summary["대조 건수"], summary["허용 초과"], summary["신규에만 있음"]) == (1, 0, 0)


def test_a_source_custom_is_kept_when_the_revision_split_parts() -> None:
    """리비전 CUSTOM 키 표에 표지 아닌 값이 하나라도 있으면 원천 그대로(같은 객체)다. CUSTOM 키
    표가 아닌 표의 값 · 원천이 이미 빈 값뿐 · 원천에 칸이 없음도 바꾸지 않는다."""
    raw = _core(_plan_row(100.0, CUSTOM="DEMO_CUSTOM_A"))
    split = {**_custom_tables(CUSTOM_BLANK), "RQ_YLD": pd.DataFrame({"CUSTOM": ["DEMO_CUSTOM_B"]})}

    assert source_custom_aligned(raw, split) is raw
    outside = {**_custom_tables(CUSTOM_BLANK), "RQ_RUN_RATE": pd.DataFrame({"CUSTOM": ["X"]})}
    assert source_custom_aligned(raw, outside) is not raw
    blank_source = _core(_plan_row(100.0, CUSTOM=None))
    assert source_custom_aligned(blank_source, _custom_tables(CUSTOM_BLANK)) is blank_source
    without = raw.drop(columns=["CUSTOM"])
    assert source_custom_aligned(without, _custom_tables(CUSTOM_BLANK)) is without


# ------------------------------------------------------------- 분포로만 접기 (사내 실데이터 확인용)


def _keyed(legacy: list[float | None], fresh: list[float | None]) -> pd.DataFrame:
    """제품마다 계획 한 줄. `None` 은 그쪽에 키가 없다는 뜻이다."""
    core_rows = [
        _plan_row(value, routes=3, 제품정보=f"Product-{index}")
        for index, value in enumerate(legacy)
        if value is not None
    ]
    calculated = pd.concat(
        [
            _calculated(value, 제품정보=f"Product-{index}")
            for index, value in enumerate(fresh)
            if value is not None
        ],
        ignore_index=True,
    )
    return _compare(_core(*core_rows), calculated)


def test_difference_distribution_counts_only_comparable_keys() -> None:
    """한쪽에만 있는 키·기존 0 인 키는 차이율 분포에 들지 않는다. 합계는 비율로만 남는다."""
    comparison = _keyed(
        [100.0, 100.0, 100.0, 0.0, 50.0, None], [100.0, 100.5, 120.0, 5.0, None, 7.0]
    )

    spread = difference_distribution(comparison)

    assert spread.keys == 3
    assert spread.median == pytest.approx(0.005)
    assert spread.maximum == pytest.approx(0.2)
    assert dict(spread.over) == {0.001: 2, 0.01: 1}
    # 대조 건수(기존 0 포함 4키)의 Σ신규 ÷ Σ기존.
    assert spread.sum_ratio == pytest.approx((100.0 + 100.5 + 120.0 + 5.0) / 300.0)


def test_ratio_distribution_shows_a_thousandfold_unit_gap() -> None:
    """단위가 1000 배 갈리면 비율이 1000 근처에 몰린다 — 값을 내보내지 않고 단위를 가린다."""
    comparison = _keyed([1000.0, 2010.0, 3.0, 0.0], [1.0, 2.0, 3.0, 4.0])

    spread = ratio_distribution(comparison)

    assert spread.keys == 3
    # 기존 0 인 키는 대조 건수에 들지만 비율은 없다.
    assert spread.undefined == 1
    assert dict(spread.near) == {1.0: 1, 1000.0: 2, 0.001: 0}
    assert dict(spread.decades) == {0: 1, 3: 2}


def test_describe_ratios_skips_non_positive_pairs() -> None:
    spread = describe_ratios(pd.Series([2.0, 0.0, -1.0, 4.0]), pd.Series([1.0, 1.0, 1.0, None]))

    assert spread.keys == 1
    assert spread.undefined == 3
    assert spread.median == 2.0


def test_custom_keys_fold_inside_their_grain_before_summing() -> None:
    """소요대수처럼 경로마다 값이 다른 컬럼은 경로 키까지 접는 단위로 잡아야 더해진다."""
    core = pd.concat(
        [
            _plan_row(1.5, routes=2, 공정="P1"),
            _plan_row(2.5, routes=2, 공정="P2"),
        ],
        ignore_index=True,
    )
    calculated = _calculated(1.5, 2.5).assign(공정=["P1", "P2"])
    metric = LegacyMetric(label="소요대수", legacy_column="WF수(매)", new_column="물량")
    keys = ["생산계획년월", "공정"]

    folded = compare_metric(
        core, calculated, metric, CONTRACT, keys=keys, grain=[*legacy_grain(CONTRACT), "공정"]
    )

    assert folded.columns[:2].tolist() == keys
    assert folded["기존값"].tolist() == [1.5, 2.5]
    assert folded["차이"].tolist() == [0.0, 0.0]
    with pytest.raises(ValueError, match="접는 단위 밖"):
        compare_metric(core, calculated, metric, CONTRACT, keys=keys)


# ------------------------------------------------------------- Chip 부하량 정식 대조 (2026-10-08)


def test_plan_chip_is_a_formal_comparison_on_plan_lines() -> None:
    """`Plan_Chip(K개)` 는 계획 줄(Pack Code 합산) × WF 구분으로 맞댄다. `GOOD_DIE` 는 빠진다."""
    chip = next(metric for metric in COMPARISONS if metric.legacy_column == "Plan_Chip(K개)")
    assert chip.plan_line
    assert "GOOD_DIE" not in {metric.legacy_column for metric in COMPARISONS}
    assert plan_line_keys(CONTRACT) == [k for k in legacy_grain(CONTRACT) if k != "Pack Code"]

    renamed = {"WF수(매)": "Plan_Chip(K개)"}
    core = _core(
        _plan_row(100.0).assign(**{"Pack Code": "PACK-1"}).rename(columns=renamed),
        _plan_row(60.0).assign(**{"Pack Code": "PACK-2"}).rename(columns=renamed),
        _plan_row(7.0).assign(**{"Capa Code": "CAPA-2"}).rename(columns=renamed),
    )
    plan_fields = {key: value for key, value in _PLAN_DEFAULTS.items() if key != "Pack Code"}
    calculated = pd.concat(
        [
            _calculated(100.0, 60.0).assign(**plan_fields),
            _calculated(7.0).assign(**{**plan_fields, "Capa Code": "CAPA-2"}),
        ],
        ignore_index=True,
    )

    comparison = compare_metric(core, calculated, chip, CONTRACT)

    # 계획 줄마다 한 칸 — 월×제품×Stack×WF 구분 하나로 뭉치지 않는다. Pack Code 둘은 더한다.
    assert len(comparison) == 2
    assert sorted(comparison["기존값"].tolist()) == [7.0, 160.0]
    assert comparison["차이"].tolist() == [0.0, 0.0]


# ------------------------------------------------------------- 소요대수 ≈60 배 가르기


def _path_key(
    process: str, area: str, basis: str, month: int, product: str, legacy: float, fresh: float
) -> dict[str, object]:
    """`compare_metric(keys=REQB_COLUMNS)` 결과 한 줄과 같은 꼴."""
    return {
        "생산계획년월": month,
        "Area_Name": area,
        "공정": process,
        "양산구분": "양산",
        "제품정보": product,
        "Stack": "8H",
        "CUSTOM": CUSTOM_BLANK,
        "Capa Code": "CAPA-1",
        "Customer": "고객가",
        "CS": "MP",
        "WF 구분": "Core",
        "STEP_SEQ": f"{process}-S1",
        "MCP_SEQ": "1A",
        "소요기준": basis,
        "기존값": legacy,
        "신규값": fresh,
        "값 불일치": False,
    }


def _sixty_fold_paths() -> pd.DataFrame:
    """공정 셋 × 두 달 × 두 제품. 일부러 ×60 무리를 만든다.

    - `P-MI`(MI · CHIP) — 전부 기존 = 신규 × 60.
    - `P-WF`(Main · WF) — 202608 만 × 60, 202607 은 × 1. 달이 이 공정을 가른다.
    - `P-OK`(Main · CHIP) — 전부 × 1. `P-MI` 와 부하량(공정 없는 키)을 같이 쓴다.
    """
    rows: list[dict[str, object]] = []
    for month in (202607, 202608):
        for product in ("Product-A", "Product-B"):
            rows.append(_path_key("P-MI", "MI", "CHIP", month, product, 60.0, 1.0))
            fold = 60.0 if month == 202608 else 1.0
            rows.append(_path_key("P-WF", "Main", "WF", month, product, 2.0 * fold, 2.0))
            rows.append(_path_key("P-OK", "Main", "CHIP", month, product, 3.0, 3.0))
    return pd.DataFrame(rows)


def _formula_input(label: str) -> FormulaInput:
    return next(item for item in FORMULA_INPUTS if item.label == label)


def test_ratio_groups_split_sixty_one_and_the_rest() -> None:
    pairs: list[tuple[float, float | None]] = [
        (60.0, 1.0),
        (61.5, 1.0),
        (1.02, 1.0),
        (7.0, 1.0),
        (0.0, 1.0),
        (5.0, None),
    ]
    frame = pd.DataFrame(
        [
            _path_key("P", "Main", "WF", 202608, f"Product-{index}", legacy, fresh or float("nan"))
            for index, (legacy, fresh) in enumerate(pairs)
        ]
    )

    groups = ratio_groups(frame)

    assert groups.frame[GROUP_COLUMN].tolist() == [
        SUSPECT_GROUP,
        SUSPECT_GROUP,
        AGREE_GROUP,
        OTHER_GROUP,
    ]
    # 기존 0 은 대조 건수에 들지만 비율이 없다. 신규가 빈 키는 대조 건수부터 아니다.
    assert groups.undefined == 1
    # 61.5 는 ±5% 안이지만 60 에 딱 붙지는 않는다 — 단위 상수라면 딱 붙는다.
    assert groups.tight == 1


def test_process_consistency_finds_the_mixed_process_and_what_splits_it() -> None:
    groups = ratio_groups(_sixty_fold_paths())
    frame = groups.frame.assign(순번=range(len(groups.frame)))

    assert groups.size(SUSPECT_GROUP) == 6
    assert groups.size(AGREE_GROUP) == 6
    assert process_consistency(frame) == ProcessConsistency(
        processes=3, all_suspect=1, all_agree=1, all_other=0, mixed=1, partly_other=0
    )
    splits = {
        count.attribute: (count.splits, count.fails, count.trivial)
        for count in split_mixed_processes(frame, ["생산계획년월", "제품정보", "순번"])
    }
    assert splits == {"생산계획년월": (1, 0, 0), "제품정보": (0, 1, 0), "순번": (0, 0, 1)}


def test_scaling_one_input_by_sixty_counts_what_it_fixes_and_what_it_breaks() -> None:
    """키 하나로는 어느 인자든 60 배를 맞춘다. 가르는 것은 인자 값을 같이 쓰는 ≈1 키다."""
    frame = ratio_groups(_sixty_fold_paths()).frame

    def check(label: str) -> ScalingCheck:
        item = _formula_input(label)
        return scaling_check(frame, item.keys, input_applies(frame, item))

    # ST 는 MI 에만 걸리고, MI 공정은 전부 ×60 이다 — 혼자서 그 넷을 설명한다.
    assert check("ST") == ScalingCheck(applicable=4, fixed=4, collateral=0)
    # UPEH 는 Main 에만 — P-WF 의 202608 둘. 값이 달마다 정해져 202607 과 나눠 쓰지 않는다.
    assert check("UPEH") == ScalingCheck(applicable=2, fixed=2, collateral=0)
    # 달×공정 단위 인자는 여섯 모두를 ≈1 하나 건드리지 않고 고친다.
    assert check("RUN_DAY") == ScalingCheck(applicable=6, fixed=6, collateral=0)
    # 공정 단위 모듈수는 P-WF 를 고치면 그 공정의 ≈1 둘이 같이 60 배가 된다.
    assert check("모듈수") == ScalingCheck(applicable=6, fixed=4, collateral=2)
    # 부하량은 공정이 없는 키라 P-MI 와 P-OK 가 같이 쓴다 — P-MI 를 고치면 P-OK 넷이 어긋난다.
    assert check("부하량") == ScalingCheck(applicable=6, fixed=2, collateral=4)
    # Net Die 는 WF 에만 걸린다 — P-WF 의 202608 둘.
    assert check("Net Die").applicable == 2


def test_formula_inputs_are_read_per_key_and_a_minutes_input_stands_out() -> None:
    """≈60 무리의 RUN_DAY 만 60 분의 1 이면 무리 중앙의 비가 그것을 드러낸다. 표 표기는 흡수한다."""
    frame = ratio_groups(_sixty_fold_paths()).frame
    run_day = pd.DataFrame(
        {
            "생산계획년월": ["202607", "202608", "202607", "202608", "202607", "202608"],
            "공정": [" P-MI", "P-MI", "p-wf", "P-WF", "P-OK", "P-OK "],
            "RUN_DAY": [0.5, 0.5, 30.0, 0.5, 30.0, 30.0],
        }
    )
    required = frame.loc[:, REQB_COLUMNS].assign(부하량=10.0)

    inputs = attach_formula_inputs(frame, required, {"RQ_RUN_DAY": run_day})

    spread = group_spread(inputs, inputs["RUN_DAY"])
    assert spread[SUSPECT_GROUP].median == 0.5
    assert spread[AGREE_GROUP].median == 30.0
    assert median_ratio(spread) == pytest.approx(1 / 60)
    assert inputs["부하량"].eq(10.0).all()
    # 표가 없으면 빈 칸이다 — 멈추지 않는다.
    assert inputs["UPEH"].isna().all()


def test_hourly_rate_is_the_rate_the_capacity_calculation_uses() -> None:
    """8-2 산식 인자 표의 `환산_UPEH` 는 대당 Capa 계산과 같은 식이다 — MI 는 60 ÷ ST(분 단위)."""
    rows = [
        ("MAIN", "WF", "P-1", 45.0, None),
        ("Main", "CHIP", "P-2", 72_000.0, None),
        ("mi", "WF", "P-3", None, 2.0),
        ("MI", "CHIP", "P-4", None, 0.5),
        ("MI ", "PKG", "P-5", None, 0.25),
    ]
    upeh = pd.DataFrame(
        {
            "생산계획년월": 202608,
            "Area_Name": [row[0] for row in rows],
            "소요기준": [row[1] for row in rows],
            "공정": [row[2] for row in rows],
            "STEP_SEQ": "S1",
            "MCP_SEQ": "1A",
            "양산구분": "양산",
            "제품정보": "Product-A",
            "Stack": "8H",
            "CUSTOM": CUSTOM_BLANK,
            "WF 구분": "Core",
            "UPEH": [row[3] for row in rows],
            "ST": [row[4] for row in rows],
        }
    )
    by_month = upeh[["생산계획년월", "공정", "양산구분"]]
    calculated = calculate_unit_capacity(
        upeh,
        by_month.assign(CAPA_RUN_RATE=0.8),
        by_month.assign(편중률=1.0),
        upeh[["공정"]].assign(모듈수=1.0),
        upeh[["생산계획년월", "공정"]].assign(RUN_DAY=30.0),
        upeh[PERFORMANCE_KEYS].assign(**{"Lot 측정률": 1.0}),
        upeh[PERFORMANCE_KEYS].assign(WF측정률=1.0),
    ).set_index("공정")["환산_UPEH"]

    rate = hourly_rate(upeh).set_axis(upeh["공정"])

    assert rate.tolist() == pytest.approx([45.0, 72.0, 30.0, 0.12, 0.24])
    assert rate.tolist() == pytest.approx(calculated.reindex(rate.index).tolist())


def test_hourly_rate_leaves_a_non_positive_st_blank() -> None:
    frame = pd.DataFrame(
        {"Area_Name": ["MI", "MI"], "소요기준": ["WF", "WF"], "UPEH": None, "ST": [0.0, -1.0]}
    )

    assert hourly_rate(frame).isna().all()


def test_time_agreement_is_one_when_upeh_and_minutes_st_tell_the_same_speed() -> None:
    """UPEH × ST ÷ 60 — ST 가 정의(한 개당 분)대로면 1. 한쪽이라도 없거나 0 이하면 빈 값."""
    frame = pd.DataFrame(
        {"UPEH": [120.0, 120.0, None, 0.0], "ST": [0.5, 30.0, 0.5, 0.5]},
    )

    agreement = time_agreement(frame)

    assert agreement.iloc[0] == pytest.approx(1.0)
    # 초로 적힌 ST 는 정의와 달라 60 배로 드러난다.
    assert agreement.iloc[1] == pytest.approx(60.0)
    assert agreement.iloc[2:].isna().all()


def test_route_columns_are_counted_by_group_without_values() -> None:
    frame = ratio_groups(_sixty_fold_paths()).frame
    route = frame.loc[:, REQB_COLUMNS].copy()
    route["모델명"] = frame[GROUP_COLUMN].map({SUSPECT_GROUP: "M-60", AGREE_GROUP: "M-1"})
    # ≈1 키 하나는 경로 행이 둘이고 모델이 갈린다.
    first_agree = frame.index[frame[GROUP_COLUMN].eq(AGREE_GROUP)][0]
    extra = route.loc[[first_agree]].assign(모델명="M-1b")
    route = pd.concat([route, extra], ignore_index=True)

    link = RouteLink.build(frame, route)
    contrast = link.contrast("모델명")

    assert contrast is not None
    assert contrast.distinct == {SUSPECT_GROUP: 1, AGREE_GROUP: 2, OTHER_GROUP: 0}
    assert (contrast.shared, contrast.suspect_only, contrast.suspect_only_keys) == (0, 1, 6)
    assert contrast.agree_only == 2
    assert int(link.labels("모델명").eq(MANY_VALUES).sum()) == 1
    assert link.contrast("없는 칸") is None


def test_route_totals_fold_repeats_and_sum_pack_codes() -> None:
    """`일 필요` 는 기존 소요대수와 같은 규칙 — 같은 계획 줄의 반복은 접고 Pack Code 는 더한다."""
    frame = ratio_groups(_sixty_fold_paths()).frame.iloc[:2]
    first, second = frame.loc[:, REQB_COLUMNS].to_dict("records")
    route = pd.DataFrame(
        [
            {**first, "Pack Code": "PK-1", "일 필요": 2.0},
            {**first, "Pack Code": "PK-2", "일 필요": 3.0},
            {**second, "Pack Code": "PK-1", "일 필요": 4.0},
            {**second, "Pack Code": "PK-1", "일 필요": 4.0},
        ]
    )

    totals = folded_route_totals(frame, route, "일 필요", legacy_grain(CONTRACT))

    assert totals.tolist() == [5.0, 4.0]


# ------------------------------------------------------------------ Wafer 경로 값 가르기


def _route_row(
    product: str,
    process: str,
    area: str | None,
    basis: str | None,
    value: float,
    **extra: object,
) -> dict[str, object]:
    """원천 한 행 — 계획 줄 키는 `_plan_row` 와 같고 경로 칸을 더한다. `area` 가 없으면 계획 행."""
    return {
        "생산계획년월": 202608,
        "제품정보": product,
        "Stack": "8H",
        "CUSTOM": CUSTOM_BLANK,
        "WF 구분": "Core",
        **_PLAN_DEFAULTS,
        "Area_Name": area,
        "공정": process,
        "STEP_SEQ": f"{process}-S1",
        "MCP_SEQ": "1A",
        "소요기준": basis,
        "Para": "1",
        "WF측정률": 0.5,
        "Lot 측정률": 1.0,
        "WF수(매)": value,
        **extra,
    }


def _wafer_routes() -> pd.DataFrame:
    """계획 줄 셋. 원천 경로 값 = 계획 줄 값 × Step수 로 갈리게 심는다.

    - A — 계획 행(100) + 경로 넷(Step수 2·3·4·3). Step수 3 이 둘이라 Step수 가 「가름」이다.
    - B — 경로 둘(Step수 2·3), `Lot 측정률` 이 비었다 — 그 후보로는 판정할 수 없다.
    - C — 경로 값이 모두 같고 0 인 행 하나 — 0 만 빼면 갈리지 않는다.
    """
    rows = [
        _route_row("A", "-", None, None, 100.0),
        _route_row("A", "P1", "Main", "CHIP", 200.0, Step수="2"),
        _route_row("A", "P2", "Main", "WF", 300.0, Step수="3"),
        _route_row("A", "P3", "MI", "CHIP", 400.0, Step수="4"),
        _route_row("A", "P4", "Main", "WF", 300.0, Step수="3"),
        _route_row("B", "P1", "Main", "CHIP", 100.0, Step수="2", **{"Lot 측정률": None}),
        _route_row("B", "P2", "Main", "WF", 150.0, Step수="3", **{"Lot 측정률": None}),
        _route_row("C", "P1", "Main", "CHIP", 70.0, Step수="2"),
        _route_row("C", "P2", "Main", "WF", 70.0, Step수="3"),
        _route_row("C", "P3", "MI", "CHIP", 0.0, Step수="4"),
    ]
    return pd.DataFrame(rows)


def _factor(label: str) -> RouteFactor:
    return next(factor for factor in WAFER_ROUTE_FACTORS if factor.label == label)


def test_route_cells_count_the_split_that_plan_rows_and_zeros_do_not_explain() -> None:
    spread, cells = route_cells(_wafer_routes(), "WF수(매)", legacy_grain(CONTRACT))

    # 셋 모두 `compare_metric` 이 접지 못하는 칸이다. 그 가운데 C 는 0 행만 빼면 한 값이다.
    assert spread == RouteValueSpread(cells=3, split=3, route_cells=3, route_split=2)
    assert len(cells.frame) == 8  # 계획 행과 0 행은 빠진다


def test_route_splits_are_told_by_the_attribute_that_carries_the_factor() -> None:
    _, cells = route_cells(_wafer_routes(), "WF수(매)", legacy_grain(CONTRACT))

    splits = {
        count.attribute: (count.splits, count.fails, count.trivial)
        for count in split_route_cells(cells, ["소요기준", "Step수", "Para", "없는 칸"])
    }

    # A 의 CHIP 경로 둘은 값이 다르다(못 가름). B 는 경로마다 소요기준이 달라 저절로 갈린다(자명).
    assert splits == {"소요기준": (0, 1, 1), "Step수": (1, 0, 1), "Para": (0, 2, 0)}


def test_dividing_by_the_carrying_column_folds_every_split_cell() -> None:
    _, cells = route_cells(_wafer_routes(), "WF수(매)", legacy_grain(CONTRACT))

    def fold(label: str) -> FactorFold:
        factor = _factor(label)
        return fold_route_cells(cells, route_factor_values(cells.frame, factor), label=label)

    assert fold("Step수") == FactorFold("Step수", testable=2, constant=0, divided=2, multiplied=0)
    # 칸 안에서 한 값인 칸은 무엇으로 나눠도 갈림이 남는다.
    assert fold("WF측정률") == FactorFold(
        "WF측정률", testable=2, constant=2, divided=0, multiplied=0
    )
    # B 에는 Lot 측정률이 없다 — 판정할 수 있는 칸은 A 하나다. 곱 후보도 같다.
    assert fold("Lot 측정률").testable == 1
    assert fold("Lot 측정률 × WF측정률") == FactorFold(
        "Lot 측정률 × WF측정률", testable=1, constant=1, divided=0, multiplied=0
    )
    # 원천에 없는 칸은 판정할 칸이 없다.
    assert fold("Shot수").testable == 0


def _result(label: str) -> RouteFactor:
    return next(factor for factor in WAFER_ROUTE_RESULTS if factor.label == label)


def _split_cells(**columns: list[float]) -> RouteCells:
    """경로 셋이 값 100·110·120 으로 갈리는 칸 하나 — 결과 칸 값은 `columns` 로 준다."""
    frame = pd.DataFrame(
        [
            _route_row(
                "A",
                f"P{index}",
                "Main",
                "WF",
                value,
                **{column: values[index] for column, values in columns.items()},
            )
            for index, value in enumerate((100.0, 110.0, 120.0))
        ]
    )
    return route_cells(frame, "WF수(매)", legacy_grain(CONTRACT))[1]


def test_result_columns_are_kept_apart_from_the_candidates() -> None:
    """`일 필요` 는 기존 시스템이 경로 값에서 만든 결과일 수 있다 — 설명 후보에 넣지 않는다."""
    labels = {factor.label for factor in WAFER_ROUTE_FACTORS}

    assert {factor.label for factor in WAFER_ROUTE_RESULTS} == {"일 필요", "TEST WF수(매)"}
    assert labels.isdisjoint({"일 필요", "TEST WF수(매)"})


def test_a_same_unit_result_column_is_tried_by_subtraction() -> None:
    cells = _split_cells(**{"TEST WF수(매)": [0.0, 10.0, 20.0]})

    assert fold_route_result(cells, _result("TEST WF수(매)")) == ResultFold(
        "TEST WF수(매)", additive=True, testable=1, constant=0, equal=0, inverse=1, forward=0
    )


def test_a_result_column_equal_to_the_value_explains_nothing() -> None:
    """결과 칸이 곧 경로 값이면 빼면 0 으로 「한 값」이 되지만 설명이 아니다 — 따로 센다."""
    cells = _split_cells(**{"TEST WF수(매)": [100.0, 110.0, 120.0]})

    assert fold_route_result(cells, _result("TEST WF수(매)")) == ResultFold(
        "TEST WF수(매)", additive=True, testable=1, constant=0, equal=1, inverse=0, forward=0
    )


def test_a_daily_result_column_folds_by_division_but_stays_a_result() -> None:
    """`일 필요` = 경로 값 ÷ 30 이면 나누면 한 값이 된다 — 원인이 아니라 결과라서 결과 칸 표에
    든다."""
    cells = _split_cells(**{"일 필요": [100.0 / 30, 110.0 / 30, 120.0 / 30]})

    fold = fold_route_result(cells, _result("일 필요"))

    assert (fold.additive, fold.testable, fold.equal, fold.inverse, fold.forward) == (
        False,
        1,
        0,
        1,
        0,
    )


def test_route_cells_do_not_mix_rows_that_share_an_index() -> None:
    frame = _wafer_routes()
    frame.index = [0] * len(frame)

    spread, _ = route_cells(frame, "WF수(매)", legacy_grain(CONTRACT))

    assert spread == RouteValueSpread(cells=3, split=3, route_cells=3, route_split=2)


def test_factor_agreement_tells_following_from_inverse_and_unrelated() -> None:
    frame = pd.DataFrame({RATIO_COLUMN: [3.0, 2.0, 1.0, 0.5, 1.0, 2.0]})
    factor = pd.Series([3.0, 2.0, 1.0, 2.0, 4.0, None])

    agreement = factor_agreement(frame, factor, label="Step수")

    # 후보가 1 인 키는 가를 수 없고, 후보가 빈 키는 세지 않는다.
    assert agreement == FactorAgreement(
        label="Step수", keys=5, off_one=4, near_factor=2, near_inverse=1, near_one=1
    )


def test_route_factors_are_read_per_key_from_the_source_route_rows() -> None:
    frame = ratio_groups(_sixty_fold_paths()).frame.iloc[:2]
    first, second = frame.loc[:, REQB_COLUMNS].to_dict("records")
    route = pd.DataFrame(
        [
            {**first, "Lot 측정률": 0.5, "WF측정률": 0.4},
            {**first, "Lot 측정률": 0.5, "WF측정률": 0.4},
            {**second, "Lot 측정률": "글자", "WF측정률": 0.4},
        ]
    )

    values = route_factor_by_key(RouteLink.build(frame, route), _factor("Lot 측정률 × WF측정률"))

    assert values.iloc[0] == pytest.approx(0.2)
    assert pd.isna(values.iloc[1])


def test_measured_wafer_load_moves_the_measurement_ratios_onto_the_load() -> None:
    """측정률은 대당 Capa 의 분모다. 비었거나 행이 없으면 계산과 같이 1.0, 값 0 이면 그 경로
    소요가 0 이라 이 값도 0 이다."""
    keys = ratio_groups(_sixty_fold_paths()).frame.loc[:, REQB_COLUMNS].iloc[:3]
    required = keys.assign(부하량=[10.0, 10.0, 10.0])
    performance = [key for key in REQB_COLUMNS if key not in {"Capa Code", "Customer", "CS"}]
    ratios = keys.loc[:, performance].drop(columns="소요기준")
    tables = {
        "RQ_LOT_RATIO": ratios.iloc[:2].assign(**{"Lot 측정률": [0.5, 0.0]}),
        "RQ_WF_RATIO": ratios.iloc[:1].assign(WF측정률=[0.4]),
    }

    load = measured_wafer_load(required, tables)

    # 첫 키 0.5 × 0.4, 둘째 키 Lot 0(→ 0), 셋째 키 행 없음 둘(→ 1.0 · 1.0).
    assert load.tolist() == pytest.approx([2.0, 0.0, 10.0])


# ------------------------------------------------------------------ 계획 행으로 접음


def _flagged(
    value: float, flag: object, process: object, area: object = None, **overrides: object
) -> pd.DataFrame:
    """원천 한 행 — 계획 줄 키는 `_plan_row` 와 같고 계획 표지 · 공정을 준다.

    `area` 를 비우면 공정이 든 행만 경로 행(`Area_Name` 있음)이다 — 원천 꼴 그대로.
    """
    named = isinstance(process, str) and process.strip() != ""
    shown = area if area is not None else ("Main" if named else pd.NA)
    return _plan_row(
        value, routes=1, 계획기초정보여부=flag, 공정=process, Area_Name=shown, **overrides
    )


def test_the_plan_row_fold_reads_the_plan_row_and_leaves_the_route_rows_out() -> None:
    """같은 칸의 경로 행 값이 계획 행과 달라도 이 갈래는 계획 행 값 하나로 맞댄다."""
    core = _core(_flagged(100.0, "Y", pd.NA), _flagged(300.0, "N", "P1"))
    calculated = _calculated(100.0)

    formal = summarize_comparison(_compare(core, calculated))
    folded = compare_metric(plan_row_frame(core), calculated, PLAN_ROW_METRIC, CONTRACT)
    summary = summarize_comparison(folded)

    # 정식 대조는 그대로 — 칸 안이 갈려 접지 못한다.
    assert (formal["값 불일치"], formal["대조 건수"]) == (1, 0)
    assert (summary["값 불일치"], summary["대조 건수"], summary["허용 초과"]) == (0, 1, 0)
    assert folded["차이"].tolist() == [0.0]
    assert set(folded["지표"]) == {PLAN_ROW_METRIC.label}
    assert plan_row_diagnostics(core).cells_split_in_one_process == 1


def test_a_plan_flagged_row_with_a_process_is_counted_not_folded() -> None:
    core = _core(_flagged(100.0, "Y", pd.NA), _flagged(300.0, "Y", "P1"))

    rows = plan_row_frame(core)
    folded = compare_metric(rows, _calculated(100.0), PLAN_ROW_METRIC, CONTRACT)
    found = plan_row_diagnostics(core)

    assert rows.index.tolist() == [0]
    assert folded["기존값"].tolist() == [100.0]
    assert (found.plan_rows, found.flagged_with_process, found.blank_process_unflagged) == (1, 1, 0)


def test_a_dummy_series_plan_row_of_zero_is_a_zero_legacy_value() -> None:
    """원천이 Dummy 계열 계획 행을 0 으로 실으면 「기존 0·신규 있음」 이다 — 허용 초과와 섞지
    않는다."""
    core = _core(
        _flagged(100.0, "Y", pd.NA),
        _flagged(0.0, "Y", pd.NA, **{"WF 구분": "Dummy"}),
        _flagged(0.0, "Y", pd.NA, **{"WF 구분": "Top_Dummy"}),
    )
    calculated = pd.concat(
        [
            _calculated(100.0),
            _calculated(5.0, **{"WF 구분": "Dummy"}),
            _calculated(7.0, **{"WF 구분": "Top_Dummy"}),
        ],
        ignore_index=True,
    )

    summary = summarize_comparison(
        compare_metric(plan_row_frame(core), calculated, PLAN_ROW_METRIC, CONTRACT)
    )

    assert (summary["대조 건수"], summary["기존 0·신규 있음"], summary["허용 초과"]) == (3, 2, 0)


def test_plan_rows_are_read_by_the_flag_rule_and_a_blank_process() -> None:
    """표지는 앞뒤 공백 · 대소문자를 무시하고(`plan_row_mask`), 공정은 NULL · 빈 글자 · 공백뿐이면
    빈다."""
    core = _core(
        _flagged(1.0, " y ", pd.NA),
        _flagged(2.0, "Y", ""),
        _flagged(3.0, "Y", "   "),
        _flagged(4.0, "Y", "P1"),
        _flagged(5.0, "N", pd.NA),
        _flagged(6.0, pd.NA, pd.NA),
    )
    core.index = [10, 11, 12, 13, 14, 15]

    rows = plan_row_frame(core)

    assert rows.index.tolist() == [10, 11, 12]
    assert rows["WF수(매)"].tolist() == [1.0, 2.0, 3.0]


def test_plan_row_diagnostics_count_rows_and_cells_without_values() -> None:
    """칸마다 하나의 뜻만 심는다 — A 같음 · B 한 공정만 갈림 · C 두 공정 · D 계획 행 값 둘 ·
    E 계획 행 없음 · F 경로 아닌 행만 갈림 · H 공정 빈 경로 행이 갈림."""

    def cell(
        product: str, *rows: tuple[float, object, object] | tuple[float, object, object, object]
    ) -> pd.DataFrame:
        return _core(*(_flagged(*row, 제품정보=product) for row in rows))

    core = _core(
        # 반올림만큼(0.05%)은 갈림이 아니다. 공정 빈 경로 밖 행(N)이 같은 값이다.
        cell("A", (100.0, "Y", pd.NA), (100.0, "N", "P1"), (100.05, "N", "P2"), (100.0, "N", "")),
        # 갈리는 행이 모두 P1 — 표기는 맞대기 꼴(`match_key`)로 본다. P3 의 0 행은 갈림이 아니다.
        cell(
            "B",
            (100.0, "Y", pd.NA),
            (300.0, "N", "P1"),
            (300.0, "N", " p1"),
            (100.0, "N", "P2"),
            (0.0, "N", "P3"),
        ),
        cell("C", (100.0, "Y", pd.NA), (300.0, "N", "P1"), (200.0, "N", "P2")),
        cell("D", (100.0, "Y", pd.NA), (110.0, "Y", pd.NA), (300.0, "N", "P1")),
        cell("E", (50.0, "N", "P1"), (50.0, "N", "P2")),
        # 공정 빈 N 행은 경로 행(`Area_Name`)이 아니라 갈림을 보지 않는다.
        cell("F", (100.0, "Y", pd.NA), (300.0, "N", pd.NA)),
        # 경로 행인데 공정이 비면 「한 공정」 이 아니다.
        cell("H", (100.0, "Y", pd.NA), (300.0, "N", "P1"), (300.0, "N", pd.NA, "Main")),
        # 값이 빈 행은 칸에 들지 않는다.
        cell("G", (float("nan"), "Y", pd.NA)),
    )

    found = plan_row_diagnostics(core)

    assert found == PlanRowDiagnostics(
        plan_rows=8,
        flagged_with_process=0,
        blank_process_unflagged=3,
        cells=7,
        cells_without_plan_row=1,
        cells_with_many_plan_values=1,
        cells_split_in_one_process=1,
    )
    # 이 갈래의 `값 불일치` 칸이 진단의 「계획 행 값 둘 이상」 과 같다.
    folded = compare_metric(
        plan_row_frame(core),
        _calculated(1.0).assign(**_PLAN_DEFAULTS),
        PLAN_ROW_METRIC,
        CONTRACT,
        keys=legacy_grain(CONTRACT),
    )
    assert int(folded["값 불일치"].sum()) == found.cells_with_many_plan_values


def test_a_cell_without_a_plan_row_drops_out_of_the_sum_at_the_default_keys() -> None:
    """계획 행 없는 칸은 대조 키에 따라 다르게 드러난다 — 기본 키에서 같은 키의 다른 칸에 계획 행이
    있으면 그 칸 값만 합에서 빠져 「허용 초과」 가 되고, 칸 단위 키에서는 「신규에만 있음」 이다."""
    core = _core(
        _flagged(100.0, "Y", pd.NA, **{"Capa Code": "CAPA-A"}),
        _flagged(100.0, "N", "P1", **{"Capa Code": "CAPA-A"}),
        _flagged(50.0, "N", "P1", **{"Capa Code": "CAPA-B"}),
    )
    rows = plan_row_frame(core)

    formal = summarize_comparison(_compare(core, _calculated(150.0)))
    folded = compare_metric(rows, _calculated(150.0), PLAN_ROW_METRIC, CONTRACT)
    summary = summarize_comparison(folded)
    by_cell = summarize_comparison(
        compare_metric(
            rows,
            pd.concat(
                [
                    _calculated(100.0).assign(**{**_PLAN_DEFAULTS, "Capa Code": "CAPA-A"}),
                    _calculated(50.0).assign(**{**_PLAN_DEFAULTS, "Capa Code": "CAPA-B"}),
                ],
                ignore_index=True,
            ),
            PLAN_ROW_METRIC,
            CONTRACT,
            keys=legacy_grain(CONTRACT),
        )
    )

    assert (formal["대조 건수"], formal["허용 초과"]) == (1, 0)
    assert folded["기존값"].tolist() == [100.0]
    assert (summary["대조 건수"], summary["허용 초과"], summary["신규에만 있음"]) == (1, 1, 0)
    assert (by_cell["대조 건수"], by_cell["허용 초과"], by_cell["신규에만 있음"]) == (1, 0, 1)
    assert plan_row_diagnostics(core).cells_without_plan_row == 1


def test_the_plan_row_fold_is_not_a_formal_comparison() -> None:
    """정식 대조 셋은 그대로다 — 이 갈래는 같은 Wafer 컬럼을 다른 지표 이름으로 읽을 뿐이다."""
    wafer = next(metric for metric in COMPARISONS if metric.legacy_column == "WF수(매)")

    assert PLAN_ROW_METRIC not in COMPARISONS
    assert PLAN_ROW_METRIC.legacy_column == wafer.legacy_column
    assert PLAN_ROW_METRIC.label != wafer.label
    assert not PLAN_ROW_METRIC.plan_line


# ------------------------------------------------------------- Chip 꼬리 키 모양
#
# 꼬리 키(차이율 > 1%)의 모양이 세 꼴에서 서로 다르게 나오는지 본다 — (가) 기존 칸을 0.001K 로
# 올림한 출력 양자화에 작은 계획 줄, (나) 형제 계획 줄 사이 나눔(합 보존), (다) 꼬리 없음. 합성 DEMO
# 값이다.

CHIP = next(metric for metric in COMPARISONS if metric.plan_line)
ROUTE = LegacyMetric(label="소요대수", legacy_column="소요대수", new_column="소요대수")
_CHIP_LINE: dict[str, object] = {
    "생산계획년월": 202608,
    "양산구분": "양산",
    "CS": "MP",
    "Stack": "8H",
    "Customer": "DEMO_CUST",
    "CUSTOM": CUSTOM_BLANK,
}
# (제품, Capa Code, Pack Code 마다 신규 Chip). 같은 제품은 같은 거친 키라 DEMO_P1 의 두 줄이 형제다.
# 값은 9 자리 소수라 잔 격자에도 놓이지 않는다. 끝 두 줄은 작은 계획 줄(하나는 Pack Code 둘)이고,
# 채움 줄 서른은 작은 두 줄이 맞대진 키의 하위 5% 안에 들 만큼 키를 늘린다.
_CHIP_LINES: tuple[tuple[str, str, tuple[float, ...]], ...] = (
    *((f"DEMO_Q{i}", "DEMO_K1", (150.0 + 3.123456789 * i,)) for i in range(1, 31)),
    ("DEMO_P1", "DEMO_K1", (512.123456789,)),
    ("DEMO_P1", "DEMO_K2", (301.987654321,)),
    ("DEMO_P2", "DEMO_K1", (250.314159265, 120.271828182)),
    ("DEMO_P3", "DEMO_K1", (480.161803398,)),
    ("DEMO_P4", "DEMO_K1", (333.333333331,)),
    ("DEMO_P5", "DEMO_K1", (275.141421356,)),
    ("DEMO_P6", "DEMO_K1", (199.173205081,)),
    ("DEMO_P7", "DEMO_K1", (421.223606797,)),
    ("DEMO_P8", "DEMO_K1", (366.244948974,)),
    ("DEMO_P9", "DEMO_K1", (0.000041234567,)),
    ("DEMO_P10", "DEMO_K1", (0.000123456789, 0.000234567891)),
)
_TINY = {("DEMO_P9", "DEMO_K1"), ("DEMO_P10", "DEMO_K1")}
_SIBLINGS = (("DEMO_P1", "DEMO_K1"), ("DEMO_P1", "DEMO_K2"))
_ROUTE_BASES = (("PKG", ""), ("CHIP", "Core"), ("WF", "Core"))
_NO_ROUTE = {"Area_Name": "", "공정": "", "STEP_SEQ": "", "MCP_SEQ": "", "소요기준": ""}


def _chip_shape(
    legacy: Callable[[str, str, int, float], float],
    route_scale: Callable[[str, str, str], float] = lambda *_: 1.0,
    lines: Sequence[tuple[str, str, tuple[float, ...]]] = _CHIP_LINES,
    split: Mapping[tuple[str, str], float] | None = None,
) -> ChipOutlierShape:
    """`lines`(기본 `_CHIP_LINES`)를 원천 · 신규 계산으로 펴서 두 대조를 만들고 꼬리 모양을 잰다.

    `legacy(제품, Capa Code, Pack Code 차례, 신규)` 가 그 칸의 기존 `Plan_Chip(K개)` 다. 계획 행
    하나와 경로 행 셋(소요기준 PKG · CHIP · WF — 첫 Pack Code 만)을 둔다. Core 경로 행은 기존 Chip
    칸을 되풀이해 싣는다(실제 원천처럼 — 접어서 한 칸). PKG 경로는 WF 구분이 비었다. 경로 기존
    소요대수는 신규 × `route_scale(제품, Capa Code, 소요기준)` 이다. `split` 의 계획 줄은 CHIP 경로
    행이 기존 칸에 그 값을 더해 실어 그 칸이 갈린다(`값 불일치`).
    """
    rows: list[dict[str, object]] = []
    fresh: list[dict[str, object]] = []
    required: list[dict[str, object]] = []
    for product, capa, packs in lines:
        line = {**_CHIP_LINE, "제품정보": product, "Capa Code": capa}
        olds = [legacy(product, capa, index, value) for index, value in enumerate(packs)]
        for index, old in enumerate(olds):
            rows.append(
                {
                    **line,
                    **_NO_ROUTE,
                    "WF 구분": "Core",
                    "Pack Code": f"DEMO_PK{index + 1}",
                    "Plan_Chip(K개)": old,
                    "소요대수": None,
                }
            )
        for number, (basis, division) in enumerate(_ROUTE_BASES, start=1):
            path = {
                **line,
                "WF 구분": division,
                "Area_Name": "Main",
                "공정": f"DEMO_{basis}",
                "STEP_SEQ": "1",
                "MCP_SEQ": "1",
                "소요기준": basis,
            }
            need = 10.0 * number
            shifted = (split or {}).get((product, capa), 0.0) if basis == "CHIP" else 0.0
            rows.append(
                {
                    **path,
                    "Pack Code": "DEMO_PK1",
                    "Plan_Chip(K개)": olds[0] + shifted if division else None,
                    "소요대수": need * route_scale(product, capa, basis),
                }
            )
            required.append({**path, "소요대수": need})
        fresh.append({**line, "WF 구분": "Core", "물량": sum(packs)})
    core = pd.DataFrame(rows)
    chip = compare_metric(core, pd.DataFrame(fresh), CHIP, CONTRACT)
    route = compare_metric(
        core,
        pd.DataFrame(required),
        ROUTE,
        CONTRACT,
        keys=REQB_COLUMNS,
        grain=[*legacy_grain(CONTRACT), *REQB_COLUMNS],
    )
    return chip_outlier_shape(core, chip, route, CONTRACT)


def _ceiled(_product: str, _capa: str, _index: int, value: float) -> float:
    """(가) 기존 칸만 0.001K 로 올림 — 큰 줄은 1% 안에 남고 작은 줄만 꼬리가 된다."""
    return math.ceil(value / 0.001) * 0.001


def _ceiled_chip_route(product: str, capa: str, basis: str) -> float:
    """(가) 기존 CHIP 경로 소요대수는 올린 Chip 칸을 따른다 — PKG · WF 경로는 그대로다."""
    if basis != "CHIP" or (product, capa) not in _TINY:
        return 1.0
    (packs,) = [packs for p, c, packs in _CHIP_LINES if (p, c) == (product, capa)]
    return _ceiled(product, capa, 0, packs[0]) / packs[0]


_MOVED = 30.0


def _split(product: str, capa: str, _index: int, value: float) -> float:
    """(나) 형제 두 줄 사이에서 기존이 물량을 옮겼다 — 합은 같다."""
    return value + {_SIBLINGS[0]: _MOVED, _SIBLINGS[1]: -_MOVED}.get((product, capa), 0.0)


def _split_route(product: str, capa: str, _basis: str) -> float:
    """(나) 계획 물량 층이 갈렸으므로 그 줄의 모든 소요기준 경로가 같은 비로 따라간다."""
    (packs,) = [packs for p, c, packs in _CHIP_LINES if (p, c) == (product, capa)]
    return _split(product, capa, 0, packs[0]) / packs[0]


def _same(_product: str, _capa: str, _index: int, value: float) -> float:
    return value


def _signature(shape: ChipOutlierShape) -> tuple[object, ...]:
    return (
        shape.unit,
        len(shape.tail),
        shape.rising,
        shape.within,
        shape.bottom_keys,
        shape.with_siblings,
        shape.routes,
    )


def test_chip_tail_shapes_tell_quantization_sibling_split_and_no_tail_apart() -> None:
    """세 꼴에서 모양이 서로 다르다 — 격자 · 꼬리 · 방향 · 격자 안 · 형제 · 경로 이탈이 저마다
    가른다."""
    quantized = _chip_shape(_ceiled, _ceiled_chip_route)
    split = _chip_shape(_split, _split_route)
    clean = _chip_shape(_same)

    # 기존 칸은 계획 줄 × Pack Code × WF 구분 — Core 경로 행이 되풀이한 값은 한 칸으로 센다.
    cells = sum(len(packs) for _p, _c, packs in _CHIP_LINES)
    assert quantized.cells == split.cells == clean.cells == cells
    assert quantized.keys == split.keys == clean.keys == len(_CHIP_LINES)

    # (다) 꼬리 없음 — 9 자리 소수라 어느 격자에도 99% 가 서지 않는다.
    assert clean.unit is None and clean.tail == () and clean.within is None
    assert clean.routes == (("PKG", 0, 0), ("CHIP", 0, 0), ("WF", 0, 0))

    # (가) 모든 칸이 0.001K 격자 위 · 꼬리는 작은 두 줄 · 기존이 크다 · |차이| < 격자 × 칸 · 하위.
    assert (quantized.unit, quantized.on_grid) == (0.001, cells)
    assert dict(quantized.grid)[0.01] < cells
    assert len(quantized.tail) == 2 and quantized.rising == 0 and quantized.within == 2
    assert quantized.highest_rank == pytest.approx(2 / len(_CHIP_LINES))
    assert quantized.bottom_keys == 2
    assert quantized.largest_share is not None and quantized.largest_share < 1e-5
    assert quantized.with_siblings == 0
    assert quantized.routes == (("PKG", 0, 2), ("CHIP", 2, 2), ("WF", 0, 2))
    assert [key.cells for key in quantized.tail] == [1, 2]
    assert all(key.rate > CHIP_TAIL_RATE for key in quantized.tail)

    # (나) 꼬리는 형제 두 줄 · 방향이 하나씩 갈림 · 형제 합은 그대로 · 모든 소요기준 경로가 함께
    # 벗어남.
    assert split.unit is None and split.within is None
    assert len(split.tail) == 2 and split.rising == 1
    assert split.with_siblings == 2 and [key.siblings for key in split.tail] == [2, 2]
    assert split.sibling_rate is not None and split.sibling_rate < 1e-12
    assert split.routes == (("PKG", 2, 2), ("CHIP", 2, 2), ("WF", 2, 2))
    assert split.largest_share is not None and split.largest_share > 1.0
    assert split.bottom_keys == 0

    signatures = {_signature(shape) for shape in (quantized, split, clean)}
    assert len(signatures) == 3


def test_chip_tail_shape_moves_when_its_input_changes() -> None:
    """빈 통과가 아니다 — 입력의 한 가지를 바꾸면 그 칸이 따라 움직인다."""
    # 0.01K 로 올리면 단위가 굵어진다.
    coarse = _chip_shape(lambda _p, _c, _i, value: math.ceil(value / 0.01) * 0.01)
    assert coarse.unit == 0.01
    # 형제 합을 깨면 형제 합 차이율이 선다.
    broken = _chip_shape(
        lambda product, capa, index, value: (
            value + (_MOVED if (product, capa) == _SIBLINGS[0] else 0.0)
        )
    )
    assert broken.sibling_rate is not None and broken.sibling_rate > 0.01
    assert broken.rising == 0 and broken.with_siblings == 1
    # 작은 줄의 PKG 경로도 벗어나면 PKG 칸이 센다.
    leaking = _chip_shape(
        _ceiled,
        lambda product, capa, basis: (
            2.0 if basis == "PKG" else _ceiled_chip_route(product, capa, basis)
        ),
    )
    assert leaking.routes == (("PKG", 2, 2), ("CHIP", 2, 2), ("WF", 0, 2))
    assert [key.routes[0] for key in leaking.tail] == [("PKG", 1, 1), ("PKG", 1, 1)]


def test_chip_tail_within_grid_scales_by_the_pack_codes_of_the_key() -> None:
    """Pack Code 둘을 더한 작은 줄은 |차이| 가 격자 하나를 넘어도 칸마다 격자 안이면 격자 안이다."""
    shape = _chip_shape(_ceiled, _ceiled_chip_route)
    (two,) = [key for key in shape.tail if key.cells == 2]
    packs = dict(((p, c), v) for p, c, v in _CHIP_LINES)[("DEMO_P10", "DEMO_K1")]
    gap = sum(_ceiled("", "", 0, value) for value in packs) - sum(packs)
    assert 0.001 < gap < 0.002
    assert two.within_grid is True


def test_chip_tail_shape_leaves_routes_empty_without_a_route_comparison() -> None:
    """경로 대조가 없으면(원천 소요대수가 빈 데이터셋) 경로 칸만 비운다."""
    core = pd.DataFrame(
        [
            {
                **_CHIP_LINE,
                **_NO_ROUTE,
                "제품정보": "DEMO_P1",
                "Capa Code": "DEMO_K1",
                "WF 구분": "Core",
                "Pack Code": "DEMO_PK1",
                "Plan_Chip(K개)": 2.0,
            }
        ]
    )
    fresh = core.drop(columns=["Pack Code", "Plan_Chip(K개)"]).assign(물량=1.5)
    shape = chip_outlier_shape(core, compare_metric(core, fresh, CHIP, CONTRACT), None, CONTRACT)

    assert shape.routes is None
    assert len(shape.tail) == 1 and shape.tail[0].routes == ()
    assert shape.unit == 1.0 and shape.within == 1 and shape.rising == 0


def _grid_shape(values: Sequence[float]) -> ChipOutlierShape:
    """계획 줄마다 칸 하나(기존 = 신규 = 그 값)인 Chip 대조의 꼬리 모양 — 격자만 본다."""
    core = pd.DataFrame(
        [
            {
                **_CHIP_LINE,
                **_NO_ROUTE,
                "제품정보": f"DEMO_P{index}",
                "Capa Code": "DEMO_K1",
                "WF 구분": "Core",
                "Pack Code": "DEMO_PK1",
                "Plan_Chip(K개)": value,
            }
            for index, value in enumerate(values)
        ]
    )
    fresh = core.drop(columns=["Pack Code", "Plan_Chip(K개)"]).assign(물량=list(values))
    return chip_outlier_shape(core, compare_metric(core, fresh, CHIP, CONTRACT), None, CONTRACT)


def test_chip_grid_does_not_seat_a_large_off_grid_value_on_a_fine_grid() -> None:
    """격자 허용은 값에 비례만 하지 않는다 — 큰 칸의 잔 자리가 잔 격자에 올라앉지 않는다."""
    shape = _grid_shape([123456.7891234, 2.5, 4.0, 16.9531, 16.953099999999992])
    grid = dict(shape.grid)

    # 16.9531 과 그 부동소수 잡음 꼴은 0.0001K 격자 위, 큰 값은 0.000001K 에도 아니다.
    assert (grid[1.0], grid[0.1], grid[0.0001], grid[1e-6]) == (1, 2, 4, 4)
    assert shape.unit is None and shape.on_grid == 4 and shape.tail == ()


def test_chip_grid_unit_needs_ninety_nine_percent_of_the_cells() -> None:
    """칸의 95% 만 0.001K 격자 위면 단위가 서지 않는다(`GRID_SHARE` 99%) — 칸 n 은 가장 잔 격자."""
    on = [1.0 + 0.001 * (2 * index + 1) for index in range(19)]
    shape = _grid_shape([*on, 0.1234567891])

    assert dict(shape.grid)[0.01] == 0 and dict(shape.grid)[0.001] == 19
    assert shape.cells == 20 and shape.unit is None and shape.on_grid == 19


# 범례(런북 8-6)의 칸 정의를 둥근 수로 못 박는다 — (제품, Capa Code, 신규, 기존). 채움 줄 열여섯은
# 기존 = 신규다. 맞대진 키 24 · 기존 0 인 키 하나(칸에는 안 들고 평균 · 순위에는 든다).
_PINNED: tuple[tuple[str, str, float, float], ...] = (
    *((f"DEMO_Q{i}", "DEMO_K1", 200.0 + 7 * i, 200.0 + 7 * i) for i in range(1, 17)),
    ("DEMO_A1", "DEMO_K1", 100.0, 120.0),  # 꼬리 · 형제 · 기존 큼
    ("DEMO_A1", "DEMO_K2", 50.0, 40.0),  # 꼬리 · 형제 · 신규 큼 · 기존이 B1 과 같다(순위 동률)
    ("DEMO_B1", "DEMO_K1", 40.0, 40.0),
    ("DEMO_C1", "DEMO_K1", 201.0, 200.0),  # 0.5% — 밖이 아니다
    ("DEMO_C2", "DEMO_K1", 101.0, 100.0),  # 딱 1% — 밖이 아니다(문턱을 넘어야 밖)
    ("DEMO_D1", "DEMO_K1", 2.0, 3.0),  # |차이| = 격자 × 칸 — 격자 안이 아니다 · 하위 2/24
    ("DEMO_D2", "DEMO_K1", 4.5, 5.0),  # 격자 안
    ("DEMO_Z1", "DEMO_K1", 7.0, 0.0),  # 기존 0
)
# 경로 기존 소요대수 ÷ 신규 — 차이율은 |1 − s| ÷ s. 1.005 는 0.5% 라 벗어남이 아니다. 밖이 아닌
# C1 줄의 경로는 벗어나도 세지 않는다.
_PINNED_ROUTES: dict[tuple[str, str, str], float] = {
    ("DEMO_A1", "DEMO_K1", "PKG"): 1.005,
    ("DEMO_A1", "DEMO_K1", "CHIP"): 1.2,
    ("DEMO_A1", "DEMO_K2", "PKG"): 1.5,
    ("DEMO_A1", "DEMO_K2", "CHIP"): 1.5,
    ("DEMO_A1", "DEMO_K2", "WF"): 1.5,
    ("DEMO_D2", "DEMO_K1", "WF"): 0.9,
    ("DEMO_C1", "DEMO_K1", "PKG"): 1.5,
    ("DEMO_C1", "DEMO_K1", "CHIP"): 1.5,
}


def _pinned_shape(
    table: Sequence[tuple[str, str, float, float]] = _PINNED,
    split: Mapping[tuple[str, str], float] | None = None,
) -> ChipOutlierShape:
    olds = {(product, capa): old for product, capa, _new, old in table}
    return _chip_shape(
        lambda product, capa, _index, _value: olds[(product, capa)],
        lambda product, capa, basis: _PINNED_ROUTES.get((product, capa, basis), 1.0),
        lines=[(product, capa, (new,)) for product, capa, new, _old in table],
        split=split,
    )


def test_chip_tail_shape_pins_the_legend_definitions() -> None:
    """범례대로 — 밖은 차이율 > 1%, 몫은 기존 ÷ 맞대진 키 기존값 평균(기존 0 키도 든다), 순위는
    기존값이 그 키 이하인 몫(동률은 위로), 격자 안은 |차이| < 격자 × 칸, 형제 합 차이율은 ÷ Σ기존,
    경로 이탈은 경로 키 차이율 > 1%, 칸 N 은 값(양수)이 든 칸만."""
    shape = _pinned_shape()
    mean = sum(old for *_, old in _PINNED) / len(_PINNED)

    assert (shape.keys, shape.cells, shape.unit, shape.on_grid) == (24, 23, 1.0, 23)
    # 차이율 큰 차례 — D1 · A1/K2 · A1/K1 · D2. 0.5% · 딱 1% 키는 밖이 아니다.
    assert [key.rate for key in shape.tail] == pytest.approx([1 / 3, 10 / 40, 20 / 120, 0.5 / 5])
    assert [key.rising for key in shape.tail] == [False, True, False, False]
    assert [key.share for key in shape.tail] == pytest.approx(
        [3 / mean, 40 / mean, 120 / mean, 5 / mean]
    )
    # 기존 0 · 3 · 5 · 40 · 40 · … — A1/K2 는 B1 과 동률이라 5/24 다.
    assert [key.rank for key in shape.tail] == pytest.approx([2 / 24, 5 / 24, 7 / 24, 3 / 24])
    assert [key.cells for key in shape.tail] == [1, 1, 1, 1]
    assert [key.within_grid for key in shape.tail] == [False, False, False, True]
    assert [key.siblings for key in shape.tail] == [1, 2, 2, 1]
    # A1 형제 합 — Σ신규 150 · Σ기존 160. 형제가 없으면 자기 차이율이다.
    assert [key.sibling_rate for key in shape.tail] == pytest.approx(
        [1 / 3, 10 / 160, 10 / 160, 0.5 / 5]
    )
    assert [key.routes for key in shape.tail] == [
        (("PKG", 0, 1), ("CHIP", 0, 1), ("WF", 0, 1)),
        (("PKG", 1, 1), ("CHIP", 1, 1), ("WF", 1, 1)),
        (("PKG", 0, 1), ("CHIP", 1, 1), ("WF", 0, 1)),
        (("PKG", 0, 1), ("CHIP", 0, 1), ("WF", 1, 1)),
    ]
    assert shape.routes == (("PKG", 1, 4), ("CHIP", 2, 4), ("WF", 2, 4))
    # 하위 5% 안인 꼬리 키는 없다 — D1 은 2/24(≈8%)다.
    assert (shape.rising, shape.within, shape.bottom_keys, shape.with_siblings) == (1, 1, 0, 2)
    assert shape.largest_share == pytest.approx(120 / mean)
    assert shape.sibling_rate == pytest.approx(1 / 3)


def test_chip_tail_siblings_leave_out_a_split_legacy_line() -> None:
    """형제 수 · 형제 합은 기존 칸이 경로 행마다 갈린(`값 불일치`) 계획 줄을 뺀다 — 맞대지 못한
    줄이다."""
    table = [
        ("DEMO_A1", "DEMO_K1", 100.0, 120.0),
        ("DEMO_A1", "DEMO_K2", 50.0, 40.0),
        ("DEMO_A1", "DEMO_K3", 30.0, 30.0),
    ]
    shape = _pinned_shape(table, split={("DEMO_A1", "DEMO_K3"): 1.0})

    assert shape.keys == 2 and len(shape.tail) == 2
    assert [key.siblings for key in shape.tail] == [2, 2]
    assert [key.sibling_rate for key in shape.tail] == pytest.approx([10 / 160, 10 / 160])


# ---------------------------------------------------------------------------------- 정보 줄 셋
#
# 8장 정보 칸(8-2Z · 8-2C3 · 8-2P2)의 순수 함수 — 합성 DEMO 키에 꼴을 하나씩 심고 칸마다 정확한
# 수를 맞댄다. 계약 어휘 밖 이름(`DEMO_` 꼴)은 결과 어디에도 담기지 않는다.

_ROUTE_BASE: dict[str, object] = {
    "생산계획년월": 202701,
    "Area_Name": "Main",
    "공정": "DEMO_P1",
    "양산구분": "양산",
    "제품정보": "DEMO_X",
    "Stack": "8H",
    "CUSTOM": CUSTOM_BLANK,
    "Capa Code": "DEMO_K",
    "Customer": "DEMO_C",
    "CS": "MP",
    "WF 구분": "Core",
    "STEP_SEQ": "S1",
    "MCP_SEQ": "M1",
    "소요기준": "WF",
}


def _route_key(**changes: object) -> dict[str, object]:
    return {**_ROUTE_BASE, **changes}


def _route_comparison(
    rows: Sequence[tuple[dict[str, object], float | None, float | None, bool]],
) -> pd.DataFrame:
    """경로 키 대조(`compare_metric` 꼴) — (키, 기존, 신규, 값 불일치)."""
    records = []
    for key, legacy, fresh, conflicting in rows:
        gap = None if legacy is None or fresh is None else fresh - legacy
        rate = None if gap is None or not legacy else abs(gap) / abs(legacy)
        records.append(
            {
                **key,
                "지표": "소요대수",
                "기존값": legacy,
                "신규값": fresh,
                "차이": gap,
                "차이율": rate,
                "값 불일치": conflicting,
            }
        )
    return pd.DataFrame.from_records(records)


def _ratio_table(
    column: str, rows: Sequence[tuple[dict[str, object], float | None]]
) -> pd.DataFrame:
    return pd.DataFrame.from_records(
        [{**{name: key[name] for name in PERFORMANCE_KEYS}, column: value} for key, value in rows]
    )


def test_the_zero_legacy_keys_split_by_ratio_state_area_and_division() -> None:
    """「기존 0·신규 있음」 은 `summarize_comparison` 과 같은 키이고(기존 0 · 신규 0, 한쪽만, 값
    불일치는 빠진다), 측정률 상태는 0 · 빈 값 · 행 없음 · 양수 · 음수를 가른다. 몫은 그 키 신규 합
    ÷ 대조 신규 전체 합, 어휘 밖 `WF 구분` 은 이름 없이 종류 수만."""
    a = _route_key(공정="DEMO_P1")
    b = _route_key(공정="DEMO_P2", Area_Name=" mi ", **{"WF 구분": "DEMO_ODD"})
    c = _route_key(공정="DEMO_P3", **{"WF 구분": "dummy"})
    d = _route_key(공정="DEMO_P4")
    e = _route_key(공정="DEMO_P5")
    f = _route_key(공정="DEMO_P6")
    g = _route_key(공정="DEMO_P7")
    h = _route_key(공정="DEMO_P8", **{"WF 구분": "DEMO_ODD2"})
    comparison = _route_comparison(
        [
            (a, 0.0, 5.0, False),
            (b, 0.0, 3.0, False),
            (c, 0.0, 2.0, False),
            (h, 0.0, 4.0, False),
            (d, 10.0, 6.0, False),  # 맞대진 보통 키
            (e, 0.0, 0.0, False),  # 기존 0 · 신규 0 — 차이 없음
            (f, None, 7.0, False),  # 신규에만
            (g, 0.0, 9.0, True),  # 값 불일치
        ]
    )
    lot = _ratio_table("Lot 측정률", [(a, 0.0), (b, None), (h, -1.0), (d, 1.0)])
    wf = _ratio_table("WF측정률", [(a, 0.5), (c, 0.0), (h, 0.25)])

    split = zero_legacy_split(
        comparison, {"RQ_LOT_RATIO": lot, "RQ_WF_RATIO": wf}, ("Buffer", "Core", "Top", "Dummy")
    )

    assert split.keys == summarize_comparison(comparison)["기존 0·신규 있음"] == 4
    # 신규 전체 합(맞대진 20 + 신규에만 7 + 불일치 9 = 36) 가운데 그 키 신규 14.
    assert split.share == pytest.approx(14 / 36)
    assert dict(split.lot) == {"zero": 1, "blank": 1, "missing": 1, "positive": 0, "negative": 1}
    assert dict(split.wf) == {"zero": 1, "blank": 0, "missing": 1, "positive": 2, "negative": 0}
    assert [(g.lot, g.wf, g.area, g.division, g.keys) for g in split.groups] == [
        ("zero", "positive", "Main", "Core", 1),
        ("blank", "missing", "MI", "", 1),
        ("missing", "zero", "Main", "Dummy", 1),
        ("negative", "positive", "Main", "", 1),
    ]
    assert [round(cast(float, g.share), 6) for g in split.groups] == [
        round(5 / 36, 6),
        round(3 / 36, 6),
        round(2 / 36, 6),
        round(4 / 36, 6),
    ]
    assert split.other_divisions == 2
    assert "DEMO_ODD" not in repr(split)


def test_a_zero_legacy_split_without_ratio_tables_reads_every_key_as_missing() -> None:
    comparison = _route_comparison(
        [(_route_key(), 0.0, 5.0, False), (_route_key(공정="DEMO_P2"), 1.0, 1.0, False)]
    )

    split = zero_legacy_split(comparison, {}, ("Core",))

    assert split.keys == 1 and split.share == pytest.approx(5 / 6)
    assert dict(split.lot)["missing"] == 1 and dict(split.wf)["missing"] == 1
    empty = zero_legacy_split(comparison.iloc[1:], {}, ("Core",))
    assert (empty.keys, empty.groups, empty.share) == (0, (), 0.0)


def test_a_folded_duplicate_ratio_key_reads_its_first_row_even_when_blank() -> None:
    """측정률 표에 맞대기(앞뒤 공백 · 대소문자 무시)로만 겹친 키가 있으면 그 첫 행의 상태다 — 첫
    행이 빈 값이면 뒤 행에 값이 있어도 「빈 값」 이다(첫 비지 않은 값 · 마지막 행이 아니다)."""
    key = _route_key(공정="DEMO_P1")
    comparison = _route_comparison([(key, 0.0, 5.0, False)])
    lot = _ratio_table(
        "Lot 측정률",
        [
            (_route_key(공정="DEMO_P1"), None),
            (_route_key(공정="demo_p1"), 0.0),
            (_route_key(공정=" Demo_P1 "), 0.5),
        ],
    )

    split = zero_legacy_split(comparison, {"RQ_LOT_RATIO": lot}, ("Core",))

    assert split.keys == 1
    assert dict(split.lot) == {"zero": 0, "blank": 1, "missing": 0, "positive": 0, "negative": 0}


_CHIP_BASE: dict[str, object] = {
    "생산계획년월": 202701,
    "양산구분": "양산",
    "CS": "MP",
    "제품정보": "DEMO_X",
    "Stack": "8H",
    "Capa Code": "DEMO_K",
    "Customer": "DEMO_C",
    "CUSTOM": "DEMO_A",
    "WF 구분": "Core",
}


def _chip_key(**changes: object) -> dict[str, object]:
    return {**_CHIP_BASE, **changes}


def _yield_table(rows: Sequence[tuple[dict[str, object], float]]) -> pd.DataFrame:
    keys = ["생산계획년월", "제품정보", "Stack", "CUSTOM", "WF 구분"]
    return pd.DataFrame.from_records(
        [
            {**{name: key[name] for name in keys}, "EDS_수율": eds, "BE_수율": 0.99}
            for key, eds in rows
        ]
    )


def test_the_chip_tail_mix_counts_divisions_eds_ratio_and_custom_split() -> None:
    """꼬리는 차이율 > 1% 인 맞대진 키다(`chip_outlier_shape` 와 같은 키). `WF 구분` 은 계약
    어휘만 이름으로, 기존 ÷ 신규 ≈ (1 − EDS) ÷ EDS(±0.1%) 는 EDS 0~1 · 신규 양수인 키만 — 견주지
    못한 꼬리 키(EDS 1 · 수율 행 없음)는 따로, 그 가운데 수율 행이 없는 키도 따로 센다. `CUSTOM`
    갈림은 같은 월 × 제품 × Stack × `WF 구분` 에 맞대진 `CUSTOM` 이 둘 이상인 꼬리 키다 — 등록이
    `Capa Code` 하나에 `CUSTOM` 하나만 받으므로 갈린 부품은 `Capa Code` 도 다르다."""
    core = _chip_key(제품정보="DEMO_P1")
    dummy = _chip_key(제품정보="DEMO_P2", **{"WF 구분": "DUMMY"})
    edge = _chip_key(제품정보="DEMO_P3", **{"WF 구분": "Dummy"})
    split_a = _chip_key(
        제품정보="DEMO_P4", CUSTOM="DEMO_A", **{"Capa Code": "DEMO_K1", "WF 구분": "Top_Dummy"}
    )
    split_b = _chip_key(
        제품정보="DEMO_P4", CUSTOM="DEMO_B", **{"Capa Code": "DEMO_K2", "WF 구분": "Top_Dummy"}
    )
    # 같은 제품의 다른 계획 줄(Customer 만 다름)은 CUSTOM 이 같아 갈림이 아니다.
    same = _chip_key(제품정보="DEMO_P1", Customer="DEMO_C2")
    odd = _chip_key(제품정보="DEMO_P5", **{"WF 구분": "DEMO_ODD"})
    near = _chip_key(제품정보="DEMO_P6")
    clash = _chip_key(제품정보="DEMO_P7")
    comparison = _route_comparison(
        [
            (core, 9.0, 10.0, False),  # 꼬리 · EDS 0.9 → 목표 0.111, 비 0.9
            (dummy, 2.5, 10.0, False),  # 꼬리 · EDS 0.8 → 목표 0.25, 비 0.25
            (edge, 2.6, 10.0, False),  # 꼬리 · 목표 0.25 의 ±0.1% 밖(0.26)
            (split_a, 5.0, 10.0, False),  # 꼬리 · CUSTOM 갈림
            (split_b, 10.0, 10.0, False),  # 꼬리 아님 · 같은 제품의 다른 부품(CUSTOM · Capa Code)
            (same, 10.0, 10.0, False),  # 꼬리 아님 · core 와 같은 제품 · 같은 CUSTOM
            (odd, 1.0, 10.0, False),  # 꼬리 · 어휘 밖
            (near, 100.0, 100.5, False),  # 차이율 0.5% — 꼬리 아님
            (clash, 1.0, 10.0, True),  # 값 불일치 — 꼬리 아님
        ]
    )
    yields = _yield_table([(core, 0.9), (dummy, 0.8), (edge, 0.8), (split_a, 1.0)])

    mix = chip_tail_mix(
        comparison, {"RQ_YLD": yields}, ("Buffer", "Core", "Top", "Dummy", "Top_Dummy")
    )

    assert mix == ChipTailMix(
        tail=5,
        divisions=(("Core", 1), ("Dummy", 2), ("Top_Dummy", 1)),
        other=1,
        other_kinds=1,
        eds_ratio=1,
        eds_unusable=2,  # split_a(EDS 1) · odd(수율 행 없음)
        eds_missing=1,  # odd
        custom_split=1,
    )
    assert mix.without_custom_split == 4
    bare = chip_tail_mix(comparison, {}, ("Core",))
    assert (bare.eds_ratio, bare.eds_unusable, bare.eds_missing) == (None, None, None)
    assert chip_tail_mix(comparison, {"RQ_YLD": yields}, ("Core",), tolerance=0.05).eds_ratio == 2


def test_the_tail_keys_with_marked_rows_meet_the_core_on_the_plan_line_key() -> None:
    """`chip_tail_keys_with` 는 꼬리 키(맞대진 키 · 차이율 > 1%) 가운데 표시된 파생 행을 하나라도
    가진 키만 센다 — 파생 행의 키 글자 앞뒤 공백 · 월 글자는 대조 키 꼴로 맞춘다. 꼬리 밖 키 · 값
    불일치 키의 행은 표시돼도 들지 않고, 표시가 없으면 0 이다."""
    tail_a = _chip_key(제품정보="DEMO_P1", **{"WF 구분": "DEMO DUMMY"})
    tail_b = _chip_key(제품정보="DEMO_P2", **{"WF 구분": "DEMO DUMMY"})
    tail_c = _chip_key(제품정보="DEMO_P3")
    calm = _chip_key(제품정보="DEMO_P4", **{"WF 구분": "DEMO DUMMY"})
    clash = _chip_key(제품정보="DEMO_P5", **{"WF 구분": "DEMO DUMMY"})
    comparison = _route_comparison(
        [
            (tail_a, 1.0, 10.0, False),
            (tail_b, 1.0, 10.0, False),
            (tail_c, 1.0, 10.0, False),
            (calm, 10.0, 10.0, False),
            (clash, 1.0, 10.0, True),
        ]
    )
    core = pd.DataFrame.from_records(
        [
            {**tail_a, "제품정보": " DEMO_P1 ", "생산계획년월": "202701"},
            {**tail_a, "Pack Code": "DEMO_PK2"},
            tail_b,
            tail_c,
            calm,
            clash,
        ]
    )
    # 공백 붙은 제품 · 글자 월인 tail_a 행 하나와 꼬리 밖 · 값 불일치 키의 행만 표시한다.
    marked = pd.Series(core.index.isin([0, 4, 5]), index=core.index)

    assert chip_tail_keys_with(core, comparison, marked) == 1
    assert chip_tail_keys_with(core, comparison, core["WF 구분"].eq("DEMO DUMMY")) == 2
    assert chip_tail_keys_with(core, comparison, pd.Series(False, index=core.index)) == 0
    assert chip_tail_keys_with(core, comparison, marked, threshold=10.0) == 0


def test_the_blank_process_volume_counts_producing_rows_by_plan_flag_kind() -> None:
    """공정이 빈데 계획 행이 아닌 행(앞뒤 공백 · 대소문자 무시)과 그 가운데 생산수량 > 0 인 행을
    `계획기초정보여부` 갈래(N · 빈칸 · 다른표기)로 센다. 계획 행 · 공정이 든 행은 들지 않는다."""
    core = pd.DataFrame(
        {
            "계획기초정보여부": ["N", "  ", " x ", "n", " y ", "N", None],
            "공정": ["", " ", None, "", "", "DEMO_P1", ""],
            "생산수량": [5.0, 3.0, 1.0, 0.0, 9.0, 9.0, -2.0],
        }
    )

    found = blank_process_volume(core)

    assert (found.rows, found.producing) == (5, 3)
    assert dict(found.flags) == {"N": 1, "빈칸": 1, "다른표기": 1}
    assert found.share == pytest.approx(0.6)
    assert blank_process_volume(core.iloc[4:6]).share is None

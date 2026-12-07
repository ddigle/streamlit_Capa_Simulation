# Purpose: 계획 세부수량 견주기의 한쪽 줄 알약 · 없는 쪽 0 셈 · % 차이 글을 고정한다.

"""한쪽 줄 · % 차이 계약(개편 views-13 · views-11 — one-side-rows (나) · home-diff-view (나)).

React 판 서버만 새 인자(`row_sides` · `percent`)를 넘긴다. 인자를 넘기지 않으면 지금 앱 꼴
그대로다 — 비교에만 있는 줄은 값 · 증감 모두 빈칸이고, 알약 주석이 없다.
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from capa_simulation.components.home_plan_detail_figures import (
    SIDE_COMPARISON_ONLY,
    SIDE_CURRENT_ONLY,
    build_plan_detail_figures,
    compared_month_cells,
    plan_detail_month_cells,
)
from capa_simulation.services.plan_gap import percent_gap_text, plan_gap_percent_texts

MONTHS = ["27.03", "27.04"]


def _aligned() -> tuple[pd.DataFrame, pd.DataFrame]:
    """맞춘 두 표(합성 DEMO) — H12C 는 둘 다, H16A 는 현재에만(27.04 23K), H10B 는 비교에만
    (27.04 15K)."""
    current = pd.DataFrame(
        {
            "제품정보": ["DEMO-H12C", "DEMO-H16A", "DEMO-H10B"],
            "Stack": ["12H", "16H", "8H"],
            "27.03": [81.0, None, None],
            "27.04": [83.0, 23.0, None],
        }
    )
    comparison = pd.DataFrame(
        {
            "제품정보": ["DEMO-H12C", "DEMO-H16A", "DEMO-H10B"],
            "Stack": ["12H", "16H", "8H"],
            "27.03": [71.0, None, None],
            "27.04": [73.0, None, 15.0],
        }
    )
    return current, comparison


SIDES = (None, SIDE_CURRENT_ONLY, SIDE_COMPARISON_ONLY)


def test_the_current_only_row_keeps_its_gap_and_the_comparison_only_row_counts_from_zero() -> None:
    current, comparison = _aligned()
    cells = compared_month_cells(current, MONTHS, comparison_detail=comparison, row_sides=SIDES)
    values, gaps = cells[1]
    assert values == ["83K", "23K", ""]
    assert gaps == ["+10K", "+23K", "-15K"]


def test_without_the_new_arguments_the_comparison_only_row_stays_blank_like_now() -> None:
    current, comparison = _aligned()
    values, gaps = plan_detail_month_cells(current, MONTHS, comparison_detail=comparison)[1]
    assert values == ["83K", "23K", ""]
    assert gaps == ["+10K", "+23K", ""]


def test_the_percent_view_blanks_the_current_only_row_and_writes_minus_100_for_the_other() -> None:
    current, comparison = _aligned()
    cells = plan_detail_month_cells(
        current, MONTHS, comparison_detail=comparison, row_sides=SIDES, percent=True
    )
    assert cells[1][1] == ["+13.70%", "", "-100.00%"]
    assert cells[0][1] == ["+14.08%", "", ""]


def test_a_comparison_only_row_in_a_month_where_both_are_empty_writes_nothing() -> None:
    current, comparison = _aligned()
    _values, gaps = compared_month_cells(
        current, MONTHS, comparison_detail=comparison, row_sides=SIDES
    )[0]
    assert gaps == ["+10K", "", ""]


def test_a_row_in_both_scenarios_with_an_empty_current_month_stays_blank() -> None:
    """한쪽 줄 셈은 줄이 한쪽에만 있을 때만이다 — 두 시나리오에 다 있는 줄의 빈 달은 지금처럼
    빈칸."""
    current, comparison = _aligned()
    current.loc[0, "27.04"] = None
    _values, gaps = compared_month_cells(
        current, MONTHS, comparison_detail=comparison, row_sides=SIDES
    )[1]
    assert gaps[0] == ""


def test_the_gap_month_whitelist_and_year_total_rules_hold_in_the_compared_cells() -> None:
    current, comparison = _aligned()
    cells = compared_month_cells(
        current,
        [*MONTHS, "27년"],
        comparison_detail=comparison,
        row_sides=SIDES,
        gap_month_labels={"27.04"},
        year_total_labels=("27년",),
    )
    assert cells[0][1] == ["", "", ""]
    # 연간 Total 은 계산 구간 달(27.04)만 더한다 — 값 칸은 Total 열이 없어 빈칸이라 비교만 줄만.
    assert cells[2][1] == ["", "", "-15K"]


def _pills(figure: object) -> list[str]:
    return [
        str(item.text)
        for item in figure.layout.annotations  # type: ignore[attr-defined]
        if item.bordercolor is not None
    ]


def test_the_pills_name_each_one_sided_row_beside_its_label() -> None:
    current, comparison = _aligned()
    labels, months = build_plan_detail_figures(
        production_detail=current,
        month_labels=MONTHS,
        comparison_detail=comparison,
        row_sides=SIDES,
    )
    assert _pills(labels) == ["현재만", "비교만"]
    assert _pills(months) == []
    notes = [str(item.text) for item in months.layout.annotations]
    assert "-15K" in notes and "+23K" in notes


def test_without_row_sides_the_figures_are_the_ones_drawn_now() -> None:
    current, comparison = _aligned()
    now = build_plan_detail_figures(
        production_detail=current, month_labels=MONTHS, comparison_detail=comparison
    )
    off = build_plan_detail_figures(
        production_detail=current,
        month_labels=MONTHS,
        comparison_detail=comparison,
        row_sides=None,
        percent=False,
    )
    assert [figure.to_json() for figure in now] == [figure.to_json() for figure in off]
    assert _pills(now[0]) == []
    assert "-15K" not in [str(item.text) for item in now[1].layout.annotations]


def test_a_pill_row_shortens_its_product_name_so_the_pill_never_covers_it() -> None:
    long_name = "DEMO-VERY-LONG-PRODUCT-NAME-FOR-PILL"
    current, comparison = _aligned()
    current.loc[1, "제품정보"] = long_name
    comparison.loc[1, "제품정보"] = long_name
    plain, _ = build_plan_detail_figures(
        production_detail=current, month_labels=MONTHS, comparison_detail=comparison
    )
    pilled, _ = build_plan_detail_figures(
        production_detail=current,
        month_labels=MONTHS,
        comparison_detail=comparison,
        row_sides=SIDES,
    )

    def shown(figure: object) -> str:
        texts = [str(text) for trace in figure.data for text in (trace.text or ())]  # type: ignore[attr-defined]
        return next(text for text in texts if text.startswith("DEMO-VER"))

    def hovered(figure: object) -> list[str]:
        return [
            str(text).replace("<br>", "")
            for trace in figure.data  # type: ignore[attr-defined]
            if trace.type == "bar"
            for text in (trace.hovertext or ())
        ]

    assert len(shown(pilled)) < len(shown(plain))
    assert shown(pilled).endswith("…")
    assert hovered(pilled) == hovered(plain) == [long_name]


@pytest.mark.parametrize(
    ("current", "baseline", "text"),
    [
        (364.0, 378.0, "-3.70%"),
        (120.0, 100.0, "+20.00%"),
        (0.0, 15.0, "-100.00%"),
        (23.0, 0.0, ""),
        (23.0, None, ""),
        (100.0, 100.0, ""),
        (100.001, 100.0, ""),
        (math.nan, 10.0, ""),
    ],
)
def test_percent_gap_text_is_two_decimals_signed_and_blank_without_a_base(
    current: float, baseline: float | None, text: str
) -> None:
    assert percent_gap_text(current, baseline) == text


def test_plan_gap_percent_texts_returns_none_when_nothing_moved() -> None:
    frame = pd.DataFrame({"부하량": [2.0, 3.0]})
    assert plan_gap_percent_texts(frame, frame.copy(), "부하량") is None
    assert plan_gap_percent_texts(frame, None, "부하량") is None
    moved = pd.DataFrame({"부하량": [1.96, 3.0]})
    assert plan_gap_percent_texts(frame, moved, "부하량") == ["+2.04%", ""]

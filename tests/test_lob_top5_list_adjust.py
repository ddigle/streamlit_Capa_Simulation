# Purpose: HOME 눕힌 B/N Top 5 의 확보율 보정 조각 · 결과 윤곽을 세운 막대와 같게 고정한다.

"""눕힌 B/N Top 5 × 확보율 보정(개편 views-33 · 장부 F36).

세운 판(`build_execution_delta_bars`)처럼 값 막대는 두 값 가운데 짧은 쪽까지, 그 끝에서
두 값의 차만큼 증감 조각(늘면 증가색 · 줄면 감소색)이 잇고, 늘어난 줄은 값 막대 테를 걷고
결과값 전체에 테를 두른다. 보정한 줄 값 막대는 네모 머리 덮개가 덮는다. 키보드 자리 · 누름
이동 정보는 값 막대 그대로이고, 보정이 없으면 그림이 보정 전과 같다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
import pytest

from capa_simulation.components.home_dimensions import (
    TOP5_BAR_OUTLINE_WIDTH_PX,
    TOP5_LIST_BAR_THICKNESS,
    top5_list_bar_px,
)
from capa_simulation.components.home_lob_figures import (
    TOP5_LIST_SQUARE_TRACE_NAME,
    TOP5_LIST_TRACE_NAME,
    build_lob_summary_figures,
    top5_list_targets,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.design import tokens
from capa_simulation.services.securement_threshold import SecurementThresholds
from capa_simulation.services.top5_band import DEFAULT_TOP5_MAX_RATE

MONTHS = [202601, 202602]
MONTH_LABELS = ["26.01", "26.02"]
NAMES = ["DEMO-공정 A", "DEMO-공정 B", "DEMO-공정 C", "DEMO-공정 D", "DEMO-공정 E"]
RATES = [0.82, 0.97, 1.04, 1.2, 1.5]
THRESHOLDS = SecurementThresholds(1.095, 0.995)
# 보정한 두 줄 — 26.01 순위 2(B · 0.90 → 0.97 늘어남) · 26.02 순위 4(D · 1.30 → 1.20 줄어듦).
GREW = (202601, 2, 0.90)
SHRANK = (202602, 4, 1.30)


def _summary() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": MONTH_LABELS,
            "부하량": [12.0, 12.0],
            "Wafer 부하량": [1000.0, 1000.0],
            "확보율": [0.82, 0.82],
            "Wafer Capa": [820.0, 820.0],
        }
    )


def _top5(adjust: bool | None) -> pd.DataFrame:
    """`adjust` — None 이면 보정 칸 없음, False 면 보정 칸은 있으나 증감 0, True 면 두 줄 보정."""
    rows = []
    for month, label in zip(MONTHS, MONTH_LABELS, strict=True):
        for rank, (name, rate) in enumerate(zip(NAMES, RATES, strict=True), start=1):
            row: dict[str, Any] = {
                "생산계획년월": month,
                "년월": label,
                "공정": name,
                "확보율": rate,
                "순위": rank,
                "부하량": 12.0,
                "B/N Capa": 12.0 * rate,
                "Wafer Capa": 1000.0 * rate,
            }
            if adjust is not None:
                base = rate
                if adjust:
                    for when, at, before in (GREW, SHRANK):
                        if (month, rank) == (when, at):
                            base = before
                row |= {
                    "기준 확보율": base,
                    "확보율 증감": round((rate - base) * 100, 6),
                    "실행 비고": "DEMO 실행 조정" if base != rate else "",
                }
            rows.append(row)
    return pd.DataFrame(rows)


def _capacity() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": MONTH_LABELS,
            "공정": [NAMES[0], NAMES[0]],
            "부하량": [12.0, 12.0],
            "확보율": [0.82, 0.82],
            "B/N Capa": [9.84, 9.84],
        }
    )


def _months(adjust: bool | None) -> go.Figure:
    _labels, months = build_lob_summary_figures(
        monthly_density=_summary()[["생산계획년월", "년월", "부하량"]],
        monthly_top5=_top5(adjust),
        bottleneck_capacity=_capacity(),
        lob_summary=_summary(),
        month_labels=MONTH_LABELS,
        thresholds=THRESHOLDS,
        process_labels=ProcessLabels(),
        top5_horizontal=True,
    )
    return months


def _list_traces(figure: go.Figure) -> list[Any]:
    """Top 5 칸(y2)의 눕힌 막대 trace 들 — 차례 그대로."""
    return [
        trace
        for trace in figure.data
        if getattr(trace, "orientation", None) == "h" and trace.yaxis == "y2"
    ]


def _value_trace(figure: go.Figure) -> Any:
    return next(trace for trace in figure.data if trace.name == TOP5_LIST_TRACE_NAME)


def _row(month: int, rank: int) -> int:
    return MONTHS.index(month) * len(NAMES) + rank - 1


def _length(rate: float) -> float:
    return rate / DEFAULT_TOP5_MAX_RATE * top5_list_bar_px() / tokens.MONTH_COLUMN_WIDTH_PX


@pytest.mark.parametrize("adjust", [None, False])
def test_without_any_adjustment_the_lying_list_is_the_one_drawn_before(adjust: bool | None) -> None:
    figure = _months(adjust)
    traces = _list_traces(figure)
    assert [trace.name for trace in traces] == [TOP5_LIST_TRACE_NAME]
    assert traces[0].marker.line.width == TOP5_BAR_OUTLINE_WIDTH_PX
    assert traces[0].marker.cornerradius == tokens.BAR_CORNER_RADIUS_NARROW_PX
    assert list(traces[0].x) == pytest.approx(
        [_length(rate) for _month in MONTHS for rate in RATES]
    )
    # 보정 칸이 있어도 증감 0 이면 trace · 막대 꼴이 보정 칸 없는 그림과 같다(이동 정보
    # 끝 칸 「확보율 증감」 값만 0 · 없음으로 갈림).
    plain = _months(None)
    assert [trace.type for trace in figure.data] == [trace.type for trace in plain.data]
    assert list(traces[0].x) == list(_value_trace(plain).x)
    assert list(traces[0].base) == list(_value_trace(plain).base)
    assert list(traces[0].marker.color) == list(_value_trace(plain).marker.color)
    assert figure.layout.to_plotly_json() == plain.layout.to_plotly_json()


def test_adjusted_rows_draw_the_shorter_value_then_a_delta_piece_with_the_standing_tokens() -> None:
    figure = _months(True)
    value = _value_trace(figure)
    grew, shrank = _row(GREW[0], GREW[1]), _row(SHRANK[0], SHRANK[1])
    lengths = list(value.x)
    # 값 막대는 두 값 가운데 짧은 쪽 — 늘어난 줄은 기준값, 줄어든 줄은 결과값까지.
    assert lengths[grew] == pytest.approx(_length(GREW[2]))
    assert lengths[shrank] == pytest.approx(_length(RATES[SHRANK[1] - 1]))
    widths = list(value.marker.line.width)
    assert widths[grew] == 0.0
    assert widths[shrank] == TOP5_BAR_OUTLINE_WIDTH_PX
    assert sum(1 for width in widths if width == TOP5_BAR_OUTLINE_WIDTH_PX) == len(widths) - 1
    square, delta, outline = _list_traces(figure)[1:]
    starts = list(value.base)
    centers = list(value.y)
    # 증감 조각 — 값 막대 끝에서 두 값의 차만큼, 늘면 증가색 · 줄면 감소색, 테 없음.
    assert list(delta.y) == [centers[grew], centers[shrank]]
    assert list(delta.base) == pytest.approx(
        [starts[grew] + lengths[grew], starts[shrank] + lengths[shrank]]
    )
    assert list(delta.x) == pytest.approx(
        [_length(RATES[1] - GREW[2]), _length(SHRANK[2] - RATES[3])]
    )
    assert list(delta.marker.color) == [tokens.DELTA_AREA_INCREASE, tokens.DELTA_AREA_DECREASE]
    assert delta.marker.line.width == 0
    assert delta.width == TOP5_LIST_BAR_THICKNESS
    assert (
        "확보율 보정 +7.0%" in delta.customdata[0][0] and "DEMO 실행 조정" in delta.customdata[0][0]
    )
    assert "확보율 보정 -10.0%" in delta.customdata[1][0]
    # 결과 윤곽 — 늘어난 줄만, 결과값 전체에 이 목록 값 막대와 같은 테.
    assert list(outline.y) == [centers[grew]]
    assert list(outline.base) == [starts[grew]]
    assert list(outline.x) == pytest.approx([_length(RATES[1])])
    assert outline.marker.color == tokens.TRANSPARENT
    assert (outline.marker.line.color, outline.marker.line.width) == (
        tokens.BORDER_STRONG,
        TOP5_BAR_OUTLINE_WIDTH_PX,
    )
    assert outline.hoverinfo == "skip"
    # 네모 머리 덮개 — 보정한 두 줄 값 막대와 같은 자리 · 색 · 테, 머리 네모, hover ·
    # 누름 받지 않음.
    assert square.name == TOP5_LIST_SQUARE_TRACE_NAME
    assert list(square.y) == [centers[grew], centers[shrank]]
    assert list(square.x) == pytest.approx([lengths[grew], lengths[shrank]])
    assert list(square.base) == [starts[grew], starts[shrank]]
    assert list(square.marker.color) == [value.marker.color[grew], value.marker.color[shrank]]
    assert list(square.marker.line.width) == [0.0, TOP5_BAR_OUTLINE_WIDTH_PX]
    assert square.marker.cornerradius == 0
    assert square.hoverinfo == "skip"


def test_the_delta_piece_press_and_the_keyboard_targets_stay_those_of_the_value_bars() -> None:
    adjusted = _months(True)
    plain = _months(False)
    value = _value_trace(adjusted)
    _square, delta, _outline = _list_traces(adjusted)[1:]
    width = 7
    links = [list(row[-width:]) for row in value.customdata]
    grew, shrank = _row(GREW[0], GREW[1]), _row(SHRANK[0], SHRANK[1])
    assert [list(row[-width:]) for row in delta.customdata] == [links[grew], links[shrank]]
    assert links[grew][:2] == [NAMES[1], 202601]
    # 키보드 자리 · 이동 정보는 값 막대에서만 — 보정이 있어도 수 · 차례 · 자리가 같고,
    # 링크는 값 막대 줄 링크 그대로.
    targets = top5_list_targets(adjusted)
    place = [(t["label"], t["left"], t["top"], t["width"], t["height"]) for t in targets]
    assert place == [
        (t["label"], t["left"], t["top"], t["width"], t["height"]) for t in top5_list_targets(plain)
    ]
    assert len(targets) == 10
    assert [t["link"] for t in targets] == links

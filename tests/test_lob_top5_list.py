# Purpose: HOME B/N Top 5 눕힌 막대 목록(개편 views-33)의 이름 · 막대 · 기준선 · 누름을 고정한다.

"""눕힌 B/N Top 5 계약(개편 views-33).

지금 앱은 `top5_horizontal` 을 넘기지 않아 세운 막대 그대로다(끈 판이 지금 그림과 같음을 본다).
켜면 달 칸마다 순위 줄 다섯 — 윗단 이름(앞을 줄임) · 아랫단 막대(판정 색)와 값 — 이고 기준 점선은
막대 단에만 선다. 누름 이동 정보(customdata 끝 일곱 칸)는 세운 판과 같다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go

from capa_simulation.components.home_dimensions import (
    LOB_PLOT_AREA_HEIGHT_PX,
    TOP5_LIST_BAR_OFFSET,
    TOP5_LIST_FONT_SIZE_PX,
    TOP5_LIST_NAME_OFFSET,
    TOP5_LIST_ROWS,
    TOP5_LIST_RULE_HALF,
    fit_name_front,
    top5_list_label_px,
    top5_list_zone_px,
)
from capa_simulation.components.home_figure_common import _calibri_width_units, _capacity_color
from capa_simulation.components.home_lob_figures import (
    TOP5_LIST_TRACE_NAME,
    build_lob_summary_figures,
    top5_list_targets,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.services.securement_threshold import SecurementThresholds

MONTHS = [202601, 202602]
MONTH_LABELS = ["26.01", "26.02"]
NAMES = [
    "DEMO-FRONT-공정 A",
    "DEMO-FRONT-공정 B",
    "DEMO-BACK-공정 C",
    "DEMO-BACK-공정 D",
    "DEMO-TEST-공정 E",
]
RATES = [0.82, 0.97, 1.04, 1.2, 2.6]
THRESHOLDS = SecurementThresholds(1.095, 0.995)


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


def _top5() -> pd.DataFrame:
    rows = []
    for month, label in zip(MONTHS, MONTH_LABELS, strict=True):
        for rank, (name, rate) in enumerate(zip(NAMES, RATES, strict=True), start=1):
            rows.append(
                {
                    "생산계획년월": month,
                    "년월": label,
                    "공정": name,
                    "확보율": rate,
                    "순위": rank,
                    "부하량": 12.0,
                    "B/N Capa": 12.0 * rate,
                    "Wafer Capa": 1000.0 * rate,
                }
            )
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


def _figures(**extra: Any) -> tuple[go.Figure, go.Figure]:
    return build_lob_summary_figures(
        monthly_density=_summary()[["생산계획년월", "년월", "부하량"]],
        monthly_top5=_top5(),
        bottleneck_capacity=_capacity(),
        lob_summary=_summary(),
        month_labels=MONTH_LABELS,
        thresholds=THRESHOLDS,
        process_labels=ProcessLabels(),
        **extra,
    )


def _top5_trace(figure: go.Figure) -> Any:
    return next(trace for trace in figure.data if trace.name == TOP5_LIST_TRACE_NAME)


def _name_notes(figure: go.Figure) -> list[Any]:
    return [
        note
        for note in figure.layout.annotations
        if note.xref == "x2" and note.xanchor == "left" and note.yanchor == "middle"
    ]


def test_without_the_argument_the_figures_are_the_ones_drawn_now() -> None:
    now = _figures()
    off = _figures(top5_horizontal=False)
    assert [figure.to_json() for figure in now] == [figure.to_json() for figure in off]
    assert _top5_trace(now[1]).orientation in (None, "v")


def test_the_label_figure_does_not_change() -> None:
    assert _figures()[0].to_json() == _figures(top5_horizontal=True)[0].to_json()


def test_the_figure_height_and_the_rows_below_stay_aligned() -> None:
    """칸 높이가 세운 판과 같아 라벨 칸 · 월 칸 행 높이와 아래 구획(제품별 비중) 자리가 그대로다."""
    standing_labels, standing = _figures()
    lying_labels, lying = _figures(top5_horizontal=True)
    assert lying.layout.height == standing.layout.height == lying_labels.layout.height
    assert list(lying.layout.yaxis.domain) == list(standing.layout.yaxis.domain)
    assert lying.layout.yaxis2.domain[1] == standing.layout.yaxis2.domain[1]
    pies = [trace.domain.y for trace in lying.data if trace.type == "pie"]
    assert pies == [trace.domain.y for trace in standing.data if trace.type == "pie"]


def test_five_names_shorten_from_the_front_and_stay_apart_in_a_100px_month() -> None:
    _labels, months = _figures(top5_horizontal=True)
    notes = _name_notes(months)
    first_month = [str(note.text) for note in notes if float(note.x) < 0.5]
    assert len(first_month) == 5
    assert len(set(first_month)) == 5
    budget = top5_list_label_px() / TOP5_LIST_FONT_SIZE_PX
    for text, full in zip(first_month, NAMES, strict=True):
        assert _calibri_width_units(text) <= budget + 1e-9
        assert text == full or (text.startswith("…") and full.endswith(text[1:])), text
    hovers = {str(note.hovertext) for note in notes if note.hovertext}
    assert hovers <= set(NAMES)


def test_each_row_keeps_the_wafer_capa_text_of_the_standing_bars() -> None:
    """세운 판 막대 밑 Wafer Capa 글(천 매 「1K」)은 눕힌 줄 윗단 오른쪽에 같은 글로 남는다 — 값 ·
    풍선(Wafer Capa 매)은 같은 프레임에서 난다(점검표 Wafer Capa 줄 그대로)."""
    _labels, standing = _figures()
    _labels, lying = _figures(top5_horizontal=True)

    def wafer_texts(figure: go.Figure, anchor: str) -> list[str]:
        return [
            str(note.text)
            for note in figure.layout.annotations
            if note.xref == "x2" and str(note.text).endswith("K") and note.xanchor == anchor
        ]

    assert sorted(wafer_texts(lying, "right")) == sorted(wafer_texts(standing, "center"))
    assert "Wafer Capa" in _top5_trace(lying).hovertemplate


def test_fit_name_front_keeps_the_end_and_whole_names_that_fit() -> None:
    assert fit_name_front("공정 B", 100, _calibri_width_units) == "공정 B"
    short = fit_name_front("DEMO-FRONT-공정 B", 5.0, _calibri_width_units)
    assert short.startswith("…") and short.endswith("공정 B")
    assert _calibri_width_units(short) <= 5.0


def test_the_threshold_rules_sit_in_the_bar_tier_and_never_cross_a_name() -> None:
    _labels, months = _figures(top5_horizontal=True)
    rules = [
        shape
        for shape in months.layout.shapes
        if shape.xref == "x2" and shape.yref == "y2" and shape.type == "line"
    ]
    assert rules
    name_ys = {round(float(note.y), 6) for note in _name_notes(months)}
    for rule in rules:
        assert rule.x0 == rule.x1
        low, high = sorted((float(rule.y0), float(rule.y1)))
        assert high - low <= 2 * TOP5_LIST_RULE_HALF + 1e-9
        assert not any(low <= y <= high for y in name_ys)
    # 이름 단 가운데와 막대 단 가운데가 갈린다.
    assert TOP5_LIST_NAME_OFFSET < TOP5_LIST_BAR_OFFSET - TOP5_LIST_RULE_HALF


def test_bar_colors_are_the_server_status_and_rank_one_is_on_top() -> None:
    _labels, months = _figures(top5_horizontal=True)
    trace = _top5_trace(months)
    assert trace.orientation == "h"
    expected = [
        _capacity_color(rate, thresholds=THRESHOLDS, month=month)
        for month in MONTHS
        for rate in RATES
    ]
    assert list(trace.marker.color) == expected
    first = list(trace.y)[:5]
    assert first == sorted(first, reverse=True)
    assert list(months.layout.yaxis2.range) == [0, TOP5_LIST_ROWS]


def test_the_press_carries_the_same_process_and_month_as_the_standing_bars() -> None:
    _labels, standing = _figures()
    _labels, lying = _figures(top5_horizontal=True)
    width = 7
    before = [list(row[-width:]) for row in _top5_trace(standing).customdata]
    after = [list(row[-width:]) for row in _top5_trace(lying).customdata]
    assert after == before
    assert after[0][:2] == [NAMES[0], 202601]


def test_keyboard_targets_cover_each_row_inside_the_top5_zone() -> None:
    _labels, months = _figures(top5_horizontal=True)
    targets = top5_list_targets(months)
    assert len(targets) == 10
    zone = top5_list_zone_px()
    first = [target for target in targets if target["left"] == 0]
    assert [round(target["height"], 6) for target in first] == [round(zone / 5, 6)] * 5
    tops = [target["top"] for target in first]
    assert tops == sorted(tops) and tops[-1] + first[-1]["height"] <= LOB_PLOT_AREA_HEIGHT_PX
    assert {target["left"] for target in targets} == {0, 100}
    assert first[0]["link"][:2] == [NAMES[0], 202601]
    assert top5_list_targets(_figures()[1]) == []

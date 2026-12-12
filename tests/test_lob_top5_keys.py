# Purpose: HOME B/N Top 5 세운 막대 그림 꼴 · 판정 색과 막대마다 키보드 자리를 고정한다.

"""B/N Top 5 — 지금 앱(Streamlit)과 새 서버가 같은 그림 함수 하나로 짓는 세운 막대.

월 그림 하나에 달이 가로로 펼쳐지고, 달 칸마다 B/N 공정 다섯 이하가 순위 차례로 왼쪽부터 나란히
서며, 막대 색은 그 달 기준의 확보율 판정 색이다. 새 서버는 막대마다 보이지 않는 단추 자리
(`top5_bar_targets`)를 더 싣는다 — 한 달의 자리는 위 · 높이가 같고 왼쪽만 다르다.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from capa_simulation.components.home_dimensions import (
    LOB_PLOT_AREA_HEIGHT_PX,
    LOB_TOP5_HEIGHT_PX,
    LOB_TOP5_LABEL_ZONE_PX,
    TOP5_BAR_WIDTH,
)
from capa_simulation.components.home_figure_common import _capacity_color
from capa_simulation.components.home_lob_figures import (
    TOP5_TRACE_NAME,
    build_lob_summary_figures,
    top5_bar_targets,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.design import tokens
from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS
from capa_simulation.services.securement_threshold import SecurementThresholds

MONTHS = [202601, 202602, 202603]
MONTH_LABELS = ["26.01", "26.02", "26.03"]
NAMES = ["DEMO-공정 A", "DEMO-공정 B", "DEMO-공정 C", "DEMO-공정 D", "DEMO-공정 E"]
RATES = [0.82, 0.97, 1.04, 1.2, 1.5]
THRESHOLDS = SecurementThresholds(1.095, 0.995)
COLUMN = tokens.MONTH_COLUMN_WIDTH_PX


def _summary() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "생산계획년월": MONTHS,
            "년월": MONTH_LABELS,
            "부하량": [12.0] * len(MONTHS),
            "Wafer 부하량": [1000.0] * len(MONTHS),
            "확보율": [0.82] * len(MONTHS),
            "Wafer Capa": [820.0] * len(MONTHS),
        }
    )


def _top5(*, adjust: bool = False, counts: tuple[int, ...] = (5, 5, 5)) -> pd.DataFrame:
    """달마다 순위 1 ~ `counts`(달 차례). `adjust` 면 26.02 순위 2 를 확보율 보정(기준 0.90 →
    0.97)한 줄로 둔다 — 보정한 막대는 네모 머리 둘째 trace(같은 이름)로 갈린다."""
    rows = []
    for month, label, count in zip(MONTHS, MONTH_LABELS, counts, strict=True):
        for rank, (name, rate) in enumerate(
            zip(NAMES[:count], RATES[:count], strict=True), start=1
        ):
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
            if adjust:
                base = 0.90 if (month, rank) == (202602, 2) else rate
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
            "공정": [NAMES[0]] * len(MONTHS),
            "부하량": [12.0] * len(MONTHS),
            "확보율": [0.82] * len(MONTHS),
            "B/N Capa": [9.84] * len(MONTHS),
        }
    )


def _months(
    *,
    adjust: bool = False,
    past: list[str] | None = None,
    counts: tuple[int, ...] = (5, 5, 5),
) -> go.Figure:
    _labels, months = build_lob_summary_figures(
        monthly_density=_summary()[["생산계획년월", "년월", "부하량"]],
        monthly_top5=_top5(adjust=adjust, counts=counts),
        bottleneck_capacity=_capacity(),
        lob_summary=_summary(),
        month_labels=MONTH_LABELS,
        thresholds=THRESHOLDS,
        process_labels=ProcessLabels(),
        past_month_labels=past,
    )
    return months


def _top5_bars(figure: go.Figure) -> list[tuple[float, list[Any]]]:
    """Top 5 값 막대(같은 이름 trace 모두)의 (x, customdata 행) — x 차례."""
    bars = [
        (float(x), list(row))
        for trace in figure.data
        if trace.name == TOP5_TRACE_NAME
        for x, row in zip(trace.x, trace.customdata, strict=True)
    ]
    return sorted(bars, key=lambda item: item[0])


def test_one_figure_spreads_the_months_across_and_stands_five_bars_in_each_month() -> None:
    months = _months()
    traces = [trace for trace in months.data if trace.name == TOP5_TRACE_NAME]
    assert traces and all(trace.orientation in (None, "v") for trace in traces)
    assert all((trace.xaxis, trace.yaxis) == ("x2", "y2") for trace in traces)
    assert months.layout.width == len(MONTH_LABELS) * COLUMN
    assert list(months.layout.xaxis2.range) == [-0.5, len(MONTH_LABELS) - 0.5]
    by_month: dict[int, list[tuple[float, str]]] = defaultdict(list)
    for x, row in _top5_bars(months):
        month = round(x)
        assert abs(x - month) < 0.5
        by_month[month].append((x, row[1]))
    assert sorted(by_month) == list(range(len(MONTH_LABELS)))
    for bars in by_month.values():
        assert len(bars) <= 5
        # 순위 1 이 왼쪽 끝 — 이름 차례가 순위 차례.
        assert [name for _x, name in bars] == NAMES


def test_each_bar_gets_one_key_in_month_then_rank_order_sharing_the_top5_zone() -> None:
    months = _months()
    targets = top5_bar_targets(months)
    bars = _top5_bars(months)
    assert len(targets) == len(bars) == 5 * len(MONTH_LABELS)
    domain = months.layout.yaxis2.domain
    zone_top = (1 - domain[1]) * LOB_PLOT_AREA_HEIGHT_PX
    for index, month_label in enumerate(MONTH_LABELS):
        row = targets[5 * index : 5 * index + 5]
        assert {target["top"] for target in row} == {zone_top}
        assert {round(target["height"], 6) for target in row} == {
            round(LOB_TOP5_HEIGHT_PX + LOB_TOP5_LABEL_ZONE_PX, 6)
        }
        lefts = [target["left"] for target in row]
        assert lefts == sorted(lefts) and len(set(lefts)) == 5
        assert index * COLUMN <= lefts[0] and lefts[-1] + row[-1]["width"] <= (index + 1) * COLUMN
        assert {round(target["width"], 6) for target in row} == {round(TOP5_BAR_WIDTH * COLUMN, 6)}
        assert [target["label"].split(" · ")[:2] for target in row] == [
            [month_label, name] for name in NAMES
        ]
    width = len(HOME_CELL_LINK_FIELDS)
    for target, (x, row) in zip(targets, bars, strict=True):
        assert target["link"] == row[-width:]
        # 단추 가운데가 막대 가운데.
        assert abs(target["left"] + target["width"] / 2 - (x + 0.5) * COLUMN) < 1e-6
    assert targets[0]["label"] == "26.01 · DEMO-공정 A · 확보율 82%"


def test_an_adjusted_bar_split_into_its_own_trace_keeps_its_place_in_the_key_order() -> None:
    months = _months(adjust=True)
    assert len([trace for trace in months.data if trace.name == TOP5_TRACE_NAME]) == 2
    labels = [target["label"] for target in top5_bar_targets(months)]
    assert labels == [target["label"] for target in top5_bar_targets(_months())]
    assert labels[6] == "26.02 · DEMO-공정 B · 확보율 97%"


def test_bars_that_do_not_open_the_process_detail_get_no_key() -> None:
    months = _months(past=["26.01"])
    targets = top5_bar_targets(months)
    assert len(targets) == 10
    assert all(not target["label"].startswith("26.01") for target in targets)
    assert top5_bar_targets(go.Figure()) == []


def test_bar_colours_are_the_months_securement_status_also_in_an_adjusted_split() -> None:
    """막대 색은 막대마다 그 달 기준의 확보율 판정 색이다 — 보정 달이 둘째 trace 로 갈려도 점과 색이
    짝을 잃지 않는다. 견본은 부족 · 경고 · 확보 세 판정을 모두 낸다."""
    month_of = dict(zip(MONTH_LABELS, MONTHS, strict=True))
    for months in (_months(), _months(adjust=True)):
        seen: set[str] = set()
        for trace in months.data:
            if trace.name != TOP5_TRACE_NAME:
                continue
            expected = [
                _capacity_color(row[2], thresholds=THRESHOLDS, month=month_of[row[0]])
                for row in trace.customdata
            ]
            assert list(trace.marker.color) == expected
            seen.update(expected)
        assert seen == {tokens.STATUS_SHORTAGE, tokens.STATUS_WARNING, tokens.STATUS_SECURE}


def test_months_with_fewer_than_five_or_no_bars_get_one_key_per_bar_inside_their_column() -> None:
    """다섯 미만인 달은 그 수만큼, 막대가 없는 달은 키가 없다 — 키는 그림의 막대 자리를 따라 달 칸
    안에 순위 차례로 선다."""
    months = _months(counts=(5, 3, 0))
    bars = _top5_bars(months)
    targets = top5_bar_targets(months)
    assert len(bars) == len(targets) == 8
    by_month: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for target, (x, row) in zip(targets, bars, strict=True):
        assert abs(target["left"] + target["width"] / 2 - (x + 0.5) * COLUMN) < 1e-6
        assert target["label"].split(" · ")[:2] == [row[0], row[1]]
        by_month[target["label"].split(" · ")[0]].append(target)
    assert {label: len(keys) for label, keys in by_month.items()} == {"26.01": 5, "26.02": 3}
    for index, label in enumerate(MONTH_LABELS[:2]):
        row = by_month[label]
        assert [target["label"].split(" · ")[1] for target in row] == NAMES[: len(row)]
        lefts = [target["left"] for target in row]
        assert lefts == sorted(lefts)
        assert index * COLUMN <= lefts[0] and lefts[-1] + row[-1]["width"] <= (index + 1) * COLUMN

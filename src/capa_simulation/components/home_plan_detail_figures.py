# Purpose: HOME 의 분류별 계획 세부수량 표 Figure 한 쌍을 만든다.

"""계획 세부수량 Figure.

왼쪽 분류 칸과 오른쪽 월 칸을 두 Figure 로 나눠 돌려준다. 표 꼴이지만 `go.Table` 이 아니라
숨긴 축 위에 칸 면색 도형과 글자 trace 를 얹어 그린다 — `go.Table` 은 칸을 세로 가운데에
세울 방법이 마크업(`<br>`)뿐이고, 마크업 칸은 칸마다 그린 뒤 재서 옮겨 칸 수만큼 느리다.
글자 자리는 `go.Table` 칸이 놓던 자리를 따른다(`plotly_layout.table_text_y`). 칸에 들지 않는 긴
제품명·거래선은 끝을 말줄임으로 줄이고(`_fit_label` — 가운데 정렬이라 그대로 자르면 앞뒤가 함께
잘려 끝의 구분 글자를 못 읽는다), 폭을 어림한 글자가 그래도 넘치면 제 칸 경계에서 잘린다
(`plotly_layout.table_text_layer`). 넘칠 수 있는 칸은 마우스를 올리면 전체 이름이 뜬다
(`_label_hover_bar`) — 풍선은 그림 밖으로 나가지 못해 그림 폭을 넘는 이름은 줄을 나눈다. 비교
시나리오를 주면 값 아래에 증감을 주석으로 얹는다 — 칸 안에 두 줄을 담으면 행 높이가 부푼다.
"""

from __future__ import annotations

import html
from collections.abc import Collection, Iterable, Sequence
from itertools import groupby
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from capa_simulation.components.home_dimensions import (
    DASHBOARD_LABEL_COLUMN_WIDTH_PX,
    lower_delta_row_height,
    lower_delta_yshift_px,
    table_row_height,
)
from capa_simulation.components.home_figure_common import (
    HOVER_LABEL_FONT_SIZE_PX,
    _fit_part_label,
    _fit_to_units,
    _hover_label,
    _paper_hrule,
    _paper_month_lines,
    _past_surface,
    _table_label_width_units,
    _text_width_units,
)
from capa_simulation.components.plotly_layout import (
    TableText,
    add_figure_outer_border,
    add_quarter_boundaries,
    append_layout_items,
    delta_color,
    figure_from_spec,
    flush_layout_items,
    table_header_band,
    table_text_layer,
    table_text_max_width_px,
    table_text_y,
)
from capa_simulation.design import tokens
from capa_simulation.services.dashboard import (
    DETAIL_DIMENSION_HEADERS,
    DETAIL_DIMENSION_WIDTHS,
    PRODUCTION_DETAIL_DIMENSIONS,
)
from capa_simulation.services.product_parts import (
    PART_COLUMN,
    PART_NOT_SPLIT,
    PRODUCT_COLUMN,
    label_part,
    part_merged_columns,
)

# 계획 세부수량 칸의 값 글자. 분류 칸과 월 칸이 같아야 두 칸의 글자가 같은 눈높이에 선다.
DETAIL_VALUE_FONT_SIZE_PX = 14

# 계획 세부수량 머리글. 칸 높이가 이 크기에서 나온다.
DETAIL_HEADER_FONT_SIZE_PX = 15

# 분류 이름 말줄임 예산을 잡을 때 칸 양쪽에 남기는 여백.
DETAIL_LABEL_INSET_PX = 4

# 전체 이름 풍선 한 줄의 폭 상한. 풍선은 그림 밖에서 잘린다. Plotly 는 글 폭 + 9px(화살표 · 안쪽
# 여백)이 그림 폭 안이면 풍선을 그림 안으로 밀어 넣는다.
DETAIL_HOVER_LINE_MAX_PX = DASHBOARD_LABEL_COLUMN_WIDTH_PX - 9

# 한쪽 시나리오에만 있는 줄(개편 one-side-rows (나) — React 판 서버만 넘긴다, 지금 앱은 넘기지 않아
# 그림이 그대로다). 줄마다 `SIDE_CURRENT_ONLY` · `SIDE_COMPARISON_ONLY` · None.
SIDE_CURRENT_ONLY = "current"
SIDE_COMPARISON_ONLY = "comparison"
# 줄 이름 곁 글자 알약(색만으로 뜻을 나르지 않는다 — UI-ACC-03).
SIDE_PILL_TEXTS = {SIDE_CURRENT_ONLY: "현재만", SIDE_COMPARISON_ONLY: "비교만"}
SIDE_PILL_FONT_SIZE_PX = 11
# 알약이 제품 칸 오른쪽 끝에서 띄우는 틈 · 알약 테 안 여백.
SIDE_PILL_INSET_PX = 3
SIDE_PILL_PAD_PX = 2
# 알약 한 개가 먹는 폭(글자 셋 + 테 · 여백 · 틈). 제품 이름은 칸 가운데에 서므로 양쪽에서 이만큼 뺀
# 폭으로 줄인다 — 이름이 알약에 닿지 않는다.
SIDE_PILL_ROOM_PX = 46


def _detail_month_cell_values(
    displayed_detail: pd.DataFrame,
    month: str,
    gap_amounts: Sequence[float] | None = None,
) -> tuple[list[str], list[str]]:
    """한 달의 세부수량 값과 그 아래 증감을 따로 돌려준다. 없는 달은 빈 칸이다.

    증감을 값과 한 칸에 담지 않는 이유는 두 가지다. 칸 안에서 `<br>` 로 줄을 더하면 값이
    칸 가운데 정렬 탓에 위로 올라가 왼쪽 분류 칸과 눈높이가 어긋나고, Plotly 가 줄 상자
    두 개에 고정 여백을 더한 높이를 요구해 행이 필요 이상으로 두꺼워진다. 값은 한 줄로
    두고 증감은 주석으로 얹는다.
    """
    if month not in displayed_detail.columns:
        return [""] * len(displayed_detail), [""] * len(displayed_detail)
    values = [
        "" if pd.isna(value) or float(value) == 0 else f"{float(value):,.0f}K"
        for value in displayed_detail[month]
    ]
    if gap_amounts is None:
        return values, [""] * len(values)
    gaps: list[str] = []
    for value, difference in zip(values, gap_amounts, strict=True):
        if not value or abs(difference) < 0.5:
            gaps.append("")
            continue
        gaps.append(f"{difference:+,.0f}K")
    return values, gaps


def _detail_gap_amounts(
    displayed_detail: pd.DataFrame,
    comparison_detail: pd.DataFrame,
    month: str,
    *,
    gap_month_labels: Collection[str] | None,
    year_total_labels: Sequence[str],
) -> list[float] | None:
    """그 칸에 적을 행별 증감. `None` 이면 증감 줄을 아예 비운다.

    **과거 구간에는 증감을 적지 않는다.** 과거는 시나리오와 분리된 공용 프로필
    (`app_meta.global_past_*`)에서 오므로 현재와 비교 시나리오가 같은 값을 받는다. 그런데
    비교 프레임에는 과거가 병합되지 않아 그 달 컬럼이 아예 없고, 아래 「없는 쪽을 0 으로
    본다」 규칙이 그대로 걸리면 **과거 입력 전액이 거짓 증감**으로 찍힌다.

    연간 Total 도 같은 이유로 DB 계산 구간의 달만 더한다. 그러지 않으면 비교 쪽에 Total
    컬럼이 없어 그 해 합계 전체가 증감이 된다.
    """

    def amounts(frame: pd.DataFrame, column: str) -> list[float]:
        if column not in frame.columns:
            # 한쪽에만 있는 조합은 없는 쪽을 0 으로 본다. 비교의 목적이 사라지거나 새로
            # 생긴 제품을 보이게 하는 것이라 그 전액이 증감이어야 한다.
            return [0.0] * len(displayed_detail)
        numeric = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
        return [float(value) for value in numeric]

    def difference(column: str) -> list[float]:
        return [
            current - before
            for current, before in zip(
                amounts(displayed_detail, column),
                amounts(comparison_detail, column),
                strict=True,
            )
        ]

    if month in year_total_labels:
        members = _gap_months_of_year(
            month,
            displayed_detail.columns,
            gap_month_labels=gap_month_labels,
        )
        if not members:
            return None
        totals = [0.0] * len(displayed_detail)
        for label in members:
            totals = [total + value for total, value in zip(totals, difference(label), strict=True)]
        return totals
    if gap_month_labels is not None and month not in gap_month_labels:
        return None
    return difference(month)


def plan_detail_month_cells(
    detail: pd.DataFrame,
    month_labels: Sequence[str],
    *,
    comparison_detail: pd.DataFrame | None = None,
    year_total_labels: Sequence[str] = (),
    gap_month_labels: Collection[str] | None = None,
    row_sides: Sequence[str | None] | None = None,
    percent: bool = False,
) -> list[tuple[list[str], list[str]]]:
    """월 축 칸마다 (행별 값 글, 행별 증감 글) — 그림과 HOME 요약 엑셀이 같은 글을 쓴다. `detail` 은
    분류 칸을 맞춘 세부수량(비교와 행을 맞춘 것)이고, 비교가 없으면 증감 글은 모두 빈 글이다."""
    if row_sides is not None or percent:
        return compared_month_cells(
            detail,
            month_labels,
            comparison_detail=comparison_detail,
            year_total_labels=year_total_labels,
            gap_month_labels=gap_month_labels,
            row_sides=row_sides,
            percent=percent,
        )
    return [
        _detail_month_cell_values(
            detail,
            month,
            None
            if comparison_detail is None
            else _detail_gap_amounts(
                detail,
                comparison_detail,
                month,
                gap_month_labels=gap_month_labels,
                year_total_labels=year_total_labels,
            ),
        )
        for month in month_labels
    ]


def _compared_amounts(
    displayed_detail: pd.DataFrame,
    comparison_detail: pd.DataFrame,
    month: str,
    *,
    gap_month_labels: Collection[str] | None,
    year_total_labels: Sequence[str],
) -> tuple[list[float], list[float]] | None:
    """그 칸의 행별 (현재, 비교) 수량 — `_detail_gap_amounts` 와 같은 칸 규칙(과거 구간 · 계산
    밖 달은 `None`, 연간 Total 은 DB 계산 구간의 달만 더함, 없는 쪽 · 결측은 0)이고 차이 대신 두
    값을 준다(「% 차이」 는 비교 값으로 나눈다)."""

    def amounts(frame: pd.DataFrame, column: str) -> list[float]:
        if column not in frame.columns:
            return [0.0] * len(displayed_detail)
        numeric = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
        return [float(value) for value in numeric]

    if month in year_total_labels:
        members = _gap_months_of_year(
            month,
            displayed_detail.columns,
            gap_month_labels=gap_month_labels,
        )
        if not members:
            return None
        current = [0.0] * len(displayed_detail)
        before = [0.0] * len(displayed_detail)
        for label in members:
            current = [
                total + value
                for total, value in zip(current, amounts(displayed_detail, label), strict=True)
            ]
            before = [
                total + value
                for total, value in zip(before, amounts(comparison_detail, label), strict=True)
            ]
        return current, before
    if gap_month_labels is not None and month not in gap_month_labels:
        return None
    return amounts(displayed_detail, month), amounts(comparison_detail, month)


def compared_month_cells(
    detail: pd.DataFrame,
    month_labels: Sequence[str],
    *,
    comparison_detail: pd.DataFrame | None = None,
    year_total_labels: Sequence[str] = (),
    gap_month_labels: Collection[str] | None = None,
    row_sides: Sequence[str | None] | None = None,
    percent: bool = False,
) -> list[tuple[list[str], list[str]]]:
    """`plan_detail_month_cells` 의 견주기 판(개편 — React 판 서버만 부른다).

    값 글은 같고(`_detail_month_cell_values`), 증감 글은 두 가지가 다르다.

    - 비교에만 있는 줄(`row_sides` 가 `SIDE_COMPARISON_ONLY`)은 값 칸이 비어도 없는 쪽을 0 으로 셈한
      차이를 적는다(one-side-rows (나) — 비교 15K 면 `-15K`). 현재에만 있는 줄은 지금도 `+23K` 다.
    - `percent` 면 증감 대신 「% 차이」(`plan_gap.percent_gap_text` — 비교가 0 이면 빈칸이라 현재만
      줄은 빈칸, 비교만 줄은 `-100.00%`).

    차이가 0.5K 아래인 칸은 지금처럼 적지 않는다. 비교가 없으면 증감 글은 모두 빈 글이다."""
    from capa_simulation.services.plan_gap import percent_gap_text

    sides = list(row_sides) if row_sides is not None else [None] * len(detail)
    cells: list[tuple[list[str], list[str]]] = []
    for month in month_labels:
        values, _blank = _detail_month_cell_values(detail, month)
        compared = (
            None
            if comparison_detail is None
            else _compared_amounts(
                detail,
                comparison_detail,
                month,
                gap_month_labels=gap_month_labels,
                year_total_labels=year_total_labels,
            )
        )
        if compared is None:
            cells.append((values, [""] * len(values)))
            continue
        gaps: list[str] = []
        for value, current, before, side in zip(values, *compared, sides, strict=True):
            difference = current - before
            if (not value and side != SIDE_COMPARISON_ONLY) or abs(difference) < 0.5:
                gaps.append("")
            elif percent:
                gaps.append(percent_gap_text(current, before))
            else:
                gaps.append(f"{difference:+,.0f}K")
        cells.append((values, gaps))
    return cells


def _side_pill_annotations(
    row_sides: Sequence[str | None],
    *,
    product_boundary: float,
    header_height: float,
    row_height: float,
    figure_height: float,
) -> list[dict[str, Any]]:
    """줄 이름 곁 글자 알약 「현재만」 · 「비교만」 — 제품 칸 오른쪽 끝에 붙인 주석(테 · 바탕이
    있는 글)."""
    inset = SIDE_PILL_INSET_PX / DASHBOARD_LABEL_COLUMN_WIDTH_PX
    return [
        {
            "x": product_boundary - inset,
            "y": 1 - (header_height + (row_index + 0.5) * row_height) / figure_height,
            "xref": "paper",
            "yref": "paper",
            "text": SIDE_PILL_TEXTS[side],
            "showarrow": False,
            "xanchor": "right",
            "yanchor": "middle",
            "bgcolor": tokens.SURFACE,
            "bordercolor": tokens.BORDER_STRONG,
            "borderwidth": 1,
            "borderpad": SIDE_PILL_PAD_PX,
            "font": {
                "color": tokens.TEXT_MUTED,
                "size": SIDE_PILL_FONT_SIZE_PX,
                "family": tokens.FONT_FAMILY,
            },
        }
        for row_index, side in enumerate(row_sides)
        if side in SIDE_PILL_TEXTS
    ]


def _gap_months_of_year(
    total_label: str,
    columns: Iterable[object],
    *,
    gap_month_labels: Collection[str] | None,
) -> list[str]:
    """연간 Total 칸이 더할 달. 월 라벨은 `26.07` 이고 Total 라벨은 `26년` 이다."""
    prefix = f"{total_label[:2]}."
    source: Iterable[object] = columns if gap_month_labels is None else gap_month_labels
    return [str(label) for label in source if isinstance(label, str) and label.startswith(prefix)]


def _cell_surface_rects(
    column_fills: Sequence[Sequence[str]],
    *,
    header_height: float,
    row_height: float,
    figure_height: float,
) -> list[dict[str, Any]]:
    """칸 면색을 글자 아래(`layer: below`)에 까는 사각형. `column_fills` 는 열마다 행별 색이다.

    같은 색이 이어지는 칸은 한 사각형으로 묶는다 — 옆으로는 행별 색이 같은 열끼리, 아래로는
    같은 색 행끼리. 도형 수가 그대로 비용이다. 열 폭은 모두 같다고 본다.
    """
    column_count = max(len(column_fills), 1)
    rects: list[dict[str, Any]] = []
    column_start = 0
    for colors, columns in groupby(column_fills, key=tuple):
        column_end = column_start + sum(1 for _ in columns)
        row_start = 0
        for color, rows in groupby(colors):
            row_end = row_start + sum(1 for _ in rows)
            rects.append(
                {
                    "type": "rect",
                    "x0": column_start / column_count,
                    "x1": column_end / column_count,
                    "y0": 1 - (header_height + row_end * row_height) / figure_height,
                    "y1": 1 - (header_height + row_start * row_height) / figure_height,
                    "xref": "paper",
                    "yref": "paper",
                    "fillcolor": color,
                    "line": {"width": 0},
                    "layer": "below",
                }
            )
            row_start = row_end
        column_start = column_end
    return rects


def _fit_label(
    value: str,
    column_px: float,
    part: str = PART_NOT_SPLIT,
    siblings: Collection[str] = (),
) -> str:
    """분류 이름이 칸에 들면 그대로, 넘으면 끝을 말줄임으로 줄인다.

    `part` 를 주면 `value` 는 제품 이름이고 칸 글은 부품 이름표다 — 부품을 남기고 제품 쪽을 먼저
    줄인다(`_fit_part_label`). 접힌 부품이면 이름 그대로 줄인 것과 같다. 부품 이름표는 대문자 ·
    밑줄이 많아 잰 글꼴 폭(`_table_label_width_units`)으로 맞춘다 — 반각 0.6 으로 세면 기본 폭 제품
    칸(약 182px)에서 첫 글자와 끝 괄호가 칸 경계에 잘렸다. `siblings` 는 표에 함께 선 같은 제품의
    다른 부품이다(끝을 같이 쓰는 부품끼리 갈리는 글자를 남긴다).
    """
    budget = (column_px - 2 * DETAIL_LABEL_INSET_PX) / DETAIL_VALUE_FONT_SIZE_PX
    if part != PART_NOT_SPLIT:
        return _fit_part_label(value, part, budget, _table_label_width_units, siblings=siblings)
    return _fit_to_units(value, budget, _text_width_units)


def _label_parts(detail: pd.DataFrame, dimensions: Sequence[str]) -> list[tuple[str, str]] | None:
    """행마다 (제품 이름, 부품) — 부품을 제품 칸 글에 녹이는 표일 때만, 아니면 None."""
    if PART_COLUMN not in dimensions or PRODUCT_COLUMN not in dimensions:
        return None
    if PART_COLUMN not in detail.columns:
        return None
    return [
        ("" if pd.isna(product) else str(product), label_part(part))
        for product, part in zip(detail[PRODUCT_COLUMN], detail[PART_COLUMN], strict=True)
    ]


def _hover_lines(value: str) -> str:
    """풍선 글을 그림 폭에 드는 줄로 나눠 `<br>` 로 잇는다.

    띄어쓰기에서 나누고, 한 줄을 넘는 낱말은 그 자리에서 끊는다. 글은 이스케이프해 돌려준다.
    """
    lines: list[str] = []
    line = ""
    for character in value:
        width = table_text_max_width_px(line + character, HOVER_LABEL_FONT_SIZE_PX)
        if width > DETAIL_HOVER_LINE_MAX_PX:
            head, space, tail = line.rpartition(" ")
            lines.append(head if space else line)
            line = tail if space else ""
        line += character
    lines.append(line)
    return "<br>".join(html.escape(part) for part in lines)


def _label_hover_bar(
    values: Sequence[Sequence[str]],
    *,
    column_widths: Sequence[float],
    row_tops: Sequence[float],
    row_height: float,
    xaxis: str,
) -> go.Bar | None:
    """제 칸을 넘칠 수 있는 분류 이름의 전체 글 풍선. 그런 칸이 없으면 None 이다.

    칸을 덮는 보이지 않는 막대에 건다(`_grid_hover_target_bar` 와 같은 표적) — 글자 trace 에 걸면
    글자 가운데 점 둘레에서만 뜬다. Plotly 는 마우스 밑 맨 위 축 영역의 trace 만 보므로 자르는 축
    (`table_text_layer`)보다 위에 놓인 전폭 축 `xaxis` 에 얹는다.
    """
    px_per_unit = DASHBOARD_LABEL_COLUMN_WIDTH_PX / sum(column_widths)
    cells = [
        (column, row, value)
        for column, column_values in enumerate(values)
        for row, value in enumerate(column_values)
        if table_text_max_width_px(value, DETAIL_VALUE_FONT_SIZE_PX)
        > column_widths[column] * px_per_unit
    ]
    if not cells:
        return None
    return go.Bar(
        orientation="h",
        base=[sum(column_widths[:column]) for column, _, _ in cells],
        x=[column_widths[column] for column, _, _ in cells],
        y=[row_tops[row] + row_height / 2 for _, row, _ in cells],
        width=row_height,
        xaxis=xaxis,
        marker={"color": tokens.HIT_TARGET, "line": {"width": 0}},
        hovertext=[_hover_lines(value) for _, _, value in cells],
        hoverinfo="text",
        showlegend=False,
    )


def build_plan_detail_figures(
    *,
    production_detail: pd.DataFrame,
    month_labels: list[str],
    detail_dimensions: list[str] | None = None,
    comparison_detail: pd.DataFrame | None = None,
    year_total_labels: Sequence[str] = (),
    gap_month_labels: Collection[str] | None = None,
    past_month_labels: Collection[str] | None = None,
    row_sides: Sequence[str | None] | None = None,
    percent: bool = False,
) -> tuple[go.Figure, go.Figure]:
    """분류별 계획 세부수량 Figure 한 쌍을 만든다.

    `detail_dimensions` 는 왼쪽 분류 칸을 정한다. 기본은 제품·Stack 이고 `상세 계획` 을 켜면
    거래선이 더해진다. 머리글과 칸 폭은 컬럼 이름에서 끌어오므로 분류가 늘어도 여기서
    다시 적을 것이 없다.

    부품(`CUSTOM`)은 칸으로 그리지 않는다 — 제품 칸 글이 이름표(「제품 (부품)」, 접힌 부품이면
    제품 이름)이고 줄무늬 띠 · 굵은 선도 이름표 단위라 부품마다 띠 하나다
    (`product_parts.part_merged_columns`). 좁은 칸에서는 부품을 남기고 제품 쪽을 먼저 줄인다.
    """
    requested_dimensions = list(detail_dimensions or PRODUCTION_DETAIL_DIMENSIONS)
    label_parts = _label_parts(production_detail, requested_dimensions)
    dimensions, merged_detail = part_merged_columns(production_detail, requested_dimensions)
    product_column = dimensions.index(PRODUCT_COLUMN) if label_parts is not None else -1
    detail_dimension_widths = [DETAIL_DIMENSION_WIDTHS.get(column, 1.0) for column in dimensions]
    # 제품 칸이 끝나는 자리(paper 0~1). **폭에서 계산한다** — `상세 계획` 을 켜면 거래선이
    # 붙어 분모가 2.0 에서 3.0 으로 바뀌는데, 숫자를 박아 두면 그때 선이 엉뚱한 칸
    # 경계로 밀린다. 실제로 그렇게 밀려 있었다.
    detail_product_boundary = detail_dimension_widths[0] / sum(detail_dimension_widths)
    # 조회 범위의 모든 달을 컬럼으로 유지한다. 세부 데이터에 없는 달을 빼면 컬럼 수가
    # 줄어드는데 Figure 폭은 `len(month_labels)` 로 잡으므로, 컬럼 폭이 100px 그리드보다
    # 넓어져 헤더가 뒤로 갈수록 밀린다. 요약표와 월이 세로로 어긋나기도 한다.
    detail_month_columns = list(month_labels)
    displayed_detail = merged_detail.copy()
    detail_dimension_values = [
        ["" if pd.isna(value) else str(value) for value in displayed_detail[column]]
        for column in dimensions
    ]
    grouped_dimension_values = [values.copy() for values in detail_dimension_values]
    for dimension_index, values in enumerate(grouped_dimension_values):
        previous_prefix: tuple[str, ...] | None = None
        for row_index in range(len(displayed_detail)):
            current_prefix = tuple(
                detail_dimension_values[prefix_index][row_index]
                for prefix_index in range(dimension_index + 1)
            )
            if row_index > 0 and current_prefix == previous_prefix:
                values[row_index] = ""
            previous_prefix = current_prefix
    detail_group_indices: list[int] = []
    detail_group_starts: list[int] = []
    # 같은 제품 **안**에서 Stack 이 바뀌는 자리. 제품 경계와 겹치지 않는다 — 제품이 바뀌면
    # 굵은 선이 이미 서므로 여기에 얇은 선을 겹쳐 그으면 두 선이 붙어 지저분해진다.
    detail_stack_starts: list[int] = []
    previous_product: str | None = None
    previous_stack: str | None = None
    group_index = -1
    product_values = detail_dimension_values[0] if detail_dimension_values else []
    stack_values = detail_dimension_values[1] if len(detail_dimension_values) > 1 else []
    for row_index, product in enumerate(product_values):
        stack = stack_values[row_index] if stack_values else None
        if row_index == 0 or product != previous_product:
            group_index += 1
            if row_index > 0:
                detail_group_starts.append(row_index)
        elif stack_values and stack != previous_stack:
            detail_stack_starts.append(row_index)
        detail_group_indices.append(group_index)
        previous_product = product
        previous_stack = stack

    detail_label_row_colors = [
        tokens.SURFACE_CLASSIFICATION
        if group_number % 2 == 0
        else tokens.SURFACE_CLASSIFICATION_GROUP
        for group_number in detail_group_indices
    ]
    detail_month_row_colors = [
        tokens.SURFACE if group_number % 2 == 0 else tokens.SURFACE_SUBTLE
        for group_number in detail_group_indices
    ]
    # 값 한 줄과 그 아래 증감 한 줄이 온전히 들어가는 높이. 증감이 없어도 같은 높이를 쓴다.
    detail_row_height = lower_delta_row_height(DETAIL_VALUE_FONT_SIZE_PX)
    detail_header_height = table_row_height(DETAIL_HEADER_FONT_SIZE_PX)
    # 제목 자리를 Figure 가 갖지 않는다. `계획 세부수량` 은 Plotly 주석이 아니라 Streamlit
    # 이 그려서 그 옆에 「상세 계획」 토글을 둔다. 두 칸 모두 같은 높이의 줄을 끼우므로 여백을
    # 남겨 두면 표 위에 빈 띠만 생긴다.
    detail_figure_height = detail_header_height + max(len(displayed_detail), 1) * detail_row_height
    row_tops = [
        detail_header_height + row_index * detail_row_height
        for row_index in range(len(displayed_detail))
    ]
    header_font = {
        "color": tokens.TEXT,
        "size": DETAIL_HEADER_FONT_SIZE_PX,
        "family": tokens.FONT_FAMILY,
    }
    value_font = {
        "color": tokens.TEXT,
        "size": DETAIL_VALUE_FONT_SIZE_PX,
        "family": tokens.FONT_FAMILY,
    }
    header_y = table_text_y(0, DETAIL_HEADER_FONT_SIZE_PX, markup=True)
    # 증감이 오지 않는 칸의 값은 행 한가운데에 선다. 분류 칸은 늘, 월 칸은 GAP 이 꺼져 있을 때다.
    centered_value_y = [
        table_text_y(top, DETAIL_VALUE_FONT_SIZE_PX, markup=True) for top in row_tops
    ]
    detail_layout: dict[str, Any] = {
        "height": detail_figure_height,
        "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        "paper_bgcolor": tokens.CHART_CANVAS,
        "font": {"color": tokens.TEXT, "family": tokens.FONT_FAMILY},
    }

    header_texts = TableText(
        cells=[
            (column_index, header_y, f"<b>{DETAIL_DIMENSION_HEADERS.get(column, column)}</b>")
            for column_index, column in enumerate(dimensions)
        ],
        font=header_font,
    )
    label_column_px = [
        width / sum(detail_dimension_widths) * DASHBOARD_LABEL_COLUMN_WIDTH_PX
        for width in detail_dimension_widths
    ]

    # 제품마다 표에 선 부품 — 같은 제품의 부품 이름표끼리 줄인 글이 같아지지 않게 넘긴다.
    product_parts: dict[str, set[str]] = {}
    for product, part in label_parts or ():
        if part != PART_NOT_SPLIT:
            product_parts.setdefault(product, set()).add(part)

    def _fitted(column_index: int, row_index: int, value: str, column_px: float) -> str:
        if value and label_parts is not None and column_index == product_column:
            product, part = label_parts[row_index]
            return _fit_label(product, column_px, part, product_parts.get(product, ()))
        return _fit_label(value, column_px)

    pill_full_names: dict[int, str] = {}
    if row_sides is not None and grouped_dimension_values:
        # 알약이 서는 줄의 제품 이름은 알약 자리를 양쪽에서 뺀 폭으로 미리 줄인다(가운데 정렬이라).
        # 전체 이름은 아래 풍선 막대가 보도록 그 앞에서 되돌린다.
        for row_index, side in enumerate(row_sides):
            shown_name = grouped_dimension_values[0][row_index]
            if side in SIDE_PILL_TEXTS and shown_name:
                pill_full_names[row_index] = shown_name
                grouped_dimension_values[0][row_index] = _fit_label(
                    shown_name, label_column_px[0] - 2 * SIDE_PILL_ROOM_PX
                )
    label_value_texts = TableText(
        cells=[
            (
                column_index,
                centered_value_y[row_index],
                _fitted(column_index, row_index, value, column_px),
            )
            for column_index, (values, column_px) in enumerate(
                zip(grouped_dimension_values, label_column_px, strict=True)
            )
            for row_index, value in enumerate(values)
        ],
        font=value_font,
    )
    # 분류 칸은 `DASHBOARD_LABEL_COLUMN_WIDTH_PX` 폭으로 그려진다(`home_rendering` 이 못박는다).
    label_texts, label_text_layout = table_text_layer(
        [header_texts, label_value_texts],
        column_widths=detail_dimension_widths,
        width_px=DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        height_px=detail_figure_height,
    )
    # 자르는 축 다음 번호 — 뒤 번호 축의 영역이 위에 놓여 칸 어디서든 풍선 막대가 마우스를 받는다.
    label_hover_axis = 1 + sum(name.startswith("xaxis") for name in label_text_layout)
    for row_index, full_name in pill_full_names.items():
        if grouped_dimension_values[0][row_index] != full_name:
            grouped_dimension_values[0][row_index] = full_name
            # 줄인 이름도 풍선으로 전체 이름을 보인다(넘침 판정이 전체 이름을 본다).
    label_hover_bar = _label_hover_bar(
        grouped_dimension_values,
        column_widths=detail_dimension_widths,
        row_tops=row_tops,
        row_height=detail_row_height,
        xaxis=f"x{label_hover_axis}",
    )
    detail_label_figure = figure_from_spec(
        {
            "data": label_texts,
            "layout": {
                **detail_layout,
                **label_text_layout,
                "dragmode": False,
                "hovermode": "closest",
                "hoverlabel": _hover_label(),
            },
        }
    )
    if label_hover_bar is not None:
        # 이 축의 영역은 앞 축과 겹친다. 자르는 축이 없어도 바탕을 투명으로 둬야 한다 —
        # `table_text_layer` 와 같은 까닭으로 불투명 바탕이 칸 면색 · 글자를 통째로 덮는다.
        detail_label_figure.update_layout(
            {
                "plot_bgcolor": tokens.TRANSPARENT,
                f"xaxis{label_hover_axis}": {
                    **label_text_layout["xaxis"],
                    "domain": [0, 1],
                    "anchor": "y",
                },
            }
        )
        detail_label_figure.add_trace(label_hover_bar)
    detail_month_cells = plan_detail_month_cells(
        displayed_detail,
        detail_month_columns,
        comparison_detail=comparison_detail,
        year_total_labels=year_total_labels,
        gap_month_labels=gap_month_labels,
        row_sides=row_sides,
        percent=percent,
    )
    # GAP 이 꺼져 있으면 월 칸에도 증감이 오지 않으므로 값을 분류 칸처럼 한가운데에 세운다.
    # 켜면 값이 위로 붙고 그 아래가 증감 주석 자리다. 행 높이는 어느 쪽이든 같아서 토글에
    # 표 높이가 출렁이지는 않는다 — 움직이는 것은 칸 안의 글자뿐이다.
    reserves_gap_line = comparison_detail is not None
    month_value_y = (
        [table_text_y(top, DETAIL_VALUE_FONT_SIZE_PX, markup=False) for top in row_tops]
        if reserves_gap_line
        else centered_value_y
    )
    month_texts, month_text_layout = table_text_layer(
        [
            TableText(
                cells=[
                    (month_index, header_y, f"<b>{month}</b>")
                    for month_index, month in enumerate(detail_month_columns)
                ],
                font=header_font,
            ),
            TableText(
                cells=[
                    (month_index, month_value_y[row_index], value)
                    for month_index, (values, _) in enumerate(detail_month_cells)
                    for row_index, value in enumerate(values)
                ],
                font=value_font,
            ),
        ],
        column_widths=[1] * len(detail_month_columns),
        width_px=len(detail_month_columns) * tokens.MONTH_COLUMN_WIDTH_PX,
        height_px=detail_figure_height,
    )

    def _detail_month_column_fills(month: str) -> list[str]:
        """한 월 열의 행별 바탕색. 제품 그룹 줄무늬를 과거 구간에서도 유지한다."""
        base = (
            [tokens.SURFACE_YEAR_TOTAL] * len(detail_month_row_colors)
            if month in year_total_labels
            else detail_month_row_colors
        )
        if past_month_labels is not None and month in past_month_labels:
            return [_past_surface(surface) for surface in base]
        return base

    detail_month_figure = figure_from_spec(
        {
            "data": month_texts,
            "layout": {
                **detail_layout,
                **month_text_layout,
                "width": len(month_labels) * tokens.MONTH_COLUMN_WIDTH_PX,
                "autosize": False,
            },
        }
    )
    # 면색은 칸 글자 아래에 까는 도형이다. 표(`go.Table`)로 칠하면 Plotly 가 표를 글자 trace
    # 위에 그려 글자를 덮는다.
    surface_geometry = {
        "header_height": detail_header_height,
        "row_height": detail_row_height,
        "figure_height": detail_figure_height,
    }
    # 경계선 비율의 분모는 Figure 높이와 **같은 수**여야만 맞는다. 이름을 둘로 두면 한쪽
    # 행 높이만 고쳤을 때 머리글 밑줄과 그룹 경계가 조용히 어긋난다.
    detail_header_boundary_y = 1 - detail_header_height / detail_figure_height
    append_layout_items(
        detail_label_figure,
        shapes=[
            table_header_band(header_bottom_y=detail_header_boundary_y),
            *_cell_surface_rects([detail_label_row_colors], **surface_geometry),
        ],
    )
    append_layout_items(
        detail_month_figure,
        shapes=[
            table_header_band(header_bottom_y=detail_header_boundary_y),
            *_cell_surface_rects(
                [_detail_month_column_fills(month) for month in detail_month_columns],
                **surface_geometry,
            ),
        ],
    )
    add_figure_outer_border(detail_label_figure, emphasize_bottom=True)
    add_figure_outer_border(
        detail_month_figure,
        emphasize_left=False,
        emphasize_bottom=True,
    )
    detail_header_shape = _paper_hrule(
        detail_header_boundary_y,
        color=tokens.BORDER_STRONG,
        width=tokens.OUTER_BORDER_WIDTH_PX,
    )
    append_layout_items(
        detail_label_figure,
        shapes=[
            detail_header_shape,
            {
                "type": "line",
                "x0": detail_product_boundary,
                "x1": detail_product_boundary,
                "y0": 0,
                "y1": 1,
                "xref": "paper",
                "yref": "paper",
                "line": {"color": tokens.BORDER, "width": tokens.GRID_LINE_WIDTH_PX},
                "layer": "above",
            },
        ],
    )
    append_layout_items(
        detail_month_figure,
        shapes=[
            detail_header_shape,
            *_paper_month_lines(len(detail_month_columns), y0=0, layer="above"),
        ],
    )
    add_quarter_boundaries(detail_month_figure, detail_month_columns)
    # 증감은 칸 안의 둘째 줄이 아니라 값 아래에 얹는 주석이다. 칸이 값 한 줄만 담으므로
    # 행 높이가 한 줄짜리 칸의 최소 높이로 줄고, 증감이 붙든 말든 값은 같은 자리에 선다.
    # 기준점은 행의 **위 모서리**다 — 증감이 오는 칸의 값은 칸 위에 붙는 자리에 선다.
    detail_delta_yshift = lower_delta_yshift_px(DETAIL_VALUE_FONT_SIZE_PX)
    append_layout_items(
        detail_month_figure,
        annotations=[
            {
                "x": (month_index + 0.5) / len(detail_month_columns),
                "y": 1
                - (detail_header_height + row_index * detail_row_height) / detail_figure_height,
                "xref": "paper",
                "yref": "paper",
                "text": gap,
                "showarrow": False,
                "xanchor": "center",
                "yanchor": "middle",
                "yshift": detail_delta_yshift,
                "font": {
                    "color": delta_color(gap),
                    "size": tokens.DELTA_FONT_SIZE_PX,
                    "family": tokens.FONT_FAMILY_NUMERIC,
                },
            }
            for month_index, (_, gaps) in enumerate(detail_month_cells)
            for row_index, gap in enumerate(gaps)
            if gap
        ],
    )

    def _detail_row_rule(
        row_start: int, color: str, width: float, *, x0: float = 0.0
    ) -> dict[str, Any]:
        """행 `row_start` 의 위 모서리에 놓는 가로 선."""
        y = 1 - (detail_header_height + row_start * detail_row_height) / detail_figure_height
        return _paper_hrule(y, color=color, width=width, x0=x0)

    def _detail_group_shapes(stack_x0: float) -> list[dict[str, Any]]:
        """얇은 선을 **먼저** 넣는다. 제품 경계의 굵은 선이 뒤에 와야 겹칠 때 위로 올라온다."""
        return [
            *(
                _detail_row_rule(stack_start, tokens.BORDER, tokens.GRID_LINE_WIDTH_PX, x0=stack_x0)
                for stack_start in detail_stack_starts
            ),
            *(
                _detail_row_rule(group_start, tokens.BORDER_STRONG, tokens.GROUP_BORDER_WIDTH_PX)
                for group_start in detail_group_starts
            ),
        ]

    # **두 Figure 가 다른 선을 받는다.** 제품 경계(굵은 선)는 둘 다 전폭이지만, Stack
    # 경계(얇은 선)는 분류 칸에서 제품 칸을 비우고 그 오른쪽부터 긋는다. 제품이 바뀌지
    # 않았는데 제품 칸까지 선이 지나가면 그 제품 묶음이 끊겨 보인다 — 굵은 선과 얇은 선이
    # 같은 굵기로 읽혀 계층이 사라진다. 월 칸에는 나눌 분류가 없으므로 전폭이다.
    append_layout_items(detail_label_figure, shapes=_detail_group_shapes(detail_product_boundary))
    append_layout_items(detail_month_figure, shapes=_detail_group_shapes(0.0))
    if row_sides is not None:
        append_layout_items(
            detail_label_figure,
            annotations=_side_pill_annotations(
                row_sides,
                product_boundary=detail_product_boundary,
                header_height=detail_header_height,
                row_height=detail_row_height,
                figure_height=detail_figure_height,
            ),
        )
    flush_layout_items(detail_label_figure, detail_month_figure)
    return detail_label_figure, detail_month_figure

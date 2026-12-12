# Purpose: HOME 요약 구획의 생산계획 LOB·Wafer·B/N Top5·제품별 비중 Figure 한 쌍을 만든다.

"""생산계획 LOB 요약 Figure.

고정 분류 영역과 스크롤 월 영역 두 Figure 를 한 쌍으로 돌려준다. 표 세 줄(Density·Wafer
계획·Wafer Capa)과 LOB 꺾은선·B/N 막대·Top5 밴드, 맨 아래 `제품별 비중` 도넛 행이 한 Figure
안에 세로로 선다.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from typing import Any, NamedTuple, cast

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from capa_simulation.components.home_dimensions import (
    DASHBOARD_LABEL_COLUMN_WIDTH_PX,
    LOB_BAR_OUTLINE_WIDTH_PX,
    LOB_BAR_WIDTH,
    LOB_BARGAP,
    LOB_BOTTOM_MARGIN_PX,
    LOB_CHART_HEIGHT_PX,
    LOB_FIGURE_HEIGHT_PX,
    LOB_PANEL_BOTTOM_Y,
    LOB_PLOT_AREA_HEIGHT_PX,
    LOB_PRODUCT_SHARE_GAP_PX,
    LOB_PRODUCT_SHARE_HOLE,
    LOB_PRODUCT_SHARE_INSET_PX,
    LOB_PRODUCT_SHARE_MIN_DRAWN_SHARE,
    LOB_PRODUCT_SHARE_ROW_HEIGHT_PX,
    LOB_PRODUCT_SHARE_TOP_Y,
    LOB_TABLE_HEIGHT_PX,
    LOB_TABLE_ROW_HEIGHTS_PX,
    LOB_TOP5_HEIGHT_PX,
    LOB_TOP5_LABEL_ZONE_PX,
    LOB_TOP_MARGIN_PX,
    LOB_VALUE_FONT_SIZE_PX,
    TOP5_BAR_OUTLINE_WIDTH_PX,
    TOP5_BAR_WIDTH,
    TOP5_PROCESS_LABEL_FONT_SIZE_PX,
    TOP5_PROCESS_LABEL_YSHIFT_PX,
    TOP5_RATE_LABEL_GAP_PX,
    TOP5_WAFER_LABEL_XSHIFT_PX,
    top5_axis_headroom_px,
    top5_process_label_room_px,
)
from capa_simulation.components.home_figure_common import (
    _calibri_width_units,
    _capacity_color,
    _column_surface_rects,
    _execution_delta_note,
    _fit_part_label,
    _fit_to_units,
    _month_surface,
    _paper_hrule,
    _paper_month_lines,
    _text_width_units,
    keep_unselected_opaque,
)
from capa_simulation.components.plotly_layout import (
    add_figure_outer_border,
    add_fixed_table_row,
    add_quarter_boundaries,
    append_layout_items,
    fixed_row_domains,
    flush_layout_items,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.design import tokens
from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS, home_cell_link_values
from capa_simulation.services.plan_gap import (
    DENSITY_GAP_FORMAT,
    GAP_EPSILON,
    WAFER_GAP_FORMAT,
    WAFER_GAP_SCALE,
    plan_gap_texts,
)
from capa_simulation.services.product_parts import PART_NOT_SPLIT
from capa_simulation.services.product_share import (
    PRODUCT_SHARE_BASIS_WAFER,
    ProductShareCell,
    share_label,
)
from capa_simulation.services.securement_threshold import SecurementThresholds
from capa_simulation.services.top5_band import (
    DEFAULT_TOP5_MAX_RATE,
    DEFAULT_TOP5_MIN_RATE,
    clamp_rate,
)

# 생산계획 LOB 막대 안 확보율 글자.
LOB_BAR_LABEL_FONT_SIZE_PX = 22

# 표 세 줄의 칸 글 꼴 — Density(억Gb) · Wafer 계획 · Wafer Capa(천 매). HOME 요약 엑셀이 같은 글을
# 되읽는다(`lob_table_texts`).
DENSITY_TEXT_FORMAT = "{:,.2f}"
WAFER_TEXT_FORMAT = "{:,.0f}K"
WAFER_TEXT_SCALE = 1_000
# 풍선 숫자 꼴(d3 · 파이썬 공통 꼴 글자) — B/N Capa(억Gb, 생산계획 LOB 막대 · Top 5)와 Top 5 Wafer
# Capa(매, 정수). 풍선 글(`hovertemplate`)과 HOME 요약 엑셀 칸이 같은 상수로 자릿수를 정한다.
CAPA_HOVER_SPEC = ",.2f"
TOP5_WAFER_HOVER_SPEC = ",.0f"
TOP5_WAFER_HOVER_UNIT = " 매"


# `제품별 비중` 구분 칸. 제목 한 줄 아래에 두 칸짜리 범례가 선다. 조각은 `기타` 를 넣어 여섯
# 까지지만, 계산 구간 제품이 여섯이고 과거 구간에만 있는 제품이 `기타` 로 접히면 일곱이 되고, 과거
# 달 「제품 (-)」 이 부품의 색 칸을 빌린 화면은 그 줄이 더 서므로 네 줄(여덟 항목)까지 받는다 —
# 넘치면 더한 「제품 (-)」 줄부터 뺀다(`_legend_rows_within_limit`).
PRODUCT_SHARE_TITLE_FONT_SIZE_PX = 20
PRODUCT_SHARE_UNIT_FONT_SIZE_PX = 14
PRODUCT_SHARE_LEGEND_FONT_SIZE_PX = 13
# 조각 안 비중 글자(20% 넘는 조각만 — `product_share.share_label`). 방향은 Plotly 가 고른다
# (`insidetextorientation="auto"` — 고리 두께 약 17px 에 가로로는 들지 않아 고리를 따라 기울여 이
# 크기를 지킨다). 그래도 들지 않으면 Plotly 가 그 조각 글자만 줄인다.
PRODUCT_SHARE_SLICE_FONT_SIZE_PX = 11
_PRODUCT_SHARE_TITLE_LINE_PX = 24
_PRODUCT_SHARE_LEGEND_GAP_PX = 6
# 줄 간격. 세 줄까지는 18px, 네 줄이면 16px 로 좁혀 100px 칸 안에 넣는다.
_PRODUCT_SHARE_LEGEND_ROW_PX = 18
_PRODUCT_SHARE_LEGEND_TIGHT_ROW_PX = 16
_PRODUCT_SHARE_LEGEND_COLUMNS = 2
_PRODUCT_SHARE_LEGEND_MAX_ROWS = 4
# 범례 두 칸의 왼쪽 끝(구분 칸 폭 비율). 260px 칸에서 16px·138px 이고 두 칸 폭이 같다.
_PRODUCT_SHARE_LEGEND_X = (0.06, 0.53)
# 한 칸 오른쪽 끝에 남기는 틈. 왼쪽 칸 이름은 오른쪽 칸의 색 네모와, 오른쪽 칸 이름은 구분 칸
# 테두리와 이만큼 떨어진다.
_PRODUCT_SHARE_LEGEND_GUTTER_PX = 6
_PRODUCT_SHARE_LEGEND_SWATCH = "■ "
# hover 글자 크기. 도넛이 그림 맨 아래에 붙어 있어(아래 여백 0) 6시 방향 조각의 hover 는
# 기준점 아래로 18px 남짓밖에 자리가 없다 — Plotly 는 pie hover 를 그림 안으로 밀어 넣지 않고
# 잘라 버린다. 이름 있는 조각의 hover 는 **두 줄**이라 이 크기면 그 안에 든다.
_PRODUCT_SHARE_HOVER_FONT_SIZE_PX = 12
# `기타` hover 둘째 줄부터 모인 이름을 다 적되 한 줄에 이 수만큼 적고 다음 줄로 넘긴다 — 줄이
# 옆으로 넓어지면 왼쪽 고정 구분 칸 밑으로 앞머리가 잘린다.
_PRODUCT_SHARE_HOVER_NAMES_PER_LINE = 3
# `기타` hover 의 이름 줄 수 상한. Plotly 는 hover 를 기준점 위아래로 반씩 펴서 이름 줄이 늘수록
# 아래가 그림 밖으로 잘린다 — 넘는 이름은 마지막 줄 끝 「외 N」 으로 묶는다.
_PRODUCT_SHARE_HOVER_NAME_LINES = 4
# 단위별 hover 수량 표기. Wafer 는 매 → K, PKG 생산수량은 이미 K(Kea) 단위다.
_PRODUCT_SHARE_SCALE = {PRODUCT_SHARE_BASIS_WAFER: 1_000.0}


def _product_color(slot: int | None) -> str:
    """조각 색. 칸 번호가 없으면 `기타` 회색이다."""
    if slot is None:
        return tokens.PRODUCT_SHARE_OTHER
    return str(tokens.PRODUCT_SHARE_COLORS[slot])


def _legend_name_budget_units() -> float:
    """범례 이름 한 칸의 폭 예산(글자 크기 1px 기준). 색 네모와 틈을 뺀 자리다.

    `_text_width_units`(반각 0.6·전각 1.0)가 이 범례 서체(Noto Sans KR 13px)의 대문자·숫자
    실측(0.56~0.62em)과 맞는다. 글자 수로 어림하면 대문자·숫자 이름이 옆 칸의 색 네모를 덮거나
    구분 칸 테두리 밖에서 잘린다(말줄임표까지 잘려 줄였다는 표시도 사라진다).
    """
    column_px = (
        _PRODUCT_SHARE_LEGEND_X[1] - _PRODUCT_SHARE_LEGEND_X[0]
    ) * DASHBOARD_LABEL_COLUMN_WIDTH_PX
    text_px = column_px - _PRODUCT_SHARE_LEGEND_GUTTER_PX
    return text_px / PRODUCT_SHARE_LEGEND_FONT_SIZE_PX - _text_width_units(
        _PRODUCT_SHARE_LEGEND_SWATCH
    )


def _share_amount(value: float, basis: str) -> str:
    return f"{value / _PRODUCT_SHARE_SCALE.get(basis, 1.0):,.1f}K"


def _other_member_lines(members: Sequence[tuple[str, float]], total: float) -> str:
    """`기타` hover 둘째 줄부터의 이름 줄. 이름 셋마다 줄을 넘기고 넘긴 줄 끝에 쉼표를 남긴다.

    이름은 `_PRODUCT_SHARE_HOVER_NAME_LINES` 줄까지 적고, 넘는 이름은 마지막 줄 끝 「외 N」 이다.
    """
    per_line = _PRODUCT_SHARE_HOVER_NAMES_PER_LINE
    limit = per_line * _PRODUCT_SHARE_HOVER_NAME_LINES
    names = [f"{name} {value / total:.1%}" for name, value in members[:limit]]
    lines = [", ".join(names[start : start + per_line]) for start in range(0, len(names), per_line)]
    rest = len(members) - limit
    if rest > 0:
        lines[-1] += f" 외 {rest}"
    return ",<br>".join(lines)


def _product_share_hover(cell: ProductShareCell, basis: str) -> list[str]:
    """조각마다 hover. 수량에 분모(그 칸 합계)를 적어 `Wafer 계획` 행과 맞대어 본다.

    이름 있는 조각은 두 줄 — 첫 줄 「달 · 이름 비중」, 둘째 줄 수량이다. `기타` 는 늘 첫 줄 「달 ·
    기타 비중 · 수량」, 둘째 줄부터 모인 이름과 각 비중이다 — 이름에 부품 이름표가 끼든 말든 한
    꼴이다(2026-11-24 그림 보드 3 답 q7-other-hover (나)). 접었다고 정보를 지우지 않고 이름을
    줄이지 않는다. 이름은 다 적되 셋마다 다음 줄로 넘기고, 이름 줄이
    `_PRODUCT_SHARE_HOVER_NAME_LINES` 를 넘으면 나머지만 「외 N」 이다(같은 날 그림 보드 4 답
    q7-hover-cap (나) — `_other_member_lines`). 수량을 첫 줄에 두고 한 줄 이름을 셋으로 두는
    까닭: `기타` 는 늘 마지막 조각(12시 왼쪽)이라 Plotly 가 풍선을 왼쪽으로 펴고, 그림이 가로 스크롤
    칸 안에 있어 넓은 풍선의 앞머리가 왼쪽 고정 구분 칸 밑에서 잘린다 — 줄을 짧게 둔다. 과거 구간
    칸은 그 수량이 `과거 계획 세부수량` 입력값이라는 것을 적는다(계산 구간과 정의가 다를 수 있다).
    """
    source = " · 과거 입력값" if cell.past else ""
    texts: list[str] = []
    for piece in cell.slices:
        head = f"{cell.label} · {piece.product} {piece.share:.1%}"
        amounts = (
            f"{basis} {_share_amount(piece.value, basis)} / "
            f"{_share_amount(cell.total, basis)}{source}"
        )
        if not piece.members:
            texts.append(f"{head}<br>{amounts}")
            continue
        names = _other_member_lines(piece.members, cell.total)
        texts.append(f"{head} · {amounts}<br>{names}")
    return texts


def _label_ink(slot: int | None) -> str:
    """조각 안 비중 글자색 — 그 조각 색 위에서 대비가 큰 쪽(`PRODUCT_SHARE_LABEL_INKS` 토큰)."""
    if slot is None:
        return tokens.PRODUCT_SHARE_OTHER_INK
    return str(tokens.PRODUCT_SHARE_LABEL_INKS[slot])


def _drawn_values(cell: ProductShareCell) -> list[float]:
    """그릴 조각 크기. 0 이 아닌 조각은 **최소 `LOB_PRODUCT_SHARE_MIN_DRAWN_SHARE`** 로 그린다.

    지름 80px 도넛에서 1% 안팎의 조각은 바깥 호가 2px 남짓이라 조각 사이 2px 틈에 통째로
    묻힌다 — 범례에는 있는데 도넛에서 보이지도 짚이지도 않는다. 그 조각만 최소 크기로 키워
    그리고, 정확한 비중은 hover 가 적는다(hover 는 이 값이 아니라 `share` 를 읽는다).
    """
    return [max(piece.share, LOB_PRODUCT_SHARE_MIN_DRAWN_SHARE) for piece in cell.slices]


def product_share_traces(
    cells: Mapping[str, ProductShareCell],
    month_labels: Sequence[str],
    *,
    basis: str,
    year_totals: Collection[str],
    past_month_labels: Collection[str] | None,
) -> list[go.Pie]:
    """칸마다 도넛 하나. 모든 도넛이 **같은 크기의 정사각형 영역**을 받아 반지름이 같다.

    조각 차례는 칸 배정 차례 그대로다(`sort=False`). Plotly 기본값은 값이 큰 순으로 다시
    세워, 달마다 같은 제품이 다른 자리에 서고 색만 같은 도넛이 된다. 12시에서 시계 방향이다.

    비중이 20% 를 넘는 조각은 조각 안에 사사오입 정수 % 를 적는다(2026-11-04 사용자 검수 home-28 —
    `product_share.share_label`). 방향은 Plotly 가 고른다(`insidetextorientation="auto"` — 가로로는
    고리에 들지 않아 기울여 11px 를 지킨다). 글자는 Plotly 의 `percent` 가 아니라 실제
    비중(`share`)이다 — 그리는 크기(`_drawn_values`)는 아주 작은 조각을 키운 값이라 합이 1 이
    아니다. 글자색은 조각색 위 대비가 큰 쪽이다(`_label_ink`).
    """
    count = max(len(month_labels), 1)
    inset_x = LOB_PRODUCT_SHARE_INSET_PX / (count * tokens.MONTH_COLUMN_WIDTH_PX)
    inset_y = LOB_PRODUCT_SHARE_INSET_PX / LOB_PLOT_AREA_HEIGHT_PX
    traces: list[go.Pie] = []
    for index, label in enumerate(month_labels):
        cell = cells.get(label)
        if cell is None:
            continue
        surface = _month_surface(label, year_totals, past_month_labels)
        # 조각 사이 틈은 그 칸의 **실제 바탕**으로 긋는다. 기본 월 칸은 면을 따로 깔지 않아
        # 캔버스가 바탕이고, 연간 Total·과거 칸은 제 면색 띠가 깔려 있다.
        gap_color = tokens.CHART_CANVAS if surface == tokens.SURFACE else surface
        traces.append(
            go.Pie(
                name=label,
                labels=[piece.product for piece in cell.slices],
                values=_drawn_values(cell),
                sort=False,
                direction="clockwise",
                rotation=0,
                hole=LOB_PRODUCT_SHARE_HOLE,
                text=[share_label(piece.share) for piece in cell.slices],
                textinfo="text",
                textposition="inside",
                insidetextorientation="auto",
                textfont={
                    "size": PRODUCT_SHARE_SLICE_FONT_SIZE_PX,
                    "family": tokens.FONT_FAMILY,
                    "color": [_label_ink(piece.slot) for piece in cell.slices],
                },
                marker={
                    "colors": [_product_color(piece.slot) for piece in cell.slices],
                    "line": {"color": gap_color, "width": LOB_PRODUCT_SHARE_GAP_PX},
                },
                domain={
                    "x": [index / count + inset_x, (index + 1) / count - inset_x],
                    "y": [inset_y, LOB_PRODUCT_SHARE_TOP_Y - inset_y],
                },
                hovertext=_product_share_hover(cell, basis),
                hovertemplate="%{hovertext}<extra></extra>",
                hoverlabel={"font": {"size": _PRODUCT_SHARE_HOVER_FONT_SIZE_PX}},
                showlegend=False,
            )
        )
    return traces


def product_share_legend(cells: Mapping[str, ProductShareCell]) -> list[tuple[str, int | None]]:
    """범례 항목. **화면에 실제로 그려진 조각만** 칸 번호 차례로 모은다.

    EDP 를 끈 화면에서는 EDP 제품이 칸을 가진 채 조각이 없다. 범례에 두면 그리지 않은
    제품을 알리는 셈이라 뺀다(색 칸은 그대로 비워 둔다 — 남은 제품이 색을 바꾸지 않는다).

    과거 달 「제품 (-)」 이 부품의 색 칸을 빌려 그려졌으면(`ProductShareSlice.lender`) 빌려 준
    부품 줄 곁에 **같은 칸 번호(같은 색)로 「제품 (-)」 줄을 하나 더** 둔다 — 범례만 보고도 과거 달
    조각을 부품이 아니라 그 제품의 과거로 읽게(2026-11-24 그림 보드 4 답 q7-past-legend (나)). 더한
    줄은 그 제품의 그려진 부품 줄 가운데 마지막 줄 바로 뒤다(부품 차례에서 표지 `-` 가 끝인 것과
    같다). 과거 달 조각은 Past Data 를 켠 화면에만 그려지므로 끄면 그 줄도 없다. 빌려 준 부품이
    그려지지 않았으면(EDP 를 끈 화면의 EDP 전용 부품) 그 칸 줄은 빌린 이름 하나다. 여덟 항목 상한은
    그리는 쪽이 건다(`_legend_rows_within_limit`).
    """
    owners: dict[int, str] = {}
    borrowers: dict[int, str] = {}
    products: dict[str, str] = {}
    others: dict[str, None] = {}
    for cell in cells.values():
        for piece in cell.slices:
            if piece.slot is None:
                others.setdefault(piece.product, None)
                continue
            products.setdefault(piece.product, piece.base_product or piece.product)
            if piece.lender:
                borrowers.setdefault(piece.slot, piece.product)
            else:
                owners.setdefault(piece.slot, piece.product)
    ranked: list[tuple[tuple[int, int], str, int]] = [
        ((slot, 0), name, slot) for slot, name in owners.items()
    ]
    for slot, name in borrowers.items():
        if slot not in owners:
            ranked.append(((slot, 0), name, slot))
            continue
        last = max(
            (index for index, owner in owners.items() if products[owner] == products[name]),
            default=slot,
        )
        ranked.append(((last, 1), name, slot))
    named = [(name, slot) for _, name, slot in sorted(ranked)]
    return [*named, *((name, None) for name in others)]


def _legend_rows_within_limit(
    entries: Sequence[tuple[str, int | None]],
) -> list[tuple[str, int | None]]:
    """범례 칸에 그릴 항목 — 두 칸 × 네 줄(여덟 항목)을 넘으면 **더한 「제품 (-)」 줄부터** 뺀다.

    더한 줄은 앞 항목과 칸 번호가 같은 줄(과거 달 「제품 (-)」 — `product_share_legend`)이다.
    뒤에서부터 빼므로 그려진 색은 모두 제 줄을 지키고 `기타` 줄도 남는다(이름 있는 칸 여섯 +
    `기타` 는 일곱). 그래도 넘치면 뒤를 자른다.
    """
    limit = _PRODUCT_SHARE_LEGEND_COLUMNS * _PRODUCT_SHARE_LEGEND_MAX_ROWS
    excess = len(entries) - limit
    if excess <= 0:
        return list(entries)
    seen: set[int] = set()
    added: list[int] = []
    for index, (_, slot) in enumerate(entries):
        if slot is None:
            continue
        if slot in seen:
            added.append(index)
        seen.add(slot)
    dropped = set(added[-excess:])
    return [entry for index, entry in enumerate(entries) if index not in dropped][:limit]


def _product_share_label_annotations(
    cells: Mapping[str, ProductShareCell],
    basis: str,
    *,
    row_top: float,
) -> list[dict[str, Any]]:
    """구분 칸의 제목(`제품별 비중` + 단위)과 색 범례.

    범례가 이 칸에 있는 이유: 월 칸은 가로로 흐르지만 구분 칸은 늘 보인다. 제품 이름을
    도넛 안에 적을 자리가 없으므로(지름 80px) 색의 뜻은 여기서 읽는다.
    """
    entries = product_share_legend(cells)
    # 부품을 가른 제품의 이름표(「DEMO_A (DEMO_CUSTOM_A)」)는 좁은 칸에서 부품을 남기고 줄인다 —
    # 앞을 남기는 줄임은 한 제품의 두 부품을 같은 글로 만든다(`_fit_part_label` — 끝을 같이 쓰는
    # 형제 부품과는 갈리는 글자를 남긴다).
    parts = {
        piece.product: (piece.base_product or piece.product, piece.part)
        for cell in cells.values()
        for piece in cell.slices
    }
    shown = _legend_rows_within_limit(entries)
    # 같은 제품의 부품끼리 줄인 글이 같아지지 않게 함께 그리는 형제 부품을 넘긴다(과거 달
    # 「제품 (-)」 줄의 표지 `-` 도 함께 그리는 형제다).
    shown_parts: dict[str, set[str]] = {}
    for name, _ in shown:
        base_product, part = parts.get(name, (name, PART_NOT_SPLIT))
        if part != PART_NOT_SPLIT:
            shown_parts.setdefault(base_product, set()).add(part)
    rows = math.ceil(len(shown) / _PRODUCT_SHARE_LEGEND_COLUMNS)
    row_px = _PRODUCT_SHARE_LEGEND_ROW_PX if rows <= 3 else _PRODUCT_SHARE_LEGEND_TIGHT_ROW_PX
    block = _PRODUCT_SHARE_TITLE_LINE_PX + (
        _PRODUCT_SHARE_LEGEND_GAP_PX + rows * row_px if rows else 0
    )
    top_px = (LOB_PRODUCT_SHARE_ROW_HEIGHT_PX - block) / 2
    name_budget = _legend_name_budget_units()

    def paper_y(offset_px: float) -> float:
        return row_top - offset_px / LOB_PLOT_AREA_HEIGHT_PX

    annotations: list[dict[str, Any]] = [
        {
            "x": 0.5,
            "y": paper_y(top_px + _PRODUCT_SHARE_TITLE_LINE_PX / 2),
            "xref": "paper",
            "yref": "paper",
            "text": (
                "<b>제품별 비중</b> "
                f'<span style="font-size:{PRODUCT_SHARE_UNIT_FONT_SIZE_PX}px;'
                f'color:{tokens.TEXT_MUTED}">{basis}</span>'
            ),
            "showarrow": False,
            "xanchor": "center",
            "yanchor": "middle",
            "font": {
                "size": PRODUCT_SHARE_TITLE_FONT_SIZE_PX,
                "color": tokens.TEXT,
                "family": tokens.FONT_FAMILY,
            },
        }
    ]
    for position, (name, slot) in enumerate(shown):
        row, column = divmod(position, _PRODUCT_SHARE_LEGEND_COLUMNS)
        base_product, part = parts.get(name, (name, PART_NOT_SPLIT))
        fitted = _fit_part_label(
            base_product,
            part,
            name_budget,
            _text_width_units,
            siblings=shown_parts.get(base_product, ()),
        )
        single = len(shown) == 1
        annotations.append(
            {
                "x": 0.5 if single else _PRODUCT_SHARE_LEGEND_X[column],
                "y": paper_y(
                    top_px
                    + _PRODUCT_SHARE_TITLE_LINE_PX
                    + _PRODUCT_SHARE_LEGEND_GAP_PX
                    + (row + 0.5) * row_px
                ),
                "xref": "paper",
                "yref": "paper",
                # 이름은 본문 글자색이고 색 네모만 제품색이다 — 글자에 계열색을 입히면 밝은
                # 계열에서 읽히지 않는다.
                "text": (
                    f'<span style="color:{_product_color(slot)}">'
                    f"{_PRODUCT_SHARE_LEGEND_SWATCH.strip()}</span> {fitted}"
                ),
                "hovertext": name if fitted != name else None,
                "showarrow": False,
                "xanchor": "center" if single else "left",
                "yanchor": "middle",
                "font": {
                    "size": PRODUCT_SHARE_LEGEND_FONT_SIZE_PX,
                    "color": tokens.TEXT,
                    "family": tokens.FONT_FAMILY,
                },
            }
        )
    return annotations


class ExecutionDeltaBars(NamedTuple):
    """세로 막대에 확보율 보정 증감을 그리기 위한 조각.

    `drawn` 은 값 막대가 실제로 그릴 높이다 — 두 값 중 **짧은 쪽**이다. 줄었으면 결과값
    까지(적분홍 제외), 늘었으면 기준값까지이고 그 위를 연두가 잇는다.
    """

    drawn: list[float]
    outline_widths: list[float]
    traces: list[go.Bar]
    # 점마다 조정 전후가 다른가. 값 막대의 머리를 둥글릴지 가르는 근거다(`value_bar_traces`).
    adjusted: list[bool]


def build_execution_delta_bars(
    *,
    positions: Sequence[float],
    values: Sequence[float],
    baselines: Sequence[float] | None,
    hover_notes: Sequence[str] | None,
    width: float | None,
    outline_width: float,
    links: Sequence[Sequence[object]] | None = None,
) -> ExecutionDeltaBars:
    """증감 영역과 「늘어난 결과값 전체」 테두리를 만든다.

    조정이 한 건도 없으면 `traces` 가 비고 `outline_widths` 도 전부 같은 값이다. 그때
    호출자는 스칼라 테두리를 그대로 써서 Figure 규격이 조정 전과 다르지 않게 유지한다.

    `links` 는 막대마다 공정 Capa 상세 이동 정보(`HOME_CELL_LINK_FIELDS`)다. 주면 증감 조각의
    `customdata` 끝에도 싣는다 — 값 막대 위에 선 조각을 눌러도 그 막대를 누른 것과 같다.
    """
    numeric_values = [0.0 if pd.isna(cast(Any, value)) else float(value) for value in values]
    if baselines is None:
        numeric_baselines = list(numeric_values)
    else:
        numeric_baselines = [
            numeric_values[index] if pd.isna(cast(Any, base)) else float(base)
            for index, base in enumerate(baselines)
        ]
    notes = list(hover_notes) if hover_notes is not None else [""] * len(numeric_values)

    drawn: list[float] = []
    outline_widths: list[float] = []
    delta_positions: list[float] = []
    delta_bases: list[float] = []
    delta_heights: list[float] = []
    delta_colors: list[str] = []
    delta_notes: list[str] = []
    delta_links: list[list[object]] = []
    grew_positions: list[float] = []
    grew_heights: list[float] = []
    adjusted: list[bool] = []
    for index, value in enumerate(numeric_values):
        baseline = numeric_baselines[index]
        grew = baseline < value
        drawn.append(min(baseline, value))
        outline_widths.append(0.0 if grew else outline_width)
        adjusted.append(baseline != value)
        if baseline != value:
            delta_positions.append(positions[index])
            delta_bases.append(min(baseline, value))
            delta_heights.append(abs(value - baseline))
            delta_colors.append(tokens.DELTA_AREA_INCREASE if grew else tokens.DELTA_AREA_DECREASE)
            delta_notes.append(notes[index] if index < len(notes) else "")
            delta_links.append(list(links[index]) if links is not None else [])
        if grew:
            grew_positions.append(positions[index])
            grew_heights.append(value)

    traces: list[go.Bar] = []
    if delta_positions:
        traces.append(
            go.Bar(
                x=delta_positions,
                y=delta_heights,
                base=delta_bases,
                width=width,
                marker={"color": delta_colors, "line": {"width": 0}},
                customdata=[
                    [note, *link] for note, link in zip(delta_notes, delta_links, strict=True)
                ],
                hovertemplate="%{customdata[0]}<extra></extra>",
                showlegend=False,
            )
        )
    if grew_positions:
        traces.append(
            go.Bar(
                x=grew_positions,
                y=grew_heights,
                width=width,
                marker={
                    "color": tokens.TRANSPARENT,
                    "line": {"color": tokens.LINE, "width": outline_width},
                },
                hoverinfo="skip",
                showlegend=False,
            )
        )
    return ExecutionDeltaBars(
        drawn=drawn, outline_widths=outline_widths, traces=traces, adjusted=adjusted
    )


def value_bar_traces(
    *,
    name: str,
    adjusted: Sequence[bool],
    corner_radius: float,
    x: Sequence[float],
    y: Sequence[float],
    customdata: pd.DataFrame,
    colors: Sequence[str],
    line_widths: Sequence[float] | float,
    text: Sequence[str] | None = None,
    showlegend: bool | None = None,
    **common: Any,
) -> list[go.Bar]:
    """값 막대를 **머리가 둥근 달**과 **실행 조정한 달(네모 머리)** 로 가른다.

    반경은 trace 마다 스칼라로만 먹는다 — plotly.js 는 점마다 다른 반경 배열을 조용히 버리고
    직각으로 그린다. 조정한 달은 값 막대 위에 증감 조각과 결과 윤곽이 서는데, overlay 에서
    값 막대 윗끝이 결과 윤곽보다 반경만큼 낮지 않으면 둥근 모서리가 파여 보인다(통합 실측:
    LOB |증감| < 8px, Top5 < 3px). 그 달의 머리는 증감 조각이 맡으므로 값 막대는 네모로 둔다.

    조정이 한 건도 없으면 trace 는 **하나**다. 그래서 조정 0건의 Figure 는 조정 전과 같다.
    둘로 가를 때는 점마다 딸린 배열(customdata·text·색·테두리 굵기)을 같이 가르고, 둘째
    trace 는 범례에 따로 서지 않게 같은 `legendgroup` 으로 묶는다.
    """
    groups: list[tuple[bool | None, float]] = (
        [(False, corner_radius), (True, 0)] if any(adjusted) else [(None, corner_radius)]
    )
    # 자리로 고른다. pandas Series 가 섞여 들어와도 색인이 아니라 차례로 집도록 먼저 목록으로 편다.
    columns: dict[str, list[Any]] = {"x": list(x), "y": list(y), "color": list(colors)}
    if text is not None:
        columns["text"] = list(text)
    if not isinstance(line_widths, (int, float)):
        columns["line_width"] = list(line_widths)
    traces: list[go.Bar] = []
    for wanted, radius in groups:
        keep = [
            index
            for index in range(len(columns["x"]))
            if wanted is None or bool(adjusted[index]) == wanted
        ]
        if not keep:
            continue
        chosen = {key: [values[index] for index in keep] for key, values in columns.items()}
        widths = chosen.get("line_width", line_widths)
        extra: dict[str, Any] = {}
        if "text" in chosen:
            extra["text"] = chosen["text"]
        second = wanted is True
        if second:
            extra["showlegend"] = False
        elif showlegend is not None:
            extra["showlegend"] = showlegend
        traces.append(
            go.Bar(
                name=name,
                legendgroup=name,
                x=chosen["x"],
                y=chosen["y"],
                customdata=customdata.iloc[keep],
                marker={
                    "color": chosen["color"],
                    "line": {"color": tokens.LINE, "width": widths},
                    "cornerradius": radius,
                },
                **extra,
                **common,
            )
        )
    return traces


def _execution_series(frame: pd.DataFrame, column: str) -> pd.Series | None:
    """있을 때만 돌려준다. Figure 는 조정 컬럼 없이도 그려져야 한다."""
    return frame[column] if column in frame.columns else None


def _banded_rate_heights(
    monthly_top5: pd.DataFrame,
    rate_column: str,
    band: tuple[float, float],
) -> list[float]:
    """막대 높이. **밴드로 자른 확보율 그 자체**이고 다른 것을 곱하지 않는다.

    예전에는 `부하량 × 확보율`(= B/N Capa)을 높이로 썼다. "한 달 안에서는 부하량이 같으니
    높이가 곧 확보율에 비례한다" 는 전제였는데, Top5 는 한 달에 **서로 다른 공정 다섯 줄**
    이라 부하량이 제각각이다. 그래서 같은 확보율도 부하량이 크면 긴 막대가 됐고, 밴드가
    막대 길이를 묶지 못했다.

    지금은 확보율만 쓴다. 그래서 **확보율이 같으면 어느 달의 어느 공정이든 막대가 같은
    길이**다 — 180% 공정은 그 달의 LOB B/N 확보율이 100% 든 150% 든 같은 높이에 선다.
    축 위끝도 데이터 최대가 아니라 밴드 상한이라, 다시 그려도 같은 확보율은 같은 자리다.

    hover 의 Capa 숫자는 여전히 자르지 않은 실제 값이다. 자르는 것은 막대 길이뿐이다.
    """
    rates = pd.to_numeric(monthly_top5[rate_column], errors="coerce")
    return [0.0 if pd.isna(rate) else clamp_rate(float(rate), band) for rate in rates]


def _contiguous_segments(indices: Sequence[int]) -> list[tuple[int, int]]:
    """이어진 정수를 `(시작, 끝)` 구간으로 접는다. 끝은 포함이다.

    연간 Total 열이 월 사이에 끼면 월 축이 끊긴다. 그 끊긴 자리를 건너뛰고 선을 그으려면
    구간 목록이 필요하다.
    """
    segments: list[tuple[int, int]] = []
    for index in indices:
        if segments and index == segments[-1][1] + 1:
            segments[-1] = (segments[-1][0], index)
        else:
            segments.append((index, index))
    return segments


def _threshold_runs(
    segments: Sequence[tuple[int, int]], values: Sequence[float]
) -> list[tuple[int, int, float]]:
    """이어진 월 구간을 다시 **같은 기준값이 이어지는** 구간으로 쪼갠다. 끝은 포함이다.

    `values[i]` 는 월 축 i 번째 칸의 실효 기준이다. 월별 예외가 없으면 구간마다 값이 하나라
    입력 구간이 그대로 나온다 — 기준선 도형 수가 예전과 같다.
    """
    runs: list[tuple[int, int, float]] = []
    for start, end in segments:
        run_start = start
        for index in range(start + 1, end + 1):
            if values[index] != values[index - 1]:
                runs.append((run_start, index - 1, values[index - 1]))
                run_start = index
        runs.append((run_start, end, values[end]))
    return runs


def _aligned_by_label(frame: pd.DataFrame | None, month_labels: list[str]) -> pd.DataFrame | None:
    """월 축 라벨 차례로 프레임을 맞춘다. 축에 없는 칸은 결측이 된다."""
    if frame is None or "년월" not in frame.columns:
        return None
    return frame.set_index(frame["년월"].astype("string")).reindex(month_labels)


def _axis_series(frame: pd.DataFrame | None, column: str) -> list[float | None]:
    """칸마다 값 하나. 결측은 `None` 이라 Plotly 가 선을 끊는다."""
    if frame is None or column not in frame.columns:
        return []
    return [None if pd.isna(value) else float(value) for value in frame[column]]


def _axis_values(
    frame: pd.DataFrame,
    month_labels: list[str],
    totals: Mapping[str, Mapping[str, float]],
    column: str,
    number_format: str,
    *,
    scale: float = 1.0,
) -> list[str]:
    """표 한 행의 칸 글자. 연간 Total 칸은 미리 더해 둔 값에서 꺼낸다."""
    values = frame[column] if column in frame.columns else pd.Series(dtype="float64")
    rendered: list[str] = []
    for label, value in zip(month_labels, values, strict=True):
        total = totals.get(label, {}).get(column)
        amount = total if total is not None else value
        rendered.append("" if pd.isna(amount) else number_format.format(float(amount) / scale))
    return rendered


def bottleneck_rate_deltas(
    bottleneck_capacity: pd.DataFrame,
    baseline: pd.DataFrame | None,
) -> list[str]:
    """B/N 막대 확보율 위에 얹는 선행 B/O 증감 글(「+3%」) — 막대마다, 없으면 빈 글. 선행 전 기준이
    없으면 모두 빈 글이다(HOME 요약 엑셀도 이 글을 읽는다)."""
    rates = pd.to_numeric(bottleneck_capacity["확보율"], errors="coerce")
    if baseline is None or "확보율" not in baseline.columns:
        return [""] * len(rates)
    base_rates = pd.to_numeric(
        bottleneck_capacity[["생산계획년월"]].merge(
            baseline[["생산계획년월", "확보율"]], on="생산계획년월", how="left"
        )["확보율"],
        errors="coerce",
    )
    deltas: list[str] = []
    for rate, base_rate in zip(rates, base_rates, strict=True):
        difference = rate - base_rate if pd.notna(rate) and pd.notna(base_rate) else float("nan")
        if pd.isna(difference) or abs(difference) < GAP_EPSILON:
            deltas.append("")
            continue
        deltas.append(f"{difference * 100:+.0f}%")
    return deltas


def _bottleneck_rate_labels(
    bottleneck_capacity: pd.DataFrame,
    baseline: pd.DataFrame | None,
) -> list[str]:
    """막대 안 확보율 글자. 선행 전 기준이 있으면 그 위에 증감을 작게
    얹는다(`bottleneck_rate_deltas`).

    `texttemplate` 대신 칸마다 문자열을 만든다 — 한 trace 안에서 어떤 칸만 두 줄이 되고
    글자 크기도 달라야 하는데 서식 문자열 하나로는 그렇게 나눌 수 없다.

    증감은 값과 같은 글자색이다. 증감색(`DELTA_*`)은 칸 면 위에서 맞춘 색이라 상태색 막대 위에서는
    12px 기준 4.5:1 에 못 미쳐 묻힌다 — 방향은 부호가 말한다.
    """
    rates = pd.to_numeric(bottleneck_capacity["확보율"], errors="coerce")
    labels: list[str] = []
    for rate, delta in zip(
        rates, bottleneck_rate_deltas(bottleneck_capacity, baseline), strict=True
    ):
        if pd.isna(rate):
            labels.append("")
            continue
        body = _bar_rate_text(rate)
        labels.append(f"{delta}<br>{body}" if delta else body)
    return labels


def _bar_rate_label(rate: float) -> str:
    """Top5 막대 위에 세우는 확보율 글자. 축 여유를 재는 쪽과 **같은 함수**를 본다.

    두 곳이 따로 서식을 적으면 글자 수가 갈라져 비워 둔 자리 밖으로 라벨이 나간다.
    """
    if pd.isna(rate):
        return ""
    return f"{rate:.0%}"


def _bar_rate_text(rate: float) -> str:
    """막대 안 확보율 한 줄.

    trace 의 글자 크기는 증감 크기로 낮추고 값만 span 으로 키운다. Plotly 는 `<br>` 줄
    간격을 **요소의 글자 크기**로 정하므로, 값 크기를 그대로 두면 증감이 값에서 한 줄
    높이(약 29px)만큼 떨어져 따로 노는 글자로 읽힌다.
    """
    if pd.isna(rate):
        return ""
    return f'<span style="font-size:{LOB_BAR_LABEL_FONT_SIZE_PX}px"><b>{rate:.0%}</b></span>'


def _link_columns(frame: pd.DataFrame, past_month_labels: Collection[str] | None) -> pd.DataFrame:
    """막대마다 공정 Capa 상세 이동 정보(`HOME_CELL_LINK_FIELDS` 차례, 행 색인은 `frame` 그대로).

    값 막대의 `customdata` **끝**에 붙여 히트맵·상세 B/N 칸과 같은 콜백이 읽는다(2026-10-18 사용자
    요청 — 생산계획 LOB 의 B/N 막대·B/N Top 5 막대도 누르면 그 공정·그 달로 상세가 열린다). 과거
    실적 달은 그 화면의 달 축에 없고, B/N 공정이 없는 달(빈 막대)은 갈 곳이 없어 비운다 — 콜백이
    무시한다.
    """
    past = set(past_month_labels or ())
    rows = [
        home_cell_link_values(
            process=row["공정"],
            month=row["생산계획년월"],
            displayed_rate=row["확보율"],
            available=row.get("가용대수"),
            required=row.get("소요대수"),
            execution_delta=row.get("확보율 증감"),
            linked=bool(pd.notna(row["공정"])) and str(row["년월"]) not in past,
        )
        for _, row in frame.iterrows()
    ]
    return pd.DataFrame(rows, columns=list(HOME_CELL_LINK_FIELDS), index=frame.index)


class LobTableTexts(NamedTuple):
    """표 세 줄의 칸 글(월 축 차례)과 값 위(선행 B/O 증감) · 아래(비교 GAP) 증감 글 — 증감이 하나도
    없는 줄은 None. 그림과 HOME 요약 엑셀이 같은 글을 쓴다."""

    density: list[str]
    wafer_plan: list[str]
    wafer_capa: list[str]
    density_advance: list[str] | None
    wafer_plan_advance: list[str] | None
    density_comparison: list[str] | None
    wafer_plan_comparison: list[str] | None


def lob_table_texts(
    lob_summary: pd.DataFrame,
    month_labels: list[str],
    *,
    year_totals: Mapping[str, Mapping[str, float]] | None = None,
    baseline_lob_summary: pd.DataFrame | None = None,
    comparison_density: pd.DataFrame | None = None,
    comparison_wafer: pd.DataFrame | None = None,
    comparison_percent: bool = False,
) -> LobTableTexts:
    """`Capa LOB 현황` 표 세 줄(Density · Wafer 계획 · Wafer Capa)의 칸 글과 증감 글.

    월 축의 근거는 `month_labels` 하나뿐이라 라벨로 맞춘다 — 연간 Total 칸은 미리 더해 둔 값
    (`year_totals`)에서 꺼내고, 증감은 결측이라 자연히 빈다(합계 칸에 전월 대비를 적을 자리는
    없다). Wafer Capa 는 연간 Total 을 적지 않는다 — 월별 Capa 의 단순 합은 연간 Capa 가 아니다.
    """
    if comparison_percent:
        # 「% 차이」 보기(개편 home-diff-view (나) — React 판 서버만 켬): 값 아래 글만
        # (현재 ÷ 비교 − 1) × 100 으로 바꾸고 나머지 글은 같은 함수 그대로다. 기준은 증감과 같은
        # 선행 전 값이다.
        texts = lob_table_texts(
            lob_summary,
            month_labels,
            year_totals=year_totals,
            baseline_lob_summary=baseline_lob_summary,
            comparison_density=comparison_density,
            comparison_wafer=comparison_wafer,
        )
        percent_summary = _aligned_by_label(baseline_lob_summary, month_labels)
        if percent_summary is None:
            percent_summary = _aligned_by_label(lob_summary, month_labels)
        assert percent_summary is not None
        return texts._replace(
            density_comparison=plan_gap_texts(
                percent_summary,
                _aligned_by_label(comparison_density, month_labels),
                "부하량",
                DENSITY_GAP_FORMAT,
                percent=True,
            ),
            wafer_plan_comparison=plan_gap_texts(
                percent_summary,
                _aligned_by_label(comparison_wafer, month_labels),
                "Wafer 부하량",
                WAFER_GAP_FORMAT,
                percent=True,
            ),
        )
    if "년월" not in lob_summary.columns:
        raise ValueError("LOB 요약에 월 축을 맞출 `년월` 컬럼이 없습니다.")
    totals = dict(year_totals or {})
    aligned_summary = _aligned_by_label(lob_summary, month_labels)
    aligned_baseline = _aligned_by_label(baseline_lob_summary, month_labels)
    assert aligned_summary is not None
    # GAP 은 **원 데이터끼리의** 차이다. 선행을 켜면 `aligned_summary` 는 이미 선행이 반영된
    # 값이라 그대로 빼면 비교 시나리오와의 차이에 내가 넣은 선행 B/O 가 섞인다. 비교
    # 시나리오 쪽에는 선행이 반영되지 않으므로(선행은 이 화면에만 얹는 공용 설정이다)
    # 기준을 선행 전 값으로 맞춘다. 선행이 꺼져 있으면 둘이 같은 프레임이다.
    raw_summary = aligned_baseline if aligned_baseline is not None else aligned_summary
    aligned_comparison_density = _aligned_by_label(comparison_density, month_labels)
    aligned_comparison_wafer = _aligned_by_label(comparison_wafer, month_labels)
    return LobTableTexts(
        density=_axis_values(aligned_summary, month_labels, totals, "부하량", DENSITY_TEXT_FORMAT),
        wafer_plan=_axis_values(
            aligned_summary,
            month_labels,
            totals,
            "Wafer 부하량",
            WAFER_TEXT_FORMAT,
            scale=WAFER_TEXT_SCALE,
        ),
        wafer_capa=_axis_values(
            aligned_summary,
            month_labels,
            {},
            "Wafer Capa",
            WAFER_TEXT_FORMAT,
            scale=WAFER_TEXT_SCALE,
        ),
        density_advance=plan_gap_texts(
            aligned_summary, aligned_baseline, "부하량", DENSITY_GAP_FORMAT
        ),
        wafer_plan_advance=plan_gap_texts(
            aligned_summary,
            aligned_baseline,
            "Wafer 부하량",
            WAFER_GAP_FORMAT,
            scale=WAFER_GAP_SCALE,
        ),
        density_comparison=plan_gap_texts(
            raw_summary, aligned_comparison_density, "부하량", DENSITY_GAP_FORMAT
        ),
        wafer_plan_comparison=plan_gap_texts(
            raw_summary,
            aligned_comparison_wafer,
            "Wafer 부하량",
            WAFER_GAP_FORMAT,
            scale=WAFER_GAP_SCALE,
        ),
    )


def build_lob_summary_figures(
    *,
    monthly_density: pd.DataFrame,
    monthly_top5: pd.DataFrame,
    bottleneck_capacity: pd.DataFrame,
    lob_summary: pd.DataFrame,
    month_labels: list[str],
    thresholds: SecurementThresholds,
    process_labels: ProcessLabels | None = None,
    baseline_lob_summary: pd.DataFrame | None = None,
    comparison_density: pd.DataFrame | None = None,
    comparison_wafer: pd.DataFrame | None = None,
    year_totals: Mapping[str, Mapping[str, float]] | None = None,
    top5_rate_band: tuple[float, float] = (DEFAULT_TOP5_MIN_RATE, DEFAULT_TOP5_MAX_RATE),
    past_month_labels: Collection[str] | None = None,
    product_share_cells: Mapping[str, ProductShareCell] | None = None,
    product_share_basis: str = PRODUCT_SHARE_BASIS_WAFER,
    advance_shipment_notes: Sequence[tuple[str, str]] | None = None,
    comparison_percent: bool = False,
    top5_horizontal: bool = False,
) -> tuple[go.Figure, go.Figure]:
    """생산계획·Wafer Capa·Bottleneck·제품별 비중 요약 Figure 한 쌍을 만든다.

    `process_labels` 는 **화면 문자열에만** 쓴다. 프레임의 `공정` 값은 그대로 두므로
    월 위치 계산과 확보율 색 판정은 원본을 본다.

    `thresholds` 는 공용 판정 기준이다. 막대 색과 Top 5 기준선은 **그 달의 실효 기준**을
    쓴다 — 월별 예외가 없으면 모든 달이 기본값이라 예전 한 짝 기준과 같은 그림이다.

    `baseline_lob_summary` 는 선행 B/O 반영 **전**의 같은 요약이다. 주면 Density·Wafer 계획
    칸에 증감을 값 **위**에 작게 얹고 생산계획 LOB 에 기존 계획을 점선으로 함께 그린다.
    Wafer Capa 는 선행이 바꾸지 않으므로(`dashboard._capacity_rate` — B/N 이 바뀐 달만 새 공정 값)
    증감을 적지 않는다.

    `advance_shipment_notes` 는 월 축 칸마다 `(글자, hover)` 인 선행 입고 실적이다
    (`services/advance_shipment.advance_shipment_notes`). 주면 Density 칸 **오른쪽 끝, 값과 같은
    높이**에 적는다(값이 길면 겹칠 수 있음 — 2026-10-07 사용자 결정). 값·증감 자리는 그대로다.
    계산에는 들어가지 않는 표시값이다.

    `comparison_density`·`comparison_wafer` 는 비교 시나리오의 같은 월별 표다. 주면 값
    **아래**에 증감을 적는다. 위아래를 나눠 둔 것은 한 칸에 둘이 함께 붙을 수 있어서다.

    `product_share_cells` 는 월 축 라벨 → 도넛 칸이다(`services/product_share`). 행 자체는
    늘 있고, 칸이 없는 라벨은 비워 둔다. `product_share_basis` 는 구분 칸에 적는 단위다.
    """
    if top5_horizontal:
        # B/N Top 5 눕힌 막대 목록(개편 views-33 — React 판 서버만 켬): 세운 막대 없이 같은 그림을
        # 짓고(Top 5 칸은 빈 채) 그 칸에 순위 줄을 얹는다. 라벨 칸 그림 · 칸 높이는 그대로다.
        label_figure, month_figure = build_lob_summary_figures(
            monthly_density=monthly_density,
            monthly_top5=monthly_top5.iloc[0:0],
            bottleneck_capacity=bottleneck_capacity,
            lob_summary=lob_summary,
            month_labels=month_labels,
            thresholds=thresholds,
            process_labels=process_labels,
            baseline_lob_summary=baseline_lob_summary,
            comparison_density=comparison_density,
            comparison_wafer=comparison_wafer,
            year_totals=year_totals,
            top5_rate_band=top5_rate_band,
            past_month_labels=past_month_labels,
            product_share_cells=product_share_cells,
            product_share_basis=product_share_basis,
            advance_shipment_notes=advance_shipment_notes,
            comparison_percent=comparison_percent,
        )
        if not monthly_top5.empty:
            # 라벨 칸 그림의 Top 5 축 범위는 세운 판과 같은 값으로 둔다(라벨 칸은 바뀌지 않는다).
            headroom_px = top5_axis_headroom_px(
                max((len(_bar_rate_label(rate)) for rate in monthly_top5["확보율"]), default=0)
            )
            label_figure.update_yaxes(
                range=[
                    0,
                    top5_rate_band[1] / (1 - min(headroom_px / LOB_TOP5_HEIGHT_PX, 0.5)),
                ],
                row=3,
                col=1,
            )
        add_horizontal_top5(
            month_figure,
            monthly_top5=monthly_top5,
            lob_summary=lob_summary,
            month_labels=month_labels,
            thresholds=thresholds,
            process_labels=process_labels,
            top5_rate_band=top5_rate_band,
            past_month_labels=past_month_labels,
        )
        return label_figure, month_figure
    labels = process_labels or ProcessLabels()
    totals = dict(year_totals or {})
    # 월 축의 근거는 `month_labels` 하나뿐이다. 연간 Total 칸이 끼면 프레임의 행 수와 칸
    # 수가 더는 같지 않으므로 라벨로 맞춘다. 맞추고 나면 Total 칸은 결측이라 증감도
    # 자연히 비고, 그것이 맞다 — 합계 칸에 전월 대비를 적을 자리는 없다.
    aligned_summary = _aligned_by_label(lob_summary, month_labels)
    aligned_baseline = _aligned_by_label(baseline_lob_summary, month_labels)
    texts = lob_table_texts(
        lob_summary,
        month_labels,
        year_totals=totals,
        baseline_lob_summary=baseline_lob_summary,
        comparison_density=comparison_density,
        comparison_wafer=comparison_wafer,
        comparison_percent=comparison_percent,
    )
    assert aligned_summary is not None
    month_positions = list(range(len(month_labels)))
    month_position_by_value = {
        int(month): index
        for index, month in enumerate(aligned_summary["생산계획년월"])
        if pd.notna(month)
    }
    value_fills = [_month_surface(label, totals, past_month_labels) for label in month_labels]
    # 넷째 줄은 축이 없는 자리다. 위쪽은 B/N Top 5 공정명이 드리우는 띠, 아래쪽은 도넛
    # 행이다. 도넛은 축이 아니라 paper 좌표의 `domain` 으로 놓으므로 이 줄은 자리만 잡는다.
    subplot_options = {
        "rows": 4,
        "cols": 1,
        "specs": [[{"type": "table"}], [{"type": "xy"}], [{"type": "xy"}], [None]],
        "shared_xaxes": False,
        "vertical_spacing": 0,
        "row_heights": [
            LOB_TABLE_HEIGHT_PX,
            LOB_CHART_HEIGHT_PX,
            LOB_TOP5_HEIGHT_PX,
            LOB_TOP5_LABEL_ZONE_PX + LOB_PRODUCT_SHARE_ROW_HEIGHT_PX,
        ],
    }
    label_figure = make_subplots(**subplot_options)
    month_figure = make_subplots(**subplot_options)
    label_table_rows = (
        ("구분", tokens.HEADER_BACKGROUND, 21, True),
        ("Density (억Gb)", tokens.SURFACE_CLASSIFICATION, 20, True),
        ("Wafer 계획", tokens.SURFACE_CLASSIFICATION, 20, True),
        ("Wafer Capa", tokens.SURFACE_CLASSIFICATION, 20, True),
    )
    month_table_rows = (
        (
            [f"{month}" for month in month_labels],
            tokens.HEADER_BACKGROUND,
            21,
            True,
            None,
            None,
            None,
        ),
        (
            texts.density,
            value_fills,
            LOB_VALUE_FONT_SIZE_PX,
            False,
            texts.density_advance,
            texts.density_comparison,
            advance_shipment_notes,
        ),
        (
            texts.wafer_plan,
            value_fills,
            LOB_VALUE_FONT_SIZE_PX,
            False,
            texts.wafer_plan_advance,
            texts.wafer_plan_comparison,
            None,
        ),
        (
            texts.wafer_capa,
            value_fills,
            20,
            False,
            None,
            None,
            None,
        ),
    )
    lob_chart_domain = cast(Any, month_figure.layout.yaxis).domain
    full_table_domain = (float(lob_chart_domain[1]), 1.0)
    lob_table_domains = fixed_row_domains(
        float(full_table_domain[0]),
        float(full_table_domain[1]),
        LOB_TABLE_ROW_HEIGHTS_PX,
    )
    for row_domain, (value, fill_color, font_size, bold) in zip(
        lob_table_domains,
        label_table_rows,
        strict=True,
    ):
        add_fixed_table_row(
            label_figure,
            domain=row_domain,
            values=[value],
            fill_color=fill_color,
            font_size=font_size,
            bold=bold,
        )
    # 라벨 칸과 이름을 나눈다. 월 칸은 연간 Total 만 달리 칠하려고 칸별 면색 목록을 받는데,
    # 같은 이름을 쓰면 검사기가 라벨 칸의 단일 색 타입으로 고정한다.
    for row_domain, (
        month_values,
        month_fill,
        month_font_size,
        month_bold,
        gaps,
        lower_gaps,
        corner_notes,
    ) in zip(lob_table_domains, month_table_rows, strict=True):
        add_fixed_table_row(
            month_figure,
            domain=row_domain,
            values=month_values,
            fill_color=month_fill,
            font_size=month_font_size,
            bold=month_bold,
            gaps=gaps,
            lower_gaps=lower_gaps,
            corner_notes=corner_notes,
        )
    bottleneck_links = _link_columns(bottleneck_capacity, past_month_labels)
    # Density 꺾은선 점은 그 달 B/N 막대와 같은 이동 정보를 싣는다. 점이 막대보다 먼저 잡혀
    # (Plotly 는 막대 같은 면보다 점을 앞세운다) 막대 윗부분을 눌러도 꺾은선 점이 골라지기
    # 때문이다 — 어디를 눌러도 그 달 B/N 공정이 열린다. 연간 Total·과거 실적·B/N 없는 달은 비운다.
    blank_link = [None] * len(HOME_CELL_LINK_FIELDS)
    link_by_label = dict(
        zip(
            bottleneck_capacity["년월"].astype(str),
            bottleneck_links.to_numpy(dtype=object).tolist(),
            strict=True,
        )
    )
    month_links = [[label, *link_by_label.get(label, blank_link)] for label in month_labels]
    if bottleneck_capacity["B/N Capa"].notna().any():
        bottleneck_positions = [
            month_position_by_value[month] for month in bottleneck_capacity["생산계획년월"]
        ]
        # 순위 재배치 뒤의 **최종 B/N 공정** 기준으로 증감을 그린다. `기준 B/N Capa` 는
        # 같은 공정의 조정 전 Capa 이고, 서비스가 부하량 × 기준 확보율로 미리 만든다.
        bottleneck_delta = build_execution_delta_bars(
            positions=bottleneck_positions,
            values=bottleneck_capacity["B/N Capa"].tolist(),
            baselines=(
                series.tolist()
                if (series := _execution_series(bottleneck_capacity, "기준 B/N Capa")) is not None
                else None
            ),
            hover_notes=[
                _execution_delta_note(delta, note)
                for delta, note in zip(
                    bottleneck_capacity.get(
                        "확보율 증감", pd.Series(0.0, index=bottleneck_capacity.index)
                    ),
                    bottleneck_capacity.get(
                        "실행 비고", pd.Series("", index=bottleneck_capacity.index)
                    ),
                    strict=True,
                )
            ],
            width=LOB_BAR_WIDTH,
            outline_width=LOB_BAR_OUTLINE_WIDTH_PX,
            links=bottleneck_links.to_numpy(dtype=object).tolist(),
        )
        # 값 막대의 머리를 둥글린다(굵기 70px — 넓음 등급). 실행 조정한 달은 네모로 남는다.
        for value_trace in value_bar_traces(
            name="B/N 공정",
            adjusted=bottleneck_delta.adjusted,
            corner_radius=tokens.BAR_CORNER_RADIUS_WIDE_PX,
            x=bottleneck_positions,
            y=bottleneck_delta.drawn,
            # B/N 이 없는 달도 높이 0 인 점으로 남으므로 공정 칸의 결측은 빈 글자로 채워 넘긴다 —
            # 그대로 넘기면 표시명 매핑이 `<NA>` 글자로 바꾼다.
            customdata=pd.concat(
                [
                    bottleneck_capacity[["년월", "확보율"]].assign(
                        공정=labels.series(bottleneck_capacity["공정"].fillna(""))
                    ),
                    bottleneck_links,
                ],
                axis=1,
            ),
            colors=[
                _capacity_color(rate, thresholds=thresholds, month=int(month))
                for rate, month in zip(
                    bottleneck_capacity["확보율"],
                    bottleneck_capacity["생산계획년월"],
                    strict=True,
                )
            ],
            # 조정이 없으면 굵기가 모두 같다. 그때는 스칼라로 남겨 Figure 규격이 조정 전과
            # 다르지 않게 한다.
            line_widths=(
                bottleneck_delta.outline_widths
                if bottleneck_delta.traces
                else LOB_BAR_OUTLINE_WIDTH_PX
            ),
            text=_bottleneck_rate_labels(bottleneck_capacity, baseline_lob_summary),
            width=LOB_BAR_WIDTH,
            textposition="inside",
            insidetextanchor="start",
            # 값은 `_bar_rate_text` 가 span 으로 키운다. 여기 크기는 줄 간격을 정한다.
            textfont={
                "color": tokens.TEXT,
                "size": tokens.DELTA_FONT_SIZE_PX,
                "family": tokens.FONT_FAMILY_NUMERIC,
            },
            hovertemplate=(
                "%{customdata[0]} · B/N %{customdata[2]}"
                f"<br>Capa %{{y:{CAPA_HOVER_SPEC}}} 억Gb"
                "<br>확보율 %{customdata[1]:.1%}<extra></extra>"
            ),
        ):
            month_figure.add_trace(value_trace, row=2, col=1)
        for delta_trace in bottleneck_delta.traces:
            month_figure.add_trace(delta_trace, row=2, col=1)
    if baseline_lob_summary is not None:
        # 기존 계획은 비교용이라 표식과 라벨을 지운다. 두 줄 모두 값을 적으면 숫자가
        # 겹쳐 어느 쪽이 지금 기준인지 읽히지 않는다.
        month_figure.add_trace(
            go.Scatter(
                name="Density (선행 B/O 전)",
                x=month_positions,
                y=_axis_series(aligned_baseline, "부하량"),
                customdata=month_links,
                mode="lines",
                line={"color": tokens.TEXT_MUTED, "width": 2, "dash": "dot"},
                cliponaxis=False,
                hovertemplate="%{customdata[0]} · 선행 B/O 전<br>%{y:,.2f} 억Gb<extra></extra>",
            ),
            row=2,
            col=1,
        )
    month_figure.add_trace(
        go.Scatter(
            name="Density",
            x=month_positions,
            # 연간 Total 칸에서는 선을 끊는다. 합계 칸을 가로지르면 그 값이 그 달의 계획인
            # 것처럼 읽힌다.
            y=_axis_series(aligned_summary, "부하량"),
            customdata=month_links,
            mode="lines+markers+text",
            text=_axis_series(aligned_summary, "부하량"),
            texttemplate="<b>%{text:,.2f}</b>",
            textposition="top center",
            textfont={"size": 20, "color": tokens.TEXT, "family": tokens.FONT_FAMILY_NUMERIC},
            line={"color": tokens.LINE, "width": 3},
            marker={
                "color": tokens.SURFACE,
                "size": 8,
                "line": {"color": tokens.LINE, "width": 2.0},
            },
            cliponaxis=False,
            hovertemplate="%{customdata[0]}<br>%{y:,.2f} 억Gb<extra></extra>",
        ),
        row=2,
        col=1,
    )
    top5_annotations: list[dict[str, Any]] = []
    if not monthly_top5.empty:
        # 막대 높이는 **밴드로 자른 확보율**이다. 부하량을 곱하지 않으므로 확보율이 같으면
        # 달과 공정이 달라도 길이가 같다. hover 의 Capa 숫자는 자르지 않은 실제 값 그대로다.
        top5_bar_values = _banded_rate_heights(monthly_top5, "확보율", top5_rate_band)
        top5_baseline_values = (
            _banded_rate_heights(monthly_top5, "기준 확보율", top5_rate_band)
            if "기준 확보율" in monthly_top5.columns
            else None
        )
        # 축 위쪽은 라벨이 먹는 픽셀만큼만 비운다. 나머지는 막대가 쓴다 — 확보율 구간을
        # 잘라 여러 달이 같은 높이에 서면 그 위로 쓰지 않는 띠가 그대로 드러난다.
        #
        # 자리는 **그 화면에서 가장 긴 라벨**이 정한다. 라벨은 밴드로 자르기 전의 원
        # 확보율이라 상한을 200% 로 두어도 `1250%` 가 뜰 수 있고, 네 글자를 가정하면 그
        # 순간 라벨이 행 밖으로 나가 위 구획을 침범한다.
        top5_headroom_px = top5_axis_headroom_px(
            max((len(_bar_rate_label(rate)) for rate in monthly_top5["확보율"]), default=0)
        )
        top5_headroom = min(top5_headroom_px / LOB_TOP5_HEIGHT_PX, 0.5)
        # 축 위끝은 **밴드 상한**이다. 데이터 최대로 잡으면 같은 확보율이 다시 그릴 때마다
        # 다른 높이에 서서, 막대 길이를 밴드에 묶은 뜻이 없어진다.
        top5_axis_max = top5_rate_band[1] / (1 - top5_headroom)
        wafer_capa_label_y = top5_axis_max * 0.04
        slot_offsets = {1: -0.36, 2: -0.18, 3: 0.0, 4: 0.18, 5: 0.36}
        top5_positions = [
            month_position_by_value[month] + slot_offsets[int(rank)]
            for month, rank in zip(monthly_top5["생산계획년월"], monthly_top5["순위"], strict=True)
        ]
        top5_links = _link_columns(monthly_top5, past_month_labels)
        # 증감은 **슬롯이 아니라 공정 기준**이다. 순위가 재배치돼 슬롯 3 이 다른 공정이
        # 되어도, 그 자리에 선 공정의 조정 전·후를 그린다.
        top5_delta = build_execution_delta_bars(
            positions=top5_positions,
            values=top5_bar_values,
            baselines=top5_baseline_values,
            hover_notes=[
                _execution_delta_note(delta, note)
                for delta, note in zip(
                    monthly_top5.get("확보율 증감", pd.Series(0.0, index=monthly_top5.index)),
                    monthly_top5.get("실행 비고", pd.Series("", index=monthly_top5.index)),
                    strict=True,
                )
            ],
            width=TOP5_BAR_WIDTH,
            outline_width=TOP5_BAR_OUTLINE_WIDTH_PX,
            links=top5_links.to_numpy(dtype=object).tolist(),
        )
        # 머리를 둥글린다. 막대가 15px 로 가늘어 좁음 등급(3px)이다 — 넓음 반경이면 머리 전체가
        # 반원이 된다. 밴드 상한에서 잘린 막대도 같은 머리다(3px 라 「잘렸다」는 모양은 거의
        # 같다). 실행 조정한 달은 네모로 남는다.
        for value_trace in value_bar_traces(
            name="B/N Capa Top 5",
            adjusted=top5_delta.adjusted,
            corner_radius=tokens.BAR_CORNER_RADIUS_NARROW_PX,
            x=top5_positions,
            y=top5_delta.drawn,
            # 막대 길이는 잘렸어도 hover 숫자는 실제 Capa 다. `%{y}` 를 쓰면 잘린
            # 값이 그대로 뜬다.
            customdata=pd.concat(
                [
                    monthly_top5[["년월", "공정", "확보율", "Wafer Capa", "B/N Capa"]].assign(
                        공정=labels.series(monthly_top5["공정"])
                    ),
                    top5_links,
                ],
                axis=1,
            ),
            colors=[
                _capacity_color(rate, thresholds=thresholds, month=int(month))
                for rate, month in zip(
                    monthly_top5["확보율"], monthly_top5["생산계획년월"], strict=True
                )
            ],
            line_widths=(
                top5_delta.outline_widths if top5_delta.traces else TOP5_BAR_OUTLINE_WIDTH_PX
            ),
            width=TOP5_BAR_WIDTH,
            hovertemplate=(
                "%{customdata[0]} · %{customdata[1]}"
                f"<br>Capa %{{customdata[4]:{CAPA_HOVER_SPEC}}} 억Gb"
                "<br>확보율 %{customdata[2]:.1%}"
                f"<br>Wafer Capa %{{customdata[3]:{TOP5_WAFER_HOVER_SPEC}}}{TOP5_WAFER_HOVER_UNIT}"
                "<extra></extra>"
            ),
            showlegend=False,
        ):
            month_figure.add_trace(value_trace, row=3, col=1)
        for delta_trace in top5_delta.traces:
            month_figure.add_trace(delta_trace, row=3, col=1)
        # 판정 기준을 선으로 긋는다. 이 축은 **확보율 자체**라(막대 높이 = 자른 확보율)
        # 기준값을 그대로 y 로 쓸 수 있다. 지금까지 이 기준은 오직 막대 **색**으로만
        # 존재해서, 경고색 막대를 보고도 기준에서 얼마나 모자란지 눈으로 못 쟀다.
        #
        # 밴드 밖으로 나가는 기준은 긋지 않는다. Top5 밴드는 사용자가 바꿀 수 있어
        # 기준이 축 위로 올라갈 수 있는데, 그때 선을 축 끝에 붙이면 「기준에 닿았다」로
        # 잘못 읽힌다.
        #
        # 선은 **월 칸 위에만** 긋는다. 연간 Total 열은 확보율을 더하지 않아 비워 둔
        # 칸인데 그 위로 선이 지나가면 합계에도 기준이 있는 것처럼 읽힌다. `add_hline`
        # 은 축 전체를 가로지르므로 쓸 수 없고, 이어진 월 구간마다 선분을 따로 긋는다.
        #
        # 기준은 **달마다** 다를 수 있다(월별 예외). 이어진 월 구간을 다시 「같은 값이 이어지는
        # 구간」으로 나눠 그 높이에 긋는다. 예외가 없으면 값이 하나라 구간이 예전과 같다.
        month_line_segments = _contiguous_segments(
            [index for index, label in enumerate(month_labels) if label not in totals]
        )
        month_by_position = [
            None if pd.isna(month) else int(month) for month in aligned_summary["생산계획년월"]
        ]
        #
        # **`add_shape`·`add_hline` 을 쓰지 않는다.** 그 둘은 `figure.layout.shapes` 에
        # 곧바로 쓰는데, 이 Figure 의 나머지 도형은 전부 `append_layout_items` 누적함에
        # 모였다가 마지막에 `update_layout(shapes=...)` 한 번으로 들어간다. Plotly 의
        # `update_layout` 은 배열을 **갈아끼우지 않고 자리마다 병합**하므로, 먼저 들어가
        # 있던 기준선 N 개가 누적함의 **앞쪽 도형 N 개를 잡아먹는다**. 실제로 표 머리글
        # 면색과 첫 달 값 칸의 면색이 사라져 그 두 칸만 캔버스 색으로 보였다.
        # 같은 누적함에 넣으면 순서도 개수도 어긋나지 않는다.
        threshold_shapes = [
            {
                "type": "line",
                "x0": segment_start - 0.5,
                "x1": segment_end + 0.5,
                "y0": threshold,
                "y1": threshold,
                "xref": "x2",
                "yref": "y2",
                "line": {"color": tokens.LINE, "width": 1, "dash": "dot"},
                "layer": "above",
            }
            for pick in (0, 1)
            for segment_start, segment_end, threshold in _threshold_runs(
                month_line_segments,
                # 선의 자리는 판정 경계다(110% 면 1.095) — 확보로 칠한 막대가 선 위에 선다.
                [thresholds.boundary_for(month)[pick] for month in month_by_position],
            )
            if 0 < threshold <= top5_rate_band[1]
        ]
        append_layout_items(month_figure, shapes=threshold_shapes)
        for x_position, capa, rate in zip(
            top5_positions,
            # 라벨은 그려진 막대 끝에 붙어야 한다. 실제 Capa 를 쓰면 잘린 막대에서 떨어진다.
            top5_bar_values,
            monthly_top5["확보율"],
            strict=True,
        ):
            top5_annotations.append(
                {
                    "x": x_position,
                    "y": capa,
                    "xref": "x2",
                    "yref": "y2",
                    "text": f"<b>{_bar_rate_label(rate)}</b>",
                    "textangle": 270,
                    # 가로는 보정하지 않는다. `xanchor="center"` 가 세운 글자의 상자
                    # 가운데를 막대 중심에 정확히 놓는다 — 브라우저에서 회전 중심과 막대
                    # 중심을 대조해 10개 라벨 모두 오차 0 임을 확인했다. 숫자는 디센더가
                    # 없어 상자 안에서 위로 몰릴 것 같지만, 실측한 잉크 중심이 상자
                    # 중심과 같았다. 여기에 `xshift` 를 두면 그만큼 그대로 어긋난다.
                    "xanchor": "center",
                    "yanchor": "bottom",
                    # 축 여유를 계산한 값과 **같은 상수**를 쓴다. 둘이 갈라지면 라벨이
                    # 비워 둔 자리 밖으로 나가 잘린다.
                    "yshift": TOP5_RATE_LABEL_GAP_PX,
                    "showarrow": False,
                    "font": {
                        "size": 15,
                        "color": tokens.TEXT,
                        "family": tokens.FONT_FAMILY_NUMERIC,
                    },
                }
            )
        for x_position, wafer_capa in zip(top5_positions, monthly_top5["Wafer Capa"], strict=True):
            top5_annotations.append(
                {
                    "x": x_position,
                    "y": wafer_capa_label_y,
                    "xref": "x2",
                    "yref": "y2",
                    "text": WAFER_TEXT_FORMAT.format(wafer_capa / WAFER_TEXT_SCALE),
                    "textangle": 270,
                    # **확보율 레이블과 가로 보정이 다르다.** 두 라벨은 x 위치를 공유하지만
                    # 확보율은 `<b>` 굵은 글자라 글꼴 상자가 달라, 같은 기준으로 두면 이쪽만
                    # 오른쪽으로 치우쳐 보인다. 그 차이를 여기서만 되민다.
                    "xanchor": "center",
                    "xshift": TOP5_WAFER_LABEL_XSHIFT_PX,
                    "yanchor": "bottom",
                    "yshift": -6.0,
                    "showarrow": False,
                    "font": {
                        "size": 15,
                        "color": tokens.TEXT,
                        "family": tokens.FONT_FAMILY_NUMERIC,
                    },
                }
            )
        # 공정명은 띠(`LOB_TOP5_LABEL_ZONE_PX`) 안에서 끝나야 한다 — 넘치면 아래 도넛 위에
        # 얹힌다(`top5_process_label_room_px` 설명). 줄인 이름은 hover 가 전체를 보여 준다.
        # 서체가 Calibri 라 그 서체로 잰 폭 모형을 쓴다(`_calibri_width_units`).
        process_budget = top5_process_label_room_px() / TOP5_PROCESS_LABEL_FONT_SIZE_PX
        for x_position, process in zip(top5_positions, monthly_top5["공정"], strict=True):
            process_label = labels.label(process)
            fitted_label = _fit_to_units(process_label, process_budget, _calibri_width_units)
            top5_annotations.append(
                {
                    "x": x_position,
                    "y": 0,
                    "xref": "x2",
                    "yref": "y2",
                    "text": fitted_label,
                    "hovertext": process_label if fitted_label != process_label else None,
                    "textangle": 270,
                    "xanchor": "right",
                    "yanchor": "top",
                    "xshift": 11.0,
                    "yshift": -TOP5_PROCESS_LABEL_YSHIFT_PX,
                    "showarrow": False,
                    "font": {
                        "size": TOP5_PROCESS_LABEL_FONT_SIZE_PX,
                        "color": tokens.TEXT_MUTED,
                        "family": tokens.FONT_FAMILY_NUMERIC,
                    },
                }
            )
    common_layout = {
        "height": LOB_FIGURE_HEIGHT_PX,
        "margin": {
            "l": 0,
            "r": 0,
            "t": LOB_TOP_MARGIN_PX,
            "b": LOB_BOTTOM_MARGIN_PX,
            # Plotly 는 그림 밖으로 나가는 글자에 맞춰 여백을 **스스로 늘린다**. 두 Figure 의
            # 글자가 다르므로 늘어나는 양도 달라지고, 그러면 왼쪽 라벨 칸과 월 칸의 행이
            # 어긋난다. 제목 여백 44px 이 그 차이를 가려 주고 있었다. 여백을 적은 대로만
            # 쓰게 해 두 칸이 같은 자리에서 시작하게 한다.
            "autoexpand": False,
        },
        "barmode": "overlay",
        "bargap": LOB_BARGAP,
        # 드래그로 영역을 잡아 확대하는 동작을 끈다. hover 는 그대로 살아 있다 —
        # `staticPlot` 을 쓰면 툴팁까지 죽으므로 그 방법은 쓰지 않는다.
        "dragmode": False,
        "plot_bgcolor": tokens.CHART_CANVAS,
        "paper_bgcolor": tokens.CHART_CANVAS,
        "font": {"color": tokens.TEXT, "family": tokens.FONT_FAMILY},
    }
    label_figure.update_layout(**common_layout, showlegend=False)
    month_figure.update_layout(
        **common_layout,
        width=len(month_labels) * tokens.MONTH_COLUMN_WIDTH_PX,
        autosize=False,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
            "font": {"color": tokens.TEXT_MUTED, "size": 13},
        },
    )
    append_layout_items(month_figure, annotations=top5_annotations)
    month_figure.add_traces(
        product_share_traces(
            product_share_cells or {},
            month_labels,
            basis=product_share_basis,
            year_totals=totals,
            past_month_labels=past_month_labels,
        )
    )
    # 조정 **전** Capa 도 함께 본다. 빼먹으면 한 달만 조정해도 전 달 막대 높이가 바뀌어
    # 「조정이 없는 달은 그대로」가 무너진다.
    axis_candidates = [
        monthly_density["부하량"].max(),
        bottleneck_capacity["B/N Capa"].max(),
    ]
    if "기준 B/N Capa" in bottleneck_capacity.columns:
        axis_candidates.append(bottleneck_capacity["기준 B/N Capa"].max())
    lob_axis_max = max(
        (float(value) for value in axis_candidates if pd.notna(value)),
        default=1.0,
    )
    lob_axis_max = max(lob_axis_max, 1.0)
    # 두 축 모두 `fixedrange` 여야 hover 를 켜 둔 채로 드래그 확대가 붙지 않는다. 상세
    # B/N 월 Figure 가 같은 이유로 같은 설정을 쓴다.
    for target_figure in (label_figure, month_figure):
        target_figure.update_yaxes(
            title=None,
            showticklabels=False,
            showgrid=False,
            zeroline=False,
            fixedrange=True,
            range=[0, lob_axis_max * 1.35],
            row=2,
            col=1,
        )
        target_figure.update_yaxes(
            title=None,
            showticklabels=False,
            showgrid=False,
            zeroline=False,
            fixedrange=True,
            range=[
                0,
                top5_axis_max if not monthly_top5.empty else 1.0,
            ],
            row=3,
            col=1,
        )
    for row_number in (2, 3):
        month_figure.update_xaxes(
            tickmode="array",
            tickvals=month_positions,
            ticktext=month_labels,
            showticklabels=False,
            title=None,
            showgrid=False,
            fixedrange=True,
            range=[-0.5, max(len(month_positions) - 0.5, 0.5)],
            domain=[0.0, 1.0],
            row=row_number,
            col=1,
        )
        label_figure.update_xaxes(
            showticklabels=False,
            title=None,
            showgrid=False,
            zeroline=False,
            fixedrange=True,
            row=row_number,
            col=1,
        )
    panel_bottom = LOB_PANEL_BOTTOM_Y
    lob_y_domain = month_figure.layout.yaxis.domain
    top5_y_domain = month_figure.layout.yaxis2.domain
    table_y_domain = (lob_table_domains[-1][0], lob_table_domains[0][1])
    share_top = LOB_PRODUCT_SHARE_TOP_Y
    horizontal_boundaries = [
        panel_bottom,
        share_top,
        (top5_y_domain[1] + lob_y_domain[0]) / 2,
        (lob_y_domain[1] + table_y_domain[0]) / 2,
        1.0,
    ]
    append_layout_items(
        label_figure,
        annotations=[
            # 밀리지 마라 **`xanchor`·`yanchor` 를 빼면 안 된다.** 기본값 `"auto"` 는 paper 참조·
            # 화살표 없는 주석에서 **가장 가까운 변**으로 붙는다 — 위·아래 각 1/3 구간이면
            # `top`·`bottom` 이 되고 가운데 1/3 에서만 `middle` 이다. `B/N Top 5` 는 밴드가
            # 아래쪽이라 `y≈0.16` 이고, 그래서 글자 높이의 절반만큼 위로 들렸다(브라우저에서
            # 실측 −14.8px, 글자 높이 29). `생산계획 LOB` 는 가운데 구간에 들어 우연히 맞았을
            # 뿐이다 — 밴드 높이가 바뀌면 같이 어긋난다.
            {
                "x": 0.5,
                "y": (lob_y_domain[0] + lob_y_domain[1]) / 2,
                "xref": "paper",
                "yref": "paper",
                "text": "<b>생산계획 LOB</b>",
                "showarrow": False,
                "xanchor": "center",
                "yanchor": "middle",
                "font": {
                    "size": 20,
                    "color": tokens.TEXT,
                    "family": tokens.FONT_FAMILY,
                },
            },
            # `B/N Top 5` 는 **눈에 보이는 칸**의 한가운데다. 그 칸은 막대 밴드(`yaxis2`)에 공정명이
            # 드리우는 띠까지 더한 면이라, 밴드 가운데에 두면 칸 위쪽으로 치우친다(띠 130px 의
            # 절반만큼). 칸은 아래 분류 면(`horizontal_boundaries[1]`~`[2]`)과 같은 경계를 쓴다.
            {
                "x": 0.5,
                "y": (horizontal_boundaries[1] + horizontal_boundaries[2]) / 2,
                "xref": "paper",
                "yref": "paper",
                "text": "<b>B/N Top 5</b>",
                "showarrow": False,
                "xanchor": "center",
                "yanchor": "middle",
                "font": {
                    "size": 20,
                    "color": tokens.TEXT,
                    "family": tokens.FONT_FAMILY,
                },
            },
            *_product_share_label_annotations(
                product_share_cells or {},
                product_share_basis,
                row_top=share_top,
            ),
        ],
    )
    # 구획 경계(도넛 행 위·Top5 위·LOB 위)는 굵게, 맨 아래·맨 위는 바깥 테두리가 따로 긋는다.
    section_boundaries = {1, 2, 3}
    horizontal_shapes = [
        _paper_hrule(
            y_boundary,
            color=tokens.BORDER_STRONG if boundary_index in section_boundaries else tokens.BORDER,
            width=tokens.OUTER_BORDER_WIDTH_PX
            if boundary_index in section_boundaries
            else tokens.GRID_LINE_WIDTH_PX,
            layer="above" if boundary_index in section_boundaries else "below",
        )
        for boundary_index, y_boundary in enumerate(horizontal_boundaries)
    ]
    append_layout_items(
        label_figure,
        shapes=[
            *[
                {
                    "type": "rect",
                    "x0": 0,
                    "x1": 1,
                    "y0": y0,
                    "y1": y1,
                    "xref": "paper",
                    "yref": "paper",
                    "fillcolor": tokens.SURFACE_CLASSIFICATION,
                    "line": {"width": 0},
                    "layer": "below",
                }
                for y0, y1 in (
                    (horizontal_boundaries[0], horizontal_boundaries[1]),
                    (horizontal_boundaries[1], horizontal_boundaries[2]),
                    (horizontal_boundaries[2], horizontal_boundaries[3]),
                )
            ],
            *[
                {
                    "type": "line",
                    "x0": x_boundary,
                    "x1": x_boundary,
                    "y0": panel_bottom,
                    "y1": 1,
                    "xref": "paper",
                    "yref": "paper",
                    "line": {"color": tokens.BORDER, "width": tokens.GRID_LINE_WIDTH_PX},
                    "layer": "below",
                }
                for x_boundary in (0.0, 1.0)
            ],
            *horizontal_shapes,
        ],
    )
    append_layout_items(
        month_figure,
        shapes=[
            *_paper_month_lines(len(month_labels), y0=panel_bottom, layer="below"),
            *horizontal_shapes,
        ],
    )
    add_figure_outer_border(
        label_figure,
        y0=panel_bottom,
        emphasize_bottom=True,
    )
    add_figure_outer_border(
        month_figure,
        y0=panel_bottom,
        emphasize_left=False,
        emphasize_bottom=True,
    )
    lob_row_boundaries = (
        (lob_table_domains[0][0], tokens.OUTER_BORDER_WIDTH_PX, tokens.BORDER_STRONG),
        (lob_table_domains[1][0], tokens.GRID_LINE_WIDTH_PX, tokens.BORDER),
        (lob_table_domains[2][0], tokens.GRID_LINE_WIDTH_PX, tokens.BORDER),
    )
    lob_row_shapes = [
        _paper_hrule(boundary_y, color=boundary_color, width=boundary_width)
        for boundary_y, boundary_width, boundary_color in lob_row_boundaries
    ]
    append_layout_items(label_figure, shapes=lob_row_shapes)
    # 차트 세 칸(생산계획 LOB·B/N Top 5·제품별 비중)의 연간 Total·과거 구간 열. 표 칸은
    # 행마다 칠했지만 차트는 면이 하나라 여기서 세로 띠로 덮는다. 과거 구간에는 막대·
    # 꺾은선이 있으므로 `layer: below` 로 값 아래에 깐다.
    column_surface_shapes = _column_surface_rects(
        month_labels,
        y0=panel_bottom,
        y1=lob_table_domains[-1][0],
        year_totals=totals,
        past_month_labels=past_month_labels,
    )
    append_layout_items(month_figure, shapes=[*column_surface_shapes, *lob_row_shapes])
    add_quarter_boundaries(month_figure, month_labels, y0=panel_bottom)
    flush_layout_items(label_figure, month_figure)
    # 막대를 눌러 상세로 가는 그림이라 고르지 않은 막대·꺾은선·글자가 흐려지지 않게 한다.
    keep_unselected_opaque(month_figure)
    return label_figure, month_figure


# 눕힌 Top 5 막대 trace 이름 — 세운 판과 같은 이름이라 그림을 읽는 쪽(시험 · 지문)이 같은 이름으로
# 찾는다.
TOP5_LIST_TRACE_NAME = "B/N Capa Top 5"


def add_horizontal_top5(
    month_figure: go.Figure,
    *,
    monthly_top5: pd.DataFrame,
    lob_summary: pd.DataFrame,
    month_labels: list[str],
    thresholds: SecurementThresholds,
    process_labels: ProcessLabels | None = None,
    top5_rate_band: tuple[float, float] = (DEFAULT_TOP5_MIN_RATE, DEFAULT_TOP5_MAX_RATE),
    past_month_labels: Collection[str] | None = None,
) -> None:
    """월 그림의 B/N Top 5 칸에 달마다 눕힌 값 순 막대 다섯 줄(이름 · 막대 · 값)을 얹는다(개편
    views-33).

    - 칸: 세운 판의 막대 띠 + 공정명 띠(`top5_list_zone_px`) — `yaxis2` 를 그 높이로 넓히고 순위
      1 이 맨 위다. 한 줄은 윗단 이름 · Wafer Capa 글(세운 판 막대 밑 글과 같은 글), 아랫단 막대 ·
      확보율 값. 그림 높이 · 다른 구획 자리는 그대로다.
    - 막대 길이: 지금처럼 Top5 구간(HOME 설정 하한 · 상한)으로 자른 확보율 ÷ 상한
      (`_banded_rate_heights`).
    - 막대 색: 서버 판정 하나(`_capacity_color` — 세운 판 · 표 칸과 같은 정의, views-22).
    - 확보 기준: 막대 단에만 긋는 세로 점선(판정 경계 둘 — 이름 단을 지나지 않음, 구간 밖이면
      긋지 않음).
    - 이름: 달 칸 폭에 맞춰 **앞을** 줄인다(「…-공정 B」 — `home_dimensions.fit_name_front`). 줄인
      이름끼리 같아지면 그 달 그 이름들은 앞을 남긴 꼴로 갈라 본다. 전체 이름 · Capa 는 풍선.
    - 누름: 세운 판과 같은 이동 정보(`_link_columns` — customdata 끝)라 공정 Capa 상세 길이
      그대로다.
    - 확보율 보정(실행 조정 — `기준 확보율` ≠ `확보율`): 세운 판(`build_execution_delta_bars`)과
      같은 뜻 · 같은 토큰이다(`_horizontal_top5_deltas`). 보정이 한 건도 없으면 그림은 보정 전과
      같다.
    """
    from collections import Counter

    from capa_simulation.components.home_dimensions import (
        TOP5_LIST_BAR_OFFSET,
        TOP5_LIST_BAR_THICKNESS,
        TOP5_LIST_FONT_SIZE_PX,
        TOP5_LIST_INSET_PX,
        TOP5_LIST_NAME_OFFSET,
        TOP5_LIST_ROWS,
        TOP5_LIST_RULE_HALF,
        fit_name_front,
        top5_list_bar_px,
        top5_list_label_px,
    )

    labels = process_labels or ProcessLabels()
    unit = 1.0 / tokens.MONTH_COLUMN_WIDTH_PX
    bar_px = top5_list_bar_px()
    inset = TOP5_LIST_INSET_PX * unit
    domain = cast(Any, month_figure.layout.yaxis2).domain
    month_figure.update_yaxes(
        domain=[LOB_PRODUCT_SHARE_TOP_Y, float(domain[1])],
        range=[0, TOP5_LIST_ROWS],
        row=3,
        col=1,
    )
    if monthly_top5.empty:
        return
    aligned = _aligned_by_label(lob_summary, month_labels)
    assert aligned is not None
    position_by_month = {
        int(month): index for index, month in enumerate(aligned["생산계획년월"]) if pd.notna(month)
    }
    value_rates = _banded_rate_heights(monthly_top5, "확보율", top5_rate_band)
    baseline_rates = (
        _banded_rate_heights(monthly_top5, "기준 확보율", top5_rate_band)
        if "기준 확보율" in monthly_top5.columns
        else list(value_rates)
    )

    def bar_length(rate: float) -> float:
        return rate / top5_rate_band[1] * bar_px * unit

    # 값 막대는 두 값 가운데 짧은 쪽까지다(세운 판 `ExecutionDeltaBars.drawn` — 보정이
    # 없으면 확보율 그대로).
    lengths = [
        bar_length(min(value, base))
        for value, base in zip(value_rates, baseline_rates, strict=True)
    ]
    grew = [base < value for value, base in zip(value_rates, baseline_rates, strict=True)]
    adjusted = [value != base for value, base in zip(value_rates, baseline_rates, strict=True)]
    name_budget = top5_list_label_px() / TOP5_LIST_FONT_SIZE_PX
    shown_names = [labels.label(process) for process in monthly_top5["공정"]]
    fitted = [fit_name_front(name, name_budget, _calibri_width_units) for name in shown_names]
    by_month: dict[int, list[int]] = {}
    for index, month in enumerate(monthly_top5["생산계획년월"]):
        by_month.setdefault(int(month), []).append(index)
    for members in by_month.values():
        counts = Counter(fitted[index] for index in members)
        for index in members:
            if counts[fitted[index]] > 1:
                fitted[index] = _fit_to_units(shown_names[index], name_budget, _calibri_width_units)
    starts: list[float] = []
    centers: list[float] = []
    annotations: list[dict[str, Any]] = []
    for index, (month, rank, rate, wafer_capa) in enumerate(
        zip(
            monthly_top5["생산계획년월"],
            monthly_top5["순위"],
            monthly_top5["확보율"],
            monthly_top5["Wafer Capa"],
            strict=True,
        )
    ):
        left = position_by_month[int(month)] - 0.5
        row_top = TOP5_LIST_ROWS - int(rank) + 1
        starts.append(left + inset)
        centers.append(row_top - TOP5_LIST_BAR_OFFSET)
        font = {"size": TOP5_LIST_FONT_SIZE_PX, "family": tokens.FONT_FAMILY_NUMERIC}
        annotations.append(
            {
                "x": left + inset,
                "y": row_top - TOP5_LIST_NAME_OFFSET,
                "xref": "x2",
                "yref": "y2",
                "text": fitted[index],
                "hovertext": shown_names[index] if fitted[index] != shown_names[index] else None,
                "xanchor": "left",
                "yanchor": "middle",
                "showarrow": False,
                "font": {**font, "color": tokens.TEXT_MUTED},
            }
        )
        annotations.append(
            {
                "x": left + 1 - inset,
                "y": row_top - TOP5_LIST_NAME_OFFSET,
                "xref": "x2",
                "yref": "y2",
                "text": ""
                if pd.isna(wafer_capa)
                else WAFER_TEXT_FORMAT.format(wafer_capa / WAFER_TEXT_SCALE),
                "xanchor": "right",
                "yanchor": "middle",
                "showarrow": False,
                "font": {**font, "color": tokens.TEXT},
            }
        )
        annotations.append(
            {
                "x": left + 1 - inset,
                "y": row_top - TOP5_LIST_BAR_OFFSET,
                "xref": "x2",
                "yref": "y2",
                "text": _bar_rate_label(rate),
                "xanchor": "right",
                "yanchor": "middle",
                "showarrow": False,
                "font": {**font, "color": tokens.TEXT},
            }
        )
    links = _link_columns(monthly_top5, past_month_labels)
    colors = [
        _capacity_color(rate, thresholds=thresholds, month=int(month))
        for rate, month in zip(monthly_top5["확보율"], monthly_top5["생산계획년월"], strict=True)
    ]
    # 늘어난 줄은 값 막대 테를 걷고 결과값 전체에 테를 두른다(세운 판과 같음). 보정이
    # 없으면 테 굵기는 한 값 그대로라 그림이 보정 전과 같다.
    line_widths: float | list[float] = (
        [0.0 if up else TOP5_BAR_OUTLINE_WIDTH_PX for up in grew]
        if any(adjusted)
        else TOP5_BAR_OUTLINE_WIDTH_PX
    )
    month_figure.add_trace(
        go.Bar(
            name=TOP5_LIST_TRACE_NAME,
            orientation="h",
            x=lengths,
            y=centers,
            base=starts,
            width=TOP5_LIST_BAR_THICKNESS,
            xaxis="x2",
            yaxis="y2",
            customdata=pd.concat(
                [
                    monthly_top5[["년월", "공정", "확보율", "Wafer Capa", "B/N Capa"]].assign(
                        공정=labels.series(monthly_top5["공정"])
                    ),
                    links,
                ],
                axis=1,
            ).to_numpy(dtype=object),
            marker={
                "color": colors,
                "line": {"color": tokens.BORDER_STRONG, "width": line_widths},
                "cornerradius": tokens.BAR_CORNER_RADIUS_NARROW_PX,
            },
            hovertemplate=(
                "%{customdata[0]} · %{customdata[1]}"
                f"<br>Capa %{{customdata[4]:{CAPA_HOVER_SPEC}}} 억Gb"
                "<br>확보율 %{customdata[2]:.1%}"
                f"<br>Wafer Capa %{{customdata[3]:{TOP5_WAFER_HOVER_SPEC}}}{TOP5_WAFER_HOVER_UNIT}"
                "<extra></extra>"
            ),
            showlegend=False,
        )
    )
    if any(adjusted):
        for trace in _horizontal_top5_deltas(
            starts=starts,
            centers=centers,
            lengths=lengths,
            gaps=[
                bar_length(abs(value - base))
                for value, base in zip(value_rates, baseline_rates, strict=True)
            ],
            full=[bar_length(value) for value in value_rates],
            grew=grew,
            adjusted=adjusted,
            colors=colors,
            notes=[
                _execution_delta_note(delta, note)
                for delta, note in zip(
                    monthly_top5.get("확보율 증감", pd.Series(0.0, index=monthly_top5.index)),
                    monthly_top5.get("실행 비고", pd.Series("", index=monthly_top5.index)),
                    strict=True,
                )
            ],
            links=links.to_numpy(dtype=object).tolist(),
        ):
            month_figure.add_trace(trace)
    shapes: list[dict[str, Any]] = []
    for index, month in enumerate(aligned["생산계획년월"]):
        if pd.isna(month):
            continue
        bar_x0 = index - 0.5 + inset
        for pick in (0, 1):
            boundary = thresholds.boundary_for(int(month))[pick]
            if not 0 < boundary <= top5_rate_band[1]:
                continue
            x = bar_x0 + boundary / top5_rate_band[1] * bar_px * unit
            for rank in range(1, TOP5_LIST_ROWS + 1):
                center = TOP5_LIST_ROWS - rank + 1 - TOP5_LIST_BAR_OFFSET
                shapes.append(
                    {
                        "type": "line",
                        "x0": x,
                        "x1": x,
                        "y0": center - TOP5_LIST_RULE_HALF,
                        "y1": center + TOP5_LIST_RULE_HALF,
                        "xref": "x2",
                        "yref": "y2",
                        "line": {"color": tokens.LINE, "width": 1, "dash": "dot"},
                        "layer": "above",
                    }
                )
    append_layout_items(month_figure, shapes=shapes, annotations=annotations)
    flush_layout_items(month_figure)
    keep_unselected_opaque(month_figure)


# 눕힌 Top 5 보정 달 값 막대의 네모 머리 덮개 trace 이름 — 키보드 자리 · 누름은 값
# 막대(TOP5_LIST_TRACE_NAME) 몫이라 이 trace 는 hover · 누름을 받지 않는다.
TOP5_LIST_SQUARE_TRACE_NAME = "B/N Capa Top 5 보정 머리"


def _horizontal_top5_deltas(
    *,
    starts: Sequence[float],
    centers: Sequence[float],
    lengths: Sequence[float],
    gaps: Sequence[float],
    full: Sequence[float],
    grew: Sequence[bool],
    adjusted: Sequence[bool],
    colors: Sequence[str],
    notes: Sequence[str],
    links: Sequence[Sequence[object]],
) -> list[go.Bar]:
    """눕힌 Top 5 의 확보율 보정 조각 — 세운 판 `build_execution_delta_bars` 와 같은 뜻 ·
    같은 토큰을 눕혀 그린다(개편 views-33 · F36).

    - 값 막대(`lengths` — 두 값 가운데 짧은 쪽)는 부르는 쪽이 그린다. 보정한 줄은 그 위에 같은 색 ·
      같은 테의 네모 머리 막대를 덮는다 — 둥근 머리가 이어 선 증감 조각과 만나는 모서리에서 파여
      보이지 않게(세운 판 `value_bar_traces` 가 보정 달 값 막대를 네모로 두는 뜻). 이 덮개는 hover ·
      누름을 받지 않는다(밑의 값 막대가 받음).
    - 증감 조각: 값 막대 끝에서 두 값의 차(`gaps`)만큼 — 늘었으면 증가색, 줄었으면 감소색
      (`DELTA_AREA_INCREASE` · `DELTA_AREA_DECREASE`), 테 없음. hover 는 「확보율 보정 ±n% ·
      비고」 · customdata 끝은 그 줄 이동 정보라 조각을 눌러도 그 막대를 누른 것과 같다.
    - 결과 윤곽: 늘어난 줄은 결과값 전체(`full`)에 테만 두른다(값 막대 테는 걷혀 있음) — 테 색 ·
      굵기는 이 목록 값 막대 테와 같다.
    """
    from capa_simulation.components.home_dimensions import TOP5_LIST_BAR_THICKNESS

    picked = [index for index, moved in enumerate(adjusted) if moved]
    up = [index for index in picked if grew[index]]
    common: dict[str, Any] = {
        "orientation": "h",
        "width": TOP5_LIST_BAR_THICKNESS,
        "xaxis": "x2",
        "yaxis": "y2",
        "showlegend": False,
    }
    traces = [
        go.Bar(
            name=TOP5_LIST_SQUARE_TRACE_NAME,
            x=[lengths[index] for index in picked],
            y=[centers[index] for index in picked],
            base=[starts[index] for index in picked],
            marker={
                "color": [colors[index] for index in picked],
                "line": {
                    "color": tokens.BORDER_STRONG,
                    "width": [
                        0.0 if grew[index] else TOP5_BAR_OUTLINE_WIDTH_PX for index in picked
                    ],
                },
                "cornerradius": 0,
            },
            hoverinfo="skip",
            **common,
        ),
        go.Bar(
            x=[gaps[index] for index in picked],
            y=[centers[index] for index in picked],
            base=[starts[index] + lengths[index] for index in picked],
            marker={
                "color": [
                    tokens.DELTA_AREA_INCREASE if grew[index] else tokens.DELTA_AREA_DECREASE
                    for index in picked
                ],
                "line": {"width": 0},
            },
            customdata=[[notes[index], *links[index]] for index in picked],
            hovertemplate="%{customdata[0]}<extra></extra>",
            **common,
        ),
    ]
    if up:
        traces.append(
            go.Bar(
                x=[full[index] for index in up],
                y=[centers[index] for index in up],
                base=[starts[index] for index in up],
                marker={
                    "color": tokens.TRANSPARENT,
                    "line": {"color": tokens.BORDER_STRONG, "width": TOP5_BAR_OUTLINE_WIDTH_PX},
                },
                hoverinfo="skip",
                **common,
            )
        )
    return traces


def top5_list_targets(month_figure: go.Figure) -> list[dict[str, Any]]:
    """눕힌 Top 5 줄마다 키보드 자리(그림 왼쪽 위 기준 px)와 이동 정보 — 화면이 줄 위에 보이지 않는
    단추를 얹어 Tab · Enter 로 공정 Capa 상세를 연다(개편 views-33 — 그림 그릇은 고치지 않음)."""
    from capa_simulation.components.home_dimensions import (
        LOB_PLOT_AREA_HEIGHT_PX,
        TOP5_LIST_BAR_OFFSET,
        TOP5_LIST_ROWS,
    )

    trace = next(
        (
            item
            for item in month_figure.data
            if getattr(item, "name", None) == TOP5_LIST_TRACE_NAME
            and getattr(item, "orientation", None) == "h"
        ),
        None,
    )
    if trace is None:
        return []
    domain = cast(Any, month_figure.layout.yaxis2).domain
    zone_top = LOB_TOP_MARGIN_PX + (1 - float(domain[1])) * LOB_PLOT_AREA_HEIGHT_PX
    row_px = (float(domain[1]) - float(domain[0])) * LOB_PLOT_AREA_HEIGHT_PX / TOP5_LIST_ROWS
    width = len(HOME_CELL_LINK_FIELDS)
    targets: list[dict[str, Any]] = []
    for start, center, row in zip(trace.base, trace.y, trace.customdata, strict=True):
        link = list(row[-width:])
        if link[0] is None:
            continue
        month_index = round(float(start))
        rank = round(TOP5_LIST_ROWS + 1 - TOP5_LIST_BAR_OFFSET - float(center))
        targets.append(
            {
                "label": f"{row[0]} · {row[1]} · 확보율 {_bar_rate_label(row[2])}",
                "left": month_index * tokens.MONTH_COLUMN_WIDTH_PX,
                "top": zone_top + (rank - 1) * row_px,
                "width": tokens.MONTH_COLUMN_WIDTH_PX,
                "height": row_px,
                "link": link,
            }
        )
    return targets

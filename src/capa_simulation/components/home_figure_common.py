# Purpose: HOME Figure 네 가족이 함께 쓰는 판정·서식·paper 좌표 도형 조각을 갖는다.

"""HOME Figure 공용 조각.

가족(요약 LOB·계획 세부수량·주요공정 히트맵·상세 B/N)을 **넘나드는 것만** 여기 둔다 —
확보율 3색 판정, 확보율 보정 hover 문구, 과거·연간 Total 면색, paper 좌표 격자 크롬이다.
한 가족만 쓰는 조각은 그 가족 모듈에 남는다.

`tokens` 는 **부를 때** 읽는다. 모듈 수준 dict 나 기본 인자에 색을 담으면 모듈을 처음
임포트한 순간의 팔레트가 굳어 테마 전환이 그 색만 따라오지 못한다.
"""

from __future__ import annotations

import html
import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Container, Mapping, Sequence
from typing import Any, Final, cast

import pandas as pd
import plotly.graph_objects as go

from capa_simulation.components.plotly_layout import table_header_band
from capa_simulation.design import tokens
from capa_simulation.services.product_parts import PART_NOT_SPLIT, product_part_label
from capa_simulation.services.securement_threshold import (
    SecurementThresholds,
)
from capa_simulation.services.securement_threshold import (
    capacity_status as capacity_status,
)

# 상세 B/N 왼쪽 표의 머리글·순위 글자. `go.Table` 은 칸 글자를 세로 가운데에 세우지
# 못한다 — plotly 6.9 `table.Cells` 에 `valign` 이 없어 한 줄짜리 글자가 칸 위 2.5px 에
# 붙는다. 계획 세부수량 표가 쓰는 빈 `<br>` 우회로는 **이 표에서는 못 쓴다**: 칸 글자에
# `<br>`·`<`·`&`·`>`·공백이 하나라도 있으면 Plotly 가 행 높이 바닥을 `글자상자 + 16px`
# (= `table_row_height`) 로 올려 29px 행이 37px 로 부푼다. 그래서 표 칸은 배경·격자만
# 맡기고 글자는 paper 주석으로 얹는다 — LOB 표의 `add_fixed_table_row` 와 같은 방법이다.
BOTTLENECK_RANK_HEADER_FONT_SIZE_PX = 15
BOTTLENECK_RANK_FONT_SIZE_PX = 14

# 글자 크기가 최소값 바닥에 걸리면 더 줄일 수 없어 렌더 폭이 계속 늘어난다. `go.Scatter`
# 의 text 는 줄바꿈도 칸 단위 클립도 없어 그대로 옆 달 칸을 침범하므로, 남는 한 단계는
# 말줄임이다. 전체 이름은 hover 의 `customdata` 에 잘리지 않고 뜬다.
BOTTLENECK_NAME_ELLIPSIS = "…"

# HOME 표 그림 풍선의 글자.
HOVER_LABEL_FONT_SIZE_PX = 12


def _execution_note_parts(delta: object, note: object) -> tuple[float, str] | None:
    """확보율 보정 문구의 재료. 조정이 없으면 `None` 이라 두 포맷터가 빈 문자열을 낸다.

    마크업은 자리마다 다르지만 「무엇을 조정으로 볼 것인가」는 하나여야 한다 — 한쪽만
    판정을 바꾸면 같은 프레임을 두고 hover 마다 다른 말을 한다.
    """
    if bool(pd.isna(cast(Any, delta))) or float(cast(Any, delta)) == 0.0:
        return None
    label = "" if note is None or bool(pd.isna(cast(Any, note))) else str(note).strip()
    return float(cast(Any, delta)), label


def _execution_hover_note(delta: object, note: object) -> str:
    """hover 끝에 붙일 「확보율 보정 ±n% · 비고」 줄. 조정이 없으면 빈 문자열."""
    parts = _execution_note_parts(delta, note)
    if parts is None:
        return ""
    amount, label = parts
    text = f"<br>확보율 보정 {amount:+.1f}%"
    if label:
        # 비고는 사용자가 적는 자유 텍스트다. 꺾쇠가 들어오면 hover 마크업이 깨진다.
        text += f"<br>비고 {html.escape(label)}"
    return text


def _execution_delta_note(delta: object, note: object) -> str:
    """증감 영역 hover 에 띄울 「확보율 보정 ±n% · 비고」."""
    parts = _execution_note_parts(delta, note)
    if parts is None:
        return ""
    amount, label = parts
    text = f"<b>확보율 보정 {amount:+.1f}%</b>"
    if label:
        text += f"<br>{html.escape(label)}"
    return text


def _format_rate_hover(value: object) -> str:
    """hover 의 확보율 한 칸(소수 첫째 자리). 값이 없으면 `-` 다 — HOME 요약 엑셀도 이 글을
    읽는다."""
    if bool(pd.isna(cast(Any, value))):
        return "-"
    return f"{float(cast(Any, value)):.1%}"


def _format_equipment_count(value: object) -> str:
    """hover 의 대수 한 칸. 값이 없으면 `-` 다."""
    if bool(pd.isna(cast(Any, value))):
        return "-"
    return f"{float(cast(Any, value)):,.1f}대"


def _format_wafer_capa(value: object) -> str:
    """hover 의 Wafer Capa 한 칸. 값이 없으면 `-` 다."""
    if bool(pd.isna(cast(Any, value))):
        return "-"
    return f"{float(cast(Any, value)) / 1_000:,.0f}K"


# 과거 구간에서 바탕색이 갈아타는 짝. 키가 없는 색은 그대로 둔다 — 머리글처럼 과거·현재를
# 나눌 이유가 없는 면까지 눌리면 월 라벨 줄이 구간마다 다른 회색으로 끊긴다.
# **색이 아니라 토큰 이름으로 들고 있는다.** 색으로 굳히면 모듈을 처음 읽은 순간의
# 팔레트가 키가 되어, 테마를 바꾼 뒤에는 어떤 면색도 이 짝에 걸리지 않는다.
# 월 축을 함께 쓰는 HOME 구획(LOB 표·차트, 계획 세부수량, 주요공정, 상세 B/N) 모두가 이 짝으로
# 칠한다 — 하나라도 빠지면 과거 구간 띠가 중간에 끊긴다.
_PAST_SURFACE_TOKENS: Final[Mapping[str, str]] = {
    "SURFACE": "SURFACE_PAST",
    "SURFACE_SUBTLE": "SURFACE_PAST_SUBTLE",
    "SURFACE_YEAR_TOTAL": "SURFACE_PAST_YEAR_TOTAL",
}


def _past_surface(surface: str) -> str:
    """그 면색의 과거 구간 짝."""
    for source, past in _PAST_SURFACE_TOKENS.items():
        if surface == getattr(tokens, source):
            return str(getattr(tokens, past))
    return surface


def _month_surface(
    label: str,
    year_totals: Container[str],
    past_month_labels: Collection[str] | None,
    *,
    base: str | None = None,
) -> str:
    """월 칸 하나의 바탕색.

    연간 Total 인지 먼저 보고, 그 위에 과거 여부를 얹는다. 두 성격은 서로 배타가 아니라서
    (과거만 든 해의 Total) 한쪽을 지우면 그 칸이 이웃보다 밝아져 거꾸로 읽힌다.

    **`base` 의 기본값을 `tokens.SURFACE` 로 적지 않는다.** 기본 인자는 `def` 를 읽을 때
    한 번 평가되므로 모듈이 처음 임포트된 순간의 팔레트로 굳는다. 그러면 테마를 바꿔도
    이 색만 따라오지 않고, 프로세스가 어두운 테마로 시작했으면 밝은 테마에서 월 칸이
    어둡게 남는다. `None` 을 받아 **부를 때** 조회한다.
    """
    surface = tokens.SURFACE_YEAR_TOTAL if label in year_totals else (base or tokens.SURFACE)
    if past_month_labels is not None and label in past_month_labels:
        return _past_surface(surface)
    return surface


# 축 눈금으로 마진이 자동 확장되면 paper 0~1 이 표 영역과 어긋나 경계선 계산이 전부
# 밀린다. 두 축 모두 `fixedrange` 여야 hover 를 켜도 드래그 확대가 붙지 않는다.
# **색이 하나도 없어야 모듈 상수로 올릴 수 있다.** `tokens.*` 가 섞이면 처음 임포트한
# 순간의 팔레트가 굳는다.
_HIDDEN_AXIS: Final[Mapping[str, object]] = {
    "domain": [0.0, 1.0],
    "showgrid": False,
    "zeroline": False,
    "showline": False,
    "showticklabels": False,
    "ticks": "",
    "automargin": False,
    "fixedrange": True,
}


def _paper_hrule(
    y: float, *, color: str, width: float, layer: str = "above", x0: float = 0.0
) -> dict[str, Any]:
    """paper 좌표 가로선 하나. 네 구획의 머리글 밑줄·행 경계가 모두 이 꼴이다.

    `x0` 를 주면 그 자리부터 긋는다. 왼쪽 분류 칸을 **가로지르지 않아야** 하는 선이
    있다 — 계획 세부수량의 Stack 경계가 제품 칸을 지나가면 제품 묶음이 끊겨 보인다.

    색·굵기·층을 기본값으로 두지 않는다 — 자리마다 다르고, `tokens.*` 를 기본 인자에
    적으면 `def` 를 읽는 순간의 팔레트로 굳는다.
    """
    return {
        "type": "line",
        "x0": x0,
        "x1": 1,
        "y0": y,
        "y1": y,
        "xref": "paper",
        "yref": "paper",
        "line": {"color": color, "width": width},
        "layer": layer,
    }


def _paper_month_lines(
    month_count: int, *, y0: float, layer: str, y1: float = 1
) -> list[dict[str, Any]]:
    """월 칸을 가르는 세로 경계선. 바깥 두 변은 테두리가 맡으므로 긋지 않는다."""
    return [
        {
            "type": "line",
            "x0": index / month_count,
            "x1": index / month_count,
            "y0": y0,
            "y1": y1,
            "xref": "paper",
            "yref": "paper",
            "line": {"color": tokens.BORDER, "width": tokens.GRID_LINE_WIDTH_PX},
            "layer": layer,
        }
        for index in range(1, month_count)
    ]


def _column_surface_rects(
    month_labels: Sequence[str],
    *,
    y0: float,
    y1: float,
    year_totals: Container[str],
    past_month_labels: Collection[str] | None,
) -> list[dict[str, Any]]:
    """연간 Total·과거 구간 열을 덮는 바탕 띠.

    기본 면색인 열은 아예 그리지 않는다 — 도형 수가 그대로 비용이다. 값 위를 덮지 않게
    `layer: below` 로 깐다.
    """
    count = max(len(month_labels), 1)
    return [
        {
            "type": "rect",
            "x0": index / count,
            "x1": (index + 1) / count,
            "y0": y0,
            "y1": y1,
            "xref": "paper",
            "yref": "paper",
            "fillcolor": surface,
            "line": {"width": 0},
            "layer": "below",
        }
        for index, label in enumerate(month_labels)
        if (surface := _month_surface(label, year_totals, past_month_labels)) != tokens.SURFACE
    ]


def _grid_row_rules(
    row_count: int,
    *,
    header_height: float,
    row_height: float,
    table_height: float,
) -> list[dict[str, Any]]:
    """머리글 밑줄과 그 아래 행 경계선. 첫 원소가 늘 머리글 밑줄이다.

    행 사이는 얇은 격자선으로 긋는다. 20행에 바깥 테두리 굵기를 쓰면 격자가 내용보다
    무거워진다. 머리글 밑줄만 굵게 남겨 위계를 지킨다.
    """
    return [
        _paper_hrule(
            1 - header_height / table_height,
            color=tokens.BORDER_STRONG,
            width=tokens.OUTER_BORDER_WIDTH_PX,
        ),
        *[
            _paper_hrule(
                1 - (header_height + row_index * row_height) / table_height,
                color=tokens.BORDER,
                width=tokens.GRID_LINE_WIDTH_PX,
            )
            for row_index in range(1, row_count)
        ],
    ]


def _grid_month_chrome_shapes(
    month_labels: Sequence[str],
    *,
    month_count: int,
    header_boundary_y: float,
    vertical_line_y0: float,
    year_totals: Container[str],
    past_month_labels: Collection[str] | None,
) -> list[dict[str, Any]]:
    """`go.Table` 이 그려 주던 머리글 띠·열 면색·세로 격자를 카테시안에서 직접 그린다.

    연간 Total 칸은 값을 더할 수 없어 비지만, 비었다는 것과 그 칸이 합계 자리라는 것은
    다른 이야기다. 과거 구간도 마찬가지라 머리글 아래 본문만 한 단계 눌러 칠한다. 이
    Figure 들은 표가 아니라 차트라 줄무늬 대신 열 띠 하나로 덮는다.

    `vertical_line_y0` 만 두 값이다 — 주요공정 히트맵은 칸 사이 1px 틈이 이미 경계를
    만들어 세로선을 머리글 띠 안에서만 긋고, 상세 B/N 은 전체 높이를 가른다. 머리글
    밑줄과 행 경계는 자리마다 달라 **호출자가 뒤에 붙인다**.
    """
    return [
        table_header_band(header_bottom_y=header_boundary_y),
        *_column_surface_rects(
            month_labels,
            y0=0,
            y1=header_boundary_y,
            year_totals=year_totals,
            past_month_labels=past_month_labels,
        ),
        *_paper_month_lines(month_count, y0=vertical_line_y0, layer="above"),
    ]


def _grid_month_header_annotations(
    month_labels: Sequence[str], *, month_count: int, header_boundary_y: float
) -> list[dict[str, Any]]:
    """머리글 띠에 세우는 월 라벨. 라벨 칸의 머리글과 같은 눈높이에 선다."""
    return [
        {
            "x": (month_index + 0.5) / month_count,
            "y": (1 + header_boundary_y) / 2,
            "xref": "paper",
            "yref": "paper",
            "text": f"<b>{html.escape(month)}</b>",
            "showarrow": False,
            "xanchor": "center",
            "yanchor": "middle",
            "font": {"color": tokens.TEXT, "size": 15, "family": tokens.FONT_FAMILY},
        }
        for month_index, month in enumerate(month_labels)
    ]


def _grid_label_header_annotation(
    text: str, *, header_boundary_y: float, font_size: int
) -> dict[str, Any]:
    """라벨 칸 머리글. 월 머리글 라벨과 같은 식이라 두 칸의 글자가 같은 눈높이에 선다."""
    return {
        "x": 0.5,
        "y": (1 + header_boundary_y) / 2,
        "xref": "paper",
        "yref": "paper",
        "text": text,
        "showarrow": False,
        "xanchor": "center",
        "yanchor": "middle",
        "font": {
            "color": tokens.TEXT,
            "size": font_size,
            "family": tokens.FONT_FAMILY,
        },
    }


def _grid_label_table_figure(
    row_count: int,
    *,
    header_height: float,
    row_height: float,
    cell_font_size: int,
) -> go.Figure:
    """라벨 칸의 빈 표. 배경과 격자만 맡는다.

    `go.Table` 은 칸 글자를 세로 가운데에 세우지 못하고, 칸 글자에 공백 하나만 들어가도
    Plotly 가 행 높이 바닥을 `글자상자 + 16px` 로 올려 설계한 행 높이가 부푼다. 그래서
    글자는 전부 paper 주석으로 따로 얹는다.
    """
    return go.Figure(
        go.Table(
            columnwidth=[1.0],
            header={
                "values": [""],
                "align": "center",
                "fill_color": tokens.HEADER_BACKGROUND,
                "line_color": tokens.BORDER,
                "font": {
                    "color": tokens.TEXT,
                    "size": BOTTLENECK_RANK_HEADER_FONT_SIZE_PX,
                    "family": tokens.FONT_FAMILY,
                },
                "height": header_height,
            },
            cells={
                "values": [[""] * row_count],
                "align": "center",
                "fill_color": tokens.SURFACE_CLASSIFICATION,
                "line_color": tokens.BORDER,
                "font": {
                    "color": tokens.TEXT,
                    "size": cell_font_size,
                    "family": tokens.FONT_FAMILY,
                },
                "height": row_height,
            },
        )
    )


def _grid_hover_target_bar(
    centers: Sequence[float],
    bases: Sequence[float],
    *,
    row_height: float,
    customdata: Sequence[Sequence[object]],
    hovertemplate: str,
) -> go.Bar:
    """보이지 않는 hover·클릭 표적.

    눈에 보이는 칸·막대는 행 높이보다 낮고 좌우 인셋만큼 짧아 칸 가장자리에서 툴팁이
    뜨지 않는다. 행 전체를 덮는 이 막대가 표적이므로 막대가 0 길이인 칸에서도 칸
    어디서나 값이 뜬다. 칸을 누르는 것도 이 막대다 — 나머지 trace 는 `hoverinfo="skip"` 이라
    선택되지 않는다. 그래서 공정 Capa 상세로 가는 정보(`process_detail_state.HOME_CELL_LINK_FIELDS`)
    가 이 막대의 `customdata` 끝에 실린다.
    """
    return go.Bar(
        x=[1.0] * len(centers),
        y=centers,
        base=bases,
        orientation="h",
        width=row_height,
        marker={"color": tokens.HIT_TARGET, "line": {"width": 0}},
        customdata=customdata,
        hovertemplate=hovertemplate,
        showlegend=False,
    )


def keep_unselected_opaque(figure: go.Figure) -> None:
    """칸을 눌러도 나머지 칸·막대·글자가 흐려지지 않게 한다. 그림을 다 만든 뒤 부른다.

    선택을 켠 그림에서 점 하나를 누르면 Plotly 는 같은 축의 **모든** trace 에 선택 점을 넣고,
    고르지 않은 점을 `DESELECTDIM`(0.2) 배로 흐린다 — `hoverinfo="skip"` 인 색 막대·숫자 글자도
    흐려진다. 고르지 않은 점의 불투명도를 1 로, 글자색을 원래 색으로 못박아 막는다. 클릭은 화면을
    옮기는 것이지 고른 칸을 강조하는 것이 아니다.
    """
    for trace in figure.data:
        if trace.type == "bar":
            # 막대 안 글자(생산계획 LOB 의 B/N 확보율 등)도 흐려진다 — 색이 하나면 그 색으로
            # 못박는다. 고른 쪽(`selected`) 글자색도 함께 준다: 글자가 있는 막대에 `unselected`
            # 글자색만 있으면 Plotly 가 클릭 선택에서 「Cannot read properties of undefined (reading
            # 'textfont')」 로 멈춰 클릭 사건이 나지 않았다(2026-10-18 브라우저 확인).
            bar_unselected: dict[str, Any] = {"marker": {"opacity": 1}}
            bar_text_color = trace.textfont.color
            if isinstance(bar_text_color, str):
                bar_unselected["textfont"] = {"color": bar_text_color}
                trace.selected = {"textfont": {"color": bar_text_color}}
            trace.unselected = bar_unselected
        elif trace.type == "scatter":
            unselected: dict[str, Any] = {"marker": {"opacity": 1}}
            text_color = trace.textfont.color
            if isinstance(text_color, str):
                unselected["textfont"] = {"color": text_color}
            trace.unselected = unselected


def _grid_layout(height: float) -> dict[str, Any]:
    """두 카테시안 격자가 함께 쓰는 바깥 규격. 여백이 0 이라 paper 1.0 이 곧 표 전체다."""
    return {
        "height": height,
        "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        "paper_bgcolor": tokens.CHART_CANVAS,
        "font": {"color": tokens.TEXT, "family": tokens.FONT_FAMILY},
    }


def _grid_month_layout_options(
    month_labels: Sequence[str], *, month_count: int, table_height: float
) -> dict[str, Any]:
    """월 Figure 쪽에만 더 붙는 규격.

    축 눈금으로 마진이 자동 확장되면 paper 0~1 이 표 영역과 어긋나 경계선 계산이 전부
    밀린다. 두 축 모두 `fixedrange` 여야 hover 를 켜도 드래그 확대가 붙지 않는다.
    """
    return {
        "width": len(month_labels) * tokens.MONTH_COLUMN_WIDTH_PX,
        "autosize": False,
        "barmode": "overlay",
        "bargap": 0,
        "plot_bgcolor": tokens.SURFACE,
        "showlegend": False,
        "dragmode": False,
        "hovermode": "closest",
        "hoverlabel": _hover_label(),
        "xaxis": {**_HIDDEN_AXIS, "range": [0, month_count]},
        "yaxis": {**_HIDDEN_AXIS, "range": [0, table_height]},
    }


def _hover_label() -> dict[str, Any]:
    """HOME 표 그림의 풍선 꼴. **토큰은 부를 때 읽는다.**"""
    return {
        "bgcolor": tokens.SURFACE,
        "bordercolor": tokens.BORDER_STRONG,
        "font": {
            "color": tokens.TEXT,
            "size": HOVER_LABEL_FONT_SIZE_PX,
            "family": tokens.FONT_FAMILY,
        },
    }


def _capacity_color(rate: float, *, thresholds: SecurementThresholds, month: int) -> str:
    """확보율을 **그 달의 실효 기준**으로 판정해 확보·경고·부족 상태색으로 바꾼다."""
    # 상태 → 색 짝은 **함수 안에서** 만든다. 모듈 상수로 올리면 처음 임포트한 순간의
    # 팔레트가 굳어 테마를 바꿔도 이 색만 따라오지 않는다.
    return {
        "secure": tokens.STATUS_SECURE,
        "warning": tokens.STATUS_WARNING,
        "shortage": tokens.STATUS_SHORTAGE,
    }[thresholds.status(rate, month)]


def _text_width_units(text: str) -> float:
    """글자 크기 1px 기준의 렌더 폭. 전각 1.0, 반각 0.6 으로 센다.

    Ambiguous(`A`) 도 전각으로 센다. 말줄임 `…` 와 `±`·`×` 가 여기 속하는데, 한글 face 는
    이들을 전각으로 그리므로 반각으로 세면 잘라 낸 이름이 다시 칸을 넘는다.
    """
    return sum(
        1.0 if unicodedata.east_asian_width(character) in {"F", "W", "A"} else 0.6
        for character in text
    )


# 표 칸 글자(`tokens.FONT_FAMILY` 보통 굵기)의 ASCII 글자 너비(글자 크기 배수). 앱이 그 스택의
# 글꼴 파일을 보내지 않아 PC 에 깔린 글꼴이 그린다 — 이 환경의 Chrome 은 Liberation Sans(Arial 과
# 같은 폭)로, fontconfig 기본은 DejaVu Sans 로 떨어진다. 둘과 Noto Sans CJK KR 의 보통 꼴을 Chrome
# 캔버스로 재어 가장 넓은 값을 0.05 단위로 올렸다(2026-11-24). 반각 0.6 으로 세는
# `_text_width_units` 는 대문자 · 밑줄이 많은 부품 이름표를 실제보다 7% 가량 좁게 잡아 칸 경계에서
# 잘렸다. 맑은 고딕은 이 환경에 없어 재지 못했다.
_TABLE_LABEL_WIDTH_EM_CLASSES: Final = (
    (0.30, "'Iijl"),
    (0.35, " ,.:;|"),
    (0.40, "()-/[\\]ft"),
    (0.45, "!r"),
    (0.50, '"*'),
    (0.55, "Jcsz"),
    (0.60, "?L_kvxy"),
    (0.65, "0123456789$FT`abdeghnopqu{}"),
    (0.70, "ABEKPSVXYZ"),
    (0.75, "CNRU"),
    (0.80, "&DGHOQ"),
    (0.85, "#+<=>^w~"),
    (0.90, "M"),
    (1.00, "%Wm"),
    (1.05, "@"),
)
_TABLE_LABEL_WIDTH_EM: Final = {
    character: width
    for width, characters in _TABLE_LABEL_WIDTH_EM_CLASSES
    for character in characters
}


def _table_label_width_units(text: str) -> float:
    """표 칸 글자의 렌더 폭(글자 크기 1px 기준) — 잰 글꼴 가운데 가장 넓은 폭이다.

    ASCII 밖 글자는 1.0 으로 센다 — 한글 · 말줄임(`…`)의 실측 0.92 ~ 1.00 을 덮는다.
    """
    return sum(_TABLE_LABEL_WIDTH_EM.get(character, 1.0) for character in text)


def _calibri_width_units(text: str) -> float:
    """`FONT_FAMILY_NUMERIC`(Calibri) 의 렌더 폭(글자 크기 1px 기준).

    Calibri 는 좁은 서체라 `_text_width_units` 의 반각 0.6 으로 세면 대소문자가 섞인 이름이
    실제보다 25% 가량 길게 잡혀, 들어가는 이름까지 줄어든다. 글자 무리별 폭은 15px 실측으로
    맞췄다 — `Compression Mold` 114.8px(모형 114.8), `COMPRESSION MOLD` 132.6px(모형 134.3).
    전각·Ambiguous 는 한글 face 로 그려지므로 `_text_width_units` 와 같이 1.0 이다.
    """
    total = 0.0
    for character in text:
        if unicodedata.east_asian_width(character) in {"F", "W", "A"}:
            total += 1.0
        elif character == " ":
            total += 0.25
        elif character.isupper() or character.isdigit():
            total += 0.58
        elif character.islower():
            total += 0.48
        else:
            total += 0.45
    return total


def _fit_to_units(
    text: str,
    unit_budget: float,
    width: Callable[[str], float],
) -> str:
    """폭 예산에 들면 그대로, 넘으면 말줄임까지 예산 안에 들도록 줄인다.

    `_truncate_to_units` 와 달리 말줄임 자신의 폭을 **여기서** 뺀다 — 서체마다 폭 모형
    (`width`)이 달라 말줄임의 폭도 그 모형으로 재야 하기 때문이다.
    """
    if width(text) <= unit_budget:
        return text
    budget = unit_budget - width(BOTTLENECK_NAME_ELLIPSIS)
    kept: list[str] = []
    used = 0.0
    for character in text:
        character_units = width(character)
        if used + character_units > budget:
            break
        kept.append(character)
        used += character_units
    return "".join(kept).rstrip() + BOTTLENECK_NAME_ELLIPSIS


def _fit_part_label(
    product: str,
    part: str,
    unit_budget: float,
    width: Callable[[str], float],
    *,
    siblings: Collection[str] = (),
    lead: str = "",
) -> str:
    """부품 이름표(`product_part_label`)를 폭 예산에 맞춘다 — 부품을 남기고 제품 쪽을 먼저 줄인다.

    접힌 부품(`PART_NOT_SPLIT`)이면 제품 이름을 `_fit_to_units` 로 줄인 것과 같다. 가른 부품은 끝의
    「 (부품)」 을 남기고 제품 이름 앞쪽만 남긴 뒤 말줄임을 단다(「DEMO… (DEMO_CUSTOM_A)」). 제품
    글자를 하나도 남길 수 없으면 제품 자리를 말줄임만 남기고 부품은 온전히 둔다
    (「… (DEMO_CUSTOM_A)」). 부품도 다 들지 않으면 부품만 남기되 앞을 줄이고 구별되는 끝을 남긴다
    (「(…CUSTOM_A)」 — 필요 단축 일정 호기 이름과 같은 꼴). `_fit_to_units` 는 앞을 남겨 부품부터
    잘라 한 제품의 부품끼리 같은 글이 된다.

    `siblings` 는 같은 제품의 다른 부품(함께 그리는 이름표)이다 — `_fit_part_labels` 를 보라.
    `lead` 는 이름표 앞에 붙어 줄이지 않는 글(줄 표지 「└ 」 · 구획 이름 「제약 제품 · 」)이다 —
    부품만 남는 꼴에서도 선다. 접힌 부품이면 `lead` 까지 한 글로 끝을 줄인다(지금 꼴).
    """
    if part == PART_NOT_SPLIT:
        return _fit_to_units(f"{lead}{product_part_label(product, part)}", unit_budget, width)
    inner = unit_budget - width(lead)
    return f"{lead}{_fit_part_labels(product, {part, *siblings}, inner, width)[part]}"


def _fit_part_labels(
    product: str,
    parts: Collection[str],
    unit_budget: float,
    width: Callable[[str], float],
) -> dict[str, str]:
    """같은 제품의 부품 이름표들을 함께 폭 예산에 맞춘다 — 부품 → 줄인 글(접힌 부품은 뺀다).

    부품마다 `_fit_part_label` 의 꼴(형제를 모를 때)로 먼저 줄인다. 끝을 남기는 꼴(「(…끝)」)은
    끝 글자를 같이 쓰는 부품끼리 같은 글이 된다(「DEMO_A_X_CUSTOM」 · 「DEMO_B_X_CUSTOM」 → 둘 다
    「(…_X_CUSTOM)」). 그렇게 겹친 부품만 겹친 형제와 끝에서부터 처음 갈리는 글자부터 남기고 뒤를
    줄인다(「(…A_X_CUS…)」 · 「(…B_X_CUS…)」 — `_distinct_window`). 한 부품이 다른 부품의 끝
    전체면(「X_CUSTOM」 · 「A_X_CUSTOM」) 짧은 쪽은 첫 글자부터 남긴다(「(X_CUST…)」). 겹치지 않는
    부품 · 형제가 없는 부품은 형제를 모를 때와 같은 글이고, 갈리는 글자를 하나도 남길 폭이 없거나
    남긴 글이 다시 겹치면 그 부품도 그대로 둔다. 결과는 부품을 넘긴 차례에 매이지 않는다.
    """
    members = sorted({part for part in parts if part != PART_NOT_SPLIT})
    plain = {part: _fit_split_part(product, part, unit_budget, width) for part in members}
    fitted = dict(plain)
    for text in set(plain.values()):
        same = [part for part in members if plain[part] == text]
        if len(same) < 2:
            continue
        for part in same:
            window = _distinct_window(
                part, [other for other in same if other != part], unit_budget, width
            )
            if window is not None:
                fitted[part] = window
    counts = Counter(fitted.values())
    return {part: fitted[part] if counts[fitted[part]] == 1 else plain[part] for part in members}


def _common_suffix_length(left: str, right: str) -> int:
    """두 글이 끝에서부터 같은 글자 수."""
    length = 0
    for left_character, right_character in zip(reversed(left), reversed(right), strict=False):
        if left_character != right_character:
            break
        length += 1
    return length


def _distinct_window(
    part: str,
    rivals: Sequence[str],
    unit_budget: float,
    width: Callable[[str], float],
) -> str | None:
    """끝을 같이 쓰는 형제(`rivals`)와 갈리는 자리부터 남긴 부품 글(「(…A_X_CUS…)」) — 폭이 없으면
    None.

    갈리는 자리는 형제마다 끝에서부터 같은 글자 수 가운데 가장 긴 것의 바로 앞 글자다. 그 글자를
    맨 앞에 두고 뒤를 폭만큼 남긴 뒤 말줄임을 단다(부품 첫 글자부터면 앞 말줄임이 없다). 부품이
    어느 형제의 끝 전체면(그 형제와 갈리는 글자가 없다 — 「CUSTOM_KIT」 는 「A_CUSTOM_KIT」 의 끝)
    부품이 시작하는 자리가 갈리는 자리다 — 앞 말줄임 없이 첫 글자부터 남긴다. 다 들면 온전히 두고
    (「(CUSTOM_KIT)」), 넘치면 뒤를 줄인다(「(CUSTOM_…)」). 끝이 이어진 부품 셋(「CUSTOM_KIT」 ·
    「A_CUSTOM_KIT」 · 「DEMO_A_CUSTOM_KIT」)이면 가운데 부품도 긴 형제의 끝 전체라 첫 글자부터
    남는다.
    """
    ellipsis = BOTTLENECK_NAME_ELLIPSIS
    start = max(0, len(part) - max(_common_suffix_length(part, rival) for rival in rivals) - 1)
    if start == 0 and width(f"({part})") <= unit_budget:
        return f"({part})"
    prefix = "(" if start == 0 else f"({ellipsis}"
    room = unit_budget - width(prefix) - width(f"{ellipsis})")
    kept: list[str] = []
    used = 0.0
    for character in part[start:]:
        character_units = width(character)
        if used + character_units > room:
            break
        kept.append(character)
        used += character_units
    if not kept:
        return None
    return f"{prefix}{''.join(kept)}{ellipsis})"


def _fit_split_part(
    product: str,
    part: str,
    unit_budget: float,
    width: Callable[[str], float],
) -> str:
    """가른 부품 하나의 이름표를 형제를 모르고 줄인다(`_fit_part_label` 의 꼴)."""
    label = product_part_label(product, part)
    if width(label) <= unit_budget:
        return label
    ellipsis = BOTTLENECK_NAME_ELLIPSIS
    suffix = f" ({part})"
    room = unit_budget - width(suffix) - width(ellipsis)
    head: list[str] = []
    used = 0.0
    for character in product:
        character_units = width(character)
        if used + character_units > room:
            break
        head.append(character)
        used += character_units
    kept = "".join(head).rstrip()
    if kept:
        return f"{kept}{ellipsis}{suffix}"
    if width(f"{ellipsis}{suffix}") <= unit_budget:
        return f"{ellipsis}{suffix}"
    room = unit_budget - width(f"({ellipsis})")
    tail: list[str] = []
    used = 0.0
    for character in reversed(part):
        character_units = width(character)
        if used + character_units > room:
            break
        tail.append(character)
        used += character_units
    return f"({ellipsis}{''.join(reversed(tail)).lstrip()})"


def _truncate_to_units(text: str, unit_budget: float) -> str:
    """폭 예산에 들어가는 데까지만 남기고 말줄임을 붙인다.

    예산에서 말줄임 자신의 폭을 빼는 것은 **호출자 몫**이다 — 예산의 근거(월 칸 폭이냐
    라벨 칸 폭이냐)가 자리마다 다르고, 뺄셈을 여기로 옮기면 그 근거가 한 겹 가려진다.
    """
    kept: list[str] = []
    used = 0.0
    for character in text:
        character_units = _text_width_units(character)
        if used + character_units > unit_budget:
            break
        kept.append(character)
        used += character_units
    return "".join(kept) + BOTTLENECK_NAME_ELLIPSIS

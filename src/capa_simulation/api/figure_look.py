# Purpose: 새 화면 그림 겉의 값 표 한 벌과 그것으로 짓는 Plotly 견본 · Vega 설정.

"""그림 겉 한 원천(공통 부품 규격 K4 — `docs/react/kit/k04-figure-frame.md`).

새 서버가 굽는 그림은 엔진이 둘(Plotly 견본 `layout.template` · Vega 설정 `config`)이고, 두 엔진의
글꼴 · 글자 크기 · 글자색 · 격자색 · 범주 색 차례는 여기 표 하나(`FigureLook`)에서 읽는다. 그림
창구(`api/figures` · `api/vega_charts`)는 값을 적지 않고 `plotly_layout` · `vega_config` 를 부른다.

- 바탕은 지금 앱(Streamlit 1.63 프런트)이 `.streamlit/config.toml` 두 테마로 푼 값이다
  (`streamlit_look` — 색은 색 토큰 모듈의 `STREAMLIT_CHART_THEMES`).
- 엔진마다 다른 치수(여백 · 눈금 거리 · 범례 안 간격)는 그 엔진 꼴을 짓는 함수 안에 rem 값으로 둔다.

색 토큰 모듈은 Streamlit 을 끌어오므로 늘 함수 안에서 늦게 읽는다(기동 · 껍데기 길).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import cache
from typing import Any, Final, Literal

Mode = Literal["light", "dark"]
MODES: Final[tuple[Mode, ...]] = ("light", "dark")

# Streamlit 1.63 기본 글꼴(본문)과 config.toml `headingFont` 를 프런트가 이어 붙인 글 그대로.
STREAMLIT_BODY_FONT: Final = '"Source Sans", sans-serif, "Source Sans", sans-serif'
STREAMLIT_HEADING_FONT: Final = (
    "Noto Sans KR, Malgun Gothic, 'Apple SD Gothic Neo', sans-serif, \"Source Sans\", sans-serif"
)


@dataclass(frozen=True)
class StreamlitTheme:
    """테마 하나의 그림 색 — 자리표시 색 바꿈과 견본 기본값의 재료."""

    categorical: tuple[str, ...]
    sequential: tuple[str, ...]
    diverging: tuple[str, ...]
    increasing: str
    decreasing: str
    total: str
    # 축 눈금 선 · 격자(자리표시 35) · 흐린 글자(자리표시 36, gray70) · 범례 글자(자리표시 37,
    # gray90).
    grid: str
    faded: str
    legend: str
    background: str
    faded_05: str
    background_mix: str
    border: str
    heading: str
    body: str


@dataclass(frozen=True)
class FigureLook:
    """테마 하나의 그림 겉 한 벌 — 두 엔진이 같은 벌을 읽는다."""

    colors: StreamlitTheme
    body_font: str
    heading_font: str
    # 글자 크기 세 단(px) — 눈금 · 기본 글(Plotly 범례 · 풍선), 축 제목(Vega 범례), 그림 제목.
    tick_size: float
    label_size: float
    title_size: float


@cache
def streamlit_look(mode: Mode) -> FigureLook:
    """지금 앱이 그 테마로 그리는 겉 — 글자 크기는 기본 글자 14px 의 rem 값(0.75 · 0.875 · 1)."""
    from capa_simulation.api.react_tokens import chart_roles
    from capa_simulation.design import tokens

    roles = chart_roles(mode)
    values = dict(tokens.STREAMLIT_CHART_THEMES[mode])
    # 범주 · 연속 · 발산 칸은 그림 색 역할 벌(`react_tokens.chart_roles`)에서 — 같은 값.
    values.update(
        categorical=roles["categorical"],
        sequential=roles["sequential"],
        diverging=roles["diverging"],
    )
    return FigureLook(
        colors=StreamlitTheme(**values),
        body_font=STREAMLIT_BODY_FONT,
        heading_font=STREAMLIT_HEADING_FONT,
        tick_size=10.5,
        label_size=12.25,
        title_size=14,
    )


def figure_look(mode: Mode) -> FigureLook:
    """새 화면 그림이 읽는 겉."""
    return streamlit_look(mode)


# --------------------------------------------------------------------------- Plotly 견본
def plotly_layout(look: FigureLook) -> dict[str, Any]:
    """Streamlit 프런트가 견본 layout 에 얹는 기본값(`applyStreamlitThemeTemplateLayout` 꼴).

    간격은 rem → px(기본 글자 14px): twoXS 0.25 · sm 0.5 · xl 1.25 · twoXL 1.5."""
    palette = look.colors
    axis_title = {"font": {"color": palette.faded, "size": look.label_size}}
    tick_font = {"color": palette.faded, "size": look.tick_size}
    body_tick = {"family": look.body_font, "size": look.tick_size}
    return {
        "font": {
            "color": palette.faded,
            "family": look.body_font,
            "size": look.tick_size,
            "weight": 400,
        },
        "title": {
            "color": palette.heading,
            "subtitleColor": palette.body,
            "font": {
                "family": look.heading_font,
                "size": look.title_size,
                "color": palette.heading,
            },
            "pad": {"l": 3.5},
            "xanchor": "left",
            "x": 0,
        },
        "legend": {
            "title": {"font": {"size": look.tick_size, "color": palette.faded}, "side": "top"},
            "valign": "top",
            "bordercolor": "transparent",
            "borderwidth": 0,
            "font": {"size": look.tick_size, "color": palette.legend},
        },
        "paper_bgcolor": palette.background,
        "plot_bgcolor": palette.background,
        "yaxis": {
            "ticklabelposition": "outside",
            "zerolinecolor": palette.grid,
            "title": {**copy.deepcopy(axis_title), "standoff": 21},
            "tickcolor": palette.grid,
            "tickfont": dict(tick_font),
            "gridcolor": palette.grid,
            "minor": {"gridcolor": palette.grid},
            "automargin": True,
        },
        "xaxis": {
            "zerolinecolor": palette.grid,
            "gridcolor": palette.grid,
            "showgrid": False,
            "tickfont": dict(tick_font),
            "tickcolor": palette.grid,
            "title": {**copy.deepcopy(axis_title), "standoff": 17.5},
            "minor": {"gridcolor": palette.grid},
            "zeroline": False,
            "automargin": True,
            "rangeselector": {
                "bgcolor": palette.background,
                "bordercolor": palette.grid,
                "borderwidth": 1,
                "x": 0,
            },
        },
        "margin": {"pad": 7, "r": 0, "l": 0},
        "hoverlabel": {
            "bgcolor": palette.background,
            "bordercolor": palette.border,
            "font": {"color": palette.faded, "family": look.body_font, "size": look.tick_size},
        },
        "coloraxis": {
            "colorbar": {
                "thickness": 16,
                "xpad": 21,
                "ticklabelposition": "outside",
                "outlinecolor": "transparent",
                "outlinewidth": 8,
                "len": 0.75,
                "y": 0.5745,
                "title": copy.deepcopy(axis_title),
                "tickfont": dict(tick_font),
            }
        },
        "ternary": {
            "gridcolor": palette.faded,
            "bgcolor": palette.background,
            "title": {"font": {"family": look.body_font, "size": look.label_size}},
            "color": palette.faded,
            "aaxis": {
                "gridcolor": palette.faded,
                "linecolor": palette.faded,
                "tickfont": dict(body_tick),
            },
            "baxis": {
                "linecolor": palette.faded,
                "gridcolor": palette.faded,
                "tickfont": dict(body_tick),
            },
            "caxis": {
                "linecolor": palette.faded,
                "gridcolor": palette.faded,
                "tickfont": dict(body_tick),
            },
        },
    }


# --------------------------------------------------------------------------- Vega 설정
def vega_config(look: FigureLook) -> dict[str, Any]:
    """Streamlit 1.63 `applyStreamlitTheme` 의 결과 꼴. 간격은 이 앱 `baseFontSize = 14` 의 rem
    값이다(lg 1rem = 14 · sm 0.5rem = 7 · twoXS 0.25rem = 3.5, 그림 기본 높이 21.875rem = 306.25 ·
    폭 25rem = 350)."""
    palette = look.colors
    category = list(palette.categorical)
    ramp = list(palette.sequential)
    return {
        "font": look.body_font,
        "background": palette.background,
        "fieldTitle": "verbal",
        "autosize": {"type": "fit", "contains": "padding"},
        "title": {
            "align": "left",
            "anchor": "start",
            "color": palette.heading,
            "titleFontStyle": "normal",
            "fontWeight": 600,
            "fontSize": look.title_size,
            "orient": "top",
            "offset": 26,
        },
        "header": {
            "titleFontWeight": 400,
            "titleFontSize": look.title_size,
            "titleColor": palette.faded,
            "titleFontStyle": "normal",
            "labelFontSize": look.tick_size,
            "labelFontWeight": 400,
            "labelColor": palette.faded,
            "labelFontStyle": "normal",
        },
        "axis": {
            "labelFontSize": look.tick_size,
            "labelFontWeight": 400,
            "labelColor": palette.faded,
            "labelFontStyle": "normal",
            "titleFontWeight": 400,
            "titleFontSize": look.label_size,
            "titleColor": palette.faded,
            "titleFontStyle": "normal",
            "ticks": False,
            "gridColor": palette.grid,
            "domain": False,
            "domainWidth": 1,
            "domainColor": palette.grid,
            "labelFlush": True,
            "labelFlushOffset": 1,
            "labelBound": False,
            "labelLimit": 100,
            "titlePadding": 14,
            "labelPadding": 14,
            "labelSeparation": 3.5,
            "labelOverlap": True,
        },
        "legend": {
            "labelFontSize": look.label_size,
            "labelFontWeight": 400,
            "labelColor": palette.faded,
            "titleFontSize": look.label_size,
            "titleFontWeight": 400,
            "titleFontStyle": "normal",
            "titleColor": palette.faded,
            "titlePadding": 3.5,
            "labelPadding": 14,
            "columnPadding": 7,
            "rowPadding": 3.5,
            "padding": 7,
            "symbolStrokeWidth": 3.5,
        },
        "range": {
            "category": category,
            "diverging": list(palette.diverging),
            "ramp": ramp,
            "heatmap": list(ramp),
        },
        "view": {
            "columns": 1,
            "strokeWidth": 0,
            "stroke": "transparent",
            "continuousHeight": 306.25,
            "continuousWidth": 350,
        },
        "concat": {"columns": 1},
        "facet": {"columns": 1},
        "mark": {"tooltip": {"content": "encoding"}, "color": category[0]},
        "bar": {"binSpacing": 3.5, "discreteBandSize": {"band": 0.85}},
        "axisDiscrete": {"grid": False},
        "axisXPoint": {"grid": False},
        "axisTemporal": {"grid": False},
        "axisXBand": {"grid": False},
    }

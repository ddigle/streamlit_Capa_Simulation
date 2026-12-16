# Purpose: 새 화면 그림 겉의 값 표 한 벌과 그것으로 짓는 Plotly 견본 · Vega 설정.

"""그림 겉 한 원천(공통 부품 규격 K4 — `docs/react/kit/k04-figure-frame.md`).

새 서버가 굽는 그림은 엔진이 둘(Plotly 견본 `layout.template` · Vega 설정 `config`)이고, 두 엔진의
글꼴 · 글자 크기 · 글자색 · 격자색 · 범주 색 차례는 여기 표 하나(`FigureLook`)에서 읽는다. 그림
창구(`api/figures` · `api/vega_charts`)는 값을 적지 않고 `plotly_layout` · `vega_config` 를 부른다.

- 밝음은 지금 앱 겉 그대로(`streamlit_look`), 어둠은 그 위에 **막대 · 선 색 차례와 글자 크기, 그림
  바탕만** iX 값으로 바꾼다(`figure_look` — 값은 생성물 `gen/figure_ix.json`, 원천은 공통 부품 바탕
  토큰). 격자 · 글자색 · 판정 색은 두 테마 모두 그대로다.
- 그림 바탕은 화면 바탕과 한 색이라 어둠에서 그림 자리가 네모로 비치지 않는다. 그림 함수가 바로
  적은 바탕(종이 · 축 면 · 시트 구획 줄 면 · 꼬리표 바탕 · 조각 사이 틈)도 같은 색으로 바꾼다
  (`ground_colors` — 칸 면 · 머리 면 · 과거 면처럼 바탕과 다른 면과 글자색은 아니다).
- 그림 함수가 trace(막대 · 점 · 선 · 테두리)와 주석 글 조각에 바로 적은 계열 색(강조 계열 ·
  표준 · 실효 · 실적)도 어둠에서는 같은 색 차례의 자리로 바꾼다(`series_colors`). 막대처럼 넓은
  면의 강조 계열은 같은 계열의 한 단 어두운 색이다(`face_colors`). 뜻이 정해진
  색(판정 · 설비 상태 · 제품 · Qual)과 고른 달 · 고른 칸 표지(도형)는 아니다.
- 바탕은 지금 앱(Streamlit 1.63 프런트)이 `.streamlit/config.toml` 두 테마로 푼 값이다
  (`streamlit_look` — 색은 색 토큰 모듈의 `STREAMLIT_CHART_THEMES`).
- 엔진마다 다른 치수(여백 · 눈금 거리 · 범례 안 간격)는 그 엔진 꼴을 짓는 함수 안에 rem 값으로 둔다.

색 토큰 모듈은 Streamlit 을 끌어오므로 늘 함수 안에서 늦게 읽는다(기동 · 껍데기 길).
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any, Final, Literal

Mode = Literal["light", "dark"]
MODES: Final[tuple[Mode, ...]] = ("light", "dark")

# 어둠 그림이 읽는 iX 값 — `scripts/export_kit_tokens.py` 가 뽑는다(손대지 않음).
IX_FILE: Final = Path(__file__).resolve().parent / "gen" / "figure_ix.json"
# 견본 자리표시의 범주 칸 수 — 이보다 적으면 남는 자리가 "undefined" 가 되어 plotly.js 가 색 차례를
# 통째로 버린다(`figures.placeholder_colors`). 그래서 여섯 색을 되풀이해 채운다.
CATEGORY_SLOTS: Final = 10
# 그림 함수가 trace 에 바로 적는 계열 색 이름 — 색 차례의 첫 자리부터(강조 · 표준 · 실효 · 실적).
SERIES_TOKENS: Final = ("ACCENT", "SERIES_STANDARD", "SERIES_EFFECTIVE", "SERIES_ACTUAL")

# 넓은 면으로 그리는 것 — Plotly trace 종류 · Vega-Lite 표지 종류. 나머지는 선 · 점이다.
FACE_TRACES: Final = frozenset({"bar", "waterfall", "pie"})
FACE_MARKS: Final = frozenset({"bar", "area", "rect", "arc"})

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


@cache
def figure_look(mode: Mode) -> FigureLook:
    """새 화면 그림이 읽는 겉 — 밝음은 지금 앱 겉, 어둠은 색 차례 · 바탕 · 글자 크기만 iX."""
    look = streamlit_look(mode)
    if mode == "light":
        return look
    held = json.loads(IX_FILE.read_text(encoding="utf-8"))["dark"]
    colors = list(held["categorical"])
    slots = tuple(colors[index % len(colors)] for index in range(CATEGORY_SLOTS))
    return replace(
        look,
        colors=replace(look.colors, categorical=slots, background=held["background"]),
        tick_size=held["tick_size"],
        label_size=held["label_size"],
        title_size=held["title_size"],
    )


def keep_tick_size(template: dict[str, Any], mode: Mode, axis: str) -> None:
    """구운 견본에서 그 축의 눈금 글자만 지금 앱 크기로 둔다 — 글자 폭과 칸 폭을 재어 눈금을
    눕히거나 세우는 축(`autotickangles`)은 글자가 커지면 같은 창에서 눈금이 서고 그림 칸이
    낮아진다."""
    template["layout"][axis]["tickfont"]["size"] = streamlit_look(mode).tick_size


@cache
def series_colors(mode: Mode) -> Mapping[str, str]:
    """그림에 바로 적힌 계열 색(소문자) → 이 테마 색 차례의 색. 밝음은 빈 표(그대로 둔다)."""
    if mode == "light":
        return {}
    from capa_simulation.design import tokens

    order = figure_look(mode).colors.categorical
    return {
        str(tokens.palette_value(mode, name)).lower(): color
        for name, color in zip(SERIES_TOKENS, order, strict=False)
    }


@cache
def face_colors(mode: Mode) -> Mapping[str, str]:
    """막대처럼 넓은 면이 읽는 표 — 선 · 점의 표(`series_colors`)에서 첫 색(강조 계열)만 같은 계열의
    한 단 어두운 색이다(넓은 면에서는 첫 색이 화면에서 가장 밝은 곳이 된다)."""
    colors = series_colors(mode)
    if not colors:
        return colors
    held = json.loads(IX_FILE.read_text(encoding="utf-8"))["dark"]
    return {**colors, next(iter(colors)): str(held["face"])}


@cache
def ground_colors(mode: Mode) -> Mapping[str, str]:
    """그림에 바로 적힌 그림 바탕 색(소문자) → 이 테마의 바탕 색. 밝음은 빈 표(그대로 둔다).
    어둠에서는 강조 칠 위 글자색(`ACCENT_TEXT`)도 값이 같으므로 글자색 자리에는 쓰지 않는다."""
    if mode == "light":
        return {}
    from capa_simulation.design import tokens

    ground = str(tokens.palette_value(mode, "CHART_CANVAS")).lower()
    return {ground: figure_look(mode).colors.background}


def _swap(value: Any, colors: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        return colors.get(value.lower(), value)
    if isinstance(value, list):
        return [_swap(item, colors) for item in value]
    return value


def recolor_traces(traces: list[dict[str, Any]], mode: Mode) -> list[dict[str, Any]]:
    """Plotly trace 의 막대 · 점 · 선 색(`marker.color` · `line.color`)과 점 · 막대 테두리 색
    (`marker.line.color` — 선 색 테두리로 점을 가르거나 바탕 색으로 조각 사이를 트는 그림)만 계열
    색 · 바탕 색 표로 바꾼다. 막대는 넓은 면의 표(`face_colors`)를 읽는다."""
    if not series_colors(mode):
        return traces

    def painted(part: Any, colors: Mapping[str, str]) -> Any:
        if not isinstance(part, dict):
            return part
        made = dict(part)
        if "color" in made:
            made["color"] = _swap(made["color"], colors)
        if "line" in made:
            made["line"] = painted(made["line"], colors)
        return made

    def table(trace: Mapping[str, Any]) -> Mapping[str, str]:
        series = face_colors(mode) if trace.get("type") in FACE_TRACES else series_colors(mode)
        return {**series, **ground_colors(mode)}

    return [
        {
            key: painted(value, table(trace)) if key in ("marker", "line") else value
            for key, value in trace.items()
        }
        for trace in traces
    ]


def recolor_ground(layout: dict[str, Any], mode: Mode) -> dict[str, Any]:
    """Plotly 그림 layout 에 바로 적힌 바탕 색만 이 테마의 바탕으로 — 종이 · 축 면, 도형 면(시트
    구획 줄), 주석 바탕(꼬리표). 글자색 · 선 · 다른 면은 그대로다."""
    colors = ground_colors(mode)
    if not colors:
        return layout

    def painted(items: Any, key: str) -> Any:
        if not isinstance(items, list):
            return items
        return [
            {**item, key: _swap(item[key], colors)}
            if isinstance(item, dict) and key in item
            else item
            for item in items
        ]

    made = {
        key: _swap(value, colors) if key in ("paper_bgcolor", "plot_bgcolor") else value
        for key, value in layout.items()
    }
    for part, key in (("shapes", "fillcolor"), ("annotations", "bgcolor")):
        if part in made:
            made[part] = painted(made[part], key)
    return made


# 주석 글 안의 색 지시(`<span style="…color:#rrggbb…">`) — 바탕색(`background-color`)은 아니다.
_SPAN: Final = re.compile(r'<span style="[^"]*">')
_SPAN_COLOR: Final = re.compile(r"(?<![\w-])(color:\s*)(#[0-9a-fA-F]{6})\b")


def recolor_annotations(notes: list[Any], mode: Mode) -> list[Any]:
    """Plotly 주석 글 조각의 계열 색(선 · 점 곁 꼬리표 머리)만 같은 표로 바꾼다 — 곁의 선 · 표지와
    한 색이게. 주석 글꼴색(`font.color`)과 도형(고른 달 띠 · 고른 칸 테두리)은 그대로다."""
    colors = series_colors(mode)
    if not colors:
        return notes

    def painted(span: re.Match[str]) -> str:
        return _SPAN_COLOR.sub(lambda hit: hit[1] + colors.get(hit[2].lower(), hit[2]), span[0])

    return [
        {**note, "text": _SPAN.sub(painted, note["text"])}
        if isinstance(note, dict) and isinstance(note.get("text"), str)
        else note
        for note in notes
    ]


def recolor_vega(spec: Any, mode: Mode) -> Any:
    """Vega-Lite 명세의 계열 색(색 눈금 `range` · 표지 `color`)만 같은 표로 바꾼다. 표지가 막대처럼
    넓은 면인 칸은 넓은 면의 표(`face_colors`)를 읽는다."""

    def walk(node: Any, colors: Mapping[str, str]) -> Any:
        if isinstance(node, dict):
            mark = node.get("mark")
            kind = mark.get("type") if isinstance(mark, dict) else mark
            if isinstance(kind, str):
                colors = face_colors(mode) if kind in FACE_MARKS else series_colors(mode)
            return {
                key: _swap(item, colors)
                if key in ("range", "color") and isinstance(item, (str, list))
                else walk(item, colors)
                for key, item in node.items()
            }
        return [walk(item, colors) for item in node] if isinstance(node, list) else node

    return walk(spec, series_colors(mode)) if series_colors(mode) else spec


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

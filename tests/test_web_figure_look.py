# Purpose: 새 화면 그림 겉 값이 표 한 벌에만 있고 두 엔진(Plotly · Vega)이 그 표를 읽는지 지킨다.

"""그림 겉 한 원천(`api.figure_look` — 공통 부품 규격 K4).

- 그림 창구 둘(`api/figures` · `api/vega_charts`)의 소스에는 글자 크기 · 글꼴 낱값이 없다.
- 표의 값 하나를 바꾸면 Plotly 견본과 Vega 설정이 함께 바뀐다.
- 밝음은 지금 앱 겉 그대로이고, 어둠은 막대 · 선 색 차례와 글자 크기, 그림 바탕만 iX 원천 값이다
  (격자 · 글자색 · 판정 색 · 칸 면은 그대로). 어둠 그림 바탕은 화면 바탕과 한 색이다.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sys
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import pytest

from capa_simulation.api import figure_look, figures, vega_charts
from capa_simulation.design import tokens

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_kit_tokens as export  # noqa: E402

API = Path(figure_look.__file__).resolve().parent
# 글꼴 이름 · 글자 크기 낱값(사전 칸 `"size": 12` · `"labelFontSize": 12` · 이름 붙은 크기 상수).
LOOSE = re.compile(r'Source Sans|"(?:size|\w*[fF]ontSize)":\s*[\d.]+|^_\w+: Final = 1[\d.]+$', re.M)


def test_the_figure_windows_carry_no_font_or_size_literal() -> None:
    for name in ("figures.py", "vega_charts.py"):
        found = LOOSE.findall((API / name).read_text(encoding="utf-8"))
        assert found == [], f"{name}: 그림 겉 값은 figure_look 표에만 둔다 — {found}"
    assert LOOSE.findall((API / "figure_look.py").read_text(encoding="utf-8"))


@pytest.mark.parametrize("mode", figure_look.MODES)
def test_one_table_feeds_both_engines(mode: figure_look.Mode) -> None:
    look = figure_look.figure_look(mode)
    other = dataclasses.replace(
        look,
        body_font="DEMO",
        tick_size=91,
        label_size=92,
        title_size=93,
        colors=dataclasses.replace(look.colors, categorical=("red", "green"), grid="blue"),
    )
    plotly = figure_look.plotly_layout(other)
    vega = figure_look.vega_config(other)
    assert plotly["font"]["family"] == vega["font"] == "DEMO"
    assert plotly["yaxis"]["tickfont"]["size"] == vega["axis"]["labelFontSize"] == 91
    assert plotly["yaxis"]["title"]["font"]["size"] == vega["axis"]["titleFontSize"] == 92
    assert plotly["title"]["font"]["size"] == vega["title"]["fontSize"] == 93
    assert plotly["yaxis"]["gridcolor"] == vega["axis"]["gridColor"] == "blue"
    assert figures.placeholder_colors(other.colors)["#000001"] == vega["range"]["category"][0]
    for text in (json.dumps(plotly), json.dumps(vega)):
        assert str(look.tick_size) not in text


def test_the_windows_bake_the_table_of_the_asked_theme() -> None:
    for mode in figure_look.MODES:
        look = figure_look.figure_look(mode)
        assert figures.FIGURE_THEMES[mode] == look.colors
        assert vega_charts.FIGURE_VEGA_CONFIG[mode] == figure_look.vega_config(look)


# ------------------------------------------------------------------- 밝음 그대로 · 어둠만 iX
def test_light_is_the_current_look_and_dark_moves_only_the_series_order_and_sizes() -> None:
    assert figure_look.figure_look("light") == figure_look.streamlit_look("light")
    now, dark = figure_look.streamlit_look("dark"), figure_look.figure_look("dark")
    source = export.sources()["ix"]
    cats = [source["dark"][f"--t-cat-{number}"] for number in range(1, 7)]
    assert list(dark.colors.categorical) == cats + cats[:4]
    small = source["base"]["--t-type-small-size"]
    assert f"{dark.tick_size}px" == f"{dark.label_size}px" == small
    assert f"{dark.title_size}px" == source["base"]["--t-type-body-size"]
    # 그림 바탕 = 화면 바탕(테마 층이 잇는 --capa-surface-page · --capa-surface 의 원천).
    assert dark.colors.background == source["dark"]["--t-bg"] == source["dark"]["--t-layer-1"]
    # 나머지(글꼴 · 격자 · 글자색 · 연속 · 발산 · 증감)는 지금 앱 겉 그대로다.
    assert dataclasses.replace(
        dark,
        colors=dataclasses.replace(
            dark.colors,
            categorical=now.colors.categorical,
            background=now.colors.background,
        ),
        tick_size=now.tick_size,
        label_size=now.label_size,
        title_size=now.title_size,
    ) == (now)


def test_the_generated_figure_values_follow_the_kit_source() -> None:
    (name,) = export.render_figures()
    path = export.FIGURE_DIR / name
    assert path == figure_look.IX_FILE
    assert path.read_text(encoding="utf-8") == export.render_figures()[name], (
        "python scripts/export_kit_tokens.py 로 다시 뽑는다"
    )


def _payload(mode: figure_look.Mode) -> tuple[dict[str, Any], dict[str, Any]]:
    """계열 색 · 판정 색 · 손으로 그은 도형을 함께 지닌 합성 그림 — (지은 그대로, 창구 덩이)."""
    import streamlit.elements.plotly_chart  # noqa: F401 — 「streamlit」 견본을 깐다

    def build() -> go.Figure:
        figure = go.Figure(
            [
                go.Bar(x=[1, 2], y=[3, 4], marker={"color": tokens.ACCENT}),
                go.Scatter(
                    x=[1, 2],
                    y=[3, 4],
                    line={"color": tokens.SERIES_STANDARD},
                    marker={"color": [tokens.ACCENT, tokens.STATUS_WARNING]},
                ),
                go.Scatter(x=[1], y=[1], mode="text", textfont={"color": tokens.ACCENT}),
                go.Bar(x=[1], y=[1], marker={"color": [tokens.STATUS_SECURE]}),
            ]
        )
        figure.add_vrect(x0=0, x1=1, fillcolor=tokens.ACCENT, opacity=0.1)
        return figure

    figure = figures.build_in_mode(mode, build)
    return figures.spec_of(figure), figures.figure_payload(figure, mode=mode, config={})


def test_dark_swaps_only_series_colours_and_light_stays_as_built() -> None:
    built, payload = _payload("light")
    assert payload["data"] == built["data"]
    built, payload = _payload("dark")
    cats = figure_look.figure_look("dark").colors.categorical
    warning = tokens.palette_value("dark", "STATUS_WARNING")
    # 막대(넓은 면)의 첫 색은 선 · 점과 같은 계열의 한 단 어두운 색 — iX 밝은 테마의 첫 색이다.
    face = export.sources()["ix"]["light"]["--t-cat-1"]
    assert payload["data"][0]["marker"]["color"] == face != cats[0]
    assert payload["data"][1]["line"]["color"] == cats[1]
    assert payload["data"][1]["marker"]["color"] == [cats[0], warning]
    # 글자색 · 판정 색 · 축 · 도형은 지은 그대로다.
    assert payload["data"][2:] == built["data"][2:]
    for part in ("shapes", "xaxis", "yaxis"):
        assert payload["layout"].get(part) == built["layout"].get(part)


def _ground_places(payload: dict[str, Any], color: str) -> set[str]:
    return _series_places(payload, {color.lower()})


def test_dark_figure_ground_is_the_page_ground_everywhere_it_was_written() -> None:
    """그림 함수가 바로 적은 바탕(종이 · 축 면 · 구획 줄 면 · 꼬리표 바탕 · 조각 사이 틈)이 어둠에서
    함께 바뀐다. 칸 면처럼 바탕과 다른 면과, 바탕과 값이 같은 글자색(강조 칠 위 글)은 그대로다."""
    import streamlit.elements.plotly_chart  # noqa: F401 — 「streamlit」 견본을 깐다

    def build() -> go.Figure:
        figure = go.Figure(
            [
                go.Bar(x=[1], y=[1], marker={"line": {"color": tokens.CHART_CANVAS, "width": 1}}),
                go.Scatter(x=[1], y=[1], mode="text", textfont={"color": tokens.ACCENT_TEXT}),
            ]
        )
        figure.add_shape(type="rect", fillcolor=tokens.CHART_CANVAS)
        figure.add_shape(type="rect", fillcolor=tokens.SURFACE)
        figure.add_annotation(
            x=1, y=1, text="글", bgcolor=tokens.CHART_CANVAS, font={"color": tokens.ACCENT_TEXT}
        )
        figure.update_layout(paper_bgcolor=tokens.CHART_CANVAS, plot_bgcolor=tokens.CHART_CANVAS)
        return figure

    old = str(tokens.palette_value("dark", "CHART_CANVAS"))
    new = figure_look.figure_look("dark").colors.background
    text = {"/data/#/textfont/color", "/layout/annotations/#/font/color"}
    ground = {
        "/data/#/marker/line/color",
        "/layout/shapes/#/fillcolor",
        "/layout/annotations/#/bgcolor",
        "/layout/paper_bgcolor",
        "/layout/plot_bgcolor",
    }
    figure = figures.build_in_mode("dark", build)
    # 어둠에서 바탕과 강조 칠 위 글자색은 값이 같다 — 그래서 색이 아니라 자리로 가린다.
    assert old == tokens.palette_value("dark", "ACCENT_TEXT")
    assert _ground_places(figures.spec_of(figure), old) == ground | text
    payload = figures.figure_payload(figure, mode="dark", config={})
    assert _ground_places(payload, old) == text
    assert _ground_places(payload, new) == ground
    assert payload["layout"]["shapes"][1]["fillcolor"] == tokens.palette_value("dark", "SURFACE")
    assert payload["layout"]["template"]["layout"]["paper_bgcolor"] == new
    assert vega_charts.FIGURE_VEGA_CONFIG["dark"]["background"] == new

    light = figures.build_in_mode("light", build)
    built, payload = figures.spec_of(light), figures.figure_payload(light, mode="light", config={})
    for part in ("paper_bgcolor", "plot_bgcolor", "shapes", "annotations"):
        assert payload["layout"][part] == built["layout"][part]


def test_the_figure_ground_is_not_shared_with_other_surfaces() -> None:
    """바탕으로 바꾸는 색은 칸 면 · 머리 면 · 과거 면 같은 다른 면과 값이 겹치지 않는다."""
    (ground,) = figure_look.ground_colors("dark")
    assert figure_look.ground_colors("light") == {}
    for name in (
        "SURFACE",
        "SURFACE_SUBTLE",
        "SURFACE_CLASSIFICATION",
        "SURFACE_CLASSIFICATION_GROUP",
        "SURFACE_YEAR_TOTAL",
        "SURFACE_PAST",
        "HEADER_BACKGROUND",
        "BAR_TRACK",
        "BORDER",
        "TEXT",
    ):
        assert str(tokens.palette_value("dark", name)).lower() != ground, name


def _constraint_chart() -> go.Figure:
    """제약 시뮬레이션 월별 확보율 — 기준이 HOME(경고 점의 선 색 테두리) · 고른 달 · 비중대로."""
    from test_constraint_simulation import _run
    from test_constraint_simulation_figures import _home_labels

    from capa_simulation.components.constraint_simulation_figures import rate_figure

    result = _run()
    return rate_figure(
        result,
        _home_labels(result),
        selected_month=result.months[0].month,
        show_proportional=True,
    )


def _cumulative_chart() -> go.Figure:
    """필요 단축 누적 진척 「주차별」 — 줄어든 주의 ▼ 표지와 곁 꼬리표가 선 색이다."""
    from test_shortening_cumulative_tags import _changes, _label, _log

    from capa_simulation.components.shortening_cumulative import weekly_figure

    return weekly_figure(_log(), _changes(), label=_label)


def _series_places(payload: dict[str, Any], colors: set[str]) -> set[str]:
    """견본 밖에서 그 색이 선 자리(차례 번호는 `#`)."""
    found: set[str] = set()

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if key != "template":
                    walk(item, f"{path}/{key}")
        elif isinstance(node, list):
            for item in node:
                walk(item, f"{path}/#")
        elif isinstance(node, str):
            if colors & {hit.lower() for hit in re.findall(r"#[0-9a-fA-F]{6}", node)}:
                found.add(path)

    walk({"data": payload["data"], "layout": payload["layout"]}, "")
    return found


@pytest.mark.parametrize(
    ("build", "swapped", "kept"),
    [
        (
            _constraint_chart,
            {"/data/#/line/color", "/data/#/marker/color/#", "/data/#/marker/line/color/#"},
            {"/layout/shapes/#/fillcolor"},
        ),
        (
            _cumulative_chart,
            {"/data/#/line/color", "/data/#/marker/color/#", "/layout/annotations/#/text"},
            set(),
        ),
    ],
)
def test_dark_leaves_no_half_swapped_series_colour(
    build: Any, swapped: set[str], kept: set[str]
) -> None:
    """선 색으로 그린 것(선 · 점 · 테두리 · 곁 꼬리표 글)은 어둠에서 함께 바뀐다 — 옛 계열 색은 고른
    달 띠(도형)에만 남는다. 밝음은 지은 그대로다."""
    import streamlit.elements.plotly_chart  # noqa: F401 — 「streamlit」 견본을 깐다

    old = set(figure_look.series_colors("dark"))
    new = set(figure_look.series_colors("dark").values())
    figure = figures.build_in_mode("dark", build)
    assert _series_places(figures.spec_of(figure), old) == swapped | kept, "그림이 바뀌었다"
    payload = figures.figure_payload(figure, mode="dark", config={})
    assert _series_places(payload, old) == kept
    assert _series_places(payload, new) == swapped

    light = figures.build_in_mode("light", build)
    built, payload = figures.spec_of(light), figures.figure_payload(light, mode="light", config={})
    built["layout"].pop("template")
    payload["layout"].pop("template")
    assert (payload["data"], payload["layout"]) == (built["data"], built["layout"])


def test_the_span_swap_reads_only_text_colours() -> None:
    accent, warning = (tokens.palette_value("dark", n) for n in ("ACCENT", "STATUS_WARNING"))
    first = figure_look.figure_look("dark").colors.categorical[0]
    notes = [
        {"text": f'<span style="font-size:11px;color:{accent}"><b>▼</b></span> {accent}'},
        {"text": f'<span style="color:{warning}">▲</span>', "font": {"color": accent}},
        {"text": f'<span style="background-color:{accent}">■</span>'},
        {"x": 1},
    ]
    made = figure_look.recolor_annotations(notes, "dark")
    assert made[0] == {
        "text": f'<span style="font-size:11px;color:{first}"><b>▼</b></span> {accent}'
    }
    assert made[1:] == notes[1:]
    assert figure_look.recolor_annotations(notes, "light") is notes


def test_dark_vega_swaps_only_the_series_range() -> None:
    accent, warning = (tokens.palette_value("dark", n) for n in ("ACCENT", "STATUS_WARNING"))
    spec = {
        "mark": {"type": "bar", "color": accent},
        "encoding": {
            "color": {"field": "상태", "scale": {"domain": ["DEMO"], "range": [accent, warning]}},
            "text": {"value": accent},
        },
    }
    cats = figure_look.figure_look("dark").colors.categorical
    face = figure_look.face_colors("dark")[accent.lower()]
    made = figure_look.recolor_vega(spec, "dark")
    assert made["mark"]["color"] == face
    assert made["encoding"]["color"]["scale"]["range"] == [face, warning]
    assert made["encoding"]["color"]["scale"]["domain"] == ["DEMO"]
    assert made["encoding"]["text"] == {"value": accent}
    # 겹친 그림은 칸마다 제 표지를 본다 — 선은 iX 색, 막대는 한 단 어두운 색.
    layered = {"layer": [spec, {**spec, "mark": {"type": "line"}}, {**spec, "mark": "line"}]}
    ranges = [
        unit["encoding"]["color"]["scale"]["range"][0]
        for unit in figure_look.recolor_vega(layered, "dark")["layer"]
    ]
    assert ranges == [face, cats[0], cats[0]]
    assert figure_look.recolor_vega(spec, "light") == spec


def test_series_colours_are_not_shared_with_the_palettes_that_carry_meaning() -> None:
    """어둠에서 바꾸는 계열 색 넷은 뜻이 정해진 색(판정 · 설비 상태 · 제품 · Qual · 재공 · 증감)과
    값이 겹치지 않는다 — 겹치면 뜻 있는 막대까지 함께 바뀐다."""
    swapped = set(figure_look.series_colors("dark"))
    assert len(swapped) == len(figure_look.SERIES_TOKENS)

    def flat(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value.lower()]
        items = value.values() if isinstance(value, dict) else value
        return [color for item in items for color in flat(item)]

    for name in (
        "STATUS_SECURE",
        "STATUS_WARNING",
        "STATUS_SHORTAGE",
        "EQUIPMENT_STAGE_COLORS",
        "QUAL_CONFIRMATION_COLORS",
        "PRODUCT_SHARE_COLORS",
        "PRODUCT_SHARE_OTHER",
        "HOME_SHARE_COLORS",
        "DELTA_AREA_DECREASE",
        "DELTA_AREA_INCREASE",
        "WIP_HELD",
        "WIP_INFLOW",
        "BORDER_STRONG",
        "TEXT_MUTED",
        "LINE",
    ):
        assert not swapped & set(flat(tokens.palette_value("dark", name))), name

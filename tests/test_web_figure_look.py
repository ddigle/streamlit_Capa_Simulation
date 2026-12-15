# Purpose: 새 화면 그림 겉 값이 표 한 벌에만 있고 두 엔진(Plotly · Vega)이 그 표를 읽는지 지킨다.

"""그림 겉 한 원천(`api.figure_look` — 공통 부품 규격 K4).

- 그림 창구 둘(`api/figures` · `api/vega_charts`)의 소스에는 글자 크기 · 글꼴 낱값이 없다.
- 표의 값 하나를 바꾸면 Plotly 견본과 Vega 설정이 함께 바뀐다.
- 밝음은 지금 앱 겉 그대로이고, 어둠은 막대 · 선 색 차례와 글자 크기만 iX 원천 값이다(바탕 · 격자 ·
  글자색 · 판정 색은 그대로).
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
    # 나머지(글꼴 · 바탕 · 격자 · 글자색 · 연속 · 발산 · 증감)는 지금 앱 겉 그대로다.
    assert dataclasses.replace(
        dark,
        colors=dataclasses.replace(dark.colors, categorical=now.colors.categorical),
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
    assert payload["data"][0]["marker"]["color"] == cats[0]
    assert payload["data"][1]["line"]["color"] == cats[1]
    assert payload["data"][1]["marker"]["color"] == [cats[0], warning]
    # 글자색 · 판정 색 · 축 · 도형은 지은 그대로다.
    assert payload["data"][2:] == built["data"][2:]
    for part in ("shapes", "xaxis", "yaxis"):
        assert payload["layout"].get(part) == built["layout"].get(part)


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
    made = figure_look.recolor_vega(spec, "dark")
    assert made["mark"]["color"] == cats[0]
    assert made["encoding"]["color"]["scale"]["range"] == [cats[0], warning]
    assert made["encoding"]["color"]["scale"]["domain"] == ["DEMO"]
    assert made["encoding"]["text"] == {"value": accent}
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

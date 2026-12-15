# Purpose: 새 화면 그림 겉 값이 표 한 벌에만 있고 두 엔진(Plotly · Vega)이 그 표를 읽는지 지킨다.

"""그림 겉 한 원천(`api.figure_look` — 공통 부품 규격 K4).

- 그림 창구 둘(`api/figures` · `api/vega_charts`)의 소스에는 글자 크기 · 글꼴 낱값이 없다.
- 표의 값 하나를 바꾸면 Plotly 견본과 Vega 설정이 함께 바뀐다.
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest

from capa_simulation.api import figure_look, figures, vega_charts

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

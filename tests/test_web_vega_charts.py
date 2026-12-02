# Purpose: 새 서버 Altair 그림 꼴(명세 · 자료 · 테마 설정)이 지금 st.altair_chart 와 같은지 지킨다.

"""새 서버 Altair 그림 창구 꼴(`api.vega_charts`) — 2026-12-02 끝 검토 R7 (가).

지킬 것은 셋이다.

1. 명세는 지금 앱 그림 칸이 싣는 명세와 같다 — Streamlit 1.63 의 같은 손질
   (`_convert_altair_to_vega_lite_spec` · `_prepare_vega_lite_spec` · `_marshall_chart_data` ·
   `_stabilize_vega_json_spec`)을 거친 명세와 자료 이름만 빼고 글자째 같다.
2. 가용설비 주차 막대는 지금 화면 함수(`equipment_explorer._availability`)가
   `st.altair_chart` 에 넘기는 그림과 같은 그림이다(밝게 · 어둡게 — 토큰 색은 그 테마로).
3. 테마 설정의 바탕 · 제목 색 · 범주 색은 `.streamlit/config.toml` 값이다(지금 앱이 vega-embed 에
   넘긴 값을 뜬 것 — 설정이 바뀌면 다시 떠야 한다).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Literal

import pandas as pd
import pytest
import streamlit as st

from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import vega_charts

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _trend(weeks: int = 3) -> pd.DataFrame:
    starts = pd.date_range("2026-11-02", periods=weeks, freq="7D")
    return pd.DataFrame(
        {
            "주차시작일": starts,
            "Weeknum": [f"26-W{45 + i}" for i in range(weeks)],
            "가용대수": [10.5 + i for i in range(weeks)],
            "비가동대수": [1.0, 0.0, 2.25][:weeks],
        }
    )


def _named(spec: dict[str, Any], names: list[str]) -> str:
    text = json.dumps(spec, ensure_ascii=False)
    for index, name in enumerate(names):
        text = text.replace(json.dumps(name), json.dumps(f"#{index}"))
    return text


def _streamlit_marshalled(chart: Any) -> tuple[dict[str, Any], list[str]]:
    """Streamlit 1.63 이 `st.altair_chart(chart, width="stretch")` 로 그림 칸에 싣는 명세 ·
    자료 이름."""
    from streamlit.elements import vega_charts as st_vega
    from streamlit.proto.VegaLiteChart_pb2 import VegaLiteChart

    spec = st_vega._convert_altair_to_vega_lite_spec(chart)
    spec = st_vega._prepare_vega_lite_spec(spec, True)
    proto = VegaLiteChart()
    st_vega._marshall_chart_data(proto, spec, None)
    stable = json.loads(st_vega._stabilize_vega_json_spec(json.dumps(spec)))
    return stable, [dataset.name for dataset in proto.datasets]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_weekly_spec_is_what_streamlit_puts_in_the_chart_element(
    mode: Literal["light", "dark"],
) -> None:
    from capa_simulation.api import figures

    chart = figures.build_in_mode(mode, lambda: view.weekly_chart(_trend()))
    theirs, their_names = _streamlit_marshalled(chart)
    payload = view.weekly_figure(_trend(), mode)
    ours = payload["spec"]
    assert _named(ours, list(payload["datasets"])) == _named(theirs, their_names)
    # 자료는 그 이름 하나 — 행은 긴 꼴(주차시작일 · Weeknum · 상태 · 대수), 날짜는 ISO 글.
    (rows,) = payload["datasets"].values()
    assert list(rows[0]) == ["주차시작일", "Weeknum", "상태", "대수"]
    assert rows[0]["주차시작일"] == "2026-11-02"
    assert [row["상태"] for row in rows] == ["가용대수"] * 3 + ["비가동대수"] * 3
    assert payload["config"] == vega_charts.STREAMLIT_VEGA_CONFIG[mode]
    assert payload["chart"]["theme"] == mode
    assert payload["chart"]["padding_bottom"] == 20


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_weekly_chart_is_the_chart_the_current_page_draws(
    mode: Literal["light", "dark"], monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 화면 함수가 `st.altair_chart` 에 넘긴 그림과 새 서버 그림이 같은 명세다(같은 주 ·
    테마)."""
    from capa_simulation.api import figures
    from capa_simulation.components import equipment_explorer

    trend = _trend()
    weekly = trend.assign(
        공정소분류="DEMO-P",
        주차종료일=trend["주차시작일"] + pd.Timedelta(days=6),
        총대수=trend["가용대수"] + trend["비가동대수"],
        기존보유대수=0.0,
        추가설비대수=0.0,
    )
    drawn: list[Any] = []
    monkeypatch.setattr(
        equipment_explorer, "get_weekly_equipment_availability", lambda *a, **k: weekly
    )
    monkeypatch.setattr(equipment_explorer, "render_heading_value", lambda *a, **k: None)
    monkeypatch.setattr(st, "altair_chart", lambda chart, **_: drawn.append(chart))

    def draw() -> None:
        equipment_explorer._availability(
            pd.DataFrame(),
            pd.DataFrame(),
            pd.DataFrame(),
            start=date(2026, 11, 1),
            end=date(2026, 11, 30),
            view="주차별 추이",
            expression="차트",
        )

    figures.build_in_mode(mode, draw)
    (current,) = drawn
    theirs, their_names = _streamlit_marshalled(current)
    payload = view.weekly_figure(trend, mode)
    assert _named(payload["spec"], list(payload["datasets"])) == _named(theirs, their_names)


def _config_toml() -> dict[str, dict[str, str]]:
    """`.streamlit/config.toml` 의 `[theme]` · `[theme.dark]` 에서 쓰는 열쇠만(파이썬 3.10 —
    작은 읽개)."""
    tables: dict[str, dict[str, str]] = {}
    current = ""
    for raw in (
        (PROJECT_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8").splitlines()
    ):
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            continue
        match = re.match(r"^(\w+)\s*=\s*(.+)$", line)
        if match and current in ("theme", "theme.dark"):
            tables.setdefault(current, {})[match.group(1)] = match.group(2)
    return tables


def test_the_theme_config_follows_the_streamlit_theme_settings() -> None:
    toml = _config_toml()
    for mode, table in (("light", "theme"), ("dark", "theme.dark")):
        config = vega_charts.STREAMLIT_VEGA_CONFIG[mode]
        values = toml[table]
        assert config["background"] == json.loads(values["backgroundColor"])
        assert config["title"]["color"] == json.loads(values["textColor"])
        assert config["range"]["category"] == json.loads(values["chartCategoricalColors"])
        assert config["mark"]["color"] == config["range"]["category"][0]
    # 글자 크기는 baseFontSize 의 rem 값(twoSm 0.75 · sm 0.875 · md 1).
    base = float(toml["theme"]["baseFontSize"])
    light = vega_charts.STREAMLIT_VEGA_CONFIG["light"]
    assert light["axis"]["labelFontSize"] == base * 0.75
    assert light["axis"]["titleFontSize"] == base * 0.875
    assert light["title"]["fontSize"] == base


def test_a_null_legend_title_becomes_a_blank_and_autosize_fits_the_padding() -> None:
    spec, datasets = vega_charts.vega_lite_spec(view.weekly_chart(_trend(2)))
    assert spec["encoding"]["color"]["legend"]["title"] == " "
    assert spec["autosize"] == {"type": "fit", "contains": "padding"}
    assert "datasets" not in spec and len(datasets) == 1
    # 기본 Altair 견본(폭 · 높이 기본값)은 끈 채 짓는다 — 명세에 config 가 없다.
    assert "config" not in spec

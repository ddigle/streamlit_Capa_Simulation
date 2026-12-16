# Purpose: 새 서버 Altair 그림(명세 · 자료 · 설정 · 부름 꼴)이 지금 st.altair_chart 와 같은지 본다.

"""새 서버 Altair 그림 창구 꼴(`api.vega_charts`) — 2026-12-02 끝 검토 R7 (가).

지킬 것은 넷이다.

1. 명세는 지금 앱 그림 칸이 싣는 명세와 같다 — Streamlit 1.63 의 같은 손질
   (`_convert_altair_to_vega_lite_spec` · `_prepare_vega_lite_spec` · `_marshall_chart_data` ·
   `_stabilize_vega_json_spec`)을 거친 명세와 자료 이름만 빼고 글자째 같다.
2. 가용설비 주차 막대 · 호기 현황 상태 분포 · Qual상태 분포 · 단계 전환 막대는 지금 화면 함수
   (`equipment_explorer._availability` · `_count_chart` · `_transitions`)가 `st.altair_chart` 에
   넘기는 그림과 같은 그림이다(밝게 · 어둡게 — 토큰 색은 그 테마로).
3. 테마 설정의 바탕 · 제목 색 · 범주 색은 `.streamlit/config.toml` 값이다(지금 앱이 vega-embed 에
   넘긴 값을 뜬 것 — 설정이 바뀌면 다시 떠야 한다).
4. 그림 덩이(주차 막대 · 호기 현황 상태 분포 · 단계 전환 · Qual상태 분포)의 설정(`config` —
   잎 전부) · 아래 여백(`chart.padding_bottom`) · 부름 꼴(`chart.embed`)은 지금 앱 브라우저가
   vega-embed 에 넘긴 값(머리 없는 Chrome 으로 받아 적은 고정 사본
   `fixtures/web_figures/streamlit_vega_embed.json` — 밝게 · 어둡게)과 같다. 지문 대조는
   브라우저가 까는 이 값을 보지 못하고(AppTest 에는 그림 칸 명세뿐) 밝게만 뜨므로 여기가 그물이다.
   사본이 뜬 때의 Streamlit 판 · config.toml 테마 표와 지금이 다르면 다시 받아 적게 멈춘다.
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
from capa_simulation.api import equipment_main_view as main
from capa_simulation.api import figure_look, vega_charts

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


def _counts() -> pd.DataFrame:
    """호기 현황 상태 분포 자료(지금 `_render_result` 의 counts 꼴 — 상태 차례 · 설비대수)."""
    from capa_simulation.services.equipment_contract import EQUIPMENT_STATUSES

    return pd.DataFrame(
        {
            "상태": list(EQUIPMENT_STATUSES),
            "설비대수": [float(index) + 0.5 for index in range(len(EQUIPMENT_STATUSES))],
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
    # 어둠은 막대 · 선의 계열 색만 새 화면 색 차례다(`figure_look.recolor_vega`) — 나머지는 같다.
    theirs = figure_look.recolor_vega(theirs, mode)
    assert _named(ours, list(payload["datasets"])) == _named(theirs, their_names)
    # 자료는 그 이름 하나 — 행은 긴 꼴(주차시작일 · Weeknum · 상태 · 대수), 날짜는 ISO 글.
    (rows,) = payload["datasets"].values()
    assert list(rows[0]) == ["주차시작일", "Weeknum", "상태", "대수"]
    assert rows[0]["주차시작일"] == "2026-11-02"
    assert [row["상태"] for row in rows] == ["가용대수"] * 3 + ["비가동대수"] * 3
    assert payload["config"] == vega_charts.FIGURE_VEGA_CONFIG[mode]
    assert payload["chart"]["theme"] == mode
    assert payload["chart"]["padding_bottom"] == 20


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_weekly_chart_is_the_chart_the_current_page_draws(
    mode: Literal["light", "dark"], monkeypatch: pytest.MonkeyPatch
) -> None:
    """지금 화면 함수가 `st.altair_chart` 에 넘긴 그림과 새 서버 그림이 같은 명세다(같은 주 ·
    테마). 부름 인자는 폭 맞춤뿐이고 테마는 기본(`"streamlit"`)이다 — 브라우저가 Streamlit 그림
    설정을 까는 조건이라, 받아 적은 고정 사본(아래 4)이 이 그림 칸의 값이다."""
    import inspect

    from capa_simulation.api import figures
    from capa_simulation.components import equipment_explorer

    assert inspect.signature(st.altair_chart).parameters["theme"].default == "streamlit"
    trend = _trend()
    weekly = trend.assign(
        공정소분류="DEMO-P",
        주차종료일=trend["주차시작일"] + pd.Timedelta(days=6),
        총대수=trend["가용대수"] + trend["비가동대수"],
        기존보유대수=0.0,
        추가설비대수=0.0,
    )
    drawn: list[Any] = []
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        equipment_explorer, "get_weekly_equipment_availability", lambda *a, **k: weekly
    )
    monkeypatch.setattr(equipment_explorer, "render_heading_value", lambda *a, **k: None)

    def record(chart: Any, **kwargs: Any) -> None:
        drawn.append(chart)
        calls.append(kwargs)

    monkeypatch.setattr(st, "altair_chart", record)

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
    assert calls == [{"width": "stretch"}]
    theirs, their_names = _streamlit_marshalled(current)
    payload = view.weekly_figure(trend, mode)
    theirs = figure_look.recolor_vega(theirs, mode)
    assert _named(payload["spec"], list(payload["datasets"])) == _named(theirs, their_names)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_status_bar_is_the_chart_the_current_page_draws(
    mode: Literal["light", "dark"], monkeypatch: pytest.MonkeyPatch
) -> None:
    """호기 현황 › 상태 분포 — 지금 `_count_chart` 가 `st.altair_chart` 에 넘긴 그림(그 테마의
    상태색)과 새 서버 그림이 Streamlit 이 그림 칸에 싣는 명세로 같다. 범례 없음(`legend=None`)도
    그대로 간다."""
    from capa_simulation.api import figures
    from capa_simulation.components import equipment_explorer
    from capa_simulation.design import tokens

    drawn: list[Any] = []
    calls: list[dict[str, Any]] = []

    def record(chart: Any, **kwargs: Any) -> None:
        drawn.append(chart)
        calls.append(kwargs)

    monkeypatch.setattr(st, "altair_chart", record)
    figures.build_in_mode(
        mode,
        lambda: equipment_explorer._count_chart(_counts(), "상태", tokens.EQUIPMENT_STAGE_COLORS),
    )
    (current,) = drawn
    assert calls == [{"width": "stretch"}]
    theirs, their_names = _streamlit_marshalled(current)
    payload = main.status_figure(_counts(), mode)
    assert _named(payload["spec"], list(payload["datasets"])) == _named(theirs, their_names)
    assert payload["spec"]["encoding"]["color"]["legend"] is None
    (rows,) = payload["datasets"].values()
    assert [row["설비대수"] for row in rows] == _counts()["설비대수"].tolist()
    assert payload["chart"]["theme"] == mode


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_qual_bar_is_the_chart_the_current_page_draws(
    mode: Literal["light", "dark"], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Qual 일정 › Qual상태 분포 — 지금 `_count_chart(counts, "Qual상태",
    QUAL_CONFIRMATION_COLORS)` 가 `st.altair_chart` 에 넘긴 그림(그 테마의 확정 상태색)과 새 서버
    `qual_chart` 가 Streamlit 이 그림 칸에 싣는 명세로 같다(7차 반박 F4 — 설정 밖 명세 잎은 지문만
    지키던 것)."""
    from capa_simulation.api import equipment_explore_views as more
    from capa_simulation.api import figures
    from capa_simulation.components import equipment_explorer
    from capa_simulation.design import tokens

    drawn: list[Any] = []
    monkeypatch.setattr(st, "altair_chart", lambda chart, **kwargs: drawn.append((chart, kwargs)))
    counts = pd.DataFrame(
        {"Qual상태": ["계획", "확정", "완료", "지연"], "설비대수": [2.0, 1.0, 0.5, 0.0]}
    )
    figures.build_in_mode(
        mode,
        lambda: equipment_explorer._count_chart(
            counts, "Qual상태", tokens.QUAL_CONFIRMATION_COLORS
        ),
    )
    ((current, kwargs),) = drawn
    assert kwargs == {"width": "stretch"}
    theirs, their_names = _streamlit_marshalled(current)
    chart = figures.build_in_mode(mode, lambda: more.qual_chart(counts))
    ours, our_names = _streamlit_marshalled(chart)
    assert _named(ours, our_names) == _named(theirs, their_names)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_transition_bar_is_the_chart_the_current_page_draws(
    mode: Literal["light", "dark"], monkeypatch: pytest.MonkeyPatch
) -> None:
    """단계 전환 › 단계별 건수 — 지금 `_transitions(…, view="단계별 건수", expression="그림")` 이
    `st.altair_chart` 에 넘긴 그림(합성 데모 fleet 의 전환 · 그 테마의 일정 상태색)과 새 서버
    `transition_chart` 가 같은 자료로 Streamlit 이 그림 칸에 싣는 명세가 같다(7차 반박 F4 — 축 글자
    크기 · 막대 크기 같은 설정 밖 잎)."""
    from capa_simulation.api import equipment_explore_views as more
    from capa_simulation.api import figures
    from capa_simulation.components import equipment_explorer
    from capa_simulation.services.equipment_samples import sample_equipment_master

    drawn: list[Any] = []
    monkeypatch.setattr(st, "altair_chart", lambda chart, **kwargs: drawn.append((chart, kwargs)))
    anchor = date(2026, 11, 2)
    figures.build_in_mode(
        mode,
        lambda: equipment_explorer._transitions(
            sample_equipment_master(anchor_date=anchor),
            start=date(2026, 1, 1),
            end=date(2027, 12, 31),
            as_of=anchor,
            view="단계별 건수",
            expression="그림",
            stages=(),
            schedule="전체",
            confirmations=(),
        ),
    )
    ((current, kwargs),) = drawn
    assert kwargs == {"width": "stretch"}
    summary = current.data
    assert isinstance(summary, pd.DataFrame) and len(summary) > 1
    theirs, their_names = _streamlit_marshalled(current)
    chart = figures.build_in_mode(mode, lambda: more.transition_chart(summary))
    ours, our_names = _streamlit_marshalled(chart)
    assert _named(ours, our_names) == _named(theirs, their_names)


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
        config = figure_look.vega_config(figure_look.streamlit_look(mode))
        values = toml[table]
        assert config["background"] == json.loads(values["backgroundColor"])
        assert config["title"]["color"] == json.loads(values["textColor"])
        assert config["range"]["category"] == json.loads(values["chartCategoricalColors"])
        assert config["mark"]["color"] == config["range"]["category"][0]
    # 글자 크기는 baseFontSize 의 rem 값(twoSm 0.75 · sm 0.875 · md 1).
    base = float(toml["theme"]["baseFontSize"])
    light = vega_charts.FIGURE_VEGA_CONFIG["light"]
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


# ----------------------------------------------------------------- 4. 받아 적은 vega-embed 부름
EMBED_CAPTURE = PROJECT_ROOT / "tests" / "fixtures" / "web_figures" / "streamlit_vega_embed.json"
MODES: tuple[Literal["light", "dark"], ...] = ("light", "dark")
# 지금 앱 부름 꼴에만 있는 칸 — Streamlit 은 vega-interpreter 해석기(`expressionInterpreter` — 함수
# 다섯)를 손으로 넘기고 새 화면은 넘기지 않는다. vega-embed 7.1.0 은 `ast` 가 참이면 `expr` 를
# `vega.expressionInterpreter ?? opts.expr ?? expressionInterpreter`(vega-interpreter —
# build/embed.js)로 채우므로 두 앱에 같은 해석기가 든다.
CURRENT_ONLY_OPTIONS: dict[str, Any] = {
    "expr": {
        name: {"$function": True}
        for name in ("operator", "parameter", "event", "handler", "encode")
    }
}


def _capture() -> dict[str, Any]:
    return dict(json.loads(EMBED_CAPTURE.read_text(encoding="utf-8")))


def _leaf_diff(ours: Any, theirs: Any, path: str = "") -> list[str]:
    """두 JSON 값이 다른 잎 자리(점 · [n] 경로) — 참 · 거짓은 수와 가른다(파이썬은 `False == 0`)."""
    if isinstance(ours, dict) and isinstance(theirs, dict):
        out: list[str] = []
        for key in sorted(set(ours) | set(theirs), key=str):
            at = f"{path}.{key}" if path else str(key)
            if key not in ours or key not in theirs:
                out.append(at)
            else:
                out.extend(_leaf_diff(ours[key], theirs[key], at))
        return out
    if isinstance(ours, list) and isinstance(theirs, list):
        if len(ours) != len(theirs):
            return [path]
        return [
            at
            for index, (one, other) in enumerate(zip(ours, theirs, strict=True))
            for at in _leaf_diff(one, other, f"{path}[{index}]")
        ]
    if isinstance(ours, bool) or isinstance(theirs, bool):
        return [] if type(ours) is type(theirs) and ours == theirs else [path]
    if isinstance(ours, (int, float)) and isinstance(theirs, (int, float)):
        return [] if ours == theirs else [path]
    return [] if type(ours) is type(theirs) and ours == theirs else [path]


def _embed_call(payload: dict[str, Any]) -> dict[str, Any]:
    """새 화면(`VegaFigure` · `prepareVegaSpec`)이 그 덩이로 vega-embed 에 넘기는 몫 — 설정은 덩이
    `config`(명세 자체 config 는 1 · 지문이 명세째 견준다 — 주차 막대는 없음), 아래 여백은 명세
    여백에 없으면 `chart.padding_bottom`, 부름 꼴은 `chart.embed`."""
    padding = dict(payload["spec"].get("padding") or {})
    if padding.get("bottom") is None:
        padding["bottom"] = payload["chart"]["padding_bottom"]
    call = {"config": payload["config"], "padding": padding, "options": payload["chart"]["embed"]}
    return dict(json.loads(json.dumps(call)))


# 어둠에서 일부러 다른 설정 잎 — 범주 색 차례 · 글자 크기 · 그림 바탕(iX 값 — 값은
# `test_web_figure_look`). 그림 제목 글자 크기는 두 값이 같다(14).
IX_LEAVES = (
    "config.axis.labelFontSize",
    "config.axis.titleFontSize",
    "config.background",
    "config.header.labelFontSize",
    "config.legend.labelFontSize",
    "config.legend.titleFontSize",
    "config.mark.color",
    "config.range.category",
)


def _against_capture(payload: dict[str, Any], mode: str) -> list[str]:
    """고정 사본과 다른 잎 — 어둠은 일부러 다른 잎(`IX_LEAVES`)이 모두 다른지 보고 뺀 나머지다."""
    captured = _capture()[mode]
    theirs = {
        "config": captured["config"],
        "padding": captured["padding"],
        "options": {
            key: value
            for key, value in captured["options"].items()
            if key not in CURRENT_ONLY_OPTIONS
        },
    }
    found = _leaf_diff(_embed_call(payload), theirs)
    if mode == "light":
        return found
    assert set(IX_LEAVES) <= set(found)
    return [leaf for leaf in found if leaf not in IX_LEAVES]


def test_the_embed_capture_belongs_to_this_streamlit_and_theme_settings() -> None:
    """고정 사본은 그때의 Streamlit 판 · config.toml 테마 표(`[theme]` · `[theme.dark]` 낱값 —
    사이드바 표 밖)에서 뜬 값이다 — 어느 하나가 바뀌면 지금 앱 브라우저 값이 달라졌을 수 있다."""
    import toml  # type: ignore[import-untyped]  # Streamlit 이 싣는 꾸러미(3.10 — tomllib 없음)

    capture = _capture()
    assert st.__version__ == capture["streamlit"], (
        "Streamlit 판이 바뀌었다 — 지금 앱을 띄워 vega-embed 부름을 다시 받아 적고"
        " vega_charts 설정 · 부름 꼴을 맞춘다"
    )
    theme = toml.loads((PROJECT_ROOT / ".streamlit" / "config.toml").read_text("utf-8"))["theme"]
    settings = {
        "theme": {key: value for key, value in theme.items() if not isinstance(value, dict)},
        "theme.dark": {
            key: value for key, value in theme["dark"].items() if not isinstance(value, dict)
        },
    }
    assert _leaf_diff(settings, capture["theme_settings"]) == [], (
        "config.toml 테마 표가 바뀌었다 — 지금 앱을 띄워 vega-embed 부름을 다시 받아 적는다"
    )
    for mode in MODES:
        extra = {
            key: value
            for key, value in capture[mode]["options"].items()
            if key not in vega_charts.EMBED_OPTIONS
        }
        assert extra == CURRENT_ONLY_OPTIONS, mode
    assert vega_charts.EMBED_OPTIONS["ast"] is True


# 서버가 짓는 Altair 그림 덩이마다(가용설비 Main — 주차 막대 · 호기 현황 상태 분포 · 단계 전환 ·
# Qual상태 분포). 지금 앱 브라우저 부름이 고정 사본(주차 막대에서 뜬 값)과 잎마다 같았다(머리 없는
# Chrome 받아 적기 — 밝게 · 어둡게).
def _transition_figure(mode: Literal["light", "dark"]) -> dict[str, Any]:
    """단계 전환 단계별 건수 막대 덩이(`equipment_explore_views.transition_chart`)."""
    from capa_simulation.api import equipment_explore_views as more
    from capa_simulation.api import figures

    summary = pd.DataFrame(
        {
            "전환단계": ["입고", "입고", "Qual"],
            "일정상태": ["완료", "예정", "예정"],
            "전환건수": [3, 1, 2],
        }
    )
    chart = figures.build_in_mode(mode, lambda: more.transition_chart(summary))
    return vega_charts.altair_payload(chart, mode=mode)


def _qual_figure(mode: Literal["light", "dark"]) -> dict[str, Any]:
    """Qual상태 분포 가로 막대 덩이(`equipment_explore_views.qual_chart`)."""
    from capa_simulation.api import equipment_explore_views as more
    from capa_simulation.api import figures

    counts = pd.DataFrame(
        {"Qual상태": ["계획", "확정", "완료", "지연"], "설비대수": [2.0, 1.0, 0.5, 0.0]}
    )
    chart = figures.build_in_mode(mode, lambda: more.qual_chart(counts))
    return vega_charts.altair_payload(chart, mode=mode)


CHARTS: dict[str, Any] = {
    "weekly": lambda mode: view.weekly_figure(_trend(), mode),
    "status": lambda mode: main.status_figure(_counts(), mode),
    "transition": _transition_figure,
    "qual": _qual_figure,
}


@pytest.mark.parametrize("chart", sorted(CHARTS))
@pytest.mark.parametrize("mode", MODES)
def test_the_chart_settings_equal_the_browser_capture_of_the_current_app(
    mode: Literal["light", "dark"], chart: str
) -> None:
    """서버 그림 덩이의 설정 잎 전부 · 아래 여백 · 부름 꼴이 지금 앱 브라우저가 vega-embed 에 넘긴
    값과 같다 — `FIGURE_VEGA_CONFIG` 를 두 번 부르는 견줌이 아니다."""
    payload = CHARTS[chart](mode)
    assert payload["chart"]["theme"] == mode
    assert _against_capture(payload, mode) == []


def _mutated_config(mode: str, path: tuple[str, ...], value: Any) -> dict[str, Any]:
    held = json.loads(json.dumps(vega_charts.FIGURE_VEGA_CONFIG))
    spot = held[mode]
    for step in path[:-1]:
        spot = spot[step]
    spot[path[-1]] = value
    return dict(held)


@pytest.mark.parametrize(
    ("mode", "place", "value", "caught"),
    [
        # 글자 크기 하나 · 색 하나 — config.toml 시험(3)이 보지 않는 잎.
        ("light", ("legend", "labelFontSize"), 13, "config.legend.labelFontSize"),
        ("dark", ("axis", "gridColor"), "#30333F", "config.axis.gridColor"),
        # 참 · 거짓을 수로 바꿔도 짚는다.
        ("light", ("axis", "ticks"), 0, "config.axis.ticks"),
        (
            "dark",
            ("chart", "embed"),
            {**vega_charts.EMBED_OPTIONS, "actions": True},
            "options.actions",
        ),
        ("light", ("chart", "padding_bottom"), 24, "padding.bottom"),
    ],
)
def test_a_changed_setting_is_caught_at_its_place(
    mode: Literal["light", "dark"],
    place: tuple[str, ...],
    value: Any,
    caught: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """서버 쪽 값 하나를 어긋내면 그 자리 하나만 짚는다(어느 테마에서든)."""
    if place == ("chart", "embed"):
        monkeypatch.setattr(vega_charts, "EMBED_OPTIONS", value)
    elif place == ("chart", "padding_bottom"):
        monkeypatch.setattr(vega_charts, "PADDING_BOTTOM_PX", value)
    else:
        monkeypatch.setattr(vega_charts, "FIGURE_VEGA_CONFIG", _mutated_config(mode, place, value))
    assert _against_capture(view.weekly_figure(_trend(), mode), mode) == [caught]
    other: Literal["light", "dark"] = "dark" if mode == "light" else "light"
    if place[0] != "chart":
        # 설정 잎은 그 테마 몫만 어긋냈다 — 다른 테마는 그대로 같다.
        assert _against_capture(view.weekly_figure(_trend(), other), other) == []

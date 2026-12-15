# Purpose: 새 서버 그림 바닥이 지금 앱과 같은 그림 · 테마 견본 · 엔진 판 · 누름 꼴을 내는지 지킨다.

"""그림 바닥 — 서버가 짓고 브라우저는 그린다(`api.figures` · `frontend/src/charts/`).

- **세 벌의 그물**: 그림 바닥이 받는 trace 종류(`frontend/src/charts/traces.ts` · 엔진 묶음
  `plotly.ts`), 못박은 plotly.js 판(`version.ts` — 파이썬 plotly 가 싣는 판, `package.json` ·
  `package-lock.json` 에 엔진 꾸러미가 있으면 그 판까지), HOME 칸 누름 칸 이름 차례(`click.ts` —
  `process_detail_state.HOME_CELL_LINK_FIELDS`)를 파일로만 읽어 견준다(Node 없는 관문에서도 돈다).
- **Streamlit 차트 테마 값**은 `.streamlit/config.toml` 두 테마와 묶는다 — 설정을 바꾸면 여기가 걸려
  서버가 굽는 견본 값을 다시 받아 적게 한다.
- **창구 끝-끝**은 내장 시드로 첫 공식버전을 세운 빈 저장소에서 부른다(Static Capa 창구 시험과 같은
  길).
- **지금 화면과 같은 히트맵**(기본 관문): 내장 시드의 확보율 공정 차례를 내림차순으로 바꾼
  저장소에서 지문 도구(`fp_screens` — AppTest, 따로 한 프로세스)가 뜬 산출 결과 화면 히트맵과 창구
  응답의 지문을 견준다. 등록표에 히트맵 덩이가 없으면 사본에 더해 쓴다(`HEATMAP_REGISTRY_BLOCK`).
- **견본 값**은 지금 앱 브라우저에서 받아 적은 고정 사본(`fixtures/web_figures/`)과 견준다.
- **지금 앱과 같은 그림**(환경 값 `FIGURE_PARITY_SIM_DB` · `FIGURE_PARITY_EQ_DB` 가 있을 때만 — 합성
  DB 원본, 여기서 다시 복사해 쓴다): AppTest 로 지금 앱 산출 결과 확보율 탭을 테마 둘로 그려
  `proto.spec` 과 새 창구 응답을 견준다 — 견본 밖 JSON 이 꾸린 배열을 풀어 통째로 같고, 견본은
  `streamlit_template` 그대로다. `FIGURE_CAPTURE_OUT` 이 있으면 HOME 그림 spec 도 그 폴더에 적는다
  (머리 없는 브라우저 그림 견줌의 재료). 다른 AppTest 시험과 캐시 칸을 섞지 않게 이 시험만 도는
  pytest 프로세스로 부른다.

"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import plotly.graph_objects as go
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.routing import Mount

from capa_simulation import settings
from capa_simulation.api import calc_entry, figure_look, figures
from capa_simulation.api.app import ApiHeaders
from capa_simulation.api.host import use_data_dir

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHARTS = PROJECT_ROOT / "frontend" / "src" / "charts"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import fp_core  # noqa: E402


def _ts_strings(path: Path, name: str) -> list[str]:
    """`export const <name> = ['a', 'b'] as const` 꼴의 글 목록."""
    text = path.read_text(encoding="utf-8")
    found = re.search(rf"export const {name} = \[(.*?)\]", text, re.S)
    assert found, f"{path.name}: {name} 를 찾지 못함"
    return re.findall(r"'([^']*)'", found.group(1))


def _streamlit_template() -> dict[str, Any]:
    import plotly.io as pio
    import streamlit.elements.plotly_chart  # noqa: F401 — 「streamlit」 견본을 깐다

    template: dict[str, Any] = pio.templates["streamlit"].to_plotly_json()
    return template


@pytest.fixture(autouse=True)
def streamlit_template_installed() -> None:
    """지금 서버처럼 「streamlit」 견본이 plotly 기본값인 채로 — 시험 하나만 골라 돌려도 같다."""
    import plotly.io as pio

    _streamlit_template()
    assert pio.templates.default == "streamlit"


# --------------------------------------------------------------------------- 파일 그물
ENGINE_PACKAGES = ("plotly.js-dist-min", "plotly.js")


def _engine_package() -> str:
    """엔진 묶음(`plotly.ts`)이 들이는 꾸러미 — 전체 dist-min 이거나 원본 plotly.js 의 lib 조각."""
    bundle = (CHARTS / "plotly.ts").read_text(encoding="utf-8")
    found = re.findall(r"from '(plotly\.js(?:-dist-min)?)(?:/lib/\w+)?'", bundle)
    assert found and len(set(found)) == 1, f"plotly.ts 가 들이는 엔진 꾸러미: {found}"
    return str(found[0])


def test_registered_traces_match_the_browser_bundle() -> None:
    listed = _ts_strings(CHARTS / "traces.ts", "REGISTERED_TRACES")
    assert set(listed) == set(figures.REGISTERED_TRACES)
    if _engine_package() == "plotly.js":
        # 쓰는 trace 만 고른 묶음이면 등록한 조각이 목록과 같아야 한다(scatter 는 core 에 든다).
        bundle = (CHARTS / "plotly.ts").read_text(encoding="utf-8")
        registered = set(re.findall(r"from 'plotly\.js/lib/(\w+)'", bundle)) - {"core"}
        assert registered | {"scatter"} == set(listed), (
            "plotly.ts 가 등록하는 trace 와 목록이 다르다"
        )


def test_plotly_js_version_is_pinned_to_the_python_plotly() -> None:
    from plotly.offline import get_plotlyjs_version

    wanted = get_plotlyjs_version()
    pinned = re.search(r"PLOTLY_JS_VERSION = '([^']+)'", (CHARTS / "version.ts").read_text("utf-8"))
    assert pinned and pinned.group(1) == wanted
    package = _engine_package()
    assert package in ENGINE_PACKAGES
    manifest = json.loads((PROJECT_ROOT / "frontend" / "package.json").read_text("utf-8"))
    declared = {**manifest.get("dependencies", {}), **manifest.get("devDependencies", {})}
    lock = json.loads((PROJECT_ROOT / "frontend" / "package-lock.json").read_text("utf-8"))
    for name in ENGINE_PACKAGES:
        if name in declared:
            assert declared[name] == wanted, f"package.json {name} — 파이썬 plotly 와 같은 판으로"
        entry = lock.get("packages", {}).get(f"node_modules/{name}")
        if entry is not None:
            assert entry["version"] == wanted, f"{name} 판을 파이썬 plotly 와 함께 올린다"


PLOTLY_NOTICES = CHARTS / "plotly-notices.txt"
ENGINE_FILE = PROJECT_ROOT / "frontend" / "node_modules" / "plotly.js-dist-min" / "plotly.min.js"


def _legal_comments(script: str) -> list[str]:
    """엔진 파일의 법적 주석 — 머리 배너(`/** … */`)와 `/*! … */` 전부, 파일 속 차례."""
    banner = re.match(r"/\*\*[\s\S]*?\*/", script)
    return ([banner.group(0)] if banner else []) + re.findall(r"/\*![\s\S]*?\*/", script)


def test_engine_bundled_notices_are_kept_beside_the_engine() -> None:
    """dist-min 이 안에 묶은 꾸러미의 고지는 Vite 빌드가 지우므로 `plotly-notices.txt` 로 따로
    싣는다(라이선스 목록 bundled_files 가 가리킨다). 엔진 꾸러미가 깔려 있으면(Node 있는 개발 PC)
    그 파일의 법적 주석 · LICENSE 가 모두 고지에 있는지까지 본다."""
    from plotly.offline import get_plotlyjs_version

    assert _engine_package() == "plotly.js-dist-min", "고른 묶음으로 바꾸면 고지 꼴을 다시 정한다"
    version = get_plotlyjs_version()
    text = PLOTLY_NOTICES.read_text(encoding="utf-8")
    assert text.splitlines()[0].startswith(f"plotly.js-dist-min {version} ")
    bundled = re.search(r"/\*! Bundled license information:([\s\S]*?)\n\*/", text)
    assert bundled, "엔진의 「Bundled license information」 주석이 고지에 없다"
    entries = re.findall(
        r"^((?:@[^/\s]+/)?[^/\s]+)/\S*:\n  \(\*([\s\S]*?)\*\)", bundled.group(1), re.M
    )
    assert entries
    bsd = sorted({name for name, body in entries if "BSD" in body})
    assert bsd == ["ieee754", "maplibre-gl"]
    for name in bsd:
        heading = re.search(
            rf"^==== \d+\. {re.escape(name)} \S+ — .*\(BSD-3-Clause\) ====$", text, re.M
        )
        assert heading, f"{name}: BSD-3-Clause 전문이 고지에 없다"
        section = text[heading.end() :].split("\n==== ", 1)[0]
        assert "Redistribution and use in source and binary forms" in section, name
    if ENGINE_FILE.is_file():
        script = ENGINE_FILE.read_text(encoding="utf-8")
        assert f"plotly.js v{version}" in script[:200]
        missing = [comment[:60] for comment in _legal_comments(script) if comment not in text]
        assert missing == [], "엔진 파일의 법적 주석이 고지에 없다 — 고지를 다시 짓는다"
        license_text = (ENGINE_FILE.parent / "LICENSE").read_text(encoding="utf-8").rstrip("\n")
        assert license_text in text


def test_click_fields_match_the_python_reader() -> None:
    from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS

    assert _ts_strings(CHARTS / "click.ts", "HOME_CELL_LINK_FIELDS") == list(HOME_CELL_LINK_FIELDS)
    assert figures.home_cell_click().as_json()["fields"] == list(HOME_CELL_LINK_FIELDS)


def test_streamlit_theme_values_follow_config_toml() -> None:
    import toml  # type: ignore[import-untyped]  # Streamlit 이 싣는 꾸러미(3.10 — tomllib 없음)

    config = toml.loads((PROJECT_ROOT / ".streamlit" / "config.toml").read_text("utf-8"))
    sections: tuple[tuple[figures.Mode, Any], ...] = (
        ("light", config["theme"]),
        ("dark", config["theme"]["dark"]),
    )
    for mode, section in sections:
        palette = figure_look.streamlit_look(mode).colors
        assert list(palette.categorical) == section["chartCategoricalColors"], mode
        assert palette.background == section["backgroundColor"], mode
        assert palette.border == section["borderColor"], mode
        assert palette.heading == palette.body == section["textColor"], mode
    assert figure_look.STREAMLIT_HEADING_FONT.startswith(config["theme"]["headingFont"])


TEMPLATE_CAPTURE = (
    PROJECT_ROOT / "tests" / "fixtures" / "web_figures" / "streamlit_chart_template.json"
)


def test_baked_template_equals_the_browser_capture_of_the_current_app() -> None:
    """서버가 굽는 견본 값 전부(격자 · 흐린 글자 · 범례 · 연속 · 발산 · 증감 색, 글꼴, 글자 크기,
    간격)를 지금 앱 브라우저가 Plotly 에 넘긴 견본(머리 없는 Chrome 으로 받아 적은 고정 사본)과
    견준다 — `streamlit_template` 를 두 번 부르는 견줌이 아니다."""
    import streamlit

    capture = json.loads(TEMPLATE_CAPTURE.read_text(encoding="utf-8"))
    assert streamlit.__version__ == capture["streamlit"], (
        "Streamlit 판이 바뀌었다 — 지금 앱 브라우저 견본을 다시 받아 적고 streamlit_look 을 맞춤"
    )
    from plotly.offline import get_plotlyjs_version

    assert get_plotlyjs_version() == capture["plotly_js"]
    raw = _streamlit_template()
    for mode in figures.MODES:
        baked = figures.streamlit_template(
            raw,
            mode,
            font_color_set=capture["font_color_set"],
            look=figure_look.streamlit_look(mode),
        )
        assert json.loads(json.dumps(baked)) == capture[mode], mode


# --------------------------------------------------------------------------- 견본 · 응답 꼴
@pytest.mark.parametrize("mode", figures.MODES)
def test_template_leaves_no_placeholder_and_adds_axis_defaults(mode: figures.Mode) -> None:
    themed = figures.streamlit_template(_streamlit_template(), mode, font_color_set=True)
    assert not figures.PLACEHOLDER.search(json.dumps(themed))
    layout = themed["layout"]
    assert layout["yaxis"]["automargin"] is True
    assert layout["margin"] == {"pad": 7, "r": 0, "l": 0}
    assert layout["paper_bgcolor"] == figures.FIGURE_THEMES[mode].background
    # 밝음은 범주 색 넷 뒤가 Streamlit 프런트처럼 "undefined"(지금 앱 모습 그대로), 어둠은 열 칸이
    # 다 찬다 — 한 칸이라도 "undefined" 면 plotly.js 가 색 차례를 통째로 버린다.
    assert layout["colorway"][3] == figures.FIGURE_THEMES[mode].categorical[3]
    assert ("undefined" in layout["colorway"]) is (mode == "light")
    # 그림 layout 이 글자색을 정했으면 견본의 icicle · sankey 글자색을 지운다.
    assert "textfont" not in themed["data"]["sankey"][0]
    kept = figures.streamlit_template(_streamlit_template(), mode, font_color_set=False)
    assert kept["data"]["sankey"][0]["textfont"]["color"] == figures.FIGURE_THEMES[mode].faded


def test_payload_keeps_the_spec_outside_the_template() -> None:
    _streamlit_template()
    figure = go.Figure(go.Bar(x=["a", "b"], y=[1.5, 2.0], customdata=[[1], [2]]))
    figure.update_layout(height=320, font={"color": "#111111"})
    spec = figures.spec_of(figure)
    payload = figures.figure_payload(figure, mode="dark", config={"displayModeBar": False})
    assert payload["data"] == spec["data"]
    assert {k: v for k, v in payload["layout"].items() if k != "template"} == {
        k: v for k, v in spec["layout"].items() if k != "template"
    }
    assert payload["config"] == {"displayModeBar": False}
    assert payload["chart"] == {
        "schema": figures.FIGURE_SCHEMA,
        "theme": "dark",
        "traces": ["bar"],
        "click": None,
    }
    assert payload["layout"]["template"] == figures.streamlit_template(
        spec["layout"]["template"], "dark", font_color_set=True
    )
    click = figures.figure_payload(figure, mode="light", config={}, click=figures.home_cell_click())
    assert click["chart"]["click"]["kind"] == "home_cell"


def test_payload_refuses_unregistered_traces_and_stray_placeholders() -> None:
    with pytest.raises(figures.FigureError, match="sunburst"):
        figures.figure_payload(
            go.Figure(go.Sunburst(labels=["a"], parents=[""])), mode="light", config={}
        )
    stray = go.Figure(go.Bar(x=[1], y=[1], marker_color="#000036"))
    with pytest.raises(figures.FigureError, match="자리표시"):
        figures.figure_payload(stray, mode="light", config={})


@pytest.mark.parametrize("template", ["plotly", "plotly_white", "none"])
def test_payload_refuses_a_figure_without_the_streamlit_template(template: str) -> None:
    """Streamlit 을 들이지 않은 계산 칸이 지은 그림(plotly 기본 견본)은 조용히 손질하지 않고
    멈춘다."""
    figure = go.Figure(go.Bar(x=[1], y=[1]), layout={"template": template})
    with pytest.raises(figures.FigureError, match="streamlit"):
        figures.figure_payload(figure, mode="light", config={})
    spec = figures.spec_of(figure)
    spec["layout"].pop("template", None)
    with pytest.raises(figures.FigureError, match="streamlit"):
        figures.figure_payload(spec, mode="dark", config={})


@pytest.mark.parametrize("mode", figures.MODES)
def test_payload_keeps_plain_colors_that_only_look_like_placeholders(mode: figures.Mode) -> None:
    """진짜 검정(밝은 테마 `ADVANCE_SHIPMENT_TEXT` — HOME 선행 입고 글자)과 자리표시 밖 `#0000NN` 은
    그대로 싣는다. 자리표시 마흔 개(`#000031` 빼고)는 어디에 있든 멈춘다."""
    from capa_simulation.design import tokens

    _streamlit_template()

    def annotated() -> go.Figure:
        figure = go.Figure(go.Bar(x=[1], y=[1], marker_color="#000041"))
        figure.add_annotation(text="선행", font={"color": tokens.ADVANCE_SHIPMENT_TEXT})
        figure.add_annotation(text="x", font={"color": "#000031"})
        return figure

    payload = figures.figure_payload(figures.build_in_mode(mode, annotated), mode=mode, config={})
    colors = [item["font"]["color"] for item in payload["layout"]["annotations"]]
    assert colors[0] == ("#000000" if mode == "light" else "#E9E9EC")
    assert colors[1] == "#000031"
    assert payload["data"][0]["marker"]["color"] == "#000041"
    placeholders = figures.placeholder_colors(figures.FIGURE_THEMES[mode])
    assert "#000031" not in placeholders and len(placeholders) == 39
    for placeholder in placeholders:
        figure = go.Figure(go.Bar(x=[1], y=[1]))
        figure.add_annotation(text="x", font={"color": placeholder})
        with pytest.raises(figures.FigureError, match=placeholder):
            figures.figure_payload(figure, mode=mode, config={})
    # Streamlit 프런트는 글 조각으로 바꾸므로 글 속에 붙어 있어도 멈춘다.
    inline = go.Figure(go.Bar(x=[1], y=[1], hovertemplate="a#00000180<extra></extra>"))
    with pytest.raises(figures.FigureError, match="#000001"):
        figures.figure_payload(inline, mode=mode, config={})


def test_parse_mode() -> None:
    assert figures.parse_mode(None) == "light"
    assert figures.parse_mode(" Dark ") == "dark"
    assert figures.parse_mode("blue") is None


# --------------------------------------------------------------------------- 창구 끝-끝
def _figure_app() -> Starlette:
    return Starlette(
        routes=[Mount("/api/v1", app=ApiHeaders(Starlette(routes=list(figures.ROUTES))))]
    )


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Starlette]:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("figdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    use_data_dir(folder)
    yield _figure_app()
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _get(app: Starlette, target: str) -> tuple[int, dict[str, Any], bytes]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body), response.body


def test_heatmap_route_serves_both_themes(seeded: Starlette) -> None:
    import datetime as real_dt

    import fp_today

    from capa_simulation.components.plotly_layout import hover_chart_config

    # 서버는 질의 today 를 쓰지 않고 제가 본 업무 오늘을 meta.today 에 적는다(D3) — 같은
    # 프로세스에서 그 날을 얼려 머리가 그 날임을 본다(지문 도구 `fp_api --app` 판과 같은 길).
    restore = fp_today.freeze(real_dt.date(2026, 11, 2))
    try:
        bodies = _both_themes(seeded, hover_chart_config())
    finally:
        restore()
    light, dark = bodies["light"], bodies["dark"]
    assert light["layout"]["paper_bgcolor"] != dark["layout"]["paper_bgcolor"]
    assert light["layout"]["template"] != dark["layout"]["template"]
    assert fp_core.figure_block(light)["data"] == fp_core.figure_block(dark)["data"]


def _both_themes(app: Starlette, config: dict[str, Any]) -> dict[str, Any]:
    bodies: dict[str, Any] = {}
    for mode in figures.MODES:
        status, body, raw = _get(app, f"{figures_path()}?theme={mode}")
        assert status == 200, body
        assert not figures.PLACEHOLDER.search(raw.decode("utf-8"))
        data = body["data"]
        payload = data["blocks"][figures.HEATMAP_BLOCK]
        assert payload["chart"]["traces"] == ["heatmap"]
        assert payload["chart"]["theme"] == mode
        assert payload["config"] == config
        assert data["meta"]["theme"] == mode
        assert data["meta"]["today"] == "2026-11-02"
        assert len(data["meta"]["applied"]) == 2
        # 봉투 머리 · 판 표지는 화면 값 묶음(Static Capa 창구)과 같은 꼴이다.
        assert {"today", "period", "revision", "source"} <= set(data["meta"])
        assert set(body["versions"]) == {"content_token", "revision_id", "scenario_id", "official"}
        assert body["versions"]["official"] is not None
        bodies[mode] = payload
    return bodies


def test_heatmap_month_ticks_keep_the_current_size_in_both_themes(seeded: Starlette) -> None:
    """확보율 히트맵의 달 눈금은 그림 칸 폭을 재어 눕거나 선다(`autotickangles`) — 어둠에서 글자가
    커지면 좁은 창(1280)에서 세로로 서고 격자가 낮아진다. 그래서 달 눈금만 지금 크기이고, 그 밖의
    글자(세로축 · 풍선)는 어둠 크기 그대로다."""
    for mode in figures.MODES:
        status, body, _raw = _get(seeded, f"{figures_path()}?theme={mode}")
        assert status == 200, body
        layout = body["data"]["blocks"][figures.HEATMAP_BLOCK]["layout"]
        assert layout["xaxis"]["autotickangles"] == [0, -90]
        # 그림이 제 크기를 적지 않으므로 견본 값이 그대로 그려진다.
        assert "tickfont" not in layout["xaxis"]
        baked = layout["template"]["layout"]
        assert baked["xaxis"]["tickfont"]["size"] == figure_look.streamlit_look(mode).tick_size
        look = figure_look.figure_look(mode)
        assert baked["yaxis"]["tickfont"]["size"] == look.tick_size
        assert baked["hoverlabel"]["font"]["size"] == look.tick_size


def test_heatmap_route_narrows_to_the_shared_process(seeded: Starlette) -> None:
    _status, whole, _raw = _get(seeded, figures_path())
    processes = whole["data"]["meta"]["processes"]
    assert len(processes) > 1
    picked = processes[1]
    status, body, _raw = _get(seeded, f"{figures_path()}?process={picked}")
    assert status == 200
    figure = body["data"]["blocks"][figures.HEATMAP_BLOCK]
    assert figure["data"][0]["y"] == [picked]
    assert body["data"]["meta"]["processes"] == [picked]
    _status, none, _raw = _get(seeded, f"{figures_path()}?process=NOT-A-PROCESS")
    assert none["data"]["blocks"] == {
        figures.HEATMAP_EMPTY_BLOCK: {"items": [figures.HEATMAP_EMPTY_TEXT]}
    }


def test_heatmap_route_refuses_with_a_readable_reason(
    seeded: Starlette, monkeypatch: pytest.MonkeyPatch
) -> None:
    status, body, _raw = _get(seeded, f"{figures_path()}?theme=blue")
    assert status == 422 and body["error"] == "bad_theme"
    status, body, _raw = _get(seeded, f"{figures_path()}?source=bogus")
    assert status == 422 and body["error"] == "bad_source"
    status, body, _raw = _get(seeded, f"{figures_path()}?from=202613")
    assert status == 422 and body["error"] == "bad_month"

    def refused(*_args: Any, **_kwargs: Any) -> figures.HeatmapResult:
        raise figures.FigureError("견본 밖에 Streamlit 자리표시 색이 있다: #000036")

    monkeypatch.setattr(figures, "securement_heatmap", refused)
    status, body, _raw = _get(seeded, figures_path())
    assert status == 500 and body["error"] == "figure_refused", body
    assert body["data"] is None and "#000036" in body["message"]


def figures_path() -> str:
    return f"/api/v1{figures.HEATMAP_PATH}"


# --------------------------------------------------- 지금 화면과 같은 히트맵 — 기본 관문(내장 시드)
# 지문 등록표(`scripts/fp_registry.json`) 산출 결과 화면에 더할 덩이 — 통합 단계가 이 줄 그대로
# 등록표에 넣는다. 그 전에는 시험이 등록표 사본에 더해 쓴다.
HEATMAP_REGISTRY_BLOCK: dict[str, Any] = {
    "id": figures.HEATMAP_BLOCK,
    "kind": "figure",
    "tab": "확보율",
    "apptest": {"source": "figure", "order": 2, "count": 3},
    "producer": (
        "services.simulation_cache.get_scenario_securement_rate → securement_rate_to_month_table "
        "→ 표시순서(산출 결과 · 확보율) → 공용 공정 거름 → "
        "components.securement_heatmap.build_securement_heatmap"
    ),
    "api": {"path": figures_path(), "block": figures.HEATMAP_BLOCK},
    # 업무 오늘에 기대지 않는다 — 히트맵 짓기 · 확보율 계산에 오늘이 들지 않는다(등록표와 같다).
    "today": "free",
}


def _registry_with_heatmap(folder: Path) -> Path:
    import fp_registry

    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "calculation_result")
    if not any(block["id"] == figures.HEATMAP_BLOCK for block in screen["blocks"]):
        screen["blocks"].append(HEATMAP_REGISTRY_BLOCK)
    path = folder / "registry.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def reordered_seed(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """내장 시드 + 산출 결과 · 확보율 공정 차례를 내림차순으로 바꾼 저장소(저장소 밖 임시 자리).

    내장 시드의 표시순서는 공정 오름차순이라 받은 차례와 같다 — 그대로 두면 창구가 표시순서를
    빠뜨려도 행 차례가 같아 아무것도 잡지 못한다.
    """
    from capa_simulation.application_bootstrap import ensure_initial_scenario
    from capa_simulation.audit.recorder import as_system
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository
    from capa_simulation.services.builtin_seed import load_builtin_display_order
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT

    folder = tmp_path_factory.mktemp("fig_reordered")
    sim, eq = folder / "capa_simulation.duckdb", folder / "equipment_availability.duckdb"
    scenario = DuckDBScenarioRepository(sim)
    scenario.initialize()
    ensure_initial_scenario(scenario)
    DuckDBEquipmentRepository(eq).initialize()
    with as_system("system:test"):
        rules = scenario.initialize_global_display_order(load_builtin_display_order).rules.copy()
    scope = (
        (rules["페이지 구분"] == PAGE_CALCULATION)
        & (rules["탭 구분"] == TAB_SECUREMENT)
        & (rules["분류컬럼"] == "공정")
    )
    assert int(scope.sum()) == 1
    rules.loc[scope, "정렬방식"] = "내림차순"
    with as_system("system:test"):
        scenario.replace_global_display_order(rules, source="그림 시험 — 확보율 공정 내림차순")
    return sim, eq


def test_heatmap_route_equals_the_current_screen_on_the_seed(
    reordered_seed: tuple[Path, Path], tmp_path: Path
) -> None:
    """지금 앱 산출 결과 화면(AppTest — 지문 도구 `fp_screens`, 따로 한 프로세스)이 그린 히트맵과 새
    창구 응답의 지문(값 · 꼴)이 같다. 환경 값 없이 기본 관문에서 돈다 — 표시순서 · 공용 공정 거름 ·
    빈 글 같은 생산 경로를 화면 쪽 코드와 견준다."""
    import fp_api
    import fp_registry
    import fp_screens
    import fp_service

    sim, eq = reordered_seed
    api_dir = tmp_path / "api"
    api_dir.mkdir()
    for path in (sim, eq):
        shutil.copy2(path, api_dir / path.name)
    registry_path = _registry_with_heatmap(tmp_path)
    screen_out = tmp_path / "screen.json"
    argv = ["--sim", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w")]
    argv += ["--out", str(screen_out), "--pages", "calculation_result", "--tabs"]
    assert fp_screens.main([*argv, "--registry", str(registry_path)]) == 0
    screen = fp_core.load_manifest(screen_out.read_text(encoding="utf-8"))
    assert figures.HEATMAP_BLOCK in screen["blocks"]

    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    use_data_dir(api_dir)
    calc_entry.forget_rechecks()
    try:
        period = screen["header"]["period"]
        query = {"today": screen["header"]["today"], "from": str(period[0]), "to": str(period[1])}
        done = fp_api.capture(
            fp_registry.load(registry_path), fp_api.asgi_fetcher(_figure_app()), query
        )
        _status, body, _raw = _get(
            _figure_app(), f"{figures_path()}?from={period[0]}&to={period[1]}"
        )
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
    header = {
        "input": fp_service.input_identity(api_dir / sim.name, api_dir / eq.name),
        "today": query["today"],
        "period": period,
    }
    found = fp_core.compare(
        screen, fp_core.manifest(header, done.blocks), only=[figures.HEATMAP_BLOCK]
    )
    assert [finding.line() for finding in found if finding.severity == "fail"] == []
    # 이 견줌이 표시순서를 본다는 근거 — 행이 받은 차례(오름차순)가 아니라 내림차순이다.
    rows = body["data"]["blocks"][figures.HEATMAP_BLOCK]["data"][0]["y"]
    assert len(rows) > 1 and rows == sorted(rows, reverse=True)


# --------------------------------------------------------------------------- 지금 앱과 같은 그림
CALC_TAB_KEY = "calculation_result_active_tab"
SECUREMENT_TAB = ":material/monitoring: 확보율"


def _decoded(value: Any) -> Any:
    if isinstance(value, dict):
        if {"dtype", "bdata"} <= set(value):
            return fp_core.decode_bdata(value)
        return {key: _decoded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_decoded(item) for item in value]
    return value


def _outside_template(spec: dict[str, Any]) -> Any:
    layout = {k: v for k, v in (spec.get("layout") or {}).items() if k != "template"}
    return _decoded({"data": spec.get("data") or [], "layout": layout})


@pytest.mark.skipif(
    not os.environ.get("FIGURE_PARITY_SIM_DB"),
    reason="지금 앱 그림 견줌 — FIGURE_PARITY_SIM_DB · _EQ_DB 를 주고 이 파일만 돌린다",
)
def test_heatmap_equals_the_current_app_in_both_themes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import datetime as real_dt

    import fp_today
    import streamlit as st
    from streamlit.testing.v1 import AppTest

    from capa_simulation.components.tab_state import remembered_tab_key

    sys.path.insert(0, str(PROJECT_ROOT / "tests"))
    from test_fp_screen_capture import stub_unregistered_components

    from capa_simulation.api import app as api_app
    from capa_simulation.api.host import EQUIPMENT_DB_NAME, SIMULATION_DB_NAME

    # 지금 앱(AppTest)과 새 창구가 같은 사본 폴더를 연다 — 창구는 기동 확인이 고른 DB 폴더가
    # 있어야 답한다(없으면 503 no_data_dir). 앞 시험이 남긴 폴더에 기대지 않게 이 시험이 세우고
    # 끝에 되돌린다.
    folder = tmp_path / "data"
    folder.mkdir()
    sim, eq = folder / SIMULATION_DB_NAME, folder / EQUIPMENT_DB_NAME
    shutil.copy2(os.environ["FIGURE_PARITY_SIM_DB"], sim)
    shutil.copy2(os.environ["FIGURE_PARITY_EQ_DB"], eq)
    monkeypatch.setattr(settings, "DUCKDB_PATH", sim)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", eq)
    monkeypatch.setitem(api_app._SERVED, "data_dir", str(folder))
    st.cache_data.clear()
    st.cache_resource.clear()
    stub_unregistered_components(monkeypatch)
    out = Path(os.environ["FIGURE_CAPTURE_OUT"]) if os.environ.get("FIGURE_CAPTURE_OUT") else None
    today = os.environ.get("FIGURE_PARITY_TODAY", "2026-11-02")
    restore = fp_today.freeze(real_dt.date.fromisoformat(today))
    try:
        app_specs: dict[str, dict[str, Any]] = {}
        period: list[int] = []
        for mode in figures.MODES:
            app = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=600)
            app.session_state[remembered_tab_key(CALC_TAB_KEY)] = SECUREMENT_TAB
            app.query_params["theme"] = mode
            app.switch_page("app_pages/calculation_result.py").run()
            assert not app.exception, [item.message for item in app.exception]
            charts = [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]
            heat = [spec for spec in charts if figures.trace_types(spec) == ["heatmap"]]
            assert len(heat) == 1, [figures.trace_types(spec) for spec in charts]
            app_specs[mode] = heat[0]
            period = [
                int(str(part).replace("-", ""))
                for part in app.session_state["production_month_range_v2"]
            ]
        if out is not None:
            _capture_home(out)
        calc_entry.forget_rechecks()
        api = _figure_app()
        for mode in figures.MODES:
            target = f"{figures_path()}?theme={mode}&from={period[0]}&to={period[1]}&today={today}"
            status, body, _raw = _get(api, target)
            assert status == 200, body
            payload = body["data"]["blocks"][figures.HEATMAP_BLOCK]
            expected = app_specs[mode]
            left, right = fp_core.figure_block(expected), fp_core.figure_block(payload)
            assert (left["data"], left["style"]) == (right["data"], right["style"]), mode
            assert _outside_template(payload) == _outside_template(expected), mode
            template = figures.streamlit_template(
                expected["layout"]["template"], mode, font_color_set=True
            )
            figure_look.keep_tick_size(template, mode, "xaxis")
            assert payload["layout"]["template"] == template
            if out is not None:
                (out / f"heatmap-{mode}.json").write_text(
                    json.dumps(payload, ensure_ascii=False), encoding="utf-8"
                )
        assert _outside_template(app_specs["light"]) != _outside_template(app_specs["dark"])
    finally:
        restore()


def _capture_home(out: Path) -> None:
    """HOME 그림 spec 을 테마 둘로 적는다(브라우저 그림 견줌 재료 — 막대 · 범례 · 누름)."""
    from streamlit.testing.v1 import AppTest

    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config

    out.mkdir(parents=True, exist_ok=True)
    for mode in figures.MODES:
        app = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=600)
        app.query_params["theme"] = mode
        app.run()
        assert not app.exception, [item.message for item in app.exception]
        made = []
        for index, chart in enumerate(app.get("plotly_chart")):
            spec = json.loads(chart.proto.spec)
            if not set(figures.trace_types(spec)) <= figures.REGISTERED_TRACES:
                continue
            raw_config = json.loads(chart.proto.config) if chart.proto.config else {}
            config = raw_config or (hover_chart_config() if index % 2 else static_chart_config())
            linked = any(_has_link(trace.get("customdata")) for trace in spec.get("data") or [])
            payload = figures.figure_payload(
                spec,
                mode=mode,
                config=config,
                click=figures.home_cell_click() if linked else None,
            )
            name = f"home-{mode}-{index}.json"
            (out / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            made.append({"name": name, "key": chart.proto.id, "traces": figures.trace_types(spec)})
        (out / f"home-{mode}.index.json").write_text(
            json.dumps(made, ensure_ascii=False), encoding="utf-8"
        )


def _has_link(customdata: Any) -> bool:
    from capa_simulation.process_detail_state import parse_home_cell_link

    if isinstance(customdata, dict):
        return False
    rows = customdata if isinstance(customdata, list) else []
    return any(parse_home_cell_link(row) is not None for row in rows if isinstance(row, list))

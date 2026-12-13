# Purpose: 새 서버 HOME 보기 창구의 글 · 덩이가 지금 화면과 같고 세션에 닿지 않게 지킨다.

"""새 서버 HOME 보기 창구(`api.home_view`).

- 화면 쪽 글 · 규칙은 화면 파일(`app_pages/home.py` — import 하면 화면을 그림)에서 상수 ·
  함수를 떼어 와 견준다(두 벌의 그물 — `static_capa_view` 와 같은 꼴).
- 토글 질의 이름은 브라우저(`frontend/src/screens/home/api.ts`)와 같은 짝이어야 한다.
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다 — 화면 값 묶음 ·
  공정 필터 팝업 재료 · 요약 엑셀 · 계산 멈춤 장면 · 공식버전 없음 장면. 계산 창구는 세션 칸을
  읽지도 쓰지도 않는다(실행 문맥 없는 서버의 `st.session_state` 는 모두가 함께 쓰는 모의
  칸이다 — D5).
- 지금 앱 화면과의 값 대조는 지문 대조(`scripts/fp_screens.py` · `fp_api.py` ·
  `fp_compare.py`)가 한다.
"""

from __future__ import annotations

import ast
import io
import json
import re
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, home_view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "home.py"
FRONT_API = PROJECT_ROOT / "frontend" / "src" / "screens" / "home" / "api.ts"
FRONT_STATE = PROJECT_ROOT / "frontend" / "src" / "state" / "home.ts"


def _page_tree() -> ast.Module:
    return ast.parse(PAGE.read_text(encoding="utf-8"))


def _page_constants() -> dict[str, Any]:
    return {
        node.targets[0].id: node.value.value
        for node in _page_tree().body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }


def _page_function(name: str) -> Callable[..., Any]:
    node = next(
        item
        for item in _page_tree().body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    namespace: dict[str, Any] = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(PAGE), "exec"), namespace)
    function: Callable[..., Any] = namespace[name]
    return function


# --------------------------------------------------------------------------- 두 벌의 그물
def test_screen_texts_match_the_page_file() -> None:
    page = _page_constants()
    pairs = {
        "PROCESS_FIELD_LABEL": home_view.PROCESS_FIELD_LABEL,
        "PROCESS_FIELD_HINT": home_view.PROCESS_FIELD_HINT,
        "PROCESS_FIELD_KEY": home_view.PROCESS_FIELD_KEY,
        "PROCESS_GROUP_ABSENT_HELP": home_view.PROCESS_GROUP_ABSENT_HELP,
        "LINE_CLASS_LABEL": home_view.LINE_CLASS_LABEL,
        "LINE_CLASS_ONE_ROW_MAX": home_view.LINE_CLASS_ONE_ROW_MAX,
        "LINE_CLASS_GRID_COLUMNS": home_view.LINE_CLASS_GRID_COLUMNS,
        "LINE_CLASS_STOPPED_HELP": home_view.LINE_CLASS_STOPPED_HELP,
    }
    for name, value in pairs.items():
        assert page[name] == value, name
    assert page["PROCESS_FIELD_ICON"] == f":material/{home_view.PROCESS_FIELD_ICON}:"
    source = PAGE.read_text(encoding="utf-8")
    # 화면 머리 · 접힌 상자 · 팝업 글 — 화면 파일에 그대로 든 글.
    for text in (
        home_view.TITLE,
        home_view.DUMBBELL_LABEL,
        home_view.PICKER_APPLY_HELP,
        "선택 공정 적용",
        "전체 ON",
        "전체 OFF",
        "적용값 복원",
    ):
        assert text in source, text


@pytest.mark.parametrize(("included", "total"), [(0, 0), (3, 3), (5, 3), (2, 7), (0, 4)])
def test_process_field_value_matches_the_page(included: int, total: int) -> None:
    page = _page_function("process_field_value")
    assert home_view.process_field_value(included, total) == page(included, total)


def test_layout_head_matches_the_lob_figure_first_row() -> None:
    """판을 내렸을 때 화면이 다시 세우는 머리 줄(D3-FIT 줄 1).

    글 · 높이 · 글 크기가 LOB 그림 표 첫 줄과 같다."""
    from capa_simulation.components.home_dimensions import LOB_TABLE_HEADER_HEIGHT_PX

    figure = (
        PROJECT_ROOT / "src" / "capa_simulation" / "components" / "home_lob_figures.py"
    ).read_text(encoding="utf-8")
    first = re.search(
        r'label_table_rows = \(\s*\("([^"]+)", tokens\.HEADER_BACKGROUND, (\d+), True\)', figure
    )
    assert first is not None
    assert home_view.layout()["head"] == {
        "label": first.group(1),
        "height": LOB_TABLE_HEADER_HEIGHT_PX,
        "font": int(first.group(2)),
    }


def test_layout_title_band_is_40_with_its_own_padding() -> None:
    """새 HOME 구획 제목 띠 40px(위 10 · 제목 글줄 · 아래 6 — 2026-12-13 보드 답 home-frame 라) ·
    라벨 칸 200px(같은 보드 답 나). 지금 앱 상수(띠 58 · 라벨 칸 260)는 그대로다."""
    from capa_simulation.components.home_dimensions import (
        DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        DASHBOARD_TITLE_BAND_PX,
        DASHBOARD_TITLE_LINE_PX,
    )

    layout = home_view.layout()
    assert layout["title_band"] == 40
    assert layout["band_pad"] == [10, 6]
    assert layout["label_width"] == 200
    assert sum(layout["band_pad"]) + layout["title_line"] == layout["title_band"]
    assert layout["title_line"] == DASHBOARD_TITLE_LINE_PX
    assert (DASHBOARD_TITLE_BAND_PX, DASHBOARD_LABEL_COLUMN_WIDTH_PX) == (58, 260)


def test_toggle_params_cover_the_toggle_contract_and_the_browser_pairs() -> None:
    from capa_simulation.home_state import (
        COMPARISON_TOGGLE_KEY,
        HOME_TOGGLE_DEFAULTS,
        HOME_TOGGLE_LABELS,
    )

    keys = [key for _name, key in home_view.TOGGLE_PARAMS]
    assert set(keys) == set(HOME_TOGGLE_DEFAULTS) == set(HOME_TOGGLE_LABELS)
    front = dict(
        re.findall(r"^\s+(home_[a-z_]+): '([a-z]+)',$", FRONT_API.read_text(encoding="utf-8"), re.M)
    )
    # 브라우저는 GAP 토글을 들지 않는다 — 표 보기 둘(lob_view · plan_view)이 맡는다(개편 views-11).
    assert front == {
        key: name for name, key in home_view.TOGGLE_PARAMS if key != COMPARISON_TOGGLE_KEY
    }
    defaults = dict(
        re.findall(
            r"^\s+(home_[a-z_]+): (true|false),$", FRONT_STATE.read_text(encoding="utf-8"), re.M
        )
    )
    assert {key: value == "true" for key, value in defaults.items()} == {
        key: value for key, value in HOME_TOGGLE_DEFAULTS.items() if key != COMPARISON_TOGGLE_KEY
    }


def test_parse_query_reads_defaults_and_refuses_other_shapes() -> None:
    from capa_simulation.home_state import HOME_TOGGLE_DEFAULTS

    q = home_view.parse_query({})
    assert dict(q.toggles) == dict(HOME_TOGGLE_DEFAULTS)
    assert (q.basis, q.preset, q.include, q.seen, q.comparison, q.mode) == (
        "Wafer",
        None,
        None,
        None,
        None,
        "light",
    )
    q = home_view.parse_query(
        {"edp": "1", "past": "0", "basis": "옛값", "include": "[]", "cmp": "[]", "theme": "dark"}
    )
    assert (
        q.toggles["home_preference_include_edp"] and not q.toggles["home_preference_include_past"]
    )
    assert q.basis == "Wafer"  # 모르는 값은 기본 단위(화면 파일과 같다)
    assert q.include == () and q.comparison == () and q.mode == "dark"
    for bad in (
        {"edp": "yes"},
        {"include": "A"},
        {"include": "[1]"},
        {"cmp": '["a"]'},
        {"theme": "x"},
    ):
        with pytest.raises(calc_entry.SourceError) as caught:
            home_view.parse_query(bad)
        assert caught.value.status == 422


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture
def session_touches(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """`st.session_state` 에 닿은 자리(파일:줄) — 계산 창구는 빈 목록이어야 한다."""
    import traceback

    import streamlit.runtime.state.session_state_proxy as proxy

    touched: list[str] = []
    real = proxy.get_session_state

    def traced() -> Any:
        frames = [f for f in traceback.extract_stack()[:-1] if "capa_simulation" in f.filename]
        touched.append(" / ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:]))
        return real()

    monkeypatch.setattr(proxy, "get_session_state", traced)
    return touched


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("homedb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _json(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def test_the_view_serves_registry_blocks_from_a_seeded_store(host: Any) -> None:
    status, body = _json(host, "/api/v1/views/home")
    assert status == 200, body
    data = body["data"]
    blocks = data["blocks"]
    registry = json.loads(
        (PROJECT_ROOT / "scripts" / "fp_registry.json").read_text(encoding="utf-8")
    )
    screen = next(item for item in registry["screens"] if item["id"] == "home")
    # 덤벨은 GAP 질의 판에만, Capa 요약 글은 공용 요약 글을 저장한 store 에만, 「데이터 Error」
    # 자리는 계산이 멈춘 회차에만 선다(내장 시드는 없음).
    conditional = {"home/dumbbell", "home/summary_note", "home/error"}
    wanted = {
        block["api"]["block"]
        for block in screen["blocks"]
        if block.get("api", {}).get("view") == "home" and block["id"] not in conditional
    }
    assert wanted <= set(blocks), wanted - set(blocks)
    assert blocks["home/title"] == {"items": ["Capa LOB Summary"]}
    for name, _config, clickable in home_view.FIGURE_BLOCKS:
        figure = blocks[f"home/{name}"]
        assert figure["chart"]["theme"] == "light"
        assert (figure["chart"]["click"] is not None) == clickable, name
    rows = blocks["home/conditions"]["rows"]
    assert [row["slug"] for row in rows] == ["scenario", "period", "process_filter", "key_process"]
    card = blocks["home/card.view"]
    assert card["items"][0] == "LOB 표시 조건"
    assert [item["label"] for item in card["toggles"]["items"]] == [
        "선행 B/O",
        "선행 입고",
        "확보율 보정",
        "상세 계획",
        "EDP 포함",
        "Past Data 포함",
    ]
    assert [note["code"] for note in blocks["home/alerts"]["items"]] == ["HM-02", "HM-04"]
    resolved = data["resolved"]
    assert resolved["include"] and resolved["seen"]
    # 서버가 고친 값을 다시 실으면 같은 화면이다(브라우저가 덮어 다음 요청에 싣는 길).
    again = (
        "/api/v1/views/home?include="
        + json.dumps(resolved["include"])
        + "&seen="
        + json.dumps(resolved["seen"])
    )
    status, second = _json(host, again)
    assert status == 200
    assert second["data"]["blocks"]["home/lob.months"] == blocks["home/lob.months"]


def test_toggles_and_theme_change_the_figures(host: Any) -> None:
    _status, base = _json(host, "/api/v1/views/home")
    _status, dark = _json(host, "/api/v1/views/home?theme=dark&edp=1")
    assert dark["data"]["blocks"]["home/lob.labels"]["chart"]["theme"] == "dark"
    assert dark["data"]["blocks"]["home/lob.months"] != base["data"]["blocks"]["home/lob.months"]
    card = dark["data"]["blocks"]["home/card.view"]["toggles"]["items"]
    assert next(item for item in card if item["param"] == "edp")["value"] is True


def test_the_process_filter_popup_and_summary_sheet(host: Any) -> None:
    status, body = _json(host, "/api/v1/views/home/process-filter")
    assert status == 200
    picker = body["data"]["blocks"]["home/process_filter"]
    assert picker["title"] == "공정 필터"
    assert {item["process"] for item in picker["items"]} == set(picker["options"])
    assert all(item["tip_on"].endswith("ON · 누르면 제외") for item in picker["items"])
    response = http(host, "GET", "/api/v1/views/home/summary.xlsx")
    assert response.status == 200
    disposition = dict(response.headers)["content-disposition"]
    assert "Home_Summary_" in disposition
    with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
        assert any(name.startswith("xl/worksheets/sheet") for name in archive.namelist())


def test_bad_queries_are_refused_with_a_readable_reason(host: Any) -> None:
    status, body = _json(host, "/api/v1/views/home?edp=maybe")
    assert status == 422 and body["error"] == "bad_query" and body["message"]


def test_a_stop_draws_the_locked_scene_with_hm01(
    host: Any, monkeypatch: pytest.MonkeyPatch, session_touches: list[str]
) -> None:
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_home_simulation", broken)
    status, body = _json(host, "/api/v1/views/home")
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["home/error"]["code"] == "HM-01"
    [note] = blocks["home/alerts"]["items"]
    assert note["code"] == "HM-01" and note["page"] == "HOME"
    fields = [row for row in blocks["home/conditions"]["rows"] if row.get("page")]
    assert [row["disabled"] for row in fields] == [True, True]
    period = next(row for row in blocks["home/conditions"]["rows"] if row["slug"] == "period")
    assert period["status"]["text"] == "계산 멈춤"
    # 카드(토글)는 멈춘 회차에도 선다 — 오류가 시키는 조작을 하게.
    assert len(blocks["home/card.view"]["toggles"]["items"]) == 6
    assert "home/lob.months" not in blocks
    assert _beyond_known_page_read(session_touches) == [], "멈춤 장면도 세션에 닿지 않는다"


# 알려진 예외 하나 — 오류 · 빈 상태 알림 표지(`data_error_mark.data_error_note` → `alerts._base`)가
# 화면 칸(`alerts.current_page`)을 세션에서 읽는다(읽기만 — Static Capa 멈춤 장면과 같은 공용
# 길). 공용 함수를 고치는 일은 이 갈래 밖이라 남긴다(open point). 그 밖의 닿음은 없어야 한다.
# 줄 번호는 `current_page` 의 세션 읽기 줄에서 센다 — alerts.py 앞쪽이 늘어도 같은 자리를 가리킨다.
def _known_page_read() -> str:
    import inspect

    from capa_simulation import alerts

    lines, start = inspect.getsourcelines(alerts.current_page)
    offset = next(i for i, line in enumerate(lines) if "st.session_state.get(PAGE_KEY)" in line)
    return f"alerts.py:{start + offset}"


KNOWN_PAGE_READ = _known_page_read()


def _beyond_known_page_read(touched: list[str]) -> list[str]:
    return [where for where in touched if not where.endswith(KNOWN_PAGE_READ)]


def test_the_home_routes_never_touch_the_streamlit_session(
    host: Any, session_touches: list[str]
) -> None:
    for target in (
        "/api/v1/views/home",
        "/api/v1/views/home?theme=dark&advance=1&execution=1&gap=1&customer=1&edp=1&past=0",
        "/api/v1/views/home/process-filter",
        "/api/v1/views/home/key-process-presets",
        "/api/v1/views/home/summary.xlsx",
    ):
        assert http(host, "GET", target).status == 200, target
    assert session_touches == []


def test_no_official_is_a_scene_not_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, session_touches: list[str]
) -> None:
    monkeypatch.setattr(calc_entry, "latest_official", lambda _database: None)
    monkeypatch.setattr(calc_entry, "_ensure_bootstrapped", lambda _database: None)
    from capa_simulation.persistence.cache import get_scenario_repository

    get_scenario_repository(str((tmp_path / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        app = create_host(tmp_path / "www", data_dir=tmp_path)
        status, body = _json(app, "/api/v1/views/home")
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["home/error"]["line"]
    fields = [row for row in blocks["home/conditions"]["rows"] if row.get("page")]
    assert fields and all(row["disabled"] for row in fields)
    assert fields[0]["value"] == blocks["home/error"]["line"]
    assert _beyond_known_page_read(session_touches) == [], "공식버전 없음 장면도 세션에 닿지 않는다"


# ------------------------------------------------------------------- 계산 단계(개편 progress-stop)
def _request(query: str) -> Any:
    from starlette.requests import Request

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/views/home/progress",
        "query_string": query.encode(),
        "headers": [],
    }
    return Request(scope)


def _progress(query: str) -> Any:
    return json.loads(bytes(home_view.progress_route(_request(query)).body))["data"]["stage"]


def test_the_stages_are_the_current_loading_stages_with_the_completed_percent() -> None:
    """단계 다섯은 지금 화면 진행 막대(`HOME_LOADING_STAGES`)의 글 그대로, 퍼센트는 지금
    `LoadingProgress` 처럼 그 단계에 든 때까지의 누적(첫 단계 0)이다."""
    from capa_simulation.components.home_rendering import HOME_LOADING_STAGES

    assert home_view.stages() == [
        ("기준정보와 활성 시나리오를 확인하는 중", 0),
        ("Capa 를 계산하는 중", 5),
        ("B/N 순위를 집계하는 중", 25),
        ("차트를 그리는 중", 32),
        ("화면에 전달하는 중", 95),
    ]
    assert [label for label, _ in home_view.stages()] == [s.label for s in HOME_LOADING_STAGES]


def test_progress_reads_the_stage_of_the_same_tab_and_query_only() -> None:
    from capa_simulation.auth import request_context

    query = "theme=dark&edp=1"
    tab = request_context.RequestIdentity(identity=None, tab="tab-a")
    other = request_context.RequestIdentity(identity=None, tab="tab-b")
    with request_context.bound(tab):
        key = home_view.stage_key(_request(query))
        assert _progress(query) is None
        with home_view.stage_scope(key):
            assert _progress(query) == {
                "index": 0,
                "label": "기준정보와 활성 시나리오를 확인하는 중",
                "percent": 0,
            }
            home_view._stage(3)
            # 질의 이름 차례가 달라도 같은 계산이다.
            assert _progress("edp=1&theme=dark") == {
                "index": 3,
                "label": "차트를 그리는 중",
                "percent": 32,
            }
            assert _progress("theme=light") is None
            with request_context.bound(other):
                assert _progress(query) is None
        assert _progress(query) is None
    # 단계를 적는 요청 밖의 계산(팝업 재료 · 요약 엑셀)은 적지 않는다.
    home_view._stage(2)
    assert home_view._STAGES == {}


def test_the_view_walks_the_five_stages_in_order_and_clears_them(
    host: Any, monkeypatch: pytest.MonkeyPatch, session_touches: list[str]
) -> None:
    walked: list[int] = []

    class Recording(dict[str, int]):
        def __setitem__(self, key: str, value: int) -> None:
            walked.append(value)
            super().__setitem__(key, value)

    monkeypatch.setattr(home_view, "_STAGES", Recording())
    status, body = _json(host, "/api/v1/views/home?theme=dark&gap=0")
    assert status == 200, body
    assert walked == [0, 1, 2, 3, 4]
    assert home_view._STAGES == {}
    # 같은 계산을 부르는 팝업 재료 · 요약 엑셀은 단계를 적지 않는다.
    walked.clear()
    assert http(host, "GET", "/api/v1/views/home/process-filter").status == 200
    assert http(host, "GET", "/api/v1/views/home/summary.xlsx").status == 200
    assert walked == []
    status, body = _json(host, "/api/v1/views/home/progress?theme=dark&gap=0")
    assert status == 200 and body["data"] == {"stage": None}
    assert _beyond_known_page_read(session_touches) == []

# Purpose: 새 서버 산출 결과 창구가 지금 화면과 같은 규칙 · 글 · 파일 · 알림으로 덩이를 내는지 본다.

"""새 서버 산출 결과 창구(`api.calculation_result_view` · `api.month_table` · `api.alert_capture`).

- 화면 쪽 글 · 규칙은 화면 파일(`app_pages/calculation_result.py` — import 하면 화면을 그림)에서
  상수 · 함수를 떼어 와 견준다(두 벌의 그물).
- 보이는 표 칸 글은 지금 Plotly 표가 칸에 넣는 글(`_build_hierarchical_display` ·
  `_formatted_month_values`)과 같아야 한다.
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부르고, 그 동안 Streamlit 세션
  칸에 닿지 않는다(D5).
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import numpy as np
import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import alerts, settings
from capa_simulation.api import alert_capture, calc_entry, month_table
from capa_simulation.api import calculation_result_view as view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "calculation_result.py"
PICKER_HTML = (
    PROJECT_ROOT
    / "src"
    / "capa_simulation"
    / "components"
    / "process_field_assets"
    / "process_field.html"
)
PICKER_JS = PICKER_HTML.with_suffix(".js")
BASE = "/api/v1/views/calculation-result"


def _page_tree() -> ast.Module:
    return ast.parse(PAGE.read_text(encoding="utf-8"))


def _page_constants() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for node in _page_tree().body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return out


def _page_function(name: str) -> Callable[..., Any]:
    """화면 파일은 import 하면 화면을 그리므로 함수 하나만 떼어 실행한다."""
    from capa_simulation.components.hierarchical_monthly_table import (
        build_hierarchical_monthly_export,
    )
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS
    from capa_simulation.services.securement_rate import SECUREMENT_DIMENSIONS

    node = next(
        item
        for item in _page_tree().body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    namespace: dict[str, Any] = {
        "pd": pd,
        "build_hierarchical_monthly_export": build_hierarchical_monthly_export,
        "COLUMN_LABELS": COLUMN_LABELS,
        "SECUREMENT_DIMENSIONS": SECUREMENT_DIMENSIONS,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(PAGE), "exec"), namespace)
    function: Callable[..., Any] = namespace[name]
    return function


def test_screen_texts_match_the_page_file() -> None:
    constants = _page_constants()
    assert constants["STEP_VIEW_EMPTY"] == view.STEP_VIEW_EMPTY
    assert constants["STEP_VIEW_PROCESS_EMPTY"] == view.STEP_VIEW_PROCESS_EMPTY
    assert constants["VIEW_MODE_HELP"] == view.VIEW_MODE_HELP
    assert constants["LEVEL_LOCKED_HELP"] == view.LEVEL_LOCKED_HELP
    assert constants["CAPACITY_LEVEL_LABELS"] == view.CAPACITY_LEVEL_LABELS
    assert constants["SCREEN"] == view.SCREEN
    assert constants["UNIT_CAPACITY_TAB"] == view.UNIT_CAPACITY_TAB
    assert constants["REQUIRED_TAB"] == view.REQUIRED_TAB
    assert constants["AVAILABILITY_TAB"] == view.AVAILABILITY_TAB
    # 탭 단추 글 「:material/<아이콘>: <글>」 — 차례 · 아이콘 · 글이 같다.
    tabs = [
        re.fullmatch(r":material/([a-z_]+): (.+)", text).groups()  # type: ignore[union-attr]
        for text in constants["TAB_NAMES"]
    ]
    assert tabs == list(view.TABS)
    source = PAGE.read_text(encoding="utf-8")
    for literal in (
        '"표시 방식"',
        '"집계 수준"',
        'options=["공정별", "STEP별"]',
        '"상세"',
        '"히트맵"',
        "page_size=60 if show_detail else None",
        'table_dimensions = ["Area_Name", "공정"]',
    ):
        assert literal in source, literal
    assert view.VIEW_MODES == ("공정별", "STEP별")
    assert view.REQUIRED_PAGE_SIZE == 60
    assert view.REQUIRED_SUMMARY_DIMENSIONS == ("Area_Name", "공정")


def test_picker_texts_match_the_current_board() -> None:
    html = PICKER_HTML.read_text(encoding="utf-8")
    js = PICKER_JS.read_text(encoding="utf-8")
    texts = view.PICKER_TEXTS
    assert f'placeholder="{texts["search"]}"' in html
    assert f'aria-label="{texts["search_label"]}"' in html
    assert f"</span>{texts['all']}</button>" in html
    assert f"</span>{texts['apply']}</button>" in html
    assert f">{texts['none']}</p>" in html
    assert "'선택 ' + draftCount + ' / ' + total" in js
    assert texts["count"] == "선택 {n} / {total}"


def _frame() -> tuple[pd.DataFrame, list[str]]:
    data = pd.DataFrame(
        {
            "Area_Name": ["MI", "MI", "Main", "Main"],
            "공정": ["Process-A", "Process-B & C", "Process-A", "Process-A"],
            "202612": [1.234, np.nan, 0.0, 12345.678],
            "202701": [2.5, 3.0, None, 4.125],
        }
    )
    return data, ["Area_Name", "공정"]


def test_csv_bytes_match_the_page_functions() -> None:
    data, classes = _frame()
    assert view.capacity_csv(data, classes) == _page_function("_capacity_csv")(data, tuple(classes))
    assert view.required_csv(data, classes) == _page_function("_required_export_csv")(data, classes)
    secure = pd.DataFrame(
        {"공정": ["Process-A", "Process-B"], "202612": [0.9625, np.nan], "202701": [1.125, 0.0]}
    )
    assert view.securement_csv(secure) == _page_function("_securement_csv")(secure)


def test_visible_table_carries_the_plotly_table_cell_texts() -> None:
    from capa_simulation.components.hierarchical_monthly_table import (
        _build_hierarchical_display,
        _formatted_month_values,
    )
    from capa_simulation.components.monthly_table_base import (
        COLUMN_LABELS,
        classification_widths,
        restore_cell_text,
    )

    data, classes = _frame()
    labels = {"공정": {"Process-A": "표시 A"}}
    block = month_table.visible_month_table(
        data,
        classification_columns=classes,
        column_labels=COLUMN_LABELS,
        decimal_places=2,
        value_labels=labels,
    )
    display = _build_hierarchical_display(data, classes, labels)
    months = _formatted_month_values(data, ["202612", "202701"], 2)
    assert [[cell["text"] for cell in row[:2]] for row in block["rows"]] == [
        [restore_cell_text(display.classification_values[c][r]) for c in range(2)]
        for r in range(len(data))
    ]
    assert [[cell["text"] for cell in row[2:]] for row in block["rows"]] == [
        [months[c][r] for c in range(2)] for r in range(len(data))
    ]
    # 원래 값 — 분류는 원본 이름(표시명 아님), 달은 수 또는 null(0 은 0 그대로 · 글만 빈 칸).
    assert block["rows"][0][1]["value"] == "Process-A"
    assert block["rows"][1][2] == {"value": None, "text": ""}
    assert block["rows"][2][2] == {"value": 0, "text": ""}
    assert block["widths"] == classification_widths(
        display.classification_values, classes, COLUMN_LABELS
    )
    assert block["groups"] == display.top_group_indices
    assert block["bounds"] == [list(item) for item in display.group_boundaries]
    assert [column["label"] for column in block["columns"]] == ["Area", "공정", "26.12", "27.01"]
    json.dumps(block, allow_nan=False)  # 표준 JSON 꼴


def test_visible_table_pages_like_the_current_range_box() -> None:
    from capa_simulation.components.monthly_table_base import COLUMN_LABELS

    data = pd.DataFrame({"공정": [f"P{i:03d}" for i in range(130)], "202612": range(1, 131)})
    block = month_table.visible_month_table(
        data,
        classification_columns=["공정"],
        column_labels=COLUMN_LABELS,
        decimal_places=2,
        page_size=60,
        page_index=5,
    )
    assert block["page"]["index"] == 2  # 넘는 쪽은 끝 쪽으로 끼운다
    assert block["page"]["options"] == ["1–60행 / 130행", "61–120행 / 130행", "121–130행 / 130행"]
    assert [row[0]["value"] for row in block["rows"]] == [f"P{i:03d}" for i in range(120, 130)]
    source = (
        PROJECT_ROOT / "src" / "capa_simulation" / "components" / "hierarchical_monthly_table.py"
    ).read_text(encoding="utf-8")
    assert '행"\n                    f" / {total_rows:,}행"' in source
    empty = month_table.visible_month_table(
        data.iloc[:0], classification_columns=["공정"], column_labels={}, decimal_places=0
    )
    assert empty == {"empty": "표시할 월별 데이터가 없습니다."}
    assert 'st.caption("표시할 월별 데이터가 없습니다.")' in source


def test_alert_capture_takes_the_notes_without_drawing_and_restores() -> None:
    before = (alerts.emit, alerts.current_page)
    with alert_capture.captured("산출 결과", "calculation_result") as notes:
        alerts.state("ST-21", scope={"x": 1}, content=3, active=True, text="짧은 글")
    assert (alerts.emit, alerts.current_page) == before
    [note] = notes
    assert note["code"] == "ST-21"
    assert (note["page"], note["href"]) == ("산출 결과", "calculation_result")
    assert note["active"] is True


def test_shared_process_rules_follow_shared_process() -> None:
    options = ["P-A", "P-B", "P-C"]
    assert view.applied(["P-C", "X", "P-A"], options) == ["P-A", "P-C"]
    assert view.missing(["P-C", "X", "P-A"], options) == ["X"]
    row = view.process_row(options, ["P-A", "P-C"], None, shared=["P-A", "P-C"], origin="HOME")
    assert row["value"] == "P-A 외 1개"
    assert row["status"] == {"text": "HOME 에서"}
    assert row["help"] == "P-A · P-C"
    assert view.process_row(options, [], None)["value"] == "전체 3공정"
    empty = view.process_row(options, [], None, empty=view.STEP_VIEW_PROCESS_EMPTY)
    assert empty["value"] == view.STEP_VIEW_PROCESS_EMPTY
    gone = view.process_row(options, [], None, shared=["X"])
    assert gone["icon"] == "filter_alt_off"


def test_query_refuses_other_shapes() -> None:
    from starlette.datastructures import QueryParams

    with pytest.raises(ValueError):
        view.parse_query(QueryParams("view=다른것"))
    with pytest.raises(ValueError):
        view.parse_query(QueryParams("level=없음"))
    with pytest.raises(ValueError):
        view.parse_query(QueryParams("page=-1"))
    parsed = view.parse_query(QueryParams("process=A&process=B&f.Stack=8H&f.Stack=12H&detail=1"))
    assert parsed.shared == ("A", "B")
    assert parsed.filters == {"Stack": ("8H", "12H")}
    assert parsed.detail is True


# --------------------------------------------------------------------------- 창구(내장 시드)
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("webdb")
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


def test_each_tab_serves_its_registry_blocks(host: Any) -> None:
    status, body = _json(host, f"{BASE}/unit-capacity")
    assert status == 200
    blocks = body["data"]["blocks"]
    for name in ("title", "tabs", "texts", "conditions"):
        assert f"calculation_result/{name}" in blocks, name
    for name in ("card", "alerts", "heading", "table"):
        assert f"calculation_result@대당 Capa/{name}" in blocks, name
    assert [n["code"] for n in blocks["calculation_result@대당 Capa/alerts"]["items"]] == [
        "HM-02",
        "ST-14",
    ]
    rows = blocks["calculation_result/conditions"]["rows"]
    assert [row["slug"] for row in rows] == ["scenario", "period", "process"]
    status, body = _json(host, f"{BASE}/required?detail=1")
    blocks = body["data"]["blocks"]
    assert [n["code"] for n in blocks["calculation_result@소요대수/alerts"]["items"]] == [
        "ST-15",
        "ST-21",
        "ST-22",
        "ST-01",
    ]
    assert blocks["calculation_result@소요대수/card"]["detail"]["value"] is True
    # 표 조건 카드 거름 걷기 — 새 화면 낱말(보드 MB-RESET ① 나, 지금 앱은 「필터 초기화」).
    # 카드 글(items — 지문 등록표)도 단추 이름과 같은 낱말이다.
    card = blocks["calculation_result@소요대수/card"]
    assert card["filters"]
    assert card["reset"] == "필터 지우기"
    assert card["items"] == ["표 조건", "필터 지우기"]
    status, body = _json(host, f"{BASE}/securement")
    blocks = body["data"]["blocks"]
    assert "calculation_result@확보율/table" in blocks
    assert blocks["calculation_result@확보율/heatmap.box"]["items"] == ["히트맵"]
    assert body["data"]["meta"]["tab"] == "확보율"


def test_the_step_view_waits_for_a_process_and_then_follows_it(host: Any) -> None:
    _status, body = _json(host, f"{BASE}/unit-capacity?view=STEP%EB%B3%84")
    blocks = body["data"]["blocks"]
    assert blocks["calculation_result@대당 Capa/empty"] == {"items": [view.STEP_VIEW_EMPTY]}
    assert "calculation_result@대당 Capa/table" not in blocks
    assert blocks["calculation_result@대당 Capa/card"]["level"]["disabled"] is True
    process = blocks["calculation_result/conditions"]["rows"][-1]
    assert process["value"] == view.STEP_VIEW_PROCESS_EMPTY
    first = process["options"][0]
    _status, body = _json(host, f"{BASE}/unit-capacity?view=STEP%EB%B3%84&process={first}")
    table = body["data"]["blocks"]["calculation_result@대당 Capa/table"]
    assert {row[0]["value"] for row in table["rows"]} == {first}
    assert body["data"]["blocks"]["calculation_result@대당 Capa/heading"]["title"] == (
        "STEP별 대당 Capa"
    )


def test_files_are_the_filtered_table_with_the_page_names(host: Any) -> None:
    response = http(host, "GET", f"{BASE}/securement.csv")
    assert response.status == 200
    assert response.body.startswith("﻿공정,".encode())
    disposition = dict(response.headers)["content-disposition"]
    assert "filename*=UTF-8''Capa_Securement_Rate_" in disposition
    response = http(host, "GET", f"{BASE}/unit-capacity.xlsx")
    assert response.status == 200 and response.body[:2] == b"PK"
    # 공정 이름에 한글이 든 파일(집계 수준 「공정」)도 머리가 latin-1 로 선다.
    assert "Capa_Effective_Process_Capacity_" in dict(response.headers)["content-disposition"]
    response = http(host, "GET", f"{BASE}/securement.xlsx")
    assert response.status == 409


def test_an_oversized_exclusion_list_downloads_its_original_csv(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """알림에 싣기 큰 제외 목록(본문 펼침)은 지금 `render_exclusion_table` 처럼 원본 CSV 단추를
    든다 — 파일은 원본 공정명 · `utf-8-sig` · 펼침 덩이의 파일 이름, 화면 표는 표시명. 번호는 펼침
    덩이의 `index`(경로 쪽 · 계획 쪽을 이은 차례)."""
    import csv
    import io

    from capa_simulation.application_bootstrap import ensure_initial_scenario
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    # 내장 시드에는 제외 목록이 없다 — UPEH 0 인 줄 셋을 둔 리비전을 지어 그 리비전으로 연다
    # (대당 Capa 제외 · 그 경로가 소요대수에서 빠짐).
    repository = DuckDBScenarioRepository(settings.DUCKDB_PATH)
    release = ensure_initial_scenario(repository).release
    assert release is not None
    base = repository.load_revision(release.revision_id)
    tables = {name: frame.copy() for name, frame in base.tables.items()}
    tables["RQ_UPEH"].loc[tables["RQ_UPEH"].index[:3], "UPEH"] = 0
    saved = repository.save_revision(
        base.scenario.scenario_id, tables, base.preset, revision_name="제외 목록 시험"
    )
    source = f"source=revision:{saved.revision.revision_id}"
    monkeypatch.setattr(alerts, "TABLE_ROW_LIMIT", 0)
    for tab, block_tab in (("unit-capacity", "대당 Capa"), ("required", "소요대수")):
        _status, body = _json(host, f"{BASE}/{tab}?{source}")
        lists = body["data"]["blocks"][f"calculation_result@{block_tab}/lists"]["items"]
        assert lists, tab
        for item in lists:
            response = http(host, "GET", f"{BASE}/{tab}/lists/{item['index']}?{source}")
            assert response.status == 200, (tab, item["index"])
            assert response.body.startswith("\ufeff".encode())
            disposition = dict(response.headers)["content-disposition"]
            assert disposition.endswith(quote(item["file"]))
            rows = list(csv.reader(io.StringIO(response.body.decode("utf-8-sig"))))
            assert rows[0] == [column["name"] for column in item["columns"]]
            want = [
                ["" if cell["value"] is None else str(cell["value"]) for cell in row]
                for row in item["rows"]
            ]
            assert [[str(cell) for cell in row] for row in rows[1:]] == want
    assert http(host, "GET", f"{BASE}/unit-capacity/lists/1?{source}").status == 409
    assert http(host, "GET", f"{BASE}/securement/lists/0?{source}").status == 404


def test_the_exclusion_list_carries_the_page_column_help() -> None:
    """본문 펼침 표 칸 머리 풍선은 지금 `render_exclusion_table(column_help=…)` 글 그대로다."""
    frame = pd.DataFrame({"공정": ["A"], "누락 기준정보": ["RQ_UPEH"]})

    class Labels:
        def label(self, value: object) -> str:
            return f"표시 {value}"

    block = view._list_block(
        "목록", frame, "목록.csv", Labels(), "required", 2, {"누락 기준정보": "고칠 곳"}
    )
    assert [column.get("help") for column in block["columns"]] == [None, "고칠 곳"]
    assert block["rows"][0][0] == {"value": "A", "text": "표시 A"}
    assert block["index"] == 2 and block["file"] == "목록.csv"


def test_the_exclusion_list_height_is_the_page_dataframe_default() -> None:
    """본문 펼침 표 높이는 지금 `render_exclusion_table` 의 st.dataframe 기본(height 를 주지 않음
    — 열 줄까지는 내용 높이, 넘으면 350px 표 안 스크롤 · 두 앱 장면 w12-screens-misc calclist
    지금 앱 잰 값)이다."""

    class Labels:
        def label(self, value: object) -> str:
            return str(value)

    def height(rows: int) -> object:
        frame = pd.DataFrame({"공정": [f"P{i}" for i in range(rows)]})
        return view._list_block("목록", frame, "목록.csv", Labels(), "required", 0)["height"]

    assert height(10) == "content"
    assert height(11) == 350 and height(134) == 350
    source = (PROJECT_ROOT / "src/capa_simulation/components/exclusion_table.py").read_text(
        encoding="utf-8"
    )
    call = source[source.index("st.dataframe(", source.index("def render_exclusion_table")) :]
    assert "height=" not in call[: call.index(")\n")]


def test_an_unhandled_tab_error_keeps_the_inner_tabs_above_the_stop_panel(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """탭 계산이 처리 못 한 오류로 끝나면 500 판 대신 200 — 안쪽 탭 줄(제목 · 탭)과 멈춤 판
    재료(오류 종류 · 첫 줄)만 싣는다. 지금 앱은 st.tabs 를 그린 뒤 탭 본문이 넘어져
    page_failure_card 가 탭 줄 아래에 선다(두 앱 장면 w12-screens-misc crash). 처리하는
    멈춤(BOOTSTRAP_ERRORS — 데이터 Error 마크)은 그대로다."""
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ArithmeticError("시험용 처리 못 한 오류")

    monkeypatch.setattr(simulation_cache, "get_scenario_result_summary", broken)
    status, body = _json(host, f"{BASE}/securement")
    assert status == 200
    blocks = body["data"]["blocks"]
    assert set(blocks) == {
        "calculation_result/title",
        "calculation_result/tabs",
        "calculation_result/unhandled",
    }
    assert blocks["calculation_result/tabs"]["open"] == view.TAB_SLUGS["securement"]
    assert blocks["calculation_result/unhandled"]["kind"] == "ArithmeticError"

    def stopped(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 처리하는 멈춤")

    monkeypatch.setattr(simulation_cache, "get_scenario_result_summary", stopped)
    status, body = _json(host, f"{BASE}/securement")
    assert status == 200 and "calculation_result/unhandled" not in body["data"]["blocks"]


def test_the_view_refuses_with_a_readable_reason(host: Any) -> None:
    status, body = _json(host, f"{BASE}/nothing")
    assert status == 404
    status, body = _json(host, f"{BASE}/unit-capacity?level=%EC%97%86%EC%9D%8C")
    assert status == 422 and body["error"] == "bad_query"


def test_the_calculation_result_routes_never_touch_the_streamlit_session(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """세 탭 창구 · 파일은 Streamlit 세션 칸에 닿지 않는다(D5) — 제외 목록 파일 이름의 고침 꼬리도
    계산 대상으로 정한다."""
    import traceback

    import streamlit.runtime.state.session_state_proxy as proxy

    touched: list[str] = []
    real = proxy.get_session_state

    def traced() -> Any:
        frames = [f for f in traceback.extract_stack()[:-1] if "capa_simulation" in f.filename]
        touched.append(" / ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:]))
        return real()

    monkeypatch.setattr(proxy, "get_session_state", traced)
    from capa_simulation.services import simulation_cache

    summary = simulation_cache.get_scenario_result_summary

    def with_exclusions(*args: Any, **kwargs: Any) -> Any:
        done = summary(*args, **kwargs)
        row = {"생산계획년월": 202612, "제품정보": "DEMO-P", "Stack": "1", "CUSTOM": "DEMO"}
        plans = pd.DataFrame([{**row, "WF 구분": "DEMO", "누락 기준정보": "RQ_YIELD"}])
        routes = pd.DataFrame(
            [
                {
                    **row,
                    "공정": "DEMO",
                    "소요기준": "PKG",
                    "WF 구분": "Core",
                    "제외사유": "x",
                    "부하량": 1.0,
                }
            ]
        )
        return done._replace(load_exclusions=plans, required_exclusions=routes)

    monkeypatch.setattr(simulation_cache, "get_scenario_result_summary", with_exclusions)
    for target in (
        f"{BASE}/unit-capacity",
        f"{BASE}/unit-capacity?level=WF%20%EC%86%8D%EC%84%B1",
        f"{BASE}/required",
        f"{BASE}/required?detail=1",
        f"{BASE}/securement",
        f"{BASE}/unit-capacity.csv",
        f"{BASE}/unit-capacity.xlsx",
        f"{BASE}/required.csv",
        f"{BASE}/required.xlsx",
        f"{BASE}/securement.csv",
    ):
        assert http(host, "GET", target).status == 200, target
    assert touched == []


def _trace_session(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Streamlit 세션 칸에 닿은 자리(파일:줄) — 빈 목록이면 닿지 않았다(D5)."""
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


def test_a_calculation_stop_marks_all_three_tabs_and_sends_one_st20(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """요약 캐시(시나리오 계산)가 멈추면 세 탭 모두 같은 마크 · 잠긴 공정 줄 · ST-20 하나이고
    조회기간 표지는 「계산 멈춤」 이다(지금 화면 `except BOOTSTRAP_ERRORS` 갈래). 파일은 409."""
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import STOPPED_FIELD_VALUE, bootstrap_error_message
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 멈춤")

    message = bootstrap_error_message(ValueError("시험용 계산 멈춤"))
    expected = data_error_note(message, code="ST-20")  # 견줄 표지 — 세션 그물을 걸기 전에 짓는다
    touched = _trace_session(monkeypatch)
    monkeypatch.setattr(simulation_cache, "get_scenario_result_summary", broken)
    for tab, label in view.TAB_SLUGS.items():
        status, body = _json(host, f"{BASE}/{tab}")
        assert status == 200, (tab, body)
        blocks = body["data"]["blocks"]
        assert blocks["calculation_result/error"]["message"] == message
        assert blocks["calculation_result/error"]["mark"] == "데이터 Error"
        assert blocks["calculation_result/error"]["next"] == "Alarm 확인 필요"
        [note] = blocks[f"calculation_result@{label}/alerts"]["items"]
        for field in ("code", "kind", "level", "short", "full"):
            assert note.get(field) == expected.get(field), field
        rows = blocks["calculation_result/conditions"]["rows"]
        assert rows[1]["status"]["text"] == "계산 멈춤"
        assert (rows[2]["value"], rows[2]["disabled"]) == (STOPPED_FIELD_VALUE, True)
        assert not any(name.endswith("/table") for name in blocks)
        assert http(host, "GET", f"{BASE}/{tab}.csv").status == 409
    assert touched == []


def test_a_required_table_stop_stays_in_its_own_tab(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """소요대수 월 표만 멈추면 그 탭에만 마크 · ST-20(탭 이름) · 잠긴 공정 줄 — 다른 탭은 그대로."""
    from capa_simulation.page_bootstrap import STOPPED_FIELD_VALUE
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise KeyError("시험용 표시순서 충돌")

    touched = _trace_session(monkeypatch)
    monkeypatch.setattr(simulation_cache, "get_required_month_table", broken)
    _status, body = _json(host, f"{BASE}/required")
    blocks = body["data"]["blocks"]
    assert blocks["calculation_result@소요대수/error"]["mark"] == "데이터 Error"
    assert blocks["calculation_result@소요대수/error"]["next"] == "Alarm 확인 필요"
    assert "calculation_result/error" not in blocks
    [note] = blocks["calculation_result@소요대수/alerts"]["items"]
    assert note["code"] == "ST-20" and note.get("tab") == "소요대수"
    assert blocks["calculation_result/conditions"]["rows"][2]["value"] == STOPPED_FIELD_VALUE
    _status, body = _json(host, f"{BASE}/unit-capacity")
    assert "calculation_result@대당 Capa/table" in body["data"]["blocks"]
    assert http(host, "GET", f"{BASE}/required.csv").status == 409
    assert touched == []


def test_no_official_is_a_scene_on_every_tab(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공식버전이 없는 저장소 — 거절이 아니라 빈 상태 회색 줄 · SC-01 · 잠긴 공정 줄(지금 화면)."""
    from capa_simulation import scenario_activation
    from capa_simulation.page_bootstrap import empty_state, no_revision_message
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "db"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    monkeypatch.setattr(scenario_activation, "builtin_seed_allowed", lambda: False)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    try:
        app = create_host(tmp_path / "www", data_dir=folder)
        touched = _trace_session(monkeypatch)
        state = empty_state(no_revision_message())
        assert state is not None
        for tab, label in view.TAB_SLUGS.items():
            status, body = _json(app, f"{BASE}/{tab}")
            assert status == 200, body
            blocks = body["data"]["blocks"]
            error = blocks["calculation_result/error"]
            assert (error["mark"], error["line"]) == (None, state.line)
            [note] = blocks[f"calculation_result@{label}/alerts"]["items"]
            assert note["code"] == "SC-01"
            rows = blocks["calculation_result/conditions"]["rows"]
            assert rows[0]["value"] == "올라온 리비전 없음"
            assert rows[-1]["value"] == state.line and rows[-1]["disabled"] is True
            assert http(app, "GET", f"{BASE}/{tab}.csv").status == 409
        assert touched == []
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def test_a_securement_table_stop_keeps_the_process_row_locked(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """확보율 표가 멈춘 회차 — 그 탭에만 마크 · ST-20 이고 공정 줄은 잠긴 「계산 멈춤」 으로 자리를
    지킨다(지금 화면 `render_stopped_process_field` — 검수 보드 p-stop-row)."""
    from capa_simulation.page_bootstrap import STOPPED_FIELD_VALUE
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 확보율 오류")

    touched = _trace_session(monkeypatch)
    monkeypatch.setattr(simulation_cache, "get_scenario_securement_rate", broken)
    _status, body = _json(host, f"{BASE}/securement")
    blocks = body["data"]["blocks"]
    assert blocks["calculation_result@확보율/error"]["mark"] == "데이터 Error"
    assert blocks["calculation_result@확보율/error"]["next"] == "Alarm 확인 필요"
    [note] = blocks["calculation_result@확보율/alerts"]["items"]
    assert note["code"] == "ST-20" and note.get("tab") == "확보율"
    row = blocks["calculation_result/conditions"]["rows"][2]
    assert (row["value"], row["disabled"]) == (STOPPED_FIELD_VALUE, True)
    assert "calculation_result@확보율/heatmap.box" not in blocks
    assert touched == []
